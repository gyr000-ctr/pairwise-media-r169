import math

import pytest

import querybudget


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


def _q():
    return querybudget.QueryBudget(8, 3)

CASES = [
    ("issue_int", lambda: isinstance(_q().issue(0, 2), int)),
    ("issue_within_quota", lambda: (_q().issue(0, 2), _q().issue(0, 2))[1] == 1),
    ("issue_exceeds", lambda: (_q().issue(0, 5), _q().issue(0, 1))[1] >= 0),
    ("deferred_counts", lambda: (_q().issue(0, 5), _q().deferred())[1] >= 1),
    ("drain_releases", lambda: (_q().issue(0, 5), _q().drain(1))[1] >= 1),
    ("put_true", lambda: (_q().issue(0, 1), _q().put(0, True))[1] is True),
    ("take_tuple", lambda: (_q().issue(0, 1), _q().put(0, True), isinstance(_q().take(0), tuple))[2]),
    ("take_none", lambda: _q().take(0) is None),
    ("free_slots", lambda: (_q().issue(0, 2), _q().free_slots())[1] == 6),
    ("frame_regress", lambda: (_q().issue(5, 1), _raises(lambda: _q().issue(1, 1)))[1]),
    ("negative_n", lambda: (_q().issue(0, 1), _raises(lambda: _q().issue(1, -1)))[1]),
    ("bad_quota", lambda: (_q().issue(0, 1), _raises(lambda: querybudget.QueryBudget(8, 0)))[1]),
    ("slot_oob", lambda: (_q().issue(0, 1), _raises(lambda: _q().put(9, True)))[1]),
    ("deterministic", lambda: (_q().issue(0, 1) == _q().issue(0, 1))),
    ("perf_200k", lambda: _under(lambda: [(_q().issue(i, 2), _q().drain(i)) for i in range(200000)], 0.25)),]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
