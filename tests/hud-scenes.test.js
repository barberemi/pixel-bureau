// HUD : le panneau « Les scènes » (86-hud-scenes.js) : la galerie de l'étage, un onglet par famille, « ▶ Jouer » lance la scène
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`GATES = []; T = DAY0 + 11 * 36e5; setMode('pause'); var BODY = {innerHTML: '', onclick: null, querySelector: () => null};
    var CLICK = (attr, v) => BODY.onclick({target: {closest: s => s === '[' + attr + ']' ? {dataset: {[attr === 'data-sct' ? 'sct' : 'scp']: v}} : null}});`);
  return {p, J};
}

test('le panneau est enregistré et liste les scènes de la galerie, rangées par famille', () => {
  const {p, J} = page();
  assert.equal(J('typeof HUD.panels.scenes.render'), 'function');
  p.run(`HUD.panels.scenes.render(BODY, immB)`);
  const h = J('BODY.innerHTML'), L = J('galleryScenes().map(x => [x.n, x.fam, x.ok])');
  assert.ok(L.length > 5);
  assert.equal((h.match(/class="sc-c[ "]/g) || []).length, L.length);
  for (const f of new Set(L.map(x => x[1]))) assert.ok(h.includes(`<div class="sc-fam">`) && h.includes(f), f);
  assert.match(h, new RegExp(`Toutes<b>${L.length}</b>`));
  assert.match(h, /Les scènes du RDC/);
  assert.doesNotMatch(h, /—/);
});

test('un onglet ne garde que sa famille', () => {
  const {p, J} = page();
  p.run(`HUD.panels.scenes.render(BODY, immB); CLICK('data-sct', 'Invités')`);
  const h = J('BODY.innerHTML');
  assert.equal((h.match(/class="sc-fam"/g) || []).length, 1);
  assert.equal((h.match(/class="sc-c[ "]/g) || []).length, J(`galleryScenes().filter(x => x.fam === 'Invités').length`));
  p.run(`CLICK('data-sct', '')`);
  assert.ok((J('BODY.innerHTML').match(/class="sc-fam"/g) || []).length > 1, 'Toutes revient');
});

test('« ▶ Jouer » ferme le panneau et lance la démonstration ; une scène indisponible ne joue pas', () => {
  const {p, J} = page();
  p.run(`HUD.panels.scenes.render(BODY, immB); HUD.panel = 'scenes'`);
  const i = J('SC_LIST.findIndex(x => x.ok)');
  p.run(`CLICK('data-scp', '${i}')`);
  assert.equal(J('HUD.panel'), null);
  assert.equal(J('SCENE_DEMO && SCENE_DEMO.n'), J(`SC_LIST[${i}].n`));
  p.run(`demoEnd(); SC_LIST = [{fam: 'X', n: 'off', ok: false, why: 'manque', play: {}}]; HUD.panel = 'scenes'`);
  assert.equal(J('scPlay(0)'), false);
  assert.equal(J('SCENE_DEMO'), null);
  assert.match(J('scHtml(SC_LIST)'), /🔒 Indisponible[\s\S]*|manque/);
});

test('le panneau suit l\'étage : ouvert, un changement d\'étage le refait avec les scènes du nouvel étage', () => {
  const {p, J} = page();
  assert.equal(J('HUD.panels.scenes.floor'), true);
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'page', 'src', '85-hud.js'), 'utf8');
  assert.match(src, /function hudFloorChanged\(\)\{[\s\S]*?def\.floor&&def\.render[\s\S]*?def\.render\(b,immB\)/);
  p.run(`CFG.atelier = true; ATELIER = atelierDemo(); FLOOR = 0; HUD.panels.scenes.render(BODY, immB); var rdc = BODY.innerHTML;
    FLOOR = 1; HUD.panels.scenes.render(BODY, immB);`);
  assert.match(J('rdc'), /du RDC/);
  assert.match(J('BODY.innerHTML'), /du 1er étage/);
});

test('une seule famille de scènes à l\'étage (1er, 3e, -1) : pas d\'onglets, ils montreraient la même liste', () => {
  const {p, J} = page();
  p.run(`CFG.atelier = true; ATELIER = atelierDemo(); FLOOR = 1; HUD.panels.scenes.render(BODY, immB);`);
  assert.equal(J('new Set(galleryScenes().map(x => x.fam)).size'), 1);
  assert.doesNotMatch(J('BODY.innerHTML'), /class="sc-tabs"/);
  p.run(`FLOOR = 0; HUD.panels.scenes.render(BODY, immB);`);
  assert.match(J('BODY.innerHTML'), /class="sc-tabs"/, 'au RDC, plusieurs familles : les onglets restent');
});
