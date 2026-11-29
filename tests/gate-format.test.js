// La gate en carte de décision (gateFmt, 55-actions.js) : le texte brut de pr_update.fix_diff, mis en forme dans la
// fiche : pastille colorée, verdict en gras, alertes, conséquence de chaque bouton, l'essentiel ouvert, le reste replié,
// diff rouge et vert. Une gate dans un autre format reste en texte brut.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load({});
const fmt = msg => page.run(`gateFmt(${JSON.stringify(msg)})`);

const MSG = [
  '🟠 À REGARDER · dm/site#16 · passe 2',
  '3 fil(s) : 1 réponse(s) sans changement, 2 corrigé(s). Contrôles verts.',
  '',
  '⚠ PR de jim : le commit et le push iront sur sa branche, signés de ton nom.',
  '',
  '▶ On pousse ces corrections ?',
  '  ✅ Approuver : commit signé, push, une réponse par fil (résolu s\'il est corrigé), CI relancée',
  '  ✏️ Changements : ton commentaire repart à l\'agent, rien n\'est poussé',
  '  ⛔ Rejeter : rien n\'est poussé ni posté',
  '',
  '── L\'essentiel ──',
  '💬 Path/F.php:12 · jim : c\'est voulu, voir le ticket.',
  '✅ Path/F.php:10 · jim : renommé partout.',
  '',
  '── Le changement · 1 fichier(s), +1 −1 ──',
  'Commit : fix: renomme <la> colonne',
  'a.txt  +1 −1',
  '  @@ -1,2 +1,2 @@',
  '   a',
  '  -de la PR',
  '  +de la PR, renommé',
  '',
  '── Détails ──',
  'Tous les fils :',
  'Contrôles : verts ✅',
].join('\n');

test('la carte : pastille, verdict, alerte, question et conséquence des boutons', () => {
  const h = fmt(MSG);
  assert.match(h, /<div class="gf-h1"><span class="gf-pill gf-warn">À REGARDER<\/span><span class="gf-ref">dm\/site#16 · passe 2<\/span><\/div><div class="gf-v">3 fil\(s\) : 1 réponse/);
  assert.match(h, /<div class="gf-w gf-wa">⚠ PR de jim/);
  assert.match(h, /<div class="gf-q">On pousse ces corrections \?<\/div>/);
  assert.equal((h.match(/<div class="gf-b">([\s\S]*?)<\/div><div class="gf-s">/) || [])[1].split('<div>').length - 1, 3, 'trois boutons');
});

test('l\'essentiel ouvert, le changement et les détails repliés ; diff rouge et vert, texte échappé', () => {
  const h = fmt(MSG);
  assert.match(h, /<div class="gf-s"><div class="gf-t">L&#39;essentiel<\/div><div class="gf-diff"><div class="gf-i">💬 Path/);
  assert.match(h, /<details class="gf-s" open><summary class="gf-t">Le changement · 1 fichier\(s\), \+1 −1<\/summary>/, 'la section après l essentiel : ouverte');
  assert.match(h, /<details class="gf-s"><summary class="gf-t">Détails<\/summary>/);
  assert.match(h, /<div class="gf-l gf-d">-de la PR<\/div>/);
  assert.match(h, /<div class="gf-l gf-a">\+de la PR, renommé<\/div>/);
  assert.match(h, /<div class="gf-l gf-h">@@ -1,2 \+1,2 @@<\/div>/);
  assert.match(h, /<div class="gf-f">Commit : fix: renomme &lt;la&gt; colonne<\/div>/, 'échappé');
});

test('pastille verte ou rouge ; une autre gate : null (texte brut, comme avant)', () => {
  assert.match(fmt(MSG.replace('🟠 À REGARDER', '🟢 PRÊT')), /gf-pill gf-ok">PRÊT/);
  assert.match(fmt(MSG.replace('🟠 À REGARDER', '🔴 RISQUÉ')), /gf-pill gf-err">RISQUÉ/);
  assert.equal(fmt('## ✋ Plan pour DM-1 (mode complet)\n\n### Ce que j\'ai compris'), null);
});

test('une fiche de la mémoire du soir : ses lignes indentées en diff, dans une section à son nom', () => {
  const h = fmt(['🟢 1 LEÇON · Mémoire du soir du 29/11', '1 leçon à valider : la revue cite le ticket.', '',
    '▶ Les agents lisent ces fiches dès leur prochain run ?', '  ✅ Approuver : fiches réécrites', '', '── L\'essentiel ──',
    '📝 Fiche revue : bloquant de #2105', '', '── Fiche revue · +1 −0 ──', '  @@ -1,2 +1,3 @@', '   # Mémoire · revue',
    '  +- [avis] Cite le critère tel qu\'il est écrit dans Jira'].join('\n'));
  assert.match(h, /gf-pill gf-ok">1 LEÇON</);
  assert.match(h, /<details class="gf-s" open><summary class="gf-t">Fiche revue · \+1 −0<\/summary><div class="gf-diff"><div class="gf-l gf-h">@@/, 'le diff de la fiche, ouvert');
  assert.match(h, /<div class="gf-l gf-a">\+- \[avis\] Cite le critère/);
});

test('un long verdict : coupé à trois lignes, un clic l\'ouvre (le panneau de droite fait 340 px)', () => {
  const long = 'Côté ticket, une maquette citée doit s\'accompagner de la liste de tous les écarts visuels. '.repeat(4);
  const h = fmt(MSG.replace('3 fil(s) : 1 réponse(s) sans changement, 2 corrigé(s). Contrôles verts.', long));
  assert.match(h, /<details class="gf-more"><summary><span class="gf-v gf-clamp">Côté ticket/);
  assert.match(h, /<span class="gf-lt">Lire tout<\/span>/);
});

test('toute ligne avant la question est une alerte : l\'annonce ⚡ du rejeu ne disparaît plus', () => {
  const h = fmt(MSG.replace('⚠ PR de jim', '⚡ Rejeu de Palpatine · 6 leçons à valider ensuite.\n⚠ PR de jim'));
  assert.match(h, /<div class="gf-w">⚡ Rejeu de Palpatine · 6 leçons à valider ensuite.<\/div><div class="gf-w gf-wa">⚠ PR de jim/);
});
