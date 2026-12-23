'use strict';
// The file-browser dialog, backed by /api/browse. It chooses one file: the
// 'gel' or 'ladder' image, or a saved 'session'.
let brMode = 'gel', brCwd = '';

async function openBrowser(mode) {
  brMode = mode;
  $('#browser').showModal();
  await brGo(brCwd);
}
async function brGo(path) {
  let d;
  try { d = await api('/api/browse?path=' + encodeURIComponent(path)); }
  catch (e) { $('#br-hint').textContent = e.message; return; }
  brCwd = d.path;
  $('#br-path').value = d.path;
  $('#br-up').onclick = () => brGo(d.parent);
  const want = brMode === 'session' ? 'session' : 'image';
  $('#br-hint').textContent = { gel: 'Choose the gel image.',
    ladder: 'Choose the image of the ladder.',
    session: 'Choose a session.json from an earlier export.' }[brMode];
  $('#br-list').innerHTML = d.entries.map(e => `<li><button data-path="${esc(e.path)}"
    data-kind="${e.kind}" ${e.kind === 'dir' || e.kind === want ? '' : 'disabled'}>
    <span>${e.kind === 'dir' ? '▸' : '▪'}</span><span>${esc(e.name)}</span>
    <span class="sz">${e.size_mb ? e.size_mb + ' MB' : ''}</span></button></li>`).join('')
    || '<li class="note">No images or folders here.</li>';
  $$('#br-list button').forEach(b => b.onclick = () => {
    if (b.dataset.kind === 'dir') { brGo(b.dataset.path); return; }
    $('#browser').close();
    brMode === 'session' ? openSession(b.dataset.path) : chooseFile(brMode, b.dataset.path);
  });
}
$('#br-close').onclick = () => $('#browser').close();
$('#br-path').onchange = () => brGo($('#br-path').value);
$$('[data-browse]').forEach(b => b.onclick = () => openBrowser(b.dataset.browse));
