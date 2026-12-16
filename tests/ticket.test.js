// Fiche d'un ticket (62-ticket.js) : les boutons de lancement selon son statut et ses PR, liés à la ligne du dataset
// actions (clé du ticket, n° de PR), le gel des mises en prod, et la lecture du dataset.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');
const fs = require('node:fs');
const path = require('node:path');

const page = load();
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));
const at = (d, hm) => Date.parse(`2026-10-${d}T${hm}:00+02:00`);

// boutons proposés pour un ticket : [action, liaison, grisé ?]
function buttons(key, {acts = true, now = at('07', '11:00'), comment = false} = {}) {
  return J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection, dn = Date.now;
    launchBlock = (box, o) => { calls.push([o.action, o.bind, !!o.off]); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }});
    Date.now = () => ${now};
    TEAM = {people: [{name: 'Pam', tickets: [
        {key: 'DM-1', cat: 'todo', status: 'À faire', summary: 'a'}, {key: 'DM-2', cat: 'review', status: 'To Review', summary: 'b'},
        {key: 'DM-3', cat: 'deploy', status: 'To Deploy', summary: 'c'}, {key: 'DM-4', cat: 'doing', status: 'En cours', summary: 'd'}],
      prs: [{n: 12, title: 'DM-2 b', review: 'pending', keys: ['DM-2']}, {n: 13, title: 'DM-4 d', review: 'changes', keys: ['DM-4']},
            {n: 14, title: 'DM-4 brouillon', draft: true, review: 'pending', keys: ['DM-4']}]}],
      unassigned: [], other_prs: []};
    ACTS = ${acts ? `{tickets: ['DM-1', 'DM-2', 'DM-3', 'DM-4'].map(key => ({key})), prs: [{n: '12'}, {n: '13'}, {n: '14'}]}` : 'null'};
    try { renderTicket({appendChild() {}, insertAdjacentHTML() {}}, ${JSON.stringify(key)}); } finally { launchBlock = lb; foldSection = fs; Date.now = dn; }
    return calls;
  })()`).filter(c => comment || c[0] !== 'bureau-comment');
}

test('à faire, sans PR : Implémenter, lié à la clé du ticket ; Mettre en prod grisé jusqu\'à To Deploy (#86)', () => {
  assert.deepEqual(buttons('DM-1'), [['bureau-impl', {key: 'DM-1'}, false], ['bureau-mep', {key: 'DM-1'}, true]]);
});

const ID = n => ({id: 'dunder-mifflin/site-web#' + n}); // identité d'une PR du dépôt principal (#56)
test('en revue avec une PR en attente : Faire relire, lié au dépôt et au n° de PR', () => {
  assert.deepEqual(buttons('DM-2'), [['bureau-review', ID(12), false], ['bureau-mep', {key: 'DM-2'}, true]]);
});

test('changements demandés : Corriger et Faire relire ; un brouillon a aussi les siens ; une PR ouverte retire Implémenter', () => {
  assert.deepEqual(buttons('DM-4'), [['bureau-fix', ID(13), false], ['bureau-review', ID(13), false], ['bureau-review', ID(14), false],
    ['bureau-mep', {key: 'DM-4'}, true]]);
});

test('à déployer : Mettre en prod, grisé pendant le gel (vendredi)', () => {
  assert.deepEqual(buttons('DM-3'), [['bureau-mep', {key: 'DM-3'}, false]]); // mercredi
  assert.deepEqual(buttons('DM-3', {now: at('09', '11:00')}), [['bureau-mep', {key: 'DM-3'}, true]]); // vendredi
});

test('sans dataset actions, aucun bouton (il arrive au prochain passage du cron équipe)', () => {
  assert.deepEqual(buttons('DM-1', {acts: false}), []);
});

test('dataset actions : objet ou texte JSON ; absent ou cassé = null', () => {
  const ok = {tickets: [{key: 'DM-1'}], prs: []};
  assert.deepEqual(J(`readActs({datasets: {actions: {current: ${JSON.stringify(ok)}}}})`), ok);
  assert.deepEqual(J(`readActs({datasets: {actions: {current: ${JSON.stringify(JSON.stringify(ok))}}}})`), ok);
  assert.equal(J('readActs({datasets: {}})'), null);
  assert.equal(J('readActs({datasets: {actions: {current: "{cassé"}}})'), null);
});

test('liaisons envoyées à Kronn : le nom de chaque variable liée (pas le champ de recherche), avec la valeur de la ligne', () => {
  // Kronn refuse une clé qui n'est pas le nom d'une valeur liée (« unknown dynamic action binding `key` »)
  assert.deepEqual(J(`bindsFor('bureau-impl', {key: 'DM-1'})`), {jira_ticket_key: 'DM-1'});
  assert.deepEqual(J(`bindsFor('bureau-mep', {key: 'DM-3'})`), {jira_ticket_key: 'DM-3', pr_number: 'DM-3'});
  assert.deepEqual(J(`bindsFor('bureau-review', {id: 'a/b#12'})`), {repo: 'a/b#12', pr: 'a/b#12'});
  assert.deepEqual(J(`bindsFor('bureau-fix', {id: 'a/b#13'})`), {pr: 'a/b#13'}); // notes : saisie, pas liée ; repo : facultatif
  assert.equal(J(`bindsFor('bureau-impl', {n: '13'})`), null); // pas le bon champ : pas de bouton
});

test('Commenter : sur tout ticket du sprint, quel que soit son statut, en dernier ; la saisie se fait dans la carte Kronn', () => {
  for (const key of ['DM-1', 'DM-2', 'DM-3', 'DM-4']) assert.deepEqual(buttons(key, {comment: true}).at(-1), ['bureau-comment', {key}, false]);
  assert.deepEqual(buttons('DM-1', {comment: true, acts: false}), []);
  assert.deepEqual(J(`bindsFor('bureau-comment', {key: 'DM-2'})`), {jira_ticket_key: 'DM-2'}); // comment : saisi, pas lié
});

test('Réestimer (launch.estimate) : sur un ticket non terminé du sprint seulement, Story Points et raison saisis dans la carte', () => {
  const est = (key, cat) => J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection, a0 = ACTIONS.estimate;
    launchBlock = (box, o) => { calls.push([o.action, o.bind]); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }});
    ACTIONS.estimate = true;
    TEAM = {people: [{name: 'Pam', tickets: [{key: ${JSON.stringify(key)}, cat: ${JSON.stringify(cat)}, status: 's', summary: 'a'}], prs: []}],
      unassigned: [], other_prs: []};
    ACTS = {tickets: [{key: ${JSON.stringify(key)}}], prs: []};
    try { renderTicket({appendChild() {}, insertAdjacentHTML() {}}, ${JSON.stringify(key)}); } finally { launchBlock = lb; foldSection = fs; ACTIONS.estimate = a0; }
    return calls.filter(c => c[0] === 'bureau-estimate');
  })()`);
  for (const cat of ['todo', 'doing', 'review', 'test', 'deploy']) assert.deepEqual(est('DM-7', cat), [['bureau-estimate', {key: 'DM-7'}]], cat);
  assert.deepEqual(est('DM-8', 'done'), []); // déployé : rien à réestimer
});

test('Temps gagné IA (#79, modèle ai_time) : sur un ticket terminé seulement, grisé quand son label est déjà posé', () => {
  const ai = (key, cat, fb) => J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection, a0 = ACTIONS.ai_time;
    launchBlock = (box, o) => { calls.push([o.action, o.bind, o.off || null]); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }});
    ACTIONS.ai_time = true;
    TEAM = {people: [{name: 'Pam', tickets: [{key: ${JSON.stringify(key)}, cat: ${JSON.stringify(cat)}, status: 's', summary: 'a', ai_fb: ${fb}}], prs: []}],
      unassigned: [], other_prs: []};
    ACTS = {tickets: [{key: ${JSON.stringify(key)}}], prs: []};
    try { renderTicket({appendChild() {}, insertAdjacentHTML() {}}, ${JSON.stringify(key)}); } finally { launchBlock = lb; foldSection = fs; ACTIONS.ai_time = a0; }
    return calls.filter(c => c[0] === 'bureau-aitime');
  })()`);
  assert.deepEqual(ai('DM-7', 'done', false), [['bureau-aitime', {key: 'DM-7'}, null]]);
  assert.match(ai('DM-7', 'done', true)[0][2], /Déjà posté/);
  for (const cat of ['todo', 'doing', 'review', 'test', 'deploy']) assert.deepEqual(ai('DM-7', cat, false), [], cat);
  assert.deepEqual(J(`bindsFor('bureau-aitime', {key: 'DM-7'})`), {ticket: 'DM-7'}); // variable « ticket » du modèle
});

// ---------- #56 : PR de plusieurs dépôts, identifiées par « owner/dépôt#n » ----------
// deux #16 : front_web (dépôt principal du test, dunder-mifflin/site-web) et front_api ; boutons de la fiche d'une PR
const TWO16 = `TEAM = {people: [{id: 'acc-p', name: 'Pam', tickets: [{key: 'DM-5', cat: 'review', status: 'To Review', summary: 'e'}],
    prs: [{n: 16, repo: 'dunder-mifflin/site-web', title: 'DM-9 web', review: 'approved', keys: ['DM-9']},
          {n: 16, repo: 'dunder-mifflin/front_api', title: 'DM-5 api', review: 'changes', keys: ['DM-5']}]}],
  unassigned: [], other_prs: []};
  ACTS = {tickets: [{key: 'DM-5'}], prs: [{id: 'dunder-mifflin/site-web#16', n: '16', repo: 'dunder-mifflin/site-web'},
    {id: 'dunder-mifflin/front_api#16', n: '16', repo: 'dunder-mifflin/front_api'}]};`;
function prButtons(id, {fixAnyRepo = false, acts = true} = {}) {
  return J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection, f0 = CFG.fix_any_repo;
    launchBlock = (box, o) => { calls.push([o.action, o.bind, o.verb]); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }});
    CFG.fix_any_repo = ${fixAnyRepo};
    ${TWO16}
    ${acts ? '' : 'ACTS = null;'}
    try { renderPr({appendChild() {}, insertAdjacentHTML() {}}, ${JSON.stringify(id)}); } finally { launchBlock = lb; foldSection = fs; CFG.fix_any_repo = f0; }
    return calls;
  })()`);
}

test('#56 fiche d\'une PR d\'un autre dépôt : Faire relire lié à « owner/dépôt#n », nommée « front_api#16 »', () => {
  assert.deepEqual(prButtons('dunder-mifflin/front_api#16'),
    [['bureau-review', {id: 'dunder-mifflin/front_api#16'}, 'relit la PR']]); // Corriger : workflow sans repo
  assert.deepEqual(prButtons('dunder-mifflin/front_api#16', {fixAnyRepo: true}).map(c => c[0]), ['bureau-fix', 'bureau-review']);
  assert.deepEqual(prButtons('dunder-mifflin/front_api#16', {acts: false}), []); // dataset actions pas encore là
});

test('#56 deux #16 de deux dépôts ne se confondent pas : la PR du dépôt principal est approuvée, rien à lancer', () => {
  assert.deepEqual(prButtons('dunder-mifflin/site-web#16'), []);
  const info = id => J(`(() => { ${TWO16} const x = prInfo(${JSON.stringify(id)}); return {title: x.pr && x.pr.title, h: prNum({repo: x.repo, n: x.n})}; })()`);
  assert.deepEqual(info('dunder-mifflin/front_api#16'), {title: 'DM-5 api', h: 'front_api#16'});
  assert.deepEqual(info('dunder-mifflin/site-web#16'), {title: 'DM-9 web', h: '#16'});
});

test('#56 fiche du ticket : sa PR d\'un autre dépôt, ses boutons liés au bon dépôt ; liaison Kronn = repo et pr relus par id', () => {
  const calls = J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection;
    launchBlock = (box, o) => { calls.push([o.action, o.bind]); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }});
    ${TWO16}
    try { renderTicket({appendChild() {}, insertAdjacentHTML() {}}, 'DM-5'); } finally { launchBlock = lb; foldSection = fs; }
    return calls.filter(c => c[0] === 'bureau-review' || c[0] === 'bureau-fix');
  })()`);
  assert.deepEqual(calls, [['bureau-review', {id: 'dunder-mifflin/front_api#16'}]]);
  assert.deepEqual(J(`bindsFor('bureau-review', {id: 'dunder-mifflin/front_api#16'})`),
    {repo: 'dunder-mifflin/front_api#16', pr: 'dunder-mifflin/front_api#16'}); // Kronn : prs.find(id).repo, prs.find(id).n
  assert.deepEqual(J(`[prId({n: 3}), prId({n: 3, repo: 'a/b'}), prNum({n: 3, repo: 'dunder-mifflin/site-web'}), prNum({n: 3, repo: 'a/b'})]`),
    ['dunder-mifflin/site-web#3', 'a/b#3', '#3', 'b#3']);
});

test('« 🚀 Mise en prod » d\'une PR (#58) : dépôt de mep_repos, pas un brouillon, gelée le vendredi', () => {
  run("var MR0 = CFG.mep_repos, MA0 = ACTIONS.mep_pr; CFG.mep_repos = ['dunder-mifflin/site-web']; ACTIONS.mep_pr = true;");
  try {
    // #86 : le ticket DM-2 est To Review : grisé avec la raison, et pas de second « Mettre en prod » grisé côté ticket
    assert.deepEqual(buttons('DM-2'), [['bureau-review', ID(12), false], ['bureau-meppr', ID(12), true]]);
    // changements demandés (#13) : proposée quand même (levés pendant la gate de la CI) ; brouillon (#14) : pas de MEP
    assert.deepEqual(buttons('DM-4').filter(b => b[0] === 'bureau-meppr'), [['bureau-meppr', ID(13), true]]);
    run("CFG.mep_repos = ['dunder-mifflin/intranet'];");
    assert.ok(!buttons('DM-2').some(b => b[0] === 'bureau-meppr'), 'dépôt sans réglages de MEP');
  } finally { run('CFG.mep_repos = MR0; ACTIONS.mep_pr = MA0;'); }
});

// ---------- #86 : quel agent fait quoi, l'action conseillée, la chaîne du ticket, la mise en prod réservée à To Deploy ----------
const WITH = (code, body) => J(`(() => { const c0 = chars.slice(), a0 = CFG.action_wf, ac0 = {...ACTIONS};
  chars.push({key: 'nate', name: 'Nate', wf: ['aaaa1111'], runs: []}, {key: 'mose', name: 'Mose', wf: ['bbbb2222'], runs: []},
             {key: 'darryl', name: 'Darryl', wf: ['cccc3333'], runs: []}, {key: 'ryan', name: 'Ryan', wf: ['dddd4444'], runs: []});
  CFG.action_wf = {fix_pr: 'aaaa1111', review: 'bbbb2222', mep_pr: 'cccc3333', impl: 'dddd4444', rebase: 'eeee5555'};
  Object.assign(ACTIONS, {impl: true, review: true, fix_pr: true, rebase: true, mep_pr: true, mep: false});
  try { ${code}; return (${body}); } finally { chars.length = 0; chars.push(...c0); CFG.action_wf = a0; Object.assign(ACTIONS, ac0); } })()`);

test('#86 agent de chaque action : celui dont agents[].wf contient le workflow, jamais celui d\'un autre bouton ni un intérimaire ; Commenter : toi', () => {
  assert.deepEqual(WITH('', `['bureau-fixpr', 'bureau-review', 'bureau-meppr', 'bureau-impl', 'bureau-rebase'].map(a => (actAgent(a) || {}).name)`),
    ['Nate', 'Mose', 'Darryl', 'Ryan', null]); // rebase sans agent : l'hologramme, plus celui de « Corriger »
  assert.equal(WITH(`chars.push({key: 'temp_eeee5555', name: 'Intérimaire 1', wf: ['eeee5555'], temp: true, runs: []})`, `actAgent('bureau-rebase')`), null);
  assert.equal(WITH(`chars.push({key: 'jim', name: 'Jim', wf: ['eeee5555'], runs: []})`, `actAgent('bureau-rebase').name`), 'Jim');
  assert.equal(WITH('', `actAgent('bureau-comment') === chars.find(c => c.boss)`), true);
  assert.equal(WITH('CFG.action_wf = {}', `actAgent('bureau-review')`), null); // sans agent : l'hologramme du Bureau
});

test('#86 action conseillée : conflit, puis fils, puis retard, puis relecture ; à déployer : la mise en prod ; sans PR : implémenter', () => {
  const nx = (x, prs) => WITH('', `tkNext(${JSON.stringify(x)}, ${JSON.stringify(prs)})`);
  const pr = o => ({n: 7, repo: 'dunder-mifflin/site-web', review: 'pending', ...o});
  const id = 'dunder-mifflin/site-web#7';
  assert.deepEqual(nx({cat: 'review'}, [pr({conflict: true, threads: 3})]), {action: 'bureau-rebase', id});
  assert.deepEqual(nx({cat: 'review'}, [pr({threads: 3, behind: 2})]), {action: 'bureau-fixpr', id});
  assert.deepEqual(nx({cat: 'review'}, [pr({behind: 2})]), {action: 'bureau-rebase', id});
  assert.deepEqual(nx({cat: 'review'}, [pr({behind: 0})]), {action: 'bureau-review', id});
  assert.deepEqual(nx({cat: 'deploy'}, [pr({review: 'approved'})]), {action: 'bureau-meppr', id});
  assert.deepEqual(nx({cat: 'todo'}, []), {action: 'bureau-impl'});
  assert.equal(nx({cat: 'review'}, [pr({review: 'approved', behind: 0})]), null);
});

test('#86 chaîne du ticket : implémente › corrige › relit › met en prod, avec l\'agent et l\'état de chaque étape', () => {
  const ch = (x, prs) => WITH('', `tkChain(${JSON.stringify(x)}, ${JSON.stringify(prs)}).map(s => [s.who && s.who.name, s.verb, s.state])`);
  assert.deepEqual(ch({cat: 'review'}, [{n: 1, review: 'pending'}]),
    [['Ryan', 'implémente', 'done'], ['Nate', 'corrige', 'done'], ['Mose', 'relit', 'cur'], ['Darryl', 'met en prod', 'later']]);
  assert.deepEqual(ch({cat: 'review'}, [{n: 1, review: 'changes'}]).map(s => s[2]), ['done', 'cur', 'later', 'later']);
  assert.deepEqual(ch({cat: 'deploy'}, []).map(s => s[2]), ['done', 'done', 'done', 'cur']);
  assert.deepEqual(ch({cat: 'test'}, []).map(s => s[2]), ['done', 'done', 'done', 'later']);
  assert.deepEqual(ch({cat: 'todo'}, []).map(s => s[2]), ['cur', 'later', 'later', 'later']);
  assert.deepEqual(WITH("Object.assign(ACTIONS, {impl: false, fix_pr: false, fix: false, mep_pr: false})", `tkChain({cat: 'review'}, [])`), []); // une seule étape : pas de bandeau
});

test('#86 agent déjà dessus : son run en cours sur ce ticket ou cette PR grise le bouton, avec l\'heure', () => {
  const busy = bind => WITH(`chars.find(c => c.key === 'mose').runs.push({status: 'Running', _s: T - 600e3, vars: {'current_task.number': '7', 'current_task.repo': CFG.github_repo}},
      {status: 'Success', _s: T - 900e3, vars: {jira_ticket_key: 'DM-2'}})`, `!!agentBusy(chars.find(c => c.key === 'mose'), ${JSON.stringify(bind)})`);
  assert.equal(busy({id: J('CFG.github_repo') + '#7'}), true);
  assert.equal(busy({id: J('CFG.github_repo') + '#8'}), false);
  assert.equal(busy({key: 'DM-2'}), false); // fini : plus dessus
});

test('run de mise en prod aux variables reconstituées par les relevés (_vars.py : ticket, PR, dépôt) : sur la fiche du ticket et de sa PR', () => {
  // la forme exacte que publient office_snapshot.py et live_snapshot.py depuis le cache de mep.py (Kronn ne rend plus les variables)
  const v = `{jira_ticket_key: 'DM-3', pr: '31', repo: CFG.github_repo, project: CFG.github_repo}`;
  const got = WITH(`CFG.action_wf.mep = CFG.mep_workflow; ACTIONS.mep = true; const d = chars.find(c => c.key === 'darryl'); d.wf.push(CFG.mep_workflow);
      d.runs.push({wf: CFG.mep_workflow + '-x', status: 'Running', _s: T - 600e3, vars: ${v}})`,
    `[actAgent('bureau-mep').name, agentBusy(actAgent('bureau-mep'), {key: 'DM-3'})._s === T - 600e3,
      !!agentBusy(actAgent('bureau-meppr'), {id: CFG.github_repo + '#31'}), !!agentBusy(actAgent('bureau-mep'), {key: 'DM-4'}),
      runRef({vars: ${v}})]`);
  assert.deepEqual(got.slice(0, 4), ['Darryl', true, true, false]); // « Darryl est dessus depuis … » sur DM-3 et sa PR #31, pas ailleurs
  assert.deepEqual([got[4].key, got[4].pr, got[4].repo], ['DM-3', '31', null]); // dépôt de l'équipe : pas « autre dépôt »
  // sans variable (Kronn 0.15+, aucune source fiable) : le run n'est rattaché à rien, comme avant le correctif
  assert.equal(WITH('', `runRef({vars: {}})`), null);
});

test('#86 « Mise en prod » d\'une PR : seulement si un de ses tickets est To Deploy ; sinon grisé avec la raison ; sans ticket, grisé aussi', () => {
  const mep = (cat, keys) => WITH(`CFG.mep_repos = [CFG.github_repo]; ACTS = {tickets: [{key: 'DM-9'}], prs: [{id: CFG.github_repo + '#7', n: '7'}]};
      TEAM = {people: [{name: 'Pam', tickets: [{key: 'DM-9', cat: ${JSON.stringify(cat)}, status: ${JSON.stringify(cat === 'deploy' ? 'To Deploy' : 'To Review')}, summary: 'x'}], prs: []}], unassigned: [], other_prs: []}`,
    `(() => { const calls = [], lb = launchBlock; launchBlock = (box, o) => calls.push([o.action, o.off || null]);
      try { prLaunch({appendChild() {}}, {n: 7, repo: CFG.github_repo, review: 'approved', keys: ${JSON.stringify(keys)}}); } finally { launchBlock = lb; }
      return calls.filter(c => c[0] === 'bureau-meppr'); })()`);
  assert.deepEqual(mep('deploy', ['DM-9']).map(c => c[1] === null || /Gel/.test(c[1])), [true]); // prêt (grisé seulement les jours de gel)
  assert.deepEqual(mep('review', ['DM-9']), [['bureau-meppr', 'Quand le ticket sera en To Deploy (aujourd\'hui : To Review)']]);
  assert.match(mep('review', [])[0][1], /^Pas de ticket Jira : pas de mise en prod sans ticket en To Deploy$/);
});

test('« Mise en prod » d\'une PR en changements demandés, ticket To Deploy : proposée, active, la sous-ligne renvoie à la gate de la CI', () => {
  const got = WITH(`CFG.mep_repos = [CFG.github_repo]; ACTS = {tickets: [{key: 'DM-9'}], prs: [{id: CFG.github_repo + '#7', n: '7'}]};
      TEAM = {people: [{name: 'Pam', tickets: [{key: 'DM-9', cat: 'deploy', status: 'To Deploy', summary: 'x'}], prs: []}], unassigned: [], other_prs: []}`,
    `(() => { const calls = [], lb = launchBlock, sc = stageClosed; launchBlock = (box, o) => calls.push([o.action, o.off || null, o.sub]);
      stageClosed = () => false;
      try { prLaunch({appendChild() {}}, {n: 7, repo: CFG.github_repo, review: 'changes', keys: ['DM-9']}); } finally { launchBlock = lb; stageClosed = sc; }
      return calls.filter(c => c[0] === 'bureau-meppr'); })()`);
  assert.equal(got.length, 1);
  assert.equal(got[0][1], null, 'cliquable');
  assert.match(got[0][2], /^Changements demandés : .*gate de la CI/);
});

test('fiche d\'un ticket To Deploy avec sa PR à mettre en prod : un seul bouton de mise en prod, celui de la PR', () => {
  const mep = (prs, binds = true) => J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection, sc = stageClosed, c0 = CFG.mep_repos, a0 = ACTIONS.mep_pr, b0 = ACTION_BINDS['bureau-meppr'];
    launchBlock = (box, o) => { if (bindsFor(o.action, o.bind)) calls.push(o.action); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }}); stageClosed = () => false;
    CFG.mep_repos = ['dunder-mifflin/site-web']; ACTIONS.mep_pr = true; ACTION_BINDS['bureau-meppr'] = ${binds ? "{pr_id: 'id'}" : 'undefined'};
    TEAM = {people: [{name: 'Pam', tickets: [{key: 'DM-3', cat: 'deploy', status: 'To Deploy', summary: 'c'}], prs: ${JSON.stringify(prs)}}],
      unassigned: [], other_prs: []};
    ACTS = {tickets: [{key: 'DM-3'}], prs: ${JSON.stringify(prs)}.map(p => ({n: String(p.n)}))};
    try { renderTicket({appendChild() {}, insertAdjacentHTML() {}}, 'DM-3'); }
    finally { launchBlock = lb; foldSection = fs; stageClosed = sc; CFG.mep_repos = c0; ACTIONS.mep_pr = a0; ACTION_BINDS['bureau-meppr'] = b0; }
    return calls.filter(a => /^bureau-mep/.test(a));
  })()`);
  const pr = {n: 15, title: 'DM-3 c', review: 'approved', keys: ['DM-3']};
  assert.deepEqual(mep([pr]), ['bureau-meppr'], 'avec sa PR : celui de la PR seulement');
  assert.deepEqual(mep([{...pr, review: 'changes'}]), ['bureau-meppr'], 'changements demandés : pareil');
  assert.deepEqual(mep([{...pr, draft: true}]), ['bureau-mep'], 'PR en brouillon : le bouton du ticket');
  assert.deepEqual(mep([]), ['bureau-mep'], 'sans PR : le bouton du ticket');
  assert.deepEqual(mep([pr], false), ['bureau-mep'], 'mise en prod de PR non branchée : le bouton du ticket');
});

test('fiche du ticket, « Ses PR ouvertes » : un bandeau, une carte par PR (n°, ↗ GitHub, état penché, titre sans « feat: » ni la clé, marques en étiquettes)', () => {
  const html = J(`(() => {
    let h = ''; const lb = launchBlock, ce = document.createElement;
    document.createElement = () => ({children: [], style: {}, dataset: {}, setAttribute() {}, appendChild(e) { this.children.push(e); }});
    launchBlock = () => {};
    TEAM = {people: [{name: 'Pam', tickets: [{key: 'DM-7', cat: 'review', status: 'To Review', summary: 'z'}],
      prs: [{n: 21, title: 'feat: DM-7 [Panier] Europe and European Union themes in the apps', review: 'changes', keys: ['DM-7'], threads: 5, behind: 3, conflict: true}]}],
      unassigned: [], other_prs: []};
    ACTS = null;
    try { renderTicket({appendChild() {}, insertAdjacentHTML(_, x) { h += x; }}, 'DM-7'); } finally { launchBlock = lb; document.createElement = ce; }
    return h;
  })()`);
  assert.match(html, /<div class="ap-band"><span>Ses PR ouvertes<\/span><b>1<\/b><\/div>/);
  assert.match(html, /<div class="ap-card pr-card"><span class="sctag" style="background:var\(--err\)">changements demandés<\/span>/);
  assert.match(html, /<a class="ap-k" href="#" data-pr="[^"]*#21" title="Fiche de la PR">#21<\/a><span class="ap-c">Panier<\/span><a class="ap-k pr-gh" /);
  assert.match(html, /<div class="tk-ht">Europe and European Union themes in the apps<\/div>/);
  assert.match(html, /<div class="pr-m">.*⛔ conflit.*3 de retard.*💬 5 fils.*<\/div>/);
});

test('fiche du ticket : ◀ / ▶ hors police pixel automatique, style fixe ; la remarque de ▶ Deployed dans son bouton', () => {
  assert.match(J('PX_SKIP'), /\.mv button/);
  const css = fs.readFileSync(path.join(__dirname, '..', 'page', 'src', 'styles.css'), 'utf8');
  assert.match(css, /\.mv-col\{display:inline-flex;align-items:center;gap:6px;font:400 11px\/1\.3 'BureauLabel'/);
  assert.match(css, /\.mv small i\{display:block/);
  assert.doesNotMatch(J('moveBlock.toString()'), /mv-done/);
  assert.equal(J('MV_WHY["deploy>done"]'), 'à la main');
});

test('env de branche : bouton sur les PR des dépôts de launch.env, brouillons compris ; ailleurs, rien', () => {
  const envCalls = (id, {draft = false, on = true} = {}) => J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection, a0 = ACTIONS.env, r0 = CFG.env_repos;
    launchBlock = (box, o) => { calls.push([o.action, o.bind, o.label, !!o.off]); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }});
    ACTIONS.env = ${on}; CFG.env_repos = ['dunder-mifflin/front_api'];
    ${TWO16}
    TEAM.people[0].prs[1].draft = ${draft};
    try { renderPr({appendChild() {}, insertAdjacentHTML() {}}, ${JSON.stringify(id)}); } finally { launchBlock = lb; foldSection = fs; ACTIONS.env = a0; CFG.env_repos = r0; }
    return calls.filter(c => c[0] === 'bureau-env');
  })()`);
  assert.deepEqual(envCalls('dunder-mifflin/front_api#16'), [['bureau-env', {id: 'dunder-mifflin/front_api#16'}, "🌿 Générer l'env de branche", false]]);
  assert.equal(envCalls('dunder-mifflin/front_api#16', {draft: true}).length, 1); // un brouillon aussi, jamais grisé
  assert.deepEqual(envCalls('dunder-mifflin/site-web#16'), []); // dépôt sans env de branche
  assert.deepEqual(envCalls('dunder-mifflin/front_api#16', {on: false}), []); // pas de launch.env
});

test('boutons libres (lot 7 des habillages) : sur la fiche d\'un ticket et sur celle d\'une PR, liés à la fiche', () => {
  const calls = J(`(() => {
    const calls = [], lb = launchBlock, fs = foldSection, c0 = CFG.boutons;
    launchBlock = (box, o) => { calls.push([o.action, o.bind, o.label]); box.childElementCount++; };
    foldSection = () => ({childElementCount: 0, appendChild() { this.childElementCount++; }});
    CFG.boutons = [{id: 'recette', label: '🧪 Recette', fiche: 'ticket', wf: 'recette'}, {id: 'desc', label: '📝 Description', fiche: 'pr', wf: 'pr-description'}];
    TEAM = {people: [{name: 'Pam', tickets: [{key: 'DM-9', cat: 'test', status: 's', summary: 'a'}], prs: []}], unassigned: [], other_prs: []};
    ACTS = {tickets: [{key: 'DM-9'}], prs: [{id: 'dunder-mifflin/site-web#12', repo: 'dunder-mifflin/site-web', n: 12}]};
    try {
      renderTicket({appendChild() {}, insertAdjacentHTML() {}}, 'DM-9');
      const box = {childElementCount: 0, appendChild() { this.childElementCount++; }};
      prLaunch(box, {repo: 'dunder-mifflin/site-web', n: 12, number: 12});
    } finally { launchBlock = lb; foldSection = fs; CFG.boutons = c0; }
    return calls.filter(c => c[0].startsWith('bureau-libre-'));
  })()`);
  assert.deepEqual(calls, [['bureau-libre-recette', {key: 'DM-9'}, '🧪 Recette'], ['bureau-libre-desc', {id: 'dunder-mifflin/site-web#12'}, '📝 Description']]);
  assert.equal(J(`actKey('bureau-libre-recette')`), 'libre-recette'); // l'agent qui le porte : CFG.action_wf['libre-recette']
});

test('Mur Kanban façon appli : fiche d\'une PR en carte, son ticket et ses agents en lignes, « Conseillé » penché, cartes des colonnes cadrées', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'page', 'src', '62-ticket.js'), 'utf8');
  assert.match(src, /head\.className='ap-card tk-headc pr-headc'/);
  assert.match(src, /<div class="ap-band"><span>Son ticket<\/span>/);
  assert.match(src, /<div class="ap-band"><span>Les agents dessus aujourd'hui<\/span>/);
  assert.match(src, /<span class="sctag la-next"[^>]*>Conseillé<\/span>/);
  assert.doesNotMatch(src, /foldSection\(side,'pr-tk'|foldSection\(side,'pr-runs'|la-tag/);
  const css = fs.readFileSync(path.join(__dirname, '..', 'page', 'src', 'styles.css'), 'utf8');
  assert.match(css, /\.kbw-c\{position:relative;border:2px solid #000;border-left:6px solid var\(--c\);box-shadow:2px 2px 0 #000/);
  assert.match(css, /\.relaunch\.la\{position:relative;border:3px solid #000;box-shadow:3px 3px 0 #000/);
  assert.match(css, /\.kmodal \.la-next\{display:none\}/);
});
