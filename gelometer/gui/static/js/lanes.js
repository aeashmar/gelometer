'use strict';
// The lists of lanes and of species.

const keepsBackground = (lane) => lane.background === false;

function syncLanes() {
  const s = state.session;
  if (!s) return;
  const max = (v) => ['<option value="">All</option>', ...s.species.map((n, i) =>
    `<option value="${i + 1}" ${v === i + 1 ? 'selected' : ''}>${esc(n)}</option>`)].join('');
  fill('#lane-rows', s.lanes.map((x, i) => `<tr class="${isSel('lane', i) ? 'sel' : ''}">
    <td>${i + 1}</td>
    <td><input class="control" data-i="${i}" data-k="name" value="${esc(x.name)}" aria-label="Name of lane ${i + 1}"></td>
    <td><select class="control" data-i="${i}" data-k="max_n" aria-label="Largest species in lane ${i + 1}">${max(x.max_n)}</select></td>
    <td class="mid"><input type="checkbox" data-i="${i}" data-k="background" ${keepsBackground(x) ? '' : 'checked'} aria-label="Remove background from lane ${i + 1}"></td>
    <td><button class="x" data-del="${i}" aria-label="Remove lane ${i + 1}">×</button></td></tr>`));
  fill('#species-rows', s.species.map((n, i) => `<tr>
    <td><span class="dot" style="background:${speciesColor(i)}"></span></td>
    <td><input class="control" data-i="${i}" data-k="species" value="${esc(n)}" aria-label="Species name"></td>
    <td><input class="control num" type="number" step="any" data-i="${i}" data-k="bound" value="${s.bounds_kda[i]}" aria-label="Lower limit"></td>
    <td><input class="control num" type="number" step="any" data-i="${i + 1}" data-k="bound" value="${s.bounds_kda[i + 1]}" aria-label="Upper limit"></td>
    <td><button class="x" data-del="${i}" aria-label="Remove ${esc(n)}">×</button></td></tr>`));
  const kept = s.lanes.filter(keepsBackground).length, all = $('#background-all');
  all.checked = !kept;
  all.indeterminate = kept > 0 && kept < s.lanes.length;
  all.disabled = !s.lanes.length;
  const w = s.lanes.length ? s.lanes.map(x => x.x1 - x.x0).sort((a, b) => a - b)[s.lanes.length >> 1] : '';
  put('#lane-width', w && Math.round(w));
}
// Replace a table's rows, keeping the keyboard focus on the same control.
function fill(id, rows) {
  const html = rows.join(''), e = $(id), f = document.activeElement;
  if (e.dataset.html === html) return;
  const key = e.contains(f) && f.dataset.k ? `[data-i="${f.dataset.i}"][data-k="${f.dataset.k}"]` : null;
  e.innerHTML = html; e.dataset.html = html;
  if (key && $(`${id} ${key}`)) $(`${id} ${key}`).focus();
}

$('#lane-rows').onchange = (e) => {
  const { i, k } = e.target.dataset, v = e.target.value;
  if (k === 'background') { const on = e.target.checked; edit(s => { s.lanes[i].background = on; }); return; }
  edit(s => { s.lanes[i][k] = k === 'max_n' ? (v ? +v : null) : v.trim() || 'Lane ' + (+i + 1); });
};
$('#lane-rows').onclick = (e) => {
  const row = e.target.closest('tr'), d = e.target.dataset.del;
  if (d !== undefined) { state.sel = null; edit(s => { s.lanes.splice(+d, 1); }); return; }
  if (!row) return;
  state.sel = { kind: 'lane', i: row.rowIndex - 1 };
  $$('#lane-rows tr').forEach(r => r.classList.toggle('sel', r === row));
  drawView();
};
$('#background-all').onchange = (e) => {
  const on = e.target.checked;
  edit(s => s.lanes.forEach(x => { x.background = on; }));
};
$('#lane-width').onchange = (e) => {
  const w = +e.target.value;
  if (w >= 1) edit(s => s.lanes.forEach(x => {
    const c = (x.x0 + x.x1)/2; x.x0 = c - w/2; x.x1 = c + w/2;
  }));
};
$('#find-lanes').onclick = () => find('lanes', 'Detecting lanes…');

$('#species-rows').onchange = (e) => {
  const { i, k } = e.target.dataset;
  edit(s => {
    if (k === 'species') s.species[i] = e.target.value.trim() || 'Species ' + (+i + 1);
    else s.bounds_kda[i] = +e.target.value;
  });
};
// Species share boundaries: removing one gives its range to the next heavier.
$('#species-rows').onclick = (e) => {
  const d = e.target.dataset.del;
  if (d === undefined) return;
  edit(s => {
    s.species.splice(+d, 1);
    s.bounds_kda.splice(+d === s.species.length ? +d + 1 : +d, 1);
    if (!s.species.length) s.bounds_kda = [];
  });
};
$('#add-species').onclick = () => edit(s => {
  const top = s.bounds_kda[s.bounds_kda.length - 1];
  if (top === undefined) s.bounds_kda = [10, 20];
  else s.bounds_kda.push(+(top*1.3).toPrecision(3));
  s.species.push('Species ' + (s.species.length + 1));
});
