"""Write everything a session produces to a folder."""
from __future__ import annotations
from pathlib import Path
from ..files import tables
from ..files.session import write_session
from ..files.tiff import read_gel
from ..utility.version import version
from .analyze import analyze
from .images import gel_image


def default_folder(s):
    p = Path(s.gel)
    return p.parent/(p.stem+'_analysis')


def export_raw(s, folder=None, read=read_gel):
    """Write only the raw profiles. Returns the path."""
    return tables.write_raw(_make(s, folder)/'profiles_raw.csv', analyze(s, read))


def _make(s, folder):
    out = Path(folder) if folder else default_folder(s)
    out.mkdir(parents=True, exist_ok=True)
    return out


def export(s, folder=None, read=read_gel):
    """Analyze the session and write tables, figures and the session itself.
    Files of the same names are replaced. Returns (paths, result)."""
    # Loaded on first use: matplotlib is large, and the web version starts
    # without it.
    from ..files import figures
    r = analyze(s, read)
    out = _make(s, folder)
    done = [tables.write_profiles(out/'profiles.csv', r),
            tables.write_raw(out/'profiles_raw.csv', r),
            tables.write_imagej(out/'profiles_imagej.csv', r)]
    done += figures.draw_gel(out/'gel', r, gel_image(s, read).pixels)
    if r.calibration is not None:
        done.append(tables.write_calibration(out/'ladder_calibration.csv', r))
        done += figures.draw_calibration(out/'ladder_calibration', r)
    if r.lanes:
        done += figures.draw_profiles(out/'lane_profiles', r)
        if r.lanes[0].bands is not None:
            done.append(tables.write_fractions(out/'band_fractions.csv', r))
    write_session(out/'session.json', s, version())
    return done+[out/'session.json'], r
