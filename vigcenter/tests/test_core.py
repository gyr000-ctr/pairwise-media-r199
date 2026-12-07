import math

import pytest

import vigcenter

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


IMG = [[0.5] * 4 for _ in range(4)]


def _v():
    return vigcenter.VigCenter(0.5, 0.8, 2.0, 0.25, 0.5)

CASES = [
    ('center_value', lambda: _v().center() == (0.25, 0.5)),
    ('at_center', lambda: abs(_v().at(1.0, 2.0, 4, 4) - 1.0) < 1e-9),
    ('off_center_dark', lambda: _v().at(3.0, 2.0, 4, 4) < 1.0),
    ('symmetric_left', lambda: abs(_v().at(0.0, 2.0, 4, 4) - 1.0) < 1e-6),
    ('clamped', lambda: _v().at(-10.0, -10.0, 4, 4) >= 0.0),
    ('apply_shape', lambda: (_v().apply(IMG), len(_v().apply(IMG)))[1] == 4),
    ('apply_center_kept', lambda: (_v().apply(IMG), _v().apply(IMG)[2][1])[1] == 0.5),
    ('roundtrip', lambda: (_v().restore(_v().apply(IMG)), abs(_v().restore(_v().apply(IMG))[0][0] - 0.5) < 1e-9)[1]),
    ('strength_value', lambda: abs(_v().strength() - 0.5) < 1e-9),
    ('bad_strength', lambda: (_v().strength(), _raises(lambda: vigcenter.VigCenter(1.5, 0.8, 1.0, 0.5, 0.5)))[1]),
    ('bad_radius', lambda: (_v().strength(), _raises(lambda: vigcenter.VigCenter(0.5, 0.0, 1.0, 0.5, 0.5)))[1]),
    ('bad_center', lambda: (_v().strength(), _raises(lambda: vigcenter.VigCenter(0.5, 0.8, 1.0, 1.5, 0.5)))[1]),
    ('bad_aspect', lambda: (_v().strength(), _raises(lambda: vigcenter.VigCenter(0.5, 0.8, 0.0, 0.5, 0.5)))[1]),
    ('negative_coord', lambda: (_v().strength(), _raises(lambda: _v().at(-1.0, 0.0, 4, 4)))[1]),
    ('perf_200k', lambda: _under(lambda: _v().restore(_v().apply([[0.5] * 400 for _ in range(500)])), 0.15)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
