"""Finding the lanes, and the rows of a gel worth analyzing."""
from __future__ import annotations
import numpy as np
from scipy import ndimage as ndi


def analysis_rows(signal, um_per_px):
    """(top, bottom): the rows between the wells and the dye front.

    Wells show as strong variation from column to column that begins near the
    top of the image and continues for several millimeters. A row of bands
    varies as much but is short. The front is dark across nearly the whole
    width, unlike any band.
    """
    h, w = signal.shape
    mm = 1000.0/um_per_px
    middle = signal[:, w//8:w-w//8]
    rough = np.abs(middle-ndi.uniform_filter1d(middle, max(3, w//10), axis=1))
    rough = ndi.uniform_filter1d(rough.mean(axis=1), 9)
    calm = np.percentile(rough[h//4:3*h//4], 20)
    # Join gaps of up to 1 mm within the wells, then drop anything band-like.
    high = ndi.binary_closing(rough > 3*calm+1, np.ones(max(3, int(mm))))
    label, n = ndi.label(high)
    top = 0
    for i in range(1, n+1):
        at = np.flatnonzero(label == i)
        if at[0] < 0.2*h and len(at) >= 3*mm and at[-1] < 0.4*h: top = at[-1]+12
    # The lightest fifth of a row darkens only if nearly the whole row does.
    level = np.percentile(middle, 20, axis=1)
    base = np.median(level[h//4:3*h//4])
    lower = np.flatnonzero(level[h//2:] > base+15)
    bottom = h//2+lower[0]-12 if len(lower) else h
    return (int(top), int(bottom)) if bottom-top > h//4 else (0, h)


def detect_lanes(signal, top, bottom, um_per_px, min_mm=2.0, fraction=0.7):
    """Lanes as (x0, x1), left to right, from the bands they contain.

    Each column is scored by its strongest band after removing the background
    down the lane. Lanes are runs of high score; `fraction` of each run about
    its center is returned, which leaves out the curved band ends.
    """
    mm = 1000.0/um_per_px
    top, bottom = int(top), int(bottom)
    part = ndi.median_filter(signal[top:bottom, ::2], (5, 5))
    size = int(3*mm) | 1
    # A band is wide: smoothing along rows suppresses specks and gel edges.
    part = ndi.uniform_filter1d(part, max(3, int(0.6*mm)), axis=1)
    part = part-ndi.percentile_filter(part[::4], 25, size=(size//4 | 1, 1)
                                      ).repeat(4, axis=0)[:len(part)]
    strength = np.repeat(np.percentile(part, 98.5, axis=0), 2)[:signal.shape[1]]
    floor = np.percentile(strength, 20)
    peak = np.percentile(strength, 97)-floor
    if peak < 3.0: return []
    # A fixed ceiling, so that very dark lanes do not hide a pale ladder.
    on = strength-floor > np.clip(0.12*peak, 2.0, 7.0)
    label, n = ndi.label(on)
    out = []
    for i in range(1, n+1):
        at = np.flatnonzero(label == i)
        for a, b in _split(strength, at[0], at[-1]+1, mm):
            if b-a >= min_mm*mm: out.append((a, b))
    keep = []
    for a, b in out:
        half = fraction*(b-a)/2
        keep.append(((a+b)/2-half, (a+b)/2+half))
    return keep


def _split(strength, a, b, mm):
    """Divide a run of columns where neighboring lanes touch, at minima well
    below the lanes on both sides."""
    s = ndi.gaussian_filter1d(strength[a:b], 0.25*mm)
    edge = int(1.5*mm)
    if len(s) < 2*edge+3: return [(a, b)]
    for i in np.argsort(s[edge:-edge])+edge:
        if s[i] < 0.75*min(s[:i].max(), s[i:].max()):
            return _split(strength, a, a+i, mm)+_split(strength, a+i, b, mm)
        break
    return [(a, b)]
