import math

import pytest

import imgrotate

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


IMG = [[float((r * 4 + c) % 9) for c in range(4)] for r in range(4)]


def _i():
    return imgrotate.ImgRotate(90.0)

CASES = [
    ('map_tuple', lambda: isinstance(_i().map_back(0.0, 0.0), tuple)),
    ('bounds_center', lambda: _i().bounds() == (2.0, 2.0)),
    ('center_fixed', lambda: (_i().map_back(2.0, 2.0), abs(_i().map_back(2.0, 2.0)[0] - 2.0) < 1e-9)[1]),
    ('rotate_shape', lambda: (_i().rotate(IMG), len(_i().rotate(IMG)))[1] == 4),
    ('rotate_width', lambda: (_i().rotate(IMG), len(_i().rotate(IMG)[0]))[1] == 4),
    ('rotate_nonzero', lambda: (_i().rotate(IMG), _i().filled(IMG))[1] > 0),
    ('identity_angle', lambda: (lambda x: all(abs(a - b) < 1e-9 for ra, rb in zip(x.rotate(IMG), IMG) for a, b in zip(ra, rb)))(imgrotate.ImgRotate(0.0))),
    ('quarter_turn_nonzero', lambda: (lambda x: x.filled(IMG) > 0)(imgrotate.ImgRotate(90.0))),
    ('nan_angle', lambda: (_i().bounds(), _raises(lambda: imgrotate.ImgRotate(float('nan'))))[1]),
    ('empty_image', lambda: (_i().filled(IMG), _i().rotate([]) == [])[1]),
    ('ragged', lambda: (_i().filled(IMG), _raises(lambda: _i().rotate([[1.0, 2.0], [3.0]])))[1]),
    ('nan_pixel', lambda: (_i().filled(IMG), _raises(lambda: _i().rotate([[float('nan')]])))[1]),
    ('center_filled', lambda: (lambda x: x.filled(IMG) >= 4)(imgrotate.ImgRotate(45.0))),
    ('rotate_nonneg', lambda: all(v >= 0.0 for row in _i().rotate(IMG) for v in row)),
    ('perf_200k', lambda: _under(lambda: _i().rotate([[0.5] * 400 for _ in range(500)]), 0.15)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
