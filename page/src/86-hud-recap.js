// ---------- le HUD : panneau Récap (☀, R, aussi au menu pause), écran de fin de niveau de la journée (hud-recap.css) ----------
// Le score depuis minuit vient de recapData (69-recap.js), les moments forts du fil en « Important » (feedView,
// 70-kpis-feed.js), ce qui reste à faire des validations, questions, PR et tickets en cours et échecs d'agents ;
// chaque reste mène où il se règle (la liste « À toi », ta fiche, le Kanban, la fiche de l'agent).
const HRC={body:null,tm:0,sig:'',moments:[],todo:[]};
const hrcKanban=()=>HUD.panels.kanban?hudOpen('kanban'):(hudClose(),openKanban());
function hrcData(){
  const d=recapData(T), fails=d.fails.reduce((a,x)=>a+x[1],0);
  const tiles=[['🚀','mises en prod',d.mepOk.length,d.mepKo.length?'ko':'ok',d.mepKo.length?[d.mepKo.length+' échec','err']:null],
    ['⇡','PR mergées',d.merged.length,'',null],['✓','tickets déployés',d.deployed.length,'ok',null],
    ['＋','nouveaux tickets',d.created.length,'',null],['👍','reviews approuvées',d.approved.length,'',null],
    ['✗','échecs d\'agents',fails,fails?'ko':'',d.alarms.length?['alarme','err']:null]];
  const good=d.mepOk.length+d.merged.length+d.deployed.length, stars=good>=8?3:good>=3?2:good?1:0;
  if(!FEED_EV.length)renderFeed();
  const moments=feedView(FEED_EV,'important').filter(e=>e.t<=T).slice(0,7);
  const people=TEAM?TEAM.people:[], doing=people.flatMap(p=>(p.tickets||[]).filter(x=>x.cat==='doing')), prs=people.flatMap(p=>p.prs||[]);
  const boss=chars.find(c=>c.boss)||chars.find(c=>c.person);
  const todo=[];
  if(d.gates)todo.push({e:'✋',t:plural(d.gates,'validation t\'attend','validations t\'attendent'),s:'Au bureau du boss et aux étages',go:'Décider',
    act:()=>{hudClose();hudCollapse('toi',false);}});
  if(d.asks)todo.push({e:'❓',t:plural(d.asks,'question pour toi','questions pour toi'),s:'Des discussions Kronn attendent ta réponse',go:'Répondre',
    act:()=>{hudClose();if(boss)select(boss.key);}});
  if(prs.length)todo.push({e:'👀',t:plural(prs.length,'PR ouverte','PR ouvertes'),s:prs.slice(0,3).map(prNum).join(', ')+(prs.length>3?'…':''),go:'Relire',act:hrcKanban});
  if(doing.length)todo.push({e:'🎫',t:plural(doing.length,'ticket en cours','tickets en cours'),s:doing.slice(0,3).map(x=>x.key).join(', ')+(doing.length>3?'…':''),go:'Kanban',act:hrcKanban});
  if(fails){const c=chars.find(x=>x.name===d.fails[0][0]&&!x.person&&!x.visitor);
    todo.push({e:'🛠',t:plural(fails,'échec à regarder','échecs à regarder'),s:d.fails.slice(0,3).map(([n,k])=>n+' ×'+k).join(', '),go:'Voir',
      act:()=>{hudClose();if(c)select(c.key);}});}
  return {d,tiles,stars,moments,todo};
}
function hrcHtml(R){
  const {tiles,stars,moments,todo}=R, sp=TEAM&&TEAM.sprint&&TEAM.sprint.name;
  const hier=!DEMO&&parisMidnight(Date.now())>R.d.since; // données encore d'hier (avant le premier cron du matin), comme renderRecap ; la démo est d'un jour figé
  return `<div class="rc"><div class="rc-top"><span class="sun">☀</span><div class="rc-tt"><h4>Ta journée${hier?' d\'hier':''} jusqu'à ${hm(T)}</h4><small>Depuis minuit${sp?' · sprint '+esc(sp):''}</small></div>`+
    `<span class="stars" title="${plural(stars,'étoile','étoiles')} : mises en prod, PR mergées, tickets déployés">${[0,1,2].map(i=>`<i class="${i<stars?'':'off'}">⭐</i>`).join('')}</span></div>`+
    `<div class="rc-tiles">${tiles.map(([e,l,n,c,tg])=>`<div class="rc-t ${c}">${tg?sceneTagHtml(tg):''}<span class="e">${e}</span><b>${n}</b><span>${esc(l)}</span></div>`).join('')}</div>`+
    `<div class="rc-cols"><div><div class="rc-h"><span>⚡ Moments forts</span><b>${moments.length}</b></div>`+
    (moments.length?moments.map((e,i)=>{const g=hfilWhere(e);
      return `<div class="rc-r${g?' hb-btn':''}" data-rcm="${i}"${g?` role="button" tabindex="0" title="Y aller : ${esc(g)}"`:''}><span class="tm">${hm(e.t)}</span><span class="x">${e.txt}</span></div>`;}).join('')
      :'<div class="rc-r"><span class="tm">--:--</span><span class="x">Rien de notable pour l\'instant.</span></div>')+
    `</div><div><div class="rc-h todo"><span>🎯 Il reste à faire</span><b>${todo.length}</b></div>`+
    (todo.length?todo.map((q,i)=>hudBtn('rc-q',`<span class="e">${q.e}</span><span><b>${esc(q.t)}</b><small>${esc(q.s)}</small></span><span class="go">${esc(q.go)}</span>`,`data-rcq="${i}"`)).join('')
      :'<div class="rc-q"><span class="e">🏖</span><span><b>Plus rien</b><small>Tout est fait pour aujourd\'hui</small></span><span></span></div>')+
    `</div></div><div class="rc-foot"><kbd>F</kbd> tout le fil · <kbd>H</kbd> rejouer la journée · <kbd>Échap</kbd> fermer</div></div>`;
}
function hrcClick(ev){
  const lk=ev.target.closest('.lk');
  if(lk){if(hfilLink(lk))ev.preventDefault();return;}
  const b=ev.target.closest('[data-rcq],[data-rcm]');if(!b)return;
  ev.preventDefault();ev.stopPropagation();
  if(b.dataset.rcq!=null){const q=HRC.todo[+b.dataset.rcq];if(q)q.act();}
  else{const e=HRC.moments[+b.dataset.rcm];if(e&&hfilWhere(e))hfilGo(e);}
}
function hrcFill(force){
  const body=HRC.body;if(!body)return;
  const R=hrcData(), html=hrcHtml(R);
  HRC.moments=R.moments;HRC.todo=R.todo;
  if(!force&&html===HRC.sig)return;
  HRC.sig=html;body.innerHTML=html;pixHtml(body);body.firstElementChild.onclick=hrcClick;
}
function hrcTick(){HRC.tm=0;if(HUD.panel!=='recap'||!HRC.body)return;hrcFill(false);HRC.tm=setTimeout(hrcTick,1000);}
immB.register('recap',{title:'Récap de ta journée',icon:'☀',cls:'hud-recap',
  render(body){HRC.body=body;HRC.sig='';hrcFill(true);if(!HRC.tm)HRC.tm=setTimeout(hrcTick,1000);},
  close(){clearTimeout(HRC.tm);HRC.tm=0;HRC.body=null;HRC.sig='';}
});
