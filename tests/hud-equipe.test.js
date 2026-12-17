// Le panneau L'équipe du HUD (86-hud-equipe.js) : vues Tuiles et « Qui fait quoi », familles, onglets d'état avec leurs
// comptes, tuiles des personnes, des agents, des visiteurs et du bureau ; une tuile ouvre sa fiche dans le tiroir.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

function page() {
  const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
  p.run(`T = DAY0 + 11 * 36e5; setMode('pause'); HEQ.view = 'tiles'; HEQ.fam = null; HEQ.st = null;
    globalThis.__body = {innerHTML: '', scrollTop: 0, querySelectorAll: () => [], querySelector: () => null, contains: () => false};
    globalThis.__ev = sel => ({stopPropagation() {}, target: {closest: s => s === sel[0] ? {dataset: sel[1]} : null}});`);
  return {p, J};
}
const keys = (J, attr = 'heq') => J(`[...__body.innerHTML.matchAll(/data-${attr}="([^"]+)"/g)].map(m => m[1])`);

test('équipe : enregistrée, les tuiles de la démo, les sections et « Le bureau »', () => {
  const {p, J} = page();
  assert.equal(J('[HUD.panels.equipe.title, HUD.panels.equipe.icon]').join('|'), 'L\'équipe|👥');
  p.run('HUD.panels.equipe.render(__body)');
  const h = J('__body.innerHTML'), people = J('chars.filter(c => c.person).map(c => c.key)');
  assert.match(h, new RegExp(`L'équipe <b>${people.length}</b>`));
  assert.match(h, /🏢 Le bureau <b>\d+<\/b>/);
  const k = keys(J);
  for (const x of people) assert.ok(k.includes(x), x);
  for (const o of ['duck', 'paie', 'tv', 'emp']) assert.ok(k.includes(o), o); // le plan type les porte
  assert.equal(k.includes('oeil'), J('oeilOn()'));
  // le post-it : la vraie heure du prochain cron, pas une heure écrite
  const n = J('nextCrons()[0] ? hm(nextCrons()[0].t) : null');
  if (n) assert.match(h, new RegExp('Prochain ' + n));
  assert.doesNotMatch(h, /—/);
});

test('équipe : l\'onglet d\'état compte et filtre (« En panne » : les agents en panne seuls)', () => {
  const {p, J} = page();
  p.run('HUD.panels.equipe.render(__body)');
  const err = J(`chars.filter(c => !c.person && !c.visitor && c.wf && c.wf.length && heqSt(c) === 'err').map(c => c.key)`);
  assert.match(J('__body.innerHTML'), new RegExp(`En panne<b>${err.length}</b>`));
  p.run(`heqClick(__ev(['[data-heqo]', {heqo: 'st:err'}]), __body)`);
  assert.deepEqual(keys(J).sort(), err.sort());
  // la famille Visiteurs, et un état vide : un message
  p.run(`heqClick(__ev(['[data-heqo]', {heqo: 'fam:vis'}]), __body)`);
  const vis = J(`chars.filter(c => c.visitor && !c.guest && heqSt(c) === 'err').length`);
  if (!vis) assert.match(J('__body.innerHTML'), /Personne dans cet état/);
  p.run(`heqClick(__ev(['[data-heqo]', {heqo: 'st:'}]), __body)`);
  assert.equal(J('HEQ.st'), null);
});

test('équipe : une tuile ferme le panneau et ouvre sa fiche dans le tiroir', () => {
  const {p, J} = page();
  p.run(`HUD.panel = 'equipe'; HUD.panels.equipe.render(__body); globalThis.__f = []; immB.fiche = k => __f.push(k);`);
  const who = J('chars.find(c => c.person).key');
  p.run(`heqClick(__ev(['[data-heq]', {heq: ${JSON.stringify(who)}}]), __body)`);
  assert.deepEqual(J('__f'), [who]);
  assert.equal(J('HUD.panel'), null);
});

test('équipe : la vue « Qui fait quoi » se retient et déplie le bandeau, rendu à son pli à la fermeture', () => {
  const {p, J} = page();
  p.run(`COLLAPSED.who = true; HUD.panels.equipe.render(__body); heqClick(__ev(['[data-heqo]', {heqo: 'view:who'}]), __body)`);
  assert.equal(J('HEQ.view'), 'who');
  assert.equal(J('prefStr("immb:equipe", "")'), 'who');
  assert.equal(J('COLLAPSED.who'), false);
  assert.match(J('__body.innerHTML'), /heq-who/);
  assert.doesNotMatch(J('__body.innerHTML'), /heq-tabs/); // pas d'onglets d'état dans cette vue
  p.run('HUD.panels.equipe.close()');
  assert.equal(J('COLLAPSED.who'), true);
});

test('choisir une famille la met en avant sur le plan, avec ses noms, comme le panneau de la page', () => {
  const {p, J} = page();
  p.run(`FILTER = null; NAMES = 'hover'; TV = false; heqClick(__ev(['[data-heqo]', {heqo: 'fam:wf'}]), __body);`);
  assert.equal(J('FILTER'), 'wf');
  assert.equal(J('NAMES'), 'all');
  p.run(`heqClick(__ev(['[data-heqo]', {heqo: 'fam:'}]), __body);`);
  assert.equal(J('FILTER'), null);
  assert.equal(J('NAMES'), 'hover');
});

test('équipe : la tuile de l\'Œil montre le haut de sa tour (oeFace), pas l\'émoji ; sans tour, pas de toile', () => {
  const {p, J} = page();
  p.run(`var o = heqObjects().find(x => x.k === 'oeil');`);
  if (!J('!!o')) return; // pas de tour sur ce plan
  assert.equal(J('o.cv === heqOeil'), true);
  p.run(`var S = OEIR; OEIR = null; var none = heqOeil(); OEIR = S;`);
  assert.equal(J('none'), null);
});

test('équipe : « ⚙ Agents » propose les familles d\'agents ; une famille ne garde que ses agents, en avant sur le plan', () => {
  const {p, J} = page();
  p.run('HUD.panels.equipe.render(__body)');
  assert.doesNotMatch(J('__body.innerHTML'), /Au quotidien/, 'pas de familles d\'agents tant que « Agents » n\'est pas choisi');
  p.run(`heqClick(__ev(['[data-heqo]', {heqo: 'fam:wf'}]), __body)`);
  const h = J('__body.innerHTML');
  for (const k of J('AFAM_ORDER')) assert.ok(h.includes(`data-heqo="fam:wf:${k}"`), k);
  const kinds = J(`[...new Set(chars.filter(c => !c.person && !c.visitor && c.wf && c.wf.length).map(famKind))]`);
  assert.ok(kinds.length, 'la démo a des agents');
  const k = kinds[0], want = J(`chars.filter(c => !c.person && !c.visitor && c.wf && c.wf.length && famKind(c) === ${JSON.stringify(k)}).map(c => c.key)`);
  p.run(`heqClick(__ev(['[data-heqo]', {heqo: 'fam:wf:${k}'}]), __body)`);
  assert.deepEqual(J('[HEQ.fam, FILTER]'), ['wf:' + k, 'wf:' + k]);
  assert.deepEqual(keys(J).sort(), want.sort());
  assert.match(J('__body.innerHTML'), /aria-pressed="true">⚙ Agents/, '« Agents » reste allumé');
});
