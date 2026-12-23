"""The web version: answers the page inside the browser, without a server.

web/worker.js runs this in Pyodide. Files the user chooses are copied to
Pyodide's file system, which is in memory and gone when the page closes; what
is exported leaves it as a download. Nothing is sent anywhere."""
from __future__ import annotations
import filecmp, json, shutil, tempfile, zipfile
from pathlib import Path, PureWindowsPath

from . import handlers
from ..commands.export import default_folder
from ..utility.data import Session
from ..utility.version import version

IMAGES = Path('/gelometer/images')


def handle(call, args):
    """Answer one request. `args` is a JSON object of keyword arguments. Returns
    JSON: the `result` and the `file` it comes with, if any, or an `error`."""
    try:
        r = CALLS[call](**json.loads(args))
        result, file = r if isinstance(r, tuple) else (r, None)
        return json.dumps(dict(result=result, file=file and str(file)),
                          allow_nan=False)
    except Exception as e:
        return json.dumps(dict(error=handlers.explain(e)))


def store(name, path):
    """Keep a chosen image, found at `path`, under its own name. A different
    image of the same name gets a number, as the session may use both."""
    name = handlers.image_name(name)
    IMAGES.mkdir(parents=True, exist_ok=True)
    to, n = IMAGES/name, 1
    while to.exists() and not filecmp.cmp(path, to, shallow=False):
        n += 1
        to = IMAGES/('%s (%d)%s' % (Path(name).stem, n, Path(name).suffix))
    if not to.exists(): shutil.copyfile(path, to)
    return str(to)


def open_session(files):
    """Open a session from the chosen files, [{name, path}]: an exported .zip,
    or a session.json together with its images."""
    with tempfile.TemporaryDirectory() as tmp:
        found = {}
        for f in files:
            if f['name'].lower().endswith('.zip'):
                found.update(_unpack(f['path'], tmp))
            else:
                found[f['name']] = f['path']
        sessions = [n for n in found if n.lower().endswith('.json')]
        if len(sessions) != 1:
            raise ValueError('Choose an exported .zip, or a session.json '
                             'together with its images.')
        try:
            s = Session.from_dict(json.loads(Path(found[sessions[0]]).read_text()))
        except (ValueError, TypeError, AttributeError):
            raise ValueError('%s isn\u2019t a gelometer session.' % sessions[0])
        # Sessions name images by their path on the computer that saved them.
        names = {k: PureWindowsPath(getattr(s, k)).name for k in ('gel', 'ladder')
                 if getattr(s, k)}
        missing = [n for n in dict.fromkeys(names.values()) if n not in found]
        if missing:
            raise ValueError('Select the images together with the session. '
                             'Missing: %s' % ', '.join(missing))
        for k, n in names.items(): setattr(s, k, store(n, found[n]))
    return dict(session=s.to_dict(), messages=[], folder='')


def _unpack(path, folder):
    """The sessions and images in a .zip, extracted: {name: path}."""
    out = {}
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            name = Path(i.filename).name
            wanted = Path(name).suffix.lower() in handlers.IMAGE_EXT | {'.json'}
            # macOS adds a hidden companion (._name) to files it compresses.
            if i.is_dir() or not wanted or name.startswith('.'): continue
            out[name] = str(Path(folder)/name)
            with z.open(i) as a, open(out[name], 'wb') as b: shutil.copyfileobj(a, b)
    return out


def _temporary(name):
    """A path for a file to hand over. The worker deletes it once read."""
    return Path(tempfile.mkdtemp())/name


def image(**q):
    to = _temporary('image.png')
    to.write_bytes(handlers.image(**q))
    return None, to


def export(q):
    """The export folder as a .zip, with the images beside it, so that the
    session opens again here or in the local version."""
    s = Session.from_dict(q['session'])
    name = default_folder(s).name
    to = _temporary(name+'.zip')
    with tempfile.TemporaryDirectory() as tmp:
        made = handlers.export(dict(session=q['session'], folder=str(Path(tmp)/name)))
        with zipfile.ZipFile(to, 'w', zipfile.ZIP_DEFLATED) as z:
            for f in made['files']: z.write(Path(tmp)/name/f, name+'/'+f)
            for p in dict.fromkeys(filter(None, (s.gel, s.ladder))):
                z.write(p, Path(p).name)
    return dict(folder=to.name, files=made['files']), to


def export_raw(q):
    to = _temporary(Path(q['session']['gel']).stem+'_profiles_raw.csv')
    made = handlers.export_raw(dict(session=q['session'], folder=str(to.parent)))
    Path(made['path']).rename(to)
    return dict(path=to.name), to


CALLS = dict(
    health=lambda: dict(handlers.health(), version=version()),
    options=handlers.options, image=image, imageinfo=handlers.image_info,
    upload=lambda name, path: dict(path=store(name, path)),
    session=open_session, setup=handlers.propose, find=handlers.find,
    flip=handlers.flip, landmarks=handlers.landmarks, analyze=handlers.analyze,
    export=export, export_raw=export_raw)
