// ---------- les Combles : l'étage secret ----------
// Une chambre de geek sous le toit, au-dessus du dernier étage : alphabet de Stranger Things, présentoir Poudlard et Hyrule,
// carte de la Terre du Milieu, lit Pac-Man, table de jeu de rôle, borne d'arcade, l'Anneau en lampe de chevet. Caché tant que
// le digicode du RDC n'a pas été trouvé (bureau:combles, dans ce navigateur) : pas d'onglet, pas de tuile dans L'immeuble,
// pas de mode TV. Dessiné au repère de la maquette (981 × 576), agrandi à la largeur des étages (AT_W, ×1,3 à 40 cases) ;
// la toile fait la hauteur qu'il faut pour la maquette entière (24 rangées).
const CB_FLOOR=4, CB_S=AT_W/981, CB_WALL=128;AT_ROWS[CB_FLOOR]=Math.ceil(576*CB_S/AT_TS);
const CB_VW=AT_W/CB_S, CB_VH=AT_ROWS[CB_FLOOR]*AT_TS/CB_S;
let CB_HITS=[], CB_GLOW=[], CB_PICK=null;
// dans Kronn (iframe sans allow-same-origin), localStorage lève une erreur : le déblocage vit alors en mémoire, jusqu'au
// rechargement de la page ; hors de Kronn (aperçu, captures), il reste dans le navigateur
let CB_OPEN=false;
const comblesOn=()=>CB_OPEN||prefStr('combles','')==='1';
function comblesUnlock(){CB_OPEN=true;setPref('combles','1');atelierTabs();}
function comblesForget(){CB_OPEN=false;dropPref('combles');setFloor(0);}
function cbReset(){CB_HITS=[];CB_PICK=null;}
const cbUrl=()=>typeof CFG.combles_url==='string'&&/^https:\/\//.test(CFG.combles_url)?CFG.combles_url:null;
// Noël aux Combles : du 1er décembre au 6 janvier, un sapin à côté de la borne ouvre Pixel Noël, la rétro de toute l'année
// (arcade/pixel-noel/, adresse dans combles.noel_url). CB_NOEL_FORCE : pour les captures, hors saison.
const cbNoelUrl=()=>typeof CFG.noel_url==='string'&&/^https:\/\//.test(CFG.noel_url)?CFG.noel_url:null;
let CB_NOEL_FORCE=false;
const cbNoel=t=>{if(CB_NOEL_FORCE)return true;const [,m,d]=parisYMD(t).split('-').map(Number);return m===12||(m===1&&d<=6);};
// la nuit des Combles : hors des heures de bureau, la lucarne montre la lune et la pièce passe en lumière de veillée
const cbNight=t=>{const h=parisHM(t).h;return h>=RHYTHM.office_hours[1]||h<RHYTHM.office_hours[0];};
const CB_HELP={tabs:[['qui','Qui'],['ou','Où'],['moments','Moments']],
  bar:()=>'<span>🕹 la borne : Sprint Quest</span>'+(cbNoel(T)?'<span>🎄 le sapin : Pixel Noël</span>':'')+'<span>🌙 le soir, l\'équipe monte</span><span>✨ le vif d\'or se promène</span>',
  postes:()=>[],
  qui:'<p><b>L\'équipe</b>, le soir après les heures de bureau : elle monte jouer, et change de place de temps en temps.</p><p>Le jour, la pièce est vide.</p>',
  ou:'<p><b>La borne</b> : Sprint Quest, la rétro en jeu d\'arcade. <b>Le sapin</b>, en décembre : Pixel Noël, la rétro de toute l\'année. <b>La table</b> : la quête du sprint, avec son MJ. <b>Le lit</b>, l\'Anneau en lampe de chevet, et la trappe qui redescend.</p>',
  moments:'<p><b>🌙 Le soir</b> : la lucarne s\'allume de lune, les lettres du mur s\'éclairent.</p>'};
// ---------- le dessin ----------
const cbP=(x,y,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(Math.round(x),Math.round(y),Math.round(w),Math.round(h));};
const cbPoly=(pts,c)=>{ctx.fillStyle=c;ctx.beginPath();ctx.moveTo(...pts[0]);for(const p of pts.slice(1))ctx.lineTo(...p);ctx.closePath();ctx.fill();};
const cbTxt=(s,x,y,size,c,font)=>{ctx.font=font||'bold '+size+'px ui-monospace,monospace';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillStyle=c;ctx.fillText(s,x,y);};
function cbGlow(x,y,r,c,a){const g=ctx.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,c.replace('A',a));g.addColorStop(1,c.replace('A',0));ctx.fillStyle=g;ctx.fillRect(x-r,y-r,r*2,r*2);}
// une zone du plan qui répond au survol (et au clic pour la borne), en coordonnées de la toile
const cbHit=(kind,x,y,w,h)=>CB_HITS.push({kind,x:x*CB_S,y:y*CB_S,w:w*CB_S,h:h*CB_S});
// tuiles posées en pixels de la toile (l'étage est dessiné à l'échelle CB_S) pour rester nettes ; un disque plein
const cbPx1=f=>{ctx.save();ctx.setTransform(1,0,0,1,0,0);try{f(ctx);}finally{ctx.restore();}};
const cbCirc=(x,y,r,c)=>{ctx.fillStyle=c;ctx.beginPath();ctx.arc(x,y,r,0,7);ctx.fill();};
// parquet et lambris LPC recolorés, plinthe et son ombre, poutres ; côtés bas sous le toit assombris
function cbSol(){const VW=CB_VW, VH=CB_VH, WALL=CB_WALL, WP=Math.round(WALL*CB_S);
  cbPx1(c=>{for(let y=0;y*32<AT_H;y++)for(let x=0;x*32<AT_W;x++){
      if(y*32+32<=WP-0)c.drawImage(recolor('panel',(x%3)*32,32,'#8a6448',.6),x*32,y*32);
      else c.drawImage(recolor('wood',0,y%2?32:64,'#7a4e30',.8),x*32,y*32);}
    const rem=WP%32;if(rem){for(let x=0;x*32<AT_W;x++)c.drawImage(recolor('panel',(x%3)*32,32,'#8a6448',.6),0,0,32,rem,x*32,WP-rem,32,rem);}
    R(c,0,0,AT_W,13,'#3a2416');R(c,0,WP-8,AT_W,8,'#4a2f1e');R(c,0,WP-8,AT_W,2,'#6b4a2e');
    for(let i=0;i<6;i++)R(c,0,WP+i,AT_W,1,`rgba(10,6,3,${(.3-i*.05).toFixed(2)})`);});
  for(const L of [0,1]){const g=ctx.createLinearGradient(L?VW:0,0,L?VW-120:120,0);g.addColorStop(0,'rgba(20,10,5,.55)');g.addColorStop(1,'rgba(20,10,5,0)');ctx.fillStyle=g;ctx.fillRect(L?VW-120:0,WALL,120,VH);}
  for(const x of [250,730]){ctx.fillStyle='rgba(30,15,8,.22)';ctx.fillRect(x,WALL,26,VH-WALL);ctx.fillStyle='rgba(30,15,8,.18)';ctx.fillRect(x+26,WALL,4,VH-WALL);}
}
// le mur : alphabet sur papier peint à fleurs (ampoules à douille, lettres peintes qui coulent)
function cbAlphabet(night){const x0=18, y0=14, w=212, h=104, rows=['ABCDEFGH','IJKLMNOPQ','RSTUVWXYZ'], cols=['#e8504a','#3f8fe0','#f2b33d','#4fb06a','#ec7fb0'];
  cbP(x0+3,y0+3,w,h,'rgba(10,6,3,.35)');cbP(x0,y0,w,h,'#d9cba2');
  for(let sx=x0+6;sx<x0+w;sx+=14)cbP(sx,y0,5,h,'#cfbf93');                                                   // rayures
  for(let i=0;i<34;i++){const fx=x0+9+(i*41)%(w-16), fy=y0+8+(i*29)%(h-14);cbP(fx,fy,3,3,['#b86a5a','#8a6aa0'][i%2]);cbP(fx+1,fy+3,1,3,'#7a9a6a');cbP(fx+2,fy+4,2,1,'#7a9a6a');}
  cbP(x0,y0+h-7,w,7,'#b8a67a');cbP(x0,y0+h-7,w,1,'#e8dcb8');                                                 // soubassement
  cbP(x0+30,y0+40,22,10,'rgba(120,90,50,.18)');cbP(x0+150,y0+70,30,8,'rgba(120,90,50,.15)');                  // taches d'humidité
  rows.forEach((row,r)=>{const yy=y0+14+r*32, st=(w-12)/row.length;
    ctx.strokeStyle='#1e2a1a';ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(x0+2,yy-7);
    for(let i=0;i<row.length;i++){const bx=x0+6+i*st+st/2;ctx.quadraticCurveTo(bx-st/2,yy+1,bx,yy-6);}ctx.lineTo(x0+w-2,yy-8);ctx.stroke();
    [...row].forEach((L,i)=>{const bx=x0+6+i*st+st/2, on=night&&L==='R', c=on?'#fffbe8':cols[(i*2+r)%5];
      if(on)CB_GLOW.push([bx,yy,30,'rgba(255,236,190,A)',.8]);
      cbP(bx-2,yy-8,4,3,'#2a2a2a');cbP(bx-2,yy-8,4,1,'#5a5a5a');                                             // douille
      cbP(bx-3,yy-5,6,6,c);cbP(bx-2,yy+1,4,2,c);cbP(bx-2,yy-4,2,2,'rgba(255,255,255,.6)');cbP(bx+1,yy-1,2,3,'rgba(0,0,0,.2)'); // ampoule
      cbTxt(L,bx+1,yy+14,14,'rgba(20,10,5,.25)','bold 14px Georgia,serif');cbTxt(L,bx,yy+13,14,'#1a1410','bold 14px Georgia,serif');
      cbP(bx-1,yy+15,2,3,'rgba(26,20,16,.55)');});});                                                         // la peinture coule
  cbHit('alphabet',x0,y0,w,h);
}
// le présentoir Poudlard et Hyrule : le bouclier, le Nimbus 2000
function cbPresentoir(){const x=244, y=12, w=120, h=106;
  cbP(x+3,y+3,w,h,'rgba(10,6,3,.35)');
  cbP(x-4,y-4,w+8,h+8,'#3a2416');cbP(x-4,y-4,w+8,2,'#8a5a36');cbP(x-4,y-4,2,h+8,'#6b4a2e');cbP(x-2,y-2,w+4,h+4,'#6b4428');
  cbP(x+3,y+3,w-6,h-6,'#1f3a2c');for(let k=0;k<6;k++)cbP(x+3,y+3+k*17,w-6,8,'#24423a');cbP(x+3,y+3,w-6,4,'rgba(0,0,0,.35)'); // velours
  // le bouclier : bordure d'argent, triforce dorée
  cbPoly([[x+40,y+7],[x+80,y+7],[x+80,y+39],[x+60,y+59],[x+40,y+39]],'#8a92a8');cbPoly([[x+42,y+9],[x+78,y+9],[x+78,y+38],[x+60,y+56],[x+42,y+38]],'#c9d0dc');
  cbPoly([[x+45,y+12],[x+75,y+12],[x+75,y+36],[x+60,y+52],[x+45,y+36]],'#2a4aa8');cbPoly([[x+45,y+12],[x+60,y+12],[x+60,y+52],[x+45,y+36]],'#3f6fd0');
  cbP(x+47,y+14,3,18,'rgba(255,255,255,.25)');
  const tri=(ax,ay,c)=>cbPoly([[ax,ay],[ax+5,ay+9],[ax-5,ay+9]],c);
  for(const [ax,ay] of [[60,17],[55,26],[65,26]]){tri(x+ax,y+ay,'#c8901a');tri(x+ax,y+ay+1,'#ffcf4a');}cbP(x+59,y+19,1,3,'#fff4c0');
        // le Nimbus sur ses deux crochets
  for(const hx of [x+20,x+78]){cbP(hx,y+70,4,9,'#c9a05a');cbP(hx,y+70,1,9,'#f0d090');cbP(hx-1,y+78,6,2,'#8a6a30');}
  cbP(x+6,y+74,88,5,'#5a3018');cbP(x+6,y+74,88,2,'#8a5028');for(let k=0;k<8;k++)cbP(x+10+k*11,y+76,5,1,'#4a2410'); // manche veiné
  cbP(x+6,y+73,4,7,'#3a1c0c');cbP(x+88,y+72,6,9,'#c9a05a');cbP(x+88,y+72,6,2,'#f0d090');                     // embout, ligature
  cbPoly([[x+94,y+72],[x+116,y+64],[x+117,y+90],[x+94,y+81]],'#a8803a');cbPoly([[x+94,y+73],[x+116,y+66],[x+116,y+77],[x+94,y+77]],'#d8b060');
  for(let k=0;k<5;k++)cbP(x+100+k*3,y+70+k%2,1,16-k,'#7a5a24');
  cbP(x+30,y+88,60,12,'#8a6a2a');cbP(x+31,y+89,58,10,'#d8b050');cbP(x+31,y+89,58,1,'#f8e090');                 // plaque de laiton
  cbTxt('NIMBUS 2000',x+60,y+97,7,'#4a3010');
  cbHit('presentoir',x,y,w,h);
}
// au centre : la carte de la Terre du Milieu, le sabre laser et l'épée Brotherhood croisés derrière
function cbCarte(){const cx=CB_VW/2, y=16;
  CB_GLOW.push([cx,y+40,80,'rgba(90,220,120,A)',.25]);
  ctx.save();ctx.translate(cx,y+50);ctx.rotate(-0.5);                                                         // le sabre : halo, lame, poignée ciselée
  cbP(-84,-6,194,12,'rgba(122,245,154,.22)');cbP(-82,-4,192,8,'rgba(122,245,154,.35)');cbP(-82,-3,190,6,'#7af59a');cbP(-82,-1,190,2,'#f0fff0');
  cbP(-114,-5,32,10,'#4a4f5e');cbP(-114,-5,32,3,'#c9d0dc');cbP(-112,-2,28,2,'#9aa3b5');for(let k=0;k<4;k++)cbP(-110+k*5,-4,2,8,'#2a2e3a');
  cbP(-90,-5,6,10,'#2a2e3a');cbP(-96,-3,3,4,'#e8504a');cbP(-117,-4,3,8,'#6a7080');ctx.restore();
  ctx.save();ctx.translate(cx,y+50);ctx.rotate(0.5);ctx.scale(-1,1);                                           // l'épée de Tidus, en miroir
  cbP(-114,-4,26,8,'#2a2f5a');for(let k=0;k<4;k++)cbP(-112+k*6,-4,2,8,'#4a5090');cbP(-118,-5,5,10,'#c9c3d9');
  cbP(-88,-12,7,24,'#c9c3d9');cbP(-88,-12,2,24,'#f0ecf8');cbP(-82,-12,1,24,'#8a849a');
  cbPoly([[-82,-8],[70,-10],[110,0],[70,10],[-82,8]],'#2f7ab0');cbPoly([[-81,-7],[68,-8],[104,0],[68,8],[-81,7]],'#4fa8d8');
  cbPoly([[-78,-3],[66,-4],[96,0],[66,4],[-78,3]],'#9be0ff');cbP(-76,-1,150,1,'#e8f8ff');ctx.restore();
  const w=104, h=70, x=cx-w/2, my=y+18;
  cbP(x+3,my+3,w+6,h+6,'rgba(10,6,3,.4)');cbP(x-4,my-4,w+8,h+8,'#3a2416');cbP(x-4,my-4,w+8,2,'#8a5a36');cbP(x-3,my-3,w+6,h+6,'#6b4428');
  cbP(x,my,w,h,'#e3d3a6');cbP(x,my,w,3,'#c8b484');cbP(x,my+h-3,w,3,'#c8b484');cbP(x+4,my+44,18,12,'rgba(140,110,60,.2)');
  for(const [mx,mz] of [[14,24],[24,20],[34,26],[62,16],[70,12],[78,16]])cbPoly([[x+mx,my+mz],[x+mx+6,my+mz+10],[x+mx-6,my+mz+10]],'#8a7a5a'); // montagnes
  for(const [mx,mz] of [[14,24],[24,20],[34,26],[62,16],[70,12],[78,16]])cbPoly([[x+mx,my+mz],[x+mx+2,my+mz+4],[x+mx-2,my+mz+4]],'#f3ead0');
  ctx.strokeStyle='#5a8ab0';ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(x+6,my+40);ctx.quadraticCurveTo(x+30,my+34,x+46,my+46);ctx.quadraticCurveTo(x+60,my+56,x+70,my+64);ctx.stroke(); // le fleuve
  for(let k=0;k<5;k++)cbCirc(x+10+k*5,my+54+(k%2)*3,2.5,'#5a7a3a');                                               // la forêt
  cbP(x+76,my+28,22,20,'#4a2a22');cbP(x+76,my+28,22,2,'#2a1410');cbCirc(x+87,my+37,3,'#ff8a2a');cbP(x+86,my+36,2,2,'#ffe060'); // le Mordor et l'œil
  ctx.strokeStyle='#8a3a2a';ctx.setLineDash([3,3]);ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(x+12,my+52);ctx.quadraticCurveTo(x+44,my+22,x+84,my+36);ctx.stroke();ctx.setLineDash([]);
  cbP(x+10,my+6,1,9,'#5a3a22');cbP(x+6,my+10,9,1,'#5a3a22');cbCirc(x+10.5,my+10.5,1.5,'#a82a24');              // la rose des vents
  cbTxt('MORDOR',x+86,my+56,7,'#5a2a1a');cbTxt('TERRE DU MILIEU',cx,my+h-7,7,'#3a2416');
  cbHit('carte',x,my,w,h);
}
function cbLucarne(night){
  const x=624, y=14, w=70, h=96;cbP(x-6,y-6,w+12,h+12,'#3a2416');cbP(x,y,w,h,night?'#16163a':'#8fc8f0');
  if(night){ctx.fillStyle='#fff2c4';ctx.beginPath();ctx.arc(x+50,y+22,8,0,7);ctx.fill();for(let i=0;i<8;i++)cbP(x+6+(i*29)%58,y+8+(i*17)%70,1.5,1.5,'#ffe9a8');}
  cbP(x+w/2-2,y,4,h,'#3a2416');cbP(x,y+h/2-2,w,4,'#3a2416');
}
// l'étagère : le casque de Master Chief, la pokéball, la lampe bloc « ? »
function cbEtagere(night){const x=730, y=92;
  cbP(x,y,230,7,'#5e3a22');cbP(x,y,230,2,'#8a5a36');cbP(x,y+7,230,3,'rgba(10,6,3,.3)');for(const bx of [x+20,x+200]){cbP(bx,y+7,4,12,'#3a2416');cbP(bx,y+7,10,3,'#3a2416');}
  cbP(x+14,y-34,40,34,'#4a5e28');cbP(x+16,y-36,36,4,'#5e7434');cbP(x+14,y-34,3,34,'#62783a');cbP(x+51,y-34,3,34,'#3a4a1e');     // casque
  cbP(x+17,y-28,34,16,'#a86a10');cbP(x+17,y-28,34,5,'#e8a828');cbP(x+19,y-26,12,3,'#fff0b0');cbP(x+17,y-14,34,2,'#7a4a08');
  cbCirc(x+79,y-9,9,'#1a1a1a');ctx.save();ctx.beginPath();ctx.arc(x+79,y-9,8,0,7);ctx.clip();cbP(x+70,y-18,18,8,'#e8504a');cbP(x+70,y-9,18,9,'#f3f0e6');cbP(x+70,y-11,18,3,'#1a1a1a');ctx.restore(); // pokéball
  cbCirc(x+79,y-10,3,'#1a1a1a');cbCirc(x+79,y-10,1.8,'#f3f0e6');cbP(x+74,y-16,3,2,'#ffb0a8');
  cbP(x+104,y-28,26,28,'#c8801a');cbP(x+104,y-28,26,3,'#ffd060');cbP(x+104,y-28,3,28,'#f2b33d');cbP(x+127,y-28,3,28,'#a86a10');cbP(x+107,y-25,20,22,'#f2b33d'); // bloc ?
  for(const [dx,dy] of [[2,2],[22,2],[2,24],[22,24]])cbP(x+104+dx,y-28+dy,2,2,'#7a4a10');cbTxt('?',x+117,y-13,18,'#7a4a10');
  if(night)CB_GLOW.push([x+117,y-14,60,'rgba(255,200,60,A)',.4]);
  cbHit('etagere',x,y-36,230,43);
}
// vus de dessus : le lit Pac-Man et son canard, l'écharpe de Gryffondor au pied
function cbLit(){const x=34, y=250, w=112, h=196;
  cbP(x-6,y-10,w+12,h+16,'#3a2416');cbP(x-6,y-10,w+12,3,'#6b4a2e');cbP(x-4,y-8,w+8,12,'#5e3a22');cbP(x-4,y-8,w+8,2,'#8a5a36'); // cadre et tête de lit
  cbP(x,y+4,w,h-4,'#1d2c78');cbP(x,y+4,4,h-4,'#2a3c94');cbP(x+w-4,y+4,4,h-4,'#14205a');
  cbP(x+10,y+10,w-20,28,'#e9e4d4');cbP(x+10,y+10,w-20,3,'#fbf8f0');cbP(x+10,y+35,w-20,3,'#c8c2b0');cbP(x+w/2-1,y+12,2,22,'#d8d2c0'); // oreiller
  cbP(x,y+44,w,8,'#e9e4d4');cbP(x,y+51,w,2,'#c8c2b0');                                                             // drap replié
  [[x+12,y+110,'#e8504a'],[x+44,y+118,'#ec7fb0'],[x+76,y+110,'#3fc1c0']].forEach(([gx,gy,c])=>{cbP(gx,gy,20,18,c);cbP(gx,gy+14,4,4,'#1d2c78');cbP(gx+8,gy+14,4,4,'#1d2c78');cbP(gx+16,gy+14,4,4,'#1d2c78');cbP(gx+4,gy+5,5,5,'#fff');cbP(gx+11,gy+5,5,5,'#fff');cbP(gx+6,gy+7,2,2,'#1d2c78');cbP(gx+13,gy+7,2,2,'#1d2c78');});
  for(let i=0;i<6;i++)cbP(x+12+i*15,y+160,4,4,'#ffd8b0');ctx.fillStyle='#ffcf4a';ctx.beginPath();ctx.arc(x+w-16,y+162,10,.5,2*Math.PI-.5);ctx.lineTo(x+w-16,y+162);ctx.fill();
  cbP(x+60,y+52,30,20,'#ffd84a');cbP(x+60,y+52,30,3,'#fff0a0');cbP(x+78,y+40,18,18,'#ffd84a');cbP(x+78,y+40,18,3,'#fff0a0');cbP(x+94,y+47,9,6,'#ff8a3d');cbP(x+87,y+44,3,3,'#17151f');cbP(x+62,y+56,12,3,'#f0c030'); // le canard
  for(let i=0;i<8;i++)cbP(x+w+6,y+4+i*8,9,8,i%2?'#ffcf4a':'#8a1a1a');
  cbP(x-4,y+h+2,w+8,4,'rgba(10,6,3,.3)');
  cbHit('lit',x,y,w,h);
}
// la table de jeu sur son tapis LPC violet : cadre en bois, parchemin, forêt, lac, écran du MJ, figurines, dé
function cbTable(night){
  CB_GLOW.push([490,330,180,'rgba(255,190,110,A)',night?.22:.06]);
  cbPx1(c=>{const x0=Math.round((490-175)*CB_S/32)*32, y0=Math.round((330-98)*CB_S/32)*32;rug(c,288,96,x0,y0,14*32,8*32,'#5a3a7a');});
  cbP(384,268,212,126,'rgba(10,6,3,.35)');cbP(386,266,208,124,'#3e2414');cbP(388,268,204,120,'#7a4e30');cbP(388,268,204,3,'#a06a40');cbP(388,268,3,120,'#8a5a36');cbP(388,385,204,3,'#5a3820'); // cadre
  cbP(398,280,184,100,'#e3d3a6');for(let i=0;i<24;i++)cbP(400+(i*53)%178,282+(i*29)%94,3,2,'#d4c290');
  for(let x=398;x<582;x+=13)cbP(x,280,1,100,'#c4b284');for(let y=280;y<380;y+=13)cbP(398,y,184,1,'#c4b284');
  cbP(398,280,184,2,'rgba(60,30,10,.25)');cbP(398,280,2,100,'rgba(60,30,10,.2)');
  cbP(420,300,40,26,'#7aa25a');for(const [dx,dy] of [[6,6],[16,12],[28,5],[32,16],[10,18]]){cbCirc(420+dx,300+dy,3.5,'#4f7a3a');cbCirc(419+dx,299+dy,1.5,'#9cc47a');} // forêt
  cbP(480,320,50,24,'#5a82b8');cbP(482,322,46,3,'#8ab0e0');cbP(490,330,14,2,'#8ab0e0');                                  // lac
  cbPoly([[548,326],[548,294],[572,290],[572,322]],'#a8323a');cbPoly([[572,290],[578,294],[578,326],[572,322]],'#7a1f26');cbTxt('MJ',560,309,8,'#fff'); // écran du MJ
  for(const [mx,my,col] of [[440,348,'#3f6fd0'],[462,356,'#e8a030'],[510,352,'#3fa060']]){cbP(mx-4,my+5,9,2,'rgba(0,0,0,.3)');cbP(mx-3,my-1,7,7,col);cbCirc(mx+.5,my-3,3,col);cbP(mx-2,my-5,2,2,'rgba(255,255,255,.5)');} // figurines
  cbPoly([[410,350],[419,345],[428,350],[428,360],[419,365],[410,360]],'#a82a24');cbPoly([[410,350],[419,345],[428,350],[419,355]],'#e8504a');cbTxt('20',419,356,7,'#fff');
  cbTxt('LA QUÊTE DU SPRINT',490,288,7,'#5a3a22');
  cbHit('table',388,270,204,120);
}
const CB_BORNE={x:826,y:196,w:78,h:156};
function cbBorne(now,night){const {x,y,w,h}=CB_BORNE, blink=!REDUCED_MOTION&&Math.floor(now/300)%2;if(night)CB_GLOW.push([x+39,y+60,120,'rgba(120,200,255,A)',.3]);
  cbP(x-8,y+h-2,w+16,6,'rgba(10,6,3,.35)');
  cbP(x-6,y-8,6,h+8,'#221a44');cbP(x-6,y-8,2,h+8,'#3a2e6b');cbP(x+w,y-8,6,h+8,'#17112e');cbP(x+w+4,y-8,2,h+8,'#221a44'); // flancs
  cbP(x-5,y+34,2,80,'#ff5fa8');cbP(x+w+2,y+34,2,80,'#c0407e');
  cbP(x,y-8,w,26,'#2a2150');cbP(x+3,y-5,w-6,20,blink?'#ff5fa8':'#ff8ac0');cbP(x+3,y-5,w-6,3,blink?'#ffa0cc':'#ffc0dc');cbTxt('SPRINT QUEST',x+w/2,y+5,7,'#2a1240'); // fronton
  cbP(x,y+18,w,h-18,'#3a2e6b');cbP(x,y+18,3,h-18,'#4a3c86');cbP(x+w-3,y+18,3,h-18,'#2a2150');
  cbP(x+4,y+24,w-8,60,'#17121f');cbP(x+4,y+24,w-8,2,'#2a2240');cbP(x+8,y+28,w-16,52,'#05030c');                         // écran
  ctx.fillStyle='rgba(90,140,255,.07)';for(let k=0;k<52;k+=3)ctx.fillRect(x+8,y+28+k,w-16,1);
  if(blink||REDUCED_MOTION){cbTxt('INSERT',x+w/2,y+46,8,'#ffcf4a');cbTxt('COIN',x+w/2,y+60,8,'#ffcf4a');}else cbTxt('PRESS START',x+w/2,y+53,6,'#7ad8ff');
  cbP(x+10,y+30,12,3,'rgba(255,255,255,.14)');cbP(x+10,y+30,3,10,'rgba(255,255,255,.1)');
  cbPoly([[x-2,y+86],[x+w+2,y+86],[x+w,y+108],[x,y+108]],'#2a2150');cbP(x-2,y+86,w+4,2,'#5a4a9e');cbP(x,y+106,w,2,'#17112e'); // pupitre
  cbP(x+13,y+90,3,10,'#17151f');cbCirc(x+14.5,y+90,4.5,'#e8504a');cbP(x+12,y+88,2,2,'#ffb0a8');
  [[37,'#ffcf4a'],[49,'#3fc1c0'],[61,'#e8504a']].forEach(([dx,c])=>{cbCirc(x+dx,y+98,4,'#17151f');cbCirc(x+dx,y+97,3.4,c);cbP(x+dx-2,y+95,2,1,'rgba(255,255,255,.6)');});
  cbP(x+16,y+114,w-32,32,'#4a3c86');cbP(x+18,y+116,w-36,28,'#241c46');                                                      // porte à pièces
  for(const dx of [24,44]){cbP(x+dx,y+122,10,10,'#17121f');cbP(x+dx+4,y+124,2,6,blink?'#ff5f6d':'#c0404c');}
  cbP(x+22,y+136,w-44,3,'#17121f');
  cbP(x,y+h-8,w,8,'#17121f');cbP(x,y+h-8,w,1,'#3a2e6b');
  cbHit('borne',x-4,y,w+8,h);
}
// le sapin de Noël, à gauche de la borne : guirlande qui clignote, boules, étoile, cadeaux au pied ; clic : Pixel Noël
const CB_SAPIN={x:758,y:342};
function cbSapin(now,night){const {x,y}=CB_SAPIN;if(night)CB_GLOW.push([x,y-70,120,'rgba(255,214,120,A)',.32]);
  const f=REDUCED_MOTION?0:Math.floor(now/700)%2;
  ctx.fillStyle='rgba(20,12,6,.3)';ctx.beginPath();ctx.ellipse(x,y+2,40,8,0,0,7);ctx.fill();
  tuile(ctx,'xtree',f*96,0,96,128,x-48,y+6-128);tuile(ctx,'presents',32,0,32,32,x-46,y-24);tuile(ctx,'presents',96,32,32,32,x+14,y-22);tuile(ctx,'presents',0,32,32,32,x-16,y-14);
  cbHit('sapin',x-48,y-124,96,128);
}
// la lampe de chevet : l'Anneau unique flotte au-dessus d'un pied en pierre
function cbAnneau(night){ // la table de chevet (tiroir), la lampe, l'Anneau qui brille
  const x=172, y=262;
  cbP(x-20,y+24,40,4,'rgba(10,6,3,.3)');cbP(x-18,y-6,36,30,'#5e3a22');cbP(x-18,y-6,36,3,'#8a5a36');cbP(x-18,y-6,2,30,'#7a4e30');cbP(x+16,y-6,2,30,'#3e2414');
  cbP(x-14,y+6,28,12,'#4a2f1e');cbP(x-14,y+6,28,1,'#7a4e30');cbP(x-2,y+11,4,2,'#c9a05a');
  cbP(x-6,y-14,12,10,'#7a7a8a');cbP(x-2,y-30,4,16,'#5a5a6a');
  CB_GLOW.push([x,y-38,night?70:30,'rgba(255,150,50,A)',night?.7:.35]);
  ctx.strokeStyle='#ffcf4a';ctx.lineWidth=3;ctx.beginPath();ctx.ellipse(x,y-38,9,5,0,0,7);ctx.stroke();
  ctx.strokeStyle='rgba(255,110,30,.9)';ctx.lineWidth=1;ctx.beginPath();ctx.ellipse(x,y-38,9,5,0,0,3.1);ctx.stroke();
  cbHit('anneau',x-18,y-48,36,72);
  cbP(x-7,y-15,14,3,'#9a9aaa');cbP(x-7,y-12,2,8,'#8a8a9a');cbP(x+5,y-12,2,8,'#5a5a6a');
}
function cbTrappe(){cbP(448,516,84,60,'#2a1a10');cbP(448,516,84,2,'#5e3a22');cbP(452,520,76,52,'#120a06');
  for(let k=0;k<4;k++){cbP(458,524+k*12,64,4,'#8a5a32');cbP(458,524+k*12,64,1,'#b07a48');cbP(458,527+k*12,64,1,'#5e3a22');} // barreaux de l'échelle
  cbP(452,520,76,6,'rgba(0,0,0,.5)');for(const hx of [452,520])cbP(hx,513,8,5,'#6a6a72');
  cbHit('trappe',452,520,76,52);
}
// le vif d'or : il se promène au-dessus de la pièce (immobile, au-dessus de la table, avec les animations réduites)
function cbVif(now,night){
  const t=REDUCED_MOTION?0:now, x=490+Math.sin(t/1700)*300, y=300+Math.sin(t/1130)*120, f=Math.floor(t/80)%2;
  if(night)CB_GLOW.push([x,y,20,'rgba(255,220,90,A)',.6]);
  ctx.fillStyle='#ffcf4a';ctx.beginPath();ctx.arc(x,y,4,0,7);ctx.fill();cbP(x-13,y-(f?6:2),9,3,'#f3f0e6');cbP(x+4,y-(f?6:2),9,3,'#f3f0e6');
}
// ---------- le soir, l'équipe monte ----------
// Des heures de bureau à 23 h, toute l'équipe présente ce jour-là est aux Combles (les absents de la journée ou de
// l'après-midi restent chez eux), chacun à une place tirée pour la date ; toutes les CB_MOVE, quelqu'un change de place, en
// contournant la table par les allées. Tout se déduit de T : le rejeu et les captures montrent la même soirée.
const CB_EVE_END=23, CB_MOVE=150e3, CB_SPEED=70; // vitesse en px de la maquette par seconde (les personnages y sont ×1,3)
const CB_SPOTS=[[420,430,'up'],[490,438,'up'],[560,430,'up'],[628,342,'left'],[864,392,'up'],[352,342,'right'],[300,172,'up'],[780,176,'up'],
  [470,222,'down'],[214,470,'up'],[690,470,'up'],[560,222,'down'],[380,222,'down'],[960,470,'left']];
const CB_LANE={top:250,bottom:420,left:360,right:620};
let CB_CREW_MEM=null;
function cbEvening(t){const h=parisHM(t).h;return h>=RHYTHM.office_hours[1]&&h<CB_EVE_END;}
const cbTeam=t=>chars.filter(c=>c.person&&c.sprite&&c.sprite!=='temp'&&!['journee','aprem','ferie'].includes(presenceAt(c,t).abs)).slice(0,CB_SPOTS.length);
// les places de chacun après n déplacements de la soirée ; move : le dernier {k, from, to}
function cbSeats(t){
  const d0=parisMidnight(t), start=d0+RHYTHM.office_hours[1]*36e5, n=Math.max(0,Math.floor((t-start)/CB_MOVE)), team=cbTeam(t), key=d0+':'+team.map(c=>c.key).join(',');
  if(!CB_CREW_MEM||CB_CREW_MEM.key!==key||CB_CREW_MEM.n>n){
    const r=rng(keySeed('combles-soir')*7919+daySeed(t)), order=CB_SPOTS.map((_,i)=>i);
    for(let i=order.length-1;i>0;i--){const j=Math.floor(r()*(i+1));[order[i],order[j]]=[order[j],order[i]];}
    CB_CREW_MEM={key,n:0,r,team,at:team.map((_,i)=>order[i]),move:null,start};
  }
  const M=CB_CREW_MEM;
  while(M.n<n&&M.team.length){M.n++;
    const k=Math.floor(M.r()*M.team.length), free=CB_SPOTS.map((_,i)=>i).filter(i=>!M.at.includes(i));
    if(!free.length){M.move=null;continue;}
    const to=free[Math.floor(M.r()*free.length)];M.move={k,from:M.at[k],to,at:M.start+M.n*CB_MOVE};M.at[k]=to;}
  return M;
}
// le trajet d'une place à l'autre : jusqu'à l'allée du haut ou du bas, le long de l'allée, par une allée de côté si la table
// est entre les deux
function cbPath(a,b){
  const lane=p=>p[1]<330?CB_LANE.top:CB_LANE.bottom, la=lane(a), lb=lane(b), pts=[[a[0],a[1]],[a[0],la]];
  if(la!==lb){const sx=Math.abs((a[0]+b[0])/2-CB_LANE.left)<Math.abs((a[0]+b[0])/2-CB_LANE.right)?CB_LANE.left:CB_LANE.right;pts.push([sx,la],[sx,lb]);}
  pts.push([b[0],lb],[b[0],b[1]]);
  return pts;
}
// où est un marcheur parti à « at », à l'instant t : {x, y, dir, moving}
function cbWalk(pts,dt){
  let d=Math.max(0,dt)/1000*CB_SPEED;
  for(let i=1;i<pts.length;i++){const [x0,y0]=pts[i-1],[x1,y1]=pts[i],L=Math.abs(x1-x0)+Math.abs(y1-y0);if(!L)continue;
    if(d<L){const k=d/L;return {x:x0+(x1-x0)*k,y:y0+(y1-y0)*k,dir:x1>x0?'right':x1<x0?'left':y1>y0?'down':'up',moving:true};}d-=L;}
  return null;
}
function cbCrew(t){
  if(!cbEvening(t))return [];
  const M=cbSeats(t);
  return M.team.map((c,i)=>{const s=CB_SPOTS[M.at[i]];let p={x:s[0],y:s[1],dir:s[2],moving:false};
    if(M.move&&M.move.k===i){const w=cbWalk(cbPath(CB_SPOTS[M.move.from],s),t-M.move.at);if(w)p=w;}
    return {c,p};});
}
function cbDrawCrew(now){
  cbCrew(T).map(({c,p})=>Object.assign(Object.create(Object.getPrototypeOf(c)),c,{pos:{x:p.x,y:p.y},tile:null,dir:p.dir,moving:p.moving,pose:'stand',present:true,boss:false,_st:{st:'idle'}}))
    .sort((a,b)=>a.pos.y-b.pos.y).forEach(c=>{drawChar(c,now);cbHit('crew:'+c.key,c.pos.x-12,c.pos.y-44,24,46);});
}
function renderCombles(now){
  const night=cbNight(T);CB_HITS=[];CB_GLOW=[];
  ctx.save();ctx.setTransform(CB_S,0,0,CB_S,0,0);
  cbSol();cbAlphabet(night);cbPresentoir();cbCarte();cbLucarne(night);cbEtagere(night);cbLit();cbTable(night);cbAnneau(night);cbBorne(now,night);if(cbNoel(T))cbSapin(now,night);cbTrappe();cbDrawCrew(now);cbVif(now,night);
  if(night){ctx.save();ctx.globalCompositeOperation='multiply';ctx.fillStyle='rgba(70,60,120,.55)';ctx.fillRect(0,0,CB_VW,CB_VH);ctx.restore();}
  for(const g of CB_GLOW)cbGlow(...g);
  ctx.restore();
  const e=ETAGES[CB_FLOOR];plaque(ctx,10,6,(e.n+' · '+e.nom).toUpperCase(),e.c);
}
// ---------- survol, clic, panneau ----------
const CB_TIPS={borne:'La borne Sprint Quest : clic pour jouer',sapin:'Le sapin de Noël : clic pour Pixel Noël, la rétro de l\'année',table:'La quête du sprint : la table de jeu de rôle, le MJ et son d20',lit:'Le lit Pac-Man, et le canard en peluche',
  anneau:'L\'Anneau unique, en lampe de chevet',alphabet:'L\'alphabet du mur : une lettre s\'allume le soir',presentoir:'Le bouclier d\'Hyrule et le Nimbus 2000',
  carte:'La Terre du Milieu, le sabre laser et l\'épée Brotherhood',etagere:'Le casque de Master Chief, une pokéball et le bloc « ? »',trappe:'La trappe : clic pour redescendre au RDC'};
function cbHitAt(e){
  const r=cv.getBoundingClientRect(), mx=(e.clientX-r.left)*AT_W/r.width, my=(e.clientY-r.top)*AT_H/r.height;
  for(let k=CB_HITS.length-1;k>=0;k--){const h=CB_HITS[k];if(mx>=h.x&&mx<h.x+h.w&&my>=h.y&&my<h.y+h.h)return h;}
  return null;
}
function comblesClick(e){
  const h=cbHitAt(e);if(h&&h.kind==='trappe'){setFloor(0);return;}
  CB_PICK=h&&(h.kind==='borne'||h.kind==='sapin')?h.kind:null;SIDE_FOLDED=false;renderSide(true); // la borne, le sapin : leur lien dans le panneau (la sandbox bloque window.open)
}
function comblesHover(e){
  const h=cbHitAt(e), who=h&&h.kind.startsWith('crew:')&&byKey[h.kind.slice(5)], s=who?who.name+' · monté jouer aux Combles':h?CB_TIPS[h.kind]||'':'';cv.style.cursor=h&&['trappe','borne','sapin'].includes(h.kind)?'pointer':'default';
  if(s){tip.style.display='block';tip.style.left=e.clientX+'px';tip.style.top=e.clientY+'px';tip.textContent=s;}else tip.style.display='none';
}
// la fiche du sapin : le lien vers Pixel Noël (ou comment le brancher), et la demande à passer à Claude pour préparer l'année
const cbNoelAsk=()=>'Prépare les données de Pixel Noël pour l\'année '+parisYMD(T).slice(0,4)+' (skill pixel-noel) : relis Jira et GitHub, propose-moi les boss et les fiches, puis écris-les dans l\'artefact.';
function cbSapinHtml(u){
  return '<button type="button" class="at-back">‹ Les Combles</button><h3>🎄 Pixel Noël</h3><p>La rétro de toute l\'année en jeu, à plusieurs, sur claude.ai : un boss par membre, le traîneau de l\'IA, et le Père Noël en boss final.</p>'+
    (u?'<p><a class="cb-play" href="'+esc(u)+'" target="_blank" rel="noopener">▶ Jouer à Pixel Noël</a></p>'
      :'<p class="mut">Le sapin n\'est pas encore branché : l\'adresse de Pixel Noël dans <code>combles.noel_url</code> de bureau.config.json, puis republier la page.</p>')+
    '<p class="mut">Les données de l\'année se préparent dans Claude Code, dans le dossier du Bureau : « '+esc(cbNoelAsk())+' »</p>'+
    '<p><button type="button" class="cb-copy">📋 Copier la demande pour Claude</button></p>';
}
function drawComblesSide(side){
  if(sel!=null){setFloor(0);return;}
  const box=document.createElement('div');box.className='atelier combles';side.appendChild(box);
  if(CB_PICK==='borne'){const u=cbUrl();
    box.innerHTML='<button type="button" class="at-back">‹ Les Combles</button><h3>🕹 Sprint Quest</h3>'+(u
      ?'<p>La rétro du sprint en jeu d\'arcade, à plusieurs, sur claude.ai.</p>'
      :'<p>La borne n\'est pas encore branchée.</p><p class="mut">Pour l\'allumer : l\'adresse de Sprint Quest dans <code>combles.url</code> de bureau.config.json, puis republier la page.</p>');
    box.querySelector('.at-back').addEventListener('click',()=>{CB_PICK=null;renderSide(true);});
    if(ACTIONS.sprintquest)sqCard(box);
    if(u)box.insertAdjacentHTML('beforeend','<p><a class="cb-play" href="'+esc(u)+'" target="_blank" rel="noopener">▶ Jouer à Sprint Quest</a></p>');
    return;}
  if(CB_PICK==='sapin'){
    box.innerHTML=cbSapinHtml(cbNoelUrl());
    box.querySelector('.at-back').addEventListener('click',()=>{CB_PICK=null;renderSide(true);});
    const c=box.querySelector('.cb-copy');c.addEventListener('click',()=>{c.textContent=copyText(cbNoelAsk())?'✓ Demande copiée':'Sélectionne la demande ci-dessus, puis Cmd+C';});
    return;}
  box.innerHTML='<h3>🕹 Les Combles</h3><p>Tu as trouvé l\'étage secret. Le soir, l\'équipe monte jouer ; la borne ouvre Sprint Quest.</p>'+
    '<p class="mut">L\'onglet reste jusqu\'au rechargement de la page. Pour le cacher de nouveau, referme la trappe.</p>'+
    '<button type="button" class="cb-forget">Refermer la trappe</button>';
  box.querySelector('.cb-forget').addEventListener('click',comblesForget);
}
// ---------- le digicode du RDC ----------
// Un boîtier au mur, juste à côté de l'entrée principale (la sortie du plan) : au clic, son pavé s'ouvre ; on tape au clavier
// (flèches, B, A) ou au clic, les touches tapées s'affichent. Le code n'est pas écrit ici : seulement son empreinte SHA-256,
// comparée une fois dix touches tapées (un easter egg, pas une sécurité). Le bon code ouvre la trappe et monte aux Combles.
const DIGI_LEN=10, DIGI_SHA='c4e03bcf58b43b181b48758aaacab4697b08cf6839ef372cac24a610d4b0cda4';
const DIGI_KEYS={ArrowUp:'U',ArrowDown:'D',ArrowLeft:'L',ArrowRight:'R',b:'B',B:'B',a:'A',A:'A'}, DIGI_GLYPH={U:'↑',D:'↓',L:'←',R:'→',B:'B',A:'A'};
const DIGI_W=520, DIGI_H=420, DIGI_OK_MS=1600, DIGI_NO_MS=900;
// le boîtier : 17 × 22 px, décalé de 18 px vers la gauche : dans le mur, à 15 px du panneau Sortie de la nuit
const DIGI_BOX={w:17,h:22,dx:-18};
let DIGI={open:false,typed:'',ok:0,no:0,hits:[]};
// SHA-256 en JS (crypto.subtle est asynchrone et absent hors contexte sûr) ; texte ASCII seulement, comme le code
function sha256(s){
  const K=[],H=[],ror=(x,n)=>x>>>n|x<<32-n;
  for(let n=2,i=0;i<64;n++){let p=true;for(let d=2;d*d<=n;d++)if(n%d===0){p=false;break;}if(!p)continue;if(i<8)H[i]=Math.pow(n,1/2)*2**32|0;K[i++]=Math.pow(n,1/3)*2**32|0;}
  const b=[...s].map(c=>c.charCodeAt(0)&255), l=b.length*8;b.push(0x80);while(b.length%64!==56)b.push(0);
  for(let i=7;i>=0;i--)b.push(i>3?0:l>>>i*8&255);
  for(let o=0;o<b.length;o+=64){
    const w=[];for(let i=0;i<64;i++)w[i]=i<16?b[o+i*4]<<24|b[o+i*4+1]<<16|b[o+i*4+2]<<8|b[o+i*4+3]
      :(ror(w[i-2],17)^ror(w[i-2],19)^w[i-2]>>>10)+w[i-7]+(ror(w[i-15],7)^ror(w[i-15],18)^w[i-15]>>>3)+w[i-16]|0;
    let [a,bb,c,d,e,f,g,h]=H;
    for(let i=0;i<64;i++){const t1=h+(ror(e,6)^ror(e,11)^ror(e,25))+(e&f^~e&g)+K[i]+w[i]|0, t2=(ror(a,2)^ror(a,13)^ror(a,22))+(a&bb^a&c^bb&c)|0;
      h=g;g=f;f=e;e=d+t1|0;d=c;c=bb;bb=a;a=t1+t2|0;}
    [a,bb,c,d,e,f,g,h].forEach((v,i)=>{H[i]=H[i]+v|0;});
  }
  return H.map(v=>(v>>>0).toString(16).padStart(8,'0')).join('');
}
// la place du boîtier : sur le mur qui borde l'entrée principale, côté intérieur (au-dessus de la porte, sinon en dessous) ;
// null si le plan n'en offre pas
function digiRect(){
  if(!EXIT)return null;
  const [ex,ey]=EXIT, vert=ex===0||ex===COLS-1, dx=ex===0?1:ex===COLS-1?-1:0, dy=vert?0:ey===0?1:-1;
  const door=(x,y)=>DOORS.some(d=>d[0]===x&&d[1]===y);
  let a=vert?ey:ex, b=a;while(door(vert?ex:a-1,vert?a-1:ey))a--;while(door(vert?ex:b+1,vert?b+1:ey))b++;
  const wall=(x,y)=>x>=0&&y>=0&&x<COLS&&y<ROWS&&grid[y][x]===1&&!GLASS.has(x+','+y);
  const {w,h}=DIGI_BOX;
  for(const k of [a-1,b+1]){const x=vert?ex+dx:k, y=vert?k:ey+dy;if(wall(x,y))return {x:Math.round(x*TS+(TS-w)/2+DIGI_BOX.dx),y:y*TS+2+Math.round((30-h)/2),w,h};}
  return null;
}
const digiBlink=now=>REDUCED_MOTION||Math.floor(now/700)%2===0;
function drawDigicode(now){
  const r=digiRect();if(!r)return;
  const P=(x,y,w,h,c)=>{ctx.fillStyle=c;ctx.fillRect(x,y,w,h);};
  const s=r.w/22; // dessiné à 22 px de large, ramené à la taille du boîtier
  P(r.x,r.y,r.w,r.h,'#2a2a3a');P(r.x+3*s,r.y+3*s,16*s,8*s,digiBlink(now)?'#62d48e':'#1f4a30');
  for(let k=0;k<6;k++)P(r.x+(3+(k%3)*6)*s,r.y+(14+Math.floor(k/3)*6)*s,4*s,4*s,'#c9c3d9');
  if(DIGI.open)drawDigiPad(now);
}
// le pavé : dessiné sur sa propre toile (#digipad, DIGI_W × DIGI_H), dans la fenêtre « Digicode » (openDialog, 47-fenetre.js)
function drawDigiPad(now){
  const c=document.getElementById('digipad');if(!c)return;
  const g=c.getContext('2d'), P=(x,y,w,h,col)=>{g.fillStyle=col;g.fillRect(x,y,w,h);}, x=0, y=0, w=DIGI_W, h=DIGI_H, hits=[], ok=DIGI.ok&&now-DIGI.ok<DIGI_OK_MS, no=DIGI.no&&now-DIGI.no<DIGI_NO_MS;
  g.save();g.textAlign='center';g.textBaseline='alphabetic';
  P(x,y,w,h,'#2a2a3a');P(x+6,y+6,w-12,h-12,'#3a3a4e');P(x+6,y+6,w-12,4,'#ffcf4a');
  g.font=`bold 22px ${FONT_MONO}`;g.fillStyle='#ffcf4a';g.fillText(ok?'ACCÈS AUTORISÉ':no?'ACCÈS REFUSÉ':'ACCÈS RÉSERVÉ',x+w/2,y+38);
  P(x+30,y+60,w-60,70,no?'#3a1010':'#0a1a10');
  g.font=`bold 30px ${FONT_MONO}`;
  for(let i=0;i<DIGI_LEN;i++){const k=DIGI.typed[i];g.fillStyle=k?(no?'#ff6b6b':'#62d48e'):'#2a4a32';g.fillText(k?DIGI_GLYPH[k]:'_',x+58+i*45,y+106);}
  [['U',1,0],['L',0,1],['R',2,1],['D',1,2]].forEach(([k,cc,r])=>{const bx=x+60+cc*70, by=y+160+r*70;
    P(bx,by,60,60,'#c9c3d9');P(bx,by+54,60,6,'#7a748e');g.font=`bold 28px ${FONT_MONO}`;g.fillStyle='#1b1626';g.fillText(DIGI_GLYPH[k],bx+30,by+38);hits.push({k,x:bx,y:by,w:60,h:60});});
  [['B',330],['A',410]].forEach(([k,bx])=>{g.fillStyle='#c8433d';g.beginPath();g.arc(x+bx,y+260,30,0,7);g.fill();g.font=`bold 26px ${FONT_MONO}`;g.fillStyle='#fff';g.fillText(k,x+bx,y+270);hits.push({k,x:x+bx-30,y:y+230,w:60,h:60});});
  g.font=`16px ${FONT_UI}`;g.fillStyle='#c9c3d9';g.fillText(ok?'Une trappe s\'ouvre au plafond...':'Flèches et touches B / A, au clavier ou au clic',x+w/2,y+390);
  g.restore();DIGI.hits=hits;
}
// la fenêtre : nom « Digicode », Échap ou × la ferment ; les touches au clavier restent (écouteur ci-dessous)
function digiOpen(){
  // l'état se pose dans body : openDialog referme d'abord la fenêtre d'avant (son onClose)
  openDialog({k:'digi',title:'Digicode',cls:'dg-win',onClose:()=>{DIGI.open=false;},body:el=>{DIGI={open:true,typed:'',ok:0,no:0,hits:[]};
    const c=document.createElement('canvas');c.id='digipad';c.width=DIGI_W;c.height=DIGI_H;
    c.setAttribute('role','img');c.setAttribute('aria-label','Pavé du digicode : flèches et touches B et A, au clavier ou au clic');
    c.addEventListener('click',digiPadClick);el.appendChild(c);}});
  drawDigiPad(Math.max(1,performance.now()));
}
function digiClose(){DIGI.open=false;if(DLG&&DLG.k==='digi')closeDialog();}
// une touche : à la dixième, l'empreinte décide ; le bon code monte aux Combles une fois l'écran « autorisé » lu
function digiPress(k){
  const now=Math.max(1,performance.now());if(!DIGI.open||DIGI.ok)return; // 0 se lirait « pas encore »
  if(DIGI.no){DIGI.no=0;DIGI.typed='';}
  DIGI.typed+=k;if(DIGI.typed.length<DIGI_LEN)return;
  if(sha256(DIGI.typed)===DIGI_SHA){DIGI.ok=now;comblesUnlock();setTimeout(()=>{if(DIGI.ok!==now)return;digiClose();setFloor(CB_FLOOR);},REDUCED_MOTION?0:DIGI_OK_MS);}
  else DIGI.no=now;
}
// position d'un clic dans une toile, en px de son dessin : le plan (cv, W × H) ou le pavé
const digiXY=(e,c=cv,w=W,h=H)=>{const r=c.getBoundingClientRect();return [(e.clientX-r.left)*w/r.width,(e.clientY-r.top)*h/r.height];};
const digiIn=(h,[mx,my])=>!!h&&mx>=h.x&&mx<h.x+h.w&&my>=h.y&&my<h.y+h.h;
function digiPadClick(e){
  const h=DIGI.hits.find(h=>digiIn(h,digiXY(e,e.currentTarget,DIGI_W,DIGI_H)));if(h)digiPress(h.k);
}
// au RDC, avant le reste : le boîtier ouvre la fenêtre (ouverte, le plan est inerte : elle prend tous les clics)
function digiClick(e){
  if(!DIGI.open&&digiIn(digiRect(),digiXY(e))){digiOpen();return true;}
  return false;
}
addEventListener('keydown',e=>{
  if(!DIGI.open||FLOOR||e.metaKey||e.ctrlKey||e.altKey||!DIGI_KEYS[e.key])return;
  digiPress(DIGI_KEYS[e.key]);
  e.preventDefault();e.stopImmediatePropagation(); // ni défilement par les flèches, ni mode TV (T) pendant la saisie
});
// ---------- les indices, au RDC, tant que les Combles n'ont pas été trouvées ----------
// la diode du boîtier clignote (drawDigicode) ; le canard le dit une fois par jour, une minute à une heure tirée pour la date
// (la même pour tout le monde, rejouable) ; un post-it sur l'écran du boss, que son survol lit
const HINT_DUCK='Coin... le boîtier de l\'entrée aime les flèches', HINT_DUCK_MS=60e3;
function duckHintWindow(t){
  const r=rng(keySeed('combles')*7919+daySeed(t)), [h0,h1]=RHYTHM.office_hours, s=parisMidnight(t)+((h0+1)*60+r()*Math.max(0,(h1-h0-2)*60))*60e3;
  return {s,e:s+HINT_DUCK_MS};
}
function duckHintOn(t){if(comblesOn())return false;const w=duckHintWindow(t);return t>=w.s&&t<w.e;}
function drawDuckHint(x,y,now){
  if(!duckHintOn(T))return;
  ctx.save();ctx.font=`bold 12px ${FONT_MONO}`;
  const w=Math.ceil(ctx.measureText(HINT_DUCK).width)+14, h=20, bx=Math.max(2,Math.min(x-w/2,W-w-2)), by=y-Math.round(34*DUCK_K)-h-6;
  ctx.fillStyle='#ffffff';ctx.strokeStyle='#c47f00';ctx.lineWidth=1;pixRect(ctx,bx,by,w,h);ctx.fill();ctx.stroke();
  ctx.beginPath();ctx.moveTo(x-3,by+h);ctx.lineTo(x,by+h+5);ctx.lineTo(x+3,by+h);ctx.fill();
  ctx.fillStyle='#3a2a00';ctx.textAlign='left';ctx.textBaseline='middle';ctx.fillText(HINT_DUCK,bx+7,by+h/2+1);ctx.restore();
}
// le post-it : posé sur le plateau du bureau du boss, entre l'écran et le clavier (40-furniture.js), dans le repère du meuble
const HINT_POSTIT='Un post-it sur le bureau du boss : « ↑↑↓↓... et après ? »';
function drawBossPostit(x,y){
  if(comblesOn())return;
  R(ctx,x,y,9,9,'#f7e26b');R(ctx,x,y,9,2,'#e8c83a');R(ctx,x+2,y+4,5,1,'#5a4a10');R(ctx,x+2,y+6,4,1,'#5a4a10');
}
function bossPostitRect(){const o=furnAt('boss_desk');return o&&!comblesOn()?{x:21*TS-2+26+o.dx,y:9*TS-20+4+BOSS_DY+o.dy,w:9,h:9}:null;}
// au RDC, avant le reste : l'infobulle du digicode et du post-it
function comblesRdcTip(e){
  const m=digiXY(e);
  if(DIGI.open)return '';
  if(digiIn(digiRect(),m))return 'Un digicode, près de l\'entrée. Mais pour aller où ?';
  if(digiIn(bossPostitRect(),m))return HINT_POSTIT;
  return null;
}
// ---------- les données de la partie (borne) ----------
// « Préparer la partie » lance le workflow Le Bureau · Sprint Quest (sprintquest.py, 0 jeton) : il publie d'abord
// {running, since}, puis {generated_at, sprint, data, warnings}, data au format sprint/data de l'artefact. La fiche les
// copie ; dans Sprint Quest, l'hôte les colle sur l'écran titre. Une préparation restée « en cours » plus de SQ_STALE
// n'a pas abouti (un run en échec ne republie rien).
const SQ_STALE=10*60e3;
let SPRINTQUEST=null, SQ_COPY=null; // SQ_COPY : {at, how} : copie faite (ok) ou texte à copier (pick), pour ce relevé
function readSprintQuest(src){
  try{const d=dsOf(src,'sprintquest');if(!d||typeof d!=='object')return null;
    if(d.running)return {running:true,since:String(d.since||'')};
    const x=d.data;
    const ok=x&&typeof x.name==='string'&&Array.isArray(x.vs)&&Array.isArray(x.quiz)&&x.quiz.length&&Array.isArray(x.boss)&&x.boss.length;
    return {generated_at:String(d.generated_at||''),data:ok?x:null,warnings:Array.isArray(d.warnings)?d.warnings.map(String):[]};
  }catch(e){return null;}
}
// l'état de la préparation : none, running, stale (en cours depuis trop longtemps), failed (rien d'exploitable), ready
function sqState(q,now){
  if(!q)return 'none';
  if(q.running)return now-ms(q.since)<SQ_STALE?'running':'stale';
  return q.data?'ready':'failed';
}
const SQ_BOSS={snail:'🐌',hydra:'🐉',ghost:'👻'};
function sqCard(box){
  const q=SPRINTQUEST, st=sqState(q,Date.now()), d=q&&q.data;
  const host=document.createElement('div');host.className='relaunch cb-sq';host.style.display='block';host.setAttribute('data-kronn-action-slot-host',''); // le bouton sous le résumé, pas à côté
  const head={none:['La partie du dernier sprint',"Le Bureau lit le dernier sprint fermé (Jira), les PR et les mises en prod de sa fenêtre, les pannes des services extérieurs, et écrit les stats, le quiz et les boss. 0 jeton, une à deux minutes."],
    running:['⏳ Préparation en cours…','Depuis '+(q&&q.since?hm(ms(q.since)):'')+' · le Bureau lit le dernier sprint fermé'],
    stale:['La dernière préparation n\'a pas abouti','Lancée à '+(q&&q.since?hm(ms(q.since)):'')+' : le détail est dans le run Kronn « Le Bureau · Sprint Quest ».'],
    failed:['La dernière préparation n\'a rien donné',(q&&q.warnings[0])||'Aucun sprint fermé lisible.'],
    ready:['✅ Partie prête · '+(d?d.name:''),(d?d.dates+' · ':'')+'préparée à '+(q?hm(ms(q.generated_at)):'')]}[st];
  host.innerHTML='<div class="rl-n">'+esc(head[0])+'</div><div class="rl-s">'+esc(head[1])+'</div>'+(st==='ready'?
    '<div class="rl-n" style="margin-top:8px">Face-à-face</div><div class="rl-s">'+esc(d.vs.map(x=>x.l+' '+x.v).join(' · '))+'</div>'+
    '<div class="rl-n" style="margin-top:8px">'+d.quiz.length+' question'+(d.quiz.length>1?'s':'')+' · '+d.boss.length+' boss'+
    (d.team&&Array.isArray(d.team.people)&&d.team.people.length?' · équipe de '+d.team.people.length:'')+'</div><div class="rl-s">'+
    esc(d.boss.map(b=>(SQ_BOSS[b.t]||'👾')+' '+b.n+(b.pv?' ('+b.pv+')':'')).join(' · '))+'</div>':'');
  const b=document.createElement('button');b.type='button';b.textContent=st==='ready'?'↻ Refaire la préparation':'⚙ Préparer la partie';
  b.setAttribute('data-kronn-action','bureau-sprintquest');b.disabled=st==='running';b.style.marginTop='8px';
  host.appendChild(b);box.appendChild(host);kronnModal(host,b,'Préparer la partie Sprint Quest',{ico:'🕹'});
  if(st!=='ready')return;
  const row=document.createElement('p'), c=document.createElement('button');c.type='button';c.className='cb-copy';c.textContent='📋 Copier les données';
  row.appendChild(c);box.appendChild(row);
  const note=document.createElement('p');note.className='mut';note.textContent='Puis, dans Sprint Quest, écran titre : « 📥 Coller les données du sprint ».';box.appendChild(note);
  const txt=JSON.stringify(d), how=SQ_COPY&&SQ_COPY.at===q.generated_at?SQ_COPY.how:null;
  // la copie peut être refusée par le cadre de Kronn : le texte s'affiche alors sélectionné, pour Cmd+C (et reste affiché)
  const pick=sel=>{const t=document.createElement('textarea');t.className='cb-sq-txt';t.rows=4;t.readOnly=true;t.value=txt;t.dataset.fid='sq-txt';
    note.textContent='Copie bloquée ici : sélectionne le texte, fais Cmd+C, puis colle-le dans Sprint Quest.';box.appendChild(t);if(sel){t.focus();t.select();}};
  if(how==='ok')c.textContent='✓ Données copiées';
  if(how==='pick')pick(false);
  const fallback=()=>{SQ_COPY={at:q.generated_at,how:'pick'};if(!box.querySelector('.cb-sq-txt'))pick(true);};
  c.addEventListener('click',()=>{try{navigator.clipboard.writeText(txt).then(()=>{SQ_COPY={at:q.generated_at,how:'ok'};c.textContent='✓ Données copiées';},fallback);}catch(e){fallback();}});
}
