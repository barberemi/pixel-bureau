// HUD : le panneau « Les étages » (86-hud-etages.js) : une tuile par étage, ses chiffres réels, un clic y monte
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`GATES = []; CFG.atelier = true; ATELIER = atelierDemo(); SUPPORT = supportDemo(); REDACTION = redactionDemo(); T = DAY0 + 11 * 36e5; setMode('pause');
    var BODY = {innerHTML: '', onclick: null};`);
  return {p, J};
}
const tile = (h, f) => (h.match(new RegExp(`<div class="he-t[^"]*" data-hef="${f}"[\\s\\S]*?(?=<div class="he-t[ \"]|<div class="he-foot)`)) || [''])[0];

test('le panneau est enregistré et se dessine sur la démo : les étages installés, de haut en bas, les Combles sous cadenas', () => {
  const {p, J} = page();
  assert.equal(J('typeof HUD.panels.etages.render'), 'function');
  p.run(`HUD.panels.etages.render(BODY, immB)`);
  const h = J('BODY.innerHTML');
  assert.deepEqual([...h.matchAll(/data-hef="(-?\d)"/g)].map(m => +m[1]), J('floorsOn()'));
  assert.match(h, /class="he-t he-lock"[^>]*>[\s\S]*Fermé : trouve le digicode/, 'les Combles fermées, sans data-hef');
  assert.match(tile(h, 0), /Tu es ici/);
  assert.doesNotMatch(h, /—/);
});

test('les chiffres de chaque étage sont ceux de la page : bureaux, ce qui t\'attend, pannes', () => {
  const {p, J} = page();
  p.run(`HUD.panels.etages.render(BODY, immB)`);
  const h = J('BODY.innerHTML');
  for (const f of J('floorsOn().filter(f => f)')) {
    const r = J(`imRows(T).find(r => r.f === ${f})`), w = J(`waitList().filter(x => x.fl === ${f}).length`), t = tile(h, f);
    if (r.cap) assert.match(t, new RegExp(`${r.cnt}/${r.cap} bureaux`), 'étage ' + f);
    if (w) assert.match(t, new RegExp(`✋ ${w} t'attend`), 'étage ' + f);
    if (r.pannes) assert.match(t, /\d+ pannes?</, 'étage ' + f);
  }
});

test('les Combles ouvertes : leur tuile se clique ; un clic sur un étage y monte et ferme le panneau', () => {
  const {p, J} = page();
  p.run(`CB_OPEN = true; HUD.panels.etages.render(BODY, immB)`);
  assert.match(J('BODY.innerHTML'), /data-hef="4"/);
  p.run(`HUD.panel = 'etages'; BODY.onclick({target: {closest: s => s === '[data-hef]' ? {dataset: {hef: '1'}} : null}})`);
  assert.deepEqual(J('[FLOOR, HUD.panel]'), [1, null]);
});

test('les vignettes des étages pas encore vus sont dessinées hors écran à l\'ouverture du panneau, sans toucher l\'étage affiché', () => {
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'page', 'src', '86-hud-etages.js'), 'utf8');
  assert.match(src, /heShot\(true\);[^\n]*\n  heShotAll\(\);/);
  assert.match(src, /finally\{FLOOR=keep\.FLOOR;AT_H=keep\.AT_H;ctx=keep\.ctx;\}/, 'l\'étage, la hauteur et la toile reviennent');
  assert.match(src, /\(f===4&&!comblesOn\(\)\)/, 'les Combles fermées restent sous cadenas');
});
