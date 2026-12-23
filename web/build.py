"""Assemble the web version as a folder of static files.

    python web/build.py [--out dist]

  index.html, version.json    the page, and which build is current
  <build>/                    everything else, in a folder named after the
                              commit, so that a browser never combines cached
                              files of one version with those of another
Pyodide and its packages (numpy, scipy, ...) come from the jsDelivr CDN at a
fixed version and stay cached across updates."""
from __future__ import annotations
import argparse, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB, PACKAGE = ROOT/'web', ROOT/'gelometer'
STATIC = PACKAGE/'gui'/'static'
PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/'
TIFFFILE = '2026.12.12'          # pure Python; not among Pyodide's packages

# Runs before anything else: a cached index.html may name an older build.
CHECK = """<script>
fetch('version.json', { cache: 'no-store' }).then(r => r.json()).then(v => {
  if (v.build === '%s' || sessionStorage.reloadedFor === v.build) return;
  sessionStorage.reloadedFor = v.build;      // once, so that it cannot loop
  location.reload();
}).catch(() => {});
</script>"""


def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def build_name():
    """The commit, marked if there are changes that are not in it."""
    return git('rev-parse', '--short=7', 'HEAD')+(
        '-modified' if git('status', '--porcelain') else '')


def page(build, wheel):
    """index.html for the web version."""
    html = (STATIC/'index.html').read_text()
    html = re.sub(r'(src|href)="(?!https?:|data:)', r'\1="%s/' % build, html)
    site = json.dumps(dict(build=build, pyodide=PYODIDE, tifffile=wheel))
    start = '<script src="%s/app.js"></script>' % build
    for old, new in (
            ('<meta charset="utf-8">\n', '<meta charset="utf-8">\n'
             '<meta name="robots" content="noindex, nofollow">\n'
             +CHECK % build+'\n'),
            (start, '<script type="application/json" id="site">%s</script>\n'
             '<script src="%s/bridge.js"></script>\n%s' % (site, build, start))):
        if html.count(old) != 1: raise SystemExit('index.html has changed: %r' % old)
        html = html.replace(old, new)
    return html


def make(out, build):
    if out.exists():
        # Only ever replace an earlier build, never some other folder.
        if any(out.iterdir()) and not (out/'version.json').is_file():
            raise SystemExit('%s is not empty and is not an earlier build' % out)
        shutil.rmtree(out)
    to = out/build
    shutil.copytree(STATIC, to)
    (to/'index.html').unlink()
    for name in ('bridge.js', 'worker.js'): shutil.copy(WEB/name, to)
    with zipfile.ZipFile(to/'gelometer.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(PACKAGE.rglob('*.py')): z.write(p, p.relative_to(ROOT))
    subprocess.run([sys.executable, '-m', 'pip', 'download', '-q', '--no-deps',
                    '--only-binary', ':all:', '--python-version', '3.14', '-d', to,
                    'tifffile=='+TIFFFILE], check=True)
    wheel, = to.glob('*.whl')
    (out/'index.html').write_text(page(build, wheel.name))
    (out/'version.json').write_text(json.dumps(dict(build=build)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', type=Path, default=ROOT/'dist')
    a = ap.parse_args()
    name = build_name()
    make(a.out.resolve(), name)
    print('built %s in %s' % (name, a.out))
