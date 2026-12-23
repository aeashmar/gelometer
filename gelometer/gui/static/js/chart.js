'use strict';
// SVG charts: stacked lane profiles, and the calibration curve.

const svg = (w, h, body, name) => `<svg class="chart" viewBox="0 0 ${w} ${h}" height="${h}"
  role="img" aria-label="${name}">${body}</svg>`;
// A path through the points, broken where a value is missing.
function path(xs, ys) {
  let d = '', pen = false;
  for (let i = 0; i < xs.length; i++) {
    if (xs[i] === null || ys[i] === null) { pen = false; continue; }
    d += (pen ? 'L' : 'M') + xs[i].toFixed(1) + ' ' + ys[i].toFixed(1); pen = true;
  }
  return d;
}
const txt = (x, y, t, cls = '', anchor = 'middle') =>
  `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" class="${cls}" text-anchor="${anchor}">${esc(t)}</text>`;

// The horizontal axis: weights fall down the gel, so small weights are at the
// left on the MW axis and at the right on the distance axis.
function xAxis(r, by, left, right) {
  if (by === 'mw') {
    const k = r.calibration.kda, a = Math.log(k[k.length - 1]), b = Math.log(k[0]);
    const f = (v) => v === null ? null : left + (Math.log(v) - a)/(b - a)*(right - left);
    return { at: r.mw.map(f), ticks: k.map(v => [f(v), kda(v)]), ofD: (d, mw) => f(mw), name: 'Apparent molecular weight (kDa)' };
  }
  const end = r.dist[r.dist.length - 1], f = (d) => left + d/end*(right - left), ticks = [];
  for (let d = 0; d <= end; d += 5) ticks.push([f(d), String(d)]);
  return { at: r.dist.map(f), ticks, ofD: f, name: 'Migration distance (mm)' };
}

function drawProfiles() {
  const box = $('#profiles'), r = state.result;
  if (!r || !r.lanes.length) {
    box.innerHTML = '<p class="note">Profiles appear here once lanes are placed.</p>'; return;
  }
  $('#ch-x').options[0].disabled = !r.calibration;
  const by = r.calibration ? $('#ch-x').value : 'dist', key = $('#ch-y').value;
  const W = Math.max(box.clientWidth, 320), L = 40, R = W - 10, H = 84, top = 6;
  const ax = xAxis(r, by, L, R), bottom = top + H*r.lanes.length;
  const shown = (v) => v.filter((_, i) => ax.at[i] !== null);
  const ranges = r.lanes.map(l => {
    const v = shown(counted(l, key));
    const lo = key === 'net' ? 0 : Math.min(...v, ...(key === 'signal' && l.subtracted ? shown(l.background) : []));
    return [lo, Math.max(...v, lo + 1)];
  });
  if ($('#ch-scale').value === 'shared') {
    const lo = Math.min(...ranges.map(v => v[0])), hi = Math.max(...ranges.map(v => v[1]));
    ranges.fill([lo, hi]);
  }
  let out = ax.ticks.map(([x]) => `<line class="tick" x1="${x}" x2="${x}" y1="${top}" y2="${bottom}"/>`).join('');
  r.lanes.forEach((l, i) => { out += oneLane(r, l, i, top + H*i, H, ranges[i], ax, key, L, R); });
  out += spaced(ax.ticks).map(([x, t]) => txt(x, bottom + 15, t)).join('')
    + txt((L + R)/2, bottom + 33, ax.name)
    + `<line class="cross" id="cross" y1="${top}" y2="${bottom}" visibility="hidden"/>`;
  box.innerHTML = svg(W, bottom + 40, out, 'Lane profiles');
  hoverProfiles(box.firstChild, r, ax, key);
}
// Drop tick labels that would touch the one before.
function spaced(ticks) {
  let last = -99;
  return [...ticks].sort((a, b) => a[0] - b[0]).filter(([x]) => x - last > 24 && (last = x, true));
}

// The curve whose areas are reported: with an estimated peak where a band is
// saturated, on the scale of the view shown.
function counted(l, key) {
  if (!l.estimated || key === 'intensity') return l[key];
  return key === 'net' ? l.estimated : l.estimated.map((v, i) => v + l.background[i]);
}

function oneLane(r, l, i, y0, H, [lo, hi], ax, key, L, R) {
  const base = y0 + H - 4, y = (v) => base - (v - lo)/(hi - lo)*(H - 24);
  const ys = counted(l, key).map(y);
  let out = '';
  const b = l.bands, labels = [];
  if (b && key !== 'intensity') b.peaks.forEach((p, j) => {
    if (!p) return;
    const [a, z] = [b.bounds[j], b.bounds[j + 1]].sort((m, n) => m - n), on = [];
    r.dist.forEach((d, k) => { if (d >= a && d <= z && ax.at[k] !== null) on.push(k); });
    if (on.length < 2) return;
    const floor = on.map(k => key === 'signal' && l.subtracted ? y(l.background[k]) : base).reverse();
    out += `<path fill="${speciesColor(j)}" fill-opacity=".45" d="${path(on.map(k => ax.at[k]), on.map(k => ys[k]))}${
      path([...on].reverse().map(k => ax.at[k]), floor).replace('M', 'L')}Z"/>`;
    labels.push([ax.ofD(p.d, p.kda), Math.min(...on.map(k => ys[k])) - 4, fmt(b.percent[j], 1) + '%']);
  });
  if (key === 'signal' && l.subtracted) out += `<path class="base" d="${path(ax.at, l.background.map(y))}"/>`;
  if (l.estimated && key !== 'intensity') out += `<path class="trace estimate" d="${path(ax.at, ys)}"/>`;
  out += `<path class="trace" d="${path(ax.at, l[key].map(y))}"/><line class="axis" x1="${L}" x2="${R}" y1="${base}" y2="${base}"/>`;
  // Percentages of narrow neighboring bands are skipped where they would
  // overlap; the table has them all.
  let last = -99;
  labels.sort((p, q) => p[0] - q[0]).forEach(([x, yy, t]) => {
    if (x - last > 40) { out += txt(x, yy, t, 'val'); last = x; }
  });
  out += txt(L - 5, y(hi) + 4, fmt(hi, 0), '', 'end') + txt(L - 5, base, fmt(lo, 0), '', 'end');
  return out + txt(R - 2, y0 + 14, l.name + (!l.saturated ? '' : l.estimated && key !== 'intensity' ? ' (saturated, dashed: estimate)' : ' (saturated)')
    + (l.subtracted || key === 'intensity' ? '' : ' (background kept)'), 'name', 'end');
}

function hoverProfiles(el, r, ax, key) {
  const cross = el.querySelector('#cross');
  el.onpointermove = (e) => {
    const box = el.getBoundingClientRect(), x = (e.clientX - box.left)*el.viewBox.baseVal.width/box.width;
    let k = -1, near = 1e9;
    ax.at.forEach((v, i) => { if (v !== null && Math.abs(v - x) < near) { near = Math.abs(v - x); k = i; } });
    if (k < 0) return;
    cross.setAttribute('x1', ax.at[k]); cross.setAttribute('x2', ax.at[k]);
    cross.setAttribute('visibility', 'visible');
    // The same row is marked on the gel above.
    state.hoverRow = state.session.top + k; drawView();
    showTip(e, [['Distance', fmt(r.dist[k]) + ' mm'], ['Apparent MW', r.mw[k] ? kda(r.mw[k]) + ' kDa' : '—'],
      ...r.lanes.map(l => [l.name, fmt(l[key][k], 1)
        + (counted(l, key)[k] > l[key][k] + .05 ? ` (est. ${fmt(counted(l, key)[k], 1)})` : '')])]);
  };
  el.onpointerleave = () => {
    cross.setAttribute('visibility', 'hidden');
    state.hoverRow = null; drawView(); hideTip();
  };
}

let tip = null;
function showTip(e, rows) {
  if (!tip) { tip = document.createElement('div'); tip.className = 'tip'; document.body.append(tip); }
  tip.innerHTML = rows.map(([a, b]) => `<div><span>${esc(a)}</span><b>${esc(b)}</b></div>`).join('');
  tip.hidden = false;
  tip.style.left = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8) + 'px';
  tip.style.top = Math.min(e.clientY + 14, innerHeight - tip.offsetHeight - 8) + 'px';
}
function hideTip() { if (tip) tip.hidden = true; }

function drawCalibration() {
  const box = $('#calibration'), c = state.result && state.result.calibration;
  if (!c) { box.innerHTML = '<p class="note">Needs at least two ladder markers.</p>'; return; }
  const W = Math.max(box.clientWidth, 260), H = 250, L = 40, R = W - 12, T = 10, B = H - 40;
  const d0 = c.d[0], d1 = c.d[c.d.length - 1], a = Math.log(Math.min(...c.kda)*.9), b = Math.log(Math.max(...c.kda)*1.1);
  const x = (d) => L + 6 + (d - d0)/(d1 - d0)*(R - L - 12), y = (m) => B - (Math.log(m) - a)/(b - a)*(B - T);
  let last = -99, out = '';
  c.kda.forEach(m => {
    out += `<line class="tick" x1="${L}" x2="${R}" y1="${y(m)}" y2="${y(m)}"/>`;
    if (y(m) - last > 11) { out += txt(L - 6, y(m) + 4, kda(m), '', 'end'); last = y(m); }
  });
  for (let d = Math.ceil(d0/10)*10; d <= d1; d += 10) out += txt(x(d), B + 16, String(d));
  out += `<path class="trace" style="stroke:${andrewColor('teal')};stroke-width:2" d="${path(c.curve[0].map(x), c.curve[1].map(y))}"/>`
    + c.d.map((d, i) => `<circle cx="${x(d)}" cy="${y(c.kda[i])}" r="4.5" data-i="${i}"
        fill="${andrewColor('ink')}" stroke="${andrewColor('surface-200')}" stroke-width="2"/>`).join('')
    + txt((L + R)/2, H - 6, 'Migration distance (mm)')
    + txt(R, T + 12, `R² = ${fmt(c.r2, 4)}`, 'val', 'end');
  box.innerHTML = svg(W, H, out, 'Calibration: molecular weight in kDa against distance');
  box.querySelectorAll('circle').forEach(e => {
    const i = +e.dataset.i;
    e.onpointermove = (v) => showTip(v, [['Marker', kda(c.kda[i]) + ' kDa'], ['Distance', fmt(c.d[i]) + ' mm'],
      ['Curve', kda(c.fit[i]) + ' kDa'], ['Deviation', fmt(c.deviation[i], 1) + '%']]);
    e.onpointerleave = hideTip;
  });
}
