// ---------- loupe : un médaillon agrandi sur le plan quand un événement fort commence ----------
// Réouverture (le héraut convoque l'assigné), mise en prod réussie (le sage félicite), invité qui arrive, fête de MEP,
// pouce du testeur, marchand de sable qui arrive sur son nuage (la mémoire du soir), daily, sprint planning, rétro, lancement et pizza du sprint, soucoupe-mère (ticket entré en cours de sprint), tournée de café à la machine. Le plan reste entier : un cadre entoure la
// scène ; une fenêtre flottante l'agrandit, en bas à gauche de l'écran (à droite si elle couvrirait la scène), avec un liseré
// de la couleur de l'événement et sa légende (clic : la fiche, ✕ : fermer). Un événement à la fois, une fois les personnages arrivés, LOUPE_MS ;
// en rejeu accéléré la lecture se met en pause le temps de la loupe ; rien quand on fait glisser l'heure ou qu'on survole le
// plan. Bouton « 🔍 Loupe » de la barre (retenu dans le navigateur), ?loupe=0 dans l'adresse de l'écran mural.
const LOUPE_MS=20e3, LOUPE_WAIT_MAX=40e3, LOUPE_HOVER_MS=5e3;
const LOUPE_KINDS={reopen:['⛔','#b3122e'],proud:['🎉','#0172f0'],party:['🎉','#0172f0'],thumbs:['👍',ST_FONCE.ok],bigpr:['🦑','#b5481c'],sand:['🧠','#c86a86'],palp:['⚡','#2f6fd6'],angela:['⏱','#2f5d3a'],balrog:['🔥','#b3122e'],guest:['👋',ST_FONCE.ok],
  daily:['☀️','#2e9e9b'],planning:['🗓','#2e9e9b'],retro:['🔄','#c25a9e'],kickoff:['🏁','#2e9e9b'],pizza:['🍕','#2e9e9b'],duck:['🦆','#c47f00'],hatch:['🐣','#c47f00'],trophy:['🏆','#c47f00'],ufo:['🛸','#b5481c'],brew:['☕','#6b3e1e'],
  // 1er étage (68-atelier.js, atLoupeEvents) : ticket qui sort, qui arrive, ta décision, retour au code, panne, ménage
  at_exit:['📦',ST_FONCE.ok],at_arrive:['🎫','#0172f0'],at_gate:['✋','#c47f00'],at_back:['↩','#b3122e'],at_err:['🧯','#b3122e'],at_clean:['🧹','#6b3e1e'],
  cs_arrive:['🚒','#d0392b'],cs_gate:['✋','#c47f00'],cs_err:['🔥','#b3122e'],cs_depart:['📣',ST_FONCE.ok],
  rd_gate:['✋','#c47f00'],rd_cut:['✂','#2559b8'],rd_jira:['🎫',ST_FONCE.ok],rv_batch:['📥','#c47f00'],rv_pick:['🗂','#2559b8'],rv_stamp:['🔖',ST_FONCE.ok],rv_leave:['🚶','#6b3e1e'],rv_ask:['🔍','#2559b8'], // 2e étage (68-redaction.js, 68-revue.js)
  rt_arrive:['🛠','#0172f0'],rt_gate:['✋','#c47f00'],rt_err:['🧯','#b3122e'],rt_exit:['📤',ST_FONCE.ok]}; // 3e étage (68-retours.js)
const LOUPE_ORDER=['rd_gate','rd_jira','rd_cut','rv_leave','rv_stamp','rv_pick','rv_batch','rv_ask','rt_exit','rt_gate','rt_err','rt_arrive','cs_depart','cs_gate','cs_err','cs_arrive','at_exit','at_gate','at_back','at_err','at_arrive','at_clean','balrog','reopen','bigpr','sand','palp','angela','ufo','brew','proud','guest','thumbs','kickoff','planning','retro','daily','pizza','party','trophy','hatch','duck'];
// cérémonies : toute l'équipe est dans la scène, la légende la nomme au lieu d'énumérer tout le monde
const LOUPE_CEREMONY={daily:"Daily de l'équipe",planning:'Sprint planning',retro:'Rétrospective',kickoff:'Lancement du sprint',pizza:'Pizza de fin de sprint'};
let LOUPE_ON=!REDUCED_MOTION;{const v=prefStr('loupe',null);if(v!==null)LOUPE_ON=v!=='0';} // un choix du bouton passe avant le réglage système
const LOUPE={seen:null,queue:[],cur:null,resume:false,hoverUntil:0,lastScan:0,settle:0};
// le type d'événement que vit ce personnage (null : rien à montrer) ; un invité qui n'est pas en scène de héraut = une visite
function loupeKind(c){
  const st=c._st&&c._st.st;
  if(c.on==='memoire')return st==='gate'?'sand':null; // 49-marchand.js : le marchand de sable arrive sur son nuage
  if(palpIs(c))return c._st&&c._st.palp&&c._st.palp.mode==='cast'?'palp':null; // 49-palpatine.js : un rejeu commence
  if(angelaIs(c))return c._st&&c._st.angela?'angela':null; // 49-angela.js : elle pose son registre au bureau du boss
  if(st&&st!=='guest'&&LOUPE_KINDS[st])return st;
  return c.guest&&!c.on&&c.present!==false?'guest':null; // les hérauts (on : reopen, prod) n'ont que leur scène
}
// événements qui commencent depuis le dernier passage ; le premier passage ne fait que noter ce qui est déjà en cours
// une scène de la galerie à un étage : ce que la loupe voit dans l'étage d'avant la scène est noté vu, pour que la scène,
// présente dès la première image de la démonstration, soit nouvelle (en pause, LOUPE.seen est vide). Les fonctions de démo
// des étages l'appellent une fois l'étage d'avant posé (atDemo, rtDemo, csDemo, rdDemo, rvScene).
function loupeNoteSeen(){
  if(!FLOOR)return;
  LOUPE.seen=new Set((FLOOR===1?atLoupeEvents:FLOOR===3?rtLoupeEvents:FLOOR===2?rdLoupeEvents:csLoupeEvents)(performance.now()).map(e=>e.id));
}
function loupeScan(){
  const groups={}, now=new Set(), fresh=[];
  if(FLOOR===1||FLOOR===-1||FLOOR===3||FLOOR===2){ // un étage : seulement ses événements (68-atelier.js, 68-caserne.js, 68-retours.js)
    // juste après un changement d'étage (setFloor), l'étage n'est peut-être pas encore dessiné : on note ce qui est en cours
    // sans le présenter comme nouveau
    const quiet=performance.now()<LOUPE.settle;
    for(const ev of (FLOOR===1?atLoupeEvents:FLOOR===3?rtLoupeEvents:FLOOR===2?rdLoupeEvents:csLoupeEvents)(performance.now())){now.add(ev.id);if(LOUPE.seen&&!quiet&&!LOUPE.seen.has(ev.id))fresh.push(ev);}
    LOUPE.seen=now;return fresh.sort((a,b)=>LOUPE_ORDER.indexOf(a.kind)-LOUPE_ORDER.indexOf(b.kind));
  }
  for(const c of chars){
    const k=loupeKind(c); if(!k||c.present===false||!c.pos)continue;
    const id=k==='guest'?'guest:'+c.key:k;(groups[id]=groups[id]||[]).push(c);
  }
  for(const id in groups){now.add(id);if(LOUPE.seen&&!LOUPE.seen.has(id))fresh.push({id,kind:id.split(':')[0],cs:groups[id]});}
  for(const ev of [...duckLoupeEvents(T),...ufoLoupeEvents(performance.now()),...balLoupeEvents(performance.now())]){now.add(ev.id);if(LOUPE.seen&&!LOUPE.seen.has(ev.id))fresh.push(ev);} // canard d'équipe (39-duckgame.js), soucoupe-mère (43-fx.js)
  LOUPE.seen=now;
  // au même endroit, le plus parlant d'abord : le sage avant la fête de MEP (l'autre est écarté, même cadre)
  return fresh.sort((a,b)=>LOUPE_ORDER.indexOf(a.kind)-LOUPE_ORDER.indexOf(b.kind));
}
// cadre de la scène sur la toile (px) : les personnages, la place de leurs bulles au-dessus, au format 16:10, dans la toile
// reach : [côtés, haut, bas] en px autour des pieds, pour qui dépasse la taille d'un personnage (le Balrog, 69-balrog.js)
function loupeBox(cs){
  const W=cv.width, H=cv.height, r=c=>c.reach||[3*TS,3.5*TS,1.2*TS];
  let x0=Math.min(...cs.map(c=>c.pos.x-r(c)[0])), x1=Math.max(...cs.map(c=>c.pos.x+r(c)[0])), y0=Math.min(...cs.map(c=>c.pos.y-r(c)[1])), y1=Math.max(...cs.map(c=>c.pos.y+r(c)[2]));
  const w=Math.max(x1-x0,(y1-y0)*1.6,8*TS), h=w/1.6, cx=(x0+x1)/2, cy=(y0+y1)/2;
  const bw=Math.min(w,W), bh=Math.min(h,H);
  return {x:Math.round(Math.min(Math.max(cx-bw/2,0),W-bw)),y:Math.round(Math.min(Math.max(cy-bh/2,0),H-bh)),w:Math.round(bw),h:Math.round(bh)};
}
// légende : qui (l'invité ou le héraut d'abord), avec qui, et ce qui se passe (le libellé de son état)
function loupeCaption(ev){
  if(LOUPE_CEREMONY[ev.kind]){ // l'animateur (rétro, planning) d'abord s'il y en a un
    const host=ev.cs.find(c=>/^Anime/.test((c._st&&c._st.label)||''))||ev.cs.find(c=>c.roleKind==='sm')||ev.cs[0];
    return {lead:host,ico:tx(LOUPE_KINDS[ev.kind][0]),color:LOUPE_KINDS[ev.kind][1],
      title:LOUPE_CEREMONY[ev.kind]+' · '+ev.cs.length+(ev.cs.length>1?' personnes':' personne'),sub:(host._st&&host._st.label)||''};
  }
  const lead=ev.cs.find(c=>c.guest)||(ev.kind==='thumbs'&&ev.cs.find(c=>c.roleKind==='qa'))||ev.cs[0];
  const others=ev.cs.filter(c=>c!==lead&&c.name).map(c=>c.name);
  return {lead,ico:tx(LOUPE_KINDS[ev.kind][0]),color:LOUPE_KINDS[ev.kind][1],
    title:lead.name+(others.length?' · '+others.slice(0,3).join(', '):''),sub:(lead._st&&lead._st.label)||''};
}
const overlaps=(a,b)=>a.x<b.x+b.w&&b.x<a.x+a.w&&a.y<b.y+b.h&&b.y<a.y+a.h;
function loupeShow(ev,now){
  const box=loupeBox(ev.cs);
  LOUPE.cur={...ev,box,cap:loupeCaption(ev),until:now+LOUPE_MS};
  if(mode==='play'){setMode('pause');LOUPE.resume=true;} // rejeu accéléré : on regarde la scène, puis la lecture reprend
}
function loupeHide(){
  LOUPE.cur=null;
  if(LOUPE.queue.length)return loupeHideView(); // d'autres événements attendent : la lecture reste en pause
  loupeHideView();
  if(LOUPE.resume){LOUPE.resume=false;if(mode==='pause')setMode('play');}
}
function loupeHideView(){
  const o=document.getElementById('loupecv'), f=document.getElementById('loupefly');
  if(o)o.hidden=true; if(f)f.hidden=true;
}
// à chaque image : repérer les nouveaux événements, en montrer un quand ses personnages sont arrivés, dessiner le médaillon
function loupeFrame(now){
  if(!LOUPE_ON||!DATA){LOUPE.queue=[];if(LOUPE.cur)loupeHide();return;}
  if(mode==='pause'&&!LOUPE.resume){if(LOUPE.cur)loupeHide();LOUPE.queue=[];LOUPE.seen=null;return;} // on fait glisser l'heure
  // en rejeu, à chaque image (à x480, une scène de 3 min ne dure que 0,4 s) ; en direct, 4 fois par seconde
  if(mode==='play'||now-LOUPE.lastScan>250){
    LOUPE.lastScan=now;
    for(const ev of loupeScan()){ev.added=now;if(!LOUPE.queue.some(q=>q.id===ev.id))LOUPE.queue.push(ev);}
  }
  // une scène finie avant d'avoir été montrée sort de la file
  LOUPE.queue=LOUPE.queue.filter(q=>q.cs.some(c=>loupeKind(c)===q.kind));
  // rejeu : la lecture s'arrête dès qu'un événement commence, le temps que les personnages arrivent et que la loupe passe
  if(mode==='play'&&LOUPE.queue.length&&!LOUPE.cur){setMode('pause');LOUPE.resume=true;}
  if(LOUPE.cur&&now>LOUPE.cur.until)loupeHide();
  if(!LOUPE.cur&&LOUPE.queue.length&&now>LOUPE.hoverUntil){
    const ev=LOUPE.queue[0];
    if(ev.cs.every(c=>!c.moving)||now-ev.added>LOUPE_WAIT_MAX){
      LOUPE.queue.shift();
      const box=loupeBox(ev.cs);
      LOUPE.queue=LOUPE.queue.filter(q=>!overlaps(loupeBox(q.cs),box)); // fête de MEP et sage au même endroit : une seule loupe
      loupeShow(ev,now);
    }
  }
  if(LOUPE.cur)drawLoupe(now);
}
function drawLoupe(now){
  const {box,cap:k}=LOUPE.cur;
  // le cadre sur le plan : un calque posé exactement sur la toile (centrée en mode TV)
  let o=document.getElementById('loupecv');
  if(!o){o=document.createElement('canvas');o.id='loupecv';cv.parentElement.appendChild(o);}
  if(o.width!==cv.width||o.height!==cv.height){o.width=cv.width;o.height=cv.height;}
  Object.assign(o.style,{left:cv.offsetLeft+'px',top:cv.offsetTop+'px',width:cv.offsetWidth+'px',height:cv.offsetHeight+'px'});
  o.hidden=false;
  const g=o.getContext('2d');g.clearRect(0,0,o.width,o.height);
  g.lineWidth=4;g.strokeStyle=k.color;g.strokeRect(box.x+2,box.y+2,box.w-4,box.h-4);
  // la fenêtre flottante : la scène agrandie (×2 de la toile), liseré de l'événement, légende, temps restant
  let f=document.getElementById('loupefly');
  if(!f){
    f=document.createElement('div');f.id='loupefly';
    f.innerHTML='<canvas></canvas><div class="lh" title="Ouvrir sa fiche"><button class="lx" aria-label="Fermer">×</button><b role="button" tabindex="0"></b><small></small><i></i></div>';
    document.body.appendChild(f);
    f.querySelector('.lx').onclick=e=>{e.stopPropagation();loupeHide();};
    f.querySelector('.lh').onclick=()=>{const c=LOUPE.cur&&LOUPE.cur.cap.lead;loupeHide();if(c&&c.key)select(c.key);};
    f.addEventListener('keydown',keyClick); // le titre (role=button, pas la légende entière : elle contient le bouton Fermer)
  }
  f.style.setProperty('--lc',k.color);
  const fc=f.querySelector('canvas');
  if(fc.width!==box.w*2||fc.height!==box.h*2){fc.width=box.w*2;fc.height=box.h*2;}
  const h=fc.getContext('2d');h.imageSmoothingEnabled=false;h.drawImage(cv,box.x,box.y,box.w,box.h,0,0,fc.width,fc.height);
  const t=k.ico+' '+k.title;
  if(f.dataset.sig!==t+k.sub){f.dataset.sig=t+k.sub;f.querySelector('b').textContent=t;f.querySelector('small').textContent=k.sub;}
  f.querySelector('i').style.width=Math.max(0,Math.min(100,(LOUPE.cur.until-now)/LOUPE_MS*100))+'%';
  f.hidden=false;
  // à gauche, sauf si elle couvrirait la scène encadrée : alors à droite
  const r=cv.getBoundingClientRect(), s=r.width/cv.width;
  const scene={x:r.left+box.x*s,y:r.top+box.y*s,w:box.w*s,h:box.h*s};
  f.classList.remove('right');
  const a=f.getBoundingClientRect();
  if(overlaps({x:a.left,y:a.top,w:a.width,h:a.height},scene))f.classList.add('right');
}

cv.addEventListener('mousemove',()=>{LOUPE.hoverUntil=performance.now()+LOUPE_HOVER_MS;});
cv.addEventListener('click',()=>{if(LOUPE.cur)loupeHide();});
addEventListener('keydown',e=>{if(e.key==='Escape'&&LOUPE.cur)loupeHide();});
function setLoupe(on,remember=true){
  LOUPE_ON=on;if(!on){LOUPE.queue=[];loupeHide();}
  if(remember)setPref('loupe',on?'1':'0');
  const b=document.getElementById('loupebtn');if(b){b.classList.toggle('on',on);b.setAttribute('aria-pressed',String(on));}
}
document.getElementById('loupebtn')?.addEventListener('click',()=>setLoupe(!LOUPE_ON));
setLoupe(LOUPE_ON,false);
