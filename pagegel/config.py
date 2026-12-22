"""Every setting of the analysis. A session stores the ones it changes, so an
exported session always reproduces its results."""
from __future__ import annotations
from dataclasses import dataclass, asdict, fields

# Marker weights (kDa), top of the gel to the bottom.
LADDERS = {
    'Bio-Rad Precision Plus (10-250)': [250, 150, 100, 75, 50, 37, 25, 20, 15, 10],
    'Thermo PageRuler (10-180)': [180, 130, 100, 70, 55, 40, 35, 25, 15, 10],
    'Thermo PageRuler Plus (10-250)': [250, 130, 100, 70, 55, 35, 25, 15, 10],
}
DEFAULT_LADDER = 'Bio-Rad Precision Plus (10-250)'


@dataclass
class Config:
    # ---- lane profiles
    average: str = 'mean'             # across the lane width: 'mean' or 'median'
    despike: bool = True              # Hampel filter for dust and specks
    hampel_half_mm: float = 0.46
    hampel_k: float = 4.0             # threshold in robust standard deviations
    hampel_floor: float = 1.0         # smallest deviation scale, 0-255 units

    # ---- background (each lane states whether it is subtracted)
    background_mm: float = 6.0        # must exceed the widest band's base

    # ---- saturated bands
    estimate_saturated: bool = True   # from the band's unsaturated sides
    saturated_reach_mm: float = 3.0   # most of each side that is fitted

    # ---- calibration
    calibration: str = 'cubic'        # 'linear', 'quadratic', 'cubic', 'pchip'

    # ---- band integration
    refine_mm: float = 1.0            # boundaries move to a minimum this close
    smooth_points: int = 15           # Savitzky-Golay window for placing them

    # ---- lane detection
    lane_min_mm: float = 2.0
    lane_fraction: float = 0.7        # part of a detected lane that is averaged

    # ---- ladder detection
    ladder_trend_mm: float = 4.0      # wider than a marker band
    ladder_min_gap_mm: float = 1.2    # closest two markers can be
    ladder_candidates: int = 24
    ladder_smoothness: float = 4.0    # weight of even spacing against height

    # ---- alignment of a separate ladder image
    align_max_shift: float = 0.12     # fraction of the gel's width and height
    align_max_deg: float = 3.0
    align_max_scale: float = 0.03

    def to_dict(self): return asdict(self)

    @classmethod
    def from_dict(cls, d):
        """A Config from saved or submitted values; unknown names are ignored
        and text is converted to each setting's type."""
        out = cls()
        for f in fields(cls):
            v = (d or {}).get(f.name)
            if v is None or v == '': continue
            default = getattr(out, f.name)
            if isinstance(default, bool):
                v = v if isinstance(v, bool) else str(v).lower() in ('1', 'true', 'yes')
            else:
                v = type(default)(v)
            setattr(out, f.name, v)
        return out
