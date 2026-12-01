// ---------- une image : sol, meubles et personnages triés en profondeur, voile, bulles, noms ----------
// personnage choisi : le plan s'assombrit autour de lui, qui reste dans la lumière (RDC, et 1er étage : 68-atelier.js)
function selHalo(x,y,w,h){
  const g=ctx.createRadialGradient(x,y,30,x,y,120);
  g.addColorStop(0,'rgba(10,12,22,0)');g.addColorStop(1,'rgba(10,12,22,.52)');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
}
const CONFETTI=['#e0a020','#d1453b','#2f6fd6','#2e9e5b',MEP_COLOR]; // confettis du plateau TV (décor)
function render(now){
  ctx.drawImage(bg,0,0); drawWindows(T,now); PILE_HITS=[];
  const list=FURN.map(f=>({y:f.y,d:f.draw}));
  for(const c of chars)if(c.present&&c.pos&&!popHidden(c,now)&&!ufoHides(c))list.push({y:c._st&&c._st.cloud?Infinity:c.pos.y,d:n=>drawChar(c,n)}); // popHidden : 66-newagent.js ; sur son nuage (49-marchand.js) : devant tout
  DUCK_POS=balDuck(now)||duckAt(T); if(DUCK_POS)list.push({y:DUCK_POS.y,d:drawDuck}); // 39-duck.js : le canard, trié avec les personnages
  for(const m of coffeeMugs())list.push({y:m.z,d:n=>drawMug(m,n)}); // 49-coffee.js : les tasses de la tournée de café
  for(const m of cleaningCarts())list.push({y:m.z,d:()=>drawCart(m)}); // 49-menage.js : le chariot du ménage du soir
  list.sort((a,b)=>a.y-b.y);
  for(const it of list)it.d(now);
  drawLight(now); // voile du soir et de la nuit, sous les bulles et les noms
  ufoDraw(now); // 43-fx.js : vaisseau-mère d'un ticket entré dans le sprint en cours de route
  themeOverlay(now); // 46-themes.js : chauves-souris, confettis
  oeilOverlay(now); // 69-oeil.js : le faisceau et l'œil de la tour, sous les bulles et les noms
  balOverlay(now); // 69-balrog.js : plus de jetons, le Balrog dans sa faille et son fouet autour du cadre
  const shown=c=>inFilter(c)||c.key===sel;
  if(FILTER){ // les autres familles passent dans l'ombre, la famille choisie est redessinée par-dessus
    ctx.fillStyle='rgba(10,12,22,.58)';ctx.fillRect(0,0,W,H);
    for(const c of chars.filter(c=>c.present&&c.pos&&shown(c)).sort((a,b)=>a.pos.y-b.pos.y))drawChar(c,now);
  }
  const sc=sel&&byKey[sel];
  if(sc&&sc.present&&sc.pos){selHalo(sc.pos.x,sc.pos.y-26,W,H);drawSeatTrail(sc,now);}
  if(sel==='duck'&&DUCK_POS)selHalo(DUCK_POS.x,DUCK_POS.y-14,W,H); // fiche du canard ouverte : comme autour d'un personnage
  // bulles : celui qui vient voir quelqu'un (ticket livré, réouvert, prod fêtée) passe par-dessus la bulle de la personne visitée
  const onTop=c=>c._st&&(c._st.st==='deliver'||c._st.st==='reopen'||c._st.st==='proud'||c._st.st==='bigpr');
  BUBBLE_BOXES=[];
  for(const c of chars)if(c.present&&shown(c)&&!onTop(c))drawOverlay(c,now);
  for(const c of chars)if(c.present&&shown(c)&&onTop(c))drawOverlay(c,now);
  fxOverlay(now); // 43-fx.js : agent rétabli, applaudissements
  ufoDraw(now,true);
  drawEnvelopes(now,FILTER?shown:null);
  NAME_BOXES=[];
  for(const c of chars)if(c.present&&c.key!==sel&&shown(c))drawName(c);
  if(sc&&sc.present)drawName(sc);
  for(const c of chars)if(c.present&&shown(c)&&isFocus(c))drawDetail(c,now);
  {
    const b=chars.find(c=>c.boss);
    if(b&&b.pos&&b._st&&b._st.st==='sax'&&!b.moving){
      ctx.font=`bold 12px ${FONT_UI}`;
      for(let i=0;i<3;i++){
        const k=((now/1400)+i/3)%1;
        ctx.fillStyle=`rgba(201,162,39,${1-k})`;
        ctx.fillText(i%2?'♫':'♪',b.pos.x+10+Math.sin(k*6+i)*6+k*10,b.pos.y-40-k*34);
      }
    }
  }
  const sg=stageAt(T);
  const so=furnAt('stage_closure')||{dx:0,dy:0}; // confettis sur le plateau TV
  if(sg&&sg.phase==='done'){
    const cols=CONFETTI;
    for(let i=0;i<40;i++){
      const k=((now/1800)+hash(i,3))%1;
      R(ctx,28*TS+so.dx+hash(i,7)*4*TS+Math.sin(now/300+i)*4,2*TS-8+so.dy+k*3*TS,3,3,cols[i%5]);
    }
  }
  floorTitle(); // 68-atelier.js : « RDC · OPEN SPACE », comme le titre des étages
}

