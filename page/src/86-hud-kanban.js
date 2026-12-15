// ---------- HUD · le Mur Kanban (📋, K) : le sprint en colonnes dans le panneau central (hud-kanban.css) ----------
// Les vraies colonnes (kanbanCols, 40-furniture.js), un onglet par personne (kbPeople, 63-kanban.js) et « Non assigné »,
// une carte par ticket (clé, points, composant, titre, portrait, sa PR) ; Déployé replié en bande. Un ticket ouvre sa
// fiche dans le volet du vrai Mur Kanban (openKanban) : ses boutons ◀ ▶ et « Lancer un workflow » y restent ; la bande
// Déployé ouvre le Mur entier.
const HKB_MAX=4;
let HKB_WHO='', HKB_TICK=null, HKB_SIG='';
function hkbCols(){
  const c=byKey[HKB_WHO], keys=c&&c.team?new Set(c.team.tickets.map(x=>x.key)):null;
  return kanbanCols().map(({k,list})=>({k,list:HKB_WHO==='-'?list.filter(x=>!x.owner):keys?list.filter(x=>keys.has(x.key)):list}));
}
function hkbCard(x){
  const t=tkComp(x.summary||''), ok=x.pid!=null?kbCharOf({id:x.pid}):'', o=ok&&byKey[ok], ro=kbReopened(x);
  const pr=prsOf(x.key).sort((a,b)=>(!!a.draft-!!b.draft)||(b.n-a.n))[0], rv=pr?(pr.draft?['brouillon','var(--idle)']:TK_REV[pr.review]||TK_REV.pending):null;
  const img=o?portraitUrl(o):'';
  return hudBtn('hkb-c'+(ro?' ro':''),(ro?'<span class="hkb-ro">↺ Réouvert</span>':'')+
    `<span class="hkb-k"><b>${esc(x.key)}</b>${x.points?`<em>${esc(x.points)} pts</em>`:''}</span>`+
    (t.comp?`<span class="hkb-cp">${esc(t.comp)}</span>`:'')+`<span class="hkb-t">${esc(t.title)}</span>`+
    `<span class="hkb-f">${img?`<img src="${img}" alt="">`:''}<span class="n">${esc(x.owner?String(x.owner).split(' ')[0]:'non assigné')}</span>`+
    (rv?`<span class="hkb-pr" style="--k:${rv[1]};color:${hudInk(rv[1])}" title="${esc(prNum(pr)+' · '+rv[0])}">#${esc(pr.n)}</span>`:'')+'</span>',
    `data-hkt="${esc(x.key)}" style="--c:${TCAT[x.cat].c}" title="Sa fiche et ses actions dans le Mur Kanban"`);
}
function hkbHtml(){
  if(!TEAM)return '<div class="immb-empty"><span class="e">📋</span><b>Données de l\'équipe pas encore publiées.</b></div>';
  if(HKB_WHO&&HKB_WHO!=='-'&&!byKey[HKB_WHO])HKB_WHO='';
  const cols=hkbCols(), all=kanbanCols(), un=(TEAM.unassigned||[]).length;
  const tab=(k,label,n,img)=>hudBtn('hkb-tab'+(HKB_WHO===k?' on':'')+(k?'':' all'),(img?`<img src="${img}" alt="">`:'')+`${esc(label)}<b>${n}</b>`,`data-hkw="${esc(k)}" aria-pressed="${HKB_WHO===k}"`);
  const tabs=`<div class="hkb-tabs" role="group" aria-label="Filtrer par personne">`+tab('','Tous',all.reduce((a,c)=>a+c.list.length,0))+
    kbPeople().map(c=>tab(c.key,c.name,c.team.tickets.length,portraitUrl(c))).join('')+(un?tab('-','Non assigné',un):'')+'</div>';
  const html=cols.filter(c=>c.k!=='done').map(({k,list})=>`<div class="hkb-col"><h5><i style="background:${TCAT[k].c}"></i><span>${esc(TCAT[k].t)}</span><b>${list.length}</b></h5>`+
    (list.length?list.slice(0,HKB_MAX).map(hkbCard).join('')+(list.length>HKB_MAX?`<div class="hkb-more">+ ${list.length-HKB_MAX} autre${list.length-HKB_MAX>1?'s':''}</div>`:''):'<div class="hkb-none">Rien</div>')+'</div>').join('');
  const done=(cols.find(c=>c.k==='done')||{list:[]}).list;
  return tabs+`<div class="hkb-w">${html}`+hudBtn('hkb-done',`<i style="background:${TCAT.done.c}"></i><span>${esc(TCAT.done.t)} · ${done.length}</span>`,`data-hkd="1" title="${esc(TCAT.done.t)} : ${done.length} tickets, dans le Mur Kanban"`)+'</div>'+
    `<div class="hkb-foot">Un ticket : sa fiche et ses actions dans le Mur Kanban · ${HKB_MAX} cartes par colonne ici, toutes dans le Mur · <kbd>K</kbd> ferme</div>`;
}
// les données reviennent chaque minute : le panneau ouvert se redessine si ses tickets ont changé
const hkbSig=()=>HKB_WHO+'|'+(TEAM?kanbanCols().map(c=>c.k+':'+c.list.map(x=>x.key+(x.status||'')).join(',')).join(';'):'')+'|'+(TEAM?JSON.stringify((TEAM.people||[]).map(p=>(p.prs||[]).map(x=>x.n+(x.review||'')+(x.draft?'d':'')))):'');
const hkbStop=()=>{if(HKB_TICK!=null&&typeof clearInterval==='function')clearInterval(HKB_TICK);HKB_TICK=null;};
function hkbFill(body){
  const y=body.scrollTop;HKB_SIG=hkbSig();body.innerHTML=hkbHtml();body.scrollTop=y;
  if(typeof pixHtml==='function')pixHtml(body);
}
function hkbClick(e,body){
  const w=e.target.closest('[data-hkw]');if(w){HKB_WHO=w.dataset.hkw;hkbFill(body);return;}
  const c=e.target.closest('[data-hkt]'), d=e.target.closest('[data-hkd]');
  if(c||d){const who=HKB_WHO;immB.close();openKanban(c?{who,ticket:c.dataset.hkt}:{who});}
}
immB.register('kanban',{title:'Mur Kanban',icon:'📋',cls:'hkb-p',
  render(body){
    hkbFill(body);body.onclick=e=>hkbClick(e,body);
    hkbStop();
    if(typeof setInterval==='function')HKB_TICK=setInterval(()=>{if(HUD.panel!=='kanban')return hkbStop();if(hkbSig()!==HKB_SIG)hkbFill(body);},2000);
  },
  close:()=>hkbStop()
});
