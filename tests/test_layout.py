"""The folders keep to their roles (README.md, "Code layout")."""
import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]/'gelometer'
STATIC = ROOT/'gui'/'static'

# What each folder may import from, besides itself. `config` holds only
# settings; algorithm and utility are given values and do not import it.
MAY_IMPORT = dict(
    utility=set(),
    algorithm={'utility'},
    files={'algorithm', 'utility'},
    commands={'algorithm', 'files', 'utility', 'config'},
    gui={'algorithm', 'commands', 'files', 'utility', 'config'})

IO_CALLS = {'print', 'open', 'input', 'read_text', 'write_text', 'read_bytes',
            'write_bytes', 'loadtxt', 'savetxt', 'savefig', 'save', 'load', 'imread',
            'imwrite'}
NOT_IN_ALGORITHM = {'matplotlib', 'fastapi', 'tifffile', 'PIL'}


def imports(source, folder):
    """(parts of this package, outside packages) that a module imports."""
    inside, outside = set(), set()
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.Import):
            outside |= {a.name.split('.')[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0:
            outside.add(n.module.split('.')[0])
        elif isinstance(n, ast.ImportFrom):
            base = [folder] if n.level == 1 else []
            parts = [n.module.split('.')] if n.module else [[a.name] for a in n.names]
            inside |= {(base+p)[0] for p in parts}
    return inside, outside


def test_every_folder_has_a_rule():
    assert {p.parent.name for p in ROOT.glob('*/__init__.py')} == set(MAY_IMPORT)


@pytest.mark.parametrize('folder', MAY_IMPORT)
def test_folders_import_only_what_they_may(folder):
    for path in (ROOT/folder).glob('*.py'):
        inside, outside = imports(path.read_text(), folder)
        assert not inside-MAY_IMPORT[folder]-{folder}, path.name
        assert 'gelometer' not in outside, path.name


def test_calculations_do_not_use_files():
    for path in (ROOT/'algorithm').glob('*.py'):
        source = path.read_text()
        assert not imports(source, 'algorithm')[1] & NOT_IN_ALGORITHM, path.name
        called = {getattr(n.func, 'id', getattr(n.func, 'attr', None))
                  for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)}
        assert not called & IO_CALLS, path.name


def test_the_page_loads_each_of_its_scripts_once():
    page = (STATIC/'index.html').read_text()
    loaded = re.findall(r'<script src="js/([^"]+)"', page)
    assert sorted(loaded) == sorted(p.name for p in (STATIC/'js').glob('*.js'))
    assert loaded[0] == 'common.js'
    assert page.index('"app.js"') > max(page.index('"js/'+f) for f in loaded)
