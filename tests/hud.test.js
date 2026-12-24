// Le HUD (85-hud.js) : la page est le plan en plein écran ; la fiche compacte, « ✋ À toi », la carte des étages, deux
// notifications au plus, la barre d'actions, le panneau central (immB.register), la fiche en tiroir, Données en direct, le menu.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const {load} = require('./helpers/page.js');

const SRC = path.join(__dirname, '..', 'page', 'src');
function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`GATES = []; CFG.atelier = true; ATELIER = atelierDemo(); SUPPORT = supportDemo(); REDACTION = redactionDemo(); T = DAY0 + 11 * 36e5; setMode('pause');`);
  return {p, J};
}

test('la fiche compacte : sprint en % et J-n, agents en forme, mises en prod, chacun ouvre son détail dans le tiroir', () => {
  const {J} = page();
  const h = J('hudLeft(hudData())');
  assert.match(h, /class="hb-btn hb-sbar"[^>]*data-act="fk" data-k="sprint"/);
  assert.match(h, /<span>Sprint \d+ %( · J-\d+)?<\/span>/);
  assert.match(h, /<span>Agents \d+\/\d+<\/span>/);
  assert.match(h, /🚀 <b>\d+<\/b><span class="u"> MEP<\/span>/);
  assert.doesNotMatch(h, /\b(Niv\.|XP|PV)\b|quête/, 'vocabulaire sobre, pas de jeu de rôle');
});

test('« ✋ À toi » : la liste de waitList, l\'étage courant d\'abord avec « Ici », repliée par défaut', () => {
  const {p, J} = page();
  assert.deepEqual(J('[...HUD.collapsed].sort()'), ['map', 'toi'], 'premier passage : la carte et la liste repliées');
  p.run('FLOOR = 3;');
  const h = J('hudLeft(hudData())');
  assert.match(h, /class="hb-w toi mini"/);
  assert.match(h, /✋ À toi <b>3<\/b> <small>dont 1 ici<\/small>/);
  assert.match(h, /<div class="hb-qh">Ici · 3e · retours de PR<\/div>/);
  assert.deepEqual(J('HUD.toiList.map(x => x.fl)'), [3, 1, -1]);
});

test('les notifications : celle qui te concerne reste jusqu\'au ×, le dernier événement s\'efface ; deux au plus', () => {
  const {p, J} = page();
  p.run('renderFeed(); hudLeft(hudData());');
  let h = J('hudNotes()');
  assert.equal((h.match(/class="hb-t /g) || []).length <= 2, true);
  assert.match(h, /class="hb-t hb-win sticky"/);
  assert.match(h, /data-act="tclose"[^>]*aria-label="J'ai vu">×</);
  const id = J('HUD.toiList.slice().sort((a,b)=>(b.t||0)-(a.t||0))[0]');
  p.run(`HUD.seen.add('toi:' + ${JSON.stringify(id.run || id.a)});`);
  h = J('hudNotes()');
  assert.doesNotMatch(h, new RegExp(`<b>${id.a}</b>`), 'vue : elle ne revient pas');
});

test('la carte des étages : les étages installés, l\'étage courant marqué, pannes et décisions par étage', () => {
  const {p, J} = page();
  p.run('FLOOR = 1;');
  const h = J('hudMap()');
  assert.match(h, /class="hb-fl hb-btn cur" data-fl="1"/);
  assert.match(h, /data-fl="0"/);
  assert.match(h, /data-fl="-1"[\s\S]*?<span class="b w8">✋ 1<\/span>/, 'la caserne : une décision');
  assert.match(h, /data-unfold="map"/, 'repliée : une pastille');
});

test('la barre d\'actions : six boutons et leurs touches ; Récap et Scènes passent par le menu, L\'Œil par O et sa tour', () => {
  const {J} = page();
  const h = J('hudBar(hudData())');
  assert.deepEqual([...h.matchAll(/data-open="(\w+)"/g)].map(m => m[1]), ['fil', 'etages', 'kanban', 'equipe', 'temps', 'menu']);
  assert.deepEqual([...h.matchAll(/<kbd>([^<]+)<\/kbd>/g)].map(m => m[1]), ['F', 'E', 'K', 'Q', 'H', 'Échap']);
  assert.doesNotMatch(h, /<button/, 'des div role=button : la police pixel automatique retirerait les émojis');
  const m = J('hudMenuItems().map(x => x[0])');
  for (const k of ['reprendre', 'recap', 'scenes', 'options', 'aide', 'tv']) assert.ok(m.includes(k), k);
  assert.ok(!m.includes('oeil'), 'L\'Œil n\'est plus au menu : touche O, sa tour au plan et dans l\'Équipe');
});

test('immB.register : un panneau rendu dans le panneau central ; action() ouvre une vue sans panneau', () => {
  const {p, J} = page();
  p.run(`var got = null, act = 0; immB.register('essai', {title: 'Essai', icon: '🧪', render(body){ got = 'rendu'; }});
    immB.register('vue', {action(){ act++; }});
    hudOpen('essai');`);
  assert.equal(J('got'), 'rendu');
  assert.equal(J('HUD.panel'), 'essai');
  p.run(`hudOpen('vue');`);
  assert.equal(J('act'), 1);
  assert.equal(J('HUD.panel'), null, 'la vue ferme le panneau ouvert');
});

test('la fiche en tiroir : select() ouvre le tiroir, rien à choisir le ferme ; la carte se replie le temps de la fiche', () => {
  const {p, J} = page();
  p.run(`HUD.collapsed.delete('map'); const k = chars.find(c => c.person).key; select(k);`);
  assert.equal(J('HUD.fiche'), J('chars.find(c => c.person).key'));
  assert.equal(J('HUD.collapsed.has("map")'), true);
  assert.equal(J('HUD.mapAuto'), true);
  p.run('select(null);');
  assert.equal(J('HUD.fiche'), null);
  assert.equal(J('HUD.collapsed.has("map")'), false, 'la carte revient');
});

test('une fiche ouverte au RDC, un étage puis retour au RDC : le tiroir se ferme, jamais la liste de toute l\'équipe', () => {
  const {p, J} = page();
  p.run(`HUD_LIVE = true; const k = chars.find(c => c.person && !c.boss).key; select(k);`);
  assert.equal(J('HUD.fiche'), J('chars.find(c => c.person && !c.boss).key'));
  p.run('setFloor(1);');
  assert.equal(J('sel'), null, 'à l\'étage, la fiche du collègue est lâchée');
  assert.equal(J('HUD.fiche'), 'floor', 'le tiroir montre l\'étage');
  p.run('setFloor(0);');
  assert.equal(J('HUD.fiche'), null, 'au RDC, le tiroir se ferme');
  // le boss garde sa fiche d'un étage à l'autre
  p.run(`const b = chars.find(c => c.boss); if (b) { select(b.key); setFloor(1); setFloor(0); }`);
  assert.equal(J('HUD.fiche'), J('(chars.find(c => c.boss) || {}).key || null'));
});

test('Échap : le menu puis le panneau puis la fiche se ferment ; sinon le menu pause s\'ouvre', () => {
  const {p, J} = page();
  p.run(`var key = k => { const e = {key: k, target: {closest: () => null}, defaultPrevented: false, preventDefault(){}, stopImmediatePropagation(){}}; hudKey(e); };
    KM_OPEN = null; LOUPE.cur = null; HYPER = null; TV = false; document.querySelector = () => null;`);
  p.run(`key('Escape');`);
  assert.equal(J('HUD.menu'), true);
  p.run(`key('Escape');`);
  assert.equal(J('HUD.menu'), false);
  p.run(`immB.register('fil', {render(){}}); key('f');`);
  assert.equal(J('HUD.panel'), 'fil', 'F ouvre le fil');
  p.run(`key('Escape');`);
  assert.equal(J('HUD.panel'), null);
  p.run(`TV = true; key('Escape');`);
  assert.equal(J('HUD.menu'), false, 'en mode TV, Échap et T sont à 75-tv.js');
});

test('Données en direct : sans relevé en direct (la démo), on le dit au lieu de retards inventés', () => {
  const {p, J} = page();
  p.run(`var box = {innerHTML: '', querySelectorAll: () => [], querySelector: () => ({})}; LIVE_DATA = false; hudLiveFill(box);`);
  const h = J('box.innerHTML');
  assert.match(h, /Pas de données en direct/);
  assert.match(h, /État de l'installation/);
});

test('le HUD est branché : select() prévient le tiroir, le démarrage l\'installe, ?hud=0 rend la page classique', () => {
  const read = f => fs.readFileSync(path.join(SRC, f), 'utf8');
  assert.match(read('60-fiches.js'), /renderSide\(true\);hudSelected\(k\);\}/);
  assert.match(read('90-boot.js'), /\nhudInit\(\);/);
  assert.match(read('90-boot.js'), /hudRender\(\); \/\/ 85-hud\.js/);
  assert.match(read('85-hud.js'), /\[\?&\]hud=0\\b/);
  assert.match(read('50-panel.js'), /if\(hudOn\(\)&&\(HUD\.panel\|\|HUD\.menu\)\)return;/);
});

test('un clic à côté ferme le panneau central (sauf la barre du temps) et replie « À toi » ; Échap replie aussi « À toi »', () => {
  const {p, J} = page();
  p.run(`KM_OPEN = null; TV = false;
    var ev = inside => ({target: {isConnected: true, closest: s => inside && s.includes(inside) ? {} : null}, stopped: 0, preventDefault(){}, stopPropagation(){ this.stopped++; }});
    immB.register('essai', {render(){}}); immB.register('barre', {keep: true, render(){}});`);
  p.run(`hudOpen('essai'); var e1 = ev(null); hudOutside(e1);`);
  assert.equal(J('HUD.panel'), null, 'clic sur le plan : fermé');
  assert.equal(J('e1.stopped'), 1, 'le clic ne choisit rien sur le plan');
  p.run(`hudOpen('essai'); hudOutside(ev('#immb-panel'));`);
  assert.equal(J('HUD.panel'), 'essai', 'clic dans le panneau : il reste');
  p.run(`hudOpen('barre'); hudOutside(ev(null));`);
  assert.equal(J('HUD.panel'), 'barre', 'la barre du temps reste en regardant le plan');
  p.run(`hudClose(); hudCollapse('toi', false); hudOutside(ev(null));`);
  assert.equal(J('HUD.collapsed.has("toi")'), true);
  p.run(`hudCollapse('toi', false); document.querySelector = () => null; LOUPE.cur = null; HYPER = null;
    hudKey({key: 'Escape', target: {closest: () => null}, defaultPrevented: false, preventDefault(){}, stopImmediatePropagation(){}});`);
  assert.equal(J('HUD.collapsed.has("toi")'), true, 'Échap replie la liste');
  assert.equal(J('HUD.menu'), false, 'sans ouvrir le menu pour autant');
});

test('contraste : sur l\'ambre, le rouge ou le vert du thème, le texte suit le thème (--on-warn…), jamais un noir en dur', () => {
  for (const f of fs.readdirSync(SRC).filter(f => /^hud.*\.css$/.test(f))) {
    const css = fs.readFileSync(path.join(SRC, f), 'utf8');
    for (const m of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      if (/background(?:-color)?:var\(--(warn|err|ok)\)/.test(m[2])) assert.doesNotMatch(m[2], /(?<![-\w])color:#000\b/, `${f} : ${m[1].trim().slice(0, 80)}`);
    }
  }
  const {J} = page();
  assert.equal(J('hudInk("#ffffff")'), '#000');
  assert.equal(J('hudInk("#0b2350")'), '#fff');
  assert.equal(J('hudInk("#4cc27c")'), '#000', 'le vert vif du plan : texte noir');
  assert.equal(J('hudInk("rouge ?")'), '#000', 'couleur illisible : noir par défaut');
});

test('le détail du sprint occupe seul le tiroir : la fiche d\'avant (#side) y est masquée par une classe, pas un style écrasé par le CSS', () => {
  const css = fs.readFileSync(path.join(SRC, 'hud.css'), 'utf8'), js = fs.readFileSync(path.join(SRC, '85-hud.js'), 'utf8');
  assert.match(css, /#immb-drawer #side\.hud-off\{display:none!important\}/);
  assert.doesNotMatch(js, /side\.style\.display/);
});

test('le menu pause se rouvre plein : sa fenêtre, retirée à la fermeture, est remplie même si le menu n\'a pas changé', () => {
  const js = fs.readFileSync(path.join(SRC, '85-hud.js'), 'utf8');
  assert.match(js, /getElementById\('hb-pause'\)\?\.remove\(\)/, 'la fenêtre est retirée à la fermeture');
  assert.match(js, /el\.id='hb-pause';[^\n]*HUD\.sig\.pause=null/, 'une fenêtre neuve oublie le contenu d\'avant');
});

test('la plaque de l\'étage n\'est pas dessinée sous le HUD (l\'étage est en haut et sur la carte) ; elle reste en mode TV et en ?hud=0', () => {
  const js = fs.readFileSync(path.join(SRC, '68-atelier.js'), 'utf8');
  assert.match(js, /function floorTitle\(\)\{[^}]*?hudOn\(\)&&!TV\)return;/);
});

test('L\'Œil n\'a qu\'une vue : choisir la tour (plan, Équipe) ouvre sa fenêtre centrale, pas le tiroir', () => {
  const {p, J} = page();
  p.run(`immB.register('oeil', {render(){}}); select('oeil');`);
  assert.equal(J('HUD.panel'), 'oeil');
  assert.equal(J('HUD.fiche'), null);
});

test('L\'Œil depuis une tuile ou un lien (immB.fiche) : sa fenêtre aussi', () => {
  const {p, J} = page();
  p.run(`immB.register('oeil', {render(){}}); immB.fiche('oeil');`);
  assert.equal(J('HUD.panel'), 'oeil');
  assert.equal(J('HUD.fiche'), null);
});

test('« ‹ Toute l\'équipe » d\'une fiche, au RDC sous le HUD : le panneau L\'équipe s\'ouvre (la liste de la page classique n\'y est pas)', () => {
  const js = fs.readFileSync(path.join(SRC, '50-panel.js'), 'utf8');
  assert.match(js, /function goBack\(\)\{\n  if\(SEL_BACK\[SEL_BACK\.length-1\]==null&&!FLOOR&&typeof hudOn==='function'&&hudOn\(\)\)\{SEL_BACK=\[\];hudFiche\(null\);hudOpen\('equipe'\);return;\}/);
});

test('Échap sur une fiche sans historique, sous le HUD : le tiroir se ferme, sans ouvrir L\'équipe', () => {
  const js = fs.readFileSync(path.join(SRC, '50-panel.js'), 'utf8');
  assert.match(js, /if\(hudOn\(\)&&!FLOOR&&SEL_BACK\[SEL_BACK\.length-1\]==null\)\{hudFiche\(null\);return;\}[^\n]*\n  goBack\(\);\n\},true\);/);
});

test('le haut sur une seule ligne de 41 px (ordinateur) : la fiche compacte (portrait et sprint), « À toi » à côté, l\'heure, la pastille des étages', () => {
  const css = fs.readFileSync(path.join(SRC, 'hud.css'), 'utf8');
  const m = /@media \(min-width:601px\)\{([\s\S]*?)\n\}/.exec(css.slice(css.indexOf('le HUD fin (ordinateur)')));
  assert.ok(m, 'le bloc du HUD fin');
  for (const r of [/\.hb-col\.l\{top:8px;flex-direction:row/, /\.hb-mc\{height:41px/, /\.hb-mc \.hb-sbar\.ag\{display:none\}/, /\.hb-toib\{height:41px/, /\.hb-pill\{height:41px/, /\.hb-top\{top:8px/])
    assert.match(m[1], r);
  assert.doesNotMatch(m[1], /\.hb-hot|\.hb-k\b/, 'la barre d\'actions du bas reste la même');
});

test('le portrait de la fiche compacte ouvre la fiche du boss dans le tiroir', () => {
  const {p, J} = page();
  p.run(`portraitUrl = () => 'data:image/png;base64,AA';`); // pas de toile dans les tests : un portrait factice
  const h = J('hudLeft(hudData())'), k = J('hudData().boss.key');
  assert.match(h, new RegExp(`class="hb-btn hb-avb"[^>]*data-act="fk" data-k="${k}"`));
});

test('la fiche compacte : les mises en prod du jour (🚀) à côté du sprint, qui ouvrent leur liste', () => {
  const {J} = page();
  assert.match(J('hudLeft(hudData())'), /class="hb-btn hb-chip mep"[^>]*data-act="fk" data-k="tv"/);
  const css = fs.readFileSync(path.join(SRC, 'hud.css'), 'utf8');
  assert.doesNotMatch(css, /\.hb-chip:not\(\.ko\)/, 'le bouton des MEP reste visible');
});

test('la barre de l\'heure : centrée, sinon décalée à 12 px de la fiche et de « À toi » ; les détails ne partent qu\'en dernier recours', () => {
  const js = fs.readFileSync(path.join(SRC, '85-hud.js'), 'utf8'), css = fs.readFileSync(path.join(SRC, 'hud.css'), 'utf8');
  assert.match(js, /function hudRender\(\)\{[\s\S]*?hudTopFit\(\);\n\}/, 'à chaque rendu');
  assert.match(js, /x:Math\.max\(L,\(innerWidth-w\)\/2\)/, 'centrée, jamais avant le bloc de gauche + 12 px');
  assert.match(js, /if\(p\.x\+p\.w>p\.R\)\{document\.body\.classList\.add\('hud-tight'\)/);
  assert.match(css, /body\.hud-tight\.immb \.hb-toib small,body\.hud-tight\.immb \.hb-chip\.mep \.u,body\.hud-tight\.immb \.hb-top \.hb-fln\{display:none\}/);
  assert.doesNotMatch(css, /\.hb-chip(:hover|\.ko) b\{color:#000\}/, 'au survol, le chiffre suit le texte (lisible en Newsroom)');
});

test('⌘K (ou Ctrl+K) ouvre la palette Chercher du HUD, comme /, pas la fenêtre classique', () => {
  const {p, J} = page();
  p.run(`var keyM = (k, m) => { const e = {key: k, metaKey: m === 'meta', ctrlKey: m === 'ctrl', target: {closest: () => null}, defaultPrevented: false, preventDefault(){}, stopImmediatePropagation(){ e.stopped = true; }}; hudKey(e); return e.stopped === true; };
    KM_OPEN = null; LOUPE.cur = null; HYPER = null; TV = false; document.querySelector = () => null; immB.register('recherche', {render(){}});`);
  assert.equal(J(`keyM('k', 'meta')`), true, 'la fenêtre classique (64-search.js) ne reçoit pas la touche');
  assert.equal(J('HUD.panel'), 'recherche');
  p.run(`hudClose(); keyM('K', 'ctrl');`);
  assert.equal(J('HUD.panel'), 'recherche');
});

test('en rejeu à un étage, l\'heure du relevé des valeurs ⏱ est à côté de l\'heure ; rien en direct ni au RDC', () => {
  const {p, J} = page();
  p.run(`T = DAY0 + 6 * 36e5; FLOOR = 1;`);
  const h = J('floorReleve()');
  assert.ok(h, 'la démo du 1er a un relevé');
  assert.match(J('hudTop()'), new RegExp('⏱ = relevé de ' + h));
  assert.match(J('tpHtml()'), new RegExp('⏱ = relevé de ' + h), 'la barre du temps le dit aussi');
  p.run(`FLOOR = 0;`);
  assert.doesNotMatch(J('hudTop()'), /relevé de/);
  p.run(`FLOOR = 1; setMode('live');`);
  assert.doesNotMatch(J('hudTop()'), /relevé de/);
});

test('le tiroir qui se ferme garde sa fiche : jamais la liste de toute l\'équipe pendant qu\'il glisse', () => {
  const {p, J} = page();
  p.run(`TV = false; FLOOR = 0; var later = null; setTimeout = f => {later = f; return 7;}; clearTimeout = () => {later = null;};
    document.body.classList.contains = c => c === 'immb';`);
  assert.equal(J('hudOn()'), true);
  p.run(`HUD.fiche = 'duck'; sel = null;`);
  assert.equal(J('hudSideHeld()'), true, 'select(null) au RDC : le panneau se redessine avant hudFiche(null)');
  p.run(`sel = 'duck'; hudFiche(null);`);
  assert.equal(J('[sel, HUD.fiche, hudSideHeld()]').join(), ',,true', 'fermé : la fiche reste pendant la transition');
  p.run(`later();`);
  assert.equal(J('hudSideHeld()'), false, 'tiroir sorti de l\'écran : le panneau reprend');
  p.run(`HUD.fiche = 'duck'; sel = 'duck'; hudFiche(null); FLOOR = 1; hudFiche('floor');`);
  assert.equal(J('hudSideHeld()'), false, 'rouvert avant la fin : dessiné tout de suite');
  p.run(`hudFiche(null); TV = true;`);
  assert.equal(J('hudSideHeld()'), false, 'le mode TV garde son panneau');
});
