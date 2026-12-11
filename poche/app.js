// Bureau de poche : l'appli du téléphone (GitHub Pages, poche/). Elle lit l'état du Bureau sur le sujet ntfy
// <topic>-etat, publié par workflows/poche.py, et dépose des commandes signées sur <topic>-rep, que le Mac va lire.
// Sujet et secret arrivent une fois par le lien d'appairage (#t=…&k=…, jamais envoyé au serveur) et restent sur le
// téléphone (localStorage). Les fonctions pures (canon, sign, readState, decor) sont testées par tests/poche.test.js.
'use strict';

// le texte signé : clés triées, sans espace, unicode tel quel (même rendu que canon() de workflows/_poche.py)
function canon(v){
  if(Array.isArray(v))return '['+v.map(canon).join(',')+']';
  if(v&&typeof v==='object')return '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canon(v[k])).join(',')+'}';
  return JSON.stringify(v);
}
async function sign(secret,cmd){
  const enc=new TextEncoder(), body={...cmd}; delete body.s;
  const key=await crypto.subtle.importKey('raw',enc.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['sign']);
  const mac=new Uint8Array(await crypto.subtle.sign('HMAC',key,enc.encode(canon(body))));
  return {...body,s:[...mac].map(b=>b.toString(16).padStart(2,'0')).join('')};
}
function nonce(){const a=new Uint8Array(12);crypto.getRandomValues(a);return btoa(String.fromCharCode(...a)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');}
// les messages ntfy (une ligne JSON chacun) -> le dernier état et le dernier catalogue, avec l'id du dernier message lu
function readState(text,prev){
  const out={etat:prev&&prev.etat||null,catalogue:prev&&prev.catalogue&&prev.catalogue.p===undefined?prev.catalogue:null,icone:prev&&prev.icone||null,invites:prev&&prev.invites||null,last:prev&&prev.last||'',...(prev&&prev.parts?{parts:prev.parts}:{})};
  for(const line of String(text||'').split('\n')){
    let m;try{m=JSON.parse(line);}catch(e){continue;}
    if(!m||m.event!=='message')continue;
    out.last=m.id||out.last;
    if(!['etat','catalogue','icone','invites'].includes(m.title))continue;
    try{const v=JSON.parse(m.message);if(!v||v.t!==m.title)continue;
      if(v.t==='catalogue'&&v.id){ // en morceaux (_poche.parts) : recollé quand tous sont là
        const bag=out.parts=out.parts&&out.parts.id===v.id?out.parts:{id:v.id,of:v.of,got:{}};
        bag.got[v.p]=v;
        if(Object.keys(bag.got).length<bag.of)continue;
        const all=Object.keys(bag.got).sort((a,b)=>a-b).map(k=>bag.got[k]);
        v.agents=[].concat(...all.map(x=>x.agents||[]));v.at=Math.max(...all.map(x=>+x.at||0));delete v.p;delete v.of;delete out.parts;
      }
      else if(v.t==='catalogue'&&v.p!==undefined)continue; // un morceau sans id : jamais pris pour le catalogue entier
      if(!out[m.title]||(+v.at||0)>=(+out[m.title].at||0))out[m.title]=v;}catch(e){}
  }
  return out;
}
// ce qu'affiche un agent : sa bulle et sa phrase
const DECOR={wait:{b:'✋',c:'w',t:'attend ta validation'},run:{b:'⚙',c:'r',t:'travaille'},fail:{b:'!',c:'f',t:'dernier run en échec'},idle:{b:'z',c:'z',t:'au repos'}};
function decor(st){return DECOR[st]||DECOR.idle;}
function ago(iso,now){
  const t=typeof iso==='number'?iso*1000:Date.parse(iso||'');if(!t)return '';
  const m=Math.max(0,Math.round(((now||Date.now())-t)/60000));
  return m<1?"à l'instant":m<60?`il y a ${m} min`:m<1440?`il y a ${Math.round(m/60)} h`:`il y a ${Math.round(m/1440)} j`;
}
// « nom=valeur ; … » attendu par relaunch.py : ni « ; » ni retour à la ligne dans une valeur
function params(vars,values){return (vars||[]).map(v=>`${v.name}=${String(values[v.name]||'').replace(/[;\n\r]+/g,' ').replace(/\s+/g,' ').trim()}`).join(' ; ');}

if(typeof module!=='undefined')module.exports={canon,sign,readState,decor,ago,params};

// ---------- l'appli ----------
if(typeof document!=='undefined')(function(){
const $=s=>document.querySelector(s), app=$('#app');
const store={get(k){try{return JSON.parse(localStorage.getItem('poche.'+k));}catch(e){return null;}},
  set(k,v){try{localStorage.setItem('poche.'+k,JSON.stringify(v));}catch(e){}}};
let fullRead=false, pair=store.get('pair'), data=store.get('data')||{}, view={tab:'bureau'}, sent=store.get('sent')||[], timer=null, busyFetch=false;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

// appairage : #t=<sujet>&k=<secret>[&n=<serveur ntfy>], puis l'ancre est effacée de l'adresse
function readHash(){
  const h=location.hash.slice(1);
  if(/^t=/.test(h)){
    const q=new URLSearchParams(h);
    if(q.get('t')&&q.get('k')){pair={t:q.get('t'),k:q.get('k'),n:(q.get('n')||'https://ntfy.sh').replace(/\/$/,'')};store.set('pair',pair);data={};store.set('data',data);}
    history.replaceState(null,'',location.pathname);
    return;
  }
  let m;
  if((m=h.match(/^gate-(.+)$/)))view={tab:'gates',gate:m[1]};
  else if((m=h.match(/^q-(.+)$/)))view={tab:'questions',q:m[1]};
  else if((m=h.match(/^a-(.+)$/)))view={tab:'bureau',agent:m[1]};
}
// icône de l'écran d'accueil : celle du Mac (enseigne de l'équipe et boss, tools/poche_icone.py), agrandie sans lissage,
// posée avant « Ajouter à l'écran d'accueil » ; sans elle, les icon-*.png du dépôt
let iconDone='';
function setIcon(){
  const png=data.icone&&data.icone.png;
  if(!png||png===iconDone||!/^[A-Za-z0-9+/=]+$/.test(png))return;
  iconDone=png;
  const img=new Image();
  img.onload=()=>{
    const url=n=>{const c=document.createElement('canvas');c.width=c.height=n;const x=c.getContext('2d');x.imageSmoothingEnabled=false;x.drawImage(img,0,0,n,n);return c.toDataURL('image/png');};
    const u180=url(180),u192=url(192),u512=url(512);
    document.querySelectorAll('link[rel="apple-touch-icon"],link[rel="icon"]').forEach(l=>{l.href=l.rel==='icon'?u192:u180;});
    try{
      const base=new URL('./',location.href).href;
      const m={name:'Bureau de poche',short_name:'Bureau',lang:'fr',start_url:base,scope:base,display:'standalone',background_color:'#151826',theme_color:'#151826',
        icons:[{src:u192,sizes:'192x192',type:'image/png'},{src:u512,sizes:'512x512',type:'image/png'}]};
      const l=document.querySelector('link[rel="manifest"]');
      if(l)l.href=URL.createObjectURL(new Blob([JSON.stringify(m)],{type:'application/manifest+json'}));
    }catch(e){}
  };
  img.src='data:image/png;base64,'+png;
}
async function refresh(){
  if(!pair||busyFetch||document.hidden)return;
  busyFetch=true;
  try{
    const r=await fetch(`${pair.n}/${encodeURIComponent(pair.t+'-etat')}/json?poll=1&since=${encodeURIComponent(fullRead?data.last||'all':'all')}`,{cache:'no-store'});fullRead=true; // à l'ouverture : tout ce que ntfy garde (12 h), pour recoller le catalogue
    if(!r.ok)throw new Error('ntfy '+r.status);
    data=readState(await r.text(),data);data.read=Date.now();data.err='';
    store.set('data',data);setIcon();
  }catch(e){data.err='Pas de réseau ou ntfy injoignable : dernier état connu.';}
  busyFetch=false;
  render();
}
async function send(c,a,what){
  const cmd=await sign(pair.k,{c,a,exp:Math.floor(Date.now()/1000)+900,n:nonce()});
  try{
    const r=await fetch(`${pair.n}/${encodeURIComponent(pair.t+'-rep')}`,{method:'POST',body:canon(cmd)});
    if(!r.ok)throw new Error();
  }catch(e){toast('Pas envoyé : vérifie le réseau.');return;}
  if(c!=='undo'){sent=[{n:cmd.n,c,run:a.run||a.choice||a.wf,what,at:Date.now()},...sent].slice(0,20);store.set('sent',sent);}
  toast(c==='undo'?'Annulation envoyée.':`${what} : envoyé. Le Mac le fait dans 30 s à 1 min.`,c==='undo'?null:cmd.n);
  render();
}
function toast(text,n){
  const t=$('#toast');t.hidden=false;
  t.innerHTML=`<span>${esc(text)}</span>`+(n?'<button type="button" id="undo">Annuler</button>':'');
  if(n)$('#undo').onclick=()=>{t.hidden=true;sent=sent.filter(s=>s.n!==n);store.set('sent',sent);send('undo',{n},'Annuler');};
  clearTimeout(toast.h);toast.h=setTimeout(()=>{t.hidden=true;},n?30000:4000);
}
// envoyé il y a moins de 3 min et pas encore vu partir dans l'état : « en cours » au lieu des boutons
function pending(id){return sent.some(s=>s.run===id&&Date.now()-s.at<180e3);}

// tête d'un agent : celle que la page dessine (tenue de son métier, planche fournie…), envoyée par le Mac avec le catalogue
// (i, tools/poche_tetes.py) ; sinon celle du dépôt (avatars/<sprite>.png, puis p_<sprite>, puis l'intérimaire)
// personnages des gates sans agent (_poche.GUESTS) : le facteur, le marchand de sable ; sinon le boss (le nom du workflow)
const GUEST_NAMES={facteur:'Le facteur',marchand:'Le marchand de sable'};
function avatar(a,cls){
  const k=String(a&&a.s||'temp'), ag=a&&(data.catalogue&&data.catalogue.agents||[]).find(x=>x.k===a.k);
  const i=ag?ag.i:a&&data.invites&&data.invites.x&&data.invites.x[a.k];
  if(typeof i==='string'&&/^[A-Za-z0-9+/=]+$/.test(i))return `<img class="av ${cls||''}" alt="" src="data:image/png;base64,${i}">`;
  return `<img class="av ${cls||''}" alt="" src="avatars/${esc(k)}.png" data-k="${esc(k)}" data-step="0">`;
}
document.addEventListener('error',e=>{
  const im=e.target;if(!(im instanceof HTMLImageElement)||!im.classList.contains('av'))return;
  if(im.dataset.step==='0'){im.dataset.step='1';im.src=`avatars/p_${im.dataset.k}.png`;}
  else if(im.dataset.step==='1'){im.dataset.step='2';im.src='avatars/temp.png';}
},true);

function agentsList(){
  const st=Object.fromEntries(((data.etat||{}).agents||[]).map(a=>[a.k,a]));
  return ((data.catalogue||{}).agents||[]).map(a=>({...a,...(st[a.k]||{st:'idle'})}));
}
function top(title){
  const e=data.etat, age=e&&e.at?Date.now()/1000-e.at:Infinity;
  const fresh=!e?'en attente du Mac…':age>2700?`⚠ dernier état ${ago(e.at)}`:`à jour ${ago(e.at)}`;
  return `<header class="top"><h1>${esc(title)}</h1><small class="${age>2700?'stale':''}">${esc(fresh)}</small></header>`
    +(data.err?`<p class="err">${esc(data.err)}</p>`:'');
}
function nav(){
  const e=data.etat||{}, g=(e.gates||[]).length, q=(e.qs||[]).length;
  const b=(id,ico,txt,n)=>`<button type="button" class="${view.tab===id?'on':''}" data-tab="${id}"><i>${ico}${n?`<em>${n}</em>`:''}</i>${txt}</button>`;
  return `<nav class="nav">${b('bureau','▦','Bureau')}${b('gates','✋','Gates',g)}${b('questions','?','Questions',q)}</nav>`;
}
function bureau(){
  const ags=agentsList(), e=data.etat||{}, g=(e.gates||[]).length, q=(e.qs||[]).length;
  const alert=g||q?`<button type="button" class="alert" data-tab="${g?'gates':'questions'}"><b>✋ ${g}</b> gate${g>1?'s':''} t'attend${g>1?'ent':''}${q?` · ${q} question${q>1?'s':''}`:''}</button>`:'';
  const quota=e.quota?'<p class="alert bad">🔥 Plus de jetons : les agents attendent.</p>':'';
  const seats=ags.map(a=>{const d=decor(a.st);return `<button type="button" class="seat ${a.st==='wait'?'hl':''}" data-agent="${esc(a.k)}">
    <span class="bub ${d.c}">${d.b}</span>${avatar(a)}<span class="dk"></span><span class="nm">${esc(a.n)}</span></button>`;}).join('');
  return top('Le Bureau')+quota+alert+`<div class="floor">${seats||'<p class="empty">Le Mac n\'a encore rien publié. Le cron « Le Bureau · poche » tourne-t-il ?</p>'}</div>`;
}
function agentView(k){
  const a=agentsList().find(x=>x.k===k);
  if(!a){view.agent=null;return bureau();}
  const d=decor(a.st), run=a.run;
  const cur=run?`<div class="lab">EN COURS</div><div class="wf"><div class="tx">${esc(run.n)}<small>depuis ${esc(ago(run.at))}</small></div>
    ${pending(run.id)?'<span class="bt gh">…</span>':`<button type="button" class="bt stop" data-stop="${esc(run.wf)}|${esc(run.id)}">■ STOP</button>`}</div>`:'';
  const wfs=(a.w||[]).map(w=>{
    const busy=pending(w.id);
    if(w.v==='trop')return `<div class="wf"><div class="tx">${esc(w.n)}<small>trop de champs pour l'appli : lance-le du Bureau</small></div></div>`;
    const fields=(w.v||[]).map(v=>{
      const id=`f-${w.id}-${v.name}`, lab=`<label for="${esc(id)}">${esc(v.label)}${v.req?' *':''}</label>`;
      if(v.options)return lab+`<select id="${esc(id)}" data-var="${esc(v.name)}">${v.options.map(o=>`<option value="${esc(o.v)}" ${o.v===v.default?'selected':''}>${esc(o.l)}</option>`).join('')}</select>`;
      return lab+(v.multi?`<textarea id="${esc(id)}" data-var="${esc(v.name)}" rows="3" placeholder="${esc(v.placeholder||'')}"></textarea>`
        :`<input id="${esc(id)}" data-var="${esc(v.name)}" placeholder="${esc(v.placeholder||'')}" ${v.req?'required':''}>`);
    }).join('');
    return `<form class="wf launch${fields?' has-f':''}" data-wf="${esc(w.id)}"><div class="tx">${esc(w.n)}<small>${w.v&&w.v.length?'demande une valeur':'sans paramètre'}</small>
      ${fields?`<div class="fields">${fields}</div>`:''}</div>${busy?'<span class="bt gh">…</span>':'<button class="bt" type="submit">▶ LANCER</button>'}</form>`;
  }).join('')||'<p class="hint">Rien à lancer d\'ici pour cet agent.</p>';
  return `<header class="top"><button type="button" class="back" data-back>← PLATEAU</button></header>
    <div class="hero">${avatar(a,'big')}<div><h2>${esc(a.n)}</h2><p>${esc(a.r)}</p><p class="st ${d.c}">${d.b} ${esc(d.t)}${a.last&&a.st!=='run'?` · fini ${esc(ago(a.last))}`:''}</p></div></div>
    ${cur}<div class="lab">SES WORKFLOWS</div>${wfs}`;
}
function gateCard(g){
  const ag=agentsList().find(a=>a.k===g.a)||(g.a?{k:g.a,s:g.a==='boss'?'temp':g.a,n:GUEST_NAMES[g.a]||g.n}:null), dot={vert:'🟢',orange:'🟠',rouge:'🔴'}[g.p]||'✋';
  const busy=pending(g.run)||((data.etat||{}).busy||[]).some(b=>b.run===g.run);
  const acts=busy?'<p class="hint">Décision envoyée, le Mac la traite…</p>':`<div class="acts">
      <button type="button" class="bt" data-gate="${esc(g.run)}|approve">✅ OUI</button>
      <button type="button" class="bt ch" data-change="${esc(g.run)}">✏️ CHANGER</button>
      <button type="button" class="bt rj" data-gate="${esc(g.run)}|reject">⛔ NON</button></div>
    <div class="change" id="ch-${esc(g.run)}" hidden><label for="m-${esc(g.run)}">Ce qu'il faut changer</label>
      <textarea id="m-${esc(g.run)}" rows="3"></textarea><button type="button" class="bt ch" data-gate="${esc(g.run)}|request_changes">Envoyer</button></div>`;
  return `<article class="gcard" id="gate-${esc(g.run)}">
    <div class="who">${ag?avatar(ag):''}<div class="say">${esc(ag?ag.n:g.n)}${g.p==='rouge'?' : à lire avant de décider.':' attend ta décision.'}</div></div>
    <div class="gate"><div class="ref"><span>${dot} ${esc(g.ref||g.n)}</span><span>${esc(ago(g.since))}</span></div>
      ${g.ver?`<div class="ver">${esc(g.ver)}</div>`:''}
      ${g.txt?`<div class="txt">${esc(g.txt)}</div>`:''}
      ${(g.ess||[]).length?`<div class="ess">${g.ess.map(x=>`<span>${esc(x)}</span>`).join('')}</div>`:''}
      <div class="src">${esc(g.n)}</div></div>${acts}</article>`;
}
function gates(){
  const gs=(data.etat||{}).gates||[];
  const first=view.gate?gs.filter(g=>g.run===view.gate).concat(gs.filter(g=>g.run!==view.gate)):gs;
  return top('Gates')+(first.map(gateCard).join('')||'<p class="empty">Aucune gate ne t\'attend. ☕</p>')
    +((data.etat||{}).cut?'<p class="hint">Il y en a d\'autres : la liste est coupée, regarde le Bureau.</p>':'');
}
function questions(){
  const qs=(data.etat||{}).qs||[];
  return top('Questions')+(qs.map(q=>`<article class="gcard" id="q-${esc(q.id)}"><div class="gate">
      <div class="ref"><span>❓ ${esc(q.t)}</span><span>${esc(ago(q.since))}</span></div><div class="ver">${esc(q.q)}</div></div>
      ${pending(q.id+'|')||sent.some(s=>String(s.run||'').startsWith(q.id+'|')&&Date.now()-s.at<180e3)?'<p class="hint">Réponse envoyée…</p>'
        :q.form?'<p class="hint">Une question à plusieurs réponses : réponds depuis le Bureau.</p>'
        :`<div class="opts">${q.o.map(o=>`<button type="button" class="bt" data-answer="${esc(q.id)}|${esc(o.id)}">${esc(o.l)}</button>`).join('')}</div>
          <div class="change"><label for="qt-${esc(q.id)}">Ou réponds en quelques mots</label><textarea id="qt-${esc(q.id)}" rows="2"></textarea>
          <button type="button" class="bt ch" data-answer-text="${esc(q.id)}">Envoyer</button></div>`}</article>`).join('')||'<p class="empty">Aucune question en attente.</p>');
}
function unpaired(){
  return `<header class="top"><h1>Bureau de poche</h1></header><div class="pairing">
    <p>Cette appli n'est pas encore reliée à ton Bureau.</p>
    <p>Sur ton Mac, lance <code>python3 tools/install.py</code> et réponds oui au Bureau de poche : il te donne un lien. Ouvre ce lien sur ton téléphone, ici, une seule fois.</p>
    <p class="hint">Le lien contient la clé qui signe tes décisions : ne le partage pas.</p></div>`;
}
function render(){
  if(!pair){app.innerHTML=unpaired();return;}
  const body=view.tab==='gates'?gates():view.tab==='questions'?questions():view.agent?agentView(view.agent):bureau();
  app.innerHTML=`<main class="scr">${body}</main>${nav()}`;
  const target=view.gate?document.getElementById('gate-'+view.gate):view.q?document.getElementById('q-'+view.q):null;
  if(target){target.scrollIntoView({block:'start'});view.gate=view.q=null;}
}
app.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  const d=b.dataset;
  if(d.tab){view={tab:d.tab};render();window.scrollTo(0,0);}
  else if(d.agent){view={tab:'bureau',agent:d.agent};render();window.scrollTo(0,0);}
  else if('back' in d){view={tab:'bureau'};render();}
  else if(d.change){const c=document.getElementById('ch-'+d.change);c.hidden=!c.hidden;if(!c.hidden)c.querySelector('textarea').focus();}
  else if(d.gate){
    const [run,dec]=d.gate.split('|'), m=dec==='request_changes'?document.getElementById('m-'+run).value.trim():'';
    if(dec==='request_changes'&&!m){toast('Écris ce qu\'il faut changer.');return;}
    const g=((data.etat||{}).gates||[]).find(x=>x.run===run)||{};
    send('gate',{run,d:dec,...(m?{m}:{})},({approve:'✅ Oui',reject:'⛔ Non',request_changes:'✏️ Changements'})[dec]+' · '+(g.ref||g.n||'gate'));
  }
  else if(d.answer)send('answer',{choice:d.answer},'💬 Réponse');
  else if(d.answerText){const t=document.getElementById('qt-'+d.answerText).value.trim();if(!t){toast('Écris ta réponse.');return;}send('answer',{choice:d.answerText+'|_text',text:t},'💬 Réponse');}
  else if(d.stop){const [wf,run]=d.stop.split('|');send('stop',{wf,run},'■ Arrêt');}
});
app.addEventListener('submit',e=>{
  const f=e.target.closest('form.launch');if(!f)return;
  e.preventDefault();
  const a=agentsList().find(x=>(x.w||[]).some(w=>w.id===f.dataset.wf)), w=a&&a.w.find(x=>x.id===f.dataset.wf);
  if(!w)return;
  const values={};f.querySelectorAll('[data-var]').forEach(el=>{values[el.dataset.var]=el.value;});
  const miss=(w.v||[]).filter(v=>v.req&&!String(values[v.name]||'').trim());
  if(miss.length){toast('À remplir : '+miss.map(v=>v.label).join(', '));return;}
  send('launch',{wf:w.id,params:(w.v||[]).length?params(w.v,values):''},'▶ '+w.n);
});
window.addEventListener('hashchange',()=>{readHash();render();refresh();});
document.addEventListener('visibilitychange',()=>{if(!document.hidden)refresh();});
readHash();setIcon();render();refresh();
timer=setInterval(refresh,15000);
})();
