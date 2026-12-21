// Angela (49-angela.js) : le récap Temps passé IA incarné au RDC. À la gate de son run, elle va au bureau du boss (zone
// gate), son registre posé, sa bulle « ⏱ N pts à valider » ; deux entrées du fil (récap prêt, posté) ; sa scène dans la
// galerie du RDC, sa loupe ; sa fiche sans le programme générique (le sien, avec ▶ Lancer).
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load({layout: 'darkmode'});
const run = page.run;
const J = code => JSON.parse(run('JSON.stringify(' + code + ')'));
const iso = h => `new Date(DAY0+${h}*36e5).toISOString()`;
// Angela installée : son workflow (CFG.tempsia_wf) dans ses wf, un run du jour à sa gate tri, puis posté
function install(status = 'WaitingApproval') {
  run(`CFG.tempsia_wf='a11ce0de';{const a=chars.find(c=>c.key==='angela');a.wf=['a11ce0de'];
    a.runs=[{wf:'a11ce0de-0000',wf_name:'Le Bureau · temps passé IA',run:'r-angela',status:'${status}',start:${iso(15)},end:${status === 'Success' ? iso(15.5) : 'null'},
      steps:[{n:'cible',s:'Success',at:${iso(15)}},{n:'archiviste',s:'Success',at:${iso(15.02)}},{n:'tri',s:'${status === 'Success' ? 'Success' : 'WaitingApproval'}',at:${iso(15.1)}}
      ${status === 'Success' ? `,{n:'poste',s:'Success',at:${iso(15.45)}}` : ''}],_s:DAY0+15*36e5,_ve:${status === 'Success' ? 'DAY0+15.6*36e5' : 'Infinity'}}];}
    TI={run:'r-angela',statut:'${status === 'Success' ? 'poste' : 'tri'}',sprint:'42',ticket:{key:'DM-8240',summary:'',url:''},minutes:600,points_proposes:13,points:13,
      lignes:[{id:'L1',garder:true,minutes:300},{id:'L2',garder:true,minutes:300},{id:'L3',garder:false,minutes:15}]};SCENE_DEMO=null;`);
}

test('Angela : reconnue par son workflow (CFG.tempsia_wf), pas sans', () => {
  run("CFG.tempsia_wf='';");
  assert.equal(J("angelaIs(chars.find(c=>c.key==='angela'))"), false);
  install();
  assert.equal(J("angelaIs(chars.find(c=>c.key==='angela'))"), true);
  assert.equal(J('angelaChar().key'), 'angela');
});

test('à sa gate : au bureau du boss, le registre posé, les points en bulle', () => {
  install();
  const s = J("angelaState(chars.find(c=>c.key==='angela'),{st:'gate',zone:'gate',label:'Attend ta validation',bubble:'✋',run:chars.find(c=>c.key==='angela').runs[0]},DAY0+15.2*36e5)");
  assert.equal(s.zone, 'gate');
  assert.equal(s.bubble, '⏱ 13 pts à valider');
  assert.deepEqual(s.angela, {reg: true});
  assert.match(s.label, /sprint 42 attend ta validation \(2 lignes, ~10 h\)/);
  const other = J("angelaState(chars.find(c=>c.key==='angela'),{st:'idle',label:'x'},DAY0+15.2*36e5)");
  assert.equal(other.angela, undefined, 'hors de sa gate : rien de changé');
});

test('le fil : le récap prêt (gate tri), puis posté (run réussi)', () => {
  install();
  let ev = J('angelaFeedEvents(DAY0+15.3*36e5).map(e=>e.txt)');
  assert.equal(ev.length, 1);
  assert.match(ev[0], /a préparé le récap du sprint 42 \(3 lignes, ~10 h\)/);
  install('Success');
  ev = J('angelaFeedEvents(DAY0+16*36e5).map(e=>e.txt)');
  assert.equal(ev.length, 2);
  assert.ok(ev.some(t => /posté dans DM-8240 · 13 pts/.test(t)));
});

test('la galerie du RDC a « Le registre », la scène met Angela à sa gate ; la loupe la voit', () => {
  install();
  const g = J("galleryScenes().filter(x=>x.n==='Le registre').map(x=>x.c.key)");
  assert.deepEqual(g, ['angela']);
  run("SCENE_DEMO={flag:'angela',angela:'angela',s:T-1000,e:T+36e5};");
  try {
    const s = J("angelaState(chars.find(c=>c.key==='angela'),{st:'off'},T)");
    assert.equal(s.zone, 'gate');
    assert.equal(s.bubble, '⏱ 13 pts à valider');
    run("chars.find(c=>c.key==='angela')._st=angelaState(chars.find(c=>c.key==='angela'),{st:'off'},T);");
    assert.equal(J("loupeKind(chars.find(c=>c.key==='angela'))"), 'angela');
  } finally { run('SCENE_DEMO=null;'); }
});

test('sans Angela installée, la scène joue le personnage de casting « angela » (démo)', () => {
  run("CFG.tempsia_wf='';");
  assert.equal(J("angelaScene()&&angelaScene().key"), 'angela');
});

test('sa fiche : ▶ Lancer en carte de l\'appli, l\'étiquette « Prêt » en coin', () => {
  install();
  run(`var ANG_EL = [];
    var mkEl = t => { const e = {tag: t, style: {}, className: '', kids: [], attrs: {}, innerHTML: '', textContent: '',
      appendChild(x) { this.kids.push(x); return x; }, prepend(x) { this.kids.unshift(x); }, append(...xs) { this.kids.push(...xs); },
      setAttribute(k, v) { this.attrs[k] = v; }, querySelector() { return null; }}; ANG_EL.push(e); return e; };
    document.createElement = mkEl;
    ACTIONS.relaunch = true; RELAUNCH = [{wf: 'a11ce0de-0000', name: 'Le Bureau · temps passé IA', bureau: 'temps_ia', params: ''}];
    relaunchBtn = () => {};
    angelaBlock(mkEl('div'), chars.find(c => c.key === 'angela'));`);
  const host = J("(ANG_EL.find(e => /relaunch/.test(e.className)) || {}).className");
  assert.equal(host, 'relaunch rl-card');
  assert.deepEqual(J("(() => { const h = ANG_EL.find(e => /relaunch/.test(e.className)); const s = h.kids[0]; return [s.className, s.textContent]; })()"), ['sctag', 'Prêt']);
});
