// Le kiosque (87-kiosque.js) : lecture du dataset, alertes vivantes (moins de 2 h, la plus récente d'abord), édition dans
// la langue du Bureau sinon l'autre, terres de la carte, globe qui finit sur la ville, article de l'écran BREAKING NEWS.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const {load} = require('./helpers/page.js');

const SRC = path.join(__dirname, '..', 'page', 'src');

function page(items, extra = {}) {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`T = DAY0 + 11 * 36e5; setMode('pause');
    KIOSQUE = readKiosque({datasets: {kiosque: {current: JSON.stringify(${JSON.stringify({langue: 'fr', langues: ['fr', 'en'], items, ...extra})})}}});`);
  return {p, J};
}
const at = min => `Math.round(T / 1e3) - ${min * 60}`;
const alerte = (id, min, v, more = {}) => ({id, tMin: min, eds: Object.keys(v), v, ...more});
// les heures dépendent de T : posées dans la page
function withItems(list, extra) {
  const {p, J} = page([], extra);
  p.run(`KIOSQUE.items = [${list.map(a => `{...${JSON.stringify(a)}, t: ${at(a.tMin)}}`).join(',')}];`);
  return {p, J};
}

test('kiosque : le dataset se lit (texte ou objet), sans liste il n\'y a rien', () => {
  const {J} = page([]);
  assert.equal(J('readKiosque({datasets: {kiosque: {items: []}}}).items.length'), 0);
  assert.equal(J('readKiosque({datasets: {kiosque: {current: "{}"}}})'), null);
  assert.equal(J('readKiosque({datasets: {}})'), null);
  assert.equal(J('readKiosque(null)'), null);
});

test('kiosque : moins de 2 h, la plus récente d\'abord ; ma langue sinon l\'autre, avec ses étiquettes', () => {
  const {J} = withItems([
    alerte('a', 50, {fr: {titre: 'Incendie'}}),
    alerte('b', 4, {fr: {titre: 'Séisme'}, en: {titre: 'Earthquake'}}),
    alerte('c', 25, {en: {titre: 'Storm'}}),
    alerte('vieux', 130, {fr: {titre: 'Hier'}}),
  ]);
  assert.deepEqual(J('kqItems().map(x => x.id)'), ['b', 'c', 'a']);
  assert.deepEqual(J('kqItems().map(x => kqEd(x).l)'), ['fr', 'en', 'fr']);
  assert.equal(J('kqEd(kqItems()[0], "en").titre'), 'Earthquake'); // l'édition choisie à l'écran
  assert.deepEqual(J('kqItems().map(kqTag)'), ['FR·EN', 'EN', 'FR']);
  assert.deepEqual(J('kqItems().map(kqAgo)'), ['il y a 4 min', 'il y a 25 min', 'il y a 50 min']);
  assert.equal(J('kqPlain("Héraklion, Grèce")'), 'Heraklion, Grece'); // la police pixel n'a pas les accents
});

test('kiosque : les terres de la carte (Natural Earth) et le globe qui finit sur la ville', () => {
  const {J} = page([]);
  assert.equal(J('kqLand(2.35, 48.85, false)'), 1); // Paris
  assert.equal(J('kqLand(-30, 40, false)'), 0); // l'Atlantique
  assert.equal(J('kqLand(2.35, 48.85, true)'), 1); // le masque fin de l'Europe
  assert.equal(J('kqLand(5.0, 43.0, true)'), 0); // le golfe du Lion, en mer
  assert.deepEqual(J('kqProj(25, 35, 25, 35, 100, 200, 130).map(Math.round)'), [200, 130]); // le centre au centre
  assert.equal(J('kqProj(-155, -35, 25, 35, 100, 200, 130)'), null); // l'antipode est derrière
  const fin = J('kqCam({lat: 35.34, lon: 25.13, ville: "Héraklion"}, 1e9, 260)');
  assert.equal((fin.lon - 25.13 + 360) % 360 < 1e-6 || Math.abs(fin.lon - 25.13) < 1e-6, true);
  assert.equal(fin.lat, 35.34);
  assert.ok(fin.R > 260 * .44 * 13, 'zoomé sur la ville');
  assert.match(fin.st, /Héraklion/);
  assert.match(J('kqCam({}, 1e9, 260).st'), /Lieu non précisé/); // sans coordonnées : le globe tourne encore
  const s = fs.readFileSync(path.join(SRC, '87-kiosque-carte.js'), 'utf8');
  assert.equal(s.match(/KQ_MONDE='([0-9a-f]+)'/)[1].length, 240 * 120 / 4);
  assert.equal(s.match(/KQ_EUROPE='([0-9a-f]+)'/)[1].length, 432 * 224 / 4);
});

test('kiosque : l\'article de l\'écran, l\'édition grisée quand elle manque, liens et image sûrs', () => {
  const {J} = withItems([
    alerte('c', 25, {en: {titre: 'Storm <b>', lien: 'https://news.test/storm', chapo: 'Gusts.', image: 'https://img.test/a.jpg', direct: true}},
      {ville: 'Dublin', pays: 'Irlande'}),
    alerte('x', 30, {fr: {titre: 'Piège', lien: 'javascript:alert(1)', image: 'http://img.test/b.jpg'}}),
  ]);
  const h = J('kqArticle(kqItems()[0])');
  assert.match(h, /Pas d'édition FR pour cette alerte : affichée en EN/);
  assert.match(h, /<span class="kq-l off" title="Pas d'édition FR">FR<\/span>/);
  assert.match(h, /data-kq-ed="en" aria-pressed="true"/);
  assert.match(h, /📍 Dublin, Irlande/);
  assert.match(h, /● En direct/);
  assert.match(h, /<h3>Storm &lt;b&gt;<\/h3>/);
  assert.match(h, /<img alt="" loading="lazy" referrerpolicy="no-referrer" src="https:\/\/img\.test\/a\.jpg">/);
  assert.match(h, /href="https:\/\/news\.test\/storm" target="_blank" rel="noopener noreferrer">Suivre le direct ↗/);
  const x = J('kqArticle(kqItems()[1])');
  assert.doesNotMatch(x, /javascript:|<a /); // pas de lien hors http(s)
  assert.doesNotMatch(x, /<img/); // image en https seulement
  assert.doesNotMatch(x, /class="note"/); // ma langue existe : pas de note
});

test('kiosque : la démo (trois alertes fictives, sans site réel) et une ligne dans « Données en direct »', () => {
  const {J} = page([]);
  const d = J('kiosqueDemo()');
  assert.equal(d.items.length, 3);
  assert.ok(d.items.every(x => Object.values(x.v).every(v => v.lien.startsWith('https://news.example/'))));
  assert.equal(J('FRESH_SRC.find(s => s.key === "kiosque").period'), 120e3);
  const js = fs.readFileSync(path.join(SRC, '87-kiosque.js'), 'utf8');
  assert.match(js, /openDialog\(\{k:'kiosque',title:'BREAKING NEWS'/); // la fenêtre du gabarit, pas une à part
});

test('kiosque : le globe se dessine au centre donné (à gauche de l\'article), et les étoiles couvrent tout le ciel', () => {
  const {J} = page([]);
  const r = J(`(() => {
    const img = {width: 200, height: 100, data: new Uint8ClampedArray(200 * 100 * 4)}, ctx = {putImageData() {}};
    kqGlobe(ctx, img, 0, 0, 40, 60, 50);
    const px = (x, y) => Array.from(img.data.slice((y * 200 + x) * 4, (y * 200 + x) * 4 + 3)).join(',');
    const space = KQ_COL.space.join(','), star = (x0, x1) => { for (let y = 0; y < 100; y++) for (let x = x0; x < x1; x++) if (px(x, y) !== space && Math.hypot(x - 60, y - 50) > 41) return true; return false; };
    return {centre: px(60, 50) !== space, droite: px(150, 50), gauche: star(0, 15), bord: star(185, 200)};
  })()`);
  assert.equal(r.centre, true, 'le globe est en (60, 50)');
  assert.ok(r.gauche && r.bord, 'des étoiles sur les deux bords');
});

test('kiosque : une scène dans la galerie du RDC, le bandeau puis l\'écran ; à la fin, les vraies alertes reviennent', () => {
  const {p, J} = page([]);
  const real = J('KIOSQUE');
  assert.equal(J(`galleryScenes().filter(x => x.n === 'BREAKING NEWS').length`), 1);
  p.run(`demoStart(galleryScenes().find(x => x.n === 'BREAKING NEWS'));`);
  assert.equal(J('KIOSQUE.demo'), true, 'les trois alertes fictives');
  assert.ok(J('kqItems().length') >= 1);
  p.run('galleryFrame(performance.now());');
  assert.equal(J('KQ.open'), null, 'le bandeau seul d\'abord');
  p.run('HYPER = null; T = SCENE_DEMO.s + KQ_DEMO_OPEN; galleryFrame(performance.now());');
  assert.equal(J('KQ.open'), J('kqItems()[0].id'), 'puis l\'écran, sur la plus récente');
  p.run('galleryFrame(performance.now());');
  assert.equal(J('SCENE_DEMO.kq'), true, 'une seule fois');
  p.run('demoEnd();');
  assert.deepEqual(J('KIOSQUE'), real);
});

test('kiosque : sans dataset kiosque (pas de réglage), pas de scène dans la galerie', () => {
  const {p, J} = page([]);
  p.run('KIOSQUE = null;');
  assert.equal(J(`galleryScenes().some(x => x.n === 'BREAKING NEWS')`), false);
});
