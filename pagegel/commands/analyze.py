"""Calculate the profiles, calibration and band fractions of a session."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional
import numpy as np
from ..algorithm.bands import Bands, integrate_bands
from ..algorithm.calibration import Calibration, fit_calibration
from ..algorithm.profiles import (columns, hampel, lane_profile,
                                  rolling_background, signal_image)
from ..algorithm.saturation import restore, saturated_runs
from ..config import Config
from ..files.tiff import read_gel
from ..utility.data import FULL, Session
from .align import is_dark_on_light, ladder_signal
from .images import gel_image, ladder_image


@dataclass
class LaneResult:
    name: str
    intensity: np.ndarray         # as in the image, 0-255
    signal: np.ndarray            # bands positive, spikes removed
    background: np.ndarray        # zero if it is not subtracted
    net: np.ndarray               # signal less background
    subtracted: bool
    spikes: int
    saturated: int                # rows in which the band reaches the limit
    bands: Optional[Bands] = None
    # Set only where a saturated band was estimated; `bands` then uses it.
    estimated: Optional[np.ndarray] = None    # net, saturated rows replaced
    restored: list = field(default_factory=list)
    measured: Optional[Bands] = None          # bands without the estimate

    def gain_pct(self):
        """Area the estimate adds to the whole lane, percent."""
        if self.estimated is None: return 0.0
        return 100*(self.estimated.sum()/self.net.sum()-1)


@dataclass
class Result:
    session: Session
    dist: np.ndarray              # mm from the top of the analyzed rows
    lanes: list
    ladder: Optional[np.ndarray]  # ladder profile, bands positive
    ladder_intensity: Optional[np.ndarray]    # the same as in its image
    calibration: Optional[Calibration]
    warnings: list = field(default_factory=list)

    def mw(self):
        """Apparent kDa at each distance; NaN outside the markers' range."""
        if self.calibration is None: return np.full(len(self.dist), np.nan)
        c, d = self.calibration, self.dist
        # Allow for the markers lying between rows.
        half = (d[1]-d[0])/2
        inside = (d >= c.d[0]-half) & (d <= c.d[-1]+half)
        return np.where(inside, c.mw(d), np.nan)


def analyze(s, read=read_gel):
    """Analyze a session. Problems that still allow profiles to be calculated
    are returned as warnings rather than raised."""
    cfg = Config.from_dict(s.settings)
    img = gel_image(s, read)
    top, bottom = int(round(max(0, s.top))), int(round(min(img.shape[0], s.bottom)))
    if bottom-top < 20: raise ValueError('the analyzed range is too short')
    if s.um_per_px <= 0: raise ValueError('the pixel size must be positive')
    dx = s.um_per_px/1000
    dist = np.arange(bottom-top)*dx
    warn = []
    cal = _calibrate(s, top, dx, cfg, warn)
    bounds = _bounds(s, cal, warn)
    sig = signal_image(img.pixels, s.dark_bands)
    lanes = [_lane(x, img.pixels, sig, top, bottom, dist, bounds, cfg)
             for x in s.lanes]
    for x in lanes:
        if x.saturated: warn.append(_saturation(x))
    ladder, intensity = _ladder_profile(s, sig, top, bottom, read)
    return Result(s, dist, lanes, ladder, intensity, cal, warn)


def _saturation(x):
    if x.estimated is None:
        return ('%s: a band is saturated, so its area is underestimated and the '
                'other bands\u2019 percentages are too high.' % x.name)
    text = ('%s: a band is saturated. Its peak was estimated from its unsaturated '
            'sides, adding %.1f%% to the lane\u2019s area.' % (x.name, x.gain_pct()))
    if any(r.rough for r in x.restored):
        text += ' Most of its height is missing, so this is only a rough estimate.'
    return text


def _calibrate(s, top, dx, cfg, warn):
    if len(s.markers) < 2:
        warn.append('No calibration: place at least two ladder markers.')
        return None
    marks = sorted(s.markers, key=lambda m: m.y)
    try:
        cal = fit_calibration([(m.y-top)*dx for m in marks],
                              [m.kda for m in marks], cfg.calibration)
    except ValueError as e:
        warn.append('No calibration: %s.' % e)
        return None
    if not cal.monotonic:
        warn.append('The calibration curve is not monotonic between the markers; '
                    'check their positions or choose another curve.')
        return None
    return cal


def _bounds(s, cal, warn):
    """Species boundaries as distances, or None."""
    b = [float(x) for x in s.bounds_kda]
    if cal is None or not s.species: return None
    if len(b) != len(s.species)+1 or np.any(np.diff(b) <= 0):
        warn.append('Species boundaries must increase, with one more boundary '
                    'than there are species.')
        return None
    if b[0] < cal.kda[-1] or b[-1] > cal.kda[0]:
        warn.append('Species boundaries must lie within the ladder, %g-%g kDa.'
                    % (cal.kda[-1], cal.kda[0]))
        return None
    return [float(cal.distance(x)) for x in b]


def _lane(lane, pixels, sig, top, bottom, dist, bounds, cfg):
    dx = dist[1]-dist[0]
    raw = lane_profile(pixels, lane.x0, lane.x1, top, bottom, cfg.average)
    y, n = lane_profile(sig, lane.x0, lane.x1, top, bottom, cfg.average), 0
    if cfg.despike:
        half = max(2, int(round(cfg.hampel_half_mm/dx)))
        y, n = hampel(y, half, cfg.hampel_k, cfg.hampel_floor)
    rolling = rolling_background(y, cfg.background_mm/dx)
    base = rolling if lane.background else np.zeros_like(y)
    a, b = columns(lane.x0, lane.x1, sig.shape[1])
    # A few pixels at the limit are dust; a tenth of the width is a band.
    share = (sig[top:bottom, a:b] >= FULL-0.5).mean(axis=1)
    full = share >= 0.1

    def integrate(net):
        return None if bounds is None else integrate_bands(
            dist, net, bounds, cfg.refine_mm, lane.max_n, cfg.smooth_points)

    net = y-base
    out = LaneResult(lane.name, raw, y, base, net, lane.background, n,
                     int(full.sum()) if full.sum() >= 3 else 0, integrate(net))
    if cfg.estimate_saturated and out.saturated:
        # The spike filter shaves peaks, so the sides are fitted without it.
        plain = lane_profile(sig, lane.x0, lane.x1, top, bottom, cfg.average)
        # They are net of background even in a lane that keeps it.
        _estimate(out, plain-rolling, rolling-base, share,
                  int(cfg.saturated_reach_mm/dx))
        if out.estimated is not None:
            out.measured, out.bands = out.bands, integrate(out.estimated)
    return out


def _estimate(out, net, kept, share, reach):
    """Fill in out.estimated and out.restored, provided every saturated band can
    be fitted: restoring only some would distort their proportions. `kept` is
    the background that remains in the lane's net signal."""
    total, done = out.net, []
    for lo, hi in saturated_runs(share):
        fit = restore(net, (lo, hi), reach)
        if fit is None: return
        curve, how = fit
        rows = slice(lo, hi+1)
        total = total.copy()
        total[rows] = np.maximum(total[rows], curve[rows]+kept[rows])
        done.append(how)
    if done: out.estimated, out.restored = total, done


def _ladder_profile(s, sig, top, bottom, read):
    """The ladder with its bands positive, and as intensity in its image."""
    lane, dark = s.ladder_lane, s.dark_bands
    if lane is None: return None, None
    if lane.source == 'ladder':
        if not s.ladder or s.transform is None: return None, None
        sig = ladder_signal(s, read)
        dark = is_dark_on_light(ladder_image(s, read))
    p = lane_profile(sig, lane.x0, lane.x1, top, bottom, 'median')
    return FULL-p if lane.polarity == 'light' else p, FULL-p if dark else p
