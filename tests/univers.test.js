// Les univers (88-univers.js, 89-<id>.js) : poser puis retirer un univers rend le Bureau tel qu'il était, sans recharger ;
// aucun au départ ; les mots traduits ne sont que ceux de la page ; le choix depuis le panneau 🎨 Thème et le menu pause.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const {load} = require('./helpers/page.js');
const {withDom} = require('./helpers/fakedom.js');

const SRC = path.join(__dirname, '..', 'page', 'src');
const page = load({layout: 'darkmode'});
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));
run(`T = DAY0 + 11 * 36e5; setMode('pause');`);
const IDS = J('Object.keys(UNI.liste)');
const etat = p => p.run(`JSON.stringify({f: FN.map(k => globalThis[k] === AV[k]), meubles: Object.keys(FURN_TYPES).map(k => FURN_TYPES[k].items.map(i => IT.get(i))),
  etages: ETAGES, enseigne: CFG.enseigne || null, oeil: OEIR, tour: OEIL_TOWER.draw === TOUR, labels: LAYOUT.labels, mots: UNI_MOTS, lum: UNI_LUM})`);

test('aucun univers au départ : le Bureau garde son décor et ses mots', () => {
 
  assert.equal(run('UNI.cur'), null);
  assert.equal(run(`tx("Le camion rentre · L'Œil")`), "Le camion rentre · L'Œil");
});

test('chaque univers a tout ce que le moteur dessine', () => {
  assert.deepEqual([...IDS].sort(), ['ecole', 'orbite']);
  for (const id of IDS) {
    for (const k of ['sol', 'tapis', 'cap', 'face', 'verre', 'seuil', 'lampe', 'baie', 'cadre', 'trone', 'meubles', 'dessus', 'tenue', 'vehicule', 'rideau', 'paysage'])
      assert.equal(run(`typeof UNI.liste['${id}'].${k}`), 'function', id + '.' + k);
    for (const k of ['ico', 'label', 'sub', 'desc', 'fond', 'encre']) assert.equal(run(`typeof UNI.liste['${id}'].${k}`), 'string', id + '.' + k);
    assert.deepEqual(J(`Object.keys(UNI.liste['${id}'].etages.noms).sort()`), ['-1', '1', '2', '3', '4'], id);
    assert.ok(run(`Object.keys(UNI.liste['${id}'].noms).every(n => LAYOUT.labels.some(l => l.text === n) || ['CAFÉ', 'RÉUNION'].includes(n))`), id + ' : noms des pièces du plan type');
  }
});

for (const layout of ['darkmode', 'newsroom', 'exemple-startup']) test('posé puis retiré, rien ne reste (plan ' + layout + ')', () => {
  const p = load({layout});
  p.run(`T = DAY0 + 11 * 36e5; setMode('pause');`);
 
  p.run(`var FN = Object.keys(globalThis).filter(k => typeof globalThis[k] === 'function'), AV = {}, IT = new Map(), TOUR = OEIL_TOWER.draw, n = 0;
    for (const k of FN) AV[k] = globalThis[k]; for (const k in FURN_TYPES) for (const i of FURN_TYPES[k].items) IT.set(i, n++);`);
  const avant = etat(p);
  for (const id of IDS) {
    p.run(`UNI.set('${id}')`);
    assert.equal(p.run('UNI.cur.id'), id);
    assert.notEqual(etat(p), avant);
    assert.deepEqual(JSON.parse(etat(p)).labels, JSON.parse(avant).labels, 'le plan garde ses noms : ils sont traduits au dessin');
    // un nouveau plan (relevé de Kronn) garde l'univers, sans boucler sur le même plan
    assert.equal(p.run('applyLayout({...LAYOUT, name: LAYOUT.name + "x"})'), true);
    assert.equal(p.run('applyLayout({...LAYOUT})'), false);
    assert.equal(p.run('UNI.cur.id'), id);
  }
  p.run(`UNI.set('')`);
  assert.equal(etat(p), avant);
});

test('un univers inconnu vaut le Bureau ; la préférence passe avant le réglage de l\'installation', () => {
  run(`UNI.set('inconnu')`);
  assert.equal(run('UNI.cur'), null);
  const cfg = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'bureau.config.json'), 'utf8'));
  const p = load({layout: 'darkmode', config: {...cfg, ui: {...(cfg.ui || {}), univers: 'ecole'}}});
  assert.equal(p.run('UNI.cur.id'), 'ecole', 'ui.univers');
  p.run(`UNI.set('', true); UNI.voulu = ''; UNI.init()`);
  assert.equal(p.run('UNI.cur'), null, 'le Bureau choisi dans ce navigateur');
});

test('l\'écran mural : univers dans l\'adresse, non mémorisé', () => {
  run(`VIEW_PARAMS_DONE = false; applyViewParams({page: {params: {univers: 'ecole'}}})`);
  assert.equal(run('UNI.voulu'), 'ecole');
  assert.notEqual(run(`prefStr('univers', 'rien')`), 'ecole');
  run(`UNI.set('')`);
});

test('les mots : ceux de la page, jamais une donnée', () => {
  run(`UNI.set('ecole')`);
  assert.equal(run('tx("Le camion rentre")'), 'Le dragon rentre');
  assert.equal(run(`tx("L'Œil · Gardien de tes PR")`), 'Le Grand-duc · Gardien de tes PR');
  assert.equal(run(`tx("Messager de l'Œil")`), 'Messager du Grand-duc');
  assert.equal(run('CS_HELP.moments').includes('camion'), false);
  assert.equal(run('METIERS_ICO = FLOOR_NAME(-1)'), '🐉 -1 caserne');
  run(`UNI.set('orbite')`); // accordés au féminin : la navette, la Sentinelle
  assert.equal(run('tx("Le camion part, le rideau se ferme sur lui")'), 'La navette part, le rideau se ferme sur elle');
  assert.equal(run(`tx("L'Œil · Gardien de tes PR")`), 'La Sentinelle · Gardienne de tes PR');
  assert.equal(run('CS_HELP.ou + CS_HELP.moments').includes('camion'), false);
  run(`UNI.set('')`);
  assert.equal(run('CS_HELP.moments').includes('camion'), true);
  // tx n'entoure jamais une donnée du relevé : que des textes écrits dans la page
  for (const f of fs.readdirSync(SRC).filter(f => f.endsWith('.js') && f !== '01-skin.js')) {
    const s = fs.readFileSync(path.join(SRC, f), 'utf8');
    for (const m of s.matchAll(/\btx\((?!['"`])([^)]{0,40})/g)) assert.match(m[1], /^(slot\.dep\.posted\?'|LOUPE_KINDS\[|lh\.innerHTML)/, f + ' : tx(' + m[1]);
  }
});

test('les couleurs traduites existent encore dans les dessins de la page', () => {
  const src = fs.readdirSync(SRC).filter(f => /\.js$/.test(f) && !/^8[89]-(univers|ecole|orbite)/.test(f)).map(f => fs.readFileSync(path.join(SRC, f), 'utf8')).join('\n').toLowerCase();
  for (const id of IDS) assert.deepEqual(J(`Object.keys(UNI.liste['${id}'].couleurs)`).filter(k => !src.includes(k)), [], id);
});

test('le panneau 🎨 Thème : une rangée d\'univers, un clic montre, le second applique et garde', () => withDom(page, dom => {
  const b = dom.doc.createElement('div'); b.className = 'immb-pbody'; dom.doc.body.append(b);
  run('HUD.panels.theme.render(document.querySelector(".immb-pbody"))');
  assert.deepEqual(b.querySelectorAll('[data-tu]').map(e => e.getAttribute('data-tu')), ['', ...IDS]);
  const click = sel => b.onclick({target: b.querySelector(sel)});
  click('[data-tu="ecole"]');
  assert.equal(run('UNI.voulu'), '', 'un aperçu, rien d\'appliqué');
  assert.match(b.querySelector('.pt-pv h5').textContent, /Sortilèges\s*Aperçu/);
  click('[data-tu="ecole"]');
  assert.equal(run('UNI.cur.id'), 'ecole');
  assert.equal(run(`prefStr('univers', '')`), 'ecole');
  assert.match(b.querySelector('.pt-pv h5').textContent, /Sortilèges\s*Actuel/);
  run(`UNI.set('', true); HUD.panels.theme.close()`);
}));
