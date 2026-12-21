// ---------- Temps passé IA : le tri du récap de fin de sprint (modèle temps_ia) ----------
// Dataset temps_ia (workflows/temps_ia.py, publié par le récap puis par le tri) : {run, statut (tri, trie, poste, rien),
// ticket {key, summary, url}, sprint, lignes [{id, garder, date, workflow, action, detail, minutes, pr, preuves, raison,
// sessions, origines}], minutes, points_proposes, points}. La fenêtre (ouverte depuis la gate « tri » du récap) montre
// une carte de l'appli par ligne du tableau du ticket de suivi : la case pixel garde ou écarte, « ✏️ Modifier » ouvre le
// formulaire aux colonnes du ticket (Date, Workflow, Action, Détail) plus le temps, « ⧉ Fusionner » puis « ⧉ Fusionner
// ici » sur une autre carte en fait une seule (« ↩ Défaire » rend les deux), et la barre du bas choisit les points
// (proposés d'après le temps gardé, modifiables). « 💾 Enregistrer le tri » copie le code TPIA1 pour la carte Kronn du
// workflow « temps IA, tri », qui garde le tri et approuve la gate. Rien n'est posté dans Jira avant ta gate finale.
let TI=null, TI_ED=null; // TI_ED : {run, lignes, points (null : proposés), sel (fusion en cours), edit, n, sent}
const TI_ACTS={'Création':'var(--env-green)','Amélioration':'var(--env-blue)','Correction':'var(--env-red)','Cadrage':'var(--env-gold)','Réglage':'var(--sc-idle)'};
const TI_POINTS=[1,2,3,5,8,13,21], TI_SEUILS=[[60,1],[120,2],[210,3],[300,5],[420,8],[630,13]];
const TI_ACTIONS=Object.keys(TI_ACTS);
function readTempsIa(src){
  try{const d=dsOf(src,'temps_ia');return d&&typeof d.run==='string'&&Array.isArray(d.lignes)?{...d,lignes:d.lignes.filter(l=>l&&typeof l.id==='string')}:null;}catch(e){return null;}
}
const tiPoints=m=>{for(const [lim,p] of TI_SEUILS)if(m<lim)return p;return 21;};
function tiDuree(m){m=Math.round(m||0);if(m<60)return '~'+Math.max(m,5)+' min';const h=Math.floor(m/60),r=m%60;return '~'+h+' h'+(r>=10?' '+String(r).padStart(2,'0'):'');}
// la gate du tri de ce run attend encore (dataset gates) ; le récap de la démo, toujours
const tiOpenable=()=>!!TI&&TI.statut==='tri'&&(!!TI.demo||(GATES||[]).some(g=>g.run===TI.run&&g.gate==='tri'));
// l'état local du tri : repart du dataset quand le run change
function tiState(){
  if(!TI)return null;
  if(!TI_ED||TI_ED.run!==TI.run)TI_ED={run:TI.run,lignes:TI.lignes.map(l=>({...l,origines:[]})),points:null,sel:null,edit:null,n:0,sent:false};
  return TI_ED;
}
const tiKept=s=>s.lignes.filter(l=>l.garder);
const tiTotal=s=>tiKept(s).reduce((a,l)=>a+(+l.minutes||0),0);
const tiProposed=s=>tiTotal(s)?tiPoints(tiTotal(s)):0;
const tiChosen=s=>s.points||tiProposed(s);
function tiChange(s,f){f(s);s.n++;s.sent=false;tiRender();}
// deux cartes en une : la cible garde sa place, ses champs d'abord ; les origines (lignes du dataset) restent, pour Défaire
function tiMerge(s,src,dst){
  const a=s.lignes.find(l=>l.id===src), b=s.lignes.find(l=>l.id===dst);if(!a||!b||a===b)return;
  const rank=id=>TI.lignes.findIndex(l=>l.id===id); // l'ordre du récap : chronologique
  const parts=[...(b.origines.length?b.origines:[b.id]),...(a.origines.length?a.origines:[a.id])].sort((x,y)=>rank(x)-rank(y));
  const first=[a,b].sort((x,y)=>rank(x.origines[0]||x.id)-rank(y.origines[0]||y.id)), orig=parts.map(id=>TI.lignes[rank(id)]).filter(Boolean);
  const dates=[...new Set(orig.map(l=>l.date).filter(Boolean))], low=t=>t.charAt(0).toLowerCase()+t.slice(1);
  Object.assign(b,{garder:true,origines:parts,minutes:(+a.minutes||0)+(+b.minutes||0),workflow:first[0].workflow,action:first[0].action,
    date:dates.length>1?dates[0].replace(/\/.*$/,'')+' → '+dates[dates.length-1]:b.date,
    detail:first[0].detail+(first[1].detail&&!first[0].detail.includes(first[1].detail)?', '+low(first[1].detail):''),
    pr:[...new Set([first[0].pr,first[1].pr].filter(Boolean))].join(', '),preuves:[...new Set([first[0].preuves,first[1].preuves].filter(Boolean))].join(' · ')});
  s.lignes=s.lignes.filter(l=>l!==a);s.sel=null;
}
function tiUndo(s,id){
  const i=s.lignes.findIndex(l=>l.id===id);if(i<0)return;
  const back=s.lignes[i].origines.map(o=>({...TI.lignes.find(l=>l.id===o),origines:[]})).filter(l=>l.id);
  s.lignes.splice(i,1,...back);
}
const tiCode=s=>'TPIA1:'+btoa(unescape(encodeURIComponent(JSON.stringify({run:s.run,points:s.points||tiProposed(s),
  lignes:s.lignes.map(l=>({id:l.id,garder:!!l.garder,date:l.date,workflow:l.workflow,action:l.action,detail:l.detail,minutes:+l.minutes||0,pr:l.pr||'',origines:l.origines}))}))));

function tiOpen(){
  if(!TI)return;
  openDialog({k:'tempsia',title:'🗂 Temps passé IA'+(TI.sprint?' · Sprint '+TI.sprint:''),wide:true,cls:'ti-modal',
    sub:TI.statut==='tri'?'Ce que tu as fait sur l\'outillage IA pendant le sprint, hors des tickets. Rien n\'est posté avant ta gate.':null,
    body:el=>{el.innerHTML='<div class="ti-body"></div>';tiRender();}});
  const m=document.querySelector('.ti-modal');
  if(m)m.addEventListener('keydown',e=>{if(e.key==='Escape'&&TI_ED&&(TI_ED.sel||TI_ED.edit)){e.stopPropagation();e.preventDefault();TI_ED.sel=null;TI_ED.edit=null;tiRender();}},true);
}
function tiCard(s,l){
  const tag=s.sel===l.id?['À fusionner','var(--accent)','#fff']:[l.action||'?',TI_ACTS[l.action]||'var(--sc-idle)',/red/.test(TI_ACTS[l.action]||'')?'#fff':'#000'];
  const merging=!!s.sel, src=s.sel===l.id, ro=!tiOpenable();
  if(s.edit===l.id)return `<div class="ap-card ti-card ti-full" data-id="${esc(l.id)}"><span class="sctag" style="background:${tag[1]};color:${tag[2]}">${esc(tag[0])}</span>
    <div class="tk-ht">✏️ Modifier la ligne</div><div class="ti-form">
    <label>Date<input data-f="date" value="${esc(l.date||'')}" maxlength="20"></label><label>Workflow<input data-f="workflow" value="${esc(l.workflow||'')}" maxlength="80"></label>
    <label>Action<select data-f="action">${TI_ACTIONS.map(a=>`<option${a===l.action?' selected':''}>${a}</option>`).join('')}</select></label>
    <label class="ti-wide">Détail<input data-f="detail" value="${esc(l.detail||'')}" maxlength="300"></label>
    <label>Temps (min)<input data-f="minutes" type="number" min="5" max="1440" step="5" value="${Math.round(+l.minutes||0)}"></label></div>
    <div class="ap-l"><button type="button" class="on" data-px data-do="ok">✓ Valider</button><button type="button" data-px data-do="cancel">Annuler</button></div></div>`;
  const parts=l.origines.length?`<div class="ti-sub">${l.origines.map(o=>{const x=TI.lignes.find(y=>y.id===o)||{};return `↳ ${esc(x.date||'')} · ${esc(x.detail||'')} · ${tiDuree(x.minutes)}`;}).join('<br>')}</div>`:'';
  const acts=ro?'':merging?(src?'<button type="button" data-px data-do="cancel">Annuler</button>':'<button type="button" class="on" data-px data-do="here">⧉ Fusionner ici</button>')
    :`<button type="button" data-px data-do="edit">✏️ Modifier</button>`+(l.origines.length?'<button type="button" data-px data-do="undo">↩ Défaire</button>':'<button type="button" data-px data-do="merge">⧉ Fusionner</button>');
  return `<div class="ap-card ti-card${l.garder?'':' off'}${src?' src':''}${merging&&!src?' tgt':''}${l.origines.length?' ti-full':''}" data-id="${esc(l.id)}">`+
    `<span class="sctag" style="background:${tag[1]};color:${tag[2]}">${esc(tag[0])}</span>`+
    `<div class="ap-l"><button type="button" class="ti-ck${l.garder?' on':''}" role="checkbox" aria-checked="${l.garder?'true':'false'}" aria-label="Garder « ${esc(l.detail||'')} »"${ro||merging?' disabled':''} data-do="ck"></button>`+
    `${l.date?`<span class="ap-k">${esc(l.date)}</span>`:''}${l.workflow?`<span class="ap-c">${esc(l.workflow)}</span>`:''}<span class="ap-k ap-r">${tiDuree(l.minutes)}</span></div>`+
    `<div class="tk-ht">${l.origines.length?'⧉ ':''}${esc(l.detail||'')}</div>`+
    `${l.preuves||l.pr?`<div class="ap-cap">${esc([l.pr,l.preuves].filter(Boolean).join(' · '))}</div>`:''}`+
    `${!l.garder&&l.raison?`<div class="ap-cap ti-why">⚠ ${esc(l.raison)}</div>`:''}${parts}${acts?`<div class="ap-l">${acts}</div>`:''}</div>`;
}
function tiRender(){
  const body=document.querySelector('.ti-modal .ti-body');if(!body||!TI)return;
  const s=tiState(), ro=!tiOpenable(), key=TI.ticket&&TI.ticket.key||'';
  const tk=key?(TI.ticket.url?`<a href="${esc(TI.ticket.url)}" target="_blank" rel="noopener">${esc(key)}</a>`:esc(key)):'le ticket de suivi';
  if(TI.statut==='poste'){
    body.innerHTML=`<p class="ti-done">✓ Posté dans <b>${tk}</b> : ${plural(tiKept(TI).length,'ligne','lignes')}, ${tiDuree(TI.minutes)}, ${esc(String(TI.points||0))} pts (Story Points et Story Points AI).</p>`;return;}
  if(TI.statut==='rien'||!TI.lignes.length){body.innerHTML='<p class="ti-done">Rien à trier : le récap n\'a rien trouvé, ou le tableau du ticket était déjà rempli.</p>';return;}
  const isProp=l=>(TI.lignes.find(x=>x.id===(l.origines[0]||l.id))||{}).garder!==false;
  const sel=s.sel&&s.lignes.find(l=>l.id===s.sel);
  const grid=list=>`<div class="ti-grid">${list.map(l=>tiCard(s,l)).join('')||'<p class="td-empty">Rien ici.</p>'}</div>`;
  const total=tiTotal(s), pp=tiProposed(s), pts=tiChosen(s);
  body.innerHTML=`<div class="ti-top"><span>Ticket : <b>${tk}</b>${TI.ticket&&TI.ticket.summary?' · '+esc(TI.ticket.summary):''}</span><span>Repères : &lt; 1 h = 1 pt · ½ j = 3 · 1 j = 8 · 1 j ½ = 13 · au-delà 21</span></div>`+
    (TI.statut==='trie'?'<p class="ti-done">✓ Tri enregistré : la gate finale montre les lignes telles qu\'elles seront postées.</p>':ro?'<p class="hint">Le récap n\'attend plus de tri (gate décidée ou run arrêté) : lecture seule.</p>':'')+
    (sel?`<div class="ti-ban"><span>⧉ Avec quelle carte fusionner « ${esc(sel.detail||'')} » ? Clique « Fusionner ici » sur l'autre carte.</span><button type="button" data-px data-do="cancel">Annuler</button></div>`:'')+
    '<p class="ti-sec">Proposées par l\'archiviste</p>'+grid(s.lignes.filter(isProp))+
    (s.lignes.some(l=>!isProp(l))?'<p class="ti-sec">Écartées d\'office (à cocher si tu les gardes)</p>'+grid(s.lignes.filter(l=>!isProp(l))):'')+
    (ro?'':`<div class="td-save ti-save" data-kronn-action-slot-host><div class="td-save-row"><span class="ti-sum"><span>${plural(tiKept(s).length,'ligne','lignes')} · ${tiDuree(total)}</span>`+
    `<span class="ti-pts" role="group" aria-label="Points du sprint"><span>Points</span>${TI_POINTS.map(n=>`<button type="button" data-px data-pt="${n}"${n===pts?' class="on" aria-pressed="true"':' aria-pressed="false"'}>${n}</button>`).join('')}</span>`+
    (s.points&&s.points!==pp?`<span class="tag ti-mod">Modifié · proposé ${pp}</span><button type="button" data-px data-pt="0">↺ ${pp}</button>`:'<span class="tag">Proposé</span>')+
    `</span><span class="ti-sum"><span class="td-n">${s.n?'✏️ '+plural(s.n,'changement','changements'):'aucun changement'}</span>`+
    `<button type="button" class="on" data-px data-kronn-action="bureau-tempsia"${ACTIONS.temps_ia?'':' disabled title="Le workflow « temps IA, tri » n\'est pas installé"'}>💾 Enregistrer le tri</button></span></div><div class="hint"></div></div>`);
  if(ro)return;
  for(const c of body.querySelectorAll('.ti-card')){
    const id=c.dataset.id;
    for(const b of c.querySelectorAll('[data-do]'))b.onclick=()=>{const d=b.dataset.do;
      if(d==='ck')tiChange(s,x=>{const l=x.lignes.find(y=>y.id===id);l.garder=!l.garder;});
      else if(d==='edit'){s.edit=id;tiRender();const f=body.querySelector('.ti-form input');if(f)f.focus();}
      else if(d==='ok')tiChange(s,x=>{const l=x.lignes.find(y=>y.id===id);for(const f of c.querySelectorAll('[data-f]')){const v=f.value.trim();l[f.dataset.f]=f.dataset.f==='minutes'?Math.max(5,Math.min(1440,Math.round(+v||5))):v.replace(/\|/g,'/');}x.edit=null;});
      else if(d==='cancel'){s.sel=null;s.edit=null;tiRender();}
      else if(d==='merge'){s.sel=id;tiRender();}
      else if(d==='here')tiChange(s,x=>tiMerge(x,x.sel,id));
      else if(d==='undo')tiChange(s,x=>tiUndo(x,id));};
  }
  {const b=body.querySelector('.ti-ban [data-do="cancel"]');if(b)b.onclick=()=>{s.sel=null;tiRender();};}
  for(const b of body.querySelectorAll('[data-pt]'))b.onclick=()=>tiChange(s,x=>{const n=+b.dataset.pt;x.points=n&&n!==tiProposed(x)?n:null;});
  const host=body.querySelector('.ti-save'), save=host&&host.querySelector('[data-kronn-action]'), hint=host&&host.querySelector('.hint');
  if(save){
    if(s.sent)hint.innerHTML='<b style="color:var(--ok)">✓ Tri enregistré.</b> La gate finale arrive d\'ici une minute.';
    save.onclick=()=>{if(host.querySelector('[data-kronn-action-slot]'))return;codeHint(hint,tiCode(s),'Code du tri','rien à retoucher');};
    new MutationObserver(()=>{const st=save.getAttribute('data-kronn-action-state');
      if(st==='succeeded'&&!s.sent){s.sent=true;hint.innerHTML='<b style="color:var(--ok)">✓ Tri enregistré.</b> La gate finale arrive d\'ici une minute.';}
      else if(st==='failed')hint.innerHTML='<b style="color:var(--err)">Refusé :</b> le détail est dans la carte Kronn. Ton tri reste là.';
    }).observe(save,{attributes:true,attributeFilter:['data-kronn-action-state']});
  }
}
// nouvelles données : la fenêtre suit (sauf pendant un enregistrement : la carte Kronn reste en place)
function tempsIaArrived(d){
  TI=d;
  const box=document.querySelector('.ti-modal');
  if(box&&!box.querySelector('[data-kronn-action-slot]'))tiRender();
}
// démo (jeudi 1er octobre, Dunder Mifflin) : le récap du sprint en attente de tri, une ligne écartée d'office
function tempsIaDemo(){
  const l=(id,date,workflow,action,detail,minutes,pr,preuves,garder=true,raison='')=>({id,garder,date,workflow,action,detail,minutes,pr,preuves,raison,sessions:[id],origines:[]});
  const lignes=[l('L1','21/09','Le Bureau · ventes','Création','Relevé du chiffre des ventes de la veille sur l\'écran de l\'accueil',200,'PR #212','2 sessions'),
    l('L2','23/09','Le Bureau · papier','Amélioration','Alerte de stock du papier quand une ramette passe sous le seuil',180,'PR #215','3 sessions'),
    l('L3','24/09','Le Bureau · corriger une PR','Amélioration','Répondre aux fils de review depuis le workflow',90,'','1 session'),
    l('L4','25/09','Le Bureau · corriger une PR','Correction','Les réponses inline postées deux fois',40,'PR #218','1 session'),
    l('L5','30/09','Le Bureau · temps IA','Cadrage','Maquettes du récap de fin de sprint',90,'','1 session'),
    l('L6','28/09','Kronn','Réglage','Question sur la veille de l\'ordinateur',15,'','1 session',false,'pas de l\'outillage IA ?')];
  return {generated_at:new Date(DAY0+10.5*36e5).toISOString(),demo:true,run:'demo-temps-ia',statut:'tri',sprint:'42',
    ticket:{key:'DM-8240',summary:'[Suivi] Temps passé IA - Sprint 42 - Michael',url:''},lignes,minutes:600,points_proposes:13,points:13};
}
