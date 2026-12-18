// ---------- HUD : « Le temps » (⏪, touche H) : une barre de replay façon replay de match (hud-temps.css) ----------
// Pas le panneau central : la barre se pose au-dessus de la barre d'actions (le panneau, classe hud-tp, se range en bas) et
// remplace la barre classique du plan, cachée dans le HUD. Elle pilote l'existant (80-input.js) : ● Direct (#live), ▶ Rejouer
// et ❚❚ Pause (#play, l'hyperespace compris), la vitesse (setSpeed), la loupe (#loupebtn), l'heure (comme #slider : pause,
// T, needTeleport, timeUi) et « tape une heure » (goToTime). La frise couvre la journée (DAY0 + 24 h) ; au-delà de
// maintenant (REND), des hachures. Les moments forts sont tirés du fil (FEED_EV, 70-kpis-feed.js) : mises en prod,
// réouvertures, tes validations, pannes ; un clic sur l'un d'eux le revoit (replayAt, comme « ⏪ » du fil). Le fil ne
// contient que ce qui précède l'heure lue : les moments de la journée sont gardés quand on est au direct.
// Échap ou H ferme la barre ; elle reste ouverte quand on clique sur le plan (keep).
const TP_KINDS={mep:['🚀','Mises en prod','mise en prod'],re:['↺','Réouvertures','réouverture'],ok:['✋','Validations','validation'],ko:['🚨','Pannes','panne']};
const TP_SPEEDS=[1,2,10,60,480], TP_STEP=15*60e3;
const TP={marks:null,timer:null,sig:'',drag:false,body:null};
const tpStrip=s=>String(s||'').replace(/<[^>]+>/g,'').replace(/\s+/g,' ').trim();
function tpKind(e){
  const x=tpStrip(e.txt);
  if(/ en panne\b/.test(x))return 'ko';
  if(/réouvert|réouverture/i.test(x))return 're';
  if(e.ty==='mep'&&/en prod/.test(x)&&!/échoue/.test(x))return 'mep';
  if(e.ty==='toi'&&/Tu valides|Tu refuses/.test(x))return 'ok';
  return null;
}
// un moment par type et par quart d'heure, du plus ancien au plus récent
function tpMarksFrom(ev){
  const seen=new Set(), out=[];
  for(const e of [...ev].sort((a,b)=>a.t-b.t)){const k=tpKind(e);if(!k)continue;
    const id=k+Math.floor(e.t/TP_STEP);if(seen.has(id))continue;seen.add(id);out.push({t:e.t,k,x:tpStrip(e.txt)});}
  return out;
}
function tpMarks(){
  const ev=typeof FEED_EV!=='undefined'?FEED_EV:[];
  if(mode==='live'||!TP.marks||TP.marks.day!==DAY0){const list=tpMarksFrom(ev);if(mode==='live'||!TP.marks||TP.marks.day!==DAY0)TP.marks={day:DAY0,list};return list;}
  return TP.marks.list;
}
const tpPct=t=>Math.max(0,Math.min(100,(t-DAY0)/864e5*100));
function tpHtml(){
  const M=tpMarks(), rp=mode!=='live', cur=tpPct(T), nowp=tpPct(REND);
  const cnt={};for(const m of M)cnt[m.k]=(cnt[m.k]||0)+1;
  let last=-99, lane=0; // deux couloirs : un moment trop près du précédent monte d'un cran
  const mk=M.map((m,i)=>{const p=tpPct(m.t);lane=p-last<1.6?1-lane:0;last=p;const [ic,,one]=TP_KINDS[m.k];
    return hudBtn(`tp-m ${m.k} l${lane}`,ic,`style="left:${p.toFixed(2)}%" data-tpm="${i}" title="${hm(m.t)} · ${esc(one)} · ${esc(clip(m.x,80))}" aria-label="Revoir ${hm(m.t)} : ${esc(one)}"`);}).join('');
  const hrs=[];for(let h=0;h<=24;h+=2)hrs.push(`<span class="tp-hr${h%4?' odd':''}" style="left:${h/24*100}%">${String(h).padStart(2,'0')} h</span><span class="tp-tk" style="left:${h/24*100}%"></span>`);
  const next=M.find(m=>m.t>T+60e3), b=(cls,html,attrs)=>hudBtn('tp-b '+cls,html,attrs);
  return `<div class="tp-top">`+
      `<span class="tp-clock"><b>${hm(T)}</b>${rp?`<span class="tp-st rp">⏪ ${mode==='play'?'Replay':'Pause'}</span>`:'<span class="tp-st live">● En direct</span>'}${hudReleve('tp-rel')}</span>`+
      b('live'+(rp?'':' on'),'<span class="dot"></span>Direct',`data-tp="live" aria-pressed="${!rp}" title="Revenir au direct"`)+
      b(mode==='play'?'on':'',mode==='play'?'❚❚ Pause':'▶ Rejouer la journée',`data-tp="play" aria-pressed="${mode==='play'}" title="${mode==='play'?'Mettre en pause':'Rejouer la journée en accéléré'}"`)+
      b('','⏮ 15\'','data-tp="back" title="Reculer de 15 min"')+b('','15\' ⏭','data-tp="fwd" title="Avancer de 15 min"')+
      b(next?'':'off','⏭ Moment fort',`data-tp="next" title="${next?'Revoir le prochain moment fort, '+hm(next.t):'Plus de moment fort après cette heure'}"`)+
      `<span class="tp-sr"><span class="tp-lab">Vitesse</span><span class="tp-sp" role="group" aria-label="Vitesse du replay">${TP_SPEEDS.map(v=>hudBtn(v===SPEED?'on':'',`×${v}`,`data-tpv="${v}" aria-pressed="${v===SPEED}" title="Vitesse ×${v}"`)).join('')}</span>`+
      b(LOUPE_ON?'on':'','🔎 Loupe',`data-tp="loupe" aria-pressed="${LOUPE_ON}" title="Loupe : un médaillon agrandi sur le plan quand un moment fort commence"`)+
      hudBtn('immb-x','×','data-act="close" title="Fermer (H, Échap)" aria-label="Fermer la barre du temps"')+`</span>`+
    `</div>`+
    `<div class="tp-tl" data-tptl="1"><div class="tp-tr">`+
      (rp?`<span class="rest" style="left:${cur}%;width:${Math.max(0,nowp-cur)}%"></span>`:'')+
      `<span class="pl" style="width:${cur}%"></span><span class="ft" style="left:${nowp}%"></span></div>`+
      hrs.join('')+mk+
      (rp?`<span class="tp-now${nowp>85?' end':nowp<15?' start':''}" style="left:${nowp}%"><span>maintenant ${hm(REND)}</span></span>`:'')+
      `<span class="tp-cur" style="left:${cur}%"></span>`+
    `</div>`+
    `<div class="tp-foot">${Object.entries(TP_KINDS).map(([k,[ic,l]])=>`<span class="lg"><i class="${k}">${ic}</i>${l} ${cnt[k]||0}</span>`).join('')}`+
      `<label class="tp-go">Glisse le curseur ou tape une heure <input type="text" class="tp-in" inputmode="numeric" maxlength="5" value="${hm(T)}" aria-label="Aller à l'heure (hh:mm)" title="Tape une heure (ex. 14:36) puis Entrée"></label>`+
      (next?`<span class="nx">⏭ Prochain moment fort <b>${hm(next.t)}</b> · ${esc(TP_KINDS[next.k][2])} · ${esc(clip(next.x,48))}</span>`:`<span class="nx">Plus rien d'ici ${rp?'maintenant':'la fin de la journée'}</span>`)+
      `<span><kbd>H</kbd> fermer</span></div>`;
}
// l'heure choisie sur la frise : comme le curseur #slider (80-input.js), la lecture se met en pause
function tpSeek(t){
  setMode('pause');T=Math.max(RSTART,Math.min(REND,t));needTeleport=true;timeUi();
  const s=document.getElementById('slider');if(s)s.value=Math.round((T-RSTART)/Math.max(1,REND-RSTART)*1000);
}
function tpAct(a){
  if(a==='live')document.getElementById('live').click();
  else if(a==='play')document.getElementById('play').click();
  else if(a==='back'||a==='fwd')tpSeek(T+(a==='fwd'?TP_STEP:-TP_STEP));
  else if(a==='next'){const n=tpMarks().find(m=>m.t>T+60e3);if(n)replayAt(n.t);}
  else if(a==='loupe')document.getElementById('loupebtn').click();
}
// la barre se pose juste au-dessus de la barre d'actions (au téléphone, au-dessus de l'horloge, descendue en bas)
function tpPlace(){
  const p=document.getElementById('immb-panel');if(!p)return;
  let top=innerHeight;
  for(const s of ['.hb-hot','.hb-top']){const r=document.querySelector(s)?.getBoundingClientRect();if(r&&r.height&&r.top>innerHeight/2)top=Math.min(top,r.top);}
  p.style.setProperty('--tp-b',Math.round(innerHeight-top+10)+'px');
}
function tpFill(body,force){
  if(!body||(!force&&(TP.drag||body.contains(document.activeElement)&&document.activeElement.matches('.tp-in'))))return;
  const html=tpHtml();
  if(force||html!==TP.sig){
    const f=document.activeElement, key=f&&body.contains(f)?['data-tp','data-tpv','data-tpm','data-act'].map(k=>f.getAttribute(k)&&`[${k}="${f.getAttribute(k)}"]`).find(Boolean):null;
    TP.sig=html;body.innerHTML=html;pixHtml(body);
    if(key)body.querySelector(key)?.focus({preventScroll:true}); // le clavier garde sa place quand la barre se redessine
  }
  tpPlace();
}
function tpAt(body,ev){const tl=body.querySelector('[data-tptl]');if(!tl)return;const r=tl.getBoundingClientRect();
  tpSeek(DAY0+Math.max(0,Math.min(1,(ev.clientX-r.left)/Math.max(1,r.width)))*864e5);tpFill(body,true);}
immB.register('temps',{title:'Le temps',icon:'⏪',cls:'hud-tp',keep:true,render(body){
  TP.body=body;TP.sig='';
  tpFill(body,true);
  body.onclick=ev=>{
    const a=ev.target.closest('[data-tp]');if(a){tpAct(a.dataset.tp);tpFill(body,true);return;}
    const v=ev.target.closest('[data-tpv]');if(v){setSpeed(+v.dataset.tpv);tpFill(body,true);return;}
    const m=ev.target.closest('[data-tpm]');if(m){const x=tpMarks()[+m.dataset.tpm];if(x){replayAt(x.t);tpFill(body,true);}}
  };
  body.onkeydown=ev=>{const i=ev.target.closest&&ev.target.closest('.tp-in');if(!i)return;
    if(ev.key==='Enter'){ev.preventDefault();const ok=goToTime(i.value);i.setAttribute('aria-invalid',String(!ok));if(ok){i.blur();tpFill(body,true);}}
    else if(ev.key==='Escape'){ev.preventDefault();ev.stopPropagation();i.blur();tpFill(body,true);}};
  // glisser sur la frise : la capture est sur le corps du panneau, qui reste quand la barre se redessine
  body.onpointerdown=ev=>{if(!ev.target.closest('[data-tptl]')||ev.target.closest('[data-tpm]'))return;
    TP.drag=true;try{body.setPointerCapture(ev.pointerId);}catch(e){}tpAt(body,ev);ev.preventDefault();};
  body.onpointermove=ev=>{if(TP.drag)tpAt(body,ev);};
  body.onpointerup=body.onpointercancel=ev=>{if(!TP.drag)return;TP.drag=false;try{body.releasePointerCapture(ev.pointerId);}catch(e){}tpFill(body,true);};
  if(!TP.timer&&typeof setInterval==='function')TP.timer=setInterval(()=>{if(HUD.panel==='temps')tpFill(TP.body);},1000);
},close(){
  if(TP.timer){clearInterval(TP.timer);TP.timer=null;}
  TP.drag=false;TP.body=null;
  const p=document.getElementById('immb-panel');if(p)p.style.removeProperty('--tp-b');
}});
