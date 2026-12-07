import math

import pytest

import chromafilter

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


W, H = 4, 4
FLAT = [[(0.5, 0.25, 0.75)] * W for _ in range(H)]


def _c():
    return chromafilter.ChromaFilter(W, H)

CASES = [
    ('kernel_shape', lambda: (_c().kernel(), len(_c().kernel()))[1] == 3),
    ('kernel_sum', lambda: abs(sum(sum(r) for r in _c().kernel()) - 1.0) < 1e-9),
    ('kernel_center', lambda: (_c().kernel(), _c().kernel()[1][1] > _c().kernel()[0][0])[1]),
    ('to420_len', lambda: (_c().to420(FLAT), len(_c().to420(FLAT)))[1] == 3),
    ('chroma_size', lambda: _c().chroma_size() == (2, 2)),
    ('flat_chroma', lambda: (_c().to420(FLAT), abs(_c().to420(FLAT)[1][0][0] - 0.25) < 1e-9)[1]),
    ('roundtrip_chroma', lambda: (_c().to444(*_c().to420(FLAT)), abs(_c().to444(*_c().to420(FLAT))[0][0][1] - 0.25) < 1e-9)[1]),
    ('smooth_shifts', lambda: (lambda x: (x.to420([[((1.0 if (r + c) % 2 else 0.0), 0.5, 0.5) for c in range(W)] for r in range(H)]), x.to420([[((1.0 if (r + c) % 2 else 0.0), 0.5, 0.5) for c in range(W)] for r in range(H)])[1][0][0])[1] < 0.5)(chromafilter.ChromaFilter(W, H))),
    ('odd_width', lambda: (_c().chroma_size(), _raises(lambda: chromafilter.ChromaFilter(5, 4)))[1]),
    ('too_small', lambda: (_c().chroma_size(), _raises(lambda: chromafilter.ChromaFilter(2, 2)))[1]),
    ('bad_rgb', lambda: (_c().chroma_size(), _raises(lambda: _c().to420([[(0.1, 0.1, 0.1)]])))[1]),
    ('out_of_range', lambda: (_c().chroma_size(), _raises(lambda: _c().to420([[(1.5, 0.1, 0.1)] * W] * H)))[1]),
    ('nan_pixel', lambda: (_c().chroma_size(), _raises(lambda: _c().to420([[(float('nan'), 0.1, 0.1)] * W] * H)))[1]),
    ('upsample_copy', lambda: (_c().to444(*_c().to420(FLAT)), _c().to444(*_c().to420(FLAT))[0][0][1] == _c().to444(*_c().to420(FLAT))[0][1][1])[1]),
    ('perf_200k', lambda: _under(lambda: _c().to444(*_c().to420(FLAT)), 0.3)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
