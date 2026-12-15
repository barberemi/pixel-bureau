// Le HUD, 🔍 Chercher (86-hud-recherche.js) : la palette qui descend du haut, sur la vraie recherche (srFind) ; groupes à
// gauche et à droite, onglets, ↑ ↓ et Tab, Entrée qui ouvre par srOpen, les derniers résultats ouverts, Échap qui ferme.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');
const {withDom} = require('./helpers/fakedom.js');

const page = load({layout: 'darkmode'});
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));
run(`T = DAY0 + 11 * 36e5; setMode('pause');`);
const type = (dom, q) => { const i = dom.doc.querySelector('#immb-q input'); i.value = q; i.listeners.input.forEach(f => f({})); return i; };

test('enregistré : le bouton Chercher et la touche / ouvrent la palette (une action, pas le panneau central)', () => {
  assert.equal(run("typeof HUD.panels.recherche.action"), 'function');
  assert.equal(run('HUD.panels.recherche.render'), undefined);
});

test('les groupes de la palette : tickets de la chaîne réunis sous Étages, agents de toutes familles sous Agents', () => {
  const g = J("Object.keys(hqGroups('a'))");
  assert.ok(g.includes('Tickets') && g.includes('Agents'), g.join(', '));
  assert.ok(g.every(x => !/^Agents · /.test(x) && !/ étage$/.test(x)), g.join(', '));
});

test('la palette sur la démo : onglets, trois lignes par groupe, la première choisie, le pied qui dit ce qu\'Entrée ouvre', () => withDom(page, dom => {
  run('hqOpen()');
  assert.equal(run('HQ.open'), true);
  assert.ok(dom.doc.body.classList.contains('immb-q'), 'le bureau assombri');
  type(dom, 'pa');
  const tabs = dom.doc.querySelectorAll('#immb-q .pq-tabs .hb-btn').map(b => b.textContent);
  assert.match(tabs[0], /^Tout\d+$/);
  const n = J("Object.values(hqGroups('pa')).reduce((a,l)=>a+Math.min(3,l.length),0)");
  assert.equal(dom.doc.querySelectorAll('#immb-q .pq-r').length, n);
  assert.equal(J('SR_ROWS.length'), n);
  const on = dom.doc.querySelectorAll('#immb-q .pq-r.on');
  assert.equal(on.length, 1);
  assert.equal(on[0].getAttribute('id'), 'sr-0');
  assert.match(dom.doc.querySelector('#immb-q .pq-foot .go').textContent, /▶ Ouvrir \S+-\d+ dans le Kanban/);
  assert.ok(dom.doc.querySelectorAll('#immb-q [data-qfl]').length >= 1, 'aller à un étage');
  run('hqClose()');
}));

test('↑ ↓ choisissent, Tab passe au groupe suivant, un onglet ne montre que son groupe', () => withDom(page, dom => {
  run('hqOpen()');
  const inp = type(dom, 'pa'), key = (k, o = {}) => inp.listeners.keydown.forEach(f => f({key: k, preventDefault() {}, ...o}));
  key('ArrowDown');
  assert.equal(run('HQ.i'), 1);
  key('ArrowUp'); key('ArrowUp');
  assert.equal(run('HQ.i'), J('SR_ROWS.length') - 1, 'tourne en boucle');
  run('HQ.i=0;hqMark1()');
  key('Tab');
  assert.notEqual(J('hqGroup(SR_ROWS[HQ.i])'), J('hqGroup(SR_ROWS[0])'));
  dom.doc.querySelector('#immb-q [data-qtab="PR"]').click();
  assert.ok(J('SR_ROWS.every(r=>r.g==="PR")'));
  assert.equal(dom.doc.querySelectorAll('#immb-q .pq-r').length, J("hqGroups('pa').PR.length"));
  run('hqClose()');
}));

test('Entrée ouvre la ligne choisie par srOpen, ferme la palette et la garde dans « Récemment ouverts »', () => withDom(page, dom => {
  run("globalThis.HQ_LOG=[];openTicket=k=>HQ_LOG.push('ticket:'+k);select=k=>HQ_LOG.push('fiche:'+k);closeDialog=()=>{};");
  const t = J('TEAM.people.flatMap(p=>p.tickets)[0].key');
  run('hqOpen()');
  const inp = type(dom, t);
  inp.listeners.keydown.forEach(f => f({key: 'Enter', preventDefault() {}}));
  assert.deepEqual(J('HQ_LOG'), ['ticket:' + t]);
  assert.equal(run('HQ.open'), false);
  assert.ok(!dom.doc.body.classList.contains('immb-q'));
  assert.equal(J('hqRecent()[0].l'), t);
  run('hqOpen()'); type(dom, '');
  const rec = dom.doc.querySelector('#immb-q [data-qrec="0"]');
  assert.equal(rec.textContent, t);
  rec.click();
  assert.deepEqual(J('HQ_LOG'), ['ticket:' + t, 'ticket:' + t], 'rouvert par une nouvelle recherche');
}));

test('rien trouvé : la phrase, et les étages restent là', () => withDom(page, dom => {
  run('hqOpen()');
  type(dom, 'zzqqxx');
  assert.match(dom.doc.querySelector('#immb-q .pq-none').textContent, /Rien pour « zzqqxx »/);
  assert.equal(J('SR_ROWS.length'), 0);
  run('hqClose()');
}));

test('une seule fenêtre à la fois : Chercher ferme le panneau ouvert et le menu ; un panneau ou le menu ferment Chercher', () => {
  const fs = require('fs'), path = require('path'), SRC = path.join(__dirname, '..', 'page', 'src');
  const q = fs.readFileSync(path.join(SRC, '86-hud-recherche.js'), 'utf8'), h = fs.readFileSync(path.join(SRC, '85-hud.js'), 'utf8');
  assert.match(q, /function hqOpen\(\)\{[^]*?if\(HUD\.menu\)hudMenuSet\(false\);if\(HUD\.panel\)hudClose\(\);/);
  assert.match(h, /HQ\.open&&name!=='recherche'\)hqClose\(\);/);
  assert.match(h, /function hudMenuSet\(v\)\{if\(v&&typeof HQ!=='undefined'&&HQ\.open\)hqClose\(\);/);
});
