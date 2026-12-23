"""Local web UI for gelometer.

Runs a FastAPI app on localhost. Nothing is exposed beyond the loopback
interface and no data leaves the machine. The page holds the session (images,
lanes, markers, settings) and sends it with every request; the server keeps
nothing but a cache of recently read images.

handlers.py answers the requests; this module only connects it to HTTP.

Endpoints, all under http://127.0.0.1:<port>:
  /, /app.css, /app.js,       the page itself (static/), with the brand
  /js/<name>,                 kit's tokens and theme script
  /andrew-brand.css, /andrew-theme.js
  /api/health                 server revision
  /api/options                ladder presets and default settings
  /api/browse, /api/upload    file browser; files dropped on the page
  /api/image, /api/imageinfo  a gel as PNG; its size and contrast presets
  /api/setup                  propose a session for a gel (and ladder image)
  /api/find/<what>            redetect lanes, ladder, markers or placement
  /api/export/raw             write only the raw profiles
  /api/flip/<which>           mirror the gel or the ladder image
  /api/landmarks              ladder placement from matching points
  /api/analyze                profiles, calibration and band fractions
  /api/export                 write tables, figures and the session
  /api/session                read a saved session
"""
from __future__ import annotations
import functools, shutil, threading
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.responses import (FileResponse, HTMLResponse, PlainTextResponse,
                               Response)

from . import handlers
from .handlers import IMAGE_EXT, REV

STATIC = Path(__file__).resolve().parent/'static'
LOOPBACK = {'127.0.0.1', 'localhost', '::1', 'testserver'}
DEFAULT_PORT, PORT_TRIES = 8790, 20
# Never cached, so an updated package is picked up on reload.
NOCACHE = {'Cache-Control': 'no-store, must-revalidate', 'Pragma': 'no-cache'}


def create_app(root=None, work_dir=None, host='127.0.0.1'):
    """Build the FastAPI app.

    root      folder the file browser opens in
    work_dir  where files dropped on the page are stored
    host      the address the server listens on (used by the request guard)
    """
    root = Path(root or Path.cwd()).resolve()
    work_dir = Path(work_dir or root/'.gelometer_uploads').resolve()
    app = FastAPI(title='gelometer')
    _add_guard(app, host)
    _add_page(app)
    _add_file_routes(app, root, work_dir)
    _add_image_routes(app)
    _add_analysis_routes(app)
    return app


def _hostname(hostport):
    """'localhost:8765' -> 'localhost', '[::1]:8765' -> '::1'."""
    try:
        return (urlsplit('//'+hostport).hostname or '').lower()
    except ValueError:
        return ''


def _add_guard(app, host):
    """Refuse requests that do not come from the server's own page."""
    # The server reads and writes files, so it must only take orders from its
    # own page. A loopback Host defeats DNS rebinding; an Origin of this server
    # on state-changing requests defeats forms posted from other sites.
    check_host = host.lower() in LOOPBACK

    @app.middleware('http')
    async def same_origin_only(request: Request, call_next):
        hostport = request.headers.get('host', '')
        if check_host and _hostname(hostport) not in LOOPBACK:
            return PlainTextResponse('forbidden: unexpected Host header', 403)
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            origin = request.headers.get('origin')
            if origin and urlsplit(origin).netloc.lower() != hostport.lower():
                return PlainTextResponse('forbidden: cross-origin request', 403)
            if request.headers.get('sec-fetch-site') in ('cross-site', 'same-site'):
                return PlainTextResponse('forbidden: cross-site request', 403)
        return await call_next(request)


def _add_page(app):
    """The page itself: static/ and the brand kit."""
    @app.get('/', response_class=HTMLResponse)
    def index():
        return HTMLResponse((STATIC/'index.html').read_text(), headers=NOCACHE)

    @app.get('/js/{name}')
    def js_part(name: str):
        """One of the page's scripts. Only names in static/js are served."""
        if name not in {p.name for p in (STATIC/'js').glob('*.js')}:
            raise HTTPException(404, 'no such script')
        return FileResponse(STATIC/'js'/name, media_type='text/javascript',
                            headers=NOCACHE)

    def serve_file(name, kind):
        @app.get('/'+name)
        def get(): return FileResponse(STATIC/name, media_type=kind, headers=NOCACHE)

    for name in ('app.css', 'andrew-brand.css'): serve_file(name, 'text/css')
    for name in ('app.js', 'andrew-theme.js'): serve_file(name, 'text/javascript')

    @app.get('/api/health')
    def health(): return handlers.health()

    @app.get('/api/options')
    def options(): return handlers.options()


def _reported(f):
    """Turn expected failures into a 400 that carries their message."""
    @functools.wraps(f)
    def call(*a, **k):
        try:
            return f(*a, **k)
        except handlers.Unknown as e:
            raise HTTPException(404, str(e))
        except Exception as e:
            raise HTTPException(400, handlers.explain(e))
    return call


def _add_file_routes(app, root, work_dir):
    # NOTE: browse serves any folder this user can read. The request guard
    # keeps other web pages out, but do not bind the server to a
    # network-facing address on a network you do not trust.
    @app.get('/api/browse')
    @_reported
    def browse(path: str = ''):
        """List a folder's subfolders, images and sessions."""
        p = (Path(path).expanduser() if path else root).resolve()
        if not p.is_dir(): p = p.parent
        entries = []
        for c in sorted(p.iterdir(), key=lambda c: (not c.is_dir(), c.name.lower())):
            ext = c.suffix.lower()
            kind = ('dir' if c.is_dir() else 'image' if ext in IMAGE_EXT else
                    'session' if ext == '.json' else None)
            if c.name.startswith('.') or kind is None: continue
            entries.append(dict(name=c.name, path=str(c), kind=kind, size_mb=round(
                c.stat().st_size/1e6, 1) if kind != 'dir' else None))
        return dict(path=str(p), parent=str(p.parent), entries=entries)

    @app.post('/api/upload')
    @_reported
    def upload(file: UploadFile = File(...)):
        """Store a file dropped on the page and return its path."""
        name = handlers.image_name(file.filename)
        work_dir.mkdir(parents=True, exist_ok=True)
        with open(work_dir/name, 'wb') as f: shutil.copyfileobj(file.file, f)
        return dict(path=str(work_dir/name), name=name)


def _add_image_routes(app):
    @app.get('/api/image')
    @_reported
    def image(path: str, lo: float = 0, hi: float = 255,
              flip: bool = False):
        return Response(handlers.image(path, lo, hi, flip), media_type='image/png',
                        headers={'Cache-Control': 'no-cache'})

    @app.get('/api/imageinfo')
    @_reported
    def info(path: str): return handlers.image_info(path)


def _add_analysis_routes(app):
    @app.post('/api/setup')
    @_reported
    def propose(q: dict): return handlers.propose(q)

    @app.post('/api/find/{what}')
    @_reported
    def find(what: str, q: dict): return handlers.find(what, q)

    @app.post('/api/flip/{which}')
    @_reported
    def flip(which: str, q: dict): return handlers.flip(which, q)

    @app.post('/api/landmarks')
    @_reported
    def landmarks(q: dict): return handlers.landmarks(q)

    @app.post('/api/analyze')
    @_reported
    def analyze(q: dict): return handlers.analyze(q)

    @app.post('/api/export')
    @_reported
    def export(q: dict): return handlers.export(q)

    @app.post('/api/export/raw')
    @_reported
    def export_raw(q: dict): return handlers.export_raw(q)

    @app.get('/api/session')
    @_reported
    def session(path: str): return handlers.open_session(path)


def port_free(host, port):
    """True if a server could listen on host:port now."""
    import socket
    fam = socket.AF_INET6 if ':' in host else socket.AF_INET
    with socket.socket(fam, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def choose_port(host, port=None):
    """The requested port, or the first free one from DEFAULT_PORT on."""
    if port is not None:
        if not port_free(host, port): raise SystemExit('port %d is in use' % port)
        return port
    for p in range(DEFAULT_PORT, DEFAULT_PORT+PORT_TRIES):
        if port_free(host, p): return p
    raise SystemExit('ports %d to %d are all in use; choose one with --port'
                     % (DEFAULT_PORT, DEFAULT_PORT+PORT_TRIES-1))


def serve(root=None, host='127.0.0.1', port=None, open_browser=True):
    """Start the GUI server; blocks until Ctrl-C."""
    import uvicorn
    port = choose_port(host, port)
    url = 'http://%s:%d' % (host, port)
    print('gelometer GUI at %s   (rev %s, ctrl-C to stop)' % (url, REV), flush=True)
    if open_browser:
        # Open the page shortly after, once uvicorn is listening.
        threading.Timer(0.8, lambda: __import__('webbrowser').open(url)).start()
    uvicorn.run(create_app(root=root, host=host), host=host, port=port,
                log_level='warning')
