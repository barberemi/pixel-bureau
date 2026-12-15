// HUD : « Le temps » (86-hud-temps.js) : la barre de replay au-dessus de la barre d'actions, branchée sur le replay de la page
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load({globals: {setInterval: () => 1, clearInterval: () => {}, innerHeight: 900}}), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`GATES = []; T = DAY0 + 11 * 36e5; setMode('pause'); renderFeed();
    var BODY = {innerHTML: '', onclick: null, contains: () => false, querySelector: () => null};
    var CLICK = (attr, key, v) => BODY.onclick({target: {closest: s => s === '[' + attr + ']' ? {dataset: {[key]: v}} : null}});`);
  return {p, J};
}

test('enregistrée comme panneau à part (classe hud-tp), gardée quand on clique sur le plan', () => {
  const {J} = page();
  assert.deepEqual(J('[typeof HUD.panels.temps.render, HUD.panels.temps.cls, HUD.panels.temps.keep, typeof HUD.panels.temps.close]'), ['function', 'hud-tp', true, 'function']);
});

test('la barre sur la démo : l\'heure, la pause, la vitesse, la frise et les moments forts tirés du fil', () => {
  const {p, J} = page();
  p.run(`HUD.panels.temps.render(BODY, immB)`);
  const h = J('BODY.innerHTML'), M = J('tpMarks()');
  assert.match(h, /<span class="tp-clock"><b>11:00<\/b><span class="tp-st rp">⏪ Pause<\/span>/);
  assert.match(h, /data-tpv="480" aria-pressed="true"/);
  assert.ok(M.length > 0, 'des moments forts dans la démo');
  assert.equal((h.match(/class="hb-btn tp-m /g) || []).length, M.length);
  assert.ok(M.every(m => ['mep', 're', 'ok', 'ko'].includes(m.k) && m.t <= J('T')));
  assert.match(h, /data-act="close"/, '× ferme comme Échap (hudClick)');
  assert.doesNotMatch(h, /—/);
});

test('les boutons pilotent le replay de la page : 15 min, vitesse, moment fort, frise', () => {
  const {p, J} = page();
  p.run(`HUD.panels.temps.render(BODY, immB)`);
  const t0 = J('T');
  p.run(`CLICK('data-tp', 'tp', 'back')`);
  assert.deepEqual(J('[T, mode]'), [t0 - 15 * 60e3, 'pause']);
  p.run(`CLICK('data-tpv', 'tpv', '10')`);
  assert.equal(J('SPEED'), 10);
  p.run(`tpSeek(DAY0 + 6 * 36e5)`);
  assert.equal(J('hm(T)'), J('hm(Math.max(RSTART, DAY0 + 6 * 36e5))'));
  const n = J('tpMarks().find(m => m.t > T + 60e3)');
  if (n) { p.run(`CLICK('data-tp', 'tp', 'next')`); assert.deepEqual(J('[T, mode, SPEED]'), [Math.max(J('RSTART'), n.t - 20e3), 'play', 1]); }
});

test('les moments de la journée restent en replay : gardés au direct', () => {
  const {p, J} = page();
  p.run(`setMode('live'); T = REND; renderFeed(); tpMarks()`);
  const all = J('tpMarks().length');
  p.run(`setMode('pause'); T = DAY0 + 8 * 36e5; renderFeed();`);
  assert.equal(J('tpMarks().length'), all);
  assert.ok(J('tpMarksFrom(FEED_EV).length') <= all);
});
