// ---------- visite guidée de la démo publique : DM-7305 du Kanban à la prod, en huit étapes, dans la vraie page ----------
// Assemblée par tools/demo.py seulement, juste avant 90-boot.js : jamais dans la page d'une installation. ?etape=1 à 8 :
// l'étape de départ. i : l'étape montrée, -1 une fois la visite finie.
const VISITE=window.VISITE={i:-1,n:0};
const vOn=()=>VISITE.i>=0, vTel=()=>innerWidth<=700; // au téléphone, pas la place d'une bulle : un dialogue en bas
const vAt=h=>DAY0+h*36e5, vIso=t=>new Date(t).toISOString(), vOk=(...k)=>Object.fromEntries(k.map(x=>[x,'ok']));
const V_MEP_WF='7a1c0002-0000-5000-8000-000000000002', V_LIEN='Lien « Gérer mon consentement »';
const vTicket=()=>TEAM_BASE.people.flatMap(p=>p.tickets).find(x=>x.key==='DM-7305');
const V_MSG={
  gate_plan:'🟠 TON PLAN · DM-7305 · mode complet\nAjouter le lien « Gérer mon consentement » au pied de page : 1 lot, 2 fichiers.\n\n▸ Ce que je vais faire\n• Ajouter le lien au gabarit du pied de page\n• Ouvrir le panneau de consentement au clic\n• Écrire le test qui le vérifie',
  gate_pr:'🟢 PR BROUILLON · DM-7305 · site-web#2061\nLe lien est en place et testé. Un aller-retour au code, une remarque de revue corrigée.',
  gate_prod:'🟢 STAGING EN LIGNE · DM-7305 · 17.123.0\nLe lien marche sur le staging. On passe en prod ?'};
const V_BTN={gate_plan:'✅ Valider le plan',gate_pr:'✅ Valider la PR',gate_prod:'✅ Valider la mise en prod'};

// l'état de tout le bureau à une étape : heure, ticket (Kanban), salle de la chaîne (1er), validation en attente, mise en
// prod (mep : 'attend' le feu vert, ou 'faite'). Chaque étape repart de zéro : revenir en arrière donne la même image.
let V_OFFICE=null;
function vEtat(h,{cat,status,room,gate,mep}){
  V_OFFICE=V_OFFICE||OFFICE;setMode('pause');T=vAt(h);
  const prod=gate==='gate_prod', tk=vTicket(), auteur=TEAM_BASE.people.find(p=>p.tickets.includes(tk));
  Object.assign(tk,{cat,status,updated:vIso(T)});
  const rooms=room?[{run:'v1',ticket:'DM-7305',title:V_LIEN+' dans le pied de page',repo:'site-web',since:vIso(T-50*60e3),tour:null,...room,...(gate?{gate}:{})}]:[];
  ATELIER={generated_at:vIso(T),rooms,queue:[],pannes:[],livres:0,runs:[],
    events:rooms.map(r=>({run:r.run,ticket:r.ticket,repo:r.repo,title:r.title,t:r.since,k:'arrive'})), // rien de plus tard : l'état est pris tel quel
    jour:{tickets:1,cours:rooms.length,sortis:mep==='faite'?1:0,pannes:0,reprises:0,tok:room?room.tok:mep?148e3:0}};
  GATES=gate?[{run:prod?'v2':'v1',wf:prod?V_MEP_WF:'demo-chaine',wf_name:prod?'Mise en prod d\'une PR':'Implémenter un ticket',gate,since:vIso(T-4*60e3),message:V_MSG[gate]}]:[];
  OFFICE={...V_OFFICE,runs:mep==='attend'?[...V_OFFICE.runs,{wf:V_MEP_WF,wf_name:'Mise en prod d\'une PR',project:'site-web',trigger:'manual',run:'v2',status:'WaitingApproval',
    start:vIso(T-14*60e3),end:null,tok:0,parent:null,batch:[0,0,0],vars:{project:'site-web',jira_ticket_key:'DM-7305'},
    steps:[{n:'staging',k:'Exec',s:'Success',at:vIso(T-10*60e3),ms:36e4,tok:0},{n:'gate_prod',k:'Gate',s:'WaitingApproval',at:vIso(T-4*60e3),ms:0,tok:0}]}]:V_OFFICE.runs};
  ACTS={tickets:[{key:'DM-7305'}],prs:[],moves:[]};
  auteur.prs=cat==='deploy'?[{n:2061,title:'feat(DM-7305): '+V_LIEN,draft:false,review:'approved',url:'#',updated:vIso(T),created:vIso(T-36e5),keys:['DM-7305'],behind:0,base:'main',ci:'ok',head:'feat/DM-7305-consentement'}]:[];
  const dep=(a,b)=>({status:'completed',conclusion:'success',start:vIso(T-a*60e3),end:vIso(T-b*60e3),url:'#'});
  TEAM_BASE.meps=mep?[{tag:'17.123.0',name:'17.123.0 - DM-7305',ticket:'DM-7305',summary:V_LIEN,who:auteur.id,who_name:auteur.name,released:vIso(T-20*60e3),
    staging:dep(19,12),prod:mep==='faite'?dep(10,2):null}]:[];
  vCalme();refreshAll();needTeleport=true;
}
// rien d'autre ne se passe pendant la visite : ni PR au 3e, ni courrier, ni alerte, ni incident
function vCalme(){
  RETOURS={generated_at:vIso(T),postes:RT_POSTES.map(p=>p.k),rooms:[],queue:[],pannes:[],pousses:0,jour:{pousses:0,fils:0,tok:0,cours:0,pannes:0,semaine:0},events:[]};
  REDACTION=null;MAILS=null;KIOSQUE=null;OEIL=null;QUESTIONS=[];ABSENCES=null;TI=null;
  if(SUPPORT)SUPPORT={...SUPPORT,threads:[],calls:[]};
  if(STATUTS)STATUTS={...STATUTS,services:(STATUTS.services||[]).map(s=>({...s,incidents:[],etat:'ok'}))};
}
// l'étage change sans l'ascenseur (88-parallaxe.js) : la bulle arriverait sur un plan qui glisse. Le trajet est annulé avant sa
// première image ; le second appel, sur place, redessine la façade autour du plan
function vEtage(f){setFloor(f);if(PX.trans){PX.trans=null;setFloor(f);}}
const vAtelier=()=>{vEtage(1);ATSEL='v1';hudFiche('floor');renderSide(true);};

// ---------- ce que la bulle montre : un rectangle de la fenêtre, tiré du plan ou d'un élément ----------
const vPlan=(x,y,w,h)=>{const r=cv.getBoundingClientRect(),k=r.width/cv.width;return {left:r.left+x*k,top:r.top+y*k,width:w*k,height:h*k};};
const vCases=(x,y,w,h)=>()=>vPlan(x*TS,y*TS,w*TS,h*TS);
const vBoite=(e,p=0)=>{if(!e)return null;const r=e.getBoundingClientRect();return {left:r.left-p,top:r.top-p,width:r.width+2*p,height:r.height+2*p};};
const vPerso=k=>()=>{const c=byKey[k];return c&&c.pos?vPlan(c.pos.x-70,c.pos.y-90,140,115):null;};
const vValider=()=>document.querySelector('[data-visite="valider"]');

const V_CODE={poste:'code',etape:'code',tok:89e3,tour:'2/3',back:true,note:'🧪 un test échoue → retour au code',states:{...vOk('cadrage','gate','regles','securite'),tests:'bloq',code:'run'}};
const vFait=t=>{const s=x=>vIso(t-x*1e3);return {ag:'ClaudeCode',lu:true,poste:'code',k:{cat:'Edit',n:34,at:s(9)},
  diff:{n:2,plus:27,moins:3,encours:2,commits:[],l:[['templates/footer.html.twig',9,3,9],['tests/FooterConsentTest.php',18,0,64]]},
  d:{depuis:s(420),compte:{lecture:11,recherche:5,modification:4,commande:3},
    actions:[[s(9),'modification','templates/footer.html.twig'],[s(31),'lecture','tests/FooterConsentTest.php'],[s(64),'commande','phpunit'],[s(102),'recherche','openConsent']],
    phrases:['Le test attend un bouton, le gabarit posait un lien : je corrige le gabarit.','Je relance le test du pied de page.']}};};
// k : le nom de l'étape ; t, x : titre et texte ; go : pose la scène ; clic : ce que le visiteur clique dans la page pour
// avancer (cadre jaune) ; sp : ce que le cadre entoure, sans clic ; evite : ce que la bulle ne doit pas couvrir ;
// tel : au téléphone, le tiroir couvre le plan ; un autre texte (x) et un élément du tiroir (el) à la place de sp ;
// cote : le côté essayé d'abord ; fiche : le tiroir reste ouvert d'une étape à l'autre ; lit : et il reste éclairé
const V_STEPS=[
  {k:'Équipe',t:'Bienvenue au Bureau',x:'Ici travaillent des collègues et des agents IA (ceux en hologramme, ou avec un petit robot à l\'épaule). Au milieu, c\'est Rémi, le boss. Le temps de la visite, tu prends sa place.',
    go(){vEtat(10.9,{cat:'todo',status:'À faire'});vEtage(0);},sp:vCases(20,6.6,7,4.4)},
  {k:'Ticket',t:'Un ticket attend',x:'DM-7305 : ajouter le lien « Gérer mon consentement » au pied de page. Clique sur sa carte pour le confier à l\'atelier.',cote:'bas',clic:()=>document.querySelector('[data-hkt="DM-7305"]'),
    go(){vEtat(10.95,{cat:'todo',status:'À faire'});vEtage(0);immB.open('kanban');}},
  {k:'Plan',fiche:true,t:'L\'agent propose, tu décides',x:'Il a écrit son plan et s\'arrête là. Rien n\'est codé tant que tu n\'as pas dit oui. Clique sur « Valider le plan ».',clic:vValider,
    go(){vEtat(11.1,{cat:'doing',status:'En cours',gate:'gate_plan',room:{poste:'gate',tok:21e3,states:{...vOk('cadrage'),gate:'wait'},note:'✋ ton plan'}});vAtelier();}},
  {k:'Code',fiche:true,lit:true,t:'Les agents codent',x:'Un test a échoué : le ticket est reparti tout seul au code. À droite, tu suis en direct ce que fait l\'agent.',
    go(){const t=vAt(11.5);vEtat(11.5,{cat:'doing',status:'En cours',room:{...V_CODE,act:{cat:'Edit',n:34,at:vIso(t-9e3)},fait:vFait(t)}});vAtelier();AT_PICK={kind:'agent',i:0,k:'code'};renderSide(true);},
    sp:vCases(.25,4.4,13,8.6),
    tel:{x:'Un test a échoué : le ticket est reparti tout seul au code. Ici, tu suis en direct ce que fait l\'agent.',el:()=>document.querySelector('#immb-drawer .fa-do')}},
  {k:'Contrôles',fiche:true,t:'Tu peux tout vérifier',x:'Règles, sécurité, tests : tout est vert. Rustine, l\'agent Retours, a même corrigé la remarque laissée sur la PR. Clique sur « Valider la PR ».',qui:'rustine',clic:vValider,
    go(){vEtat(12.1,{cat:'review',status:'To Review',gate:'gate_pr',room:{poste:'retours',tok:148e3,tour:'2/3',states:vOk('cadrage','gate','code','regles','securite','tests','perf','besoin','doc','pr','revue_pr','retours'),note:'✋ relire la PR'}});vAtelier();}},
  {k:'Départ',t:'Prêt à partir',x:'Le ticket est testé et passe dans « À déployer ». Depuis sa fiche, clique sur « Mettre en prod ».',clic:()=>document.querySelector('[data-kronn-action="bureau-mep"]'),
    go(){vEtat(12.3,{cat:'deploy',status:'To Deploy'});vEtage(0);openTicket('DM-7305');}},
  {k:'Feu vert',fiche:true,t:'Dernier feu vert',x:'Fusée, l\'agent des mises en prod, a tout déployé sur le staging, puis s\'est arrêté. La prod ne part pas sans toi. Clique sur « Valider la mise en prod ».',qui:'fusee',clic:vValider,evite:()=>[vPerso('fusee')()],
    go(){vEtat(12.5,{cat:'deploy',status:'To Deploy',gate:'gate_prod',mep:'attend'});vEtage(0);tick(performance.now());select('fusee');}},
  {k:'En prod',t:'C\'est en prod, on fête ça',x:'DM-7305 est en ligne : le plateau TV s\'allume et Rémi sort le saxophone. À toi de te promener dans le bureau.',b:'Me promener',
    go(){vEtat(12.7,{cat:'done',status:'Deployed',mep:'faite'});vEtage(0);},sp:vCases(26.6,.3,6.6,6.5)}];
// ce que la bulle ne doit pas couvrir : le tiroir ouvert, et ce que l'étape nomme
const vEvite=s=>[s.fiche&&vBoite(document.getElementById('immb-drawer')),...(s.evite?s.evite():[])].filter(Boolean);
const vTiroir=s=>vTel()&&s.tel||null;
const vEl=s=>s.clic?s.clic():vTiroir(s)?s.tel.el():null; // l'élément montré ; null : un endroit du plan
const vCoupe=(a,b)=>{if(!a||!b)return a;const l=Math.max(a.left,b.left), t=Math.max(a.top,b.top);
  return {left:l,top:t,width:Math.max(0,Math.min(a.left+a.width,b.left+b.width)-l),height:Math.max(0,Math.min(a.top+a.height,b.top+b.height)-t)};};
const vCible=s=>s.clic?vBoite(vEl(s),4):vTiroir(s)?vCoupe(vBoite(vEl(s),10),vBoite(document.querySelector('#immb-drawer .immb-dbody'))):s.sp();

// ---------- passer d'une étape à l'autre ----------
// la loupe met l'heure en pause le temps de son médaillon : la fermer relance l'heure tout de suite
function vLoupe(){LOUPE.queue=[];if(LOUPE.cur)loupeHide();else if(LOUPE.resume){LOUPE.resume=false;if(mode==='pause')setMode('play');}}
// ce que le visiteur a pu laisser ouvert en se promenant : scène de la galerie, loupe, menu, recherche, fenêtre
function vRange(){
  if(SCENE_DEMO)demoEnd();if(HYPER)hyperEnd();if(EDIT)closeEditor();
  vLoupe(); // sinon elle relancerait l'heure pendant la visite
  if(HQ.open)hqClose();if(HUD.menu)immB.menu(false);HUD.collapsed=new Set(['map','toi']);
  if(document.querySelector('.bp-modal'))closeDialog(false);
  document.getElementById('vz-re')?.remove();
}
// La page change d'abord, sous le voile et la bulle d'avant ; dès que la cible ne bouge plus (trois images de suite, 1,2 s au
// plus), la bulle et le cadre passent à la nouvelle étape d'un seul coup : ni clignotement, ni bloc qui glisse.
VISITE.show=i=>{
  const s=V_STEPS[i], n=++VISITE.n;VISITE.i=i;
  if(!document.getElementById('vz'))vCadre();
  document.body.classList.add('vz-att');vRange();
  if(!s.fiche)hudFiche(null);
  immB.close();HUD.seen.clear();s.go();document.getElementById('vz').inert=false; // une fenêtre fermée à l'instant a pu le geler
  hudRender();
  const t0=performance.now();let last='',same=0,vu=null;
  const pose=()=>{
    if(VISITE.n!==n||!vOn())return;
    const b=vEl(s);if(b&&b!==vu){b.scrollIntoView({block:s.clic?'center':'start'});vu=b;}
    const r=vCible(s), k=r?[r.left,r.top,r.width,r.height].map(Math.round).join():'';same=k&&k===last?same+1:0;last=k;
    if(same<3&&performance.now()-t0<1200)return requestAnimationFrame(pose);
    vDraw();document.body.classList.remove('vz-att');};
  requestAnimationFrame(pose);
};
VISITE.next=()=>VISITE.i===V_STEPS.length-1?VISITE.fin():VISITE.show(VISITE.i+1);
VISITE.fin=()=>{VISITE.i=-1;VISITE.n++;document.body.classList.remove('vz','vz-lit','vz-att','vz-tel');
  for(const id of ['vz','vz-sp','vz-re'])document.getElementById(id)?.remove();
  setSpeed(1);setMode('play'); // la journée reprend à l'heure de l'étape quittée
  const b=document.createElement('button');b.type='button';b.id='vz-re';b.textContent='Revoir la visite';document.body.append(b);};
VISITE.start=()=>{
  applySkin('darkmode');
  const e=+new URLSearchParams(location.search).get('etape')||1;
  VISITE.show(Math.max(1,Math.min(V_STEPS.length,e))-1);
};

// ---------- la bulle et son cadre ----------
let V_POSE=null; // {r, x, y} : la cible et la bulle telles que posées ; la bulle ne bouge que si la cible bouge
function vCadre(){
  const d=document.createElement('div'), c=document.createElement('div');
  d.id='vz';d.tabIndex=-1;d.setAttribute('role','dialog');d.setAttribute('aria-labelledby','vz-h');d.setAttribute('aria-describedby','vz-x');
  c.id='vz-sp';c.style.display='none';d.style.visibility='hidden';document.body.append(d,c);document.body.classList.add('vz');
  d.addEventListener('click',e=>{const a=e.target.closest('[data-vz]');if(!a)return;const k=a.dataset.vz;
    if(k==='next')VISITE.next();else if(k==='fin')VISITE.fin();else VISITE.show(k==='prev'?VISITE.i-1:+k);});
  const suit=()=>{if(!d.isConnected)return;if(!document.body.classList.contains('vz-att'))vPlace();requestAnimationFrame(suit);};
  requestAnimationFrame(suit);
}
const vTypo=t=>esc(t).replace(/« /g,'«\u00a0').replace(/ »/g,'\u00a0»');
function vDraw(){
  const d=document.getElementById('vz'), i=VISITE.i, s=V_STEPS[i], qui=s.qui&&byKey[s.qui];
  const f=(qui&&(mtFace(qui)||portraitUrl(qui)))||portraitUrl(chars.find(c=>c.boss)); // au téléphone : le visage de l'agent dont on parle
  d.innerHTML=`<div class="vz-st">${V_STEPS.map((x,j)=>`<button type="button" data-vz="${j}"${j===i?' aria-current="step"':''}${j>i?' disabled':''} class="${j<i?'ok':''}" aria-label="Étape ${j+1} : ${x.k}" title="${x.k}"></button>`).join('')}`+
    `<button type="button" class="vz-q" data-vz="fin" aria-label="Quitter la visite" title="Quitter la visite">×</button></div>`+
    `<div class="vz-b">${f?`<img src="${f}" alt="">`:''}<div class="vz-t"><small class="vz-k">Étape ${i+1} sur ${V_STEPS.length} · ${s.k}</small><h2 id="vz-h">${vTypo(s.t)}</h2><p id="vz-x">${vTypo((vTiroir(s)||s).x)}</p></div>`+
    `<div class="vz-n">${i?'<button type="button" data-vz="prev">Retour</button>':''}${s.clic?'<span class="vz-w">À toi de cliquer</span>':`<button type="button" class="go" data-vz="next">${s.b||'Continuer'}</button>`}</div></div>`;
  V_POSE=null;vPlace();d.style.visibility='';d.focus({preventScroll:true});
}
const vSur=(a,b)=>!b?0:Math.max(0,Math.min(a.left+a.width,b.left+b.width)-Math.max(a.left,b.left))*Math.max(0,Math.min(a.top+a.height,b.top+b.height)-Math.max(a.top,b.top));
// la place d'une bulle w × h près de r : les quatre côtés, à trois hauteurs, dans l'ordre de préférence ; la première qui ne
// couvre ni la cible ni ce qu'il faut éviter (à gauche, aussi au-delà de ce qu'on évite), sinon celle qui en couvre le moins
function vChoix(r,w,h,W_,H_,evite=[],cote='droite'){
  const g=24, haut=64, bas=H_-h-16, y=[r.top+r.height/2-h/2,r.top,r.top+r.height-h,haut,bas], x=[r.left,r.left+r.width/2-w/2,r.left+r.width-w];
  const C={droite:y.map(v=>[r.left+r.width+g,v]),gauche:[r.left,...evite.map(e=>e.left).filter(v=>v<r.left)].flatMap(l=>y.map(v=>[l-w-g,v])),bas:x.map(v=>[v,r.top+r.height+18]),haut:x.map(v=>[v,r.top-h-18])};
  let best=null;
  for(const c of [cote,...Object.keys(C).filter(k=>k!==cote)])for(const [px,py] of C[c]){
    const b={left:Math.round(Math.max(12,Math.min(W_-w-12,px))),top:Math.round(Math.max(haut,Math.min(bas,py))),width:w,height:h};
    const loin=c==='droite'||c==='gauche'?Math.abs(b.left-px):Math.abs(b.top-py); // repoussée par le bord : ce côté n'a pas la place
    const k=vSur(b,r)*4+evite.reduce((a,e)=>a+vSur(b,e),0)+loin*1000;
    if(!best||k<best.k)best={...b,k};
    if(!k)return b;
  }
  return best;
}
function vPlace(){
  const s=V_STEPS[VISITE.i], c=document.getElementById('vz-sp'), d=document.getElementById('vz');if(!s||!c)return;
  const r=vCible(s);if(!r||!r.width)return; // cible redessinée à l'instant : le cadre reste où il est, le voile aussi
  const k=[r.left,r.top,r.width,r.height,innerWidth,innerHeight].map(Math.round), p=V_POSE;
  if(p&&k.every((v,j)=>Math.abs(v-p[j])<2))return;
  V_POSE=k;c.style.display='block';['left','top','width','height'].forEach((x,j)=>{c.style[x]=k[j]+'px';});
  const tel=vTel(), avant=document.body.classList.contains('vz-tel');document.body.classList.toggle('vz-tel',tel);
  document.body.classList.toggle('vz-lit',!!s.lit&&!tel); // au téléphone, le cadre est dans le tiroir : il passe devant
  if(tel!==avant&&s.tel)return vDraw(); // téléphone tourné : l'autre texte
  if(tel){d.style.left=d.style.top='';return;}
  const b=vChoix(r,d.offsetWidth,d.offsetHeight,innerWidth,innerHeight,vEvite(s),s.cote);
  d.style.left=b.left+'px';d.style.top=b.top+'px';
}

// ---------- pendant la visite, seul ce que montre le cadre jaune répond ----------
// posé sur window en capture, avant les écouteurs de la page : un clic ailleurs fait battre le cadre, rien d'autre
const vStop=e=>{e.preventDefault();e.stopImmediatePropagation();};
addEventListener('click',e=>{
  const lien=e.target.closest&&e.target.closest('a[href]');
  if(!vOn()&&e.target.closest?.('#vz-re')){vStop(e);return VISITE.show(0);} // avant hudOutside, qui garderait ce clic pour fermer un panneau
  if(!vOn()){if(lien&&/^https?:\/\/([\w-]+\.)*(github\.com\/papiers-volants|papiers-volants\.|localhost|[\w.-]+\.example\b)/.test(lien.href))e.preventDefault();return;} // adresses inventées de la démo
  if(document.body.classList.contains('vz-att'))return vStop(e);
  if(e.target.closest('#vz'))return;
  const s=V_STEPS[VISITE.i], b=s.clic&&s.clic();vStop(e);
  if(b&&b.contains(e.target))return VISITE.next();
  const q=document.getElementById('vz-sp');if(q){q.classList.remove('bat');void q.offsetWidth;q.classList.add('bat');}
},true);
// clavier : Entrée avance (la cible jaune comprise), ← → l'étape d'avant et la suivante, Échap quitte ; Tab reste au navigateur
addEventListener('keydown',e=>{
  if(!vOn()||e.key==='Tab'||e.metaKey||e.ctrlKey||e.altKey)return;
  const sur=document.activeElement?.closest?.('#vz button');
  if(sur&&(e.key==='Enter'||e.key===' '))return e.stopImmediatePropagation(); // le bouton de la bulle fait son clic
  vStop(e);if(e.repeat||document.body.classList.contains('vz-att'))return;
  if(e.key==='Escape')VISITE.fin();
  else if(e.key==='ArrowLeft'){if(VISITE.i)VISITE.show(VISITE.i-1);}
  else if(e.key==='Enter'||e.key==='ArrowRight'&&!V_STEPS[VISITE.i].clic)VISITE.next();
},true);

// ---------- la page sans Kronn : les boutons qui lanceraient un agent le disent, et rien ne part ----------
const V_NOTE='Démo : aucun vrai projet n\'est touché.';
kronnModal=function(host,btn){btn.addEventListener('click',()=>{
  if(host.querySelector('.vz-note'))return;
  const n=document.createElement('div');n.className='note vz-note';n.setAttribute('role','status');n.textContent='Dans ton Bureau, ce bouton lance un agent. '+V_NOTE;host.appendChild(n);});};
// la vraie carte de validation (55-actions.js), réduite à son oui : « Valider le plan », « la PR », « la mise en prod »
const vGateCard=gateCard, vSansEtape=t=>t.replace(/ · étape \S+$/,''); // « étape gate_plan » : un nom interne
gateCard=function(parent,run,who){
  vGateCard(parent,run,who);
  const nom=parent.lastElementChild?.querySelector('.gw');if(nom)nom.textContent=vSansEtape(nom.textContent);
  const g=GATES.find(x=>x.run===run.run), row=parent.lastElementChild?.querySelector('.gq');if(!g||!row||!V_BTN[g.gate])return;
  const [oui,...reste]=row.children;reste.forEach(x=>x.remove());
  const b=oui.querySelector('button');b.textContent=V_BTN[g.gate];b.dataset.visite='valider';
  row.nextElementSibling.textContent=V_NOTE;
};
// sur le plateau TV, les bulles (« 🎺 », « 🎉 », « 🚀 ») tombent sur le titre de l'écran : la scène se comprend sans elles
const vBubbleFor=bubbleFor;
bubbleFor=function(c,st,t,clock){return st.zone==='stage'?null:vBubbleFor(c,st,t,clock);};
setTimeout(VISITE.start,900); // le temps des portraits
