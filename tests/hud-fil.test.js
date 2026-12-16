// Le HUD, panneau Fil (86-hud-fil.js) : le fil de la page (FEED_EV, FEED_PIN) en journal de bord, par onglets ; une ligne
// mène où le fil de la page mène (fiche, étage), ⏪ rejoue le moment.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`T = DAY0 + 11 * 36e5; setMode('pause'); renderFeed();
    var BODY = {innerHTML: '', scrollTop: 0, firstElementChild: {}, querySelector: () => null, querySelectorAll: () => [], contains: () => false};
    var CALLS = []; select = k => CALLS.push(['select', k]); replayAt = t => CALLS.push(['replay', t]);
    atGoto = r => CALLS.push(['at', r]); rtGoto = r => CALLS.push(['rt', r]); rdGoto = r => CALLS.push(['rd', r]);
    var clickOn = data => { const el = {dataset: data, hasAttribute: () => false};
      BODY.firstElementChild.onclick({target: {closest: s => s === '.lk' ? null : el}, preventDefault() {}, stopPropagation() {}}); };`);
  return {p, J};
}

test('le panneau est enregistré, touche F, et se dessine sur la démo : onglets, « En ce moment », le journal', () => {
  const {p, J} = page();
  assert.equal(J('HUD_KEYS.f'), 'fil');
  assert.equal(J('typeof HUD.panels.fil.render'), 'function');
  p.run(`HUD.panel = 'fil'; HUD.panels.fil.render(BODY);`);
  const h = J('BODY.innerHTML'), all = J(`feedView(FEED_EV, 'all').length`);
  assert.ok(all > 40, 'la démo a de quoi remplir');
  assert.equal((h.match(/data-hftab=/g) || []).length, 8, 'Tout, Important et les six types');
  assert.match(h, new RegExp(`✦ Tout <b>${all}</b>`));
  assert.match(h, /⚑ En ce moment/);
  assert.equal((h.match(/data-hfi=/g) || []).length, 40, 'une page de 40 lignes');
  assert.match(h, new RegExp(`Voir plus \\(${all - 40}\\)`));
  assert.match(h, /class="ifl-h"><span>\d+ h<\/span>/, 'les séparateurs par heure');
  assert.doesNotMatch(h, /—|✕|role="dialog"/);
  p.run(`clickOn({hfmore: '1'});`);
  assert.equal((J('BODY.innerHTML').match(/data-hfi=/g) || []).length, Math.min(80, all));
  p.run('HUD.panels.fil.close();');
  assert.equal(J('HFIL.body'), null);
});

test('un onglet ne garde que son type, et se retient', () => {
  const {p, J} = page();
  p.run(`HUD.panel = 'fil'; HUD.panels.fil.render(BODY); clickOn({hftab: 'mep'});`);
  assert.equal(J('HFIL.tab'), 'mep');
  assert.equal(J('prefStr("immb:fil")'), 'mep');
  const L = J('HFIL.list.map(e => e.ty)');
  assert.ok(L.length > 0);
  assert.ok(L.every(t => t === 'mep'));
  assert.doesNotMatch(J('BODY.innerHTML'), /En ce moment/, 'les épinglés seulement dans « Tout »');
  p.run(`document.querySelector = () => null; hfilKey({key: 'ArrowRight', target: {}, preventDefault() {}});`);
  assert.equal(J('HFIL.tab'), 'toi', '→ passe à l\'onglet suivant');
});

test('un clic sur une ligne : la fiche (dans le tiroir) ou l\'étage ; ⏪ rejoue le moment', () => {
  const {p, J} = page();
  p.run(`HUD.panel = 'fil'; HUD.panels.fil.render(BODY);`);
  const i = J(`HFIL.list.findIndex(e => e.c && !e.at && !e.rt && !e.rd && !e.tv && !e.sv && !e.duck && !e.sel)`);
  assert.ok(i >= 0 && i < 40);
  p.run(`clickOn({hfi: '${i}'});`);
  assert.deepEqual(J('CALLS'), [['select', J(`HFIL.list[${i}].c.key`)]]);
  assert.equal(J('HUD.panel'), null, 'le panneau se ferme, la fiche passe devant');
  p.run(`CALLS.length = 0; HUD.panel = 'fil'; HUD.panels.fil.render(BODY);`);
  const tv = J(`HFIL.list.findIndex(e => e.tv)`);
  if (tv >= 0 && tv < 40) { p.run(`clickOn({hfi: '${tv}'});`); assert.deepEqual(J('CALLS'), [['select', 'tv']]); }
  p.run(`CALLS.length = 0; HUD.panel = 'fil'; HUD.panels.fil.render(BODY); clickOn({hfrv: '0'});`);
  assert.deepEqual(J('CALLS'), [['replay', J('HFIL.list[0].t')]]);
  assert.equal(J('hfilWhere({rt: "x"})'), 'au 3e');
  p.run(`CALLS.length = 0; hfilGo({at: 'run-1'});`);
  assert.deepEqual(J('CALLS'), [['at', 'run-1']]);
});

test('l\'onglet « ⭐ Important » reprend le filtre « Important » du fil de la page', () => {
  const {p, J} = page();
  p.run(`HFIL.tab = 'important';`);
  const D = J('(() => { const d = hfilData(); return {n: d.list.length, imp: feedView(FEED_EV, "important").length, all: d.all.length, cnt: d.n.important}; })()');
  assert.equal(D.n, D.imp);
  assert.equal(D.cnt, D.imp);
  assert.ok(D.imp > 0 && D.imp < D.all, 'moins de lignes que « Tout »');
  assert.ok(J('HFIL_TABS.map(x => x[0])').includes('important'));
  p.run(`HFIL.tab = 'tout';`);
});
