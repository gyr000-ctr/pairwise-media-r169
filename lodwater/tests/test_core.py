import math

import pytest

import lodwater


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


def _l():
    return lodwater.LodWater(100)

CASES = [
    ("add_bool", lambda: isinstance(_l().add('a', None, 4.0, 10), bool)),
    ("select_set", lambda: (_l().add('a', None, 4.0, 10), isinstance(_l().select(), set))[1]),
    ("root_only", lambda: (_l().add('a', None, 4.0, 10), _l().select())[1] == {'a'}),
    ("child_needs_parent", lambda: (_l().add('a', None, 4.0, 60), _l().add('b', 'a', 9.0, 10), _l().select())[2] == {'a'}),
    ("cascade", lambda: (_l().add('a', None, 4.0, 10), _l().add('b', 'a', 9.0, 10), _l().select())[2] == {'a', 'b'}),
    ("closure", lambda: (_l().add('a', None, 1.0, 10), _l().add('b', 'a', 2.0, 10), _l().add('c', 'b', 3.0, 10), _l().select())[3] == {'a', 'b', 'c'}),
    ("chosen_list", lambda: (_l().add('a', None, 4.0, 10), _l().chosen())[1] == ['a']),
    ("blocked_count", lambda: (_l().add('a', None, 4.0, 60), _l().add('b', 'a', 9.0, 10), _l().blocked())[2] >= 1),
    ("total_error", lambda: (_l().add('a', None, 4.0, 10), _l().add('b', None, 6.0, 200), _l().select(), _l().total_error())[3] == 6.0),
    ("unknown_parent", lambda: (_l().add('a', None, 1.0, 1), _raises(lambda: _l().add('b', 'zz', 1.0, 1)))[1]),
    ("self_cycle", lambda: (_l().add('a', None, 1.0, 1), _raises(lambda: _l().add('a', 'a', 1.0, 1)))[1]),
    ("bad_cost", lambda: (_l().add('a', None, 1.0, 1), _raises(lambda: _l().add('b', None, 1.0, 0)))[1]),
    ("bad_budget", lambda: (_l().select(), _raises(lambda: lodwater.LodWater(0)))[1]),
    ("deterministic", lambda: (_l().add('a', None, 1.0, 1), _l().select() == _l().select())[1]),
    ("perf_100k", lambda: _under(lambda: ([_l().add('t%d' % i, None if i == 0 else 't%d' % (i // 2), 1.0 + (i % 97), 1 + (i % 13)) for i in range(100000)] and [_l().select()] and 1), 0.3)),]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
