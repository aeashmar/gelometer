"""Command line interface.

  gelometer gui
  gelometer run     --gel gel.tif [--ladder ladder.tif] [--out folder]
  gelometer export  --session session.json [--out folder]
"""
from __future__ import annotations
import argparse, sys
from .config import DEFAULT_LADDER, LADDERS


def build_parser():
    ap = argparse.ArgumentParser('gelometer')
    sub = ap.add_subparsers(dest='cmd', required=True)
    g = sub.add_parser('gui', help='open the local web interface')
    g.add_argument('--root', default='.', help='folder the file browser starts in')
    g.add_argument('--port', type=int, default=None)
    g.add_argument('--host', default='127.0.0.1')
    g.add_argument('--no-browser', action='store_true')
    r = sub.add_parser('run', help='analyze a gel with automatic detection')
    r.add_argument('--gel', required=True)
    r.add_argument('--ladder', help='separate image of the ladder')
    r.add_argument('--flip-gel', action='store_true',
                   help='mirror the gel image left to right')
    r.add_argument('--flip-ladder', action='store_true',
                   help='mirror the ladder image left to right')
    r.add_argument('--kda', type=float, nargs='+', help='marker weights',
                   default=LADDERS[DEFAULT_LADDER])
    r.add_argument('--um-per-px', type=float, default=None)
    r.add_argument('--names', nargs='+', help='lane names, left to right')
    r.add_argument('--out', default=None)
    e = sub.add_parser('export', help='repeat the analysis of a saved session')
    e.add_argument('--session', required=True)
    e.add_argument('--out', default=None)
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    if a.cmd == 'gui':
        try:
            from .gui.server import serve
        except ImportError as e:
            raise SystemExit('the GUI needs fastapi and uvicorn:\n'
                             '    pip install -e ".[gui]"\n(%s)' % e)
        serve(root=a.root, host=a.host, port=a.port, open_browser=not a.no_browser)
        return 0
    from .commands.export import export
    if a.cmd == 'run':
        from .commands.setup import new_session
        s, said = new_session(a.gel, a.ladder, a.um_per_px, a.kda,
                              flip_gel=a.flip_gel, flip_ladder=a.flip_ladder)
        if a.names:
            if len(a.names) != len(s.lanes):
                raise SystemExit('%d names for %d lanes' % (len(a.names), len(s.lanes)))
            for x, n in zip(s.lanes, a.names): x.name = n
        for m in said: print(m)
    else:
        from .files.session import read_session
        s = read_session(a.session)
    paths, r = export(s, a.out)
    for w in r.warnings: print('warning:', w)
    for x in r.lanes:
        if x.bands is not None:
            print('%-12s' % x.name, '  '.join(
                '%s %.1f%%' % (n, p) for n, p in zip(s.species, x.bands.percent)))
    print('wrote', paths[0].parent)
    return 0


if __name__ == '__main__':
    sys.exit(main())
