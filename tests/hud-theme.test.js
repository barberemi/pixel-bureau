// Le HUD, 🎨 Thème (86-hud-theme.js) : les thèmes de la page (UI_SKINS, applySkin, gardé dans ce navigateur) et le décor
// de saison (THEMES : selon la date, forcé, aucun) ; un clic choisit et montre l'aperçu, un second clic ou Entrée applique.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');
const {withDom} = require('./helpers/fakedom.js');

const page = load({layout: 'darkmode'});
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));
run(`T = DAY0 + 11 * 36e5; setMode('pause');`);
const body = dom => { const b = dom.doc.createElement('div'); b.className = 'immb-pbody'; dom.doc.body.append(b); return b; };

test('enregistré dans le panneau central, avec un rendu et une fermeture', () => {
  assert.equal(run('typeof HUD.panels.theme.render'), 'function');
  assert.equal(run('typeof HUD.panels.theme.close'), 'function');
  assert.equal(run('HUD.panels.theme.title'), 'Thème');
});

test('le rendu : une carte par thème (l\'actuel marqué), les saisons de THEMES entre « Selon la date » et « Aucun »', () => withDom(page, dom => {
  run("applySkin('darkmode');THEME_FORCE=null;");
  const b = body(dom);
  run('HUD.panels.theme.render(document.querySelector(".immb-pbody"))');
  assert.deepEqual(b.querySelectorAll('[data-hsk]').map(e => e.getAttribute('data-hsk')), J('Object.keys(UI_SKINS)'));
  assert.equal(b.querySelector('.pt-c.cur').getAttribute('data-hsk'), 'darkmode');
  assert.deepEqual(b.querySelectorAll('[data-ts]').map(e => e.getAttribute('data-ts')), ['auto', ...J('THEMES.map(t=>t.id)'), 'off']);
  assert.deepEqual(b.querySelectorAll('.pt-d.cur').map(e => e.getAttribute('data-ts')), [null, 'auto'], 'le Bureau (univers) et « Selon la date »');
  assert.match(b.querySelector('.pt-pv h5').textContent, /Darkmode\s*Actuel/);
  assert.equal(b.querySelectorAll('.pt-pal i').length, 8, 'la palette : fond, panneau, texte, accent, OK, alerte, erreur, puce');
  run('HUD.panels.theme.close()');
}));

test('un clic choisit (aperçu), le second applique et garde le thème dans ce navigateur', () => withDom(page, dom => {
  run("applySkin('darkmode');THEME_FORCE=null;");
  const b = body(dom);
  run('HUD.panels.theme.render(document.querySelector(".immb-pbody"))');
  const click = sel => b.onclick({target: b.querySelector(sel)});
  click('[data-hsk="newsroom"]');
  assert.equal(run('UI_SKIN'), 'darkmode', 'un aperçu, rien d\'appliqué');
  assert.match(b.querySelector('.pt-pv h5').textContent, /Newsroom\s*Aperçu/);
  click('[data-hsk="newsroom"]');
  assert.equal(run('UI_SKIN'), 'newsroom');
  assert.equal(run("prefStr('skin',null)"), 'newsroom');
  assert.match(b.querySelector('.pt-pv h5').textContent, /Newsroom\s*Actuel/);
  run("applySkin('darkmode',true);HUD.panels.theme.close()");
}));

test('le décor de saison : forcé, puis « Aucun », puis selon la date, par Appliquer', () => withDom(page, dom => {
  run('THEME_FORCE=null;');
  const b = body(dom);
  run('HUD.panels.theme.render(document.querySelector(".immb-pbody"))');
  const click = sel => b.onclick({target: b.querySelector(sel)});
  click('[data-ts="halloween"]'); click('[data-tgo="apply"]');
  assert.equal(run('THEME_FORCE'), 'halloween');
  assert.equal(run('themeNow().id'), 'halloween');
  click('[data-ts="off"]'); click('[data-ts="off"]');
  assert.equal(run('THEME_FORCE'), 'off');
  assert.equal(run('themeNow()'), null);
  click('[data-ts="auto"]'); click('[data-tgo="apply"]');
  assert.equal(run('THEME_FORCE'), null);
  run('HUD.panels.theme.close()');
}));

test('les cartes de thème ne portent pas data-tk : le lien de ticket de la page (62-ticket.js) ouvrirait le Kanban', () => {
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'page', 'src', '86-hud-theme.js'), 'utf8');
  assert.doesNotMatch(src, /data-tk\b|dataset\.tk\b/);
});

test('« Plus de thèmes » mène au pas à pas du guide (un thème dans le pack d\'équipe), dans un nouvel onglet', () => {
  const fs = require('fs'), path = require('path');
  const src = fs.readFileSync(path.join(__dirname, '..', 'page', 'src', '86-hud-theme.js'), 'utf8');
  assert.match(src, /HT_DOC='https:\/\/github\.com\/barberemi\/pixel-bureau\/blob\/main\/guide\/equipe\.md#5-les-couleurs-de-ton-entreprise'/);
  assert.match(src, /<a class="pt-c lock" href="\$\{HT_DOC\}" target="_blank" rel="noopener"/);
  const guide = fs.readFileSync(path.join(__dirname, '..', 'guide', 'equipe.md'), 'utf8');
  assert.match(guide, /^## 5\. Les couleurs de ton entreprise$/m, 'l\'ancre du lien existe');
  assert.match(guide, /python3 tools\/theme\.py check/);
});
