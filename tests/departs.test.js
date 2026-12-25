// Tableau des départs (62-departs.js) : vols du panneau (mises en prod, la plus récente d'abord, rejouables), heure ou
// jour du départ, fenêtre DEV/STG/PRD (liens release, Jira, branche, PR ; qui a déployé), bloc « Les envs » du mode TV.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load();
const J = code => JSON.parse(page.run('JSON.stringify(' + code + ')'));
const NOW = '2026-10-28T12:00:00Z';
const at = h => new Date(Date.parse(NOW) - h * 36e5).toISOString();
const DEPARTS = [
  {repo: 'dunder-mifflin/site-web', label: 'site-web', dev: {ref: 'feat/DM-7-carrousel', tag: false, by: 'jimh', end: at(2), url: 'https://x/1'},
    stg: {ref: '17.2.0', tag: true, by: 'pambeesly', end: at(30), url: 'https://x/2'}, prd: {ref: '17.2.0', tag: true, by: 'pambeesly', end: at(26), url: 'https://x/3'}},
  {repo: 'dunder-mifflin/intranet', label: 'intranet', prd: {ref: '3.1.0', tag: true, by: null, end: at(1), url: 'https://x/4'}},
  {repo: 'dunder-mifflin/api', label: 'api', stg: {ref: 'ci/outillage', tag: false, by: null, end: at(5), url: 'https://x/5'}},
];
// évalue code avec LIVE.departs = DEPARTS et T = NOW (ou t)
const withDeparts = (code, t = NOW) => J(`(() => { const l0 = LIVE, t0 = T; LIVE = {runs: [], departs: ${JSON.stringify(DEPARTS)}};
  T = Date.parse('${t}'); try { return ${code}; } finally { LIVE = l0; T = t0; } })()`);

test('panneau : les mises en prod, la plus récente en haut ; une MEP d\'après le moment rejoué n\'est pas encore partie', () => {
  assert.deepEqual(withDeparts(`depFlights(T).map(r => r.label)`), ['intranet', 'site-web']); // api : pas de PRD
  assert.deepEqual(withDeparts(`depFlights(T).map(r => r.label)`, at(10)), ['site-web']); // l'intranet part à 11h
});

test('panneau : l\'heure du départ le jour même, sinon le jour (JJ/MM), à l\'heure du bureau', () => {
  assert.equal(withDeparts(`depWhen('${at(1)}', T)`), '12:00'); // 11h UTC = midi à Paris (heure d'hiver le 28/10)
  assert.equal(withDeparts(`depWhen('${at(26)}', T)`), '27/10');
  assert.equal(withDeparts(`depWhen(null, T)`), '');
});

// le HTML de la fenêtre, sel : le dépôt choisi (sa fiche est à droite)
const win = (sel, code = 'b.innerHTML') => withDeparts(`(() => { const s0 = DEP_SEL; DEP_SEL = ${JSON.stringify(sel || null)}; const b = document.createElement('div');
  try { departsFill(b); return ${code}; } finally { DEP_SEL = s0; } })()`);
const fiche = r => J(`depFiche(${JSON.stringify(r)}, Date.parse('${NOW}'))`);

test('fenêtre : une tuile par dépôt, le dernier qui a bougé en premier, choisi d\'office ; la fiche suit le dépôt choisi', () => {
  const html = win();
  assert.deepEqual([...html.matchAll(/data-dep="([^"]+)"/g)].map(m => m[1].split('/')[1]), ['intranet', 'site-web', 'api']);
  assert.match(html, /data-dep="dunder-mifflin\/intranet" aria-pressed="true"/);
  assert.match(html, /<article class="dep-f" aria-label="intranet">/);
  assert.match(win('dunder-mifflin/api'), /<article class="dep-f" aria-label="api">/);
  assert.match(win('disparu/ailleurs'), /<article class="dep-f" aria-label="intranet">/); // dépôt retiré : la première
});

test('fiche : version -> release, branche d\'un ticket -> Jira, autre branche -> GitHub, « rien de déployé »', () => {
  const site = fiche(DEPARTS[0]);
  assert.match(site, /class="dep-v" href="https:\/\/github\.com\/dunder-mifflin\/site-web\/releases\/tag\/17\.2\.0"/);
  assert.match(site, /\/browse\/DM-7"[^>]*>DM-7</);
  assert.match(fiche(DEPARTS[2]), /href="https:\/\/github\.com\/dunder-mifflin\/api\/tree\/ci\/outillage"/);
  assert.match(fiche(DEPARTS[2]), /Pas de prod/);
  assert.equal((fiche(DEPARTS[1]).match(/rien de déployé/g) || []).length, 2);
});

test('étiquette : l\'âge de la prod en jours du calendrier, à l\'heure du bureau ; aucune sans prod', () => {
  const age = (r, t = NOW) => J(`depAge(${JSON.stringify(r)}, Date.parse('${t}'))`);
  assert.equal(age(DEPARTS[1]), 0);
  assert.equal(age(DEPARTS[0]), 1); // la veille à 11 h
  assert.equal(age({prd: {ref: '1', end: '2026-10-27T22:30:00Z'}}), 1);
  assert.equal(age({prd: {ref: '1', end: '2026-10-27T23:30:00Z'}}), 0); // 0h30 à Paris : le jour même
  assert.equal(age({prd: {ref: '1', end: '2026-10-24T12:00:00Z'}}), 4); // passage à l'heure d'hiver au milieu
  assert.equal(age(DEPARTS[2]), null);
  const html = win();
  assert.match(html, />En prod ce jour</);
  assert.match(html, />1 j en prod</);
  assert.doesNotMatch(J(`depTag(${JSON.stringify(DEPARTS[2])}, Date.parse('${NOW}'))`), /sctag/);
});

test('carrés : bougé aujourd\'hui, plus récent que la prod, rien de neuf, vide', () => {
  const st = (r, e) => J(`depState(${JSON.stringify(r)}, '${e}', Date.parse('${NOW}'))[0]`);
  const o = (ref, h) => ({ref, tag: true, end: at(h)});
  assert.equal(st(DEPARTS[0], 'dev'), 'jour');
  assert.equal(st({stg: o('2', 48), prd: o('1', 72)}, 'stg'), 'neuf');
  assert.equal(st({stg: o('1', 48), prd: o('1', 72)}, 'stg'), 'calme'); // la même version
  assert.equal(st({stg: o('2', 96), prd: o('1', 72)}, 'stg'), 'calme'); // plus ancien que la prod
  assert.equal(st(DEPARTS[1], 'stg'), 'vide');
});

test('logo : celui du pack (CFG.logos, PNG en data:), sinon les initiales', () => {
  const logo = (l, u) => J(`(() => { const c0 = CFG.logos; CFG.logos = {'a/b': ${JSON.stringify(u || '')}}; try { return depLogo({repo: 'a/b', label: '${l}'}); } finally { CFG.logos = c0; } })()`);
  assert.match(logo('api', 'data:image/png;base64,iVBORw0K'), /<img class="dep-logo" src="data:image\/png;base64,iVBORw0K"/);
  assert.match(logo('site-web'), />SW</);
  assert.match(logo('api', 'https://x/"onerror='), />AP</);
});

test('fenêtre : sans données publiées, le dit', () => {
  const html = J(`(() => { const l0 = LIVE; LIVE = {runs: []}; const b = document.createElement('div');
    try { departsFill(b); return b.innerHTML; } finally { LIVE = l0; } })()`);
  assert.match(html, /Pas encore de déploiement relu/);
});

test('mode TV : « Les envs », trois lignes par dépôt, la clé du ticket plutôt que la branche ; rien sans données', () => {
  const html = withDeparts(`tvDeparts()`);
  assert.match(html, /^<h2>Les envs<\/h2>/);
  assert.equal((html.match(/class="tve-l"/g) || []).length, 9);
  assert.match(html, /<em class="dep-br">DM-7<\/em>/);
  assert.match(html, /<em class="dep-prd">3\.1\.0<\/em>/);
  assert.equal(J(`(() => { const l0 = LIVE; LIVE = null; try { return tvDeparts(); } finally { LIVE = l0; } })()`), '');
});

test('clé de ticket : en majuscules seulement (« ci/tpl-bluegreen-17.5.0 » n\'en a pas)', () => {
  assert.deepEqual(J(`['feat/DM-7399-audio', 'ci/tpl-bluegreen-17.5.0', 'dev_DM-7712-2'].map(depKey)`), ['DM-7399', null, 'DM-7712']);
});

test('fiche : « ENV ↗ » pour chaque env qui a une adresse, même sans déploiement relu ; http(s) seulement', () => {
  const html = fiche({...DEPARTS[0], urls: {dev: 'https://dev.example', prd: 'https://www.example'}}) +
    fiche({...DEPARTS[1], urls: {dev: 'http://intra.dev.example.internal/', stg: 'javascript:alert(1)'}});
  const go = [...html.matchAll(/class="dep-go" href="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(go, ['https://dev.example', 'https://www.example', 'http://intra.dev.example.internal/']);
});

test('fenêtre et mode TV : un env que le projet n\'a pas (réglage envs) : ni carré, ni lien, ni ligne', () => {
  const d = JSON.stringify([{...DEPARTS[0], envs: ['stg', 'prd'], urls: {dev: 'https://dev.example'}}]);
  const html = J(`(() => { const l0 = LIVE; LIVE = {runs: [], departs: ${d}}; const b = document.createElement('div');
    try { departsFill(b); return b.innerHTML; } finally { LIVE = l0; } })()`);
  assert.match(html, /pas de DEV/);
  assert.equal((html.match(/<i class="[a-z]+" title="(DEV|STG|PRD)/g) || []).length, 2);
  assert.doesNotMatch(html, /dev\.example|DM-7/);
  const tv = J(`(() => { const l0 = LIVE; LIVE = {runs: [], departs: ${d}}; try { return tvDeparts(); } finally { LIVE = l0; } })()`);
  assert.equal((tv.match(/class="tve-l"/g) || []).length, 2);
});

test('étiquettes noires : leur texte clair l\'emporte sur la couleur héritée des liens (« .dep a »), illisible en thème clair', () => {
  const css = require('fs').readFileSync(require('path').join(__dirname, '..', 'page', 'src', 'styles.css'), 'utf8');
  assert.match(css, /\.dep a\{color:inherit/);
  assert.match(css, /(^|\})\.dep \.dep-chip\{[^}]*background:#000;color:var\(--paper\)/m);
  assert.match(css, /\.dep \.dep-pr\{[^}]*color:var\(--accent\)/);
});
