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
  for (const l of ['✏️ Changements…', '🛠 Corriger', 'Modifier', '👁 Faire relire', '⟳ Remettre à jour'])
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

// boutons de l'appli de poche (2026-12) : libellé court en Silkscreen, sans émoji en couleur
const px = label => run(`pxLabel(${JSON.stringify(label)})`);
test('libellé des boutons : émojis en couleur retirés, flèches et signes gardés', () => {
  assert.equal(px('📮 Revoir mes règles'), 'Revoir mes règles');
  assert.equal(px('✅ Approuver'), 'Approuver');
  assert.equal(px('✏️ Changements…'), 'Changements…');
  assert.equal(px('👨‍💻 Code'), 'Code');
  assert.equal(px('🏢 RDC'), 'RDC');
  assert.equal(px('Ouvrir ↗'), 'Ouvrir ↗');
  assert.equal(px('← Toute l\'équipe'), '← Toute l\'équipe');
  assert.equal(px('Replier ⟩'), 'Replier ⟩');
  assert.equal(px('⏪'), '');
  assert.equal(px('🇫🇷 FR'), 'FR');
  for (const [l, want] of [['☀ Récap', 'Récap'], ['✍ 2e 2', '2e 2'], ['🛠 3e 3', '3e 3'], ['⚙ Agents', 'Agents'], ['👍🏽 Bravo', 'Bravo'],
    ['▶ Rejouer', '▶ Rejouer'], ['↩ Revenir', '↩ Revenir'], ['✔ Fait', 'Fait'], ['✖ Refuser', 'Refuser'], ['↻ Relancer', '↻ Relancer'], ['■ STOP', '■ STOP']])
    assert.equal(px(l), want, l);
});

// un faux bouton suffisant pour pxButton et toneButton : texte, dataset, matches, querySelector, parcours des textes
function fakeButton(label, cls = '') {
  const nodes = [{nodeValue: label}];
  return {
    dataset: {}, className: cls,
    get textContent() { return nodes.map(n => n.nodeValue).join(''); },
    set textContent(v) { nodes.length = 0; nodes.push({nodeValue: v}); },
    matches: sel => cls && sel.split(',').some(s => s.trim() === '.' + cls),
    querySelector: () => null, _nodes: nodes,
  };
}
test('bouton court : data-px et émoji retiré ; le sens donné par l\'icône reste', () => {
  run(`globalThis.document=Object.assign(globalThis.document||{},{createTreeWalker:b=>{let i=0;return{nextNode:()=>b._nodes[i++]||null};}})`);
  const b = fakeButton('⛔ Non');
  const out = run(`(b=>{toneButton(b);pxButton(b);toneButton(b);return {px:b.dataset.px,txt:b.textContent,tone:b.dataset.tone};})`)(b);
  assert.deepEqual({...out}, {px: '1', txt: 'Non', tone: 'err'});
  b.textContent = 'Plus tard';
  run(`(b=>{toneButton(b);pxButton(b);})`)(b);
  assert.equal(b.dataset.tone, undefined, 'libellé réécrit : l\'ancienne icône ne compte plus');
});
test('long texte, carte ou personne : pas de data-px, texte intact', () => {
  for (const [l, c] of [['Refondre le lecteur vidéo : sous-titres, pistes audio', ''], ['📗 Michael au bureau', 'wc'], ['Michael', 'who']]) {
    const b = fakeButton(l, c);
    run(`(b=>pxButton(b))`)(b);
    assert.equal(b.dataset.px, undefined, l);
    assert.equal(b.textContent, l, l);
  }
});
