'use strict';
// Changing the session: every edit goes through edit(), which keeps the undo
// history, redraws, and recalculates the results shortly afterwards.

const past = [];
let analyzeTimer = null, analyzeCount = 0;

// Call before a change. A drag calls it once, at its start.
function remember() {
  past.push(JSON.stringify(state.session));
  if (past.length > 100) past.shift();
  $('#undo').disabled = false;
}
function edit(change) {
  if (!state.session) return;
  remember();
  said.action = [];        // what was said described the state before
  change(state.session);
  changed();
}
// After a change: redraw now, recalculate once changes pause.
function changed() {
  syncControls();
  drawView();
  clearTimeout(analyzeTimer);
  analyzeTimer = setTimeout(analyze, 200);
}
function undo() {
  if (!past.length) return;
  state.session = JSON.parse(past.pop());
  $('#undo').disabled = !past.length;
  state.sel = null;
  state.files.ladder = state.session.ladder;
  showFiles();
  loadImages();            // only what the undone change had replaced
  changed();
}
$('#undo').onclick = undo;

async function analyze() {
  const n = ++analyzeCount;
  try {
    const r = await api('/api/analyze', state.session);
    if (n !== analyzeCount) return;       // a newer request is on its way
    state.result = r;
    said.warnings = r.warnings;
  } catch (e) {
    if (n !== analyzeCount) return;
    state.result = null;
    said.warnings = [e.message];
  }
  showMessages();
  drawResults();
}

// Take a session from the server, with what it had to say about it.
function takeSession(d, keep = true) {
  if (keep && state.session) remember();
  state.session = d.session;
  state.sel = null;
  if (d.folder) $('#out-dir').value = d.folder;
  said.action = d.messages || [];
  showMessages();
  changed();
}
const find = (what, label) => state.session && busy(label, async () =>
  takeSession(await api('/api/find/' + what, state.session)));

/* ---------------------------------------------------------- controls */
// Set a control's value unless the user is typing in it.
function put(id, v) {
  const e = $(id);
  if (e !== document.activeElement) e.value = v;
}
function syncControls() {
  const s = state.session;
  $('#export').disabled = !s;
  $('#export-raw').disabled = !s || !s.lanes.length;
  if (!s) return;
  put('#um', +s.um_per_px.toFixed(4));
  put('#dark', s.dark_bands ? '1' : '');
  $$('[data-set]').forEach(e => {
    const v = s.settings[e.dataset.set] ?? state.options.settings[e.dataset.set];
    if (e.type === 'checkbox') e.checked = v;
    else if (e !== document.activeElement) e.value = v;
  });
  syncLadder();
  syncFlips();
  showHint();
  syncLanes();
}
$('#um').onchange = (e) => +e.target.value > 0 && edit(s => { s.um_per_px = +e.target.value; });
$('#dark').onchange = (e) => edit(s => { s.dark_bands = !!e.target.value; });
$$('[data-set]').forEach(e => e.onchange = () => edit(s => {
  s.settings[e.dataset.set] = e.type === 'checkbox' ? e.checked
    : e.type === 'number' ? +e.value : e.value;
}));
