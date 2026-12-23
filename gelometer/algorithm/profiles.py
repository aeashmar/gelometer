"""Lane profiles: averaging across a lane, removing spikes, and background."""
from __future__ import annotations
import numpy as np
from scipy.ndimage import grey_opening, uniform_filter1d
from scipy.signal import medfilt
from ..utility.data import FULL


def signal_image(pixels, dark_bands=True):
    """Intensity with bands positive: inverted when the bands are dark."""
    return FULL - pixels if dark_bands else pixels


def odd(n, least=3):
    """The nearest odd whole number, at least `least`."""
    return max(int(round(n)) | 1, least)


def columns(x0, x1, width):
    """The pixel columns [a, b) of a lane, at least one, inside the image."""
    a = int(np.clip(round(min(x0, x1)), 0, width-1))
    return a, int(np.clip(round(max(x0, x1)), a+1, width))


def lane_profile(image, x0, x1, top, bottom, average='mean'):
    """Average across the lane for each row in [top, bottom)."""
    a, b = columns(x0, x1, image.shape[1])
    strip = image[int(round(top)):int(round(bottom)), a:b]
    return (np.median if average == 'median' else np.mean)(strip, axis=1
                                                           ).astype(float)


def hampel(y, half, k=4.0, floor=1.0, passes=2):
    """Replace isolated spikes with the running median.

    half   half window in points; must be narrower than half a band
    floor  smallest deviation scale, so quiet regions are left alone
    Returns the profile and the number of points replaced.
    """
    y, n = y.copy(), 0
    for _ in range(passes):
        med = medfilt(y, 2*half+1)
        mad = 1.4826*medfilt(np.abs(y-med), 2*half+1)
        bad = np.abs(y-med) > k*np.maximum(mad, floor)
        y[bad] = med[bad]
        n += int(bad.sum())
    return y, n


def rolling_background(y, width):
    """Rolling-ball-type background: greyscale opening, then a moving average.
    `width` in points must exceed the base of the widest band."""
    w = odd(width)
    b = uniform_filter1d(grey_opening(y, size=w, mode='nearest'), w, mode='nearest')
    return np.minimum(b, y)
