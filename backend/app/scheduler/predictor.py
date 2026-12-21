"""Workload prediction for knowledge-preparation jobs (scikit-learn).

A RandomForest regressor predicts job runtime from document size, page count,
allocated MPI ranks / OpenMP threads and queue length. It is bootstrapped with
a synthetic prior so predictions are available on first start, then retrained
online from completed jobs (real observations are weighted higher than the prior).
"""
import math
import threading

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

FEATURES = ["size_kb", "pages", "ranks", "threads", "queue_length"]
REAL_WEIGHT = 8.0


def _prior(n: int = 400, seed: int = 7):
    rng = np.random.default_rng(seed)
    pages = rng.integers(1, 300, n)
    size_kb = pages * rng.uniform(20, 120, n)
    ranks = rng.integers(1, 5, n)
    threads = rng.integers(1, 5, n)
    queue = rng.integers(0, 10, n)
    work = 0.25 * pages + 0.0008 * size_kb
    speedup = (ranks**0.85) * (1 + 0.35 * np.log2(threads))
    runtime = 3.0 + 1.2 * (ranks - 1) + work / speedup + 0.05 * queue
    runtime *= rng.normal(1.0, 0.08, n)
    X = np.column_stack([size_kb, pages, ranks, threads, queue]).astype(float)
    return X, runtime


class WorkloadPredictor:
    def __init__(self):
        self._lock = threading.Lock()
        self._prior_X, self._prior_y = _prior()
        self._real_X: list[list[float]] = []
        self._real_y: list[float] = []
        self._model = None
        self.mae_s: float | None = None
        self._fit()

    def _fit(self):
        X = self._prior_X
        y = self._prior_y
        w = np.ones(len(y))
        if self._real_y:
            X = np.vstack([X, np.array(self._real_X)])
            y = np.concatenate([y, np.array(self._real_y)])
            w = np.concatenate([w, np.full(len(self._real_y), REAL_WEIGHT)])
        model = RandomForestRegressor(n_estimators=80, max_depth=10, random_state=0, n_jobs=1)
        model.fit(X, y, sample_weight=w)
        self._model = model
        if len(self._real_y) >= 2:
            self.mae_s = float(mean_absolute_error(self._real_y, model.predict(np.array(self._real_X))))

    @staticmethod
    def features(size_bytes: int, pages: int, ranks: int, threads: int, queue_length: int) -> list[float]:
        return [size_bytes / 1024, pages, ranks, threads, queue_length]

    def predict(self, size_bytes: int, pages: int, ranks: int, threads: int, queue_length: int) -> float:
        x = np.array([self.features(size_bytes, pages, ranks, threads, queue_length)])
        with self._lock:
            return max(0.5, float(self._model.predict(x)[0]))

    def observe(self, size_bytes: int, pages: int, ranks: int, threads: int, queue_length: int, runtime_s: float):
        with self._lock:
            self._real_X.append(self.features(size_bytes, pages, ranks, threads, queue_length))
            self._real_y.append(runtime_s)
            self._fit()

    def info(self) -> dict:
        return {
            "model": "RandomForestRegressor",
            "features": FEATURES,
            "prior_samples": len(self._prior_y),
            "observed_jobs": len(self._real_y),
            "mae_s": None if self.mae_s is None or math.isnan(self.mae_s) else round(self.mae_s, 3),
        }


predictor = WorkloadPredictor()
