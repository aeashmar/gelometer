"""Estimating the peaks of saturated bands."""
import dataclasses

import numpy as np
import pytest

from gelometer.algorithm.saturation import restore, saturated_runs, split_gaussian
from gelometer.commands.analyze import analyze
from gelometer.commands.export import export
from gelometer.commands.setup import new_session
from gelometer.files.tiff import read_gel

X = np.arange(200.)


@pytest.mark.parametrize('widths', [(10, 10), (14, 7), (6, 12)])
@pytest.mark.parametrize('left', [0.8, 0.5])
def test_a_clipped_band_is_recovered(widths, left):
    rng = np.random.default_rng(0)
    true = split_gaussian((300, 100, *widths), X)
    seen = np.minimum(true, 300*left)+rng.normal(0, 0.5, len(X))
    run = saturated_runs((true >= 300*left)*1.0)[0]
    out, how = restore(seen, run, 46)
    assert how.height == pytest.approx(300, rel=0.05)
    assert out.sum() == pytest.approx(true.sum(), rel=0.03)
    untouched = np.r_[0:run[0], run[1]+1:200]
    np.testing.assert_array_equal(out[untouched], seen[untouched])


def test_a_band_without_sides_is_not_estimated():
    assert restore(np.r_[np.zeros(80), np.full(40, 200.), np.zeros(80)], (80, 119), 46) is None
    assert restore(split_gaussian((300, 5, 9, 9), X).clip(0, 200), (0, 13), 46) is None


def test_dust_is_not_a_saturated_band():
    share = np.zeros(50); share[20:22] = 0.5; share[30:40] = 0.03
    assert saturated_runs(share) == []
    share[24:30] = 0.4
    assert saturated_runs(share) == [(20, 39)]


@pytest.fixture(scope='module')
def stretched(gels):
    """The synthetic gel, and a reader that returns it overexposed."""
    s, _ = new_session(gels.gel)
    # The spike filter shaves these narrow peaks where they are not saturated.
    s.settings = {'despike': False}
    img = read_gel(gels.gel)
    over = 255-np.clip((255-img.pixels)*2.4, 0, 255)
    return s, lambda p: dataclasses.replace(img, pixels=over.astype(np.float32))


def test_estimates_approach_the_unsaturated_gel(stretched):
    s, read = stretched
    true, seen = analyze(s).lanes, analyze(s, read)
    # One message for all the lanes.
    assert len(seen.warnings) == 1 and 'an estimate of their peaks' in seen.warnings[0]
    assert all(x.name in seen.warnings[0] for x in seen.lanes)
    for t, x in zip(true, seen.lanes):
        assert x.saturated and not t.saturated and t.estimated is None
        off = np.abs(x.bands.percent-t.bands.percent).max()
        assert off < 0.1 < np.abs(x.measured.percent-t.bands.percent).max()
        assert (x.estimated >= x.net).all() and x.gain_pct() > 0


def test_a_lane_that_keeps_its_background_gains_the_same_area(stretched):
    s, read = stretched
    a = analyze(s, read).lanes[0]
    lane = dataclasses.replace(s.lanes[0], background=False)
    b = analyze(dataclasses.replace(s, lanes=[lane]), read).lanes[0]
    assert (b.estimated-b.net).sum() == pytest.approx((a.estimated-a.net).sum(), rel=1e-3)


def test_it_can_be_switched_off_and_is_exported(stretched, tmp_path):
    s, read = stretched
    off = analyze(dataclasses.replace(s, settings={'estimate_saturated': False}), read)
    assert all(x.estimated is None and x.measured is None for x in off.lanes)
    assert 'too low' in off.warnings[0]
    export(s, tmp_path, read)
    text = (tmp_path/'band_fractions.csv').read_text('utf-8-sig')
    assert 'Monomer measured (%)' in text and text.count(',estimated,') == 5
    assert 'Lane 1 net estimated' in (tmp_path/'profiles.csv').read_text('utf-8-sig')
