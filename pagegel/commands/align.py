"""Place a separate ladder image on the gel and find its markers."""
from __future__ import annotations
import numpy as np
from ..algorithm import ladder as D, lanes as N, registration as R
from ..algorithm.profiles import lane_profile, signal_image
from ..config import Config
from ..files.tiff import read_gel
from ..utility.data import LadderLane, Marker, Warn
from .images import gel_image, ladder_image


def is_dark_on_light(img): return bool(np.median(img.pixels) > 127)


def ladder_signal(s, read=read_gel):
    """The ladder image on the gel's pixel grid, bands positive. Where it does
    not reach, its typical background."""
    img = ladder_image(s, read)
    sig = signal_image(img.pixels, is_dark_on_light(img))
    if s.transform is None: raise ValueError('the ladder image is not placed yet')
    shape = gel_image(s, read).shape
    return R.warp(sig, s.transform, shape, fill=float(np.median(sig)))


def _scale(s, img):
    """Ladder pixels to gel pixels, from the two pixel sizes."""
    return (img.um_per_px or s.um_per_px)/s.um_per_px


def align(s, read=read_gel):
    """Set the session's transform, ladder lane and markers from its ladder
    image. Returns messages, including how well the placement matches."""
    cfg = Config.from_dict(s.settings)
    gel, img = gel_image(s, read), ladder_image(s, read)
    sig = signal_image(img.pixels, is_dark_on_light(img))
    scale = _scale(s, img)
    um = s.um_per_px*scale
    h, w = img.shape
    # The two images are assumed to show the gel in roughly the same place.
    s.transform = R.placement(img.shape, (gel.shape[1]-w)/2, (gel.shape[0]-h)/2,
                              scale=scale).tolist()
    rows = R.apply(R.invert(s.transform), [(0, s.top), (0, s.bottom)])[:, 1]
    top, bottom = max(0, int(rows[0])), min(h, int(rows[1]))
    lane, marks = _ladder_lane(sig, top, bottom, um, s.ladder_kda, cfg)
    if lane is None:
        s.ladder_lane, s.markers = None, []
        return [Warn('No ladder lane was found in the ladder image. Draw it, then '
                     'detect the markers.')]
    pad = int(0.8*1000/um)
    box = (lane[0], lane[1], max(0, marks[0]-pad), min(h, marks[-1]+pad))
    signal = signal_image(gel.pixels, s.dark_bands)
    m, corr = R.align_ladder(signal, sig, s.um_per_px, box, scale,
                             cfg.align_max_shift, cfg.align_max_deg,
                             cfg.align_max_scale)
    m, n, off = R.snap_to_bands(signal, m, lane[0], lane[1], marks, s.um_per_px)
    said = []
    if corr >= 0.25 and n >= max(4, len(marks)//2):
        s.transform = m.tolist()
        said.append('Ladder image placed using the faint ladder on the gel: %d '
                    'of %d bands matched, typically within %.2f mm.'
                    % (n, len(marks), off))
    else:
        said.append(Warn('The ladder image is not aligned: the faint ladder on the gel '
                         'was not clear enough, so it is only centered. Molecular '
                         'weights are wrong until you move it by hand or use '
                         'landmarks. If one image is mirrored, flip it.'))
    s.ladder_lane, s.markers = place_markers(s.transform, lane, marks, s.ladder_kda)
    return said


def _ladder_lane(sig, top, bottom, um, kda, cfg):
    """The lane whose bands best form a ladder: ((x0, x1), marker rows)."""
    best = (-np.inf, None, None)
    for a, b in N.detect_lanes(sig, top, bottom, um, cfg.lane_min_mm,
                               cfg.lane_fraction):
        p = lane_profile(sig, a, b, top, bottom, 'median')
        y, score = D.detect_markers(p, um/1000, kda, cfg.ladder_trend_mm,
                                    cfg.ladder_min_gap_mm, cfg.ladder_candidates,
                                    cfg.ladder_smoothness)
        if y is not None and score > best[0]: best = (score, (a, b), y+top)
    return best[1], best[2]


def place_markers(m, lane, marks, kda):
    """The ladder lane and markers in gel pixels."""
    mid = (lane[0]+lane[1])/2
    corners = R.apply(m, [(x, y) for x in lane for y in (marks[0], marks[-1])])
    x0, x1 = corners[:2, 0].mean(), corners[2:, 0].mean()
    y = R.apply(m, [(mid, v) for v in marks])[:, 1]
    kda = sorted(kda, reverse=True)
    return (LadderLane(float(x0), float(x1), 'ladder', 'dark'),
            [Marker(float(k), float(v)) for k, v in zip(kda, y)])
