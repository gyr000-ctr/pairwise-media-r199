import math

import pytest

import histquant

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


IMG = [[0.0, 0.25], [0.5, 1.0]]
REF = [[0.0, 0.5], [0.5, 1.0]]


def _h():
    return histquant.HistQuant(16, 0.2)

CASES = [
    ('bins_value', lambda: _h().bins() == 16),
    ('cdf_len', lambda: (_h().cdf(IMG), len(_h().cdf(IMG)))[1] == 16),
    ('cdf_end', lambda: (_h().cdf(IMG), abs(_h().cdf(IMG)[-1] - 1.0) < 1e-9)[1]),
    ('lut_len', lambda: (_h().lut(REF), len(_h().lut(REF)))[1] == 16),
    ('lut_monotone', lambda: (_h().lut(REF), all(a <= b + 1e-12 for a, b in zip(_h().lut(REF), _h().lut(REF)[1:])))[1]),
    ('lut_endpoints', lambda: (_h().lut(REF), (_h().lut(REF)[0], _h().lut(REF)[-1]))[1] == (0, 15)),
    ('match_shape', lambda: (_h().match(IMG, REF), len(_h().match(IMG, REF)))[1] == 2),
    ('error_small', lambda: (_h().match(IMG, REF), _h().error(IMG, REF) <= 0.2)[1]),
    ('error_identity', lambda: (lambda x: (x.match(IMG, IMG), x.error(IMG, IMG))[1] < 1e-9)(histquant.HistQuant(16, 0.2))),
    ('error_nonneg', lambda: (_h().match(IMG, REF), _h().error(IMG, REF))[1] >= 0.0),
    ('bad_bins', lambda: (_h().bins(), _raises(lambda: histquant.HistQuant(1, 0.2)))[1]),
    ('bad_tol', lambda: (_h().bins(), _raises(lambda: histquant.HistQuant(16, 0.0)))[1]),
    ('out_of_range', lambda: (_h().bins(), _raises(lambda: _h().cdf([[1.5]])))[1]),
    ('nan_pixel', lambda: (_h().bins(), _raises(lambda: _h().cdf([[float('nan')]])))[1]),
    ('perf_200k', lambda: _under(lambda: _h().match([[0.5] * 400 for _ in range(500)], REF), 0.15)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
