"""Images for the page: a gel as an 8-bit PNG with a chosen contrast window."""
from __future__ import annotations
import io
import numpy as np
from PIL import Image
from ..utility.data import FULL


def window(pixels, lo, hi):
    """8-bit version of an image with `lo` shown black and `hi` white."""
    hi = max(hi, lo+1e-3)
    return (np.clip((pixels-lo)/(hi-lo), 0, 1)*FULL+0.5).astype(np.uint8)


def contrast_presets(pixels):
    """Contrast windows on the 0-255 scale. `faint` is a narrow window about
    the gel's own level, where an unlabeled ladder shows."""
    lo, mid, hi = np.percentile(pixels, [0.5, 50, 99.5])
    return dict(normal=[float(lo), float(max(hi, lo+1))],
                faint=[float(mid-5), float(mid+3)], full=[0.0, FULL])


def png(pixels, lo, hi):
    f = io.BytesIO()
    Image.fromarray(window(pixels, lo, hi)).save(f, 'PNG', compress_level=1)
    return f.getvalue()
