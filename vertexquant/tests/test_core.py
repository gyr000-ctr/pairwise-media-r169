import math

import pytest

import vertexquant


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


def _vq():
    return vertexquant.VertexQuant(8)

CASES = [
    ("quantize_int", lambda: isinstance(_vq().quantize(0.0), int)),
    ("quantize_bounds", lambda: (_vq().quantize(-1.0), _vq().quantize(1.0))[1] > _vq().quantize(-1.0)),
    ("roundtrip", lambda: (_vq().quantize(0.5), abs(_vq().dequantize(_vq().quantize(0.5)) - 0.5) < 0.01)[1]),
    ("max_error", lambda: 0.0 < _vq().max_error() < 0.01),
    ("delta_list", lambda: isinstance(_vq().delta_encode([0.0, 0.5, 0.0]), list)),
    ("delta_len", lambda: len(_vq().delta_encode([0.0, 0.5, 0.0])) == 3),
    ("delta_first", lambda: (_vq().delta_encode([0.0, 0.5]))[0] == _vq().quantize(0.0)),
    ("zero_code", lambda: _vq().quantize(0.0) >= 0),
    ("out_of_range", lambda: (_vq().quantize(0.0), _raises(lambda: _vq().quantize(1.5)))[1]),
    ("nan_input", lambda: (_vq().quantize(0.0), _raises(lambda: _vq().quantize(float('nan'))))[1]),
    ("bad_bits", lambda: (_vq().quantize(0.0), _raises(lambda: vertexquant.VertexQuant(1)))[1]),
    ("empty_delta", lambda: _vq().delta_encode([]) == []),
    ("dequantize_range", lambda: (_vq().dequantize(_vq().quantize(0.25)), abs(_vq().dequantize(_vq().quantize(0.25))) <= 1.0)[1]),
    ("deterministic", lambda: _vq().quantize(0.3) == _vq().quantize(0.3)),
    ("perf_1m", lambda: _under(lambda: [_vq().quantize((i % 200 - 100) / 100.0) for i in range(1000000)], 0.25)),]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
