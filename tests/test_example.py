"""Agreement with the ImageJ profiles and notebook in example_data."""
import csv
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from gelometer.commands.analyze import analyze
from gelometer.commands.export import export
from gelometer.commands.setup import new_session
from gelometer.files.tiff import read_gel
from gelometer.utility.data import Lane, LadderLane, Marker, Session

DATA = Path(__file__).parents[1]/'example_data'
GEL = DATA/'EDA-bLG-SDS-PAGE_StainFree.tif'
LADDER = DATA/'EDA-bLG-SDS-PAGE_Ladder.tif'
IMAGEJ = DATA/'EDA-bLG-SDS-PAGE_StainFree-Transformed.tif'
pytestmark = pytest.mark.skipif(not GEL.exists(), reason='example data not present')

# The single-pixel columns and first row that were traced in ImageJ.
COLUMNS = {'bLG': 261, '3x-EDA': 389, '9x-EDA': 517, '15x-EDA': 645, '24x-EDA': 776,
           '15x-EA': 897}
TOP = 324
KDA = [250, 150, 100, 75, 50, 37, 25, 20, 15, 10]
# SDS-PAGE_densitometry.ipynb: ladder distances (mm) and fractions (%).
D_LADDER = [3.27, 5.50, 8.71, 11.85, 17.35, 21.86, 29.00, 33.91, 38.88, 43.20]
FRACTIONS = {'bLG': [92.6, 7.4, 0, 0], '3x-EDA': [81.6, 13.5, 4.4, 0.5],
             '9x-EDA': [67.4, 21.4, 8.8, 2.5], '15x-EDA': [63.6, 24.3, 8.1, 4.0],
             '24x-EDA': [61.5, 27.2, 7.8, 3.5], '15x-EA': [63.4, 24.2, 8.3, 4.0]}


def imagej_session():
    dx = 0.065457877
    lanes = [Lane(n, x, x+1, 2 if n == 'bLG' else None) for n, x in COLUMNS.items()]
    marks = [Marker(k, TOP+round(d/dx)) for k, d in zip(KDA, D_LADDER)]
    return Session(gel=str(IMAGEJ), um_per_px=dx*1000, top=TOP, bottom=TOP+705,
                   lanes=lanes, ladder_lane=LadderLane(125, 126), ladder_kda=KDA,
                   markers=marks)


def test_profiles_are_those_of_imagej(tmp_path):
    export(imagej_session(), tmp_path)
    ours = list(csv.reader(open(tmp_path/'profiles_imagej.csv', encoding='utf-8-sig')))
    theirs = list(csv.reader(open(DATA/'oligomer-data.csv', encoding='utf-8-sig')))
    assert ours[0] == theirs[0]
    a, b = np.array(ours[1:], float), np.array(theirs[1:], float)
    assert a.shape == b.shape
    np.testing.assert_allclose(a[:, 1:], b[:, 1:], atol=1e-3)
    np.testing.assert_allclose(a[:, 0], b[:, 0], atol=0.5)       # microns


def test_fractions_are_those_of_the_notebook():
    r = analyze(imagej_session())
    assert r.calibration.r2 == pytest.approx(0.9981, abs=1e-4)
    for x in r.lanes:
        # The notebook did not correct bLG, which is saturated.
        b = x.measured or x.bands
        np.testing.assert_allclose(b.percent, FRACTIONS[x.name], atol=0.06,
                                   err_msg=x.name)
    assert [x.name for x in r.lanes if x.measured] == ['bLG']


@pytest.mark.parametrize('lane', range(1, 6))
def test_clipped_copies_of_real_bands_are_recovered(lane):
    s, _ = new_session(GEL)
    s.lanes = [s.lanes[lane]]
    img, true = read_gel(GEL), analyze(s).lanes[0].bands
    a, b = int(s.lanes[0].x0), int(s.lanes[0].x1)
    peak = np.percentile(255-img.pixels[700:1000, a:b], 99.5)
    for left in (0.85, 0.7, 0.55):                        # of the band's height
        px = 255-np.clip((255-img.pixels)*255/(peak*left), 0, 255)
        x = analyze(s, lambda p: replace(img, pixels=px)).lanes[0]
        assert np.abs(x.bands.percent-true.percent).max() < 0.8
        assert not any(r.rough for r in x.restored)


def test_automatic_analysis_of_the_raw_images_is_close():
    s, said = new_session(GEL, LADDER)
    assert 'aligned with the gel' in said[0]
    r = analyze(s)
    assert len(r.lanes) == 6 and r.calibration.r2 > 0.997
    for x, n in list(zip(r.lanes, COLUMNS))[1:]:          # bLG is saturated
        np.testing.assert_allclose(x.bands.percent, FRACTIONS[n], atol=1.6, err_msg=n)
    assert [bool(x.saturated) for x in r.lanes] == [True]+[False]*5


def test_faint_ladder_on_the_gel_agrees_with_the_placed_image():
    a, _ = new_session(GEL)
    b, _ = new_session(GEL, LADDER)
    assert a.ladder_lane.polarity == 'light'
    off = np.array([p.y-q.y for p, q in zip(a.markers, b.markers)])
    assert np.abs(off[:-1]).max() < 6                     # px; 10 kDa shows dark
