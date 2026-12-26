// La rue d'en face (88-parallaxe.js) : l'horaire du métro, les rames d'événement (PR mergée, MEP, Balrog, minuit), les
// options du menu pause, la durée de l'ascenseur, les flèches ↑ ↓ qui ne prennent jamais la main ailleurs.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page(opts) {
  const p = load(opts), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`T = DAY0 + 11 * 36e5; setMode('live'); TEAM.merged_today = []; TEAM.meps = []; LIVE = LIVE || {}; LIVE.quotas = [];
    var M = PX._.METRO; M.cur = null; M.queue = []; M.next = 0; M.seen = null; M.lastH = null; M.last = false; PX.metro = 'normal';`);
  return {p, J};
}
const iso = h => `new Date(DAY0 + ${h} * 36e5).toISOString()`;

test("l'horaire : pointe 2 à 3 min, journée 5 à 8, soir 8 à 12, tard 15 à 20, rien de 1 h à 5 h", () => {
  const {J} = page();
  const hw = (h, r) => J(`PX._.headway(${h}, () => ${r})`);
  assert.equal(hw(3, 0), null);
  assert.equal(hw(1, .5), null);
  assert.deepEqual([hw(8, 0), hw(8, 1)], [2 * 60e3, 3 * 60e3]);
  assert.deepEqual([hw(18, 0), hw(18, 1)], [2 * 60e3, 3 * 60e3]);
  assert.deepEqual([hw(11, 0), hw(11, 1)], [5 * 60e3, 8 * 60e3]);
  assert.deepEqual([hw(21, 0), hw(6, 1)], [8 * 60e3, 12 * 60e3]);
  assert.deepEqual([hw(23.5, 0), hw(0.5, 1)], [15 * 60e3, 20 * 60e3]);
  assert.deepEqual([4.99, 5, 9.49, 9.5, 17.49, 17.5, 19.5, 23].map(h => J(`PX._.headwayBand(${h})`)),
    ['nuit', 'soir', 'pointe', 'jour', 'jour', 'pointe', 'soir', 'tard']);
});

test("une PR mergée fait passer sa rame ; ce qui était déjà là au premier passage ne rejoue pas", () => {
  const {p, J} = page();
  p.run(`TEAM.merged_today = [{n: 12, repo: 'dm/site', mergedAt: ${iso(10.98)}, title: 'x'}]; PX._.metroTick(1000);`);
  assert.equal(J('M.cur'), null, 'déjà mergée à l\'ouverture : rien');
  p.run(`TEAM.merged_today.push({n: 13, repo: 'dm/site', mergedAt: ${iso(11)}, title: 'y'}); PX._.metroTick(2000);`);
  assert.equal(J('M.cur && M.cur.kind'), 'pr');
  assert.equal(J('typeof M.cur.go'), 'function', 'cliquable : la fiche de la PR');
  p.run(`T = DAY0 + 11.5 * 36e5; PX._.metroTick(3000);`);
  assert.deepEqual(J('PX._.trainEvents(T).map(e => e.kind)'), [], 'au-delà de 10 min, plus un événement');
});

test("une MEP qui part en prod : sa rame, orange ; dans le rejeu, rien quand on fait glisser l'heure", () => {
  const {p, J} = page();
  p.run(`PX._.metroTick(1000); TEAM.meps = [{tag: 'v1.2.0', prod: {start: ${iso(11)}}}]; PX._.metroTick(2000);`);
  assert.equal(J('M.cur && M.cur.kind'), 'mep');
  p.run(`M.cur = null; M.queue = []; setMode('pause'); TEAM.meps.push({tag: 'v1.3.0', prod: {start: ${iso(11)}}}); PX._.metroTick(3000); PX._.metroTick(4000);`);
  assert.equal(J('M.cur'), null);
  assert.equal(J('M.seen'), null);
});

test("le Balrog : une rame reste à quai tant que les jetons manquent, puis repart", () => {
  const {p, J} = page();
  p.run(`LIVE.quotas = [{provider: 'ClaudeCode', from: ${iso(10.5)}, to: null}]; PX._.metroTick(0);`);
  assert.equal(J('M.cur && M.cur.kind'), 'balrog', 'un état, pas un événement : vu même à l\'ouverture');
  assert.equal(J('PX._.trainP(M.cur, 60e3)'), .45, 'à quai, au milieu du viaduc');
  p.run(`LIVE.quotas[0].to = ${iso(11)}; T = DAY0 + 11.1 * 36e5; PX._.metroTick(61e3);`);
  assert.ok(J('PX._.trainP(M.cur, 62e3)') > .45, 'les jetons reviennent : elle repart de là où elle était');
  p.run(`PX._.metroTick(80e3);`);
  assert.equal(J('M.cur'), null);
});

test("minuit : la dernière rame, tout allumée ; ensuite plus rien à l'horaire jusqu'à 5 h", () => {
  const {p, J} = page();
  p.run(`T = DAY0 + 23.99 * 36e5; PX._.metroTick(0); T = DAY0 + 24.01 * 36e5; PX._.metroTick(1);`);
  assert.equal(J('M.cur && M.cur.kind'), 'minuit');
  p.run(`PX._.metroTick(20e3);`);
  assert.equal(J('M.last'), true);
  p.run(`T = DAY0 + 24.5 * 36e5; M.next = 1; PX._.metroTick(25e3); PX._.metroTick(26e3);`);
  assert.deepEqual([J('M.cur'), J('M.queue.length')], [null, 0], 'à 0 h 30 : pas de rame horaire');
  p.run(`T = DAY0 + 11 * 36e5; PX._.metroTick(30e3);`);
  assert.equal(J('M.last'), false, 'le matin, l\'horaire reprend');
});

test("options : « Événements » sans rame horaire, « Aucun » sans rien ; gardé dans le navigateur", () => {
  const {p, J} = page();
  p.run(`PX.setMetro('events'); M.next = 1; PX._.metroTick(10);`);
  assert.deepEqual([J('M.cur'), J('M.queue.length')], [null, 0]);
  p.run(`PX._.metroTick(20); TEAM.merged_today = [{n: 14, mergedAt: ${iso(11)}}]; PX._.metroTick(30);`);
  assert.equal(J('M.cur && M.cur.kind'), 'pr', 'les rames d\'événement passent');
  p.run(`PX.setMetro('off'); PX._.metroTick(40);`);
  assert.equal(J('M.cur'), null, 'Aucun : la rame en cours disparaît');
  assert.equal(J("localStorage.getItem('bureau:metro')"), 'off');
  p.run(`PX.setMetro('nimporte');`);
  assert.equal(J('PX.metro'), 'off');
});

test("la rue d'en face coupée : les fenêtres d'avant (ciel seul), et c'est gardé", () => {
  const {p, J} = page();
  p.run(`PX.setOn(false);`);
  assert.equal(J('PX.on'), false);
  assert.equal(J("localStorage.getItem('bureau:parallaxe')"), 'false');
  // la vitre d'avant demande le ciel une fois pour toutes les fenêtres ; la rue d'en face, une fois par vitre
  p.run(`var __n = 0; skyColor = ((f) => t => { __n++; return f(t); })(skyColor); setFloor(1); atWindows(1000);`);
  assert.equal(J('__n'), 1);
  p.run(`PX.setOn(true); __n = 0; atWindows(1000);`);
  assert.equal(J('__n'), J('AT_WINDOWS.length'));
});

test("l'ascenseur : ~0,8 s pour un étage, les étages traversés dans l'ordre ; la première montée aux Combles, lente", () => {
  const {J} = page();
  const one = J('PX._.liftPlan(0, 1, false)');
  assert.equal(one.dur, 800);
  assert.deepEqual(one.mids, []);
  const up = J('PX._.liftPlan(0, 3, false)');
  assert.deepEqual(up.mids, [1, 2]);
  assert.deepEqual(J('PX._.liftPlan(3, -1, false)').mids, [2, 1, 0], 'en descendant, du haut vers le bas');
  const first = J('PX._.liftPlan(3, 4, true)'), again = J('PX._.liftPlan(3, 4, false)');
  assert.ok(first.dur > 4500 && first.dur < 6000, String(first.dur));
  assert.ok(again.dur < 1800, String(again.dur));
});

test("un bouton posé sur le plan garde son clic quand une rame passe derrière ; le plan rend le sien à la rame", () => {
  const {p, J} = page();
  p.run(`cv.getBoundingClientRect = () => ({left: 0, top: 0, right: cv.width, bottom: cv.height, width: cv.width, height: cv.height});
    M.hits.cv = [[0, 0, 200, 50]];
    var clic = (target, x) => PX._.trainHit({target, clientX: x, clientY: 20});`);
  assert.equal(J('clic(cv, 100)'), true, 'sur la rame');
  assert.equal(J('clic(cv, 300)'), false, 'à côté de la rame');
  assert.equal(J('clic(document.createElement("button"), 100)'), false, '« ✕ Revenir » devant la rame');
});

test("↑ ↓ ne prennent pas la main au digicode, au menu pause, dans une saisie, avec une touche de modification", () => {
  const {p, J} = page();
  const key = (o = '') => `({key: 'ArrowUp', defaultPrevented: false, metaKey: false, ctrlKey: false, altKey: false, shiftKey: false${o}})`;
  p.run(`document.body.classList = {contains: k => k === 'immb', add() {}, remove() {}, toggle() {}}; TV = false; EDIT = null; HYPER = null; KM_OPEN = null; HUD.menu = false; HUD.panel = null; LOUPE.cur = null;
    document.querySelector = () => null; document.activeElement = document.body;`);
  assert.equal(J(`PX._.floorKeyBlocked(${key()})`), false);
  assert.equal(J(`PX._.floorKeyBlocked(${key(', shiftKey: true')})`), true);
  p.run(`DIGI.open = true;`);
  assert.equal(J(`PX._.floorKeyBlocked(${key()})`), true, 'le code du digicode se tape aux flèches');
  p.run(`DIGI.open = false; HUD.menu = true;`);
  assert.equal(J(`PX._.floorKeyBlocked(${key()})`), true);
  p.run(`HUD.menu = false; document.activeElement = {closest: s => /input/.test(s) ? {} : null};`);
  assert.equal(J(`PX._.floorKeyBlocked(${key()})`), true);
  p.run(`document.activeElement = document.body; document.body.classList = {contains: () => false};`);
  assert.equal(J(`PX._.floorKeyBlocked(${key()})`), true, 'page classique : les flèches font défiler');
});

test("les Combles n'entrent dans la pile des étages qu'une fois découvertes", () => {
  const {p, J} = page();
  p.run(`CB_OPEN = false; localStorage.removeItem('bureau:combles');`);
  assert.equal(J('PX._.floorStack().includes(4)'), false);
  p.run(`CB_OPEN = true;`);
  assert.deepEqual(J('PX._.floorStack().slice(-2)'), [3, 4]);
});
