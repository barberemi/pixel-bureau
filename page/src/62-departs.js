// ---------- tableau des départs : ce qui tourne sur DEV, STG et PRD de chaque projet ----------
// Panneau d'aéroport au mur (rectangle objects.departs du plan, facultatif) : les mises en prod, la plus récente en haut,
// DEP_ROWS par page, le changement de page en lettres qui défilent ; clic : la fenêtre « Tableau des départs » (une tuile
// par dépôt suivi, sa fiche DEV, STG et PRD ; LIVE.departs du cron live) ; mode TV : bloc « Les envs » au bout de « Qui fait quoi ».
// Couleurs : variables --dep-* (styles.css, surchargées par le thème d'un pack), lues aussi par le dessin du panneau.
let DEPR=null, DEP_PIN=null, DEP_PAL=null, DEP_SKIN=null; // DEP_PIN : page du panneau figée (captures)
const DEP_ROWS=3, DEP_PAGE_MS=5000, DEP_FLIP_MS=380;
const depRows=()=>(LIVE&&Array.isArray(LIVE.departs)?LIVE.departs:[]).filter(r=>r&&r.repo);
const depName=r=>String(r.label||String(r.repo).split('/').pop());
// l'adresse d'un env (dev, stg, prd) d'un dépôt : réglage `urls` du dépôt, recopié par le cron live ; http(s) seulement
// (des envs internes sont en http) ; null si inconnue
const envHref=u=>typeof u==='string'&&/^https?:\/\//i.test(u)?u:null;
const ENV_OF={staging:'stg'};
function envUrl(repo,env){
  const r=depRows().find(x=>String(x.repo).toLowerCase()===String(repo||'').toLowerCase());
  return r&&r.urls?envHref(r.urls[ENV_OF[env]||env]):null;
}
const depKey=ref=>(String(ref||'').match(/[A-Z][A-Z0-9]+-\d+/)||[null])[0]; // en majuscules : pas « bluegreen-17 »
// en prod à t (rejouable : une mise en prod d'après t n'est pas encore partie), la plus récente d'abord
const depFlights=t=>depRows().filter(r=>r.prd&&r.prd.ref&&!(ms(r.prd.end)>t)).sort((a,b)=>(ms(b.prd.end)||0)-(ms(a.prd.end)||0));
// l'heure si c'est le jour même, sinon le jour (JJ/MM), à l'heure du bureau
const depWhen=(end,t)=>{if(!end)return '';const d=parisDay(ms(end));return d===parisDay(t)?hm(ms(end)):d.slice(8,10)+'/'+d.slice(5,7);};
function depPal(){
  if(DEP_PAL&&DEP_SKIN===UI_SKIN)return DEP_PAL;
  const s=typeof getComputedStyle==='function'?getComputedStyle(document.documentElement):null;DEP_SKIN=UI_SKIN;DEP_PAL={};
  for(const k of ['frame','bg','row','row2','band','band-ink','name','prd','when'])DEP_PAL[k]=s?s.getPropertyValue('--dep-'+k).trim():'#888';
  return DEP_PAL;
}
const DEPARTS_BOARD={y:-1,draw:now=>{
  if(!DEPR)return;
  const {x,y,w,h}=DEPR, P=depPal(), L=depFlights(T), c2=x+Math.round(w*.46), c3=x+w-30, txt=(s,c,a,b)=>{ctx.fillStyle=c;ctx.fillText(s,a,b);};
  R(ctx,x-2,y-2,w+4,h+4,P.frame);R(ctx,x,y,w,h,P.bg);R(ctx,x,y,w,11,P.band);
  ctx.font=`bold 8px ${FONT_MONO}`;
  txt('✈ DÉPARTS',P['band-ink'],x+4,y+9);txt('PRD',P['band-ink'],c2,y+9);txt('LE',P['band-ink'],c3,y+9);
  const n=Math.max(1,Math.ceil(L.length/DEP_ROWS)), pg=DEP_PIN!=null?DEP_PIN%n:Math.floor(now/DEP_PAGE_MS)%n, into=now%DEP_PAGE_MS, flip=DEP_PIN==null&&n>1&&into<DEP_FLIP_MS;
  for(let i=0;i<DEP_ROWS;i++){
    const r=L[pg*DEP_ROWS+i], ry=y+22+i*11;
    R(ctx,x+2,ry-8,w-4,10,P[i%2?'row2':'row']);
    if(r)[[depName(r).toUpperCase().slice(0,10),P.name,x+4],[String(r.prd.ref).slice(0,8),P.prd,c2],[depWhen(r.prd.end,T),P.when,c3]].forEach(([s,c,cx],j)=>
      txt(flip?s.replace(/./g,(ch,k)=>(k+i+j)/12<into/DEP_FLIP_MS?ch:(Math.random()*36|0).toString(36).toUpperCase()):s,c,cx,ry));
  }
  if(!L.length)txt('AUCUN DÉPART',P.when,x+4,y+22);
  for(let p=0;n>1&&p<n;p++)R(ctx,x+w/2-n*3+p*6,y+h-3,3,2,p===pg?P.band:P.row);
}};
// ---------- la fenêtre : une tuile par dépôt (comme « L'équipe »), la fiche du dépôt choisi à droite (comme celle d'une
// personne) ; « ↗ » mène à l'env quand son adresse est connue ----------
const DEP_ENVS=['dev','stg','prd'], DEP_ICO={dev:'🧪',stg:'🎭',prd:'🚀'};
let DEP_SEL=null; // le dépôt de la fiche, gardé d'une lecture des données à l'autre
const depA=(cls,url,t,tip='')=>`<a class="${cls}" ${hrefOf(url)} target="_blank" rel="noopener" title="${esc(tip)}">${esc(t)}</a>`;
const depWho=o=>{const c=o.by?byChar(o.by):null;return {c,n:c?c.name:o.by||''};};
// un env que le dépôt n'a pas (réglage envs) : ni carré, ni lien, « pas de DEV » dans la fiche
const depHas=(r,env)=>!Array.isArray(r.envs)||r.envs.includes(env);
const depOn=(r,env)=>depHas(r,env)&&r[env]&&r[env].ref?r[env]:null;
const depLast=r=>Math.max(0,...DEP_ENVS.map(e=>{const o=depOn(r,e);return o&&ms(o.end)||0;}));
// jours du calendrier (heure du bureau) depuis la mise en prod ; null si elle est inconnue
function depAge(r,t){
  const o=depOn(r,'prd');if(!o||!o.end)return null;
  return Math.max(0,Math.round((Date.parse(parisDay(t))-Date.parse(parisDay(ms(o.end))))/864e5));
}
function depTag(r,t){
  const j=depAge(r,t);
  return j==null?'':`<span class="sctag dep-age">${j?j+' j en prod':'En prod ce jour'}</span>`;
}
// l'état d'un env, en couleur et en mots (infobulle, lecteur d'écran) : jour, bougé aujourd'hui ; neuf, déployé après la
// prod et différent d'elle ; vide ; calme
function depState(r,env,t){
  const o=depOn(r,env), p=depOn(r,'prd');
  if(!o)return ['vide','rien de déployé'];
  if(o.end&&parisDay(ms(o.end))===parisDay(t))return ['jour',"a bougé aujourd'hui"];
  if(env!=='prd'&&p&&o.ref!==p.ref&&ms(o.end)>ms(p.end))return ['neuf','plus récent que la prod'];
  return ['calme','rien de neuf'];
}
// le logo du projet (mep.logo du pack, posé dans la page à l'assemblage : CFG.logos), sinon ses initiales
const depInit=r=>{const w=depName(r).split(/[^\p{L}\p{N}]+/u).filter(Boolean);return (w.length>1?w[0][0]+w[1][0]:(w[0]||'?').slice(0,2)).toUpperCase();};
function depLogo(r){
  const u=(CFG.logos||{})[r.repo];
  return /^data:image\/png;base64,[\w+/=]+$/.test(u||'')?`<img class="dep-logo" src="${u}" alt="">`:`<span class="dep-logo dep-ini" aria-hidden="true">${esc(depInit(r))}</span>`;
}
function depTile(r,on,t){
  return `<button type="button" class="dep-t" data-dep="${esc(r.repo)}" aria-pressed="${!!on}">${depTag(r,t)}<span class="dep-pf">${depLogo(r)}</span><span class="dep-n">${esc(depName(r))}</span>`+
    `<span class="dep-chip dep-prd">${esc((depOn(r,'prd')||{}).ref||'pas de prod')}</span><span class="dep-sq">`+
    DEP_ENVS.filter(e=>depHas(r,e)).map(e=>{const [k,tip]=depState(r,e,t);return `<i class="${k}" title="${e.toUpperCase()} : ${tip}">${e.toUpperCase()}<span class="sr-only"> ${tip}</span></i>`;}).join('')+'</span></button>';
}
// ce qui tourne sur un env : version -> release, branche d'un ticket -> Jira (sa PR à côté), autre branche -> GitHub
function depVal(r,env,o){
  const gh='https://github.com/'+r.repo, k=!o.tag&&depKey(o.ref), tk=k&&ticketOf(k),
    pr=!o.tag&&TEAM&&[...TEAM.people.flatMap(p=>p.prs||[]),...(TEAM.other_prs||[])].find(x=>x.head===o.ref&&prRepo(x)===r.repo);
  const v=o.tag?depA('dep-chip'+(env==='prd'?' dep-prd':''),gh+'/releases/tag/'+encodeURIComponent(o.ref),o.ref,o.ref)
    :k&&JIRA_BROWSE!=='/browse/'?depA('dep-chip dep-br',JIRA_BROWSE+k,k,tk?tk.summary:o.ref):depA('dep-chip dep-br',gh+'/tree/'+o.ref,o.ref,o.ref);
  return v+(pr?depA('dep-pr',pr.url,'PR #'+pr.n,pr.title):'');
}
function depSlot(r,env,t){
  const E=env.toUpperCase(), o=depOn(r,env), w=o&&depWho(o), d=o&&depWhen(o.end,t);
  return `<div class="dep-slot"><span class="dep-env">${DEP_ICO[env]} ${E}</span>`+(o?depVal(r,env,o)+
    `<div class="dep-who">${w.c?`<span data-pt="${esc(w.c.key)}" data-s="24"></span>`:''}${esc(w.n)}${d?`<time${depState(r,env,t)[0]==='jour'?' class="jour"':''}>${d}</time>`:''}</div>`
    :`<span class="dep-none">${depHas(r,env)?'rien de déployé':'pas de '+E}</span>`)+'</div>';
}
function depFiche(r,t){
  const p=depOn(r,'prd'), w=p&&depWho(p), d=p&&depWhen(p.end,t),
    go=DEP_ENVS.map(e=>{const u=depHas(r,e)&&r.urls&&envHref(r.urls[e]);return u?`<a class="dep-go" href="${esc(u)}" target="_blank" rel="noopener" title="${esc(u)}" aria-label="Ouvrir ${e.toUpperCase()} de ${esc(depName(r))}">${e.toUpperCase()} ↗</a>`:'';}).join('');
  return `<article class="dep-f" aria-label="${esc(depName(r))}">${depTag(r,t)}<div class="dep-scene"><h3 class="dep-lab">${esc(depName(r))}</h3>${depLogo(r)}`+
    `<div class="dep-say">${p?depVal(r,'prd',p).replace('dep-chip dep-prd','dep-v'):'<b>Pas de prod</b>'}${p?`<small>en prod${d?' · '+d:''}${w.n?' · '+esc(w.n):''}</small>`:''}</div>${w&&w.c?`<span data-pt="${esc(w.c.key)}" data-s="72"></span>`:''}</div>`+
    `<div class="dep-slots">${depSlot(r,'stg',t)}${depSlot(r,'dev',t)}</div>${go?`<div class="dep-acts">${go}</div>`:''}</article>`;
}
// la couleur du décor : celle du logo, prise près de son bord du haut ; sans logo, le mur nu
function depTint(img){
  const go=()=>{try{
    const k=document.createElement('canvas');k.width=k.height=1;const g=k.getContext('2d');
    g.drawImage(img,img.naturalWidth/2,img.naturalHeight*.14,1,1,0,0,1,1);const [r,v,b,a]=g.getImageData(0,0,1,1).data;
    if(a>200)img.parentElement.style.setProperty('--pc',`rgb(${r},${v},${b})`);
  }catch(e){}};
  if(img.complete&&img.naturalWidth)go();else img.addEventListener('load',go,{once:true});
}
function departsFill(box){
  const L=depRows().slice().sort((a,b)=>depLast(b)-depLast(a)); // le dernier qui a bougé d'abord ; à égalité, l'ordre des réglages
  if(!L.length){box.innerHTML='<div class="empty">Pas encore de déploiement relu.</div>';return;}
  const act=document.activeElement, back=act&&box.contains(act)&&act.dataset?act.dataset.dep:null; // le focus survit à une relecture
  const cur=L.find(r=>r.repo===DEP_SEL)||L[0];
  box.innerHTML=`<div class="dep"><div class="dep-duo"><div class="dep-grid">${L.map(r=>depTile(r,r===cur,T)).join('')}</div><div class="dep-side" aria-live="polite">${depFiche(cur,T)}</div></div>`+
    `<p class="dep-key"><span><i class="jour"></i> a bougé aujourd'hui</span><span><i class="neuf"></i> plus récent que la prod</span><span><i class="calme"></i> rien de neuf</span><span><i class="vide"></i> rien de déployé</span></p></div>`;
  const dress=()=>{
    for(const e of box.querySelectorAll('.dep-side [data-pt]')){const c=byKey[e.dataset.pt];if(c)e.replaceWith(portrait(c,+e.dataset.s));}
    const s=box.querySelector('.dep-scene');if(s)sceneBg(s);
    for(const i of box.querySelectorAll('.dep-side img.dep-logo'))depTint(i);
  };
  for(const i of box.querySelectorAll('.dep-pf img.dep-logo'))depTint(i);
  dress();
  for(const b of box.querySelectorAll('.dep-t'))b.onclick=()=>{
    const r=L.find(x=>x.repo===b.dataset.dep);if(!r)return;
    DEP_SEL=r.repo;
    for(const x of box.querySelectorAll('.dep-t'))x.setAttribute('aria-pressed',String(x===b));
    const s=box.querySelector('.dep-side');s.innerHTML=depFiche(r,T);dress();
    if(s.scrollIntoView)s.scrollIntoView({block:'nearest'}); // petit écran : la fiche est au-dessus des tuiles
  };
  if(back){const b=[...box.querySelectorAll('.dep-t')].find(x=>x.dataset.dep===back);if(b)b.focus();}
}
const openDeparts=()=>openWide('departs','Tableau des départs',departsFill);
// ---------- mode TV : « Les envs », au bout de la colonne qui défile ----------
function tvDeparts(){
  const L=depRows(), line=(r,env)=>{const o=r[env]||{}, w=o.ref?depWho(o):{}, img=w.c?portraitUrl(w.c):'';
    return `<div class="tve-l"><i>${env.toUpperCase()}</i><em class="${!o.ref?'dep-none':env==='prd'?'dep-prd':o.tag?'':'dep-br'}">${esc(!o.ref?'·':o.tag?o.ref:depKey(o.ref)||o.ref)}</em>`+
      `<span>${img?`<img src="${img}" alt="">`:''}${esc(w.n||'')}</span></div>`;};
  return L.length?'<h2>Les envs</h2>'+L.map(r=>`<div class="tve"><b>${esc(depName(r))}</b>${['dev','stg','prd'].filter(e=>depHas(r,e)).map(e=>line(r,e)).join('')}</div>`).join(''):'';
}
