// Un run court est étiré à VIS_MIN sur le plan (30-data.js) : une fois vraiment fini, l'agent n'attend plus à la gate (35-state.js).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const run = load().run;
// run de 80 s : gate de 16 s à 77 s, étiré à 240 s ; à l'écran, la gate va de 48 s à 231 s
const at = (sec, over = '{}') => JSON.parse(run(`(() => { const t0 = DAY0 + 11 * 36e5, iso = s => new Date(t0 + s * 1e3).toISOString();
  const c = byKey.jim, runs = c.runs, mep = CFG.mep_workflow;
  c.runs = [{wf: 'abcdabcd', wf_name: 'x', run: 'r', status: 'Success', _s: t0, _e: t0 + 80e3, _ve: t0 + VIS_MIN, steps: [
    {n: 'lire', k: 'ApiCall', s: 'Success', at: iso(0)}, {n: 'gate', k: 'Gate', s: 'Success', at: iso(16)},
    {n: 'poste', k: 'ApiCall', s: 'Success', at: iso(77)}], ...${over}}];
  CFG.mep_workflow = '';
  try { const s = stateAt(c, t0 + ${sec} * 1e3); return JSON.stringify({st: s.st, zone: s.zone, label: s.label}); }
  finally { c.runs = runs; CFG.mep_workflow = mep; } })()`));

test('avant la fin réelle : à la gate, au bureau du boss', () => {
  assert.deepEqual([at(60).st, at(60).zone], ['gate', 'gate']);
});

test('run fini, encore à l\'écran : de retour à son bureau, il ne t\'attend plus', () => {
  for (const s of [80, 150, 230]) assert.deepEqual([at(s).st, at(s).zone], ['work', 'desk'], s + ' s');
  assert.match(at(150).label, /^Validation passée/);
});

test('les étapes suivantes du ralenti restent jouées', () => assert.equal(at(235).zone, 'srv'));

test('une validation qui attend vraiment ne bouge pas', () => {
  const s = at(150, `{status: 'WaitingApproval', _e: null, _ve: Infinity}`);
  assert.deepEqual([s.st, s.label], ['gate', 'Attend ta validation']);
});
