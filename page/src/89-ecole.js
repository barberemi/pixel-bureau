// ---------- l'univers « L'école des Sortilèges » : un château de sorciers (posé par 88-univers.js) ----------
// Au RDC la grande salle, ses chandelles et ses tapis de maison, la taverne, les potions, la volière ; aux étages les
// cachots, les sortilèges, la bibliothèque, les corrections, la tour d'astronomie. Les agents sont des fantômes, l'équipe
// des sorciers ; le Grand-duc veille à la place de l'Œil, un dragon part en intervention à la place du camion.
(()=>{
const {al,lueur,motif,flamme,vol,nuit,robe,COIFFE,crete,tour,fondu,etoiles,sousSol,vue,cx,r,el,po,pf,ef,tube,robinet,ovale,vers}=UNI.outils;
const MAISONS=[['#8e2230','#e8b84a'],['#1f6b4a','#c9d4d8'],['#27478f','#c98d4e'],['#c79a24','#2b2620'],['#6a3a8c','#e6d6f2'],['#8a4a1e','#f0d9a0']];
const pierre=(c,px,py,x,y,t)=>{R(c,px,py,TS,TS,t[0]);for(let j=0;j<4;j++){const d=j%2?0:10;for(let i=-1;i<3;i++){const a=px+Math.max(0,i*20+d),b=px+Math.min(32,i*20+d+19);if(b<=a)continue;R(c,a,py+j*8,b-a,7,al(x*3+i,y*5+j)>.6?t[1]:t[2]);R(c,a,py+j*8,b-a,1,t[3]);}}};
const planches=(c,px,py,x,y,a,b)=>{for(let j=0;j<4;j++){R(c,px,py+j*8,TS,8,al(x>>1,y*4+j)>.5?a:b);R(c,px,py+j*8+7,TS,1,'rgba(20,8,2,.45)');if(al(x,y*4+j)>.7)R(c,px+al(x,j)*28,py+j*8,1,7,'rgba(20,8,2,.4)');}};
const LIVRES=['#8e2230','#1f6b4a','#27478f','#c79a24','#6a3a8c','#b8a88a'];
const etagere=(c,x,y,w,h)=>{R(c,x-1,y-1,w+2,h+2,'#1c0f08');R(c,x,y,w,h,'#5b361d');for(let j=0;j<h-8;j+=13){R(c,x+2,y+3+j,w-4,10,'#22120a');for(let i=0;i<w-6;i+=4){const k=6+al(i+x,j)*4;R(c,x+3+i,y+13+j-k,3,k,LIVRES[Math.floor(al(i,j+x)*6)]);R(c,x+3+i,y+15+j-k,3,1,'rgba(255,230,160,.5)');}}};
const HIB=['..KKKKKK..','.KBBBBBBK.','KBWWBBWWBK','KBWYBBYWBK','KBBBOOBBBK','KBCCCCCCBK','KBCBCCBCBK','KBBCCCCBBK','.KBBBBBBK.','..KO..OK..'],V1=['KK......KK','BBK.KK.KBB','CBBKBBKBBC','.CBBWWBBC.','..CBYYBC..','...BCCB...','...CBBC...','....CC....'],V2=['..........','....KK....','...KBBK...','.KBBWWBBK.','KBBBYYBBBK','BCCBCCBCCB','CC.CBBC.CC','....CC....'];
const HK=(b,c)=>({K:'#24160e',B:b,C:c,W:'#fff6e0',Y:'#f2b52c',O:'#d9822b'});
const hibou=(x,y,b,c,s=2)=>motif(ctx,HIB,HK(b,c),x,y,s);
const route=k=>{const P=[[30,3.4],[30,6.4],[33,12],[24,14.5],[12,13],[10,9],[18,6.8],[22.5,8.2]],i=Math.min(P.length-2,Math.floor(k*(P.length-1))),u=k*(P.length-1)-i,s=u*u*(3-2*u);return [P[i][0]+(P[i+1][0]-P[i][0])*s,P[i][1]+(P[i+1][1]-P[i][1])*s];};
const SABLE=['#d8404e','#3fb07a','#4f7ae0','#f0c040'];
function dragon(now,v){ // une flamme de vapeur au travail, endormi en panne
  const K='#0f2a24',C='#2f8a68',H='#58c08c',B='#d8c98a',b=v?Math.sin(now/700)*1.5:Math.sin(now/1500)*1;r(-70,-3,142,5,'rgba(0,0,0,.4)');
  tube([[-34,-18],[-62,-8],[-74,-30],[-60,-46]],9,3,C,K,H);pf([[-66,-44],[-58,-60],[-52,-44]],'#d9843a',K);
  ef(-6,-26-b,42,23+b/2,C,K);el(-12,-34-b,28,11,H);el(-10,-33-b,26,9,C);el(2,-14,30,9,B);for(let i=0;i<6;i++)r(-20+i*9,-20,2,13,'#b3a262');
  for(let i=0;i<9;i++)r(-34+(i*17)%52,-40+(i*11)%22-b,4,2,i%2?H:'#236e54');
  for(let i=0;i<6;i++){const x=-38+i*11,y=-46-Math.sin((i+1)/7*3.14)*7-b;pf([[x-4,y+6],[x,y-4],[x+5,y+6]],'#d9843a',K);}
  const w=v?Math.sin(now/420)*5:-4;pf([[-2,-38],[-20,-78-w],[-30,-70-w],[-42,-72-w],[-44,-60-w],[-54,-54-w],[-44,-40],[-24,-32]],'#236e54',K);po([[-6,-40],[-20,-73-w],[-30,-64-w],[-24,-38]],'#3a9c78');for(const [x,y] of [[-20,-76],[-41,-70],[-52,-54]])for(let t=0;t<1;t+=.06)r(Math.round(-4+(x+4)*t),Math.round(-38+(y-w+38)*t),2,2,K);
  for(const x of [-26,20]){ef(x,-10,11,9,C,K);el(x-2,-14,6,3,H);r(x-6,-4,20,4,K);for(let i=0;i<3;i++)r(x-3+i*6,-4,4,3,'#f1ead2');}
  const hx=v?52:54,hy=v?-70+b:-13;tube(v?[[22,-30],[44,-30],[26,-62],[44,hy]]:[[22,-28],[44,-34],[40,-14],[48,hy]],12,7,C,K,H);
  if(v){r(24,-46,22,5,'#8a5a18');r(24,-46,22,3,'#f0c04a');pf([[30,-41],[42,-41],[42,-33],[36,-28],[30,-33]],'#8e2230','#f0c04a');}
  pf([[hx-8,hy-6],[hx-22,hy-18],[hx-14,hy-4]],B,K);ef(hx-2,hy,11,9,C,K);pf([[hx+2,hy-6],[hx+20,hy-3],[hx+21,hy+5],[hx+2,hy+8]],C,K);r(hx+3,hy+3,18,2,K);r(hx-6,hy-7,12,2,H);r(hx+17,hy-3,2,2,K);
  if(v){r(hx+1,hy-5,5,5,'#ffe27a');r(hx+3,hy-5,2,5,'#1a0c06');for(let i=0;i<4;i++){const k=(now/1500+i/4)%1;cx.globalAlpha=(1-k)*.7;el(hx+22+k*12,hy-3-k*26,2+k*5,2+k*5,'#dff2ff');}cx.globalAlpha=1;}
  else{r(hx+1,hy-2,6,2,K);const k=Math.floor(now/700)%3;for(let i=0;i<=k;i++){const x=hx+4+i*6,y=hy-20-i*10,s=4+i;r(x,y,s,1,'#dff2ff');r(x,y+s,s,1,'#dff2ff');for(let q=0;q<s;q++)r(x+s-1-q,y+q,1,1,'#dff2ff');}}
  robinet('#a8762a','#f0c04a');}
// le ciel de la carte des Combles : bleu le jour, violet la nuit
function ciel(x,y,w,H,now){const q=ctx.createLinearGradient(0,y,0,y+H),J=daylight(T).k>.6;q.addColorStop(0,J?'#2f5f9c':'#070a1c');q.addColorStop(1,J?'#7fa8d0':'#3b2f78');ctx.fillStyle=q;ctx.fillRect(x,y,w,H);
  for(let i=0;i<w*H/90;i++)R(ctx,x+al(i,1)*w,y+al(i,2)*H,al(i,3)>.9?2:1,al(i,3)>.9?2:1,al(i,Math.floor(now/700))>.85?'#fff':J?'#ffe6a0':'#9fb0e0');}
// un tonneau à la place de la fontaine à eau
function tonneau(){const c=document.createElement('canvas');c.width=64;c.height=64;const q=c.getContext('2d'),x=48,y=60;for(let i=0;i<34;i+=2){const l=22+Math.sin(i/34*3.14)*7,f=i%12<3;R(q,x-l/2-1,y-i-2,l+2,2,'#24140a');R(q,x-l/2,y-i-2,l,2,f?'#4a4c5a':'#8a5a34');R(q,x-l/2+3,y-i-2,3,2,f?'#8b8294':'#b07a48');}
  R(q,x-10,y-37,20,4,'#4f9fc0');R(q,x-10,y-37,20,1,'#bfe6f2');R(q,x-2,y-14,4,6,'#d9a83a');c.complete=true;c.naturalWidth=c.naturalHeight=64;return c;}
UNI.ajoute({
 id:'ecole',ico:'🧙',label:'L\'école des Sortilèges',sub:'château, chandelles et fantômes',
 desc:'Un château de sorciers : la grande salle et ses chandelles, des robes et des chapeaux pointus, des agents fantômes, le Grand-duc qui veille et un dragon pour les interventions.',
 fond:'#120f18',or:'#d9a83a',encre:'rgba(255,236,196,.78)',ombre:'10,8,6',travee:1.35,
 enseigne:{text:"L'ÉCOLE",bg:'#5a1420',accent:'#e8b84a'},
 noms:{'CAFÉTÉRIA':'LA TAVERNE','CAFÉ':'LA TAVERNE','SERVEURS':'LA RÉSERVE','SALLE DE RÉUNION':'POTIONS','RÉUNION':'POTIONS','PLATEAU TV':'VOLIÈRE','TOILETTES':'BAINS HANTÉS','BUREAU DU BOSS':'LA DIRECTION','ENTRÉE':'PORTE','OPEN SPACE':'LA GRANDE SALLE'},
 plaque:['#1c120c','#d9a83a','#ffeac0'],plaques:{'ENTRÉE':[38.7,7.72],'SALLE DE RÉUNION':[25.75,5.7]},
 // les mots de la page (tx, 01-skin.js) : le véhicule du -1 et le veilleur
 mots:[['camion','dragon'],['Camion','Dragon'],['🚒','🐉'],["de l'Œil",'du Grand-duc'],["de l'œil",'du Grand-duc'],["L'Œil",'Le Grand-duc'],["l'Œil",'le Grand-duc']],
 etages:{murs:['#2a2630','#6d6577','#8b8294','#d9a83a'],noms:{'-1':{ico:'🐉',nom:'les cachots'},1:{nom:'les sortilèges'},2:{nom:'la bibliothèque'},3:{nom:'les corrections'},4:{nom:'la tour d\'astronomie'}}},
 // les couleurs écrites en dur dans les dessins de la page
 couleurs:{'#2b2420':'#2a2630','#8a5a36':'#8b8294','#3b3f48':'#3a2212','#5a606c':'#7a4b2c','#23262c':'#24140a','#2a2d34':'#24140a','#5d6370':'#8a5a34','#9aa3b5':'#d9a83a','#f2c230':'#d9a83a','#c0402f':'#6b4224','#8e2a20':'#24140a','#d8604a':'#a06a40','#9a3224':'#4a2d1a','#7a2218':'#2a1408','#5a160f':'#1c0f08','#f0a090':'#d9a83a','#5d5a54':'#6d6577','#8a857a':'#9a90a6','#3e3b36':'#3b3644','#3a3f48':'#2a1a10','#1a1c22':'#24140a'},
 esprit:{tint:'rgba(200,225,255,.42)',lines:.12,glow:'#dff0ff',dark:'#7f9cc0'},
 seuil(c,x,y){R(c,x,y,28,4,'#c9a46a');R(c,x,y+3,28,1,'rgba(0,0,0,.4)');},
 sol(c,x,y,f,px,py){
  if(f==='wood'){R(c,px,py,TS,TS,'#7a1f2b');for(let i=0;i<4;i++)for(let j=0;j<4;j++)if((i+j)%2)R(c,px+i*8+2,py+j*8+2,4,4,'#8c2a36');if((x+y)%2)R(c,px+14,py+14,4,4,'#d9a83a');return;}
  if(f==='tiles')return planches(c,px,py,x,y,'#8a5a34','#7d4f2c');if(f==='server')return planches(c,px,py,x,y,'#4a2d1a','#422716');
  if(f==='stage'){planches(c,px,py,x,y,'#8f6f44','#84653c');for(let i=0;i<7;i++)R(c,px+al(x+i,y)*28,py+al(y+i,x)*30,5,1,'#e0c070');return;}
  if(f==='wc'){R(c,px,py,TS,TS,(x+y)%2?'#5f938c':'#78aaa2');R(c,px,py+31,TS,1,'#457770');R(c,px+31,py,1,TS,'#457770');return;}
  if(f==='mat'){R(c,px,py,TS,TS,'#3a2212');for(let i=0;i<4;i++)R(c,px+i*8+1,py,6,TS,'#6b4224');R(c,px,py+6,TS,3,'#2a2a30');R(c,px,py+23,TS,3,'#2a2a30');return;}
  const s=f==='carpetB'?['#1f2a2a','#33443f','#3a4d47','#465c55']:['#5e564c','#8b8172','#80776a','#9a9080'],l=y%2?0:16; // dalles
  R(c,px,py,TS,TS,al(x+(y%2),y)>.6?s[1]:s[2]);R(c,px,py,TS,1,s[3]);R(c,px,py+31,TS,1,s[0]);R(c,px+l,py,1,TS,s[0]);R(c,px+l+1,py,1,31,s[3]);if(al(x,y+9)>.8)for(let i=0;i<5;i++)R(c,px+8+i*2,py+10+(i%3)*2,2,1,s[0]);},
 sols(g){ // le tapis de l'allée
  for(let x=13;x<39;x++){R(g,x*TS,6*TS+6,TS,52,'#7a1f2b');R(g,x*TS,6*TS+6,TS,3,'#d9a83a');R(g,x*TS,6*TS+55,TS,3,'#d9a83a');for(let i=0;i<2;i++)R(g,x*TS+6+i*16,6*TS+29,5,5,'#a33c46');}},
 tapis(c,x,y,w,h,i){const [a,b]=MAISONS[i%6];R(c,x-2,y+3,w+4,h,'rgba(10,5,2,.3)');R(c,x,y,w,h,a);R(c,x+4,y+4,w-8,2,b);R(c,x+4,y+h-6,w-8,2,b);R(c,x+4,y+4,2,h-8,b);R(c,x+w-6,y+4,2,h-8,b);for(let k=x+3;k<x+w-3;k+=5){R(c,k,y+h,2,4,b);R(c,k,y-3,2,3,b);}for(let j=y+16;j<y+h-14;j+=18){R(c,x+12,j,6,6,b);R(c,x+w-18,j,6,6,b);}},
 cap(c,px,py,x,y,o){R(c,px,py,TS,TS,'#2a2630');if(al(x,y)>.7)R(c,px+6,py+9,14,8,'#322d39');const p='#8b8294',q='#5c5566';if(o.l)R(c,px,py,5,TS,q),R(c,px,py,2,TS,p);if(o.r)R(c,px+27,py,5,TS,q),R(c,px+30,py,2,TS,p);if(o.t){R(c,px,py,TS,5,q);R(c,px,py,TS,2,p);}if(o.b)R(c,px,py+27,TS,5,q);},
 lampe:(x,y)=>x%4===2&&y>1,lampeY:10, // les torches
 face(c,px,py,x,y){pierre(c,px,py,x,y,['#3b3644','#6d6577','#635b6d','#857c90']);R(c,px,py,TS,3,'#9a90a6');R(c,px,py+29,TS,3,'#2e2936');
  if(x%4===2&&y>1){R(c,px+13,py+14,6,3,'#2a1a10');R(c,px+14,py+16,4,9,'#6b4224');}else if(x%4===0&&y>1){const [a,b]=MAISONS[(x/4)%4];R(c,px+9,py+3,14,20,a);R(c,px+9,py+23,5,3,a);R(c,px+18,py+23,5,3,a);R(c,px+8,py+2,16,2,b);R(c,px+13,py+9,6,7,b);}},
 verre(c,px,py,i,f){if(f){R(c,px,py,TS,TS,'#3b3644');const k=['#c23a30','#2d7dd2','#e8b84a','#3fa66b'];for(let a=0;a<3;a++)for(let b=0;b<3;b++)R(c,px+2+a*10,py+4+b*8,8,7,k[(a+b*2+i)%4]);R(c,px+2,py+4,28,2,'rgba(255,255,255,.35)');R(c,px,py+28,TS,4,'#2e2936');}
  else{R(c,px+8,py,16,TS,'#4a2d1a');R(c,px+10,py,12,TS,'#7a4b2c');R(c,px+10,py,2,TS,'#a06a40');if(i%2)R(c,px+8,py+12,16,6,'#d9a83a');}},
 murs(g){ // les quatre sabliers des maisons
  for(let i=0;i<4;i++){const x=31*TS+5+i*23,y=5*TS+2,[a]=MAISONS[i],k=[14,8,11,6][i];R(g,x,y,16,27,'#1c0f08');R(g,x,y,16,3,'#d9a83a');R(g,x,y+24,16,3,'#d9a83a');R(g,x+2,y+3,12,21,'#cfe0e6');R(g,x+2,y+12,4,3,'#1c0f08');R(g,x+10,y+12,4,3,'#1c0f08');}},
 baies:[[1.15,10.7],[18.15,8.7],[33.15,4.6]],
 baie(x,y,w,h,now,t){R(ctx,x,y,w,h,skyColor(t));const n=nuit();if(n>.3)for(let i=0;i<w/7;i++)R(ctx,x+al(i,1)*w,y+al(i,2)*30,1,1,'#fff');R(ctx,x+w*.8,y+6,9,9,n>.3?'#f4efd0':'#fff2b0');
  for(let i=0;i<w;i+=2){const a=20+Math.sin((x+i)/38)*7+Math.sin((x+i)/13)*3;R(ctx,x+i,y+a+4,2,h,n>.3?'#1f3340':'#5f8f86');const b=30+Math.sin((x+i)/22+2)*4;R(ctx,x+i,y+b,2,h,n>.3?'#14242a':'#3f6b4a');}
  for(const [d,k] of [[.3,24],[.36,32],[.42,20]]){const q=x+w*d;R(ctx,q,y+38-k,9,k,n>.3?'#0f1720':'#6d6577');for(let i=0;i<5;i++)R(ctx,q-1+i,y+36-k-i*2,11-i*2,2,n>.3?'#0b1118':'#4a5d7a');R(ctx,q+3,y+44-k,2,3,'#ffd060');}},
 cadre(x,y,w,h,n){R(ctx,x-3,y-4,w+6,4,'#857c90');R(ctx,x-3,y+h,w+6,3,'#857c90');for(let i=0;i<=n;i++){const a=x+i*w/n;R(ctx,a-4,y,8,h,'#6d6577');R(ctx,a-4,y,2,h,'#9a90a6');if(i<n)for(let k=0;k<6;k++){const l=(6-k)*2;R(ctx,a+4,y+k*2,l,2,'#6d6577');R(ctx,a+w/n-4-l,y+k*2,l,2,'#6d6577');}}},
 trone(c,px,py){px=Math.round(px);py=Math.round(py);R(c,px-20,py-14,40,46,'#2a1408');R(c,px-18,py-12,36,42,'#d9a83a');R(c,px-14,py-8,28,36,'#8e2230');R(c,px-14,py-8,28,3,'#b8404e');for(const s of [-18,12])R(c,px+s,py-20,6,8,'#d9a83a');R(c,px-3,py-19,6,7,'#d9a83a');R(c,px-1,py-17,2,3,'#c23a30');},
 meubles:F=>({
  meeting_table:[{y:3*TS-.5,fixed:true,draw:()=>{const x=19*TS,y=3*TS-12;tuile(ctx,'tabler',8,22,16,42,x,y);for(let i=0;i<6;i++)tuile(ctx,'tabler',24,22,32,42,x+16+i*32,y);tuile(ctx,'tabler',72,22,16,42,x+208,y);
    for(const [i,k] of [[14,'#6dff8a'],[30,'#c06cff'],[48,'#ff6a5a'],[68,'#5fd0ff'],[146,'#ffd24a'],[164,'#ff8ad0'],[182,'#6dff8a'],[200,'#5fd0ff']]){R(ctx,x+i,y+6,8,11,'#1c0f08');R(ctx,x+i+1,y+8,6,8,k);R(ctx,x+i+2,y+3,4,5,'#dfe9ee');R(ctx,x+i+2,y+9,1,4,'#fff');}}},
   {y:3*TS+30,draw:now=>{const x=22.5*TS,y=3*TS-6;ctx.fillStyle='#0d0d12';ctx.beginPath();ctx.ellipse(x,y+4,23,17,0,0,7);ctx.fill();ctx.fillStyle='#33343f';ctx.beginPath();ctx.ellipse(x,y+3,20,14,0,0,7);ctx.fill();R(ctx,x-24,y-8,48,5,'#4a4c5a');R(ctx,x-21,y-11,42,6,'#4dff7a');R(ctx,x-21,y-11,42,2,'#c8ffd0');
    for(let i=0;i<9;i++){const k=(now/1600+al(i,2))%1;R(ctx,x-18+al(i,1)*36+Math.sin(k*7+i)*4,y-10-k*34,4*(1-k)+1,4*(1-k)+1,`rgba(110,255,150,${(1-k).toFixed(2)})`);}lueur(x,y-12,58,'rgba(70,255,120,.30)');}}],
  server_rack:[{y:2*TS+20,fixed:true,draw:()=>etagere(ctx,13*TS+1,TS+2,30,62)},{y:2*TS+21,draw:(now,o)=>{const x=13*TS+16+(o.tx?-26:26),y=3.1*TS+Math.sin(now/600+o.tx)*4,k=Math.floor(now/400)%4; // un grimoire flotte
    R(ctx,x-9,y,18,3,o.tx?'#27478f':'#8e2230');R(ctx,x-8,y-4,7,5,'#f5ead0');R(ctx,x+1,y-4,7,5,'#f5ead0');if(k===1)R(ctx,x,y-9,2,6,'#f5ead0');for(let i=0;i<4;i++){const q=(now/1400+i/4)%1;R(ctx,x-6+al(i,o.tx+3)*12,y-6-q*18,2,2,`rgba(255,220,110,${(1-q).toFixed(2)})`);}lueur(x,y-4,24,'rgba(255,200,90,.28)');}}],
  fridge:[{y:2*TS+30,draw:now=>{const x=TS,y=TS+4;pierre(ctx,x,y,3,3,['#3b3644','#6d6577','#635b6d','#857c90']);pierre(ctx,x,y+26,5,7,['#3b3644','#6d6577','#635b6d','#857c90']);R(ctx,x-1,y+20,34,5,'#6b4224');R(ctx,x+5,y+28,22,28,'#150a06');R(ctx,x+8,y+52,16,4,'#5b361d');flamme(x+16,y+53,now,1.6);lueur(x+18,y+44,86,'rgba(255,130,40,.34)');}}],
  counter:[...F.counter.items.slice(0,1),{y:2*TS+30,draw:now=>{const y=2*TS-20;for(let i=0;i<3;i++){const x=2*TS+6+i*30;R(ctx,x,y-16,26,22,'#2a1408');R(ctx,x+1,y-15,24,20,'#8a5a34');R(ctx,x+1,y-11,24,2,'#4a4c5a');R(ctx,x+1,y-1,24,2,'#4a4c5a');R(ctx,x+11,y+1,4,5,'#d9a83a');}
    for(let i=0;i<5;i++){const x=5*TS+4+i*16;R(ctx,x,y-2,9,10,'#6b4224');R(ctx,x+9,y,3,6,'#6b4224');R(ctx,x+1,y+1,7,6,'#e8a030');R(ctx,x-1,y-5,11,4,'#fff6e0');const k=(now/1500+i/5)%1;R(ctx,x+3+Math.sin(k*8)*2,y-8-k*12,2,3,`rgba(255,255,255,${(.5*(1-k)).toFixed(2)})`);}}}],
  studio:[{y:4*TS+29,draw:now=>{const v=vol();R(ctx,28*TS+4,3*TS+4,120,3,'#5b361d');R(ctx,28*TS+4,4*TS+8,120,3,'#5b361d');for(const i of [0,3.8])for(let j=0;j<62;j+=2)R(ctx,28*TS+4+i*30,2*TS+26+j,3,2,'#4a2d1a');
    [['#8a5a34','#d9b98a',10,-14],['#d8d2c4','#ffffff',50,-14],['#5c5566','#a59db4',88,-14],['#a0692e','#f0d9a0',26,22],['#6b4224','#c9a46a',74,22]].forEach(([b,c,x,y],i)=>{if(v&&i===1)return;hibou(28*TS+x,3*TS+y+(Math.floor(now/900+i)%5===0?1:0),b,c);});}},
   {y:-2,std:true,draw:now=>{ // le plafond enchanté, reflété dans la dalle
    const x=32.8*TS,y=9.55*TS,n=nuit();ctx.save();for(const [r,c] of [[66,'#5c4a2a'],[63,'#e0b44a'],[58,'#7a5a20'],[55,'#14183a']]){ctx.fillStyle=c;ctx.beginPath();ctx.ellipse(x,y,r*1.9,r*.94,0,0,7);ctx.fill();}ctx.beginPath();ctx.ellipse(x,y,55*1.9,55*.94,0,0,7);ctx.clip();
    const q=ctx.createLinearGradient(0,y-52,0,y+52);const J=n<.4;q.addColorStop(0,J?'#4f93d8':'#0f1338');q.addColorStop(.6,J?'#9cc8ee':'#3b2f78');q.addColorStop(1,J?'#fbe6c0':'#a85a86');ctx.fillStyle=q;ctx.fillRect(x-110,y-54,220,108);
    for(let i=0;i<90;i++){const a=(al(i,1)*220+now/260*(1+al(i,4)))%220;R(ctx,x-110+a,y-52+al(i,2)*96,al(i,3)>.85?2:1,al(i,3)>.85?2:1,J?'rgba(255,255,255,.35)':al(i,Math.floor(now/600))>.8?'#fff':'#b8c4f0');}
    const E=[[-70,-20],[-48,-32],[-30,-14],[-8,-26],[10,-8],[-14,6],[-40,4]];ctx.strokeStyle='rgba(240,220,150,.55)';ctx.lineWidth=1;ctx.beginPath();E.forEach(([a,b],i)=>ctx[i?'lineTo':'moveTo'](x+a,y+b));ctx.stroke();for(const [a,b] of E)R(ctx,x+a-2,y+b-2,4,4,'#fff0b0');
    for(let i=0;i<5;i++){const a=((now/90+i*62)%300)-150,b=y+18+al(i,8)*24;for(let k=0;k<4;k++)R(ctx,x+a+k*9,b-(k%3)*3,22,7,J?'rgba(255,255,255,.62)':'rgba(230,200,235,.28)');}ctx.fillStyle=J?'#ffd84a':'#fff6d0';ctx.beginPath();ctx.arc(x+62,y-18,13,0,7);ctx.fill();if(J){lueur(x+62,y-18,44,'rgba(255,220,110,.6)');}else{ctx.fillStyle='#e6dba8';R(ctx,x+57,y-22,4,4,'#e0d49c');R(ctx,x+65,y-14,5,3,'#e0d49c');}
    ctx.restore();for(let i=0;i<24;i++){const a=i*Math.PI/12;R(ctx,x+Math.cos(a)*60.5*1.9-2,y+Math.sin(a)*60.5*.94-1,4,3,'#fff0b0');}lueur(x,y,120,'rgba(110,90,255,.16)');}}],
  boss_desk:[...F.boss_desk.items,{y:9*TS+.4,std:true,draw:now=>{const x=19*TS+12,y=8*TS+6; // l'oiseau de feu sur son perchoir
   R(ctx,x+9,y+18,3,38,'#b8862a');R(ctx,x+1,y+54,19,4,'#8a5f1c');R(ctx,x-2,y+18,25,3,'#d9a83a');const b=Math.sin(now/500)>0?1:0;motif(ctx,['....RR....','...ROOR...','...RKOY...','...ROOYY..','..RROOR...','.RRROOR...','RRYRROR...','.YRRRR....','YR.RR.....','R...Y.....'],{R:'#e04a24',O:'#ff9a2c',Y:'#ffd860',K:'#1a0a04'},x,y-3-b,2);lueur(x+10,y+8,40,'rgba(255,130,40,.38)');
   const u=25*TS-4,v=9*TS+4;for(const [a,b2] of [[-9,30],[0,33],[9,30]])for(let i=0;i<b2;i+=2)R(ctx,u+a*i/b2,v+i-4,2,2,'#5b361d');for(let i=0;i<24;i++)R(ctx,u-12+i,v+3-i*.7,3,7,i%9===0?'#fff0b0':'#c98d2e');}}]}),
 lumiere:{voile:'rgba(255,150,70,.20)',bord:'14,6,16',bordA:.5},
 dessus(now,std){for(const [x,y] of SCONCES)flamme(x,y+5,now,.8);
  // les chandelles flottent au-dessus de l'open space ; sur un autre plan, autour des îlots
  const X0=std?1.8:Math.min(...ISLANDS)-2,XL=std?36.5:Math.max(...ISLANDS)-X0+2,Y0=std?11.9:IROWS[0]-1.5,YL=std?5.4:IROWS[IROWS.length-1]-Y0+1.5;
  for(let i=0;i<(std?34:18);i++){const x=(X0+al(i,1)*XL)*TS,y=(Y0+al(i,2)*YL)*TS+Math.sin(now/900+i)*4;R(ctx,x-2,y,4,11,'#f3e6c4');R(ctx,x-2,y,1,11,'#fffaf0');R(ctx,x+1,y+3,1,8,'#c9b48a');const h=4+al(i,Math.floor(now/140))*3;R(ctx,x-1,y-h,2,h,'#ffc04a');R(ctx,x-1,y-2,2,2,'#fff6d0');lueur(x,y-2,30,'rgba(255,180,80,.20)');}
  if(!std)return;
  { // le sable des quatre maisons descend avec le temps du sprint
   const s=TEAM&&TEAM.sprint||{},a=ms(s.start||s.startDate),b=ms(s.end||s.endDate),k=a&&b?Math.max(0,Math.min(1,(T-a)/(b-a))):.5;
   SABLE.forEach((c,i)=>{const x=31*TS+5+i*23,y=5*TS+2,q=Math.round((1-k)*8),p=Math.round(k*9),f=Math.floor(now/90)%4;R(ctx,x+3,y+11-q,10,q,c);R(ctx,x+3,y+24-p,10,p,c);if(k<1)R(ctx,x+7.5,y+11+f,1,9-f,c);});}
  {const x=36.2*TS,y=3.1*TS+Math.sin(now/800)*5;ctx.save();ctx.globalAlpha=.55;motif(ctx,['..WWWW..','.WWWWWW.','.WKWWKW.','.WWWWWW.','WWWKKWWW','WWWWWWWW','.WWWWWW.','.WWWWWW.','.W.WW.W.'],{W:'#e4f4ff',K:'#3a5a70'},x,y,3);ctx.restore();}
  if(vol()){const k=(now/9000)%1,[a,b]=route(k),x=a*TS,y=b*TS-24,f=Math.floor(now/130)%2;ctx.fillStyle='rgba(10,5,2,.28)';ctx.beginPath();ctx.ellipse(x,y+44,16,5,0,0,7);ctx.fill();for(let i=1;i<9;i++){const [c,d]=route(Math.max(0,k-i*.012));R(ctx,c*TS+al(i,Math.floor(now/90))*8-4,d*TS-20,3,3,`rgba(255,225,130,${(.8-i*.08).toFixed(2)})`);}
   motif(ctx,f?V1:V2,HK('#e6e0d2','#ffffff'),x-20,y-14,4);R(ctx,x-9,y+16,18,12,'#f7edd2');R(ctx,x-9,y+16,18,1,'#c9b48a');R(ctx,x-2,y+20,5,5,'#c23a30');}},
 images:()=>({cooler:tonneau()}),
 // t : le haut du crâne ; v : une variante par personne ; ag : un agent
 tenue(g,t,s,v,ag){const m=MAISONS[v%4];if(ag){robe(g,t,{robe:['#a8b8d0','#ffffff'],long:1,mi:'#d8e4f2'});for(let i=0;i<8;i++)if(i%2)g.clearRect(20+i*3,58,3,6);if(v%3===0)COIFFE.capuche(g,t,s,'#eaf2fc','#c4d2e6');else if(v%3===1)COIFFE.couronne(g,t,s,'#ffffff','#a8b8d0');return;}
    robe(g,t,{robe:['#141218','#3a3644'],long:1,mi:'#24212c',liseret:m[0],echarpe:m,sens:s});if(v%5!==2)COIFFE.pointu(g,t,s,'#1c1a24',m[1]);},
 fournie(g,h,s,nom,bord){const p=g.getImageData(0,20,64,64).data;let a=99,b=0;for(let y=h;y<h+10;y++)for(let x=0;x<64;x++)if(p[(y*64+x)*4+3]>=90){a=Math.min(a,x);b=Math.max(b,x);}COIFFE.pointu(g,h+bord,s,'#1c1a24','#e8b84a',Math.round((a+b+1)/2));},
 veilleur:{place:[15,18.3],lueur:'255,214,110',corps(x,y,e){ // une pile de grimoires, et le grand-duc
   const C=['#8e2230','#1f6b4a','#27478f','#c79a24','#6a3a8c'];let j=y-3,i=0;while(j>e+62){const l=62-i*2+al(i,2)*12,d=(al(i,3)-.5)*8,H=13;R(ctx,x-l/2+d-1,j-H-1,l+2,H+2,'#140a06');R(ctx,x-l/2+d,j-H,l,H,C[i%5]);R(ctx,x-l/2+d,j-H,l,2,'rgba(255,255,255,.28)');R(ctx,x+l/2+d-5,j-H+3,5,H-5,'#f5ead0');R(ctx,x-l/2+d+6,j-H,3,H,'#d9a83a');R(ctx,x-l/2+d+l*.4,j-H+5,l*.25,2,'#d9a83a');j-=H+1;i++;}
   const p=j;for(let k=0;k<64;k+=2){const l=26+Math.sin(Math.min(1,k/50)*2.7)*22;R(ctx,x-l/2-1,p-64+k,l+2,2,'#24160e');R(ctx,x-l/2,p-64+k,l,2,'#7a5230');R(ctx,x-l/3,p-64+k,l*.66,2,k%8<3?'#a87a48':'#d9b98a');}for(const d of [-1,1]){for(let k=0;k<44;k+=2)R(ctx,x+d*(20-k*.12)-4,p-54+k,8,2,k%6<2?'#4a2f1a':'#5f3f24');R(ctx,x+d*9-4,p-4,8,5,'#e0a030');}
   ovale(x,e+2,31,25,'#24160e');ovale(x,e+2,29,23,'#8a5e38');for(const d of [-1,1]){for(let k=0;k<18;k+=2)R(ctx,x+d*(14+k*.7)-(5-k*.25),e-16-k,10-k*.5,2,'#5f3f24');ovale(x+d*12,e+1,14,14,'#d9b98a');ovale(x+d*12,e+1,12,12,'#f0dcb4');}for(let k=0;k<10;k++)R(ctx,x-4+k*.4,e+6+k,8-k*.8,1,'#e08a20');},
  regard(x,y,tx,ty,k){const [a,b]=k==null?[0,0]:vers(x,y,tx,ty,4,4);for(const d of [-1,1]){const X=x+d*12,Y=y+1;if(k==null){R(ctx,X-9,Y,18,3,'#5f3f24');continue;}ovale(X,Y,10,10,'#24160e');ovale(X,Y,9,9,k>.6?'#ff7a2c':'#ffc22c');ovale(X+a,Y+b,5,5,'#120804');R(ctx,X+a-3,Y+b-3,2,2,'#fff');}if(k!=null)lueur(x,y,60,'rgba(255,200,80,.35)');}},
 vehicule:dragon,
 // les grandes portes des cachots
 rideau(z,k){const d=z.door,x=Math.round(d.x),y=Math.round(d.y),w=Math.round(d.w),H=Math.round(d.h),q=Math.round(d.h*k);if(q<=0)return;const y0=y+q-H,m=x+w/2;ctx.save();ctx.beginPath();ctx.rect(x,y,w,q);ctx.clip();
  for(let a=0,i=0;a<w;a+=15,i++){R(ctx,x+a,y0,15,H,i%2?'#6b4224':'#5b361d');R(ctx,x+a,y0,1,H,'#24140a');R(ctx,x+a+2,y0,1,H,'#8a5a34');for(let j=0;j<H;j+=22)if(al(i,j)>.6)R(ctx,x+a+5,y0+j,2,10,'#4a2a14');}
    for(const j of [.14,.5,.86]){R(ctx,x,y0+H*j-6,w,13,'#1c1a20');R(ctx,x,y0+H*j-6,w,2,'#5e5668');for(let a=8;a<w;a+=18)R(ctx,x+a,y0+H*j-1,4,4,'#9a90a6');}R(ctx,m-2,y0,4,H,'#120a06');
    for(const s of [-1,1]){ctx.strokeStyle='#d9a83a';ctx.lineWidth=4;ctx.beginPath();ctx.arc(m+s*20,y0+H*.5+16,9,0,7);ctx.stroke();}
    const c=[['#8e2230','#e8b84a'],['#1f6b4a','#c9d4d8'],['#27478f','#c98d4e']][Math.floor(z.cx/330)%3];R(ctx,m-20,y0+18,40,46,c[1]);R(ctx,m-17,y0+21,34,40,c[0]);R(ctx,m-3,y0+27,6,28,c[1]);R(ctx,m-11,y0+36,22,6,c[1]);
  ctx.restore();R(ctx,x,y+q-4,w,4,'#1c1a20');},
 combles:{sol(){const now=performance.now(),WP=Math.round(CB_WALL*CB_S);
   cbPx1(c=>{for(let y=Math.floor(WP/32);y*32<AT_H;y++)for(let x=0;x*32<AT_W;x++)drawFloor(c,x,y,'tiles');
    for(let x=0;x*32<AT_W;x++)for(let y=0;y*32<WP;y++)pierre(c,x*32,y*32,x,y,['#3b3644','#6d6577','#635b6d','#857c90']);
    R(c,0,WP-8,AT_W,8,'#2a2630');R(c,0,WP-8,AT_W,2,'#d9a83a');for(let i=0;i<8;i++)R(c,0,WP+i,AT_W,1,`rgba(6,6,12,${(.4-i*.05).toFixed(2)})`);});
   const X=CB_VW/2,Y=CB_WALL+(CB_VH-CB_WALL)*.47; // au sol, la carte du ciel : ses planètes tournent
   for(const [q,c] of [[1,'#5c4a2a'],[.985,'#d9a83a'],[.95,'#2a2352']]){ctx.fillStyle=c;ctx.beginPath();ctx.ellipse(X,Y,270*q,190*q,0,0,7);ctx.fill();}
   ctx.save();ctx.beginPath();ctx.ellipse(X,Y,254,178,0,0,7);ctx.clip();ciel(X-256,Y-180,512,360,now);ctx.strokeStyle='rgba(233,200,110,.5)';ctx.lineWidth=1;for(const q of [.5,.7,.86]){ctx.beginPath();ctx.ellipse(X,Y,254*q,178*q,0,0,7);ctx.stroke();}
   for(let i=0;i<5;i++){const a=(REDUCED_MOTION?0:now)/(9000+i*5000)+i*1.7,q=[.5,.7,.86][i%3];ctx.fillStyle=['#e0a050','#7fb0e8','#d87a5a','#9ad0a8','#e8dca0'][i];ctx.beginPath();ctx.arc(X+Math.cos(a)*254*q,Y+Math.sin(a)*178*q,5+i%3*2,0,7);ctx.fill();}ctx.restore();},
  lucarne(){const x=606,y=14,w=106,H=98;ctx.fillStyle='#d9a83a';ctx.beginPath();ctx.ellipse(x+w/2,y+H/2,w/2+4,H/2+5,0,0,7);ctx.fill();
   ctx.save();ctx.beginPath();ctx.ellipse(x+w/2,y+H/2,w/2-1,H/2,0,0,7);ctx.clip();vue(x,y,w,H);ctx.restore();R(ctx,x+w/2-1,y,3,H,'#d9a83a');R(ctx,x,y+H/2-1,w,3,'#d9a83a');
   const u=x+w/2,v=y+H-2;for(const a of [-12,0,12])for(let i=0;i<30;i+=2)R(ctx,u+a*i/30,v+i,2,2,'#5b361d');for(let i=0;i<44;i++)R(ctx,u-22+i,v+2-i*.7,1.5,10,i%14===0?'#fff0b0':'#c98d2e');}},
 paysage(g,L,H,e,n,now,mx){fondu(g,L,H,n>.4?'#0d1030':'#7fa8d0',n>.4?'#3a2a58':'#e8d8c0');if(n>.4)etoiles(g,L,H*.8,120);const P=(v,y)=>y*H+e*H*v;R(g,L*.12,P(.02,.12),42,42,n>.4?'#f4efd0':'#fff2b0');
   crete(g,L,H,P(.10,.52),36,170,n>.4?'#26304e':'#7a9ab0',1);crete(g,L,H,P(.18,.66),26,120,n>.4?'#1c2a3a':'#5f8a7a',4);R(g,0,P(.24,.78),L,H*3,n>.4?'#1c2a4a':'#4a7a9a');for(let i=0;i<26;i++)R(g,(al(i,3)*L+now/60)%L,P(.24,.79)+al(i,4)*H*.2,48,4,'rgba(255,255,255,.22)');
   const m=n>.4?'#2c2a40':'#7a7288',t=n>.4?'#171628':'#3f5070';for(const [x,w,h] of [[.04,60,420],[.1,90,300],[.17,48,520],[.78,54,480],[.84,100,330],[.93,60,560]])tour(g,x*L+mx*12,P(.5,1.02),w,h,m,t,'#ffcf60');
   for(let i=0;i<4;i++){const x=(al(i,31)*L+now/14*(1+i*.3))%(L+80)-40,y=H*(.1+al(i,32)*.6)+e*H*.03,b=Math.floor(now/160+i)%2;R(g,x,y,18,10,'#e6e0d2');R(g,x-14,y+(b?-8:6),16,6,'#cfc4ac');R(g,x+16,y+(b?-8:6),16,6,'#cfc4ac');}
   if(e>2){const a=Math.min(1,(e-2)/1.2),Q=y=>(y+(e-4)*.34)*H,u=n>.4;g.save();g.globalAlpha=a;for(let k=0;k<7;k++){const y=Q(.62+k*.12),c=u?['#4a4a78','#3c3c68','#2e2f58'][k%3]:['#ffffff','#eef3f8','#d8e4ee'][k%3];
     if(k===1||k===2)for(const [x,w,h] of k===1?[[.16,.05,.2],[.7,.045,.26]]:[[.04,.07,.3],[.9,.075,.34]])tour(g,x*L+mx*6*k,y+H*.1,w*H*1.6,h*H,m,t,'#ffcf60');
     for(let i=0;i<16;i++){const x=((al(i,40+k)*L+now/(110-k*12))%(L*1.3))-L*.15,q=H*(.05+al(i,44+k)*.07);g.fillStyle=c;for(let j=0;j<q;j+=6){const l=Math.sqrt(1-(1-j/q)**2)*q*2.4;g.fillRect(Math.round((x-l)/6)*6,Math.round((y-q+j)/6)*6,Math.round(l/3)*6,7);}}R(g,0,y-2,L,k===6?H:H*.16,c);}g.restore();}
   sousSol(g,L,H,e,['#2a2630','#3b3644','#1c1922','#6d6577'],y=>{for(let i=0;i<14;i++){const x=i*L/13;R(g,x,y+70,10,26,'#6b4224');R(g,x-4,y+50,18,22,'#ff9a2c');R(g,x+1,y+56,8,14,'#fff2b8');}});},
 fonctions(){const da=drawApprentice;return {themeHat:()=>{},wearsHat:()=>true, // un chapeau de fête ne se pose pas sur un chapeau de sorcier
  drawApprentice:c=>{if(!c.pos)return;ctx.save();ctx.translate(c.moving||c.dir==='right'||!SEATS.some(s=>c.tile&&s.x===c.tile[0]&&s.y===c.tile[1])?9:-9,6);da(c);ctx.restore();}};},
});
})();
