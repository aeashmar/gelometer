'use strict';
// The ladder: its weights and markers, and placing a separate ladder image.

function syncLadder() {
  const s = state.session, lane = s.ladder_lane;
  put('#ladder-kda', s.ladder_kda.join(', '));
  const same = Object.entries(state.options.ladders).find(([, v]) => String(v) === String(s.ladder_kda));
  $('#ladder-set').value = same ? same[0] : '';
  $('#lad-source').value = lane ? lane.source : 'gel';
  $('#lad-source').options[1].disabled = !s.transform;
  $('#lad-polarity').value = lane ? lane.polarity : 'dark';
  $('#lad-source').disabled = $('#lad-polarity').disabled = $('#find-markers').disabled = !lane;
  $('#place').hidden = !s.ladder;
  if (s.transform) {
    put('#lad-deg', matDeg(s.transform).toFixed(2));
    put('#lad-scale', matScale(s.transform).toFixed(4));
  }
}
function fillLadders() {
  $('#ladder-set').innerHTML = Object.keys(state.options.ladders).map(k =>
    `<option>${esc(k)}</option>`).join('') + '<option value="">Custom</option>';
}
function setWeights(list) {
  if (list.length < 2) { say('err', 'Enter at least two weights, separated by commas.'); return; }
  edit(s => { s.ladder_kda = [...list].sort((a, b) => b - a); });
  find('markers', 'Detecting markers…');
}
$('#ladder-set').onchange = (e) => e.target.value && setWeights(state.options.ladders[e.target.value]);
$('#ladder-kda').onchange = (e) =>
  setWeights(e.target.value.split(/[\s,;]+/).map(Number).filter(v => v > 0));
$('#find-markers').onclick = () => find('markers', 'Detecting markers…');
$('#lad-source').onchange = (e) => {
  edit(s => { s.ladder_lane.source = e.target.value; });
  find('markers', 'Detecting markers…');
};
$('#lad-polarity').onchange = (e) => {
  edit(s => { s.ladder_lane.polarity = e.target.value; });
  find('markers', 'Detecting markers…');
};

function addMarker(y) {
  const s = state.session;
  if (!s.ladder_lane) { say('err', 'Place the ladder lane first.'); return; }
  // Suggest the first weight, from the top, that has no marker yet.
  const free = s.ladder_kda.find(k => !s.markers.some(m => m.kda === k));
  $('#weight').value = free ?? '';
  $('#weight-form').onsubmit = () => {
    const v = +$('#weight').value;
    edit(q => {
      q.markers = q.markers.filter(m => m.kda !== v).concat({ kda: v, y });
      q.markers.sort((a, b) => b.kda - a.kda);
    });
  };
  $('#weight-dialog').showModal();
  $('#weight').select();
}
$('#weight-cancel').onclick = () => $('#weight-dialog').close();

/* ------------------------------------------------- placing the image */
// Apply a further transformation to the ladder image, taking its lane and
// markers along when they were read from it.
function moveLadder(t) {
  const s = state.session, lane = s.ladder_lane;
  s.transform = matMul(t, s.transform);
  if (!lane || lane.source !== 'ladder') return;
  const mid = (lane.x0 + lane.x1)/2, half = (lane.x1 - lane.x0)/2*matScale(t);
  const c = matApply(t, [mid, (s.top + s.bottom)/2])[0];
  s.markers.forEach(m => { m.y = matApply(t, [mid, m.y])[1]; });
  lane.x0 = c - half; lane.x1 = c + half;
}
function turnTo(deg, scale) {
  const s = state.session, lane = s.ladder_lane, g = state.info.gel;
  // About the ladder's own center, so that it stays where it is.
  const c = lane ? [(lane.x0 + lane.x1)/2, (s.top + s.bottom)/2] : [g.width/2, g.height/2];
  edit(() => moveLadder(matTurn(deg - matDeg(s.transform), scale/matScale(s.transform), c)));
}
$('#lad-deg').onchange = (e) => turnTo(+e.target.value, matScale(state.session.transform));
$('#lad-scale').onchange = (e) => +e.target.value > 0 &&
  turnTo(matDeg(state.session.transform), +e.target.value);
$('#find-placement').onclick = () => find('placement', 'Aligning the ladder image…');

/* ---------------------------------------------------------- landmarks */
// Points are chosen in turn, on the ladder image and then on the gel. From the
// second pair on, the placement follows them.
const landmarkDue = () => {
  const p = state.pairs[state.pairs.length - 1];
  return p && !p.gel ? 'gel' : 'ladder';
};
function landmarkHint() {
  const n = state.pairs.filter(p => p.gel).length;
  return (landmarkDue() === 'ladder'
    ? 'Showing the ladder image: click a feature seen in both images, such as a well corner.'
    : 'Showing the gel: click the same feature.') +
    ` ${n} pair${n === 1 ? '' : 's'} placed; two or more set shift, rotation and scale. Click Landmarks again when done.`;
}
function addLandmark(x, y) {
  const s = state.session;
  if (!s.transform) { say('err', 'Add a ladder image first.'); return; }
  if (landmarkDue() === 'ladder') state.pairs.push({ ladder: matApply(matInvert(s.transform), [x, y]) });
  else {
    state.pairs[state.pairs.length - 1].gel = [x, y];
    if (state.pairs.length >= 2) fitLandmarks();
  }
  showHint();
}
const fitLandmarks = () => busy('Placing the ladder image…', async () => {
  const d = await api('/api/landmarks', { ladder: state.pairs.map(p => p.ladder),
                                          gel: state.pairs.map(p => p.gel) });
  edit(s => moveLadder(matMul(d.transform, matInvert(s.transform))));
});
function drawLandmarks(c, due) {
  state.pairs.forEach((p, i) => {
    const q = due === 'gel' ? p.gel : matApply(state.session.transform, p.ladder);
    if (!q) return;
    const [x, y] = toScreen(...q);
    line(c, x - 8, y, x + 8, y, andrewColor('red'), 2);
    line(c, x, y - 8, x, y + 8, andrewColor('red'), 2);
    label(c, String(i + 1), x + 16, y - 10);
  });
}
