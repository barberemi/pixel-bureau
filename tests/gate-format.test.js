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
  '◦ ✓ contrôles verts · 1 fichier(s), +1 −1 · ⚠ 1 à trancher',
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

test('la carte : pastille, référence et temps de lecture, verdict, puces, alerte ; ni question ni conséquences (boutons en bas)', () => {
  const h = fmt(MSG);
  assert.match(h, /<div class="gf-h1"><span class="gf-pill gf-warn">À REGARDER<\/span><span class="gf-ref">dm\/site#16 · passe 2<\/span><span class="gf-rt">lecture ≈ \d+ s<\/span><\/div><div class="gf-v">3 fil\(s\) : 1 réponse/);
  assert.match(h, /<div class="gf-chips"><span class="gf-c gf-c-ok">contrôles verts<\/span><span class="gf-c">1 fichier\(s\), \+1 −1<\/span><span class="gf-c gf-c-warn">1 à trancher<\/span><\/div>/);
  assert.match(h, /<div class="gf-w gf-wa">⚠ PR de jim/);
  assert.doesNotMatch(h, /On pousse ces corrections|Approuver|rien n&#39;est poussé/, 'la question et les conséquences : pour Kronn seulement');
});

test('l\'essentiel en colonne, compte à droite ; le changement ouvert, diff à barre de fichier et numéros, texte échappé', () => {
  const h = fmt(MSG);
  assert.match(h, /<div class="gf-s"><div class="gf-t"><span>L&#39;essentiel<\/span><span class="gf-tc">2<\/span><\/div><div class="gf-key"><div class="gf-it"><i>💬<\/i><span><small>Path\/F.php:12 · jim<\/small>c&#39;est voulu/);
  assert.match(h, /<details class="gf-s" open><summary class="gf-t"><span>Le changement<\/span><span class="gf-tc">1 fichier\(s\), <b class="gf-na">\+1<\/b> <b class="gf-nd">−1<\/b><\/span><\/summary>/, 'la section après l essentiel : ouverte');
  assert.match(h, /<details class="gf-s"><summary class="gf-t"><span>Détails<\/span><\/summary>/);
  assert.match(h, /<div class="gf-fh"><span>a.txt<\/span>/, 'la barre du fichier');
  assert.match(h, /<div class="gf-r gf-rh"><span class="gf-ln">⋯<\/span><span>@@ -1,2 \+1,2 @@<\/span><\/div><div class="gf-r"><span class="gf-ln">1<\/span><span> a<\/span><\/div><div class="gf-r gf-rd"><span class="gf-ln">2<\/span><span>-de la PR<\/span><\/div><div class="gf-r gf-ra"><span class="gf-ln">2<\/span><span>\+de la PR, renommé<\/span>/, 'numéros lus dans le @@');
  assert.match(h, /<div class="gf-cm">Commit : fix: renomme &lt;la&gt; colonne<\/div>/, 'échappé');
});

test('les aperçus : bulle Teams, cartes de ticket, étapes de la suite', () => {
  const base = ['🟢 PRÊT · x', 'Verdict.', '', '▶ Q ?', '  ✅ Approuver : a', ''];
  const sup = fmt([...base, '── L\'essentiel ──', '❓ Question : c\'était le lien ?', '', '── Ce qui sera posté ──', '🔎 Cause : le lien.'].join('\n'));
  assert.match(sup, /<div class="gf-teams">[\s\S]*<div>🔎 Cause : le lien.<\/div><div class="gf-sig">Généré de manière automatique 🤖<\/div>/);
  const tk = fmt([...base, '── L\'essentiel ──', '🎫 T1 · Generate XLIFF · Story · 8 pts · front_a', '🎫 T2 · Remove XLIFF · Story · 5 pts · front_b · bloqué par T1'].join('\n'));
  assert.match(tk, /<span>Les tickets<\/span><span class="gf-tc">2<\/span>/);
  assert.match(tk, /<div class="gf-tk"><div class="gf-tk-top"><span>T2 · Story · front_b<\/span><span>5 pts<\/span><\/div><b>Remove XLIFF<\/b><span class="gf-c gf-c-warn">bloqué par T1<\/span>/);
  const mep = fmt([...base, '── La suite ──', '1. Rebase et squash', '2. La production : ta validation'].join('\n'));
  assert.match(mep, /<div><span class="gf-sn">1<\/span><span>Rebase et squash<\/span><span class="gf-st">auto<\/span><\/div><div><span class="gf-sn">2<\/span><span>La production<\/span><span class="gf-st gf-st-me">toi<\/span>/);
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
  assert.match(h, /<details class="gf-s" open><summary class="gf-t"><span>Fiche revue<\/span><span class="gf-tc"><b class="gf-na">\+1<\/b> <b class="gf-nd">−0<\/b><\/span><\/summary><div class="gf-dx"><div class="gf-r gf-rh">/, 'le diff de la fiche, ouvert');
  assert.match(h, /<div class="gf-r gf-ra"><span class="gf-ln">2<\/span><span>\+- \[avis\] Cite le critère/);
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

test('le temps de lecture compte la section ouverte d\'office (le diff se lit)', () => {
  const t = h => +(/lecture ≈ (\d+) s/.exec(h) || [])[1];
  const sans = fmt(['🟢 PRÊT · x', 'Verdict.', '', '▶ Q ?', '  ✅ Approuver : a', '', '── L\'essentiel ──', '✅ fait'].join('\n'));
  const avec = fmt(['🟢 PRÊT · x', 'Verdict.', '', '▶ Q ?', '  ✅ Approuver : a', '', '── L\'essentiel ──', '✅ fait', '', '── Fiche impl · +1 −0 ──',
    '  @@ -1 +1,2 @@', '   - a', '  +- ' + 'une longue leçon qui se lit en entier dans le diff, '.repeat(8)].join('\n'));
  assert.ok(t(avec) > t(sans) + 10, `${t(sans)} s puis ${t(avec)} s`);
});
