"""The web version: its Python side (run here without a browser) and its build."""
import importlib.util
import json
import re
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gelometer.gui import server, web

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location('build', ROOT/'web'/'build.py')
build = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build)


@pytest.fixture
def ask(tmp_path, monkeypatch):
    monkeypatch.setattr(web, 'IMAGES', tmp_path/'images')
    monkeypatch.setenv('GELOMETER_BUILD', 'abc1234')

    def ask(call, **args): return json.loads(web.handle(call, json.dumps(args)))
    return ask


def chosen(*paths): return [dict(name=Path(p).name, path=str(p)) for p in paths]


def test_same_answers_as_the_server_and_sessions_reopen(ask, gels, tmp_path):
    gel, ladder = (ask('upload', **f)['result']['path']
                   for f in chosen(gels.gel, gels.ladder))
    s = ask('setup', q=dict(gel=gel, ladder=ladder))['result']['session']
    http = TestClient(server.create_app(root=tmp_path))
    ours = ask('analyze', q=s)['result']
    assert ours == http.post('/api/analyze', json=s).json()
    assert Path(ask('image', path=gel)['file']).read_bytes()[:4] == b'\x89PNG'

    raw = ask('export_raw', q=dict(session=s))
    assert raw['result']['path'] == Path(raw['file']).name == 'gel_profiles_raw.csv'
    made = ask('export', q=dict(session=s))
    with zipfile.ZipFile(made['file']) as z:
        names = set(z.namelist())
        z.extractall(tmp_path/'unzipped')
    assert names == {'gel_analysis/'+f for f in made['result']['files']} | {
        'gel.tif', 'ladder.tif'}
    saved = tmp_path/'unzipped'/'gel_analysis'/'session.json'
    assert json.loads(saved.read_text())['gelometer_version'].endswith('+abc1234')

    assert ask('session', files=chosen(made['file']))['result']['session'] == s
    both = chosen(saved, gels.gel, gels.ladder)
    assert ask('session', files=both)['result']['session'] == s
    assert 'Missing: gel.tif, ladder.tif' in ask('session', files=chosen(saved))['error']
    # The local version opens the unzipped export too.
    for p in (gel, ladder): Path(p).unlink()
    back = http.get('/api/session', params=dict(path=str(saved))).json()['session']
    assert Path(back['gel']) == (tmp_path/'unzipped'/'gel.tif').resolve()


def test_images_of_the_same_name_are_kept_apart(ask, tmp_path):
    (tmp_path/'a').write_bytes(b'1'); (tmp_path/'b').write_bytes(b'2')
    paths = [Path(ask('upload', name='x.tif', path=str(tmp_path/p))['result']['path'])
             for p in 'aba']
    assert [p.name for p in paths] == ['x.tif', 'x (2).tif', 'x.tif']
    assert [p.read_bytes() for p in paths] == [b'1', b'2', b'1']


def test_errors_are_explained(ask, tmp_path):
    assert 'not found' in ask('setup', q=dict(gel='/none.tif'))['error']
    assert '.tif' in ask('upload', name='x.png', path='x')['error']
    (tmp_path/'x.json').write_text('[]')
    assert 'a gelometer session' in ask('session', files=chosen(tmp_path/'x.json'))['error']


def test_page_is_unlisted_and_uses_only_files_of_its_build():
    html = build.page('abc1234', 'tifffile.whl')
    assert '<meta name="robots" content="noindex, nofollow">' in html
    local = [u for u in re.findall(r'(?:src|href)="([^"]+)"', html)
             if not u.startswith(('https:', 'data:'))]
    assert all(u.startswith('abc1234/') for u in local)
    assert local[-2:] == ['abc1234/bridge.js', 'abc1234/app.js']


def test_a_folder_that_is_not_a_build_is_left_alone(tmp_path):
    (tmp_path/'mine.txt').touch()
    with pytest.raises(SystemExit): build.make(tmp_path, 'abc1234')
    assert (tmp_path/'mine.txt').exists()


def test_versions_agree():
    from gelometer.utility.version import VERSION
    assert 'version = "%s"' % VERSION in (ROOT/'pyproject.toml').read_text()
