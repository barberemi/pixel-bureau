// ---------- fiches du panneau latéral : visiteur, mode TV, planning, kanban, employé du sprint, collègue ----------
// ce que « 🛠 Corriger » traiterait sur une PR : ses fils non résolus et ses remarques hors fil (texte d'une review,
// commentaire de la PR, après la dernière réponse du Bureau ; cron équipe) ; inconnus : les changements demandés
const prToFix=p=>p.threads>0||p.remarques>0||p.threads==null&&p.review==='changes';
const prFixTxt=p=>[p.threads>0&&plural(p.threads,'fil','fils'),p.remarques>0&&plural(p.remarques,'remarque','remarques')].filter(Boolean).join(' · ');
// lien vers une discussion Kronn, dans un nouvel onglet : Kronn ouvre dans l'onglet courant un lien vers sa propre adresse
// (même chemin + #discussion-…) ; par /index.html (servi pareil), il le traite en lien externe (même astuce que bpLink)
const kronnTab=()=>/\/$/.test(KRONN_BASE)?KRONN_BASE+'index.html':KRONN_BASE;
function discLink(id,label){
  return `<a href="${kronnTab()}#discussion-${encodeURIComponent(id)}" target="_blank" rel="noopener" style="color:var(--accent);font-weight:600">${label}</a>`;
}
function ownerOfRun(runId){
  for(const c of chars){
    if(c.visitor)continue;
    const r=c.runs.find(x=>x.run===runId);
    if(r)return {c,r:(r.parent&&c.runs.find(x=>x.run===r.parent))||r};
  }
  return null;
}
function renderVisitor(side,c){
  const d=c.disc;
  const box=document.createElement('div');box.style.cssText='font-size:13px;margin-bottom:10px';
  box.innerHTML=`<div style="margin-bottom:8px">${esc(clean(d.title))}</div>`+
    `<div class="stats">${d.fromQ?'':`<div><b>${d.msgs||0}</b><span>messages</span></div><div><b>${hm(ms(d.start))}</b><span>ouverte</span></div><div><b>${hm(ms(d.end))}</b><span>dernière activité</span></div>`}<div><b>${Math.max(d.pending||0,discQuestions(d.id,T).length)}</b><span>questions pour toi</span></div></div>`+
    `<div style="color:var(--muted);font-size:12px;margin-bottom:10px">${esc(d.agent||'Agent')}${d.project?' · projet '+esc(d.project):''}${(d.participants||[]).length>1?' · '+d.participants.length+' agents':''}</div>`+
    `<div>${discLink(d.id,'Ouvrir la discussion dans Kronn ↗')}</div>`;
  side.appendChild(box);
  if(d.run){
    const o=ownerOfRun(d.run), p=document.createElement('div');p.style.cssText='font-size:13px;margin-top:6px';
    if(o){
      p.innerHTML=`Lancée par le run de ${hm(o.r._s)} de `;
      const b=document.createElement('button');
      b.textContent=o.c.name;
      b.style.padding='2px 8px';
      b.onclick=()=>select(o.c.key);
      p.appendChild(b);
    }
    else p.textContent="Lancée par un run d'un autre jour.";
    side.appendChild(p);
  }
}
function renderTv(side){
  const h=document.createElement('h2');h.textContent="Mises en prod du jour";side.appendChild(h);
  const list=mepsAt(T);
  if(!list.length){
    const e=document.createElement('div');
    e.className='empty';
    e.textContent="Aucune mise en prod à cette heure-ci.";
    side.appendChild(e);
    return;
  }
  const PH={
    released:['Release publiée','#9a9284'],
    staging:['Staging en cours','#2f6fd6'],
    staged:['Validée sur staging','#2e9e9b'],
    prod:['Prod en cours',MEP_COLOR],
    done:['En prod','var(--ok)'],
    failed:['Échec','var(--err)']
  };
  for(const {m,phase} of list.slice().reverse()){
    const d=document.createElement('details');d.open=phase!=='done';
    const step=(lbl,o,url)=>o?((fin)=>`<li><span class="dot" style="background:${!fin?'#2f6fd6':o.conclusion==='success'?'var(--ok)':'var(--err)'}"></span><span>${lbl}</span><span class="k">${hm(ms(o.start))}${fin?' → '+hm(ms(o.end)):' · en cours'}</span>`)(o.end&&ms(o.end)<=T)+`${url?`<a ${hrefOf(url)} target="_blank" rel="noopener" style="color:var(--accent)">run</a>`:''}</li>`:`<li><span class="dot" style="background:var(--line)"></span><span>${lbl}</span><span class="k">à venir</span></li>`;
    d.innerHTML=`<summary><span class="dot" style="background:${PH[phase][1]}"></span><span class="tm">${esc(m.tag)}</span><span class="wn">${esc(mepName(m)||'?')} · ${esc(PH[phase][0])}</span><span class="du">${hm(ms(mepStart(m)))}</span></summary>`+
      `<div style="font-size:12px;margin:6px 0 4px 18px">${m.ticket?`<a href="${JIRA_BROWSE}${encodeURIComponent(m.ticket)}" target="_blank" rel="noopener" style="color:var(--accent);font-weight:600">${esc(m.ticket)}</a> `:''}${esc(m.summary||m.name||'')}</div>`+
      `<ul class="steps">${m.released?`<li><span class="dot" style="background:var(--ok)"></span><span>Release</span><span class="k">${hm(ms(m.released))}</span><a ${hrefOf('https://github.com/'+(m.repo||CFG.github_repo||'')+'/releases/tag/'+encodeURIComponent(m.tag))} target="_blank" rel="noopener" style="color:var(--accent)">release</a></li>`:''}${step('Staging',m.staging&&ms(m.staging.start)<=T?m.staging:null,m.staging&&m.staging.url)}${step('Production',m.prod&&ms(m.prod.start)<=T?m.prod:null,m.prod&&m.prod.url)}</ul>`;
    side.appendChild(d);
  }
}
function renderPlanning(side){
  const h=document.createElement('h2');h.textContent="Planning des crons aujourd'hui";side.appendChild(h);
  const list=planningToday();
  if(!list.length){
    const e=document.createElement('div');
    e.className='empty';
    e.textContent='Aucun cron programmé.';
    side.appendChild(e);
    return;
  }
  const hr=[...new Map(list.filter(p=>p.hourly).map(p=>[p.c.wf,p])).values()];
  if(hr.length){
    const d=document.createElement('div');
    d.className='note';
    d.style.margin='0 0 8px';
    d.textContent='Toutes les heures : '+hr.map(p=>(p.who?p.who.name:clean(p.c.name))+' à :'+String(new Date(p.t).getUTCMinutes()).padStart(2,'0')).join(', ');
    side.appendChild(d);
  }
  const rows=list.filter(p=>!p.hourly).map(p=>({p,r:p.who&&p.who.runs.find(x=>!x.parent&&x._s<=T&&Math.abs(x._s-p.t)<10*60e3),past:p.t<T}));
  const line=({p,r,past})=>{
    const col=r?(r.status==='Failed'?'var(--err)':r.status==='Success'?'var(--ok)':'#2f6fd6'):past?'var(--idle)':'var(--line)';
    const stt=r?(STATUS_TXT[r.status]||r.status):past?'pas vu':'';
    const li=document.createElement('li');li.className='pl';
    li.innerHTML=`<span class="dot" style="background:${col}"></span><span class="tm">${hm(p.t)}</span><span class="plw"><b>${esc(p.who?p.who.name:clean(p.c.name))}</b><small>${esc(clean(p.c.name))}</small></span>${stt?`<span class="k">${esc(stt)}</span>`:''}`;
    if(p.who){li.style.cursor='pointer';li.onclick=()=>select(p.who.key);}
    return li;};
  const block=(id,title,items,open)=>{
    if(!items.length)return;
    const box=foldSection(side,id,title,items.length,open);
    const ul=document.createElement('ul');
    ul.className='steps';
    ul.style.marginLeft='0';
    items.forEach(x=>ul.appendChild(line(x)));
    box.appendChild(ul);
  };
  block('plan-next','À venir',rows.filter(x=>!x.past),true);
  block('plan-past','Déjà passés',rows.filter(x=>x.past).reverse(),false);
}
function renderEmp(side){
  const rank=bestEmployee(), b=rank[0];
  if(!b||!b.pts){
    const h=document.createElement('h2');h.textContent="Employé du sprint";side.appendChild(h);
    const e=document.createElement('div');
    e.className='empty';
    e.textContent='Aucun point déployé pour le moment.';
    side.appendChild(e);
    return;
  }
  const c=empChar(b);
  // la scène des fiches (51-scene.js) : le premier sur son socle doré, sous les confettis
  sceneBanner(side,{fig:c?portrait(c,96):null,name:(c?c.name:b.p.name)+' · Employé du sprint',say:Math.round(b.pts)+' pts · '+plural(b.tickets.length,'ticket','tickets'),
    sub:rank.sprint?'sprint '+rank.sprint+(rank.prev?' (terminé)':''):'',tag:['🏆 N° 1','wait'],bg:'podium'});
  // le classement : une ligne par personne, médaille or, argent, bronze ; un clic ouvre sa fiche
  const h2=document.createElement('h2');h2.className='emp-h';h2.textContent='Classement';side.appendChild(h2);
  const box=document.createElement('div');box.className='emp-rank';
  rank.forEach((r,i)=>{
    const cc=empChar(r), u=cc?portraitUrl(cc):'', row=document.createElement(cc?'button':'div');
    row.className='emp-r'+(i<3?' m'+(i+1):'');if(cc){row.type='button';row.onclick=()=>select(cc.key);row.title='Ouvrir la fiche de '+cc.name;}
    row.innerHTML=`<span class="emp-n">${i+1}</span>${u?`<img src="${u}" alt="">`:'<i></i>'}<span class="emp-w">${esc(cc?cc.name:r.p.name)}<small>${esc(plural(r.tickets.length,'ticket','tickets'))}</small></span><span class="emp-p">${Math.round(r.pts)} pts</span>`;
    box.appendChild(row);
  });
  side.appendChild(box);
  const db=foldSection(side,'emp-done','Ses tickets déployés',b.tickets.length);
  const ul2=document.createElement('ul');ul2.className='steps';ul2.style.marginLeft='0';
  for(const x of b.tickets.slice().sort((a,z)=>(+z.points||0)-(+a.points||0))){
    const li=document.createElement('li');
    li.innerHTML=`<a href="${JIRA_BROWSE}${encodeURIComponent(x.key)}" target="_blank" rel="noopener" style="color:var(--accent);font-weight:600;white-space:nowrap">${esc(x.key)}</a><span>${esc(x.summary)}</span>${x.points?`<span class="k pts">${esc(x.points)} pts</span>`:''}`;
    ul2.appendChild(li);
  }
  db.appendChild(ul2);
}
// section dépliable de fiche (même style que les groupes de la liste), pliée par défaut ; état mémorisé par section
function foldSection(side,id,title,count,defOpen){
  const key='fiche:'+id, closed=key in COLLAPSED?!!COLLAPSED[key]:!defOpen; // pliée par défaut, ouverte si on l'a dépliée
  const box=document.createElement('div');box.hidden=closed;
  const h=grpHead('grp fold',closed,`${esc(title)}${count!=null?` <span class="cnt">${count}</span>`:''}`,function(){
    const now=!box.hidden, b=this;
    box.hidden=now;
    COLLAPSED[key]=now;
    b.setAttribute('aria-expanded',String(!now));
    b.querySelector('.chev').textContent=now?'▸':'▾';
    saveCollapsed();
  });
  side.appendChild(h);side.appendChild(box);return box;
}
// <details> dont on retient l'ouverture d'un rafraîchissement à l'autre
const DET_OPEN={};
function memoDetails(d,id,def){d.open=id in DET_OPEN?DET_OPEN[id]:def;d.addEventListener('toggle',()=>{DET_OPEN[id]=d.open;});return d;}
// « Cette semaine dans Jira » : ce que font la PO et la SM (écrits, triés : 7 jours) et la QA (testés, réouverts : depuis le dernier daily)
function workBlock(side,c){
  const W=workOf(c); if(!W)return;
  const box=foldSection(side,'work','Cette semaine dans Jira',null,true);
  const groups=[['written','Tickets écrits','var(--info)'],['triaged','Tickets triés','#8a8478'],['tested','Testés depuis le dernier daily',MEP_COLOR],['reopened','Réouverts depuis le dernier daily','var(--err)']];
  for(const [k,t,col] of groups){
    const list=W[k]; if(!list.length)continue;
    const d=memoDetails(document.createElement('details'),c.key+':w:'+k,k!=='triaged');
    d.innerHTML=`<summary><span class="dot" style="background:${col}"></span><span class="wn">${t}</span><span class="du">${cnt50(list.length)}</span></summary>`;
    const ul=document.createElement('ul');ul.className='steps';
    for(const x of list.slice(0,15)){
      const li=document.createElement('li');
      li.innerHTML=`<a href="${JIRA_BROWSE}${encodeURIComponent(x.key)}" target="_blank" rel="noopener" style="color:var(--accent);font-weight:600;white-space:nowrap">${esc(x.key)}</a><span>${esc(x.summary)}</span>`;
      ul.appendChild(li);
    }
    if(list.length>15){const li=document.createElement('li');li.innerHTML=`<span></span><span style="color:var(--muted)">+ ${list.length-15} autres</span>`;ul.appendChild(li);}
    d.appendChild(ul);box.appendChild(d);
  }
}
// état d'une PR dans une liste (#74, #75) : conflit avec sa base, commits de retard, fils de review non résolus
function prMarks(x){
  const m=[];
  if(x.conflict)m.push('<span class="prm err" title="Conflit avec sa base">⛔ conflit</span>');
  if(x.behind>0)m.push(`<span class="prm" title="Commits de ${esc(x.base||'main')} absents de la PR">⟳ ${x.behind} de retard</span>`);
  if(x.threads>0)m.push(`<span class="prm" title="Fils de review non résolus">💬 ${x.threads} fil${x.threads>1?'s':''}</span>`);
  if(x.remarques>0)m.push(`<span class="prm" title="Remarques hors fil à traiter (texte d'une review, commentaire de la PR)">📝 ${plural(x.remarques,'remarque','remarques')}</span>`);
  const ci=PR_CI[x.ci];if(ci)m.push(`<span class="prm${x.ci==='ko'?' err':''}" title="${ci[2]}">${ci[0]}</span>`);
  for(const e of prEnvs(x)){const t=`${e.ico} ${esc(e.env.toUpperCase())}${e.run?' ⏳':(e.url?' ↗':'')+' · depuis '+esc(dpAgo(e.since))}`;
    m.push(e.url?`<a class="prm" href="${esc(e.url)}" target="_blank" rel="noopener" title="Sa branche y est : ouvrir ${esc(e.url)}">${t}</a>`
      :`<span class="prm" title="${e.run?'Déploiement en cours':'Sa branche y est'}">${t}</span>`);}
  return m;
}
function renderPerson(side,c){
  const p=c.team;
  workBlock(side,c);
  if(!p&&c.roleKind!=='sm'){
    if(workOf(c))return;
    const e=document.createElement('div');
    e.className='empty';
    e.textContent=TEAM?"Aucun ticket dans le sprint en cours, et pas d'activité Jira cette semaine.":"Données de l'équipe pas encore publiées.";
    side.appendChild(e);
    return;
  }
  const open=p?p.tickets.filter(x=>x.cat!=='done'):[], cnt=k=>p?p.tickets.filter(x=>x.cat===k).length:0;
  if(c.roleKind==='sm'&&TEAM){
    const all=TEAM.people.flatMap(q=>q.tickets),pts=f=>all.filter(f).reduce((a,x)=>a+(+x.points||0),0),n=k=>all.filter(x=>x.cat===k).length;
    const sp=TEAM.sprint||{};
    const end=sp.end?ms(sp.end):null;
    const box=document.createElement('div');
    box.innerHTML=`<div class="stats"><div><b>${end?Math.max(0,Math.ceil((end-T)/864e5)):'?'}</b><span>jours restants</span></div><div><b style="color:var(--ok)">${Math.round(pts(x=>x.cat==='done'))}</b><span>pts déployés</span></div><div><b>${Math.round(pts(()=>true))}</b><span>pts du sprint</span></div><div><b>${all.length}</b><span>tickets</span></div></div><div style="color:var(--muted);font-size:12px;margin-bottom:8px">Sprint ${esc(sp.name||'')}${sp.start?' · du '+new Date(ms(sp.start)).toLocaleDateString('fr-FR')+' au '+new Date(ms(sp.end)).toLocaleDateString('fr-FR'):''}</div>`;
    const ul=document.createElement('ul');
    ul.className='steps';
    ul.style.marginLeft='0';
    for(const k of TORDER){
      const li=document.createElement('li');
      li.innerHTML=`<span class="dot" style="background:${TCAT[k].c}"></span><span>${TCAT[k].t}</span><span class="k">${n(k)} tickets</span>`;
      ul.appendChild(li);
    }
    box.appendChild(ul);
    side.appendChild(box);
    return;
    }
  const stats=document.createElement('div');stats.className='stats';
  stats.innerHTML=`<div><b>${open.length}</b><span>tickets ouverts</span></div><div><b style="color:${TCAT.doing.c}">${cnt('doing')}</b><span>en cours</span></div><div><b>${p.prs.length}</b><span>PR ouvertes</span></div><div><b style="color:var(--ok)">${p.merged.length}</b><span>mergées auj.</span></div>`;
  side.appendChild(stats);
  if(TEAM&&TEAM.sprint&&TEAM.sprint.name){
    const m=document.createElement('div');
    m.style.cssText='color:var(--muted);font-size:12px;margin-bottom:8px';
    m.textContent='Sprint '+TEAM.sprint.name+(p.gh.length?' · GitHub : '+p.gh.join(', '):'');
    side.appendChild(m);
  }
  // ses tickets et ses PR sont dans le Mur Kanban filtré sur lui (63-kanban.js) : un seul gros bouton
  const kb=document.createElement('button');kb.type='button';kb.className='tk-go big';kb.textContent='Ses tickets dans le Kanban';kb.onclick=()=>openKanban({who:c.key});
  side.appendChild(kb);
  if(p.merged.length){
    const mb=foldSection(side,'merged',"Mergées aujourd'hui",p.merged.length);
    const ul=document.createElement('ul');ul.className='steps';ul.style.marginLeft='0';
    for(const x of p.merged){
      const li=document.createElement('li');
      li.innerHTML=`<span class="dot" style="background:var(--ok)"></span><span class="k">${hm(ms(x.mergedAt))}</span><a ${hrefOf(x.url)} target="_blank" rel="noopener" style="color:var(--accent);white-space:nowrap">${esc(prNum(x))}</a><span>${esc(x.title)}</span>`;
      ul.appendChild(li);
    }
    mb.appendChild(ul);
  }
}
function shortSt(st){
  if(st.abs)return ABS_SHORT[st.abs]; // 36-absences.js
  if(st.tt)return '🏠 télétravail · '+shortSt({...st,tt:false});
  if(st.human&&st.st==='work')return 'en cours';
  return {
    sax:'joue du sax',
    daily:'daily',
    ask:'attend ta réponse',
    mep:'en MEP',
    party:'fête',
    work:'au travail',
    srv:'serveurs',
    meet:'réunion',
    gate:'attend toi',
    error:'en panne',
    coffee:'café',
    idle:'dispo',
    boss:'au bureau',
    reopen:'signale un reopen',
    bigpr:'prévient d\'une grosse PR',
    passion:'pause',
    proud:'félicite',
    deliver:'livre un ticket',
    thumbs:'valide',
    cheer:'ticket validé',
    pizza:'pizza',
    kickoff:'lancement du sprint',
    planning:'sprint planning',
    retro:'rétro',
    absent:'pas arrivé',
    off:'absent',
    gone:'parti'
  }[st.st]||st.st;
}
function rank(c){
  const s=(c._st||{}).st;
  return c.boss?-1:({
    daily:0,
    planning:0,
    retro:0,
    ask:0,
    mep:0,
    party:0,
    gate:0,
    error:1,
    work:2,
    srv:2,
    meet:2,
    coffee:3,
    idle:4,
    absent:6,
    gone:7,
    off:8
  }[s]??5)*100+chars.indexOf(c);
}
// back : retour par l'historique (50-panel.js), sans y ajouter la vue quittée
function select(k,back){if(EDIT)closeEditor();if(WIN_VIEWS[k]){WIN_VIEWS[k]();return;} // Kanban, calendrier : en fenêtre large
  if(k==null)SEL_BACK=[];else if(!back&&k!==sel){SEL_BACK.push(sel);if(SEL_BACK.length>20)SEL_BACK.shift();}
  sel=k;if(k)SIDE_FOLDED=false;renderSide(true);} // choisir quelqu'un rouvre le panneau replié

