// ---------- le Balrog du RDC : le quota de jetons d'un fournisseur suivi est épuisé ----------
// Kronn dit quel fournisseur est bloqué (LIVE.quotas, live_snapshot.py : {provider, from, to, reset_at}, datés par le
// relevé). Tant qu'un fournisseur de scenes.balrog.fournisseurs (ClaudeCode par défaut) l'est :
// - l'arrivée (BAL_IN, fxEvents) : son fouet de feu fait le tour du cadre, le sol de l'allée se fend, il sort de la faille ;
// - il reste là, le fouet tient le cadre, un coup de fouet de temps en temps, le bandeau donne l'heure de retour annoncée ;
// - le départ : le canard vient poser un jeton devant lui, il le ramasse et redescend, le fouet se retire.
// Le corps vient de la planche générée (sprites/common/balrog/, decoupe.py fouet : six poses sans fouet) ; le fouet est
// dessiné ici, depuis la main, d'une forme à la suivante. scenes.balrog à false : rien. Avec « réduire les animations » :
// le bandeau et un cadre fixe.
const BAL_CFG=(()=>{const s=(CFG.scenes||{}).balrog;return s===false?null:{fournisseurs:['ClaudeCode'],...(s||{})};})();
const BAL_IN=24e3, BAL_PAY=14, BAL_STEP=700, BAL_EVERY=4*60e3; // BAL_STEP : ms par case du canard, deux fois son pas de promenade, 22 s de trajet au plus
// la planche (balrog-poses.json) : case, pieds, main de chaque pose, attache de la flamme et de l'éclat
const BAL_CELL=[201,180], BAL_FOOT=[68,179], BAL_HANDS=[[137,109],[130,131],[133,110],[126,136],[143,137],[141,144]], BAL_TIP=[100,176], BAL_STAR=[100,90];
const balCl=(u,a,b)=>Math.max(0,Math.min(1,(u-a)/(b-a))), balEase=u=>u<.5?2*u*u:1-Math.pow(-2*u+2,2)/2;
const balName=p=>String(p||'').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/ Cli$/,'');
// les blocages des fournisseurs suivis, datés : {from, to (null : dure encore), reset, provider}
function balBlocks(){
  if(!BAL_CFG)return [];
  if(SCENE_DEMO&&SCENE_DEMO.flag==='balrog')return [{from:SCENE_DEMO.s+1e3,to:null,reset:null,provider:BAL_CFG.fournisseurs[0]}]; // la galerie : son arrivée
  if(SCENE_DEMO&&SCENE_DEMO.flag==='balrog_out')return [{from:SCENE_DEMO.s-20*60e3,to:SCENE_DEMO.s+3e3,reset:null,provider:BAL_CFG.fournisseurs[0]}]; // son départ : déjà là, le canard arrive
  return ((LIVE&&LIVE.quotas)||[]).filter(q=>q&&q.from&&BAL_CFG.fournisseurs.includes(q.provider))
    .map(q=>({from:ms(q.from),to:q.to?ms(q.to):null,reset:q.reset_at?ms(q.reset_at):null,provider:q.provider})).sort((a,b)=>a.from-b.from);
}
const balAt=t=>balBlocks().find(b=>b.from<=t&&(b.to===null||t<b.to))||null;
// où il sort : la case libre la plus proche du milieu de l'allée, avec deux cases libres de chaque côté
let BAL_SPOT=null;
function balSpot(){
  if(BAL_SPOT&&BAL_SPOT.layout===LAYOUT)return BAL_SPOT;
  const tx=W*.54, ty=H*.64, free=(x,y)=>walkable(x,y)&&!seatTiles.has(x+','+y);
  let best=null;
  for(let y=0;y<ROWS;y++)for(let x=2;x<COLS-2;x++){
    if(![-2,-1,0,1,2].every(d=>free(x+d,y)))continue;
    const c=tileCenter(x,y), d=Math.hypot(c.x-tx,c.y-ty);
    if(!best||d<best.d)best={d,x:c.x,y:c.y+6,tile:[x,y]};
  }
  return BAL_SPOT={layout:LAYOUT,...(best||{x:tx,y:ty,tile:null})};
}
// le départ : le chemin du canard, de là où il est à l'heure du retour jusqu'à côté de lui ; sans canard, il redescend seul
let BAL_PLAN={id:null};
function balPlan(b){
  const id='bal:out:'+b.to; if(BAL_PLAN.id===id)return BAL_PLAN;
  const S=balSpot(), d=S.tile&&duckWalk(b.to);
  let pts=null;
  if(d&&d.tile){
    const free=(x,y)=>walkable(x,y)&&!seatTiles.has(x+','+y), [sx,sy]=S.tile;
    const to=[[sx+6,sy],[sx+5,sy],[sx+6,sy+1],[sx-5,sy],[sx+4,sy]].find(([x,y])=>free(x,y));
    if(to)pts=[d.tile,...(findPath(d.tile[0],d.tile[1],to[0],to[1])||[])];
  }
  const step=pts?Math.min(BAL_STEP,22e3/Math.max(1,pts.length-1)):0, a=pts?(pts.length-1)*step/1e3:0;
  return BAL_PLAN={id,pts,step,a,ms:(a+(pts?Math.max(BAL_PAY,8+a):8))*1e3};
}
function balFxEvents(recent){
  if(!BAL_CFG||REDUCED_MOTION)return [];
  const out=[];
  for(const b of balBlocks()){
    if(recent(b.from))out.push({id:'bal:in:'+b.from,kind:'bal_in',at:b.from,ms:BAL_IN,b});
    if(b.to&&recent(b.to)){const p=balPlan(b);out.push({id:p.id,kind:'bal_out',at:b.to,ms:p.ms,b,plan:p});}
  }
  return out;
}
// le canard pendant le départ : il marche jusqu'à lui, attend, puis repart par où il est venu (41-render.js)
function balDuck(now){
  const e=fxOf('bal_out'); if(!e||!e.plan.pts)return null;
  const P=e.plan.pts, n=P.length-1, u=(now-e.t0)/1e3, a=e.plan.a, back=u>a+8;
  const f=n?Math.max(0,Math.min(n,(back?a-(u-a-8):u)*1e3/e.plan.step)):0, i=Math.min(Math.max(0,n-1),Math.floor(f)), k=n?f-i:0;
  const p0=P[i], p1=P[Math.min(n,i+1)], c0=tileCenter(p0[0],p0[1]), c1=tileCenter(p1[0],p1[1]), moving=n>0&&f>0&&f<n;
  const dir=moving?(back?duckDir(p1,p0):duckDir(p0,p1)):balSpot().x<c1.x?'left':'right';
  return {x:c0.x+(c1.x-c0.x)*k,y:c0.y+(c1.y-c0.y)*k,tile:k<.5?p0:p1,dir,moving,call:false};
}
// ---------- le fouet : une forme = sa longueur et l'angle de chacun de ses BAL_N segments ; on passe de l'une à l'autre ----------
const BAL_N=40, BAL_S=.493;
function balShape(pts){
  const seg=pts.slice(1).map((p,i)=>Math.hypot(p[0]-pts[i][0],p[1]-pts[i][1])), L=seg.reduce((s,v)=>s+v,0);
  const at=d=>{let i=0;while(i<seg.length-1&&d>seg[i]){d-=seg[i];i++;}const k=seg[i]?Math.min(1,d/seg[i]):0;return [pts[i][0]+(pts[i+1][0]-pts[i][0])*k,pts[i][1]+(pts[i+1][1]-pts[i][1])*k];};
  let q=[];for(let i=0;i<=BAL_N;i++)q.push(at(L*i/BAL_N));
  for(let r=0;r<3;r++)q=q.map((p,i)=>i&&i<BAL_N?[(q[i-1][0]+2*p[0]+q[i+1][0])/4,(q[i-1][1]+2*p[1]+q[i+1][1])/4]:p);
  const a=[];let prev=0, len=0;
  for(let i=0;i<BAL_N;i++){let v=Math.atan2(q[i+1][1]-q[i][1],q[i+1][0]-q[i][0]);
    if(i){while(v-prev>Math.PI)v-=2*Math.PI;while(v-prev<-Math.PI)v+=2*Math.PI;}a.push(prev=v);len+=Math.hypot(q[i+1][0]-q[i][0],q[i+1][1]-q[i][1]);}
  return {L:len*BAL_S,a};
}
// formes relevées sur la planche d'origine (px de la planche, depuis la main) : enroulé au repos, ramené, lancé en arrière, claqué
const BAL_COIL=balShape([[0,0],[14,-12],[32,-14],[44,0],[44,20],[32,43],[12,60],[-13,76],[-32,93],[-35,113],[-20,128],[7,133],[42,130],[62,118],[62,103],[40,96],[12,98],[-6,108],[7,120],[32,116]]);
const BAL_WIND=balShape([[0,0],[23,-13],[43,-13],[53,7],[46,32],[28,57],[30,80],[53,94],[78,92],[98,72],[108,44],[114,27]]);
const BAL_BACK=balShape([[0,0],[14,-16],[20,-40],[10,-66],[-12,-88],[-44,-100],[-80,-96],[-108,-78],[-122,-52]]);
const BAL_LASH=balShape([[0,0],[18,22],[43,19],[63,-13],[93,-31],[123,-18],[153,12],[183,17],[208,-3],[233,-38],[258,-58],[283,-48],[308,-13],[333,15],[363,17],[393,-3],[405,-19]]);
const balMix=(a,b,t)=>{t=t*t*(3-2*t);return {L:a.L+(b.L-a.L)*t,a:a.a.map((v,i)=>v+(b.a[i]-v)*t)};};
// les points du fouet depuis la main ; au sol il raccourcit plutôt que de le traverser
function balWhip(sh,hx,hy,floor,wob,ph){
  const st=sh.L/BAL_N, P=[[hx,hy]];
  for(let i=0;i<BAL_N;i++){const a=sh.a[i]+wob*Math.sin(ph-i*.28)*(i/BAL_N), p=P[i];P.push([p[0]+Math.cos(a)*st,p[1]+Math.sin(a)*st]);}
  const low=Math.max(...P.map(p=>p[1]))-hy, room=floor-hy;
  return low>room&&room>0?P.map(p=>[hx+(p[0]-hx)*room/low,hy+(p[1]-hy)*room/low]):P;
}
const BAL_FIRE=[['#7a1610',2.4],['#e25c14',1.8],['#fa961e',1.3],['#ffd054',.7]];
function balStroke(P){
  for(const [c,r] of BAL_FIRE){ctx.fillStyle=c;
    for(let i=0;i<P.length-1;i++)for(let k=0;k<3;k++){const x=P[i][0]+(P[i+1][0]-P[i][0])*k/3, y=P[i][1]+(P[i+1][1]-P[i][1])*k/3, rr=r*(1-.3*i/P.length)+.3;
      ctx.fillRect(Math.round(x-rr),Math.round(y-rr),Math.max(1,Math.round(rr*2)),Math.max(1,Math.round(rr*2)));}}
}
// le coup de fouet, u secondes après son début : {pose, forme, éclat (0 à 1)} ; null une fois fini
const BAL_HIT=[[2,BAL_COIL,BAL_COIL,.3],[3,BAL_COIL,BAL_WIND,.3],[4,BAL_WIND,BAL_BACK,.45],[5,BAL_BACK,BAL_LASH,.22],[5,BAL_LASH,BAL_LASH,.8],[2,BAL_LASH,BAL_COIL,.5]];
const BAL_HIT_S=BAL_HIT.reduce((s,x)=>s+x[3],0);
function balHit(u){
  if(u<0)return null;
  for(const [pose,a,b,d] of BAL_HIT){if(u<d)return {pose,sh:a===b?a:balMix(a,b,u/d),star:a===BAL_LASH&&b===BAL_LASH?Math.min(1,u/.15)*(1-balCl(u,.5,.8)):0,wob:a===b?.1:.05};u-=d;}
  return null;
}
// lui : une pose de la planche, les pieds en (x, y+dy), coupé au ras du sol (il sort de la faille), et son fouet
function balFigure(x,y,dy,st,now){
  const img=IMG['balrog_poses']; if(!ready(img))return;
  const [cw,ch]=BAL_CELL, ox=Math.round(x)-BAL_FOOT[0], oy=Math.round(y+dy)-BAL_FOOT[1], h=BAL_HANDS[st.pose];
  const P=balWhip(st.sh,ox+h[0],oy+h[1],y-2+dy,st.wob,now/260), tip=P[P.length-1];
  ctx.save();ctx.beginPath();ctx.rect(0,0,W,y+4);ctx.clip();ctx.imageSmoothingEnabled=false;
  balStroke(P);
  if(st.star>0){ctx.globalAlpha=st.star;ctx.drawImage(img,7*cw,0,cw,ch,Math.round(tip[0])-BAL_STAR[0],Math.round(tip[1])-BAL_STAR[1],cw,ch);ctx.globalAlpha=1;}
  else ctx.drawImage(img,6*cw,0,cw,ch,Math.round(tip[0])-BAL_TIP[0],Math.round(tip[1])-BAL_TIP[1]+3,cw,ch);
  ctx.drawImage(img,st.pose*cw,0,cw,ch,ox,oy,cw,ch);
  ctx.restore();
}
// ---------- le sol et le cadre ----------
function balCrack(cx,cy,w,open,now){
  if(open<=0)return;
  const top=[], bot=[];
  for(let i=0;i<=40;i++){const u=i/40, x=cx-w+u*2*w, o=Math.pow(Math.sin(u*Math.PI),.7)*22*open, j=(hash(i,7)-.5)*9;top.push([x,cy-o+j]);bot.push([x,cy+o*.55+j]);}
  const g=ctx.createRadialGradient(cx,cy,4,cx,cy,w*1.1);g.addColorStop(0,`rgba(255,120,20,${.55*Math.min(1,open)})`);g.addColorStop(1,'rgba(255,60,0,0)');
  ctx.fillStyle=g;ctx.fillRect(cx-w*1.2,cy-w*.7,w*2.4,w*1.4);
  ctx.save();ctx.fillStyle='#160608';ctx.beginPath();top.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));bot.slice().reverse().forEach(([x,y])=>ctx.lineTo(x,y));ctx.fill();ctx.clip();
  for(let i=0;i<w/2;i++){const q=hash(i,Math.floor(now/160)%7);R(ctx,cx-w+i*4,cy+6*open-q*8,4,30,q>.6?'#ffb020':q>.35?'#ff5a14':'#a81c08');} // la lave au fond
  ctx.restore();
  ctx.strokeStyle='#050203';ctx.lineWidth=2;ctx.beginPath();top.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.stroke();
}
function balScorch(cx,cy,w,a){
  ctx.fillStyle=`rgba(20,10,8,${.5*a})`;ctx.beginPath();ctx.ellipse(cx,cy,w,w*.2,0,0,7);ctx.fill();
  ctx.strokeStyle=`rgba(10,4,4,${.8*a})`;ctx.lineWidth=2;ctx.beginPath();for(let i=0;i<=30;i++)ctx.lineTo(cx-w*.8+i*w*1.6/30,cy+(hash(i,7)-.5)*8);ctx.stroke();
}
// le fouet le long du cadre, de p0 à p1 (parts du pourtour, depuis le coin haut droit, vers la gauche) ; still : sans onde
function balRope(p0,p1,now,still){
  if(p1<=p0)return;
  const m=9, wd=W-2*m, hd=H-2*m, pm=2*(wd+hd), t=still?0:now/200;
  const at=s=>{if(s<wd)return [W-m-s,m,0,1];s-=wd;if(s<hd)return [m,m+s,1,0];s-=hd;if(s<wd)return [m+s,H-m,0,-1];s-=wd;return [W-m,H-m-s,-1,0];};
  for(const [c,r] of [['#7a1610',5],['#e25c14',4],['#fa961e',3],['#ffd054',2]]){ctx.fillStyle=c;
    for(let s=p0*pm;s<p1*pm;s+=3){const [x,y,nx,ny]=at(s), w=still?0:Math.sin(s*.045-t)*3;ctx.fillRect(Math.round(x+nx*w-r),Math.round(y+ny*w-r),r*2,r*2);}}
  for(let s=Math.ceil(p0*pm/46)*46;s<p1*pm;s+=46){const [x,y]=at(s), f=still?0:Math.floor(now/110+s)%3; // petites flammes le long de la corde
    for(const [c,d] of [['#ff5a14',0],['#ffb020',2],['#fff0a0',4]]){ctx.fillStyle=c;ctx.beginPath();ctx.moveTo(x-8+d,y-2);ctx.lineTo(x-4+d/2,y-12+d*1.5-f*2);ctx.lineTo(x,y-5);ctx.lineTo(x+4-d/2,y-13+d*1.5+f);ctx.lineTo(x+8-d,y-2);ctx.fill();}}
}
function balFrame(k,now,still){
  ctx.fillStyle=`rgba(24,4,2,${.34*k})`;ctx.fillRect(0,0,W,H);
  const d=150;
  for(const [x0,y0,x1,y1,rx,ry,rw,rh] of [[0,0,0,d,0,0,W,d],[0,H,0,H-d,0,H-d,W,d],[0,0,d,0,0,0,d,H],[W,0,W-d,0,W-d,0,d,H]]){
    const g=ctx.createLinearGradient(x0,y0,x1,y1);g.addColorStop(0,`rgba(255,70,10,${.4*k})`);g.addColorStop(1,'rgba(255,70,10,0)');ctx.fillStyle=g;ctx.fillRect(rx,ry,rw,rh);}
  if(still)return;
  for(let i=0;i<50;i++){const ph=(now/1e3*(.12+hash(i,2)*.2)+hash(i,3))%1, s=hash(i,5)>.7?3:2; // braises qui montent
    ctx.globalAlpha=(1-ph)*k*.8;R(ctx,hash(i,1)*W+Math.sin(now/500+i)*14,H-ph*H*.95,s,s,hash(i,4)>.5?'#ffb020':'#ff5a14');}
  ctx.globalAlpha=1;
}
function balBanner(txt,ok){
  ctx.font=`bold 13px ${FONT_UI}`;const w=ctx.measureText(txt).width+18, x=Math.round(W/2-w/2);
  ctx.fillStyle=ok?'#17603a':'#7a1408';pixRect(ctx,x,12,w,24);ctx.fill();
  ctx.fillStyle=ok?'#e6ffe9':'#ffe9b0';ctx.textAlign='center';ctx.fillText(txt,W/2,29);ctx.textAlign='left';
}
const balSays=b=>'🔥 Plus de jetons · '+balName(b.provider)+(b.reset?' · retour annoncé à '+hm(b.reset):'');
function balCoin(x,y,ph){
  const s=8, w=Math.max(2,Math.round(s*Math.abs(Math.cos(ph||0))));x=Math.round(x);y=Math.round(y);
  R(ctx,x-w/2-1,y-s/2-1,w+2,s+2,'#7a4e00');R(ctx,x-w/2,y-s/2,w,s,'#f5c518');if(w>3){R(ctx,x-w/2+1,y-s/2+1,2,s-2,'#fff3a8');R(ctx,x+w/2-2,y-s/2+1,1,s-2,'#c48a00');}
}
// où en est la scène à cet instant : ce que balOverlay dessine (testé à part)
function balScene(now){
  const fin=fxOf('bal_in'), fout=fxOf('bal_out'), cur=balAt(T);
  if(fin){const u=(now-fin.t0)/1e3;
    return {b:fin.b,k:balCl(u,1,7),open:balEase(balCl(u,1,4)),up:balEase(balCl(u,4,10)),rope:[0,balCl(u,.5,10)],hit:u-13,say:u>3?balSays(fin.b):null};}
  if(fout){const u=(now-fout.t0)/1e3, a=fout.plan.a, duck=!!fout.plan.pts, s0=duck?a+6.6:2, back=balName(fout.b.provider);
    return {b:fout.b,out:true,duck,k:1-balCl(u,s0+3,s0+7),open:1-balEase(balCl(u,s0+5.4,s0+7.2)),up:1-balEase(balCl(u,s0,s0+5.4)),rope:[balCl(u,s0+.4,s0+6.4),1],scorch:balCl(u,s0+5.4,s0+7.2),
      hit:-1,ok:'✓ Les jetons sont revenus · '+back,
      put:duck&&u>=a&&u<a+3,take:duck&&u>=a+3?balEase(balCl(u,a+3,a+4.2)):null,nod:duck&&u>=a+4.2&&u<s0?Math.round(Math.abs(Math.sin((u-a-4.2)*5))*3):0,
      coin:duck&&u<a,quack:duck&&u>=a&&u<a+2.2,ask:duck&&u>=a+.6&&u<a+3,deal:duck&&u>=a+4.2&&u<s0+.4};}
  if(cur)return {b:cur,k:1,open:1,up:1,rope:[0,1],hit:(now%BAL_EVERY)/1e3-(BAL_EVERY/1e3-BAL_HIT_S),say:balSays(cur)};
  return null;
}
function balOverlay(now){
  if(!BAL_CFG)return;
  const sc=balScene(now); if(!sc)return;
  if(REDUCED_MOTION){balFrame(.6,now,true);balRope(0,1,now,true);balBanner(sc.say||balSays(sc.b));return;}
  const S=balSpot(), hit=balHit(sc.hit), st=hit||{pose:Math.floor(now/450)%2,sh:BAL_COIL,star:0,wob:.16};
  balFrame(sc.k,now);
  balCrack(S.x,S.y,150,sc.open,now);
  if(sc.scorch)balScorch(S.x,S.y,150,sc.scorch*(1-balCl(sc.scorch,.7,1)));
  if(sc.up>0)balFigure(S.x,S.y,(1-sc.up)*185+(sc.nod||0),st,now);
  if(sc.out&&sc.duck&&DUCK_POS){ // le jeton : dans le bec, posé devant lui, puis jusqu'à sa main
    const d=DUCK_POS, side=d.dir==='left'?-1:1, floor={x:d.x+(S.x<d.x?-26:26),y:d.y+2}, hand={x:S.x-BAL_FOOT[0]+BAL_HANDS[0][0],y:S.y-BAL_FOOT[1]+BAL_HANDS[0][1]};
    if(sc.coin)balCoin(d.x+side*17,d.y-22,0);
    else if(sc.put)balCoin(floor.x,floor.y,0);
    else if(sc.take!==null){const cy=floor.y+(hand.y-floor.y)*sc.take+(1-sc.up)*185+sc.nod;if(cy<S.y)balCoin(floor.x+(hand.x-floor.x)*sc.take,cy,sc.take<1?now/60:0);}
    if(sc.quack)fxBubble(d.x,d.y-40,'Coin.','#9a6a00');
  }
  if(sc.ask)fxBubble(S.x,S.y-178,'?','#7a1408');
  if(sc.deal)fxBubble(S.x,S.y-178+(sc.nod||0),'Le compte est bon.','#7a1408');
  balRope(sc.rope[0],sc.rope[1],now);
  if(sc.ok)balBanner(sc.ok,true);else if(sc.say)balBanner(sc.say);
}
// la loupe (44-loupe.js) : une fois sorti de la faille, et quand le canard arrive devant lui
const BAL_LOUPE={key:'',name:'Le Balrog',pos:{x:0,y:0},reach:[150,215,40],_st:{st:'balrog',label:''}}; // reach : ses ailes, ses flammes et sa bulle
const BAL_LOUPE_DUCK={key:'',name:'',pos:{x:0,y:0}}; // au départ : le canard, là où il s'arrête, entre dans le cadre
function balLoupeEvents(now){
  const fin=fxOf('bal_in'), fout=fxOf('bal_out'), e=fin||fout; if(!e||REDUCED_MOTION)return [];
  const u=(now-e.t0)/1e3, S=balSpot();
  if(fin?u<6:u<fout.plan.a)return [];
  Object.assign(BAL_LOUPE.pos,{x:S.x,y:S.y});
  BAL_LOUPE._st.label=fin?'Plus de jetons ('+balName(e.b.provider)+') : les agents sont à l\'arrêt':'Les jetons sont revenus : le canard le paye, il redescend';
  const P=fout&&fout.plan.pts, d=P&&tileCenter(P[P.length-1][0],P[P.length-1][1]);
  if(d)Object.assign(BAL_LOUPE_DUCK.pos,{x:d.x,y:d.y});
  return [{id:e.id,kind:'balrog',cs:d?[BAL_LOUPE,BAL_LOUPE_DUCK]:[BAL_LOUPE]}];
}
// ---------- sa place dans le panneau et dans le fil : pas un personnage du plan, une ligne et une fiche, comme le canard ----------
const BAL_FACE=[52,26,72]; // sa tête sur la première pose de la planche : coin et côté du carré
function balPortrait(size){
  const p=document.createElement('canvas');p.width=p.height=40;const x=p.getContext('2d');x.imageSmoothingEnabled=false;
  const img=IMG['balrog_poses'];if(ready(img))x.drawImage(img,BAL_FACE[0],BAL_FACE[1],BAL_FACE[2],BAL_FACE[2],0,0,40,40);
  p.style.width=p.style.height=size+'px';return p;
}
let BAL_PT='';
function balPortraitUrl(){if(BAL_PT||!ready(IMG['balrog_poses']))return BAL_PT;try{BAL_PT=balPortrait(28).toDataURL();}catch(e){}return BAL_PT;}
const balLink=txt=>`<a href="#" class="lk lk-who" data-who="balrog" title="Ouvrir la fiche du Balrog">${esc(txt)}</a>`;
// où il en est : dehors tant qu'un fournisseur suivi est bloqué, sinon au fond de sa faille
function balStatus(t){
  const b=balAt(t);
  return b?{out:true,b,col:'var(--err)',txt:'plus de jetons',long:'Plus de jetons · '+balName(b.provider)}:{out:false,col:'var(--idle)',txt:'dans sa faille',long:'Au fond de sa faille'};
}
// sa ligne dans « Et aussi » : seulement tant qu'il est sorti
function balRow(){
  const st=balStatus(T); if(!BAL_CFG||!st.out)return null;
  const b=document.createElement('button');b.className='who';b.dataset.fid='who:balrog';b.onclick=()=>select('balrog');
  b.appendChild(balPortrait(36));
  const t=document.createElement('div');t.className='t';t.innerHTML='<div class="n">Le Balrog</div><div class="r">Gardien des jetons</div>';b.appendChild(t);
  const s=document.createElement('div');s.className='s';s.innerHTML=`<span class="dot" style="background:${st.col}"></span>${esc(st.txt)}`;b.appendChild(s);
  return b;
}
function renderBalrog(side){
  const st=balStatus(T), day=balBlocks().filter(b=>b.from>=DAY0&&b.from<=T).reverse();
  sceneBanner(side,{fig:balPortrait(96),name:'Le Balrog · Gardien des jetons',say:st.out?'Plus de jetons chez '+balName(st.b.provider):'Dort au fond de sa faille',
    sub:st.out?'Le canard paye la note au retour des jetons':'',tag:st.out?['Plus de jetons','err']:['Dans sa faille',''],bg:'lave'}); // 51-scene.js : lave et roche
  const s=document.createElement('div');s.className='stbox';
  s.innerHTML=`<div class="status"><span class="dot" style="background:${st.col}"></span><span class="stt">${esc(st.long)}</span></div>`+
    (st.out?`<div class="st-facts"><span><b>${hm(st.b.from)}</b> sorti de la faille</span><span><b>${esc(fmtDur(T-st.b.from))}</b> sans jetons</span>${st.b.reset?`<span><b>${hm(st.b.reset)}</b> retour annoncé</span>`:''}</div>`:'');
  side.appendChild(s);
  const n=document.createElement('div');n.className='note';
  n.textContent=st.out?'Le quota de jetons de '+balName(st.b.provider)+' est épuisé : les agents qui en dépendent sont à l\'arrêt. Au retour des jetons, le canard vient le payer et il redescend.'
    :'Il dort sous l\'allée du rez-de-chaussée. Il sort quand le quota de jetons de '+BAL_CFG.fournisseurs.map(balName).join(', ')+' est épuisé, et redescend quand le canard le paye.';
  side.appendChild(n);
  const box=foldSection(side,'bal-jour','Aujourd\'hui',day.length,true);
  if(!day.length){box.insertAdjacentHTML('beforeend','<div class="note">Aucun blocage aujourd\'hui.</div>');return;}
  const ul=document.createElement('ul');ul.className='steps';ul.style.marginLeft='0';
  for(const b of day){const end=b.to!==null&&b.to<=T;
    ul.insertAdjacentHTML('beforeend',`<li><span class="dot" style="background:${end?'var(--ok)':'var(--err)'}"></span><span>${hm(b.from)} · ${esc(balName(b.provider))} sans jetons</span><span class="k">${end?'payé par le canard à '+hm(b.to)+' · '+esc(fmtDur(b.to-b.from)):'en cours'+(b.reset?' · retour annoncé à '+hm(b.reset):'')}</span></li>`);}
  box.appendChild(ul);
}
// clic sur lui, une fois sorti : sa fiche
function balHitAt(mx,my){if(!BAL_CFG||REDUCED_MOTION||!balAt(T))return false;const S=balSpot();return Math.abs(mx-S.x-18)<=70&&my<=S.y&&my>=S.y-170;}
