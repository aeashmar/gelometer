"""The local server's endpoints and its request guard."""
import io
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gelometer.gui import server


@pytest.fixture
def web(tmp_path): return TestClient(server.create_app(root=tmp_path))


def test_page_and_revision(web):
    assert 'gelometer' in web.get('/').text
    js = web.get('/app.js').text
    assert re.search(r"APP_REV = '(.+?)'", js).group(1) == web.get('/api/health').json()['rev']
    for f in ('/app.css', '/andrew-brand.css', '/andrew-theme.js', '/js/viewer.js'):
        assert web.get(f).status_code == 200
    assert web.get('/js/..%2Fapp.js').status_code == 404


def test_setup_analyze_export(web, gels, tmp_path):
    d = web.post('/api/setup', json=dict(gel=gels.gel, ladder=gels.ladder)).json()
    s = d['session']
    assert [m['kind'] for m in d['messages']] == ['ok']
    r = web.post('/api/analyze', json=s).json()
    n = len(r['dist'])
    assert len(r['lanes']) == 5 and all(len(x['net']) == n for x in r['lanes'])
    assert None in r['mw'] and r['calibration']['r2'] > 0.99
    out = web.post('/api/export', json=dict(session=s, folder=str(tmp_path/'o'))).json()
    assert 'session.json' in out['files']
    raw = web.post('/api/export/raw', json=dict(session=s, folder=str(tmp_path/'r')))
    assert raw.json()['path'] == str(tmp_path/'r'/'profiles_raw.csv')
    back = web.get('/api/session', params=dict(path=str(tmp_path/'o'/'session.json'))).json()
    assert back['session'] == s
    once = web.post('/api/flip/gel', json=s).json()['session']
    assert once['flip_gel'] and web.post('/api/flip/x', json=s).status_code == 404
    for what in ('lanes', 'ladder', 'markers', 'placement'):
        assert web.post('/api/find/'+what, json=s).status_code == 200


def test_analysis_without_ladder_or_lanes(web, gels):
    s = dict(gel=gels.gel, um_per_px=65, top=210, bottom=990)
    r = web.post('/api/analyze', json=s).json()
    assert r['lanes'] == [] and r['calibration'] is None and r['warnings']


def test_images(web, gels):
    i = web.get('/api/imageinfo', params=dict(path=gels.gel)).json()
    assert (i['width'], i['height'], i['bits']) == (1200, 1100, 16)
    p = web.get('/api/image', params=dict(path=gels.gel, lo=230, hi=250))
    assert p.content[:4] == b'\x89PNG'


def test_errors_are_explained(web):
    r = web.post('/api/setup', json=dict(gel='/none.tif'))
    assert r.status_code == 400 and 'not found' in r.json()['detail']


def test_browse_and_upload(web, tmp_path):
    (tmp_path/'a.tif').touch(); (tmp_path/'b.txt').touch(); (tmp_path/'sub').mkdir()
    names = [e['name'] for e in web.get('/api/browse').json()['entries']]
    assert names == ['sub', 'a.tif']
    r = web.post('/api/upload', files=dict(file=('../../x.tif', io.BytesIO(b'1'))))
    assert Path(r.json()['path']).parent == (tmp_path/'.gelometer_uploads').resolve()
    assert web.post('/api/upload', files=dict(file=('x.sh', io.BytesIO(b'1')))).status_code == 400


def test_other_sites_are_refused(web):
    assert web.get('/api/health', headers={'host': 'evil.example'}).status_code == 403
    assert web.post('/api/analyze', content=json.dumps({}),
                    headers={'origin': 'http://evil.example'}).status_code == 403
