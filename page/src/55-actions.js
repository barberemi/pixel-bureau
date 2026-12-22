// ---------- fenêtre centrée pour les cartes d'action Kronn ----------
// Kronn ouvre sa carte dans l'ancêtre [data-kronn-action-slot-host] du bouton cliqué : au clic, on fait de cet
// ancêtre une fenêtre centrée (fond assombri). Quand Kronn retire son emplacement (× / Annuler), on referme.
// Tout bouton data-kronn-action placé dans un slot-host passé à kronnModal() en profite.
// Même gabarit que les fenêtres du Bureau (openDialog, 47-fenetre.js) : la barre de titre (« Échap pour fermer », ×), puis
// ce qu'on lance (portrait de l'agent ou icône, l'action, la phrase, « ↩ Annuler »), les étapes, et la carte Kronn
// dessous ; le reste de la page est inerte, Tab boucle dedans, et le focus revient au bouton à la fermeture. what : {c
// (personnage), ico, tag, name, small}, ou une fonction qui le rend au clic ; sinon tiré du bloc (.rl-n, .rl-s) et du bouton.
let KM_OPEN=null;
// le bouton qui a ouvert la carte, retrouvé après renderSide (le panneau est reconstruit) : même action, mêmes liaisons, même texte
const kmKey=b=>[b.getAttribute('data-kronn-action'),b.getAttribute('data-kronn-bindings')||'',b.textContent.trim()].join('|');
function kmFocusBack(btn,key){
  const twin=btn.isConnected?btn:[...document.querySelectorAll('[data-kronn-action]')].find(b=>kmKey(b)===key&&bpFocusables(b.parentElement||b).includes(b));
  focusBack(twin); // 47-fenetre.js : sinon la fenêtre encore ouverte dessous, sinon le plan
}
// tout ce qui n'est pas el (ni ses ancêtres) devient inerte, sauf keep ; renvoie la liste à rendre
function inertAround(el,keep){
  const out=[];
  for(let n=el;n&&n!==document.body&&n.parentElement;n=n.parentElement)
    for(const s of n.parentElement.children)if(s!==n&&s!==keep&&!s.inert&&s.tagName!=='SCRIPT'){s.inert=true;out.push(s);}
  return out;
}
// Kronn ne referme sa carte que sur un vrai geste de l'utilisateur (navigator.userActivation, vérifié par son pont) : un
// clic ou une touche, mais pas Échap (le navigateur ne la compte pas comme une activation)
const kmCanClick=()=>{const u=navigator.userActivation;return !u||u.isActive===true;};
function kronnModal(host,btn,title,what){
  btn.addEventListener('click',()=>{ // après le pont Kronn (capture) : on ne bloque pas son clic
    if(KM_OPEN)return; KM_OPEN=host;
    const key=kmKey(btn);
    const ph=document.createElement('div');
    ph.className='km-ph';
    ph.style.height=host.offsetHeight+'px';
    host.before(ph); // garde la place dans le panneau
    const bd=document.createElement('div');
    bd.className='km-backdrop';
    (host.closest('.side')||document.body).appendChild(bd);
    document.body.classList.add('km-on');
    let had=false;
    // la page ne peut pas fermer la carte Kronn, mais Kronn la ferme quand on reclique son bouton : le fond, × et
    // « ↩ Annuler » relaient donc le vrai clic de l'utilisateur au bouton (l'activation utilisateur est encore valable)
    const cancel=()=>{if(had)btn.click();else close();};
    bd.title='Fermer';bd.addEventListener('click',cancel);
    host.classList.add('kmodal');
    host.setAttribute('role','dialog');host.setAttribute('aria-modal','true'); // comme les fenêtres du Bureau (47-fenetre.js)
    const w=(typeof what==='function'?what():what)||{}, pick=q=>{const e=host.querySelector(q);return e?e.textContent.trim():'';};
    const tag=w.tag||btn.textContent.replace(/…$/,'').trim(), name=w.name||pick('.rl-n')||title||tag, small=w.small!=null?w.small:pick('.rl-s');
    const top=document.createElement('div');top.className='km-top';
    top.innerHTML=`<div class="bp-head km-title"><h2>${esc(title||tag)}</h2>${BP_ESC}<button type="button" class="bp-x" aria-label="Fermer">×</button></div>`+
      `<div class="bp-what"><div class="km-pt" aria-hidden="true">${w.c?'':esc(w.ico||'🤖')}</div><div><span class="bp-tag run">${esc(tag)}</span><b>${esc(name)}</b>${small?`<small>${esc(small)}</small>`:''}</div>`+
      `<button type="button" class="bp-back">↩ Annuler</button></div><p class="km-esc" role="status" hidden></p>`;
    if(w.c&&typeof portrait==='function')top.querySelector('.km-pt').appendChild(portrait(w.c,56));
    if(!host.querySelector('.hint:not(:empty)'))top.insertAdjacentHTML('beforeend','<div class="hint km-hint">Dans la carte Kronn ci-dessous : un commentaire si elle t\'en propose un, puis <b>Lancer</b>. Kronn suit ensuite le run.</div>');
    host.prepend(top);
    for(const x of top.querySelectorAll('.bp-x,.bp-back'))x.onclick=cancel;
    host.setAttribute('aria-label',title||tag);
    const x=top.querySelector('.bp-x'), msg=top.querySelector('.km-esc');
    const inert=inertAround(host,bd);
    // Échap : sans carte Kronn, on referme ; avec, on reclique son bouton si l'activation vaut encore, sinon × prend le
    // focus et Entrée (une vraie touche) la referme
    const onKey=e=>{
      if(e.key==='Tab'){trapTab(host,e);return;} // 47-fenetre.js
      if(e.key!=='Escape')return;
      e.preventDefault();e.stopPropagation(); // une fenêtre dessous (volet du Kanban) ne se ferme pas sur la même touche
      if(!had||kmCanClick()){cancel();return;}
      x.focus();msg.textContent='Kronn ne ferme sa carte que sur un vrai clic : Entrée sur × la referme, ou « ↩ Annuler ».';msg.hidden=false;
    };
    document.addEventListener('keydown',onKey);
    x.focus({preventScroll:true});
    const close=()=>{
      obs.disconnect();
      clearTimeout(t0);
      clearTimeout(gone);
      host.classList.remove('kmodal');
      for(const k of ['role','aria-modal','aria-label'])host.removeAttribute(k);
      document.removeEventListener('keydown',onKey);
      inert.forEach(e=>{e.inert=false;});
      bd.remove();
      document.body.classList.remove('km-on');
      ph.remove();
      top.remove();
      KM_OPEN=null;
      renderSide(!!EDIT);
      kmFocusBack(btn,key);
    };
    // Kronn retire et recrée parfois son emplacement (redimensionnement) : on ne referme que s'il reste absent
    let gone=null;
    const obs=new MutationObserver(()=>{const slot=host.querySelector('[data-kronn-action-slot]');
      if(slot){had=true;clearTimeout(gone);gone=null;}
      else if(had&&!gone)gone=setTimeout(()=>{if(!host.querySelector('[data-kronn-action-slot]'))close();gone=null;},600);});
    obs.observe(host,{childList:true,subtree:true});
    // hors de Kronn (page ouverte seule), aucune carte ne vient : on referme
    const t0=setTimeout(()=>{
      if(!had){
        close();
        const n=document.createElement('div');
        n.className='note';
        n.textContent="La carte Kronn ne s'est pas ouverte : ouvre Le Bureau depuis Kronn.";
        host.appendChild(n);
      }
    },4000);
  });
}
// gates déjà décidées depuis ce navigateur (run|étape -> heure) : plus de bouton une fois la réponse donnée.
// Kronn refuse de toute façon une 2e décision (le run n'attend plus) ; ceci évite juste de la proposer.
let DECIDED=pref('decided',{})||{};
for(const k in DECIDED)if(Date.now()-DECIDED[k]>864e5)delete DECIDED[k];
const saveDecided=()=>setPref('decided',DECIDED);
// une réponse ne vaut que pour cette ouverture du tampon : après « Changements », le run revient au même tampon (même
// run, même étape, since plus récent) et la réponse d'avant ne doit plus cacher les boutons. Carte d'une gate (gateCard)
// et réponse proposée du Support (spGate, 48-support.js) : l'heure de la réponse de cette ouverture, sinon 0
function gateDecided(g){
  const dk=g&&g.run+'|'+g.gate, opened=g&&Date.parse(g.since||'')||0;
  return dk&&DECIDED[dk]>=opened?DECIDED[dk]:0;
}
function gateMark(g){if(g&&!gateDecided(g)){DECIDED[g.run+'|'+g.gate]=Date.now();saveDecided();}}
// validations des workflows sans personnage sur le plan (ex. « Le Bureau · plan ») : comptées dans la bulle ✋ du boss,
// leur carte de décision dans sa fiche
// mise en prod d'un run : son projet (nom court du dépôt) et son ticket, pour les libellés
const mepProject=r=>{const v=r.vars||{},p=String(v.project||'').split('/').pop();return [p,v.jira_ticket_key].filter(Boolean).join(' ')||clean(r.wf_name);};
// validations qu'attend un personnage : tous ses runs en attente (deux MEP de projets différents en même temps), pas
// seulement celui de son état ; un porteur de mail (gate sans run) compte pour une
function gateRunsOf(c){
  const s=c._st;if(!s)return [];
  const rs=(c.runs||[]).filter(r=>r.status==='WaitingApproval'&&r._s<=T&&T<r._ve);
  if(s.st==='gate'&&s.run&&!rs.includes(s.run))rs.unshift(s.run);
  return rs.length?rs:s.st==='gate'?[null]:[];
}
const gateTotal=()=>chars.reduce((a,c)=>a+gateRunsOf(c).length,0)+loneGates().length+(typeof atGateRooms==="function"?atGateRooms().length:0); // atGateRooms : 68-atelier.js (gates du 1er)
function loneGates(){return GATES.filter(g=>!postmanOwns(g)&&!sandmanOwns(g)&&!atWf(g.wf)&&!chars.some(c=>c.wf&&c.wf.includes(String(g.wf).slice(0,8))));} // postmanOwns : 48-mail.js ; atWf : 68-atelier.js (gates du 1er étage)
// gate d'un workflow sans personnage : sa carte de décision seule dans le panneau
function renderLoneGate(side,run){
  const g=GATES.find(x=>x.run===run);
  if(!g){const n=document.createElement('div');n.className='note';n.textContent='Cette validation n\'attend plus (déjà décidée).';side.appendChild(n);return;}
  // la scène (51-scene.js) : qui la demande s'il a un personnage, sinon la main ; la carte garde le message et ses boutons
  const c=chars.find(x=>(x.runs||[]).some(r=>r.run===g.run)), since=ms(g.since);
  sceneBanner(side,{fig:c?portrait(c,96):icoFig('✋'),name:'Validation · '+clean(g.wf_name),say:g.gate?'Étape '+g.gate:'Elle t\'attend',
    sub:since?'depuis '+hm(since)+' ('+fmtDur(T-since)+')':'',tag:["T'attend",'wait']});
  gateCard(side,{run:g.run,wf_name:g.wf_name,_s:ms(g.since)},null);
  const gc=side.lastElementChild;if(gc&&gc.classList)gc.classList.add('in-scene');
}
// une gate écrite en « carte de décision » (_gate.carte, docs/conventions/gates.md) : 1re ligne « 🟠 À REGARDER · <réf> »,
// le verdict, les puces « ◦ ✓ a · ⚠ b · c », des alertes, « ▶ <question> » et la conséquence de chaque bouton, puis des
// sections « ── titre ── ». Ici, comme la maquette : pastille, référence et temps de lecture, verdict, puces colorées,
// alertes, l'essentiel en colonne (icône, texte) ; la question et les conséquences, pour Kronn qui n'a que le texte, ne
// s'affichent pas : les vrais boutons sont en bas de la carte (gateCard). Puis les sections, la première ouverte : titre
// avec son compte à droite, diff à barre de fichier et numéros de ligne, et des aperçus (bulle Teams de « Ce qui sera
// posté », cartes de ticket, étapes de « La suite »). Une autre gate : null (texte brut)
const GATE_PILL={'🟢':'ok','🟠':'warn','🔴':'err'};
function gateFmt(msg){
  const lines=String(msg||'').split('\n'), m=/^(🟢|🟠|🔴) (.+?) · (.+)$/u.exec(lines[0]||'');
  if(!m)return null;
  const secs=[{title:null,lines:[]}];
  for(const ln of lines.slice(1)){const h=/^── (.+) ──$/.exec(ln);if(h)secs.push({title:h[1],lines:[]});else secs[secs.length-1].lines.push(ln);}
  const top=secs[0].lines, qi=top.findIndex(l=>l.startsWith('▶ ')), head=(qi<0?top:top.slice(0,qi)).filter(l=>l.trim());
  // le verdict, les puces, puis chaque ligne avant la question est une alerte (⚠, 🚫, ⚡ annonce du rejeu, ℹ, ✂, 🔎, 🧪 simulation…)
  const verdict=head[0]||'', chipL=head.slice(1).find(l=>l.startsWith('◦ ')), warns=head.slice(1).filter(l=>l!==chipL);
  const chips=chipL?chipL.slice(2).split(' · ').map(c=>{const k=c.startsWith('✓ ')?'ok':c.startsWith('⚠ ')?'warn':'';
    return `<span class="gf-c${k?' gf-c-'+k:''}">${esc(k?c.slice(2):c)}</span>`;}).join(''):'';
  // le titre d'une section : le nom à gauche, ce qui suit le dernier « · » à droite ; +N en vert, −N en rouge
  const pm=s=>esc(s).replace(/\+(\d+)/g,'<b class="gf-na">+$1</b>').replace(/−(\d+)/g,'<b class="gf-nd">−$1</b>');
  const tt=t=>{const i=t.lastIndexOf(' · ');return i<0?`<span>${esc(t)}</span>`:`<span>${esc(t.slice(0,i))}</span><span class="gf-tc">${pm(t.slice(i+3))}</span>`;};
  // un élément de l'essentiel : l'icône dans sa colonne, « réf : texte » en deux lignes ; « + N autre(s) » en note
  const item=l=>{const x=/^(\S+)\s+(.*)$/u.exec(l);if(!x||/^[+\w]/.test(x[1]))return `<div class="gf-n">${esc(l)}</div>`;
    const r=/^(.{1,70}?) : (.+)$/.exec(x[2]);
    return `<div class="gf-it"><i>${esc(x[1])}</i><span>${r?`<small>${esc(r[1])}</small>`:''}${esc(r?r[2]:x[2])}</span></div>`;};
  // une carte de ticket (ticket.apercus) : « 🎫 T1 · titre · Story · 8 pts · composant[ · bloqué par T1] »
  const tcard=l=>{const p=l.replace(/^🎫\s*/u,'').split(' · '), blk=p.find(x=>x.startsWith('bloqué'));
    return `<div class="gf-tk"><div class="gf-tk-top"><span>${esc([p[0],p[2],p[4]].filter(Boolean).join(' · '))}</span><span>${esc(p[3]||'')}</span></div><b>${esc(p[1]||'')}</b>${blk?`<span class="gf-c gf-c-warn">${esc(blk)}</span>`:''}</div>`;};
  // du texte et du diff (ligne indentée de deux espaces) : une barre par fichier (« chemin  +N −M ») et le numéro de chaque
  // ligne, lu dans les @@ (l'ancien pour un retrait, le nouveau sinon)
  const diff=ls=>{let o='',bar=null,box=[],n=0,a=0,hk=false;
    const flush=()=>{if(box.length)o+=`<div class="gf-dx">${bar?`<div class="gf-fh"><span>${esc(bar[0])}</span><span>${pm(bar[1])}</span></div>`:''}${box.join('')}</div>`;box=[];};
    for(const l of ls){
      const f=/^(\S.*?) {2}(\+\d+ −\d+)$/.exec(l);
      if(f){flush();bar=[f[1],f[2]];hk=false;continue;}
      if(!/^ {2}/.test(l)){flush();bar=null;hk=false;if(l.trim())o+=`<div class="${/^Commit : /.test(l)?'gf-cm':'gf-i'}">${esc(l)}</div>`;continue;}
      const x=l.slice(2), h=/^@@ -(\d+)(?:,\d+)? \+(\d+)/.exec(x);
      if(h){n=+h[1];a=+h[2];hk=true;box.push(`<div class="gf-r gf-rh"><span class="gf-ln">⋯</span><span>${esc(x)}</span></div>`);continue;}
      const k=x[0]==='+'?'a':x[0]==='-'?'d':'', ln=!hk?'':k==='d'?n++:k==='a'?a++:(n++,a++);
      box.push(`<div class="gf-r${k?' gf-r'+k:''}"><span class="gf-ln">${ln}</span><span>${esc(x)||'&nbsp;'}</span></div>`);}
    flush();return o;};
  const full=sec=>sec.lines.filter(l=>l.trim());
  const body=sec=>{const ls=sec.lines.filter((l,i,a)=>l.trim()||i<a.length-1&&a[i+1].trim()), fl=full(sec);
    if(/^Ce qui sera posté/.test(sec.title))return `<div class="gf-teams"><div class="gf-from"><span class="gf-av">Toi</span><span>réponse dans le fil Teams</span></div>${fl.map(l=>`<div>${esc(l)}</div>`).join('')}<div class="gf-sig">Généré de manière automatique 🤖</div></div>`;
    if(fl.length&&fl.every(l=>/^\d+\. /.test(l)))return `<div class="gf-steps">${fl.map(l=>{const y=/^(\d+)\. (.+?)(?: : (ta validation))?$/.exec(l);
      return `<div><span class="gf-sn">${y[1]}</span><span>${esc(y[2])}</span><span class="gf-st${y[3]?' gf-st-me':''}">${y[3]?'toi':'auto'}</span></div>`;}).join('')}</div>`;
    if(fl.some(l=>/^━━ /.test(l))){const cs=[];for(const l of fl){if(/^━━ /.test(l))cs.push([l.replace(/━/g,'').trim()]);else if(cs.length)cs[cs.length-1].push(l);}
      return `<div class="gf-tks">${cs.map(c=>`<div class="gf-tk"><div class="gf-tk-top"><span>${esc(c[0])}${c[2]?' · '+esc(c[2]):''}</span></div><b>${esc((c[1]||'').replace(/^🎫\s*/u,''))}</b>${c.slice(3).map(x=>`<span class="gf-tkd">${esc(x)}</span>`).join('')}</div>`).join('')}</div>`;}
    return diff(ls);};
  const ess=secs[1]&&/^L'essentiel/.test(secs[1].title)?secs[1]:null, el=ess?full(ess):[], tk=el.length&&el.every(l=>/^🎫/u.test(l));
  // le temps de lecture de ce qui est ouvert d'office : verdict, puces, alertes, l'essentiel et la section ouverte (le diff
  // d'une fiche, le changement) ; ≈ 18 caractères par seconde
  const ouv=secs[ess?2:1], lu=[verdict,chipL||'',...warns,...el,...(ouv?full(ouv):[])].join(' ').length, s=Math.max(5,Math.round(lu/18/5)*5);
  const v=verdict.length>220?`<details class="gf-more"><summary><span class="gf-v gf-clamp">${esc(verdict)}</span><span class="gf-lt">Lire tout</span></summary></details>`
    :`<div class="gf-v">${esc(verdict)}</div>`;
  return `<div class="gm gf"><div class="gf-head"><div class="gf-h1"><span class="gf-pill gf-${GATE_PILL[m[1]]}">${esc(m[2])}</span><span class="gf-ref">${esc(m[3])}</span><span class="gf-rt">lecture ≈ ${s} s</span></div>${v}${chips?`<div class="gf-chips">${chips}</div>`:''}</div>`
    +warns.map(w=>`<div class="gf-w${/^(⚠|🚫)/u.test(w)?' gf-wa':''}">${esc(w)}</div>`).join('')
    +(ess?`<div class="gf-s"><div class="gf-t">${tt((tk?'Les tickets':ess.title)+' · '+el.filter(l=>!/^\+ \d/.test(l)).length)}</div>${tk?`<div class="gf-tks">${el.map(tcard).join('')}</div>`:`<div class="gf-key">${el.map(item).join('')}</div>`}</div>`:'')
    +secs.slice(ess?2:1).map((sec,i)=>`<details class="gf-s"${i===0?' open':''}><summary class="gf-t">${tt(sec.title)}</summary>${body(sec)}</details>`).join('')+'</div>';
}
// carte de décision d'une gate : trois boutons directs (approuver, rejeter, changements, #45), chacun lié à sa ligne de
// gates.grows ; chacun ouvre la carte Kronn (workflow « Le Bureau · décision gate ») pour un commentaire et Lancer
function gateCard(parent,run,who){
  const g=GATES.find(x=>x.run===run.run);
  const box=document.createElement('div');box.className='gatecard';
  const since=g&&g.since?ms(g.since):run._s, mins=Math.max(0,Math.round((T-since)/60e3)); // à l'heure de la page (rejeu compris)
  const dsc=g&&g.disc, writing=!!(dsc&&dsc.writing); // 💬 la gate du plan d'un ticket en discussion (gates.gates[].disc)
  if(dsc)box.className+=' gdisc';
  box.innerHTML=`<div class="gt">✋ Validation demandée${who?' · '+esc(who):''}</div><div class="gw">${esc(clean(run.wf_name))}${g?' · étape <b>'+esc(g.gate)+'</b>':''}</div>`+
    (g&&g.message?gateFmt(g.message)||`<div class="gm">${esc(g.message)}</div>`:'')+`<div class="gs">En attente depuis ${hm(since)}${mins?' ('+fmtDur(mins*60e3)+')':''}</div>`+
    (dsc?`<div class="gdl"><b>💬 ${writing?'L\'agent écrit…':'Discussion en cours'}</b> · ${dsc.n} message${dsc.n>1?'s':''}${dsc.last?' · dernier à '+hm(ms(dsc.last)):''} · ${discLink(dsc.id,'Ouvrir la discussion')}</div>`:'');
  const decided=gateDecided(g); // cette ouverture du tampon seulement (gateDecided)
  if(decided){
    const n=document.createElement('div');
    n.className='note';
    n.style.margin='8px 0 0';
    n.innerHTML='<b style="color:var(--ok)">✓ Réponse envoyée à '+hm(decided)+'.</b> L\'agent reprend d\'ici une minute sur le plan.';
    box.appendChild(n);
  }
  else if(g&&!ACTIONS.gate){
    const n=document.createElement('div');
    n.className='note';
    n.style.margin='6px 0 0';
    n.textContent='La décision se prend dans Kronn (workflow « décision gate » non installé).';
    box.appendChild(n);
  }
  else if(g){
    const st=document.createElement('div');
    st.className='note';
    st.style.margin='6px 0 0';
    const tk=isTicketWf(g.wf); // créer un ticket (#77) : un refus ne crée rien ; Changements : la rédaction reprend avec tes retours
    st.textContent=writing?'L\'agent répond dans la discussion : décide quand il a fini (la décision emporte toute la discussion).'
      :dsc?'Ce que vous avez dit part avec ta décision (résumé et derniers messages). Le bouton ouvre la carte Kronn : un commentaire si tu veux, puis Lancer.'
      :'Le bouton ouvre la carte Kronn : un commentaire si tu veux (obligatoire pour des changements), puis Lancer.'+(tk?' Rejeter : rien n\'est créé dans Jira.':'')
      +(g.discutable?' Discuter : une discussion Kronn sur ce plan, la gate reste ouverte.':'');
    const row=document.createElement('div');row.className='gq';
    // un emplacement par bouton (comme les réponses aux questions) : la fenêtre centrée montre la décision choisie (what)
    const ds=[['approve','✅ Approuver','on'],['reject','⛔ Rejeter',''],['request_changes','✏️ Changements…','']];
    if(g.discutable)ds.push(['discuss',dsc?'💬 Reprendre…':'💬 Discuter…','']); // la gate du plan d'un ticket (_discussion.py) ; court : le panneau d'étage est étroit
    for(const [d,label,cls] of ds){
      const w=document.createElement('div');w.className='qslot';w.setAttribute('data-kronn-action-slot-host','');
      const b=document.createElement('button');b.textContent=label;if(cls)b.className=cls;
      if(writing&&d!=='discuss'){b.disabled=true;b.title='L\'agent répond encore dans la discussion';}
      if(d==='discuss'&&dsc)b.title='Reprendre la discussion : l\'agent garde ce qui a été dit et reçoit le plan du moment';
      w.append(b);
      let clicked=false;
      b.addEventListener('click',()=>{clicked=true;});
      b.setAttribute('data-kronn-action','bureau-gate');
      const row_id=g.run+'|'+d; // ligne de gates.grows : Kronn y relit run_id et decision
      b.setAttribute('data-kronn-bindings',JSON.stringify({run_id:row_id,decision:row_id}));
      new MutationObserver(()=>{
        const v=b.getAttribute('data-kronn-action-state');
        if(v==='succeeded'&&d==='discuss')st.innerHTML='<b style="color:var(--ok)">✓ Discussion '+(dsc?'reprise':'ouverte')+'.</b> Son lien arrive ici d\'ici une minute ; la gate reste ouverte.';
        else if(v==='succeeded'){
          st.innerHTML='<b style="color:var(--ok)">✓ Décision appliquée.</b> L\'agent reprend d\'ici une minute sur le plan.';
          if(clicked)gateMark(g);
        }else if(v==='failed')st.innerHTML=d==='discuss'?'<b style="color:var(--err)">Discussion pas ouverte.</b> Détail dans la carte.'
          :'<b style="color:var(--err)">Décision refusée par Kronn</b> (gate déjà décidée, ou l\'agent répond encore ?). Détail dans la carte.';
      }).observe(b,{attributes:true,attributeFilter:['data-kronn-action-state']});
      kronnModal(w,b,d==='discuss'?'Discuter le plan':'Décision de gate',()=>({c:who&&chars.find(x=>x.name===who),ico:d==='discuss'?'💬':'✋',name:clean(run.wf_name)+(g.gate?' · étape '+g.gate:''),
        small:d==='discuss'?'Ta question à l\'agent dans le commentaire (facultatif)':who?'Validation demandée par '+who:''}));row.appendChild(w);
    }
    box.append(row,st);
    if(TI&&g.run===TI.run&&g.gate==='tri'){ // Temps passé IA (47-tempsia.js) : le tri se fait dans sa fenêtre, qui approuve cette gate
      const o=document.createElement('button');o.type='button';o.className='on ti-open';o.textContent='🗂 Ouvrir le tri';o.onclick=()=>tiOpen();
      row.insertBefore(o,row.firstChild);
    }}
  else{
    waitBtn(box,'Décider',"Le bouton arrive d'ici une minute : la gate arrive sur la page au prochain passage du cron live (chaque minute)."); // 51-scene.js
  }
  parent.appendChild(box);
}
// questions de discussion déjà répondues depuis ce navigateur (id -> heure) : plus de boutons une fois la réponse partie
let ANSWERED=pref('answered',{})||{};
for(const k in ANSWERED)if(Date.now()-ANSWERED[k]>864e5)delete ANSWERED[k];
const saveAnswered=()=>setPref('answered',ANSWERED);
// « depuis 10:42 (20 min) », « depuis hier 16:10 (19 h) », « depuis le 28/09 (3 j) » : à l'heure de la page (rejeu compris)
function qWaitTxt(s,t){
  const d=Math.max(0,t-s), dur=d<3600e3?Math.round(d/60e3)+' min':d<864e5?Math.floor(d/3600e3)+' h':Math.floor(d/864e5)+' j';
  const days=Math.round((parisMidnight(t)-parisMidnight(s))/864e5);
  const when=days<=0?hm(s):days===1?'hier '+hm(s):'le '+dtf('fr-FR',{day:'2-digit',month:'2-digit'}).format(new Date(s));
  return 'depuis '+when+(d>=60e3?' ('+dur+')':'');
}
// qui pose la question : le visiteur de la discussion, sinon le canard ou l'agent interrogé (discussions du Bureau)
function askerOf(q){const v=chars.find(c=>c.visitor&&c.disc&&c.disc.id===q.disc);
  return v?v.name:String(q.title||'').startsWith('🦆')?'🦆 Le canard':(q.agent||'Agent').replace('Code',' Code');}
// carte d'une question de discussion : un bouton par option (question simple) ou par option pour tout le formulaire,
// réponse libre, refus ; chaque bouton ouvre la carte Kronn (workflow « Le Bureau · réponse à une question »)
function questionCard(parent,q,who){
  const box=document.createElement('div');box.className='gatecard qcard'; // chaque bouton a son propre emplacement (btn ci-dessous)
  const since=ms(q.since)||T, form=q.items&&q.items.length>0;
  box.innerHTML=`<div class="gt">❓ Question${who?' · '+esc(who):''}</div><div class="gw">${esc(clean(q.title).replace(/\s+/g,' ').slice(0,90))}</div>`+
    `<div class="gm"><b>${esc(q.question)}</b></div>`+(q.context?`<div class="gs">${esc(q.context)}</div>`:'')+
    (form?`<ul class="qitems">${q.items.slice(0,8).map(i=>`<li>${esc(i.label)}</li>`).join('')}${q.items.length>8||q.more_items?`<li class="k">et ${q.items.length-8>0?q.items.length-8:'d\'autres'} de plus</li>`:''}</ul>`:'')+
    `<div class="gs">En attente ${qWaitTxt(since,T)}</div>`;
  const note=(html,mt)=>{const n=document.createElement('div');n.className='note';n.style.margin=(mt||6)+'px 0 0';n.innerHTML=html;box.appendChild(n);return n;};
  const link=discLink(q.disc,'Ouvrir la discussion');
  if(ANSWERED[q.id]){note('<b style="color:var(--ok)">✓ Réponse envoyée à '+hm(ANSWERED[q.id])+'.</b> L\'agent reprend la discussion. '+link,8);parent.appendChild(box);return;}
  if(!ACTIONS.answer){note('La réponse se donne dans Kronn (workflow « réponse à une question » non installé). '+link);parent.appendChild(box);return;}
  const opts=document.createElement('div');opts.className='qopts';
  const st=document.createElement('div');st.className='note';st.style.margin='6px 0 0';
  // un emplacement par bouton : la fenêtre centrée ne montre que l'option choisie et la carte Kronn juste dessous
  // (un emplacement commun mettait toute la carte en fenêtre, et recliquer l'option refermait la carte Kronn)
  const btn=(label,pick,cls,title)=>{
    const w=document.createElement('div');w.className='qslot';w.setAttribute('data-kronn-action-slot-host','');
    const b=document.createElement('button');b.innerHTML=label;if(cls)b.className=cls;
    w.append(b);
    let clicked=false;b.addEventListener('click',()=>{clicked=true;});
    b.setAttribute('data-kronn-action','bureau-answer');
    b.setAttribute('data-kronn-bindings',JSON.stringify({choice:q.id+'|'+pick})); // ligne de gates.qrows, relue par Kronn
    new MutationObserver(()=>{
      const v=b.getAttribute('data-kronn-action-state');
      if(v==='succeeded'){st.innerHTML='<b style="color:var(--ok)">✓ Réponse envoyée.</b> L\'agent reprend la discussion.';if(clicked&&!ANSWERED[q.id]){ANSWERED[q.id]=Date.now();saveAnswered();}}
      else if(v==='failed')st.innerHTML='<b style="color:var(--err)">Réponse refusée par Kronn</b> (déjà répondue ?). Détail dans la carte.';
    }).observe(b,{attributes:true,attributeFilter:['data-kronn-action-state']});
    kronnModal(w,b,title,()=>({c:who&&chars.find(x=>x.name===who),ico:'❓',tag:'Répondre',name:q.question,small:'Ta réponse : '+b.textContent.trim()}));return w;};
  for(const o of q.options||[]){
    const rec=(q.rec||[]).includes(o.id), lbl=(form?'Tout : ':'')+(rec?'★ ':'')+esc(o.label)+(o.desc?` <span class="qd">· ${esc(o.desc)}</span>`:'');
    opts.appendChild(btn(lbl,(form?'all:':'')+o.id,rec?'on':'',form?'Même réponse pour tout le formulaire':'Réponse à la question'));}
  const row=document.createElement('div');row.className='qrow';
  if(!form)row.appendChild(btn('✏️ Autre réponse…','_text','','Réponse libre'));
  row.appendChild(btn('⛔ Refuser…','_decline','','Refuser la question'));
  opts.appendChild(row);box.appendChild(opts);
  st.innerHTML=(form?'Une réponse différente selon les items : dans Kronn. ':'Le bouton ouvre la carte Kronn : commentaire facultatif, puis Lancer. ')+link;
  box.appendChild(st);
  parent.appendChild(box);
}
// ---------- fiche de paie ----------
// tokens réels (runs de premier niveau) ; coût ESTIMÉ au tarif moyen que Kronn mesure sur les discussions
function payFor(c){
  if(!PAYROLL||!c||!c.wf||!c.wf.length)return null;
  const rows=PAYROLL.agents.filter(a=>c.wf.includes(String(a.wf).slice(0,8)));if(!rows.length)return null;
  const z=()=>({tok:0,runs:0,fail:0}), add=(o,k)=>rows.forEach(a=>{o.tok+=a[k].tok;o.runs+=a[k].runs;o.fail+=a[k].fail;});
  const today=z(),week=z();add(today,'today');add(week,'week');
  return {today,week,days:[0,1,2,3,4,5,6].map(i=>rows.reduce((s,a)=>s+(a.days[i]||0),0)),names:rows.map(a=>a.name)};
}
const usd=t=>PAYROLL&&PAYROLL.rate_usd_per_mtok?t*PAYROLL.rate_usd_per_mtok/1e6:null;
const fmtUsd=v=>v==null?'':v<0.01&&v>0?'< 0,01 $':'≈ '+v.toFixed(v<10?2:0).replace('.',',')+' $';
const DOW=['D','L','M','M','J','V','S'];
function sparkDays(days){
  const mx=Math.max(1,...days), labels=(PAYROLL.days||[]).map(d=>DOW[new Date(d+'T12:00:00').getDay()]);
  return `<span class="spark" title="Jetons par jour, du plus ancien à aujourd'hui">${days.map((v,i)=>`<i style="height:${v?Math.max(2,Math.round(v/mx*22)):1}px" title="${labels[i]||''} : ${fmtTok(v)} jetons"></i>`).join('')}</span>`;
}
// relancer un workflow depuis la fiche de son agent (page action « bureau-relaunch »)
// interroger un agent sur ses runs (page action « bureau-ask » : Quick Prompt en lecture seule, ~quelques k tokens)
function askBlock(side,c){
  if(!c.wf||!c.wf.length)return;
  const list=ASKABLE.filter(w=>ACTIONS[w.by]&&c.wf.includes(String(w.wf).slice(0,8)));if(!list.length)return;
  const box=foldSection(side,'ask','💬 Lui poser une question',null,true);
  for(const w of list){
    const host=document.createElement('div');host.className='relaunch';host.setAttribute('data-kronn-action-slot-host','');
    host.innerHTML=`<div class="rl-n">${esc(clean(w.name))}</div><div class="rl-s">Un agent IA lit ses runs et te répond (lecture seule, quelques centimes)</div>`;
    const b=document.createElement('button');
    b.textContent='💬 Demander';
    b.setAttribute('data-kronn-action',w.by==='ask_repo'?'bureau-ask-repo':'bureau-ask');  // celui du projet de son workflow
    b.setAttribute('data-kronn-bindings',JSON.stringify({wf_id:w.wf}));
    host.className+=' rl-card';rlTag(host,'Lecture seule','var(--sc-idle)');
    host.appendChild(b);kronnModal(host,b,'Poser une question à '+c.name,{c});box.appendChild(host);
  }
}
// bouton « ↻ » d'un workflow relançable (ligne de gates.workflows) : page action « bureau-relaunch », sans rien à saisir
// (params lié à la colonne vide de la ligne, comme wf_id) ; « En cours… » tant qu'un run de ce workflow tourne
function relaunchBtn(host,w,c,label,note){
  const busy=c.runs.some(r=>String(r.wf).startsWith(String(w.wf).slice(0,8))&&RUN_ACTIVE.includes(r.status)&&r._s<=T);
  const b=document.createElement('button');b.textContent=busy?'En cours…':label;b.disabled=busy;
  if(busy){host.appendChild(b);return;}
  b.setAttribute('data-kronn-action','bureau-relaunch');b.setAttribute('data-kronn-bindings',JSON.stringify({wf_id:w.wf,params:w.wf}));
  const n=document.createElement('div');n.className='note';n.style.margin='6px 0 0';n.textContent=note;
  new MutationObserver(()=>{
    const v=b.getAttribute('data-kronn-action-state');
    if(v==='succeeded')n.innerHTML='<b style="color:var(--ok)">✓ Relancé.</b> L\'agent se met au travail d\'ici une minute sur le plan.';else if(v==='failed')n.innerHTML='<b style="color:var(--err)">Relance refusée</b> (déjà en cours ?). Détail dans la carte.';
  }).observe(b,{attributes:true,attributeFilter:['data-kronn-action-state']});
  host.append(b,n);kronnModal(host,b,'Relancer un workflow',{c,tag:'↻ Relancer'});
}
const lastRun=(c,w)=>c.top&&c.top.filter(r=>String(r.wf).startsWith(String(w.wf).slice(0,8))&&r._s<=T).slice(-1)[0];
// les blocs d'une fiche en cartes de l'appli (ap-card) : l'étiquette de coin dit ce qui compte avant de cliquer ; cachée
// quand le bloc devient la carte Kronn (kmodal)
function rlTag(host,t,bg){
  let s=host._rlTag;
  if(!s){s=host._rlTag=document.createElement('span');s.className='sctag';if(host.prepend)host.prepend(s);else host.appendChild(s);}
  s.textContent=t;s.style.background=bg;s.style.color=bg==='var(--env-red)'?'#fff':'#000';return s;
}
const lastTag=r=>!r?['Pas encore lancé','var(--sc-idle)']:r.status==='Success'?['✓ '+hm(r._s),'var(--env-green)']:r.status==='Failed'?['✗ '+hm(r._s),'var(--env-red)']:
  RUN_ACTIVE.includes(r.status)?[STATUS_TXT[r.status]||r.status,'var(--env-gold)']:[(STATUS_TXT[r.status]||r.status)+' '+hm(r._s),'var(--sc-idle)'];
// agent cron : « ⏰ Son programme », un bloc par cron (programme en clair, anneau jusqu'au prochain passage, dernier run)
// et « ↻ Passer maintenant » s'il est relançable, cron du Bureau incarné par un agent compris (Hank) ; ses crons ne reviennent pas dans « Relancer »
function programmeBlock(side,c){
  if(angelaIs(c))return; // 49-angela.js : son programme et ▶ Lancer sont dans son bloc
  const list=cronsOf(c);if(!list.length)return;
  const box=foldSection(side,'programme','⏰ Son programme',null); // replié par défaut : une section longue
  for(const x of list){
    const nx=cronNext(x.schedule,T,x.loc), pv=cronPrev(x.schedule,T,x.loc), last=lastRun(c,x);
    const frac=nx&&pv?(T-pv)/(nx-pv):0;
    const host=document.createElement('div');host.className='relaunch rl-cron rl-card';host.setAttribute('data-kronn-action-slot-host','');
    host.innerHTML=`<div class="rl-n">${esc(clean(x.name))}</div><div class="cronbox"><span class="ring">${freshRing(frac,28)}</span><div><b>${esc(cronText(x.schedule,T,x.loc))}</b><small>`+
      (nx!=null?'Prochain passage '+whenTxt(nx,T,1)+' ('+inTxt(nx-T)+')':'Pas de passage cette semaine')+(last?' · dernier à '+hhm(last._s)+' : '+esc((STATUS_TXT[last.status]||last.status).toLowerCase()):'')+'</small></div></div>';
    rlTag(host,nx!=null?inTxt(nx-T).replace(/^d/,'D'):'Pas cette semaine','var(--env-blue)');
    const w=ACTIONS.relaunch&&!TV&&RELAUNCH.find(r=>r.wf===x.wf);
    if(w)relaunchBtn(host,w,c,'↻ Passer maintenant','Rien à remplir : un passage en plus, tout de suite. Son programme ne change pas.');
    box.appendChild(host);
  }
}
function relaunchBlock(side,c){
  if(!ACTIONS.relaunch)return;
  if(!c.wf||!c.wf.length)return;
  const crons=cronsOf(c).map(x=>x.wf);
  const list=RELAUNCH.filter(w=>c.wf.includes(String(w.wf).slice(0,8))&&!crons.includes(w.wf)&&w.bureau!=='temps_ia');if(!list.length)return; // Angela : ▶ Lancer dans son bloc (49-angela.js)
  const box=foldSection(side,'relance','Relancer',list.length,true);
  for(const w of list){
    const host=document.createElement('div');host.className='relaunch rl-card';host.setAttribute('data-kronn-action-slot-host','');
    const last=lastRun(c,w);
    host.innerHTML=`<div class="rl-n">${esc(clean(w.name))}</div><div class="rl-s">${w.trigger==='cron'?'Cron':'Manuel'}${last?' · dernier run '+hm(last._s)+' : '+esc(STATUS_TXT[last.status]||last.status):' · pas encore lancé aujourd’hui'}</div>`;
    rlTag(host,...lastTag(last));
    relaunchBtn(host,w,c,'↻ Relancer','Lance tout de suite un nouveau run de ce workflow, en plus de ses passages prévus.');
    box.appendChild(host);
  }
}
// lancer un workflow d'agent qui demande une saisie (« ▶ Lancer… », #64) : liste launchable du dataset gates, un seul
// bloc kronn-action (bureau-launch). Un champ par variable dans la fiche (#67) ; le bouton copie la ligne déjà remplie
// « nom=valeur ; … », à coller telle quelle dans le champ Paramètres de la carte (relaunch.py revérifie chaque nom).
// Tout agent l'a, ceux ajoutés depuis une baie compris, sans republier la page.
// launchLine : valeurs saisies -> {line, errs:{nom:raison}, missing:[libellés]} ; le « ; » sépare les paramètres
// (relaunch.py) : refusé dans une valeur ; les retours à la ligne deviennent des espaces
function launchLine(vars,vals){
  const parts=[],errs={},missing=[];
  for(const v of vars){
    const x=String(vals[v.name]||'').replace(/\s*\n\s*/g,' ').trim();
    if(!x||x==='…'||x==='...'){if(v.required)missing.push(v.label||v.name);continue;}
    if(x.includes(';'))errs[v.name]='Le « ; » sépare les paramètres : remplace-le par une virgule.';
    else if(v.pattern){let ok=true;try{ok=new RegExp('^(?:'+v.pattern+')$').test(x);}catch(e){}if(!ok)errs[v.name]='Format attendu'+(v.placeholder?' : '+v.placeholder:'')+'.';}
    parts.push(v.name+'='+x);
  }
  return {line:parts.join(' ; '),errs,missing};
}
// créer un ticket (#77) : le modèle ticket (CFG.ticket.wf), un seul run à la fois, son dernier ticket créé (run.res, relevés)
const isTicketWf=wf=>!!(CFG.ticket&&CFG.ticket.wf&&String(wf||'').startsWith(CFG.ticket.wf));
// trois intentions en même temps au plus (concurrency_limit du modèle, une copie isolée par run, 2e étage) : la plus ancienne
const TICKET_MAX=3, ticketBusy=c=>{const l=c.runs.filter(r=>isTicketWf(r.wf)&&RUN_ACTIVE.includes(r.status)&&r._s<=T).sort((a,b)=>a._s-b._s);return l.length>=TICKET_MAX?l[0]:null;};
const lastTicket=c=>[...c.runs].reverse().find(r=>isTicketWf(r.wf)&&r.res&&r.res.key&&r._e&&r._e<=T)||null;
function ticketLast(box,c){
  const r=lastTicket(c);if(!r)return;
  const d=document.createElement('div');d.className='tk-last';
  const l=r.res.keys&&r.res.keys.length>1?r.res.keys:null; // une intention découpée : chaque ticket, son lien et son titre
  d.innerHTML=l?`<div class="tk-h">🎫 Derniers tickets créés (${l.length})</div>`+l.map(x=>`<div class="tk-t">${extA(JIRA_BROWSE+encodeURIComponent(x.key),'Ouvrir dans Jira',x.key+' ↗')} ${esc(x.title)}</div>`).join('')+
    `<small>créés à ${hm(r._e)}</small>`
    :`<div class="tk-h">🎫 Dernier ticket créé</div>${r.res.url?extA(r.res.url,'Ouvrir dans Jira',r.res.key+' ↗'):`<b>${esc(r.res.key)}</b>`}`+
    `<div class="tk-t">${esc(r.res.title)}</div><small>${esc(r.res.meta)}${r.res.meta?' · ':''}créé à ${hm(r._e)}</small>`;
  box.appendChild(d);
}
function runBlock(side,c){
  if(c===spAgent()&&supportOpenable())spFiche(side); // 48-support.js : l'agent Support investigue depuis la console (#62)
  if(!ACTIONS.relaunch||!c.wf||!c.wf.length)return;
  const sw=((CFG.support||{}).wf||'').slice(0,8); // son modèle demande un message et un projet : jamais un « Lancer » à remplir à la main
  const list=LAUNCHABLE.filter(w=>c.wf.includes(String(w.wf).slice(0,8))&&!(sw&&String(w.wf).slice(0,8)===sw));if(!list.length)return;
  const box=foldSection(side,'run','▶ Lancer',list.length,true);
  for(const w of list){
    const vars=(w.vars||[]).filter(v=>v&&v.name),vals={},tips={},fields={},tk=isTicketWf(w.wf),busy=tk&&ticketBusy(c);
    if(tk)ticketLast(box,c);
    const host=document.createElement('div');host.className='relaunch rl-form rl-card';host.setAttribute('data-kronn-action-slot-host','');
    host.innerHTML=`<div class="rl-n">${esc(clean(w.name))}</div><div class="rl-s">${esc(c.name)} se met au travail dès que le run démarre</div>`;
    const running=c.runs.some(r=>String(r.wf).startsWith(String(w.wf).slice(0,8))&&RUN_ACTIVE.includes(r.status)&&r._s<=T);
    const form=document.createElement('div');form.className='na-form rl-f';
    const b=document.createElement('button');b.textContent='▶ Lancer…';
    const why=document.createElement('div');why.className='note rl-why';
    const sync=()=>{const r=launchLine(vars,vals);
      for(const v of vars){tips[v.name].textContent=r.errs[v.name]||'';}
      b.disabled=!!(busy||r.missing.length||Object.keys(r.errs).length); // ticket : trois intentions à la fois au plus
      why.textContent=busy?c.name+' rédige déjà '+TICKET_MAX+' intentions (la plus ancienne depuis '+hm(busy._s)+').':r.missing.length?'À remplir : '+r.missing.join(', '):'';
      const n=r.missing.length;
      rlTag(host,...(busy||running?['En cours','var(--env-gold)']:n?[n+(n>1?' champs':' champ')+' à remplir','var(--env-gold)']:['Prêt','var(--env-green)']));return r;};
    for(const v of vars){
      const l=document.createElement('label');l.innerHTML=esc(v.label||v.name)+(v.required?' <b class="req">*</b>':'');
      let f;
      if(v.options){f=document.createElement('select');f.innerHTML=(v.required&&v.default?'':'<option value=""></option>')+v.options.map(o=>`<option value="${esc(o.value)}">${esc(o.label)}</option>`).join('');f.value=v.default||'';}
      else{f=document.createElement(v.multiline?'textarea':'input');if(!v.multiline)f.type='text';f.maxLength=4000;f.placeholder=v.placeholder||'';if(v.multiline)f.rows=2;}
      f.dataset.fid='run:'+w.wf+':'+v.name;vals[v.name]=f.value;fields[v.name]=f;
      f.oninput=f.onchange=()=>{vals[v.name]=f.value;sync();};
      const t=document.createElement('small');t.className='rl-err';t.setAttribute('aria-live','polite');tips[v.name]=t;
      l.append(f,t);form.appendChild(l);
    }
    b.setAttribute('data-kronn-action','bureau-launch');b.setAttribute('data-kronn-bindings',JSON.stringify({wf_id:w.wf}));
    const hint=document.createElement('div');
    b.onclick=()=>{hint.className='hint';codeHint(hint,sync().line,'Paramètres','rien à retoucher','Paramètres copiés ✓');};
    new MutationObserver(()=>{
      const v=b.getAttribute('data-kronn-action-state');
      if(v==='succeeded'){hint.innerHTML='<b style="color:var(--ok)">✓ Lancé.</b> '+esc(c.name)+' se met au travail d\'ici une minute.';
        if(tk)for(const x of vars){fields[x.name].value=x.options?x.default||'':'';vals[x.name]=fields[x.name].value;}} // ticket : formulaire vidé, pas de relance par erreur
      else if(v==='failed')hint.innerHTML='<b style="color:var(--err)">Refusé :</b> voir la carte.';
    }).observe(b,{attributes:true,attributeFilter:['data-kronn-action-state']});
    sync();host.append(form,b,why,hint);kronnModal(host,b,'Lancer '+clean(w.name),()=>({c,name:c.name+' : '+clean(w.name)}));box.appendChild(host);
  }
}
// carte « Sa musique » : la sandbox interdit tout son externe et les iframes, d'où un lien vers la page du morceau
// pochette : une image en data URI seulement (music.json vient du pack partagé ; même motif que COVER_OK de tools/assemble.py)
const COVER_OK=/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/;
function musicCard(side,c){
  const m=MUSIC[c.key];if(!m)return;
  // design compact : notre pochette à gauche ; à droite, le lecteur Suno compact posé par Kronn (data-kronn-embed,
  // Kronn avec les embeds hôte) par-dessus le bloc texte, qui reste visible sinon (lien vers Suno)
  const sec=foldSection(side,'music','♪ Son écoute',null); // pliée par défaut ; repliée en cours de lecture, la musique continue
  const d=document.createElement('div');d.className='music';
  // contrat Kronn : l'URL complète du lecteur ; Kronn ne l'affiche que si suno.com est dans ses sites autorisés
  const embed=m.suno_id?` data-kronn-embed="https://suno.com/embed/${encodeURIComponent(m.suno_id)}"`:'';
  d.innerHTML=`${typeof m.cover==='string'&&COVER_OK.test(m.cover)?`<img src="${m.cover}" alt="">`:''}<div class="mt${embed?' mt-embed':''}"${embed}><div class="mn">${esc(m.title)}</div><div class="mb">${esc(m.style||'')}${m.duration?' · '+esc(m.duration):''}</div>
    <a class="mplay" ${hrefOf(m.url)} target="_blank" rel="noopener">▶ Écouter sur Suno</a></div>`;
  sec.appendChild(d);
}
function payBlock(side,c){
  const p=payFor(c);if(!p)return;
  const box=foldSection(side,'paie','Fiche de paie · 7 jours',null); // replié par défaut : une section longue
  const fr=p.week.runs?Math.round(p.week.fail/p.week.runs*100):0;
  box.innerHTML=`<div class="paygrid"><div><b>${fmtTok(p.today.tok)}</b><span>jetons aujourd'hui</span></div><div><b>${fmtTok(p.week.tok)}</b><span>jetons 7 jours</span></div><div><b>${fmtUsd(usd(p.week.tok))||'0 $'}</b><span>coût estimé 7 j</span></div><div><b style="color:${fr>=30?'var(--err)':'inherit'}">${p.week.fail}/${p.week.runs}</b><span>échecs / runs (${fr} %)</span></div></div>
    <div class="payspark">${sparkDays(p.days)}<span class="note" style="margin:0">${p.week.tok?'':'Workflow sans IA : 0 token, '}${p.week.runs} runs sur 7 jours</span></div>`;
}
function renderPaie(side){
  const P7=PAYROLL&&chars.filter(c=>!c.person&&!c.visitor).map(payFor).filter(Boolean), tok7=P7?P7.reduce((s,p)=>s+p.week.tok,0):0;
  sceneBanner(side,{fig:icoFig('💰'),name:'Fiche de paie · 7 derniers jours',say:!PAYROLL?'Pas encore de données':(fmtUsd(usd(tok7))||'?')+' cette semaine',
    sub:PAYROLL?fmtTok(tok7)+' jetons · '+P7.reduce((s,p)=>s+p.week.fail,0)+' échecs sur '+P7.reduce((s,p)=>s+p.week.runs,0)+' runs':'',tag:['7 jours','meet']}); // 51-scene.js
  if(!PAYROLL){
    const e=document.createElement('div');
    e.className='empty';
    e.textContent="Pas encore de données (cron « Le Bureau · fiche de paie », toutes les heures).";
    side.appendChild(e);
    return;
  }
  const rows=chars.filter(c=>!c.person&&!c.visitor).map(c=>({c,p:payFor(c)})).filter(x=>x.p).sort((a,b)=>b.p.week.tok-a.p.week.tok||b.p.week.fail-a.p.week.fail);
  const T7=rows.reduce((s,x)=>s+x.p.week.tok,0), R7=rows.reduce((s,x)=>s+x.p.week.runs,0), F7=rows.reduce((s,x)=>s+x.p.week.fail,0), TD=rows.reduce((s,x)=>s+x.p.today.tok,0);
  const sum=document.createElement('div');
  sum.className='paygrid';
  sum.innerHTML=`<div><b>${fmtTok(TD)}</b><span>jetons aujourd'hui</span></div><div><b>${fmtTok(T7)}</b><span>jetons 7 jours</span></div><div><b>${fmtUsd(usd(T7))||'?'}</b><span>coût estimé 7 j</span></div><div><b>${F7}/${R7}</b><span>échecs / runs</span></div>`;
  side.appendChild(sum);
  const n=document.createElement('div');n.className='note';n.style.margin='6px 0 10px';
  n.textContent=PAYROLL.rate_usd_per_mtok?`Coût estimé à ${String(PAYROLL.rate_usd_per_mtok).replace('.',',')} $ par million de jetons : tarif moyen mesuré par Kronn sur tes discussions (${PAYROLL.rate_source}). Kronn ne mesure pas le coût des workflows eux-mêmes. Mis à jour à ${hm(ms(PAYROLL.generated_at))}.`:'Coût non estimable (aucun coût mesuré par Kronn).';
  side.appendChild(n);
  const ul=document.createElement('div');ul.className='roster';
  // par famille (32-familles.js) : un en-tête et son sous-total, puis ses agents, les plus chers d'abord
  const fo=x=>(AFAM_ORDER.indexOf(famKind(x.c))+4)%4;rows.sort((a,b)=>fo(a)-fo(b));
  for(const [i,{c,p}] of rows.entries()){
    if(famKind(c)&&(!i||fo(rows[i-1])!==fo(rows[i]))){
      const g=rows.filter(x=>fo(x)===fo(rows[i])).map(x=>x.p), tok=g.reduce((s,x)=>s+x.week.tok,0);
      ul.insertAdjacentHTML('beforeend',famHead(famKind(c),null,`${fmtTok(tok)} · ${tok?fmtUsd(usd(tok)):'0 $'} · ${g.reduce((s,x)=>s+x.week.fail,0)}/${g.reduce((s,x)=>s+x.week.runs,0)} échecs`));
    }
    const b=document.createElement('button');
    b.className='who fam-wf payrow';
    b.onclick=()=>select(c.key);
    b.appendChild(portrait(c,36));
    const t=document.createElement('div');t.className='t';const fr=p.week.runs?Math.round(p.week.fail/p.week.runs*100):0;
    t.innerHTML=`<div class="n">${esc(c.name)}</div><div class="r">${p.week.runs} runs · <span style="color:${fr>=30?'var(--err)':'inherit'}">${p.week.fail} échecs</span> · auj. ${fmtTok(p.today.tok)}</div>`;
    b.appendChild(t);
    const v=document.createElement('div');
    v.className='s payv';
    v.innerHTML=`<b>${fmtTok(p.week.tok)}</b><small>${p.week.tok?fmtUsd(usd(p.week.tok)):'0 $'}</small>${sparkDays(p.days)}`;
    b.appendChild(v);
    ul.appendChild(b);
    }
  side.appendChild(ul);
}
