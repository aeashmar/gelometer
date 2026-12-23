"""Reading gel images."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import tifffile
from ..utility.data import GelImage, FULL

UM = {'micron': 1.0, 'microns': 1.0, 'um': 1.0, '\u00b5m': 1.0, '\\u00B5m': 1.0,
      'mm': 1e3, 'cm': 1e4, 'inch': 25400.0, 'in': 25400.0, 'nm': 1e-3}


def read_gel(path):
    """Read a grayscale or RGB .tif of 8 or 16 bits per channel."""
    path = Path(path)
    try:
        with tifffile.TiffFile(path) as f:
            page = f.pages[0]
            px, um = page.asarray(), _um_per_px(page, f.imagej_metadata)
            inverted = page.photometric == tifffile.PHOTOMETRIC.MINISWHITE
    except tifffile.TiffFileError as e:
        raise ValueError('%s can\u2019t be opened. It may be damaged or not a .tif '
                         'image.' % path.name) from e
    if px.ndim == 3 and px.shape[-1] in (3, 4):
        rgb = px[..., :3]
        # Screenshots and exports are often gray stored as RGB; keep it exact.
        px = rgb[..., 0] if (rgb == rgb[..., :1]).all() else \
            rgb@np.array([0.299, 0.587, 0.114])*1.0
        kind = rgb.dtype
    else:
        kind = px.dtype
    if px.ndim != 2: raise ValueError('%s isn\u2019t a single flat image.' % path.name)
    if kind not in (np.uint8, np.uint16):
        raise ValueError('%s can\u2019t be used. Save it as an 8-bit or 16-bit image.'
                         % path.name)
    out = (px.astype(np.float64)*(FULL/np.iinfo(kind).max)).astype(np.float32)
    return GelImage(path.name, FULL-out if inverted else out, um,
                    np.iinfo(kind).bits)


def _um_per_px(page, imagej):
    """Pixel size from the resolution tags, or None.

    ImageJ writes its unit in the description. Other programs use
    ResolutionUnit, where 72 or 96 per inch is a placeholder, not a size."""
    tag = page.tags.get('XResolution')
    if tag is None or not tag.value[0]: return None
    per_unit = tag.value[0]/tag.value[1]
    unit = (imagej or {}).get('unit')
    if unit: return UM[unit]/per_unit if unit in UM else None
    code = page.tags.get('ResolutionUnit')
    size = {2: 25400.0, 3: 1e4}.get(int(code.value) if code else 1)
    if size is None: return None
    return None if size/per_unit > 250 else size/per_unit
