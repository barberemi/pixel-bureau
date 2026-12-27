// ---------- les univers : le Bureau tout entier rhabillé (murs, sols, meubles, tenues, étages, paysage), au choix ----------
// Un univers est une description (89-<id>.js, UNI.ajoute) ; ce fichier la pose et la retire, sans recharger la page. Aucun
// au départ : le Bureau garde son décor. Le choix passe par le panneau 🎨 Thème (86-hud-theme.js), le réglage ui.univers de
// l'installation ou l'adresse (?univers=<id>). Seul l'habit change : ce que montre le Bureau, ses clics et ses données
// restent les mêmes, et les mots traduits (tx, 01-skin.js) ne sont que ceux de la page, jamais un titre de ticket.
// Poser : les fonctions de dessin de la page sont remplacées (elles sont globales) et gardées dans SAUVE, les meubles et les
// noms d'étage aussi ; deux dessins du navigateur sont interceptés tant que l'univers est là : fillStyle (couleurs écrites
// en dur, traduites) et drawImage (chaque image d'un personnage est costumée une fois, puis gardée).
// Les plans du dépôt en 40 × 20 (Darkmode, Newsroom) ont le décor complet ; sur un autre plan, seulement ce qui suit les
// murs, les meubles et les fenêtres (std()).
const UNI=(()=>{
const LISTE={}, SAUVE={}, UNI={cur:null,liste:LISTE,voulu:''};

const al=(a,b)=>{const v=Math.sin(a*127.1+b*311.7+17.3)*43758.5453;return v-Math.floor(v);};
const rgbH=h=>{const n=parseInt(h.slice(1),16);return [n>>16,(n>>8)&255,n&255];};
const lueur=(x,y,r,c)=>{const q=ctx.createRadialGradient(x,y,1,x,y,r);q.addColorStop(0,c);q.addColorStop(1,'rgba(0,0,0,0)');ctx.save();ctx.globalCompositeOperation='lighter';ctx.fillStyle=q;ctx.fillRect(x-r,y-r,2*r,2*r);ctx.restore();};
const motif=(c,A,K,x,y,s,miroir)=>A.forEach((r,j)=>[...r].forEach((k,i)=>{if(K[k])R(c,x+(miroir?r.length-1-i:i)*s,y+j*s,s,s,K[k]);}));
const flamme=(x,y,now,s=1)=>{for(let i=0;i<5;i++){const h=(4+al(i,Math.floor(now/110))*9)*s;R(ctx,x-5*s+i*2*s,y-h,2*s,h,i%4?'#ffb43c':'#ff7a2c');}R(ctx,x-1*s,y-5*s,2*s,5*s,'#fff2b8');};
const vol=()=>!!stageAt(T); // une mise en prod passe
const nuit=()=>1-daylight(T).k;
// une feuille de décor reteintée : le dessin reste, les couleurs vont d'ombre à clair (garde : les feuilles des plantes restent vertes)
function reteint(k,ombre,clair,garde){const im=DIMG[k];if(!im||!im.naturalWidth||SAUVE_IM[k])return;const c=document.createElement('canvas');c.width=im.naturalWidth;c.height=im.naturalHeight;const x=c.getContext('2d');x.drawImage(im,0,0);
  const d=x.getImageData(0,0,c.width,c.height),p=d.data,a=rgbH(ombre),b=rgbH(clair);
  for(let i=0;i<p.length;i+=4){if(!p[i+3]||garde&&p[i+1]>p[i]*1.05&&p[i+1]>p[i+2]*1.05)continue;const l=Math.min(1,(p[i]*.3+p[i+1]*.59+p[i+2]*.11)/215);for(let j=0;j<3;j++)p[i+j]=a[j]+(b[j]-a[j])*l;}
  x.putImageData(d,0,0);c.complete=true;c.naturalWidth=c.width;c.naturalHeight=c.height;SAUVE_IM[k]=im;DIMG[k]=c;}
// le dessin d'origine du navigateur (dessine, plus bas, le remplace le temps d'un univers)
const DI=typeof CanvasRenderingContext2D==='function'?CanvasRenderingContext2D.prototype.drawImage:()=>{}, ESSAI=document.createElement('canvas');ESSAI.width=ESSAI.height=64;const bx=ESSAI.getContext('2d',{willReadFrequently:true});
const RANG=new WeakMap();let CACHE=new WeakMap();
const rang=i=>{if(!RANG.has(i)){bx.clearRect(0,0,64,64);DI.call(bx,i,128,256,64,64,0,0,64,64);const p=bx.getImageData(0,0,64,64).data;let h=7;for(let k=0;k<p.length;k+=4)h=(h*31+p[k]+p[k+1]*3+p[k+2]*7)>>>0;RANG.set(i,(h>>>5)%60);}return RANG.get(i);};
const sens=(sx,sy)=>{const f=sx>>6,r=sy>>6;return r<4?['up','left','down','right'][r]:r===5?'down':f<2?'up':f<4?'down':f===4?'left':'right';};
// le corps : du cou aux pieds, reteint selon sa lumière ; long : une robe jusqu'aux pieds
const HAUT=20;let PEAU=null;const teinte=(r,v,u)=>{const s=r+v+u;return !!PEAU&&s>90&&Math.abs(r/s-PEAU[0])<.035&&Math.abs(v/s-PEAU[1])<.03;};
function robe(g,top,K){const cou=top+19,d=g.getImageData(0,HAUT,64,64),p=d.data,a=rgbH(K.robe[0]),b=rgbH(K.robe[1]),lim=[];
  for(let y=0;y<64;y++)for(let x=0;x<64;x++){const o=(y*64+x)*4;if(p[o+3]<60)continue;const r=p[o],v=p[o+1],u=p[o+2];
    if(y<cou)continue;
    if(teinte(r,v,u)&&y>top+26&&y<top+37&&(x<27||x>37))continue; // les mains
    const l=Math.min(1,(r*.3+v*.59+u*.11)/170);for(let i=0;i<3;i++)p[o+i]=a[i]+(b[i]-a[i])*(.25+l*.75);if(y===top+32||y===top+38)(lim[0]=Math.min(lim[0]??99,x),lim[1]=Math.max(lim[1]??0,x));}
  g.putImageData(d,0,HAUT);
  if(K.long&&lim[1]>lim[0]){const m=(lim[0]+lim[1])/2,w=Math.min(20,lim[1]-lim[0]);for(let y=top+30;y<62;y++){const l=w/2-1+(y-top-30)*.22;for(let x=Math.round(m-l);x<m+l;x++){const q=(x+Math.floor(y/9))%5;R(g,x,y,1,1,x<m-l+1||x>m+l-2?K.robe[0]:q===0?K.robe[0]:q===2?K.robe[1]:K.mi||K.robe[0]);}if(y>59)R(g,m-l,y,l*2,1,K.liseret||K.robe[0]);}}
  if(K.ceinture)R(g,25,top+29,14,2,K.ceinture);if(K.echarpe)sur(g,()=>{R(g,20,top+20,24,3,K.echarpe[0]);const x=K.sens==='left'?28:K.sens==='right'?32:27;R(g,x,top+23,4,9,K.echarpe[0]);for(let i=0;i<3;i++)R(g,x,top+24+i*3,4,1,K.echarpe[1]);});}
const sur=(g,f)=>{g.globalCompositeOperation='source-atop';f();g.globalCompositeOperation='source-over';}; // seulement là où il y a déjà le corps
const COIFFE={
  pointu(g,t,s,k,b,cx=32){const q=s==='right'||s==='up'?-1:1;g.clearRect(0,-HAUT,64,HAUT+t+3); // les mèches qui dépasseraient du bord
    for(let i=0;i<18;i++){const w=Math.max(2,20-i*1.12),d=i>10?(i-10)*.9*q:0;R(g,Math.round(cx-w/2+d),t+2-i,Math.round(w),1,i<3?b:k);if(i>3&&i<15)R(g,Math.round(cx-w/2+d)+1,t+2-i,1,1,'rgba(255,255,255,.10)');}
    R(g,cx-13,t+3,26,2,k);R(g,cx-11,t+5,22,1,k);R(g,cx-10,t+6,20,1,'rgba(0,0,0,.28)');},
  capuche(g,t,s,k,o){const tete=document.createElement('canvas');tete.width=64;tete.height=84;DI.call(tete.getContext('2d'),g.canvas,0,0);g.clearRect(0,-HAUT,64,HAUT+t+19);
    const bord=i=>i<8?Math.round(13*Math.sqrt(1-Math.pow((8-i)/11.5,2))):i<17?13:12;for(let i=-3;i<20;i++){const l=bord(i);if(i>17&&(s==='left'||s==='right')){R(g,s==='left'?29:32-l,t+i,l+3,1,k);continue;}R(g,32-l,t+i,l*2,1,k);R(g,32-l,t+i,2,1,o);R(g,30+l,t+i,2,1,o);}
    if(s==='up'){R(g,31,t,2,18,o);return;}
    for(let i=5;i<18;i++){const c=s==='down'?32:s==='left'?27:37,l=Math.round(8*Math.sqrt(Math.max(.1,1-Math.pow((i-12)/8,2)))),x=s==='left'?Math.max(19,c-l):c-l,w=s==='down'?l*2:s==='left'?c+l-x:Math.min(45,c+l)-x;if(s==='left')g.clearRect(0,t+i,x+w,1);if(s==='right')g.clearRect(x,t+i,64-x,1);R(g,s==='left'?x+w:x-1,t+i,1,1,o);if(s==='down')R(g,x+w,t+i,1,1,o);{g.clearRect(x,t+i,w,1);DI.call(g,tete,x,t+i+HAUT,w,1,x,t+i,w,1);}}},
  couronne(g,t,s,k,o){R(g,21,t+4,22,3,k);R(g,21,t+6,22,1,'rgba(40,50,80,.35)');for(const x of [21,26,31,36,41])R(g,x,t+(x===31?0:1),2,4,k);if(s!=='up')R(g,s==='left'?25:s==='right'?37:31,t+4,2,2,o);}};
// le haut du crâne, sous les cheveux : là où se pose une coiffe
const CRANE={};const crane=(sx,sy)=>{const k=sx+','+sy;if(k in CRANE)return CRANE[k];if(!layersLoaded)return null;const P=layerPx('head/male')||layerPx('head/female');if(!P)return 15;for(let y=0;y<64;y++)for(let x=0;x<64;x++)if(P[((sy+y)*576+sx+x)*4+3]>90)return CRANE[k]=y;return CRANE[k]=-1;};
const PEAUX=new WeakMap();const peauDe=img=>{if(!PEAUX.has(img)){bx.clearRect(0,0,64,64);DI.call(bx,img,128,256,64,64,0,0,64,64);const p=bx.getImageData(27,28,10,5).data,l=[];for(let i=0;i<p.length;i+=4){const r=p[i],v=p[i+1],u=p[i+2],s=r+v+u;if(p[i+3]>90&&s>110&&r>v&&v>u&&r-u>18)l.push([r/s,v/s]);}l.sort((a,b)=>a[0]-b[0]);PEAUX.set(img,l.length?l[l.length>>1]:null);}return PEAUX.get(img);};
// ---------- les costumes ----------
// Les planches fournies telles quelles (un sprite du pack, le saxophoniste) ont leur corps à elles : seulement la coiffe de
// l'univers, posée BORD px sous le haut de la planche (un casque dessiné descend plus bas que des cheveux)
const BORD={boss_sax:1,constructeur:7,pompier:7};
let RATE=false;
function costume(img,sx,sy,ag){
  const U=UNI.cur;let m=CACHE.get(img);if(!m)CACHE.set(img,m={});const k=sx+','+sy+(ag?'a':'');if(m[k])return m[k];
  const c=document.createElement('canvas');c.width=64;c.height=64+HAUT;const g=c.getContext('2d',{willReadFrequently:true});g.translate(0,HAUT);DI.call(g,img,sx,sy,64,64,0,0,64,64);
  const p=g.getImageData(0,HAUT,64,64).data;let h=-1;for(let i=3;i<p.length;i+=4)if(p[i]>90){h=(i>>2)/64|0;break;}
  if(h<0)return m[k]=c;
  const nom=Object.keys(SPR).find(n=>IMG[n]===img), t=crane(sx,sy), pose=sens(sx,sy);if(t===null)return c; // les calques arrivent encore
  brut++;
  try{PEAU=peauDe(img);
    if(nom&&(BORD[nom]||h<t-8))U.fournie&&U.fournie(g,h,pose,nom,BORD[nom]||3);
    else if(t>=0)U.tenue(g,t,pose,rang(img),ag,h);
  }catch(e){if(!RATE){RATE=true;console.error('costume',e);}}finally{brut--;}
  return m[k]=c;
}
function dessine(img,...a){
  if(a.length===8&&a[2]===64&&a[3]===64&&img&&img.width===576&&img.height===384&&!(a[0]%64)&&!(a[1]%64)){
    const q=a[7]/64;return DI.call(this,costume(img,a[0],a[1],this===hctx||this===ectx),0,0,64,64+HAUT,a[4],a[5]-HAUT*q,a[6],a[7]+HAUT*q);}
  return DI.call(this,img,...a);
}
// ---------- les couleurs écrites en dur dans les dessins de la page ----------
// brut > 0 : l'univers dessine lui-même, ses couleurs ne se traduisent pas
let brut=0,VU=new Map();
const sans=f=>function(...a){brut++;try{return f.apply(this,a);}finally{brut--;}};
const traduit=k=>{let v=VU.get(k);if(v===undefined){const U=UNI.cur;v=U.couleurs[k]||(U.nuance&&U.nuance(k))||k;VU.set(k,v);}return v;};
// ---------- le plan ----------
// un plan du dépôt en 40 × 20 : le décor aux places fixes (tapis d'allée, verrière, chandelles, sabliers) y tombe juste
const STD=[['boss_desk',21,8],['meeting_table',19,3],['counter',2,2],['studio',28,4]];
const std=()=>COLS===40&&ROWS===20&&STD.every(([t,x,y])=>(LAYOUT.furniture||[]).some(f=>f.type===t&&f.at[0]===x&&f.at[1]===y));
const baies=U=>std()?U.baies:(LAYOUT.windows||[]).map(x=>[x+.1,1.6]);
function plan(U){ // buildBg : le fond du RDC, cuit une fois
  SCONCES=[];SCONCE_CV=null;R(g,0,0,W,H,U.fond);
  for(let y=0;y<ROWS;y++)for(let x=0;x<COLS;x++)if(floorOf[y][x])drawFloor(g,x,y,floorOf[y][x]);
  const S=std();if(S&&U.sols)U.sols(g);islandRugs(g);
  for(let y=1;y<ROWS;y++)for(let x=0;x<COLS;x++){if(!isFloor(x,y))continue;
    if(grid[y-1][x]===1)for(let i=0;i<8;i++)R(g,x*TS,y*TS+i,TS,1,`rgba(${U.ombre},${(.36-i*.045).toFixed(2)})`);
    if(grid[y][x-1]===1&&!GLASS.has((x-1)+','+y))for(let i=0;i<5;i++)R(g,x*TS+i,y*TS,1,TS,`rgba(${U.ombre},${(.25-i*.05).toFixed(2)})`);}
  for(let y=0;y<ROWS;y++)for(let x=0;x<COLS;x++){if(grid[y][x]===0)continue;const px=x*TS,py=y*TS,gl=GLASS.has(x+','+y);
    if(wallFront(x,y)||(y===1&&isFloor(x,2))){if(gl)U.verre(g,px,py,x,true);else{U.face(g,px,py,x,y);if(U.lampe(x,y))SCONCES.push([px+16,py+U.lampeY]);}}
    else if(gl){const l=isFloor(x-1,y)?floorOf[y][x-1]:null,r=isFloor(x+1,y)?floorOf[y][x+1]:null;if(r||l)drawFloor(g,x,y,r||l);U.verre(g,px,py,y,false);}
    else wallCap(g,x,y);}
  for(const [x,y] of DOORS){if(x===0||y===0||x===COLS-1||y===ROWS-1)continue;const h=grid[y][x-1]===1&&grid[y][x+1]===1;U.seuil(g,x*TS+2,y*TS+(h?26:2));}
  for(const d of LAYOUT.wall||[]){const t=WALL_DECOR[d.type];if(d.type==='whiteboard'||!t)continue;
    g.save();g.translate((d.at[0]-t.anchor[0])*TS,(d.at[1]-t.anchor[1])*TS);t.draw(g,d);g.restore();}
  if(S&&U.murs)U.murs(g);
  // les noms des pièces : traduits au dessin, le plan garde les siens ; certains passent sur une plaque (illisibles au sol)
  g.font=`bold 12px ${FONT_MONO}`;g.textAlign='center';
  const plaques=S?U.plaques:{};
  for(const l of LAYOUT.labels||[]){const s=U.noms[l.text]||l.text;if(plaques[l.text])continue;
    g.fillStyle='rgba(8,8,10,.6)';g.fillText(s,l.at[0]*TS+1,l.at[1]*TS+1);g.fillStyle=U.encre;g.fillText(s,l.at[0]*TS,l.at[1]*TS);}
  for(const l of LAYOUT.labels||[]){const p=plaques[l.text];if(!p)continue;const s=U.noms[l.text]||l.text,[x,y]=p,w=s.length*7.3+12;
    R(g,x*TS-w/2,y*TS-12,w,17,U.plaque[0]);R(g,x*TS-w/2,y*TS+4,w,1,U.plaque[1]);g.fillStyle=U.plaque[2];g.fillText(s,x*TS,y*TS);}
  g.textAlign='left';
}
function horloge(t){const x=LAYOUT.clock[0]*TS,y=LAYOUT.clock[1]*TS+16,p=dtf('en-GB',{hour:'numeric',minute:'numeric',hour12:false}).formatToParts(new Date(t)),v=k=>+p.find(q=>q.type===k).value,h=v('hour'),m=v('minute');
  ctx.fillStyle=UNI.cur.or;ctx.beginPath();ctx.arc(x,y,12,0,7);ctx.fill();ctx.fillStyle='#f5ead0';ctx.beginPath();ctx.arc(x,y,9,0,7);ctx.fill();ctx.strokeStyle='#2a1a10';
  for(const [a,l,e] of [[(h%12+m/60)/12,5,2],[m/60,8,1]]){ctx.lineWidth=e;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+Math.sin(a*6.283)*l,y-Math.cos(a*6.283)*l);ctx.stroke();}}
function fenetres(U,t,now){
  for(const [x,w] of baies(U)){const px=x*TS,pw=w*TS,py=std()?TS-22:TS-8,ph=std()?44:30;ctx.save();ctx.beginPath();ctx.rect(px,py,pw,ph);ctx.clip();U.baie(px,py,pw,ph,now,t);ctx.restore();U.cadre(px,py,pw,ph,Math.max(1,Math.round(w/U.travee)));}
  if(LAYOUT.clock)(U.horloge||horloge)(t);
}
// ---------- le paysage : derrière les fenêtres des étages, autour du plan et dans la cage de l'ascenseur ----------
// 88-parallaxe.js (bigCity) l'appelle à la place de la rue ; e : hauteur de l'œil, en étages
const crete=(g,L,H,y,a,f,k,s,p=6)=>{for(let x=0;x<L;x+=p){const h=(Math.sin((x+s*97)/f)+Math.sin((x+s*31)/(f*.43))*.5+Math.sin((x+s*13)/(f*.17))*.22)*a;R(g,x,Math.round((y+h)/p)*p,p,H*3,k);}};
const cone=(g,x,y,w,h,k,p=6)=>{for(let i=0;i<h;i+=p){const l=Math.max(p,w*i/h);R(g,Math.round((x-l/2)/p)*p,Math.round((y-h+i)/p)*p,Math.round(l/p)*p+p,p,k);}};
const tour=(g,x,y,w,h,mur,toit,feu)=>{R(g,x,y-h,w,h,mur);R(g,x,y-h,w*.25,h,'rgba(255,255,255,.12)');if(toit)cone(g,x+w/2,y-h,w*1.5,w*1.7,toit);for(let i=0;i<h/60;i++)R(g,x+w*.4,y-h+24+i*60,12,18,feu);};
const fondu=(g,L,H,a,b)=>{const q=g.createLinearGradient(0,0,0,H);q.addColorStop(0,a);q.addColorStop(1,b);g.fillStyle=q;g.fillRect(0,0,L,H);};
const etoiles=(g,L,H,n,k)=>{for(let i=0;i<n;i++)R(g,al(i,1)*L,al(i,2)*H,al(i,3)>.85?4:2,al(i,3)>.85?4:2,k||'#dfe6ff');};
const sousSol=(g,L,H,e,k,f)=>{if(e>=0)return;const y0=H*(1+e*1.05);R(g,0,y0,L,H*2,k[0]);for(let i=0;i<150;i++){const y=y0+al(i,8)*H*1.1;R(g,Math.floor(al(i,5)*L/6)*6,Math.floor(y/6)*6,12+al(i,4)*30,12,k[1+i%2]);}R(g,0,y0,L,12,k[3]);f&&f(y0);};
UNI.paysage=sans((g,L,H,e)=>{g.imageSmoothingEnabled=false;UNI.cur.paysage(g,L,H,e,nuit(),REDUCED_MOTION?0:performance.now(),PX.mx||0);});
// la lucarne des Combles montre ce même paysage, à sa hauteur
let VUE=null,VUT=0;
const vue=(x,y,w,H)=>{const n=performance.now();if(!VUE||n-VUT>110){VUT=n;VUE=VUE||document.createElement('canvas');VUE.width=w*4;VUE.height=H*4;UNI.paysage(VUE.getContext('2d'),w*4,H*4,4);}ctx.drawImage(VUE,x,y,w,H);};
// ---------- le véhicule des interventions (-1) ----------
// dessiné à sa taille puis agrandi d'un bloc : pas de rayures. Repère de csTruck : x de -72 à 74, y de -100 à 0 (le sol)
const TOILE=document.createElement('canvas');TOILE.width=192;TOILE.height=136;const cx=TOILE.getContext('2d');
const r=(x,y,w,h,c)=>R(cx,Math.round(x),Math.round(y),Math.round(w),Math.round(h),c);
const el=(x,y,a,b,c)=>{for(let j=-b;j<b;j+=2){const l=Math.round(a*Math.sqrt(Math.max(0,1-((j+1)/b)**2)));if(l>0)r(Math.round(x)-l,Math.round(y)+j,l*2,2,c);}};
const po=(p,c)=>{const ys=p.map(q=>q[1]),a=Math.floor(Math.min(...ys)),b=Math.max(...ys);for(let y=a;y<b;y+=2){const xs=[];p.forEach(([x1,y1],i)=>{const [x2,y2]=p[(i+1)%p.length],m=y+1;if((y1<=m)!==(y2<=m))xs.push(x1+(m-y1)*(x2-x1)/(y2-y1));});xs.sort((u,v)=>u-v);for(let i=0;i+1<xs.length;i+=2)r(Math.round(xs[i]),y,Math.max(1,Math.round(xs[i+1])-Math.round(xs[i])),2,c);}};
const pf=(p,c,b)=>{for(const [x,y] of [[-2,0],[2,0],[0,-2],[0,2]])po(p.map(q=>[q[0]+x,q[1]+y]),b);po(p,c);};
const ef=(x,y,a,b,c,k)=>{el(x,y,a+2,b+2,k);el(x,y,a,b,c);};
const bz=(p,t)=>[0,1].map(i=>(1-t)**3*p[0][i]+3*(1-t)**2*t*p[1][i]+3*(1-t)*t*t*p[2][i]+t**3*p[3][i]);
const tube=(p,a,b,c,k,h)=>{for(const [d,col,ox,oy] of [[2,k,0,0],[0,c,0,0],[-3,h,-1,-2]])for(let t=0;t<=1;t+=.05){const [x,y]=bz(p,t),q=Math.round(a+(b-a)*t)+d;if(q>0)el(x+ox,y+oy,q,q,col);}};
const halo=(x,y,l,c,a)=>{const q=cx.createRadialGradient(x,y,0,x,y,l);q.addColorStop(0,c.replace('A',a));q.addColorStop(1,c.replace('A',0));cx.fillStyle=q;cx.fillRect(x-l,y-l,l*2,l*2);};
const robinet=(c,h)=>{r(-62,-14,12,10,c);r(-62,-14,12,2,h);r(-59,-11,6,5,'#120c0a');};
// ---------- le veilleur : la tour de l'Œil, même fonction (69-oeil.js), un autre corps ----------
const ovale=(x,y,a,b,c)=>{ctx.fillStyle=c;ctx.beginPath();ctx.ellipse(x,y,a,b,0,0,7);ctx.fill();};
const vers=(x,y,tx,ty,a,b)=>{const d=Math.hypot(tx-x,ty-y)||1;return [(tx-x)/d*a,(ty-y)/d*b];};
function faisceau(U,x,y,tx,ty,k){const a=Math.atan2(ty-y,tx-x)+Math.PI/2,c=Math.cos(a),s=Math.sin(a),f=k>.6&&U.veilleur.alerte||U.veilleur.lueur,q=ctx.createLinearGradient(x,y,tx,ty);
  q.addColorStop(0,`rgba(${f},.42)`);q.addColorStop(1,`rgba(${f},.12)`);ctx.save();ctx.globalCompositeOperation='lighter';ctx.fillStyle=q;ctx.beginPath();ctx.moveTo(x-c*4,y-s*4);ctx.lineTo(tx-c*24,ty-s*18);ctx.lineTo(tx+c*24,ty+s*18);ctx.lineTo(x+c*4,y+s*4);ctx.fill();
  ctx.strokeStyle=`rgba(${f},.95)`;ctx.lineWidth=2;ctx.setLineDash([5,4]);ctx.beginPath();ctx.ellipse(tx,ty+14,26,11,0,0,7);ctx.stroke();ctx.restore();}
// ---------- poser, retirer ----------
const SAUVE_IM={};
function remplace(o){for(const k in o){if(!(k in SAUVE))SAUVE[k]=globalThis[k];globalThis[k]=o[k];}}
function refait(){ // tout ce qui est cuit d'avance
  for(const k in RECOLOR)delete RECOLOR[k];AT_BG=RD_BG=RT_BG=CS_BG=null;VUE=null;
  for(const k in HE_TH)delete HE_TH[k];PX.oublie();
  buildWorld();buildFurniture();buildBg();bakeFurniture();
}
let AVANT=null; // ce qui n'est pas une fonction : meubles, étages, enseigne, tour, fillStyle
const PROTO=typeof CanvasRenderingContext2D==='function'?CanvasRenderingContext2D.prototype:null;
function pose(U){
  const V=U.veilleur, K=U.etages.murs, fs=PROTO&&Object.getOwnPropertyDescriptor(PROTO,'fillStyle');
  AVANT={fs,meubles:{},etages:{},enseigne:CFG.enseigne,tour:OEIL_TOWER.draw};
  UNI.cur=U;UNI_MOTS=U.mots;UNI_LUM=U.lumiere;VU=new Map();CACHE=new WeakMap();
  const M=U.meubles(FURN_TYPES);
  for(const k in M){const t=FURN_TYPES[k];AVANT.meubles[k]=[...t.items];const S=std();t.items.splice(0,t.items.length,...M[k].filter(i=>S||!i.std));}
  for(const k in U.etages.noms){AVANT.etages[k]={...ETAGES[k]};Object.assign(ETAGES[k],U.etages.noms[k]);}
  CFG.enseigne={...U.enseigne,...(CFG.enseigne&&CFG.enseigne.text?{text:CFG.enseigne.text}:{})};
  for(const a of U.teintes||[])reteint(...a);
  if(U.images){const I=U.images();for(const k in I)if(DIMG[k]){SAUVE_IM[k]=SAUVE_IM[k]||DIMG[k];DIMG[k]=I[k];}}
  const S0={look:lookOf,holo:holoStyleOf,fond:csBackground,lum:drawLight,meubles:buildFurniture};
  remplace({
    drawFloor:sans((c,x,y,f)=>U.sol(c,x,y,f,x*TS,y*TS)),
    islandRugs:sans(c=>ISLANDS.forEach((cx,i)=>U.tapis(c,(cx-1.5)*TS,(IROWS[0]-1)*TS+16,4*TS,(IROWS.length+1)*TS,i))),
    wallCap:(c,x,y)=>U.cap(c,x*TS,y*TS,x,y,{l:!isWallAt(x-1,y),r:!isWallAt(x+1,y),t:!isWallAt(x,y-1),b:!isWallAt(x,y+1)}),
    buildBg:()=>plan(U),drawWindows:(t,now)=>fenetres(U,t,now),bossChair:sans(U.trone),
    // l'Œil du Bureau change de place avec son univers, sur un plan qui en a un
    buildFurniture:()=>{S0.meubles();if(OEIR&&std())OEIR={...OEIR,x:U.veilleur.place[0]*TS,y:U.veilleur.place[1]*TS};},
    drawLight:now=>{S0.lum(now);if(FLOOR===0)U.dessus(now,std());},
    // les étages : murs, cloisons, fenêtres (leurs sols passent par drawFloor)
    floorWall:sans(c=>{for(let x=0;x<AT_W/TS;x++){U.cap(c,x*TS,0,x,0,{t:1});U.face(c,x*TS,TS,x,2);}for(let i=0;i<8;i++)R(c,0,2*TS+i,AT_W,1,`rgba(10,8,6,${(.36-i*.045).toFixed(2)})`);}),
    wallV:(c,px,y0,y1)=>{for(let i=0;i<5;i++)R(c,px+8+i,y0,1,y1-y0,`rgba(10,8,6,${(.25-i*.05).toFixed(2)})`);R(c,px-8,y0,16,y1-y0,K[0]);R(c,px-6,y0,12,y1-y0,K[1]);R(c,px-6,y0,3,y1-y0,K[2]);for(let y=y0;y<y1-6;y+=48){R(c,px-8,y,16,7,K[2]);R(c,px-3,y+2,6,3,K[3]);}},
    atWindows:(now,xs)=>{for(const x of xs||AT_WINDOWS){const X=x*TS+4,Y=TS+3;R(ctx,X-1,Y-1,50,24,K[0]);R(ctx,X,Y,48,22,K[2]);ctx.save();ctx.beginPath();ctx.rect(X+2,Y+2,44,18);ctx.clip();ctx.translate(X+2,Y+2);ctx.scale(.44,.44);U.baie(0,0,100,44,now+x*900,T);ctx.restore();R(ctx,X+23,Y,2,22,K[2]);}},
    csBackground:()=>{const c=S0.fond(),q=c.getContext('2d');for(let y=2;y<CS_ROWS;y++)for(let x=0;x<CS_GX;x++)drawFloor(q,x,y,'carpetB');floorWall(q,99);wallV(q,CS_GX*TS,2*TS,CS_ROWS*TS);return c;},
    csCurtain:sans(U.rideau),cbSol:sans(U.combles.sol),cbLucarne:sans(U.combles.lucarne),
    csTruck:sans((x,y,vif,now,s)=>{ctx.save();try{cx.setTransform(1,0,0,1,0,0);cx.clearRect(0,0,192,136);cx.translate(96,124);U.vehicule(REDUCED_MOTION?0:now,vif);ctx.imageSmoothingEnabled=false;ctx.drawImage(TOILE,x-96*s,y-124*s,192*s,136*s);}finally{ctx.restore();}}),
    // le veilleur, plus grand sur le plan que dans la vignette de sa fiche (oeFace, 60 px de large)
    oeEye:(x,y,tx,ty,h)=>{const k=1.7;if(ctx.canvas.width<100)return V.regard(x,y,tx,ty,h);ctx.save();ctx.translate(x,y);ctx.scale(k,k);V.regard(0,0,(tx-x)/k,(ty-y)/k,h);ctx.restore();},
    oeFire:()=>{},oeBeam:(x,y,tx,ty,k)=>faisceau(U,x,y,tx,ty,k),
    // les casques et chapeaux de métier se superposeraient aux costumes
    lookOf:c=>{const l=S0.look(c);return l&&l.hat?{...l,hat:null}:l;},holoStyleOf:c=>S0.holo(c)||U.esprit,
    drawGear:()=>{},csHelmet:()=>{},mtChirurgien:()=>{},mtKit:()=>{},rdHat:()=>{},
    ...(U.fonctions?U.fonctions():{}),
  });
  OEIL_TOWER.draw=sans(()=>{if(OEIR)V.corps(OEIR.x,OEIR.y,OEIR.y-OE_H+20);});
  if(PROTO){PROTO.drawImage=dessine;
    if(fs&&fs.set)Object.defineProperty(PROTO,'fillStyle',{configurable:true,enumerable:fs.enumerable,get(){return fs.get.call(this);},set(v){fs.set.call(this,!brut&&typeof v==='string'&&v[0]==='#'?traduit(v):v);}});}
}
function retire(){
  if(!UNI.cur)return;
  for(const k in SAUVE){globalThis[k]=SAUVE[k];delete SAUVE[k];}
  for(const k in SAUVE_IM){DIMG[k]=SAUVE_IM[k];delete SAUVE_IM[k];}
  for(const k in AVANT.meubles){const t=FURN_TYPES[k];t.items.splice(0,t.items.length,...AVANT.meubles[k]);}
  for(const k in AVANT.etages)ETAGES[k]=AVANT.etages[k];
  CFG.enseigne=AVANT.enseigne;OEIL_TOWER.draw=AVANT.tour;
  if(PROTO){PROTO.drawImage=DI;if(AVANT.fs)Object.defineProperty(PROTO,'fillStyle',AVANT.fs);}
  AVANT=null;UNI.cur=null;UNI_MOTS=null;UNI_LUM=null;
}
// ---------- le choix ----------
const connu=id=>LISTE[id]?id:'';
let PRET=false;
UNI.ajoute=U=>{LISTE[U.id]=U;};
UNI.set=(id,garde)=>{ // '' : le Bureau ; un univers inconnu vaut le Bureau
  id=connu(id);UNI.voulu=id;if(garde)setPref('univers',id);
  if(!PRET||(UNI.cur?UNI.cur.id:'')===id)return;
  retire();if(id)pose(LISTE[id]);refait();
};
// un autre plan arrive (90-boot.js, applyLayout) : le décor aux places fixes en dépend, on retire avant et on repose après
UNI.autour=f=>{const U=UNI.cur;if(!U)return f();retire();const r=f();pose(U);refait();return r;};
// au démarrage : la préférence de ce navigateur, sinon le réglage de l'installation ; posé quand les images du décor sont là
UNI.init=()=>{
  const p=prefStr('univers',null);if(!UNI.voulu)UNI.voulu=connu(p===null?(CFG.ui||{}).univers:p);
  let n=0;(function attend(){
    if(n++<100&&Object.values(DIMG).some(im=>!im.complete))return void setTimeout(attend,60);
    PRET=true;UNI.set(UNI.voulu);})();
};
UNI.outils={al,lueur,motif,flamme,vol,nuit,robe,sur,COIFFE,crete,cone,tour,fondu,etoiles,sousSol,vue,cx,r,el,po,pf,ef,bz,tube,halo,robinet,ovale,vers,sans,rgbH};
UNI._={SAUVE,std,pose,retire,traduit};
return UNI;
})();
