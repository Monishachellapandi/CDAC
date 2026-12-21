from app.hpc.openmp_clean import _clean_py, clean_pages
from app.rag.chunking import chunk_pages
from app.scheduler.predictor import WorkloadPredictor


def test_openmp_clean_matches_python():
    pages = ["Hello\t\tworld  \n\nNew   paragraph\x01here ", "line\nbreak"]
    assert clean_pages(pages, threads=2) == [_clean_py(p) for p in pages]


def test_chunking_respects_size_and_pages():
    pages = ["Sentence one. " * 50, "Second page sentence. " * 50]
    chunks = chunk_pages(pages, 0, size=200, overlap=40)
    assert all(len(c["text"]) <= 200 for c in chunks)
    assert {c["page"] for c in chunks} == {1, 2}


def test_predictor_learns_from_observations():
    p = WorkloadPredictor()
    before = p.predict(10_000, 2, 1, 1, 0)
    for _ in range(10):
        p.observe(10_000, 2, 1, 1, 0, 60.0)
    assert p.predict(10_000, 2, 1, 1, 0) > before
    assert p.info()["observed_jobs"] == 10


def test_chunking_terminates_when_overlap_equals_size():
    chunks = chunk_pages(["x" * 500], 0, size=100, overlap=100)
    assert chunks and all(len(c["text"]) <= 100 for c in chunks)
