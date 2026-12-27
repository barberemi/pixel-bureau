// ---------- le HUD : la page est le plan en plein écran, piloté comme un jeu vidéo (hud.css) ----------
// Par-dessus le plan : en haut à gauche la fiche compacte (sprint, agents, mises en prod, pannes) et la pastille « ✋ À toi »
// (waitList, 69-attente.js) ; à droite la carte des étages et deux notifications du fil au plus ; en haut l'horloge, l'étage,
// la fraîcheur (📡, 33-freshness.js), Chercher et le thème ; en bas la barre d'actions (Fil F, Étages E, Kanban K, Équipe Q,
// Temps H, Menu Échap). Un panneau central reçoit les panneaux (immB.register, fichiers 86-hud-*.js) ; la fiche d'un
// collègue, d'un agent ou d'un objet s'ouvre dans un tiroir à droite : c'est le vrai #side, déplacé. Le menu pause porte
// L'Œil (O), le Récap (R), les Scènes (S), les Options et l'Aide (légende et « Comment lire le plan »). Le mode TV (T, ?tv=1)
// reste l'écran mural de 75-tv.js : le HUD se range. ?hud=0 rend la page classique (dépannage, captures du guide).
const HUD_ON=(()=>{try{return !/[?&]hud=0\b/.test(location.search);}catch(e){return true;}})();
const HUD={collapsed:new Set(),panel:null,menu:false,menuSel:'reprendre',fiche:null,panels:{},sig:{},seen:new Set(),toiList:[],mapAuto:false};
{const v=prefStr('immb:collapsed',null);try{HUD.collapsed=new Set(v==null?['map','toi']:JSON.parse(v));}catch(e){HUD.collapsed=new Set(['map','toi']);}} // premier passage : la carte et « À toi » repliées
const hudSave=()=>setPref('immb:collapsed',[...HUD.collapsed]);
// pas de <button> : la police pixel automatique (46-boutons.js) retirerait les émojis
const hudBtn=(cls,html,attrs='')=>`<div role="button" tabindex="0" class="hb-btn ${cls}" ${attrs}>${html}</div>`;
const HUD_PANELS={fil:['📰','Fil de la journée','F'],etages:['🗺','Les étages','E'],kanban:['📋','Mur Kanban','K'],equipe:['👥','L\'équipe','Q'],
  oeil:['👁','L\'Œil','O'],recap:['☀','Récap du matin','R'],scenes:['🎬','Les scènes','S'],temps:['⏪','Le temps','H'],live:['📡','Données en direct','']};
const HUD_KEYS={f:'fil',e:'etages',k:'kanban',q:'equipe',o:'oeil',r:'recap',s:'scenes',h:'temps'};
const hudOn=()=>HUD_ON&&document.body.classList.contains('immb');
// encre lisible sur un fond donné (#rrggbb ou var(--jeton) du thème courant) : noir sur clair, blanc sur foncé
function hudInk(bg){
  let c=String(bg||'').trim();const v=c.match(/^var\((--[\w-]+)/);
  if(v)try{c=getComputedStyle(document.documentElement).getPropertyValue(v[1]).trim();}catch(e){return '#000';}
  const m=c.match(/^#([0-9a-f]{6})$/i);if(!m)return '#000';
  const n=parseInt(m[1],16), L=[n>>16,n>>8&255,n&255].map(x=>{x/=255;return x<=.03928?x/12.92:Math.pow((x+.055)/1.055,2.4);});
  const lum=.2126*L[0]+.7152*L[1]+.0722*L[2];
  return (lum+.05)/.05>=1.05/(lum+.05)?'#000':'#fff';
}
const hudFloorName=f=>ETAGES[f]?ETAGES[f].n+' · '+ETAGES[f].nom:'';

function hudData(){
  const all=TEAM?TEAM.people.flatMap(p=>p.tickets||[]):[], pts=f=>all.filter(f).reduce((a,x)=>a+(+x.points||0),0);
  const tot=pts(()=>true), done=pts(x=>x.cat==='done');
  const sp=(TEAM&&TEAM.sprint)||{}, end=sp.end?ms(sp.end):null;
  const ags=chars.filter(c=>!c.person&&!c.visitor&&!c.guest&&!c.temp), down=ags.filter(c=>c._st&&c._st.st==='error');
  let mep=0;try{const d=dashData(T);mep=d.prod?d.prod.done:0;}catch(e){}
  return {all,pct:tot?Math.round(done*100/tot):0,hasSprint:!!all.length,sp,left:end?Math.max(0,Math.ceil((end-T)/864e5)):null,ags,down,mep,
    boss:chars.find(c=>c.boss)||chars.find(c=>c.person)};
}
// une région du HUD n'est réécrite que si son HTML change (les animations et le survol tiennent d'une seconde à l'autre)
function hudRegion(id,cls,html){
  let el=document.getElementById(id);
  if(!el){el=document.createElement('div');el.id=id;el.className=cls;document.body.appendChild(el);}
  if(HUD.sig[id]!==html){HUD.sig[id]=html;el.innerHTML=html;pixHtml(el);}
  return el;
}
// en rejeu, aux étages qui ont des valeurs ⏱ (68-atelier.js, floorReleve) : leur heure, comme la pastille de la page classique
function hudReleve(cls){
  const h=mode!=='live'&&typeof floorReleve==='function'?floorReleve():'';
  return h?`<span class="${cls}" title="Les valeurs grisées précédées de ⏱ sont celles du relevé de ${h}, pas de l'heure rejouée">⏱ = relevé de ${h}</span>`:'';
}
function hudTop(){
  const fv=typeof FRESH_VIEW!=='undefined'?FRESH_VIEW:null, failed=(OFFICE&&OFFICE.bureau_failed)||{}, nf=Object.keys(failed).length;
  const cls=nf?'fail':fv&&fv.late?'late':'';
  const txt=nf?plural(nf,'cron en échec','crons en échec'):fv?fv.txt:'données de démo';
  const fr=hudBtn('hb-fr '+cls,`📡 ${fv?freshRing(fv.frac,14):''}<span class="t">${esc(txt)}</span>`,'data-act="live" title="Données en direct : fraîcheur de chaque source, relancer un cron"');
  const fl=FLOOR?hudBtn('hb-fln px',esc(hudFloorName(FLOOR))+' ›','data-act="floorfiche" title="Le panneau de l\'étage"'):`<span class="hb-fln px">${esc(hudFloorName(0))}</span>`;
  return `<span class="rec${mode==='live'?'':' rp'}" title="${mode==='live'?'En direct':'Rejeu'}"></span><b class="clk">${hm(T)}</b>`+hudReleve('hb-rel')+fl+fr+
    hudBtn('hb-sb','🔍 Chercher <kbd>/</kbd>','data-act="search" title="Chercher un ticket, une PR, une personne (/)"')+
    (Object.keys(UI_SKINS).length>1?hudBtn('hb-sb','🎨','data-act="skin" title="Changer de thème" aria-label="Changer de thème"'):'');
}
function hudLeft(D){
  const WL=(()=>{try{return waitList();}catch(e){return [];}})();
  const toi=[...WL.filter(x=>x.fl===FLOOR),...WL.filter(x=>x.fl!==FLOOR)], nHere=FLOOR?WL.filter(x=>x.fl===FLOOR).length:0;
  HUD.toiList=toi;
  const okA=D.ags.length-D.down.length, mini=HUD.collapsed.has('toi');
  const bossImg=D.boss&&portraitUrl(D.boss);
  let h=`<div class="hb-w me hb-win hb-mc" data-w="me">${bossImg?hudBtn('hb-avb',`<img class="av" src="${bossImg}" alt="">`,`data-act="fk" data-k="${esc(D.boss.key)}" title="Ta fiche : ${esc(D.boss.name)}" aria-label="Ta fiche"`):''}`+
    (D.hasSprint?hudBtn('hb-sbar',`<i style="width:${D.pct}%"></i><span>Sprint ${D.pct} %${D.left!=null?' · J-'+D.left:''}</span>`,'data-act="fk" data-k="sprint" title="Le détail du sprint"'):'')+
    (D.ags.length?hudBtn('hb-sbar ag',`<i style="width:${Math.round(okA*100/D.ags.length)}%"></i><span>Agents ${okA}/${D.ags.length}</span>`,'data-act="fk" data-k="paie" title="La fiche de paie des agents"'):'')+
    hudBtn('hb-chip mep',`🚀 <b>${D.mep}</b><span class="u"> MEP</span>`,'data-act="fk" data-k="tv" title="Les mises en prod du jour"')+
    (D.down.length?hudBtn('hb-chip ko',`☠ <b>${D.down.length}</b>`,`data-act="fk" data-k="${esc(D.down[0].key)}" title="${esc(plural(D.down.length,'agent en panne','agents en panne'))}"`):'')+`</div>`;
  if(toi.length){
    h+=`<div class="hb-w toi${mini?' mini':''}" data-w="toi">`+hudBtn('hb-toib',`✋ À toi <b>${toi.length}</b>${nHere?` <small>dont ${nHere} ici</small>`:''} <span class="ar">${mini?'▸':'▾'}</span>`,
      `data-act="toi" aria-expanded="${!mini}" title="Ce qui attend ta décision"`)+
      `<div class="hb-toil hb-win">`+toi.slice(0,8).map((x,i)=>(i===0&&nHere?`<div class="hb-qh">Ici · ${esc(hudFloorName(FLOOR))}</div>`:'')+(i===nHere&&nHere?'<div class="hb-qh">Ailleurs</div>':'')+
        hudBtn('hb-ti'+(nHere&&x.fl===FLOOR?' here':''),`<span class="fl">${esc(ETAGES[x.fl].n)}</span><span class="t"><b>${esc(x.a)}</b><small>${esc(x.b)}</small></span><span class="ag">${x.t?esc(waitAge(x.t)):''}</span>`,`data-act="toigo" data-i="${i}" title="Y aller"`)).join('')+
      (toi.length>8?`<div class="hb-qh">+ ${toi.length-8} autres</div>`:'')+`</div></div>`;
  }
  return h;
}
// les notifications : ce qui t'attend (la plus récente, reste jusqu'au ×), puis le dernier événement du fil (s'efface en 9 s)
function hudNotes(){
  const out=[], toi=HUD.toiList.filter(x=>!HUD.seen.has('toi:'+(x.run||x.a)));
  const st=toi.sort((a,b)=>(b.t||0)-(a.t||0))[0];
  if(st)out.push(`<div class="hb-t hb-win sticky"><span class="tm">${hm(st.t||T)}</span><span class="x">✋ <b>${esc(st.a)}</b> : ${esc(st.b)} · ${esc(ETAGES[st.fl].n)}</span>`+
    hudBtn('hb-tx','×',`data-act="tclose" data-id="${esc('toi:'+(st.run||st.a))}" title="J'ai vu" aria-label="J'ai vu"`)+`</div>`);
  const last=(typeof FEED_ALL!=='undefined'?FEED_ALL:[]).filter(e=>e.t<=T&&T-e.t<15*60e3).sort((a,b)=>b.t-a.t)[0];
  if(last&&!HUD.seen.has('ev:'+last.t))out.push(`<div class="hb-t hb-win fade" data-ev="${last.t}"><span class="tm">${hm(last.t)}</span><span class="x">${last.txt}</span><i class="tb"></i></div>`);
  return out.join('');
}
function hudMap(){
  const on=floorsOn(), cur=ETAGES[FLOOR]||ETAGES[0], mini=HUD.collapsed.has('map');
  const rows=on.map(n=>{const L=n?floorLoad(n):{cnt:1,wait:0}, w=(()=>{try{return waitList().filter(x=>x.fl===n).length;}catch(e){return 0;}})();
    const pn=n===0?chars.filter(c=>!c.person&&!c.visitor&&c._st&&c._st.st==='error').length:n===1&&ATELIER?(ATELIER.pannes||[]).length:n===3&&RETOURS?(RETOURS.pannes||[]).length:0;
    const tag=pn?`<span class="b">${plural(pn,'panne','pannes')}</span>`:w?`<span class="b w8">✋ ${w}</span>`:'<span></span>';
    return `<div class="hb-fl hb-btn${n===FLOOR?' cur':''}" data-fl="${n}" role="button" tabindex="0" title="${n===FLOOR&&n?'Le panneau de l\'étage':'Aller : '+esc(ETAGES[n].nom)}">`+
      `<span class="f">${esc(ETAGES[n].n)}</span><span class="t">${esc(ETAGES[n].nom)}</span>${tag}<i class="w${L.cnt?' on':''}" title="${L.cnt?'occupé':'calme'}"></i></div>`;}).join('');
  return `<div class="hb-w map hb-win${mini?' mini':''}" data-w="map"><div class="hb-hd"><h4>Les étages</h4>${hudBtn('hb-fold','▾','data-fold="map" title="Replier" aria-label="Replier la carte des étages"')}</div>`+
    `<div class="fls">${rows}</div>`+hudBtn('hb-pill',`<span class="e">🗺</span><b>${esc(cur.n)}</b>`,'data-unfold="map" title="Déplier la carte des étages"')+`</div>`;
}
function hudBar(D){
  const n=typeof FEED_ALL!=='undefined'?FEED_ALL.filter(e=>e.t<=T).length:0;
  const K=[['fil','📰','Fil','F',n>99?'99+':n||''],['etages','🗺','Étages','E'],['kanban','📋','Kanban','K',D.all.length||''],['equipe','👥','Équipe','Q'],['temps','⏪','Temps','H'],['menu','☰','Menu','Échap']];
  return K.map(([id,i,l,k,c])=>hudBtn('hb-k'+(id==='menu'?' menu':'')+((id==='menu'?HUD.menu:HUD.panel===id)?' on':''),
    `${c?`<span class="c">${c}</span>`:''}<span class="i">${i}</span><span class="l">${l}</span><kbd>${k}</kbd>`,`data-open="${id}" title="${l} (${k})"`)).join('');
}
// tout le HUD (chaque seconde depuis la boucle, et après chaque action) : une région n'est réécrite que si elle change
function hudRender(){
  if(!hudOn()||!DATA)return;
  const D=hudData();
  hudRegion('hb-top','hb hb-top hb-win',hudTop());
  hudRegion('hb-l','hb-col l',hudLeft(D));
  hudRegion('hb-r','hb-col r',hudMap()+`<div class="hb-w feed" data-w="feed">${hudNotes()}</div>`);
  hudRegion('hb-hot','hb hb-hot hb-win',hudBar(D));
  if(HUD.menu)hudMenu();else document.getElementById('hb-pause')?.remove();
  if(HUD.panel==='live'){const b=document.querySelector('#immb-panel .immb-pbody');if(b&&!(KM_OPEN&&b.contains(KM_OPEN))&&performance.now()>PRESS_HOLD)hudLiveFill(b);}
  if(HUD.fiche)hudDrawerTitle();
  kqStrip(); // 87-kiosque.js : le bandeau des alertes d'info, sous la barre de l'heure (placée au rendu d'avant)
  hudTopFit();
}
// la barre de l'heure : centrée, mais jamais collée à la fiche et à « À toi » (ni à la pastille des étages) ; à l'étroit,
// elle se décale avec un écart de 12 px, et en dernier recours body.hud-tight retire les détails (hud.css)
let HUD_FIT='';
function hudTopFit(){
  const top=document.getElementById('hb-top'), l=document.getElementById('hb-l'), r=document.getElementById('hb-r');
  if(!top||!l||!r)return;
  if(innerWidth<=600){if(HUD_FIT){top.style.left='';top.style.transform='';document.body.classList.remove('hud-tight');HUD_FIT='';}return;}
  const tb=top.getBoundingClientRect(); // seuls comptent les voisins à la hauteur de la barre (pas les notifications du bas)
  const edge=(box,side)=>{let v=side==='r'?0:innerWidth;for(const c of box.children){const b=c.getBoundingClientRect();if(!b.width||b.top>=tb.bottom||b.bottom<=tb.top||getComputedStyle(c).visibility==='hidden')continue;v=side==='r'?Math.max(v,b.right):Math.min(v,b.left);}return v;};
  const place=()=>{const w=top.offsetWidth, L=edge(l,'r')+12, R=edge(r,'l')-12;return {w,L,R,x:Math.max(L,(innerWidth-w)/2)};};
  document.body.classList.remove('hud-tight');
  let p=place();
  if(p.x+p.w>p.R){document.body.classList.add('hud-tight');p=place();}
  const k=Math.round(p.x)+'|'+document.body.classList.contains('hud-tight');
  if(k!==HUD_FIT){HUD_FIT=k;top.style.left=Math.round(p.x)+'px';top.style.transform='none';}
}
if(typeof addEventListener==='function')addEventListener('resize',()=>{if(HUD_LIVE)hudTopFit();});
// ---------- le panneau central ----------
function hudPanelEl(){
  let p=document.getElementById('immb-panel');
  if(!p){p=document.createElement('div');p.id='immb-panel';p.className='hb-win';p.setAttribute('role','region');
    p.innerHTML=`<div class="immb-ph"><span class="e"></span><h3></h3>${hudBtn('immb-x','×','data-act="close" title="Fermer (Échap)" aria-label="Fermer"')}</div><div class="immb-pbody"></div>`;
    document.body.appendChild(p);}
  return p;
}
function hudOpen(name){
  if(name==='menu')return hudMenuSet(!HUD.menu);
  if(HUD.panel===name)return hudClose();
  const def=HUD.panels[name];
  if(def&&def.action){hudClose();def.action();return;} // un panneau qui ouvre une vue de la page (fenêtre large)
  {const old=HUD.panels[HUD.panel];if(HUD.panel&&old&&old.close)old.close();} // le panneau d'avant se range (l'équipe rend #who)
  if(typeof HQ!=='undefined'&&HQ.open&&name!=='recherche')hqClose(); // la palette Chercher (86-hud-recherche.js) se ferme : une seule fenêtre à la fois
  HUD.panel=name;HUD.menu=false;
  const p=hudPanelEl(), m=HUD_PANELS[name]||['▣',name];
  p.querySelector('.e').textContent=(def&&def.icon)||m[0];p.querySelector('h3').textContent=(def&&def.title)||m[1];p.setAttribute('aria-label',(def&&def.title)||m[1]);
  p.className='hb-win'+(def&&def.cls?' '+def.cls:'');
  const body=p.querySelector('.immb-pbody');body.innerHTML='';body.scrollTop=0;
  if(def&&def.render)def.render(body,immB);
  else body.innerHTML=`<div class="immb-empty"><span class="e">${m[0]}</span><b>${esc(m[1])}</b></div>`;
  p.classList.add('on');document.body.classList.add('immb-p');pixHtml(p);
  hudRender();
  const f=p.querySelector('.immb-pbody [tabindex],.immb-pbody button,.immb-pbody input,.immb-x');if(f)f.focus({preventScroll:true});
}
function hudClose(){
  const was=HUD.panel;HUD.panel=null;const p=document.getElementById('immb-panel');
  if(p){p.classList.remove('on');const def=HUD.panels[was];if(def&&def.close)def.close();p.querySelector('.immb-pbody').innerHTML='';}
  document.body.classList.remove('immb-p');hudRender();
}
// ---------- la fiche en tiroir : le vrai #side ----------
function hudDrawerEl(){
  let d=document.getElementById('immb-drawer');
  if(!d){d=document.createElement('div');d.id='immb-drawer';d.className='hb-win';d.setAttribute('role','region');d.setAttribute('aria-label','Fiche');
    d.innerHTML=`<div class="immb-dh"><h3>Fiche</h3><kbd>Échap</kbd>${hudBtn('immb-x','×','data-act="fclose" title="Fermer la fiche (Échap)" aria-label="Fermer la fiche"')}</div><div class="immb-dbody"></div>`;
    document.body.appendChild(d);}
  return d;
}
const HUD_TITLES={floor:()=>hudFloorName(FLOOR),sprint:()=>'Sprint '+((TEAM&&TEAM.sprint&&TEAM.sprint.name)||''),tv:()=>'Les mises en prod',paie:()=>'Fiche de paie',
  oeil:()=>tx('La tour de l\'Œil'),duck:()=>'Le canard',balrog:()=>'Le Balrog',nazgul:()=>'Le Nazgûl',services:()=>'Services extérieurs',support:()=>'Support',planning:()=>'Le planning',emp:()=>'L\'employé du sprint'};
function hudDrawerTitle(){
  const d=document.getElementById('immb-drawer');if(!d)return;
  const k=HUD.fiche==='floor'||HUD.fiche==='sprint'?HUD.fiche:sel, c=k&&byKey[k];
  const t=c?c.name:HUD_TITLES[k]?HUD_TITLES[k]():k&&String(k).startsWith('mail:')?'Courrier':k&&String(k).startsWith('gate:')?'Validation':FLOOR?hudFloorName(FLOOR):'Fiche';
  const h=d.querySelector('h3');if(h.textContent!==t)h.textContent=t;
}
// à la fermeture, le tiroir garde sa fiche le temps de glisser hors de l'écran : redessiné tout de suite sans rien de
// choisi, il montrait un instant la liste de toute l'équipe (ou de l'étage). Au RDC, sel se vide avant l'appel à hudFiche.
const HUD_SLIDE=300; // un peu plus que la transition de #immb-drawer (.25s, hud.css)
let HUD_CLOSING=0;
const hudSideHeld=()=>hudOn()&&!TV&&sel==null&&(!!HUD_CLOSING||!!HUD.fiche&&!FLOOR);
function hudSideHold(on){
  clearTimeout(HUD_CLOSING);
  HUD_CLOSING=on?setTimeout(()=>{HUD_CLOSING=0;renderSide();},HUD_SLIDE):0;
}
// key : clé d'un collègue, d'un agent ou d'un objet ('oeil', 'duck', 'mail:<id>'…), 'floor' (le panneau de l'étage),
// 'sprint' (la tuile Sprint des chiffres du haut) ; null ferme le tiroir
function hudFiche(key){
  if(key==='oeil'&&HUD.panels.oeil){if(HUD.fiche)hudFiche(null);if(HUD.panel!=='oeil')hudOpen('oeil');return;} // une seule vue de l'Œil : sa fenêtre (O)
  const d=hudDrawerEl(), side=document.getElementById('side'), db=d.querySelector('.immb-dbody');
  if(key==null){if(HUD.fiche)hudSideHold(true);HUD.fiche=null;d.classList.remove('on');document.body.classList.remove('immb-d');
    if(sel!=null){sel=null;SEL_BACK=[];renderSide(true);}
    if(HUD.mapAuto){HUD.mapAuto=false;hudCollapse('map',false);}hudRender();return;}
  if(side&&side.parentElement!==db)db.appendChild(side);
  db.querySelector('.immb-alt')?.remove();if(side)side.classList.remove('hud-off');
  HUD.fiche=key;hudSideHold(false);
  if(key==='floor'){sel=null;SEL_BACK=[];SIDE_FOLDED=false;renderSide(true);}
  else if(key==='sprint'){
    if(side)side.classList.add('hud-off'); // le détail du sprint seul (pas la fiche d'avant dessous)
    try{renderKpis();}catch(e){}
    const t=document.querySelector('#kpis .dash.sprint'), alt=document.createElement('div');alt.className='immb-alt';
    alt.innerHTML=(t?t.outerHTML.replace(/ (?:tabindex|role|data-open|aria-[\w-]+)="[^"]*"/g,''):'<p>Pas de sprint en cours.</p>')+'<button type="button" class="tk-go big" data-act="kanban">📋 Le Mur Kanban du sprint</button>';
    alt.querySelector('[data-act="kanban"]').onclick=()=>{hudFiche(null);openKanban();};
    db.appendChild(alt);}
  else if(sel!==key){HUD_SELECTING=true;try{select(key);}finally{HUD_SELECTING=false;}}
  d.classList.add('on');document.body.classList.add('immb-d');db.scrollTop=0;
  if(!HUD.collapsed.has('map')){HUD.mapAuto=true;hudCollapse('map',true);}
  hudDrawerTitle();hudRender();
}
let HUD_SELECTING=false;
// setFloor (68-atelier.js) : le HUD suit tout de suite ; le panneau de l'étage d'avant n'a plus lieu d'être
var HUD_LIVE=false; // var : lu par setFloor avant même que ce fichier soit joué (démarrage)
function hudFloorChanged(){if(!HUD_LIVE||!hudOn())return;
  const def=HUD.panel&&HUD.panels[HUD.panel]; // un panneau propre à l'étage (floor:true, les scènes) suit l'étage affiché
  if(def&&def.floor&&def.render){const p=hudPanelEl(), b=p.querySelector('.immb-pbody');b.innerHTML='';b.scrollTop=0;def.render(b,immB);pixHtml(p);}
  // setFloor lâche la fiche d'un collègue ou d'un agent (sel=null, sauf le boss) : le tiroir montre alors l'étage ; sans
  // ça, au retour au RDC, il restait ouvert sur la liste de toute l'équipe (#side sans sélection) au lieu de se fermer
  if(HUD.fiche&&HUD.fiche!=='floor'&&HUD.fiche!=='sprint'&&sel==null)HUD.fiche='floor';
  if(HUD.fiche==='floor'&&!FLOOR)hudFiche(null);else{hudDrawerTitle();hudRender();}}
// le clic tombe-t-il sur une zone cliquable de l'étage (bureau, agent, table, casier…) ? Recliquer ce qui est choisi ne
// change pas la fiche, mais ce n'est pas un clic dans le vide
function hudFloorHit(e){
  const hits=FLOOR===1?AT_HITS:FLOOR===2?RD_HITS:FLOOR===3?RT_HITS:FLOOR===-1?CS_HITS:FLOOR===4?CB_HITS:[];
  const c=document.getElementById('cv'), r=c.getBoundingClientRect(); if(!r.width)return false;
  const x=(e.clientX-r.left)*c.width/r.width, y=(e.clientY-r.top)*c.height/r.height;
  return (hits||[]).some(h=>x>=h.x&&x<=h.x+h.w&&y>=h.y&&y<=h.y+h.h);
}
// appelé par select() (60-fiches.js) : un clic sur le plan, le fil ou une fiche ouvre le tiroir ; rien à choisir le ferme
function hudSelected(k){
  if(!hudOn()||HUD_SELECTING)return;
  if(k==null){if(HUD.fiche&&HUD.fiche!=='floor')hudFiche(null);return;}
  if(k==='oeil'&&HUD.panels.oeil){if(HUD.fiche)hudFiche(null);if(HUD.panel!=='oeil')hudOpen('oeil');return;} // la tour (plan, Équipe) : sa fenêtre (O), pas un double dans le tiroir
  if(HUD.panel&&HUD.panels[HUD.panel]&&!HUD.panels[HUD.panel].keep)hudClose(); // la fiche passe devant le panneau
  HUD.fiche=k;hudSideHold(false);const d=hudDrawerEl(), side=document.getElementById('side'), db=d.querySelector('.immb-dbody');
  if(side&&side.parentElement!==db)db.appendChild(side);db.querySelector('.immb-alt')?.remove();if(side)side.classList.remove('hud-off');
  d.classList.add('on');document.body.classList.add('immb-d');
  if(!HUD.collapsed.has('map')){HUD.mapAuto=true;hudCollapse('map',true);}
  hudDrawerTitle();hudRender();
}
function hudCollapse(name,v){
  if(v)HUD.collapsed.add(name);else HUD.collapsed.delete(name);hudSave();
  if(name==='map'&&!v)HUD.mapAuto=false;
  hudRender();
}
// ---------- Données en direct : la fraîcheur de chaque source (33-freshness.js), ↻ Relancer, le diagnostic ----------
function hudLiveFill(body){
  const now=Date.now(), all=LIVE_DATA?freshOrder().map(s=>freshness(s,now)).filter(Boolean):[], failed=(OFFICE&&OFFICE.bureau_failed)||{};
  const st=f=>failed[f.src.key]?'fail':f.late?'late':f.eta&&f.eta>now&&waitTxt(f,now).paused?'pause':'ok';
  const TAG={ok:'à jour',late:'en retard',fail:'en échec',pause:'en pause'};
  const nf=all.filter(f=>st(f)==='fail').length, nl=all.filter(f=>st(f)==='late').length, lv=all.find(f=>f.src.key==='live');
  const head=nf?['fail',plural(nf,'source en échec','sources en échec')]:nl?['late',plural(nl,'source en retard','sources en retard')]:['ok','Tout est à jour'];
  const rows=all.length?all.map(f=>{const s=st(f), nx=failed[f.src.key]?'en échec'+(failed[f.src.key].at?' à '+hm(ms(failed[f.src.key].at)):''):f.late?'en retard de '+agoTxt(f.late):
      f.eta&&f.eta>now?(waitTxt(f,now).paused?waitTxt(f,now).txt:'prochain ~'+hm(f.eta)):'imminent';
    return `<div class="lv-r${f.src.cron?' sub':''} ${s}"><span class="n">${f.src.cron?'↳ ':''}${esc(f.src.label)}</span><span class="a">il y a ${agoTxt(f.age)}</span><span class="nx">${esc(nx)}</span>`+
      `<span class="tg ${s}">${TAG[s]}</span><span class="rl"${f.src.cron?'':` data-k="${esc(f.src.key)}"`}></span></div>`;}).join(''):
    '<div class="diag">Pas de données en direct : la page tourne sur la démo (aucun cron n\'a publié).</div>';
  body.innerHTML=`<div class="lv"><div class="lv-head"><span class="big ${head[0]}">📡 ${esc(head[1])}</span>`+
    (lv?`<small>Direct : dernier relevé il y a ${agoTxt(lv.age)}${typeof FRESH_VIEW!=='undefined'&&FRESH_VIEW?' · prochain '+esc(FRESH_VIEW.txt):''}</small>`:'')+`</div>`+rows+
    `<div class="lv-sec">Diagnostic</div>${diagTxt()||'<div class="diag">Rien à signaler.</div>'}`+
    `<button type="button" class="lv-in">⚙ État de l'installation</button>`+
    `<small>Prochain passage estimé d'après le calendrier de chaque cron et la durée de son dernier run.</small></div>`;
  for(const c of body.querySelectorAll('.rl[data-k]')){const f=all.find(x=>x.src.key===c.dataset.k);if(f)freshRelaunch(c,f.src.key,f.src.label,st(f)==='fail'||st(f)==='late');}
  body.querySelector('.lv-in').onclick=()=>{hudClose();openInstall();};
}
HUD.panels.live={title:'Données en direct',icon:'📡',render(body){hudLiveFill(body);}};
// ---------- le menu pause ----------
function hudMenuSet(v){if(v&&typeof HQ!=='undefined'&&HQ.open)hqClose();HUD.menu=v;if(v){HUD.menuSel=HUD.menuSel||'reprendre';}hudRender();
  if(v)document.querySelector('#hb-pause .hb-o.on')?.focus({preventScroll:true});}
function hudMenuItems(){
  return [['reprendre','Reprendre','Échap'],['recap','☀ Récap du matin','R'],['scenes','🎬 Scènes','S'],
    ['options','⚙ Options',''],['aide','❔ Aide','Légende · le plan'],['tv','📺 Mode TV','T']];
}
function oeilOn(){try{return !!OEIR;}catch(e){return false;}}
function hudMenu(){
  const sel0=HUD.menuSel, sw=(act,opts)=>`<span class="hb-sw">${opts.map(([v,l,on])=>hudBtn(on?'on':'',esc(l),`data-act="${act}" data-v="${esc(v)}" aria-pressed="${!!on}"`)).join('')}</span>`;
  let right='';
  if(sel0==='aide'){
    const lg=document.querySelector('.stage .legend'), lh=document.querySelector('.legend-help .lh-grid:not(.lh-floor)'), lf=document.querySelector('.legend-help .lh-floor');
    right=`<div class="hb-win hb-aide"><h4 class="px">❔ Aide · lire le plan</h4>`+(lg?`<div class="legend">${lg.innerHTML}</div>`:'')+(lf&&lf.children.length?`<div class="lh-grid">${lf.innerHTML}</div>`:'')+(lh?`<div class="lh-grid">${tx(lh.innerHTML)}</div>`:'')+
      `<div class="hb-help"><kbd>F</kbd> fil · <kbd>E</kbd> étages · <kbd>K</kbd> Kanban · <kbd>Q</kbd> équipe · <kbd>O</kbd> ${tx("l'Œil")} · <kbd>R</kbd> récap · <kbd>S</kbd> scènes · <kbd>H</kbd> temps · <kbd>/</kbd> chercher · <kbd>T</kbd> mode TV · <kbd>Échap</kbd> pause</div></div>`;
  }else if(sel0==='options'){
    right=`<div class="hb-win hb-opts"><h4 class="px">⚙ Options</h4>`+
      (Object.keys(UI_SKINS).length>1?`<div class="hb-opt"><span>🎨 Thème</span>${sw('oskin',Object.entries(UI_SKINS).map(([k,n])=>[k,n,k===UI_SKIN]))}</div>`:'')+
      `<div class="hb-opt"><span>🗺 Univers du plan</span>${sw('ounivers',htUnivers().map(u=>[u.id,u.label,u.cur]))}</div>`+
      `<div class="hb-opt"><span>🔎 Loupe sur les moments forts</span>${sw('oloupe',[['1','Oui',LOUPE_ON],['0','Non',!LOUPE_ON]])}</div>`+
      `<div class="hb-opt"><span>🏷 Noms sur le plan</span>${sw('onames',[['all','Tous',NAMES==='all'],['hover','Au survol',NAMES!=='all']])}</div>`+
      `<div class="hb-opt"><span>🏙 La rue d'en face</span>${sw('opx',[['1','Oui',PX.on],['0','Non',!PX.on]])}</div>`+
      (PX.on?`<div class="hb-opt"><span>🚇 Le métro</span>${sw('ometro',[['normal','Normal',PX.metro==='normal'],['events','Événements',PX.metro==='events'],['off','Aucun',PX.metro==='off']])}</div>`:'')+
      `<div class="hb-opt"><span>📺 Mode TV (écran mural)</span>${sw('otv',[['1','Passer',false]])}</div>`+
      `<div class="hb-help"><kbd>↑</kbd><kbd>↓</kbd> choisir · <kbd>Entrée</kbd> valider · <kbd>Échap</kbd> reprendre</div></div>`;
  }
  const html=`<div class="hb-win hb-pm" role="menu" aria-label="Pause"><h3>Pause</h3>${hudMenuItems().map(([id,t,sm])=>hudBtn('hb-o'+(sel0===id?' on':'')+(id==='options'?' sep':''),
    `<span class="cur">▶</span><span>${t}</span>${sm?`<small>${esc(sm)}</small>`:''}`,`role="menuitem" data-menu="${id}"`)).join('')}</div>`+right;
  let el=document.getElementById('hb-pause');
  if(!el){el=document.createElement('div');el.id='hb-pause';el.className='hb-pause';document.body.appendChild(el);HUD.sig.pause=null; // une fenêtre neuve (retirée à la fermeture) : la remplir même si le menu n'a pas changé
    el.addEventListener('click',e=>{if(e.target===el)hudMenuSet(false);});}
  if(HUD.sig.pause!==html){HUD.sig.pause=html;el.innerHTML=html;pixHtml(el);}
}
function hudMenuGo(id){
  if(id==='reprendre')return hudMenuSet(false);
  if(id==='tv'){hudMenuSet(false);return setTv(true);}
  if(['oeil','recap','scenes'].includes(id)){HUD.menu=false;return hudOpen(id);}
  HUD.menuSel=id;hudRender();
}
// ---------- clics et touches ----------
function hudClick(e){
  if(!hudOn())return;
  const t=e.target.closest('[data-fold],[data-unfold],[data-open],[data-fl],[data-act],[data-menu]');
  if(!t||!t.closest('.hb,.hb-col,.hb-pause,#immb-panel,#immb-drawer')||t.closest('.immb-pbody [data-kronn-action-slot-host],#side'))return;
  const a=t.dataset.act;
  if(t.dataset.fold)hudCollapse(t.dataset.fold,true);
  else if(t.dataset.unfold)hudCollapse(t.dataset.unfold,false);
  else if(t.dataset.open&&t.closest('.hb-hot'))hudOpen(t.dataset.open);
  else if(t.dataset.fl!=null&&t.closest('.hb-col')){const n=+t.dataset.fl;if(n===FLOOR&&n)hudFiche('floor');else{setFloor(n);hudRender();}}
  else if(t.dataset.menu&&t.closest('.hb-pause'))hudMenuGo(t.dataset.menu);
  else if(!a)return;
  else if(a==='close')hudClose();
  else if(a==='fclose')hudFiche(null);
  else if(a==='search')HUD.panels.recherche?hudOpen('recherche'):openSearch();
  else if(a==='skin'){if(HUD.panels.theme)hudOpen('theme');else{const ids=Object.keys(UI_SKINS);applySkin(ids[(ids.indexOf(UI_SKIN)+1)%ids.length],true);hudRender();}}
  else if(a==='live')hudOpen('live');
  else if(a==='fk')hudFiche(t.dataset.k);
  else if(a==='floorfiche')hudFiche('floor');
  else if(a==='toi')hudCollapse('toi',!HUD.collapsed.has('toi'));
  else if(a==='toigo'){const x=HUD.toiList[+t.dataset.i];if(x&&x.go){hudClose();x.go();if(!HUD.fiche&&x.fl)hudFiche('floor');hudRender();}}
  else if(a==='tclose'){HUD.seen.add(t.dataset.id);hudRender();}
  else if(a==='oskin'){applySkin(t.dataset.v,true);hudRender();}
  else if(a==='ounivers'){UNI.set(t.dataset.v,true);hudRender();} // 88-univers.js
  else if(a==='oloupe'){setLoupe(t.dataset.v==='1');hudRender();}
  else if(a==='onames'){NAMES=t.dataset.v;hudRender();}
  else if(a==='opx'){PX.setOn(t.dataset.v==='1');hudRender();} // 88-parallaxe.js
  else if(a==='ometro'){PX.setMetro(t.dataset.v);hudRender();}
  else if(a==='otv'){hudMenuSet(false);setTv(true);}
  else return;
  e.preventDefault();e.stopPropagation();
}
// un clic à côté : le panneau central se ferme (le clic s'arrête là, il ne choisit rien sur le plan), sauf la barre du
// temps (keep : on la garde en regardant le plan) ; la liste « À toi » dépliée se replie
const HUD_INSIDE='#immb-panel,.hb-hot,.hb-top,.hb-col,#immb-drawer,.hb-pause,#immb-q,#immb-qbg,.bp-modal,.bp-backdrop';
function hudOutside(e){
  if(!hudOn()||TV||KM_OPEN)return;
  const t=e.target;if(!t||!t.isConnected||!t.closest)return; // un élément redessiné pendant le clic : il était dedans
  if(!HUD.collapsed.has('toi')&&!t.closest('.hb-w.toi'))hudCollapse('toi',true);
  const def=HUD.panel&&HUD.panels[HUD.panel];
  if(HUD.panel&&!(def&&def.keep)&&!t.closest(HUD_INSIDE)){e.preventDefault();e.stopPropagation();hudClose();}
}
function hudKey(e){
  if(!hudOn()||e.defaultPrevented)return;
  if(e.target&&e.target.closest&&e.target.closest('input,textarea,select,[contenteditable]'))return;
  if(document.querySelector('.bp-modal')||KM_OPEN||(typeof LOUPE!=='undefined'&&LOUPE.cur)||HYPER||EDIT)return; // fenêtre, carte Kronn, loupe : la leur d'abord
  if(TV)return; // l'écran mural : T et Échap sont à 75-tv.js
  if((e.key==='Enter'||e.key===' ')&&e.target.closest&&e.target.closest('.hb-btn')){e.preventDefault();e.target.closest('.hb-btn').click();return;}
  if((e.key==='k'||e.key==='K')&&(e.metaKey||e.ctrlKey)&&!e.altKey&&HUD.panels.recherche&&!HUD.menu){ // ⌘K comme / : la palette, pas la fenêtre classique (64-search.js)
    e.preventDefault();e.stopImmediatePropagation();hudOpen('recherche');return;}
  if(e.metaKey||e.ctrlKey||e.altKey)return;
  if(HUD.menu&&(e.key==='ArrowDown'||e.key==='ArrowUp')){
    const L=hudMenuItems().map(x=>x[0]), i=L.indexOf(HUD.menuSel);HUD.menuSel=L[(i+(e.key==='ArrowDown'?1:L.length-1))%L.length];
    e.preventDefault();hudRender();document.querySelector('#hb-pause .hb-o.on')?.focus({preventScroll:true});return;}
  if(HUD.menu&&e.key==='Enter'){e.preventDefault();hudMenuGo(HUD.menuSel);return;}
  if(e.key==='Escape'){
    e.preventDefault();e.stopImmediatePropagation();
    if(HUD.menu)hudMenuSet(false);
    else if(HUD.panel)hudClose();
    else if(!HUD.collapsed.has('toi'))hudCollapse('toi',true);
    else if(HUD.fiche){if(SEL_BACK[SEL_BACK.length-1]!=null&&HUD.fiche!=='sprint'){goBack();if(sel==null)hudFiche(null);}else hudFiche(null);}
    else{HUD.menuSel='reprendre';hudMenuSet(true);}
    return;}
  if(e.key==='/'&&HUD.panels.recherche&&!HUD.menu){e.preventDefault();e.stopImmediatePropagation();hudOpen('recherche');return;} // sinon la fenêtre classique (64-search.js)
  const p=HUD_KEYS[e.key.toLowerCase()];
  if(p&&!HUD.menu){e.preventDefault();e.stopImmediatePropagation();if(p==='oeil'&&!oeilOn())return;hudOpen(p);}
}
// le HUD s'installe au démarrage (90-boot.js) : la page classique se range, les écouteurs se posent une fois
function hudInit(){
  if(!HUD_ON)return;
  document.body.classList.add('immb');HUD_LIVE=true;
  hudPanelEl();hudDrawerEl();
  document.addEventListener('click',hudClick,true);
  document.addEventListener('click',hudOutside,true);
  addEventListener('keydown',hudKey,true);
  // aux étages, un clic sur le plan choisit un bureau, un agent, une table, un casier (sans select) : le panneau de l'étage s'ouvre ;
  // un objet de l'étage (ses zones cliquables) ouvre ou garde le tiroir ; le vide le referme ; tiroir fermé, une fiche
  // qui change (un objet sans zone) l'ouvre aussi
  const cv=document.getElementById('cv'), sideHtml=()=>document.getElementById('side')?.innerHTML||'';
  document.addEventListener('click',e=>{HUD.sideBefore=hudOn()&&FLOOR&&e.target===cv?sideHtml():null;},true);
  cv?.addEventListener('click',e=>{if(!hudOn()||TV||!FLOOR||HUD.sideBefore==null)return;
    if(document.querySelector('.bp-modal'))return; // une fenêtre (Kanban d'un bureau…) s'est ouverte : la sienne d'abord
    if(hudFloorHit(e)){if(!HUD.fiche)hudFiche('floor');}else if(HUD.fiche)hudFiche(null);else if(sideHtml()!==HUD.sideBefore)hudFiche('floor');}); // un clic dans le vide referme la fiche
  hudRender();
}
// l'API des panneaux (86-hud-*.js) : immB.register(nom, {title, icon, cls, render(body, api), close(), action(), keep})
const immB={
  register(name,def){HUD.panels[name]=def;},
  open:hudOpen,close:hudClose,fiche:hudFiche,collapse:hudCollapse,refresh:hudRender,
  floor(n){setFloor(n);hudRender();},
  menu:hudMenuSet,tv(v){setTv(!!v);},help(){HUD.menuSel='aide';hudMenuSet(true);},live(){hudOpen('live');},
  get state(){return HUD;}
};
