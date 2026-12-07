import math

import pytest

import thumbcrop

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


IMG = [[float(r * 6 + c) for c in range(6)] for r in range(4)]


def _t():
    return thumbcrop.ThumbCrop(2, 2)

CASES = [
    ('size_value', lambda: _t().size() == (2, 2)),
    ('box_len', lambda: len(_t().crop_box(6, 4)) == 4),
    ('box_square', lambda: (_t().crop_box(6, 4), (_t().crop_box(6, 4)[2] - _t().crop_box(6, 4)[0]) == (_t().crop_box(6, 4)[3] - _t().crop_box(6, 4)[1]))[1]),
    ('box_centered', lambda: (_t().crop_box(6, 4), _t().crop_box(6, 4)[0] == 1)[1]),
    ('box_inside', lambda: (_t().crop_box(6, 4), _t().crop_box(6, 4)[2] <= 6)[1]),
    ('crop_rows', lambda: (_t().crop(IMG), len(_t().crop(IMG)))[1] == 4),
    ('crop_cols', lambda: (_t().crop(IMG), len(_t().crop(IMG)[0]))[1] == 4),
    ('scale_value', lambda: abs(_t().scale(6, 4) - 1.0) < 1e-9),
    ('scale_small', lambda: abs(_t().scale(12, 8) - 0.5) < 1e-9),
    ('tall_target', lambda: (lambda x: x.crop_box(4, 8)[2] - x.crop_box(4, 8)[0] <= 4)(thumbcrop.ThumbCrop(2, 1))),
    ('bad_target', lambda: (_t().size(), _raises(lambda: thumbcrop.ThumbCrop(0, 2)))[1]),
    ('bad_source', lambda: (_t().size(), _raises(lambda: _t().crop_box(0, 4)))[1]),
    ('ragged', lambda: (_t().crop(IMG), _raises(lambda: _t().crop([[1.0, 2.0], [3.0]])))[1]),
    ('nan_pixel', lambda: (_t().crop(IMG), _raises(lambda: _t().crop([[float('nan')]])))[1]),
    ('perf_200k', lambda: _under(lambda: _t().crop([[0.5] * 400 for _ in range(500)]), 0.125)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
