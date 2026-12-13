// Fiche d'un collègue (60-fiches.js) : ses tickets et ses PR sont dans le Mur Kanban (63-kanban.js), la palette des statuts.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load();
const run = page.run;
test('palette : une seule table des statuts de ticket, « en cours » vert et distinct de « déployé »', () => {
  const t = JSON.parse(run(`JSON.stringify({tcat: Object.fromEntries(Object.entries(TCAT).map(([k, v]) => [k, v.c])), cat: CAT_COLOR})`));
  assert.deepEqual(t.cat, t.tcat); // bulles, KPI, fil, « Qui fait quoi », TV : les couleurs de TCAT
  assert.equal(t.tcat.doing, '#4cc27c');
  assert.equal(new Set(Object.values(t.tcat)).size, Object.keys(t.tcat).length); // six statuts, six couleurs
});
