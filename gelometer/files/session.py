"""Sessions as JSON: the images, lanes, markers and settings of an analysis."""
from __future__ import annotations
import json
from pathlib import Path
from ..utility.data import Session


def write_session(path, session, version=None):
    """Save a session, with the version of the program that wrote it."""
    d = session.to_dict()
    if version: d['gelometer_version'] = version
    Path(path).write_text(json.dumps(d, indent=2))


def read_session(path):
    """Read a session. An image that has moved is looked for beside it."""
    path = Path(path)
    s = Session.from_dict(json.loads(path.read_text()))
    for name in ('gel', 'ladder'):
        p = getattr(s, name)
        if p and not Path(p).is_file():
            for folder in (path.parent, path.parent.parent):
                if (folder/Path(p).name).is_file():
                    setattr(s, name, str((folder/Path(p).name).resolve()))
                    break
    return s
