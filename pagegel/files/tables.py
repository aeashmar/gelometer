"""Results as .csv tables."""
from __future__ import annotations
import csv
import math
import numpy as np
from ..utility.data import FULL


def _cell(v, digits=5):
    if v is None or (isinstance(v, float) and not math.isfinite(v)): return ''
    return '%.*g' % (digits, v) if isinstance(v, (float, np.floating)) else str(v)


def _write(path, header, rows, digits=5):
    # utf-8-sig so that Excel recognizes the encoding of lane names.
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows([[_cell(v, digits) for v in r] for r in rows])
    return path


def write_profiles(path, result):
    """Distance, apparent weight, and each lane's intensity (as in the image)
    and net signal, from which the background is subtracted unless the lane is
    set to keep it. A lane with a saturated band has a further column in which
    the band's peak is estimated."""
    head, cols = ['distance_mm', 'mw_kda'], [result.dist, result.mw()]
    if result.ladder is not None:
        head.append('ladder signal'); cols.append(result.ladder)
    for x in result.lanes:
        head += [x.name+' intensity', x.name+' net']
        cols += [x.intensity, x.net]
        if x.estimated is not None:
            head.append(x.name+' net estimated'); cols.append(x.estimated)
    return _write(path, head, zip(*[map(float, c) for c in cols]), 6)


def write_raw(path, result):
    """Distance, apparent weight, and the intensity of the ladder and each lane
    as in the images: averaged across the lane and otherwise unprocessed."""
    head, cols = ['distance_mm', 'mw_kda'], [result.dist, result.mw()]
    if result.ladder_intensity is not None:
        head.append('ladder'); cols.append(result.ladder_intensity)
    for x in result.lanes: head.append(x.name); cols.append(x.intensity)
    return _write(path, head, zip(*[map(float, c) for c in cols]), 7)


def write_imagej(path, result):
    """The layout of an ImageJ multi-profile export: distance in microns, then
    the ladder and lanes as 0-255 intensities with dark bands low."""
    head, cols = ['Distance_(microns)'], [result.dist*1000]
    if result.ladder is not None:
        head.append('ladder'); cols.append(FULL-result.ladder)
    dark = result.session.dark_bands
    for x in result.lanes:
        head.append(x.name)
        cols.append(x.intensity if dark else FULL-x.intensity)
    return _write(path, head, zip(*[map(float, c) for c in cols]), 7)


def write_calibration(path, result):
    c = result.calibration
    return _write(path, ['mw_kda', 'distance_mm', 'fit_kda', 'deviation_pct'],
                  zip(*[map(float, v) for v in
                        (c.kda, c.d, c.mw(c.d), c.deviation_pct())]))


def _saturation(x):
    if not x.saturated: return ''
    return 'estimated' if x.measured else 'as measured'


def write_fractions(path, result):
    """One row per lane: percentage, area and peak weight of each species. Where
    a saturated band was estimated, the percentages as measured follow."""
    names = result.session.species
    head = ['lane']+['%s (%%)' % n for n in names]+['%s area' % n for n in names]
    head += ['%s peak (kDa)' % n for n in names]
    head += ['background subtracted', 'spikes removed', 'saturated rows',
             'saturated band']+['%s measured (%%)' % n for n in names]
    rows = []
    for x in result.lanes:
        b = x.bands
        peaks = [float(result.calibration.mw(p[0])) if p else None for p in b.peaks]
        rows.append([x.name, *map(float, b.percent), *map(float, b.areas), *peaks,
                     'yes' if x.subtracted else 'no', x.spikes, x.saturated,
                     _saturation(x),
                     *(map(float, x.measured.percent) if x.measured else ())])
    return _write(path, head, rows)
