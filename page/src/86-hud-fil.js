// ---------- le HUD : panneau Fil (📰, F), le fil de la journée en journal de bord (hud-fil.css) ----------
// Les moments sont ceux du fil de la page (FEED_EV, calculés chaque seconde par renderFeed, 70-kpis-feed.js), vus en
// « Tout » (feedView) ; « En ce moment » reprend FEED_PIN. Un clic sur une ligne fait ce que fait le fil : la fiche
// (select, dans le tiroir), l'étage (atGoto, rtGoto, rdGoto), et ⏪ rejoue le moment sur le plan (replayAt).
const HFIL_TABS=[['tout','Tout','✦'],['important','Important','⭐'],['equipe','Équipe','👥'],['agents','Agents','🤖'],['tickets','Tickets','📝'],['pr','PR','⇡'],['mep','Mises en prod','🚀'],['toi','Toi','🙋']];
const HFIL_PAGE=40;
const HFIL={tab:prefStr('immb:fil','tout'),n:HFIL_PAGE,list:[],pins:[],sig:'',body:null,tm:0};
if(!HFIL_TABS.some(x=>x[0]===HFIL.tab))HFIL.tab='tout';
const hfilTy=e=>e.ty||'equipe';
// où mène une ligne (le libellé de son bouton) : même ordre que le clic du fil de la page
const hfilWhere=e=>e.at?'au 1er':e.rt?'au 3e':e.rd?'au 2e':e.tv?'plateau TV':e.sv?'services':e.duck?'le canard':e.sel||e.c?'sa fiche':'';
function hfilGo(e){
  if(!e)return;
  hudClose();
  if(e.at||e.rt||e.rd){if(e.at)atGoto(e.at);else if(e.rt)rtGoto(e.rt);else rdGoto(e.rd);if(!HUD.fiche)hudFiche('floor');}
  else if(e.tv)select('tv');else if(e.sv)select('services');else if(e.duck)select('duck');else if(e.sel)select(e.sel);else if(e.c)select(e.c.key);
}
function hfilReplay(e){
  if(!e)return;
  hudClose();
  const fl=+e.fl||0;if(fl!==FLOOR)setFloor(fl);
  replayAt(e.t);hudRender();
}
// un lien de la ligne : un nom ouvre sa fiche, une MEP le plateau TV, le sprint sa tuile ; data-tk / data-pr vont à 62-ticket.js
function hfilLink(lk){
  if(lk.dataset.who){hudClose();select(lk.dataset.who);return true;}
  if(lk.hasAttribute('data-mep')){hudClose();select('tv');return true;}
  if(lk.hasAttribute('data-sprint')){hudClose();hudFiche('sprint');return true;}
  return false;
}
function hfilData(){
  if(!FEED_EV.length)renderFeed();
  const all=feedView(FEED_EV,'all'), imp=feedView(FEED_EV,'important'), n={important:imp.length}; // « Important » : le filtre du fil de la page
  for(const e of all)n[hfilTy(e)]=(n[hfilTy(e)]||0)+1;
  return {all,n,list:HFIL.tab==='tout'?all:HFIL.tab==='important'?imp:all.filter(e=>hfilTy(e)===HFIL.tab),pins:FEED_PIN.slice(0,4)};
}
function hfilHtml(D){
  const {all,n,list,pins}=D;
  let h=`<div class="ifl"><div class="ifl-tabs" role="tablist">`+HFIL_TABS.map(([k,l,i])=>hudBtn('ifl-tab'+(k===HFIL.tab?' on':''),`${i} ${esc(l)} <b>${k==='tout'?all.length:(n[k]||0)}</b>`,
    `role="tab" aria-selected="${k===HFIL.tab}" data-hftab="${k}"`)).join('')+`</div>`;
  if(pins.length&&HFIL.tab==='tout')
    h+=`<div class="ifl-band now"><span>⚑ En ce moment</span><b>${pins.length}</b></div><div class="ifl-pins">`+
      pins.map((e,i)=>{const inner=`<span class="ifl-tm">${e.t?hm(e.t):'auj.'}</span><span class="x">${e.txt}</span>`;
        return e.at||e.duck||e.sel||e.c?hudBtn('ifl-pin',inner,`data-hfpin="${i}" title="Y aller"`):`<div class="ifl-pin calm">${inner}</div>`;}).join('')+`</div>`;
  h+=`<div class="ifl-band"><span>📜 Journal de la journée</span><i>▶ un clic sur une ligne : tu y vas</i><b>${list.length}</b></div><div class="ifl-log">`;
  if(!list.length)h+=`<div class="ifl-empty">${all.length?'Rien de ce type pour l\'instant.':'Rien pour l\'instant. Le bureau est encore vide.'}</div>`;
  let lastH=null;
  list.slice(0,HFIL.n).forEach((e,i)=>{
    const hh=parisHM(e.t).h;
    if(hh!==lastH){h+=`<div class="ifl-h"><span>${hh} h</span></div>`;lastH=hh;}
    const f=feedAv(e), g=hfilWhere(e), ty=hfilTy(e);
    const cls=e.kind==='ko'||(e.down&&!/rétabli/.test(e.txt||''))?' ko':ty==='mep'?' mep':ty==='toi'?' toi':'';
    const rv=!TV&&e.t>=RSTART&&e.t<=REND?hudBtn('ifl-rv','⏪',`data-hfrv="${i}" title="Revoir ce moment sur le plan : 20 s avant, en ×1" aria-label="Revoir ${hm(e.t)} sur le plan"`):'<span></span>';
    h+=`<div class="ifl-row${cls}${g?' hb-btn':''}" data-hfi="${i}"${g?` role="button" tabindex="0" title="Y aller : ${esc(g)}"`:''}><span class="ifl-tm">${hm(e.t)}</span>${f.av}<span class="x">${f.txt}</span>${rv}${g?`<span class="go">▶ ${esc(g)}</span>`:'<span></span>'}</div>`;
  });
  h+=`</div>`;
  if(list.length>HFIL.n)h+=hudBtn('ifl-more',`▼ Voir plus (${list.length-HFIL.n})`,'data-hfmore="1"');
  h+=`<div class="ifl-foot"><span>▶ un clic sur une ligne : tu y vas (sa fiche, son étage) · ⏪ le moment rejoué sur le plan</span><span><kbd>←</kbd><kbd>→</kbd> onglets</span><span><kbd>F</kbd> ou <kbd>Échap</kbd> fermer</span></div></div>`;
  return h;
}
function hfilClick(ev){
  const t=ev.target;
  const lk=t.closest('.lk');
  if(lk){if(hfilLink(lk))ev.preventDefault();return;}
  const b=t.closest('[data-hftab],[data-hfpin],[data-hfrv],[data-hfmore],[data-hfi]');if(!b)return;
  ev.preventDefault();ev.stopPropagation();
  if(b.dataset.hftab)hfilTab(b.dataset.hftab);
  else if(b.dataset.hfmore){HFIL.n+=HFIL_PAGE;hfilFill(true);}
  else if(b.dataset.hfpin!=null)hfilGo(HFIL.pins[+b.dataset.hfpin]);
  else if(b.dataset.hfrv!=null)hfilReplay(HFIL.list[+b.dataset.hfrv]);
  else if(b.dataset.hfi!=null&&hfilWhere(HFIL.list[+b.dataset.hfi]||{}))hfilGo(HFIL.list[+b.dataset.hfi]);
}
function hfilTab(k){
  if(!HFIL_TABS.some(x=>x[0]===k))return;
  HFIL.tab=k;HFIL.n=HFIL_PAGE;setPref('immb:fil',k);hfilFill(true);
  if(HFIL.body)HFIL.body.scrollTop=0;
}
// réécrit le panneau si son contenu change (chaque seconde tant qu'il est ouvert : le fil suit l'heure du plan)
function hfilFill(force){
  const body=HFIL.body;if(!body)return;
  const D=hfilData(), html=hfilHtml(D);
  HFIL.list=D.list;HFIL.pins=D.pins;
  if(!force&&html===HFIL.sig)return;
  HFIL.sig=html;
  const a=document.activeElement, keep=a&&body.contains&&body.contains(a)&&a.dataset?Object.entries(a.dataset)[0]:null;
  body.innerHTML=html;pixHtml(body);
  body.firstElementChild.onclick=hfilClick;
  if(keep){const f=body.querySelector(`[data-${keep[0].replace(/[A-Z]/g,m=>'-'+m.toLowerCase())}="${keep[1]}"]`);if(f)f.focus({preventScroll:true});}
}
function hfilTick(){HFIL.tm=0;if(HUD.panel!=='fil'||!HFIL.body)return;hfilFill(false);HFIL.tm=setTimeout(hfilTick,1000);}
function hfilKey(e){
  if(!hudOn()||HUD.panel!=='fil'||HUD.menu||e.defaultPrevented||e.metaKey||e.ctrlKey||e.altKey||document.querySelector('.bp-modal')||KM_OPEN)return;
  if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
  if(e.target&&e.target.closest&&e.target.closest('input,textarea,select,[contenteditable]'))return;
  const i=HFIL_TABS.findIndex(x=>x[0]===HFIL.tab), d=e.key==='ArrowRight'?1:HFIL_TABS.length-1;
  e.preventDefault();hfilTab(HFIL_TABS[(i+d)%HFIL_TABS.length][0]);
  HFIL.body&&HFIL.body.querySelector('.ifl-tab.on')?.focus({preventScroll:true});
}
immB.register('fil',{title:'Le fil de la journée',icon:'📰',cls:'hud-fil',
  render(body){
    HFIL.body=body;HFIL.n=HFIL_PAGE;HFIL.sig='';hfilFill(true);
    if(!HFIL.tm)HFIL.tm=setTimeout(hfilTick,1000);
  },
  close(){clearTimeout(HFIL.tm);HFIL.tm=0;HFIL.body=null;HFIL.sig='';}
});
addEventListener('keydown',hfilKey); // ← → : seulement panneau Fil ouvert
