// Phyllis (49-phyllis.js) : elle incarne le temps gagné par l'IA (modèle ai_time). Sa fiche liste tes tickets terminés
// sans leur label de suivi, chacun avec le bouton de la fiche du ticket (bureau-aitime) ; rien sur les autres fiches.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const run = load().run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));

// n tickets terminés à moi, plus : un déjà estimé, un en cours, un inconnu des données des boutons
test.beforeEach(() => run(`var setUp = n => {
    CFG.action_wf = {...CFG.action_wf, ai_time: 'a17e0001-0000'}; ACTIONS.ai_time = true;
    ACTION_BINDS['bureau-aitime'] = {ticket: 'key'};
    byKey.phyllis.wf = ['a17e0001'];
    const mine = Array.from({length: n}, (_, i) => ({key: 'DM-' + (i + 1), cat: 'done', summary: 's' + (i + 1)}));
    chars.find(c => c.boss).team = {tickets: [...mine, {key: 'DM-91', cat: 'done', ai_fb: true}, {key: 'DM-92', cat: 'doing'}, {key: 'DM-93', cat: 'done'}]};
    ACTS = {tickets: [...mine, {key: 'DM-91'}, {key: 'DM-92'}].map(t => ({key: t.key})), prs: []};
  };
  var fiche = who => { // les lancements et les textes de son bloc
    const calls = [], texts = [], lb = launchBlock, fs = foldSection, ce = document.createElement; let count = null;
    document.createElement = () => ({style: {}, className: '', textContent: ''});
    launchBlock = (box, o) => { calls.push([o.action, o.bind]); return {className: 'relaunch', querySelector: () => null}; };
    foldSection = (s, id, t, n) => { count = n; return {appendChild: e => texts.push(e.textContent), insertAdjacentHTML: (w, h) => texts.push(h)}; };
    try { aitBlock({}, byKey[who]); } finally { launchBlock = lb; foldSection = fs; document.createElement = ce; }
    return {calls, texts, count};
  };`));

test('sa fiche : tes tickets terminés pas encore estimés, avec le lancement de la fiche du ticket', () => {
  const f = J('(setUp(2), fiche("phyllis"))');
  assert.deepEqual(f.calls, [['bureau-aitime', {key: 'DM-1'}], ['bureau-aitime', {key: 'DM-2'}]]);
  assert.equal(f.count, 2);
  assert.match(f.texts[0], /1 déjà estimé\./);
  assert.deepEqual(J(`bindsFor('bureau-aitime', {key: 'DM-1'})`), {ticket: 'DM-1'});
});

test('six au plus, le reste est compté', () => {
  const f = J('(setUp(8), fiche("phyllis"))');
  assert.equal(f.calls.length, 6);
  assert.equal(f.count, 8);
  assert.ok(f.texts.some(t => /Et 2 autres/.test(t)));
});

test('rien à estimer : le bloc le dit, aucun bouton', () => {
  const f = J('(setUp(0), fiche("phyllis"))');
  assert.deepEqual(f.calls, []);
  assert.match(f.texts[0], /^Rien à estimer/);
});

test('sans données d\'équipe ni des boutons : pas d\'erreur', () => {
  const f = J('(setUp(2), ACTS = null, chars.find(c => c.boss).team = null, fiche("phyllis"))');
  assert.deepEqual(f.calls, []);
});

test('seulement sur la fiche de l\'agent qui porte le modèle, et quand il est installé', () => {
  assert.equal(J('(setUp(2), fiche("jim"))').count, null);
  assert.equal(J('(setUp(2), CFG.action_wf.ai_time = "", fiche("phyllis"))').count, null);
  assert.equal(J('(setUp(2), ACTIONS.ai_time = false, fiche("phyllis"))').count, null);
});
