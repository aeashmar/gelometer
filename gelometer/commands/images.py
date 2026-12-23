"""The images of a session, as the analysis sees them, and flipping them."""
from __future__ import annotations
from ..files.tiff import read_gel
from ..utility.data import Lane


def gel_image(s, read=read_gel):
    """The gel image, mirrored if the session says so."""
    img = read(s.gel)
    return img.flipped() if s.flip_gel else img


def ladder_image(s, read=read_gel):
    img = read(s.ladder)
    return img.flipped() if s.flip_ladder else img


def flip(s, which, read=read_gel):
    """Mirror the 'gel' or the 'ladder' image left to right.

    Lanes and a ladder read from the gel move with the gel, so its results do
    not change. The two images no longer correspond as they did, so a separate
    ladder image is aligned again. Returns messages.
    """
    # align reads images through this module, so it is imported when needed.
    from .align import align
    if which == 'ladder':
        if not s.ladder: return []
        s.flip_ladder = not s.flip_ladder
    else:
        s.flip_gel = not s.flip_gel
        _mirror(s, gel_image(s, read).shape[1])
    if not s.ladder: return []
    on_gel = s.ladder_lane is not None and s.ladder_lane.source == 'gel'
    kept = s.ladder_lane, s.markers
    said = align(s, read)
    if on_gel: s.ladder_lane, s.markers = kept
    return said


def _mirror(s, width):
    lanes = s.lanes+([s.ladder_lane] if s.ladder_lane else [])
    for x in lanes: x.x0, x.x1 = width-x.x1, width-x.x0
    unnamed = [x.name for x in s.lanes] == Lane.numbered(len(s.lanes))
    s.lanes.sort(key=lambda x: x.x0)
    # Names given by the user stay with their samples; numbers run left to right.
    if unnamed:
        for x, name in zip(s.lanes, Lane.numbered(len(s.lanes))): x.name = name
