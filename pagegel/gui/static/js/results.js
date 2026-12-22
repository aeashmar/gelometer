'use strict';
// Results: the charts, the table of band fractions, and exporting.

function drawResults() { hideTip(); drawProfiles(); drawCalibration(); drawFractions(); }

function saturationNote(l) {
  const name = esc(l.name);
  if (!l.measured) return `<p class="note">* ${name} is saturated: its largest band is underestimated.</p>`;
  return `<p class="note">* ${name} is saturated: ${l.rough ? 'rough estimate' : 'estimate'} from the band’s sides (+${
    fmt(l.gain, 1)}% area). As measured: ${l.measured.map(v => fmt(v, 1)).join(' / ')}.</p>`;
}

function drawFractions() {
  const r = state.result, box = $('#fractions');
  if (!r || !r.lanes.length || !r.lanes[0].bands) {
    box.innerHTML = '<p class="note">Needs lanes and a calibrated ladder.</p>'; return;
  }
  const names = state.session.species;
  box.innerHTML = `<table class="results"><thead><tr><th>Lane</th>${names.map((n, i) =>
    `<th><span class="dot" style="background:${speciesColor(i)}"></span> ${esc(n)}</th>`).join('')}
    <th title="Apparent weight of the largest band">Main kDa</th></tr></thead><tbody>${r.lanes.map(l => {
      const best = l.bands.areas.indexOf(Math.max(...l.bands.areas)), p = l.bands.peaks[best];
      return `<tr><td>${esc(l.name)}${l.saturated ? ' *' : ''}${l.subtracted ? '' : ' †'}</td>${l.bands.percent.map(v =>
        `<td>${fmt(v, 1)}</td>`).join('')}<td>${p ? fmt(p.kda, 1) : '—'}</td></tr>`;
    }).join('')}</tbody></table>${r.lanes.filter(l => l.saturated).map(saturationNote).join('')}${r.lanes.every(l => l.subtracted) ? ''
      : '<p class="note">† Background not removed: areas and percentages include it.</p>'}`;
}

for (const id of ['#ch-x', '#ch-y', '#ch-scale']) $(id).onchange = drawProfiles;
document.addEventListener('andrew-theme-change', () => { if (state.session) { syncLanes(); drawResults(); } });
let resizeTimer = null;
window.addEventListener('resize', () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(drawResults, 120); });

$('#export-raw').onclick = () => busy('Saving…', async () => {
  const d = await api('/api/export/raw', { session: state.session, folder: $('#out-dir').value.trim() });
  say('ok', `Saved ${d.path}`);
});
$('#export').onclick = () => busy('Saving…', async () => {
  const d = await api('/api/export', { session: state.session, folder: $('#out-dir').value.trim() });
  say('ok', `Saved ${d.files.length} files to ${d.folder}`);
});
