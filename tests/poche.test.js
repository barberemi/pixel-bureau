// Bureau de poche, côté appli (poche/app.js) : la signature doit être celle que vérifie workflows/_poche.py.
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const {newer, appLink, canon, sign, readState, params, decor, badge, hm, asChips, crons, whenTag, inTxt} = require(path.join(__dirname, '..', 'poche', 'app.js'));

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

// l'appli dans un faux navigateur : #app compte ses redessins, la feuille retient ses classes
async function bootApp(...more) { return bootWith({}, ...more); }
async function bootWith(win, ...more) {
  const line = (id, v) => JSON.stringify({id, event: 'message', title: v.t, message: JSON.stringify(v)});
  const net = {text: [line('a', {t: 'catalogue', id: 'c', p: 0, of: 1, agents: [{k: 'hank', n: 'Hank', r: 'Failles', s: 'hank', w: []}]}),
    line('b', {t: 'etat', agents: [], gates: [], qs: []}), ...more.map((v, i) => line('m' + i, v))].join('\n')};
  const on = {}, draws = [], node = () => ({hidden: false, innerHTML: '', classList: {toggle() {}}});
  let tick, sheet = null;
  const app = {addEventListener: (t, f) => { on[t] = f; }, contains: () => false, querySelectorAll: () => [], querySelector: s => s === '.sheet' ? sheet : null,
    set innerHTML(h) { draws.push(h); sheet = h.includes('class="sheet"') ? {up: false, scrollTop: 0, classList: {add() { this.o.up = true; }}} : null; if (sheet) sheet.classList.o = sheet; }};
  const kept = {'poche.pair': JSON.stringify({t: 's', k: 'k', n: 'http://ntfy'})};
  const ctx = {console, URLSearchParams, URL, Date, JSON, location: {hash: '', pathname: '/', href: 'http://x/'}, history: {replaceState() {}},
    localStorage: {getItem: k => kept[k] || null, setItem: (k, v) => { kept[k] = v; }}, navigator: {userAgent: 'test'}, fetch: async () => ({ok: true, text: async () => net.text}),
    setInterval: f => { tick = f; }, setTimeout() {}, clearTimeout() {}, clearInterval() {},
    document: {hidden: false, body: node(), activeElement: null, querySelector: s => s === '#app' ? app : null, querySelectorAll: () => [], getElementById: () => null, addEventListener() {}}};
  ctx.window = {addEventListener() {}, scrollTo() {}, ...win};
  if (win.BureauAndroid) ctx.navigator.userAgent = 'Android';
  require('node:vm').runInNewContext(require('node:fs').readFileSync(path.join(__dirname, '..', 'poche', 'app.js'), 'utf8'), ctx);
  await new Promise(setImmediate);
  const press = dataset => on.click({target: {closest: () => ({dataset})}});
  return {draws, window: ctx.window, press, sheet: () => sheet, refresh: async v => { if (v) net.text = line('z' + draws.length, v); await tick(); }};
}

test('le panneau ouvert ne bouge pas au rafraîchissement : rien de neuf, rien de redessiné ; du neuf, sans rejouer l\'ouverture', async () => {
  const a = await bootApp();
  a.press({sel: 'hank'});
  assert.strictEqual(a.sheet().up, true); // il monte à l'ouverture
  const open = a.sheet(), n = a.draws.length;
  await a.refresh(); await a.refresh();
  assert.strictEqual(a.draws.length, n);
  assert.strictEqual(a.sheet(), open);
  await a.refresh({t: 'etat', agents: [{k: 'hank', st: 'fail'}], gates: [], qs: []});
  assert.strictEqual(a.draws.length, n + 1);
  assert.strictEqual(a.sheet().up, false);
  a.press({close: ''}); a.press({sel: 'hank'});
  assert.strictEqual(a.sheet().up, true); // rouvert : il remonte
});

const MID = new Date(2026, 11, 23).getTime(), at = (h, m = 0) => MID + (h * 60 + m) * 60e3; // mercredi, heure locale
const PROG = {t: 'programme', b: MID / 1e3, c: [{a: 'dwight', w: 'aaaa0000', n: 'Relire', d: '12345', at: [510, 870, 1950]}]};

test('crons : le prochain passage, et celui du jour qui n\'est pas parti (15 min de grâce, seulement si on connaît les départs)', () => {
  const one = (started, now) => crons(PROG, started, now)[0];
  assert.strictEqual(one({aaaa0000: at(8, 30) / 1e3}, at(14)).next, at(14, 30));
  assert.strictEqual(one({aaaa0000: at(8, 43) / 1e3}, at(14)).late, null); // parti avec 13 min de retard : parti
  assert.strictEqual(one({aaaa0000: at(8, 30) / 1e3}, at(14, 40)).late, null); // encore dans la grâce
  assert.strictEqual(one({aaaa0000: at(8, 30) / 1e3}, at(14, 50)).late, at(14, 30));
  assert.strictEqual(one({}, at(14, 50)).late, at(14, 30)); // jamais parti
  assert.strictEqual(one(null, at(14, 50)).late, null); // départs inconnus : on n'accuse personne
  assert.deepStrictEqual(crons(PROG, {}, at(14), 'hank'), []);
  assert.deepStrictEqual(crons(null, {}, at(14)), []);
});

test('whenTag et inTxt : aujourd\'hui, demain, puis le jour', () => {
  assert.strictEqual(whenTag(at(14, 30), at(14)), '14H30');
  assert.strictEqual(whenTag(at(33), at(14)), 'DEM. 9H');
  assert.strictEqual(whenTag(at(5 * 24 + 9), at(14)), 'LUN. 9H');
  assert.strictEqual(inTxt(25 * 60e3), 'dans 25 min');
  assert.strictEqual(inTxt(125 * 60e3), 'dans 2 h 05');
});

test('un échec du journal s\'ouvre d\'un appui : l\'étape, la durée, Relancer ; une valeur demandée ouvre la fiche', async () => {
  const h = new Date().toISOString();
  const cat = v => ({t: 'catalogue', id: 'd', p: 0, of: 1, at: 9, agents: [{k: 'hank', n: 'Hank', r: '', s: 'hank', w: [{id: 'bbbb0000-1', n: 'Failles', ...v}]}]});
  const jr = {t: 'journal', ev: [{h, a: 'hank', n: 'Failles', s: 'ko', w: 'bbbb0000', e: 'releve', m: 12}], n: {runs: 1, ok: 0, ko: 1, me: 0}};
  const a = await bootApp(cat({}), jr);
  a.press({tab: 'journal'});
  assert.ok(!a.draws.at(-1).includes('RELANCER'));
  a.press({ev: h + '|hank'});
  assert.match(a.draws.at(-1), /Échec à l&#39;étape releve, après 12 min\./);
  assert.match(a.draws.at(-1), /data-again="bbbb0000-1"/);
  const b = await bootApp(cat({v: [{name: 'pr', label: 'PR'}]}), jr);
  b.press({tab: 'journal'}); b.press({ev: h + '|hank'}); b.press({again: 'bbbb0000-1'});
  assert.ok(b.sheet());
});

test('le message de l\'appli (envoyé, à remplir, pas envoyé) passe devant la fiche ouverte', () => {
  const css = require('node:fs').readFileSync(path.join(__dirname, '..', 'poche', 'index.html'), 'utf8');
  const z = sel => +(css.match(new RegExp(sel.replace(/[.#]/g, '\\$&') + '\\{[^}]*z-index:(\\d+)')) || [])[1] || 0;
  assert.ok(z('.sheet') > 0);
  assert.ok(z('#toast') > z('.sheet') && z('#toast') > z('.sheet-bg'));
});

test('newer : seulement une version plus récente que celle de l\'APK installé', () => {
  assert.strictEqual(newer({code: 2, nom: '1.1', quoi: 'x'}, 1).nom, '1.1');
  for (const [a, mine] of [[{code: 1}, 1], [{code: '9'}, 1], [null, 1], [{code: 2}, 0]]) assert.ok(!newer(a, mine));
});

test('appLink : l\'appairage entier dans un seul paramètre, réservé à notre appli', () => {
  const l = appLink({t: 'su-jet', k: 'c&é', n: 'https://ntfy.sh'});
  assert.match(l, /;package=io\.github\.barberemi\.bureau;end$/);
  const q = new URLSearchParams(decodeURIComponent(l.match(/\?l=([^#]+)#/)[1]));
  assert.deepStrictEqual([q.get('t'), q.get('k'), q.get('n')], ['su-jet', 'c&é', null]);
});

test('dans l\'appli Android, la commande part par Android et non par fetch', async () => {
  const calls = [];
  const a = await bootWith({BureauAndroid: {version: () => 1, envoyer: (...x) => calls.push(x), installer() {}}},
    {t: 'catalogue', id: 'd', p: 0, of: 1, agents: [{k: 'hank', n: 'Hank', r: 'x', s: 'hank', w: [{id: 'w1', n: 'Essai'}]}]});
  assert.strictEqual(typeof a.window.bureauReponse, 'function');
  a.press({tab: 'gates'});
  assert.strictEqual(a.window.bureauRetour(), true);  // la touche retour : l'accueil d'abord
  assert.strictEqual(a.window.bureauRetour(), false); // puis l'appli passe derrière
});
