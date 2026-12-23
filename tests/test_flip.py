"""Mirroring the gel or the ladder image."""
import copy

import numpy as np
import tifffile

from gelometer.cli import main
from gelometer.commands.analyze import analyze
from gelometer.commands.images import flip, gel_image
from gelometer.commands.setup import new_session
from gelometer.files.session import read_session


def mirrored(path, out):
    with tifffile.TiffFile(path) as f: px = f.asarray()
    tifffile.imwrite(out, px[:, ::-1], imagej=True, resolution=(1/65, 1/65),
                     metadata={'unit': 'micron'})
    return str(out)


def percents(s): return {x.name: x.bands.percent for x in analyze(s).lanes}


def test_flipping_the_gel_keeps_every_lane_with_its_sample(gels):
    s, _ = new_session(gels.gel)
    for x, n in zip(s.lanes, 'ABCDE'): x.name = n
    before, start = percents(s), copy.deepcopy(s)
    flip(s, 'gel')
    assert [x.name for x in s.lanes] == list('EDCBA')
    assert s.ladder_lane.x0 > s.lanes[-1].x1                    # now on the right
    after = percents(s)
    for n in before: np.testing.assert_allclose(after[n], before[n], atol=0.3)
    flip(s, 'gel')
    a, b = s.to_dict(), start.to_dict()
    np.testing.assert_allclose([[x['x0'], x['x1']] for x in a.pop('lanes')],
                               [[x['x0'], x['x1']] for x in b.pop('lanes')])
    a.pop('ladder_lane'); b.pop('ladder_lane')
    assert a == b


def test_unnamed_lanes_are_numbered_left_to_right_again(gels):
    s, _ = new_session(gels.gel)
    flip(s, 'gel')
    assert [x.name for x in s.lanes] == ['Lane %d' % i for i in range(1, 6)]
    assert np.all(np.diff([x.x0 for x in s.lanes]) > 0)


def test_flipping_a_mirrored_gel_lets_the_ladder_image_align(gels, tmp_path):
    s, _ = new_session(gels.gel, gels.ladder)
    m, said = new_session(mirrored(gels.gel, tmp_path/'m.tif'), gels.ladder)
    assert 'Couldn\u2019t align' in said[0] and 'Flip' in said[0]
    said = flip(m, 'gel')
    assert 'aligned with the gel' in said[0]
    np.testing.assert_allclose(gel_image(m).pixels, gel_image(s).pixels)
    np.testing.assert_allclose([k.y for k in m.markers], [k.y for k in s.markers], atol=1)


def test_both_images_can_be_flipped(gels):
    s, _ = new_session(gels.gel, gels.ladder)
    want = [k.y for k in s.markers]
    flip(s, 'gel')
    said = flip(s, 'ladder')
    assert 'aligned with the gel' in said[0]
    np.testing.assert_allclose([k.y for k in s.markers], want, atol=2)


def test_command_line_and_saved_sessions(gels, tmp_path):
    main(['run', '--gel', mirrored(gels.gel, tmp_path/'m.tif'), '--ladder', gels.ladder,
          '--flip-gel', '--out', str(tmp_path/'o')])
    s = read_session(tmp_path/'o'/'session.json')
    assert s.flip_gel and not s.flip_ladder and len(s.markers) == 10
