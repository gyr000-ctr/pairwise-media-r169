import math

import pytest

import scanfill


def _raises(fn):
    try:
        fn()
    except Exception:
        return True
    return False


def _under(fn, limit):
    import time
    t0 = time.perf_counter()
    fn()
    return (time.perf_counter() - t0) <= limit


T1 = ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
T2 = ((1.0, 0.0), (0.0, 1.0), (1.0, 1.0))


def _sf():
    return scanfill.ScanFill(8, 8)

CASES = [
    ("fill_list", lambda: isinstance(_sf().fill(T1), list)),
    ("fill_sorted", lambda: (_sf().fill(T1), _sf().fill(T1) == sorted(_sf().fill(T1), key=lambda p: (p[1], p[0])))[1]),
    ("covered_match", lambda: (_sf().fill(T1), _sf().covered(T1) == len(_sf().fill(T1)))[1]),
    ("shared_zero", lambda: _sf().shared(T1, T2) == 0),
    ("rule_nonneg", lambda: (_sf().fill(T1), _sf().rule_hits(T1))[1] >= 0),
    ("inside_bounds", lambda: (_sf().fill(T1), all(0 <= x < 8 and 0 <= y < 8 for x, y in _sf().fill(T1)))[1]),
    ("offscreen_empty", lambda: _sf().fill(((100.0, 100.0), (101.0, 100.0), (100.0, 101.0))) == []),
    ("nan_vertex", lambda: (_sf().fill(T1), _raises(lambda: _sf().fill(((float('nan'), 0.0), (1.0, 0.0), (0.0, 1.0)))))[1]),
    ("degenerate", lambda: (_sf().fill(T1), _raises(lambda: _sf().fill(((0.0, 0.0), (1.0, 1.0), (2.0, 2.0)))))[1]),
    ("bad_size", lambda: (_sf().fill(T1), _raises(lambda: scanfill.ScanFill(0, 8)))[1]),
    ("union_counts", lambda: (_sf().fill(T1), _sf().fill(T2), len(set(_sf().fill(T1)) | set(_sf().fill(T2))))[2] >= 1),
    ("single_pixel", lambda: len(_sf().fill(((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)))) >= 1),
    ("deterministic", lambda: (_sf().fill(T1) == _sf().fill(T1))),
    ("tri_area_positive", lambda: (_sf().covered(T1), _sf().covered(T1) >= 1)[1]),
    ("perf_10k", lambda: _under(lambda: [(_sf().fill(((i % 8, 0.0), (i % 8 + 1.0, 0.0), (i % 8, 1.0))), _sf().covered(T1)) for i in range(10000)], 0.3)),]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
