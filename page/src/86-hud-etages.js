// ---------- HUD : le panneau « Les étages » (🗺, touche E) : la carte de l'immeuble, une tuile par étage (hud-etages.css) ----------
// Chaque tuile : la vignette de l'étage, son nom, une fenêtre par bureau (occupé : allumée), qui y travaille et ses chiffres
// (floorLoad et imRows, 69-immeuble.js : en cours, pannes, fils à traiter ; waitList, 69-attente.js : ce qui t'attend).
// Un clic monte à l'étage (setFloor) et ferme le panneau. Les Combles (68-combles.js) restent sous cadenas tant que le
// digicode du RDC n'est pas trouvé.
// Les vignettes : seul l'étage affiché est dessiné, sur la toile du plan. On en garde une image réduite, prise au fil de
// l'eau quand on s'y trouve (l'étage posé depuis un moment, pas pendant une scène ni l'hyperespace), et à l'ouverture du
// panneau. Un étage jamais visité depuis l'ouverture de la page montre son icône.
const HE_TH={}; // étage -> {url, at}
const HE_W=360, HE_TTL=120e3, HE_SETTLE=1500;
let HE_SEEN={f:null,since:0}, HE_TIMER=null;
function heShot(force){
  const cv0=document.getElementById('cv');
  if(!cv0||!DATA||TV||SCENE_DEMO||HYPER||!cv0.width)return;
  const now=performance.now();
  if(HE_SEEN.f!==FLOOR){HE_SEEN={f:FLOOR,since:now};if(!force)return;} // l'étage vient de changer : on le laisse se poser
  const th=HE_TH[FLOOR];
  if(!force&&(now-HE_SEEN.since<HE_SETTLE||th&&now-th.at<HE_TTL))return;
  try{
    const c=document.createElement('canvas');c.width=HE_W;c.height=Math.max(1,Math.round(HE_W*cv0.height/cv0.width));
    const g=c.getContext('2d');g.imageSmoothingEnabled=false;g.drawImage(cv0,0,0,c.width,c.height);
    HE_TH[FLOOR]={url:c.toDataURL('image/jpeg',.8),at:now};
  }catch(e){}
}
// une veille légère (une vérification toutes les 2 s, une image au plus toutes les 2 min par étage)
function heWatch(){if(HE_TIMER||!HUD_ON||typeof setInterval!=='function')return;HE_TIMER=setInterval(()=>{if(hudOn())heShot(false);},2000);}
const HE_DESC={4:'L\'étage secret',3:'Les PR qui reviennent de revue',2:'Les tickets qui s\'écrivent et se relisent',1:'Les tickets qui se codent',
  0:'L\'équipe et les agents du quotidien','-1':'Les fils du Support'};
// les chiffres d'un étage, ceux de la carte des étages (85-hud.js) et de la tuile L'immeuble
function heRow(f){
  const R=(()=>{try{return imRows(T).find(r=>r.f===f);}catch(e){return null;}})()||{cnt:0,cap:0,wait:0,pannes:0,todo:0};
  const wait=(()=>{try{return waitList().filter(x=>x.fl===f).length;}catch(e){return 0;}})();
  const pannes=f===0?chars.filter(c=>!c.person&&!c.visitor&&!c.guest&&c._st&&c._st.st==='error').length:R.pannes;
  return {...R,wait,pannes};
}
function heWho(f){
  const img=c=>{const u=portraitUrl(c);return u?`<img src="${u}" alt="" title="${esc(c.name)}">`:'';};
  if(f===0){const ps=chars.filter(c=>c.person&&c.seat), ag=chars.filter(c=>!c.person&&!c.visitor&&!c.guest&&c.present);
    return ps.filter(c=>!c.boss).slice(0,5).map(img).join('')+`<span>${plural(ps.length,'collègue','collègues')}, ${plural(ag.length,'agent','agents')}</span>`;}
  const ag=(()=>{try{return mtAgents().filter(c=>METIERS[c.metier].fl===f);}catch(e){return [];}})();
  return ag.slice(0,4).map(img).join('')+`<span>${esc(HE_DESC[f]||'')}</span>`;
}
function heTile(f){
  const e=ETAGES[f], cur=f===FLOOR;
  if(f===4&&!comblesOn())return `<div class="he-t he-lock" title="Le digicode du RDC n'a pas encore été trouvé"><div class="he-th"><span class="big">🔒</span>`+
    `<div class="he-n"><span class="ico">${e.ico}</span><b>${esc(e.n)}</b></div></div><div class="he-bd"><div class="he-h"><h5>${esc(e.nom)}</h5></div>`+
    `<div class="he-who"><span>Fermé : trouve le digicode quelque part au RDC</span></div><div class="he-tags"><span class="s">??? à découvrir</span></div></div></div>`;
  const r=heRow(f), tags=[];
  if(f===0){const d=TEAM?TEAM.people.flatMap(p=>p.tickets||[]).filter(x=>x.cat==='doing').length:0;tags.push(`<span class="ok">${plural(d,'ticket en cours','tickets en cours')}</span>`);}
  else if(r.cap)tags.push(`<span class="s">${r.cnt}/${r.cap} bureaux</span>`);
  else if(f!==4)tags.push(r.cnt?`<span class="ok">${r.cnt} en cours</span>`:'<span class="s">calme</span>');
  if(r.wait)tags.push(`<span class="w">✋ ${r.wait} t'attend</span>`);
  if(r.pannes)tags.push(`<span class="e">${plural(r.pannes,'panne','pannes')}</span>`);
  if(r.todo)tags.push(`<span class="s">${plural(r.todo,'fil','fils')} à traiter</span>`);
  const win=r.cap?`<span class="he-win" aria-hidden="true">${Array.from({length:r.cap},(_,i)=>`<i${i<r.cnt?' class="on"':''}></i>`).join('')}</span>`:'';
  const th=HE_TH[f];
  return `<div class="he-t hb-btn${cur?' cur':''}" data-hef="${f}" role="button" tabindex="0" title="${cur?'Tu es ici':'Aller : '+esc(e.n+' · '+e.nom)}">`+
    (cur?'<span class="he-here">Tu es ici</span>':'')+
    `<div class="he-th">${th?`<img src="${th.url}" alt="">`:`<span class="big" title="Pas encore vu : monte une fois pour sa vignette">${e.ico}</span>`}`+
    `<div class="he-n"><span class="ico">${e.ico}</span><b>${esc(e.n)}</b></div></div>`+
    `<div class="he-bd"><div class="he-h"><h5>${esc(e.nom)}</h5>${win}${cur?'':'<span class="he-go">▶ Y aller</span>'}</div>`+
    `<div class="he-who">${heWho(f)}</div><div class="he-tags">${tags.join('')}</div></div></div>`;
}
// de haut en bas, comme l'immeuble : les Combles (ouvertes ou sous cadenas), puis les étages installés
const heOrder=()=>[4,...floorsOn()];
function heHtml(){
  return `<div class="he-grid">${heOrder().map(heTile).join('')}</div>`+
    `<div class="he-foot">Clic sur un étage : tu y montes · <kbd>E</kbd> ferme la carte · les chiffres sont ceux de la tuile L'immeuble</div>`;
}
immB.register('etages',{title:'Les étages',icon:'🗺',render(body){
  heShot(true); // l'étage affiché, tel qu'il est maintenant
  body.innerHTML=heHtml();
  body.onclick=ev=>{const t=ev.target.closest('[data-hef]');if(!t)return;const f=+t.dataset.hef;immB.close();if(f!==FLOOR)immB.floor(f);};
}});
heWatch();
