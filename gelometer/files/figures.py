"""Figures of the results, each as .png and .pdf."""
from __future__ import annotations
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

# The species colors of the page (gui/static), in the same order.
COLORS = ['#bb3324', '#45787c', '#cc9137', '#3a4a5c', '#c75b25']
INK, MUTED = '#111111', '#777777'


def species_color(i): return COLORS[i] if i < len(COLORS) else MUTED


def _figure(size):
    # Figure without pyplot: safe on the server's worker threads.
    fig = Figure(figsize=size, layout='constrained')
    FigureCanvasAgg(fig)
    return fig


def _save(fig, stem):
    out = [stem.with_suffix('.png'), stem.with_suffix('.pdf')]
    fig.savefig(out[0], dpi=300)
    fig.savefig(out[1])
    return out


def _bare(ax, *sides):
    for side in ('top', 'right')+sides: ax.spines[side].set_visible(False)


def _weight_axis(axis, kda):
    axis.set_major_locator(FixedLocator(list(kda)))
    axis.set_major_formatter(FuncFormatter(lambda v, _: '%g' % v))
    axis.set_minor_locator(NullLocator())


def draw_gel(stem, r, pixels):
    """The gel with its lanes and marker weights."""
    s = r.session
    h, w = pixels.shape
    fig = _figure((7, 7*h/w))
    ax = fig.subplots()
    lo, hi = np.percentile(pixels, [0.5, 99.5])
    ax.imshow(pixels, cmap='gray', vmin=lo, vmax=max(hi, lo+1))
    for x in s.lanes:
        ax.plot([x.x0, x.x1, x.x1, x.x0, x.x0],
                [s.top, s.top, s.bottom, s.bottom, s.top], color=COLORS[1], lw=0.8)
        ax.text((x.x0+x.x1)/2, s.top-8, x.name, ha='left', va='bottom',
                rotation=40, fontsize=7, color=INK,
                bbox=dict(fc='white', ec='none', alpha=0.7, pad=0.8))
    if s.markers: ax.set_yticks([m.y for m in s.markers],
                                ['%g' % m.kda for m in s.markers], fontsize=7)
    else: ax.set_yticks([])
    ax.set_xticks([])
    ax.set_ylabel('Marker weight (kDa)' if s.markers else '')
    return _save(fig, stem)


def draw_calibration(stem, r):
    c = r.calibration
    fig = _figure((5.5, 5.5 if r.ladder is not None else 3.6))
    if r.ladder is not None:
        up, ax = fig.subplots(2, 1, sharex=True)
        up.plot(r.dist, r.ladder, color=INK, lw=0.9)
        for d, k in zip(c.d, c.kda):
            up.annotate('%g' % k, (d, np.interp(d, r.dist, r.ladder)), (0, 4),
                        textcoords='offset points', ha='center', fontsize=7)
        up.set_ylabel('Ladder signal (0\u2013255)')
        up.margins(y=0.15)
        _bare(up)
    else:
        ax = fig.subplots()
    grid = np.linspace(c.d[0], c.d[-1], 400)
    ax.plot(grid, c.mw(grid), color=COLORS[1], lw=1.5, label='%s fit' % c.method)
    ax.plot(c.d, c.kda, 'o', color=INK, ms=4.5, label='Markers')
    ax.set_yscale('log')
    _weight_axis(ax.yaxis, c.kda)
    ax.set_xlabel('Migration distance (mm)')
    ax.set_ylabel('Molecular weight (kDa)')
    ax.text(0.03, 0.05, '$R^2$ = %.4f' % c.r2, transform=ax.transAxes, fontsize=8)
    ax.legend(frameon=False, fontsize=8)
    _bare(ax)
    return _save(fig, stem)


def draw_profiles(stem, r):
    """Net signal of every lane, stacked: against apparent weight when the gel
    is calibrated, otherwise against distance. Each lane has its own scale."""
    n, mw = len(r.lanes), r.mw()
    calibrated = r.calibration is not None
    fig = _figure((6.5, 0.6+1.05*n))
    axes = fig.subplots(n, 1, sharex=True, squeeze=False)[:, 0]
    use = np.isfinite(mw) if calibrated else np.ones(len(r.dist), bool)
    x = mw if calibrated else r.dist
    for ax, lane in zip(axes, r.lanes):
        net = lane.net if lane.estimated is None else lane.estimated
        if lane.estimated is not None:
            ax.plot(x[use], net[use], color=INK, lw=0.9, ls=(0, (2, 1.5)))
        ax.plot(x[use], lane.net[use], color=INK, lw=0.9)
        for j, p in enumerate(lane.bands.peaks if lane.bands else []):
            if p is None: continue
            lo, hi = sorted(lane.bands.bounds[j:j+2])
            m = use & (r.dist >= lo) & (r.dist <= hi)
            ax.fill_between(x[m], 0, net[m], color=species_color(j),
                            alpha=0.45, lw=0)
            at = float(r.calibration.mw(p[0]))
            ax.annotate('%.1f%%' % lane.bands.percent[j], (at, p[1]), (0, 3),
                        textcoords='offset points', ha='center', fontsize=7)
        peak = max(float(net[use].max()), 1.0)
        ax.set_ylim(-0.03*peak, 1.28*peak)
        ax.set_yticks([])
        ax.text(0.995, 0.86, lane.name+('*' if lane.saturated else '')
                + ('\u2020' if not lane.subtracted else ''), ha='right',
                va='top', transform=ax.transAxes, fontsize=9)
        _bare(ax, 'left')
    if calibrated:
        c = r.calibration
        axes[-1].set_xscale('log')
        axes[-1].set_xlim(c.kda[-1], c.kda[0])
        _weight_axis(axes[-1].xaxis, c.kda)
    label = 'Apparent molecular weight (kDa)' if calibrated else \
        'Migration distance (mm)'
    if any(v.saturated for v in r.lanes):
        label += '\n* saturated band; '+(
            'dashed: peak estimated from its sides'
            if all(v.estimated is not None for v in r.lanes if v.saturated)
            else 'its share is underestimated unless a dashed estimate is shown')
    if not all(v.subtracted for v in r.lanes):
        label += '\n\u2020 background not subtracted; areas include it'
    axes[-1].set_xlabel(label)
    fig.supylabel('Net signal (scaled per lane)', fontsize=9)
    return _save(fig, stem)

