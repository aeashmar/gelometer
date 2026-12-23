"""Propose a starting session for a gel: rows, lanes, ladder and markers.

Everything found here can be corrected afterwards; each finder can also be
rerun alone (`find_lanes`, `find_ladder`, `find_markers`).
"""
from __future__ import annotations
import numpy as np
from ..algorithm import ladder as D, lanes as N
from ..algorithm.profiles import lane_profile, signal_image
from ..config import Config, DEFAULT_LADDER, LADDERS
from ..files.tiff import read_gel
from ..utility.data import Lane, LadderLane, Marker, Session, Warn
from .align import align, ladder_signal
from .images import gel_image


NO_LADDER = 'No ladder detected. Click Place ladder lane to mark it on the gel.'


def new_session(gel, ladder=None, um_per_px=None, kda=None, settings=None,
                read=read_gel, flip_gel=False, flip_ladder=False):
    """A session for a gel and, optionally, a separate ladder image.
    Returns the session and a list of messages."""
    img = read(gel)
    um = um_per_px or img.um_per_px
    said = []
    if not um:
        um = 65.0
        said.append(Warn('This image doesn\u2019t include a pixel size, so a default '
                         'is used. Enter the correct value under Images.'))
    dark = bool(np.median(img.pixels) > 127)
    s = Session(gel=str(gel), ladder=str(ladder) if ladder else None,
                flip_gel=bool(flip_gel), flip_ladder=bool(ladder and flip_ladder),
                um_per_px=float(um), dark_bands=dark,
                ladder_kda=list(kda or LADDERS[DEFAULT_LADDER]),
                settings=dict(settings or {}))
    sig = signal_image(gel_image(s, read).pixels, dark)
    s.top, s.bottom = map(float, N.analysis_rows(sig, um))
    said += find_lanes(s, read)
    said += align(s, read) if ladder else find_ladder(s, read)
    # A lane that is really the ladder is not a sample.
    if s.ladder_lane:
        lad = s.ladder_lane
        s.lanes = [x for x in s.lanes if not lad.x0 < (x.x0+x.x1)/2 < lad.x1]
        _number(s.lanes)
    return s, said


def _number(lanes):
    for x, name in zip(lanes, Lane.numbered(len(lanes))): x.name = name


def find_lanes(s, read=read_gel):
    """Replace the session's lanes with detected ones."""
    cfg = Config.from_dict(s.settings)
    sig = signal_image(gel_image(s, read).pixels, s.dark_bands)
    found = N.detect_lanes(sig, s.top, s.bottom, s.um_per_px, cfg.lane_min_mm,
                           cfg.lane_fraction)
    s.lanes = [Lane('', float(a), float(b)) for a, b in found]
    _number(s.lanes)
    return [] if found else [Warn('No lanes detected. Click Add under Lanes to '
                                  'draw one.')]


def find_ladder(s, read=read_gel):
    """Locate a ladder on the gel itself: a lane of dark bands, or a column
    without a sample that holds a regular series of faint light bands."""
    sig = signal_image(gel_image(s, read).pixels, s.dark_bands)
    lanes = [(x.x0, x.x1) for x in s.lanes]
    if not lanes: return [Warn(NO_LADDER)]
    centers = np.array([(a+b)/2 for a, b in lanes])
    width = float(np.median([b-a for a, b in lanes]))
    pitch = float(np.median(np.diff(centers))) if len(lanes) > 1 else 1.6*width
    tries = [(a, b, 'dark') for a, b in lanes]
    c = centers[0]-pitch, centers[-1]+pitch
    tries += [(x-width/2, x+width/2, 'light') for x in c
              if x-width/2 >= 0 and x+width/2 <= sig.shape[1]]
    best = (-np.inf, None, None)
    for a, b, polarity in tries:
        m, score = _markers(s, sig, a, b, polarity)
        # Sample lanes have a few bands of very unequal height, which a true
        # dark ladder does not, so it must clearly beat the faint candidates.
        if m is not None and score-(0.25 if polarity == 'dark' else 0) > best[0]:
            best = (score-(0.25 if polarity == 'dark' else 0), (a, b, polarity), m)
    if best[1] is None: return [Warn(NO_LADDER)]
    a, b, polarity = best[1]
    s.ladder_lane = LadderLane(float(a), float(b), 'gel', polarity)
    s.markers = best[2]
    if polarity == 'dark': return ['Ladder detected on the gel.']
    # Weak bands can be confused with dust.
    return [Warn('Faint ladder detected on the gel. Check that each marker is on '
                 'a band.')]


def find_markers(s, read=read_gel):
    """Detect the markers in the session's ladder lane again."""
    if s.ladder_lane is None: return [Warn('Place the ladder lane first.')]
    lane = s.ladder_lane
    if lane.source == 'ladder':
        sig = ladder_signal(s, read)
    else:
        sig = signal_image(gel_image(s, read).pixels, s.dark_bands)
    m, _ = _markers(s, sig, lane.x0, lane.x1, lane.polarity)
    if m is None:
        return [Warn('Some ladder bands weren\u2019t detected. Add markers by hand, or '
                     'remove any weights that aren\u2019t on the gel.')]
    s.markers = m
    return []


def _markers(s, sig, x0, x1, polarity):
    cfg = Config.from_dict(s.settings)
    p = lane_profile(sig, x0, x1, s.top, s.bottom, 'median')
    if polarity == 'light': p = -p
    y, score = D.detect_markers(
        p, s.um_per_px/1000, s.ladder_kda, cfg.ladder_trend_mm,
        cfg.ladder_min_gap_mm, cfg.ladder_candidates, cfg.ladder_smoothness)
    if y is None: return None, score
    kda = sorted(s.ladder_kda, reverse=True)
    return [Marker(float(k), float(int(round(s.top))+v)) for k, v in zip(kda, y)], score
