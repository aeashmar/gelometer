"""Reading images and sessions, and the exported files."""
import json

import numpy as np
import pytest
import tifffile

from gelometer.cli import main
from gelometer.config import Config
from gelometer.files.session import read_session
from gelometer.files.tiff import read_gel


def test_bit_depths_agree_and_keep_precision(tmp_path):
    a = np.arange(0, 65536, 257, dtype=np.uint16).reshape(16, 16)
    tifffile.imwrite(tmp_path/'a.tif', a)
    tifffile.imwrite(tmp_path/'b.tif', (a//257).astype(np.uint8))
    tifffile.imwrite(tmp_path/'c.tif', np.dstack([(a//257).astype(np.uint8)]*3),
                     photometric='rgb')
    tifffile.imwrite(tmp_path/'d.tif', 65535-a, photometric='miniswhite')
    for n in 'abcd':
        np.testing.assert_allclose(read_gel(tmp_path/(n+'.tif')).pixels, a/257, atol=1e-4)
    tifffile.imwrite(tmp_path/'e.tif', a+1)
    assert read_gel(tmp_path/'e.tif').pixels[0, 0] == pytest.approx(1/257)


@pytest.mark.parametrize('kw,want', [
    (dict(imagej=True, resolution=(1/50, 1/50), metadata={'unit': 'um'}), 50),
    (dict(resolution=(200, 200), resolutionunit='CENTIMETER'), 50),
    (dict(resolution=(72, 72), resolutionunit='INCH'), None),
    (dict(), None)])
def test_pixel_size(tmp_path, kw, want):
    tifffile.imwrite(tmp_path/'a.tif', np.zeros((8, 8), np.uint16), **kw)
    got = read_gel(tmp_path/'a.tif').um_per_px
    assert got is None if want is None else got == pytest.approx(want, rel=1e-3)


def test_unsupported_images_are_refused(tmp_path):
    tifffile.imwrite(tmp_path/'a.tif', np.zeros((8, 8), np.float32))
    with pytest.raises(ValueError, match='8-bit or 16-bit'): read_gel(tmp_path/'a.tif')


def test_config_converts_and_ignores():
    c = Config.from_dict(dict(background_mm='4', despike='false', refine_mm='', junk=1))
    assert (c.background_mm, c.despike, c.refine_mm) == (4.0, False, 1.0)


def test_run_then_export_repeats_the_analysis(gels, tmp_path, capsys):
    main(['run', '--gel', gels.gel, '--ladder', gels.ladder, '--out', str(tmp_path/'a'),
          '--names', *'ABCDE'])
    names = {p.name for p in (tmp_path/'a').iterdir()}
    assert {'profiles.csv', 'profiles_imagej.csv', 'band_fractions.csv', 'session.json',
            'ladder_calibration.csv', 'gel.pdf', 'lane_profiles.png'} <= names
    main(['export', '--session', str(tmp_path/'a'/'session.json'), '--out', str(tmp_path/'b')])
    for n in ('profiles.csv', 'band_fractions.csv'):
        assert (tmp_path/'a'/n).read_bytes() == (tmp_path/'b'/n).read_bytes()


def test_moved_images_are_found_beside_the_session(gels, tmp_path):
    (tmp_path/'out').mkdir()
    (tmp_path/'gel.tif').write_bytes(open(gels.gel, 'rb').read())
    p = tmp_path/'out'/'session.json'
    p.write_text(json.dumps(dict(gel='/gone/gel.tif')))
    assert read_session(p).gel == str((tmp_path/'gel.tif').resolve())
