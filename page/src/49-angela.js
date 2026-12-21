// ---------- Angela : le récap Temps passé IA, au RDC (modèle temps_ia, 47-tempsia.js) ----------
// L'agent qui incarne le cron temps_ia (team/agents.json, model « temps_ia » ; CFG.tempsia_wf). Le jeudi de la fin du
// sprint (ou ▶ Lancer depuis sa fiche), son run attend ta gate : elle va au bureau du boss et y pose un registre, sa bulle
// « ⏱ N pts à valider » y reste jusqu'à la gate décidée. Le fil dit quand le récap est prêt, puis quand il est posté. Sa
// scène « le registre » se joue dans la galerie du RDC (▶ voir), et la loupe la montre quand elle commence.
const ANGELA_FLAG='angela';
// la scène jouée maintenant (46-gallery.js) : SCENE_DEMO.flag 'angela', le personnage choisi dans SCENE_DEMO.angela
const angelaDemo=t=>!!(SCENE_DEMO&&SCENE_DEMO.flag===ANGELA_FLAG&&t>=SCENE_DEMO.s);
const angelaIs=c=>!!c&&!c.person&&!c.visitor&&!c.temp&&(!!CFG.tempsia_wf&&(c.wf||[]).includes(CFG.tempsia_wf)
  ||!!(SCENE_DEMO&&SCENE_DEMO.flag===ANGELA_FLAG&&SCENE_DEMO.angela===c.key));
const angelaChar=()=>chars.find(c=>!c.person&&!c.visitor&&!c.temp&&!!CFG.tempsia_wf&&(c.wf||[]).includes(CFG.tempsia_wf))||null;
// le personnage de la scène de la galerie : Angela si le récap est installé, sinon le personnage de casting « angela » (démo)
const angelaScene=()=>angelaChar()||chars.find(c=>c.key==='angela'&&!c.person&&!c.visitor)||null;
const angelaRun=r=>!!r&&!!CFG.tempsia_wf&&String(r.wf||'').slice(0,8)===CFG.tempsia_wf;
// le récap d'un run (dataset temps_ia, 47-tempsia.js) : celui du run s'il est le même, sinon rien
const angelaRecap=r=>TI&&r&&TI.run===r.run?TI:null;
const angelaPts=x=>x?(x.points||x.points_proposes||0):0;
// son état (stateAt, 35-state.js) : à sa gate, au bureau du boss (zone gate), le registre posé et les points en bulle
function angelaState(c,s,t){
  if(angelaDemo(t))return {...s,st:'gate',zone:'gate',label:'Le récap du sprint 42 attend ta validation (5 lignes, ~10 h)',bubble:'⏱ 13 pts à valider',angela:{reg:true},big:true};
  if(!s||s.st!=='gate'||!angelaRun(s.run))return s;
  const x=angelaRecap(s.run), n=x?(x.lignes||[]).filter(l=>l.garder).length:0, p=angelaPts(x);
  return {...s,label:'Le récap'+(x&&x.sprint?' du sprint '+x.sprint:'')+' attend ta validation'+(x?' ('+plural(n,'ligne','lignes')+', '+tiDuree(x.minutes)+')':''),
    bubble:p?'⏱ '+p+' pts à valider':'⏱ Récap à valider',angela:{reg:true},big:true};
}
// le registre sur le bureau du boss : posé dès qu'elle y est arrivée, tant que sa gate attend
function angelaAfter(c){
  if(!c._st||!c._st.angela||!c._st.angela.reg||c.moving)return;
  const o=typeof furnAt==='function'&&furnAt('boss_desk');if(!o)return; // sur le plateau du bureau, à gauche du post-it du boss
  const x=21*TS-2+8+o.dx, y=9*TS-20+8+BOSS_DY+o.dy;
  R(ctx,x+1,y+1,16,10,'rgba(0,0,0,.35)'); // ombre
  R(ctx,x,y,16,10,'#2f5d3a');R(ctx,x,y,16,1,'#3f7a4c');R(ctx,x+7,y,2,10,'#1d3a24'); // couverture verte, dos
  for(const [dx,dy] of [[2,3],[10,3],[2,6],[10,6]])R(ctx,x+dx,y+dy,4,1,'#e8c35a'); // lignes dorées
  R(ctx,x+16,y+1,1,8,'#f4ecd8'); // la tranche des pages
}
// ---------- sa fiche (drawSide, 50-panel.js) : maintenant, son programme, ▶ Lancer ; le tri si sa gate attend ----------
function angelaBlock(side,c){
  if(!angelaIs(c)||!CFG.tempsia_wf)return;
  const box=document.createElement('div');box.className='block angela';
  const h=document.createElement('div');h.className='la-h';h.textContent='⏱ Temps passé IA';box.appendChild(h);
  const st=c._st||{}, x=TI;
  const p=document.createElement('p');p.className='ag-now';
  p.innerHTML='<b>Maintenant</b> '+esc(st.angela?st.label:x&&x.statut==='poste'?'Récap posté dans '+((x.ticket||{}).key||'le ticket')+' · '+angelaPts(x)+' pts':'Attend la fin du sprint');
  box.appendChild(p);
  const cr=((DATA&&DATA.crons)||[]).find(k=>String(k.wf).slice(0,8)===CFG.tempsia_wf), nx=cr&&cronNext(cr.schedule,T,cronLocal(cr.wf));
  const q=document.createElement('p');q.className='ag-prog';
  q.innerHTML='<b>Son programme</b> Le jeudi à 15 h, la semaine de fin de sprint'+(nx?' <small>(prochain passage '+esc(whenTxt(nx,T,1))+' : rien si ce n\'est pas la fin du sprint)</small>':'');
  box.appendChild(q);
  if(tiOpenable()){const b=document.createElement('button');b.type='button';b.className='on';b.textContent='🗂 Ouvrir le tri';b.onclick=()=>tiOpen();box.appendChild(b);}
  const w=ACTIONS.relaunch&&!TV&&RELAUNCH.find(r=>r.bureau==='temps_ia');
  if(w){const host=document.createElement('div');host.className='relaunch rl-card';host.setAttribute('data-kronn-action-slot-host','');
    host.innerHTML='<div class="rl-n">Lancer le récap maintenant</div><div class="rl-s">Rien à remplir. Le garde-fou s\'applique : rien si le ticket de suivi du sprint manque ou si son tableau est déjà rempli.</div>';
    rlTag(host,'Prêt','var(--env-green)'); // en carte de l'appli, comme ▶ Lancer des autres fiches (55-actions.js)
    relaunchBtn(host,w,c,'▶ Lancer','Le récap part tout de suite ; le tri t\'attendra dans « ✋ À toi ».');box.appendChild(host);}
  side.appendChild(box);
}
// ---------- le fil (70-kpis-feed.js) : le récap prêt (sa gate tri), puis posté (run réussi) ----------
function angelaFeedEvents(t){
  const c=angelaChar();if(!c)return [];
  const out=[];
  for(const r of c.runs||[]){
    if(!angelaRun(r))continue;
    const x=angelaRecap(r), tri=(r.steps||[]).find(s=>s.n==='tri'&&s.at&&ms(s.at)<=t);
    if(tri&&ms(tri.at)>=DAY0){const n=x?(x.lignes||[]).length:0;
      out.push({t:ms(tri.at),c,ty:'equipe',txt:`⏱ ${refWho(c)} a préparé le récap${x&&x.sprint?' du sprint '+esc(x.sprint):''}${x?' ('+plural(n,'ligne','lignes')+', '+tiDuree(x.minutes)+')':''} <small>temps passé IA</small>`});}
    const poste=(r.steps||[]).find(s=>s.n==='poste'&&s.s==='Success');
    const e=r.end?ms(r.end):null;
    if(poste&&e&&e>=DAY0&&e<=t)out.push({t:e,c,ty:'equipe',
      txt:`⏱ ${refWho(c)} : posté dans ${esc((x&&x.ticket&&x.ticket.key)||'le ticket de suivi')}${x?' · '+angelaPts(x)+' pts':''} <small>temps passé IA</small>`});
  }
  return out;
}
