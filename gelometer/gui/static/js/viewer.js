'use strict';
// Drawing the gel with its lanes, ladder and markers. Positions are gel pixels
// everywhere except on the screen.

const cv = $('#view');
const toScreen = (x, y) => [x*state.view.scale + state.view.x, y*state.view.scale + state.view.y];
const toGel = (x, y) => [(x - state.view.x)/state.view.scale, (y - state.view.y)/state.view.scale];

function fitView() {
  const g = state.info.gel;
  if (!g) return;
  const w = cv.clientWidth, h = cv.clientHeight, k = 0.96*Math.min(w/g.width, h/g.height);
  state.view = { scale: k, x: (w - k*g.width)/2, y: (h - k*g.height)/2 };
  drawView();
}
$('#fit').onclick = fitView;
new ResizeObserver(() => fitView()).observe($('#view-wrap'));

let drawAsked = false;
function drawView() {                     // at most once per frame
  if (drawAsked) return;
  drawAsked = true;
  requestAnimationFrame(() => { drawAsked = false; paint(); });
}

function paint() {
  const r = window.devicePixelRatio || 1, w = cv.clientWidth, h = cv.clientHeight;
  if (cv.width !== Math.round(w*r) || cv.height !== Math.round(h*r)) {
    cv.width = Math.round(w*r); cv.height = Math.round(h*r);
  }
  const c = cv.getContext('2d');
  c.setTransform(r, 0, 0, r, 0, 0);
  c.clearRect(0, 0, w, h);
  $('#view-hint').hidden = !!state.img.gel;
  if (!state.img.gel) return;
  // While a landmark is due on one image, only that image is shown.
  const due = state.tool === 'landmarks' ? landmarkDue() : null;
  if (due !== 'ladder') {
    const v = state.view;
    c.setTransform(r*v.scale, 0, 0, r*v.scale, r*v.x, r*v.y);
    c.drawImage(state.img.gel, 0, 0);
  }
  if (due !== 'gel') drawLadderImage(c, r, due === 'ladder');
  c.setTransform(r, 0, 0, r, 0, 0);
  if (!state.session) return;
  if (due) { drawLandmarks(c, due); return; }
  drawRange(c, w);
  state.session.lanes.forEach((x, i) => drawLane(c, x, i));
  drawMarkers(c);
  if (state.hoverRow !== null) {
    const [, y] = toScreen(0, state.hoverRow);
    line(c, 0, y, w, y, andrewColor('red'), 1);
  }
  if (drag && drag.box) {
    const [x0, y0] = toScreen(drag.box[0], state.session.top);
    const [x1, y1] = toScreen(drag.box[1], state.session.bottom);
    c.strokeStyle = andrewColor('red'); c.strokeRect(x0, y0, x1 - x0, y1 - y0);
  }
}

function line(c, x0, y0, x1, y1, color, width = 1, dash = []) {
  c.beginPath(); c.setLineDash(dash); c.moveTo(x0, y0); c.lineTo(x1, y1);
  c.strokeStyle = color; c.lineWidth = width; c.stroke(); c.setLineDash([]);
}
// Text on a plate, so it stays readable over any part of a gel.
function label(c, text, x, y, align = 'center', on = false) {
  c.font = '600 11px "IBM Plex Sans", system-ui, sans-serif';
  const w = c.measureText(text).width + 8;
  const left = align === 'center' ? x - w/2 : align === 'right' ? x - w : x;
  c.fillStyle = on ? andrewColor('accent') || andrewColor('blue') : 'rgba(255,255,255,.88)';
  c.fillRect(left, y - 8, w, 16);
  c.fillStyle = on ? '#fff' : '#111'; c.textAlign = 'left'; c.textBaseline = 'middle';
  c.fillText(text, left + 4, y + .5);
}

function drawLadderImage(c, r, alone) {
  const s = state.session, im = state.img.ladder;
  if (!im || !s || !s.transform) return;
  const v = state.view, m = s.transform;
  c.save();
  if (!alone && $('#overlay').value === 'strip' && s.ladder_lane && state.tool !== 'move') {
    const lane = s.ladder_lane, pad = 0.3*(lane.x1 - lane.x0);
    c.setTransform(r*v.scale, 0, 0, r*v.scale, r*v.x, r*v.y);
    c.beginPath(); c.rect(lane.x0 - pad, s.top, lane.x1 - lane.x0 + 2*pad, s.bottom - s.top); c.clip();
  }
  c.globalAlpha = alone ? 1 : state.tool === 'move' ? Math.min(+$('#opacity').value, .55) : +$('#opacity').value;
  c.setTransform(r*v.scale*m[0][0], r*v.scale*m[1][0], r*v.scale*m[0][1], r*v.scale*m[1][1],
                 r*(v.scale*m[0][2] + v.x), r*(v.scale*m[1][2] + v.y));
  c.drawImage(im, 0, 0);
  c.restore();
}

function drawRange(c, w) {
  for (const [k, text] of [['top', 'Distance 0'], ['bottom', 'End']]) {
    const [, y] = toScreen(0, state.session[k]);
    line(c, 0, y, w, y, andrewColor('orange'), 1.5, [6, 4]);
    label(c, text, w - 6, y, 'right');
  }
}

const isSel = (kind, i) => state.sel && state.sel.kind === kind && state.sel.i === i;
function drawLane(c, lane, i) {
  const s = state.session, on = isSel('lane', i);
  const [x0, y0] = toScreen(lane.x0, s.top), [x1, y1] = toScreen(lane.x1, s.bottom);
  if (on) { c.fillStyle = 'rgba(69,120,124,.14)'; c.fillRect(x0, y0, x1 - x0, y1 - y0); }
  c.strokeStyle = andrewColor('teal'); c.lineWidth = on ? 2.5 : 1.5;
  c.strokeRect(x0, y0, x1 - x0, y1 - y0);
  // Alternate heights keep long neighboring names apart.
  label(c, lane.name, (x0 + x1)/2, y0 - 12 - (i % 2)*17, 'center', on);
}
function drawMarkers(c) {
  const s = state.session, lane = s.ladder_lane;
  if (!lane) return;
  const [x0, y0] = toScreen(lane.x0, s.top), [x1, y1] = toScreen(lane.x1, s.bottom);
  c.strokeStyle = andrewColor('red'); c.lineWidth = 1.5; c.strokeRect(x0, y0, x1 - x0, y1 - y0);
  label(c, 'Ladder', (x0 + x1)/2, y0 - 12);
  s.markers.forEach((m, i) => {
    const [, y] = toScreen(0, m.y);
    // Solid beside the lane, faint across it, so the band itself stays visible.
    const width = isSel('marker', i) ? 3 : 1.5;
    c.globalAlpha = 0.4; line(c, x0, y, x1, y, andrewColor('red'), 1); c.globalAlpha = 1;
    line(c, x0 - 6, y, x0, y, andrewColor('red'), width);
    line(c, x1, y, x1 + 12, y, andrewColor('red'), width);
    label(c, kda(m.kda), x0 - 7, y, 'right', isSel('marker', i));
  });
}
$('#opacity').oninput = drawView;
$('#overlay').onchange = drawView;
document.addEventListener('andrew-theme-change', drawView);
