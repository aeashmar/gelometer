"""What the page can ask for, independent of how the request arrives.

The local server (server.py) answers over HTTP and the web version (web.py) in
a browser worker; both call these functions, so they give the same results.
Each takes and returns plain JSON values. A failure is an exception whose
message is shown to the user (see explain)."""
from __future__ import annotations
import functools, math
from pathlib import Path, PurePosixPath, PureWindowsPath

import numpy as np

from ..algorithm.registration import from_landmarks
from ..commands import align, setup
from ..commands.analyze import analyze as run_analysis
from ..commands.export import default_folder, export as write_all
from ..commands.export import export_raw as write_raw
from ..commands.images import flip as flip_image
from ..config import Config, DEFAULT_LADDER, LADDERS
from ..files.preview import contrast_presets, png
from ..files.session import read_session
from ..files.tiff import read_gel
from ..utility.data import Session, Warn

REV = '5'          # bump when the requests or the static files change
IMAGE_EXT = {'.tif', '.tiff'}


class Unknown(LookupError):
    """A request for something that does not exist."""


@functools.lru_cache(maxsize=6)
def _read(path, mtime): return read_gel(path)


def read_cached(path):
    """read_gel, reread only when the file changes."""
    return _read(str(path), Path(path).stat().st_mtime_ns)


def explain(e):
    """The message for the user about an exception."""
    if isinstance(e, FileNotFoundError):
        return 'File not found: %s' % (e.filename or e)
    return str(e) or type(e).__name__


def image_name(filename):
    """The bare name of an uploaded image; ValueError if it is not a .tif."""
    # Only the last component, under both POSIX and Windows rules, so that the
    # file cannot leave the folder it is stored in.
    name = PureWindowsPath(PurePosixPath(filename or '').name).name
    if name in ('', '.', '..') or Path(name).suffix.lower() not in IMAGE_EXT:
        raise ValueError('Choose a .tif image.')
    return name


def health(): return dict(ok=True, rev=REV)


def options():
    return dict(ladders=LADDERS, default_ladder=DEFAULT_LADDER,
                settings=Config().to_dict())


def image(path, lo=0, hi=255, flip=False):
    """A gel as PNG bytes."""
    g = read_cached(path)
    return png((g.flipped() if flip else g).pixels, lo, hi)


def image_info(path):
    g = read_cached(path)
    return dict(name=g.name, width=g.shape[1], height=g.shape[0], bits=g.bits,
                um_per_px=g.um_per_px, contrast=contrast_presets(g.pixels))


def propose(q):
    """A new session for a gel (and ladder image)."""
    s, said = setup.new_session(q['gel'], q.get('ladder') or None,
                                kda=q.get('ladder_kda'),
                                settings=q.get('settings'), read=read_cached,
                                flip_gel=q.get('flip_gel', False),
                                flip_ladder=q.get('flip_ladder', False))
    return dict(session=s.to_dict(), messages=_messages(said),
                folder=str(default_folder(s)))


FINDERS = dict(lanes=setup.find_lanes, ladder=setup.find_ladder,
               markers=setup.find_markers, placement=align.align)


def find(what, q):
    """Redetect lanes, ladder, markers or placement."""
    if what not in FINDERS: raise Unknown('nothing to find')
    s = Session.from_dict(q)
    said = FINDERS[what](s, read_cached)
    return dict(session=s.to_dict(), messages=_messages(said))


def flip(which, q):
    """Mirror the gel or the ladder image."""
    if which not in ('gel', 'ladder'): raise Unknown('nothing to flip')
    s = Session.from_dict(q)
    said = flip_image(s, which, read_cached)
    return dict(session=s.to_dict(), messages=_messages(said))


def landmarks(q):
    """Ladder placement from matching points."""
    return dict(transform=from_landmarks(q['ladder'], q['gel']).tolist())


def analyze(q): return to_json(run_analysis(Session.from_dict(q), read_cached))


def export(q):
    """Write tables, figures and the session."""
    paths, _ = write_all(Session.from_dict(q['session']), q.get('folder') or None,
                         read_cached)
    return dict(folder=str(paths[0].parent), files=[p.name for p in paths])


def export_raw(q):
    """Write only the raw profiles."""
    return dict(path=str(write_raw(Session.from_dict(q['session']),
                                   q.get('folder') or None, read_cached)))


def open_session(path):
    s = read_session(path)
    for p in filter(None, (s.gel, s.ladder)):
        if not Path(p).is_file(): raise ValueError('Image not found: %s' % p)
    return dict(session=s.to_dict(), messages=[], folder=str(default_folder(s)))


def _messages(said):
    return [dict(kind='warn' if isinstance(m, Warn) else 'ok', t=m) for m in said]


def _list(a, digits=4):
    """An array as a JSON list, with None for NaN."""
    return [None if not math.isfinite(v) else round(float(v), digits)
            for v in np.asarray(a, float)]


def to_json(r):
    """An analysis result in the form the page draws."""
    c = r.calibration
    cal = None
    if c is not None:
        grid = np.linspace(c.d[0], c.d[-1], 200)
        cal = dict(d=_list(c.d), kda=_list(c.kda), fit=_list(c.mw(c.d)), r2=c.r2,
                   deviation=_list(c.deviation_pct(), 2), method=c.method,
                   curve=[_list(grid), _list(c.mw(grid))])
    lanes = []
    for x in r.lanes:
        b = x.bands
        lanes.append(dict(
            name=x.name, intensity=_list(x.intensity, 3), signal=_list(x.signal, 3),
            background=_list(x.background, 3), net=_list(x.net, 3),
            subtracted=x.subtracted, spikes=x.spikes, saturated=x.saturated,
            estimated=None if x.estimated is None else _list(x.estimated, 3),
            gain=round(x.gain_pct(), 2), rough=any(v.rough for v in x.restored),
            measured=x.measured and _list(x.measured.percent, 2),
            bands=None if b is None else dict(
                bounds=_list(b.bounds), percent=_list(b.percent, 2),
                areas=_list(b.areas), peaks=[
                    p and dict(d=p[0], height=p[1], kda=float(c.mw(p[0])))
                    for p in b.peaks])))
    return dict(dist=_list(r.dist), mw=_list(r.mw()), lanes=lanes, calibration=cal,
                ladder=None if r.ladder is None else _list(r.ladder, 3),
                warnings=r.warnings)
