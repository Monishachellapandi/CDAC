"""Workload prediction for knowledge-preparation jobs (scikit-learn).

A RandomForest regressor predicts job runtime from document size, page count,
allocated MPI ranks / OpenMP threads and queue length. It is trained only on
real measurements: completed queue jobs and HPC Lab runs (reloaded from the
database at start-up). Until MIN_SAMPLES runs exist it uses the observed
seconds-per-page rate, or a fixed cold-start rule when nothing has run yet.
"""
import math
import threading

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error

FEATURES = ["size_kb", "pages", "ranks", "threads", "queue_length"]
MIN_SAMPLES = 3


class WorkloadPredictor:
    def __init__(self):
        self._lock = threading.Lock()
        self._X: list[list[float]] = []
        self._y: list[float] = []
        self._model = None
        self.mae_s: float | None = None

    def _fit(self):
        if len(self._y) < MIN_SAMPLES:
            self._model = None
            return
        X, y = np.array(self._X), np.array(self._y)
        model = RandomForestRegressor(n_estimators=80, max_depth=10, random_state=0, n_jobs=1)
        model.fit(X, y)
        self._model = model
        self.mae_s = float(mean_absolute_error(y, model.predict(X)))

    @staticmethod
    def features(size_bytes: int, pages: int, ranks: int, threads: int, queue_length: int) -> list[float]:
        return [size_bytes / 1024, pages, ranks, threads, queue_length]

    def mode(self) -> str:
        if self._model is not None:
            return "random-forest"
        return "per-page-rate" if self._y else "cold-start"

    def predict(self, size_bytes: int, pages: int, ranks: int, threads: int, queue_length: int) -> float:
        pages = max(1, pages)
        with self._lock:
            if self._model is not None:
                x = np.array([self.features(size_bytes, pages, ranks, threads, queue_length)])
                return max(0.5, float(self._model.predict(x)[0]))
            if self._y:
                rate = float(np.mean([y / max(1, x[1]) for x, y in zip(self._X, self._y)]))
                return max(0.5, rate * pages)
            return 2.0 + 0.4 * pages / max(1, ranks)

    def load(self, rows: list[tuple[int, int, int, int, int, float]]):
        with self._lock:
            self._X = [self.features(*r[:5]) for r in rows]
            self._y = [float(r[5]) for r in rows]
            self._fit()

    def observe(self, size_bytes: int, pages: int, ranks: int, threads: int, queue_length: int, runtime_s: float):
        with self._lock:
            self._X.append(self.features(size_bytes, pages, ranks, threads, queue_length))
            self._y.append(runtime_s)
            self._fit()

    def info(self) -> dict:
        return {
            "model": "RandomForestRegressor",
            "features": FEATURES,
            "mode": self.mode(),
            "observed_jobs": len(self._y),
            "min_samples": MIN_SAMPLES,
            "mae_s": None if self.mae_s is None or math.isnan(self.mae_s) else round(self.mae_s, 3),
        }


predictor = WorkloadPredictor()
