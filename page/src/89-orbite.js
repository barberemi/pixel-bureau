// ---------- l'univers « Orbite » : une station spatiale au-dessus d'une planète (posé par 88-univers.js) ----------
// Au RDC le pont, la passerelle et sa verrière, la cantina, le réacteur, le hangar et son cargo ; aux étages le générateur,
// les ateliers, les transmissions, les retours de mission, le poste d'observation. Les agents sont des droïdes, l'équipe
// l'équipage ; la Sentinelle veille à la place de l'Œil, une navette part en intervention à la place du camion.
(()=>{
const {al,lueur,vol,robe,sur,sousSol,vue,cx,r,po,pf,halo,robinet,ovale,vers,rgbH}=UNI.outils;
const N={nuit:'#070a14',coque:'#161b28',c2:'#222a3b',c3:'#313b50',c4:'#46536d',c5:'#64738f',c6:'#8fa0bd',cyan:'#5fe0ff',cy2:'#2a8fb8',or:'#ffb04a',rouge:'#ff5a4d',vert:'#6dffa8'};
// ---------- l'espace : étoiles et planète en gros pixels ----------
const PLN=document.createElement('canvas');PLN.width=150;PLN.height=150;
const bruit=(x,y)=>{const f=(a,b)=>{const i=Math.floor(a),j=Math.floor(b),u=a-i,v=b-j,s=t=>t*t*(3-2*t),h=(m,n)=>al(((m%24)+24)%24,n);
  return (h(i,j)*(1-s(u))+h(i+1,j)*s(u))*(1-s(v))+(h(i,j+1)*(1-s(u))+h(i+1,j+1)*s(u))*s(v);};return f(x,y)*.6+f(x*2,y*2+7)*.3+f(x*4,y*4+3)*.1;};
let plAt=-1e9;
function planete(now){
  if(now-plAt<220)return PLN;plAt=now;const x=PLN.getContext('2d'),d=x.createImageData(150,150),p=d.data,rot=now/9000;
  const mer=[[14,38,82],[24,74,130],[44,120,176]],ter=[[38,74,58],[72,122,78],[140,168,104]];
  for(let j=0;j<150;j++)for(let i=0;i<150;i++){const u=(i-75)/70,v=(j-75)/70,r=u*u+v*v,o=(j*150+i)*4;
    if(r>1){if(r<1.13){p[o]=90;p[o+1]=200;p[o+2]=255;p[o+3]=Math.round(90*(1.13-r)/.13);}continue;}
    const z=Math.sqrt(1-r),lon=Math.atan2(u,z)*2.6+rot,lat=v*3.6+5,n=bruit(lon+20,lat),nu=bruit(lon*1.4+rot*.5+9,lat*2.2+11);
    const lum=Math.max(0,-u*.55-v*.45+z*.75)+((i+j)%2?.05:0),q=lum>.72?2:lum>.38?1:0;let c=(n>.5?ter:mer)[q];if(nu>.585)c=[[96,112,146],[176,194,220],[236,244,252]][q];
    const k=lum<.12?.35:1;p[o]=c[0]*k;p[o+1]=c[1]*k;p[o+2]=c[2]*k;p[o+3]=255;}
  x.putImageData(d,0,0);return PLN;
}
function espace(x,y,w,h,now,vit){R(ctx,x,y,w,h,N.nuit);
  for(let i=0;i<w*h/170;i++){const pr=al(i,3)>.8?2:1,sx=x+((al(i,1)*w+now/1000*vit*pr)%w),sy=y+al(i,2)*h,t=al(i,Math.floor(now/700));R(ctx,sx,sy,pr,pr,t>.85?'#ffffff':al(i,5)>.85?'#ffd9a0':'#8fa6d8');}}
function cargo(c,x,y,feu,now){const A=['......CC......','.....CWWC.....','.....CWWC.....','....BLLLLB....','....BLLLLB....','...BLLGGLLB...','...BLLGGLLB...','..BLLLLLLLLB..','OBBLLDLLDLLBBO','OBLLLDLLDLLLBO','OBLLLDLLDLLLBO','.BLLLLLLLLLLB.','.BDDLLLLLLDDB.','.BKKBLLLLBKKB.','..RR.BKKB.RR..','......RR......'];
  const K={C:'#1a5f80',W:'#8fe9ff',B:'#2c3447',L:'#c3cddd',G:'#ff9a3c',D:'#8794ab',O:'#ff5a4d',K:'#444f66',R:feu?(Math.floor(now/80)%2?'#fff0b0':'#ff9a3c'):'#5a3a3a'};
  A.forEach((r,j)=>[...r].forEach((k,i)=>{if(K[k])R(c,x-28+i*4,y-32+j*4,4,4,K[k]);}));
  if(feu)for(const d of [-14,0,14]){const h=10+hash(d,Math.floor(now/70))*16;R(c,x+d-3,y+30,6,h,'rgba(255,170,70,.85)');R(c,x+d-1,y+30,3,h*.6,'#fff4c8');}}
// ---------- la navette du -1 ----------
const gyro=(x,y,now,v)=>{const o=v&&Math.floor(now/250)%2;r(x-6,y,12,3,'#161b28');r(x-4,y-5,8,5,o?'#ffd9a0':v?'#ff8a2c':'#5a4636');if(v)halo(x,y-3,20,'rgba(255,150,50,A)',o?.7:.25);};
function navette(now,v){
  const K='#141a28',b=v?Math.round(Math.sin(now/500)*1.5)-7:0;r(-60,-3,126,5,'rgba(0,0,0,.4)');if(v)for(const x of [-34,26]){halo(x,-6,22,'rgba(95,224,255,A)',.7);}
  if(!v)for(const x of [-36,28]){r(x-2,-14,4,12,'#64738f');r(x-8,-4,16,4,'#8fa0bd');}
  cx.save();cx.translate(0,b);
  if(v)for(let i=0;i<5;i++){const l=8+Math.floor(now/60+i)%3*4;r(-70-l/2,-48+i*4,l,3,i%2?'#dff8ff':'#5fe0ff');}
  pf([[-58,-52],[-66,-94],[-46,-94],[-18,-56]],'#e07a2c',K);po([[-62,-92],[-50,-92],[-40,-78],[-59,-78]],'#ffb060');
  r(-70,-54,14,28,K);r(-68,-52,12,24,'#64738f');r(-68,-52,12,4,'#8fa0bd');for(let i=0;i<4;i++)r(-68,-44+i*5,12,1,'#313b50');
  pf([[-58,-60],[24,-64],[52,-54],[70,-36],[66,-26],[44,-16],[-46,-16],[-58,-26]],'#dfe6f0',K);po([[-56,-58],[24,-62],[48,-54],[-56,-50]],'#ffffff');po([[-58,-28],[66,-28],[44,-17],[-46,-17]],'#9fb0c8');po([[-58,-41],[69,-38],[70,-33],[-58,-33]],'#e07a2c');
  pf([[26,-60],[46,-53],[58,-43],[30,-43]],'#1c5a8a',K);po([[28,-58],[42,-53],[46,-48],[30,-48]],v?'#8fe8ff':'#3a6a8a');
  for(const x of [-42,-28,-14]){r(x,-52,8,8,K);r(x+1,-51,6,6,v?'#8fe8ff':'#3a5068');}r(6,-56,1,38,'#8fa0bd');r(18,-57,1,39,'#8fa0bd');r(9,-50,7,2,'#e07a2c');r(11,-53,2,8,'#e07a2c');
  pf([[-40,-22],[14,-22],[-8,-10],[-54,-10]],'#64738f',K);po([[-38,-21],[12,-21],[6,-18],[-42,-18]],'#a9b8d0');for(const x of [-38,22]){r(x-6,-14,16,6,K);if(v)r(x-4,-9,12,3,'#8ff0ff');}
  gyro(0,-64,now,v);cx.restore();r(-60,-14+b,3,12-b,'#46536d');robinet('#46536d','#8fa0bd');}
// ---------- les droïdes ----------
function droide(g,s,v){g.clearRect(0,0,64,64);const c=32,d=(s==='left'?-4:s==='right'?4:0),P=[['#e8ecf2','#aab4c4','#ff9a3c'],['#8fa0bd','#5a6a86','#5fe0ff'],['#d9c08a','#9a8250','#ff5a4d']][v%3];
  if(v%3===1){R(g,c-5,48,4,12,P[1]);R(g,c+1,48,4,12,P[1]);R(g,c-6,59,5,2,P[0]);R(g,c+1,59,5,2,P[0]);R(g,c-8,31,16,17,P[1]);R(g,c-7,31,14,16,P[0]);R(g,c-11,32,3,13,P[1]);R(g,c+8,32,3,13,P[1]);R(g,c-3,36,6,4,'#141a28');R(g,c-2,37,2,2,P[2]);R(g,c-7,16,14,13,P[1]);R(g,c-6,16,12,12,P[0]);R(g,c-2,29,4,2,P[1]);if(s!=='up'){R(g,c-5+d*.5,20,10,4,'#0c1220');R(g,c-3+d,21,2,2,P[2]);R(g,c+1+d,21,2,2,P[2]);}}
  else{const b=v%3===0;for(let i=0;i<20;i++){const l=b?10-Math.abs(i-9)*.35:9;R(g,c-l,34+i,l*2,1,i%7===6?P[1]:P[0]);R(g,c+l-3,34+i,3,1,P[1]);}for(let i=0;i<12;i++){const l=Math.min(9,3+i*1.1);R(g,c-l,21+i,l*2,1,P[0]);R(g,c+l-2,21+i,2,1,P[1]);}R(g,c-9,32,18,2,'#2a3348');if(s!=='up'){R(g,c-4+d,24,8,6,'#0c1220');R(g,c-2+d,25,4,4,P[2]);R(g,c-1+d,25,1,1,'#fff');}R(g,c-6,39,5,3,P[2]);R(g,c+1,39,4,3,'#2a3348');R(g,c-6,45,11,2,'#2a3348');R(g,c+4,14,1,8,b?P[1]:'#2a3348');R(g,c+3,12,3,3,P[2]);R(g,c-6,55,12,2,'#5fe0ff');R(g,c-4,57,8,2,'rgba(95,224,255,.6)');R(g,c-2,59,4,2,'rgba(95,224,255,.35)');}}
// les cabines des toilettes, passées en métal : dessinées à part, recopiées telles quelles entre deux rafraîchissements
function cabines(cd){const memo=new Map(),X=33*TS-8,Y=0,L=7*TS+8,HH=5*TS;return (n,o)=>{const k=o?o.tx+','+o.ty+','+o.dx:0;let m=memo.get(k);
  if(!m||n-m.at>1500||n<m.at){m=m||{b:document.createElement('canvas'),c:document.createElement('canvas')};for(const q of [m.b,m.c]){q.width=L;q.height=HH;}m.at=n+(memo.size*170);const s=ctx,a=m.b.getContext('2d');a.imageSmoothingEnabled=false;a.translate(-X,-Y);ctx=a;try{cd(n,o);}finally{ctx=s;}
    const f=m.c.getContext('2d');f.filter='grayscale(1) brightness(1.25) sepia(.35) hue-rotate(175deg) saturate(1.6)';f.drawImage(m.b,0,0);memo.set(k,m);}
  ctx.drawImage(m.c,X,Y);};}
UNI.ajoute({
 id:'orbite',ico:'🛰',label:'Orbite',sub:'station, droïdes et étoiles',
 desc:'Une station spatiale au-dessus d\'une planète : le pont et sa verrière, un équipage en combinaison, des agents droïdes, la Sentinelle qui veille et une navette pour les interventions.',
 fond:N.coque,or:'#ffb04a',encre:'rgba(205,228,255,.78)',ombre:'4,8,20',travee:2.6,
 enseigne:{text:'STATION ORBITE',bg:'#101828',accent:'#5fe0ff'},
 noms:{'CAFÉTÉRIA':'LA CANTINA','CAFÉ':'LA CANTINA','SERVEURS':'RÉACTEUR','SALLE DE RÉUNION':'LE CONSEIL','RÉUNION':'LE CONSEIL','PLATEAU TV':'HANGAR','TOILETTES':'SANITAIRES','BUREAU DU BOSS':'LA PASSERELLE','ENTRÉE':'SAS','OPEN SPACE':'LE PONT'},
 plaque:['#0c1220','#5fe0ff','#dfe9ff'],plaques:{'SALLE DE RÉUNION':[25.9,5.72],'PLATEAU TV':[31.9,5.72],'ENTRÉE':[38.7,7.72]},
 // les mots de la page (tx, 01-skin.js), accordés : la navette, la Sentinelle
 mots:[['le camion','la navette'],['Le camion','La navette'],['un camion','une navette'],['du camion','de la navette'],['son camion','sa navette'],['se ferme sur lui','se ferme sur elle'],['🚒','🛸'],
  ["de l'Œil",'de la Sentinelle'],["L'Œil",'La Sentinelle'],["l'Œil",'la Sentinelle'],['Gardien de tes PR','Gardienne de tes PR'],['gardien de tes PR','gardienne de tes PR'],['il ne regarde pas','elle ne regarde pas'],["ce qu'il surveille","ce qu'elle surveille"]],
 etages:{murs:['#161b28','#313b50','#46536d','#5fe0ff'],noms:{'-1':{ico:'🛸',nom:'le générateur'},1:{nom:'les ateliers'},2:{nom:'les transmissions'},3:{nom:'les retours de mission'},4:{nom:'le poste d\'observation'}}},
 // les couleurs écrites en dur dans les dessins de la page ; les autres bruns deviennent du métal, à la même lumière
 couleurs:{'#24352c':'#0c1a2a','#c0402f':'#46536d','#8e2a20':'#161b28','#d8604a':'#8fa0bd','#9a3224':'#313b50','#7a2218':'#222a3b','#5a160f':'#0c1220','#f0a090':'#5fe0ff','#5d5a54':'#313b50','#8a857a':'#8fa0bd','#3e3b36':'#161b28'},
 nuance(k){if(k.length!==7)return null;const [r,g,b]=rgbH(k),s=r?(r-b)/r:0,l=r*.3+g*.59+b*.11;
  if(!(r>g&&g>=b&&s>.2&&s<.72&&r-g<78&&l<170))return null;
  const a=[18,23,36],c=[143,160,189],t=Math.min(1,l/165);return '#'+a.map((x,i)=>Math.round(x+(c[i]-x)*t).toString(16).padStart(2,'0')).join('');},
 esprit:{tint:'rgba(95,224,255,.10)',lines:0,glow:'#5fe0ff',dark:'#141a28'},
 lumiere:{voile:'rgba(90,150,255,.16)',bord:'2,5,16',bordA:.45,appliques:['90,215,255,.30','60,170,255,.10','60,170,255','110,220,255,.24','110,220,255']},
 teintes:[...['desk','chair','tabler','laptop','sofa','lamp','copier','cooler','pedsink','sink'].map(k=>[k,k==='sofa'?'#1a1f38':'#10151f',k==='sofa'?'#7f8fd6':k==='chair'?'#8fa4c8':'#a9b8d2']),['planter','#141a26','#9fb0cc',true]],
 sol(c,x,y,f,px,py){const h=hash(x,y);
  if(f==='carpet'){ // le pont : grandes plaques de 2 × 2, joints, rivets
    R(c,px,py,TS,TS,h>.82?'#5d6a83':'#586580');const l=x%2===0,t=y%2===0;
    if(l){R(c,px,py,1,TS,'#3c475d');R(c,px+1,py,1,TS,'#6d7b96');}else R(c,px+31,py,1,TS,'#4a566e');
    if(t){R(c,px,py,TS,1,'#3c475d');R(c,px+(l?1:0),py+1,TS,1,'#6d7b96');}else R(c,px,py+31,TS,1,'#4a566e');
    if(l&&t){R(c,px+5,py+5,2,2,'#3c475d');R(c,px+5,py+5,1,1,'#8a99b6');}if(!l&&!t){R(c,px+25,py+25,2,2,'#3c475d');}
    if(hash(x>>1,y>>1)>.86&&l&&t)for(let i=0;i<5;i++)R(c,px+10,py+10+i*4,20,2,'#414d64');return;}
  if(f==='wood'){R(c,px,py,TS,TS,(x+y)%2?'#2b3a5c':'#273454');R(c,px,py,TS,1,'#1c2742');R(c,px,py,1,TS,'#1c2742');R(c,px+14,py+14,4,4,'#34507c');return;}
  if(f==='tiles'){R(c,px,py,TS,TS,(x+y)%2?'#5b4452':'#523c4b');R(c,px,py+31,TS,1,'#3c2b38');R(c,px+31,py,1,TS,'#3c2b38');if(h>.8){R(c,px+9,py+12,3,2,'#6d5463');R(c,px+20,py+22,2,2,'#432f3e');}return;}
  if(f==='wc'){R(c,px,py,TS,TS,(x+y)%2?'#a9bccd':'#bccddb');R(c,px,py+31,TS,1,'#8ba0b4');R(c,px+31,py,1,TS,'#8ba0b4');return;}
  if(f==='carpetB'){R(c,px,py,TS,TS,'#2a3350');for(let i=0;i<4;i++)for(let j=0;j<4;j++)if((i+j)%2)R(c,px+i*8,py+j*8,8,8,'#2d3757');return;}
  if(f==='server'){R(c,px,py,TS,TS,'#20283a');for(let i=0;i<4;i++){R(c,px+2+i*8,py+2,5,28,'#121826');R(c,px+2+i*8,py+2,5,1,'#33405a');}return;}
  if(f==='stage'){R(c,px,py,TS,TS,'#3a4254');R(c,px,py,1,TS,'#2c3342');R(c,px,py,TS,1,'#2c3342');return;}
  if(f==='mat'){R(c,px,py,TS,TS,'#3c475d');for(let i=-TS;i<TS;i+=12)for(let k=0;k<TS;k++){const a=i+k;for(let q=0;q<6;q++)if(a+q>=0&&a+q<TS)R(c,px+a+q,py+k,1,1,'#e0a92c');}R(c,px+5,py+5,22,22,'#2a3345');}
},
 sols(g){ // le chemin lumineux du sas à la passerelle, la piste d'envol du hangar
  for(let x=13.5;x<38.5;x+=.75)R(g,x*TS,7*TS-2,12,3,x%1.5?N.cy2:'#4fbfe0');
  // hangar : piste d'envol
  {
    g.strokeStyle='#e0a92c';g.lineWidth=2;g.beginPath();g.arc(30*TS,3.55*TS,42,0,7);g.stroke();g.strokeStyle='#5a6478';g.beginPath();g.arc(30*TS,3.55*TS,36,0,7);g.stroke();}},
 tapis(c,x,y,w,h){ // estrades à liseré lumineux
  R(c,x,y+4,w,h,'rgba(5,8,16,.35)');R(c,x,y,w,h,'#39445c');R(c,x+2,y+2,w-4,h-4,'#46536d');R(c,x+6,y+6,w-12,h-12,'#3d4962');
  for(let i=x+14;i<x+w-14;i+=12){R(c,i,y+2,8,2,N.cyan);R(c,i,y+h-4,8,2,N.cyan);}for(let j=y+14;j<y+h-14;j+=12){R(c,x+2,j,2,8,N.cy2);R(c,x+w-4,j,2,8,N.cy2);}},
 cap(c,px,py,x,y,{l,r,t,b}){R(c,px,py,TS,TS,N.coque);if((x*3+y)%4===0)R(c,px+8,py+8,16,16,'#1b2131');
  if(l){R(c,px,py,4,TS,N.c4);R(c,px,py,1,TS,N.c5);R(c,px+4,py,2,TS,N.nuit);}if(r){R(c,px+28,py,4,TS,N.c4);R(c,px+31,py,1,TS,N.c3);R(c,px+26,py,2,TS,N.nuit);}
  if(t){R(c,px,py,TS,4,N.c4);R(c,px,py,TS,1,N.c6);}if(b){R(c,px,py+28,TS,4,N.c4);}},
 face(c,px,py,x){R(c,px,py,TS,TS,N.c3);R(c,px,py+4,TS,20,N.c4);R(c,px+1,py+5,30,1,N.c5);R(c,px+31,py+4,1,20,N.c2);
  R(c,px,py+24,TS,8,N.c2);R(c,px,py+26,TS,2,N.cy2);if(x%2)R(c,px+4,py+26,24,2,N.cyan);
  if(x%3===0){R(c,px+7,py+9,18,10,N.c2);R(c,px+8,py+10,16,8,N.nuit);for(let i=0;i<4;i++)R(c,px+10+i*3,py+12+(i%2)*2,2,2,[N.vert,N.or,N.cyan,N.rouge][(x+i)%4]);}
  else if(x%3===1){R(c,px+5,py+8,3,14,N.c2);R(c,px+11,py+8,3,14,N.c2);R(c,px+6,py+8,1,14,N.c6);R(c,px+12,py+8,1,14,N.or);}
  R(c,px,py,TS,3,N.c5);R(c,px,py+3,TS,1,N.coque);},
 lampe:x=>x%4===2,lampeY:26,
 verre(c,px,py,i,f){if(f){R(c,px,py,TS,TS,N.c2);R(c,px+2,py+4,28,22,'#1d5f80');R(c,px+2,py+4,28,2,N.cyan);R(c,px+5+(i*7)%12,py+7,3,17,'#4fb4d6');R(c,px,py+28,TS,4,N.coque);}
  else{R(c,px+8,py,16,TS,N.c3);R(c,px+11,py,10,TS,'#2a8fb8');R(c,px+13,py,3,TS,'#8fe9ff');if(i%2)R(c,px+8,py,16,3,N.c5);}},
 seuil(c,x,y){R(c,x,y,28,4,N.or);for(let i=0;i<28;i+=8)R(c,x+2+i,y,4,4,N.coque);},
 baies:[[1.15,10.7],[18.15,8.7],[33.15,4.6]],
 // la planète dans la grande baie de la cantina, une autre station au loin dans la dernière
 baie(x,y,w,h,now){espace(x,y,w,h,now,2);if(w>300){ctx.imageSmoothingEnabled=false;ctx.drawImage(planete(now),x+w*.58,y+6,150,150);}
  else if(w>140&&w<200){R(ctx,x+90,y+10,14,14,'#c9b28a');R(ctx,x+88,y+13,18,8,'#c9b28a');R(ctx,x+93,y+13,4,3,'#9a845f');R(ctx,x+99,y+18,3,2,'#9a845f');R(ctx,x+80,y+17,34,2,'#e8d9b8');}},
 cadre(x,y,w,h,n){for(const [a,b,c,d] of [[x-3,y-3,w+6,3],[x-3,y+h,w+6,3],[x-3,y,3,h],[x+w,y,3,h]])R(ctx,a,b,c,d,N.c5);R(ctx,x-3,y+h+2,w+6,1,N.coque);for(let i=1;i<n;i++)R(ctx,x+i*w/n-2,y,4,h,N.c4);R(ctx,x,y,w,1,'#aef0ff');},
 horloge(t){const x=LAYOUT.clock[0]*TS-54,y=LAYOUT.clock[1]*TS+8;R(ctx,x,y,48,18,N.c2);R(ctx,x+2,y+2,44,14,N.nuit);ctx.font=`bold 12px ${FONT_MONO}`;ctx.fillStyle=N.cyan;ctx.fillText(hm(t),x+6,y+13);},
 trone(c,px,py){px=Math.round(px);py=Math.round(py);R(c,px-20,py+30,40,4,'rgba(4,8,20,.4)');R(c,px-19,py-3,38,34,N.coque);R(c,px-17,py-1,34,30,'#8a2f38');R(c,px-17,py-1,34,3,'#c2505a');R(c,px-10,py+4,20,22,'#6d222b');R(c,px-2,py+4,4,22,'#8a2f38');
  for(const s of [-1,1]){const a=s<0?px-25:px+17;R(c,a,py+11,8,20,N.c2);R(c,a+1,py+11,6,4,N.c5);R(c,a+2,py+12,2,2,N.cyan);R(c,a+5,py+12,1,2,N.rouge);}},
 meubles:F=>({
  meeting_table:[{y:3*TS,fixed:true,draw:()=>{const x=19*TS,y=3*TS-10;R(ctx,x+4,y+34,216,6,'rgba(4,8,20,.45)');R(ctx,x+6,y,212,36,N.coque);R(ctx,x,y+5,224,26,N.coque);R(ctx,x+7,y+1,210,28,N.c4);R(ctx,x+2,y+6,220,18,N.c4);R(ctx,x+7,y+1,210,2,N.c6);R(ctx,x+12,y+6,200,16,'#1d2940');R(ctx,x+12,y+6,200,1,N.cyan);R(ctx,x+12,y+21,200,1,N.cyan);}},
 {y:3*TS+30,draw:now=>{const cx=22.5*TS,cy=3*TS-14,r=22; // l'hologramme au milieu de la table
  ctx.save();ctx.globalAlpha=.16;ctx.fillStyle=N.cyan;ctx.beginPath();ctx.moveTo(cx-8,cy+26);ctx.lineTo(cx-30,cy-22);ctx.lineTo(cx+30,cy-22);ctx.lineTo(cx+8,cy+26);ctx.fill();ctx.restore();
  for(let j=-r;j<=r;j+=2)for(let i=-r;i<=r;i+=2){const d=i*i+j*j;if(d>r*r)continue;const z=Math.sqrt(1-d/(r*r)),n=bruit(Math.atan2(i/r,z)*2+now/2500+30,j/r*2.4+4);if(d>(r-3)*(r-3)||n>.52)R(ctx,cx+i,cy+j,2,(j/2+Math.floor(now/90))%4?1:2,d>(r-3)*(r-3)?'rgba(160,240,255,.9)':'rgba(95,224,255,.75)');}
  const a=now/1400;R(ctx,cx+Math.cos(a)*32,cy+Math.sin(a)*9,3,3,N.or);lueur(cx,cy,52,'rgba(60,190,255,.30)');}}],
  server_rack:[{y:2*TS+20,draw:(now,o)=>{const px=13*TS+2,py=TS+4,k=.6+.4*Math.sin(now/420+o.tx); // une colonne du réacteur
  R(ctx,px-1,py-1,30,62,N.nuit);R(ctx,px,py,28,60,N.c3);R(ctx,px,py,28,8,N.c5);R(ctx,px,py+50,28,10,N.c4);R(ctx,px+4,py+9,20,40,'#0b2436');
  for(let i=0;i<20;i++){const q=(i*2+now/60)%40;R(ctx,px+6,py+9+q,16,1,i%2?'#38c8f0':'#c8f8ff');}R(ctx,px+11,py+9,6,40,`rgba(235,255,255,${(.5*k+.3).toFixed(2)})`);
  for(const y of [18,32])R(ctx,px+2,py+y,24,2,N.c4);R(ctx,px+3,py+54,3,2,N.vert);R(ctx,px+8,py+54,3,2,N.or);lueur(px+14,py+30,46,`rgba(70,210,255,${(.34*k).toFixed(2)})`);}}],
  counter:[{y:2*TS+29.5,fixed:true,draw:()=>{const x=2*TS,y=2*TS-22;R(ctx,x-1,y,194,46,N.coque);R(ctx,x,y+1,192,15,'#7b8aa8');R(ctx,x,y+1,192,2,'#c4d2ea');R(ctx,x,y+18,192,26,'#2c2438');
  for(let i=0;i<8;i++){R(ctx,x+4+i*24,y+22,18,18,'#3b3049');R(ctx,x+4+i*24,y+22,18,1,'#5a4a6c');}R(ctx,x,y+17,192,2,'#ff6ac1');}},
 {y:2*TS+30,draw:now=>{const y=2*TS-20,co=['#6dffa8','#ff6ac1','#ffb04a','#5fe0ff','#b48bff','#ff5a4d'];
  for(let i=0;i<11;i++){const x=2*TS+58+i*11,h=8+hash(i,4)*7;R(ctx,x,y+4-h,6,h+2,N.coque);R(ctx,x+1,y+5-h,4,h,co[i%6]);R(ctx,x+2,y+2-h,2,3,'#dfe9fa');R(ctx,x+1,y+6-h,1,h-3,'rgba(255,255,255,.55)');}
  const m=3*TS-18;R(ctx,m,y-14,26,24,N.coque);R(ctx,m+1,y-13,24,22,N.c5);R(ctx,m+4,y-9,18,8,N.nuit);R(ctx,m+6,y-7,(now/200)%14,3,N.vert);R(ctx,m+9,y+2,8,6,N.nuit);
  lueur(5*TS,2*TS+2,90,'rgba(255,80,180,.16)');}}],
  fridge:[{y:2*TS+30,draw:now=>{const x=TS+2,y=TS+2;R(ctx,x,y,28,60,N.coque);R(ctx,x+1,y+1,26,58,N.c5);R(ctx,x+1,y+1,26,2,N.c6);R(ctx,x+4,y+7,20,26,'#12304a');for(let i=0;i<6;i++)R(ctx,x+6+(i%3)*6,y+10+(i>2?12:0),4,8,['#6dffa8','#ffb04a','#ff6ac1'][i%3]);R(ctx,x+6,y+40,16,10,N.nuit);R(ctx,x+19,y+36,3,2,Math.floor(now/700)%2?N.vert:N.c3);}}],
  kitchen_table:[{y:6*TS,fixed:true,draw:()=>{const x=4*TS+2,y=6*TS-14;R(ctx,x+8,y+28,44,6,'rgba(4,8,20,.4)');R(ctx,x+24,y+18,12,14,N.c2);R(ctx,x+4,y,52,24,N.coque);R(ctx,x,y+5,60,14,N.coque);R(ctx,x+5,y+1,50,20,'#8796b3');R(ctx,x+1,y+6,58,11,'#8796b3');R(ctx,x+5,y+1,50,2,'#c4d2ea');R(ctx,x+24,y+6,12,8,'#ff9a3c');R(ctx,x+27,y+7,6,5,'#ffe2a8');R(ctx,x+12,y+8,5,6,N.cyan);R(ctx,x+43,y+9,5,6,'#6dffa8');}}],
  studio:[{y:3*TS+20,draw:now=>{const v=vol();if(!v){R(ctx,30*TS-24,4*TS+12,48,6,'rgba(4,8,20,.45)');cargo(ctx,30*TS,3.5*TS,false,now);return;}
   const k=(now/5200)%1,b=k<.35?0:(k-.35)/.65;R(ctx,30*TS-20+b*8,4*TS+12,40-b*24,6,`rgba(4,8,20,${.45*(1-b)})`);
   ctx.save();ctx.globalAlpha=b>.8?(1-b)*5:1;cargo(ctx,30*TS+(k<.35?(Math.floor(now/60)%2):0),3.5*TS-b*60,true,now);ctx.restore();lueur(30*TS,3.7*TS,70,'rgba(255,150,60,.35)');}},
 {y:4*TS+29,fixed:true,draw:()=>{for(const [x,y,c] of [[28*TS+3,4*TS+8,'#b5803a'],[28*TS+3,4*TS-8,'#5f7f9a'],[31*TS+12,4*TS+8,'#5f7f9a']]){R(ctx,x,y,17,16,N.coque);R(ctx,x+1,y+1,15,14,c);R(ctx,x+1,y+1,15,2,'rgba(255,255,255,.35)');R(ctx,x+7,y+1,3,14,'rgba(0,0,0,.25)');}}},
 // la verrière du pont : la planète passe sous les pieds
 {y:-2,std:true,draw:now=>{const x=28.6*TS,y=7.55*TS,w=8.6*TS,h=3.7*TS,p=(q,e)=>{ctx.beginPath();ctx.moveTo(x+e+q,y+q);ctx.lineTo(x+w-e-q,y+q);ctx.lineTo(x+w-q,y+e+q);ctx.lineTo(x+w-q,y+h-e-q);ctx.lineTo(x+w-e-q,y+h-q);ctx.lineTo(x+e+q,y+h-q);ctx.lineTo(x+q,y+h-e-q);ctx.lineTo(x+q,y+e+q);ctx.closePath();};
   ctx.save();ctx.fillStyle='#2c3447';p(-7,26);ctx.fill();ctx.fillStyle='#8f9fbd';p(-5,26);ctx.fill();ctx.fillStyle='#46536d';p(-3,26);ctx.fill();p(2,24);ctx.clip();espace(x,y,w,h,now,1);
   ctx.imageSmoothingEnabled=false;ctx.drawImage(planete(now),x+w*.5-112,y-8,225,225);
   if(vol()){const k=(now/5200)%1;if(k>.3){const q=(k-.3)/.7;ctx.save();ctx.translate(x+w*(.08+q*.95),y+h*(.85-q*.7));ctx.rotate(1.15);ctx.scale(.6,.6);cargo(ctx,0,0,true,now);ctx.restore();}}
   ctx.fillStyle='rgba(150,220,255,.07)';ctx.fillRect(x,y,w,h);ctx.strokeStyle='rgba(120,150,190,.55)';ctx.lineWidth=3;for(let i=1;i<4;i++){ctx.beginPath();ctx.moveTo(x+i*w/4,y);ctx.lineTo(x+i*w/4,y+h);ctx.stroke();}
   ctx.strokeStyle='rgba(220,245,255,.22)';ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(x+30,y+h);ctx.lineTo(x+90,y);ctx.stroke();ctx.restore();
   for(let i=0;i<12;i++)R(ctx,x+30+i*(w-64)/11,y-5,4,2,Math.floor(now/260)%12===i?'#ffffff':N.cy2);}}],
  toilets:F.toilets.items.map((it,i)=>i===1?{...it,draw:cabines(it.draw)}:it),
  boss_desk:[...F.boss_desk.items,{y:9*TS+.4,std:true,draw:now=>{const x=21*TS+4,y=9*TS+19;for(let i=0;i<11;i++)R(ctx,x+i*8,y,5,2,hash(i,Math.floor(now/500))>.4?N.cyan:N.cy2);
  for(const s of [20*TS-18,24*TS+6]){R(ctx,s,8*TS+18,28,22,N.coque);R(ctx,s+1,8*TS+19,26,20,N.c3);R(ctx,s+3,8*TS+21,22,11,N.nuit);for(let i=0;i<6;i++){const h=2+hash(i+s,Math.floor(now/400))*8;R(ctx,s+5+i*3,8*TS+31-h,2,h,i%3?N.cyan:N.or);}R(ctx,s+4,8*TS+34,20,2,N.c5);}}}]}),
 dessus(){},
 // t : le haut du crâne ; v : une variante par personne ; ag : un agent (un droïde) ; h : le haut des cheveux
 tenue(g,t,s,v,ag,h){if(ag)return droide(g,s,v);const k=[['#8a93a8','#eef2f8','#ff8a3c'],['#7a3a14','#f08a3c','#eef2f8'],['#1c2c54','#5a7ac0','#5fe0ff'],['#5a1c24','#c8505a','#ffd24a']][v%4];
    // la combinaison : col, ceinture, fermeture devant ; réserve d'air dans le dos
    robe(g,t,{robe:k});sur(g,()=>{R(g,18,t+20,28,2,k[2]);R(g,18,t+31,28,2,k[2]);if(s==='down'){R(g,31.5,t+22,1,9,k[2]);R(g,26,t+24,4,3,'#5fe0ff');}});
    if(s==='up'){R(g,26,t+22,12,10,'#2a3348');R(g,27,t+23,10,8,'#aab4c4');R(g,29,t+24,2,6,k[2]);R(g,33,t+24,2,6,k[2]);}
    else if(s!=='down'){const p=g.getImageData(0,20+t+26,64,1).data;let a=99,b=0;for(let x=0;x<64;x++)if(p[x*4+3]>90){a=Math.min(a,x);b=x;}const x=s==='left'?b:a-4;R(g,x,t+22,5,10,'#2a3348');R(g,x+1,t+23,3,8,'#aab4c4');}
    if(v%3===0){const H=Math.max(t-3,h)-1,y1=t+9;if(s==='down'||s==='up'){for(let x=20;x<44;x++){const y=H+(y1-H)*(1-Math.sqrt(Math.max(0,1-Math.pow((x-31.5)/12,2))));R(g,x,Math.round(y),1,x<22||x>41?4:2,'#2a3348');}for(const x of [19,41]){R(g,x,t+8,4,7,'#2a3348');R(g,x+1,t+9,2,5,k[2]);}if(s==='down'){R(g,22,t+16,5,1,'#2a3348');R(g,26,t+16,2,1,'#5fe0ff');}}
      else{const e=s==='left'?33:28;R(g,e,H,2,t+8-H,'#2a3348');R(g,e-2,t+7,6,8,'#2a3348');R(g,e-1,t+8,4,6,k[2]);R(g,s==='left'?25:33,t+16,7,1,'#2a3348');R(g,s==='left'?24:39,t+16,2,1,'#5fe0ff');}}},
 // une planche fournie : la chemise du saxophoniste passe à l'orange de l'équipage ; un corps sans casque prend la combinaison,
 // posée au cou (la ligne la plus étroite sous la tête)
 fournie(g,h,s,nom,bord){
  const d=g.getImageData(0,20,64,64),p=d.data;
  if(nom==='boss_sax'){for(let y=h+17;y<64;y++)for(let x=0;x<64;x++){const o=(y*64+x)*4,m=Math.max(p[o],p[o+1],p[o+2]),n=Math.min(p[o],p[o+1],p[o+2]);if(p[o+3]>=90&&n>115&&m-n<38)[240,138,60].forEach((q,i)=>p[o+i]=q*m/235);}g.putImageData(d,0,20);return;}
  if(bord===7)return;
  let cou=h+20,l=99;for(let y=h+14;y<h+30;y++){let n=0;for(let x=0;x<64;x++)if(p[(y*64+x)*4+3]>90)n++;if(n&&n<l){l=n;cou=y;}}
  const v=nom.length%2,k=v?'#eef2f8':'#5fe0ff';robe(g,cou-19,{robe:v?['#7a3a14','#f08a3c']:['#1c2c54','#5a7ac0']});sur(g,()=>{R(g,14,cou+1,36,2,k);R(g,14,cou+14,36,2,k);});},
 veilleur:{place:[15,18.3],lueur:'95,224,255',alerte:'255,150,90',corps(x,y,e){ // un mât, ses anneaux, une tête d'observation
   ovale(x,y-4,34,10,'#0c1220');ovale(x,y-7,32,9,'#46536d');ovale(x,y-9,28,7,'#64738f');for(let i=0;i<10;i++)R(ctx,x-24+i*5,y-10,3,2,i%2?'#ffb04a':'#1a1d26');
   for(let j=y-14;j>e+26;j-=2){const l=12+(j-e)/22;R(ctx,x-l/2-1,j,l+2,2,'#0c1220');R(ctx,x-l/2,j,l,2,'#46536d');R(ctx,x-l/2,j,3,2,'#8fa0bd');R(ctx,x+l/2-3,j,3,2,'#222a3b');}
   for(let k=0;k<4;k++){const j=y-46-k*36;R(ctx,x-14,j,28,6,'#222a3b');R(ctx,x-13,j,26,2,'#8fa0bd');R(ctx,x-9,j+3,18,2,'#5fe0ff');}
   R(ctx,x-18,e+20,36,8,'#222a3b');R(ctx,x-17,e+20,34,2,'#8fa0bd');ovale(x,e,30,26,'#0c1220');ovale(x,e,28,24,'#64738f');ovale(x-2,e-3,24,19,'#8fa0bd');for(const d of [-1,1]){R(ctx,x+d*31-3,e-12,6,24,'#46536d');R(ctx,x+d*31-3,e-12,6,2,'#8fa0bd');}R(ctx,x+10,e-46,2,24,'#8fa0bd');R(ctx,x+7,e-49,8,5,'#ff5a4d');},
  regard(x,y,tx,ty,k){ovale(x,y,19,17,'#0c1220');if(k==null){R(ctx,x-13,y-1,26,3,'#2a8fb8');return;}const [a,b]=vers(x,y,tx,ty,7,6),c=k>.6?'#ff5a4d':k>.3?'#ffb04a':'#5fe0ff';ovale(x+a,y+b,11,11,'#2a3348');ovale(x+a,y+b,9,9,c);ovale(x+a,y+b,4,4,'#fff');R(ctx,x+a-6,y+b-6,3,3,'#fff');lueur(x+a,y+b,44,k>.6?'rgba(255,90,77,.5)':'rgba(95,224,255,.45)');}},
 vehicule:navette,
 // les portes du hangar
 rideau(z,k){const d=z.door,x=Math.round(d.x),y=Math.round(d.y),w=Math.round(d.w),H=Math.round(d.h),q=Math.round(d.h*k);if(q<=0)return;const y0=y+q-H,m=x+w/2;ctx.save();ctx.beginPath();ctx.rect(x,y,w,q);ctx.clip();
  R(ctx,x,y0,w,H,'#313b50');for(let j=0;j<H;j+=28){R(ctx,x+2,y0+j+2,w/2-4,24,j%56?'#46536d':'#3c4860');R(ctx,m+2,y0+j+2,w/2-4,24,j%56?'#46536d':'#3c4860');R(ctx,x+2,y0+j+2,w-4,1,'#64738f');for(const a of [x+6,m-9,m+6,x+w-9])R(ctx,a,y0+j+12,3,3,'#161b28');}
    R(ctx,m-3,y0,6,H,'#0c1220');for(let j=0;j<H;j+=8)R(ctx,m-1,y0+j,2,5,Math.floor(performance.now()/160+j/8)%8?'#2a8fb8':'#dff8ff');for(const s of [-1,1])for(let i=0;i<5;i++)for(let j=0;j<16;j++)R(ctx,m+s*(18+i*14)-4+j/2,y0+H-26+j,8,1,'#ffb04a');
    ctx.fillStyle='#8fa0bd';ctx.beginPath();ctx.arc(m,y0+H*.42,24,0,7);ctx.fill();ctx.fillStyle='#161b28';ctx.beginPath();ctx.arc(m,y0+H*.42,20,0,7);ctx.fill();ctx.fillStyle='#5fe0ff';ctx.beginPath();ctx.arc(m,y0+H*.42,8,0,7);ctx.fill();
  ctx.restore();R(ctx,x,y+q-4,w,4,'#8fa0bd');},
 combles:{sol(){const now=REDUCED_MOTION?0:performance.now(),WP=Math.round(CB_WALL*CB_S);
   cbPx1(c=>{for(let y=Math.floor(WP/32);y*32<AT_H;y++)for(let x=0;x*32<AT_W;x++)drawFloor(c,x,y,x>12&&x<27?'carpet':'server');
    for(let x=0;x*32<AT_W;x++)for(let y=0;y*32<WP;y++){R(c,x*32,y*32,32,32,'#313b50');R(c,x*32+1,y*32+1,30,30,(x+y)%2?'#3c4860':'#46536d');R(c,x*32+1,y*32+1,30,1,'#64738f');}
    R(c,0,WP-8,AT_W,8,'#161b28');R(c,0,WP-8,AT_W,2,'#5fe0ff');for(let i=0;i<8;i++)R(c,0,WP+i,AT_W,1,`rgba(6,6,12,${(.4-i*.05).toFixed(2)})`);});
   const X=CB_VW/2,Y=CB_WALL+(CB_VH-CB_WALL)*.47; // au sol, l'anneau de navigation
   for(const [q,c] of [[1,'#161b28'],[.985,'#5fe0ff'],[.965,'#222a3b']]){ctx.fillStyle=c;ctx.beginPath();ctx.ellipse(X,Y,270*q,190*q,0,0,7);ctx.fill();}
   ctx.save();ctx.beginPath();ctx.ellipse(X,Y,254,178,0,0,7);ctx.clip();const g0=ctx.createLinearGradient(0,Y-180,0,Y+180);g0.addColorStop(0,'#070a1c');g0.addColorStop(1,'#12204a');ctx.fillStyle=g0;ctx.fillRect(X-256,Y-180,512,360);
   for(let i=0;i<2048;i++)R(ctx,X-256+al(i,1)*512,Y-180+al(i,2)*360,al(i,3)>.9?2:1,al(i,3)>.9?2:1,al(i,Math.floor(now/700))>.85?'#fff':'#9fb0e0');
   ctx.strokeStyle='rgba(95,224,255,.4)';ctx.lineWidth=1;for(const q of [.5,.7,.86]){ctx.beginPath();ctx.ellipse(X,Y,254*q,178*q,0,0,7);ctx.stroke();}
   for(let i=0;i<5;i++){const a=now/(9000+i*5000)+i*1.7,q=[.5,.7,.86][i%3];ctx.fillStyle=['#e0a050','#7fb0e8','#d87a5a','#9ad0a8','#e8dca0'][i];ctx.beginPath();ctx.arc(X+Math.cos(a)*254*q,Y+Math.sin(a)*178*q,5+i%3*2,0,7);ctx.fill();}ctx.restore();},
  lucarne(){const x=606,y=14,w=106,H=98;R(ctx,x-6,y-6,w+12,H+12,'#161b28');R(ctx,x-4,y-4,w+8,H+8,'#8fa0bd');vue(x,y,w,H);R(ctx,x+w/2-2,y,4,H,'#8fa0bd');}},
 paysage(g,L,H,e,n,now,mx){R(g,0,0,L,H,'#070a14');for(let c=0;c<3;c++)for(let i=0;i<70;i++){const s=2+c;R(g,((al(i,c+1)*L+mx*(c+1)*6)%L+L)%L,((al(i,c+4)*H+e*H*.05*(c+1))%H+H)%H,s,s,i%7?'#8fa6d8':'#ffd9a0');}
   const r=H*(.95-Math.max(0,e)*.09),X=L*.5+mx*10,Y=H*1.25+e*H*.04;for(const [k,c] of [[1.05,'rgba(95,200,255,.25)'],[1,'#1c4a82'],[.93,'#2c74b0']]){g.fillStyle=c;g.beginPath();g.arc(X,Y,r*k,0,7);g.fill();}g.save();g.beginPath();g.arc(X,Y,r*.98,0,7);g.clip();for(let i=0;i<60;i++)R(g,((al(i,11)*2*r+now/160)%(2*r))+X-r,Y-r+al(i,12)*r,60+al(i,13)*90,14,i%3?'rgba(236,244,252,.55)':'#4a8a5a');g.restore();
   for(let i=0;i<4;i++){const x=(al(i,20)*L+now/(18+i*9))%(L+200)-100,y=H*(.12+al(i,21)*.7)+e*H*.2*(1+i*.2);R(g,x,y,42,12,'#8fa0bd');R(g,x+30,y-6,18,24,'#64738f');R(g,x-16,y+3,16,6,'#ffb04a');R(g,x+48,y+3,6,6,'#5fe0ff');}
   sousSol(g,L,H,e,['#161b28','#222a3b','#313b50','#5fe0ff'],y=>{for(let i=0;i<9;i++){R(g,0,y+60+i*90,L,18,'#46536d');R(g,((now/6+i*200)%L),y+66+i*90,60,6,'#5fe0ff');}});},
 fonctions(){const wh=wearsHat;return {wearsHat:c=>famOf(c)==='wf'||wh(c)};}, // pas de chapeau de fête sur un droïde
});
})();
