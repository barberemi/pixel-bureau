// Le sens des boutons (46-boutons.js, style A) : vert oui, jaune modifier, rouge refuser, lu sur le libellé.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const {run} = load({});
const tone = label => run(`toneOf(${JSON.stringify(label)})`);

test('vert : oui, lancer, ouvrir', () => {
  for (const l of ['✅ Approuver', '▶ Lancer…', 'Lancer', '↻ Relancer', '🚀 Mettre en prod', '🤖 Implémenter', 'Ouvrir ›', 'Ouvrir dans le Kanban', 'Envoyer'])
    assert.equal(tone(l), 'ok', l);
});

test('jaune : modifier, changer, faire relire', () => {
  for (const l of ['✏️ Changements…', '🛠 Corriger', 'Modifier', '👁 Faire relire'])
    assert.equal(tone(l), 'warn', l);
});

test('rouge : refuser, arrêter ; le rouge passe en premier', () => {
  for (const l of ['⛔ Rejeter', '■ STOP', 'Arrêter', 'Refuser ?', 'Supprimer', 'Arrêter le lancement'])
    assert.equal(tone(l), 'err', l);
});

test('neutre : naviguer, filtrer, annuler, un mot dans un autre, un long texte', () => {
  for (const l of ['▶ Rejouer', 'Annuler', 'Replier ⟩', '🔍 Chercher', '☀ Récap', 'Tous', '⏪', 'Lancement prévu', 'Stopper', '',
    'Ouvrir ' + 'x'.repeat(80), '🛠 3e 3/3 ✋ 1', '🚀 MEP 12', '🚀 Ryan Implémentation et MEP'])
    assert.equal(tone(l), '', l);
});
