// Runs gelometer's Python in the browser, off the page's own thread, and
// answers bridge.js. Requests are answered one at a time, in order.
//
// Request: { id, call, args, files }, files being File objects; they are copied
// to Pyodide's file system and passed to Python as [{ name, path }].
// Answer:  { id, result, file } or { id, error }, file being { name, data }.

const { pyodide: PYODIDE, build: BUILD, tifffile: TIFFFILE } =
  Object.fromEntries(new URL(import.meta.url).searchParams);

const bytes = async (name) => {
  const r = await fetch(new URL(name, import.meta.url));
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  return r.arrayBuffer();
};

let py, handle;
async function start() {
  const { loadPyodide } = await import(PYODIDE + 'pyodide.mjs');
  const code = Promise.all([bytes('gelometer.zip'), bytes(TIFFFILE)]);
  code.catch(() => {});      // reported where it is awaited
  py = await loadPyodide({ indexURL: PYODIDE, env: { HOME: '/home/pyodide', GELOMETER_BUILD: BUILD } });
  await py.loadPackage(['numpy', 'scipy', 'pillow'], { messageCallback: () => {} });
  const [app, tifffile] = await code;
  py.unpackArchive(app, 'zip');
  py.unpackArchive(tifffile, 'wheel');
  handle = py.pyimport('gelometer.gui.web').handle;
}
const ready = start();
ready.then(() => { postMessage({ ready: true }); plotting().catch(() => {}); },
  e => postMessage({ failed: e.message }));

// Only the figures of an export need matplotlib, so it is fetched after the
// page is usable. A failed download is tried again at the next export.
let loading = null;
function plotting() {
  loading ??= py.loadPackage('matplotlib', { messageCallback: () => {} })
    .catch(e => { loading = null; throw e; });
  return loading;
}

async function answer({ id, call, args, files }) {
  const incoming = [];
  try {
    await ready;
    if (call === 'export') await plotting();
    for (const [i, f] of (files || []).entries()) {
      const path = `/tmp/incoming-${id}-${i}`;
      py.FS.writeFile(path, new Uint8Array(await f.arrayBuffer()));
      incoming.push({ name: f.name, path });
    }
    if (call === 'upload') args = incoming[0];
    if (call === 'session') args = { files: incoming };
    const r = JSON.parse(handle(call, JSON.stringify(args)));
    if (r.error !== undefined) { postMessage({ id, error: r.error }); return; }
    if (!r.file) { postMessage({ id, result: r.result }); return; }
    const data = py.FS.readFile(r.file);
    py.FS.unlink(r.file);
    py.FS.rmdir(r.file.replace(/\/[^/]*$/, ''));
    postMessage({ id, result: r.result, file: { name: r.file.split('/').pop(), data } }, [data.buffer]);
  } catch (e) {
    postMessage({ id, error: e.message });
  } finally {
    for (const f of incoming) py.FS.unlink(f.path);
  }
}
let last = Promise.resolve();
onmessage = (e) => { last = last.then(() => answer(e.data)); };
