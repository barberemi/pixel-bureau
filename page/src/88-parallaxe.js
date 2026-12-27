// ---------- la parallaxe : l'immeuble d'en face derrière les fenêtres, le métro aérien, l'ascenseur entre les étages ----------
// En face, un immeuble à l'américaine : boutiques au RDC, brique et escaliers de secours au 1er et au 2e, corniche et
// châteaux d'eau au 3e (le ciel ne s'ouvre qu'au 3e), un viaduc de métro entre le RDC et le 1er. Il suit l'heure (jour,
// nuit, vitrines allumées) et l'étage. Les fenêtres du RDC (drawWindows) et des étages (atWindows) le montrent, il glisse
// un peu avec la souris ; autour du plan (HUD), tous les étages ont la largeur du plus haut et la façade, floutée et
// assombrie, remplit les bandes ; changer d'étage prend l'ascenseur (la première montée aux Combles, lente, dans les
// étoiles). Les rames passent à l'horaire (rien de 1 h à 5 h) et pour ce qui arrive au Bureau : PR mergée, MEP partie,
// plus de jetons (Balrog : la rame reste à quai), la dernière à minuit. Options du menu pause : la parallaxe, le métro.
// « Réduire les animations » : la façade reste, sans mouvement (ni souris, ni ascenseur, ni rame).
const PX=(()=>{
const PX={on:pref('parallaxe',true)!==false,metro:['normal','events','off'].includes(prefStr('metro',''))?prefStr('metro',''):'normal',
  mx:0,tx:0,over:false,trans:null,elev:null,ready:false,balrog:false};
const ORIG={drawWindows,atWindows,setFloor};
const hh=(a,b)=>{let h=(a*374761393+b*668265263)|0;h=(h^(h>>>13))*1274126177|0;return((h^(h>>>16))>>>0)/4294967296;};
const elevOf=f=>({'-1':-1,0:0,1:1,2:2,3:3,4:4})[f]??0; // hauteur de l'œil, en étages
const FAR={c:[150,165,190],n:[40,48,78]}; // la ville lointaine derrière le toit d'en face
function cloud(g,x,y,a){g.fillStyle=`rgba(255,255,255,${a})`;g.fillRect(x,y,7,2);g.fillRect(x+2,y-1,4,1);g.fillRect(x+1,y+2,6,1);}
const box2=g=>(x,y,w,h,c)=>{if(w<=0||h<=0)return;g.fillStyle=c;g.fillRect(Math.round(x),Math.round(y),Math.round(w),Math.round(h));};

// ---------- le métro ----------
// sortes : normal (horaire), pr (PR mergée), mep (MEP partie en prod), balrog (à quai tant que les jetons manquent),
// minuit (la dernière, tout allumée ; ensuite plus rien jusqu'à 5 h)
const METRO={cur:null,queue:[],next:0,none:false,gap:0,last:false,band:'',seen:null,lastH:null,hits:{cv:[],bands:[]}};
const KIND={normal:{dur:10000},pr:{dur:9000,lab:'PR mergée ✓'},mep:{dur:8000,lab:'MEP 🚀'},balrog:{dur:11000,lab:'Plus de jetons'},minuit:{dur:13000,lab:'Dernière rame'}};
const LIVERY={normal:['#c9ccd0','#9aa0a8','#c0392b','#e4e6e8'],pr:['#c9ccd0','#9aa0a8','#2e9d57','#e4e6e8'],mep:['#f0a030','#b86e14','#f3ece0','#f7c878'],
  balrog:['#b9bcc0','#8a9098','#c0392b','#d8dadc'],minuit:['#3a4252','#262c38','#f0c674','#4a5466']};
const hourOf=t=>{const p=parisHM(t);return p.h+p.m/60;};
// l'intervalle entre deux rames (ms) à l'heure h (Paris), ou null : pas de rame
function headway(h,rnd=Math.random){const r=(a,b)=>(a+rnd()*(b-a))*60e3;
  if(h>=1&&h<5)return null;
  if((h>=7.5&&h<9.5)||(h>=17.5&&h<19.5))return r(2,3);
  if(h>=9.5&&h<17.5)return r(5,8);
  if(h>=23||h<1)return r(15,20);
  return r(8,12);}
const headwayBand=h=>h>=1&&h<5?'nuit':(h>=7.5&&h<9.5)||(h>=17.5&&h<19.5)?'pointe':h>=9.5&&h<17.5?'jour':h>=23||h<1?'tard':'soir';
// ce qui fait passer une rame, daté par les données : une PR mergée, une MEP qui part en prod
function trainEvents(t){
  const out=[], recent=at=>at&&at<=t&&t-at<FX_WIN;
  if(TEAM){for(const m of TEAM.merged_today||[]){const at=ms(m.mergedAt);if(recent(at))out.push({id:'pr:'+(m.repo||'')+'#'+m.n,kind:'pr',at,
      go:()=>openPr((otherRepo(m.repo)?m.repo:(CFG.github_repo||''))+'#'+m.n)});}
    for(const m of TEAM.meps||[]){const at=m.prod&&ms(m.prod.start);if(recent(at))out.push({id:'mep:'+m.tag+':'+at,kind:'mep',at,go:()=>{if(typeof hudOn==='function'&&hudOn())hudClose();select('tv');}});}}
  return out.sort((a,b)=>a.at-b.at);
}
function trainP(c,now){let p=(now-c.t0)/c.dur;const stop=.45;
  if(c.kind==='balrog'){if(c.hold&&PX.balrog)return Math.min(p,stop);
    if(c.hold){c.hold=false;if(p>stop){c.t0=now-stop*c.dur;p=stop;}}}
  return p;}
function trainPush(kind,go){if(PX.metro==='off'||REDUCED_MOTION)return;METRO.queue.push({kind,go});}
// à chaque image : les événements nouveaux (comme fxFrame, rien quand on fait glisser l'heure), le Balrog, minuit,
// l'horaire, puis la rame suivante
function metroTick(now){
  if(!DATA)return;
  const h=hourOf(T), drag=mode==='pause'&&!(typeof LOUPE!=='undefined'&&LOUPE.resume);
  if(drag){METRO.seen=null;METRO.lastH=null;}
  else{
    const evs=trainEvents(T);
    if(METRO.seen)for(const e of evs)if(!METRO.seen.has(e.id))trainPush(e.kind,e.go);
    METRO.seen=new Set(evs.map(e=>e.id));
    if(METRO.lastH!=null&&METRO.lastH>=23&&h<1)trainPush('minuit');
    METRO.lastH=h;
  }
  PX.balrog=typeof balAt==='function'&&!!BAL_CFG&&!!balAt(T);
  if(PX.balrog&&!(METRO.cur&&METRO.cur.kind==='balrog')&&!METRO.queue.some(x=>x.kind==='balrog'))trainPush('balrog');
  if(METRO.last&&h>=5&&h<22)METRO.last=false;
  const c=METRO.cur;
  if(c&&(trainP(c,now)>1||PX.metro==='off')){METRO.cur=null;METRO.gap=now+1500;if(c.kind==='minuit'){METRO.last=true;METRO.queue=METRO.queue.filter(x=>x.kind!=='normal');}}
  if(PX.metro==='off'){METRO.queue=[];return;}
  if(!METRO.cur&&METRO.queue.length&&now>=METRO.gap){const x=METRO.queue.shift();METRO.cur={...x,t0:now,dur:KIND[x.kind].dur,hold:x.kind==='balrog'};}
  const band=headwayBand(h);if(band!==METRO.band){METRO.band=band;METRO.next=0;}
  if(!METRO.next){const hw=headway(h);METRO.none=hw==null;METRO.next=now+(hw==null?30e3:hw);}
  if(now>=METRO.next){if(!METRO.none&&PX.metro==='normal'&&!METRO.last&&!METRO.cur&&!METRO.queue.length)trainPush('normal');METRO.next=0;}
}
// la rame sur le viaduc ; elle traverse le cadre en c.dur ms, à la même place dans toutes les fenêtres (coordonnées de la toile)
function drawTrain(g,box,X0,Y0,W_,H_,vy,Hs,U,night,vs){
  const c=METRO.cur;if(!c||PX.noTrain)return;
  const now=performance.now(), small=W_<200, LN=Hs*2.4, car=LN/3, span=small?(cv.width||1280):W_, p=trainP(c,now);
  const x0=(small?0:X0)-LN+p*(span+LN)+vs*.2, L=LIVERY[c.kind], lit=c.kind==='minuit'||night>.4, blink=Math.floor(now/350)%2;
  let a=1e9,b=-1e9;
  for(let i=0;i<3;i++){const cx=x0+i*(car+U);if(cx>X0+W_||cx+car<X0)continue;a=Math.min(a,cx);b=Math.max(b,cx+car);
    box(cx,vy-Hs*.28,car,Hs*.38,L[0]);box(cx,vy-Hs*.28,car,Math.max(U,Hs*.05),L[1]);box(cx,vy-Hs*.02,car,Math.max(U,Hs*.04),L[2]);
    for(let k=0;k<4;k++)box(cx+Hs*.06+k*LN/13,vy-Hs*.2,LN/18,Hs*.13,c.kind==='balrog'?(blink?'#7a3a30':'#5a2a24'):lit?'#f2e2a8':'#4a5a6a');}
  if(c.kind==='balrog'&&blink){const r=Math.max(U,Hs*.06);box(x0-r,vy-Hs*.18,r,r,'#ff3b30');box(x0+3*car+2*U,vy-Hs*.18,r,r,'#ff3b30');}
  const lab=KIND[c.kind].lab, fs=Math.round(Hs*.06); // le bandeau : lisible seulement en grand (autour du plan)
  if(lab&&fs>=7){g.font=`bold ${fs}px ${FONT_MONO}`;g.textBaseline='middle';const w=g.measureText(lab).width, bx=x0+car*1.5+U-w/2-fs*.5;
    box(bx,vy-Hs*.27,w+fs,fs*1.5,'#17191f');g.fillStyle='#f0c674';g.fillText(lab,Math.round(bx+fs*.5),Math.round(vy-Hs*.27+fs*.75));g.textBaseline='alphabetic';}
  // la rame d'une PR ou d'une MEP s'ouvre au clic : sa zone, en px de la toile
  const key=g.canvas===cv?'cv':g.canvas===BG?'bands':null;
  if(key&&c.go&&b>a){const m=g.getTransform(), x1=Math.max(a,X0), x2=Math.min(b,X0+W_), y1=Math.max(vy-Hs*.3,Y0), y2=Math.min(vy+Hs*.12,Y0+H_);
    if(x2>x1&&y2>y1)METRO.hits[key].push([m.a*x1+m.e,m.d*y1+m.f,m.a*x2+m.e,m.d*y2+m.f]);}
}
// le viaduc, à hauteur fixe entre le RDC et le 1er (il glisse avec la façade dans l'ascenseur) : du RDC, la rame passe
// en haut des fenêtres, du 1er en bas ; plus haut, il sort de la vue
function viaduct(g,box,X0,Y0,W_,H_,e,B,Hs,U,night,vs,street){
  const vy=B+(e-1)*Hs+Hs*.45;
  if(vy>=Y0+H_+Hs||vy<=Y0-Hs*2)return;
  const P=Hs*1.1;
  for(let i=Math.floor((X0-vs)/P)-1;i*P+vs<X0+W_+P;i++){const p0=i*P+vs;box(p0,vy+Hs*.2,Math.max(U,Hs*.1),street-vy,'#3d4a3f');
    for(let q=0;q<4;q++)box(p0-Hs*.2+q*Hs*.12,vy+Hs*.2+q*Hs*.06,Math.max(U,Hs*.04),Math.max(U,Hs*.04),'#3d4a3f');
    if(((i%3)+3)%3===0){box(p0+Hs*.02,vy-Hs*.34,Math.max(U,Hs*.02),Hs*.44,'#2a332c');box(p0-Hs*.03,vy-Hs*.37,Hs*.12,Math.max(U,Hs*.04),night>.5?'#ffd98a':'#59605a');
      if(night>.5)box(p0-Hs*.06,vy-Hs*.33,Hs*.18,Hs*.12,'rgba(255,217,138,.18)');}}
  box(X0,vy+Hs*.1,W_,Math.max(U,Hs*.12),'#4f5f52');box(X0,vy+Hs*.22,W_,U,'#2a332c');
  for(let x=Math.floor((X0-vs)/(4*U))*4*U+vs;x<X0+W_;x+=4*U)box(x,vy+Hs*.1,U,Math.max(U,Hs*.12),'#3d4a3f');
  drawTrain(g,box,X0,Y0,W_,H_,vy,Hs,U,night,vs);
}

// ---------- l'immeuble d'en face ----------
// g : contexte ; X0,Y0,W_,H_ : le cadre (déjà rempli de ciel) ; e : hauteur de l'œil ; U : px par unité ; S : hauteur
// d'un étage en unités ; shx : décalage horizontal (souris), en px
const SHOPS=[{aw:['#c0392b','#f3ece0'],sign:'#2b2f3a',ink:'#f0c674'},{aw:['#2e7d4f','#f3ece0'],sign:'#7a2e2e',ink:'#f3ece0'},
  {aw:['#2f5fa8','#e8e2d0'],sign:'#e0a020',ink:'#2b2f3a'},{aw:['#6b3fa0','#efe6f7'],sign:'#1f3b2e',ink:'#9be3b0'}];
function facade(g,X0,Y0,W_,H_,e,U,S,shx){
  const d=daylight(T), night=1-d.k, Hs=S*U, B=Y0+H_*.62, BW=Math.round(S*.8)*U, box=box2(g);
  const u=v=>Math.max(1,Math.round(v))*U; // une longueur en unités, arrondie, en px
  const roof=B+(e-3)*Hs, street=B+e*Hs;
  if(roof>Y0){const col=rgb(mixC(FAR.c,FAR.n,night)), cw=u(S*.22), sh=shx*.2; // derrière le toit : la ville lointaine
    for(let i=Math.floor((X0-sh)/cw)-1;i*cw+sh<X0+W_;i++){const bh=Hs*(.12+hh(i,41)*.3), bx=i*cw+sh;
      box(bx,roof+Hs*.05-bh,cw-U,bh+Hs,col);
      if(night>.25)for(let yy=roof-bh+U*2;yy<roof;yy+=U*3)for(let xx=bx+U;xx<bx+cw-U*2;xx+=U*2)if(hh(xx|0,yy|0)<.15*night)box(xx,yy,U,U,'rgba(255,215,140,.85)');}}
  const a=Math.floor((X0-shx)/BW)-1, b=Math.ceil((X0+W_-shx)/BW)+1;
  for(let s=0;s<3;s++){
    const bot=B+(e-s)*Hs, top=bot-Hs;if(top>Y0+H_||bot<Y0)continue;
    for(let i=a;i<=b;i++){
      const x=i*BW+shx, r=hh(i,s+3);
      if(s===0){ // la boutique : pilier, enseigne, store rayé, vitrine (ou porte)
        const sp=SHOPS[((i%4)+4)%4], sgnH=u(S*.13), awH=u(S*.1), awY=top+sgnH+u(S*.04);
        box(x,top,BW,Hs,'#6e4a3a');box(x,top,u(1.2),Hs,'#3b2a22');
        box(x+u(2),top+u(S*.03),BW-u(4),sgnH,sp.sign);
        for(let k=0;k<4;k++)box(x+u(4)+k*u(S*.12),top+u(S*.03)+sgnH*.35,u(S*.08),Math.max(U,sgnH*.3),sp.ink);
        for(let k=0,sw=u(S*.07);x+u(1.2)+k*sw<x+BW;k++)box(x+u(1.2)+k*sw,awY,Math.min(sw,x+BW-(x+u(1.2)+k*sw)),awH,sp.aw[k%2]);
        box(x+u(1.2),awY+awH,BW-u(1.2),U,'rgba(0,0,0,.35)');
        const gy=awY+awH+U, gh=bot-gy-u(S*.05);
        if(r<.3){box(x+BW*.4,gy,BW*.22,gh,'#2a1d16');box(x+BW*.4+U,gy+U,BW*.22-2*U,gh*.45,night>.4?'#f2c27a':'#5d7f95');}
        else{box(x+u(2.4),gy,BW-u(3.6),gh,night>.4?'#f2c27a':'#6f93ab');
          box(x+u(2.4),gy,BW-u(3.6),gh*.18,night>.4?'#ffe2a8':'#9cc0d6');
          if(night<=.4)for(let k=0;k<3;k++)box(x+u(4)+k*u(3),gy+gh*.3+k*u(2),U,gh*.4,'rgba(255,255,255,.18)');
          box(x+u(3.5),bot-u(S*.05)-gh*.25,BW-u(6),gh*.2,'rgba(40,30,25,.35)');} // l'étal en vitrine
        box(x,bot-u(S*.05),BW,u(S*.05),'#4a3a32');
      }else{ // brique, deux fenêtres à guillotine, parfois un escalier de secours
        box(x,top,BW,Hs,night>.5?'#5a3329':'#8a4b3a');
        for(let yy=top+u(3);yy<bot;yy+=u(3))box(x,yy,BW,Math.max(1,U>>1),'rgba(40,20,15,.25)');
        for(const fx of [.16,.58]){const wx=x+BW*fx, wy=top+Hs*.22, ww=BW*.26, wh=Hs*.52, lit=hh(i*7+s,fx*10|0)<.35+.45*night;
          box(wx-U,wy-U,ww+2*U,wh+2*U,'#e8dcc6');
          box(wx,wy,ww,wh,night>.4?(lit?'#f2c27a':'#2a2f45'):'#7fa6c0');
          if(night<=.4)box(wx+U,wy+U,ww*.3,wh*.4,'rgba(255,255,255,.25)');
          box(wx,wy+wh*.5-U*.5,ww,U,'#e8dcc6');box(wx-u(1.5),wy+wh+U,ww+u(3),u(1),'#d6c8ae');}
        if(r<.45){const k='#1c1d22', py=top+Hs*.78; // l'escalier de secours : plateforme, garde-corps, échelle
          box(x+BW*.08,py,BW*.84,u(1),k);box(x+BW*.08,py-Hs*.12,BW*.84,Math.max(1,U>>1),k);
          for(let q=0;q<6;q++)box(x+BW*.08+q*BW*.84/5-U*.5,py-Hs*.12,Math.max(1,U>>1),Hs*.12,k);
          for(let q=0;q<8;q++)box(x+BW*.3+q*BW*.05,py+q*Hs*.0275,u(1),u(1),k);}
      }
    }
    if(s===2){ // corniche, et un château d'eau sur le toit
      box(X0,top-u(2),W_,u(2.5),'#c9b79a');box(X0,top+U,W_,U,'rgba(0,0,0,.25)');
      for(let i=a;i<=b;i++){if(hh(i,77)>.25)continue;const x=i*BW+shx+BW*.3, w=BW*.32, h=Hs*.38, y0=top-u(2)-h*1.35;
        box(x+w*.15,y0+h,U,h*.35,'#3b2a22');box(x+w*.8,y0+h,U,h*.35,'#3b2a22');
        box(x,y0+h*.2,w,h*.8,'#7a5236');box(x-U,y0,w+2*U,h*.25,'#4a3426');
        for(let q=1;q<4;q++)box(x,y0+h*.2+q*h*.2,w,Math.max(1,U>>1),'#5a3c28');}
    }
  }
  if(!PX.noTrain)viaduct(g,box,X0,Y0,W_,H_,e,B,Hs,U,night,shx*1.3,street);
  if(street<Y0+H_){ // le trottoir et la rue, sous les boutiques
    box(X0,street,W_,u(S*.06),'#9a9890');box(X0,street+u(S*.06),W_,U,'#6b6a64');
    box(X0,street+u(S*.06)+U,W_,Y0+H_-street,'#3a3d42');
    for(let i=a*2;i<=b*2;i++)box(i*BW/2+shx*1.3,street+u(S*.2),BW*.2,U,'#e0c060');
  }
}
// une vitre : x0,y0,w,h en px de la toile ; elev : hauteur de l'œil (fractionnaire pendant l'ascenseur)
function pane(x0,y0,w,h,now,elev,amp){
  const d=daylight(T), k=d.k;
  ctx.save();ctx.beginPath();ctx.rect(x0,y0,w,h);ctx.clip();
  ctx.fillStyle=skyColor(T);ctx.fillRect(x0,y0,w,h);
  ctx.fillStyle=`rgba(255,240,220,${.10+.12*d.twi})`;ctx.fillRect(x0,y0+h-5,w,5); // plus clair vers l'horizon
  drawStars(x0,y0,w,h,now||0);
  if(k>.15){const drift=(now||0)/400, sh=PX.mx*amp*.1; // les nuages dérivent lentement
    for(let i=0;i<24;i++){const cx=Math.floor(((i*75+hh(i,3)*40+drift)%1800)-60+sh);
      if(cx>x0-10&&cx<x0+w)cloud(ctx,cx,y0+2+Math.floor(hh(i,9)*4),.55*k);}}
  facade(ctx,x0,y0,w,h,elev,1,12,Math.round(PX.mx*amp));
  ctx.restore();
}
const eyeElev=()=>PX.elev!=null?PX.elev:elevOf(FLOOR);
const step=()=>{PX.mx+=((PX.over&&!REDUCED_MOTION?PX.tx:0)-PX.mx)*.08;}; // la souris, lissée
drawWindows=function(t,now){
  if(!PX.on)return ORIG.drawWindows(t,now);
  METRO.hits.cv=[];step();const e=eyeElev();
  for(const x of LAYOUT.windows||[]){R(ctx,x*TS+4,TS+4,TS*1.5,20,'#e7e1d3');pane(x*TS+6,TS+6,TS*1.5-4,16,now,e,7);
    themeWindow(x*TS+6,TS+6,TS*1.5-4,16,now||0,x);R(ctx,x*TS+4+TS*.75,TS+4,2,20,'#e7e1d3');}
  const keep=LAYOUT.windows;LAYOUT.windows=[];try{ORIG.drawWindows(t,now);}finally{LAYOUT.windows=keep;} // l'horloge murale
};
atWindows=function(now,xs){
  if(!PX.on)return ORIG.atWindows(now,xs);
  METRO.hits.cv=[];step();const T_=AT_TS,e=eyeElev();
  for(const x of xs||AT_WINDOWS){R(ctx,x*T_+4,T_+4,T_*1.5,20,'#e7e1d3');pane(x*T_+6,T_+6,T_*1.5-4,16,now,e,7);
    themeWindow(x*T_+6,T_+6,T_*1.5-4,16,now,x);R(ctx,x*T_+4+T_*.75,T_+4,2,20,'#e7e1d3');}
};

// ---------- la façade en grand : autour du plan et dans la cage de l'ascenseur ----------
// Quand l'œil monte, la façade ne fait que se translater (Hs px par étage) : elle est dessinée une fois dans une bande
// haute, sans le viaduc (redessiné à chaque image, avec sa rame), refaite quand la taille ou la lumière change.
let STRIP=null, BG=null, OV=null;
function strip(W_,H_){
  const d=daylight(T), key=[W_,H_,Math.round(d.k*10),Math.round(d.twi*5),d.morning?1:0].join();if(STRIP&&STRIP.key===key)return STRIP;
  const U=6, S=Math.round(H_*.75/U), Hs=S*U, emax=4, h=Math.ceil(H_+emax*Hs), c=document.createElement('canvas');c.width=W_;c.height=h;
  const g=c.getContext('2d');g.imageSmoothingEnabled=false;PX.noTrain=true;
  try{for(let y=0;y<h;y+=H_){g.save();g.beginPath();g.rect(0,y,W_,H_);g.clip();facade(g,0,y,W_,H_,emax-y/Hs,U,S,0);g.restore();}}
  finally{PX.noTrain=false;}
  return STRIP={key,c,Hs,emax};
}
// la taille des calques : la résolution du plan (pas celle de l'écran), agrandie en pixels nets
function liftSize(){const r=cv.parentElement.getBoundingClientRect(), cr=cv.getBoundingClientRect(), k=cr.width?cv.width/cr.width:1;
  return [Math.max(1,Math.round(r.width*k)),Math.max(1,Math.round(r.height*k))];}
function bigCity(g,W_,H_,e){
  if(UNI.cur)return UNI.paysage(g,W_,H_,e); // 88-univers.js : le paysage de l'univers, jusqu'aux Combles (sans étoiles en plein jour)
  const d=daylight(T), night=1-d.k;
  g.fillStyle=skyColor(T);g.fillRect(0,0,W_,H_);
  g.fillStyle=`rgba(255,240,220,${.10+.14*d.twi})`;g.fillRect(0,H_*.5,W_,H_*.5);
  const st=strip(W_,H_), B=H_*.62;g.drawImage(st.c,0,Math.round(-(st.emax-Math.min(st.emax,Math.max(0,e)))*st.Hs));
  viaduct(g,box2(g),0,0,W_,H_,e,B,st.Hs,6,night,0,B+e*st.Hs);
  if(e<.05){const P=6, top=Math.round(H_*(1+e*.95)/P)*P; // sous le RDC : la terre monte dans la cage
    g.fillStyle='#6b6f75';g.fillRect(0,top-P*2,W_,P*2);
    for(let y=top,i=0;y<H_;y+=P*5,i++){g.fillStyle=['#4a3424','#3f2c1f','#4d3a2a','#3a281c'][i%4];g.fillRect(0,y,W_,P*5);}
    for(let i=0;i<90;i++){const x=Math.floor(hh(i,5)*W_/P)*P, y=top+Math.floor(hh(i,8)*(H_-top+H_)/P)*P;
      if(y<H_){g.fillStyle=hh(i,2)<.5?'#5a4636':'#2e2018';g.fillRect(x,y,P*(1+(i%2)),P);}}
    const py=top+Math.round((H_*.35)/P)*P;if(py<H_){g.fillStyle='#55606b';g.fillRect(0,py,W_,P*3);g.fillStyle='#3b444d';g.fillRect(0,py+P*2,W_,P);}
  }
}
// les étoiles en trois plans, les plus proches filent plus vite (v : vitesse, signe = sens du trajet)
const STARS={off:0,last:0};
function starfield(g,W_,H_,alpha,v){
  const now=performance.now(), dt=STARS.last?Math.min(50,now-STARS.last):16;STARS.last=now;if(!REDUCED_MOTION)STARS.off+=v*dt*.9;
  for(let L=0;L<3;L++){const sp=[.25,.6,1][L], n=[90,50,26][L], sz=[1,2,2][L], streak=Math.min(14,Math.abs(v)*sp*10);
    for(let i=0;i<n;i++){const x=Math.floor(hh(i,L*31+1)*W_), y=((hh(i,L*17+4)*H_+STARS.off*sp)%H_+H_)%H_, tw=REDUCED_MOTION?1:.65+.35*Math.sin(now/400+i);
      g.fillStyle=`rgba(255,250,225,${(alpha*tw*(.45+L*.25)).toFixed(2)})`;g.fillRect(x,Math.floor(y-(v>0?streak:0)),sz,sz+streak);}}
}
// ---------- l'échelle commune ----------
// La page agrandit le plan selon --plan-ratio (largeur / hauteur de l'étage). Sur le HUD, on lui donne le ratio de l'étage
// le plus haut : chaque étage a la même largeur à l'écran, et un étage moins haut laisse une bande au-dessus et au-dessous,
// où l'on voit la façade d'en face (la toile garde ses vraies proportions : les clics ne bougent pas). Les Combles gardent
// les leurs, dans les étoiles.
const common=()=>PX.ready&&PX.on&&!TV&&typeof hudOn==='function'&&hudOn();
const maxPlanH=()=>Math.max(H,...floorsOn().map(f=>f?atRows(f)*AT_TS:H));
function bands(){
  const wrap=cv.parentElement;if(BG&&BG.parentElement===wrap)return BG;BG=BG||document.createElement('canvas');BG.id='px-bands';BG.setAttribute('aria-hidden','true');
  Object.assign(BG.style,{position:'absolute',left:'0',top:'0',width:'100%',height:'100%',pointerEvents:'none',imageRendering:'pixelated'});
  wrap.insertBefore(BG,wrap.firstChild);return BG;
}
function applyScale(){
  if(!PX.ready)return;const on=common();
  document.documentElement.style.setProperty('--plan-ratio',String(cv.width/(on&&FLOOR!==4?maxPlanH():cv.height)));
  cv.classList.toggle('px-on',on);bands().style.display=on?'block':'none';
}
// la façade d'en face, vue de l'étage où l'on est, floutée et assombrie pour que le plan reste devant (moins la nuit :
// les vitrines allumées restent visibles)
function drawBands(){
  if(!common()||PX.trans)return;METRO.hits.bands=[];const b=bands(), [w,h]=liftSize();
  if(b.width!==w||b.height!==h){b.width=w;b.height=h;}
  const g=b.getContext('2d');g.imageSmoothingEnabled=false;
  if(FLOOR===4&&!UNI.cur){const gr=g.createLinearGradient(0,0,0,h);gr.addColorStop(0,'#05060f');gr.addColorStop(1,'#141833');g.fillStyle=gr;g.fillRect(0,0,w,h);
    starfield(g,w,h,1,.02);b.style.filter='';return;}
  bigCity(g,w,h,elevOf(FLOOR));
  g.fillStyle=`rgba(12,12,20,${(.26*(1-.6*(1-daylight(T).k))).toFixed(2)})`;g.fillRect(0,0,w,h);
  b.style.filter='blur(2.8px)';
}

// ---------- l'ascenseur ----------
// l'étage quitté glisse, les étages traversés passent, la façade défile dans la cage vitrée, le nouvel étage arrive ; le
// calque vit dans le même cadre que le plan (.cv-wrap), juste après lui : le HUD, au-dessus, reste visible
function overlay(){
  const wrap=cv.parentElement;if(OV&&OV.parentElement===wrap)return OV;OV=OV||document.createElement('canvas');OV.id='px-lift';OV.setAttribute('aria-hidden','true');
  Object.assign(OV.style,{position:'absolute',left:'0',top:'0',width:'100%',height:'100%',pointerEvents:'none',imageRendering:'pixelated',display:'none'});
  cv.after(OV);return OV;
}
const ease=p=>p<.5?2*p*p:1-Math.pow(-2*p+2,2)/2;
function lift(){
  const tr=PX.trans;if(!tr)return;
  const p=Math.min(1,(performance.now()-tr.t0)/tr.dur), q=ease(p), o=overlay(), [W_,H_]=tr.size||(tr.size=liftSize());
  if(o.width!==W_||o.height!==H_){o.width=W_;o.height=H_;}o.style.display='block';
  const g=o.getContext('2d');g.imageSmoothingEnabled=false;
  // chaque étage garde ses proportions, tous à la même échelle à un instant donné
  const imgs=tr.stack.map(x=>x==='live'?cv:x), sz=imgs.map(i=>[i.width,i.height]), nat=sz.map(([w,h])=>Math.min(W_/w,H_/(tr.common?Math.max(h,maxPlanH()):h)));
  const n=imgs.length, gap=.45*sz.reduce((m,[,h])=>m+h,0)/n, pos=[0];
  for(let k=1;k<n;k++)pos.push(pos[k-1]+sz[k-1][1]/2+sz[k][1]/2+gap*tr.gaps[k-1]);
  let rem=q*tr.wsum, k0=0;while(k0<n-2&&rem>tr.w[k0]){rem-=tr.w[k0];k0++;} // tronçon par tronçon (celui des étoiles pèse plus)
  const f=Math.min(1,rem/tr.w[k0]), c=pos[k0]+(pos[k0+1]-pos[k0])*f, sc=nat[k0]+(nat[k0+1]-nat[k0])*f;
  PX.elev=tr.elevs[k0]+(tr.elevs[k0+1]-tr.elevs[k0])*f;
  g.fillStyle='#000';g.fillRect(0,0,W_,H_);
  bigCity(g,W_,H_,PX.elev);g.fillStyle='rgba(30,26,22,.55)';for(let x=0;x<W_;x+=W_/6)g.fillRect(Math.round(x),0,6,H_); // les montants de la cage
  if(!UNI.cur&&(tr.floors[k0]===4||tr.floors[k0+1]===4)){const up=tr.floors[k0+1]===4, nu=up?Math.min(1,f*1.6):Math.max(0,1-f*1.6), v=Math.sin(Math.PI*f)*(tr.first?1:1.8);
    g.fillStyle=`rgba(8,10,28,${(nu*.92).toFixed(2)})`;g.fillRect(0,0,W_,H_);starfield(g,W_,H_,nu,v*tr.dir);}
  const slab=Math.round(12*sc/nat[n-1]);
  imgs.forEach((img,k)=>{
    const w=sz[k][0]*sc, h=sz[k][1]*sc, cy=H_/2-tr.dir*(pos[k]-c)*sc, x=(W_-w)/2, y=cy-h/2;
    if(y>H_+slab||y+h<-slab)return;
    g.drawImage(img,x,y,w,h);g.fillStyle='#2a221c';g.fillRect(x,y-slab,w,slab);g.fillRect(x,y+h,w,slab); // les dalles
    if(k>0&&k<n-1){const lab=(ETAGES[tr.floors[k]]||{}).n||'';g.font=`bold 22px ${FONT_MONO}`;const tw=g.measureText(lab).width;
      g.fillStyle='#f0c674';g.fillRect(x+w-tw-34,y+h+slab,tw+24,30);g.fillStyle='#17191f';g.fillText(lab,x+w-tw-22,y+h+slab+23);}
  });
  if(p>=1){if(tr.first){PX.starsSeen=true;setPref('px-etoiles-vu','1');}PX.trans=null;PX.elev=null;drawBands();o.style.display='none';return;}
  requestAnimationFrame(lift);
}
// la durée d'un trajet : ~0,8 s pour un étage ; un tronçon des étoiles (vers les Combles) pèse plus, et la première
// montée, plus encore (la découverte, ~5 s)
function liftPlan(from,to,first){
  const e0=elevOf(from), e1=elevOf(to), dir=e1>e0?1:-1;
  const mids=floorsOn().filter(x=>(elevOf(x)-e0)*dir>0&&(e1-elevOf(x))*dir>0).sort((a,b)=>(elevOf(a)-elevOf(b))*dir);
  const floors=[from,...mids,to], w=floors.slice(1).map((x,k)=>x===4||floors[k]===4?(first?7.5:1.8):1);
  const stars=w.some(x=>x>1), wsum=w.reduce((a,b)=>a+b,0);
  return {floors,mids,dir,w,wsum,gaps:w.map(x=>x>1?(first?4.5:2.2):1),elevs:floors.map(elevOf),dur:stars?500+620*wsum:450+350*wsum};
}
setFloor=function(f){
  const from=FLOOR, anim=PX.ready&&PX.on&&!REDUCED_MOTION&&!TV;
  const old=anim?document.createElement('canvas'):null;if(old){old.width=cv.width;old.height=cv.height;old.getContext('2d').drawImage(cv,0,0);}
  const r=ORIG.setFloor(f);
  if(anim&&FLOOR!==from){
    const first=FLOOR===4&&elevOf(FLOOR)>elevOf(from)&&!PX.starsSeen&&prefStr('px-etoiles-vu','')!=='1', P=liftPlan(from,FLOOR,first);
    PX.trans={...P,t0:performance.now(),first,common:common(),stack:[old,...P.mids.map(m=>SHOTS[m]&&performance.now()-SHOTS[m].at<90000?SHOTS[m].c:shoot(m)),'live']};
    requestAnimationFrame(lift);
  }
  applyScale();drawBands();return r;
};
// chaque étage dessiné une fois hors écran, en tâche de fond : l'ascenseur montre les étages traversés sans geler
// (le décor d'un étage se construit à sa première image) ; refait au plus toutes les 90 s
const SHOTS={};
function shoot(f){
  const keep={FLOOR,AT_H,ctx}, w=f?AT_W:W, h=f?atRows(f)*AT_TS:H, c=document.createElement('canvas');c.width=w;c.height=h;
  try{ctx=c.getContext('2d');ctx.imageSmoothingEnabled=false;FLOOR=f;if(f)AT_H=h;if(HE_DRAW[f])HE_DRAW[f](performance.now());}
  catch(e){} // une vignette ratée : l'ascenseur montre une case vide, la page continue
  finally{FLOOR=keep.FLOOR;AT_H=keep.AT_H;ctx=keep.ctx;}
  return c;
}
const idle=f=>(window.requestIdleCallback||(g=>setTimeout(g,200)))(f);
function warmFloors(){if(PX.trans||!PX.on||REDUCED_MOTION)return;for(const f of floorsOn()){if(f===FLOOR||(SHOTS[f]&&performance.now()-SHOTS[f].at<90000))continue;
  SHOTS[f]={c:shoot(f),at:performance.now()};return idle(warmFloors);}}

// ---------- ↑ ↓ : l'étage voisin ----------
// Seulement sur le HUD, et jamais quand les flèches servent ailleurs : le digicode (son code se tape aux flèches), le menu
// pause, un panneau du HUD, une fenêtre, une carte Kronn, la loupe, l'hyperespace, l'éditeur d'avatar, le mode TV, une
// saisie ou un bouton qui a le focus. Les Combles ne s'atteignent ainsi qu'une fois découvertes ; pendant un trajet, rien.
function floorKeyBlocked(e){
  if(e.defaultPrevented||e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return true;
  if(typeof hudOn!=='function'||!hudOn()||TV||EDIT||HYPER||KM_OPEN)return true;
  if(typeof DIGI!=='undefined'&&DIGI.open)return true;
  if(HUD.menu||HUD.panel||document.querySelector('.bp-modal')||(typeof LOUPE!=='undefined'&&LOUPE.cur))return true;
  const a=document.activeElement;
  return !!(a&&a!==document.body&&a!==cv&&a.closest&&a.closest('input,textarea,select,[contenteditable],button,[role=button],[role=listbox],[tabindex]'));
}
const floorStack=()=>[...floorsOn(),...(comblesOn()?[4]:[])].sort((a,b)=>elevOf(a)-elevOf(b));
function floorKey(e){
  if(e.key!=='ArrowUp'&&e.key!=='ArrowDown')return;
  if(floorKeyBlocked(e))return;
  e.preventDefault();if(PX.trans)return;
  const L=floorStack(), i=L.indexOf(FLOOR), j=i+(e.key==='ArrowUp'?1:-1);
  if(i<0||j<0||j>=L.length){if(!REDUCED_MOTION)cv.animate([{transform:'translateY(0)'},{transform:`translateY(${e.key==='ArrowUp'?-10:10}px)`},{transform:'translateY(0)'}],{duration:220,easing:'ease-out'});return;}
  setFloor(L[j]);hudRender();
}

// ---------- clic sur une rame ----------
// seulement un clic sur le plan ou son décor : un bouton posé dessus (« ✕ Revenir » d'une scène) garde le sien
function trainHit(e){
  if(![cv,BG,OV,cv.parentElement].includes(e.target))return false;
  const cr=cv.getBoundingClientRect(), onPlan=e.clientX>=cr.left&&e.clientX<=cr.right&&e.clientY>=cr.top&&e.clientY<=cr.bottom;
  for(const [key,el] of [['cv',cv],['bands',BG]]){if(!el||(key==='bands'&&onPlan))continue;const r=el.getBoundingClientRect();if(!r.width)continue;
    const x=(e.clientX-r.left)*el.width/r.width, y=(e.clientY-r.top)*el.height/r.height;
    if(METRO.hits[key].some(([a,b,c,d])=>x>=a&&x<=c&&y>=b&&y<=d))return true;}
  return false;
}

// ---------- les options (menu pause) ----------
function setOn(v){
  PX.on=!!v;setPref('parallaxe',PX.on);
  if(!PX.on){ORIG.setFloor(FLOOR);if(OV)OV.style.display='none';PX.trans=null;PX.elev=null;}
  applyScale();drawBands();
}
function setMetro(v){if(!['normal','events','off'].includes(v))return;PX.metro=v;setPref('metro',v);
  if(v!=='normal')METRO.queue=METRO.queue.filter(x=>x.kind!=='normal');}

function init(){
  cv.addEventListener('mousemove',e=>{const r=cv.getBoundingClientRect();PX.tx=((e.clientX-r.left)/r.width-.5)*2;PX.over=true;});
  cv.addEventListener('mouseleave',()=>{PX.over=false;});
  addEventListener('keydown',floorKey);
  const wrap=cv.parentElement;
  wrap.addEventListener('click',e=>{const c=METRO.cur;if(!c||!c.go||!trainHit(e))return;e.stopPropagation();e.preventDefault();c.go();},true);
  wrap.addEventListener('mousemove',e=>{const on=!!(METRO.cur&&METRO.cur.go)&&trainHit(e);
    if(on){cv.style.cursor='pointer';wrap.dataset.pxTrain='1';}else if(wrap.dataset.pxTrain){cv.style.cursor='';delete wrap.dataset.pxTrain;}},true);
  addEventListener('resize',()=>setTimeout(()=>{applyScale();drawBands();},50));
  requestAnimationFrame(()=>{PX.ready=true;applyScale();drawBands();}); // après la première image du plan
  // la façade autour du plan suit la lumière (toutes les secondes) ; pendant un passage de rame et aux Combles (les
  // étoiles scintillent), ~20 images par seconde
  let at=0, had=false, warm=performance.now()-42500;
  (function frame(){const now=performance.now();metroTick(now);
    if(((METRO.cur||had)&&FLOOR!==4&&now-at>50)||(FLOOR===4&&!REDUCED_MOTION&&now-at>120)||now-at>1000){at=now;drawBands();}
    if(now-warm>45000){warm=now;idle(warmFloors);} // les vignettes des étages, la première fois 2,5 s après le chargement
    had=!!METRO.cur;requestAnimationFrame(frame);})();
  setTimeout(()=>idle(()=>{try{const [w,h]=liftSize();strip(w,h);}catch(e){}}),1200); // la bande, avant le premier trajet
}
PX.oublie=()=>{for(const k in SHOTS)delete SHOTS[k];if(PX.ready)drawBands();}; // le décor change (88-univers.js)
PX.init=init;PX.setOn=setOn;PX.setMetro=setMetro;
PX._={METRO,KIND,headway,headwayBand,trainEvents,metroTick,trainP,liftPlan,floorKeyBlocked,floorStack,trainHit,elevOf,drawBands,liftSize,trainPush}; // pour les tests
return PX;
})();
