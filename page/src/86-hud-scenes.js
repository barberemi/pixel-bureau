// ---------- HUD : le panneau « Les scènes » (🎬, touche S, aussi au menu pause) : la galerie façon cinématiques (hud-scenes.css) ----------
// La liste est celle de la galerie (galleryScenes, 46-gallery.js : ce que l'étage affiché sait jouer), rangée par famille,
// avec un onglet par famille. « ▶ Jouer » ferme le panneau et lance la scène comme « ▶ voir » de la galerie (demoStart) ;
// une scène indisponible dit pourquoi.
const SC_FICO={'Équipe et cérémonies':'🎭','Invités':'🚪','Passions':'🎸','Petits moments':'✨'};
let SC_TAB=null, SC_LIST=[];
const scWhere=()=>FLOOR===-1?'de la caserne':FLOOR&&FLOOR!==4?'du '+ETAGES[FLOOR].n+' étage':'du RDC';
function scCard(x,i){
  const pt=x.pt||(x.c?portraitUrl(x.c):'');
  return `<div class="sc-c${x.ok?'':' off'}">`+
    `<div class="sc-v"><span class="sc-n">N° ${String(i+1).padStart(2,'0')}</span>${pt?`<img class="pt" src="${pt}" alt=""><span class="bdg">${x.ico||''}</span>`:`<span class="ico">${x.ico||'🎬'}</span>`}</div>`+
    `<div class="sc-b"><b>${esc(x.n)}</b><small>${esc(x.d||'')}</small>${x.w?`<span class="sc-w">${esc(x.w)}</span>`:''}${x.ok?'':`<span class="sc-why">${esc(x.why||'Indisponible maintenant')}</span>`}</div>`+
    hudBtn('sc-p',x.ok?'▶ Jouer':'🔒 Indisponible',`data-scp="${i}" title="${x.ok?'Jouer la scène sur le plan':esc(x.why||'Indisponible')}"${x.ok?'':' aria-disabled="true"'}`)+`</div>`;
}
function scHtml(L){
  const fams=[...new Set(L.map(x=>x.fam))];
  if(SC_TAB&&!fams.includes(SC_TAB))SC_TAB=null;
  if(!L.length)return `<div class="immb-empty"><span class="e">🎬</span><b>Pas de scène ${scWhere()}</b></div>`;
  const tab=(f,lbl,n)=>hudBtn('sc-tab'+((SC_TAB||'')===f?' on':''),`${lbl}<b>${n}</b>`,`data-sct="${esc(f)}" aria-pressed="${(SC_TAB||'')===f}"`);
  return (fams.length>1?`<div class="sc-tabs">${tab('','Toutes',L.length)}${fams.map(f=>tab(f,`${SC_FICO[f]||'🎬'} ${esc(f)}`,L.filter(x=>x.fam===f).length)).join('')}</div>`:'')+ // une seule famille (1er, 3e, -1) : pas d'onglets, « Toutes » serait la même liste
    fams.filter(f=>!SC_TAB||SC_TAB===f).map(f=>`<div class="sc-fam">${SC_FICO[f]||'🎬'} ${esc(f)}</div><div class="sc-grid">${L.map((x,i)=>x.fam===f?scCard(x,i):'').join('')}</div>`).join('')+
    `<div class="sc-foot">Les scènes ${scWhere()} · ▶ Jouer la montre sur le plan, accélérée, puis la journée revient telle quelle · <kbd>S</kbd> ferme</div>`;
}
function scPlay(i){const x=SC_LIST[i];if(!x||!x.ok)return false;immB.close();demoStart(x);return true;}
immB.register('scenes',{title:'Les scènes',icon:'🎬',floor:true,render(body){ // floor : refait à chaque changement d'étage (85-hud.js)
  SC_LIST=(()=>{try{return galleryScenes();}catch(e){return [];}})();
  body.innerHTML=scHtml(SC_LIST);
  body.onclick=ev=>{
    const t=ev.target.closest('[data-sct]');
    if(t){SC_TAB=t.dataset.sct||null;body.innerHTML=scHtml(SC_LIST);pixHtml(body);body.querySelector('.sc-tab.on')?.focus({preventScroll:true});return;}
    const p=ev.target.closest('[data-scp]');if(p)scPlay(+p.dataset.scp);
  };
}});
