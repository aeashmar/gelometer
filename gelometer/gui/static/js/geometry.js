'use strict';
// Placements of the ladder image: 2x3 matrices, ladder px -> gel px, as in
// algorithm/registration.py.

const matApply = (m, [x, y]) => [m[0][0]*x + m[0][1]*y + m[0][2],
                                 m[1][0]*x + m[1][1]*y + m[1][2]];
// a after b
function matMul(a, b) {
  const row = (r) => [r[0]*b[0][0] + r[1]*b[1][0], r[0]*b[0][1] + r[1]*b[1][1],
                      r[0]*b[0][2] + r[1]*b[1][2] + r[2]];
  return [row(a[0]), row(a[1])];
}
function matInvert(m) {
  const [[a, b, e], [c, d, f]] = m, t = a*d - b*c;
  return [[d/t, -b/t, (b*f - d*e)/t], [-c/t, a/t, (c*e - a*f)/t]];
}
const matScale = (m) => Math.sqrt(Math.abs(m[0][0]*m[1][1] - m[0][1]*m[1][0]));
const matDeg = (m) => Math.atan2(m[1][0], m[0][0])*180/Math.PI;
const matShift = (dx, dy) => [[1, 0, dx], [0, 1, dy]];
// Rotate and scale about a point.
function matTurn(deg, scale, [x, y]) {
  const c = scale*Math.cos(deg*Math.PI/180), s = scale*Math.sin(deg*Math.PI/180);
  return [[c, -s, x - c*x + s*y], [s, c, y - s*x - c*y]];
}
