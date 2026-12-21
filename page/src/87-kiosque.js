// ---------- le kiosque : les alertes d'info (breakings) en bandeau sous le HUD, et l'écran BREAKING NEWS (hud-kiosque.css) ----------
// Dataset kiosque (cron « Le Bureau · kiosque », workflows/kiosque.py, réglage kiosque du pack) : une ligne par alerte, ses
// éditions (v : {langue: {titre, lien, chapo, image, direct}}), son lieu (ville, pays, lat, lon) et son heure (t, secondes).
// Le bandeau rouge, sous la barre de l'heure, enchaîne les alertes de moins de 2 h, la plus récente d'abord, dans la langue
// du Bureau quand l'alerte y existe (sinon l'autre, avec son étiquette). Un clic ouvre l'écran : le carton BREAKING NEWS, le
// globe qui tourne, ralentit sur le pays et zoome sur la ville, puis l'article (titre, image, chapô, lien), dans la fenêtre
// du gabarit (openDialog), une grande modale : Échap ou × ferme.
// Terres : 87-kiosque-carte.js (Natural Earth). Seulement dans le HUD ; rien sans dataset.
let KIOSQUE=null;
function readKiosque(src){
  try{
    if(!src||!src.datasets)return null;
    let d=src.datasets.kiosque;
    if(d&&d.current!==undefined)d=d.current;
    if(typeof d==='string')d=JSON.parse(d);
    return d&&Array.isArray(d.items)?d:null;
  }catch(e){return null;}
}
const KQ_DEMO_OPEN=4e3; // scène de la galerie (46-gallery.js) : le bandeau seul pendant 4 s, puis l'écran
const KQ_DUREE=2*36e5, KQ_TL={slam:1300,spin:2600,land:4600,zoom:6800,art:7000};
const KQ={i:0,sig:'',open:null,ed:null,t0:0,raf:0,img:null};
// alertes vivantes à l'instant affiché : moins de 2 h, la plus récente d'abord
function kqItems(){
  if(!KIOSQUE)return [];
  const now=Math.round(T/1e3), all=KIOSQUE.demo?KIOSQUE.items.map(x=>({...x,t:now-x.ago})):KIOSQUE.items; // démo : collée à l'heure affichée
  return all.filter(x=>x&&x.id&&x.v&&Object.keys(x.v).length&&x.t*1e3<=T+6e4&&T-x.t*1e3<KQ_DUREE).sort((a,b)=>b.t-a.t);
}
const kqLangs=x=>(x.eds&&x.eds.length?x.eds:Object.keys(x.v)).filter(l=>x.v[l]);
// l'édition montrée : celle demandée, sinon la langue du Bureau, sinon la première de l'alerte
function kqEd(x,want){
  const ls=kqLangs(x), l=want&&x.v[want]?want:KIOSQUE&&x.v[KIOSQUE.langue]?KIOSQUE.langue:ls[0];
  return {...x.v[l],l};
}
const kqTag=x=>kqLangs(x).map(l=>l.toUpperCase()).join('·');
function kqAgo(x){
  const m=Math.max(0,Math.round((T-x.t*1e3)/6e4));
  return m<1?'à l\'instant':m<60?`il y a ${m} min`:`il y a ${Math.floor(m/60)} h ${String(m%60).padStart(2,'0')}`;
}
const kqPlain=s=>String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,''); // la police pixel n'a pas les accents

// ---------- le bandeau ----------
function kqStrip(){
  const L=kqItems(), on=hudOn()&&!TV&&L.length>0;
  let el=document.getElementById('hb-kq');
  if(!on){if(el)el.hidden=true;KQ.sig='';return;}
  if(!el){
    el=document.createElement('div');el.id='hb-kq';el.className='hb hb-kq';el.setAttribute('role','button');el.tabIndex=0;
    el.innerHTML='<span class="b">BREAKING</span><span class="e"></span><span class="mv"><span class="t"></span></span><span class="n"></span><span class="go">Voir ›</span>';
    el.addEventListener('click',()=>{const M=kqItems();if(M.length)kqOpen(M[KQ.i%M.length].id);});
    el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();e.stopPropagation();el.click();}});
    el.querySelector('.t').addEventListener('animationiteration',()=>{KQ.i++;kqStrip();}); // un titre par passage
    document.body.appendChild(el);
  }
  el.hidden=false;
  KQ.i%=L.length;
  const x=L[KQ.i], v=kqEd(x), sig=[x.id,v.l,KQ.i,L.length].join('|');
  if(sig!==KQ.sig){
    KQ.sig=sig;
    el.querySelector('.t').textContent=v.titre;
    el.querySelector('.e').textContent=kqTag(x);
    const n=el.querySelector('.n');n.textContent=L.length>1?`${KQ.i+1}/${L.length}`:'';n.hidden=L.length<2;
    el.setAttribute('aria-label','Alerte info : '+v.titre+' · voir sur la carte');el.title=v.titre;
  }
  const top=document.getElementById('hb-top');
  if(top&&innerWidth>600){ // sous la barre de l'heure, à sa largeur (360 px au moins)
    const b=top.getBoundingClientRect(), w=Math.min(innerWidth-32,Math.max(b.width,360));
    el.style.top=Math.round(b.bottom+6)+'px';el.style.width=Math.round(w)+'px';
    el.style.left=Math.round(Math.max(16,Math.min(innerWidth-w-16,b.left+b.width/2-w/2)))+'px';
  }else{el.style.top=el.style.left=el.style.width='';}
}

// ---------- la carte : terres en bits, globe orthographique dessiné pixel par pixel ----------
let KQ_BITS=null;
function kqBits(){
  if(KQ_BITS)return KQ_BITS;
  const dec=(hex,n)=>{const a=new Uint8Array(n);for(let i=0;i<hex.length;i++){const v=parseInt(hex[i],16);for(let b=0;b<4;b++)a[i*4+b]=(v>>(3-b))&1;}return a;};
  return KQ_BITS={m:dec(KQ_MONDE,240*120),e:dec(KQ_EUROPE,432*224)};
}
// terre ou mer ; fine : le masque de l'Europe là où il existe
function kqLand(lon,lat,fine){
  const B=kqBits();lon=((lon+540)%360)-180;
  if(fine&&lon>=-12&&lon<42&&lat>33&&lat<=61)return B.e[Math.floor((61-lat)*8)*432+Math.floor((lon+12)*8)];
  const i=Math.floor((lon+180)/1.5), j=Math.max(0,Math.min(119,Math.floor((90-lat)/1.5)));
  return B.m[j*240+((i%240)+240)%240];
}
// point (lon, lat) à l'écran pour un globe centré sur (lon0, lat0), de rayon R, au centre (cx, cy) ; null s'il est derrière
function kqProj(lon,lat,lon0,lat0,R,cx,cy){
  const r=Math.PI/180, dl=(lon-lon0)*r, p=lat*r, p0=lat0*r;
  if(Math.sin(p0)*Math.sin(p)+Math.cos(p0)*Math.cos(p)*Math.cos(dl)<0)return null;
  return [cx+R*Math.cos(p)*Math.sin(dl),cy-R*(Math.cos(p0)*Math.sin(p)-Math.sin(p0)*Math.cos(p)*Math.cos(dl))];
}
const KQ_COL={space:[5,7,15],sea:[23,58,107],land:[76,194,124],coast:[46,140,88]};
function kqGlobe(ctx,img,lon0,lat0,R,cx=img.width/2,cy=img.height/2){
  const W=img.width,H=img.height,d=img.data,r=Math.PI/180,sp=Math.sin(lat0*r),cp=Math.cos(lat0*r),fine=R>H;
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){
    const i=(y*W+x)*4,X=(x+.5-cx)/R,Y=(cy-y-.5)/R,q=X*X+Y*Y;
    let c=KQ_COL.space,k=1;
    if(q<=1){
      const z=Math.sqrt(1-q),lat=Math.asin(Math.max(-1,Math.min(1,z*sp+Y*cp)))/r,lon=lon0+Math.atan2(X,z*cp-Y*sp)/r;
      c=kqLand(lon,lat,fine)?KQ_COL.land:KQ_COL.sea;k=.55+.45*z; // ombre vers le bord
    }else if(((Math.imul(x,73856093)^Math.imul(y,19349663))>>>0)%173===0)c=[150,160,200]; // quelques étoiles, semées au hasard (fixe)
    d[i]=c[0]*k;d[i+1]=c[1]*k;d[i+2]=c[2]*k;d[i+3]=255;
  }
  ctx.putImageData(img,0,0);
}
const kqEase=k=>1-Math.pow(1-Math.max(0,Math.min(1,k)),3);
const kqLerp=(a,b,k)=>a+(b-a)*k;
const kqDelta=(a,b)=>{let d=b-a;while(d>180)d-=360;while(d<-180)d+=360;return d;};
// l'état de la carte à e ms de l'ouverture : centre, rayon, étape (texte)
function kqCam(x,e,H){
  const R1=H*.44, has=x.lat!=null&&x.lon!=null, to=has?x.lon:0, from=to-200;
  if(e<KQ_TL.spin)return {lon:from+(e/KQ_TL.spin)*540*(1-.4*e/KQ_TL.spin),lat:15,R:R1,st:'Localisation…'};
  if(!has)return {lon:from+540*.6+(e-KQ_TL.spin)*.01,lat:15,R:R1,st:'Lieu non précisé'};
  if(e<KQ_TL.land){const a=from+540*.6,k=kqEase((e-KQ_TL.spin)/(KQ_TL.land-KQ_TL.spin));
    return {lon:a+kqDelta(a,to)*k,lat:kqLerp(15,x.lat,k),R:R1,st:'Cap sur '+(x.pays||x.ville||'…')};}
  const k=kqEase((e-KQ_TL.land)/(KQ_TL.zoom-KQ_TL.land));
  return {lon:to,lat:x.lat,R:R1*Math.exp(kqLerp(0,Math.log(14),k)),st:k<1?'Zoom ×'+Math.max(1,Math.round(Math.exp(kqLerp(0,Math.log(14),k)))):'📍 '+(x.ville||x.pays||'')};
}
function kqPin(ctx,p,e,label){
  const on=((e/250)|0)%2, k=(e%1400)/1400, rr=6+k*36;
  ctx.fillStyle='#000';ctx.fillRect(p[0]-6,p[1]-6,12,12);ctx.fillStyle=on?'#e3120b':'#fff';ctx.fillRect(p[0]-4,p[1]-4,8,8);
  ctx.strokeStyle=`rgba(227,18,11,${1-k})`;ctx.lineWidth=2;ctx.strokeRect(p[0]-rr,p[1]-rr,rr*2,rr*2);
  if(!label)return;
  ctx.font='8px BureauPixel, monospace';const w=ctx.measureText(label).width+10, W=ctx.canvas.width;
  const lx=Math.min(W-w-4,p[0]+10), ly=Math.max(14,p[1]-12);
  ctx.fillStyle='#000';ctx.fillRect(lx-1,ly-11,w+2,16);ctx.fillStyle='#e3120b';ctx.fillRect(lx,ly-10,w,14);ctx.fillStyle='#fff';ctx.fillText(label,lx+5,ly+1);
}
const kqReduced=()=>{try{return matchMedia('(prefers-reduced-motion: reduce)').matches;}catch(e){return false;}};
function kqFrame(now){
  const el=kqEl();
  if(!KQ.open||!el){KQ.raf=0;return;}
  const x=kqItems().find(y=>y.id===KQ.open);
  if(!x){kqClose();return;}
  const e=kqReduced()?1e9:now-KQ.t0, cv=el.querySelector('canvas'), ctx=cv.getContext('2d'), art=el.querySelector('.kq-art');
  // le canevas épouse la carte (environ 260 pixels de haut, agrandis net) : les étoiles partout, pas de bandes
  const m=cv.parentNode, sc=Math.max(1,(m.clientHeight||260)/260), W=Math.max(40,Math.round((m.clientWidth||400)/sc)), H=Math.max(40,Math.round((m.clientHeight||260)/sc));
  if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H;KQ.img=null;}
  if(!KQ.img)KQ.img=ctx.createImageData(W,H);
  // le globe au centre de ce qui reste visible : il glisse à gauche quand l'article arrive à droite (côte à côte seulement)
  const side=art.offsetLeft>0?art.offsetWidth/sc:0, k=kqEase((e-KQ_TL.art)/450), cx=(W-side*k)/2, cy=H/2;
  const c=kqCam(x,e,Math.min(H,W-side));
  kqGlobe(ctx,KQ.img,c.lon,c.lat,c.R,cx,cy);
  if(x.lat!=null&&e>KQ_TL.land-300){const p=kqProj(x.lon,x.lat,c.lon,c.lat,c.R,cx,cy);if(p)kqPin(ctx,p,e,e>KQ_TL.zoom?kqPlain(x.ville||x.pays||'').toUpperCase():null);}
  el.querySelector('.slam').hidden=e>KQ_TL.slam;
  el.querySelector('.st').textContent=c.st;
  el.querySelector('.co').textContent=x.lat!=null&&e>KQ_TL.land?`${Math.abs(x.lat).toFixed(2)}° ${x.lat<0?'S':'N'} · ${Math.abs(x.lon).toFixed(2)}° ${x.lon<0?'O':'E'}`:'';
  if(e>KQ_TL.art&&art.classList.contains('off'))art.classList.remove('off');
  if(e>=1e9)return void(KQ.raf=0); // mouvement réduit : l'état final, une fois
  KQ.raf=requestAnimationFrame(kqFrame);
}

// ---------- l'écran BREAKING NEWS ----------
const kqBtn=(cls,html,attrs='')=>`<div role="button" tabindex="0" class="${cls}" ${attrs}>${html}</div>`;
function kqArticle(x){
  const v=kqEd(x,KQ.ed), ls=KIOSQUE.langues&&KIOSQUE.langues.length>1?KIOSQUE.langues:kqLangs(x);
  const eds=ls.length>1?`<div class="ed"><span>Édition</span>${ls.map(l=>x.v[l]?kqBtn('kq-l'+(l===v.l?' on':''),l.toUpperCase(),`data-kq-ed="${esc(l)}" aria-pressed="${l===v.l}"`)
    :`<span class="kq-l off" title="Pas d'édition ${esc(l.toUpperCase())}">${esc(l.toUpperCase())}</span>`).join('')}</div>`:'';
  const note=KIOSQUE.langue&&v.l!==KIOSQUE.langue&&!x.v[KIOSQUE.langue]?`<p class="note">Pas d'édition ${esc(KIOSQUE.langue.toUpperCase())} pour cette alerte : affichée en ${esc(v.l.toUpperCase())}.</p>`:'';
  const lieu=x.ville||x.pays?`<span>📍 ${esc([x.ville,x.pays].filter(Boolean).join(', '))}</span>`:'';
  const safe=/^https?:\/\//i.test(v.lien||'')?v.lien:'';
  return eds+note+`<div class="k"><span class="b">BREAKING</span>${lieu}<span>${esc(kqAgo(x))}</span>${v.direct?'<span class="lv">● En direct</span>':''}</div>`+
    `<h3>${esc(v.titre)}</h3>`+(/^https:\/\//i.test(v.image||'')?`<img alt="" loading="lazy" referrerpolicy="no-referrer" src="${esc(v.image)}">`:'')+
    (v.chapo?`<p class="lead">${esc(v.chapo)}</p>`:'')+
    (safe?`<a class="go" href="${esc(safe)}" target="_blank" rel="noopener noreferrer">${v.direct?'Suivre le direct':'Lire l\'article'} ↗</a>`:'');
}
function kqFill(){
  const el=kqEl(), L=kqItems(), x=L.find(y=>y.id===KQ.open);
  if(!el||!x)return;
  const v=kqEd(x,KQ.ed);
  el.querySelector('.where').innerHTML=`<span>${esc(kqPlain(x.ville?x.ville+(x.pays?', '+x.pays:''):x.pays||'').toUpperCase())}</span><span class="tt">${esc(v.titre)}</span>`;
  el.querySelector('.clk').textContent=hm(x.t*1e3);
  el.querySelector('.slam small').textContent=v.titre;
  const art=el.querySelector('.kq-art');art.innerHTML=kqArticle(x);
  for(const img of art.querySelectorAll('img'))img.addEventListener('error',()=>img.remove());
  el.querySelector('.kq-foot').innerHTML=L.length>1?'<span class="lab">2 dernières heures</span>'+L.map(y=>kqBtn('kq-o'+(y.id===x.id?' on':''),
    `${esc(y.ville||kqEd(y).titre.slice(0,28))}<span>${esc(hm(y.t*1e3))}</span><em>${esc(kqTag(y))}</em>`,`data-kq-id="${esc(y.id)}"`)).join(''):'';
}
const kqEl=()=>document.getElementById('kq-bn'); // le corps de la fenêtre ouverte (openDialog, 47-fenetre.js)
const KQ_BODY='<div id="kq-bn"><div class="kq-top"><span class="where"></span><b class="clk"></b></div>'+
  '<div class="kq-body"><div class="kq-map"><canvas width="400" height="260" aria-hidden="true"></canvas><span class="st"></span><span class="co"></span>'+
  '<div class="slam"><div>BREAKING<br>NEWS<small></small></div></div></div><article class="kq-art off" aria-live="polite"></article></div><div class="kq-foot"></div></div>';
function kqOpen(id){
  if(!kqItems().some(x=>x.id===id))return;
  KQ.open=id;KQ.ed=null;KQ.t0=performance.now();
  if(!kqEl()){ // la fenêtre du gabarit : fond inerte, Tab qui boucle, Échap et × qui ferment, focus rendu
    openDialog({k:'kiosque',title:'BREAKING NEWS',label:'Alerte info',cls:'kq-dlg',body:b=>{b.innerHTML=KQ_BODY;kqWire(kqEl());},
      onClose:()=>{KQ.open=null;KQ.img=null;if(KQ.raf)cancelAnimationFrame(KQ.raf);KQ.raf=0;}});
  }
  kqEl().querySelector('.kq-art').classList.add('off');
  kqFill();
  if(!KQ.raf)KQ.raf=requestAnimationFrame(kqFrame);
}
function kqWire(el){
  el.addEventListener('click',e=>{
    const t=e.target.closest('[data-kq-ed],[data-kq-id]');if(!t)return;
    if(t.dataset.kqEd){KQ.ed=t.dataset.kqEd;kqFill();return;}
    kqOpen(t.dataset.kqId);
  });
  el.addEventListener('keydown',e=>{const b=e.target.closest&&e.target.closest('[role=button]');if((e.key==='Enter'||e.key===' ')&&b){e.preventDefault();b.click();}});
}
const kqClose=()=>{if(kqEl())closeDialog();};

// démo (aperçu local, tests) : trois alertes fictives, il y a 4, 25 et 52 minutes de l'heure affichée (ago, en secondes)
function kiosqueDemo(){
  const L='https://news.example/';
  return {demo:true,langue:'fr',langues:['fr','en'],items:[
    {id:'demo-1',ago:240,eds:['fr','en'],ville:'Héraklion',pays:'Grèce',lat:35.34,lon:25.13,v:{
      fr:{titre:'Séisme de magnitude 6,8 au large de la Crète, l\'alerte au tsunami levée',lien:L+'fr/seisme-crete',chapo:'Un séisme a frappé en début d\'après-midi au large de la Crète. Les secousses ont été ressenties jusqu\'à Athènes ; l\'alerte au tsunami a été levée une heure plus tard.'},
      en:{titre:'Magnitude 6.8 earthquake strikes off Crete, tsunami warning lifted',lien:L+'en/crete-quake',chapo:'A strong earthquake struck off Crete early in the afternoon; the tsunami warning was lifted an hour later.'}}},
    {id:'demo-2',ago:1500,eds:['en'],ville:'Dublin',pays:'Irlande',lat:53.35,lon:-6.26,v:{
      en:{titre:'Storm closes Dublin Airport as 140 km/h gusts hit Ireland',lien:L+'en/storm-dublin',chapo:'All flights are suspended until the evening; a red wind warning covers four counties.',direct:true}}},
    {id:'demo-3',ago:3100,eds:['fr'],ville:'Marseille',pays:'France',lat:43.3,lon:5.37,v:{
      fr:{titre:'Incendie aux portes de Marseille : l\'autoroute coupée, 2 000 habitants évacués',lien:L+'fr/incendie-marseille',chapo:'Un feu poussé par le mistral menace les quartiers nord ; l\'autoroute est fermée dans les deux sens.'}}}]};
}
