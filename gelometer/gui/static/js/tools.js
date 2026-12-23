'use strict';
// Pointer and keyboard actions on the gel. Each tool says what a press does;
// 'select' moves whatever is under the pointer, or the view.

const HINTS = {
  select: 'Drag lanes, their edges, markers, or the dashed limits. Drag the gel to pan, scroll to zoom. Delete removes the selected lane or marker.',
  lane: 'Drag across the gel to draw a lane.',
  ladderlane: 'Drag across the ladder’s lane. Its markers are then detected.',
  marker: 'Click a ladder band, then enter its weight.',
  move: 'Drag to shift the ladder image; hold Shift and drag to rotate it. Arrow keys nudge by one pixel.',
};
let drag = null;      // the drag in progress: { move(x, y), done() , box }

function setTool(t) {
  state.tool = t;
  if (t === 'landmarks') state.pairs = [];
  $$('[data-tool]').forEach(b => b.classList.toggle('on', b.dataset.tool === t));
  showHint();
  drawView();
}
function showHint() {
  $('#tool-hint').textContent = !state.session ? '' :
    state.tool === 'landmarks' ? landmarkHint() : HINTS[state.tool];
}
$$('[data-tool]').forEach(b => b.onclick = () => {
  if (state.session) setTool(b.dataset.tool === state.tool ? 'select' : b.dataset.tool);
});

// What is under a point: a marker, a limit, a lane or one of its edges.
function hit(x, y) {
  const s = state.session, tol = 6/state.view.scale, lad = s.ladder_lane;
  if (lad && x > lad.x0 - 60/state.view.scale && x < lad.x1 + tol) {
    const i = s.markers.findIndex(m => Math.abs(m.y - y) < tol);
    if (i >= 0) return { kind: 'marker', i };
  }
  for (const k of ['top', 'bottom']) if (Math.abs(s[k] - y) < tol) return { kind: k };
  if (y < s.top - 32/state.view.scale || y > s.bottom) return null;
  const spans = [...s.lanes.map((o, i) => ({ kind: 'lane', i, o })),
                 ...(lad ? [{ kind: 'ladder', o: lad }] : [])];
  for (const e of spans) for (const side of ['x0', 'x1'])
    if (Math.abs(e.o[side] - x) < tol) return { ...e, side };
  return spans.find(e => x > e.o.x0 && x < e.o.x1) || null;
}

function startDrag(target, x, y) {
  const s = state.session, g = state.info.gel;
  if (target.kind === 'marker') {
    const m = s.markers[target.i], y0 = m.y;
    return { move: (px, py) => { m.y = clamp(y0 + py - y, s.top, s.bottom); } };
  }
  if (target.kind === 'top') return { move: (px, py) => { s.top = clamp(py, 0, s.bottom - 40); } };
  if (target.kind === 'bottom') return { move: (px, py) => { s.bottom = clamp(py, s.top + 40, g.height); } };
  const o = target.o, a = o.x0, b = o.x1;
  return { move: (px) => {
    const d = px - x;
    if (target.side === 'x0') o.x0 = clamp(a + d, 0, b - 1);
    else if (target.side === 'x1') o.x1 = clamp(b + d, a + 1, g.width);
    else { const e = clamp(d, -a, g.width - b); o.x0 = a + e; o.x1 = b + e; }
  } };
}
// Lanes and the ladder lane are drawn by dragging out their width.
const drawBox = (x, done) => ({
  box: [x, x],
  move(px) { this.box = [Math.min(x, px), Math.max(x, px)]; },
  done() { if (this.box[1] - this.box[0] >= 3) done(...this.box); setTool('select'); },
});

const START = {
  select(x, y, e) {
    const t = hit(x, y);
    state.sel = t && (t.kind === 'lane' || t.kind === 'marker') ? { kind: t.kind, i: t.i } : null;
    syncLanes();
    if (t) return { ...startDrag(t, x, y), edits: true };
    const v = { ...state.view }, sx = e.clientX, sy = e.clientY;
    return { screen: (cx, cy) => { state.view.x = v.x + cx - sx; state.view.y = v.y + cy - sy; } };
  },
  lane: (x) => drawBox(x, (a, b) => edit(s => {
    s.lanes.push({ name: 'Lane ' + (s.lanes.length + 1), x0: a, x1: b, max_n: null, background: true });
    s.lanes.sort((p, q) => p.x0 - q.x0);
  })),
  ladderlane: (x) => drawBox(x, (a, b) => {
    edit(s => {
      const old = s.ladder_lane;
      s.ladder_lane = { x0: a, x1: b, source: old ? old.source : s.transform ? 'ladder' : 'gel',
                        polarity: old ? old.polarity : 'dark' };
    });
    find('markers', 'Detecting markers…');
  }),
  marker(x, y) { addMarker(y); return null; },
  move(x, y, e) {
    const m = state.session.transform;
    if (!m) return null;
    const g = state.info.gel, c = [g.width/2, g.height/2], turn = e.shiftKey;
    const a0 = Math.atan2(y - c[1], x - c[0]);
    let last = matShift(0, 0);
    return { edits: true, move: (px, py) => {
      const now = turn ? matTurn((Math.atan2(py - c[1], px - c[0]) - a0)*180/Math.PI, 1, c)
                       : matShift(px - x, py - y);
      moveLadder(matMul(now, matInvert(last))); last = now;
    } };
  },
  landmarks(x, y) { addLandmark(x, y); return null; },
};

const at = (e) => { const r = cv.getBoundingClientRect(); return toGel(e.clientX - r.left, e.clientY - r.top); };
cv.onpointerdown = (e) => {
  if (!state.session || e.button) return;
  cv.focus({ preventScroll: true });
  drag = START[state.tool](...at(e), e);
  if (drag) cv.setPointerCapture(e.pointerId);
  drawView();
};
cv.onpointermove = (e) => {
  if (!state.session) return;
  const p = at(e);
  if (!drag) {
    const t = state.tool === 'select' && hit(...p);
    cv.style.cursor = state.tool !== 'select' ? 'crosshair' : !t ? 'grab'
      : t.side ? 'ew-resize' : t.o ? 'move' : 'ns-resize';
    return;
  }
  if (drag.screen) { drag.screen(e.clientX, e.clientY); drawView(); return; }
  // Remembered on the first movement, so a click alone is not an edit.
  if (drag.edits && !drag.moved) { remember(); drag.moved = true; }
  drag.move(...p);
  if (drag.edits) changed(); else drawView();
};
cv.onpointerup = cv.onpointercancel = () => {
  const d = drag; drag = null;
  if (d && d.done) d.done();
  drawView();
};
cv.addEventListener('wheel', (e) => {
  if (!state.img.gel) return;
  e.preventDefault();
  const r = cv.getBoundingClientRect(), v = state.view;
  const px = e.clientX - r.left, py = e.clientY - r.top;
  const k = clamp(v.scale*Math.exp(-e.deltaY*0.002), 0.05, 20), f = k/v.scale;
  state.view = { scale: k, x: px - f*(px - v.x), y: py - f*(py - v.y) };
  drawView();
}, { passive: false });

cv.onkeydown = (e) => {
  if (!state.session) return;
  const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  const sel = state.sel;
  if (step && state.tool === 'move' && state.session.transform) {
    edit(() => moveLadder(matShift(...step)));
  } else if (step && sel) {
    edit(s => {
      if (sel.kind === 'marker') s.markers[sel.i].y += step[1];
      else { s.lanes[sel.i].x0 += step[0]; s.lanes[sel.i].x1 += step[0]; }
    });
  } else if ((e.key === 'Delete' || e.key === 'Backspace') && sel) {
    edit(s => { (sel.kind === 'lane' ? s.lanes : s.markers).splice(sel.i, 1); state.sel = null; });
  } else if (e.key === 'Escape') { setTool('select'); } else return;
  e.preventDefault();
};
document.addEventListener('keydown', (e) => {
  const typing = /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName);
  if ((e.metaKey || e.ctrlKey) && e.key === 'z' && !typing) { e.preventDefault(); undo(); }
});
