"""Integrating the bands between molecular-weight boundaries."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.integrate import trapezoid
from scipy.signal import savgol_filter


@dataclass
class Bands:
    bounds: list          # boundary distances, mm, after refinement
    areas: np.ndarray     # signal x mm, one per species
    percent: np.ndarray   # of the summed areas; NaN if nothing was found
    peaks: list           # (distance, height) or None, one per species


def integrate_bands(dist, sig, bounds, refine_mm=1.0, max_n=None, smooth=15):
    """Integrate `sig` over distance between consecutive boundaries.

    bounds   starting boundary distances, one more than there are species, from
             the lower edge of the lightest species (furthest down the gel) up.
             Each moves to the signal's minimum within `refine_mm`.
    max_n    species beyond this many are not present in the lane and are 0
    """
    smoothed = sig
    if len(sig) >= smooth > 3: smoothed = savgol_filter(sig, smooth | 1, 3)
    moved = []
    for b in bounds:
        near = np.flatnonzero(np.abs(dist-b) <= refine_mm)
        moved.append(float(dist[near][np.argmin(smoothed[near])])
                     if len(near) else float(b))
    n = len(bounds)-1
    areas, peaks = np.zeros(n), [None]*n
    for j in range(min(n, n if max_n is None else max_n)):
        lo, hi = sorted((moved[j], moved[j+1]))
        at = np.flatnonzero((dist >= lo) & (dist <= hi))
        if len(at) < 2: continue
        areas[j] = max(trapezoid(sig[at], dist[at]), 0.0)
        top = at[np.argmax(smoothed[at])]
        peaks[j] = (float(dist[top]), float(smoothed[top]))
    total = areas.sum()
    percent = 100*areas/total if total > 0 else np.full(n, np.nan)
    return Bands(moved, areas, percent, peaks)
