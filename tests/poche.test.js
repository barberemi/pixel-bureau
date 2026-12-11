// Bureau de poche, côté appli (poche/app.js) : la signature doit être celle que vérifie workflows/_poche.py.
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const {canon, sign, readState, params, decor, badge, hm, asChips} = require(path.join(__dirname, '..', 'poche', 'app.js'));

test('canon : clés triées, sans espace, unicode tel quel (comme Python)', () => {
  assert.strictEqual(canon({b: 1, a: {'é': '✅', c: [1, 'x']}}), '{"a":{"c":[1,"x"],"é":"✅"},"b":1}');
});

test('signature identique à celle de _poche.signature (tests/test_poche.py)', async () => {
  const s = await sign('k', {c: 'stop', a: {run: 'r', m: 'é✅'}, exp: 5, n: 'abcdefgh'});
  assert.strictEqual(s.s, '1ed7a68fd58a80401ccb0666f9007a1c631f2cc3ee4efc5241c907535a36d99f');
});

test('readState garde le dernier état et le dernier catalogue', () => {
  const line = (id, title, v) => JSON.stringify({id, event: 'message', title, message: JSON.stringify(v)});
  const text = [line('a', 'etat', {t: 'etat', at: 1, gates: []}), line('b', 'catalogue', {t: 'catalogue', at: 1, agents: []}),
    line('c', 'etat', {t: 'etat', at: 2, gates: [{run: 'r'}]}), '{"event":"open"}', 'pas du json',
    line('d', 'etat', {t: 'autre', at: 9}), line('e', 'icone', {t: 'icone', at: 3, png: 'iVBOR'})].join('\n');
  const st = readState(text, null);
  assert.strictEqual(st.etat.at, 2);
  assert.strictEqual(st.catalogue.t, 'catalogue');
  assert.strictEqual(st.last, 'e');
  assert.strictEqual(st.icone.png, 'iVBOR');
  const next = readState('', st);  // rien de neuf : l'état d'avant reste
  assert.strictEqual(next.etat.at, 2);
});

test('params : la ligne de relaunch.py, sans « ; » ni retour à la ligne dans une valeur', () => {
  assert.strictEqual(params([{name: 'pr'}, {name: 'note'}], {pr: '412', note: 'a ; b\nc'}), 'pr=412 ; note=a b c');
});

test('decor : une phrase par état, repos par défaut', () => {
  assert.strictEqual(decor('wait').t, 'attend ta validation');
  assert.strictEqual(decor('inconnu').t, 'au repos');
});

test('badge : au travail, la bulle de pensée dit le ticket, sinon l\'étape, sinon RUN (comme la page)', () => {
  assert.strictEqual(badge({st: 'run', run: {tk: 'AB-123', x: 7, of: 20}}), 'AB-123');
  assert.strictEqual(badge({st: 'run', run: {x: 7, of: 20}}), '7/20');
  assert.strictEqual(badge({st: 'run'}), 'RUN');
  assert.strictEqual(badge({st: 'wait'}), '!');
  assert.strictEqual(badge({st: 'fail'}), 'KO');
  assert.strictEqual(badge({st: 'idle'}), '');
});

test('readState garde le dernier journal', () => {
  const line = (id, v) => JSON.stringify({id, event: 'message', title: 'journal', message: JSON.stringify(v)});
  const st = readState([line('a', {t: 'journal', at: 1, ev: [], n: {runs: 0}}), line('b', {t: 'journal', at: 2, ev: [{h: 'x'}], n: {runs: 1}})].join('\n'), null);
  assert.strictEqual(st.journal.n.runs, 1);
  assert.strictEqual(readState('', st).journal.at, 2);
});

test('hm et pastilles : heure courte, pastilles jusqu\'à 6 options', () => {
  assert.match(hm('2026-12-11T08:12:00Z'), /^\d\d:12$/);
  assert.strictEqual(hm(''), '');
  assert.strictEqual(asChips({options: [{v: 'a'}, {v: 'b'}]}), true);
  assert.strictEqual(asChips({options: Array.from({length: 7}, (_, i) => ({v: String(i)}))}), false);
  assert.strictEqual(asChips({}), false);
});

test('readState recolle le catalogue en morceaux, quel que soit leur ordre', () => {
  const line = (id, v) => JSON.stringify({id, event: 'message', title: 'catalogue', message: JSON.stringify(v)});
  const part = (p, ks) => ({t: 'catalogue', id: 'c1', p, of: 2, at: 5, agents: ks.map(k => ({k}))});
  const half = readState(line('a', part(1, ['c'])), null);
  assert.strictEqual(half.catalogue, null);  // un morceau sur deux : pas encore
  const st = readState(line('b', part(0, ['a', 'b'])), half);
  assert.deepStrictEqual(st.catalogue.agents.map(a => a.k), ['a', 'b', 'c']);
});

test('readState : le catalogue recollé n\'est plus un morceau ; un morceau gardé par une ancienne appli est oublié', () => {
  const line = (id, v) => JSON.stringify({id, event: 'message', title: v.t, message: JSON.stringify(v)});
  const st = readState([line('a', {t: 'catalogue', id: 'c', p: 0, of: 1, at: 2, agents: [{k: 'x'}]}), line('b', {t: 'invites', at: 2, x: {facteur: 'iV'}})].join('\n'), null);
  assert.strictEqual(st.catalogue.p, undefined);
  assert.strictEqual(readState('', st).catalogue.agents[0].k, 'x');
  assert.strictEqual(st.invites.x.facteur, 'iV');
  const old = readState('', {catalogue: {t: 'catalogue', p: 5, of: 6, agents: [{k: 'erin'}]}});
  assert.strictEqual(old.catalogue, null);
});
