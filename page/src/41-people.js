// ---------- familles : équipe (humains), workflows (agents IA), visiteurs (discussions) ----------
const famOf=c=>c.visitor?'vis':c.person?'team':'wf';
const FAM={
  team:{t:'Équipe',ico:'',bg:'rgba(20,22,30,.8)',c:'#cfc6b2'},
  wf:{t:'Agents',ico:'⚙ ',bg:'#1d4ed8',c:HOLO_C},
  vis:{t:'Visiteurs',ico:'💬 ',bg:'#c2410c',c:'#d97757'}
};
// agents : métier court et icône, pour savoir d'un coup d'œil quel workflow est qui (agents[].short et agents[].icon
// de la config les fixent ; sinon tirés du rôle, c'est-à-dire du nom du workflow). Le premier motif qui colle gagne.
const AGENT_ICONS=[[/migration/i,'🧳'],[/mutation/i,'🧬'],[/revue|review|\bpr\b/i,'🔎'],[/veille|rss|news/i,'📰'],
  [/web vitals|\bcwv\b|perf/i,'⚡'],[/erreur|error|5xx|incident|fastly/i,'🚨'],[/playwright|e2e|couverture|\btests?\b/i,'🧪'],
  [/\bmep\b|mise en prod|d[ée]ploi|deploy|release|impl[ée]mentation/i,'🚀'],[/r[ée]cap|digest|r[ée]sum[ée]|journalier/i,'🗞️'],
  [/scss|\bcss\b|style/i,'🎨'],[/adobe|analytics|\bstats?\b|statist/i,'📊'],[/jira|ticket|sprint/i,'🎫'],[/doc|wiki|confluence/i,'📚']];
const agentIcon=c=>c.icon||(AGENT_ICONS.find(([re])=>re.test((c.role||'')+(c.temp?' '+c.name:'')))||[0,'⚙'])[1]; // intérimaire de page : le nom de sa page
const wordClip=(s,n)=>{s=s.trim();if(s.length<=n)return s;const i=s.slice(0,n+1).lastIndexOf(' ');return (i>8?s.slice(0,i):s.slice(0,n-1))+'…';};
const agentShort=c=>c.short||wordClip(clean(c.role||'').split(' · ')[0].replace(/^cron\s+/i,'') // avant le premier « — »
  .replace(/\s*\((horaire|page|\d+\s*(min|h))\)/gi,''),24);
const agentTag=c=>famOf(c)==='wf'?agentIcon(c)+' ':''; // devant un prénom d'agent, dans les listes
// étiquette sur le plan : agents « 🔎 Dwight · Reviewer de PR » (ui.agent_label : both, office ou metier ; mode TV : metier)
function labelText(c){
  {const m=metierOf(c);if(m)return m.ico+' '+(m.court||m.lbl);} // 69-metiers.js : son métier, pas son prénom
  if(famOf(c)!=='wf')return FAM[famOf(c)].ico+(c.apprentice?'🎓 ':'')+String(c.name||'').slice(0,24);
  const mode=(CFG.ui||{}).agent_label||(TV?'metier':'both'), job=c.temp&&famKind(c)==='page'?'':agentShort(c); // le nom de sa page suffit
  const n=cronTag(c); // agent cron au repos : l'heure de son prochain passage
  return agentIcon(c)+' '+(mode==='office'||!job?String(c.name||'').slice(0,24):mode==='metier'?job:String(c.name||'').slice(0,14)+' · '+job)+(n&&' · '+n);
}
let FILTER=null; // null = tout le monde ; sinon une famille mise en avant (« wf:page » : une famille d'agents, 32-familles.js)
const inFilter=c=>!FILTER||(FILTER.startsWith('wf:')?famKind(c)===FILTER.slice(3):(cronGuest(c)?'wf':famOf(c))===FILTER);
// workflows en hologramme : teinte cyan, lignes de balayage qui défilent, scintillement rare ; sur le sol beige,
// un contour sombre de 1 px et un halo cyan (silhouette décalée) le détachent du décor
const HOLO=document.createElement('canvas');HOLO.width=64;HOLO.height=64;const hctx=HOLO.getContext('2d');
const HOLO_EDGE=document.createElement('canvas');HOLO_EDGE.width=64;HOLO_EDGE.height=64;const ectx=HOLO_EDGE.getContext('2d');
function holoSilhouette(img,sx,sy,col){
  ectx.globalCompositeOperation='source-over';ectx.clearRect(0,0,64,64);ectx.drawImage(img,sx,sy,64,64,0,0,64,64);
  ectx.globalCompositeOperation='source-in';ectx.fillStyle=col;ectx.fillRect(0,0,64,64);
  ectx.globalCompositeOperation='source-over';return HOLO_EDGE;
}
// style d'hologramme d'un agent (agents[].holo du pack, #62) : « leger » laisse voir ses couleurs ; « rouge » ajoute un
// socle de projection ; « alerte » = léger au repos, rouge pendant une intervention (supportHot, 48-support.js)
const HOLO_STYLE={leger:{tint:'rgba(70,190,255,.28)',lines:.22,glow:HOLO_C,dark:'#0b3a4a'},
  rouge:{tint:'rgba(255,74,61,.22)',lines:.2,glow:'#ff6b5f',dark:'#4a0b0b',beam:'#ff6b5f'},
  // familles (32-familles.js) : même force que le cyan, violet pour les pages, ambre pour les autres
  page:{tint:'rgba(175,125,255,.58)',lines:.4,glow:'#c9a8ff',dark:'#24104a'},
  autre:{tint:'rgba(255,170,50,.58)',lines:.4,glow:'#ffc266',dark:'#4a2a0b'}};
function holoStyleOf(c){const h=c&&c.holo;return h==='alerte'?HOLO_STYLE[supportHot(c)?'rouge':'leger']:HOLO_STYLE[h]||famPortraitHolo(c);}
function holoBeam(dx,dy,col){
  ctx.save();const g=ctx.createRadialGradient(dx+32,dy+61,1,dx+32,dy+61,16);g.addColorStop(0,col+'cc');g.addColorStop(1,col+'00');
  ctx.fillStyle=g;ctx.beginPath();ctx.ellipse(dx+32,dy+61,16,5,0,0,7);ctx.fill();
  const b=ctx.createLinearGradient(0,dy+62,0,dy+10);b.addColorStop(0,col+'55');b.addColorStop(1,col+'00');ctx.fillStyle=b;
  ctx.beginPath();ctx.moveTo(dx+20,dy+62);ctx.lineTo(dx+44,dy+62);ctx.lineTo(dx+50,dy+10);ctx.lineTo(dx+14,dy+10);ctx.fill();ctx.restore();
}
function holoFrame(img,sx,sy,now,lines,hs){
  hctx.globalCompositeOperation='source-over';hctx.clearRect(0,0,64,64);hctx.drawImage(img,sx,sy,64,64,0,0,64,64);
  // teinte cyan, toute l'année (le vert d'Halloween se confondait avec les familles)
  hctx.globalCompositeOperation='source-atop';hctx.fillStyle=hs?hs.tint:'rgba(70,190,255,.55)';hctx.fillRect(0,0,64,64);
  if(lines){
    hctx.globalCompositeOperation='destination-out';
    hctx.fillStyle=`rgba(0,0,0,${hs?hs.lines:.4})`;
    const off=Math.floor(now/90)%3;
    for(let y=off;y<64;y+=3)hctx.fillRect(0,y,64,1);
  }
  hctx.globalCompositeOperation='source-over';return HOLO;
}
// invités en marche : 1 px de rebond un pas sur deux, pour que la marche se lise même quand les jambes bougent peu
// (sprites fournis de face ou de dos)
const guestBob=(c,fx)=>c.guest&&c.moving&&!(c._st&&c._st.cloud)&&fx%4<2?-1:0; // sur son nuage : pas de pas
// en télétravail : le personnage en transparence à sa place (36-absences.js)
function drawChar(c,now){if(c.pos&&c._st&&c._st.palp&&palpDraw(c,now))return; // 49-palpatine.js : la salle des serveurs, et lui quand il lance ses éclairs
  if(c._st&&c._st.tt){ctx.save();ctx.globalAlpha=TT_ALPHA;try{drawChar0(c,now);}finally{ctx.restore();}}else drawChar0(c,now);
  if(c.pos&&metierOf(c))mtKit(c); // 69-metiers.js : la tenue de son étage
  else if(c.pos&&typeof drawGear==='function'){const g=c.gear!==undefined?c.gear:typeof atIsLauncher==='function'&&atIsLauncher(c)?'chantier':null;if(g)drawGear(c,g);} // 68-atelier.js : casque et gilet de chantier (gear null : aucune)
  if(c.pos&&c._st&&c._st.carry&&typeof drawCarry==='function')drawCarry(c); // 69-atelier-rdc.js : le carton porté
  if(c.pos&&c._st&&c._st.cloud&&typeof drawSandman==='function')drawSandman(c,now); // 49-marchand.js : son ours et son nuage
  if(c.pos&&typeof floorAgentRobot==='function'&&floorAgentRobot(c))drawAgentRobot(c,now); // 69-metiers.js : le petit robot des agents des étages
  if(c.pos&&c._st&&c._st.palp)palpAfter(c,now); // 49-palpatine.js : son étincelle au repos
  if(c.pos&&c._st&&c._st.angela)angelaAfter(c);} // 49-angela.js : son registre posé sur le bureau du boss
// une coiffe par-dessus sa tête : la tenue de son métier, le casque de chantier, ou celle que son étage dessine juste
// après lui (c.coiffe) ; le chapeau du thème se pose alors dessus (themeHat, appelé par la coiffe), pas dessous
const KIT_HATS={pompier:1,presse:1,visiere:1,chirurgien:1,chantier:1};
function wearsHat(c){
  if(c.coiffe)return true;
  const m=metierOf(c); if(m)return !!KIT_HATS[m.kit];
  const g=c.gear!==undefined?c.gear:typeof atIsLauncher==='function'&&atIsLauncher(c)?'chantier':null;
  return !!(g&&typeof GEAR!=='undefined'&&GEAR[g]);
}
function drawChar0(c,now){
  const img=spriteOf(c); if(!ready(img)||!c.pos)return;
  const [fx,fy]=frameFor(c,now); const x=Math.round(c.pos.x), y=Math.round(c.pos.y);
  const st=c._st?c._st.st:'idle';
  ctx.fillStyle='rgba(0,0,0,.22)';ctx.beginPath();ctx.ellipse(x,y+1,11,4,0,0,7);ctx.fill();
  const col=ST_COLOR[st];
  if(col&&st!=='idle'&&st!=='coffee'){
    // la forme double la couleur (daltonisme) : tirets = en panne, pointillés = attend une validation, plein = le reste
    ctx.strokeStyle=col;
    ctx.lineWidth=st==='error'?2.5:2;
    ctx.setLineDash(st==='error'?[5,3]:st==='gate'||st==='ask'?[2,3]:[]);
    ctx.beginPath();
    ctx.ellipse(x,y+1,13,5,0,0,7);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  if(sel===c.key){
    const p=(Math.sin(now/260)+1)/2;
    ctx.save();
    ctx.globalAlpha=.35+.3*p;
    ctx.fillStyle=ST_COLOR[st]||'#ffffff';
    ctx.beginPath();
    ctx.ellipse(x,y+1,15+p*3,6+p,0,0,7);
    ctx.fill();
    ctx.globalAlpha=1;
    ctx.strokeStyle='#ffffff';
    ctx.lineWidth=2;
    ctx.beginPath();
    ctx.ellipse(x,y+1,17+p*3,7+p,0,0,7);
    ctx.stroke();
    ctx.restore();
  }
  const bob=(c.pose==='type'&&!c.moving&&(c.dir==='left'||c.dir==='right')?(Math.floor(now/320+c.phase)%2):0)+(c.boss&&!c.moving&&c.tile&&c.tile[0]===BOSS_SEAT[0]&&c.tile[1]===BOSS_SEAT[1]?9:0);
  const dx=x-32-(c.sprite==='boss_sax'?5:0), dy=y-60+bob-(c._st&&c._st.cloud?SAND_LIFT:0); // sur son nuage (49-marchand.js) : plus haut
  if(famOf(c)==='wf'&&!metierOf(c)&&!palpIs(c)){ // l'agent d'un étage (69-metiers.js) et Palpatine (49-palpatine.js) : en couleurs pleines
    const glitch=(Math.floor(now/110)+Math.floor(c.phase*7))%41===0;
    const gx=dx+(glitch?1:0), hs=holoStyleOf(c);
    if(hs&&hs.beam)holoBeam(gx,dy,hs.beam);
    ctx.save();
    ctx.globalAlpha=glitch?.2:.35; holoSilhouette(img,fx*64,fy*64,hs?hs.glow:HOLO_C);
    for(const [ox,oy] of [[-2,0],[2,0],[0,-2],[0,2]])ctx.drawImage(HOLO_EDGE,gx+ox,dy+oy);
    ctx.globalAlpha=glitch?.45:.95; holoSilhouette(img,fx*64,fy*64,hs?hs.dark:'#0b3a4a');
    for(const [ox,oy] of [[-1,0],[1,0],[0,-1],[0,1]])ctx.drawImage(HOLO_EDGE,gx+ox,dy+oy);
    ctx.globalAlpha=glitch?.45:hs?.95:.92;
    ctx.drawImage(holoFrame(img,fx*64,fy*64,now,true,hs),gx,dy);ctx.restore();
  }else ctx.drawImage(img,fx*64,fy*64,64,64,dx,dy+guestBob(c,fx),64,64);
  themeOnChar(c,x,dy+headTop(img,fx*64,fy*64),now,wearsHat(c)); // 46-themes.js : chapeau du thème, au haut réel de sa tête
  drawPassion(c,x,y,now); // 38-passions.js : volant, panier, sac de frappe, hologramme du soir
}
// chemin vers sa place quand le personnage sélectionné n'y est pas (café, réunion, toilettes...)
let TRAIL={k:null,v:null};
function drawSeatTrail(c,now){
  const s=c.boss?BOSS_SEAT:c.seat; if(!s||!c.tile)return;
  const d=tileCenter(s[0],s[1]); if(Math.hypot(d.x-c.pos.x,d.y-c.pos.y)<48)return;
  const k=c.tile.join(',')+'>'+s.join(','); if(TRAIL.k!==k)TRAIL={k,v:findPath(c.tile[0],c.tile[1],s[0],s[1])};
  ctx.save();ctx.setLineDash([4,6]);ctx.lineDashOffset=-now/50;ctx.strokeStyle='rgba(255,255,255,.8)';ctx.lineWidth=2;
  ctx.beginPath();ctx.moveTo(c.pos.x,c.pos.y);for(const [tx,ty] of TRAIL.v){const p=tileCenter(tx,ty);ctx.lineTo(p.x,p.y-4);}ctx.stroke();
  ctx.setLineDash([]);ctx.strokeStyle='#ffffff';ctx.strokeRect(d.x-13,d.y-22,26,24);
  ctx.font=`bold 12px ${FONT_UI}`;
  ctx.textAlign='center';
  ctx.fillStyle='#ffffff';
  ctx.fillText('sa place',d.x,d.y-26);
  ctx.textAlign='left';
  ctx.restore();
}
// étiquette de nom sous les pieds : toujours pour le sélectionné ; tous les noms de la famille choisie dans le
// panneau (« Sur le plan ») ou en mode TV ; sinon au survol. En mode TV, un agent n'a son nom que s'il travaille vraiment
let NAMES='hover', hoverKey=null, NAME_BOXES=[];
const TV_TXT=1.45; // agrandissement des noms et des bulles en mode TV
const AGENT_BUSY=['work','srv','meet','gate'];
function nameShown(c){
  if(sel===c.key||hoverKey===c.key)return true;
  if(NAMES!=='all')return false;
  return !(TV&&famOf(c)==='wf'&&!AGENT_BUSY.includes((c._st||{}).st));
}
function drawName(c){
  const on=sel===c.key; if(!c.pos||!nameShown(c))return;
  // agent au repos, ni choisi ni survolé : son icône et son nom seulement ; le métier et l'heure de son prochain passage
  // au survol, sur sa fiche, ou dès qu'il travaille (audit UX 4.8 : les étiquettes longues se recouvraient)
  const full=on||hoverKey===c.key||famOf(c)!=='wf'||AGENT_BUSY.includes((c._st||{}).st);
  const fm=FAM[famOf(c)], x=Math.round(c.pos.x), y=Math.round(c.pos.y)+6, t=full?labelText(c):labelText(c).split(' · ')[0];
  const S=TV?TV_TXT:1; // mode TV : lisible à 3 m
  ctx.font='bold '+Math.round((on?13:12)*S)+'px ui-sans-serif,system-ui,sans-serif';
  const w=Math.ceil(ctx.measureText(t).width)+(on?10:8), h=Math.round((on?17:15)*S);
  // assis aux îlots : sur le côté allée (sous la bulle), sinon il couvrirait le voisin du dessous
  let bx=x-w/2, by=y;
  if(!c.moving&&c.tile&&SEATS.some(s=>s.x===c.tile[0]&&s.y===c.tile[1])){bx=c.dir==='right'?x-14-w:x+14;by=y-32;}
  // pas de chevauchement : une étiquette qui en touche une autre descend d'un cran (3 essais)
  for(let i=0;i<3&&NAME_BOXES.some(b=>bx<b.x+b.w+2&&bx+w+2>b.x&&by<b.y+b.h+1&&by+h+1>b.y);i++)by+=h+2;
  NAME_BOXES.push({x:bx,y:by,w,h});
  const cx=bx+w/2;
  ctx.fillStyle=on?'#fffdf8':fm.bg;pixRect(ctx,bx,by,w,h);ctx.fill();
  if(on){ctx.strokeStyle=famOf(c)==='team'?(ST_COLOR[(c._st||{}).st]||'#2f6fd6'):fm.c;ctx.lineWidth=famOf(c)==='team'?1.5:2.5;ctx.stroke();}
  ctx.fillStyle=on?'#25221d':'#ffffff';
  ctx.textAlign='center';
  ctx.textBaseline='middle';
  ctx.fillText(t,cx,by+h/2+.5);
  ctx.textAlign='left';
  ctx.textBaseline='alphabetic';
}
function drawApprentice(c){
  if(!c.apprentice||!c.pos)return;
  const x=Math.round(c.pos.x), y=Math.round(c.pos.y);
  const seated=!c.moving&&c.tile&&SEATS.some(s=>s.x===c.tile[0]&&s.y===c.tile[1]);
  const bx=seated?(c.dir==='right'?x+9:x-9):x+11, by=y-54;
  ctx.fillStyle='rgba(0,0,0,.3)';ctx.fillRect(bx-6,by+1,13,4);
  ctx.fillStyle='#1d2433';ctx.beginPath();ctx.moveTo(bx-7,by);ctx.lineTo(bx,by-3);ctx.lineTo(bx+7,by);ctx.lineTo(bx,by+3);ctx.closePath();ctx.fill();
  ctx.fillRect(bx-3,by+1,6,4);ctx.fillStyle='#e0a020';ctx.fillRect(bx+5,by,1,6);ctx.fillRect(bx+4,by+5,3,2);
}
// bulles déjà dessinées dans l'image en cours (41-render.js les remet à zéro) : la réplique d'un héraut les évite
let BUBBLE_BOXES=[];
function drawOverlay(c,now){
  if(!c.pos)return;
  drawApprentice(c);
  const st=c._st||{}, x=Math.round(c.pos.x), y=Math.round(c.pos.y)-(st.cloud?SAND_LIFT:0); // sur son nuage : bulle et flèche plus haut
  if(sel===c.key){
    const a=Math.sin(now/200)*2;
    ctx.fillStyle='#ffffff';
    ctx.beginPath();
    ctx.moveTo(x-5,y-66+a);
    ctx.lineTo(x+5,y-66+a);
    ctx.lineTo(x,y-60+a);
    ctx.fill();
  }
  if(isFocus(c))return; // bulle détaillée, dessinée par-dessus tout le reste
  const bb=bubbleFor(c,st,T,now); if(!bb||c.moving&&st.st!=='gate')return;
  const txt=bb.head, isIcon=txt.length<=2;
  const S=bb.big?1.6*(TV?1.2:1):TV?TV_TXT:1; // big : la réplique d'une scène (le cri du héraut), un peu moins agrandie en TV
  ctx.font=isIcon?Math.round(13*S)+'px system-ui,sans-serif':'bold '+Math.round(12*S)+'px ui-monospace,Menlo,monospace';
  const w=Math.ceil(ctx.measureText(txt).width)+(isIcon?8:10)+(bb.tone?3:0), h=Math.round((isIcon?18:17)*S);
  const seated=!c.moving&&c.tile&&SEATS.some(s=>s.x===c.tile[0]&&s.y===c.tile[1]);
  let bx=x-w/2, by=y-62-h-(sel===c.key?8:0);
  if(seated){const out=c.dir==='right'?-1:1;bx=out<0?x-14-w:x+14;by=y-48;
    if(bx+w>W-2)bx=x-14-w;else if(bx<2)bx=x+14; // au bord du plan : de l'autre côté du personnage
    bx=Math.max(2,Math.min(W-w-2,bx));}
  // réplique d'un héraut : large, elle ne doit pas cacher les bulles de ses voisins (l'auteur fêté, le boss) : première place libre
  // parmi centrée, étirée vers la droite, vers la gauche, puis les mêmes surélevées (une tige la relie alors à lui)
  let stem=0;
  if(bb.big&&!seated){
    const lift=Math.round(22*(TV?TV_TXT:1)), cover=(x0,y0)=>BUBBLE_BOXES.reduce((a,b)=>a+Math.max(0,Math.min(x0+w,b.x+b.w)-Math.max(x0,b.x))*Math.max(0,Math.min(y0+h,b.y+b.h)-Math.max(y0,b.y)),0);
    const tries=[];for(const l of [0,lift])for(const x0 of [x-w/2,x-14,x+14-w])tries.push([Math.max(2,Math.min(W-w-2,x0)),Math.max(2,by-l)]);
    const ok=tries.reduce((m,p)=>{const v=cover(p[0],p[1]);return v<m.v?{p,v}:m;},{p:tries[0],v:Infinity}).p; // aucune place libre (mode TV, plan serré) : celle qui en cache le moins
    stem=by-ok[1];bx=ok[0];by=ok[1];
  }
  // panne / validation : un emoji (🚨, ✋) sur fond rouge ou ambre ne se lit pas ; bulle claire cerclée à la place (seul « ! » reste blanc sur rouge)
  const alert=st.st==='error'||st.st==='gate', ring=alert&&txt!=='!', ringCol=st.st==='error'?ST_FONCE.err:ST_FONCE.warn;
  const bc=ring?'#fffdf8':st.st==='error'?ST_FONCE.err:st.st==='gate'?ST_VIF.warn:'#fffdf8';
  if(bb.cloud){
    if(!seated)by-=4; // place pour les bouffées sous le nuage
    drawCloud(bx,by,w,h,x,y-56);
    if(bb.tone){ctx.fillStyle=bb.tone;ctx.fillRect(bx+2,by+3,2,h-5);}
  }else{
    ctx.fillStyle='rgba(0,0,0,.25)';ctx.fillRect(bx+1,by+2,w,h);
    ctx.fillStyle=bc;ctx.fillRect(bx,by,w,h);
    if(seated)ctx.fillRect(c.dir==='right'?bx+w:bx-3,by+h/2-2,3,4);else ctx.fillRect(x-2,by+h,4,3);
    if(stem)ctx.fillRect(x-1,by+h+3,2,stem);
    if(bb.tone){ctx.fillStyle=bb.tone;ctx.fillRect(bx,by,3,h);}
    if(ring){ctx.strokeStyle=ringCol;ctx.lineWidth=2;ctx.strokeRect(bx+1,by+1,w-2,h-2);}
  }
  BUBBLE_BOXES.push({x:bx,y:by,w,h});
  const ph=toolPhase(c,bb.tool,now); if(ph)drawToolBubble(bb.tool,ph,bx,by);
  ctx.fillStyle=ring?ringCol:alert?'#fff':'#25221d';ctx.textBaseline='middle';ctx.textAlign='center';
  if(st.hot&&txt.includes(st.hot)){ // un morceau en rouge (le nombre de leçons du marchand de sable, 49-marchand.js)
    const i=txt.indexOf(st.hot), base=ctx.fillStyle;let cx=bx+w/2-ctx.measureText(txt).width/2;ctx.textAlign='left';
    for(const [s,col] of [[txt.slice(0,i),base],[st.hot,ST_FONCE.err],[txt.slice(i+st.hot.length),base]]){if(!s)continue;ctx.fillStyle=col;ctx.fillText(s,cx,by+h/2+1);cx+=ctx.measureText(s).width;}
  }else ctx.fillText(txt,bx+w/2+(bb.tone?1.5:0),by+h/2+1);
  ctx.textAlign='left';ctx.textBaseline='alphabetic';
}
