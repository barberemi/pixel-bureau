// Les listes de la page en cartes de l'appli (ap-card) : cadre, ombre dure et l'état en étiquette penchée de coin
// (todos, blocs de la fiche d'un agent, Qui fait quoi, Œil).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load({layout: 'darkmode'});
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));

test('todos : une ap-card par todo, la priorité, le canard ou « Faite » en coin, supprimer au bout des actions', () => {
  run(`TD_PEND=[];DUCKS=[{id:'d9',awaiting:true}];TV=false;ACTIONS.todo=true;`);
  const card = t => J(`tdCard(${JSON.stringify(t)})`);
  const hi = card({id: 't1', title: 'Relire', col: 'todo', priority: 'high'});
  assert.match(hi, /^<div class="ap-card td-card"/);
  assert.match(hi, /<span class="sctag" style="background:var\(--env-red\);color:#fff">Urgent<\/span>/);
  assert.match(hi, /<div class="td-act">.*data-do="duck".*class="td-del" data-do="delete"[^>]*>🗑<\/button><\/div>/);
  assert.doesNotMatch(hi, /<div class="td-m">/, 'la priorité n\'est plus répétée dans la carte');
  assert.match(card({id: 't2', title: 'x', col: 'todo', priority: 'low'}), /background:var\(--sc-idle\)">Plus tard/);
  assert.match(card({id: 't3', title: 'x', col: 'duck', disc: 'd9'}), /background:var\(--env-gold\)">🦆 t&#39;attend/);
  assert.match(card({id: 't4', title: 'x', col: 'done'}), /background:var\(--env-green\)">Faite/);
  run('ACTIONS.todo=false;');
  assert.doesNotMatch(card({id: 't5', title: 'x', col: 'todo'}), /td-del|td-act/, 'lecture seule : ni actions ni suppression');
});

test('fiche d\'un agent : l\'étiquette du dernier run, posée une seule fois et mise à jour', () => {
  const now = J('T');
  assert.deepEqual(J('lastTag(null)'), ['Pas encore lancé', 'var(--sc-idle)']);
  assert.equal(J(`lastTag({status:'Success',_s:${now}})[1]`), 'var(--env-green)');
  assert.match(J(`lastTag({status:'Success',_s:${now}})[0]`), /^✓ \d/);
  assert.match(J(`lastTag({status:'Failed',_s:${now}})[0]`), /^✗ /);
  assert.deepEqual(J(`lastTag({status:'Running',_s:${now}})`), ['En cours', 'var(--env-gold)']);
  run(`var RLH = {kids: [], prepend(x) { this.kids.unshift(x); }};
    document.createElement = t => ({tag: t, style: {}, className: ''});
    rlTag(RLH, 'Prêt', 'var(--env-green)'); rlTag(RLH, '1 champ à remplir', 'var(--env-red)');`);
  assert.equal(J('RLH.kids.length'), 1, 'une seule étiquette par bloc');
  assert.deepEqual(J('[RLH.kids[0].className, RLH.kids[0].textContent, RLH.kids[0].style.color]'), ['sctag', '1 champ à remplir', '#fff']);
});

test('Qui fait quoi : l\'état court en étiquette de coin, l\'heure reste à sa place', () => {
  assert.equal(J(`whoTags('<span class="wn">Kevin<span class="ws">baie 1 · 14 h 38</span></span>')`),
    '<span class="wn">Kevin<span class="ws"><span class="wtag">baie 1</span>14 h 38</span></span>');
  assert.equal(J(`whoTags('<span class="ws">au bureau</span>')`), '<span class="ws"><span class="wtag">au bureau</span></span>');
});

test('Œil : l\'état principal en étiquette de coin, son auteur reste en pastille, le reste aussi', () => {
  const h = J(`oeChips({kind:'fix',p:{review:'changes',last:{k:'changes',who:'jimh'},threads:2,ci:'ko'}})`);
  assert.match(h, /^<span class="oe-tag rq">changements demandés<\/span><div class="oe-chips"><span class="">jimh<\/span><span class="">2 fils<\/span><span class="cf">CI rouge<\/span><\/div>$/);
  assert.equal(J(`oeChips({kind:'fix',p:{threads:1}})`), '<div class="oe-chips"><span class="">1 fil</span></div>', 'sans état : pas d\'étiquette');
});
