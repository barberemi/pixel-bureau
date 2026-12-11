// ---------- plan : toile, sol et murs (cuits une fois dans bg), fenêtres et horloge ----------
const cv=document.getElementById('cv');
let ctx=cv.getContext('2d'); // let : la cuisson des meubles (40-furniture.js) dessine un moment dans une autre toile
const bg=document.createElement('canvas'), g=bg.getContext('2d');
// toile et fond à la taille du plan (cases de 32 px) ; rappelé quand le plan change
function sizeCanvas(){
  cv.width=W;cv.height=H;bg.width=W;bg.height=H;
  document.documentElement.style.setProperty('--plan-ratio',String(W/H)); // proportions du plan (mode TV)
  ctx.imageSmoothingEnabled=false;
}
sizeCanvas();
const R=(c,x,y,w,h,col)=>{c.fillStyle=col;c.fillRect(Math.round(x),Math.round(y),Math.round(w),Math.round(h));};
// tracé d'une bulle ou d'une étiquette aux coins crénelés (3 px, deux marches), comme les cadres pixel de la page :
// remplace roundRect sur le plan (audit UX 3.10) ; à suivre de fill() ou stroke()
function pixRect(c,x,y,w,h){
  const s=3, p=[[x+s,y],[x+w-s,y],[x+w-s,y+1],[x+w-1,y+1],[x+w-1,y+s],[x+w,y+s],[x+w,y+h-s],[x+w-1,y+h-s],[x+w-1,y+h-1],[x+w-s,y+h-1],
    [x+w-s,y+h],[x+s,y+h],[x+s,y+h-1],[x+1,y+h-1],[x+1,y+h-s],[x,y+h-s],[x,y+s],[x+1,y+s],[x+1,y+1],[x+s,y+1]];
  c.beginPath();c.moveTo(p[0][0],p[0][1]);for(let i=1;i<p.length;i++)c.lineTo(p[i][0],p[i][1]);c.closePath();
}
// plaque pixel : fond sombre, liseré du haut à la couleur donnée, encre claire ; renvoie sa largeur (titre d'étage, 68-atelier.js)
function plaque(c,x,y,text,accent){
  c.save();c.font=`bold 12px ${FONT_MONO}`;const w=Math.ceil(c.measureText(text).width)+16, h=20;
  R(c,x+2,y+2,w,h,'rgba(0,0,0,.35)');pixRect(c,x,y,w,h);c.fillStyle='#1c1f26';c.fill();R(c,x+2,y,w-4,2,accent||'#646a78');
  c.fillStyle='#efe9dc';c.textBaseline='middle';c.textAlign='left';c.fillText(text,x+8,y+h/2+1);c.restore();return w;
}
function hash(x,y){let h=x*374761393+y*668265263;h=(h^(h>>13))*1274126177;return ((h^(h>>16))>>>0)/4294967295;}
// sols en tuiles LPC recolorées vers nos teintes (20-decor.js) : la texture de la tuile, la couleur du plan
const FLOOR_TILE={
  carpet:(x,y)=>['tile',0,0,'#cfc8b8',.35],                                        // open space : grands carreaux clairs, presque unis
  wood:(x,y)=>['wood',0,y%2?32:64,'#b98a5c'],                                      // bureau du boss : parquet
  tiles:(x,y)=>['tile',0,(x+y)%2?0:32,(x+y)%2?'#ece6d8':'#d8cfbc'],               // cafétéria : carreaux crème et sable
  wc:(x,y)=>['tile',32,0,(x+y)%2?'#d6e6ee':'#eef5f8'],                            // toilettes : carreaux clairs
  carpetB:(x,y)=>['tile',32,32,'#7c8aa3',.3],                                      // réunion
  server:(x,y)=>['tile',64,32,'#5d6470'],                                          // serveurs : carreaux sombres
  stage:(x,y)=>['tile',96,32,'#7a3540',.3],                                        // plateau TV
};
function drawFloor(c,x,y,f){
  const px=x*TS,py=y*TS, t=FLOOR_TILE[f];
  if(t){const [k,sx,sy,hex,soft]=t(x,y);c.drawImage(recolor(k,sx,sy,hex,soft),px,py);
    if(f==='stage'&&grid[y][x]===0&&(!floorOf[y+1]||floorOf[y+1][x]!=='stage'||DOORS.some(d=>d[0]===x&&d[1]===y+1)))R(c,px,py+TS-3,TS,3,'#4a1822'); // bord avant du plateau
    return;}
  if(f==='mat'){R(c,px,py,TS,TS,'#7a3a2c');R(c,px+3,py+3,TS-6,TS-6,'#9a5236');R(c,px+6,py+6,TS-12,TS-12,'#c9a46a');R(c,px+8,py+8,TS-16,TS-16,'#9a5236');} // paillasson
}
const isFloor=(x,y)=>y>=0&&y<ROWS&&x>=0&&x<COLS&&grid[y][x]===0;
// décor mural : chaque type dessiné à sa place d'origine (ancre, en cases), décalé là où le plan le pose
const WALL_DECOR={
  whiteboard:{anchor:[20,1],draw:g=>{ // tableau blanc de la salle de réunion
    R(g,20*TS+4,TS+4,3*TS-8,22,'#f7f7f4');R(g,20*TS+4,TS+24,3*TS-8,3,'#9aa0aa');
    g.strokeStyle='#d1453b';g.lineWidth=1;g.beginPath();g.moveTo(20*TS+14,TS+18);g.lineTo(20*TS+40,TS+10);g.lineTo(20*TS+60,TS+16);g.stroke();
    g.strokeStyle='#2f6fd6';g.beginPath();g.moveTo(21*TS+30,TS+9);g.lineTo(22*TS+4,TS+20);g.lineTo(22*TS+20,TS+12);g.stroke();
  }},
  mirror:{anchor:[38,1],draw:g=>{R(g,38*TS+6,TS+6,20,18,'#cfe6f2');R(g,38*TS+8,TS+8,4,14,'#f2fafd');}}, // miroir des toilettes
  sign:{anchor:[21,5],draw:(g,p)=>{ // panneau sur un mur vu du couloir : l'enseigne de l'équipe (réglage enseigne), sinon celle du plan
    const d={...p,...(CFG.enseigne||{})}, x0=21*TS-8, y0=5*TS+10, w=(p.w||3)*TS+16;
    R(g,x0,y0,w,16,d.bg||'#0b2a4a');R(g,x0,y0,w,2,d.accent||'#0172f0');
    g.fillStyle='#ffffff';g.font=`bold 12px ${FONT_MONO}`;g.textAlign='center';g.fillText(d.text||'',x0+w/2,y0+13);g.textAlign='left';
  }},
};
// murs : chapeau sombre bordé de bois (bordure LPC par quarts de tuile, selon les voisins), faces en lambris, appliques
const isWallAt=(x,y)=>y<0||y>=ROWS||x<0||x>=COLS||grid[y][x]===1;
const wallFront=(x,y)=>y>0&&y<ROWS-1&&grid[y][x]===1&&isFloor(x,y+1);
function wallCap(c,x,y){
  const px=x*TS, py=y*TS;R(c,px,py,TS,TS,'#2b2420');
  for(const [qx,qy] of [[0,0],[1,0],[0,1],[1,1]]){
    const col=!isWallAt(x+(qx?1:-1),y)?(qx?2:0):1, row=!isWallAt(x,y+(qy?1:-1))?(qy?2:0):1;
    if(col===1&&row===1)continue; // milieu de la bordure : vide
    tuile(c,'border',32+col*32+qx*16,row*32+qy*16,16,16,px+qx*16,py+qy*16);
  }
}
// tapis rouge LPC sous chaque îlot
function islandRugs(c){for(const cx of ISLANDS)rug(c,288,96,(cx-1.5)*TS,(IROWS[0]-1)*TS+16,4*TS,(IROWS.length+1)*TS,'#9a3a30');}
let SCONCES=[], SCONCE_CV=null; // appliques murales : leur lumière chaude (42-light.js)
function buildBg(){
  SCONCES=[];SCONCE_CV=null;
  R(g,0,0,W,H,'#16191d');
  for(let y=0;y<ROWS;y++)for(let x=0;x<COLS;x++)if(floorOf[y][x])drawFloor(g,x,y,floorOf[y][x]);
  islandRugs(g);
  // ombres portées sur le sol : sous les murs vus de face, à droite des cloisons
  for(let y=1;y<ROWS;y++)for(let x=0;x<COLS;x++){if(!isFloor(x,y))continue;
    if(grid[y-1][x]===1)for(let i=0;i<6;i++)R(g,x*TS,y*TS+i,TS,1,`rgba(10,8,6,${(.32-i*.05).toFixed(2)})`);
    if(grid[y][x-1]===1&&!isFloor(x-1,y+1)&&!GLASS.has((x-1)+','+y))for(let i=0;i<4;i++)R(g,x*TS+i,y*TS,1,TS,`rgba(10,8,6,${(.22-i*.05).toFixed(2)})`);}
  for(let y=0;y<ROWS;y++)for(let x=0;x<COLS;x++){
    if(grid[y][x]===0)continue;
    const px=x*TS, py=y*TS, glass=GLASS.has(x+','+y);
    if(wallFront(x,y)||(y===1&&isFloor(x,2))){ // mur vu de face : lambris (ou vitre), liseré de bordure en haut
      if(glass){R(g,px,py,TS,TS,'#2a1c14');R(g,px+2,py+4,TS-4,22,'#8fc4cf');R(g,px+4+((x*7)%14),py+5,3,20,'#cbe9ee');R(g,px+TS/2-1,py+4,2,22,'#2a1c14');R(g,px,py+28,TS,4,'#24170f');}
      else{tuile(g,'panel',(x%3)*32,32,32,32,px,py);
        if(x%5===2&&!GLASS.has((x-1)+','+y)&&!GLASS.has((x+1)+','+y)){tuile(g,'walllight',0,0,32,22,px,py-10);SCONCES.push([px+16,py+10]);}}
      R(g,px,py,TS,3,'#6b4a2e');R(g,px,py+3,TS,1,'#3a2618');
    }else if(glass){ // cloison vitrée vue de dessus : chaque moitié de la case prend le sol de son côté
      const l=isFloor(x-1,y)?floorOf[y][x-1]:null, rr=isFloor(x+1,y)?floorOf[y][x+1]:null;
      if(rr||l)drawFloor(g,x,y,rr||l);if(l&&rr){g.save();g.beginPath();g.rect(px,py,TS/2,TS);g.clip();drawFloor(g,x,y,l);g.restore();}
      if(rr)for(let i=0;i<4;i++)R(g,px+24+i,py,1,TS,`rgba(10,8,6,${(.22-i*.05).toFixed(2)})`);
      R(g,px+8,py,16,TS,'#5e7f86');R(g,px+12,py,8,TS,'#8fc4cf');R(g,px+14,py+((y*5)%16),2,10,'#cbe9ee');}
    else wallCap(g,x,y);
  }
  // seuils : aucun sur le bord du plan (sortie) ; en bas de la case dans un mur horizontal (murs à gauche et à droite), en haut sinon
  for(const [x,y] of DOORS){if(x===0||y===0||x===COLS-1||y===ROWS-1)continue;const inH=grid[y][x-1]===1&&grid[y][x+1]===1;
    R(g,x*TS+2,y*TS+(inH?26:2),TS-4,4,'#c9a46a');R(g,x*TS+2,y*TS+(inH?29:5),TS-4,1,'#8a6a36');}
  // décor mural et noms des pièces : posés par le plan (LAYOUT.wall, LAYOUT.labels)
  for(const d of LAYOUT.wall||[]){const t=WALL_DECOR[d.type]; if(!t)continue;
    g.save();g.translate((d.at[0]-t.anchor[0])*TS,(d.at[1]-t.anchor[1])*TS);t.draw(g,d);g.restore();}
  g.font=`bold 12px ${FONT_MONO}`;g.textAlign='center'; // 12 px, encre à 50 % : 9,4 px affichés à 1440 px (audit UX 2.2, 2.3)
  for(const l of LAYOUT.labels||[]){g.fillStyle=l.color||'rgba(0,0,0,.5)';g.fillText(l.text,l.at[0]*TS,l.at[1]*TS);}
  g.textAlign='left';
}
function drawWindows(t,now){
  const s=skyColor(t); // 42-light.js : hauteur du soleil au bureau
  for(const x of LAYOUT.windows||[]){
    R(ctx,x*TS+4,TS+4,TS*1.5,20,'#e7e1d3');
    R(ctx,x*TS+6,TS+6,TS*1.5-4,16,s);
    drawStars(x*TS+6,TS+6,TS*1.5-4,16,now||0);
    themeWindow(x*TS+6,TS+6,TS*1.5-4,16,now||0,x); // 46-themes.js : neige, feux d'artifice
    R(ctx,x*TS+4+TS*.75,TS+4,2,20,'#e7e1d3');
  }
  // horloge murale (LAYOUT.clock)
  if(!LAYOUT.clock)return;
  const cx=LAYOUT.clock[0]*TS, cy=LAYOUT.clock[1]*TS+18;
  ctx.fillStyle='#f7f5ef';ctx.beginPath();ctx.arc(cx,cy,10,0,7);ctx.fill();ctx.strokeStyle='#3a3530';ctx.lineWidth=2;ctx.stroke();
  const parts=dtf('en-GB',{hour:'numeric',minute:'numeric',hour12:false}).formatToParts(new Date(t));
  const hh=+parts.find(p=>p.type==='hour').value, mm=+parts.find(p=>p.type==='minute').value;
  const ha=((hh%12)+mm/60)/12*Math.PI*2-Math.PI/2, ma=mm/60*Math.PI*2-Math.PI/2;
  ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+Math.cos(ha)*5,cy+Math.sin(ha)*5);ctx.stroke();
  ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(cx,cy);ctx.lineTo(cx+Math.cos(ma)*8,cy+Math.sin(ma)*8);ctx.stroke();
}

