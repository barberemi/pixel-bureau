// ---------- « 🚀 Déployer la branche » d'une PR, hors prod (modèle deploy) ----------
// Sous « Sur la PR », une ligne par env du réglage deploy de son dépôt (CFG.deploy_envs) : ce qui l'occupe (LIVE.envs,
// relu chaque minute par le cron live), puis un bouton qui lance le modèle sur la ligne actions.deploys « dépôt#n|env ».
// Env pris par la branche de quelqu'un d'autre : « ⇄ Remplacer… », et la fenêtre de la carte Kronn le dit avant Lancer.
// Juste après un lancement, « ⏳ demandé » jusqu'à ce que le run GitHub arrive (DP_ASKED, ce navigateur, 15 min au plus).
const DP_ASK_MS=15*60e3;
let DP_ASKED=pref('deploy',{})||{};
for(const k in DP_ASKED)if(!(Date.now()-DP_ASKED[k]<DP_ASK_MS))delete DP_ASKED[k];
const dpSave=()=>setPref('deploy',DP_ASKED);
// « ⏳ demandé » seulement après un clic d'ici : Kronn remet l'état d'un lancement passé (succeeded) sur chaque bouton
// redessiné de la même ligne, ce qui n'est pas un nouveau lancement. Clé = la ligne du bouton (PR et env), heure du clic
// gardée le temps qu'arrive le « succeeded » de ce lancement, puis oubliée (un redessin ne le recompte pas).
const ASK_CLICK={};
function onAsked(b,key,fn){
  b.addEventListener('click',()=>{ASK_CLICK[key]=Date.now();});
  new MutationObserver(()=>{
    if(b.getAttribute('data-kronn-action-state')==='succeeded'&&Date.now()-(ASK_CLICK[key]||0)<DP_ASK_MS){delete ASK_CLICK[key];fn();}
  }).observe(b,{attributes:true,attributeFilter:['data-kronn-action-state']});
}
// [{repo, env}] où déployer la branche de cette PR ; [] hors réglage, sans le modèle ou PR mergée
function dpEnvs(p){
  if(!ACTIONS.deploy||!p||p.merged||!p.head)return [];
  const r=Object.keys(CFG.deploy_envs||{}).find(k=>String(k).toLowerCase()===String(prRepo(p)).toLowerCase());
  return r?CFG.deploy_envs[r].map(env=>({repo:r,env})):[];
}
// état d'un env vu de cette PR : o (occupant), mine (la branche de cette PR), asked (lancé d'ici, run pas encore vu),
// run (déploiement en cours), ko (dernier run en échec), who (son personnage), other (quelqu'un d'autre l'occupe)
function dpState(p,repo,env){
  const k=repo+'|'+env, o=((LIVE&&LIVE.envs)||{})[k]||null, a=DP_ASKED[k];
  const asked=a&&Date.now()-a<DP_ASK_MS&&!(o&&ms(o.start)>=a-60e3)?a:null;
  const who=o&&o.by?byChar(o.by):null, boss=chars.find(c=>c.boss);
  const mine=!!o&&!o.tag&&o.ref===p.head;
  return {k,o,asked,mine,who,run:!!o&&o.status!=='completed',ko:!!o&&o.status==='completed'&&o.conclusion!=='success',
    other:!!o&&!mine&&!(who&&who===boss)};
}
// écart arrondi à l'unité qui parle : 40 s, 4 min, 2 h, 3 j
const dpSpan=d=>d<60e3?Math.max(0,Math.round(d/1e3))+' s':d<36e5?Math.round(d/60e3)+' min':d<864e5?Math.floor(d/36e5)+' h':Math.floor(d/864e5)+' j';
const dpAgo=t=>dpSpan(Math.max(0,T-ms(t)));
const dpWho=s=>s.who?s.who.name:s.o.by||'quelqu\'un';
const dpRef=s=>s.mine?'ta branche':s.o.ref||'?';
// la carte d'un env : c (classe d'état : free, busy, mine, run, ko), chip (sa pastille), who (qui l'occupe, sans le
// personnage), ref (la branche ou la version, vide pour ta branche), when (depuis quand, liens du run et de l'env)
function dpCard(s,url){
  const run=s.o&&s.o.url?` · <a href="${esc(s.o.url)}" target="_blank" rel="noopener">run ↗</a>`:'';
  if(s.asked)return {c:'run',chip:'⏳ demandé',who:'',ref:'',when:`lancé il y a ${esc(dpSpan(Math.max(0,Date.now()-s.asked)))}`};
  if(!s.o)return {c:'free',chip:'libre',who:'',ref:'',when:'aucun déploiement récent'};
  const who=s.mine?(s.run||s.ko?'ta branche':''):dpWho(s), ref=s.mine?'':s.o.tag?s.o.ref+' (version)':s.o.ref||'?';
  if(s.run)return {c:'run',chip:'⏳ arrive',who,ref,when:`lancé il y a ${esc(dpAgo(s.o.start))}`+run};
  if(s.ko)return {c:'ko',chip:'❌ échec',who,ref,when:`il y a ${esc(dpAgo(s.o.start))}`+run};
  const open=s.mine&&safeUrl(url)?` · <a ${hrefOf(url)} target="_blank" rel="noopener">ouvrir ↗</a>`:'';
  return {c:s.mine?'mine':'busy',chip:s.mine?'✅ ta branche':s.other?'pris':'à toi',who,ref,when:`il y a ${esc(dpAgo(s.o.end||s.o.start))}`+run+open};
}
// libellé du bouton, ou null quand il est grisé (déploiement de cette branche déjà en route)
function dpLabel(s){
  if(s.asked||s.run&&s.mine)return null;
  if(s.mine)return s.ko?'↻ Relancer':'↻ Redéployer';
  return s.other?'⇄ Remplacer…':'🚀 Déployer';
}
const dpHead=c=>c?`<b>${esc(c.name)}</b> déploie la branche`:'<b>Déployer la branche</b>'; // son agent, sinon le titre seul
function deployBlock(box,p){
  const envs=dpEnvs(p);if(!envs.length)return;
  const rows=new Set(((ACTS&&ACTS.deploys)||[]).map(d=>d.id));
  const host=document.createElement('div');host.className='relaunch la dp';host.setAttribute('data-kronn-action-slot-host','');
  const c=actAgent('bureau-deploy'); // un agent par bouton des fiches ; sans agent, la fusée
  if(c)host.appendChild(agentFace(c,'la-av'));else host.innerHTML='<div class="la-av" aria-hidden="true">🚀</div>';
  const t=document.createElement('div');t.className='la-t';
  t.innerHTML=`<div class="la-n">${dpHead(c)}</div><div class="rl-s"><code class="dp-br" title="Construite et poussée sur l'env partagé choisi">${esc(p.head)}</code></div>`;
  host.appendChild(t);
  const list=document.createElement('div');list.className='dp-cards';
  for(const {repo,env} of envs){
    const s=dpState(p,repo,env), E=env.toUpperCase(), id=prId(p)+'|'+env, label=dpLabel(s), k=dpCard(s,envUrl(repo,env));
    const card=document.createElement('div');card.className='dp-card '+k.c;
    card.innerHTML=`<div class="dp-card-h"><b>${DP_ICO[env]||'🚀'} ${esc(E)}</b><span class="dp-chip">${esc(k.chip)}</span></div>`+
      `<div class="dp-card-b">${k.who?`<span class="dp-who"><span>${esc(k.who)}</span></span>`:''}`+
      `${k.ref?`<code class="dp-br">${esc(k.ref)}</code>`:''}<small>${k.when}</small></div>`;
    if(s.who&&!s.asked&&!s.mine){const w=card.querySelector('.dp-who');if(w)w.prepend(portrait(s.who,20));}
    const b=document.createElement('button');b.type='button';
    if(!label||!rows.has(id)){
      b.disabled=true;b.textContent=label||'En cours';
      b.title=label?'PR pas encore relevée par le cron équipe : le bouton arrive au prochain relevé':'Déploiement en cours';
    }else{
      b.textContent=label;b.setAttribute('data-kronn-action','bureau-deploy');if(s.other)b.dataset.tone='warn'; // jaune de la page : il chasse la branche de quelqu'un
      b.setAttribute('data-kronn-bindings',JSON.stringify(bindsFor('bureau-deploy',{id})));
      onAsked(b,'deploy|'+id,()=>{DP_ASKED[s.k]=Date.now();dpSave();});
      const warn=s.other?`⚠ ${E} porte ${s.o.tag?'la version '+s.o.ref:s.o.ref} de ${dpWho(s)} (il y a ${dpAgo(s.o.start)}) : en la remplaçant, son test s'arrête. Préviens-le s'il teste encore.`
        :'Hors prod seulement : le workflow refuse tout env ou dépôt hors réglage, et tout workflow de prod.';
      kronnModal(host,b,(s.other?'Remplacer ':'Déployer sur ')+E,{ico:'🚀',tag:label.replace(/…$/,''),name:p.head+' sur '+E,small:warn});
    }
    card.appendChild(b);list.appendChild(card);
  }
  host.appendChild(list);
  host.insertAdjacentHTML('beforeend','<div class="dp-safe">🔒 Hors prod seulement : jamais la prod.</div>');
  box.appendChild(host);
}
// ---------- état d'une PR partagé par le Kanban, la fiche et les listes : CI et envs où tourne sa branche ----------
const PR_CI={ok:['✓ CI','var(--ok)','CI verte'],ko:['✗ CI','var(--err)','CI en échec'],run:['⏳ CI','var(--warn)','CI en cours']};
const DP_ICO={dev:'🧪',stg:'🎭',staging:'🎭'};
// [{env, ico, run, since, url}] : les envs (dataset live) dont le dernier déploiement est la branche de la PR, réussi ou en
// cours ; url : l'adresse de l'env (62-departs.js), une fois le déploiement fini
function prEnvs(p){
  if(!p||!p.head||!LIVE||!LIVE.envs)return [];
  const r=String(prRepo(p)).toLowerCase()+'|';
  return Object.entries(LIVE.envs).filter(([k,o])=>k.toLowerCase().startsWith(r)&&o&&!o.tag&&o.ref===p.head&&(o.status!=='completed'||o.conclusion==='success'))
    .map(([k,o])=>{const env=k.slice(r.length);const run=o.status!=='completed';return {env,ico:DP_ICO[env]||'🚀',run,since:o.end||o.start,url:run?null:envUrl(prRepo(p),env)};});
}
// l'adresse de l'env de branche d'une PR (relevée dans le commentaire du bot par le cron équipe), en entier, cliquable
function prEnvLine(p){
  if(!p||!safeUrl(p.env_url))return '';
  return `<div class="tk-env">🌿 <a ${hrefOf(p.env_url)} target="_blank" rel="noopener">${esc(p.env_url.replace(/^https:\/\//,''))}</a>`+
    `<small>env de branche${p.env_at?' · prêt '+esc(spWhen(p.env_at)):''}</small></div>`;
}
// ---------- « 🌿 Générer l'env de branche » : où en est le build de l'env de la PR ----------
// Le dernier build de sa branche (LIVE.branch_envs, workflow env.workflow relu chaque minute par le cron live) et son
// adresse (p.env_url, cron équipe) ; juste après un clic d'ici, « ⏳ demandé » jusqu'au run GitHub (EB_ASKED, ce
// navigateur, 15 min au plus), comme pour les envs partagés. step : none, asked, run, ko ou ok.
const EB_ASK_MS=15*60e3;
let EB_ASKED=pref('envbranch',{})||{};
for(const k in EB_ASKED)if(!(Date.now()-EB_ASKED[k]<EB_ASK_MS))delete EB_ASKED[k];
const ebSave=()=>setPref('envbranch',EB_ASKED);
function ebState(p){
  const r=String(prRepo(p)).toLowerCase()+'|'+p.head, all=(LIVE&&LIVE.branch_envs)||{};
  const o=p.head&&all[Object.keys(all).find(k=>k.toLowerCase()===r.toLowerCase())]||null, a=EB_ASKED[prId(p)];
  const asked=a&&Date.now()-a<EB_ASK_MS&&!(o&&ms(o.start)>=a-60e3)?a:null, url=safeUrl(p.env_url);
  const step=asked?'asked':o&&o.status!=='completed'?'run':o&&o.conclusion!=='success'?'ko':o||url?'ok':'none';
  return {k:prId(p),o,asked,url,step};
}
// l'état en une ligne, puis les trois étapes : label posé › build AWS › en ligne (l'adresse, cliquable)
function ebHtml(s){
  const run=s.o&&safeUrl(s.o.url)?` · <a ${hrefOf(s.o.url)} target="_blank" rel="noopener">run ↗</a>`:'';
  const line={none:'<em>Pas encore d\'env</em> · le bouton pose le label',
    asked:`<em>⏳ demandé</em> · il y a ${esc(dpSpan(Math.max(0,Date.now()-s.asked)))}, GitHub démarre`,
    run:`<em>⏳ construction en cours</em> · lancée il y a ${esc(dpAgo(s.o&&s.o.start))}${run}`,
    ko:`<em>❌ build en échec</em> · il y a ${esc(dpAgo(s.o&&(s.o.end||s.o.start)))}${run}`,
    ok:`<em>✅ en ligne</em>${s.o?' · construit il y a '+esc(dpAgo(s.o.end||s.o.start)):''}${run}`}[s.step];
  const build=s.step==='asked'?['cur','attend GitHub']:s.step==='run'?['cur','en cours']:s.step==='ko'?['ko','en échec']:s.step==='ok'?['done','fait']:['','·'];
  const live=s.url?`<a ${hrefOf(s.url)} target="_blank" rel="noopener">${s.step==='ok'?'ouvrir ↗':'version d\'avant ↗'}</a>`:s.step==='ok'?'adresse au prochain relevé':'·';
  return `<div class="dp-envs"><div class="dp-env eb-l${s.step==='run'||s.step==='asked'?' run':s.step==='ko'?' ko':''}"><div class="dp-o"><span>${line}</span></div></div></div>`+
    `<div class="eb-st"><div class="${s.step==='none'?'':'done'}"><b>1 · label</b>${s.step==='none'?'à poser':'posé'}</div>`+
    `<div class="${build[0]}"><b>2 · build</b>${build[1]}</div><div class="${s.step==='ok'&&s.url?'done':''}"><b>3 · en ligne</b>${live}</div></div>`;
}
// sous le bouton de l'env (launchBlock) : son état, et le clic retenu pour « ⏳ demandé »
function ebMount(host,p){
  const s=ebState(p), t=host.querySelector('.la-t'), b=host.querySelector('button[data-kronn-action]');
  if(t)t.insertAdjacentHTML('beforeend',ebHtml(s));
  host.classList.remove('off'); // grisé pendant le build : le bouton seul, l'état reste lisible
  if(b)onAsked(b,'env|'+s.k,()=>{EB_ASKED[s.k]=Date.now();ebSave();});
}
