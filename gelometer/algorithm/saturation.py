"""Estimating the part of a band lost where the image is saturated."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.optimize import least_squares

# Below this share of the band's height, too little of it is left to rely on.
ROUGH = 0.45
MAX_GAIN = 4.0        # an estimate this many times the measured height is refused


@dataclass
class Restored:
    rows: tuple           # first and last saturated row
    ceiling: float        # measured height
    height: float         # estimated height

    @property
    def rough(self): return self.ceiling/self.height < ROUGH


def split_gaussian(p, x):
    """A Gaussian with its own width on each side. Bands on a gel tail, so one
    width for both sides underestimates them."""
    height, center, above, below = p
    return height*np.exp(-0.5*((x-center)/np.where(x < center, above, below))**2)


def saturated_runs(share, least=0.1, touched=0.02, rows=3):
    """Runs of saturated rows as (first, last).

    share   the part of the lane's width at the limit, per row
    A run needs `rows` rows with at least `least` of the width at the limit. It
    extends over neighbors with `touched` of it, whose average is also too low.
    """
    at = np.flatnonzero(share >= touched)
    if not len(at): return []
    runs = np.split(at, np.flatnonzero(np.diff(at) > 3)+1)
    return [(int(r[0]), int(r[-1])) for r in runs if (share[r] >= least).sum() >= rows]


def restore(net, run, reach):
    """Fit the unsaturated sides of a band and return the profile with its
    saturated rows replaced, and a Restored; None if the sides do not
    determine the band.

    net     background-subtracted profile, bands positive
    reach   most points used on each side
    """
    lo, hi = run
    ceiling = float(net[lo:hi+1].max())
    a, b = _edge(net, lo, -1, reach, ceiling), _edge(net, hi, 1, reach, ceiling)
    if ceiling <= 0 or lo-a < 4 or b-hi < 4: return None
    x = np.arange(a, b+1, dtype=float)
    y, full = net[a:b+1], (np.arange(a, b+1) >= lo) & (np.arange(a, b+1) <= hi)

    def miss(p):
        d = split_gaussian(p, x)-y
        # In saturated rows the band is at least as high as measured.
        return np.where(full, np.minimum(d, 0), d)

    wide = max((hi-lo)/2, 2.0)
    top = ceiling*MAX_GAIN
    fit = least_squares(
        miss, [1.2*ceiling, (lo+hi)/2, wide, wide], loss='soft_l1',
        f_scale=0.01*ceiling, x_scale=[ceiling, wide, wide, wide],
        bounds=([0.9*ceiling, lo-1, 0.5, 0.5], [top, hi+1, 4*reach, 4*reach]))
    if not fit.success or fit.x[0] > 0.98*top: return None
    out = net.copy()
    out[lo:hi+1] = np.maximum(net[lo:hi+1], split_gaussian(fit.x, x)[full])
    return out, Restored((lo, hi), ceiling, float(out[lo:hi+1].max()))


def _edge(net, start, step, reach, ceiling):
    """The last row of a band's side: where it has faded, or meets another."""
    i = low = start
    for _ in range(reach):
        if not 0 <= i+step < len(net): break
        i += step
        if net[i] < net[low]: low = i
        elif net[i] > net[low]+0.03*ceiling: return low
        if net[i] < 0.03*ceiling: return i
    return i
