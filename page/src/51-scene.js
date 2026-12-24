// ---------- le panneau de droite comme l'appli de poche : scène en tête de fiche, étiquette d'état, étapes en carrés ----------
// La scène reprend celle des gates de l'appli (poche/index.html .stage) : le mur, le nom dans une étiquette noire en haut à
// gauche, le personnage collé en bas à gauche, une bulle à droite qui dit ce qu'il fait maintenant (whoLine, 72-whoboard.js).
// La liste « Toute l'équipe » passe en tuiles de plateau : même mur, même étiquette, l'état penché en coin.
const SCENE_WALL='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAABACAYAAAB7jnWuAAAAz0lEQVR42u2WMQ6CQBBFh800UHAItLO08RZWVlwdLQmxtNASKxOCRtxZNpOYNxUh2f0vM9k/v2iPp1EcSx+3u6e+BHEuAADQ/jr4Amy2jeADAACAD+ADAACAD+ADAACAD+ADAACAD6TUubtIyh1mHyjr6u2f5a7gKS4iopZDL7EpyPQ7Bkats5t3wdoB8zOcC5Z19XE0q3fgm4ilC8Vhtx/JAywjAMgDf+sDv2SFLD4Qs66Dp3jSOl4rK2iO2cdkhSzPMCYraO75L3XBPQ88AS85YEUqdItSAAAAAElFTkSuQmCC'; // poche/decor/sol.png
// l'étiquette d'état : vert au travail, jaune t'attend, rouge en panne, bleu en réunion ou à la fête, gris dispo, gris foncé absent
const SCENE_TAG={work:['Au travail','work'],srv:['Au travail','work'],thumbs:['Au travail','work'],
  gate:["T'attend",'wait'],ask:['Question','wait'],error:['En panne','err'],
  meet:['En réunion','meet'],daily:['En réunion','meet'],planning:['En réunion','meet'],retro:['En réunion','meet'],kickoff:['En réunion','meet'],
  mep:['En MEP','meet'],deliver:['En MEP','meet'],party:['À la fête','meet'],pizza:['À la fête','meet'],cheer:['À la fête','meet'],
  coffee:['Pause café',''],off:['Parti','abs'],gone:['Parti','abs'],absent:['Absent','abs']};
// le boss n'est pas toujours « Dispo » : à son bureau, au daily, au café, au saxophone, devant la MEP ou à sa fête
function bossTag(st){
  if(st.st==='boss')return st.bubble&&String(st.bubble).startsWith('✋')?['À valider','wait']:['Au bureau',''];
  if(st.st==='daily')return ['Au daily','meet'];
  if(st.st==='sax')return ['Au saxo','meet'];
  if(st.st==='party')return ['À la fête','meet'];
  if(st.st==='idle'&&st.zone==='stageout')return ['Suit la MEP','meet'];
  return SCENE_TAG[st.st]||['Au bureau',''];
}
function sceneTag(c,st){
  st=st||c._st||stateAt(c,T);
  if(c.boss)return bossTag(st);
  if(st.abs)return ['Absent','abs'];
  if(st.tt&&!WHO_ATTN.includes(st.st))return ['🏠 Télétravail','tele']; // la maison passe en icône pixel (46-icones.js)
  if(st.st==='off'&&cronGuest(c))return sandFailed(c,T)?SCENE_TAG.error:['Au repos','abs']; // 49-marchand.js
  return SCENE_TAG[st.st]||['Dispo',''];
}
const sceneTagHtml=t=>t&&t[0]?`<span class="sctag${t[1]?' '+t[1]:''}">${esc(t[0])}</span>`:'';
// ---------- décors dessinés en vrai pixel art (une image de quelques pixels agrandie, nette) ----------
// p : liste de [couleur, x, y, l, h] ; null si le canvas n'existe pas (tests)
function pxArt(w,h,p){
  try{const cv=document.createElement('canvas');cv.width=w;cv.height=h;const g=cv.getContext('2d');
    for(const [c,x,y,l,hh] of p){g.fillStyle=c;g.fillRect(x,y,l||1,hh||1);}
    return cv.toDataURL();}catch(e){return null;}
}
const SCENE_ART={};
// la mare du canard : berge herbue, roseaux, eau à reflets, un nénuphar (32 × 42, répété en largeur)
function artMare(){
  const p=[['#3d8fd6',0,0,32,42],['#2f7fc4',0,30,32,12],['#2a6fae',0,38,32,4],['#4f8f3a',0,0,32,6],['#3d7a2c',0,5,32,1],['#2f5f22',0,6,32,1]];
  for(const [x,y,l] of [[3,12,4],[18,10,3],[10,17,5],[25,20,4],[4,24,3],[15,27,4],[27,33,3],[7,35,4],[20,37,3]])p.push(['#7cc0f0',x,y,l,1],['#2f7fc4',x+1,y+1,l-1,1]);
  for(const [x,h] of [[2,9],[4,12],[6,8],[29,10]])p.push(['#2f5f22',x,6-h+6,1,h],['#8a5a2b',x,6-h+5,1,2]); // roseaux et leurs massettes
  p.push(['#3d7a2c',12,22,7,3],['#4f8f3a',13,22,5,2],['#3d8fd6',15,22,2,1],['#ff8fb0',16,21,1,1]); // nénuphar et sa fleur
  for(const [x] of [[8],[22],[30]])p.push(['#6fae4f',x,1,1,2]);
  return pxArt(32,42,p);
}
// la faille du Balrog : roche sombre fendue, braises, une coulée de lave en bas (32 × 42, répété en largeur)
function artLave(){
  const p=[['#2a1512',0,0,32,42],['#3a1d18',0,0,15,9],['#3a1d18',17,4,15,8],['#331a15',4,12,12,8],['#3a1d18',19,15,13,7],['#331a15',0,22,10,6]];
  for(const [x,y,l,h] of [[15,0,1,10],[16,10,1,3],[2,10,12,1],[18,13,1,9],[9,21,9,1],[24,23,1,5],[0,29,32,1]])p.push(['#160a08',x,y,l,h]);
  p.push(['#7a2a14',0,30,32,2],['#c8401c',0,32,32,2],['#ff7a2f',0,34,32,8]);
  for(const [x,y,l] of [[2,35,4],[11,37,5],[21,35,3],[27,38,4],[6,40,3],[16,40,4]])p.push(['#ffb347',x,y,l,1]);
  for(const [x,y] of [[13,36],[23,39],[4,38]])p.push(['#ffe08a',x,y,1,1]);
  for(const [x,y] of [[7,5],[25,9],[12,16],[28,19],[5,25],[20,26]])p.push(['#ff7a2f',x,y,1,1]); // braises dans la roche
  for(const [x,y] of [[8,31],[19,31],[29,31]])p.push(['#c8401c',x,y-1,2,1]);
  return pxArt(32,42,p);
}
// le bureau du boss : lambris de bois à clous dorés (16 × 42, répété) ; son trône doré, large, à créneaux (50 × 40)
function artLambris(){
  return pxArt(16,42,[['#6b3a1e',0,0,16,42],['#7e4624',8,0,8,42],['#4a2712',7,0,1,42],['#4a2712',15,0,1,42],['#5a3018',0,20,16,1],['#ffe08a',3,4,1,1],['#ffe08a',11,30,1,1],['#8a5230',9,8,1,6],['#5e3319',2,26,1,7]]);
}
function artTrone(){
  const O='#000',G='#f2c94c',L='#ffe08a',D='#c99a1e',R='#b3122e',RD='#8a0e22';
  const p=[
    // dossier à créneaux : contour noir puis l'or
    [O,14,0,22,1],[O,9,1,6,1],[O,35,1,6,1],[O,4,4,6,1],[O,40,4,6,1],
    [G,15,1,20,30],[G,10,2,30,29],[G,5,5,40,26],
    [O,14,0,1,2],[O,35,0,1,2],[O,9,1,1,4],[O,40,1,1,4],[O,4,4,1,27],[O,45,4,1,27],
    [L,15,1,20,1],[L,10,2,5,1],[L,35,2,5,1],[L,5,5,4,1],[L,41,5,4,1],[L,6,6,1,22],
    [D,43,6,1,24],[D,15,4,1,2],[D,34,4,1,2],
    // le dossier en velours rouge, et ses clous
    [O,12,6,26,1],[O,12,6,1,19],[O,37,6,1,19],[R,13,7,24,18],[RD,13,21,24,4],[L,24,3,2,2],[L,12,26,1,1],[L,37,26,1,1],
    // accoudoirs et assise
    [O,1,20,10,1],[G,1,21,10,8],[L,1,21,10,1],[D,1,27,10,2],[O,0,20,1,10],
    [O,39,20,10,1],[G,39,21,10,8],[L,39,21,10,1],[D,39,27,10,2],[O,49,20,1,10],
    [O,8,25,34,1],[R,9,26,32,3],[RD,9,28,32,1],[O,5,29,40,1],[G,5,30,40,2],[D,5,31,40,1],
    // les deux marches, le tapis rouge au milieu
    [O,2,33,46,1],[D,2,34,46,2],[G,2,34,46,1],[O,0,36,50,1],[D,0,37,50,3],[G,0,37,50,1],[R,19,33,12,7],[RD,19,38,12,2],[O,18,33,1,7],[O,31,33,1,7]];
  return pxArt(50,40,p);
}
// l'employé du sprint : confettis sur le mur (32 × 42, répété) ; son socle doré marqué « 1 » (40 × 14)
function artConfettis(){
  const p=[];const C=['#ffd166','#ff5d5d','#57cc6b','#9cc7ff','#f2a6ff'];
  for(const [x,y,i] of [[3,4,0],[11,9,1],[22,3,2],[28,12,3],[6,17,4],[17,21,0],[26,27,1],[2,31,2],[13,35,3],[24,38,4],[9,26,0],[19,13,4]])p.push([C[i],x,y,2,1],[C[i],x+1,y+1,1,1]);
  return pxArt(32,42,p);
}
function artSocle(){
  const O='#000',G='#f2c94c',L='#ffe08a',D='#c99a1e';
  return pxArt(40,14,[[O,0,0,40,1],[O,0,0,1,14],[O,39,0,1,14],[G,1,1,38,13],[L,1,1,38,2],[D,1,11,38,3],[O,1,3,38,1],
    [O,18,5,3,1],[O,19,4,2,1],[O,19,5,2,6],[O,17,10,6,1]]); // le chiffre 1
}
function sceneArt(k){if(!(k in SCENE_ART))SCENE_ART[k]=({mare:artMare,lave:artLave,lambris:artLambris,trone:artTrone,podium:artConfettis,socle:artSocle})[k]();return SCENE_ART[k];}
// fond de la scène (ou d'une tuile) : le mur de l'appli ; la mare du canard, la lave du Balrog, le lambris du boss
function sceneBg(el,k){
  const u=k&&sceneArt(k==='trone'?'lambris':k);
  if(u&&k==='podium'){el.style.backgroundImage=`url(${u}),url(${SCENE_WALL})`;el.style.backgroundSize='96px 126px,39px 78px';el.style.backgroundPosition='0 0,0 0';el.classList.add('bg-podium');}
  else if(u){el.style.backgroundImage=`url(${u})`;el.style.backgroundSize=k==='trone'?'48px 126px':'96px 126px';el.style.backgroundPosition='0 100%';el.classList.add('bg-'+k);}
  else{el.style.backgroundImage=`url(${SCENE_WALL})`;el.style.backgroundSize='39px 78px';el.style.backgroundPosition='0 0';}
}
// la scène : o = {fig : portrait (canvas), name, say, sub, tag : [texte, classe], bg : mare | lave | trone, edit : bouton}
function sceneBanner(side,o){
  const b=document.createElement('div');b.className='scene';sceneBg(b,o.bg);
  const clip=document.createElement('div');clip.className='clip';b.appendChild(clip);
  const tr=o.bg==='trone'&&sceneArt('trone');
  if(tr)clip.insertAdjacentHTML('beforeend',`<img class="trone" src="${tr}" alt="">`);
  const so=o.bg==='podium'&&sceneArt('socle');
  if(so)clip.insertAdjacentHTML('beforeend',`<img class="socle" src="${so}" alt="">`);
  if(o.fig){o.fig.classList.add('av');clip.appendChild(o.fig);}
  clip.insertAdjacentHTML('beforeend',`<div class="sthead"><span class="stn">${esc(o.name)}</span></div><div class="say"><span class="sayt">${esc(o.say||'Rien en cours.')}</span>${o.sub?`<small>${esc(o.sub)}</small>`:''}</div>`);
  b.insertAdjacentHTML('beforeend',sceneTagHtml(o.tag));
  if(o.edit)clip.querySelector('.sthead').appendChild(o.edit); // ✎ collé au nom : la bulle garde toute sa place
  side.appendChild(b);return b;
}
// la scène d'un personnage : « Nom · rôle » (« Nom · famille » pour un agent rangé, 32-familles.js), ce qu'il fait maintenant
function charScene(side,c,st,edit){
  const k=famKind(c), fam=k&&AFAM[k]?AFAM[k].t:'';
  let what='',sub='';
  try{const l=whoLine(c,st,T);what=l.what||'';sub=l.sub||'';}catch(e){}
  if(!what)sub=c.role||'';
  else if(!sub&&st.label&&st.label!==what)sub=st.label;
  const nm=agentTag(c)+c.name+(c.apprentice?' 🎓':'');
  return sceneBanner(side,{fig:portrait(c,96),name:nm+' · '+(fam||c.role||''),say:what,sub,tag:sceneTag(c,st),bg:c.boss?'trone':null,edit});
}
// ---------- les étapes du run en carrés qui se suivent ----------
// le dernier run commencé ; gabarit = le run le plus long du même workflow (les étapes à venir en gris)
function stepsStrip(side,c){
  const rs=(c.runs||[]).filter(r=>r._s<=T&&r.steps&&r.steps.length), r=rs[rs.length-1];if(!r)return;
  const tpl=c.runs.filter(x=>x.wf===r.wf&&x.steps).reduce((a,x)=>x.steps.length>a.length?x.steps:a,r.steps);
  const live=!r._e||r._e>T, cur=live?stepAt(r,T):null, ci=cur?r.steps.indexOf(cur):r.steps.length;
  let done=0;
  const sq=tpl.map((t,i)=>{
    const s=r.steps[i];
    if(!s||i>ci)return `<i class="todo" title="${esc((s||t).n)} : à venir"></i>`;
    if(s.s==='Failed'){return `<i class="ko" title="${esc(s.n)} : échec"></i>`;}
    if(i===ci&&live){const w=s.s==='WaitingApproval';return `<i class="${w?'wait':'run'}" title="${esc(s.n)} : ${w?"t'attend":'en cours'}"></i>`;}
    if(s.s==='Success'||live)done++;
    return s.s==='Success'||live?`<i class="ok" title="${esc(s.n)} : fait"></i>`:`<i class="todo" title="${esc(s.n)} : ${esc(STATUS_TXT[s.s]||s.s||'à venir')}"></i>`;
  }).join('');
  const d=document.createElement('div');d.className='scsteps';
  d.innerHTML=`<div class="sq" role="img" aria-label="${done} étapes faites sur ${tpl.length}">${sq}</div><div class="cap">${esc(clean(r.wf_name||'Run'))} · <b>${done}/${tpl.length} étapes</b></div>`;
  side.appendChild(d);
}
// ---------- stats d'un agent en une ligne, et ses 30 derniers runs en carrés ----------
function runsLine(side,c){
  const done=(c.top||c.runs).filter(r=>r._s<=T);
  const ok=done.filter(r=>r.status==='Success').length, ko=done.filter(r=>r.status==='Failed').length, tok=done.reduce((a,r)=>a+(r.tok||0),0);
  const last=done.slice(-30), d=document.createElement('div');d.className='runsl';
  d.innerHTML=`<div class="l">${plural(done.length,'run','runs')} · <span class="ok">${ok} ✓</span> · <span class="${ko?'ko':''}">${ko} ✗</span> · ${fmtTok(tok)} jetons</div>`+
    (last.length?`<div class="q">${last.map(r=>`<i class="${r.status==='Failed'?'ko':r._e&&r._e<=T?'':r.status==='WaitingApproval'?'wait':'run'}" title="${hm(r._s)} · ${esc(STATUS_TXT[r.status]||r.status)}"></i>`).join('')}</div>`+
    `<div class="c">${last.length>1?'les '+last.length+' derniers runs, du plus ancien au plus récent':'son seul run du jour'}</div>`:'');
  side.appendChild(d);
}
// ---------- un bouton hachuré à la place d'un texte d'attente : la raison au survol ----------
function waitBtn(box,label,why){
  const b=document.createElement('button');b.type='button';b.disabled=true;b.dataset.px='1';b.className='waitbtn';
  b.textContent=label;b.title=why;b.setAttribute('aria-label',label+' : '+why);box.appendChild(b);return b;
}
// ---------- la barre unique collée en haut du panneau : ‹ retour · ce qu'on regarde · Replier › ----------
function sideNav(nx){
  const back=[...nx.children].find(e=>e.matches&&e.matches('button.back')), fold=[...nx.children].find(e=>e.matches&&e.matches('button.sidefold-btn'));
  if(!back&&!fold)return;
  if(fold&&document.body.classList.contains('sidefold'))return; // replié : le seul bouton ⟨
  const bar=document.createElement('div');bar.className='sidenav';
  if(back){const k=back.querySelector('kbd');if(k)k.remove();back.textContent='‹ '+back.textContent.replace(/^←\s*/,'');bar.appendChild(back);}
  else bar.appendChild(document.createElement('span'));
  const t=document.createElement('b');t.className='snt';t.textContent=sel&&byKey[sel]?byKey[sel].name:backLabel(sel);bar.appendChild(t);
  if(fold){fold.textContent='Replier ›';bar.appendChild(fold);}else bar.appendChild(document.createElement('span'));
  nx.prepend(bar);
}
// ---------- la liste en tuiles de plateau ----------
// recherche dans la liste : nom, rôle, nom d'origine ; sans accents ni majuscules
let WHO_Q='';
const foldTxt=s=>String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
const whoMatch=c=>!WHO_Q.trim()||foldTxt([c.name,c.baseName,c.role].join(' ')).includes(foldTxt(WHO_Q.trim()));
function whoSearch(side){
  const f=document.createElement('input');f.type='search';f.className='who-q';f.dataset.fid='who-q';f.value=WHO_Q;
  f.placeholder='Chercher quelqu\'un…';f.setAttribute('aria-label','Chercher quelqu\'un dans la liste');
  f.oninput=()=>{if(WHO_Q===f.value)return;WHO_Q=f.value;renderSide(true);const n=document.querySelector('#side input.who-q');if(n&&n.setSelectionRange){const e=n.value.length;n.setSelectionRange(e,e);}};
  const w=document.createElement('label');w.className='who-qbox';w.innerHTML='<span class="ico" aria-hidden="true">🔍</span>';w.appendChild(f);
  side.appendChild(w);
}
// une ligne de la liste devient une tuile : fond de mur, portrait en bas, nom en étiquette, état en coin ; le texte d'avant
// reste pour les lecteurs d'écran
function whoTile(b,name,tag,bg){
  b.classList.add('tile');sceneBg(b,bg);
  const tr=bg==='trone'&&sceneArt('trone');if(tr)b.insertAdjacentHTML('afterbegin',`<img class="trone" src="${tr}" alt="">`); // le boss sur son trône, comme dans sa fiche
  const cv=b.querySelector('canvas');if(cv){cv.style.width=cv.style.height='64px';}
  b.insertAdjacentHTML('beforeend',`<span class="stn" aria-hidden="true">${esc(name)}</span>${tag&&tag[0]?`<span class="sctag${tag[1]?' '+tag[1]:''}" aria-hidden="true">${esc(tag[0])}</span>`:''}`);
}
// ---------- les autres vues du panneau : un objet pixel en figure, la scène d'un étage ----------
// un objet en pixel (PIX_ICONS, 46-icones.js) agrandi en figure de scène : 🚀 plateau TV, 📡 services, 💰 paie, 📌 post-it, ✋
function icoFig(e){
  try{const c=pixIcon(e);if(!c)return null;const k=document.createElement('canvas');k.width=c.width;k.height=c.height;
    const g=k.getContext('2d');g.imageSmoothingEnabled=false;g.drawImage(c,0,0);k.className='ico';return k;}catch(x){return null;}
}
// en tête de la liste d'un étage (les bureaux, pas une fiche ouverte) : l'agent du métier en tenue, les bureaux occupés et ceux
// qui t'attendent ; le titre de l'étage passe dans l'étiquette
const FLOOR_SCENE={1:['impl',"1er · Atelier d'implémentation"],'-1':['support','-1 · Caserne Support'],2:['revue','2e · Rédaction'],3:['retours','3e · Retours']};
function floorScene(nx){
  const fs=FLOOR_SCENE[FLOOR], at=fs&&nx.querySelector(':scope>.atelier');
  if(!at||at.querySelector('.at-back,.rd-back')||!at.firstElementChild||!at.firstElementChild.matches('h2.at-h'))return;
  const rooms=[...at.querySelectorAll(':scope>.at-room')], wait=rooms.filter(r=>r.querySelector('.at-tag.wait')).length;
  const tmp=document.createElement('div');
  const sc=sceneBanner(tmp,{fig:floorFig(),name:fs[1],say:rooms.length?plural(rooms.length,'bureau occupé','bureaux occupés'):'Personne au travail',
    sub:wait?plural(wait,"t'attend","t'attendent"):'',tag:wait?[wait+' pour toi','wait']:rooms.length?['Au travail','work']:['Calme','']});
  at.classList.add('listed');at.before(sc);
}

// ---------- la fiche d'un bureau d'étage : la scène, un carré par poste, une carte par poste qui compte, le reste en pastilles ----------
// rows : [{i,n,d,s,tag,t,attr}] ; s : ok, rep, run, wait, bloq, err, avis, skip ou '' (à venir) ; tag : l'état en clair ; t : ce qu'il
// fait (sinon d, son rôle) ; attr : attributs qui rendent le poste cliquable
const PO_SQ={ok:'ok',rep:'ok',run:'run',wait:'wait',avis:'wait',bloq:'ko',err:'ko'}, PO_TAG={bloq:'err',err:'err',wait:'wait',avis:'wait',run:'meet'};
const PO_RUN_MAX=2; // au-delà (les contrôles en parallèle), les postes en cours passent en pastilles
// o.gate : la carte de décision est déjà là, le poste qui t'attend n'a pas la sienne ; o.mid : ce qui suit les carrés ; o.cap : leur légende
function postesHtml(rows,o){
  o=o||{};
  const of=(...k)=>rows.filter(r=>k.includes(r.s||'')), done=of('ok','rep'), runs=of('run'), many=runs.length>PO_RUN_MAX;
  const hot=[...of('bloq'),...of('err'),...(o.gate?[]:of('wait')),...of('avis'),...(many?[]:runs)];
  const el=(r,cls,h)=>r.attr?`<button type="button" class="${cls}" ${r.attr}>${h}</button>`:`<div class="${cls}">${h}</div>`;
  const chips=(t,l,c)=>l.length?`<div class="po-l"><span class="po-t">${t}</span>${l.map(r=>el(r,'po-c'+c,`${r.i} ${esc(r.n)}`)).join('')}</div>`:'';
  return `<div class="scsteps"><div class="sq" role="img" aria-label="${plural(done.length,'poste fait','postes faits')} sur ${rows.length}">${rows.map(r=>`<i class="${PO_SQ[r.s]||'todo'}" title="${esc(r.n+' : '+(r.tag||'à venir'))}"></i>`).join('')}</div>`+
    `<div class="cap"><b>${done.length}/${rows.length} postes</b>${o.cap?' · '+esc(o.cap):''}</div></div>${o.mid||''}`+
    hot.map(r=>el(r,'ap-card po-card',`<span class="sctag ${PO_TAG[r.s]}">${esc(r.tag)}</span><span class="po-h"><span class="po-i">${r.i}</span><span class="ap-t"><b>${esc(r.n)}</b><small>${esc(r.t||r.d||'')}</small></span></span>`)).join('')+
    (many?chips('En cours',runs,' run'):'')+chips('Fait',done,' ok')+chips('Sauté',of('skip'),'')+chips('À venir',of(''),'');
}
// ce que dit l'agent et son étiquette, d'après ses postes ; o.say : ce qu'il fait, quand rien ne bloque et que rien ne t'attend
function roomSay(rows,o){
  const first=k=>rows.find(r=>r.s===k), err=first('err'), bloq=rows.filter(r=>r.s==='bloq'), runs=rows.filter(r=>r.s==='run');
  if(err)return {say:err.n+' : en panne.',tag:['En panne','err']};
  if(o.gate)return {say:o.ask||"Je t'attends.",tag:["T'attend",'wait']};
  if(o.back)return {say:bloq.length?bloq.map(r=>r.n).join(', ')+(bloq.length>1?' bloquent':' bloque')+' : je corrige.':'Un contrôle bloque : je corrige.',tag:['Retour au code','err']};
  const say=runs.length>1?runs.length+' postes au travail':o.say||(runs[0]?runs[0].d||runs[0].n:'Au travail');
  return {say:say[0].toUpperCase()+say.slice(1),tag:[runs.length===1?runs[0].n:runs.length?runs.length+' postes':'Au travail','meet']};
}
// la figure d'un étage : son agent en tenue, sinon (équipe sans cet agent) l'icône de l'étage
function floorFig(){const m=(FLOOR_SCENE[FLOOR]||[])[0], c=chars.find(x=>m&&x.metier===m);return c?portrait(c,96):METIERS[m]?icoFig(METIERS[m].ico):null;}
// la scène en tête de la fiche d'un bureau, sous son bouton retour
function roomScene(box,name,rows,o){
  const tmp=document.createElement('div'), back=box.querySelector('.at-back'), sc=sceneBanner(tmp,{fig:floorFig(),name,sub:o.sub||'',...roomSay(rows,o)});
  if(back)back.after(sc);
}
