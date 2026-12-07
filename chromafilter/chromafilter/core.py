"""ChromaFilter — 4:2:0 chroma subsampling with a pre-filtering Gaussian.

Pipeline
--------
1. The constructor validates ``w`` and ``h``: they must be integers not
   smaller than 4 and even (otherwise ``ValueError``).
2. :meth:`kernel` returns the normalized 3x3 Gaussian kernel.  It is the
   outer product of the separable 1-D binomial weights ``(1/4, 1/2, 1/4)``
   (the classic ``[1, 2, 1] / 4`` 3-tap Gaussian).  The convolution is
   executed as two separable passes — horizontal first, then vertical —
   with replicate (edge-clamp) border extension.
3. :meth:`to420` converts RGB (components in ``[0, 1]``) into a reversible
   YUV-like space::

       Y = (R + G + B) / 3
       U = R - G
       V = B - G

   Y stays at full resolution.  Each chroma plane is produced by applying
   the separable 3x3 Gaussian to the full-resolution plane and then taking
   the plain average of every aligned 2x2 block (``chroma_size`` is
   ``(w // 2, h // 2)``).  Flat regions are preserved exactly.
4. :meth:`to444` upsamples U/V with nearest-neighbour replication (each
   chroma sample fills its 2x2 block) and applies the exact inverse::

       G = Y - (U + V) / 3
       R = G + U
       B = G + V

Only the Python standard library is used.  The hot path works on flat
``list[float]`` planes with a single separable convolution per chroma
plane (never a per-pixel recomputed 3x3 kernel), so a 200k-pixel round
trip stays well inside the 300 ms budget.
"""

import math

__all__ = ["ChromaFilter"]

#: Separable 1-D 3-tap Gaussian weights: [1, 2, 1] normalized by 4.
K1D = (0.25, 0.5, 0.25)
_QUARTER = 0.25
_THIRD = 1.0 / 3.0


def _build_kernel():
    """Return the normalized 3x3 Gaussian (outer product of :data:`K1D`)."""
    return [[K1D[row] * K1D[col] for col in range(3)] for row in range(3)]


class ChromaFilter:
    """Validate dimensions, pre-filter chroma with a separable Gaussian and
    subsample/upsample with the 2x2 block average + nearest-neighbour rules."""

    def __init__(self, w, h):
        for name, value in (("w", w), ("h", h)):
            # bool is an int subclass but True/False can never be valid dims;
            # reject it explicitly so the error is unambiguously ValueError.
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(
                    f"{name} must be an even integer >= 4, got {value!r}"
                )
            if value < 4 or (value & 1):
                raise ValueError(
                    f"{name} must be an even integer >= 4, got {value!r}"
                )
        self.w = w
        self.h = h
        self.chroma_w = w // 2
        self.chroma_h = h // 2
        # The two structural pieces maintained by this filter:
        #   1) the separable 3x3 Gaussian (1-D taps + assembled 2-D kernel);
        #   2) the chroma planes produced by :meth:`to420` (self._u_plane /
        #      self._v_plane, also returned as the u/v nested planes).
        self._k1d = K1D
        self._kernel = _build_kernel()
        self._u_plane = None
        self._v_plane = None

    # ------------------------------------------------------------------ api
    def kernel(self):
        """Return a fresh copy of the normalized 3x3 Gaussian kernel."""
        return [row[:] for row in self._kernel]

    def chroma_size(self):
        """Return ``(chroma_width, chroma_height)`` = ``(w // 2, h // 2)``."""
        return (self.chroma_w, self.chroma_h)

    def to420(self, rgb):
        """Convert an ``h`` x ``w`` RGB image (list of rows of 3-component
        pixels with values in ``[0, 1]``) into ``(y, u, v)``.

        ``y`` is an ``h`` x ``w`` nested list of floats; ``u`` and ``v`` are
        ``chroma_h`` x ``chroma_w`` nested lists produced by the separable
        3x3 Gaussian followed by 2x2 block averaging (replicate borders).
        """
        y_flat, u_flat, v_flat = self._read_rgb(rgb)

        u, v = self._chroma_planes(u_flat, v_flat)

        w = self.w
        y = [y_flat[r * w:(r + 1) * w] for r in range(self.h)]

        # Maintain the chroma-plane structure as the last produced planes.
        self._u_plane = u
        self._v_plane = v
        return y, u, v

    def to444(self, y, u, v):
        """Reconstruct an ``h`` x ``w`` RGB image from full-res ``y`` and
        half-res ``u``/``v`` planes.  Chroma is upsampled by nearest-neighbour
        replication (chroma sample ``(i, j)`` covers rows ``2i, 2i+1`` and
        columns ``2j, 2j+1``).
        """
        self._check_planes(y, u, v)

        h, w = self.h, self.w
        third = _THIRD
        rgb = []
        try:
            for r in range(h):
                y_row = y[r]
                u_row = u[r >> 1]
                v_row = v[r >> 1]
                row = []
                append = row.append
                for c in range(w):
                    yy = y_row[c]
                    uu = u_row[c >> 1]
                    vv = v_row[c >> 1]
                    green = yy - (uu + vv) * third
                    # One finite check on the derived luma catches NaN/Inf in
                    # any of the three input planes (all feed ``green``).
                    if not math.isfinite(green):
                        raise ValueError("YUV planes must contain finite numbers")
                    append((green + uu, green, green + vv))
                rgb.append(row)
        except ValueError:
            raise
        except TypeError as exc:
            raise ValueError("YUV planes contain non-numeric data") from exc
        return rgb

    # ------------------------------------------------------------- internals
    def _read_rgb(self, rgb):
        """Validate the RGB structure/values and extract flat Y/U/V planes.

        The hot loop is deliberately lean: structural indexing errors and
        non-numeric components surface as ``TypeError``/``IndexError`` and
        are translated to :class:`ValueError`.  The ``[0, 1]`` chained
        comparison also rejects NaN (every NaN comparison is false) and
        out-of-range/inf values.
        """
        h, w = self.h, self.w
        if isinstance(rgb, (str, bytes)) or not isinstance(rgb, (list, tuple)):
            raise ValueError(
                "rgb must be a list of H rows, each a sequence of 3 components"
            )
        if len(rgb) != h:
            raise ValueError(f"rgb has {len(rgb)} rows but filter expects h={h}")

        n = h * w
        y_flat = [0.0] * n
        u_flat = [0.0] * n
        v_flat = [0.0] * n
        inv3 = _THIRD

        try:
            for r in range(h):
                row = rgb[r]
                if len(row) != w:
                    raise ValueError(
                        f"row {r} has {len(row)} pixels but filter expects w={w}"
                    )
                base = r * w
                for c in range(w):
                    pixel = row[c]
                    red = pixel[0]
                    green = pixel[1]
                    blue = pixel[2]
                    if not (0.0 <= red <= 1.0
                            and 0.0 <= green <= 1.0
                            and 0.0 <= blue <= 1.0):
                        # NaN fails the ordering comparisons; out-of-range and
                        # inf fail the bounds.  Either way -> ValueError.
                        raise ValueError(
                            f"pixel ({r}, {c}) component is NaN or outside [0, 1]"
                        )
                    idx = base + c
                    y_flat[idx] = (red + green + blue) * inv3
                    u_flat[idx] = red - green
                    v_flat[idx] = blue - green
        except ValueError:
            raise
        except (TypeError, IndexError, KeyError) as exc:
            raise ValueError("rgb has malformed pixels or non-numeric components") from exc

        return y_flat, u_flat, v_flat

    def _check_planes(self, y, u, v):
        """Validate container types and shapes for :meth:`to444`."""
        h, w = self.h, self.w
        ch, cw = self.chroma_h, self.chroma_w

        def check(plane, rows, cols, name):
            if isinstance(plane, (str, bytes)) or not isinstance(
                plane, (list, tuple)
            ):
                raise ValueError(f"{name} must be a nested sequence of numbers")
            if len(plane) != rows:
                raise ValueError(
                    f"{name} has {len(plane)} rows but expected {rows}"
                )
            for i, row in enumerate(plane):
                if isinstance(row, (str, bytes)) or not isinstance(
                    row, (list, tuple)
                ):
                    raise ValueError(f"{name} row {i} must be a sequence")
                if len(row) != cols:
                    raise ValueError(
                        f"{name} row {i} has {len(row)} columns but expected {cols}"
                    )

        check(y, h, w, "y")
        check(u, ch, cw, "u")
        check(v, ch, cw, "v")

    def _chroma_planes(self, u_src, v_src):
        """Build the two chroma planes.

        The required math is applied exactly once per chroma plane:

          1. separable 3x3 Gaussian ``[1, 2, 1] / 4``, horizontal pass
             first (jointly for U and V to share the row loops);
          2. vertical pass of the same kernel, fused with the aligned
             2x2 block average (each chroma sample is the mean of the four
             vertically-filtered values in its block).

        All border taps use replicate extension (clamp to the edge pixel).
        Returns nested ``chroma_h`` x ``chroma_w`` ``(u, v)`` planes.
        """
        w, h = self.w, self.h
        cw, ch = self.chroma_w, self.chroma_h
        size = w * h
        tmp_u = [0.0] * size
        tmp_v = [0.0] * size
        q = _QUARTER

        # --- stage 1: horizontal separable pass (both planes) ---------------
        for r in range(h):
            b = r * w
            # Left edge: column -1 replicates column 0 -> (3*edge + next)/4.
            tmp_u[b] = (3.0 * u_src[b] + u_src[b + 1]) * q
            tmp_v[b] = (3.0 * v_src[b] + v_src[b + 1]) * q
            for c in range(1, w - 1):
                i = b + c
                tmp_u[i] = (u_src[i - 1] + 2.0 * u_src[i] + u_src[i + 1]) * q
                tmp_v[i] = (v_src[i - 1] + 2.0 * v_src[i] + v_src[i + 1]) * q
            # Right edge: column w replicates column w-1.
            e = b + w - 1
            tmp_u[e] = (u_src[e - 1] + 3.0 * u_src[e]) * q
            tmp_v[e] = (v_src[e - 1] + 3.0 * v_src[e]) * q

        # --- stage 2: vertical pass + 2x2 block average, fused -------------
        u_plane = [[0.0] * cw for _ in range(ch)]
        v_plane = [[0.0] * cw for _ in range(ch)]
        for i in range(ch):
            r0 = 2 * i
            r1 = r0 + 1
            b0 = r0 * w
            b1 = r1 * w
            # Clamped row bases for the vertical kernel at block rows r0/r1.
            # At the top edge r0 == 0, the upper tap replicates row 0;
            # r0 + 1 == r1 is always a valid row.
            up0 = b0 if r0 == 0 else b0 - w
            down0 = b1
            # At the bottom edge r1 == h - 1, the lower tap replicates r1;
            # otherwise r1 + 1 is the next row.
            up1 = b0
            down1 = b1 if r1 == h - 1 else b1 + w

            u_row = u_plane[i]
            v_row = v_plane[i]
            for j in range(cw):
                c0 = 2 * j
                c1 = c0 + 1

                # Vertical-convolved value at each of the 4 block pixels, U.
                u00 = (tmp_u[up0 + c0] + 2.0 * tmp_u[b0 + c0] + tmp_u[down0 + c0]) * q
                u01 = (tmp_u[up0 + c1] + 2.0 * tmp_u[b0 + c1] + tmp_u[down0 + c1]) * q
                u10 = (tmp_u[up1 + c0] + 2.0 * tmp_u[b1 + c0] + tmp_u[down1 + c0]) * q
                u11 = (tmp_u[up1 + c1] + 2.0 * tmp_u[b1 + c1] + tmp_u[down1 + c1]) * q
                # ... and V.
                v00 = (tmp_v[up0 + c0] + 2.0 * tmp_v[b0 + c0] + tmp_v[down0 + c0]) * q
                v01 = (tmp_v[up0 + c1] + 2.0 * tmp_v[b0 + c1] + tmp_v[down0 + c1]) * q
                v10 = (tmp_v[up1 + c0] + 2.0 * tmp_v[b1 + c0] + tmp_v[down1 + c0]) * q
                v11 = (tmp_v[up1 + c1] + 2.0 * tmp_v[b1 + c1] + tmp_v[down1 + c1]) * q

                # In-block average (equal weights) of the four filtered samples.
                u_row[j] = (u00 + u01 + u10 + u11) * q
                v_row[j] = (v00 + v01 + v10 + v11) * q

        return u_plane, v_plane
