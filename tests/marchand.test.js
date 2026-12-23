// Le marchand de sable (49-marchand.js) : l'invité de la mémoire du soir. Tant qu'une gate du cron « Le Bureau · mémoire du
// soir » attend (boss, puis boss_rejeu : les leçons du rejeu de Palpatine), il fait le tour des îlots sur son nuage (une
// halte par îlot), sa bulle dit le nombre de leçons (lu dans la gate, en rouge), un parchemin par gate qui attend ; les
// gates sont les siennes (sa fiche, jamais orphelines chez le boss) ; scène, fil, icône.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load();
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));
const at = hm => `2026-10-01T${hm}:00+02:00`;
const gate = (n, extra = '') => `{run: 'r-mem', wf: 'mem0demo-0000', wf_name: 'Le Bureau · mémoire du soir', gate: 'boss', since: '${at('22:00')}',
  message: '🧠 **Mémoire du soir** · ${n} : la rédaction renomme ce qui est décidé.'${extra}}`;
const REJEU = "\n\n⚡ **Rejeu de Palpatine** · 2 leçons à valider ensuite, à leur propre validation (fiche impl), juste après celle-ci.";
const gateRejeu = n => `{run: 'r-mem', wf: 'mem0demo-0000', wf_name: 'Le Bureau · mémoire du soir', gate: 'boss_rejeu', since: '${at('22:00')}',
  message: '⚡ **Mémoire du soir · rejeu de Palpatine** · ${n} : ce que les rejeux ont appris.'}`;
const S = hm => J(`(s => ({st: s.st, zone: s.zone, bubble: s.bubble || null, hot: s.hot || null, visit: s.visit || null, cloud: !!s.cloud, scrolls: s.scrolls || null}))(sandmanState(byKey.g_marchand, Date.parse('${at(hm)}')))`);

test('invité commun : le marchand de sable, sa planche (cape verte, écharpe) embarquée', () => {
  assert.equal(J('byKey.g_marchand.name'), 'Le marchand de sable');
  assert.equal(J('byKey.g_marchand.on'), 'memoire');
  assert.ok(J("!!SPR.marchand"), 'sprites/common.json');
});

test('le nombre de leçons : lu dans la première ligne de la gate, au singulier comme au pluriel', () => {
  assert.equal(J(`sandLessons(${gate('3 leçons à valider, 1 retirée')})`), 3);
  assert.equal(J(`sandLessons(${gate('1 leçon à valider')})`), 1);
  assert.equal(J(`sandLessons({message: 'autre chose'})`), null);
  assert.equal(J('sandText(1)'), '1 leçon');
  assert.equal(J('sandText(null)'), 'leçons à valider');
});

test('sans gate : absent ; gate ouverte : sur son nuage, une halte par îlot, le nombre en rouge', () => {
  run('GATES = [];');
  assert.equal(S('22:05').st, 'off');
  run(`GATES = [${gate('3 leçons à valider, 1 retirée')}];`);
  assert.equal(S('21:59').st, 'off', 'avant la gate');
  const s = S('22:01');
  assert.equal(s.st, 'gate');
  assert.equal(s.cloud, true);
  assert.equal(s.bubble, '🧠 3 leçons à valider');
  assert.equal(s.hot, '3 leçons');
  const stops = J('sandStops()');
  assert.equal(stops.length, J('ISLANDS.length'), 'une halte par îlot');
  const d = p => J(`Math.abs(${p[0]} - EXIT[0]) + Math.abs(${p[1]} - EXIT[1])`);
  assert.ok(d(stops[0]) <= d(stops[stops.length - 1]), 'il commence par le bout le plus proche de la porte');
  assert.ok(stops.every((p, i) => !i || Math.sign(p[0] - stops[i - 1][0]) === Math.sign(stops[1][0] - stops[0][0])), 'puis îlot après îlot, sans revenir');
  assert.deepEqual(s.visit, stops[0]);
  assert.deepEqual(S('22:02').visit, stops[1], '90 s par îlot, puis le suivant');
  assert.deepEqual(J(`sandmanState(byKey.g_marchand, Date.parse('${at('22:00')}') + ${stops.length} * SAND_STOP).visit`), stops[0], 'puis il recommence');
  assert.equal(J(`stateAt(byKey.g_marchand, Date.parse('${at('22:01')}')).st`), 'gate');
});

test('gate décidée : il repart par la porte toujours sur son nuage, l\'ours avec lui', () => {
  run(`GATES = [${gate('3 leçons à valider')}];`);
  assert.equal(S('22:01').cloud, true);
  run('GATES = [];');
  const s = S('22:03');
  assert.equal(s.st, 'off');
  assert.equal(s.cloud, true, 'avant : il descendait du nuage et repartait à pied, seul');
  assert.equal(J(`walksOut(byKey.g_marchand, sandmanState(byKey.g_marchand, Date.parse('${at('22:03')}')))`), true, 'il sort par la porte');
});

test('sur son nuage, il ne marche pas : de face au repos, sans le rebond des pas, même en route', () => {
  const c = "{guest: true, moving: true, dir: 'right', phase: 0, _st: {cloud: true}}";
  const [fx, fy] = J(`frameFor(${c}, 0)`);
  assert.equal(fy, 4, 'rangée du repos');
  assert.ok(fx === 2 || fx === 3, 'de face');
  assert.equal(J(`guestBob(${c}, 1)`), 0);
  assert.equal(J("frameFor({guest: true, moving: true, dir: 'right', phase: 0}, 0)[1]"), J("DIRROW.right"), 'un autre invité marche');
  assert.equal(J("guestBob({guest: true, moving: true}, 1)"), -1);
});

test('sa gate : dans sa fiche (run), jamais orpheline chez le boss', () => {
  run(`GATES = [${gate('2 leçons à valider')}]; byKey.g_marchand.wf = [];`);
  assert.equal(J(`sandmanState(byKey.g_marchand, Date.parse('${at('22:01')}')).run.wf_name`), 'Le Bureau · mémoire du soir');
  assert.deepEqual(J('byKey.g_marchand.wf'), ['mem0demo']);
  assert.equal(J('loneGates().length'), 0);
});

test('le fil : son arrivée et le nombre de leçons (la vie du bureau, « Tout »)', () => {
  run(`GATES = [${gate('3 leçons à valider')}]; T = Date.parse('${at('22:30')}'); DAY0 = Date.parse('${at('00:00')}');`);
  const ev = J(`feedLifeEvents(T).filter(e => e.c === byKey.g_marchand).map(e => ({imp: e.imp, txt: e.txt}))`);
  assert.equal(ev.length, 1);
  assert.equal(ev[0].imp, false);
  assert.match(ev[0].txt, /arrive sur son nuage : 3 leçons à valider/);
});

test('la scène de la galerie : jouable, il prend son nuage sans gate', () => {
  const sc = J(`galleryScenes().filter(s => s.c === byKey.g_marchand).map(s => ({n: s.n, ico: s.ico, ok: s.ok, len: s.play.len}))`);
  assert.equal(sc.length, 1);
  assert.equal(sc[0].ico, '🧠');
  assert.equal(sc[0].ok, true);
  run(`GATES = []; SCENE_DEMO = {flag: 'memoire', s: Date.parse('${at('11:00')}')};`);
  assert.equal(S('11:01').st, 'gate');
  assert.equal(S('11:01').bubble, '🧠 3 · ⚡ 2 à valider', 'la scène montre les deux validations');
  assert.deepEqual(S('11:01').scrolls, {mem: true, rejeu: true}, 'et les deux parchemins');
  run('SCENE_DEMO = null;');
});

test('la loupe : son arrivée (la gate ouverte), avec le cerveau', () => {
  assert.equal(J("loupeKind({on: 'memoire', guest: true, _st: {st: 'gate'}})"), 'sand');
  assert.equal(J("loupeKind({on: 'memoire', guest: true, _st: {st: 'off'}})"), null);
  assert.equal(J("LOUPE_KINDS.sand[0]"), '🧠');
  assert.ok(J("LOUPE_ORDER.includes('sand')"));
});

test('le cerveau : une icône pixel de 12 × 12, ses couleurs dans la palette', () => {
  const rows = J("PIX_ICONS['🧠']"), pal = J('PIX_PAL');
  assert.equal(rows.length, 12);
  for (const r of rows) {
    assert.equal(r.length, 12);
    for (const ch of r) assert.ok(ch === '.' || ch in pal, ch);
  }
});

test('l\'ours et le nuage : des cartes de pixels régulières, chaque couleur dans leur palette', () => {
  const pal = J('SAND_PAL');
  for (const rows of [...J('SAND_BEAR'), J('SAND_CLOUD')]) {
    assert.ok(rows.every(r => r.length === rows[0].length));
    for (const r of rows) for (const ch of r) assert.ok(ch === '.' || ch in pal, ch);
  }
});

test('rejouer sa scène : il repart de la porte vers sa halte, au lieu de rester planté à l\'entrée', () => {
  const r = J(`(() => {
    const c = byKey.g_marchand, walk = () => { for (let i = 0; i < 400 && (c.path.length || c.moving); i++) step(c, .05); };
    const play = () => { SCENE_DEMO = {flag: 'memoire', s: T - 1000, e: T + 3 * SAND_STOP}; tick(0); };
    needTeleport = false; play(); walk();
    const first = c.tile.slice();
    SCENE_DEMO = null; needTeleport = true; tick(0); // « ✕ Revenir » : il disparaît
    needTeleport = false; play(); const fromDoor = c.tile.slice(), path = c.path.length; walk();
    SCENE_DEMO = null;
    return {first, fromDoor, path, second: c.tile, exit: EXIT, stop: sandStops()[0]};
  })()`);
  assert.deepEqual(r.fromDoor, r.exit); // il rentre par la porte
  assert.ok(r.path > 0, 'un chemin jusqu\'à sa halte');
  assert.deepEqual(r.second, r.first);
  assert.deepEqual(r.second, r.stop.slice(0, 2));
});

test('deux gates à la suite : la mémoire annonce les leçons du rejeu, puis leur gate ; un parchemin par gate qui attend', () => {
  run(`GATES = [${gate('3 leçons à valider, 1 retirée', ' + ' + JSON.stringify(REJEU))}];`);
  assert.deepEqual(J(`sandCounts(GATES[0])`), {mem: 3, rejeu: 2});
  let s = S('22:01');
  assert.equal(s.bubble, '🧠 3 · ⚡ 2 à valider');
  assert.equal(s.hot, '3 · ⚡ 2', 'les deux nombres en rouge');
  assert.deepEqual(s.scrolls, {mem: true, rejeu: true}, 'cachet violet et cachet rouge');
  assert.equal(J('sandRejeuLessons()'), 2, 'lu en direct dans la gate ouverte');
  // la mémoire décidée : la gate du rejeu s'ouvre, le parchemin violet disparaît
  run(`GATES = [${gateRejeu('2 leçons à valider')}];`);
  assert.deepEqual(J(`sandCounts(GATES[0])`), {mem: false, rejeu: 2});
  s = S('22:01');
  assert.equal(s.st, 'gate');
  assert.equal(s.bubble, '⚡ 2 leçons à valider', 'une seule partie');
  assert.equal(s.hot, '2 leçons');
  assert.deepEqual(s.scrolls, {mem: false, rejeu: true});
  assert.equal(J('sandRejeuLessons()'), 2);
  assert.match(J(`sandmanState(byKey.g_marchand, Date.parse('${at('22:01')}')).label`), /2 leçons du rejeu de Palpatine/);
  // sans leçon du rejeu : comme avant
  run(`GATES = [${gate('1 leçon à valider')}];`);
  assert.deepEqual(S('22:01').scrolls, {mem: true, rejeu: false});
  assert.equal(S('22:01').bubble, '🧠 1 leçon à valider');
  assert.equal(J('sandRejeuLessons()'), 0);
  run('GATES = [];');
  assert.equal(J('sandRejeuLessons()'), 0, 'aucune gate : 0');
  assert.equal(S('22:01').scrolls, null, 'reparti : plus de parchemin');
});

test('la gate du rejeu est la sienne aussi, et le fil la dit', () => {
  run(`GATES = [${gateRejeu('2 leçons à valider')}]; byKey.g_marchand.wf = []; T = Date.parse('${at('22:30')}'); DAY0 = Date.parse('${at('00:00')}');`);
  assert.equal(J('loneGates().length'), 0, 'jamais orpheline chez le boss');
  assert.equal(J('sandmanOwns(GATES[0])'), true);
  const ev = J(`feedLifeEvents(T).filter(e => e.c === byKey.g_marchand).map(e => e.txt)`);
  assert.equal(ev.length, 1);
  assert.match(ev[0], /🧠 .*: 2 leçons du rejeu à valider/);
  run(`GATES = [${gate('3 leçons à valider', ' + ' + JSON.stringify(REJEU))}];`);
  const ev2 = J(`feedLifeEvents(T).filter(e => e.c === byKey.g_marchand).map(e => e.txt)`);
  assert.match(ev2[0], /arrive sur son nuage : 3 leçons à valider, puis 2 leçons du rejeu à valider/);
  run('GATES = [];');
});

test('les parchemins : des cartes de pixels régulières, cachet violet et cachet rouge à éclair', () => {
  const pal = J('SAND_PAL');
  for (const rows of [J('SAND_SCROLL'), J('SAND_SCROLL_R')]) {
    assert.ok(rows.every(r => r.length === rows[0].length));
    for (const r of rows) for (const ch of r) assert.ok(ch === '.' || ch in pal, ch);
  }
  assert.ok(J('SAND_SCROLL').join('').includes('m') && !J('SAND_SCROLL').join('').includes('n'), 'violet');
  assert.ok(J('SAND_SCROLL_R').join('').includes('o') && !J('SAND_SCROLL_R').join('').includes('m'), 'rouge, avec l\'éclair');
});

test('les gates en carte de décision (memoire.py, _gate) : le compte, l\'alerte du rejeu et la gate du rejeu se lisent pareil', () => {
  const mem = ['🟠 3 LEÇONS · Mémoire du soir du 29/11', '3 leçons à valider, 1 retirée : la revue cite le ticket.', '',
    '⚡ Rejeu de Palpatine · 2 leçons à valider ensuite, à leur propre validation (fiche impl), juste après celle-ci.'].join('\n');
  assert.deepEqual(J(`sandCounts(${JSON.stringify({wf_name: 'x', gate: 'boss', message: mem})})`), {mem: 3, rejeu: 2});
  const rej = '🟢 2 LEÇONS DU REJEU · Mémoire du soir · rejeu de Palpatine\n2 leçons à valider : ce que les rejeux ont appris.';
  assert.equal(J(`sandIsRejeu(${JSON.stringify({message: rej})})`), true, 'reconnue sans le nom de la gate');
  assert.deepEqual(J(`sandCounts(${JSON.stringify({message: rej})})`), {mem: false, rejeu: 2});
});

// ---------- son cron : dans les agents, relançable même après un échec ----------
const NIGHT = `Date.parse('${at('22:30')}')`;
function withCron() {
  run(`GATES=[];SCENE_DEMO=null;T=${NIGHT};CFG.workflows={...CFG.workflows,memoire:'mem0demo-0000'};byKey.g_marchand.wf=[memWf()];byKey.g_marchand.runs=[];
    ACTIONS.relaunch=true;RELAUNCH=[{wf:memWf()+'-0000',name:'Le Bureau · mémoire du soir',trigger:'cron',bureau:'memoire',params:''}];
    DATA.crons=[{wf:memWf()+'-0000',name:'Le Bureau · mémoire du soir',schedule:'0 22 * * 1-5',loc:true}];`);
}
const memRun = (status, extra = '') => `{run:'r-mem',wf:memWf()+'-0000',wf_name:'Le Bureau · mémoire du soir',status:'${status}',steps:[],_s:${NIGHT}-6e5,_e:${NIGHT}-3e5,_ve:${NIGHT}-3e5${extra}}`;

test('cron installé : le marchand est rangé avec les agents « au quotidien », sans bureau, et reste un invité', () => {
  withCron();
  assert.equal(J('famKind(byKey.g_marchand)'), 'jour');
  assert.equal(J('byKey.g_marchand.guest && !byKey.g_marchand.seat'), true);
  assert.equal(J("heqTilesHtml().html.split('data-heq=\"g_marchand\"').length"), 2, 'une seule tuile');
  assert.equal(J("(FILTER='wf:jour',inFilter(byKey.g_marchand))"), true);
  run('FILTER=null;CFG.workflows.memoire="";');
  assert.equal(J('famKind(byKey.g_marchand)'), null, 'cron pas installé : un invité comme les autres');
  assert.doesNotMatch(J('heqTilesHtml().html'), /g_marchand/);
  assert.equal(J("cronGuest(byKey.g_gandalf)"), false);
});

test('dernier passage en échec, aucune gate : pas sur le plan, sa fiche et sa tuile le disent (le bouton : cron.test.js)', () => {
  withCron();
  run(`byKey.g_marchand.runs=byKey.g_marchand.top=[${memRun('Failed')}];`);
  assert.equal(J('stateAt(byKey.g_marchand,T).st'), 'off');
  assert.match(J('stateAt(byKey.g_marchand,T).label'), /a échoué : à relancer/);
  assert.deepEqual(J('sceneTag(byKey.g_marchand,{st:"off"})'), ['En panne', 'err']);
  run(`byKey.g_marchand.runs=byKey.g_marchand.top=[${memRun('Success')}];`);
  assert.deepEqual(J('sceneTag(byKey.g_marchand,{st:"off"})'), ['Au repos', 'abs']);
});

test('son run en attente est dans les données et dans les gates : la validation compte une fois', () => {
  withCron();
  run(`{const r=${memRun('WaitingApproval')};r._ve=Infinity;r._e=null;const c=byKey.g_marchand;c.runs=c.top=[r];
    GATES=[{run:'r-mem',wf:memWf()+'-0000',wf_name:SAND_WF,gate:'boss',since:'${at('22:20')}',message:'2 leçons à valider'}];c._st=stateAt(c,T);}`);
  assert.equal(J('byKey.g_marchand._st.st'), 'gate');
  assert.equal(J('gateRunsOf(byKey.g_marchand).length'), 1);
  assert.equal(J('loneGates().length'), 0);
  run('GATES=[];byKey.g_marchand.runs=[];byKey.g_marchand.top=[];');
});

test('son run du jour passe dans le fil comme celui d\'un agent, sans planter la page (il n\'a pas de discussion)', () => {
  withCron();
  for (const [st, mot] of [['Success', /termine/], ['Failed', /se plante/]]) {
    run(`byKey.g_marchand.runs=byKey.g_marchand.top=[${memRun(st)}];renderFeed();`);
    const ev = J("FEED_EV.filter(e=>e.c&&e.c.key==='g_marchand').map(e=>({agent:e.agent,kind:e.kind,txt:e.txt}))");
    assert.ok(ev.length, 'il est dans le fil');
    assert.ok(ev.every(e => e.agent && !/arrive pour/.test(e.txt)));
    assert.ok(ev.some(e => mot.test(e.txt)), st);
  }
  run('byKey.g_marchand.runs=[];byKey.g_marchand.top=[];');
});
