'use strict';
// Results: the charts, the table of band fractions, and exporting.

function drawResults() { hideTip(); drawProfiles(); drawCalibration(); drawFractions(); }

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
    }).join('')}</tbody></table>${r.lanes.some(l => l.saturated)
      ? '<p class="note">* Saturated: this lane’s largest band is underestimated.</p>' : ''}${r.lanes.every(l => l.subtracted) ? ''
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
