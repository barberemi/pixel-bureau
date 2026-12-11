// ---------- mobilier (trié en profondeur avec les avatars) ----------
// fixed : meuble immobile, cuit une fois par bakeFurniture() ; sinon redessiné à chaque image (écrans, voyants, données)
function deskOwner(x,y){return chars.find(c=>c.seat&&c.seat[0]===x&&c.seat[1]===y&&!(c.boss&&c.atBoss));}
function lampColor(c){if(!c||!c._st)return '#5a5a5a';return ST_COLOR[c._st.st]||'#5a5a5a';}
// piles de rôle, sur un caisson côté allée (la table est partagée avec le collègue d'en face) : feuilles blanches de la
// facilitatrice (tickets créés par l'équipe depuis le dernier daily), dossiers jaunes du testeur (tickets du sprint en test) ;
// PILE_SHOWN éléments dessinés au plus, le nombre exact en pastille. PILE_HITS : zones survolables de l'image en cours (80-input.js)
const PILE_SHOWN=6;
let PILE_HITS=[];
function roleItems(o){
  if(o.roleKind==='sm')return {kind:'doc',list:teamCreated(lastDaily(T),T)};
  if(o.roleKind==='qa')return {kind:'folder',list:sprintTickets().filter(k=>k.cat==='test')};
  return null;
}
function rolePile(o,side,sx,r){
  const p=o&&roleItems(o); if(!p||!p.list.length)return;
  const n=p.list.length, cw=11, x=side==='L'?sx*TS-10:sx*TS+31, y=r*TS+29; // bas du caisson aligné sur le bas du siège
  R(ctx,x+1,y,cw,2,'rgba(0,0,0,.18)');R(ctx,x,y-12,cw,12,'#8a8f9c');R(ctx,x,y-12,cw,1,'#a5aab6');R(ctx,x+1,y-6,cw-2,1,'#6a6f7c');
  R(ctx,x+4,y-10,3,1,'#cfd3da');R(ctx,x+4,y-4,3,1,'#cfd3da');
  const m=Math.min(n,PILE_SHOWN), [hi,lo]=p.kind==='doc'?['#fbf8ef','#a39c8a']:['#e2b65a','#9c7a33'];
  for(let i=0;i<m;i++){const dx=i%2?1:-1, yy=y-15-i*3;R(ctx,x+dx,yy,cw,1,hi);R(ctx,x+dx,yy+1,cw,1,lo);
    if(p.kind==='folder')R(ctx,x+dx+(i%2?6:2),yy-1,3,1,hi);}
  const top=y-15-(m-1)*3, t=String(n);
  ctx.font=`bold 8px ${FONT_MONO}`;const bw=Math.ceil(ctx.measureText(t).width)+4, bx=x+cw-bw+3, by=top-10;
  R(ctx,bx,by,bw,9,'#25221d');ctx.fillStyle='#fffdf8';ctx.textBaseline='middle';ctx.textAlign='center';ctx.fillText(t,bx+bw/2,by+5);
  ctx.textAlign='left';ctx.textBaseline='alphabetic';
  PILE_HITS.push({x:x-2,y:by,w:cw+5,h:y-by+1,kind:p.kind,o,list:p.list});
}
function pileOf(c){
  const t=c&&c.team&&c.team.tickets;
  return t?t.filter(x=>x.cat!=='done').sort((a,b)=>TORDER.indexOf(b.cat)-TORDER.indexOf(a.cat)).slice(-5):[];
}
const FURN=[];
// catalogue : un type de meuble = ses éléments, dessinés à leur place d'origine (ancre, en cases) et l'emprise qu'il bloque ;
// le plan (LAYOUT.furniture) pose chaque meuble ailleurs : ses éléments sont décalés d'autant (o = décalage en cases et en pixels)
const FURN_TYPES={}, FURN_AT={};
function furnType(id,anchor,foot){const t={anchor,foot,items:[]};FURN_TYPES[id]=t;return t.items;}
const furnAt=id=>(FURN_AT[id]||[])[0]||null;
// bureau du boss : gros fauteuil de direction (20-decor.js), bureau LPC posé 8 px plus bas que l'ancien (le buste dépasse)
const BOSS_DY=8, BOSS_SCREEN_DY=6; // l'écran, posé sur le plateau : 6 px de plus
{const F=furnType('boss_desk',[21,8],[]);
F.push({y:8*TS+1.5,fixed:true,draw:()=>bossChair(ctx,22*TS+16,8*TS-16)});
F.push({y:9*TS-.5,fixed:true,draw:()=>tuile(ctx,'desk',96,12,96,39,21*TS+2,9*TS-24+BOSS_DY)});
F.push({
  y:9*TS,draw:(now)=>{
    const x0=21*TS-2,top=9*TS-20+BOSS_DY, sx=x0+7, sy=top-11+BOSS_SCREEN_DY;
    R(ctx,x0,top+30,3*TS+4,3,'rgba(0,0,0,.2)');
    // l'écran sur son pied : cadre, pied, socle
    R(ctx,sx+5,sy+12,6,4,'#1e2026');R(ctx,sx+2,sy+15,12,3,'#2a2c32');R(ctx,sx+2,sy+15,12,1,'#4a4d56');R(ctx,sx-2,sy-2,20,14,'#1e2026');R(ctx,sx-1,sy-1,18,1,'#4a4d56');
    {const b=chars.find(c=>c.boss);if(!supportScreen(sx,sy,now))drawScreen(sx,sy,16,10,b?screenState(b):'off',now,97);drawBossPostit(x0+26,top+4);} // 68-combles.js : l'indice des Combles // ses pages Kronn : écran mural de la salle de réunion (#61) ; en alerte : la console Support (48-support.js, #62)
    R(ctx,x0+12,top+1,5,3,'#2c2f38');
    R(ctx,x0+44,top+4,15,5,'#e6e6e6');
    R(ctx,x0+76,top+2,6,7,'#fbfbf6');
    R(ctx,x0+77,top+4,4,2,'#d1453b');
    ctx.fillStyle='#f3e6d2';
    ctx.font=`bold 8px ${FONT_MONO}`;
    ctx.textAlign='center';
    ctx.fillText("WORLD'S BEST BOSS",22*TS+16,top+27);
    ctx.textAlign='left';
  }
});
}
// table de réunion : longue table LPC, feuilles et portable posés dessus
{const F=furnType('meeting_table',[19,3],[[0,0],[1,0],[2,0],[3,0],[4,0],[5,0],[6,0]]);
F.push({y:3*TS-.5,fixed:true,draw:()=>{const x0=19*TS,y0=3*TS-12;
  tuile(ctx,'tabler',8,22,16,42,x0,y0);for(let i=0;i<6;i++)tuile(ctx,'tabler',24,22,32,42,x0+16+i*32,y0);tuile(ctx,'tabler',72,22,16,42,x0+208,y0);}});
F.push({
  y:3*TS,fixed:true,draw:()=>{
    const x0=19*TS+2,y0=3*TS-6;
    R(ctx,x0,y0+30,7*TS-4,4,'rgba(0,0,0,.2)');
  for(let i=0;i<6;i++)R(ctx,x0+14+i*34,y0+9,12,8,'#f4f1e8');R(ctx,x0+100,y0+10,16,8,'#2c2f38');}});
}
// baies serveurs : contour sombre, lumière du haut, porte vitrée fumée, voyants qui clignotent, câbles vers la goulotte
{const F=furnType('server_rack',[13,2],[[0,0]]);
F.push({y:2*TS+20,draw:(now,o)=>{const x=13+o.tx, px=13*TS+2, py=TS+10; // x : colonne réelle (clignotement propre à chaque baie)
  R(ctx,px-1,py-1,30,54,'#0f1115');R(ctx,px,py,28,52,'#2b2f37');R(ctx,px,py,28,3,'#4d5360');R(ctx,px,py+3,1,46,'#3c414c');R(ctx,px+26,py+3,2,46,'#1e2128');
  R(ctx,px+3,py+5,21,42,'#15181d');
  for(let i=0;i<5;i++){const uy=py+7+i*8;
    R(ctx,px+4,uy,19,6,'#252a32');R(ctx,px+4,uy,19,1,'#3a404b');
    const on=hash(x+i,Math.floor(now/(300+i*70)))>.35;
    R(ctx,px+6,uy+2,2,2,on?'#5ff08a':'#1e4a2a');R(ctx,px+9,uy+2,2,2,hash(i,x+Math.floor(now/450))>.6?'#f0b03a':'#4a3a12');
    for(let k=0;k<4;k++)R(ctx,px+14+k*2,uy+2,1,3,'#1a1d23');}
  ctx.fillStyle='rgba(170,210,255,.07)';ctx.beginPath();ctx.moveTo(px+5,py+5);ctx.lineTo(px+11,py+5);ctx.lineTo(px+5,py+30);ctx.fill(); // reflet
  R(ctx,px+24,py+20,1,9,'#9aa1ad');                                                           // poignée
  R(ctx,px+1,py+47,26,4,'#1a1d23');R(ctx,px+2,py+51,4,2,'#0b0c0f');R(ctx,px+22,py+51,4,2,'#0b0c0f');
  R(ctx,px+9,py+51,2,6,'#2f6fd6');R(ctx,px+13,py+51,2,5,'#e0b030');R(ctx,px+17,py+51,2,4,'#3aa860');}});
}
// cafétéria : comptoir et ses placards, machine à café et évier LPC, frigo, table, canapé, fontaine
{const F=furnType('counter',[2,2],[[0,0],[1,0],[2,0],[3,0],[4,0],[5,0]]);
F.push({y:2*TS+29.5,fixed:true,draw:()=>{const x0=2*TS,y0=2*TS-14-8;
  tuile(ctx,'countertop',64,140,16,20,x0,y0);for(let i=0;i<5;i++)tuile(ctx,'countertop',96,140,32,20,x0+16+i*32,y0);tuile(ctx,'countertop',176,140,16,20,x0+176,y0);
  const fy0=y0+20;R(ctx,x0,fy0,192,26,'#2a1a10');R(ctx,x0+1,fy0,190,25,'#5e3a22');                        // façade de placards
  for(let i=0;i<6;i++){const dx=x0+3+i*31.5;R(ctx,dx,fy0+3,29,19,'#3e2616');R(ctx,dx+1,fy0+3,27,18,'#7a4b2c');R(ctx,dx+1,fy0+3,27,1,'#93603a');R(ctx,dx+3,fy0+6,23,12,'#6b4026');
    R(ctx,i%2?dx+4:dx+23,fy0+10,2,5,'#c9a46a');}
  R(ctx,x0,fy0+24,192,2,'#1a100a');}});
F.push({y:2*TS+29.8,fixed:true,draw:()=>{const top=2*TS-14;tuile(ctx,'coffee',8,2,15,29,3*TS+9,top-27);tuile(ctx,'sink',3,7,29,20,6*TS+1,top-13);}});
F.push({
  y:2*TS+30,draw:(now)=>{
    const top=2*TS-14, cm=3*TS+6;
  if(chars.some(c=>c.present&&c._st&&c._st.st==='coffee'))for(let i=0;i<3;i++){ // la vapeur du café
    const k=((now/900)+i/3)%1;
    ctx.fillStyle=`rgba(255,255,255,${.6*(1-k)})`;
    ctx.fillRect(cm+10+Math.sin(k*8)*2,top-10-k*16,2,3);
  }
  R(ctx,5*TS+6,top-8,8,10,'#e6dfc9');R(ctx,5*TS+8,top-11,4,3,'#2e9e5b');}});
}
{const F=furnType('fridge',[1,2],[[0,0]]);
F.push({y:2*TS+30,fixed:true,draw:()=>tuile(ctx,'fridge',32,0,32,64,TS,TS-2)});
}
{const F=furnType('kitchen_table',[4,6],[[0,0],[1,0]]);
F.push({y:6*TS,fixed:true,draw:()=>{tuile(ctx,'tableo',8,35,48,25,4*TS+8,6*TS-12);R(ctx,4*TS+28,6*TS-8,8,6,'#d1453b');R(ctx,4*TS+28,6*TS-8,8,1,'#e8705f');}});
}
// canapé : dossier, puis rebord de l'assise par-dessus les personnes assises (pieds cachés), lampadaire
{const F=furnType('sofa',[8,10],[]);
F.push({y:10*TS-6,fixed:true,draw:()=>tuile(ctx,'sofa',161,17,95,38,8*TS+4,10*TS-6)});
F.push({y:10*TS+31,fixed:true,draw:()=>tuile(ctx,'sofa',161,44,95,11,8*TS+4,10*TS+21)});
F.push({y:10*TS+31,fixed:true,draw:()=>tuile(ctx,'lamp',0,0,32,64,11*TS+10,10*TS+30-60)});
}
{const F=furnType('water_cooler',[11,7],[[0,0]]);
F.push({y:7*TS+28,fixed:true,draw:()=>tuile(ctx,'cooler',32,0,32,64,11*TS,7*TS+30-64)});
}
// copieur près de l'entrée
{const F=furnType('copier',[38,9],[[0,0]]);
F.push({y:9*TS+28,fixed:true,draw:()=>tuile(ctx,'copier',24,16,40,48,38*TS-4,9*TS+30-48)});
}
// toilettes : cuvettes, cabines en bois (porte fermée si occupée), voyants, lavabo LPC, rouleau
{const F=furnType('toilets',[34,2],[[4,0]]);
F.push({y:2*TS-2,fixed:true,draw:()=>{for(const sx of [34,35,36,37]){const px=sx*TS+16,py=2*TS;
    R(ctx,px-7,py-17,14,9,'#4a5560');R(ctx,px-6,py-16,12,7,'#eef2f4');R(ctx,px-6,py-16,12,1,'#ffffff');R(ctx,px-1,py-15,2,1,'#9aa5ad');
    ctx.fillStyle='#4a5560';ctx.beginPath();ctx.ellipse(px,py+1,8,9,0,0,7);ctx.fill();ctx.fillStyle='#ffffff';ctx.beginPath();ctx.ellipse(px,py+1,7,8,0,0,7);ctx.fill();
    ctx.fillStyle='#cfd8de';ctx.beginPath();ctx.ellipse(px,py+2,4,5,0,0,7);ctx.fill();}}});
F.push({y:2*TS+31,draw:(now,o)=>{
  for(const sx of [34,35,36,37]){const px=sx*TS, py=2*TS, occ=chars.find(c=>c.present&&c.spotKey&&c.spotKey.startsWith('wc:')&&c.tile&&c.tile[0]===sx+o.tx&&c.tile[1]===2+o.ty&&!c.moving);
    R(ctx,px-1,py-22,4,54,'#2a1a10');R(ctx,px,py-22,2,54,'#7a5638');R(ctx,px,py-22,1,54,'#93603a');
    if(occ){R(ctx,px+2,py+11,28,22,'#2a1a10');R(ctx,px+3,py+12,26,20,'#8a5a36');R(ctx,px+5,py+14,22,16,'#7a4b2c');R(ctx,px+24,py+20,2,3,'#c9a46a');}
    else{R(ctx,px+2,py+11,6,22,'#2a1a10');R(ctx,px+3,py+12,4,20,'#8a5a36');}
    R(ctx,px+13,py-27,6,5,'#1a1a1a');R(ctx,px+14,py-26,4,3,occ?'#ff4b4b':'#5ff08a');}
  R(ctx,38*TS-1,2*TS-22,4,54,'#2a1a10');R(ctx,38*TS,2*TS-22,2,54,'#7a5638');
  tuile(ctx,'pedsink',5,6,22,26,38*TS+6,2*TS-18);
  R(ctx,33*TS+10,2*TS+20,8,8,'#4a5560');R(ctx,33*TS+11,2*TS+21,6,6,'#f4f4f0');R(ctx,33*TS+13,2*TS+23,2,2,'#b0b6bc');}});
}
// plateau TV : deux projecteurs sur pied et la caméra
{const F=furnType('studio',[28,4],[]);
for(const [cx,dir] of [[28*TS+8,1],[32*TS-8,-1]])F.push({y:4*TS+30,fixed:true,draw:()=>{const b=4*TS+30;
  R(ctx,cx-5,b-2,11,2,'#1a1a1e');R(ctx,cx,b-26,1,24,'#2a2a2e');R(ctx,cx-5,b-34,11,9,'#1a1a1e');R(ctx,cx-4,b-33,9,7,'#2f2f36');R(ctx,cx+dir*4-1,b-32,2,5,'#fff2b0');
  const g0=ctx.createRadialGradient(cx+dir*30,b-50,4,cx+dir*30,b-50,40);g0.addColorStop(0,'rgba(255,240,190,.28)');g0.addColorStop(1,'rgba(255,240,190,0)');
  ctx.save();ctx.globalCompositeOperation='lighter';ctx.fillStyle=g0;ctx.fillRect(cx+dir*30-40,b-90,80,80);ctx.restore();}});
F.push({y:4*TS+31,fixed:true,draw:()=>{const cx=30*TS,b=4*TS+30;R(ctx,cx-6,b-12,1,12,'#2a2a2e');R(ctx,cx+5,b-12,1,12,'#2a2a2e');
  R(ctx,cx-6,b-22,13,10,'#1a1a1e');R(ctx,cx-5,b-21,11,3,'#3a3a42');R(ctx,cx-2,b-26,5,4,'#2a2a30');R(ctx,cx+3,b-20,2,2,'#ff4b4b');}});
}
// grande plante en pot ; banquette d'attente et son lampadaire
{const F=furnType('tall_plant',[26,10],[]);F.push({y:10*TS+28.5,fixed:true,draw:()=>tuile(ctx,'planter',64,0,32,92,26*TS,10*TS+30-92)});}
{const F=furnType('bench',[33,18],[]);
F.push({y:18*TS+30,fixed:true,draw:()=>tuile(ctx,'sofa',161,65,95,32,33*TS+16,18*TS)});
F.push({y:18*TS+30,fixed:true,draw:()=>tuile(ctx,'lamp',0,0,32,64,36*TS+20,18*TS+30-62)});}
function tapeBand(x1,y1,x2,y2,w){ // ruban de chantier jaune et noir
  const L=Math.hypot(x2-x1,y2-y1),a=Math.atan2(y2-y1,x2-x1);ctx.save();ctx.translate(x1,y1);ctx.rotate(a);
  ctx.fillStyle='#f2c314';
  ctx.fillRect(0,-w/2,L,w);
  ctx.fillStyle='#1a1a1a';
  for(let i=0;i<L;i+=10){
    ctx.beginPath();
    ctx.moveTo(i,-w/2);
    ctx.lineTo(i+5,-w/2);
    ctx.lineTo(i+1,w/2);
    ctx.lineTo(i-4,w/2);
    ctx.fill();
  }
  ctx.fillStyle='rgba(0,0,0,.25)';ctx.fillRect(0,w/2,L,1);ctx.restore();
}
{const F=furnType('stage_closure',[28,2],[]);
F.push({y:5*TS+30,draw:()=>{
  if(!stageClosed(T))return;
  R(ctx,28*TS,2*TS,4*TS,3*TS,'rgba(8,10,18,.62)'); // lumière éteinte
  const dx=29*TS, dy=5*TS; // les deux cases de la porte
  tapeBand(dx-10,dy+2,dx+2*TS+10,dy+TS-4,6);tapeBand(dx-10,dy+TS-4,dx+2*TS+10,dy+2,6);
  // panneau
  const px=27*TS+4, py=5*TS+4;R(ctx,px,py,TS+6,20,'#f2c314');R(ctx,px+1,py+1,TS+4,18,'#1a1a1a');
  ctx.fillStyle='#f2c314';
  ctx.font=`bold 7px ${FONT_MONO}`;
  ctx.textAlign='center';
  ctx.fillText('FERMÉ',px+TS/2+3,py+9);
  ctx.font=`bold 5px ${FONT_MONO}`;
  ctx.fillText('PAS DE MEP',px+TS/2+3,py+16);
  ctx.textAlign='left';
}});
}
const TV_SCREEN={y:-1,draw:(now)=>{ // écran du plateau TV, au mur du fond
  const {x,y,w,h}=TVR, sg=stageAt(T);
  R(ctx,x-2,y-2,w+4,h+4,'#111216');R(ctx,x,y,w,h,'#0e1b30');
  if(stageClosed(T)){
    ctx.font=`bold 12px ${FONT_MONO}`;
    ctx.fillStyle='#5a6478';
    ctx.textAlign='center';
    ctx.fillText('PLATEAU FERMÉ',x+w/2,y+14);
    ctx.fillStyle='#f2c314';
    ctx.fillText('REPRISE LUNDI',x+w/2,y+30);
    ctx.textAlign='left';
    return;
  }
  ctx.font=`bold 12px ${FONT_MONO}`; // 12 px : 9,4 px affichés à 1440 px (audit UX 2.3), d'où l'écran d'au moins 140 × 36
  const liveNow=sg&&sg.phase!=='done';
  if(liveNow&&Math.floor(now/600)%2){ctx.fillStyle='#ff4b4b';ctx.beginPath();ctx.arc(x+8,y+9,3,0,7);ctx.fill();}
  ctx.fillStyle=liveNow?'#ff8a8a':'#9fb7d9';ctx.fillText(liveNow?'EN DIRECT':'MISES EN PROD',x+15,y+14);
  const items=mepsAt(T).slice().reverse().map(z=>z.m.tag+' '+(z.m.ticket||'')+' '+(z.phase==='done'?'en prod ✓':z.phase==='failed'?'échec ✗':MEP_TXT[z.phase]));
  const txt=items.length?items.join('   ·   ')+'   ·   ':"Aucune mise en prod aujourd'hui   ·   ";
  ctx.save();ctx.beginPath();ctx.rect(x+3,y+19,w-6,15);ctx.clip();
  ctx.fillStyle='#ffffff';const tw=ctx.measureText(txt).width, off=(now/25)%tw;
  for(let k=-1;k<3;k++)ctx.fillText(txt,x+3-off+k*tw,y+31);
  ctx.restore();
}};
// enveloppe de paie posée sur le bureau du boss -> fiche de paie
const PAY_ENVELOPE={
  y:9*TS+31,fixed:true,draw:()=>{
    const {x,y,w,h}=PAYR;
    R(ctx,x,y,w,h,'#e9dcb8');
    ctx.strokeStyle='#8a6d2e';
    ctx.lineWidth=1;
    ctx.strokeRect(x+.5,y+.5,w-1,h-1);
  ctx.beginPath();
  ctx.moveTo(x+.5,y+.5);
  ctx.lineTo(x+w/2,y+h/2);
  ctx.lineTo(x+w-.5,y+.5);
  ctx.stroke();
  ctx.fillStyle='#2e9e5b';
  ctx.font=`bold 7px ${FONT_MONO}`;
  ctx.fillText('$',x+w-6,y+h-1);
  }
  };
// employé du sprint : cadre sur le mur bas de la cafétéria ; en 12 px (audit UX 2.3), « DU SPRINT » ne tient plus : le portrait,
// « EMPLOYÉ » et ses points, dans un cadre d'au moins 88 × 30
const EMP_FRAME={y:-1,draw:()=>{
  const b=bestEmployee()[0]; if(!b||!b.pts)return;
  const c=empChar(b); if(!c)return; const {x,y,w,h}=EMPR;
  R(ctx,x,y,w,h,'#c9a227');R(ctx,x+2,y+2,w-4,h-4,'#f3e6c2');
  const img=spriteOf(c); if(ready(img))ctx.drawImage(img,2*64+16+(c.sprite==='boss_sax'?5:0),4*64+(c.sprite==='boss_sax'?2:10),32,32,x+3,y+4,22,22);
  ctx.fillStyle='#7a5a10';
  ctx.font=`bold 12px ${FONT_MONO}`;
  ctx.fillText('EMPLOYÉ',x+28,y+13);
  ctx.fillText(Math.round(b.pts)+' PTS',x+28,y+26);
}};
// mur Kanban à droite du bureau du boss
function kanbanCols(){
  const all=TEAM?[...TEAM.people.flatMap(p=>p.tickets.map(x=>({...x,owner:p.name,pid:p.id}))),...(TEAM.unassigned||[]).map(x=>({...x,owner:null}))]:[];
  return ['todo','doing','review','test','deploy','done'].map(k=>({k,list:all.filter(x=>x.cat===k).sort(kbRank)}));
}
const KANBAN_WALL={y:-1,draw:()=>{
  const {x,y,w,h}=KANR;
  R(ctx,x,y,w,h,'#7a5a43');R(ctx,x+2,y+2,w-4,h-4,'#f7f7f4');
  const cols=kanbanCols(), cw=(w-4)/6;
  ctx.font=`bold 5px ${FONT_MONO}`;ctx.textAlign='center';
  cols.forEach((c,i)=>{
    const cx=x+2+i*cw; R(ctx,cx+1,y+3,cw-2,3,TCAT[c.k].c);
    const max=12; c.list.slice(0,max).forEach((t,j)=>{const col=j%3,row=Math.floor(j/3);R(ctx,cx+2+col*6,y+9+row*5,5,4,TCAT[c.k].c);});
    ctx.fillStyle='#4a4038';ctx.fillText(String(c.list.length),cx+cw/2,y+h-4);
  });
  ctx.textAlign='left';
}};
// texte raccourci avec « … » pour tenir dans max pixels (police courante du contexte)
function fitText(t,max){
  if(ctx.measureText(t).width<=max)return t;
  while(t.length>1&&ctx.measureText(t+'…').width>max)t=t.slice(0,-1);
  return t+'…';
}
// prochains crons en post-it (#60) : au fond de la salle Serveurs, entre les deux premières baies (à droite de la baie
// seule s'il n'y en a qu'une) ; un post-it par cron (les 3 prochains, hors crons horaires), couleur de l'agent, l'heure
// dessus. Quand le cron a tourné, son post-it tombe (rien d'animé avec les animations réduites). Survol ou clic :
// la liste en clair (infobulle, fiche « planning »).
function cronNoteRect(){
  const l=(FURN_AT.server_rack||[]).map(o=>13*TS+2+o.dx).sort((a,b)=>a-b), o=(FURN_AT.server_rack||[])[0];if(!o)return null;
  const x=l[0]+28, w=l.length>1&&l[1]-x>=24?l[1]-x:36; // baie de 28 px : les 36 px entre les deux
  return {x,y:TS+12+o.dy,w,h:14};
}
function cronNotesTip(){const n=nextCrons();return n.length?'Prochains crons : '+n.map(p=>hm(p.t)+' '+(p.who?p.who.name:clean(String(p.c.name)))).join(' · '):"Plus de cron prévu aujourd'hui (hors crons horaires)";}
const nextCrons=()=>planningToday().filter(p=>p.t>=T&&!p.hourly).slice(0,3);
function noteColor(c){const r=c&&(RECIPES[c.sprite]||RECIPES[c.key]);return r&&r.shirt||['#e8c33a','#5aa6e0','#e3604f','#7cc46a'][Math.floor(hash(String(c&&c.key).length,7)*4)];}
let NOTES_UP=[], NOTES_FALL=[];
function drawNote(x,y,p){
  const col=noteColor(p.who), [r,g2,b]=[1,3,5].map(i=>parseInt(col.slice(i,i+2),16)||0), light=r*.3+g2*.59+b*.11>140;
  R(ctx,x+1,y+1,11,11,'rgba(0,0,0,.25)');R(ctx,x,y,11,11,col);R(ctx,x,y,11,2,'rgba(0,0,0,.18)');
  ctx.fillStyle=light?'#2a2622':'#ffffff';ctx.font=`bold 5px ${FONT_MONO}`;ctx.textAlign='center';ctx.fillText(hm(p.t).slice(0,2),x+5.5,y+9);ctx.textAlign='left';
}
const CRON_NOTES={get y(){const r=cronNoteRect();return r?r.y+40:-1;},draw:now=>{
  const r=cronNoteRect();if(!r)return;
  const next=nextCrons(), at=i=>r.x+Math.round((r.w-(next.length*12-1))/2)+i*12;
  NOTES_UP.forEach((p,i)=>{if(p.t<T&&!next.includes(p)&&!REDUCED_MOTION)NOTES_FALL.push({p,x:at(i),at:now});});
  NOTES_UP=next;NOTES_FALL=NOTES_FALL.filter(f=>now-f.at<1200);
  next.forEach((p,i)=>drawNote(at(i),r.y,p));
  for(const f of NOTES_FALL){const k=(now-f.at)/1200;ctx.save();ctx.globalAlpha=1-k*k;drawNote(f.x+Math.sin(k*9)*3,r.y+k*k*44,f.p);ctx.restore();}
}};
// plantes en pot LPC, une haute une basse ; celle qui est sous le sapin de Noël s'efface le temps des fêtes
const plant=(x,y)=>{const tall=(x+y)%2===0;FURN.push({y:y*TS+28.5,draw:()=>themeIs('noel')&&Math.abs(x*TS+16-TREE().x)<56&&Math.abs(y*TS+30-TREE().y)<70?0
  :tall?tuile(ctx,'planter',64,0,32,92,x*TS,y*TS+30-92):tuile(ctx,'planter',128,32,32,62,x*TS,y*TS+30-62)});};
// îlots : bureau LPC élargi (bord, milieu répété, bord), un portable par place tourné vers la personne (bande d'écran à la
// couleur de l'état), barres des tickets, lampe d'état, chaises de bureau LPC
function islandFurniture(){
  for(const cx of ISLANDS){
    const r0=IROWS[0], nr=IROWS.length, X=cx*TS, x0=X+3, dx0=X-8, y0=r0*TS-12, h=nr*TS+8;
    const slice=(sy,hh,dy)=>{tuile(ctx,'desk',192,sy,16,hh,dx0,dy);tuile(ctx,'desk',200,sy,8,hh,dx0+16,dy);tuile(ctx,'desk',200,sy,8,hh,dx0+24,dy);tuile(ctx,'desk',208,sy,16,hh,dx0+32,dy);};
    FURN.push({y:r0*TS-2.5,fixed:true,draw:()=>{
      R(ctx,dx0+2,y0+h+2,44,5,'rgba(20,10,4,.28)');
      slice(0,16,y0);
      for(let yy=y0+16;yy<y0+h-26;yy+=16)slice(16,Math.min(16,y0+h-26-yy),yy);
      slice(54,32,y0+h-26);}});
    FURN.push({y:r0*TS-2,draw:(now)=>{
      for(const r of IROWS)for(const side of ['L','R']){
        const sx=side==='L'?cx-1:cx+1, o=deskOwner(sx,r), py=r*TS, st=screenState(o), L=side==='L', on=st!=='off', lx=L?X-2:X+19;
        if(L){tuile(ctx,'laptop',on?105:73,67,15,19,lx,py-4);drawScreen(lx+11,py-1,2,12,st,now,sx*31+r);}
        else{tuile(ctx,'laptop',on?104:72,35,15,19,lx,py-4);drawScreen(lx+1,py-1,2,12,st,now,sx*31+r);}
        // une barre par ticket, sous son écran, de son côté de la table ; un pixel d'écart pour les compter
        const pile=pileOf(o), bx=L?x0+3:x0+16;
        pile.forEach((t,i)=>{R(ctx,bx,py+24-i*3,7,2,TCAT[t.cat].c);});
        if(pile.length)PILE_HITS.push({x:bx-1,y:py+24-(pile.length-1)*3-1,w:9,h:(pile.length-1)*3+4,kind:'tk',o});
        const lc=o&&o.present?lampColor(o):'#55524c'; R(ctx,L?x0+2:x0+TS-11,py+18,4,4,lc);
      }
    }});
    for(const r of IROWS)for(const side of ['L','R']){
      const sx=side==='L'?cx-1:cx+1;
      FURN.push({y:r*TS+29,draw:()=>rolePile(deskOwner(sx,r),side,sx,r)});
      FURN.push({y:r*TS+1,fixed:true,draw:()=>tuile(ctx,'chair',32,side==='L'?0:32,32,32,sx*TS,r*TS-4)});
    }
  }
}
// chaises de la salle de réunion (places « meet » du plan), tournées vers la table
function meetingChairs(){
  for(const [x,y,d] of (SPOTS&&SPOTS.meet)||[]){
    if(d==='down')FURN.push({y:y*TS+10,fixed:true,draw:()=>tuile(ctx,'chair',4,46,24,18,x*TS+4,y*TS+8)});
    else if(d==='up')FURN.push({y:y*TS+18,fixed:true,draw:()=>tuile(ctx,'chair',4,3,24,29,x*TS+4,y*TS+1)});
    else FURN.push({y:y*TS+12,fixed:true,draw:()=>tuile(ctx,'chair',36,32,23,32,x*TS+6,y*TS-4)});}
}
// objets cliquables du plan (rectangles en pixels) : écran TV, employé du sprint, paie, Kanban
let TVR, EMPR, PAYR, KANR;
// l'écran TV et l'affiche de l'employé du sprint grandissent autour de leur centre jusqu'à la taille de leurs textes en 12 px
// (audit UX 2.3) : un plan plus ancien ou celui d'un pack garde sa place, sans texte coupé
const TV_MIN=[140,36], EMP_MIN=[88,30];
function atLeast(r,[w,h]){
  if(!r||r.w>=w&&r.h>=h)return r;
  const w2=Math.max(r.w,w), h2=Math.max(r.h,h);
  return {...r,x:Math.round(r.x+r.w/2-w2/2),y:Math.round(r.y+r.h/2-h2/2),w:w2,h:h2};
}
// tout le mobilier du plan, dans l'ordre de dessin (tri en profondeur stable) ; rappelé quand le plan change,
// après buildWorld() qui vide les cases bloquées (les meubles y ajoutent leur emprise)
function buildFurniture(){
  FURN.length=0; for(const k of Object.keys(FURN_AT))delete FURN_AT[k];
  ({tv:TVR,emp:EMPR,paie:PAYR,kanban:KANR,calendar:CALR=null,departs:DEPR=null,oeil:OEIR=null}=LAYOUT.objects); // objects.planning (avant #60) : ignoré
  TVR=atLeast(TVR,TV_MIN);EMPR=atLeast(EMPR,EMP_MIN);
  islandFurniture();meetingChairs();
  // meubles du plan, dans l'ordre du plan
  for(const f of LAYOUT.furniture||[]){
    const t=FURN_TYPES[f.type]; if(!t)continue;
    const o={tx:f.at[0]-t.anchor[0],ty:f.at[1]-t.anchor[1]}; o.dx=o.tx*TS; o.dy=o.ty*TS;
    (FURN_AT[f.type]=FURN_AT[f.type]||[]).push(o);
    for(const it of t.items)FURN.push({y:it.y+o.dy,fixed:it.fixed,draw:o.dx||o.dy?n=>{ctx.save();ctx.translate(o.dx,o.dy);it.draw(n,o);ctx.restore();}:n=>it.draw(n,o)});
    for(const [x,y] of t.foot)B(f.at[0]+x,f.at[1]+y);
  }
  FURN.push(TV_SCREEN,SV_BAND,PAY_ENVELOPE,EMP_FRAME,KANBAN_WALL,CRON_NOTES,WALL_CAL,TODO_BOARD,WALL_SCREEN,PROJECTOR,MAILBOXES,RACK_PLUS,RACK_POP,DEPARTS_BOARD,OEIL_TOWER); // SV_BAND : 48-statuts.js ; DEPARTS_BOARD : 62-departs.js ; WALL_CAL : 36-absences.js ; TODO_BOARD : 47-todos.js ; WALL_SCREEN : 47-bosspages.js ; PROJECTOR : 47-projo.js ; MAILBOXES : 48-mail.js ; RACK_PLUS, RACK_POP : 66-newagent.js
  for(const [x,y] of LAYOUT.plants||[])plant(x,y);
  themeFurniture(); // 46-themes.js : décor des fêtes
  sceneFurniture(); // 37-scenes.js : pizzas du dernier jour du sprint
}
// meubles immobiles cuits une fois : ceux d'une même profondeur (même y) dessinés ensemble dans une toile de travail,
// rognés à leur rectangle utile, puis remplacés dans FURN par une seule recopie (tri en profondeur inchangé).
// Sans lecture des pixels possible (getImageData indisponible), ils restent dessinés à chaque image.
function bakeFurniture(){
  const scratch=document.createElement('canvas');scratch.width=W;scratch.height=H;
  const sc=scratch.getContext('2d',{willReadFrequently:true}), groups=new Map(), keep=ctx;
  for(const f of FURN)if(f.fixed){if(!groups.has(f.y))groups.set(f.y,[]);groups.get(f.y).push(f);}
  const baked=[];
  for(const [y,list] of groups){
    sc.clearRect(0,0,W,H);ctx=sc;try{for(const f of list)f.draw(0);}finally{ctx=keep;}
    let px;try{px=new Uint32Array(sc.getImageData(0,0,W,H).data.buffer);}catch(e){return;}
    if(px.length!==W*H)return;
    let x0=W,y0=H,x1=-1,y1=-1;
    for(let j=0;j<H;j++){const row=j*W;for(let i=0;i<W;i++)if(px[row+i]){if(i<x0)x0=i;if(i>x1)x1=i;if(y0===H)y0=j;y1=j;}}
    if(x1<0)continue;
    const spr=document.createElement('canvas');spr.width=x1-x0+1;spr.height=y1-y0+1;
    spr.getContext('2d').drawImage(scratch,x0,y0,spr.width,spr.height,0,0,spr.width,spr.height);
    baked.push({y,draw:()=>ctx.drawImage(spr,x0,y0)});
  }
  const moving=FURN.filter(f=>!f.fixed);
  FURN.length=0;FURN.push(...moving,...baked);
}
