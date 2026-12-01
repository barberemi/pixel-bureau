// Lot 4 : diagnostic du panneau Fraîcheur, confort (mobile, accueil, nuit, hologrammes, filtre) et perf.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {load} = require('./helpers/page.js');

const page = load();
const run = page.run;

test('Fraîcheur : cron du Bureau en échec, erreurs GitHub, Jira muet, nettoyage', () => {
  run(`OFFICE={generated_at:'2026-10-04T08:00:00Z',runs:[],discussions:[],
    bureau_failed:{team:{at:'2026-10-04T07:50:00Z',step:'jira_team',err:'401 <Unauthorized>'}},
    purge:{at:'2026-10-04T05:01:00Z',deleted:3,errors:0}};
    TEAM_BASE={generated_at:'2026-10-04T07:40:00Z',sources:{jira:false,github:false,github_errors:['open : gh introuvable sur la machine']}};
    CFG.jira_site='https://acme.atlassian.net';`);
  const html = run('diagTxt()');
  assert.match(html, /Équipe \(Jira, GitHub\) : dernier passage en échec à 09:50 \(étape jira_team : 401 &lt;Unauthorized&gt;\)/);
  assert.match(html, /GitHub : open : gh introuvable sur la machine/);
  assert.doesNotMatch(html, /aucun ticket reçu/); // l'échec du cron équipe explique déjà l'absence de Jira
  assert.match(html, /3 supprimés à 07:01/);
  run(`OFFICE.bureau_failed={}; TEAM_BASE.sources={jira:false,github:true,github_errors:[]};`);
  assert.match(run('diagTxt()'), /Jira : aucun ticket reçu/);
  run(`OFFICE=null; TEAM_BASE=null;`);
  assert.equal(run('diagTxt()'), '');
});

test('Fraîcheur : avertissements des crons (#8), une ligne par avertissement avec sa source', () => {
  // datasets tels que Kronn les passe : en texte JSON (stdout d'une étape Exec) ou en objet
  const k = {datasets: {
    payroll: {current: JSON.stringify({generated_at: '2026-10-04T08:00:00Z', agents: [], warnings: ['tarif non mesuré, coûts non estimés (HTTP Error 500)']})},
    gates: {current: {gates: [], warnings: ['projets Kronn illisibles <b>', 'discussions du canard illisibles', 'questions en attente illisibles', 'quatrième', 'cinquième']}},
    office: {current: {runs: [], warnings: []}},
    team: {current: {warnings: ['PR open de acme/api illisibles : 404']}}, // #56 : un autre dépôt de PR illisible
  }};
  const w = JSON.parse(run(`JSON.stringify(readWarnings(${JSON.stringify(k)}))`));
  assert.deepEqual(Object.keys(w).sort(), ['gates', 'office', 'payroll', 'team']);
  assert.deepEqual(w.team, ['PR open de acme/api illisibles : 404']);
  assert.deepEqual(w.office, []);
  run(`OFFICE=null; TEAM_BASE=null; WARNINGS=readWarnings(${JSON.stringify(k)});`);
  const html = run('diagTxt()');
  assert.match(html, /<div class="diag warn">⚠ Fiche de paie : tarif non mesuré, coûts non estimés \(HTTP Error 500\)<\/div>/);
  assert.match(html, /⚠ Direct \(gates, canard\) : projets Kronn illisibles &lt;b&gt;/); // échappé
  assert.equal((html.match(/Direct \(gates, canard\)/g) || []).length, 4); // 3 au plus, puis le reste compté
  assert.match(html, /Direct \(gates, canard\) : 2 autres avertissements/);
  assert.match(html, /⚠ Équipe \(Jira, GitHub\) : PR open de acme\/api illisibles : 404/);
  // un nouveau passage sans avertissement efface ceux de sa source, les autres restent
  run(`WARNINGS={...WARNINGS,...readWarnings({datasets:{gates:{current:{gates:[],warnings:[]}}}})};`);
  assert.doesNotMatch(run('diagTxt()'), /Direct \(gates/);
  assert.match(run('diagTxt()'), /Fiche de paie/);
  run('WARNINGS={};');
  assert.equal(run('diagTxt()'), '');
});

test('Agents empilés : une zone pleine décale chaque surnuméraire, jamais deux sprites au même pixel', () => {
  const pos = JSON.parse(run(`(()=>{
    const taken=new Set(), out=[];
    const zone=Object.keys(SPOTS).find(z=>z!=='boss'&&SPOTS[z].length>0), n=SPOTS[zone].length+3;
    for(let i=0;i<n;i++){const s=pickSpot({key:'k'+i},zone,taken);taken.add(s.key);const p=spotPos(s);out.push(p.x+','+p.y);}
    return JSON.stringify(out);})()`));
  assert.equal(new Set(pos).size, pos.length);
});

test('Flânerie à graine fixe : même personnage, même jour, même suite de pauses', () => {
  const seq = () => JSON.parse(run(`(()=>{const c={key:'jim',person:false},out=[];
    for(let i=0;i<6;i++){c.idlePlan=null;out.push(wanderZone(c,i));}return JSON.stringify(out);})()`));
  const a = seq(), b = seq();
  assert.deepEqual(a, b);
  assert.ok(new Set(a).size > 1); // ce n'est pas toujours la même pause
});

test("tick en deux passes : l'état du boss ne dépend pas de l'ordre des personnages", () => {
  const boss = () => run(`(()=>{
    const g=chars.find(c=>!c.person&&!c.visitor&&!c.boss); const b=chars.find(c=>c.boss); if(!g||!b)return 'skip';
    const keep=stateAt; stateAt=(c,t)=>c===g?{st:'gate',zone:'boss',label:'x'}:keep(c,t);
    try{for(const c of chars)c._st=null; tick(0); return b._st.label;}finally{stateAt=keep;}
  })()`);
  run('chars.reverse()'); const a = boss();
  run('chars.reverse()'); const b = boss();
  assert.match(a, /validation/); // le boss voit la validation, qu'il soit calculé avant ou après l'agent
  assert.equal(a, b);
});

test('Thèmes : choisis par la date de Paris, forçables, désactivables', () => {
  const at = d => run(`(themeAt(Date.parse('${d}'))||{id:null}).id`);
  assert.equal(at('2026-10-31T21:00:00Z'), 'halloween');
  assert.equal(at('2026-10-31T23:30:00Z'), null); // déjà le 1er novembre à Paris
  assert.equal(at('2026-12-24T10:00:00Z'), 'noel');
  assert.equal(at('2026-12-31T10:00:00Z'), 'nouvel-an');
  assert.equal(at('2027-01-02T10:00:00Z'), 'nouvel-an'); // la période passe d'une année à l'autre
  assert.equal(at('2027-02-14T10:00:00Z'), 'saint-valentin');
  assert.equal(at('2027-01-06T10:00:00Z'), null);
  assert.equal(at('2027-07-14T10:00:00Z'), null);
  assert.equal(at('2027-03-10T10:00:00Z'), null);
  run(`THEME_FORCE='noel'`); assert.equal(at('2027-03-10T10:00:00Z'), 'noel');
  run(`THEME_FORCE='off'`); assert.equal(at('2026-12-24T10:00:00Z'), null);
  run(`THEME_FORCE=null; CFG.ui={themes:false}`); assert.equal(at('2026-12-24T10:00:00Z'), null);
  run(`CFG.ui={}`);
});

test('Thèmes : chaque décor se dessine sans erreur', () => {
  for (const id of JSON.parse(run('JSON.stringify(THEMES.map(x=>x.id))'))) {
    run(`THEME_FORCE='${id}'; THEME_MEMO={k:null,v:null};
      banner(); garland(1000); themeOverlay(1000); themeWindow(10,10,40,16,1000,24); themeLights([]); themeEnvelope(50,50);
      for(const f of FURN)f.draw(1000);
      for(const c of chars)themeOnChar(c,100,100,1000);`);
  }
  run(`THEME_FORCE=null; THEME_MEMO={k:null,v:null}`);
});

test('Thèmes : le chapeau se pose sur la coiffe de l\'étage, pas dessous, et au haut réel de la tête', () => {
  // la coiffe (casque, chapeau mou, calot, casque de chantier) appelle themeHat après s'être dessinée, au-dessus d'elle
  const hats = code => JSON.parse(run(`(()=>{const t0=themeHat, got=[];themeHat=(g,x,top)=>{got.push([x,top]);};
    try{${code}}finally{themeHat=t0;}return JSON.stringify(got);})()`));
  run(`THEME_FORCE='noel'; THEME_MEMO={k:null,v:null}`);
  assert.deepEqual(hats(`csHelmet(ctx,100,100,'down',false);`), [[100, 49]]); // casque : son sommet est à y-53
  assert.deepEqual(hats(`csHelmet(ctx,100,100,'left',true);`), [[98, 46]]); // le chef : plus haut, avec sa crête
  assert.deepEqual(hats(`rdHat(ctx,'presse',100,100,'down');rdHat(ctx,'visiere',100,100,'right');`), [[100, 49], [102, 52]]);
  assert.deepEqual(hats(`mtChirurgien(ctx,100,100,'down',false);mtChirurgien(ctx,100,100,'down',true);`), [[100, 50], [100, 56]]); // assis : 6 px plus bas
  assert.deepEqual(hats(`drawGear({pos:{x:100,y:100},dir:'down',pose:'stand',moving:false},'chantier');`), [[100, 49]]);
  // tête nue : le chapeau part du haut de la tête (2 px au-dessus) ; coiffé : rien ici, la coiffe s'en charge
  assert.deepEqual(hats(`themeOnChar({key:'k',dir:'down',phase:0},100,60,1000,false);`), [[100, 58]]);
  assert.deepEqual(hats(`themeOnChar({key:'k',dir:'down',phase:0},100,60,1000,true);`), []);
  assert.equal(run(`wearsHat({coiffe:true})`), true);
  assert.equal(run(`wearsHat({gear:'chantier'})`), true);
  assert.equal(run(`wearsHat({gear:null})`), false);
  // le haut de la tête se lit dans l'image : sans image lisible (ici, le bouchon du canvas), la hauteur d'avant
  assert.equal(run(`headTop({},0,0)`), 14);
  // sans thème, la coiffe ne dessine rien de plus
  run(`THEME_FORCE='off'; THEME_MEMO={k:null,v:null}`);
  assert.equal(run(`(()=>{const c0=ctx;let n=0;ctx=new Proxy({},{get:(t,k)=>k in t?t[k]:(()=>{n++;}),set:(t,k,v)=>{t[k]=v;return true;}});
    try{themeHat(ctx,10,10,'down',0);}finally{ctx=c0;}return n;})()`), 0);
  run(`THEME_FORCE=null; THEME_MEMO={k:null,v:null}`);
});

test('Noël : la banderole du décompte s\'arrête avant le digicode, son texte entier et à 12 px', () => {
  const draw = () => JSON.parse(run(`(()=>{const c0=ctx, got={rects:[],text:null,font:null};
    ctx=new Proxy({},{get:(t,k)=>k in t?t[k]:k==='measureText'?(s=>({width:String(s).length*7.2})):k==='fillRect'?((x,y,w,h)=>{got.rects.push([x,y,w,h]);})
      :k==='fillText'?((s,x)=>{got.text=[s,x];got.font=t.font;}):(()=>{}),set:(t,k,v)=>{t[k]=v;return true;}});
    const e0=E;E=()=>{};try{banner();}finally{ctx=c0;E=e0;}return JSON.stringify(got);})()`));
  run(`THEME_FORCE='noel'; T=Date.parse('2026-12-01T10:00:00Z'); THEME_MEMO={k:null,v:null}`);
  const d = JSON.parse(run('JSON.stringify(digiRect())')), b = draw();
  const band = b.rects.find(r => r[3] === 15), [x, , w] = band;
  assert.ok(d && d.x < 38 * 32 + 18 + 21, 'le digicode est bien sur ce mur, dans la banderole d\'origine');
  assert.ok(x + w <= d.x - 7, `la banderole (${x} à ${x + w}) s'arrête avant le digicode (${d.x})`);
  assert.equal(b.text[0], 'JOYEUX NOËL · J-24');
  assert.ok(b.text[0].length * 7.2 + 8 <= w, 'le texte tient dans la banderole');
  assert.match(b.font, /12px/);
  assert.ok(Math.abs(b.text[1] - (x + w / 2)) < 1, 'texte centré');
  // sans digicode sur ce mur : la banderole d'origine
  run(`var digi0=digiRect; digiRect=()=>null;`);
  assert.deepEqual(draw().rects.find(r => r[3] === 15).slice(0, 3), [33 * 32 + 14, 5 * 32 + 7, 5 * 32 + 4]);
  run(`digiRect=digi0; THEME_FORCE=null; THEME_MEMO={k:null,v:null}`);
});

test("Nouvel an : les confettis couvrent toute la largeur (pas seulement la gauche)", () => {
  const xs = JSON.parse(run('JSON.stringify([...Array(60)].map((_,i)=>spread(i)))'));
  assert.ok(Math.min(...xs) < 0.05 && Math.max(...xs) > 0.95);
  assert.ok(xs.filter(x => x > 0.5).length >= 25);
});

test('Nouvel an : compte à rebours jusqu\'à minuit le 31 décembre après midi', () => {
  run(`THEME_FORCE=null; T=Date.parse('2026-12-31T21:30:00Z'); THEME_MEMO={k:null,v:null}`);
  assert.equal(run('bannerText(themeNow())'), 'MINUIT DANS 1 H 30'); // 22h30 à Paris
  run(`T=Date.parse('2027-01-01T09:00:00Z'); THEME_MEMO={k:null,v:null}`);
  assert.equal(run('bannerText(themeNow())'), 'BONNE ANNÉE 2027 !');
  run(`T=Date.parse('2026-12-13T09:00:00Z'); THEME_MEMO={k:null,v:null}`);
  assert.equal(run('bannerText(themeNow())'), 'JOYEUX NOËL · J-12');
});

test("Âge réel : un ticket en revue depuis 12 j reste bloqué même si la bascule de sprint l'a touché hier", () => {
  const t = Date.parse('2026-10-04T10:00:00Z');
  run(`TEAM={people:[{name:'Darryl',tickets:[
      {key:'DM-6550',cat:'review',since:'2026-09-22T10:00:00.000+0200',updated:'2026-10-02T16:13:27.490+0200'},
      {key:'DM-1',cat:'review',since:'2026-10-03T18:00:00.000+0200',updated:'2026-10-03T18:00:00.000+0200'},
      {key:'DM-2',cat:'test',updated:'2026-09-28T10:00:00.000+0200'}],
    prs:[{n:7,review:'pending',created:'2026-09-25T10:00:00Z',updated:'2026-10-04T09:00:00Z'}]}],unassigned:[],other_prs:[]};`);
  const blocked = JSON.parse(run(`JSON.stringify(blockedTickets(${t}).map(x=>x.key))`));
  assert.deepEqual(blocked, ['DM-6550', 'DM-2']); // DM-2 : vieil instantané sans since, repli sur updated
  assert.deepEqual(JSON.parse(run(`JSON.stringify(stalePrs(${t}).map(x=>x.n))`)), [7]); // poussée ce matin, ouverte il y a 9 j
  assert.equal(run(`tkAge(TEAM.people[0].tickets[0],${t})`), '12 j');
  run('TEAM=null');
});

test('places par case : deux zones qui partagent une case (table de la cafétéria et daily) n\'y posent qu\'une personne', () => {
  const r = JSON.parse(run(`(()=>{
    const saved=SPOTS; SPOTS={ktable:[[3,6,'down']],daily:[[3,6,'down'],[4,6,'down']]};
    try{
      const taken=new Set(), a=pickSpot({key:'a'},'ktable',taken); claimSpot(taken,a);
      const b=pickSpot({key:'b'},'daily',taken); claimSpot(taken,b);
      const c=pickSpot({key:'c',spotKey:'daily:0'},'daily',taken); // sa place d'avant est prise par la table : il change
      return JSON.stringify({a:[a.x,a.y],b:[b.x,b.y,b.ofs||0],c:[c.x,c.y,c.ofs||0]});
    }finally{SPOTS=saved;}})()`));
  assert.deepEqual(r.a, [3, 6]);
  assert.deepEqual(r.b, [4, 6, 0]);
  assert.ok(r.c[2] > 0 || r.c[0] !== 3 || r.c[1] !== 6, 'jamais posé pile sur la table prise');
});

test('deux visites au même endroit : la seconde se décale ; une zone pleine répartit ses surnuméraires sur toutes ses places', () => {
  const r = JSON.parse(run(`(()=>{
    const taken=new Set(), v=c=>({key:c,_st:{visit:[10,4,'down']}});
    const a=pickSpot(v('a'),'visit',taken); claimSpot(taken,a); const b=pickSpot(v('b'),'visit',taken); claimSpot(taken,b);
    const saved=SPOTS; SPOTS={gate:[[1,1,'up'],[2,1,'up']]};
    try{
      const t2=new Set(), g=[];
      for(let i=0;i<5;i++){const s=pickSpot({key:'g'+i},'gate',t2);claimSpot(t2,s);g.push([s.x,s.ofs||0]);}
      return JSON.stringify({a:a.ofs||0,b:b.ofs||0,g});
    }finally{SPOTS=saved;}})()`));
  assert.equal(r.a, 0);
  assert.equal(r.b, 1);
  assert.deepEqual(r.g, [[1, 0], [2, 0], [1, 1], [2, 1], [1, 2]]); // avant : tous les surnuméraires sur la première place
});
