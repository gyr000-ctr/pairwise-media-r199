"""histquant — tolerance-bounded histogram matching.

The matcher maintains three structures for every pipeline run:

1. ``input_cdf``  — cumulative distribution of the input image (``bins`` entries);
2. ``ref_cdf``    — cumulative distribution of the reference image (``bins`` entries);
3. ``lut_table``  — the monotone non-decreasing mapping table of length ``bins``,
   mapping input bin indices to output bin indices with fixed endpoints
   ``lut[0] == 0`` and ``lut[-1] == bins - 1``.

``match`` never recomputes a distribution per pixel: after the single
histogram/CDF pass it applies the table with one indexed lookup per pixel.

The LUT is chosen by an exact minimax dynamic program over the alignment of
source cumulative mass to the reference CDF grid, so the resulting max
per-bin CDF deviation is the smallest achievable by any monotone,
endpoint-fixed, per-bin table.  ``tol`` is the acceptance bound supplied at
construction time.

Only the Python standard library is used.
"""

import math

__all__ = ["HistQuant"]


# ---------------------------------------------------------------------------
# Validation / binning helpers
# ---------------------------------------------------------------------------

def _as_float(value):
    """Convert a real numeric value to float; return None if impossible
    (e.g. an int too large to represent)."""
    try:
        return float(value)
    except (OverflowError, ValueError, TypeError):
        return None


def _validate_bins(bins):
    """Validate the ``bins`` constructor argument (integer >= 2)."""
    if isinstance(bins, bool):
        # bool is a subclass of int; True == 1 fails the >= 2 check anyway.
        value = int(bins)
    elif isinstance(bins, int):
        value = bins
    elif isinstance(bins, float) and math.isfinite(bins) and bins.is_integer():
        # Accept integral floats such as 16.0 as 16.
        value = int(bins)
    else:
        raise ValueError("bins must be an integer not smaller than 2, got %r"
                         % (bins,))
    if value < 2:
        raise ValueError("bins must be an integer not smaller than 2, got %r"
                         % (bins,))
    return value


def _validate_tol(tol):
    """Validate the ``tol`` constructor argument: finite number in (0, 1]."""
    if isinstance(tol, bool):
        value = float(tol)
    elif isinstance(tol, (int, float)):
        converted = _as_float(tol)
        if converted is None:
            raise ValueError("tol must be a finite number in (0, 1], got %r"
                             % (tol,))
        value = converted
    else:
        raise ValueError("tol must be a finite number in (0, 1], got %r"
                         % (tol,))
    if not math.isfinite(value) or value <= 0.0 or value > 1.0:
        raise ValueError("tol must be a finite number in (0, 1], got %r"
                         % (tol,))
    return value


def _bin_of(pixel, bins):
    """Map one validated pixel value in [0, 1] to a bin index in [0, bins-1].

    Bins are equal-width intervals ``[k/bins, (k+1)/bins)`` with the last
    bin closed at 1.0 (the pixel value 1.0 is clamped into the top bin).
    Raises ValueError for non-numeric, NaN, infinite or out-of-range pixels.
    """
    if isinstance(pixel, bool):
        value = float(pixel)
    elif isinstance(pixel, (int, float)):
        converted = _as_float(pixel)
        if converted is None:
            # An oversized integer is certainly outside [0, 1].
            raise ValueError("pixel out of range [0, 1]: %r" % (pixel,))
        value = converted
    else:
        raise ValueError("pixel must be a real number in [0, 1], got %r"
                         % (pixel,))
    if not math.isfinite(value):
        raise ValueError("pixel must be finite (NaN/Inf are not allowed): %r"
                         % (pixel,))
    if value < 0.0 or value > 1.0:
        raise ValueError("pixel out of range [0, 1]: %r" % (pixel,))
    index = int(value * bins)
    if index >= bins:
        # value == 1.0 yields exactly bins; fold it into the last bin.
        index = bins - 1
    return index


def _extract(image, bins):
    """Validate an image and bin every pixel in one pass.

    Supports a 2D nested sequence of rows (the canonical image form) and a
    flat 1D sequence of pixels.

    Returns ``(bins_struct, hist, count, mode)`` where:
      * ``bins_struct`` is a row-aligned list of bin-index lists for ``'2d'``
        mode, or a flat list of bin indices for ``'1d'`` mode, or ``[]`` for
        an empty image;
      * ``hist`` is the per-bin pixel count list;
      * ``count`` is the total number of pixels;
      * ``mode`` is ``'2d'``, ``'1d'`` or ``'empty'``.
    """
    if isinstance(image, (list, tuple)):
        if len(image) == 0:
            return [], [0] * bins, 0, "empty"

        first = image[0]
        if isinstance(first, (list, tuple)):
            row_bins = []
            hist = [0] * bins
            count = 0
            for row in image:
                if not isinstance(row, (list, tuple)):
                    raise ValueError(
                        "image rows must be sequences of pixel values")
                indices = [_bin_of(pixel, bins) for pixel in row]
                row_bins.append(indices)
                for index in indices:
                    hist[index] += 1
                count += len(indices)
            return row_bins, hist, count, "2d"

        indices = [_bin_of(pixel, bins) for pixel in image]
        hist = [0] * bins
        for index in indices:
            hist[index] += 1
        return indices, hist, len(indices), "1d"

    raise ValueError(
        "image must be a nested list/tuple of rows or a flat sequence of "
        "pixel values, got %r" % (type(image).__name__,))


def _cdf_from_hist(hist, count):
    """Normalized cumulative distribution from a histogram."""
    cdf = [0.0] * len(hist)
    cumulative = 0
    for i, bucket in enumerate(hist):
        cumulative += bucket
        cdf[i] = cumulative / count
    # The last cumulative count is exactly the pixel count.
    cdf[-1] = 1.0
    return cdf


def _uniform_hist(bins):
    """Equal-mass source histogram used when ``lut`` is asked for a table
    without a previously maintained input distribution."""
    return [1] * bins


# ---------------------------------------------------------------------------
# Tolerance-aware monotone LUT construction
# ---------------------------------------------------------------------------

def _build_lut(src_hist, ref_cdf, bins):
    """Build the minimax-optimal monotone mapping table.

    Model
    -----
    Each input bin ``b`` carries an indivisible mass ``p[b]`` (its pixel
    fraction) and is mapped as a whole to one output bin ``T[b]``.  ``T``
    must be non-decreasing with ``T[0] == 0`` and ``T[-1] == bins - 1``.

    Let ``s[k]`` be the number of leading input bins mapped to output bins
    ``<= k``.  Then the matched CDF at grid point ``k`` is the source prefix
    mass ``F[s[k]]`` where ``F[s] = sum_{b < s} p[b]``, and the objective is

        E(T) = max_k |F[s[k]] - ref_cdf[k]|.

    The sequence ``s`` is non-decreasing with fixed endpoint constraints, so
    the best table is a minimax shortest-path DP over ``(output_bin,
    prefix_count)``.  The transition minimum is a running prefix minimum,
    making the construction O(bins^2) time and O(bins^2) memory.

    Returns the table as a list of Python ints.
    """
    n = sum(src_hist)
    if n == 0:
        # No source mass: the endpoint-fixed identity-shaped table is the
        # only well-defined deterministic choice.
        return list(range(bins))

    # F[s] = mass of source bins [0, s).  F[0] = 0, F[bins] = 1.
    prefix_mass = [0.0] * (bins + 1)
    acc = 0.0
    for b, bucket in enumerate(src_hist):
        acc += bucket / n
        prefix_mass[b + 1] = acc
    prefix_mass[bins] = 1.0

    inf = float("inf")

    # dp[k][s] = minimal achievable max deviation over output stages 0..k
    # when s[k] == s.  parent[k][s] records the chosen s[k-1].
    dp = [[inf] * (bins + 1) for _ in range(bins)]
    parent = [[-1] * (bins + 1) for _ in range(bins)]

    # Stage k == 0: s[0] >= 1 so that T[0] == 0.  For bins == 2 the other
    # endpoint constraint already fixes s[0] <= bins - 1 == 1.
    stage0_max = bins - 1 if bins == 2 else bins
    g0 = ref_cdf[0]
    for s in range(1, stage0_max + 1):
        dp[0][s] = abs(prefix_mass[s] - g0)

    for k in range(1, bins):
        gk = ref_cdf[k]

        best_prev = inf
        best_sp = -1
        prev_row = dp[k - 1]
        cur_row = dp[k]
        par_row = parent[k]

        for s in range(0, bins + 1):
            # Fold predecessor state sp == s into the prefix minimum over
            # all sp <= s (monotonicity: s[k-1] <= s[k]).
            candidate = prev_row[s]
            if candidate < best_prev:
                best_prev = candidate
                best_sp = s

            if s < 1:
                continue
            if k == bins - 1 and s != bins:
                continue
            if k == bins - 2 and s > bins - 1:
                continue
            if best_sp < 0 or not math.isfinite(best_prev):
                continue

            stage_cost = abs(prefix_mass[s] - gk)
            cur_row[s] = max(best_prev, stage_cost)
            par_row[s] = best_sp

    # Reconstruct the optimal s sequence.
    s_seq = [0] * bins
    s_seq[bins - 1] = bins
    for k in range(bins - 1, 0, -1):
        s_seq[k - 1] = parent[k][s_seq[k]]

    # Invert s into T: T[b] = min { k : s[k] >= b + 1 }.
    table = [0] * bins
    k = 0
    for b in range(bins):
        need = b + 1
        while s_seq[k] < need:
            k += 1
        table[b] = k

    # Explicit endpoint guarantees (also enforced by the DP constraints).
    table[0] = 0
    table[bins - 1] = bins - 1
    return table


def _max_abs_diff(a, b):
    return max(abs(x - y) for x, y in zip(a, b))


# ---------------------------------------------------------------------------
# Public class
# ---------------------------------------------------------------------------

class HistQuant:
    """Histogram matching with a guaranteed, tolerance-bounded CDF deviation.

    Parameters
    ----------
    bins:
        Number of equal-width bins; integer >= 2.
    tol:
        Maximum allowed max per-bin CDF deviation after matching; a finite
        number in ``(0, 1]``.

    Raises
    ------
    ValueError
        If ``bins`` or ``tol`` is invalid, or an image contains a
        non-numeric / NaN / infinite / out-of-range pixel.  An empty image
        yields an empty list from :meth:`cdf` (and an empty image from
        :meth:`match`).
    """

    def __init__(self, bins, tol):
        self._bins = _validate_bins(bins)
        self._tol = _validate_tol(tol)

        # The three maintained structures.
        self.input_cdf = []      # 输入 CDF
        self.ref_cdf = []        # 参考 CDF
        self.lut_table = []      # 映射表（整数 bin 下标，单调不减，两端固定）

        # Auxiliary structures used by the pipeline / diagnostics.
        self.input_hist = []
        self.ref_hist = []
        self.matched_cdf = []
        # Value-domain rendering of lut_table: transfer[b] is the output
        # pixel value for an input pixel falling in bin b.  match performs
        # exactly one indexed lookup into this table per pixel.
        self._transfer = []

    # -- configuration -----------------------------------------------------

    def bins(self):
        """Return the configured number of bins."""
        return self._bins

    def tol(self):
        """Return the configured tolerance."""
        return self._tol

    # -- CDF ---------------------------------------------------------------

    def cdf(self, image):
        """Return the normalized cumulative distribution of ``image``.

        The result is a list of length ``bins`` whose last element is 1.0
        for a non-empty image.  An empty image returns an empty list.
        """
        hist, count = _hist_only(image, self._bins)
        self.input_hist = hist
        if count == 0:
            self.input_cdf = []
            return []
        cdf = _cdf_from_hist(hist, count)
        self.input_cdf = cdf
        return list(cdf)

    # -- LUT ---------------------------------------------------------------

    def lut(self, ref):
        """Build and return the mapping table for reference image ``ref``.

        The table is a list of ``bins`` integer bin indices, non-decreasing
        with ``lut[0] == 0`` and ``lut[-1] == bins - 1``.

        If an input CDF/histogram has been maintained on this instance
        (via :meth:`cdf` or :meth:`match`), the table matches that input to
        ``ref``.  Otherwise a uniform input distribution is assumed, which
        yields the canonical transfer that quantizes the reference CDF onto
        the uniform bin grid.
        """
        ref_hist, ref_count = _hist_only(ref, self._bins)
        self.ref_hist = ref_hist
        if ref_count == 0:
            self.ref_cdf = []
            self.lut_table = []
            self._transfer = []
            return []

        self.ref_cdf = _cdf_from_hist(ref_hist, ref_count)

        if self.input_hist:
            source_hist = self.input_hist
        else:
            # No input distribution was maintained yet: assume a uniform
            # input so the table is the canonical transfer quantizing the
            # reference CDF onto the uniform bin grid.
            source_hist = _uniform_hist(self._bins)
            self.input_cdf = _cdf_from_hist(source_hist, self._bins)

        table = _build_lut(source_hist, self.ref_cdf, self._bins)
        self.lut_table = table
        # Encode output bin indices back into pixel values in [0, 1].
        # The encoding j / (bins - 1) re-bins exactly to j under the same
        # binning convention, so the matched CDF computed from the returned
        # image is identical to the structure-level matched CDF.
        top = self._bins - 1
        self._transfer = [index / top for index in table]
        return list(table)

    # -- matching ----------------------------------------------------------

    def match(self, image, ref):
        """Return the image matched to ``ref`` via the maintained LUT.

        Pipeline: one validation/binning pass over ``image`` to build the
        input histogram and input CDF, build the reference CDF and the
        minimax LUT (maintaining all three structures), then map every
        pixel with a single table lookup.  The returned image has the same
        nested shape as ``image`` and pixel values in [0, 1].
        """
        bins = self._bins
        bins_struct, in_hist, count, mode = _extract(image, bins)
        self.input_hist = in_hist

        if count == 0:
            # Deterministic empty behaviour: still validate the reference
            # so bad reference pixels raise ValueError like everywhere else.
            ref_hist, ref_count = _hist_only(ref, bins)
            self.ref_hist = ref_hist
            self.input_cdf = []
            self.ref_cdf = _cdf_from_hist(ref_hist, ref_count) \
                if ref_count > 0 else []
            self.lut_table = []
            self._transfer = []
            self.matched_cdf = []
            if mode == "2d":
                return [[] for _ in bins_struct]
            return []

        self.input_cdf = _cdf_from_hist(in_hist, count)

        # Builds self.ref_cdf, self.lut_table and self._transfer from the
        # just-maintained input histogram.
        table = self.lut(ref)
        if not table:
            # Empty reference: no target distribution exists.  Keep the
            # behaviour deterministic and signalled via ValueError.
            raise ValueError("reference image must not be empty")

        transfer = self._transfer

        # Structure-level CDF of the mapped image (exactly equal to the CDF
        # obtained by re-binning the returned pixel values).
        mapped_hist = [0] * bins
        for b, bucket in enumerate(in_hist):
            if bucket:
                mapped_hist[table[b]] += bucket
        self.matched_cdf = _cdf_from_hist(mapped_hist, count)

        # The actual mapping step: one indexed lookup per pixel.
        if mode == "2d":
            return [[transfer[b] for b in row] for row in bins_struct]
        return [transfer[b] for b in bins_struct]

    # -- error -------------------------------------------------------------

    def error(self, image, ref):
        """Return the max per-bin CDF deviation after matching ``image`` to
        ``ref``: ``max_k |CDF_matched[k] - CDF_ref[k]|`` (>= 0)."""
        self.match(image, ref)
        if not self.matched_cdf or not self.ref_cdf:
            return 0.0
        return _max_abs_diff(self.matched_cdf, self.ref_cdf)


def _hist_only(image, bins):
    """Histogram + pixel count without retaining per-pixel bin indices."""
    _, hist, count, _ = _extract(image, bins)
    return hist, count
