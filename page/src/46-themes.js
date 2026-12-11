// ---------- thèmes saisonniers : décor, chapeaux et effets selon la date du plan (heure de Paris) ----------
// Choisis par la date affichée (T), donc rejoués par « Rejouer ». Config : ui.themes:false les coupe, ui.theme force
// un thème. Le sélecteur de « Comment lire le plan » en force un le temps de la visite (pas de stockage dans Kronn).
const THEMES=[
  {id:'nouvel-an',ico:'🎆',label:'Nouvel an',from:'12-31',to:'01-02'},
  {id:'saint-valentin',ico:'💘',label:'Saint-Valentin',from:'02-13',to:'02-14'},
  {id:'halloween',ico:'🎃',label:'Halloween',from:'10-24',to:'10-31'},
  {id:'noel',ico:'🎄',label:'Noël',from:'12-01',to:'12-30'},
];
let THEME_FORCE=(CFG.ui||{}).theme||null; // id d'un thème, 'off', ou null = selon la date
const parisYMD=t=>dtf('en-CA',{}).format(new Date(t)); // AAAA-MM-JJ
function themeAt(t){
  if(THEME_FORCE==='off')return null;
  if(THEME_FORCE)return THEMES.find(x=>x.id===THEME_FORCE)||null;
  if((CFG.ui||{}).themes===false)return null;
  const md=parisYMD(t).slice(5);
  return THEMES.find(x=>x.from<=x.to?md>=x.from&&md<=x.to:md>=x.from||md<=x.to)||null;
}
let THEME_MEMO={k:null,v:null};
function themeNow(){const k=Math.floor(T/60e3)+'|'+THEME_FORCE;if(THEME_MEMO.k!==k)THEME_MEMO={k,v:themeAt(T)};return THEME_MEMO.v;}
const themeIs=id=>{const th=themeNow();return !!th&&th.id===id;};
const GOLD=.6180339887; // suite de Weyl : positions bien réparties sur toute la largeur (hash() reste dans les petites valeurs)
const spread=(i,salt)=>(i*GOLD+(salt||0)*.137)%1;
const night=()=>daylight(T).k<.5;

// ---------- emojis : rendus une fois dans une petite toile (police couleur du système), puis recopiés ----------
const EMO={};
function emo(e,size){
  const k=e+'|'+size; if(EMO[k])return EMO[k];
  const c=document.createElement('canvas'), s=Math.ceil(size*1.35); c.width=c.height=s;
  const g=c.getContext('2d'); g.font=size+'px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif';
  g.textAlign='center';g.textBaseline='middle';g.fillText(e,s/2,s/2+size*.08);
  return EMO[k]=c;
}
// décor des fêtes en pixel art : un sprite LPC (20-decor.js), un petit dessin en pixels, ou rien (les emojis agrandis sont flous)
const px8=(x,y)=>[Math.round(x),Math.round(y)];
const PIX={
  pumpkin:(x,y)=>{[x,y]=px8(x,y);R(ctx,x-6,y-5,12,10,'#5a2a08');R(ctx,x-7,y-4,14,8,'#5a2a08');R(ctx,x-6,y-4,12,8,'#e07a1f');R(ctx,x-5,y-5,10,10,'#e07a1f');
    R(ctx,x-2,y-5,1,10,'#b85a10');R(ctx,x+2,y-5,1,10,'#b85a10');R(ctx,x-5,y-3,2,3,'#f5a04a');R(ctx,x-1,y-8,2,3,'#4a6b2a');R(ctx,x+1,y-8,2,1,'#6b8a3a');
    R(ctx,x-4,y-1,2,2,'#3a1a04');R(ctx,x+2,y-1,2,2,'#3a1a04');R(ctx,x-3,y+2,6,1,'#3a1a04');},
  tomb:(x,y)=>{[x,y]=px8(x,y);ctx.fillStyle='rgba(20,12,6,.25)';ctx.beginPath();ctx.ellipse(x,y+8,10,3,0,0,7);ctx.fill();
    R(ctx,x-8,y-9,16,17,'#3e4248');R(ctx,x-6,y-11,12,2,'#3e4248');R(ctx,x-7,y-9,14,16,'#8a8f96');R(ctx,x-5,y-10,10,1,'#9ea3aa');R(ctx,x-7,y-9,2,16,'#a3a8af');
    R(ctx,x-1,y-6,2,7,'#5a5f66');R(ctx,x-3,y-4,6,2,'#5a5f66');R(ctx,x-9,y+6,18,2,'#4a6b2a');},
  spider:(x,y)=>{[x,y]=px8(x,y);R(ctx,x-2,y-2,4,4,'#151515');R(ctx,x-1,y-3,2,1,'#151515');R(ctx,x-1,y-1,1,1,'#c0392b');
    for(const s2 of [-1,1]){const o=s2<0?1:0;R(ctx,x+s2*3-o,y-2,2,1,'#151515');R(ctx,x+s2*3-o,y+1,2,1,'#151515');R(ctx,x+s2*5-o,y-3,1,1,'#151515');R(ctx,x+s2*5-o,y+2,1,1,'#151515');}},
  heart:(x,y)=>{[x,y]=px8(x,y);['.##.##.','#######','#######','.#####.','..###..','...#...'].forEach((r,j)=>[...r].forEach((c,i)=>{if(c==='#')R(ctx,x-4+i,y-3+j,1,1,j===1&&i===1?'#ff9ab8':'#d8305a');}));},
  balloon:(x,y)=>{[x,y]=px8(x,y);const col=['#e53950','#f2c314','#42a5f5','#d46fb0','#7cc46a'][Math.abs(x*7+3)%5];
    R(ctx,x-3,y-5,6,10,col);R(ctx,x-4,y-4,8,8,col);R(ctx,x-2,y-4,2,2,'rgba(255,255,255,.6)');R(ctx,x-1,y+5,2,1,col);},
  disco:(x,y)=>{[x,y]=px8(x,y);R(ctx,x-4,y-5,8,10,'#8a8f9a');R(ctx,x-5,y-4,10,8,'#8a8f9a');
    for(let j=0;j<4;j++)for(let i=0;i<4;i++)R(ctx,x-4+i*2+(j%2),y-4+j*2,1,1,(i+j)%2?'#e8ecf2':'#5a5f6a');},
  cane:(x,y)=>{[x,y]=px8(x,y);const P=['.###.','#...#','#...#','....#','....#','....#','....#','....#','....#']; // sucre d'orge : crosse rayée rouge et blanc
    P.forEach((r,j)=>[...r].forEach((c,i)=>{if(c==='#')R(ctx,x-3+i,y-5+j,1,1,'#3a1a1a');}));
    P.forEach((r,j)=>[...r].forEach((c,i)=>{if(c==='#')R(ctx,x-2+i,y-5+j,1,1,(i+j)%3?'#d8304a':'#fbf6f0');}));},
  confetti:(x,y)=>{const C=['#e53950','#f2c314','#42a5f5','#7cc46a','#d46fb0'];for(let i=0;i<6;i++)R(ctx,Math.round(x-6+i*2.4),Math.round(y-3+((i*5)%7)),2,2,C[i%5]);},
};
const EMAP={'💝':PIX.heart,'💗':PIX.heart,'💕':PIX.heart,'💘':PIX.heart,'❤':PIX.heart,'💌':PIX.heart,'💐':['flowers',0,32],'🌹':['flowers',32,0],'🍫':null,'👼':null,
  '🎈':PIX.balloon,'🪩':PIX.disco,'🎉':PIX.confetti,'🎊':PIX.confetti,'🥳':PIX.confetti,'🎂':null,
  '🎁':['presents',0,0],'🎀':['xdecor',64,0],'🔔':['xdecor',0,0],'💀':['skel',0,0],'🕯️':['tlight',128,0],'🕸️':['dungeon',32,0],
  '🎃':PIX.pumpkin,'🪦':PIX.tomb,'🕷️':PIX.spider,
  '⭐':null,'🧦':null,'☃️':null,'🦌':null,'❄️':null,'🛷':null,'🎅':null,'☕':null,'🍪':null,'🦇':null,'👻':null,'🌕':null,'🍬':PIX.pumpkin};
function E(e,x,y,size,alpha){
  const m=themeNow()&&e in EMAP?(e==='🍬'&&themeIs('noel')?PIX.cane:EMAP[e]):undefined; // 🍬 : sucre d'orge à Noël, citrouille à Halloween
  if(m===null)return;
  if(alpha!=null)ctx.globalAlpha=Math.max(0,Math.min(1,alpha));
  if(typeof m==='function')m(x,y);
  else if(m)tuile(ctx,m[0],m[1],m[2],32,32,Math.round(x-16),Math.round(y-16));
  else{const c=emo(e,size);ctx.drawImage(c,Math.round(x-c.width/2),Math.round(y-c.height/2));}
  if(alpha!=null)ctx.globalAlpha=1;
}

// ---------- banderole (mur des toilettes, au-dessus du couloir) et guirlande (mur du fond) ----------
function bannerText(th){
  const ymd=parisYMD(T), md=ymd.slice(5);
  if(th.id==='noel'){const d=25-+md.slice(3);return d>0?'JOYEUX NOËL · J-'+d:'JOYEUX NOËL !';}
  if(th.id==='nouvel-an'){
    const yr=+ymd.slice(0,4)+(md==='12-31'?1:0), left=parisMidnight(T)+864e5-T;
    if(md==='12-31'&&parisHM(T).h>=12)return 'MINUIT DANS '+Math.floor(left/36e5)+' H '+String(Math.floor(left/6e4)%60).padStart(2,'0');
    return 'BONNE ANNÉE '+yr+' !';
  }
  return {'saint-valentin':'SAINT-VALENTIN','halloween':'HAPPY HALLOWEEN'}[th.id];
}
function banner(){ // sur le mur des toilettes (onF('toilets'))
  const th=themeNow(); if(!th)return;
  const pal={'nouvel-an':['#1d2440','#f2c314'],'saint-valentin':['#b0254f','#ffe1ea'],'halloween':['#2a1a38','#ff9a2e'],'noel':['#8e1b1b','#fff6e0']}[th.id];
  let x0=33*TS+14, x1=38*TS+18; const y=5*TS+7;
  // le digicode (68-combles.js) se pose sur ce mur, près de la porte : la banderole s'arrête avant lui, sans emoji de ce côté
  const d=typeof digiRect==='function'?digiRect():null, hit=d&&d.y<y+17&&d.y+d.h>y-3&&d.x<x1+21&&d.x+d.w>x0-17, right=hit&&d.x+d.w/2>(x0+x1)/2;
  const txt=bannerText(th);ctx.font=`bold 12px ${FONT_MONO}`;
  if(hit){const tw=ctx.measureText(txt).width+8; // raccourcie d'un côté, rallongée de l'autre si le texte ne tient plus (jamais sous 12 px)
    if(right){x1=d.x-7;x0=Math.min(x0,x1-tw);}else{x0=d.x+d.w+7;x1=Math.max(x1,x0+tw);}}
  R(ctx,x0,y,x1-x0,15,pal[0]);R(ctx,x0,y,x1-x0,2,'rgba(255,255,255,.25)');R(ctx,x0,y+15,x1-x0,2,'rgba(0,0,0,.25)');
  R(ctx,x0-3,y-3,3,20,'#5a4636');R(ctx,x1,y-3,3,20,'#5a4636');
  ctx.fillStyle=pal[1];ctx.font=`bold 12px ${FONT_MONO}`;ctx.textAlign='center';ctx.fillText(txt,(x0+x1)/2,y+11);ctx.textAlign='left';
  if(!hit||right)E(th.ico,x0-10,y+8,14);if(!hit||!right)E(th.ico,x1+12,y+8,14);
}
function garland(now){
  const th=themeNow(); if(!th)return;
  const cols={'nouvel-an':['#f2c314','#e8e2d0','#c0c6cf','#d46fb0'],'saint-valentin':['#e0457b','#ff9ab8','#fff'],
    'halloween':['#ff9a2e','#7a3fb0','#3fd16b'],'noel':['#e53935','#ffd23f','#43a047','#42a5f5']}[th.id];
  const y0=TS+27, sag=6, lights=th.id==='noel'||th.id==='halloween';
  ctx.strokeStyle=th.id==='nouvel-an'?'#c9a227':'#2a2b33';ctx.lineWidth=1;ctx.beginPath();
  for(let x=0;x<=W;x+=4){const k=(x%96)/96;ctx.lineTo(x,y0+Math.sin(k*Math.PI)*sag);}ctx.stroke();
  for(let x=8,i=0;x<W;x+=16,i++){
    const k=(x%96)/96, y=Math.round(y0+Math.sin(k*Math.PI)*sag)+1, c=cols[i%cols.length];
    if(lights){const on=(Math.floor(now/500)+i)%3!==0;R(ctx,x-1,y,3,4,on?c:'#3a3a3a');if(on){ctx.globalAlpha=.25;R(ctx,x-3,y-2,7,8,c);ctx.globalAlpha=1;}}
    else{ctx.fillStyle=c;ctx.beginPath();ctx.moveTo(x-4,y);ctx.lineTo(x+4,y);ctx.lineTo(x,y+7);ctx.closePath();ctx.fill();}
  }
}

// ---------- décor posé au sol ou sur les meubles (entrées dynamiques de FURN, triées en profondeur) ----------
// Ancré sur le plan, comme les meubles : un décor de meuble garde ses coordonnées d'origine (le plan où il a été dessiné) et suit le
// meuble là où le plan le pose (onF ; sans ce meuble, pas de décor) ; celui de l'open space suit les îlots (isl, rows) ;
// ce qui flotte (ballons, nœuds) est placé en proportion du plan.
function onF(type,f){const o=furnAt(type);if(!o)return;ctx.save();ctx.translate(o.dx,o.dy);f();ctx.restore();}
const isl=i=>ISLANDS[Math.max(0,Math.min(ISLANDS.length-1,i<0?ISLANDS.length+i:i))]; // i<0 : depuis la fin
const inCols=x=>Math.max(1,Math.min(COLS-2,x)); // colonne gardée dans le plan
const ROW0=()=>IROWS[0], ROWN=()=>IROWS[IROWS.length-1]; // premier et dernier rang des îlots
const BOSS_DESK={x:21*TS-2,top:9*TS-20}, KTABLE={x:4*TS+2,y:6*TS-10}, COUNTER_TOP=2*TS-14; // à leur place d'origine
const ISLAND_TOP=cx=>({x:cx*TS+16-3,y:IROWS[0]*TS-6}), ISLAND_END=cx=>({x:cx*TS+16-3,y:(IROWS[IROWS.length-1]+1)*TS-6});
const TREE=()=>({x:inCols(isl(1)+2)*TS+16,y:(ROW0()-2)*TS+30}); // sapin : devant le 2e îlot
function pumpkin(x,y,now,big){
  const s=big?1.8:1.4, w=Math.round(10*s), h=Math.round(8*s);
  R(ctx,x-w/2,y-h,w,h,'#e8731a');R(ctx,x-w/2+2,y-h,2,h,'#c95d10');R(ctx,x+w/2-4,y-h,2,h,'#c95d10');R(ctx,x-1,y-h-3,2,3,'#4a7a2a');
  const glow=daylight(T).k<.6&&(Math.floor(now/700+x)%7)!==0; // allumée le soir
  R(ctx,x-3,y-h+2,2,2,glow?'#ffe066':'#3a1a05');R(ctx,x+1,y-h+2,2,2,glow?'#ffe066':'#3a1a05');R(ctx,x-3,y-3,6,1,glow?'#ffe066':'#3a1a05');
}
function xmasTree(now){ // le sapin animé LPC (ses boules clignotent) et ses cadeaux
  const {x:px,y:py}=TREE(), f=REDUCED_MOTION?0:Math.floor(now/700)%2;
  ctx.fillStyle='rgba(20,12,6,.25)';ctx.beginPath();ctx.ellipse(px,py+4,34,7,0,0,7);ctx.fill();
  tuile(ctx,'xtree',f*96,0,96,128,px-48,py+10-128);tuile(ctx,'presents',32,0,32,32,px-42,py-18);tuile(ctx,'presents',96,32,32,32,px+10,py-16);tuile(ctx,'presents',0,32,32,32,px-14,py-8);
}
function balloon(e,x,y,now,i){const b=Math.sin(now/700+i)*3;ctx.strokeStyle='rgba(60,60,70,.6)';ctx.beginPath();ctx.moveTo(x,y+8+b);ctx.lineTo(x+Math.sin(now/900+i)*2,y+24);ctx.stroke();E(e,x,y+b,16);}
const BALLOONS=[[1.6,2.3],[10.4,2.3],[18.6,7.6],[26.4,7.6],[34.4,6.2],[12.6,11.4]].map(([x,y])=>[x/40,y/20]); // en part du plan
function tombs(){ // agents en panne en ce moment : une tombe chacun (des agents, jamais un collègue)
  const down=chars.filter(c=>c.present!==false&&!c.person&&!c.visitor&&c._st&&c._st.st==='error').slice(0,4);
  down.forEach((c,i)=>{const x=(inCols(isl(0)-4)+.4+i*1.5)*TS, y=(ROWN()+2)*TS+12;E('🪦',x,y,22);
    ctx.fillStyle='#e9e4f2';ctx.font=`bold 6px ${FONT_MONO}`;ctx.textAlign='center';ctx.fillText('RIP '+String(c.name).slice(0,7).toUpperCase(),x,y+17);ctx.textAlign='left';});
}
// décor des fêtes posé avec les meubles (buildFurniture, 40-furniture.js)
function themeFurniture(){
  // profondeur (y) : celle du meuble d'ancrage, décalée comme lui
  const fy=(type,y)=>{const o=furnAt(type);return y+(o?o.dy:0);};
  FURN.push({y:-1,draw:now=>{onF('toilets',banner);garland(now);
    if(themeIs('noel')){E('🎀',.29*W,TS+16,14);E('🎀',.6675*W,TS+16,14);E('🔔',.4325*W,TS+18,12);}
    if(themeIs('nouvel-an'))onF('kitchen_table',()=>{ // boule à facettes : taches de lumière qui tournent sur le sol de la cafétéria
      const cx=6.5*TS, cy=6*TS, cols=['#ff6fb5','#5fd4ff','#ffd23f','#7dff8a'];
      for(let i=0;i<10;i++){const a=now/1400+i*.63, r=40+(i%3)*42;ctx.globalAlpha=.32;R(ctx,cx+Math.cos(a)*r*1.3-4,cy+Math.sin(a)*r*.75-3,8,6,cols[i%4]);}ctx.globalAlpha=1;
    });
  }});
  FURN.push({y:2*TS,draw:()=>{if(!themeIs('halloween'))return; // toiles d'araignée dans les coins des pièces
    onF('fridge',()=>E('🕸️',1.4*TS,2.4*TS,30)); onF('water_cooler',()=>E('🕸️',11.6*TS,2.4*TS,30));
    onF('meeting_table',()=>{E('🕸️',18.4*TS,2.4*TS,30);E('🕸️',26.6*TS,2.4*TS,30);});
    onF('toilets',()=>E('🕸️',34.4*TS,2.4*TS,30)); onF('copier',()=>E('🕸️',38.6*TS,11.4*TS,30));
    E('🕸️',(inCols(isl(0)-4)-.6)*TS,(ROW0()-1.6)*TS,30);}}); // coin de l'open space
  FURN.push({y:fy('counter',2*TS+31),draw:now=>{
    if(themeIs('halloween'))onF('counter',()=>pumpkin(5*TS+4,COUNTER_TOP,now));
    if(themeIs('noel'))onF('counter',()=>{for(const x of [2.6,4.6,6.6])E('🧦',x*TS,2*TS+12,13);});
  }});
  FURN.push({y:(ROW0()-3.4)*TS,draw:()=>{if(themeIs('halloween'))E('🎃',(isl(-1)+.5)*TS,(ROW0()-3.4)*TS,20);}});
  FURN.push({y:fy('meeting_table',3*TS+12),draw:()=>{if(themeIs('halloween'))onF('meeting_table',()=>E('💀',26.3*TS,3*TS+6,16));}});
  FURN.push({y:fy('kitchen_table',6*TS+1),draw:()=>onF('kitchen_table',()=>{const {x,y}=KTABLE;
    if(themeIs('noel')){E('☕',x+12,y+6,11);E('🍪',x+46,y+8,11);}
    if(themeIs('saint-valentin'))E('💐',x+46,y+2,16);
    if(themeIs('nouvel-an'))E('🎂',x+46,y+4,14);
  })});
  FURN.push({y:fy('boss_desk',9*TS+1),draw:now=>onF('boss_desk',()=>{const {x,top}=BOSS_DESK;
    if(themeIs('halloween')){E('🕯️',x+34,top+(Math.floor(now/180)%3?0:1),12);E('🍬',x+92,top+2,11);}
    if(themeIs('noel'))E('🕯️',x+34,top,12);
    if(themeIs('saint-valentin')){E('🍫',x+34,top+2,12);E('💝',x+92,top+1,12);}
    if(themeIs('nouvel-an'))E('🎉',x+92,top+1,12);
  })});
  FURN.push({y:TREE().y-1,draw:now=>{if(themeIs('noel'))xmasTree(now);}});
  FURN.push({y:(ROW0()-1)*TS+28,draw:()=>{if(themeIs('noel'))E('☃️',inCols(isl(0)-4)*TS+16,(ROW0()-1)*TS+12,28);}}); // bonhomme de neige
  FURN.push({y:(ROW0()-3)*TS+28,draw:()=>{if(themeIs('noel'))E('🦌',inCols(isl(-1)+1)*TS+16,(ROW0()-3)*TS+14,24);}});
  FURN.push({y:IROWS[0]*TS-1,draw:now=>{
    ISLANDS.forEach((cx,i)=>{const p=ISLAND_TOP(cx);
      if(themeIs('halloween'))pumpkin(p.x,p.y,now,i%2===0);
      if(themeIs('noel'))E('🎁',p.x,p.y-6,13);
      if(themeIs('saint-valentin'))E('🌹',p.x,p.y-7,14);
      if(themeIs('nouvel-an'))E(['🎊','🥳','🎉'][i%3],p.x,p.y-6,13);
    });
  }});
  FURN.push({y:17*TS,draw:()=>{if(!themeIs('saint-valentin')&&!themeIs('noel'))return;
    ISLANDS.forEach((cx,i)=>{if(i%2)return;const p=ISLAND_END(cx);E(themeIs('noel')?'🍬':'💌',p.x,p.y-4,12);});}});
  FURN.push({y:(ROWN()+2)*TS+20,draw:()=>{if(themeIs('halloween'))tombs();}});
}

// ---------- fenêtres : neige, lune, feux d'artifice ----------
function themeWindow(x,y,w,h,now,i){
  const th=themeNow(); if(!th)return;
  if(th.id==='noel'){
    ctx.fillStyle='rgba(255,255,255,.9)';
    for(let k=0;k<5;k++){const fx=x+((k*7+i*5)%w), fy=y+((now/40+k*13+i*17)%h);ctx.fillRect(Math.floor(fx),Math.floor(fy),1,1);}
    R(ctx,x,y+h-2,w,2,'#f4f8ff');
  }else if(th.id==='nouvel-an'&&night()){
    const p=(now/1600+i*.37)%1, cx=x+4+((i*11)%(w-8)), cy=y+h*.55-p*4, col=['#ffd23f','#ff6fb5','#5fd4ff','#7dff8a'][i%4];
    if(p>.35){const r=(p-.35)*16;ctx.globalAlpha=1-(p-.35)/.65;for(let k=0;k<8;k++){const a=k*Math.PI/4;ctx.fillStyle=col;ctx.fillRect(Math.round(cx+Math.cos(a)*r),Math.round(cy+Math.sin(a)*r*.6),1,1);}ctx.globalAlpha=1;}
    else{ctx.fillStyle='#fff';ctx.fillRect(Math.round(cx),Math.round(y+h-p*h*2),1,2);}
  }else if(th.id==='halloween'&&daylight(T).k<.6&&i===LAYOUT.windows[Math.max(0,LAYOUT.windows.length-2)])E('🌕',x+w-8,y+8,11); // l'avant-dernière fenêtre
}

// ---------- sur les personnages : chapeaux, cœurs ----------
// le haut de la tête : la première ligne dessinée de l'image (une coiffure haute, un dessin d'étage ou un chapeau déjà
// dans le sprite ne sont pas à la même hauteur ; à 14 px pour tous, le bonnet tombait sur le front de certains)
const HEAD_TOP=new WeakMap(); let HEAD_G=null;
function headTop(img,sx,sy){
  let m=HEAD_TOP.get(img); if(!m)HEAD_TOP.set(img,m={});
  const k=sx+','+sy; if(m[k]!=null)return m[k];
  try{
    if(!HEAD_G){const c=document.createElement('canvas');c.width=c.height=64;HEAD_G=c.getContext('2d',{willReadFrequently:true});}
    HEAD_G.clearRect(0,0,64,64);HEAD_G.drawImage(img,sx,sy,64,64,0,0,64,64);
    const d=HEAD_G.getImageData(0,0,64,64).data;
    for(let i=3;i<d.length;i+=4)if(d[i]>40)return m[k]=(i>>2)/64|0;
  }catch(e){}
  return m[k]=14;
}
const HAT_LIFT=2; // le bord du chapeau part du haut des cheveux
// le chapeau du thème, bord en top+2 : sur la tête nue (themeOnChar) ou posé sur la coiffe de l'étage, qui l'appelle
// après s'être dessinée (casque, chapeau mou, calot : sinon il restait dessous, ou n'en dépassait qu'un bout)
function themeHat(g,x,top,dir,seed){
  const th=themeNow(); if(!th)return;
  const side=dir==='left'?-1:dir==='right'?1:0;
  if(th.id==='noel'){
    g.fillStyle='#d32f2f';g.beginPath();g.moveTo(x-7,top+3);g.lineTo(x+7,top+3);g.lineTo(x+9-side*3,top-8);g.closePath();g.fill();
    R(g,x-8,top+2,16,3,'#fafafa');R(g,x+8-side*3,top-10,4,4,'#fafafa');
  }else if(th.id==='nouvel-an'){
    g.fillStyle=[MEP_COLOR,'#e0457b','#2e9e9b'][(seed||0)%3];g.beginPath();g.moveTo(x-5,top+3);g.lineTo(x+5,top+3);g.lineTo(x+side,top-10);g.closePath();g.fill();
    R(g,x-3,top-1,6,1,'#ffd23f');R(g,x-2,top-5,4,1,'#3fb8c9');R(g,x-1+side,top-12,3,3,'#ffd23f');
  }else if(th.id==='halloween'){
    R(g,x-10,top+2,20,2,'#1d1726');g.fillStyle='#1d1726';g.beginPath();g.moveTo(x-6,top+2);g.lineTo(x+6,top+2);g.lineTo(x+3-side*2,top-12);g.closePath();g.fill();
    R(g,x-6,top,12,2,'#7a3fb0');
  }
}
// hatted : il porte une coiffe (wearsHat, 41-people.js), qui posera le chapeau elle-même
function themeOnChar(c,x,top,now,hatted){
  const th=themeNow(); if(!th)return;
  if(th.id==='saint-valentin'){
    if(!c.moving){const k=((now/2200)+c.phase*.37)%1; if(k<.6)E(['💕','❤️','💖'][keySeed(c.key)%3],x+9,top-6-k*30,12,1-k/.6);}
  }else if(!hatted)themeHat(ctx,x,top-HAT_LIFT,c.dir,keySeed(c.key));
}
// enveloppes entre agents : cadeau, bonbon, lettre d'amour, cotillons ; false = enveloppe normale
function themeEnvelope(x,y){
  const th=themeNow(); if(!th)return false;
  E({'noel':'🎁','halloween':'🍬','saint-valentin':'💌','nouvel-an':'🎊'}[th.id],x,y,14);return true;
}

// ---------- par-dessus le plan (après le voile) : vols, flocons, confettis qui tombent, feux d'artifice, éclairs ----------
function burst(x,y,r,col,a){ctx.globalAlpha=Math.max(0,a);for(let k=0;k<12;k++){const an=k*Math.PI/6;R(ctx,x+Math.cos(an)*r-1,y+Math.sin(an)*r-1,2,2,col);}ctx.globalAlpha=1;}
function themeOverlay(now){
  const th=themeNow(); if(!th||REDUCED_MOTION)return;
  if(th.id==='halloween'){
    for(let i=0;i<4;i++){const p=((now/9000)+i*.29)%1; if(p>.6)continue; const k=p/.6;E('🦇',-20+k*(W+40),40+i*55+Math.sin(k*18+i)*14,16);}
    {const p=(now/26000)%1, x=-40+p*(W+80), y=(ROW0()+.5)*TS+Math.sin(p*14)*36;E('👻',x,y,32,.85);} // au-dessus des îlots
    ISLANDS.forEach((cx,i)=>{if(i%2)return;const x=cx*TS+30, y=(ROW0()-1.4)*TS+Math.sin(now/800+cx)*12;
      ctx.strokeStyle='rgba(230,230,240,.7)';ctx.beginPath();ctx.moveTo(x,(ROW0()-2.7)*TS);ctx.lineTo(x,y-6);ctx.stroke();E('🕷️',x,y,13);});
    if(night()){ // brume violette et éclair de temps en temps
      for(let i=0;i<6;i++){const x=((now/90+i*230)%(W+200))-100, y=(ROWN()+1.3)*TS+Math.sin(now/2000+i)*10;
        ctx.fillStyle='rgba(150,110,200,.10)';ctx.beginPath();ctx.ellipse(x,y,110,22,0,0,7);ctx.fill();}
      const ph=now%37000; if(ph<90||(ph>180&&ph<240)){ctx.fillStyle='rgba(235,235,255,.32)';ctx.fillRect(0,0,W,H);}
    }
  }else if(th.id==='noel'){
    for(let i=0;i<18;i++){const k=((now/14000)+spread(i,3))%1;E('❄️',spread(i)*W+Math.sin(now/1500+i)*10,-10+k*(H+20),9,.75);}
    const p=(now/45000)%1; if(p<.5){const x=W+60-p*2*(W+200), y=TS+12+Math.sin(p*20)*4; // le traîneau passe dans le ciel
      E('🦌',x,y,16);E('🦌',x+20,y+1,16);E('🛷',x+46,y+3,18);E('🎅',x+46,y-7,15);}
  }else if(th.id==='nouvel-an'){
    const cols=['#ffd23f','#ff6fb5','#5fd4ff','#7dff8a','#ffffff'];
    for(let i=0;i<60;i++){const k=((now/5200)+spread(i,2))%1;R(ctx,spread(i)*W+Math.sin(now/400+i)*6,k*H,2,3,cols[i%5]);}
    if(night())for(let i=0;i<3;i++){const p=(now/1900+i*.33)%1, n=Math.floor(now/1900+i*.33), x=spread(n*5+i,7)*W, y=(.12+spread(n+i,9)*.35)*H;
      if(p>.3)burst(x,y,(p-.3)*70,cols[(n+i)%4],1-(p-.3)/.7);else R(ctx,x,y+(.3-p)*400,2,5,'#fff');}
    BALLOONS.forEach(([bx,by],i)=>balloon(i===5?'🪩':'🎈',bx*W,by*H,now,i));
  }else if(th.id==='saint-valentin'){
    const p=(now/30000)%1; if(p<.6){const k=p/.6, x=-30+k*(W+60), y=4*TS+Math.sin(k*10)*30; // Cupidon
      E('👼',x,y,20);E('💘',x+18,y+4,14);for(let j=1;j<4;j++)E('💗',x-j*16,y+Math.sin(k*10-j*.6)*6,9,.7-j*.15);}
    BALLOONS.forEach(([bx,by],i)=>balloon('💗',bx*W,by*H,now,i));
    for(let i=0;i<8;i++){const k=((now/9000)+spread(i,4))%1;E('💕',spread(i,8)*W,H+10-k*(H+20),10,.35);}
  }
}
// lumières du thème dans le voile de nuit (citrouilles, sapin)
function themeLights(S){
  if(themeIs('halloween'))for(const cx of ISLANDS)S.push({x:cx*TS+13,y:IROWS[0]*TS-10,r:20,a:.6,c:'rgba(255,150,40,.22)'});
  if(themeIs('noel')){const t=TREE();S.push({x:t.x,y:t.y-38,r:40,a:.7,c:'rgba(255,210,90,.22)'});}
}

// ---------- sélecteur (« Comment lire le plan ») : forcer un thème le temps de la visite ----------
(function(){
  const host=document.querySelector('.legend-help .lh-grid'); if(!host||!host.insertAdjacentHTML)return;
  host.insertAdjacentHTML('afterend','<label class="themesel">Thème du bureau <select id="themesel"><option value="">Selon la date</option><option value="off">Aucun</option>'+
    THEMES.map(x=>`<option value="${x.id}">${x.ico} ${x.label}</option>`).join('')+'</select></label>');
  const s=document.getElementById('themesel'); if(!s)return;
  s.value=THEME_FORCE||'';
  s.addEventListener('change',()=>{THEME_FORCE=s.value||null;});
})();
