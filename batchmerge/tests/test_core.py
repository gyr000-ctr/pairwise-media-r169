import math

import pytest

import batchmerge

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


def _b():
    return batchmerge.BatchMerge(8, 2)

CASES = [
    ('push_bool', lambda: isinstance(_b().push('s', 't', 'a'), bool)),
    ('one_batch', lambda: (_b().push('s', 't', 'a'), len(_b().batches()))[1] == 1),
    ('tiny_merged', lambda: (_b().push('s', 't', 'a'), _b().push('s', 'u', 'b'), _b().push('s', 't', 'c'), len(_b().batches()))[3] <= 2),
    ('merged_counts', lambda: (_b().push('s', 't', 'a'), _b().push('s', 'u', 'b'), _b().merged())[2] >= 1),
    ('switches_after_merge', lambda: (_b().push('s', 't', 'a'), _b().push('s', 'u', 'b'), _b().switches())[2] <= 1),
    ('installments_kept', lambda: ([_b().push('s', 't', 'i%d' % i) for i in range(6)], sum(len(x[2]) for x in _b().batches()))[1] == 6),
    ('cap_respected', lambda: ([_b().push('s', 't', 'i%d' % i) for i in range(20)], all(len(x[2]) <= 8 for x in _b().batches()))[1]),
    ('order_kept', lambda: (_b().push('s', 't', 'a'), _b().push('s', 'u', 'b'), _b().push('s', 't', 'c'), [i for _, _, xs in _b().batches() for i in xs])[3] == ['a', 'b', 'c']),
    ('empty_batches', lambda: _b().batches() == []),
    ('empty_shader', lambda: (_b().push('s', 't', 'a'), _raises(lambda: _b().push('', 't', 'b')))[1]),
    ('dup_inst', lambda: (_b().push('s', 't', 'a'), _raises(lambda: _b().push('s', 't', 'a')))[1]),
    ('bad_cap', lambda: (_b().push('s', 't', 'a'), _raises(lambda: batchmerge.BatchMerge(0, 2)))[1]),
    ('bad_min', lambda: (_b().push('s', 't', 'a'), _raises(lambda: batchmerge.BatchMerge(4, 8)))[1]),
    ('deterministic', lambda: (_b().push('s', 't', 'a') == _b().push('s', 't', 'a'))),
    ('perf_200k', lambda: _under(lambda: [_b().push('s', 't%d' % (i // 512), 'i%d' % i) for i in range(200000)], 0.3)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
