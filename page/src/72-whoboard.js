// ---------- bandeau « Qui fait quoi » : une carte par collègue présent et par agent actif, puis les postes du 1er ----------
const WHO_ACTIVE=['work','srv','meet','gate','error','mep','ask','party','daily','planning','retro'];
const WHO_ATTN=['gate','ask','error'];
const PORTRAIT_URL={};
function portraitUrl(c){
  if(PORTRAIT_URL[c.key])return PORTRAIT_URL[c.key];
  if(!ready(spriteOf(c)))return '';
  try{return PORTRAIT_URL[c.key]=portrait(c,28).toDataURL();}catch(e){return '';}
}
const sinceTxt=d=>d<60e3?"à l'instant":hmin(Math.round(d/60e3));
// ce que montre la carte : what = sujet (ticket, PR, workflow, discussion, sur 2 lignes), sub = détail (étape, outil, état
// du ticket, sur 1 ligne), tip = infobulle (le tout, avec la liste complète des tickets)
const tkWhat=x=>tkHead(x)+' '+clip(tkComp(x.summary).title,90);
const tkTip=list=>list.map(x=>x.key+' '+tkComp(x.summary).title).join('\n');
const moreTk=n=>n>1?' · +'+(n-1)+' autre'+(n>2?'s':''):'';
function whoLine(c,st,t,pub){
  if(c.boss)return bossLine(c,st,pub);
  if(st.abs)return {what:st.label,sub:''};
  if(st.head)return {what:st.head,sub:st.sub||'',tone:st.chips&&st.chips.length?CAT_COLOR[st.chips[0].cat]:null,tip:st.chips?tkTip(st.chips):''}; // rôles (testeur, PO, facilitatrice) : titre court, détail en gris
  if(st.tk&&st.tk.length){
    const x=st.tk[0], age=tkAge(x,t);
    return {
      what:tkWhat(x),
      sub:(CAT_TXT[x.cat]||x.status||'')+(age?' depuis '+age:'')+moreTk(st.tk.length),
      tone:CAT_COLOR[x.cat],
      tip:st.tk.length>1?tkTip(st.tk):''
    };
  }
  if(c.visitor&&c.disc)return {what:'💬 '+clip(c.disc.title,60),sub:st.label};
  if(st.ref){
    const r=st.ref, what='🤖 '+(r.key||'PR '+prNum({repo:r.repo,n:r.pr}))+(r.key&&r.pr?' · PR '+prNum({repo:r.repo,n:r.pr}):'')+' '+clip(r.t?r.t.summary:r.title||'',50);
    return {what,sub:clip((st.step?'Étape '+st.step.n:st.label)+(st.act?' · '+st.act.label:''),80),tone:r.t?CAT_COLOR[r.t.cat]:null};
  }
  if(st.run&&c.temp&&famKind(c)==='page'){ // intérimaire de page : son nom est déjà celui de la page, pas celui du workflow
    const pg=agentPage(c);
    return {what:(st.st==='error'?'✕ En panne sur sa page':'↻ Met sa page à jour')+(pg&&pg.wall?", sur l'écran":''),sub:clip(st.step?'Étape '+st.step.n:st.label,80)};
  }
  if(st.run)return {what:'⚙ '+clip(st.run.wf_name,60),sub:clip((st.step?'Étape '+st.step.n:st.label)+(st.act?' · '+st.act.label:''),80)};
  return {what:st.label||'',sub:''};
}
// le boss : son ticket en cours, puis ce qui l'attend (validations, questions) et ses discussions Kronn en cours
function bossLine(c,st,pub){ // pub : écran partagé (TV), sans ce qui n'attend que le boss
  const open=((c.team&&c.team.tickets)||[]).filter(x=>x.cat!=='done');
  const tk=[...open.filter(x=>x.cat==='doing'),...open.filter(x=>x.cat==='review'||x.cat==='test')];
  const n=k=>chars.filter(x=>x._st&&x._st.st===k).length, gates=gateTotal(), asks=askCount(T);
  const talks=chars.filter(x=>x.visitor&&x._st&&x._st.st==='meet').length;
  const pl=(k,a,b)=>k+' '+(k>1?b:a);
  const extra=[
    gates?'✋ '+pl(gates,'validation à faire','validations à faire'):'',
    asks?'❓ '+pl(asks,'question en attente','questions en attente'):'',
    talks?'💬 '+pl(talks,'discussion Kronn en cours','discussions Kronn en cours'):''
  ].filter(Boolean).filter(x=>!pub||x.startsWith('💬'));
  if(!tk.length)return {what:extra[0]||st.label||'Au bureau',sub:extra.slice(1).join(' · ')};
  const x=tk[0];
  return {
    what:tkWhat(x),
    sub:[...extra,(CAT_TXT[x.cat]||'')+moreTk(tk.length)].join(' · '),
    tone:CAT_COLOR[x.cat],
    tip:tk.length>1?tkTip(tk):''
  };
}
// heures de bureau d'un jour ouvré (rhythm) : hors de là, plus personne n'est au bureau, un absent n'a rien à y signaler
const officeOpen=t=>{const p=parisHM(t);return !RHYTHM.weekend.includes(p.wd)&&p.h>=RHYTHM.office_hours[0]&&p.h<RHYTHM.office_hours[1];};
function whoCards(t,teamOnly){
  const list=chars.filter(c=>!c.guest&&c._st&&(!teamOnly||c.person)&&(c.person&&c._st.abs&&c._st.abs!=='ferie'&&officeOpen(t)||c.present!==false&&(c.boss||c.person?!['off','absent','gone'].includes(c._st.st):WHO_ACTIVE.includes(c._st.st))));
  const score=c=>c.boss?-1e9:c._st.abs?1e9+rank(c):(WHO_ATTN.includes(c._st.st)?0:c.person?1:2)*1000+rank(c); // les absents en dernier (36-absences.js)
  return list.sort((a,b)=>score(a)-score(b)).map(c=>{
    const st=c._st, l=whoLine(c,st,t,teamOnly), run=st.run;
    return {
      c,st,
      attn:WHO_ATTN.includes(st.st),
      since:!c.person&&run&&run._s<=t?sinceTxt(t-run._s):'',
      ...l
    };
  });
}
let WHO_SIG='';
// les cartes de « Qui fait quoi » en cartes de l'appli : l'état court (« au bureau », « baie 1 », « bureau 2 ») passe en
// étiquette de coin (.wtag), l'heure ou la durée reste à sa place
const whoTags=h=>h.replace(/<span class="ws">([^<]*?)<\/span>/g,(m,s)=>{const i=s.indexOf(' · ');
  return i<0?`<span class="ws"><span class="wtag">${s}</span></span>`:`<span class="ws"><span class="wtag">${s.slice(0,i)}</span>${s.slice(i+3)}</span>`;});
function renderWho(){
  const box=document.getElementById('who'); if(!box||!DATA)return;
  const cards=whoCards(T), up=[...csWhoRows(T),...atWhoRows(T),...rdWhoRows(T),...rtWhoRows(T)]; // 69-atelier-rdc.js, 69-retours-rdc.js : les postes du 1er et du 3e
  const attn=cards.filter(x=>x.attn).length+up.filter(x=>x.attn).length;
  const head=`<h2 class="grp">${grpBtn(COLLAPSED.who,`Qui fait quoi <span class="cnt">${cards.length+up.length}</span>${attn?`<span class="cnt attn">${attn} pour toi</span>`:''}`,' data-who-toggle')}</h2>`;
  const body=COLLAPSED.who?'':'<div class="who-grid">'+cards.map(x=>{
    const img=portraitUrl(x.c);
    // plusieurs tickets : leur liste n'est plus dans l'infobulle mais dans la fiche, ouverte par un lien visible (audit UX 4.6/4.7)
    const nTk=x.tip?x.tip.split('\n').length:0, sub=nTk>1?String(x.sub||'').replace(/ · \+\d+ autres?$/,'').replace(/^\+\d+ autres?$/,''):x.sub;
    const tip=[x.what,sub].filter(Boolean).join('\n');
    return `<button class="wc${x.attn?' attn':''}${x.st.abs?' abs':''}${sel===x.c.key?' on':''}" data-who="${esc(x.c.key)}" title="${esc(tip)}" style="--st:${ST_CSS[x.st.st]||'var(--idle)'};--tk:${x.tone||'transparent'}">`+
      `<span class="wp">${img?`<img src="${img}" alt="">`:''}${famBadge(x.c)}</span>`+
      `<span class="wt"><span class="wn">${esc(agentTag(x.c)+x.c.name)}<span class="ws">${esc(shortSt(x.st))}${x.since?' · '+esc(x.since):''}</span></span>`+
      `<span class="ww${x.tone?'':' nt'}">${esc(x.what)}</span>${sub?`<span class="wsub">${esc(sub)}</span>`:''}${nTk>1?`<span class="wmore">Ses ${nTk} tickets ›</span>`:''}</span></button>`;
  }).join('')+'</div>'+csWhoHtml(T)+atWhoHtml(T)+rdWhoHtml(T)+rtWhoHtml(T); // les étages dans l'ordre de l'ascenseur (audit UX 4.1)
  const html=whoTags(head+body);
  if(html===WHO_SIG)return;
  WHO_SIG=html;box.innerHTML=html;
}
{
  const box=document.getElementById('who');
  if(box){
    box.addEventListener('click',e=>{
      if(e.target.closest('[data-who-toggle]')){COLLAPSED.who=!COLLAPSED.who;saveCollapsed();renderWho();return;}
      const u=e.target.closest('[data-at-run]');if(u){atGoto(u.dataset.atRun);return;}
      const v=e.target.closest('[data-rt-run]');if(v){rtGoto(v.dataset.rtRun);return;}
      const w=e.target.closest('[data-rd-run]');if(w){if(w.dataset.rdKind==='rd')rdGoto(w.dataset.rdRun);else setFloor(2);return;}
      const x=e.target.closest('[data-cs-thread]');if(x){csGotoThread(x.dataset.csThread);return;}
      const b=e.target.closest('[data-who]');if(b)select(b.dataset.who);
    });
    box.addEventListener('mouseover',e=>{const b=e.target.closest('[data-who]');if(b)hoverKey=b.dataset.who;});
    box.addEventListener('mouseleave',()=>{hoverKey=null;});
  }
}
