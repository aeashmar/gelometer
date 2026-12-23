"""Data types passed between the folders."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict, fields, replace
from typing import Optional
import numpy as np

FULL = 255.0      # intensities are expressed on the 8-bit scale, as floats


class Warn(str):
    """A message about something the user has to check or do."""


@dataclass
class GelImage:
    """A gel image. `pixels` is scaled to 0-255 without rounding, so 16-bit
    images keep their precision and numbers stay comparable with ImageJ's
    8-bit profiles."""
    name: str
    pixels: np.ndarray            # rows x columns, float32, 0-255
    um_per_px: Optional[float]    # None if the file does not say
    bits: int

    @property
    def shape(self): return self.pixels.shape

    def flipped(self):
        """The image mirrored left to right."""
        return replace(self, pixels=self.pixels[:, ::-1])


@dataclass
class Lane:
    name: str
    x0: float                     # left and right edge, gel pixels
    x1: float
    max_n: Optional[int] = None   # number of species quantified; None: all
    background: bool = True       # subtract the background from this lane

    @staticmethod
    def numbered(n):
        """The names lanes have until they are given others."""
        return ['Lane %d' % (i+1) for i in range(n)]


@dataclass
class LadderLane:
    x0: float
    x1: float
    source: str = 'gel'           # image it is read from: 'gel' or 'ladder'
    polarity: str = 'dark'        # marker bands: 'dark' or 'light'


@dataclass
class Marker:
    kda: float
    y: float                      # gel pixels


@dataclass
class Session:
    """Everything needed to repeat an analysis. All positions are in pixels of
    the gel image as displayed (after any flip), including those of the ladder."""
    gel: str
    ladder: Optional[str] = None                # separate ladder image
    flip_gel: bool = False                      # mirror the image left to right
    flip_ladder: bool = False
    transform: Optional[list] = None            # 2x3, ladder px -> gel px
    um_per_px: float = 0.0
    dark_bands: bool = True                     # sample bands darker than gel
    top: float = 0.0                            # analyzed rows; distance is
    bottom: float = 0.0                         # measured from `top`
    lanes: list = field(default_factory=list)
    ladder_lane: Optional[LadderLane] = None
    ladder_kda: list = field(default_factory=list)
    markers: list = field(default_factory=list)
    species: list = field(default_factory=lambda: [
        'Monomer', 'Dimer', 'Trimer', 'Tetramer'])
    bounds_kda: list = field(default_factory=lambda: [13.5, 21, 33, 47, 65])
    settings: dict = field(default_factory=dict)      # changes to Config

    def to_dict(self): return asdict(self)

    @classmethod
    def from_dict(cls, d):
        s = cls(**{f.name: d[f.name] for f in fields(cls) if f.name in d})
        s.lanes = [_make(Lane, x) for x in s.lanes]
        # Earlier sessions had one background setting for the whole gel.
        s.settings = dict(s.settings)
        if s.settings.pop('background', True) is False:
            for x in s.lanes: x.background = False
        s.markers = [_make(Marker, x) for x in s.markers]
        if s.ladder_lane is not None:
            s.ladder_lane = _make(LadderLane, s.ladder_lane)
        return s


def _make(cls, d):
    if isinstance(d, cls): return d
    return cls(**{f.name: d[f.name] for f in fields(cls) if f.name in d})
