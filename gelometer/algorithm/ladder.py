"""Finding the marker bands of a ladder and assigning their weights.

A stained ladder shows dark bands. On a stain-free image an unlabeled ladder
instead leaves bands slightly lighter than the gel, a fraction of a percent of
the intensity range and often weaker than dust. Height alone cannot separate
such bands from artifacts, so candidates are chosen by height and spacing
together: the distance per unit of log10(kDa) changes gradually down a gel, and
is smallest near the wells, where large proteins are compressed.
"""
from __future__ import annotations
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.signal import find_peaks
from .profiles import odd


# Expected change in log spacing (distance per decade) from one interval to the
# next, at the top and bottom of a ladder. Gels differ, so this is only a mild
# preference; without it, an artifact above a weak top marker can replace it.
TOP_CHANGE, BOTTOM_CHANGE = 0.3, -0.2


def band_height(profile, dx, trend_mm=4.0):
    """The profile less its slowly varying part, lightly smoothed."""
    trend = median_filter(profile, odd(trend_mm/dx), mode='nearest')
    return gaussian_filter1d(profile, 0.13/dx)-trend


def find_candidates(height, dx, most=24, gap_mm=0.8):
    """The most prominent peaks: (positions with sub-pixel precision, heights)."""
    pk, props = find_peaks(height, prominence=1e-6, distance=max(1, int(gap_mm/dx)),
                           wlen=odd(6.0/dx))
    keep = np.sort(np.argsort(props['prominences'])[-most:])
    pk, prom = pk[keep], props['prominences'][keep]
    a, b, c = height[pk-1], height[pk], height[pk+1]
    curve = a-2*b+c
    offset = np.where(curve < 0, 0.5*(a-c)/np.where(curve < 0, curve, -1), 0)
    return pk+np.clip(offset, -0.5, 0.5), prom


def assign_weights(pos, prom, kda, dx, min_gap_mm=1.2, smoothness=4.0):
    """Choose one candidate per marker, top to bottom.

    Maximizes the summed log-prominence less `smoothness` times the squared
    departure of each change in log spacing from the expected one, by dynamic
    programming over pairs of consecutive candidates. Returns the indices of
    the chosen candidates and the score, or (None, -inf).
    """
    n, m = len(pos), len(kda)
    if n < m or m < 2: return None, -np.inf
    # Heights count relative to the typical strong band and saturate there, so
    # one very dark speck cannot outweigh a regular series.
    ref = np.sort(prom)[-m]
    gain = np.clip(np.log(np.maximum(prom, 1e-9)/ref), -4, 0.7)
    steps = np.log10(kda[:-1])-np.log10(kda[1:])
    gap = (pos[None, :]-pos[:, None])*dx
    allowed = gap >= min_gap_mm
    spacing = np.log(np.where(allowed, gap, 1.0))      # [a, b]: from a to b
    score = np.where(allowed, gain[:, None]+gain[None, :], -np.inf)
    expected = np.linspace(TOP_CHANGE, BOTTOM_CHANGE, max(m-2, 1))
    back = []
    for i in range(1, m-1):
        # change[a, b, c]: log of (interval b-c) over (interval a-b), per decade
        change = ((spacing[None, :, :]-np.log(steps[i]))
                  - (spacing[:, :, None]-np.log(steps[i-1])))
        total = score[:, :, None]-smoothness*(change-expected[i-1])**2
        total = np.where(allowed[None, :, :], total, -np.inf)
        back.append(np.argmax(total, axis=0))
        score = np.max(total, axis=0)+gain[None, :]
    if not np.isfinite(score).any(): return None, -np.inf
    a, b = np.unravel_index(np.argmax(score), score.shape)
    best, path = float(score[a, b]), [b, a]
    for step in back[::-1]:
        path.append(step[path[-1], path[-2]])
    return np.array(path[::-1]), best/m


def detect_markers(profile, dx, kda, trend_mm=4.0, min_gap_mm=1.2, most=24,
                   smoothness=4.0):
    """Marker positions (points from the start of the profile) for each weight
    in `kda`, and a score near 0 for a clear ladder, or (None, -inf)."""
    kda = np.asarray(sorted(kda, reverse=True), float)
    pos, prom = find_candidates(band_height(profile, dx, trend_mm), dx, most)
    chosen, score = assign_weights(pos, prom, kda, dx, min_gap_mm, smoothness)
    return (None, score) if chosen is None else (pos[chosen], score)
