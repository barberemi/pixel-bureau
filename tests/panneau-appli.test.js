// panneau de droite façon appli de poche (51-scene.js) : étiquette d'état, étapes du run en carrés, derniers runs,
// recherche et tuiles de la liste sans tuile seule, et ce qui a quitté les fiches
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const {load} = require('./helpers/page.js');

const SRC = path.join(__dirname, '..', 'page', 'src');
const read = f => fs.readFileSync(path.join(SRC, f), 'utf8');
const p = load(), J = c => JSON.parse(p.run('JSON.stringify(' + c + ')'));
// un petit élément : enfants, classes, innerHTML ajouté
const EL = `(() => ({children: [], cls: new Set(), style: {}, dataset: {}, innerHTML: '',
  get classList() { const s = this.cls; return {add: (...c) => c.forEach(x => s.add(x)), contains: c => s.has(c)}; },
  set className(v) { this.cls = new Set(String(v).split(' ').filter(Boolean)); }, get className() { return [...this.cls].join(' '); },
  appendChild(c) { this.children.push(c); return c; }, insertAdjacentHTML(_, h) { this.innerHTML += h; }}))`;

test('étiquette d\'état : vert au travail, jaune t\'attend, rouge en panne, bleu en réunion, gris dispo, absent, télétravail', () => {
  const t = st => J(`sceneTag({key: 'x'}, ${JSON.stringify(st)})`);
  assert.deepEqual(t({st: 'work'}), ['Au travail', 'work']);
  assert.deepEqual(t({st: 'gate'}), ["T'attend", 'wait']);
  assert.deepEqual(t({st: 'ask'}), ['Question', 'wait']);
  assert.deepEqual(t({st: 'error'}), ['En panne', 'err']);
  assert.deepEqual(t({st: 'daily'}), ['En réunion', 'meet']);
  assert.deepEqual(t({st: 'mep'}), ['En MEP', 'meet']);
  assert.deepEqual(t({st: 'party'}), ['À la fête', 'meet']);
  assert.deepEqual(t({st: 'idle'}), ['Dispo', '']);
  assert.deepEqual(t({st: 'idle', abs: 'conge'}), ['Absent', 'abs']);
  assert.deepEqual(t({st: 'work', tt: true}), ['🏠 Télétravail', 'tele']);
  assert.deepEqual(t({st: 'gate', tt: true}), ["T'attend", 'wait'], 'ce qui t\'attend passe avant la maison');
});

test('le boss n\'est pas toujours « Dispo » : bureau, validation, daily, saxo, MEP, fête, café', () => {
  const t = st => J(`sceneTag({key: 'b', boss: true}, ${JSON.stringify(st)})`);
  assert.deepEqual(t({st: 'boss'}), ['Au bureau', '']);
  assert.deepEqual(t({st: 'boss', bubble: '✋2'}), ['À valider', 'wait']);
  assert.deepEqual(t({st: 'daily'}), ['Au daily', 'meet']);
  assert.deepEqual(t({st: 'sax', zone: 'boss'}), ['Au saxo', 'meet']);
  assert.deepEqual(t({st: 'idle', zone: 'stageout'}), ['Suit la MEP', 'meet']);
  assert.deepEqual(t({st: 'party'}), ['À la fête', 'meet']);
  assert.deepEqual(t({st: 'coffee'}), ['Pause café', '']);
});

test('étapes en carrés : faites, en cours, à venir sur le gabarit du run le plus long du même workflow ; échec en rouge', () => {
  const strip = (runs, t) => J(`(() => { const el = ${EL}, ce = document.createElement; document.createElement = el; const T0 = T; T = ${t};
    try { const s = el(); stepsStrip(s, {runs: ${JSON.stringify(runs)}}); return s.children[0] ? s.children[0].innerHTML : ''; }
    finally { document.createElement = ce; T = T0; } })()`);
  const st = (n, s, at, d) => ({n, s, at: new Date(at).toISOString(), ms: d});
  const long = {wf: 'w', wf_name: 'Le Bureau · revue', _s: 0, _e: 100000, status: 'Success', steps: [st('a', 'Success', 0, 1e4), st('b', 'Success', 1e4, 1e4), st('c', 'Success', 2e4, 1e4), st('d', 'Success', 3e4, 1e4)]};
  const cur = {wf: 'w', wf_name: 'Le Bureau · revue', _s: 2e5, _e: null, _ve: Infinity, status: 'Running', steps: [st('a', 'Success', 2e5, 1e4), st('b', 'Running', 2.1e5, 0)]};
  const h = strip([long, cur], 2.15e5);
  assert.equal((h.match(/<i class="ok"/g) || []).length, 1);
  assert.equal((h.match(/<i class="run"/g) || []).length, 1);
  assert.equal((h.match(/<i class="todo"/g) || []).length, 2, 'c et d : à venir, d\'après le gabarit');
  assert.match(h, /Le Bureau · revue · <b>1\/4 étapes<\/b>/);
  const wait = strip([{...cur, steps: [cur.steps[0], st('b', 'WaitingApproval', 2.1e5, 0)]}], 2.15e5);
  assert.match(wait, /<i class="wait" title="b : t'attend">/, 'jaune : seulement quand il t\'attend');
  assert.doesNotMatch(wait, /<i class="run"/);
  const ko = {...long, _s: 3e5, _e: 3.3e5, status: 'Failed', steps: [st('a', 'Success', 3e5, 1e4), st('b', 'Failed', 3.1e5, 1e4)]};
  const k = strip([long, ko], 4e5);
  assert.match(k, /<i class="ok"[^>]*><\/i><i class="ko"[^>]*><\/i><i class="todo"/);
  assert.equal(strip([], 1e5), '', 'sans run : rien');
});

test('stats d\'un agent en une ligne, ses 30 derniers runs en carrés', () => {
  const h = J(`(() => { const el = ${EL}, ce = document.createElement; document.createElement = el; const T0 = T; T = 1e9;
    try { const s = el(); runsLine(s, {runs: Array.from({length: 33}, (_, i) => ({_s: i * 1000, _e: i * 1000 + 10, status: i % 11 ? 'Success' : 'Failed', tok: 100}))}); return s.children[0].innerHTML; }
    finally { document.createElement = ce; T = T0; } })()`);
  assert.match(h, /33 runs · <span class="ok">30 ✓<\/span> · <span class="ko">3 ✗<\/span>/);
  assert.equal((h.match(/<i /g) || []).length, 30);
  assert.match(h, /les 30 derniers runs, du plus ancien au plus récent/);
});

test('liste : recherche sans accents ni majuscules ; une tuile = une case, même seule sur sa ligne', () => {
  p.run(`WHO_Q = 'cedri'`);
  assert.equal(J(`whoMatch({name: 'Cédric', role: 'Dev'})`), true);
  assert.equal(J(`whoMatch({name: 'Pam', role: 'Design'})`), false);
  p.run(`WHO_Q = ''`);
  assert.equal(J(`whoMatch({name: 'Pam'})`), true);
  assert.doesNotMatch(read('styles.css'), /\.tile\.o[24]|grid-column:span/, 'une tuile prend toujours une seule case');
});

test('fiches : plus de « À lancer » chez les agents, ni « Ses tickets » ni « Ses autres PR » chez les collègues, la famille dans l\'étiquette', () => {
  assert.doesNotMatch(read('50-panel.js'), /mtBlock/);
  assert.doesNotMatch(read('69-metiers.js'), /À lancer/);
  assert.doesNotMatch(read('60-fiches.js'), /foldSection\(side,'tickets'|Ses autres PR ouvertes/);
  assert.match(read('60-fiches.js'), /'Ses tickets dans le Kanban'.*openKanban\(\{who:c\.key\}\)/);
  assert.doesNotMatch(read('32-familles.js'), /class="famk"/);
});

test('employé du sprint : sa scène (socle doré, « 🏆 N° 1 »), le classement en lignes à médailles qui ouvrent la fiche', () => {
  const src = read('60-fiches.js');
  assert.match(src, /sceneBanner\(side,\{fig:c\?portrait\(c,96\):null,name:[^}]*tag:\['🏆 N° 1','wait'\],bg:'podium'\}\)/);
  assert.match(src, /row\.className='emp-r'\+\(i<3\?' m'\+\(i\+1\):''\)/);
  assert.match(src, /row\.onclick=\(\)=>select\(cc\.key\)/);
  const css = read('styles.css');
  for (const m of ['m1', 'm2', 'm3']) assert.match(css, new RegExp(`\\.emp-r\\.${m} \\.emp-n\\{background:`));
  assert.equal(J("(sceneArt('socle'), sceneArt('podium'), true)"), true, 'le socle et les confettis se dessinent sans erreur');
});

test('les autres vues : une scène chacune (MEP, services, paie, planning, validation, étages), des lignes et cartes qui se plient à la largeur', () => {
  for (const [f, ico] of [['60-fiches.js', '🚀'], ['48-statuts.js', '📡'], ['55-actions.js', '💰'], ['60-fiches.js', '📌'], ['55-actions.js', '✋']])
    assert.match(read(f), new RegExp(`sceneBanner\\(side,\\{fig:[^}]*icoFig\\('${ico}'\\)`), f + ' ' + ico);
  assert.match(read('50-panel.js'), /if\(FLOOR&&!folded\)floorScene\(nx\)/);
  assert.deepEqual(J('Object.keys(FLOOR_SCENE).sort()'), ['-1', '1', '2', '3']);
  const css = read('styles.css');
  assert.match(css, /\.ap-row\{display:grid;grid-template-columns:auto minmax\(0,1fr\) auto;[^}]*width:calc\(100% - 14px\);box-sizing:border-box;min-width:0/);
  assert.match(css, /\.sv-h\{display:grid;grid-template-columns:repeat\(24,minmax\(0,1fr\)\)/);
  assert.match(css, /\.ap-t\{min-width:0;[^}]*overflow-wrap:anywhere\}/);
  assert.match(read('60-fiches.js'), /r\.onclick=\(\)=>openTicket\(x\.key\)/, 'un ticket déployé ouvre sa fiche');
});

test('PO, facilitatrice, testeur : « Cette semaine dans Jira » en bandeaux colorés et lignes qui ouvrent Jira, le sprint en carte', () => {
  const html = J(`(() => { const box = {html: '', insertAdjacentHTML(_, h) { this.html += h; }}, fs = foldSection; foldSection = () => box;
    const c = {jira_id: 'x'}; const t0 = TEAM; TEAM = {...(TEAM || {}), work: {x: {written: [{key: 'DM-1', summary: '[Stock] Alerter sous 10 ramettes'}], triaged: [],
      tested: Array.from({length: 17}, (_, i) => ({key: 'DM-' + (10 + i), summary: 'Testé'})), reopened: [{key: 'DM-9', summary: 'Rouvert'}]}}};
    try { workBlock({}, c); } finally { foldSection = fs; TEAM = t0; } return box.html; })()`);
  assert.match(html, /<div class="ap-band wk-w"><span>Tickets écrits<\/span><b>1<\/b><\/div>/);
  assert.match(html, /<a class="ap-row" href="[^"]*DM-1" target="_blank"[^>]*><span class="ap-k">DM-1<\/span><span class="ap-t">Alerter sous 10 ramettes<small><span class="ap-c">Stock<\/span><\/small><\/span><span class="ap-k">↗<\/span><\/a>/);
  assert.match(html, /wk-te"><span>Testés depuis le dernier daily<\/span><b>17<\/b>/);
  assert.match(html, /\+ 2 autres/, 'quinze lignes au plus par groupe');
  assert.match(html, /wk-re"><span>Réouverts/);
  assert.doesNotMatch(html, /wk-tr/, 'un groupe vide n\'a pas de bandeau');
  const src = read('60-fiches.js');
  assert.match(src, /box\.className='ap-card spr-card'/);
  assert.match(src, /<span class="sctag wait">J-\$\{left\}<\/span>/);
  assert.doesNotMatch(read('styles.css'), /[^-]\.sp-card\{[^}]*spr/, 'le sprint ne reprend pas les enveloppes du Support (.sp-card)');
});

test('styles : jamais de défilement horizontal, 400 px dès 1600 px, la barre collée en haut, la scène de l\'appli', () => {
  const css = read('styles.css');
  assert.match(css, /#side\{overflow-x:hidden\}/);
  assert.match(css, /#side \.status \.stt\{white-space:normal;/);
  assert.match(css, /@media \(min-width:1600px\)\{\.main\{grid-template-columns:minmax\(0,1fr\) 400px\}\}/);
  assert.match(css, /#side \.sidenav\{position:sticky;/);
  assert.match(css, /\.scene\{position:relative;height:128px;/);
  assert.match(css, /#side \.roster\.tiles\{display:grid;grid-template-columns:repeat\(2,minmax\(0,1fr\)\)/);
  assert.equal(J('SCENE_WALL').slice(0, 30), 'data:image/png;base64,iVBORw0K'); // le mur de poche/decor/sol.png
  assert.equal(J('SCENE_WALL').slice(22), fs.readFileSync(path.join(__dirname, '..', 'poche', 'decor', 'sol.png')).toString('base64'));
});

test('fiche d\'un dev : ses chiffres en carte comme le sprint, sa barre par colonne et sa légende, ses mergées en lignes', () => {
  const html = J(`(() => { let h = ''; const side = {appendChild(e) { h += e.innerHTML || ''; }, insertAdjacentHTML(_, x) { h += x; }};
    const wb = workBlock; workBlock = () => {}; const t0 = TEAM;
    TEAM = {...(TEAM || {}), sprint: {name: '26-39', end: new Date(T + 2.5 * 864e5).toISOString()}};
    const p = {gh: ['pambeesly'], prs: [{}], tickets: [{cat: 'doing'}, {cat: 'done'}, {cat: 'done'}],
      merged: [{url: 'https://github.com/o/r/pull/7', n: 7, repo: 'r', title: 'Corriger le tri', mergedAt: new Date(T).toISOString()}]};
    try { renderPerson(side, {key: 'p_x', team: p}); } finally { workBlock = wb; TEAM = t0; } return h; })()`);
  assert.match(html, /<span class="sctag wait">J-3<\/span>/);
  assert.match(html, /<span class="ap-k">Son sprint 26-39<\/span><span class="ap-t"><small>GitHub : pambeesly<\/small>/);
  assert.match(html, /<b>1<\/b><span>tickets ouverts<\/span>/);
  assert.match(html, /<b class="ok">1<\/b><span>mergées auj\.<\/span>/);
  assert.match(html, /class="spr-bar" role="img" aria-label="En cours : 1, Déployé : 2"/);
  assert.match(html, /<\/i>1 en cours<\/span><span>.*<\/i>2 déployés<\/span>/);
  assert.match(html, /<div class="ap-band wk-te"><span>Mergées aujourd'hui<\/span><b>1<\/b><\/div>/);
  assert.match(html, /<a class="ap-row" [^>]*href="https:\/\/github\.com\/o\/r\/pull\/7"[^>]*><span class="ap-k">\d\d:\d\d<\/span><span class="ap-t">Corriger le tri<small><span class="ap-c">/);
  assert.doesNotMatch(html, /class="stats"/, 'plus de tuiles grises ni de ligne « Sprint · GitHub »');
  assert.doesNotMatch(read('60-fiches.js'), /foldSection\(side,'merged'/);
  assert.match(read('styles.css'), /#side \.spr-leg\{display:flex;flex-wrap:wrap;/);
});

test('fiche d\'un bureau d\'étage : une carte par poste qui compte, le bloquant d\'abord, le reste en pastilles', () => {
  const p = load(), h = p.run(`postesHtml([{i:'A',n:'Plan',s:'ok',tag:'validé'},{i:'B',n:'Code',s:'run',tag:'en cours',t:'lit <x>'},
    {i:'C',n:'Sécurité',s:'bloq',tag:'bloquant'},{i:'D',n:'Doc',s:'skip',tag:'sauté'},{i:'E',n:'PR',s:''}], {cap: 'tour 1/3'})`);
  assert.deepEqual([...h.matchAll(/<i class="(\w+)"/g)].map(m => m[1]), ['ok', 'run', 'ko', 'todo', 'todo']);
  assert.deepEqual([...h.matchAll(/<b>([^<]+)<\/b><small>/g)].map(m => m[1]), ['Sécurité', 'Code']);
  assert.match(h, /1\/5 postes<\/b> · tour 1\/3/);
  assert.match(h, /lit &lt;x&gt;/);
  assert.match(h, /Fait<\/span><div class="po-c ok">A Plan/);
  assert.match(h, /À venir<\/span><div class="po-c">E PR/);
});

test('fiche d\'un bureau : ta décision n\'a pas deux cartes, les postes en parallèle passent en pastilles, un poste cliquable le reste', () => {
  const p = load();
  assert.doesNotMatch(p.run(`postesHtml([{i:'A',n:'Toi',s:'wait',tag:"t'attend"}], {gate: true, mid: '<u></u>'})`), /po-card/);
  assert.match(p.run(`postesHtml([{i:'A',n:'Toi',s:'wait',tag:"t'attend"}])`), /sctag wait/);
  const h = p.run(`postesHtml(['a','b','c'].map(n => ({i: '', n, s: 'run', tag: 'en cours', attr: 'data-rtp="' + n + '"'})))`);
  assert.doesNotMatch(h, /po-card/);
  assert.equal((h.match(/<button type="button" class="po-c run" data-rtp/g) || []).length, 3);
});

test('la scène d\'un bureau : panne, puis ta décision, puis le vrai poste qui bloque, puis ce qu\'il fait', () => {
  const p = load(), say = (rows, o) => JSON.parse(p.run(`JSON.stringify(roomSay(${JSON.stringify(rows)}, ${JSON.stringify(o)}))`));
  assert.deepEqual(say([{n: 'Tests', s: 'err'}], {gate: true}), {say: 'Tests : en panne.', tag: ['En panne', 'err']});
  assert.deepEqual(say([], {gate: true}), {say: "Je t'attends.", tag: ["T'attend", 'wait']});
  assert.equal(say([{n: 'Règles', s: 'bloq'}, {n: 'Tests', s: 'bloq'}], {back: true}).say, 'Règles, Tests bloquent : je corrige.');
  assert.deepEqual(say([{n: 'Cause', d: 'cherche la cause', s: 'run'}], {}), {say: 'Cherche la cause', tag: ['Cause', 'meet']});
  assert.equal(say([{n: 'Règles', s: 'run'}, {n: 'Tests', s: 'run'}], {say: 'travaille'}).say, '2 postes au travail');
  assert.equal(say([], {}).say, 'Au travail');
});
