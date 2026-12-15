// Le panneau L'Œil du HUD (86-hud-oeil.js) : la tour et un compte par section à gauche, la fiche de l'Œil (renderOeil)
// telle quelle à droite ; pas de redessin pendant une carte Kronn ouverte depuis lui.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`T = DAY0 + 11 * 36e5; setMode('pause');
    globalThis.__list = {kids: [], appendChild(e) { this.kids.push(e); }};
    globalThis.__body = {innerHTML: '', scrollTop: 0, querySelectorAll: () => [], contains: () => false,
      querySelector: s => s === '.hoe-list' ? __list : s === '.fig' ? {replaceWith() {}} : null};`);
  return {p, J};
}

test('œil : enregistré, la tour dit ce qui attend et compte chaque section, la fiche de l\'Œil à droite', () => {
  const {p, J} = page();
  assert.equal(J('[HUD.panels.oeil.icon, HUD.panels.oeil.cls]').join('|'), '👁|hoe-p');
  assert.equal(J('oeilOn()'), true);
  p.run('HUD.panels.oeil.render(__body)');
  const h = J('__body.innerHTML'), all = J('oeRound(T).map(t => oeSec(t))');
  assert.ok(all.length > 0);
  assert.match(h, new RegExp(`${all.length} choses t&#39;attendent`));
  for (const [k, l] of J('OE_SECS')) assert.match(h, new RegExp(`<div[^>]*><b>${all.filter(s => s === k).length}</b><span>${l}</span>`));
  assert.equal(J('__list.kids.length'), 1); // renderOeil a posé sa fiche
});

test('œil : sans tour sur le plan, un message ; le redessin attend la fin d\'une carte Kronn', () => {
  const {p, J} = page();
  p.run('OEIR = null; HUD.panels.oeil.render(__body)');
  assert.match(J('__body.innerHTML'), /Pas de tour/);
  assert.equal(J(`hoeBusy({contains: () => false, querySelector: s => s === '[data-kronn-action-slot]' ? {} : null})`), true);
  assert.equal(J(`hoeBusy({contains: () => false, querySelector: () => null})`), false);
});
