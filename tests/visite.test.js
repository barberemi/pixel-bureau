// La visite guidée de la démo publique (demo/visite.js) : ses huit étapes et la place de sa bulle. Le parcours au clic est
// joué dans Chrome par tools/demo.py --chrome.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const {load} = require('./helpers/page.js');

const D = path.join(__dirname, '..', 'demo');
const {run} = load({config: JSON.parse(fs.readFileSync(path.join(D, 'config.json'), 'utf8')), owner: 'p_remi'});
run(fs.readFileSync(path.join(D, 'visite.js'), 'utf8'));
const J = c => JSON.parse(run('JSON.stringify(' + c + ')'));

test('huit étapes, dans l\'ordre ; le visiteur clique aux étapes 2, 3, 5, 6 et 7', () => {
  assert.deepEqual(J('V_STEPS.map(s => s.k)'), ['Équipe', 'Ticket', 'Plan', 'Code', 'Contrôles', 'Départ', 'Feu vert', 'En prod']);
  assert.deepEqual(J('V_STEPS.map((s, i) => s.clic ? i + 1 : 0).filter(Boolean)'), [2, 3, 5, 6, 7]);
  assert.ok(J('V_STEPS.every(s => s.t && s.x && (s.clic || s.sp))'));
});

test('textes : pas de tiret cadratin', () => assert.doesNotMatch(J('V_STEPS.map(s => s.t + s.x).join() + Object.values(V_MSG).join()'), /\u2014/));

const sur = (a, b) => Math.max(0, Math.min(a.left + a.width, b.left + b.width) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.top + a.height, b.top + b.height) - Math.max(a.top, b.top));
const choix = (r, evite = [], cote = 'droite', W = 1280, H = 680) => J(`vChoix(${JSON.stringify(r)}, 360, 300, ${W}, ${H}, ${JSON.stringify(evite)}, '${cote}')`);

test('bulle : du côté demandé s\'il a la place, sinon de l\'autre, jamais sur la cible ni hors de l\'écran', () => {
  const milieu = {left: 500, top: 250, width: 100, height: 60}, bord = {left: 1100, top: 300, width: 150, height: 40};
  assert.equal(choix(milieu).left, 624);
  assert.equal(choix(milieu, [], 'bas').top, 328);
  assert.equal(choix(bord).left, 1100 - 360 - 24);
  for (const r of [milieu, bord]) for (const c of ['droite', 'gauche', 'bas', 'haut']) {
    const b = choix(r, [], c);
    assert.equal(sur(b, r), 0);
    assert.ok(b.left >= 12 && b.top >= 64 && b.left + b.width <= 1268 && b.top + b.height <= 664, c);
  }
});

test('bulle : ni sur le tiroir qui porte la cible, ni sur le personnage dont elle parle (Fusée, petit écran)', () => {
  const bouton = {left: 870, top: 338, width: 374, height: 38}, tiroir = {left: 848, top: 58, width: 414, height: 526}, fusee = {left: 560, top: 290, width: 125, height: 100};
  const b = choix(bouton, [tiroir, fusee]);
  assert.deepEqual([sur(b, bouton), sur(b, tiroir), sur(b, fusee)], [0, 0, 0]);
});

test('cartes de validation : le nom interne de l\'étape ne se lit pas', () => {
  assert.equal(J("vSansEtape('Implémenter un ticket · étape gate_plan')"), 'Implémenter un ticket');
  assert.equal(J("vSansEtape('Mise en prod d\\'une PR')"), 'Mise en prod d\'une PR');
});

test('plateau TV : aucune bulle sur le titre « Mises en prod » ; ailleurs, elles restent', () => {
  const b = z => J(`bubbleFor({key: 'x'}, {st: 'proud', zone: '${z}', bubble: '🎺', big: true}, 0, 0)`);
  assert.equal(b('stage'), null);
  assert.equal(b('stagesax').head, '🎺');
});

test('téléphone, étape 4 : le texte et la cible du tiroir, pas « À droite »', () => {
  const code = 'V_STEPS.find(s => s.k === "Code")';
  assert.match(J(code + '.x'), /À droite/);
  assert.doesNotMatch(J(code + '.tel.x'), /droite/);
  run('innerWidth = 390');
  assert.equal(J(`vTiroir(${code}) === ${code}.tel`), true);
  run('innerWidth = 1280');
  assert.equal(J(`vTiroir(${code})`), null);
});

test('cible du tiroir : seulement sa partie visible', () => {
  const tiroir = {left: 10, top: 60, width: 340, height: 480};
  assert.deepEqual(J(`vCoupe({left: 0, top: 50, width: 300, height: 900}, ${JSON.stringify(tiroir)})`), {left: 10, top: 60, width: 290, height: 480});
  assert.equal(J(`vCoupe({left: 0, top: 700, width: 300, height: 90}, ${JSON.stringify(tiroir)})`).height, 0);
});
