// ---------- HUD · L'équipe (👥, Q) : tout le monde en tuiles, ou « Qui fait quoi » (hud-equipe.css) ----------
// En tête : la vue (🎴 Tuiles | 📋 Qui fait quoi), la famille (Tous, Équipe, Agents, Visiteurs) et les onglets d'état
// (Tout, Au travail, T'attend, En panne, En réunion, Absents) avec leurs comptes ; l'état d'une tuile est son étiquette de
// scène (sceneTag, 51-scene.js), le télétravail compte au travail. Tuiles : l'équipe, les agents, les visiteurs du jour,
// puis « Le bureau » (Œil, Balrog, Nazgûl, canard, services, courrier, Support, post-it des crons, fiche de paie, plateau
// TV, employé du sprint), ceux que le plan porte ; clic : sa fiche dans le tiroir. « Qui fait quoi » : le vrai bandeau
// #who (renderWho, 72-whoboard.js), déplacé dans le panneau le temps de la vue, avec ses clics (fiche, poste d'un étage).
const HEQ={view:prefStr('immb:equipe','tiles')==='who'?'who':'tiles',fam:null,st:null};
let HEQ_TICK=null, HEQ_SIG='', HEQ_WHO=null; // HEQ_WHO : {box, parent, next, collapsed} pour rendre #who à sa place
const HEQ_TABS=[[null,'Tout','var(--muted)'],['work','Au travail','var(--ok)'],['wait','T\'attend','var(--warn)'],['err','En panne','var(--err)'],['meet','En réunion','var(--info)'],['abs','Absents','var(--idle)']];
const heqTag=c=>sceneTag(c,c._st||stateAt(c,T));
const heqSt=c=>{const k=heqTag(c)[1];return k==='tele'?'work':k||'';};
const heqPf=c=>{try{return portraitUrl(c)||'';}catch(e){return '';}};
// l'Œil : sa tour et son œil (oeFace, 69-oeil.js, 60 × 90), entière au milieu d'une toile carrée ; null sans tour
function heqOeil(){const f=oeFace();if(!f)return null;const c=document.createElement('canvas');c.width=c.height=90;
  const g=c.getContext('2d');g.imageSmoothingEnabled=false;g.drawImage(f,15,0);return c;}
// « Le bureau » : les objets et lieux du plan, avec leur état [texte, classe sctag] ; cv : leur portrait en toile
function heqObjects(){
  const o=[], on=oeilOn(), all=on?oeRound(T):[];
  if(on)o.push({k:'oeil',n:tx('L\'Œil'),r:tx('Gardien de tes PR'),cv:heqOeil,ico:'👁',bg:'lave',tag:all.length?[all.length+' pour toi','wait']:['Calme','']});
  if(BAL_CFG){const b=balStatus(T);o.push({k:'balrog',n:'Le Balrog',r:'Gardien des jetons',cv:()=>balPortrait(64),bg:'lave',tag:b.out?['Plus de jetons','err']:['Dans sa faille','abs']});}
  if(on){const z=nazStatus();o.push({k:'nazgul',n:'Le Nazgûl',r:tx('Messager de l\'Œil'),cv:()=>nazPortrait(64,true),tag:z.fly?['En vol','work']:[z.txt,'']});}
  o.push({k:'duck',n:'Le canard',r:'Il écoute',cv:()=>duckFace(64),ico:'🦆',bg:'mare',tag:['Dispo','']});
  if(STATUTS&&STATUTS.services&&STATUTS.services.length){const bad=svBad(T);o.push({k:'services',n:'Services',r:plural(STATUTS.services.length,'service extérieur','services extérieurs'),ico:'📡',tag:bad.length?[bad.length+' en panne','err']:['Au vert','work']});}
  for(const a of mailAccounts()){const n=a.ok?mailCount(a):0;o.push({k:'mail:'+a.id,n:'Courrier',r:a.label||a.id||'',ico:'📬',tag:!a.ok?['En erreur','err']:n?[plural(n,'mail','mails'),'wait']:['Vide','abs']});}
  if(supportOpenable())o.push({k:'support',n:'Support',r:'La console',ico:tx('🚒'),tag:['Ouverte','']});
  if(cronNoteRect()){const p=nextCrons()[0];o.push({k:'planning',n:'Le post-it',r:'Planning des crons',ico:'📌',tag:p?['Prochain '+hm(p.t),'']:['Plus rien','abs']});}
  if(PAYR)o.push({k:'paie',n:'Fiche de paie',r:'Les jetons des agents',ico:'💰',tag:null});
  if(TVR){let m=0;try{const d=dashData(T);m=d.prod?d.prod.done:0;}catch(e){}o.push({k:'tv',n:'Plateau TV',r:'Les mises en prod',ico:'🚀',tag:m?[plural(m,'MEP','MEP'),'meet']:['Calme','']});}
  if(EMPR)o.push({k:'emp',n:'Employé du sprint',r:'Le podium',ico:'🏆',tag:null});
  return o;
}
const heqObjSt=x=>x.tag?x.tag[1]:'';
function heqTile(c,team){
  const tg=heqTag(c), p=c.team, open=p?p.tickets.filter(x=>x.cat!=='done'):[], doing=open.find(x=>x.cat==='doing'), img=heqPf(c);
  return hudBtn('heq-c'+(tg[1]==='abs'?' abs':''),sceneTagHtml(tg)+(img?`<img class="pf" src="${img}" alt="">`:'<span class="pf"></span>')+`<span class="nm">${esc(c.name)}</span><span class="rl">${esc(c.role||'')}</span>`+
    (team?(doing?`<span class="tk">${esc(doing.key)}</span>`:`<span class="tk none">${open.length?plural(open.length,'ticket','tickets')+' à faire':'rien en cours'}</span>`)+
      (p?`<span class="heq-st"><i title="Tickets ouverts">🎫 <b>${open.length}</b></i><i title="PR ouvertes">⇡ <b>${(p.prs||[]).length}</b></i><i title="PR mergées">✓ <b>${(p.merged||[]).length}</b></i></span>`:''):''),
    `data-heq="${esc(c.key)}" title="Sa fiche"`);
}
const heqOtile=x=>hudBtn('heq-c'+(x.bg?' '+x.bg:'')+(heqObjSt(x)==='abs'?' abs':''),(x.tag?sceneTagHtml(x.tag):'')+`<span class="pf" data-heqcv="${esc(x.k)}">${x.ico||''}</span><span class="nm">${esc(x.n)}</span><span class="rl">${esc(x.r)}</span>`,`data-heq="${esc(x.k)}" title="Sa fiche"`);
function heqBar(counts){
  const seg=(k,v,l,on=HEQ[k]===v)=>hudBtn(on?'on':'',l,`data-heqo="${k}:${v==null?'':v}" aria-pressed="${on}"`);
  const fam0=HEQ.fam&&HEQ.fam.split(':')[0], fseg=(v,l)=>seg('fam',v,l,v==null?!HEQ.fam:fam0===v); // une famille d'agents garde « Agents » allumé
  return `<div class="heq-bar"><div class="heq-seg">${seg('view','tiles','🎴 Tuiles')}${seg('view','who','📋 Qui fait quoi')}</div>`+
    (HEQ.view==='tiles'?`<div class="heq-seg">${fseg(null,'Tous')}${fseg('team','Équipe')}${fseg('wf','⚙ Agents')}${fseg('vis','💬 Visiteurs')}</div>`+
      (fam0==='wf'?`<div class="heq-seg heq-af" role="group" aria-label="Famille d'agents">${seg('fam','wf','Tous les agents')}`+ // les familles d'agents (32-familles.js), comme l'ancien panneau
        AFAM_ORDER.map(k=>seg('fam','wf:'+k,`<i style="background:${AFAM[k].c}"></i>${AFAM[k].ico} ${AFAM[k].t}`)).join('')+'</div>':'')+
      `<div class="heq-tabs">${HEQ_TABS.map(([v,l,c])=>hudBtn('heq-tab'+(HEQ.st===v?' on':'')+(v&&!counts[v]?' z':''),`<i></i>${l}<b>${v?counts[v]||0:counts.all}</b>`,
        `style="--c:${c}" data-heqo="st:${v==null?'':v}" aria-pressed="${HEQ.st===v}"`)).join('')}</div>`:'')+'</div>';
}
// la vue Tuiles : renvoie {html, objs} (objs : les objets dont la toile se pose après coup)
function heqTilesHtml(){
  const P=chars.filter(c=>c.person), A=chars.filter(c=>(!c.person&&!c.visitor||cronGuest(c))&&c.wf&&c.wf.length), V=chars.filter(c=>c.visitor&&!c.guest), B=heqObjects();
  const [fam0,sub]=(HEQ.fam||'').split(':'), A1=sub?A.filter(c=>famKind(c)===sub):A; // « wf:page » : une seule famille d'agents
  const fam=[['team','L\'équipe',P,''],['wf',sub&&AFAM[sub]?AFAM[sub].t:'Les agents',A1,' heq-ag'],['vis','Les visiteurs du jour',V,'']].filter(g=>!fam0||g[0]===fam0);
  const pool=[...fam.flatMap(g=>g[2].map(heqSt)),...(HEQ.fam?[]:B.map(heqObjSt))], counts={all:pool.length};
  for(const s of pool)if(s)counts[s]=(counts[s]||0)+1;
  const keep=s=>!HEQ.st||s===HEQ.st;
  let h=heqBar(counts), any=false;
  for(const [k,t,l,cls] of fam){const f=l.filter(c=>keep(heqSt(c)));if(!f.length)continue;any=true;
    h+=`<div class="heq-sec">${t} <b>${f.length}</b></div><div class="heq-grid${cls}">${f.map(c=>heqTile(c,k==='team')).join('')}</div>`;}
  const objs=HEQ.fam?[]:B.filter(x=>keep(heqObjSt(x)));
  if(objs.length){any=true;h+=`<div class="heq-sec">🏢 Le bureau <b>${objs.length}</b></div><div class="heq-grid heq-obj">${objs.map(heqOtile).join('')}</div>`;}
  if(!any)h+='<div class="heq-none">Personne dans cet état.</div>';
  return {html:h,objs};
}
// #who revient à sa place dans la page (et son pli d'avant)
function heqWhoBack(){
  const w=HEQ_WHO;HEQ_WHO=null;if(!w)return;
  const box=w.box;
  if(box&&w.parent){w.parent.insertBefore(box,w.next&&w.next.parentNode===w.parent?w.next:null);}
  COLLAPSED.who=w.collapsed;WHO_SIG='';renderWho();
}
function heqFill(body){
  const y=body.scrollTop;
  if(HEQ.view==='who'){
    const box=document.getElementById('who');
    if(box&&!HEQ_WHO){HEQ_WHO={box,parent:box.parentNode,next:box.nextSibling,collapsed:!!COLLAPSED.who};}
    COLLAPSED.who=false;WHO_SIG='';renderWho();
    body.innerHTML=heqBar({all:0})+'<div class="heq-who"></div>';
    const w=body.querySelector('.heq-who');if(box&&w)w.appendChild(box);
    HEQ_SIG='who';
  }else{
    heqWhoBack();
    const {html,objs}=heqTilesHtml();HEQ_SIG=html;body.innerHTML=html;
    for(const s of body.querySelectorAll('[data-heqcv]')){const x=objs.find(o=>o.k===s.dataset.heqcv);let cv=null;try{cv=x&&x.cv&&x.cv();}catch(e){}
      if(cv){s.textContent='';cv.removeAttribute('style');s.appendChild(cv);}}
  }
  if(typeof pixHtml==='function')pixHtml(body);
  body.scrollTop=y;
}
function heqClick(e,body){
  const o=e.target.closest('[data-heqo]');
  if(o){const d=o.dataset.heqo, i=d.indexOf(':'), k=d.slice(0,i), v=d.slice(i+1);HEQ[k]=v||null;if(k==='view'){HEQ.view=v||'tiles';setPref('immb:equipe',HEQ.view);}
    if(k==='fam'){FILTER=HEQ.fam;if(!TV)NAMES=HEQ.fam?'all':'hover';} // comme le panneau de la page : la famille en avant sur le plan, avec ses noms
    heqFill(body);return;}
  const f=e.target.closest('[data-heq]');if(f){e.stopPropagation();const k=f.dataset.heq;immB.close();immB.fiche(k);}
}
const heqStop=()=>{if(HEQ_TICK!=null&&typeof clearInterval==='function')clearInterval(HEQ_TICK);HEQ_TICK=null;};
immB.register('equipe',{title:'L\'équipe',icon:'👥',cls:'heq-p',
  render(body){
    heqFill(body);body.onclick=e=>heqClick(e,body);heqStop();
    // les tuiles suivent les états (« Qui fait quoi » : la page redessine #who elle-même) ; un autre panneau ouvert par-dessus
    // (hudOpen n'appelle pas close) : #who revient à sa place au tour suivant
    if(typeof setInterval==='function')HEQ_TICK=setInterval(()=>{if(HUD.panel!=='equipe'){heqStop();heqWhoBack();return;}if(HEQ.view==='tiles'&&heqTilesHtml().html!==HEQ_SIG)heqFill(body);},2000);
  },
  close(){heqStop();heqWhoBack();}
});
