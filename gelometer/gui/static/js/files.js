'use strict';
// Choosing the images, and loading them for display.

function showFiles() {
  for (const k of ['gel', 'ladder']) {
    const p = state.files[k];
    $(`#${k}-name`).textContent = p ? baseName(p)
      : k === 'gel' ? 'Drop a .tif here or browse' : 'Only if imaged separately';
    $(`#${k}-name`).title = p || '';
    $(`[data-slot=${k}]`).classList.toggle('full', !!p);
  }
  $('#ladder-clear').hidden = !state.files.ladder;
  $('#setup').disabled = !state.files.gel;
}
const isFlipped = (k) => !!(state.session && state.session['flip_' + k]);
function syncFlips() {
  $$('[data-flip]').forEach(b => {
    const k = b.dataset.flip;
    b.disabled = !state.session;
    b.hidden = k === 'ladder' && !state.files.ladder;
    b.classList.toggle('on', isFlipped(k));
    b.setAttribute('aria-pressed', isFlipped(k));
  });
}
$$('[data-flip]').forEach(b => b.onclick = () => busy('Flipping…', async () => {
  const d = await api('/api/flip/' + b.dataset.flip, state.session);
  takeSession(d);
  await loadImages();
}));

// A new gel starts over; a ladder image is added to the current session.
async function chooseFile(kind, path) {
  // A ladder image belongs to one gel. It is kept only if chosen beforehand.
  if (kind === 'gel' && state.files.gel) state.files.ladder = null;
  state.files[kind] = path;
  showFiles();
  if (kind === 'gel') {
    state.session = null; state.result = null; past.length = 0;
    $('#undo').disabled = true;
    drawResults();
  }
  await loadImages();
  if (kind === 'gel') { fitView(); await setUp(); }
  else if (state.session) {
    state.session.ladder = path;
    state.session.flip_ladder = false;
    await loadImages();
    await find('placement', 'Aligning the ladder image…');
  }
}
const setUp = () => busy('Detecting lanes and ladder…', async () => {
  const kept = state.session;
  takeSession(await api('/api/setup', { gel: state.files.gel, ladder: state.files.ladder,
    flip_gel: isFlipped('gel'), flip_ladder: isFlipped('ladder'),
    ladder_kda: kept ? kept.ladder_kda : undefined,
    settings: kept ? kept.settings : undefined }));
});
$('#setup').onclick = setUp;

$('#ladder-clear').onclick = async () => {
  state.files.ladder = null;
  showFiles();
  await loadImages();
  if (!state.session) return;
  edit(s => {
    s.ladder = s.transform = null; s.flip_ladder = false;
    if (s.ladder_lane && s.ladder_lane.source === 'ladder') { s.ladder_lane = null; s.markers = []; }
  });
};

const openSession = (path) =>
  showSession(() => api('/api/session?path=' + encodeURIComponent(path)));
// Replace everything with the saved session that `read` returns.
const showSession = (read) => busy('Opening session…', async () => {
  const d = await read();
  state.files = { gel: d.session.gel, ladder: d.session.ladder };
  past.length = 0; $('#undo').disabled = true;
  showFiles();
  state.session = d.session;            // says whether the images are flipped
  await loadImages();
  takeSession(d, false);
  fitView();
});

/* ---------------------------------------------------------- display */
let loadCount = 0;
const showImage = (path, url) => new Promise((ok, fail) => {
  const im = new Image();
  im.onload = () => ok(im);
  im.onerror = () => fail(new Error('Couldn’t display ' + baseName(path) + '.'));
  im.src = url;
});
async function loadImage(path, lo, hi, flip) {
  return showImage(path, `/api/image?path=${encodeURIComponent(path)}&lo=${lo}&hi=${hi}&flip=${flip}`);
}
// Fetch size and contrast presets of new images, then the pictures.
const loadImages = () => busy('Reading images…', async () => {
  for (const k of ['gel', 'ladder']) {
    const p = state.files[k];
    if (!p) { delete state.info[k]; delete state.img[k]; continue; }
    const flip = isFlipped(k), old = state.info[k];
    const same = old && old.path === p;
    if (same && old.flip === flip) continue;
    if (!same) {
      state.info[k] = { path: p, ...await api('/api/imageinfo?path=' + encodeURIComponent(p)) };
      if (k === 'gel') setContrast('normal');
    }
    state.info[k].flip = flip;
    // The gel keeps the contrast in use; the ladder image has its own.
    const [lo, hi] = k === 'gel' ? [$('#lo').value, $('#hi').value] : state.info[k].contrast.normal;
    state.img[k] = await loadImage(p, lo, hi, flip);
  }
  $$('.ladder-only').forEach(e => { e.hidden = !state.files.ladder; });
  drawView();
});
function setContrast(name) {
  const [lo, hi] = state.info.gel.contrast[name];
  $('#contrast').value = name; $('#lo').value = lo; $('#hi').value = hi;
}
// The gel again at the chosen contrast. Only the latest request is shown.
async function reloadGel() {
  if (!state.files.gel) return;
  const n = ++loadCount;
  const im = await loadImage(state.files.gel, $('#lo').value, $('#hi').value, isFlipped('gel')).catch(() => null);
  if (im && n === loadCount) { state.img.gel = im; drawView(); }
}
$('#contrast').onchange = (e) => { if (state.info.gel) { setContrast(e.target.value); reloadGel(); } };
let contrastTimer = null;
for (const id of ['#lo', '#hi']) $(id).oninput = () => {
  clearTimeout(contrastTimer); contrastTimer = setTimeout(reloadGel, 80);
};

/* ---------------------------------------------------------- dropping */
// Hand a dropped file to the server; returns its path there.
async function uploadFile(f) {
  const form = new FormData(); form.append('file', f);
  const r = await fetch('/api/upload', { method: 'POST', body: form });
  const d = await r.json();
  if (!r.ok) throw new Error(d.detail || 'Couldn’t open this file.');
  return d.path;
}
$$('[data-slot]').forEach(e => {
  e.ondragover = (v) => { v.preventDefault(); e.classList.add('hot'); };
  e.ondragleave = () => e.classList.remove('hot');
  e.ondrop = (v) => {
    v.preventDefault(); e.classList.remove('hot');
    const f = v.dataTransfer.files[0];
    if (f) busy('Copying ' + f.name + '…', async () => {
      await chooseFile(e.dataset.slot, await uploadFile(f));
    });
  };
});
// A file dropped elsewhere must not replace the page.
for (const t of ['dragover', 'drop']) window.addEventListener(t, e => e.preventDefault());
