"""Detection, placement and integration on gels with known answers."""
import numpy as np
import pytest

from conftest import AREAS, KDA, ROWS, UM
from gelometer.algorithm import registration as R
from gelometer.algorithm.calibration import fit_calibration
from gelometer.algorithm.ladder import detect_markers
from gelometer.algorithm.profiles import hampel, rolling_background
from gelometer.commands.analyze import analyze
from gelometer.commands.setup import new_session
from gelometer.utility.data import Warn


@pytest.fixture(scope='module')
def session(gels): return new_session(gels.gel, gels.ladder)


def test_lanes_and_rows_are_found(gels, session):
    s, _ = session
    assert s.um_per_px == pytest.approx(UM, rel=1e-4)
    assert 200 <= s.top < 290 and 910 < s.bottom <= 1010
    assert len(s.lanes) == 5
    for x, (a, b) in zip(s.lanes, gels.lanes):
        assert (x.x0+x.x1)/2 == pytest.approx((a+b)/2, abs=6)
        assert a < x.x0 < x.x1 < b


def test_ladder_image_is_placed(gels, session):
    s, said = session
    assert 'aligned with the gel' in said[0], said
    # Compared down the ladder lane, the only place where it matters.
    pts = R.apply(R.invert(gels.true), [(105, y) for y in ROWS])
    np.testing.assert_allclose(R.apply(s.transform, pts)[:, 1], ROWS, atol=3)
    np.testing.assert_allclose([m.y for m in s.markers], ROWS, atol=3)


def test_faint_ladder_is_read_without_a_ladder_image(gels):
    s, _ = new_session(gels.gel)
    assert (s.ladder_lane.source, s.ladder_lane.polarity) == ('gel', 'light')
    np.testing.assert_allclose([m.y for m in s.markers], ROWS, atol=3)


def test_dark_ladder_on_the_same_gel(gels):
    s, _ = new_session(gels.ladder)
    assert (s.ladder_lane.source, s.ladder_lane.polarity) == ('gel', 'dark')
    assert s.lanes == []                      # the ladder is not a sample
    want = R.apply(R.invert(gels.true), [(105, y) for y in ROWS])[:, 1]
    np.testing.assert_allclose([m.y for m in s.markers], want, atol=3)


def test_fractions_recover_the_true_areas(session):
    # The background follows the lower edge of the noise, which adds a little
    # area everywhere and so favors small bands by a point or two.
    for x in analyze(session[0]).lanes:
        np.testing.assert_allclose(x.bands.percent, 100*AREAS, atol=2.5)


def test_missing_ladder_image_match_is_reported(gels, tmp_path):
    from conftest import write_tif
    rng = np.random.default_rng(0)
    blank = write_tif(tmp_path/'blank.tif', rng.normal(5, 1, (1100, 1200)))
    s, said = new_session(gels.gel, blank)
    assert isinstance(said[0], Warn)
    assert s.markers == [] and 'No ladder detected' in said[0]
    assert any('at least two ladder markers' in w for w in analyze(s).warnings)


def test_placements_compose_and_landmarks_recover_them():
    m = R.placement((100, 200), 5, -3, 2.5, 1.02)
    p = np.array([[10, 20], [150, 30], [90, 80.]])
    np.testing.assert_allclose(R.apply(R.invert(m), R.apply(m, p)), p)
    np.testing.assert_allclose(R.from_landmarks(p, R.apply(m, p)), m, atol=1e-9)
    np.testing.assert_allclose(R.from_landmarks(p[:1], p[:1]+4), [[1, 0, 4], [0, 1, 4]])
    d = R.describe(m)
    assert (d['deg'], d['scale']) == (pytest.approx(2.5), pytest.approx(1.02))


def test_warp_moves_pixels_where_the_placement_says():
    img = np.zeros((80, 120)); img[30:33, 50:53] = 1
    m = R.placement(img.shape, 12, 7, 0, 1)
    y, x = np.argwhere(R.warp(img, m, img.shape, 0) > 0.5).mean(0)
    np.testing.assert_allclose([x, y], R.apply(m, [(51, 31)])[0], atol=0.01)


@pytest.mark.parametrize('method', ['linear', 'quadratic', 'cubic', 'pchip'])
def test_calibration_inverts(method):
    d = np.array([3, 6, 10, 15, 21, 30.])
    c = fit_calibration(d[::-1], 10**(2.4-0.05*d[::-1]), method)
    assert c.r2 == pytest.approx(1) and c.monotonic
    assert c.mw(c.distance(40)) == pytest.approx(40, rel=1e-3)


def test_calibration_refuses_swapped_markers():
    with pytest.raises(ValueError, match='decrease'):
        fit_calibration([1, 2, 3, 4, 5], [100, 50, 75, 25, 10])


def test_too_few_bands_are_not_forced_onto_the_ladder():
    y = np.zeros(600); y[[100, 200]] = 5
    assert detect_markers(y, 0.065, KDA)[0] is None


def test_spikes_go_and_bands_stay():
    x = np.arange(400.)
    band = 50*np.exp(-0.5*((x-200)/12)**2)
    dirty = band.copy(); dirty[60:62] += 40
    clean, n = hampel(dirty, 7)
    assert n >= 2 and np.abs(clean[55:67]).max() < 2
    assert clean.max() == pytest.approx(50, abs=1)
    net = band+10-rolling_background(band+10, 92)
    assert net.sum() == pytest.approx(band.sum(), rel=0.02)
