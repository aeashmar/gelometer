'use strict';
// Shared by every other file: the page's state, selecting elements, formatting,
// and requests to the server.

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];

const state = {
  files: { gel: null, ladder: null },   // chosen paths
  session: null,      // the analysis; the server's Session as JSON
  options: null,      // ladder presets and default settings
  result: null,       // last answer of /api/analyze
  info: {},           // /api/imageinfo of the gel and ladder image
  img: {},            // the images drawn: { gel, ladder }
  view: { scale: 1, x: 0, y: 0 },       // gel px -> screen px
  tool: 'select',
  sel: null,          // selected object: { kind: 'lane' | 'marker', i }
  pairs: [],          // landmarks: [{ ladder: [x, y], gel: [x, y] }]
  hoverRow: null,     // gel row under the pointer in a chart
};

// Species colors: the brand kit's, ordered so that neighbors stay distinct for
// color-blind readers. The same order is used in files/figures.py.
const speciesColor = (i) =>
  andrewColor(['red', 'teal', 'yellow', 'blue', 'orange'][i] || 'ink-muted');

const fmt = (n, d = 2) => (n === null || n === undefined || Number.isNaN(n))
  ? '—' : Number(n).toFixed(d);
const kda = (n) => String(+Number(n).toPrecision(3));
const esc = (s) => String(s).replace(/[&<>"]/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const baseName = (p) => String(p).split(/[\\/]/).pop();
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

// GET, or POST when a body is given. An HTTP error becomes a thrown Error
// carrying the server's message.
async function api(url, body) {
  let r;
  try {
    r = await fetch(url, body === undefined ? undefined : {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body) });
  } catch (e) {
    throw new Error('The pagegel server did not respond. Check the terminal ' +
                    '`pagegel gui` was started in.');
  }
  if (r.ok) return r.json();
  const text = await r.text();
  let message = text.slice(0, 300);
  try { message = JSON.parse(text).detail || message; } catch (e) {}
  throw new Error(message);
}

/* ---------------------------------------------------------- messages */
// Messages from the last action, and the analysis's current warnings.
const said = { action: [], warnings: [] };
function showMessages() {
  const all = [...said.action, ...said.warnings.map(t => ({ kind: 'warn', t }))];
  $('#msgs').hidden = !all.length;
  $('#msgs').innerHTML = all.map(m =>
    `<li class="${m.kind}">${esc(m.t)}</li>`).join('');
}
function say(kind, ...texts) {
  said.action = texts.map(t => ({ kind, t }));
  showMessages();
}

// Run something slow: name it in the header, and report its failure.
let busyCount = 0;
async function busy(label, f) {
  busyCount++;
  $('#busy').textContent = label;
  try { return await f(); }
  catch (e) { say('err', e.message); }
  finally { if (!--busyCount) $('#busy').textContent = ''; }
}
