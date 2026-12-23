"""Placing a separately acquired ladder image on the gel image.

A placement is a 2x3 matrix M that takes ladder pixels to gel pixels,
(x, y) = M[:, :2] @ (x', y') + M[:, 2].
"""
from __future__ import annotations
import numpy as np
from scipy import ndimage as ndi
from scipy.optimize import minimize
from scipy.signal import fftconvolve


def placement(shape, dx=0.0, dy=0.0, deg=0.0, scale=1.0):
    """Rotate and scale about the center of an image of `shape`, then shift."""
    c = np.array([shape[1], shape[0]])/2.0
    t = np.deg2rad(deg)
    a = scale*np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    return np.column_stack([a, c+(dx, dy)-a@c])


def apply(m, xy):
    """Transform points given as an N x 2 array of (x, y)."""
    m = np.asarray(m, float)
    return np.atleast_2d(xy)@m[:, :2].T+m[:, 2]


def invert(m):
    a = np.linalg.inv(np.asarray(m, float)[:, :2])
    return np.column_stack([a, -a@np.asarray(m, float)[:, 2]])


def describe(m):
    """Rotation (degrees), scale, and shear-free fit of a placement."""
    m = np.asarray(m, float)
    return dict(deg=float(np.rad2deg(np.arctan2(m[1, 0], m[0, 0]))),
                scale=float(np.sqrt(abs(np.linalg.det(m[:, :2])))))


def warp(pixels, m, shape, fill=np.nan):
    """Resample a ladder image onto the gel's pixel grid. Pixels the ladder
    image does not cover are `fill`."""
    b = invert(m)
    # affine_transform works in (row, column) order.
    return ndi.affine_transform(
        pixels, b[::-1, :2][:, ::-1], offset=b[::-1, 2], output_shape=shape,
        order=1, mode='constant', cval=fill, output=np.float32)


def from_landmarks(ladder_xy, gel_xy):
    """Least-squares placement from matching points: one pair gives a shift,
    two or more a shift, rotation and uniform scale."""
    p, q = np.atleast_2d(ladder_xy).astype(float), np.atleast_2d(gel_xy).astype(float)
    if p.shape != q.shape or not len(p):
        raise ValueError('Each landmark needs a point in both images.')
    if len(p) == 1:
        return np.column_stack([np.eye(2), (q-p)[0]])
    pc, qc = p.mean(0), q.mean(0)
    a, b = p-pc, q-qc
    size = (a**2).sum()
    if size < 1: raise ValueError('Choose landmarks in different places.')
    c, s = (a*b).sum()/size, (a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]).sum()/size
    r = np.array([[c, -s], [s, c]])
    return np.column_stack([r, qc-r@pc])


def band_map(signal, um_per_px, limit, blur_mm=0.12):
    """Emphasize horizontal bands: smooth along the band, subtract the local
    level down the lane, and clip so that no single feature dominates."""
    mm = 1000.0/um_per_px
    s = ndi.gaussian_filter(ndi.median_filter(signal, (3, 7)), (blur_mm*mm, 0.5*mm))
    s = s-ndi.gaussian_filter1d(s, 0.9*mm, axis=0)
    return np.clip(s/limit, -1, 1)


def align_ladder(gel, ladder, um_per_px, box, start_scale=1.0, max_shift=0.12,
                 max_deg=3.0, max_scale=0.03):
    """Place a ladder image using the faint light bands the ladder leaves on a
    stain-free gel.

    gel      gel image, bands positive (so the faint ladder is negative)
    ladder   ladder image, marker bands positive
    box      (x0, x1, y0, y1) around the ladder's bands in the ladder image
    Returns the placement and the correlation of the two band maps. About 0.3
    or more indicates a match; unrelated images give less than about 0.15.
    """
    x0, x1, y0, y1 = [int(v) for v in box]
    lad = band_map(ladder, um_per_px*start_scale, 1.0)[y0:y1, x0:x1]
    lad = np.clip(lad/max(np.percentile(lad, 97), 1e-6), 0, 1)
    light = np.clip(-band_map(gel, um_per_px, 0.6), -0.3, 1)
    yy, xx = np.mgrid[y0:y1:2, x0:x1:3]
    val = lad[::2, ::3]-lad.mean()
    center = np.array([(x0+x1)/2, (y0+y1)/2])
    pts = np.column_stack([xx.ravel(), yy.ravel()])-center

    def score(p):
        # The bands constrain rotation weakly, so prefer less of it.
        return match(p)-0.01*p[2]**2

    def match(p):
        t = np.deg2rad(p[2]); s = p[3]
        x = center[0]+p[0]+s*(np.cos(t)*pts[:, 0]-np.sin(t)*pts[:, 1])
        y = center[1]+p[1]+s*(np.sin(t)*pts[:, 0]+np.cos(t)*pts[:, 1])
        g = ndi.map_coordinates(light, [y, x], order=1, mode='constant')
        return _correlation(g, val.ravel())

    reach = np.array([max_shift*gel.shape[1], max_shift*gel.shape[0]])
    starts = []
    for s in start_scale*np.linspace(1-max_scale, 1+max_scale, 7):
        for deg in np.linspace(-max_deg, max_deg, 7):
            starts += _best_shifts(light, lad, center, reach, deg, s)
    starts.sort(key=lambda r: -r[0])
    best = None
    for _, p in starts[:6]:
        # Steps of a few pixels, half a degree and 1%.
        simplex = np.array([p]+[np.add(p, e) for e in np.diag([4, 4, .5, .01])])
        r = minimize(lambda q: -score(q), p, method='Nelder-Mead',
                     options=dict(initial_simplex=simplex, maxiter=300,
                                  xatol=1e-3, fatol=1e-5))
        if best is None or -r.fun > best[0]: best = (-r.fun, r.x)
    p = best[1]
    a = placement((0, 0), deg=p[2], scale=p[3])[:, :2]
    return np.column_stack([a, center+p[:2]-a@center]), match(p)


def snap_to_bands(gel, m, x0, x1, marker_y, um_per_px, reach_mm=0.6):
    """Refine a placement by matching each marker to the faint band under it.

    gel       gel image, bands positive (the faint ladder is negative)
    x0, x1    ladder lane in the ladder image; marker_y its marker rows there
    Only the vertical shift and the scale change. The lane is far taller than
    it is wide, so the bands say little about rotation or sideways position.
    Returns (placement, number of markers matched, their median remaining
    offset in mm); the placement is unchanged if fewer than four match.
    """
    mm, m = 1000.0/um_per_px, np.asarray(m, float)
    light = -band_map(gel, um_per_px, 1.0, blur_mm=0.08)
    reach = int(reach_mm*mm)
    at = apply(m, [((x0+x1)/2, y) for y in marker_y])
    half = (x1-x0)*describe(m)['scale']/2
    was, now = [], []
    for x, y in at:
        a, b, r = int(x-half), int(x+half)+1, int(round(y))
        if a < 0 or b > gel.shape[1] or r-reach < 0 or r+reach >= len(gel):
            continue
        near = np.median(light[r-reach:r+reach+1, a:b], axis=1)
        k = int(np.argmax(near))
        # A maximum at the end of the window is the flank of something else.
        if 0 < k < 2*reach and near[k] > 0.12:
            was.append(y); now.append(r-reach+k)
    if len(was) < 4: return m, len(was), float('nan')
    was, now = np.array(was), np.array(now, float)
    good = np.ones(len(was), bool)
    for _ in range(4):
        slope, start = np.polyfit(was[good], now[good], 1)
        off = np.abs(slope*was+start-now)
        good = off <= max(2.5*np.median(off), 0.05*mm)
        if good.sum() < 4: return m, int(good.sum()), float('nan')
    # Scale about the middle of the lane, then shift.
    pivot = np.array([at[:, 0].mean(), was[good].mean()])
    to = np.array([pivot[0], slope*pivot[1]+start])
    return (np.column_stack([slope*m[:, :2], slope*(m[:, 2]-pivot)+to]),
            int(good.sum()), float(np.median(off[good])/mm))


def _correlation(a, b):
    a = a-a.mean()
    return float((a*b).sum()/np.sqrt((a*a).sum()*(b*b).sum()+1e-9))


def _best_shifts(light, lad, center, reach, deg, scale, step=4):
    """The best few shifts at one rotation and scale, by cross-correlation of
    maps reduced by `step`."""
    turned = ndi.zoom(ndi.rotate(lad, -deg, reshape=False, order=1),
                      scale/step, order=1)
    turned = turned-turned.mean()
    small = ndi.zoom(light, 1/step, order=1)
    pad = [int(np.ceil(r/step))+2 for r in reach[::-1]]
    small = np.pad(small, [(p, p) for p in pad])
    h, w = turned.shape
    num = fftconvolve(small, turned[::-1, ::-1], 'valid')
    one = np.ones_like(turned)
    mean = fftconvolve(small, one, 'valid')/one.size
    var = fftconvolve(small**2, one, 'valid')-one.size*mean**2
    corr = num/np.sqrt(np.maximum(var, 1e-3*one.size)*(turned**2).sum())
    ys, xs = np.mgrid[:corr.shape[0], :corr.shape[1]]
    dx = (xs-pad[1]+w/2)*step-center[0]
    dy = (ys-pad[0]+h/2)*step-center[1]
    corr = np.where((abs(dx) <= reach[0]) & (abs(dy) <= reach[1]), corr, -1)
    out = []
    for _ in range(2):
        i = np.unravel_index(np.argmax(corr), corr.shape)
        out.append((float(corr[i]), [float(dx[i]), float(dy[i]), deg, scale]))
        corr[max(0, i[0]-4):i[0]+5, max(0, i[1]-8):i[1]+9] = -1
    return out
