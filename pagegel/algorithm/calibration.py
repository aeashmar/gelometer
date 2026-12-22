"""Molecular weight as a function of migration distance."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Callable
import numpy as np
from scipy.interpolate import PchipInterpolator

DEGREE = {'linear': 1, 'quadratic': 2, 'cubic': 3}


@dataclass
class Calibration:
    d: np.ndarray                 # marker distances, mm, increasing
    kda: np.ndarray
    method: str
    log_mw: Callable              # distance -> log10(kDa)
    r2: float
    monotonic: bool               # weight falls everywhere between the markers

    def mw(self, d): return 10.0**self.log_mw(np.asarray(d, float))

    def deviation_pct(self):
        return 100*(self.mw(self.d)/self.kda-1)

    def distance(self, kda):
        """Distance of a weight, within the range the markers cover."""
        grid = np.linspace(self.d[0], self.d[-1], 5000)
        return np.interp(np.log10(kda), self.log_mw(grid)[::-1], grid[::-1])


def fit_calibration(d, kda, method='cubic'):
    """Fit log10(kDa) against distance: a polynomial, or 'pchip', which passes
    through every marker."""
    d, kda = np.asarray(d, float), np.asarray(kda, float)
    order = np.argsort(d)
    d, kda = d[order], kda[order]
    if len(d) < 2 or np.any(np.diff(d) <= 0):
        raise ValueError('calibration needs at least two markers at '
                         'different distances')
    if np.any(kda <= 0) or np.any(np.diff(kda) >= 0):
        raise ValueError('marker weights must decrease from the top of the gel '
                         'to the bottom')
    y = np.log10(kda)
    if method == 'pchip':
        f = PchipInterpolator(d, y, extrapolate=True)
    elif method in DEGREE:
        if len(d) <= DEGREE[method]:
            raise ValueError('a %s calibration needs at least %d markers'
                             % (method, DEGREE[method]+1))
        f = np.poly1d(np.polyfit(d, y, DEGREE[method]))
    else:
        raise ValueError('unknown calibration %r' % method)
    r2 = 1-np.sum((y-f(d))**2)/np.sum((y-y.mean())**2)
    fine = f(np.linspace(d[0], d[-1], 2000))
    return Calibration(d, kda, method, f, float(r2), bool(np.all(np.diff(fine) < 0)))
