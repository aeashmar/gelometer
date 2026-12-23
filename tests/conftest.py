"""Shared fixtures: synthetic gels whose bands, ladder and placement are known."""
from types import SimpleNamespace

import numpy as np
import pytest
import tifffile
from scipy.ndimage import gaussian_filter

from gelometer.algorithm import registration as R

KDA = [250, 150, 100, 75, 50, 37, 25, 20, 15, 10]
UM = 65.0
ROWS = np.array([300, 335, 382, 428, 512, 582, 690, 760, 832, 900.])   # on the gel
AREAS = np.array([0.6, 0.25, 0.1, 0.05])


def add_band(img, y, x0, x1, height, sigma=6.0):
    yy = np.arange(img.shape[0])[:, None]
    xx = np.arange(img.shape[1])[None, :]
    edge = 1/(1+np.exp(-(xx-x0)/2))/(1+np.exp((xx-x1)/2))
    img += height*np.exp(-0.5*((yy-y)/sigma)**2)*edge


def write_tif(path, dark):
    """Save bands-positive data as ImageJ would: 16 bits, bands dark."""
    px = np.clip((245-dark)*257, 0, 65535).astype(np.uint16)
    tifffile.imwrite(path, px, imagej=True, resolution=(1/UM, 1/UM),
                     metadata={'unit': 'micron'})
    return str(path)


@pytest.fixture(scope='session')
def gels(tmp_path_factory):
    """A stain-free gel with a faint light ladder, and a stained ladder image
    of the same gel, shifted, turned and noisy."""
    rng = np.random.default_rng(1)
    d = tmp_path_factory.mktemp('gels')
    shape = (1100, 1200)
    gel = np.zeros(shape)
    for y in ROWS: add_band(gel, y, 60, 150, -1.2, 5)
    # Four species midway between boundaries, with known area fractions.
    c = np.polyfit(np.log10(KDA), ROWS, 5)
    where = np.polyval(c, np.log10([16.5, 26, 40, 55]))
    lanes = [(200+130*i, 285+130*i) for i in range(5)]
    for k, (a, b) in enumerate(lanes):
        for y, f in zip(where, AREAS): add_band(gel, y, a, b, (100+12*k)*f/0.6, 7)
    gel[1010:1040] += 150                                   # dye front
    for x in range(60, 1200, 130): gel[40:200, x:x+12] += 90      # wells
    gel += gaussian_filter(rng.normal(0, 1.2, shape), 0.7)
    for y, x in rng.integers([210, 40], [1000, 1150], (60, 2)): gel[y:y+3, x:x+3] += 60
    true = R.placement(shape, dx=9, dy=24, deg=-0.8, scale=1.0)       # ladder -> gel
    full = np.zeros(shape)
    for i, y in enumerate(ROWS): add_band(full, y, 60, 150, 40+20*(i % 3), 6)
    ladder = R.warp(full, R.invert(true), shape, fill=0)+30
    ladder = ladder+gaussian_filter(rng.normal(0, 3, shape), 0.7)
    return SimpleNamespace(gel=write_tif(d/'gel.tif', gel), true=true, lanes=lanes,
                           ladder=write_tif(d/'ladder.tif', ladder), where=where)
