// Le panneau Mur Kanban du HUD (86-hud-kanban.js) : les vraies colonnes, un onglet par personne, une carte par ticket ;
// un ticket ouvre sa fiche dans le volet du vrai Mur Kanban (ses boutons d'action y restent).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`T = DAY0 + 11 * 36e5; setMode('pause'); HKB_WHO = '';
    globalThis.__body = {innerHTML: '', scrollTop: 0, querySelectorAll: () => [], querySelector: () => null, contains: () => false};
    globalThis.__ev = sel => ({target: {closest: s => s === sel[0] ? {dataset: sel[1]} : null}});`);
  return {p, J};
}

test('kanban : enregistré, il rend les colonnes de la démo, Déployé en bande', () => {
  const {p, J} = page();
  assert.equal(J('[HUD.panels.kanban.title, HUD.panels.kanban.icon, HUD.panels.kanban.cls]').join('|'), 'Mur Kanban|📋|hkb-p');
  p.run('HUD.panels.kanban.render(__body)');
  const h = J('__body.innerHTML'), cols = J('kanbanCols().map(c => [c.k, c.list.length])');
  for (const [k, n] of cols.filter(c => c[0] !== 'done')) assert.match(h, new RegExp(`<span>${J(`TCAT.${k}.t`)}</span><b>${n}</b>`));
  const done = cols.find(c => c[0] === 'done')[1];
  assert.match(h, new RegExp(`data-hkd="1"[^>]*>.*Déployé · ${done}<`));
  // quatre cartes au plus par colonne, puis « + N autres »
  const doing = cols.find(c => c[0] === 'doing')[1];
  if (doing > 4) assert.match(h, new RegExp(`\\+ ${doing - 4} autres?<`));
  assert.ok((h.match(/data-hkt=/g) || []).length <= 5 * 4);
  assert.doesNotMatch(h, /—/);
});

test('kanban : un onglet filtre sur les tickets de la personne, « Non assigné » sur les autres', () => {
  const {p, J} = page();
  p.run('HUD.panels.kanban.render(__body)');
  const who = J('kbPeople()[0].key'), mine = J(`byKey[${JSON.stringify(who)}].team.tickets.filter(x => x.cat !== 'done').map(x => x.key)`);
  p.run(`hkbClick(__ev(['[data-hkw]', {hkw: ${JSON.stringify(who)}}]), __body)`);
  const keys = J('[...__body.innerHTML.matchAll(/data-hkt="([^"]+)"/g)].map(m => m[1])');
  assert.ok(keys.length > 0);
  assert.ok(keys.every(k => mine.includes(k)), keys.join(','));
  assert.match(J('__body.innerHTML'), new RegExp(`hkb-tab on[^"]*" [^>]*data-hkw="${who}"`));
  p.run(`hkbClick(__ev(['[data-hkw]', {hkw: '-'}]), __body)`);
  const un = J('(TEAM.unassigned || []).filter(x => x.cat !== "done").map(x => x.key)');
  const shown = J('[...__body.innerHTML.matchAll(/data-hkt="([^"]+)"/g)].map(m => m[1])');
  assert.ok(shown.every(k => un.includes(k)), shown.join(','));
  if (un.length) assert.ok(shown.length > 0);
});

test('kanban : un ticket ferme le panneau et ouvre sa fiche dans le Mur Kanban, filtré comme le panneau', () => {
  const {p, J} = page();
  p.run(`HUD.panel = 'kanban'; HUD.panels.kanban.render(__body); globalThis.__open = []; openKanban = o => __open.push(o);`);
  const who = J('kbPeople()[0].key');
  p.run(`hkbClick(__ev(['[data-hkw]', {hkw: ${JSON.stringify(who)}}]), __body)`);
  const key = J('__body.innerHTML.match(/data-hkt="([^"]+)"/)[1]');
  p.run(`hkbClick(__ev(['[data-hkt]', {hkt: ${JSON.stringify(key)}}]), __body)`);
  assert.deepEqual(J('__open'), [{who, ticket: key}]);
  assert.equal(J('HUD.panel'), null);
  // la bande Déployé : le Mur entier
  p.run(`hkbClick(__ev(['[data-hkd]', {hkd: '1'}]), __body)`);
  assert.deepEqual(J('__open[1]'), {who});
});

test('kanban : sans données d\'équipe, un message plutôt qu\'une erreur', () => {
  const {p, J} = page();
  p.run('TEAM = null; HUD.panels.kanban.render(__body)');
  assert.match(J('__body.innerHTML'), /pas encore publiées/);
});
