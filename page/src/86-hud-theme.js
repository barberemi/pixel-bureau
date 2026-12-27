// ---------- le HUD : 🎨 Thème, un écran de skins de jeu dans le panneau central ----------
// Trois rangées : le thème de la page (UI_SKINS, applySkin : gardé dans ce navigateur, comme le bouton 🎨), l'univers du
// plan (88-univers.js : le Bureau, ou tout un décor ; gardé pareil, il se marie avec tous les thèmes) et le décor de
// saison (THEMES de 46-themes.js : selon la date, forcé ou aucun ; le temps de la visite, comme le sélecteur de « Comment
// lire le plan »). À droite l'aperçu du choix : une page en miniature aux couleurs du thème, le plan pris sur le canvas
// courant, la palette lue en posant le thème le temps d'une lecture. Un clic choisit, un second clic (ou Entrée) applique.
// « Plus de thèmes » : le pas à pas du guide (un thème aux couleurs de l'entreprise dans le pack d'équipe)
const HT_DOC='https://github.com/barberemi/pixel-bureau/blob/main/guide/equipe.md#5-les-couleurs-de-ton-entreprise';
const HT={sel:null,timer:0}; // ['skin', id], ['univers', '' | id de UNI.liste] ou ['season', 'auto' | id de THEMES | 'off']
const HT_VARS=[['bg','Fond'],['panel','Panneau'],['ink','Texte'],['accent','Accent'],['ok','OK'],['warn','Alerte'],['err','Erreur'],['chip','Puce']];
const HT_DESC={darkmode:'Le thème par défaut : nuit bleue, cadres noirs et ombres, comme l\'appli de poche.',
  newsroom:'Une chaîne d\'info en continu : blanc et bleu vif, toujours clair ; en mode TV, Newsroom nuit.'};
const htSkins=()=>Object.keys(UI_SKINS);
// la palette de chaque thème : poser data-skin le temps de lire ses variables, puis revenir au thème affiché
function htPalettes(){
  const root=document.documentElement, cur=root.dataset.skin, out={};
  for(const k of htSkins()){
    out[k]={};
    try{root.dataset.skin=k;const cs=getComputedStyle(root);for(const [v] of [...HT_VARS,['muted'],['on-accent']])out[k][v]=cs.getPropertyValue('--'+v).trim();}catch(e){}
  }
  root.dataset.skin=cur||UI_SKIN;
  return out;
}
const htDay=md=>md.split('-').reverse().join('/');
function htSeasons(){
  const keep=THEME_FORCE;let auto=null;
  try{THEME_FORCE=null;auto=themeAt(T);}finally{THEME_FORCE=keep;}
  const off=(CFG.ui||{}).themes===false;
  return [{id:'auto',ico:'📅',label:'Selon la date',sub:off?'coupé par l\'installation':auto?auto.ico+' '+auto.label+' aujourd\'hui':'rien aujourd\'hui',cur:!THEME_FORCE},
    ...THEMES.map(t=>({id:t.id,ico:t.ico,label:t.label,sub:'du '+htDay(t.from)+' au '+htDay(t.to),cur:THEME_FORCE===t.id})),
    {id:'off',ico:'🚫',label:'Aucun',sub:'jamais de décor',cur:THEME_FORCE==='off'}];
}
// l'univers posé, ou demandé pendant que les images du décor arrivent (UNI.voulu)
const htUnivers=()=>[{id:'',ico:'🏢',label:'Le Bureau',sub:'le décor d\'origine',desc:'Le Bureau comme il est né : open space, parquet et moquette, la rue d\'en face aux fenêtres.'},
  ...Object.values(UNI.liste)].map(u=>({...u,cur:UNI.voulu===u.id}));
const htCol=v=>v?esc(v):'transparent';
// la page en miniature aux couleurs du thème : barre du haut, le plan (canvas courant), le panneau de droite et ses puces
function htMini(p,big){
  return `<div class="pt-mini${big?' big':''}" style="background:${htCol(p.bg)}"><i class="h" style="background:${htCol(p.panel)}"><i style="background:${htCol(p.accent)}"></i><i class="l" style="background:${htCol(p.ink)}"></i></i>`+
    `<span class="pl"><canvas class="pt-cv" width="160" height="80"></canvas></span>`+
    `<span class="sd" style="background:${htCol(p.panel)}"><i class="l" style="background:${htCol(p.ink)}"></i><i class="l s" style="background:${htCol(p.muted)}"></i>`+
    `<span class="ch"><i style="background:${htCol(p.ok)}"></i><i style="background:${htCol(p.warn)}"></i><i style="background:${htCol(p.err)}"></i></span>`+
    `<i class="l" style="background:${htCol(p.muted)}"></i><i class="b" style="background:${htCol(p.accent)}"></i></span></div>`;
}
// le plan tel qu'il est à l'écran, recopié dans chaque miniature (drawImage : aucune lecture de pixels)
function htThumbs(body){
  const cv=document.getElementById('cv');if(!cv||!cv.width)return;
  for(const c of body.querySelectorAll('.pt-cv')){
    try{c.height=Math.max(1,Math.round(c.width*cv.height/cv.width));const x=c.getContext('2d');x.imageSmoothingEnabled=true;x.drawImage(cv,0,0,c.width,c.height);}catch(e){}
  }
}
// le plan vivant dans les miniatures, tant que le panneau est ouvert (close() arrête la boucle)
function htTick(body){if(HUD.panel!=='theme')return;htThumbs(body);HT.timer=setTimeout(()=>htTick(body),1000);}
function htDraw(body){
  const pal=htPalettes(), S=htSeasons(), V=htUnivers(), [kind,id]=HT.sel||['skin',UI_SKIN];
  const card=k=>{const p=pal[k]||{}, on=kind==='skin'&&id===k;
    return hudBtn('pt-c'+(k===UI_SKIN?' cur':'')+(on?' sel':''),htMini(p)+`<b>${esc(UI_SKINS[k])}</b>`+
      `<span class="sw">${['bg','panel','accent','ok','warn','err'].map(v=>`<i style="background:${htCol(p[v])}"></i>`).join('')}</span><small>${esc(HT_DESC[k]||'Thème du pack d\'équipe.')}</small>`,
      `data-hsk="${esc(k)}" aria-pressed="${k===UI_SKIN}" title="${esc(UI_SKINS[k])}${k===UI_SKIN?' (actuel)':''}"`);};
  const sea=s=>hudBtn('pt-d'+(s.cur?' cur':'')+(kind==='season'&&id===s.id?' sel':''),`<span class="e">${s.ico}</span><b>${esc(s.label)}</b><small>${esc(s.sub)}</small>`,
    `data-ts="${esc(s.id)}" aria-pressed="${s.cur}" title="${esc(s.label)} : ${esc(s.sub)}"`);
  const uni=u=>hudBtn('pt-d'+(u.cur?' cur':'')+(kind==='univers'&&id===u.id?' sel':''),`<span class="e">${u.ico}</span><b>${esc(u.label)}</b><small>${esc(u.sub)}</small>`,
    `data-tu="${esc(u.id)}" aria-pressed="${u.cur}" title="${esc(u.label)} : ${esc(u.sub)}"`);
  let pv;
  if(kind==='univers'){
    const u=V.find(x=>x.id===id)||V[0];
    pv=`<div class="pt-big"><canvas class="pt-cv" width="320" height="160"></canvas>${u.cur?'':`<span class="e">${u.ico}</span>`}</div>`+
      `<h5>${esc(u.label)}${u.cur?'<i>Actuel</i>':'<i>Aperçu</i>'}</h5><p>${esc(u.desc)}</p><p>Seul l'habit du plan change : tes données, tes clics et le thème des panneaux restent les mêmes.</p>`;
  }else
  if(kind==='season'){
    const s=S.find(x=>x.id===id)||S[0];
    pv=`<div class="pt-big"><canvas class="pt-cv" width="320" height="160"></canvas><span class="e">${s.ico}</span></div>`+
      `<h5>${esc(s.label)}${s.cur?'<i>Actuel</i>':'<i>Aperçu</i>'}</h5><p>${esc(s.sub)}. Chapeaux, décor et effets sur le plan, le temps de la visite.</p>`;
  }else{
    const p=pal[id]||{};
    pv=htMini(p,true)+`<h5>${esc(UI_SKINS[id]||id)}${id===UI_SKIN?'<i>Actuel</i>':'<i>Aperçu</i>'}</h5><p>${esc(HT_DESC[id]||'Thème du pack d\'équipe.')}</p>`+
      `<div class="pt-pal">${HT_VARS.map(([v,l])=>`<div><i style="background:${htCol(p[v])}"></i><span>${l}</span></div>`).join('')}</div>`+
      `<div class="pt-ui" style="background:${htCol(p.panel)};color:${htCol(p.ink)}"><span class="b" style="background:${htCol(p.accent)};color:${htCol(p['on-accent'])}">Bouton</span>`+
      `<span class="t" style="background:${htCol(p.ok)}">Déployé</span><span class="t" style="background:${htCol(p.err)}">Panne</span><span class="x">Texte</span></div>`;
  }
  const isCur=kind==='skin'?id===UI_SKIN:((kind==='univers'?V:S).find(x=>x.id===id)||{}).cur;
  body.innerHTML=`<div class="pt-wrap"><div class="pt-left">`+
    `<div class="pt-sec"><h4>🖼 Thème de la page<small>${plural(htSkins().length,'thème','thèmes')}</small></h4><div class="pt-grid">${htSkins().map(card).join('')}`+
      `<a class="pt-c lock" href="${HT_DOC}" target="_blank" rel="noopener" title="Ajouter un thème aux couleurs de ton entreprise (guide, sur GitHub)"><span class="e">📦</span><b>Plus de thèmes</b><small>Un pack d'équipe peut en ajouter : ils arrivent ici.</small><span class="go">↗ Comment faire</span></a></div></div>`+
    `<div class="pt-sec"><h4>🗺 Univers du plan<small>murs, meubles, tenues, étages et paysage</small></h4><div class="pt-s">${V.map(uni).join('')}</div></div>`+
    `<div class="pt-sec"><h4>🎄 Décor de saison<small>chapeaux, décor et effets sur le plan</small></h4><div class="pt-s">${S.map(sea).join('')}</div></div>`+
    `<div class="pt-foot"><kbd>←</kbd><kbd>→</kbd>choisir <kbd>↑</kbd><kbd>↓</kbd>rangée <kbd>Entrée</kbd>appliquer <kbd>Échap</kbd>revenir sans changer</div>`+
    `</div><div class="pt-pv">${pv}<div class="pt-go">${hudBtn('ok'+(isCur?' dis':''),isCur?'✓ Appliqué':'▶ Appliquer','data-tgo="apply"')}${hudBtn('','Revenir','data-tgo="back" title="Fermer sans changer (Échap)"')}</div></div></div>`;
  htThumbs(body);
  if(typeof pixHtml==='function')pixHtml(body);
  body.onclick=e=>{
    const t=e.target.closest('[data-hsk],[data-tu],[data-ts],[data-tgo]');if(!t)return;
    if(t.dataset.tgo==='back')return hudClose();
    if(t.dataset.tgo==='apply')return htApply(body);
    const sel=t.dataset.hsk!=null?['skin',t.dataset.hsk]:t.dataset.tu!=null?['univers',t.dataset.tu]:['season',t.dataset.ts];
    if(HT.sel&&HT.sel[0]===sel[0]&&HT.sel[1]===sel[1])return htApply(body);
    htPick(body,sel);
  };
}
function htPick(body,sel){
  HT.sel=sel;htDraw(body);
  body.querySelector(sel[0]==='skin'?`[data-hsk="${sel[1]}"]`:sel[0]==='univers'?`[data-tu="${sel[1]}"]`:`[data-ts="${sel[1]}"]`)?.focus({preventScroll:true});
}
function htApply(body){
  const [kind,id]=HT.sel||['skin',UI_SKIN];
  if(kind==='skin')applySkin(id,true);
  else if(kind==='univers')UNI.set(id,true);
  else{THEME_FORCE=id==='auto'?null:id;const s=document.getElementById('themesel');if(s)s.value=THEME_FORCE||'';}
  hudRender();
  if(body){htDraw(body);body.querySelector('[data-tgo="apply"]')?.focus({preventScroll:true});}
}
// ← → dans la rangée, ↑ ↓ d'une rangée à l'autre, Entrée applique (avant les touches du HUD, posées au démarrage)
function htKey(e){
  if(!hudOn()||HUD.panel!=='theme'||HUD.menu||e.metaKey||e.ctrlKey||e.altKey)return;
  const body=document.querySelector('#immb-panel .immb-pbody');if(!body)return;
  const [kind,id]=HT.sel||['skin',UI_SKIN], rows={skin:htSkins(),univers:htUnivers().map(u=>u.id),season:htSeasons().map(s=>s.id)};
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
    const L=rows[kind], i=Math.max(0,L.indexOf(id));htPick(body,[kind,L[(i+(e.key==='ArrowRight'?1:L.length-1))%L.length]]);
  }else if(e.key==='ArrowUp'||e.key==='ArrowDown'){
    const O=Object.keys(rows), to=O[(O.indexOf(kind)+(e.key==='ArrowDown'?1:O.length-1))%O.length], i=Math.max(0,rows[kind].indexOf(id));htPick(body,[to,rows[to][Math.min(i,rows[to].length-1)]]);
  }else if(e.key==='Enter'){
    if(e.target&&e.target.closest&&e.target.closest('[data-tgo]'))return; // Appliquer / Revenir : leur clic (85-hud.js)
    htApply(body);
  }else return;
  e.preventDefault();e.stopImmediatePropagation();
}
addEventListener('keydown',htKey,true);
immB.register('theme',{title:'Thème',icon:'🎨',cls:'pt-panel',render(body){HT.sel=['skin',UI_SKIN];htDraw(body);
  clearTimeout(HT.timer);HT.timer=setTimeout(()=>htTick(body),400);},
  close(){HT.sel=null;clearTimeout(HT.timer);HT.timer=0;}});
