// ---------- 3e étage : les retours de PR ----------
// Un bureau par PR dont on corrige les commentaires de review (modèle du Bureau « corriger les commentaires d'une PR »,
// actions.fix_pr, fix.json), trois au plus, sur une rangée au-dessus du couloir (en pratique, jamais plus d'une correction à la
// fois). Au-delà, la PR attend sur une palette de l'entrepôt, au début du couloir. Dans chaque bureau, un rail de postes comme au 1er (un agent par étape du
// workflow, derrière son bureau à écran, la PR en carton devant le poste en cours) et, au mur, le Kanban des fils de la
// PR (une colonne par section de la réponse de l'agent) ; un fil rouge relie le fil traité à l'agent qui s'en occupe. Un
// clic sur le Kanban l'ouvre en grand. Le boss est toujours là, à son bureau du couloir : il se lève pour aller à la
// barrière ✋ du bureau qui attend depuis le plus longtemps, les autres attendent leur tour. Bernard monte les PR par
// l'escalier (sa porte, au bout du couloir) et les redescend une fois poussées. Les agents sont en chirurgiens (calot, masque, blouse,
// la tenue de l'agent des retours au RDC). Dès qu'une PR a un bureau, toute l'équipe du bureau monte derrière Bernard, l'un
// après l'autre, et reste à son poste jusqu'au push (gris tant que son poste n'a pas commencé, ✓ une fois fini, comme au
// 1er) ; la PR partie, elle redescend. Seul le bureau 1 garde son équipe quand il est libre : elle somnole à son poste. Le soir et le
// week-end, l'étage passe en veilleuse : seuls les agents au travail et le boss gardent leur lumière.
// Données : dataset retours (workflows/retours_snapshot.py, cron live) ; démo : retoursDemo(). Toile de l'atelier (AT_W × AT_H).
const RT_POSTES=[{k:'prepare',i:'🗂',n:'Préparation',d:'récupère les fils de commentaires de la PR'},{k:'fix',i:'🛠',n:'Correction',d:'corrige fil par fil'},
  {k:'check',i:'🧪',n:'Contrôles',d:'lance les contrôles du dépôt'},{k:'diff',i:'🔍',n:'Diff',d:'prépare le diff et les réponses'},
  {k:'gate',i:'✋',n:'Toi',gate:true,d:'tu valides les corrections'},{k:'push',i:'📤',n:'Push',d:'pousse et répond sur chaque fil'}];
const RT_COLS=[{k:'a_traiter',n:'À traiter',c:'#e8e2d0'},{k:'corrige',n:'✅ Corrigé',c:'#b6e3a8'},{k:'test',n:'🧪 Test',c:'#c9b6f2'},
  {k:'laisse',n:'⏭ Laissé',c:'#d8d2c4'},{k:'reponse',n:'💬 Réponse',c:'#9fd4ff'}];
// « Comment lire le plan » au 3e (46-legende.js) : la légende du Kanban, puis les onglets ; les postes viennent de RT_POSTES
const rtColTxt=c=>c.n.replace(/^[^\p{L}\d]+\s/u,''); // l'en-tête sur le plan, sans son pictogramme
const RT_HELP={bar:()=>'<span>Kanban des fils :</span>'+legSwatches(Object.fromEntries(RT_COLS.map(c=>[c.k,[c.c,c.n]])))+'<span>cadre rouge : le fil en cours</span>',postes:()=>[['',RT_POSTES]],
  qui:'<p><b>Agents</b> : un par poste, en chirurgiens. Toute l\'équipe monte avec la PR et reste jusqu\'au push ; au bureau 1 libre, elle somnole.</p><p><b>Bernard</b> sort de la porte de l\'escalier avec la PR et la redescend une fois poussée.</p><p>Un agent en gris pâle : son poste attend, personne n\'y travaille en ce moment (au RDC, la couleur d\'un hologramme dit sa famille, pas son activité).</p>'+
    '<p><b>Le boss</b>, à son bureau du couloir, va à la barrière du bureau qui attend depuis le plus longtemps ; les autres attendent leur tour. Ici, ta décision, c\'est la barrière.</p>',
  ou:'<p><b>Trois bureaux</b> sur une rangée : une PR par bureau, avec son dépôt, son numéro et son auteur.</p><p><b>Le Kanban</b> au mur : un post-it par fil de commentaire, qui change de colonne quand il est traité ; un clic l\'agrandit.</p>'+
    '<p><b>Le couloir</b>, de gauche à droite : l\'entrepôt (une palette par PR qui attend un bureau, les pannes en rouge), la porte du bureau 1, le tableau RETOURS DU JOUR (PR poussées et fils, en cours et pannes, jetons ; le détail est dans la page « Retours · bilan »), le banc, le café, le bureau du boss et l\'escalier.</p>',
  moments:'<p><b>✋ À toi</b> : les corrections attendent ta validation.</p><p><b>🧯 Contrôles rouges</b> : le correctif est annulé, la PR attend une relance.</p><p><b>📤 Poussée</b> : les réponses sont postées, Bernard redescend la PR.</p>'};
const RT_ST={ok:['ok','a travaillé'],run:['run','au travail'],err:['err','en panne'],gate:['wait','t\'attend'],wait:['','attend son tour']};
// une rangée de trois bureaux au-dessus du couloir : 40 × 17 cases, comme le RDC en largeur (AT_ROWS, 68-atelier.js)
AT_ROWS[3]=17;
const RT_N=3, RT_COLS_N=AT_W/AT_TS, RT_W=RT_COLS_N/3, RT_H=11.2, RT_Y=2, RT_HALL=[13.2,17], RT_LANE=14.2*AT_TS;
// le couloir, de gauche à droite : l'entrepôt (une zone de palettes au sol, comme au 1er et au 2e), la porte du bureau 1
// juste après, le tableau RETOURS DU JOUR, le banc, le café, le bureau du boss, la porte de l'escalier
const RT_DEPOT={x0:.25*AT_TS,x1:10.6*AT_TS,y0:14.5*AT_TS,y1:16.85*AT_TS}, RT_DOOR1=11.9*AT_TS;
const RT_WINDOWS=[7,10,13,16,19,22,25,28,31,34,37]; // en cases : à droite du nom de l'étage, comme au RDC
// RT_STAIRS : derrière la porte de l'escalier, au bout du couloir dans le mur de droite comme l'entrée du RDC (stairDoor,
// 68-atelier.js) ; Bernard en sort et y rentre
const RT_DESK={x:31.4*AT_TS,y:15.6*AT_TS}, RT_STAIRS={x:AT_W+50,y:RT_LANE};
const RT_STAIR={x:AT_W-12,y:13.5*AT_TS,w:12,h:2*AT_TS,vert:true,wall:[AT_W-12,13.2*AT_TS,12,2.6*AT_TS]}, RT_EXIT={x:AT_W-30,y:13.5*AT_TS-12};
let RETOURS=null, RTSEL=null, RT_KB=null, RT_HITS=[], RT_LIT=[];
let RTPOSTE=null, RTQ=false; // la fiche d'un poste du bureau ouvert (clic sur son agent) ; la file du couloir
function readRetours(src){
  try{
    if(!src||!src.datasets)return null;
    let d=src.datasets.retours;
    if(d&&d.current!==undefined)d=d.current;
    if(typeof d==='string')d=JSON.parse(d);
    return d&&Array.isArray(d.rooms)?d:null;
  }catch(e){return null;}
}
const retoursOn=()=>!!(CFG.retours||DEMO);
// démo : trois PR de l'équipe fictive (dépôts dm/*) à des postes différents, une qui attend ta validation, deux PR en
// attente et une panne sur les palettes de l'entrepôt
// « 👁 Ce qu'il fait » de la démo (contenus fictifs) : f1 corrige le fil 3, f2 a fini sa correction (elle attend ta validation)
function rtDemoFait(at,k){
  const s=x=>at(11-x/3600), A=l=>l.map(([x,c,t])=>[s(x),c,t]);
  if(k==='fini')return {ag:'ClaudeCode',lu:true,fini:true,diff:{n:3,plus:31,moins:12,encours:3,commits:[],l:[['src/Banner.tsx',22,9,420],['src/i18n/fr.json',3,3,610],['src/Banner.test.tsx',6,0,700]]},
    d:{compte:{lecture:12,recherche:5,modification:7,commande:4},actions:A([[400,'commande','npm test'],[420,'modification','src/Banner.tsx'],[455,'lecture','src/Banner.tsx'],[610,'modification','src/i18n/fr.json'],[700,'modification','src/Banner.test.tsx']])}};
  return {ag:'ClaudeCode',lu:true,k:{cat:'Edit',n:23,at:s(8)},
    diff:{n:3,plus:18,moins:6,encours:3,commits:[],l:[['src/Player.tsx',9,4,8],['src/api/video.test.ts',7,0,190],['src/hooks/useFeed.ts',2,2,520]]},
    d:{depuis:s(900),compte:{lecture:9,recherche:6,modification:5,commande:3},actions:A([[8,'modification','src/Player.tsx'],[31,'recherche','autoplay'],[52,'lecture','src/Player.tsx'],
      [104,'commande','npm test'],[190,'modification','src/api/video.test.ts'],[240,'lecture','src/api/video.ts'],[300,'commande','git diff'],[520,'modification','src/hooks/useFeed.ts']]),
      phrases:['Fil 2 : un seul appel au montage, le second venait du mode strict.','Fil 5 : le test de la 404 passe.','Fil 3 : je renomme la prop autoplay en autoPlay partout.']}};
}
function retoursDemo(){
  const at=h=>new Date(DAY0+h*36e5).toISOString(), ok=n=>Object.fromEntries(RT_POSTES.slice(0,n).map(p=>[p.k,'ok']));
  const F=(id,col,path,line,who,text,cur)=>({id,col,path,line,who,text,cur:!!cur});
  const rooms=[
    {run:'demo-f1',repo:'dm/site',pr:'2042',title:'Le lecteur vidéo lit les sous-titres',author:'hollyflax',poste:'fix',states:{...ok(1),fix:'run'},since:at(10.1),
     fils:[F('t1','corrige','src/Player.tsx',7,'gabelewis','Import inutilisé'),F('t2','corrige','src/hooks/useFeed.ts',19,'pambeesly','Éviter le double appel au montage'),
       F('t3','a_traiter','src/Player.tsx',42,'darrylphilbin','Renommer la prop autoplay en autoPlay',1),F('t4','a_traiter','src/api/video.ts',88,'pambeesly','Pourquoi ce cast as any ?'),
       F('t5','test','src/api/video.test.ts',1,'darrylphilbin','Ajouter un test pour la 404'),F('t6','reponse','src/Player.tsx',120,'gabelewis','C\'est voulu, le délai ?'),F('t7','a_traiter','README.md',12,'hollyflax','Mettre à jour l\'exemple')],
     fait:rtDemoFait(at,'f1')},
    {run:'demo-f2',repo:'dm/site',pr:'2039',title:'Bandeau cookies : le bouton Refuser',author:'pambeesly',poste:'gate',gate:true,states:{...ok(4),gate:'gate'},since:at(9.4),
     fils:[F('u1','corrige','src/Banner.tsx',14,'hollyflax','Le bouton n\'a pas de label'),F('u2','corrige','src/Banner.tsx',30,'gabelewis','Couleur hors charte'),F('u3','corrige','src/i18n/fr.json',3,'hollyflax','Faute de frappe'),
       F('u4','test','src/Banner.test.tsx',1,'darrylphilbin','Un test pour Refuser ?'),F('u5','laisse','src/Banner.tsx',2,'gabelewis','Passer en CSS modules'),F('u6','reponse','src/Banner.tsx',44,'darrylphilbin','Pourquoi un timeout ?')],
     fait:rtDemoFait(at,'fini')},
    {run:'demo-f3',repo:'dm/api',pr:'16',title:'Cache des listes de rubriques',author:'darrylphilbin',poste:'check',states:{...ok(2),check:'err'},since:at(9.9),
     fils:[F('v1','a_traiter','app/Cache.php',51,'pambeesly','Clé de cache trop large'),F('v2','corrige','app/Cache.php',12,'hollyflax','Constante à extraire'),F('v3','corrige','app/Cache.php',80,'gabelewis','TTL en dur',1),F('v4','reponse','app/Cache.php',90,'pambeesly','Et l\'invalidation ?')]}];
  return {generated_at:at(11),postes:RT_POSTES.map(p=>p.k),rooms,queue:[{run:'demo-fq1',repo:'dm/site',pr:'2048',since:at(10.7)},{run:'demo-fq2',repo:'dm/api',pr:'24',since:at(10.9)}],
    pannes:[{run:'demo-fp1',repo:'dm/site',pr:'2031',title:'Pied de page : liens sociaux',poste:'fix',since:at(8.2)}],pousses:2,jour:{pousses:2,fils:9,tok:68000,cours:rooms.length,pannes:1,semaine:7},
    events:[...rooms.map(r=>({t:r.since,k:'arrive',run:r.run,repo:r.repo,pr:r.pr})),...rooms.filter(r=>r.gate).map(r=>({t:new Date(ms(r.since)+30*60e3).toISOString(),k:'gate',run:r.run,repo:r.repo,pr:r.pr})),
      {t:at(8.2),k:'arrive',run:'demo-fp1',repo:'dm/site',pr:'2031'},{t:at(8.5),k:'panne',run:'demo-fp1',repo:'dm/site',pr:'2031',poste:'fix'},
      {t:at(7.6),k:'arrive',run:'demo-fd1',repo:'dm/site',pr:'2030'},{t:at(8.4),k:'push',run:'demo-fd1',repo:'dm/site',pr:'2030'},
      {t:at(9),k:'arrive',run:'demo-fd2',repo:'dm/api',pr:'14'},{t:at(9.7),k:'push',run:'demo-fd2',repo:'dm/api',pr:'14'}]};
}
// ---------- les bureaux : en direct, ceux du relevé ; en rejeu, l'étage à l'heure du curseur ----------
const rtLive=()=>typeof mode==='undefined'||mode==='live'||(typeof SCENE_DEMO!=='undefined'&&!!SCENE_DEMO);
const rtEvents=()=>((RETOURS&&RETOURS.events)||[]);
const rtAll=()=>rtLive()?((RETOURS&&RETOURS.rooms)||[]):rtRoomsAt(T);
const rtRooms=()=>rtAll().slice(0,RT_N);
// les PR qui attendent un bureau, une palette chacune : celles au-delà des trois bureaux (les plus récentes), puis la file
// du relevé (runs pas encore lancés)
const rtWaiting=()=>[...rtAll().slice(RT_N).map(r=>({run:r.run,repo:r.repo,pr:r.pr,since:r.since})),...((RETOURS&&RETOURS.queue)||[])];
// une PR occupe un bureau de son arrivée à son push (ou sa panne) ; à sa gate depuis l'ouverture de la gate ; une PR encore
// là et sans rien de plus tard garde ce que le relevé en sait (postes, Kanban)
function rtRoomsAt(t){
  const by={}, now={}, later=new Set();
  for(const r of (RETOURS&&RETOURS.rooms)||[])now[r.run]=r;
  for(const e of rtEvents()){const a=ms(e.t);if(!a)continue;if(a>t){later.add(e.run);continue;}(by[e.run]||(by[e.run]={e:[],b:e})).e.push(e);}
  const out=[];
  for(const [run,{e,b}] of Object.entries(by)){
    e.sort((x,y)=>ms(x.t)-ms(y.t));
    if(!e.some(x=>x.k==='arrive')||e.some(x=>x.k==='push'||x.k==='panne'||x.k==='fin'))continue;
    if(now[run]&&!later.has(run)){out.push(now[run]);continue;}
    const base=now[run]||{run,repo:b.repo,pr:b.pr,fils:[]}, gate=e[e.length-1].k==='gate', states={prepare:'ok'};
    if(gate){['fix','check','diff'].forEach(k=>{states[k]='ok';});states.gate='gate';}else states.fix='run';
    out.push({...base,run,poste:gate?'gate':'fix',gate,states,since:e.find(x=>x.k==='arrive').t});
  }
  return out.sort((a,b)=>ms(a.since)-ms(b.since));
}
// mémoire de l'étage : une PR garde son bureau ; les scènes (Bernard qui monte et redescend une PR) ne se jouent que
// quand on regarde l'étage, et en y montant (fresh) tout est posé sans rejouer
const rtMem0=()=>({fresh:true,slot:{},seen:{},scenes:[],leaving:Array(RT_N).fill(null),boss:null,last:0,lastT:null,live:null,sig:''});
let RT_MEM=rtMem0();
function rtReset(){const slot=RT_MEM.slot;RT_MEM=rtMem0();RT_MEM.slot=slot;RTSEL=null;RTPOSTE=null;RTQ=false;rtKbClose();RT_LV=lvMem();} // une PR garde son numéro de bureau, vue du RDC comme à l'étage
function rtSlots(){
  const rooms=rtRooms(), out=Array(RT_N).fill(null), live=new Set(rooms.map(r=>r.run));
  for(const run of Object.keys(RT_MEM.slot))if(!live.has(run))delete RT_MEM.slot[run];
  for(const r of rooms){const i=RT_MEM.slot[r.run];if(i!=null&&!out[i])out[i]=r;}
  for(const r of rooms){if(out.includes(r))continue;const i=out.findIndex((x,k)=>!x&&!RT_MEM.leaving[k]);const j=i>=0?i:out.findIndex(x=>!x);if(j>=0){out[j]=r;RT_MEM.slot[r.run]=j;}}
  return out;
}
const rtState=(r,p)=>{const s=(r.states||{})[p.k];return s||(r.poste===p.k?'run':'');};
const rtCur=r=>RT_POSTES.find(p=>['run','gate','err'].includes(rtState(r,p)))||null;
const rtName=r=>(String(r.repo||'').split('/').pop()||'?')+'#'+(r.pr||'?');
const rtWho=r=>{const c=r&&r.author&&typeof ghChar==='function'?ghChar(r.author):null;return c?c.name:(r&&r.author)||'';};
const rtCount=(r,k)=>(r.fils||[]).filter(f=>f.col===k).length;
// la barrière où le boss va : la gate ouverte depuis le plus longtemps ; les autres attendent leur tour
function rtGateTarget(slots){let best=-1;slots.forEach((r,i)=>{if(r&&r.gate&&(best<0||ms(r.since)<ms(slots[best].since)))best=i;});return best<0?null:best;}
// ---------- géométrie ----------
// la porte de chaque bureau, dans son mur du bas, sur le couloir : au milieu, sauf celle du bureau 1, juste après l'entrepôt
function rtGeo(i){
  const T=AT_TS, x0=i*RT_W*T, y0=RT_Y*T, w=RT_W*T, h=RT_H*T, ry=y0+h-2.4*T, sw=(w-1.4*T)/RT_POSTES.length;
  const pts=RT_POSTES.map((p,j)=>({x:x0+.7*T+(j+.5)*sw,y:ry-.95*T}));
  return {i,x0,y0,w,h,ry,sw,pts,kb:{x:x0+.5*T,y:y0+1.1*T,w:w-T,h:3*T},door:{x:i?x0+w/2:RT_DOOR1,y:y0+h},gate:{x:pts[4].x,y:y0+h-.9*T}};
}
const RT_G=[...Array(RT_N).keys()].map(rtGeo);
// le chemin du boss : de son bureau par le couloir jusqu'à la porte, puis sous le rail jusqu'à la barrière
const rtInside=i=>{const g=RT_G[i];return [{x:g.door.x,y:RT_LANE},{x:g.door.x,y:g.gate.y},g.gate];};
// prev : le bureau d'où il repart (il en ressort par le même chemin), sinon son bureau du couloir
function rtBossPath(from,i,prev){
  const pts=[{...from}];
  if(prev!=null)pts.push(...rtInside(prev).reverse().slice(1));else pts.push({x:from.x,y:RT_LANE});
  if(i==null)pts.push({x:RT_DESK.x,y:RT_LANE},rtHome());else pts.push(...rtInside(i));
  return pts;
}
const rtHome=()=>({x:RT_DESK.x,y:RT_DESK.y}); // assis à son bureau du couloir
// ---------- décor ----------
// porte vue de dessus : seuil, chambranles qui dépassent du mur, deux battants ouverts dans le bureau, paillasson côté couloir
function rtDoor(g,x,y,w){R(g,x,y,w,12,'#b8ad98');R(g,x,y,w,2,'#8a8070');R(g,x,y+5,w,2,'#c9a46a');R(g,x,y+7,w,1,'#7a5a30');
  const L=Math.round(w/2)-6;for(const [lx,dir] of [[x+2,1],[x+w-8,-1]]){R(g,lx,y-L,6,L,'#3a2618');R(g,lx+1,y-L,4,L,'#7a4e2c');R(g,lx+(dir>0?1:4),y-L,1,L,'#9a6a40');
    R(g,lx+1,y-L+2,4,1,'#5a3a20');R(g,lx+1,y-6,4,1,'#5a3a20');R(g,lx+(dir>0?5:-1),y-L/2-2,2,4,'#d8b060');}
  for(const jx of [x-4,x+w-2]){R(g,jx,y-5,6,22,'#2b2420');R(g,jx+1,y-5,4,22,'#8a5a36');R(g,jx+1,y-5,4,1,'#b07a48');}
  R(g,x+8,y+16,w-16,9,'#5a2e26');R(g,x+9,y+17,w-18,7,'#7a3a2e');for(let k=x+12;k<x+w-12;k+=4)R(g,k,y+18,2,5,'#8a4a3a');}
function rtBackground(){ // carreaux sobres des bureaux, carreaux du couloir, mur en lambris ; mur du bas en bois, cloisons épaisses
  const c=document.createElement('canvas');c.width=AT_W;c.height=AT_H;const g=c.getContext('2d'), T=AT_TS;
  for(let y=0;y<AT_ROWS[3];y++)for(let x=0;x<RT_COLS_N;x++)drawFloor(g,x,y,y>=RT_HALL[0]&&y<RT_HALL[1]?'tiles':'carpet');
  floorWall(g,AT_ROWS[3]);
  const yb=RT_G[0].y0+RT_G[0].h;                                                              // le mur du bas, sur le couloir
  for(let i=0;i<6;i++)R(g,0,yb+4+i,AT_W,1,`rgba(10,8,6,${(.26-i*.04).toFixed(2)})`);
  R(g,0,yb-8,AT_W,12,'#2b2420');R(g,0,yb-8,AT_W,2,'#8a5a36');R(g,0,yb+2,AT_W,2,'#6b4a2e');
  for(const z of RT_G){if(z.i){const px=z.x0, y0=z.y0, y1=yb-8;
    for(let i=0;i<4;i++)R(g,px+8+i,y0,1,y1-y0,`rgba(10,8,6,${(.22-i*.05).toFixed(2)})`);
    R(g,px-8,y0,16,y1-y0,'#2b2420');R(g,px-8,y0,2,y1-y0,'#8a5a36');R(g,px+6,y0,2,y1-y0,'#6b4a2e');}
    rtDoor(g,z.door.x-T,yb-8,2*T);} // la porte, sur le couloir
  return c;
}
let RT_BG=null;
// la tenue de chirurgien (69-metiers.js), sur l'agent assis à son poste
const rtKit=(g,x,y,dir)=>mtChirurgien(g,x,y,dir,true);
function rtPostit(x,y,c,hl){R(ctx,x,y,20,14,c);R(ctx,x+3,y+4,13,2,'rgba(0,0,0,.25)');R(ctx,x+3,y+8,9,2,'rgba(0,0,0,.25)');if(hl){ctx.strokeStyle=ST_FONCE.err;ctx.lineWidth=2;ctx.strokeRect(x-2,y-2,24,18);}}
// le Kanban au mur : une colonne par section de la réponse, un post-it par fil ; renvoie où est le fil en cours
function rtBoard(z,r){
  const {x,y,w,h}=z.kb;R(ctx,x-4,y-4,w+8,h+8,'#7a5a3c');R(ctx,x,y,w,h,'#f4efe4');
  const cw=w/RT_COLS.length;let hl=null;
  RT_COLS.forEach((c,j)=>{const cx=x+j*cw, l=r?(r.fils||[]).filter(f=>f.col===c.k):[];if(j)R(ctx,cx,y+4,1,h-8,'#d9d2c3');
    // à 40 cases, une colonne fait ~2,5 cases : sur le plan, l'en-tête n'a pas de pictogramme (la couleur des post-its le dit ;
    // la légende et la fiche le gardent)
    const f=`bold 12px ${FONT_UI}`, t=rtColTxt(c)+(r?' '+l.length:'');
    atTxt(t,cx+cw/2,y+12,'#5a4636',f);
    l.slice(0,6).forEach((f,q)=>{const px=cx+cw/2-10+(q%2?6:-6), py=y+16+q*12;rtPostit(px,py,c.c,f.cur);if(f.cur)hl={x:px+10,y:py+7};});});
  atHitRt('board',x,y,w,h,{i:z.i});
  return hl;
}
function rtLate(people,f,y){people.push([{pos:{x:0,y:y==null?1e6:y}},null,false,f]);}
const rtPill=(p,s,x,y)=>atPill(atPosteLbl(p,['run','err','gate'].includes(s)),x,y,{run:'#2f6fd6',ok:'#2f7a45',err:'#a8323a',gate:WAIT_BG}[s]||'#f4efe4',s==='gate'?WAIT_INK:s?'#fff':'#3a3530',`bold 12px ${FONT_UI}`);
// ---------- un bureau ----------
function rtRoom(r,i,now,people){
  const z=RT_G[i], T=AT_TS, lv=RT_MEM.leaving[i];
  rtLate(people,()=>atPill('BUREAU '+(i+1),z.x0+40,z.y0+16,'#5a4636','#fff',`bold 12px ${FONT_MONO}`),1);
  const hl=rtBoard(z,r);
  atBelt(z.x0+.5*T,z.ry,z.w-T,.6*T,!!r,now,1);
  if(!r){ // libre : les bureaux éteints ; au bureau 1, l'équipe somnole à son poste, ailleurs personne
    ctx.fillStyle='rgba(20,22,30,.35)';ctx.fillRect(z.x0+4,z.y0+4,z.w-8,z.h-8);
    let zk=0;RT_POSTES.forEach((p,j)=>{if(p.gate)return;const {x,y}=z.pts[j];
      if(!lvSeated(RT_LV,rtCrewId(i,p.k))){rtLate(people,()=>atDesk(x,y-6,false),y);return;}
      const a=atWorker(i*7+j,x,y,'down',false,p.n,null);if(!a)return;a._st={st:'idle'};a.pose='type';a.coiffe=true;const k=zk++;
      people.push([a,null,false,()=>{rtKit(ctx,x,y,'down');atDesk(x,y-6,false);lvZz(x,y,k,now);}]);atHitRt('agent',x-16,y-56,32,60,{i,k:p.k});});
    if(!lv)rtLate(people,()=>atPill(zk?'💤 Libre : ils somnolent à leur poste':'libre',z.x0+z.w/2,zk?z.y0+4.7*T:z.y0+z.h/2+18,'#1c2440','#bfe6ff',`bold 12px ${FONT_MONO}`),1);
    if(lv&&lv.carton)rtLate(people,()=>{ctx.save();ctx.globalAlpha=lv.carton;atCarton(z.pts[RT_POSTES.length-1].x,z.ry+.2*T,null);ctx.restore();},z.ry+1);
    atHitRt('room',z.x0,z.y0,z.w,z.h,{i});return;
  }
  const cur=rtCur(r), boss=RT_MEM.boss, here=boss&&boss.target===i&&boss.arrived;
  rtLate(people,()=>{atPill('🛠 '+rtName(r),z.x0+z.w/2,z.y0+16,'#0b2a4a','#fff',`bold 12px ${FONT_MONO}`);const w=rtWho(r);if(w)atTxt('de '+w,z.x0+z.w-12,z.y0+20,'#5a4636',`bold 12px ${FONT_UI}`,'right');},1);
  RT_POSTES.forEach((p,j)=>{const {x,y}=z.pts[j], s=rtState(r,p);
    if(p.gate){R(ctx,x-14,z.ry-20,3,20,'#8a8478');R(ctx,x+12,z.ry-20,3,20,'#8a8478');for(let q=0;q<4;q++)R(ctx,x-14+q*7,z.ry-20,7,5,q%2?'#1c1c1c':'#f2c230');
      if(s==='gate'&&!here)rtLate(people,()=>{if(waitOn(now))atBadge(x,z.ry-34,'✋',WAIT_BG);
        if(boss&&boss.target!=null&&boss.target!==i)atPill('✋ en file : le boss est au bureau '+(boss.target+1),x,z.ry-56,WAIT_BG,WAIT_INK,`bold 12px ${FONT_UI}`);},1e6);
      rtLate(people,()=>rtPill(p,s,x,z.ry+.6*T+12),1e6-2);atHitRt('agent',x-16,z.ry-40,32,48,{i,k:p.k});return;}
    rtLate(people,()=>rtPill(p,s,x,z.ry+.6*T+12),1e6-2);
    const id=rtCrewId(i,p.k), pop=lvPop(RT_LV,id,s==='ok',now);
    if(!lvSeated(RT_LV,id)){rtLate(people,()=>atDesk(x,y-6,false),y);return;} // il monte encore : le bureau éteint
    const a=atWorker(i*7+j,x,y,'down',s==='err',p.n,null);if(!a)return;
    a._st={st:s==='run'?'work':s==='err'?'error':'idle'};a.pose='type';a.coiffe=true;
    const desk=()=>atDesk(x,y-6,s==='run'||s==='err',s==='err'?'#ff9a8a':null);
    if(!s){people.push([{pos:{x,y}},null,false,()=>{const g=atLayer();atDrawInto(g,a,now);rtKit(g,x,y,'down');ctx.save();ctx.globalAlpha=.38;ctx.filter='grayscale(1)';ctx.drawImage(AT_OFF,0,0);ctx.restore();desk();}]);} // là, pas encore lancé : gris
    else{if(s==='run'){const gl=ctx.createRadialGradient(x,y-24,4,x,y-24,46);gl.addColorStop(0,'rgba(255,246,190,.6)');gl.addColorStop(1,'rgba(255,246,190,0)');ctx.fillStyle=gl;ctx.fillRect(x-48,y-72,96,96);RT_LIT.push({x,y});}
      people.push([a,null,false,()=>{rtKit(ctx,x,y,'down');desk();
        if(s==='ok')atBadge(x+18,y-42,'✓',ST_FONCE.ok,pop); // à côté de l'agent, comme au 1er
        if(s==='err'){atBadge(x+18,y-42,'!','#d0392b');atSmoke(x,y-30,now);}
        if(cur===p&&s!=='gate')atBubble(x,y-66,rtBubble(r,p));}]);}
    atHitRt('agent',x-16,y-56,32,60,{i,k:p.k});
  });
  // la PR : son carton devant le poste en cours (il apparaît quand Bernard la pose)
  const ar=RT_MEM.seen[r.run], fade=ar&&ar.fade!=null?ar.fade:1, ci=cur?RT_POSTES.indexOf(cur):RT_POSTES.length-1;
  if(fade>0)rtLate(people,()=>{ctx.save();ctx.globalAlpha=fade;const cx=z.pts[ci].x;atCarton(cx,z.ry+.2*T,null);RT_COLS.slice(1,4).forEach((c,q)=>R(ctx,cx-11+q*8,z.ry+.2*T-16,6,5,c.c));ctx.restore();},z.ry+1);
  // le fil rouge : du post-it en cours à l'agent de la correction qui le traite
  const fx=RT_POSTES.findIndex(p=>p.k==='fix');
  if(hl&&rtState(r,RT_POSTES[fx])==='run'&&lvSeated(RT_LV,rtCrewId(i,'fix'))){const a={x:z.pts[fx].x,y:z.pts[fx].y-40};rtLate(people,()=>{ctx.save();ctx.strokeStyle=ST_FONCE.err;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(hl.x,hl.y);
    ctx.quadraticCurveTo((hl.x+a.x)/2+30,(hl.y+a.y)/2,a.x,a.y);ctx.stroke();ctx.restore();for(const q of [hl,a]){ctx.fillStyle='#d0392b';ctx.beginPath();ctx.arc(q.x,q.y,4,0,7);ctx.fill();}},1e6-1);}
  atHitRt('room',z.x0,z.y0,z.w,z.h,{i});
}
// « 👁 Ce qu'il fait » de la correction (66-fait.js), en direct seulement
const rtFait=r=>r&&r.fait&&faNear(RETOURS)?r.fait:null;
function rtBubble(r,p){
  const f=(r.fils||[]).find(x=>x.cur), n=(r.fils||[]).length, k=(r.fils||[]).findIndex(x=>x.cur)+1, fa=p.k==='fix'&&rtFait(r);
  if(fa&&!fa.fini&&faBulle(fa))return faBulle(fa);
  if(p.k==='fix')return f?'fil '+k+'/'+n+' : '+clip(f.text||f.path||'',26):'je corrige les fils…';
  return {prepare:'je récupère les fils…',check:'je lance les contrôles…',diff:'je prépare le diff…',push:'je pousse et je réponds'}[p.k]||'au travail…';
}
// ---------- le couloir : l'entrepôt, le tableau du jour, le banc, le café, le bureau du boss, la porte de l'escalier ----------
// le tableau noir RETOURS DU JOUR, après la porte du bureau 1 (le jumeau de REVUES DU JOUR au 2e) : PR poussées depuis minuit et leurs
// fils, bureaux au travail et pannes, jetons du jour et PR poussées sur 7 jours (dataset retours, jour). Rien au clic : le
// détail est dans la page « Retours · bilan ». En rejeu, ce qui est daté à l'heure du curseur (rtJourAt) ; les fils et les
// jetons, non datés, restent ceux du relevé (⏱).
// à l'heure t : les PR poussées et les 7 jours, le relevé moins les push d'après t (les plus récents, toujours dans les
// moments) ; en cours, les bureaux à t ; en panne, les pannes du jour que rien n'a reprises depuis
function rtJourAt(t){
  const j=(RETOURS&&RETOURS.jour)||{}, n=k=>+j[k]||0, ev=rtEvents().filter(e=>ms(e.t)>=DAY0), after=ev.filter(e=>e.k==='push'&&ms(e.t)>t).length;
  const pannes=ev.filter(e=>e.k==='panne'&&ms(e.t)<=t&&!ev.some(x=>x.k==='arrive'&&x.pr===e.pr&&x.repo===e.repo&&ms(x.t)>ms(e.t)&&ms(x.t)<=t)).length;
  return {pousses:Math.max(0,n('pousses')-after),cours:rtRoomsAt(t).length,pannes,semaine:Math.max(0,n('semaine')-after),fils:n('fils'),tok:n('tok')};
}
function rtDayBoard(){
  const S=AT_TS, j=(RETOURS&&RETOURS.jour)||{}, n=k=>+j[k]||0, bx=13.2*S, by=14.5*S, bw=7.2*S, bh=68, ink='#e8e2d0';
  R(ctx,bx+12,by+bh,4,7,'#5a3e28');R(ctx,bx+bw-16,by+bh,4,7,'#5a3e28');
  R(ctx,bx-5,by-5,bw+10,bh+10,'#8a6040');R(ctx,bx,by,bw,bh,'#24352c');R(ctx,bx+4,by+bh-5,bw-8,3,'#a37650');
  atTxt('RETOURS DU JOUR',bx+bw/2,by+14,'#f4efe4',`bold 12px ${FONT_MONO}`);R(ctx,bx+12,by+19,bw-24,1,'rgba(244,239,228,.4)');
  const r=rtLive()||releveNear(RETOURS)?null:rtJourAt(T), rows=r?[[ST_VIF.ok,[plural(r.pousses,'PR poussée','PR poussées')+' · ',ink],[relTxt(r.fils+' fils'),REL_INK]],
    [ST_VIF.info,[r.cours+' en cours · '+r.pannes+' en panne',ink]],[ST_VIF.warn,[relTxt(Math.round(r.tok/1e3)+' k jet.'),REL_INK],[' · 7 j : '+r.semaine+' PR',ink]]]
    :[[ST_VIF.ok,[plural(n('pousses'),'PR poussée','PR poussées')+' · '+n('fils')+' fils',ink]],[ST_VIF.info,[n('cours')+' en cours · '+n('pannes')+' en panne',ink]],
      [ST_VIF.warn,['~'+Math.round(n('tok')/1e3)+' k jetons · 7 j : '+n('semaine')+' PR',ink]]];
  rows.forEach(([c,...segs],k)=>{R(ctx,bx+12,by+25+k*14,7,7,c);atSegs(segs,bx+24,by+32+k*14,`12px ${FONT_MONO}`);});
}
// l'entrepôt : une zone de palettes au sol, sans murs, balisée d'une bande jaune et noire ; une palette par PR qui attend un
// bureau (son étiquette : la PR), puis les pannes, étiquette rouge et fumée ; le panneau centré au-dessus. Au-delà de
// RT_PAL palettes, la dernière place dit combien d'autres ; une place vide garde une pile de palettes.
const RT_PAL=4;
function rtDepotItems(){return [...rtWaiting().map(x=>({...x,panne:false})),...((RETOURS&&RETOURS.pannes)||[]).map(x=>({...x,panne:true}))];}
function rtDepot(now){
  const T=AT_TS, {x0,x1,y0,y1}=RT_DEPOT, l=rtDepotItems(), w=rtWaiting().length, sw=(x1-x0)/RT_PAL, y=y1-22;
  const band=(x,yy,bw,bh)=>{const v=bh>bw, L=v?bh:bw;for(let k=0;k<L;k+=12)R(ctx,v?x:x+k,v?yy+k:yy,v?bw:Math.min(12,L-k),v?Math.min(12,L-k):bh,(k/12)%2?'#1c1c1c':'#f2c230');};
  R(ctx,x0,y0,x1-x0,y1-y0,'rgba(90,86,76,.16)');band(x0,y0,x1-x0,6);band(x0,y1-6,x1-x0,6);band(x0,y0,6,y1-y0);band(x1-6,y0,6,y1-y0);
  atHitRt('queue',x0,y0-24,x1-x0,y1-y0+24,{});
  const more=l.length>RT_PAL?l.length-RT_PAL+1:0, shown=more?l.slice(0,RT_PAL-1):l;
  for(let k=0;k<RT_PAL;k++){const x=x0+(k+.5)*sw, it=shown[k];
    if(it){atPallet(x,y);atCarton(x,y-9,(it.panne?'🧯 ':'')+rtName(it),it.panne?'#a8323a':'#0b2a4a',-22);if(it.panne)atSmoke(x+20,y-10,now+k*300);
      atHitRt('queue',x-sw/2+4,y-42,sw-8,54,{run:it.run,item:it});}
    else if(more&&k===RT_PAL-1){atPallet(x,y);atPill('+'+more,x,y-6,'#5b6070','#fff',`bold 12px ${FONT_MONO}`);}
    else if(k===RT_PAL-1){atPallet(x,y);atPallet(x,y-7);atPallet(x,y-14);}}
  atPill('📦 ENTREPÔT · '+w+' en attente',(x0+x1)/2,y0-8,'#5a4636','#fff',`bold 12px ${FONT_MONO}`);
}
function rtHall(slots,now,people){
  const T=AT_TS;
  rtDepot(now);
  rtLate(people,rtDayBoard,1e6-1);
  const bx=23.4*T, by=16.2*T;atSofa(bx,by);rtLate(people,()=>atSofaFront(bx,by),by+10); // le banc
  atCoffee(26.6*T,15.9*T);atPlant(28.3*T,16.2*T);
  rtLate(people,()=>atPill('⇅ escalier · RDC',AT_W-74,RT_STAIR.y+RT_STAIR.h+22,'#5a4636','#fff',`bold 12px ${FONT_MONO}`),1e6);
}
// ---------- les équipes : dès qu'une PR a un bureau, ses cinq agents montent derrière Bernard, l'un après l'autre, et
// restent jusqu'au push ; le bureau 1 garde toujours la sienne (67-vie.js) ----------
let RT_LV=lvMem();
const RT_LV_H={x:AT_W-1.4*AT_TS,y:RT_LANE}, rtCrewId=(i,k)=>'b'+i+':'+k;
function rtCrewSpot(i,j){const g=RT_G[i], T=AT_TS, p=g.pts[j], lane={x:g.door.x,y:RT_LANE}, yy=g.y0+g.h-.9*T; // sous le tapis (la porte est en dessous)
  return {id:'d'+i+':'+j,path:[RT_LV_H,lane,{x:g.door.x,y:yy},{x:p.x,y:yy},p],dir:'down',seat:true};}
function rtCrewWant(slots){
  const want={};
  slots.forEach((r,i)=>{if(!r&&i!==0)return;let n=0;
    RT_POSTES.forEach((p,j)=>{if(p.gate)return;const id=rtCrewId(i,p.k);RT_LV.spec[id]={k:i*7+j,kit:'chirurgien'};want[id]={...rtCrewSpot(i,j),delay:.8*n++};});});
  return want;
}
// ---------- le boss : à son bureau, ou à la barrière ✋ du bureau qui attend depuis le plus longtemps ----------
function rtBoss(slots,now,dt,people){
  const boss=chars.find(c=>c.boss), {x:ox,y:F}=RT_DESK;
  atBossChair(ox,F); // le bureau du RDC, dans le couloir
  if(!boss){rtLate(people,()=>atBossDesk(ox,F,now,null),F);return;}
  const target=rtGateTarget(slots);let m=RT_MEM.boss;
  if(!m||REDUCED_MOTION&&m.target!==target){const p=target==null?rtHome():RT_G[target].gate;m=RT_MEM.boss={target,walk:atWalker([p]),arrived:true};}
  if(m.target!==target){const prev=m.arrived||m.target!=null?m.target:null;m.target=target;m.walk=atWalker(rtBossPath(m.walk.pos,target,prev),95);}
  m.arrived=atStep(m.walk,dt);
  const p=m.walk.pos;
  // rien ne l'attend : assis à son bureau, comme au RDC ; sinon debout, en route ou à la barrière
  if(m.arrived&&target==null)people.push([atSeatedBoss(boss,ox,F,'idle'),null,false,()=>atBossDesk(ox,F,now,boss)]);
  else{rtLate(people,()=>atBossDesk(ox,F,now,boss),F);
    const dir=m.arrived?'up':m.walk.dir;
    const c=Object.assign(Object.create(Object.getPrototypeOf(boss)),boss,{pos:{x:p.x,y:p.y},tile:null,dir,moving:!m.arrived,pose:'stand',present:true,_st:{st:'gate'}});
    people.push([c,null,false,()=>{if(m.arrived&&target!=null)atBubble(p.x,p.y-66,'✋ '+rtName(slots[target])+' : je valide ?',WAIT_TXT);}]);}
  RT_LIT.push(p);atHitRt('boss',p.x-16,p.y-56,32,60,{});
}
// ---------- Bernard : il monte une PR par l'escalier jusqu'à son bureau, et la redescend une fois poussée ----------
const RT_BERNARD_V=110;
function rtScenes(now,dt,people){
  for(const s of RT_MEM.scenes){
    if(!s.w){const g=RT_G[s.i];s.w=atWalker([RT_STAIRS,{x:RT_STAIRS.x,y:RT_LANE},{x:g.door.x,y:RT_LANE},{x:g.door.x,y:g.y0+g.h-12}],RT_BERNARD_V);s.phase='go';}
    const done=atStep(s.w,dt);
    if(done&&s.phase==='go'){s.phase='hand';s.t1=now;}
    if(s.phase==='hand'){const u=Math.min(1,(now-s.t1)/900), seen=s.kind==='arrive'?RT_MEM.seen[s.run]:null;
      if(seen)seen.fade=u;if(s.kind==='exit'&&RT_MEM.leaving[s.i])RT_MEM.leaving[s.i].carton=1-u;
      if(u>=1){s.phase='back';s.w=atWalker([{...s.w.pos},{x:s.w.pos.x,y:RT_LANE},{x:RT_STAIRS.x,y:RT_LANE},RT_STAIRS],RT_BERNARD_V);if(s.kind==='exit')RT_MEM.leaving[s.i]=null;}}
    if(s.phase==='back'&&atStep(s.w,dt))s.gone=true;
    const load=s.kind==='arrive'?s.phase==='go':s.phase==='back', b=atBernard(s.w.pos,s.w.dir,s.phase!=='hand');
    if(!s.gone)people.push([b,()=>atJack(s.w.pos.x,s.w.pos.y,s.w.dir,load),false,null]);
  }
  RT_MEM.scenes=RT_MEM.scenes.filter(s=>!s.gone);
}
// compare l'étage à ce qu'on a vu : une PR arrive (Bernard la monte), une PR part (il la redescend)
function rtDiff(now){
  const live=new Set(rtRooms().map(r=>r.run)), fresh=RT_MEM.fresh||REDUCED_MOTION, seen=RT_MEM.seen, slots=rtSlots();
  for(const [run,prev] of Object.entries(seen)){if(live.has(run))continue;delete seen[run];
    if(!fresh&&!RT_MEM.leaving[prev.i]){RT_MEM.leaving[prev.i]={carton:1};RT_MEM.scenes.push({kind:'exit',i:prev.i,t0:now});}}
  slots.forEach((r,i)=>{if(!r||seen[r.run])return;seen[r.run]={i,fade:fresh?1:0};if(!fresh)RT_MEM.scenes.push({kind:'arrive',i,run:r.run,t0:now});});
  RT_MEM.fresh=false;
}
// ---------- la nuit, comme au RDC (floorNight) : chaque bureau occupé s'allume ; la lampe du bureau du boss reste allumée ;
// hors des heures de bureau, la veilleuse ----------
const RT_NIGHT={};
function rtNight(slots,people,now){
  const T_=AT_TS, rooms=RT_G.map((z,i)=>[Math.round(z.x0/T_),Math.round(z.y0/T_),Math.round((z.x0+z.w)/T_)-1,Math.round((z.y0+z.h)/T_)-1,!!slots[i]]);
  floorNight(RT_NIGHT,{rooms,closed:!atOpen(),track:RT_LIT,spots:[...floorPeopleSpots(people),...RT_LIT.map(q=>({x:q.x,y:q.y-26,r:42,a:.95})),
    floorBossLamp(RT_DESK.x,RT_DESK.y),{x:AT_W-20,y:RT_LANE,r:1.6*T_,a:.45},exitHalo(RT_EXIT.x,RT_EXIT.y)]},now); // la porte de l'escalier
  if(RT_NIGHT.lv)exitSign(RT_EXIT.x,RT_EXIT.y);
}
// ---------- l'image ----------
const rtSig=()=>rtRooms().map(r=>r.run).join('|');
function renderRetours(now){
  const dt=(RT_MEM.last?Math.min(.1,(now-RT_MEM.last)/1000):0)*(typeof walkBoost==='function'?walkBoost():1);RT_MEM.last=now;
  if(!RT_BG)RT_BG=rtBackground();
  ctx.drawImage(RT_BG,0,0);atWindows(now,RT_WINDOWS);RT_HITS=[];RT_LIT=[];
  const live=rtLive(), jump=RT_MEM.lastT!=null&&(Math.abs(T-RT_MEM.lastT)>120e3||live!==RT_MEM.live);
  if(jump){RT_MEM.fresh=true;RT_MEM.scenes=[];RT_MEM.leaving=Array(RT_N).fill(null);RT_MEM.seen={};RT_LV.fresh=true;}
  RT_MEM.lastT=T;RT_MEM.live=live;
  const sig=rtSig();if(RT_MEM.sig!==sig||RT_MEM.fresh){RT_MEM.sig=sig;rtDiff(now);}
  const slots=rtSlots(), people=[];
  lvTick(RT_LV,now);RT_LV.f0=RT_LV.fresh;lvUpdate(RT_LV,rtCrewWant(slots),[RT_STAIRS,RT_LV_H],dt);
  slots.forEach((r,i)=>rtRoom(r,i,now,people));
  rtHall(slots,now,people);rtBoss(slots,now,dt,people);rtScenes(now,dt,people);
  lvDraw(RT_LV,people,now,p=>p.x>AT_W+8); // les équipes qui montent ou redescendent
  people.sort((a,b)=>a[0].pos.y-b[0].pos.y).forEach(([c,d,before,after])=>{if(d)d();if(c.sprite)drawChar(c,now);if(after)after();});
  stairDoor(RT_STAIR,people.map(q=>q[0].pos));
  rtNight(slots,people,now);
  if(RTSEL!=null){const i=slots.findIndex(r=>r&&r.run===RTSEL);if(i>=0){const z=RT_G[i];ctx.save();ctx.strokeStyle='#ffffff';ctx.lineWidth=3;ctx.setLineDash([8,6]);ctx.lineDashOffset=-now/60;ctx.strokeRect(z.x0+3,z.y0+3,z.w-6,z.h-6);ctx.restore();}}
  const b=chars.find(c=>c.boss);if(b&&sel===b.key&&RT_MEM.boss)selHalo(RT_MEM.boss.walk.pos.x,RT_MEM.boss.walk.pos.y-26,AT_W,AT_H);
  floorTitle();
}
function atHitRt(kind,x,y,w,h,ref){RT_HITS.push({kind,x,y,w,h,...ref});}
function rtHitAt(e){
  const r=cv.getBoundingClientRect(), mx=(e.clientX-r.left)*AT_W/r.width, my=(e.clientY-r.top)*AT_H/r.height, inn=h=>mx>=h.x&&mx<h.x+h.w&&my>=h.y&&my<h.y+h.h;
  for(let k=RT_HITS.length-1;k>=0;k--)if(RT_HITS[k].kind!=='room'&&inn(RT_HITS[k]))return RT_HITS[k];
  for(let k=RT_HITS.length-1;k>=0;k--)if(inn(RT_HITS[k]))return RT_HITS[k];
  return null;
}
// ---------- clic et survol ----------
function retoursClick(e){
  const h=rtHitAt(e);sel=null;SEL_BACK=[];
  if(h&&h.kind==='boss'){const b=chars.find(c=>c.boss);if(b){RTSEL=null;select(b.key);return;}}
  const slots=rtSlots(), r=h&&h.i!=null?slots[h.i]:null;
  RTSEL=r?r.run:null;RTPOSTE=r&&h.kind==='agent'?h.k:null;RTQ=!!h&&h.kind==='queue';
  if(h&&h.kind==='board'&&r)rtKbOpen(r.run);
  renderSide(true);
}
function retoursHover(e){
  const h=rtHitAt(e), slots=rtSlots(), r=h&&h.i!=null?slots[h.i]:null;let s='';
  if(h&&h.kind==='agent'){const p=RT_POSTES.find(x=>x.k===h.k), st=r?rtState(r,p)||'wait':'wait';s=p.i+' '+p.n+' · bureau '+(h.i+1)+(r?' · clic : son poste':'')+' · '+(p.gate?(st==='gate'?'les corrections t\'attendent : le boss vient valider':st==='ok'?'validé':'ta validation, avant le push'):r?RT_ST[st][1]:'bureau libre');}
  else if(h&&h.kind==='board')s=r?'Le Kanban des fils de '+rtName(r)+' : clic pour l\'ouvrir en grand':'Bureau '+(h.i+1)+' · libre';
  else if(h&&h.kind==='room')s=r?'Bureau '+(h.i+1)+' · '+rtName(r)+(r.title?' · '+r.title:'')+(rtWho(r)?' · de '+rtWho(r):'')+' · clic : la PR, son ticket, le Kanban':'Bureau '+(h.i+1)+' · libre';
  else if(h&&h.kind==='boss')s=(chars.find(c=>c.boss)||{}).name+' : valide les corrections (✋), une PR à la fois ; clic : sa fiche, comme au RDC';
  else if(h&&h.kind==='queue'){const it=h.item, n=rtDepotItems().length;
    s=it?(it.panne?'🧯 '+rtName(it)+' en panne à '+(RT_POSTES.find(p=>p.k===it.poste)||{n:it.poste||'?'}).n+' : relance « 🛠 Corriger »':'📦 '+rtName(it)+' attend un bureau libre'+(it.since?' depuis '+hm(ms(it.since)):''))+' · clic : l\'entrepôt'
      :n?'L\'entrepôt : '+plural(rtWaiting().length,'PR attend','PR attendent')+' un bureau libre · clic : la liste':'L\'entrepôt : aucune PR en attente';}
  cv.style.cursor=h&&(h.kind!=='queue'||rtDepotItems().length)?'pointer':'default';
  if(s){tip.style.display='block';tip.style.left=e.clientX+'px';tip.style.top=e.clientY+'px';tip.textContent=s;}else tip.style.display='none';
}
// ---------- la fenêtre Kanban d'un bureau : les fils en colonnes, le fil choisi à droite ----------
// la fenêtre large commune (openDialog, 47-fenetre.js) ; un clic sur un fil la redessine sur place, le focus sur ce fil
function rtKbClose(){if(DLG&&DLG.k==='rtkb')closeDialog();RT_KB=null;}
// textes d'un fil dans la fenêtre : un mot de 18 caractères ou plus (nom de test, classe, URL, constante) se coupe à ses
// frontières (minuscule puis Majuscule, après _ . / \ : # -), le reste de la ligne n'y touche pas ; découpé avant esc pour
// ne jamais couper une entité. rtRich : le code entre accents graves et les mots longs qui ressemblent à du code en pastille
const rtBrk=s=>String(s==null?'':s).split(/(\S{18,})/).map((p,i)=>i%2?p.split(/(?<=[a-z0-9])(?=[A-Z])|(?<=[_./\\:#-])(?=\w)/).map(esc).join('<wbr>'):esc(p)).join('');
const rtCode=w=>/[a-z][A-Z]|[_/\\.:#]/.test(w);
const rtRich=s=>String(s==null?'':s).split(/`([^`\n]+)`/).map((p,i)=>i%2?`<code>${rtBrk(p)}</code>`:
  p.split(/(\S{18,})/).map((q,j)=>j%2&&rtCode(q)?`<code>${rtBrk(q)}</code>`:rtBrk(q)).join('')).join('');
function rtKbFill(el,r){
  const f=(r.fils||[]).find(x=>x.id===RT_KB.fid), url=/^[\w.-]+\/[\w.-]+$/.test(String(r.repo||''))&&/^\d+$/.test(String(r.pr||''))?`https://github.com/${r.repo}/pull/${r.pr}/files`:null;
  el.innerHTML=`<div class="at-bar">${RT_POSTES.map(p=>{const s=rtState(r,p);return `<i class="${s?RT_ST[s][0]:''}" title="${esc(p.n+' : '+RT_ST[s||'wait'][1])}"></i>`;}).join('')}</div>
    <div class="rt-kbb"><div class="rt-cols">${RT_COLS.map(c=>{const l=(r.fils||[]).filter(x=>x.col===c.k);return `<div class="rt-col"><h4>${esc(c.n)} · ${l.length}</h4>${l.map(x=>`<button type="button" class="rt-card${x.cur?' cur':''}${f&&x.id===f.id?' on':''}" data-fil="${esc(x.id)}" aria-pressed="${!!(f&&x.id===f.id)}" style="--c:${c.c}"><span class="sctag${x.cur?' cur':''}">${x.cur?'🛠 en cours':'@'+esc(x.who||'?')}</span><span class="mono">${rtBrk(x.path||'')}${x.line?':'+x.line:''}</span><span class="rt-tx">${rtRich(x.text||'')}</span></button>`).join('')}</div>`;}).join('')}</div>
    <div class="rt-det">${f?`<div class="mono">${rtBrk(f.path||'')}${f.line?':'+f.line:''} · @${esc(f.who||'?')}</div><p>« ${rtRich(f.text||'')} »</p><p class="mut">${f.cur?'🛠 La correction traite ce fil en ce moment (le fil rouge sur le plan).':'Colonne : '+esc((RT_COLS.find(c=>c.k===f.col)||{}).n||'')}</p>${safeUrl(f.url)?`<a ${hrefOf(f.url)} target="_blank" rel="noopener">💬 Le commentaire sur GitHub ↗</a>`:''}`:'<p class="mut">Aucun fil.</p>'}
      ${url?`<a href="${url}" target="_blank" rel="noopener">↗ Ouvrir la PR sur GitHub</a>`:''}</div></div>`;
}
function rtKbOpen(run,fid){
  const r=rtSlots().find(x=>x&&x.run===run)||((RETOURS&&RETOURS.rooms)||[]).find(x=>x.run===run);if(!r)return;
  const cur=(r.fils||[]).find(f=>f.cur)||(r.fils||[])[0], kb={run,fid:fid||(cur&&cur.id)};
  const box=document.querySelector('.bp-modal[data-win="rtkb"]');
  if(box&&box.dataset.run===run){RT_KB=kb;const b=box.querySelector('.bp-body');rtKbFill(b,r);const on=b.querySelector('.rt-card.on');if(on)on.focus();return;}
  const sub=[r.title,rtWho(r)?'de '+rtWho(r):'',plural((r.fils||[]).length,'fil','fils')].filter(Boolean).join(' · ');
  // RT_KB se pose dans body : openDialog referme d'abord la fenêtre d'avant (son onClose)
  openDialog({k:'rtkb',wide:true,cls:'rt-win',title:'🛠 Kanban de '+rtName(r),sub,onClose:()=>{RT_KB=null;},body:el=>{
    RT_KB=kb;el.closest('.bp-modal').dataset.run=run;rtKbFill(el,r);
    el.addEventListener('click',e=>{const c=e.target.closest('[data-fil]');if(c&&RT_KB)rtKbOpen(RT_KB.run,c.dataset.fil);});}});
}
// ---------- panneau : les bureaux, la file, les pannes, la fiche d'un bureau ----------
const rtBar=r=>'<div class="at-bar">'+RT_POSTES.map(p=>{const s=rtState(r,p);return `<i class="${s?RT_ST[s][0]:''}" title="${esc(p.n+' : '+RT_ST[s||'wait'][1])}"></i>`;}).join('')+'</div>';
function rtTag(r){const c=rtCur(r);return r.gate?'<span class="at-tag wait">✋ t\'attend</span>':c&&rtState(r,c)==='err'?`<span class="at-tag bloq">🧯 ${esc(c.n)}</span>`:c?`<span class="at-tag run">${c.i} ${esc(c.n)}</span>`:'';}
const rtCounts=r=>RT_COLS.map(c=>rtCount(r,c.k)?`${esc(c.n)} ${rtCount(r,c.k)}`:'').filter(Boolean).join(' · ');
function retoursListHtml(slots){
  const rooms=slots.map((r,i)=>r&&{...r,_b:i+1}).filter(Boolean), q=rtWaiting(), pn=(RETOURS&&RETOURS.pannes)||[];
  return `<h2 class="at-h">🛠 Retours de PR <span class="cnt">${rooms.length}/${RT_N}</span></h2>`+
    (rooms.length?rooms.map(r=>`<button class="at-room" data-run="${esc(r.run)}"><span class="at-top"><span><span class="mut">Bureau ${r._b}</span> · <b class="mono">${esc(rtName(r))}</b>${rtWho(r)?' · '+esc(rtWho(r)):''}</span>${rtTag(r)}</span>
      <span class="at-title">${esc(r.title||'')}</span>${rtBar(r)}<span class="mut">${esc(rtCounts(r)||'fils à venir')} · depuis ${esc(hm(ms(r.since)))}</span></button>`).join('')
      :'<div class="note">Aucune PR en correction : les bureaux sont éteints. « 🛠 Corriger » sur une PR qui a des retours la fait monter ici.</div>')+
    (q.length?`<h2 class="at-h">📥 En attente <span class="cnt">${q.length}</span></h2>`+q.map(x=>`<div class="at-q"><b class="mono">${esc(rtName(x))}</b> <span class="mut">depuis ${esc(hm(ms(x.since)))}</span></div>`).join(''):'')+
    (pn.length?`<h2 class="at-h">🧯 En panne <span class="cnt">${pn.length}</span></h2>`+pn.map(x=>`<div class="at-q"><b class="mono">${esc(rtName(x))}</b> <span class="mut">arrêtée à ${esc((RT_POSTES.find(p=>p.k===x.poste)||{n:x.poste||'?'}).n)} : relance « 🛠 Corriger »</span></div>`).join(''):'');
}
const RT_PO={ok:'ok',run:'run',err:'err',gate:'wait'}, rtPosteRows=r=>RT_POSTES.map(p=>{const s=rtState(r,p);return {...p,s:RT_PO[s]||'',tag:s?RT_ST[s][1]:'',attr:`data-rtp="${p.k}" title="Sa fiche"`};}); // postesHtml, 51-scene.js
function retoursFicheHtml(r,i){
  return `<button class="at-back">‹ Les retours</button><div class="ap-l po-head"><span class="ap-k">${esc(rtName(r))}</span>${rtWho(r)?`<span class="ap-c">PR de ${esc(rtWho(r))}</span>`:''}</div>
    <div class="at-title big po-title">${esc(r.title||'')}</div>${postesHtml(rtPosteRows(r),{gate:!!r.gate,cap:'bureau '+(i+1),mid:'<div class="at-gate"></div>'})}${prLinksHtml(r.repo,r.pr,r.author,fkRun(r.url))}
    <div class="mut">${esc(rtCounts(r)||'Les fils arrivent avec la préparation.')}</div><button class="at-kb">🔍 Ouvrir le Kanban des fils</button>`;
}
// la fiche d'un poste (clic sur son agent) : ce qu'il fait de la PR ; la correction montre le fil en cours et son lien
const RT_ICO={a_traiter:'·',corrige:'✅',test:'🧪',laisse:'⏭',reponse:'💬'};
const rtFilRow=f=>`<div class="fk-row"><span>${RT_ICO[f.col]||'·'}</span><span class="mono">${esc((f.path||'?')+(f.line?':'+f.line:''))}</span>${safeUrl(f.url)?`<a class="k" ${hrefOf(f.url)} target="_blank" rel="noopener">↗</a>`:'<span></span>'}</div>`;
function rtPosteHtml(r,i,p){
  const s=rtState(r,p)||'wait', fils=r.fils||[], cur=fils.find(f=>f.cur)||(p.k==='fix'&&s==='run'?fils.find(f=>f.col==='a_traiter'):null), k=cur?fils.indexOf(cur)+1:0;
  let body='';
  if(p.k==='fix'){
    body=(cur?`<div class="fk-fold"><h4>Le fil en cours · ${k}/${fils.length}</h4><div class="mono">${esc((cur.path||'?')+(cur.line?':'+cur.line:''))} · @${esc(cur.who||'?')}</div><div class="at-box run">« ${esc(cur.text||'')} »</div>`+
      fkLinks([fkA(cur.url,'💬 Le commentaire ↗'),`<button type="button" class="lk" data-rtkb data-fil="${esc(cur.id)}">🗂 Dans le Kanban des fils</button>`])+'</div>':'')+
      (fils.some(f=>f.col!=='a_traiter')?`<div class="fk-fold"><h4>Déjà traités</h4>${fils.filter(f=>f.col!=='a_traiter').map(rtFilRow).join('')}</div>`:'')+
      rtFaitHtml(r);}
  else if(p.k==='prepare'||p.k==='diff'||p.k==='push')
    body=`<div class="fk-fold"><h4>${esc(rtCounts(r)||'Les fils arrivent avec la préparation.')}</h4>${fils.slice(0,8).map(rtFilRow).join('')}${fils.length>8?`<div class="mut">et ${fils.length-8} de plus : le Kanban des fils</div>`:''}</div>`;
  else if(p.k==='check')body=`<div class="fk-fold"><div class="mut">${s==='err'?'🧯 Contrôles rouges : le correctif est annulé, la PR attend une relance.':s==='ok'?'Contrôles verts.':'Le détail de chaque contrôle est dans le run.'}</div>${fkLinks([fkRun(r.url)])}</div>`;
  return `<button class="at-back">‹ Bureau ${i+1}</button><h2 class="at-h">${p.i} ${esc(p.n)} <span class="cnt">${esc(RT_ST[s][1])}</span></h2><div class="mut">${esc(p.d)} · ${esc(rtName(r))}</div>${body}`+
    (p.gate?'<div class="at-gate"></div>':'');
}
// la correction au travail : « Ce qu'il fait » ; finie (le run tourne encore) : ses dernières actions, repliées
function rtFaitHtml(r){const f=rtFait(r);if(!f)return '';
  if(!f.fini)return faitHtml(f,{base:'Dossier de travail de la PR et Kronn'});
  return `<section class="fa-do"><h3 class="fa-h">🛠 Sa correction <span class="fa-n">finie</span>${f.ag?`<span class="fa-ag">agent : ${esc(faAg(f.ag))}</span>`:''}</h3>`+
    (f.diff&&f.diff.n?`<div class="fa-lvl">${faFiles(f.diff,5)}</div>`:'')+
    (f.d&&(f.d.actions||[]).length?`<details class="fa-det"><summary>▸ Ses dernières actions ${faSrc('lu dans le journal de '+faAg(f.ag))}</summary><ol class="fa-acts">${f.d.actions.map(faAct).join('')}</ol></details>`:f.lu===false?faNone(f):'')+'</section>';}
function rtQueueHtml(){
  const q=rtWaiting(), pn=(RETOURS&&RETOURS.pannes)||[];
  const row=(x,sub)=>`<button type="button" class="fk-r" data-kbpr="${esc(x.repo+'#'+x.pr)}"><span class="k mono">${esc(fkShort(x.repo,x.pr))}</span><span class="mut">${sub}</span><span class="k">Kanban ›</span></button>`;
  return `<button class="at-back">‹ Les retours</button><h2 class="at-h">📦 L'entrepôt <span class="cnt">${q.length}</span></h2><div class="mut">Une palette par PR qui attend un bureau libre ; les pannes, en rouge, attendent une relance.</div>`+
    `<div class="fk-fold">${q.length?q.map(x=>row(x,'depuis '+hm(ms(x.since)))).join(''):'<div class="mut">Aucune PR en attente.</div>'}</div>`+
    (pn.length?`<div class="fk-fold"><h4>🧯 En panne</h4>${pn.map(x=>row(x,'arrêtée à '+esc((RT_POSTES.find(p=>p.k===x.poste)||{n:x.poste||'?'}).n))).join('')}</div>`:'');
}
const rtGateRun=r=>{if(!r.gate)return null;const g=GATES.find(x=>x.run===r.run);return {run:r.run,wf_name:g?g.wf_name:'Corriger les commentaires d\'une PR',_s:ms(r.since)};};
function drawRetoursSide(side){
  const boss=chars.find(c=>c.boss);
  if(sel!=null&&!(boss&&sel===boss.key)){setFloor(0);return;}
  if(sel!=null){drawSide(side);return;}
  const box=document.createElement('div');box.className='atelier';side.appendChild(box);
  const slots=rtSlots(), i=slots.findIndex(x=>x&&x.run===RTSEL), r=i>=0?slots[i]:null;
  const p=r&&RT_POSTES.find(x=>x.k===RTPOSTE);
  if(p){box.innerHTML=rtPosteHtml(r,i,p);box.querySelector('.at-back').addEventListener('click',()=>{RTPOSTE=null;renderSide(true);});
    const kb=box.querySelector('[data-rtkb]');if(kb)kb.addEventListener('click',()=>rtKbOpen(r.run,kb.dataset.fil));fkWire(box);
    const g=p.gate&&rtGateRun(r);if(g)gateCard(box.querySelector('.at-gate')||box,g,null);return;}
  if(r){box.innerHTML=retoursFicheHtml(r,i);roomScene(box,'Bureau '+(i+1)+' · Retours',rtPosteRows(r),{gate:!!r.gate,ask:"Mes corrections sont prêtes. Je t'attends.",sub:rtCounts(r)||''});box.querySelector('.at-back').addEventListener('click',()=>{RTSEL=null;RTPOSTE=null;renderSide(true);});
    box.querySelector('.at-kb').addEventListener('click',()=>rtKbOpen(r.run));fkWire(box);
    const g=rtGateRun(r);if(g)gateCard(box.querySelector('.at-gate')||box,g,null);return;}
  if(RTQ){box.innerHTML=rtQueueHtml();box.querySelector('.at-back').addEventListener('click',()=>{RTQ=false;renderSide(true);});fkWire(box);return;}
  box.innerHTML=retoursListHtml(slots);
  box.querySelectorAll('.at-room').forEach(b=>b.addEventListener('click',()=>{RTSEL=b.dataset.run;renderSide(true);}));
}
// ---------- mode TV : les bureaux à la place de « Qui fait quoi » ----------
function tvRetoursHtml(){
  const slots=rtSlots();
  return '<h2>Retours de PR</h2>'+slots.map((r,i)=>{
    if(!r)return `<div class="tw ag"><span class="wt"><span class="wn">Bureau ${i+1}<span class="ws">libre</span></span></span></div>`;
    const c=rtCur(r), st=r.gate?'gate':c&&rtState(r,c)==='err'?'error':'work';
    return `<div class="tw ag" style="--st:${ST_CSS[st]||'var(--idle)'}"><span class="wt"><span class="wn">Bureau ${i+1} · ${esc(rtName(r))}<span class="ws">${esc(r.gate?'t\'attend':c?c.i+' '+c.n:'')}</span></span>`+
      `<span class="ww">${esc(r.title||'')}${rtWho(r)?' · '+esc(rtWho(r)):''}</span>${rtBar(r)}</span></div>`;}).join('');
}
// ---------- la loupe (44-loupe.js) : une PR qui arrive, qui t'attend, qui part, un poste en panne ----------
function rtLoupeEvents(){
  const out=[], boss=chars.find(c=>c.boss), slots=rtSlots();
  const pt=(x,y)=>atPt(x,y,'','','x');
  const add=(k,id,label,pts)=>{pts[0].name=k==='rt_gate'?(boss?boss.name:'Le boss'):k==='rt_err'?'Les contrôles':'Bernard';pts.forEach(p=>{p._st={st:k,label};});out.push({id:k+':'+id,kind:k,cs:pts});};
  for(const s of RT_MEM.scenes){const g=RT_G[s.i], r=slots[s.i];add(s.kind==='arrive'?'rt_arrive':'rt_exit',s.i+':'+s.t0,(s.kind==='arrive'?'🛠 Une PR monte au 3e : ':'📤 Poussée : Bernard redescend la PR · ')+(r&&s.kind==='arrive'?rtName(r):'bureau '+(s.i+1)),[pt(g.door.x,RT_LANE),pt(g.pts[0].x,g.ry)]);}
  slots.forEach((r,i)=>{if(!r)return;const g=RT_G[i];
    if(r.gate)add('rt_gate',r.run,'✋ Les corrections de '+rtName(r)+' t\'attendent',[pt(g.gate.x,g.gate.y),pt(g.pts[3].x,g.pts[3].y)]);
    if(Object.values(r.states||{}).includes('err'))add('rt_err',r.run,'🧯 Un poste en panne · '+rtName(r),[pt(g.pts[1].x,g.pts[1].y),pt(g.pts[3].x,g.pts[3].y)]);});
  return out;
}
// ---------- le RDC : les moments de l'étage dans le fil (70-kpis-feed.js) et ses PR dans ⌘K (64-search.js) ----------
function rtGoto(run){
  if(!retoursOn())return;
  if(FLOOR!==3)setFloor(3);
  RTSEL=rtSlots().some(r=>r&&r.run===run)?run:null;SIDE_FOLDED=false;renderSide(true);
  const st=document.querySelector('.stage');if(st)st.scrollIntoView({behavior:SCROLL_BEHAVIOR,block:'start'});
}
function rtFeedEvents(t){
  if(!retoursOn())return [];
  const out=[];
  for(const e of rtEvents()){const a=ms(e.t);if(!a||a<DAY0||a>t)continue;
    const pr=`<b class="mono">${esc(rtName(e))}</b>`, txt={arrive:`🛠 ${pr} monte au 3e : correction des retours`,gate:`✋ Les corrections de ${pr} t'attendent au 3e`,
      push:`📤 ${pr} : corrections poussées, réponses postées`,panne:`🧯 ${pr} : ${esc((RT_POSTES.find(p=>p.k===e.poste)||{n:e.poste||'?'}).n)} en panne au 3e`}[e.k];
    if(txt)out.push({t:a,rt:e.run,fl:3,ty:{arrive:'pr',push:'pr',gate:'toi'}[e.k]||'agents',team:false,txt});
  }
  return out;
}
function rtSearchRows(q){
  if(!retoursOn()||!RETOURS)return [];
  const out=[];
  rtSlots().forEach((r,i)=>{if(!r)return;const c=rtCur(r), txt=`bureau ${i+1} · ${r.gate?'✋ t\'attend':c?c.i+' '+c.n:''}${r.title?' · '+r.title:''}`;
    if(srHit(q,[rtName(r),r.repo,r.title,rtWho(r),c?c.n:''].join(' ')))out.push({g:'3e étage',k:rtName(r),txt,go:()=>rtGoto(r.run)});});
  return out;
}
// ---------- scènes de l'étage pour la galerie (46-gallery.js) ----------
// Chacune joue sur une copie du relevé (rendue à la fin de la démonstration) ; à toute heure, sans PR en cours : la démo.
// pre : l'étage d'avant la scène (posé, sans rien rejouer)
function rtDemo(mut,pre){return s=>{const src=(RETOURS&&(RETOURS.rooms||[]).length)?RETOURS:retoursDemo(), d=JSON.parse(JSON.stringify(src));
  if(pre)pre(d);RETOURS=JSON.parse(JSON.stringify(d));const b=RT_MEM.boss;rtReset();RT_MEM.boss=b;RT_MEM.sig=rtSig();rtDiff(performance.now());loupeNoteSeen(); // l'étage d'avant la scène, posé : la scène est ce qui change ensuite
  mut(d,new Date(s).toISOString(),s);RETOURS=d;};}
function rtGalleryScenes(){
  const fam='3e étage', ok=true, out=[];
  out.push({fam,ico:'🛠',n:'Une PR monte au 3e',d:'Bernard sort de la porte de l\'escalier avec la PR et la monte au premier bureau libre ; la préparation récupère les fils',w:'« 🛠 Corriger » sur une PR qui a des retours',ok,
    play:{len:25e3,speed:1,setup:rtDemo((d,at)=>{d.rooms.push({run:'demo-fn',repo:'dm/site',pr:'2050',title:'Démonstration',author:'hollyflax',poste:'prepare',states:{prepare:'run'},since:at,fils:[]});},d=>{d.rooms=d.rooms.slice(0,RT_N-1);})}}); // un bureau libre avant la scène : rien ne part
  out.push({fam,ico:'📌',n:'Le Kanban avance',d:'La correction finit un fil : son post-it passe dans sa colonne, le fil rouge suit le suivant',w:'Chaque fil traité par l\'agent',ok,
    play:{len:12e3,speed:1,setup:rtDemo(d=>{const r=d.rooms.find(x=>x.poste==='fix');if(!r)return;const i=r.fils.findIndex(f=>f.cur);if(i<0)return;r.fils[i].cur=false;r.fils[i].col='corrige';const n=r.fils.find(f=>f.col==='a_traiter');if(n)n.cur=true;})}});
  out.push({fam,ico:'✋',n:'À toi de valider',d:'Le boss quitte son bureau du couloir et va à la barrière du bureau qui attend depuis le plus longtemps ; les autres attendent leur tour',w:'Les corrections attendent ta validation',ok,
    play:{len:20e3,speed:1,setup:rtDemo(d=>{for(const r of d.rooms)if(r.gate){r.gate=false;r.poste='diff';r.states={...r.states,gate:undefined,diff:'run'};}
      const r=d.rooms.find(x=>x.poste==='push')||d.rooms[0];if(r){r.gate=true;r.poste='gate';r.states={prepare:'ok',fix:'ok',check:'ok',diff:'ok',gate:'gate'};}RT_MEM.boss={target:null,walk:atWalker([rtHome()]),arrived:true};})}});
  out.push({fam,ico:'📤',n:'La PR est poussée',d:'Corrections poussées, réponses postées : Bernard vient chercher la PR et la redescend, le bureau s\'éteint',w:'Tu valides les corrections',ok,
    play:{len:25e3,speed:1,setup:rtDemo(d=>{const k=d.rooms.findIndex(x=>x.poste==='push');if(k>=0)d.rooms.splice(k,1);else d.rooms.shift();})}});
  out.push({fam,ico:'🧯',n:'Contrôles rouges',d:'Les contrôles du dépôt échouent : le correctif est annulé (fumée), la PR attend une relance',w:'La commande de contrôle du dépôt échoue',ok,
    play:{len:12e3,speed:1,setup:rtDemo(d=>{const r=d.rooms.find(x=>x.poste==='fix');if(r){r.poste='check';r.states={prepare:'ok',fix:'ok',check:'err'};r.fils.forEach(f=>{f.cur=false;});}})}});
  out.push({fam,ico:'🌙',n:'Le soir au 3e',d:'Le soir et le week-end, comme au RDC : chaque bureau occupé s\'allume comme une pièce, les bureaux libres restent dans l\'ombre, la lampe du boss reste allumée',w:'Hors des heures de bureau',ok,
    play:{len:20e3,speed:60,setup:s=>{const d=JSON.parse(JSON.stringify((RETOURS&&(RETOURS.rooms||[]).length)?RETOURS:retoursDemo()));d.rooms=d.rooms.slice(0,2);RETOURS=d;rtReset(); // un bureau libre, pour voir ceux qui restent éclairés
      const n=parisMidnight(s)+22.5*36e5;T=n;SCENE_DEMO.e=n+20e3*60;}}});
  return out;
}
