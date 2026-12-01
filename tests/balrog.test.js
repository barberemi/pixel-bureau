// Le Balrog du RDC (69-balrog.js) : le quota de jetons d'un fournisseur suivi est épuisé (LIVE.quotas, daté par le relevé
// live) ; il arrive, reste tant que ça dure, et repart quand le canard le paye ; réglage scenes.balrog ; galerie, fil, loupe.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {load} = require('./helpers/page.js');

const ROOT = path.join(__dirname, '..');
const FIXTURE = JSON.parse(fs.readFileSync(path.join(ROOT, 'tests', 'fixtures', 'bureau.config.json'), 'utf8'));
const page = config => {
  const {run} = load(config ? {config} : {});
  return {run, J: code => JSON.parse(run('JSON.stringify(' + code + ')'))};
};
const quotas = (run, list) => run(`LIVE = {...(LIVE || {runs: []}), quotas: ${JSON.stringify(list)}}`);
const iso = (J, h) => J(`new Date(DAY0 + ${h} * 36e5).toISOString()`);

test('blocages : seulement les fournisseurs suivis (ClaudeCode par défaut), datés ; balAt dit lequel dure à une heure donnée', () => {
  const {run, J} = page();
  quotas(run, [{provider: 'Codex', from: iso(J, 9), to: null, reset_at: null},
    {provider: 'ClaudeCode', from: iso(J, 10), to: iso(J, 11), reset_at: iso(J, 12)},
    {provider: 'ClaudeCode', from: iso(J, 14), to: null, reset_at: null}]);
  assert.deepEqual(J(`balBlocks().map(b => [b.provider, (b.from - DAY0) / 36e5, b.to === null ? null : (b.to - DAY0) / 36e5])`),
    [['ClaudeCode', 10, 11], ['ClaudeCode', 14, null]]);
  assert.equal(J(`balAt(DAY0 + 9.5 * 36e5)`), null); // Codex n'est pas suivi
  assert.equal(J(`(balAt(DAY0 + 10.5 * 36e5).reset - DAY0) / 36e5`), 12);
  assert.equal(J(`balAt(DAY0 + 11 * 36e5)`), null); // débloqué à 11 h pile
  assert.equal(J(`balAt(DAY0 + 20 * 36e5).to`), null); // celui de 14 h dure encore
  run(`LIVE = null`);
  assert.deepEqual(J(`balBlocks()`), []);
});

test('réglage scenes.balrog : d\'autres fournisseurs, ou false pour le retirer (ni scène, ni galerie, ni fil)', () => {
  const other = page({...FIXTURE, scenes: {balrog: {fournisseurs: ['Codex', 'GeminiCli']}}});
  quotas(other.run, [{provider: 'Codex', from: iso(other.J, 9), to: null, reset_at: null}, {provider: 'ClaudeCode', from: iso(other.J, 10), to: null, reset_at: null}]);
  assert.deepEqual(other.J(`balBlocks().map(b => b.provider)`), ['Codex']);
  assert.match(other.J(`galleryScenes().find(x => /Balrog/.test(x.n)).w`), /Codex, Gemini/);
  const off = page({...FIXTURE, scenes: {balrog: false}});
  quotas(off.run, [{provider: 'ClaudeCode', from: iso(off.J, 10), to: null, reset_at: null}]);
  assert.equal(off.J(`BAL_CFG`), null);
  assert.deepEqual(off.J(`balBlocks()`), []);
  assert.deepEqual(off.J(`balFxEvents(() => true)`), []);
  assert.ok(!off.J(`galleryScenes().some(x => /Balrog/.test(x.n))`));
  off.run(`balOverlay(1000)`); // ne dessine rien, ne plante pas
});

test('événements : l\'arrivée au début du blocage, le départ à son retour, avec le chemin du canard ; rien avec « réduire les animations »', () => {
  const {run, J} = page();
  quotas(run, [{provider: 'ClaudeCode', from: iso(J, 10), to: iso(J, 11), reset_at: null}]);
  const ev = J(`balFxEvents(() => true).map(e => ({id: e.id, kind: e.kind, at: (e.at - DAY0) / 36e5, ms: e.ms, n: e.plan ? (e.plan.pts || []).length : null}))`);
  assert.deepEqual(ev.map(e => [e.kind, e.at]), [['bal_in', 10], ['bal_out', 11]]);
  assert.equal(ev[0].ms, J(`BAL_IN`));
  assert.ok(ev[1].n > 1, 'le canard a un chemin jusqu\'à lui');
  const a = J(`balPlan(balBlocks()[0]).a`);
  assert.ok(a > 0 && a <= 22.01, 'un trajet de 22 s au plus : ' + a);
  assert.ok(Math.abs(ev[1].ms - (a + Math.max(14, 8 + a)) * 1e3) < 1, String(ev[1].ms)); // l'aller, le paiement, le retour
  assert.deepEqual(J(`balFxEvents(at => at === DAY0 + 10 * 36e5).map(e => e.kind)`), ['bal_in']);
  // le chemin finit sur une case libre à côté de lui, jamais dans la faille
  const end = J(`(() => { const p = balPlan(balBlocks()[0]).pts, e = p[p.length - 1], s = balSpot().tile; return [Math.abs(e[0] - s[0]), walkable(e[0], e[1])]; })()`);
  assert.ok(end[0] >= 4 && end[1], JSON.stringify(end));
});

test('le déroulé : il sort de la faille pendant que le fouet fait le tour du cadre, reste, puis redescend une fois payé', () => {
  const {run, J} = page();
  quotas(run, [{provider: 'ClaudeCode', from: iso(J, 10), to: iso(J, 11), reset_at: iso(J, 13)}]);
  const at = (kind, u, h) => J(`(() => { T = DAY0 + ${h} * 36e5; FX.cur.clear(); const e = balFxEvents(() => true).find(x => x.kind === '${kind}');
    FX.cur.set(e.id, {...e, t0: 0}); const s = balScene(${u} * 1e3); FX.cur.clear(); return s; })()`);
  const start = at('bal_in', 0.2, 10), mid = at('bal_in', 7, 10), up = at('bal_in', 12, 10);
  assert.deepEqual([start.up, start.rope[1]], [0, 0]); // rien encore
  assert.ok(mid.up > 0 && mid.up < 1 && mid.rope[1] > .5 && mid.rope[1] < 1, JSON.stringify(mid)); // à mi-chemin des deux
  assert.deepEqual([up.up, up.open, up.rope], [1, 1, [0, 1]]);
  assert.match(up.say, /^🔥 Plus de jetons · Claude Code · retour annoncé à \d\d:\d\d$/);
  // pendant le blocage, sans scène en cours : debout, le cadre tenu, le bandeau
  const stay = J(`(() => { T = DAY0 + 10.5 * 36e5; FX.cur.clear(); return balScene(5000); })()`);
  assert.deepEqual([stay.up, stay.rope, stay.k], [1, [0, 1], 1]);
  assert.equal(J(`(() => { T = DAY0 + 12 * 36e5; FX.cur.clear(); return balScene(5000); })()`), null); // débloqué : plus rien
  // le départ : le canard marche (jeton au bec), le pose, il le ramasse, hoche la tête, redescend ; le fouet se retire
  const a = J(`balPlan(balBlocks()[0]).a`);
  const walk = at('bal_out', a / 2, 11), put = at('bal_out', a + 1, 11), deal = at('bal_out', a + 5, 11), down = at('bal_out', a + 10, 11), end = at('bal_out', a + 13.9, 11);
  assert.deepEqual([walk.coin, walk.up, walk.rope], [true, 1, [0, 1]]);
  assert.deepEqual([put.put, put.quack, put.ask], [true, true, true]);
  assert.deepEqual([deal.deal, deal.take, deal.up], [true, 1, 1]);
  assert.ok(down.up > 0 && down.up < 1 && down.rope[0] > 0, JSON.stringify(down));
  assert.deepEqual([end.up, end.open, end.rope[0], end.k], [0, 0, 1, 0]);
  assert.match(end.ok, /Les jetons sont revenus · Claude Code/);
});

test('le canard pendant le départ : il suit son chemin, attend à côté de lui tourné vers lui, puis repart', () => {
  const {run, J} = page();
  quotas(run, [{provider: 'ClaudeCode', from: iso(J, 10), to: iso(J, 11), reset_at: null}]);
  assert.equal(J(`balDuck(0)`), null); // pas de départ en cours : sa promenade habituelle
  run(`T = DAY0 + 11 * 36e5; const __e = balFxEvents(() => true).find(x => x.kind === 'bal_out'); FX.cur.set(__e.id, {...__e, t0: 0});`);
  const a = J(`__e.plan.a`), P = J(`__e.plan.pts`), c = t => J(`tileCenter(${t[0]}, ${t[1]})`);
  const d0 = J(`balDuck(0)`), mid = J(`balDuck(${a / 2} * 1e3)`), wait = J(`balDuck(${a + 3} * 1e3)`), back = J(`balDuck(${a + 8 + a / 2} * 1e3)`), home = J(`balDuck(${2 * a + 8} * 1e3)`);
  assert.deepEqual([d0.x, d0.y], [c(P[0]).x, c(P[0]).y]);
  assert.equal(mid.moving, true);
  assert.deepEqual([wait.x, wait.y, wait.moving], [c(P[P.length - 1]).x, c(P[P.length - 1]).y, false]);
  assert.equal(wait.dir, J(`balSpot().x`) < wait.x ? 'left' : 'right');
  assert.equal(back.moving, true);
  assert.deepEqual([home.x, home.y], [c(P[0]).x, c(P[0]).y]);
  assert.equal(J(`fxDuckBusy()`), true); // sa bulle remplace sa flèche
});

test('le fouet : une forme garde sa longueur, le coup de fouet enchaîne les poses, au sol il raccourcit', () => {
  const {J} = page();
  const len = J(`(() => { const P = balWhip(BAL_LASH, 0, 0, 1e9, 0, 0); let s = 0; for (let i = 1; i < P.length; i++) s += Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]); return [s, BAL_LASH.L, P.length]; })()`);
  assert.ok(Math.abs(len[0] - len[1]) < .01 && len[2] === 41, JSON.stringify(len));
  assert.ok(J(`BAL_LASH.L`) > 180 && J(`BAL_COIL.L`) > 150); // allongé : 200 px devant lui
  assert.equal(J(`balHit(-1)`), null);
  assert.deepEqual(J(`[.1, .4, .8, 1.15, 1.5, 2.4].map(u => balHit(u).pose)`), [2, 3, 4, 5, 5, 2]);
  assert.ok(J(`balHit(1.5).star`) > .9 && J(`balHit(.4).star`) === 0); // l'éclat au bout du fouet allongé seulement
  assert.equal(J(`balHit(BAL_HIT_S + .01)`), null);
  assert.ok(J(`Math.max(...balWhip(BAL_COIL, 100, 100, 130, 0, 0).map(p => p[1]))`) <= 130.01); // le sol à 30 px sous la main
});

test('les mains et la case : celles de balrog-poses.json (decoupe.py fouet), planche embarquée', () => {
  const {J} = page();
  const j = JSON.parse(fs.readFileSync(path.join(ROOT, 'sprites', 'common', 'balrog', 'balrog-poses.json'), 'utf8'));
  assert.deepEqual(J(`({case: BAL_CELL, pied: BAL_FOOT, mains: BAL_HANDS, flamme: BAL_TIP, eclat: BAL_STAR})`), j);
  assert.ok(J(`!!SPR.balrog_poses && SPR.balrog_poses.startsWith('data:image/png;base64,')`));
});

test('dessin : la pose, le fouet et sa flamme, coupés au ras du sol ; rien tant que la planche n\'est pas chargée', () => {
  const {J} = page();
  const draw = img => J(`(() => { const out = [], keep = ctx, keepImg = IMG.balrog_poses;
    ctx = new Proxy({}, {get: (o, k) => k === 'drawImage' ? (...a) => out.push(a.slice(1)) : k === 'rect' ? (...a) => out.push(['clip', ...a]) : () => {}, set: () => true});
    IMG.balrog_poses = ${img};
    try { balFigure(700, 400, 0, {pose: 1, sh: BAL_COIL, star: 0, wob: 0}, 0); } finally { ctx = keep; IMG.balrog_poses = keepImg; } return out; })()`);
  assert.deepEqual(draw('{complete: false}'), []);
  const out = draw('{complete: true}');
  assert.deepEqual(out[0], ['clip', 0, 0, J('W'), 404]);
  assert.deepEqual(out[out.length - 1], [201, 0, 201, 180, 700 - 68, 400 - 179, 201, 180]); // la pose 1, les pieds en (700, 400)
  assert.equal(out[1][0], 6 * 201); // la flamme du bout, sous le corps
});

test('galerie, fil et loupe', () => {
  const {run, J} = page();
  const g = J(`galleryScenes().find(x => /Balrog/.test(x.n))`);
  assert.equal(g.fam, 'Petits moments');
  assert.match(g.w, /Claude Code/);
  // la démonstration : un blocage court, daté par la scène
  run(`SCENE_DEMO = {flag: 'balrog', s: DAY0 + 11 * 36e5}`);
  assert.deepEqual(J(`balBlocks().map(b => [b.from - SCENE_DEMO.s, b.to - b.from])`), [[1000, J('BAL_IN') + 5000]]);
  run(`SCENE_DEMO = null`);
  quotas(run, [{provider: 'ClaudeCode', from: iso(J, 10), to: iso(J, 11), reset_at: iso(J, 13)}]);
  const feed = J(`(() => { T = DAY0 + 15 * 36e5; return feedLifeEvents(T).filter(e => /jetons/.test(e.txt)).map(e => [e.imp, e.txt]); })()`);
  assert.equal(feed.length, 2);
  assert.ok(feed.some(([imp, txt]) => imp && /Plus de jetons \(Claude Code\) : le Balrog sort de sa faille/.test(txt) && /retour annoncé à/.test(txt)));
  assert.ok(feed.some(([imp, txt]) => !imp && /le canard paye le Balrog/.test(txt)));
  // la loupe : une fois sorti de la faille, pas avant
  run(`T = DAY0 + 10 * 36e5; FX.cur.clear(); const __i = balFxEvents(() => true).find(x => x.kind === 'bal_in'); FX.cur.set(__i.id, {...__i, t0: 0});`);
  assert.deepEqual(J(`balLoupeEvents(2000)`), []);
  const ev = J(`balLoupeEvents(9000)`);
  assert.deepEqual([ev[0].kind, ev[0].cs[0].name], ['balrog', 'Le Balrog']);
  assert.match(ev[0].cs[0]._st.label, /Plus de jetons \(Claude Code\)/);
  assert.ok(J(`!!LOUPE_KINDS.balrog && LOUPE_ORDER.includes('balrog')`));
});
