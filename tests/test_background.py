"""Background subtraction chosen per lane, and the raw profiles."""
import csv

import numpy as np
import pytest

from gelometer.algorithm.profiles import lane_profile
from gelometer.commands.analyze import analyze
from gelometer.commands.export import export, export_raw
from gelometer.commands.images import gel_image
from gelometer.commands.setup import new_session
from gelometer.utility.data import Session


def table(path):
    with open(path, encoding='utf-8-sig', newline='') as f: rows = list(csv.reader(f))
    return rows[0], rows[1:]


def test_only_the_chosen_lane_keeps_its_background(gels):
    s, _ = new_session(gels.gel)
    before = analyze(s).lanes
    s.lanes[1].background = False
    after = analyze(Session.from_dict(s.to_dict())).lanes
    assert [x.subtracted for x in after] == [True, False, True, True, True]
    np.testing.assert_array_equal(after[1].net, after[1].signal)
    assert after[1].bands.areas.sum() > before[1].bands.areas.sum()
    for i in (0, 2, 3, 4):
        np.testing.assert_array_equal(after[i].net, before[i].net)
        np.testing.assert_array_equal(after[i].bands.percent, before[i].bands.percent)


def test_an_earlier_session_without_background_keeps_that_choice(gels):
    s, _ = new_session(gels.gel)
    d = s.to_dict()
    for x in d['lanes']: del x['background']
    d['settings'] = {'background': False, 'refine_mm': 0.5}
    old = Session.from_dict(d)
    assert not any(x.background for x in old.lanes)
    assert old.settings == {'refine_mm': 0.5}
    assert d['settings']['background'] is False         # the input is not changed


@pytest.mark.parametrize('separate', [False, True])
def test_raw_profiles_are_the_image_itself(gels, tmp_path, separate):
    s, _ = new_session(gels.gel, gels.ladder if separate else None)
    s.lanes[0].background = False                       # must not matter here
    head, rows = table(export_raw(s, tmp_path))
    assert head == ['distance_mm', 'mw_kda', 'ladder']+[x.name for x in s.lanes]
    assert [p.name for p in tmp_path.iterdir()] == ['profiles_raw.csv']
    px, top = gel_image(s).pixels, int(round(s.top))
    for k, x in enumerate(s.lanes):
        want = lane_profile(px, x.x0, x.x1, top, top+len(rows), 'mean')
        np.testing.assert_allclose([float(r[3+k]) for r in rows], want, atol=1e-3)
    # Marker bands are light on the gel and dark in the stained ladder image.
    ladder = np.array([float(r[2]) for r in rows])
    at = [int(round(m.y))-top for m in s.markers]
    away = np.median(ladder)
    assert (np.mean(ladder[at]) < away) == separate


def test_the_full_export_records_the_choice(gels, tmp_path):
    s, _ = new_session(gels.gel)
    s.lanes[2].background = False
    paths, _ = export(s, tmp_path)
    assert tmp_path/'profiles_raw.csv' in paths
    head, rows = table(tmp_path/'band_fractions.csv')
    k = head.index('background subtracted')
    assert [r[k] for r in rows] == ['yes', 'yes', 'no', 'yes', 'yes']
