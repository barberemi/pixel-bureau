// Temps passé IA (47-tempsia.js) : la fenêtre du tri lit le dataset temps_ia (workflows/temps_ia.py) ; cases, fusion en
// deux cartes, défaire, points proposés d'après le temps gardé et modifiables, code TPIA1 copié pour la carte Kronn.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load({layout: 'darkmode'});
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));
const L = (id, date, minutes, extra = {}) => ({id, garder: true, date, workflow: 'Le Bureau · ventes', action: 'Création', detail: 'Ligne ' + id,
  minutes, pr: '', preuves: '1 session', raison: '', sessions: ['s' + id], origines: [], ...extra});
const DS = {run: 'r1', statut: 'tri', sprint: '42', ticket: {key: 'DM-8240', summary: 'Suivi', url: ''}, minutes: 0, points_proposes: 0, points: 0,
  lignes: [L('L1', '21/09', 200), L('L2', '23/09', 40, {detail: 'Correctif des réponses', action: 'Correction', pr: 'PR #218'}),
    L('L3', '24/09', 90), L('L4', '28/09', 15, {garder: false, raison: 'pas de l\'outillage IA ?'}), {nope: 1}]};
const reset = () => run(`TI=readTempsIa({datasets:{temps_ia:{current:${JSON.stringify(JSON.stringify(DS))}}}});TI_ED=null;GATES=[];`);

test('lecture du dataset : lignes sans id écartées, absent ou cassé', () => {
  reset();
  assert.deepEqual(J('TI.lignes.map(l=>l.id)'), ['L1', 'L2', 'L3', 'L4']);
  assert.equal(J('readTempsIa({datasets:{}})'), null);
  assert.equal(J('readTempsIa({datasets:{temps_ia:{current:"{cassé"}}})'), null);
  assert.equal(J('readTempsIa({datasets:{temps_ia:{current:{lignes:[]}}}})'), null, 'sans run');
});

test('points proposés : < 1 h = 1, ½ j = 3, 1 j = 8, 1 j ½ = 13, au-delà 21 ; durée lisible', () => {
  assert.deepEqual(J('[30,59,60,150,209,300,419,629,630,2000].map(tiPoints)'), [1, 1, 2, 3, 3, 8, 8, 13, 21, 21]);
  assert.deepEqual(J('[3,40,60,130,605].map(tiDuree)'), ['~5 min', '~40 min', '~1 h', '~2 h 10', '~10 h']);
});

test('tri ouvrable seulement pendant que la gate « tri » de ce run attend (démo : toujours)', () => {
  reset();
  assert.equal(J('tiOpenable()'), false);
  run("GATES=[{run:'r1',gate:'validation'}];");
  assert.equal(J('tiOpenable()'), false);
  run("GATES=[{run:'r1',gate:'tri'}];");
  assert.equal(J('tiOpenable()'), true);
  run("TI.statut='poste';");
  assert.equal(J('tiOpenable()'), false);
});

test('cases et points : le total ne compte que les lignes gardées ; points choisis, sinon proposés', () => {
  reset();
  run('tiState();');
  assert.equal(J('tiTotal(TI_ED)'), 330);
  assert.equal(J('tiProposed(TI_ED)'), 8);
  run("TI_ED.lignes.find(l=>l.id==='L1').garder=false;");
  assert.equal(J('tiProposed(TI_ED)'), 3);
  run('TI_ED.points=8;');
  assert.equal(J('tiChosen(TI_ED)'), 8);
});

test('fusion : deux cartes en une, ordre du récap, temps additionnés ; défaire rend les deux', () => {
  reset();
  run("tiState();tiMerge(TI_ED,'L3','L2');");
  const m = J("TI_ED.lignes.find(l=>l.id==='L2')");
  assert.deepEqual(J('TI_ED.lignes.map(l=>l.id)'), ['L1', 'L2', 'L4']);
  assert.deepEqual(m.origines, ['L2', 'L3']);
  assert.equal(m.minutes, 130);
  assert.equal(m.date, '23 → 24/09');
  assert.equal(m.detail, 'Correctif des réponses, ligne L3');
  assert.equal(m.action, 'Correction', 'les champs de la plus ancienne');
  assert.equal(m.pr, 'PR #218');
  run("tiUndo(TI_ED,'L2');");
  assert.deepEqual(J('TI_ED.lignes.map(l=>l.id).sort()'), ['L1', 'L2', 'L3', 'L4']);
  assert.equal(J("TI_ED.lignes.find(l=>l.id==='L2').minutes"), 40);
});

test('une carte écartée fusionnée est gardée ; code TPIA1 : run, lignes, origines, points', () => {
  reset();
  run("tiState();tiMerge(TI_ED,'L4','L1');TI_ED.points=8;");
  assert.equal(J("TI_ED.lignes.find(l=>l.id==='L1').garder"), true);
  const code = J('tiCode(TI_ED)');
  assert.ok(code.startsWith('TPIA1:'));
  const d = JSON.parse(Buffer.from(code.slice(6), 'base64').toString('utf8'));
  assert.equal(d.run, 'r1');
  assert.equal(d.points, 8);
  assert.deepEqual(d.lignes.map(l => [l.id, l.garder, l.origines]), [['L1', true, ['L1', 'L4']], ['L2', true, []], ['L3', true, []]]);
});

test('démo : un récap à trier, ouvrable, les points proposés cohérents avec le temps', () => {
  const d = J('tempsIaDemo()');
  assert.equal(d.statut, 'tri');
  assert.equal(J('tiPoints(' + d.lignes.filter(l => l.garder).reduce((a, l) => a + l.minutes, 0) + ')'), d.points_proposes);
});
