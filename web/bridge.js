'use strict';
// The web version of the page. Loaded after the page's own scripts and before
// app.js, it replaces the functions that talk to the local server with ones
// that ask worker.js, and the file browser with the browser's own file picker.

const SITE = JSON.parse(document.getElementById('site').textContent);

/* ---------------------------------------------------------- requests */
const worker = new Worker(new URL(`worker.js?${new URLSearchParams(SITE)}`,
  document.currentScript.src), { type: 'module' });
const waiting = [], sent = new Map();
let nextId = 0, failure = null;

// Ask the worker; resolves to { result, file }. One request is sent at a time,
// so that a recalculation still waiting can be dropped for a newer one.
function ask(call, args = {}, files) {
  return new Promise((ok, fail) => {
    if (failure) { fail(failure); return; }
    if (call === 'analyze') {
      const i = waiting.findIndex(w => w.call === call);
      // analyze() in session.js ignores all answers but that to its last request.
      if (i >= 0) waiting.splice(i, 1)[0].ok({ result: null });
    }
    waiting.push({ id: nextId++, call, args, files, ok, fail });
    send();
  });
}
function send() {
  if (sent.size || !waiting.length) return;
  const { id, call, args, files, ok, fail } = waiting.shift();
  sent.set(id, { ok, fail });
  worker.postMessage({ id, call, args, files });
}
function giveUp(message) {
  failure = new Error(message);
  $('#view-hint').textContent = message;
  for (const w of [...sent.values(), ...waiting]) w.fail(failure);
  sent.clear(); waiting.length = 0;
}
worker.onmessage = ({ data: d }) => {
  if (d.ready) { $('#view-hint').textContent = 'Open a gel image to begin.'; return; }
  if (d.failed) {
    console.error(d.failed);
    giveUp('Couldn’t finish loading. Check your internet connection and reload the page.');
    return;
  }
  const w = sent.get(d.id);
  if (!w) return;
  sent.delete(d.id);
  d.error === undefined ? w.ok(d) : w.fail(new Error(d.error));
  send();
};
worker.onerror = (e) => {
  console.error(e.message);
  giveUp('Something went wrong. Reload the page to continue.');
};

function download({ name, data }) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([data]));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}

/* ---------------------------------------------------------- replacements */
// The requests the page makes, as calls to web.py.
api = async (url, body) => {
  const u = new URL(url, 'http://page'), [name, what] = u.pathname.split('/').slice(2);
  const call = name === 'export' && what === 'raw' ? 'export_raw' : name;
  const args = body === undefined ? Object.fromEntries(u.searchParams) : { q: body };
  if (name === 'find') args.what = what;
  if (name === 'flip') args.which = what;
  const { result, file } = await ask(call, args);
  if (file) download(file);
  return result;
};

loadImage = async (path, lo, hi, flip) => {
  const { file } = await ask('image', { path, lo: +lo, hi: +hi, flip });
  const url = URL.createObjectURL(new Blob([file.data], { type: 'image/png' }));
  try { return await showImage(path, url); }
  finally { URL.revokeObjectURL(url); }
};

uploadFile = async (f) => (await ask('upload', {}, [f])).result.path;

openBrowser = (mode) => {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = mode === 'session' ? '.zip,.json,.tif,.tiff' : '.tif,.tiff';
  input.multiple = mode === 'session';
  input.hidden = true;
  input.oncancel = () => input.remove();
  input.onchange = () => {
    input.remove();
    const files = [...input.files];
    if (mode === 'session') showSession(async () => (await ask('session', {}, files)).result);
    else busy('Reading ' + files[0].name + '…', async () => chooseFile(mode, await uploadFile(files[0])));
  };
  document.body.append(input);      // Safari may lose one that is not in the page
  input.click();
};

/* ---------------------------------------------------------- the page */
$('#out-dir-label').hidden = true;
$('#export').style.marginTop = 0;
$('#export').textContent = 'Download tables, figures and session';
$('#export-note').textContent = 'A .zip that also holds the images; Open session… reads it again. ' +
  'Images are analyzed in this browser and are not uploaded.';
$('#export-raw').title = 'Intensity of every lane as in the image, against distance and MW.';
$('#view-hint').textContent = 'Loading… The first visit takes a little longer.';
$('[data-browse=session]').title = 'An exported .zip, or a session.json selected together with its images';

const versionLabel = document.createElement('span');
versionLabel.className = 'pill';
versionLabel.textContent = SITE.build;
versionLabel.title = 'Version of the program, also saved in every session';
$('#busy').after(versionLabel);
