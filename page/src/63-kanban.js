// ---------- Mur Kanban : la fenêtre des tickets du sprint ----------
// Une fenêtre large (openWide, 47-fenetre.js). En haut, une barre de personnes (portrait, prénom, nombre de tickets)
// filtre les colonnes sur les tickets d'un personnage (ceux de sa fiche, rôle compris : la testeuse voit ce qui est en
// test) ; six colonnes, une carte par ticket (clé, composant, titre, points, personne), 7 par colonne, « + N autres ».
// KB_WHO : clé du personnage filtré ('' : tout le sprint, '-' : les non assignés).
// Un ticket ouvre sa fiche dans un volet à droite des colonnes (KB_VOL : {t:'ticket',k} ou {t:'pr',id}) ; un lien du
// volet (sa PR, son ticket) y ouvre l'autre fiche, « ← » revient (KB_BACK) ; × ou Échap ferme le volet, puis la fenêtre.
// Volet ouvert : cartes compactes (clé, points, titre), « Déployé » repliée en bande.
const KB_MAX=7, KB_ALL={};
let KB_WHO='', KB_VOL=null, KB_BACK=[];
// un ticket réouvert (statut jira.flow.reopened, rangé dans « En cours ») : pastille « ↺ Réouvert » et liseré rouge
const kbReopened=x=>!!x.status&&x.status===FLOW.reopened;
const kbPeople=()=>chars.filter(c=>c.person&&c.team&&c.team.tickets.length);
// un ticket qui traîne dans sa colonne (depuis son dernier changement de statut, tkSince, à l'heure de la page) : une toile
// d'araignée le recouvre, un coin au seuil, la moitié au double, la carte entière avec son araignée au-delà de 60 j, et la
// carte porte « 🕸 N j ». Seuils en jours par colonne (ui.stale de la config ou du pack pour en changer)
const KB_STALE={doing:10,review:3,test:3,deploy:3};
function kbStale(x,col){
  const lim=((CFG.ui||{}).stale||KB_STALE)[col], u=lim&&tkSince(x);if(!u)return null;
  const d=Math.floor((T-u)/864e5);if(d<lim)return null;
  return {d,lim,lvl:d>=60?3:d>=2*lim?2:1};
}
function kbWeb(lvl){
  const R=[26,50,115][lvl-1], n=[5,7,9][lvl-1], pt=(a,r)=>(100-Math.cos(a)*r*1.6).toFixed(1)+' '+(Math.sin(a)*r).toFixed(1);
  let p='';
  for(let i=0;i<=n;i++)p+=`<path d="M100 0L${pt(Math.PI/2*i/n,R)}"/>`;
  for(let r=1;r<=lvl+2;r++){let d='';for(let i=0;i<=n;i++)d+=(i?'L':'M')+pt(Math.PI/2*i/n,R*r/(lvl+2.4)+(i%2?1.5:0));p+=`<path d="${d}"/>`;}
  return `<svg class="kb-web kb-web${lvl}" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">${p}</svg>`+(lvl<3?'':
    '<svg class="kb-spider" viewBox="0 0 22 40" aria-hidden="true"><path class="kb-silk" d="M11 0V24"/><path d="M11 28L3 22L1 18M11 29L2 28L0 25M11 30L3 33L1 37M11 28L19 22L21 18M11 29L20 28L22 25M11 30L19 33L21 37"/><ellipse cx="11" cy="29" rx="4" ry="5"/></svg>');
}
function kbTitle(){
  const c=byKey[KB_WHO];
  return 'Mur Kanban'+(c?' · '+c.name:KB_WHO==='-'?' · non assignés':TEAM&&TEAM.sprint&&TEAM.sprint.name?' · sprint '+TEAM.sprint.name:'');
}
// o : {who} ; true garde le filtre d'avant (retour par l'historique du panneau) ; sans rien, tout le sprint
function openKanban(o){
  if(o!==true){o=o||{};KB_WHO=o.who||'';KB_BACK=[];KB_VOL=o.ticket?{t:'ticket',k:o.ticket}:o.pr?{t:'pr',id:o.pr}:null;}
  openWide('kanban',kbTitle(),kanbanFill);
}
// une fiche dans le volet : depuis une carte, le volet repart de zéro ; depuis un lien du volet, « ← » y revient
function kbShow(v,fromCard){
  if(fromCard)KB_BACK=[];else if(KB_VOL){const b=KB_BACK[KB_BACK.length-1];if(b&&b.t===v.t&&(b.k||b.id)===(v.k||v.id))KB_BACK.pop();else KB_BACK.push(KB_VOL);}
  KB_VOL=v;const box=document.querySelector('.bp-wide[data-win="kanban"] .bp-wbody');if(box)kanbanFill(box);
}
function kbClose(){KB_VOL=null;KB_BACK=[];const box=document.querySelector('.bp-wide[data-win="kanban"] .bp-wbody');if(box)kanbanFill(box);}
// une PR cite-t-elle un ticket du sprint ? (ses clés, relevées dans son titre par le cron équipe)
// ordre du board Jira (rank, cron équipe), stable : sans rang, l'ordre d'avant ; priorité Jira en chevrons (couleurs façon Jira)
const kbRank=(a,b)=>(a.rank??1e9)-(b.rank??1e9);
const PRIO={Highest:['#e5493a','M2 7l4-4 4 4M2 11l4-4 4 4','Très haute'],High:['#f0703a','M2 9l4-4 4 4','Haute'],Medium:['#d99a0b','M2 4.5h8M2 8.5h8','Moyenne'],
  Low:['#3d8bf2','M2 4l4 4 4-4','Basse'],Lowest:['#7f95b3','M2 2l4 4 4-4M2 6l4 4 4-4','Très basse']};
const prioIco=(p,s=13)=>{const v=PRIO[p];return v?`<span class="pz" title="Priorité Jira : ${v[2]}"><svg width="${s}" height="${s}" viewBox="0 0 12 12" aria-hidden="true"><path d="${v[1]}" fill="none" stroke="${v[0]}" stroke-width="2.2" stroke-linecap="square"/></svg></span>`:'';};
// « Priorité Haute · 1er de la colonne En cours » (fiche d'un ticket) ; le rang seulement si le board l'a donné
function prioLine(x){
  const v=PRIO[x.prio];if(!v)return '';
  const n=x.rank==null?0:(kanbanCols().find(c=>c.k===x.cat)||{list:[]}).list.findIndex(t=>t.key===x.key)+1;
  return `<div class="pz-head">${prioIco(x.prio,15)}<span>Priorité <b>${v[2]}</b>${n?` · ${n}<sup>${n===1?'er':'e'}</sup> de la colonne ${esc((TCAT[x.cat]||{}).t||'')}`:''}</span></div>`;
}
function kbPrInSprint(id){
  const x=TEAM&&[...TEAM.people.flatMap(p=>p.prs||[]),...(TEAM.other_prs||[])].find(q=>prId(q)===id);
  return !!x&&(x.keys||[]).some(k=>ticketOf(k));
}
const kbLabel=v=>v.t==='pr'?'PR #'+String(v.id).split('#').pop():v.k;
function kbCols(){
  const c=byKey[KB_WHO], keys=c&&c.team?new Set(c.team.tickets.map(x=>x.key)):null;
  return kanbanCols().map(({k,list})=>({k,list:KB_WHO==='-'?list.filter(x=>!x.owner):keys?list.filter(x=>keys.has(x.key)):list}));
}
function kbBar(){
  const btn=(k,label,n,cls)=>`<button type="button" class="kbp-b${cls?' '+cls:''}${KB_WHO===k?' on':''}" data-who="${esc(k)}" aria-pressed="${KB_WHO===k}">`+
    (byKey[k]?`<span class="kbp-pt" data-pt="${esc(k)}"></span>`:'')+`${esc(label)} <span class="n">${n}</span></button>`;
  const un=(TEAM.unassigned||[]).length;
  return `<div class="kbp" role="group" aria-label="Filtrer par personne">`+btn('','Tous',kanbanCols().reduce((a,c)=>a+c.list.length,0),'all')+
    kbPeople().map(c=>btn(c.key,c.name,c.team.tickets.length)).join('')+(un?btn('-','Non assigné',un,'none'):'')+'</div>';
}
// qui porte le ticket, sous son titre : son portrait (16 px, celui de la barre) devant le prénom ; « non assigné » en texte
function kbWho(x){
  const k=x.owner&&x.pid!=null?kbCharOf({id:x.pid}):'';
  return `<small class="kbw-who">${k?`<span class="kbw-pt" data-pt="${esc(k)}"></span>`:''}${esc(x.owner?String(x.owner).split(' ')[0]:'non assigné')}</small>`;
}
function kanbanFill(box){
  if(!TEAM){box.innerHTML='<div class="empty">Données de l\'équipe pas encore publiées.</div>';return;}
  // une carte Kronn ouverte depuis le volet, ou une saisie : on ne redessine pas (les données reviennent chaque minute)
  if(KM_OPEN&&box.contains(KM_OPEN)||box.querySelector('[data-kronn-action-slot]'))return;
  const old=box.querySelector('.kbv'), vs=old?old.scrollTop:0, win=box.closest('.bp-modal'), sc=box.closest('.bp-body'), ws=sc?sc.scrollTop:0;
  if(win)win.classList.toggle('kb-vol',!!KB_VOL);
  if(KB_WHO&&KB_WHO!=='-'&&!byKey[KB_WHO])KB_WHO='';
  const h=box.closest('.bp-modal')&&box.closest('.bp-modal').querySelector('.bp-head h2');if(h)h.textContent=kbTitle();
  const cur=KB_VOL&&KB_VOL.t==='ticket'?KB_VOL.k:null;
  box.innerHTML=kbBar()+'<div class="kbm"><div class="kbw">'+kbCols().map(({k,list})=>{
    const pts=list.reduce((a,x)=>a+(+x.points||0),0), n=KB_ALL[k]?list.length:KB_MAX;
    if(KB_VOL&&k==='done')return `<button type="button" class="kbw-col kbw-strip" title="${esc(TCAT[k].t)} : ${list.length} tickets (fermer le volet pour les voir)"><span class="dot" style="background:${TCAT[k].c}"></span>${esc(TCAT[k].t)} · ${list.length}</button>`;
    return `<section class="kbw-col" aria-label="${esc(TCAT[k].t)}"><h3><span class="dot" style="background:${TCAT[k].c}"></span>${esc(TCAT[k].t)}<small>${list.length}${pts?' · '+Math.round(pts)+' pts':''}</small></h3>`+
      list.slice(0,n).map(x=>{const t=tkComp(x.summary), ro=kbReopened(x), st=kbStale(x,k);
        // la carte : un lien vers la fiche, puis les pastilles de sa PR hors du lien (celle de l'env de branche est un lien)
        return `<div class="kbw-c${x.key===cur?' kb-on':''}${ro?' kb-ro':''}${st?' kb-stale kb-stale'+st.lvl:''}" style="--c:${TCAT[k].c}"><a href="#" class="kbw-a" data-tk="${esc(x.key)}"${x.key===cur?' aria-current="true"':''} title="${st?`Dans « ${esc(TCAT[k].t)} » depuis ${st.d} j (seuil ${st.lim} j). `:''}Ouvrir sa fiche et ses actions">`+
          (ro?'<span class="kb-rot" title="Réouvert en test : retour en cours">↺ Réouvert</span>':'')+(st?`<span class="kb-age">🕸 ${st.d} j</span>`:'')+`${prioIco(x.prio)}<b>${esc(x.key)}</b>${x.points?`<em>${esc(x.points)} pts</em>`:''}`+
          `<span class="kbw-t">${t.comp?`<span class="kbw-cp">${esc(t.comp)}</span>`:''}${esc(t.title)}</span>${kbWho(x)}</a>${k==='done'?'':kbPrChips(x.key)}${st?kbWeb(st.lvl):''}</div>`;}).join('')+
      (list.length>n?`<button type="button" class="kbw-more" data-col="${k}">+ ${list.length-n} autre${list.length-n>1?'s':''}</button>`:'')+
      (list.length?'':'<span class="kbw-none">rien</span>')+'</section>';
  }).join('')+'</div></div><p class="hint">'+(KB_VOL?'Un autre ticket change le volet ; un lien de PR l\'y ouvre, « ← » revient ; Échap ferme le volet, puis la fenêtre.':
    'Un portrait filtre les colonnes sur ses tickets, « Tous » revient au sprint entier. Un ticket ouvre sa fiche dans un volet, à droite.')+'</p>';
  if(KB_VOL)kbVolet(box.querySelector('.kbm'));
  const v=box.querySelector('.kbv');if(v)v.scrollTop=vs;if(sc)sc.scrollTop=ws;
  for(const e of box.querySelectorAll('[data-pt]'))if(byKey[e.dataset.pt])e.appendChild(portrait(byKey[e.dataset.pt],e.classList.contains('kbw-pt')?16:24));
  for(const b of box.querySelectorAll('.kbp-b'))b.onclick=()=>{KB_WHO=b.dataset.who;kanbanFill(box);};
  for(const b of box.querySelectorAll('.kbw-more'))b.onclick=()=>{KB_ALL[b.dataset.col]=true;kanbanFill(box);};
  for(const a of box.querySelectorAll('.kbw-a'))a.onclick=e=>{e.preventDefault();e.stopPropagation();kbShow({t:'ticket',k:a.dataset.tk},true);}; // pas le lien global (62-ticket.js)
  const st=box.querySelector('.kbw-strip');if(st)st.onclick=kbClose;
}
// pastilles de la PR d'un ticket, sous sa carte : la PR prête plutôt qu'un brouillon, la plus récente ; n° et CI, brouillon
// ou conflit, review, l'env de branche en construction ou en échec (⏳ ou ❌) ; puis ce qui est déployé, toutes PR du
// ticket confondues : une rangée par projet (son nom si l'équipe suit plusieurs dépôts), les envs où tourne une de ses
// branches (🧪 DEV, 🎭 STG, dataset live ; un lien vers l'env si son adresse est connue, ⏳ pendant le déploiement) et
// les envs de branche (« 🌿 env ↗ », « 🌿 #n ↗ » quand il y en a plusieurs) ; rien de déployé, pas de rangée
const KB_REV={changes:['💬 à corriger','var(--warn)'],approved:['👍 approuvée','var(--ok)'],pending:['👀 à relire','var(--info)']};
function kbPrChips(key){
  const all=prsOf(key).sort((a,b)=>(!!a.draft-!!b.draft)||(b.n-a.n)), p=all[0];if(!p)return '';
  const c=(t,col,tt)=>`<i style="--k:${col}"${tt?` title="${esc(tt)}"`:''}>${t}</i>`, ci=PR_CI[p.ci];
  let h=c(esc('#'+p.n)+(ci?' '+ci[0]:''),ci?ci[1]:'var(--idle)',ci?ci[2]:'');
  if(p.draft)h+=c('✎ brouillon','var(--idle)');else if(KB_REV[p.review])h+=c(...KB_REV[p.review]);
  if(p.conflict)h+=c('⛔ conflit','var(--err)');
  const eb=p.head?ebState(p):{step:'none'}; // l'env de branche de la PR principale : en construction ou en échec
  if(eb.step==='asked'||eb.step==='run')h+=c('🌿 ⏳ env','var(--warn)','Env de branche en construction');
  else if(eb.step==='ko')h+=c('🌿 ❌ env','var(--err)','Build de l\'env de branche en échec');
  const rows=new Map(), row=x=>{const r=String(prRepo(x));if(!rows.has(r))rows.set(r,{envs:[],br:[]});return rows.get(r);};
  for(const x of all){
    for(const e of prEnvs(x))row(x).envs.push({...e,n:x.n});
    if(safeUrl(x.env_url)&&!(x===p&&eb.step!=='ok'&&eb.step!=='none'))row(x).br.push(x);
  }
  const multi=depRows().length>1;
  for(const [repo,r] of rows){
    if(!r.envs.length&&!r.br.length)continue;
    r.envs.sort((a,b)=>a.env.localeCompare(b.env));
    let g=multi?`<span class="kbw-pj">${esc(depName(depRows().find(x=>String(x.repo).toLowerCase()===repo.toLowerCase())||{repo}))}</span>`:'';
    for(const e of r.envs){const t=e.ico+' '+esc(e.env.toUpperCase());
      g+=e.run?c(t+' ⏳','var(--warn)','Déploiement en cours sur '+e.env.toUpperCase())
        :e.url?`<a class="kbw-env kbw-go" href="${esc(e.url)}" target="_blank" rel="noopener" title="La PR #${esc(e.n)} y est : ${esc(e.url)}">${t} ↗</a>`
        :c(t,'var(--info)','Sa branche est sur '+e.env.toUpperCase());}
    for(const x of r.br)g+=`<a class="kbw-env" ${hrefOf(x.env_url)} target="_blank" rel="noopener" title="Env de branche de la PR #${esc(x.n)} : ${esc(x.env_url)}">🌿 ${r.br.length>1?'#'+esc(x.n):'env'} ↗</a>`;
    h+=`<span class="kbw-envs">${g}</span>`;
  }
  return `<span class="kbw-x">${h}</span>`;
}
// le volet : « ← » (fiche d'avant) ou rien, × ; puis la fiche du ticket ou de la PR (62-ticket.js), comme dans le panneau
function kbVolet(m){
  const v=document.createElement('div');v.className='kbv side';v.setAttribute('aria-label','Fiche');
  const top=document.createElement('div');top.className='kbv-top';
  const prev=KB_BACK[KB_BACK.length-1];
  if(prev){const b=document.createElement('button');b.type='button';b.className='back';b.textContent='← '+kbLabel(prev);b.onclick=()=>{KB_VOL=KB_BACK.pop();kanbanFill(m.parentNode);};top.appendChild(b);}
  // une PR dont aucun ticket n'est dans le sprint (ouverte depuis « Ses autres PR ouvertes ») : aucune carte encadrée, on le dit
  if(KB_VOL.t==='pr'&&!kbPrInSprint(KB_VOL.id))top.insertAdjacentHTML('beforeend','<span class="kbv-tag">PR sans ticket dans le sprint</span>');
  else if(!prev)top.insertAdjacentHTML('beforeend','<span class="kbv-esc">Échap ferme le volet</span>');
  const x=document.createElement('button');x.type='button';x.className='bp-x';x.setAttribute('aria-label','Fermer le volet');x.textContent='×';x.onclick=kbClose;top.appendChild(x);
  v.appendChild(top);m.appendChild(v);
  // un nom (auteur, agent du jour) : sa fiche dans le panneau, la fenêtre se ferme et « ← Mur Kanban » la rouvre
  v.addEventListener('click',e=>{const a=e.target.closest('[data-who]');if(a&&byKey[a.dataset.who]){e.preventDefault();e.stopPropagation();winGo(a.dataset.who);}});
  if(KB_VOL.t==='pr')renderPr(v,KB_VOL.id);else renderTicket(v,KB_VOL.k);
}
