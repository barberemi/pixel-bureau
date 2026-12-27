// ---------- HUD · L'Œil (👁, O ; un clic sur sa tour, au plan ou dans l'Équipe) : la tour à gauche, ses parchemins à droite ----------
// La tour (oeFace, 69-oeil.js) en grand sur sa lave, ce qui t'attend et un compte par section (OE_SECS) ; à droite la fiche
// de l'Œil telle quelle (renderOeil), boutons Kronn compris (Corriger, Faire relire, Remettre à jour, ↻ Revoir).
// hud-oeil.css. Le panneau suit le relevé, sauf pendant une carte Kronn ouverte depuis lui.
let HOE_TICK=null, HOE_SIG='';
function hoeTourHtml(all){
  const n=k=>all.filter(t=>oeSec(t)===k).length;
  return `<div class="hoe-tour"><span class="nm">${tx("L'Œil")}</span><span class="fig"></span><span class="lave"></span>`+
    `<span class="say">${all.length?esc(plural(all.length,'chose t\'attend','choses t\'attendent')):'Rien ne t\'attend.'}</span>`+
    `<div class="hoe-cnt">${OE_SECS.map(([k,l])=>`<div${n(k)?'':' class="z"'}><b>${n(k)}</b><span>${esc(l)}</span></div>`).join('')}</div></div>`;
}
const hoeSig=()=>{const a=oeAside();return oeRound(T).map(t=>t.k+(t.p?(t.p.review||'')+(t.p.threads||0)+(t.p.ci||'')+(t.p.conflict?'c':''):'')).join(',')+'|'+(OEIL&&OEIL.generated_at||'')+'|'+a.notReady.length+'/'+a.idle.length+'/'+a.calm;};
function hoeFill(body){
  const y=body.scrollTop, all=oeRound(T);HOE_SIG=hoeSig();
  body.innerHTML=`<div class="hoe-pan">${hoeTourHtml(all)}<div class="hoe-list"></div></div>`;
  const f=oeFace();if(f){f.removeAttribute('style');body.querySelector('.fig').replaceWith(f);}
  renderOeil(body.querySelector('.hoe-list'));
  if(typeof pixHtml==='function')pixHtml(body);
  body.scrollTop=y;
}
const hoeStop=()=>{if(HOE_TICK!=null&&typeof clearInterval==='function')clearInterval(HOE_TICK);HOE_TICK=null;};
// une carte Kronn ouverte, ou un bouton en cours de lancement : on ne redessine pas (les boutons resteraient orphelins)
const hoeBusy=body=>!!(KM_OPEN&&body.contains(KM_OPEN))||!!body.querySelector('[data-kronn-action-slot]');
immB.register('oeil',{get title(){return tx('L\'Œil · gardien de tes PR');},icon:'👁',cls:'hoe-p',
  render(body){
    if(!oeilOn()){body.innerHTML='<div class="immb-empty"><span class="e">👁</span><b>Pas de tour de l\'Œil sur ce plan.</b></div>';return;}
    hoeFill(body);hoeStop();
    if(typeof setInterval==='function')HOE_TICK=setInterval(()=>{if(HUD.panel!=='oeil')return hoeStop();if(!hoeBusy(body)&&hoeSig()!==HOE_SIG)hoeFill(body);},2000);
  },
  close:()=>hoeStop()
});
