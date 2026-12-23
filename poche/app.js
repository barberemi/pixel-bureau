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
// les messages ntfy (une ligne JSON chacun) -> le dernier de chaque sorte (état, catalogue recollé, icône, invités,
// journal), avec l'id du dernier message lu
function readState(text,prev){
  const out={etat:prev&&prev.etat||null,catalogue:prev&&prev.catalogue&&prev.catalogue.p===undefined?prev.catalogue:null,icone:prev&&prev.icone||null,invites:prev&&prev.invites||null,programme:prev&&prev.programme||null,journal:prev&&prev.journal||null,last:prev&&prev.last||'',...(prev&&prev.parts?{parts:prev.parts}:{})};
  for(const line of String(text||'').split('\n')){
    let m;try{m=JSON.parse(line);}catch(e){continue;}
    if(!m||m.event!=='message')continue;
    out.last=m.id||out.last;
    if(!['etat','catalogue','icone','invites','journal','programme'].includes(m.title))continue;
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
// ce qu'affiche un agent : son badge sur le plateau et sa phrase. Au travail : sa bulle de pensée, comme sur la page
// (41-bubbles.js) : le ticket ou la PR du run, sinon l'étape (x/of), sinon RUN
const DECOR={wait:{b:'!',t:'attend ta validation'},run:{b:'RUN',t:'au travail'},fail:{b:'KO',t:'dernier run en échec'},idle:{b:'',t:'au repos'}};
function decor(st){return DECOR[st]||DECOR.idle;}
function badge(a){
  const st=a&&a.st, r=a&&a.run||{};
  if(st==='run')return r.tk||(r.x&&r.of?`${r.x}/${r.of}`:'RUN');
  return decor(st).b;
}
function ago(iso,now){
  const t=typeof iso==='number'?iso*1000:Date.parse(iso||'');if(!t)return '';
  const m=Math.max(0,Math.round(((now||Date.now())-t)/60000));
  return m<1?"à l'instant":m<60?`il y a ${m} min`:m<1440?`il y a ${Math.round(m/60)} h`:`il y a ${Math.round(m/1440)} j`;
}
// « nom=valeur ; … » attendu par relaunch.py : ni « ; » ni retour à la ligne dans une valeur
function params(vars,values){return (vars||[]).map(v=>`${v.name}=${String(values[v.name]||'').replace(/[;\n\r]+/g,' ').replace(/\s+/g,' ').trim()}`).join(' ; ');}

// heure du journal (« 09:12 »), à l'heure du téléphone
function hm(iso){const t=Date.parse(iso||'');return t?new Date(t).toLocaleTimeString('fr-FR',{hour:'2-digit',minute:'2-digit'}):'';}
// un champ à peu d'options se choisit en pastilles, au-delà en liste
const CHIPS_MAX=6;
function asChips(v){return !!(v&&Array.isArray(v.options)&&v.options.length>0&&v.options.length<=CHIPS_MAX);}

// ---------- le programme des crons (_poche.programme) : minutes depuis b, minuit du jour de publication ----------
const LATE_MS=15*60e3; // un cron part parfois quelques minutes après l'heure : en retard seulement au-delà
const dayStart=t=>{const d=new Date(t);d.setHours(0,0,0,0);return d.getTime();};
const DAYS=['DIM.','LUN.','MAR.','MER.','JEU.','VEN.','SAM.'];
// « 14h30 », « 9h »
function hh(t){const d=new Date(t),m=d.getMinutes();return d.getHours()+'h'+(m?String(m).padStart(2,'0'):'');}
// « 14H30 » aujourd'hui, « DEM. 9H » demain, « LUN. 9H » ensuite
function whenTag(t,now){
  const n=Math.round((dayStart(t)-dayStart(now))/864e5);
  return (n<=0?'':n===1?'DEM. ':DAYS[new Date(t).getDay()]+' ')+hh(t).toUpperCase();
}
function inTxt(ms){const m=Math.max(1,Math.round(ms/60e3));return m<60?`dans ${m} min`:`dans ${Math.floor(m/60)} h${m%60?' '+String(m%60).padStart(2,'0'):''}`;}
// les crons d'un personnage (tous sans k) : leurs passages (ms), le suivant (next) et celui du jour qui n'est pas parti (late)
function crons(prog,started,now,k){
  return ((prog&&prog.c)||[]).filter(c=>!k||c.a===k).map(c=>{
    const at=(c.at||[]).map(m=>(prog.b+m*60)*1e3), past=at.filter(t=>t<=now), prev=past[past.length-1], ls=((started||{})[c.w]||0)*1e3;
    return {...c,at,next:at.find(t=>t>now)||null,late:started&&prev&&prev>=dayStart(now)&&now-prev>LATE_MS&&ls<prev-60e3?prev:null};
  });
}

// une version plus récente de l'appli Android (poche/apk.json, lu à l'ouverture) ? mine : celle de l'APK installé
function newer(apk,mine){return apk&&Number.isInteger(apk.code)&&mine>0&&apk.code>mine?{code:apk.code,nom:String(apk.nom||apk.code),quoi:String(apk.quoi||'')}:null;}
// le lien qui relie l'appli Android depuis Chrome : l'appairage d'ici, dans bureau://ouvrir?l=…, réservé à notre appli
function appLink(p){
  const l=new URLSearchParams({t:p.t,k:p.k,...(p.n&&p.n!=='https://ntfy.sh'?{n:p.n}:{})}).toString();
  return `intent://ouvrir?l=${encodeURIComponent(l)}#Intent;scheme=bureau;package=io.github.barberemi.bureau;end`;
}

if(typeof module!=='undefined')module.exports={newer,appLink,canon,sign,readState,decor,badge,ago,params,hm,asChips,crons,whenTag,inTxt,hh};

// ---------- l'appli ----------
if(typeof document!=='undefined')(function(){
const $=s=>document.querySelector(s), app=$('#app');
const store={get(k){try{return JSON.parse(localStorage.getItem('poche.'+k));}catch(e){return null;}},
  set(k,v){try{localStorage.setItem('poche.'+k,JSON.stringify(v));}catch(e){}}};
let fullRead=false, pair=store.get('pair'), data=store.get('data')||{}, view={tab:'accueil'}, sent=store.get('sent')||[], timer=null, busyFetch=false, drawn='', sheetUp=null;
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
  else if((m=h.match(/^q-(.+)$/)))view={tab:'gates',q:m[1]};
  else if((m=h.match(/^a-(.+)$/)))view={tab:'lancer',agent:m[1]};
  else if(h==='journal')view={tab:'journal'};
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
// l'appli Android (android/) offre window.BureauAndroid. Elle envoie elle-même : ntfy.sh refuse les envois des pages web
// depuis le 2026-12-16 (403 dès qu'il y a un en-tête Origin). Ailleurs, fetch : un serveur ntfy à soi les accepte.
const NATIVE=window.BureauAndroid||null, waits={};
window.bureauReponse=(id,code)=>{const w=waits[id];delete waits[id];if(w)w(code);};
function post(url,body){
  if(!NATIVE)return fetch(url,{method:'POST',body});
  const id=nonce();
  return new Promise((ok,ko)=>{
    const late=setTimeout(()=>window.bureauReponse(id,0),25000);
    waits[id]=code=>{clearTimeout(late);if(code)ok({ok:code>=200&&code<300,status:code});else ko(new Error('réseau'));};
    NATIVE.envoyer(id,url,body);
  });
}
// « Mettre à jour » : la version publiée, relue au plus toutes les heures ; bureauMaj : ce qu'en dit Android
const DROID=/Android/.test(navigator.userAgent);
let apk=null, apkUrl='', apkAt=0, apkTxt='';
async function checkApk(){
  if(!DROID||Date.now()-apkAt<36e5)return;
  apkAt=Date.now();
  try{const r=await fetch('apk.json',{cache:'no-store'});if(r.ok){const j=await r.json();if(NATIVE)apk=newer(j,NATIVE.version());else if(/^https:\/\/github\.com\//.test(j.url))apkUrl=j.url;}}catch(e){apkAt=0;}
  render();
}
window.bureauMaj=t=>{apkTxt=String(t);render();};
window.bureauRetour=()=>{ // la touche retour d'Android : ferme la feuille, sinon revient à l'accueil ; false : rien à fermer
  if(view.sheet){view.sheet=null;render();return true;}
  if(pair&&view.tab!=='accueil'){go({tab:'accueil'});return true;}
  return false;
};
function appBox(){
  if(apk)return `<div class="box maj"><b>NOUVELLE VERSION ${esc(apk.nom)}</b><span>${esc(apkTxt||apk.quoi)}</span><button type="button" class="bt" data-maj="${apk.code}">METTRE À JOUR</button></div>`;
  if(NATIVE||!pair||!apkUrl||pair.n!=='https://ntfy.sh'||store.get('noapp'))return '';
  return `<div class="box maj"><b>L'APPLI ANDROID</b><span>D'ici, ntfy.sh refuse tes envois. L'appli, elle, peut lancer et décider : installe-la, puis relie-la.</span>
    <div class="opts"><a class="bt" href="${esc(apkUrl)}">INSTALLER</a><a class="bt" href="${esc(appLink(pair))}">RELIER</a><button type="button" class="bt gh" data-noapp>PLUS TARD</button></div></div>`;
}
async function send(c,a,what){
  let cmd,code=0;
  try{
    cmd=await sign(pair.k,{c,a,exp:Math.floor(Date.now()/1000)+900,n:nonce()});
    const r=await post(`${pair.n}/${encodeURIComponent(pair.t+'-rep')}`,canon(cmd));
    code=r.status;
    if(!r.ok)throw new Error();
  }catch(e){ // la cause est dite : signature impossible, refus de ntfy (429 : trop de messages), réseau ; dans un navigateur, le
    // refus des pages web par ntfy.sh (403 sans en-tête CORS) se présente comme une panne de réseau
    toast(!cmd?'Pas envoyé : ce navigateur ne peut pas signer la demande.':code===429?'Pas envoyé : trop de messages, ntfy refuse pour le moment. Réessaie plus tard.'
      :code?`Pas envoyé : ntfy a répondu ${code}.`:!NATIVE&&pair.n==='https://ntfy.sh'&&navigator.onLine!==false?`Pas envoyé : ntfy.sh refuse les envois depuis une page web. ${DROID?"Passe par l'appli Android":'Décide depuis le Bureau'}.`:'Pas envoyé : vérifie le réseau.');
    drawn='';render();return;} // redessiné : le curseur « glisser pour oui » se libère
  if(c!=='undo'){sent=[{n:cmd.n,c,run:a.run||a.choice||a.wf,what,at:Date.now()},...sent].slice(0,20);store.set('sent',sent);}
  toast(c==='undo'?'Annulation envoyée.':`${what} : envoyé. Le Mac le fait dans 30 s à 1 min.`,c==='undo'?null:cmd.n);
  render();
}
// avec « Annuler » : le compte à rebours des 30 s avant que le Mac n'exécute
function toast(text,n){
  const t=$('#toast');t.hidden=false;
  t.innerHTML=`<span>${esc(text)}</span>`+(n?'<small id="tc">30 S</small><button type="button" id="undo">ANNULER</button>':'');
  if(n)$('#undo').onclick=()=>{t.hidden=true;sent=sent.filter(s=>s.n!==n);store.set('sent',sent);send('undo',{n},'Annuler');};
  clearTimeout(toast.h);clearInterval(toast.c);
  const end=Date.now()+(n?30000:6000);
  toast.h=setTimeout(()=>{t.hidden=true;clearInterval(toast.c);},end-Date.now());
  if(n)toast.c=setInterval(()=>{const c=$('#tc');if(c)c.textContent=Math.max(0,Math.ceil((end-Date.now())/1000))+' S';},1000);
}
// envoyé il y a moins de 3 min et pas encore vu partir dans l'état : « en cours » au lieu des boutons
function pending(id){return sent.some(s=>s.run===id&&Date.now()-s.at<180e3);}

// tête d'un agent : celle que la page dessine (tenue de son métier, planche fournie…), envoyée par le Mac avec le catalogue
// (i, tools/poche_tetes.py) ; sinon celle du dépôt (avatars/<sprite>.png, puis p_<sprite>, puis l'intérimaire)
// personnages des gates sans agent (_poche.GUESTS) : le facteur, le marchand de sable ; sinon le boss (toi)
const GUEST_NAMES={facteur:'Le facteur',marchand:'Le marchand de sable',boss:'Toi'};
function avatar(a,cls){
  const k=String(a&&a.s||'temp'), ag=a&&(data.catalogue&&data.catalogue.agents||[]).find(x=>x.k===a.k);
  const i=ag?ag.i:a&&data.invites&&data.invites.x&&data.invites.x[a.k];
  if(typeof i==='string'&&/^[A-Za-z0-9+/=]+$/.test(i))return `<img class="av ${cls||''}" alt="" src="data:image/png;base64,${i}">`;
  return `<img class="av ${cls||''}" alt="" src="avatars/${esc(k)}.png" data-k="${esc(k)}" data-step="0">`;
}
// tête d'après une clé : un agent du catalogue, sinon un invité (facteur, marchand, boss)
function headOf(k){
  const ag=(data.catalogue&&data.catalogue.agents||[]).find(x=>x.k===k);
  return avatar(ag||{k,s:k==='boss'?'temp':k});
}
// nom d'un workflow sans le préfixe « Le Bureau · » : la place manque sur un téléphone
const shortN=s=>String(s||'').replace(/^Le Bureau · /,'');
function nameOf(k){const ag=(data.catalogue&&data.catalogue.agents||[]).find(x=>x.k===k);return ag?ag.n:GUEST_NAMES[k]||k;}
document.addEventListener('error',e=>{
  const im=e.target;if(!(im instanceof HTMLImageElement)||!im.classList.contains('av'))return;
  if(im.dataset.step==='0'){im.dataset.step='1';im.src=`avatars/p_${im.dataset.k}.png`;}
  else if(im.dataset.step==='1'){im.dataset.step='2';im.src='avatars/temp.png';}
},true);

function agentsList(){
  const st=Object.fromEntries(((data.etat||{}).agents||[]).map(a=>[a.k,a]));
  return ((data.catalogue||{}).agents||[]).map(a=>({...a,...(st[a.k]||{st:'idle'})}));
}
function fresh(){
  const e=data.etat, age=e&&e.at?Date.now()/1000-e.at:Infinity;
  return {stale:age>2700,txt:!e?'en attente du Mac…':age>2700?`Mac muet ${ago(e.at)}`:`Mac à jour · ${ago(e.at)}`};
}
function top(title,right,back){
  const f=fresh();
  return `<header class="top">${back?'<button type="button" class="back" data-tab="accueil" aria-label="Retour à l\'accueil">‹ ACCUEIL</button>':''}<h1>${esc(title)}</h1><small>${esc(right||'')}</small></header>`
    +(f.stale?`<p class="err">⚠ ${esc(f.txt)} : le cron « Le Bureau · poche » tourne-t-il ?</p>`:'')
    +(data.err?`<p class="err">${esc(data.err)}</p>`:'');
}
const ICONS={
  accueil:'M5 1h1v1h1v1h1v1h1v1h1v1H9v4H6V7H5v3H2V6H1V5h1V4h1V3h1V2h1z',
  gates:'M1 2h9v7H1zm1 1v1h1v1h1v1h3V5h1V4h1V3zm0 3v2h7V6H8v1H3V6z',
  lancer:'M3 1h2v1h1v1h1v1h1v1h1v1H8v1H7v1H6v1H5v1H3z',
  journal:'M2 1h7v9H2zm1 1v7h5V2zm1 1h3v1H4zm0 2h3v1H4zm0 2h2v1H4z'
};
function nav(){
  const e=data.etat||{}, n=(e.gates||[]).length+(e.qs||[]).length;
  const b=(id,txt,k)=>`<button type="button" class="${view.tab===id?'on':''}" data-tab="${id}" ${view.tab===id?'aria-current="page"':''}>
    <svg viewBox="0 0 11 11" aria-hidden="true" shape-rendering="crispEdges"><path fill="currentColor" d="${ICONS[id]}"/></svg>${txt}${k?`<em>${k}</em>`:''}</button>`;
  return `<nav class="nav">${b('accueil','ACCUEIL')}${b('gates','GATES',n)}${b('lancer','LANCER')}${b('journal','JOURNAL')}</nav>`;
}
const HEX=/^#[0-9a-fA-F]{6}$/;
function signBar(){
  const e=(data.icone&&data.icone.e)||{}, f=fresh();
  const vars=[HEX.test(e.bg||'')&&`--sign:${e.bg}`,HEX.test(e.accent||'')&&`--accent:${e.accent}`].filter(Boolean).join(';');
  return `<header class="sign" ${vars?`style="${vars}"`:''}>${headOf('boss')}<div class="nm"><small>${esc(e.text||'LE BUREAU')}</small><b>PIXEL</b></div>
    <span class="pill ${f.stale?'stale':''}"><i></i>${esc(f.txt)}</span></header>`;
}
function balrog(){return (data.etat||{}).quota?`<div class="alert"><svg width="30" height="30" viewBox="0 0 10 10" aria-hidden="true" shape-rendering="crispEdges"><path fill="#ff5d5d" d="M4 0h2v1h1v2h1v2h1v3H8v1H7v1H3V9H2V8H1V5h1V3h1V1h1z"/><path fill="#ffd166" d="M4 4h2v1h1v3H3V5h1z"/></svg>
  <div><b>LE BALROG EST LÀ</b>Plus de jetons : les agents attendent.</div></div>`:'';}
const LIGHT_TAG={vert:['vert','SIMPLE'],orange:['','À VALIDER'],rouge:['rouge','À LIRE']};
// une ligne du journal ; en échec, elle s'ouvre d'un appui (fold : dans le journal) : l'étape, Relancer, la fiche
function evLine(e,fold){
  const id=e.h+'|'+e.a, ko=e.s==='ko', on=fold&&ko&&view.ev===id;
  const sub=ko?`échec${e.e?` à l'étape ${e.e}`:''}`:e.s==='stop'?'arrêté':'';
  const row=`<time>${esc(hm(e.h))}</time>${headOf(e.a)}<span>${esc(e.a==='boss'?'Toi':nameOf(e.a))} : ${esc(shortN(e.n))}${sub&&!on?`<small>${esc(sub)}</small>`:''}</span><i class="${esc(e.s)}" title="${esc(EV_TXT[e.s]||'')}"></i>`;
  if(!fold||!ko)return `<div class="ev">${row}</div>`;
  const head=`<button type="button" class="ev" data-ev="${esc(id)}" aria-expanded="${on}">${row}</button>`;
  if(!on)return head;
  const ag=agentsList().find(x=>x.k===e.a), w=ag&&(ag.w||[]).find(x=>e.w&&String(x.id).startsWith(e.w));
  const again=!w?'':pending(w.id)?'<span class="bt gh">…</span>':ag.run&&ag.run.wf===w.id?'<span class="bt gh">OCCUPÉ</span>':`<button type="button" class="bt" data-again="${esc(w.id)}">RELANCER</button>`;
  return `<div class="evko">${head}<p>${esc(sub.charAt(0).toUpperCase()+sub.slice(1))}${e.m?`, après ${e.m} min`:''}.</p>${ag?`<div class="opts">${again}<button type="button" class="bt gh" data-sel="${esc(e.a)}">VOIR ${esc(ag.n.toUpperCase())}</button></div>`:''}</div>`;
}
const program=k=>crons(data.programme,(data.etat||{}).cr,Date.now(),k);
// ce qui part encore aujourd'hui, le plus lointain en haut : la suite de la frise, qui descend vers le passé
function todayNext(){
  const now=Date.now(), end=dayStart(now)+864e5;
  return [].concat(...program().map(c=>c.at.filter(t=>t>now&&t<end).map(t=>({t,a:c.a,n:c.n})))).sort((a,b)=>b.t-a.t);
}
function nextLine(p,soon){
  return `<div class="ev next"><time>${esc(hm(new Date(p.t).toISOString()))}</time>${headOf(p.a)}<span>${esc(nameOf(p.a))} : ${esc(shortN(p.n))}${soon?`<small class="px">${esc(inTxt(p.t-Date.now()))}</small>`:''}</span>${CLOCK}</div>`;
}
const CLOCK='<svg class="clk" viewBox="0 0 9 9" aria-hidden="true" shape-rendering="crispEdges"><path fill="currentColor" d="M3 0h3v1h2v2h1v3H8v2H6v1H3V8H1V6H0V3h1V1h2zM3 1v1H2v1H1v3h1v1h1v1h3V7h1V6h1V3H7V2H6V1zM4 2h1v2h2v1H4z"/></svg>';
// l'étiquette sous un agent au repos : son prochain passage, ou « retard » ; rien quand il travaille ou t'attend
function cronTag(a){
  if(a.st==='run'||a.st==='wait')return '';
  const cs=program(a.k), next=cs.map(c=>c.next).filter(Boolean).sort((x,y)=>x-y)[0];
  if(cs.some(c=>c.late))return '<span class="cr late">RETARD</span>';
  if(!next)return '';
  const t=whenTag(next,Date.now());
  return `<span class="cr">${t.length<6?CLOCK:''}${esc(t)}</span>`;
}
// à droite de « Le plateau » : le passage manqué, sinon le prochain du jour
function plateauNote(ags){
  const idle=ags.filter(a=>a.st!=='run'&&a.st!=='wait'), end=dayStart(Date.now())+864e5;
  const all=[].concat(...idle.map(a=>program(a.k).map(c=>({...c,who:a.n}))));
  const late=all.filter(c=>c.late).sort((x,y)=>y.late-x.late)[0], nx=all.filter(c=>c.next&&c.next<end).sort((x,y)=>x.next-y.next)[0];
  return late?`<small class="late">${esc(late.who)} devait partir à ${esc(hh(late.late))}</small>`
    :nx?`<small>${esc(nx.who)} repart ${esc(inTxt(nx.next-Date.now()))}</small>`
    :`<small>${ags.length} agent${ags.length>1?'s':''} · ${ags.filter(a=>a.st==='run').length} au travail</small>`;
}
// la fiche d'un agent cron : ses jours, et les heures du jour (sinon du prochain jour) teintées par ce que chacune a donné
function programBox(a){
  const now=Date.now(), today=dayStart(now), evs=(data.journal||{}).ev||[];
  return program(a.k).map(c=>{
    const day=c.at.some(t=>dayStart(t)===today)?today:c.next?dayStart(c.next):null;
    if(day===null)return '';
    const list=c.at.filter(t=>dayStart(t)===day), dow=new Date(day).getDay()||7;
    const days='LMMJVSD'.split('').map((l,i)=>`<i class="${i+1===dow?'now':String(c.d||'').includes(i+1)?'on':''}">${l}</i>`).join('');
    const hours=list.map((t,i)=>{
      const e=evs.find(x=>x.w===c.w&&Date.parse(x.h)>=t-60e3&&Date.parse(x.h)<(list[i+1]||Infinity)-60e3);
      return `<i class="${t===c.next?'nx':t===c.late?'late':t<now&&e?esc(e.s):''}">${esc(hh(t).toUpperCase())}</i>`;}).join('');
    const txt=day===today?"aujourd'hui":new Date(day).toLocaleDateString('fr-FR',{weekday:'long'});
    return `<div class="lab">SON PROGRAMME <small>${esc(txt)}</small></div><div class="box prog"><b>${esc(shortN(c.n))}</b><div class="days">${days}</div><div class="hours">${hours}</div></div>`;
  }).join('');
}
function events(list,fold){
  return `<div class="line">${list.map(e=>evLine(e,fold)).join('')}</div>`;
}
const EV_TXT={ok:'réussi',ko:'en échec',run:'en cours',wait:'attend ta validation',stop:'arrêté',me:'ta décision'};

function accueil(){
  const ags=agentsList(), e=data.etat||{}, gs=e.gates||[], qs=e.qs||[], j=data.journal, n=j&&j.n||{};
  const tiles=`<div class="tiles">
    <button type="button" class="tile me" data-tab="gates"><b>${gs.length+qs.length}</b><small>à toi de jouer</small></button>
    <div class="tile"><b>${j?n.runs:'–'}</b><small>runs du jour</small></div>
    <div class="tile ${n.ko?'ko':''}"><b>${j?n.ko:'–'}</b><small>en échec</small></div></div>`;
  const minis=gs.map(g=>{const [c,t]=LIGHT_TAG[g.p]||['','À VALIDER'];
    return `<button type="button" class="mini" data-goto="gate-${esc(g.run)}"><span class="hd">${headOf(g.a)}<span><b>${esc(nameOf(g.a).toUpperCase())}</b><small>${esc(g.ref||shortN(g.n))}</small></span><span class="tag ${c}">${t}</span></span>
      <p>${esc(g.ver||shortN(g.n))}</p></button>`;}).concat(qs.map(q=>`<button type="button" class="mini" data-goto="q-${esc(q.id)}"><span class="hd"><span><b>QUESTION</b><small>${esc(q.t)}</small></span><span class="tag q">?</span></span><p>${esc(q.q)}</p></button>`)).join('');
  const seats=ags.map((a,i)=>{
    const b=badge(a);
    return `<button type="button" class="seat ${esc(a.st)}" data-sel="${esc(a.k)}" aria-haspopup="dialog">${b?`<span class="bdg ${esc(a.st)}">${esc(b)}</span>`:''}${avatar(a)}<span class="dk"></span><span class="nm">${esc(a.n)}</span>${cronTag(a)}</button>`;
  }).join('');
  const live=(j&&j.ev||[]).slice(0,3);
  return signBar()+appBox()+balrog()+tiles
    +(minis?`<div class="lab">À TOI DE JOUER <small>${gs.length+qs.length} en attente</small></div><div class="rail">${minis}</div>`:'')
    +`<div class="lab">LE PLATEAU ${plateauNote(ags)}</div>`
    +`<div class="floor">${seats||'<p class="empty">Le Mac n\'a encore rien publié. Le cron « Le Bureau · poche » tourne-t-il ?</p>'}</div>`
    +(live.length?`<div class="lab">EN DIRECT <small><button type="button" class="back" data-tab="journal">tout voir ›</button></small></div>${events(live)}`:'');
}
function gateCard(g){
  const [c,t]=LIGHT_TAG[g.p]||['','À VALIDER'];
  const say={vert:'C\'est simple, tu valides ?',orange:'Jette un œil avant de valider.',rouge:'À lire avant de décider.'}[g.p]||'J\'attends ta décision.';
  const busy=pending(g.run)||((data.etat||{}).busy||[]).some(b=>b.run===g.run);
  const acts=busy?'<p class="hint">Décision envoyée, le Mac la traite…</p>':`
    <div class="slide"><span>GLISSE POUR DIRE OUI &gt;&gt;&gt;</span><input type="range" min="0" max="100" value="0" step="1" data-swipe="${esc(g.run)}" aria-label="Glisse jusqu'au bout pour dire oui"></div>
    <div class="acts"><button type="button" class="bt rj" data-gate="${esc(g.run)}|reject">NON</button><button type="button" class="bt ch" data-change="${esc(g.run)}">MODIFIER</button></div>
    <div class="change" id="ch-${esc(g.run)}" hidden><label for="m-${esc(g.run)}">Ce qu'il faut changer</label>
      <textarea id="m-${esc(g.run)}" rows="3"></textarea><button type="button" class="bt ch" data-gate="${esc(g.run)}|request_changes">ENVOYER</button></div>`;
  return `<article class="gcard" id="gate-${esc(g.run)}">
    <div class="stage">${headOf(g.a)}<span class="who">${esc(nameOf(g.a).toUpperCase())}</span><div class="say">${esc(say)}</div></div>
    <div class="gate"><span class="tag stamp ${c}">${t}</span><div class="ref"><span>${esc(g.ref||shortN(g.n))}</span><span>${esc(ago(g.since))}</span></div>
      ${g.ver?`<h2>${esc(g.ver)}</h2>`:''}
      ${g.txt?`<div class="txt">${esc(g.txt)}</div>`:''}
      ${(g.ess||[]).length?`<div class="ess">${g.ess.map(x=>`<span>${esc(x)}</span>`).join('')}</div>`:''}
      ${g.ref?`<div class="src">${esc(shortN(g.n))}</div>`:''}</div>${acts}</article>`;
}
function questionCard(q){
  return `<article class="gcard" id="q-${esc(q.id)}"><div class="gate"><span class="tag stamp q">QUESTION</span>
      <div class="ref"><span>${esc(q.t)}</span><span>${esc(ago(q.since))}</span></div><h2>${esc(q.q)}</h2></div>
      ${pending(q.id+'|')||sent.some(s=>String(s.run||'').startsWith(q.id+'|')&&Date.now()-s.at<180e3)?'<p class="hint">Réponse envoyée…</p>'
        :q.form?'<p class="hint">Une question à plusieurs réponses : réponds depuis le Bureau.</p>'
        :`<div class="opts">${q.o.map(o=>`<button type="button" class="bt" data-answer="${esc(q.id)}|${esc(o.id)}">${esc(o.l)}</button>`).join('')}</div>
          <div class="change"><label for="qt-${esc(q.id)}">Ou réponds en quelques mots</label><textarea id="qt-${esc(q.id)}" rows="2"></textarea>
          <button type="button" class="bt ch" data-answer-text="${esc(q.id)}">ENVOYER</button></div>`}</article>`;
}
function gates(){
  const e=data.etat||{}, gs=e.gates||[], qs=e.qs||[];
  const first=view.gate?gs.filter(g=>g.run===view.gate).concat(gs.filter(g=>g.run!==view.gate)):gs;
  return top('GATES',`${gs.length+qs.length} en attente`,true)+balrog()
    +(first.map(gateCard).join('')||(qs.length?'':'<p class="empty">Aucune gate ne t\'attend.</p>'))
    +(e.cut?'<p class="hint">Il y en a d\'autres : la liste est coupée, regarde le Bureau.</p>':'')
    +(qs.length?`<div class="lab">QUESTIONS</div>${qs.map(questionCard).join('')}`:'');
}
function lancer(){
  const ags=agentsList();
  return top('LANCER','choisis un agent')+(ags.map(a=>{const d=decor(a.st);
    return `<button type="button" class="box who-row" data-agent="${esc(a.k)}">${avatar(a)}<span><b>${esc(a.n.toUpperCase())}</b><small>${esc(a.r||'')}</small></span>
      <span class="st ${esc(a.st)}">${esc(a.st==='idle'?(a.w||[]).length+' WF':badge(a)||d.b)}</span></button>`;}).join('')||'<p class="empty">Le catalogue n\'est pas encore arrivé.</p>');
}
function field(w,v,last){
  const id=`f-${w.id}-${v.name}`, val=last[v.name]!=null?last[v.name]:v.default||'';
  if(asChips(v))return `<div class="fl" id="${esc(id)}-l">${esc(v.label)}${v.req?' *':''}</div><div class="chips" role="radiogroup" aria-labelledby="${esc(id)}-l">${v.options.map((o,i)=>
    `<label><input type="radio" name="${esc(id)}" data-var="${esc(v.name)}" value="${esc(o.v)}" ${o.v===val||(!val&&i===0&&v.req)?'checked':''}><span>${esc(o.l)}</span></label>`).join('')}</div>`;
  const lab=`<label for="${esc(id)}">${esc(v.label)}${v.req?' *':''}</label>`;
  if(v.options)return lab+`<select id="${esc(id)}" data-var="${esc(v.name)}">${v.options.map(o=>`<option value="${esc(o.v)}" ${o.v===val?'selected':''}>${esc(o.l)}</option>`).join('')}</select>`;
  return lab+(v.multi?`<textarea id="${esc(id)}" data-var="${esc(v.name)}" rows="3" placeholder="${esc(v.placeholder||'')}">${esc(val)}</textarea>`
    :`<input id="${esc(id)}" data-var="${esc(v.name)}" value="${esc(val)}" placeholder="${esc(v.placeholder||'')}" ${v.req?'required':''}>`);
}
// ce que dit l'agent dans sa bulle, d'après son état (comme la bulle de pensée de la page)
// « depuis 1 h », « depuis 12 min », « à l'instant »
function since(iso){const t=ago(iso);return t.startsWith('il y a ')?'depuis '+t.slice(7):t;}
function say(a){
  const r=a.run||{};
  if(a.st==='run')return `Je travaille sur ${r.tk||shortN(r.n)||'un run'}${r.x&&r.of?` : étape ${r.x} sur ${r.of}${r.sn?`, ${r.sn.charAt(0).toLowerCase()+r.sn.slice(1)}`:''}`:''}.`;
  if(a.st==='wait')return 'Une gate t\'attend : je ne bouge plus sans toi.';
  const cs=program(a.k), late=cs.map(c=>c.late).find(Boolean), next=cs.map(c=>c.next).filter(Boolean).sort((x,y)=>x-y)[0];
  if(late)return `Je devais partir à ${hh(late)}, et je ne suis pas parti. Lance-moi si tu en as besoin.`;
  if(a.st==='fail')return 'Mon dernier run du jour a échoué. Relance-moi quand tu veux.';
  if(next){const n=Math.round((dayStart(next)-dayStart(Date.now()))/864e5);return `Au repos. Je repars tout seul ${n<1?'':n===1?'demain ':new Date(next).toLocaleDateString('fr-FR',{weekday:'long'})+' '}à ${hh(next)}.`;}
  return (a.w||[]).length?'Au repos. Dis-moi quoi lancer.':'Je me lance depuis le Bureau, pas d\'ici.';
}
// le corps d'un agent : sa tête, sa bulle, son run en cours, ce qu'il sait faire, sa journée ; dans la feuille (appui
// sur le plateau) comme dans l'onglet Lancer
function agentBody(a){
  const d=decor(a.st), run=a.run, mem=store.get('last')||{};
  const segs=run&&run.x&&run.of?`<div class="segs" role="img" aria-label="étape ${run.x} sur ${run.of}">${Array.from({length:Math.min(run.of,40)},(_,i)=>`<i class="${i<run.x-1?'d':i===run.x-1?'c':''}"></i>`).join('')}</div>`:'';
  const cur=run?`<div class="box wf"><div class="row"><b>${esc(shortN(run.n))}</b><span class="px" style="font-size:11px;color:var(--gold)">${run.x&&run.of?`${run.x} / ${run.of}`:''}</span></div>${segs}
    <div class="row"><small>${esc([run.tk,run.sn,since(run.at)].filter(Boolean).join(' · '))}</small>
    ${pending(run.id)?'<span class="bt gh">…</span>':`<button type="button" class="bt stop" data-stop="${esc(run.wf)}|${esc(run.id)}">ARRÊTER</button>`}</div></div>`:'';
  const ws=a.w||[];
  const wfs=ws.map(w=>{
    const busy=pending(w.id), on=run&&run.wf===w.id; // déjà en cours : relaunch.py refuserait un second run
    if(w.v==='trop')return `<div class="box wf"><b>${esc(shortN(w.n))}</b><small>trop de champs pour l'appli : lance-le du Bureau</small></div>`;
    if(on)return `<div class="box wf"><div class="row"><b>${esc(shortN(w.n))}</b><span class="px" style="font-size:10px;color:var(--mute)">OCCUPÉ</span></div><small>Il pourra repartir quand ce run sera fini.</small></div>`;
    const fields=(w.v||[]).map(v=>field(w,v,mem[w.id]||{})).join('');
    return `<details class="box wf" ${ws.length<=2?'open':''}><summary><b>${esc(shortN(w.n))}</b></summary><form class="wf launch" data-wf="${esc(w.id)}">${fields}
      <div class="row"><small>${mem[w.id]?'dernier choix repris':fields?'':(nx=>nx?'sans attendre '+whenTag(nx,Date.now()).toLowerCase():'sans paramètre')((program(a.k).find(c=>String(w.id).startsWith(c.w))||{}).next)}</small>${busy?'<span class="bt gh">…</span>':'<button class="bt" type="submit">LANCER</button>'}</div></form></details>`;
  }).join('')||'<p class="hint">Rien à lancer d\'ici pour cet agent.</p>';
  const mine=((data.journal||{}).ev||[]).filter(e=>e.a===a.k);
  return `<section class="hero">${avatar(a)}<div><h2>${esc(a.n.toUpperCase())}</h2><p>${esc(a.r)}</p><span class="st ${esc(a.st)}">${esc(d.t.toUpperCase())}</span>${a.last&&a.st!=='run'?`<p>fini ${esc(ago(a.last))}</p>`:''}</div></section>
    <div class="say">${esc(say(a))}${a.st==='wait'?' <button type="button" class="back" data-tab="gates">VOIR LA GATE ›</button>':''}</div>
    ${cur}${programBox(a)}<div class="lab">CE QU'IL SAIT FAIRE</div>${wfs}${mine.length?`<div class="lab">AUJOURD'HUI</div>${events(mine)}`:''}`;
}
function agentView(k){
  const a=agentsList().find(x=>x.k===k);
  if(!a){view.agent=null;return lancer();}
  return `<header class="top"><button type="button" class="back" data-tab="lancer">‹ AGENTS</button></header>${agentBody(a)}`;
}
// la feuille d'un agent : elle monte du bas par-dessus le plateau, au premier appui sur sa tête (classe « up » posée par
// render à l'ouverture seulement : un redessin ne la fait pas remonter)
function sheet(k){
  const a=agentsList().find(x=>x.k===k);
  if(!a){view.sheet=null;return '';}
  return `<div class="sheet-bg" data-close></div><section class="sheet" role="dialog" aria-modal="true" aria-label="${esc(a.n)}">
    <div class="sheet-top"><span class="grip"></span><button type="button" class="x" data-close aria-label="Fermer">✕</button></div>${agentBody(a)}</section>`;
}
function journalView(){
  const j=data.journal, n=j&&j.n||{}, ev=j&&j.ev||[];
  const day=new Date().toLocaleDateString('fr-FR',{weekday:'long',day:'numeric',month:'short'});
  const next=todayNext();
  return top('JOURNAL',day.toUpperCase())
    +`<section class="recap"><div><b>${j?n.runs:'–'}</b><small>runs</small></div><div class="ok"><b>${j?n.ok:'–'}</b><small>réussis</small></div><div class="ko"><b>${j?n.ko:'–'}</b><small>en échec</small></div><div class="nx"><b>${data.programme?next.length:'–'}</b><small>à venir</small></div></section>`
    +balrog()+(data.programme?`<div class="lab">À VENIR <small>${next.length?`${next.length} passage${next.length>1?'s':''}`:"plus rien aujourd'hui"}</small></div>
      <div class="line">${next.map((p,i)=>nextLine(p,i===next.length-1)).join('')}</div>
      <div class="nowl"><time>${esc(hm(new Date().toISOString()))}</time><i></i>MAINTENANT</div>`:'<div class="lab">LA JOURNÉE</div>')
    +(ev.length?events(ev,true):'<p class="empty">Rien encore aujourd\'hui. Le journal arrive toutes les 10 min.</p>');
}
function unpaired(){
  return `<header class="top"><h1>BUREAU DE POCHE</h1></header><div class="box pairing">
    <p>Cette appli n'est pas encore reliée à ton Bureau.</p>
    <p>Sur ton Mac, lance <code>python3 tools/install.py</code> et réponds oui au Bureau de poche : il te donne un lien. ${NATIVE?'Ouvre ce lien dans le navigateur de ce téléphone, puis touche « Relier » sur son accueil.':'Ouvre ce lien sur ton téléphone, ici, une seule fois.'}</p>
    <p class="hint">Le lien contient la clé qui signe tes décisions : ne le partage pas.</p></div>`;
}
// le redessin (toutes les 15 s) ne doit rien perdre de ce qu'on est en train d'écrire ou de choisir : champs des
// workflows, commentaire d'une gate, réponse libre, sections dépliées, zone « Modifier » ouverte, focus et curseur
function keep(){
  const st={v:{},r:{},open:{},shown:{},focus:null};
  app.querySelectorAll('input[id],textarea[id],select[id]').forEach(el=>{if(el.type!=='range')st.v[el.id]=el.value;});
  app.querySelectorAll('input[type=radio]:checked').forEach(el=>{st.r[el.name]=el.value;});
  app.querySelectorAll('details').forEach(d=>{const f=d.querySelector('form[data-wf]');if(f)st.open[f.dataset.wf]=d.open;});
  app.querySelectorAll('.change[id]').forEach(c=>{st.shown[c.id]=!c.hidden;});
  const sh=app.querySelector('.sheet');if(sh)st.sheet=sh.scrollTop; // la feuille défile pour elle-même
  const a=document.activeElement;
  if(a&&a.id&&app.contains(a))st.focus={id:a.id,s:a.selectionStart,e:a.selectionEnd};
  return st;
}
function restore(st){
  for(const [id,v] of Object.entries(st.v)){const el=document.getElementById(id);if(el&&el.value!==v)el.value=v;}
  for(const [n,v] of Object.entries(st.r))app.querySelectorAll('input[type=radio]').forEach(el=>{if(el.name===n)el.checked=el.value===v;});
  app.querySelectorAll('details').forEach(d=>{const f=d.querySelector('form[data-wf]');if(f&&f.dataset.wf in st.open)d.open=st.open[f.dataset.wf];});
  for(const [id,on] of Object.entries(st.shown)){const c=document.getElementById(id);if(c)c.hidden=!on;}
  const sh=app.querySelector('.sheet');if(sh&&st.sheet)sh.scrollTop=st.sheet;
  const f=st.focus&&document.getElementById(st.focus.id);
  if(f){f.focus({preventScroll:true});try{if(st.focus.s!=null)f.setSelectionRange(st.focus.s,st.focus.e);}catch(e){}}
}
function render(){
  if(!pair){drawn='';app.innerHTML=`<main class="scr">${unpaired()}</main>`;return;}
  const body=view.tab==='gates'?gates():view.tab==='journal'?journalView():view.tab==='lancer'?(view.agent?agentView(view.agent):lancer()):accueil();
  const html=`<main class="scr">${body}</main>${nav()}${view.sheet?sheet(view.sheet):''}`;
  if(html!==drawn){ // rien de neuf (le cas courant, toutes les 15 s) : l'écran n'est pas touché
    const st=keep();
    app.innerHTML=drawn=html;
    const sh=view.sheet&&view.sheet!==sheetUp&&app.querySelector('.sheet');if(sh)sh.classList.add('up');
    restore(st);
  }
  sheetUp=view.sheet||null;
  document.body.classList.toggle('locked',!!view.sheet);
  const target=view.gate?document.getElementById('gate-'+view.gate):view.q?document.getElementById('q-'+view.q):null;
  if(target){target.scrollIntoView({block:'start'});view.gate=view.q=null;}
}
function go(v){view=v;render();window.scrollTo(0,0);}
app.addEventListener('click',e=>{
  if(e.target.classList&&e.target.classList.contains('sheet-bg')){view.sheet=null;render();return;}
  const b=e.target.closest('button');if(!b)return;
  const d=b.dataset;
  if(d.tab)go({tab:d.tab});
  else if(d.agent)go({tab:'lancer',agent:d.agent});
  else if(d.ev){view.ev=view.ev===d.ev?null:d.ev;render();}
  else if(d.again){ // un workflow qui demande une valeur s'ouvre sur sa fiche, avec son formulaire
    const a=agentsList().find(x=>(x.w||[]).some(w=>w.id===d.again)), w=a&&a.w.find(x=>x.id===d.again);
    if(w&&w.v){view.sheet=a.k;render();}else if(w)send('launch',{wf:w.id,params:''},'▶ '+w.n);
  }
  else if(d.sel){view.sheet=d.sel;render();const f=document.querySelector('.sheet .x');if(f)f.focus();} // sa feuille, d'un appui
  else if(d.maj)NATIVE.installer(+d.maj);
  else if('noapp' in d){store.set('noapp',1);render();}
  else if('close' in d){view.sheet=null;render();}
  else if(d.goto){const [k,...r]=d.goto.split('-'), id=r.join('-');go(k==='gate'?{tab:'gates',gate:id}:{tab:'gates',q:id});}
  else if(d.change){const c=document.getElementById('ch-'+d.change);c.hidden=!c.hidden;if(!c.hidden)c.querySelector('textarea').focus();}
  else if(d.gate)decide(...d.gate.split('|'));
  else if(d.answer)send('answer',{choice:d.answer},'💬 Réponse');
  else if(d.answerText){const t=document.getElementById('qt-'+d.answerText).value.trim();if(!t){toast('Écris ta réponse.');return;}send('answer',{choice:d.answerText+'|_text',text:t},'💬 Réponse');}
  else if(d.stop){const [wf,run]=d.stop.split('|');send('stop',{wf,run},'■ Arrêt');}
});
function decide(run,dec){
  const m=dec==='request_changes'?document.getElementById('m-'+run).value.trim():'';
  if(dec==='request_changes'&&!m){toast('Écris ce qu\'il faut changer.');return;}
  const g=((data.etat||{}).gates||[]).find(x=>x.run===run)||{};
  send('gate',{run,d:dec,...(m?{m}:{})},({approve:'✅ Oui',reject:'⛔ Non',request_changes:'✏️ Changements'})[dec]+' · '+(g.ref||g.n||'gate'));
}
// glisser pour dire oui : lâché au bout, c'est oui ; avant, le curseur revient
app.addEventListener('change',e=>{
  const r=e.target.closest('input[data-swipe]');if(!r)return;
  if(+r.value>=90){r.disabled=true;decide(r.dataset.swipe,'approve');}else r.value=0;
});
app.addEventListener('submit',e=>{
  const f=e.target.closest('form.launch');if(!f)return;
  e.preventDefault();
  const a=agentsList().find(x=>(x.w||[]).some(w=>w.id===f.dataset.wf)), w=a&&a.w.find(x=>x.id===f.dataset.wf);
  if(!w)return;
  const values={};f.querySelectorAll('[data-var]').forEach(el=>{if(el.type!=='radio'||el.checked)values[el.dataset.var]=el.value;});
  const miss=(w.v||[]).filter(v=>v.req&&!String(values[v.name]||'').trim());
  if(miss.length){toast('À remplir : '+miss.map(v=>v.label).join(', '));return;}
  if((w.v||[]).length){const mem=store.get('last')||{};mem[w.id]=values;store.set('last',mem);} // le dernier choix, repris la fois d'après
  send('launch',{wf:w.id,params:(w.v||[]).length?params(w.v,values):''},'▶ '+w.n);
});
window.addEventListener('hashchange',()=>{readHash();render();refresh();});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&view.sheet){view.sheet=null;render();}});
document.addEventListener('visibilitychange',()=>{if(!document.hidden){refresh();checkApk();}});
readHash();setIcon();render();refresh();checkApk();
timer=setInterval(refresh,15000);
})();
