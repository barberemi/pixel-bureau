// ---------- UI ----------
let sel=null;
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
// liens sortants venus des données (#6) : seul https passe (ni javascript:, ni data:, ni http) ; sinon null
const safeUrl=u=>typeof u==='string'&&/^https:\/\//i.test(u)?u:null;
// attribut href d'un lien sortant, échappé ; schéma refusé : pas de href, le lien reste affiché mais inactif
const hrefOf=u=>{const s=safeUrl(u);return s?`href="${esc(s)}"`:'';};
// Entrée ou Espace sur un élément role="button" qui n'est pas un vrai bouton (tuile, ligne du fil, titre de la loupe) :
// le même clic qu'à la souris ; les liens et boutons qu'il contient gardent leur comportement
function keyClick(e){
  const t=e.target;
  if((e.key!=='Enter'&&e.key!==' ')||!t||!t.getAttribute||t.getAttribute('role')!=='button'||t.tagName==='BUTTON')return false;
  e.preventDefault();t.click();return true;
}
const STATUS_TXT={
  Success:'Réussi',
  Failed:'Échec',
  Running:'En cours',
  WaitingApproval:'Attend validation',
  WaitingQuota:'Attend le quota',
  Pending:'En attente',
  Cancelled:'Annulé',
  Skipped:'Ignoré'
};
const STATUS_COL={
  Success:'var(--ok)',
  Failed:'var(--err)',
  Running:'var(--info)',
  WaitingApproval:'var(--warn)',
  WaitingQuota:'var(--warn)',
  Pending:'var(--idle)',
  Cancelled:'var(--idle)',
  Skipped:'var(--idle)'
};
// les planches générées (sprites/decoupe.py) sont plus petites que les LPC (42 px de haut au lieu de ~50) : le haut de la
// tête descend d'autant, le cadre aussi (tête vers y=18 pour Palpatine, y=20 pour Yoda et Ackbar, au lieu de ~13)
const PORTRAIT_DY={palpatine:4,yoda:6,ackbar:6};
function portrait(c,size){
  const p=document.createElement('canvas');p.width=40;p.height=40;const x=p.getContext('2d');x.imageSmoothingEnabled=false;
  const mf=metierOf(c)&&mtFrame(c);if(mf){x.drawImage(mf,12,8,40,40,0,0,40,40);p.style.width=size+'px';p.style.height=size+'px';return p;} // 69-metiers.js : en tenue
  const img=spriteOf(c);if(ready(img)){const tall=c.sprite==='boss_sax'; // le saxophoniste est plus grand : tête vers y=2 au lieu de ~13
    const ox=2*64+12+(tall?5:0),oy=4*64+(tall?0:8+(PORTRAIT_DY[c.sprite]||0));
    if(famOf(c)==='wf'&&!metierOf(c)&&!palpIs(c))x.drawImage(holoFrame(img,2*64,4*64,0,false,holoStyleOf(c)),12,8,40,40,0,0,40,40);else x.drawImage(img,ox,oy,40,40,0,0,40,40);}
  p.style.width=size+'px';p.style.height=size+'px';return p;
}
// panneau replié en une bande étroite : le plan prend la place (bouton en haut du panneau ; un clic sur le plan le rouvre)
let SIDE_FOLDED=false;
// d'un étage à l'autre, il reste comme tu l'as mis : les étages font 40 cases de large comme le RDC, même agrandissement
function sideFoldButton(side){
  const b=document.createElement('button');b.className='sidefold-btn';b.dataset.fid='fold';
  b.textContent=SIDE_FOLDED?'⟨':'Replier ⟩';b.title=SIDE_FOLDED?'Rouvrir le panneau':'Replier le panneau : le plan prend la place';
  b.setAttribute('aria-expanded',String(!SIDE_FOLDED));
  b.onclick=()=>{SIDE_FOLDED=!SIDE_FOLDED;renderSide(true);};
  side.appendChild(b);
}
// et ce qui est saisi dans ses champs (data-fid : « ▶ Lancer… », Renommer) : la saisie survit au redessin suivant (#67)
function keepFields(side){const k={};for(const e of side.querySelectorAll('input[data-fid],textarea[data-fid],select[data-fid]'))k[e.dataset.fid]=e.value;return k;}
function restoreFields(side,k){for(const e of side.querySelectorAll('[data-fid]'))if(e.dataset.fid in k&&e.value!==k[e.dataset.fid]){e.value=k[e.dataset.fid];if(e.oninput)e.oninput();}}
function refocus(side,fid){const e=fid&&[...side.querySelectorAll('[data-fid]')].find(x=>x.dataset.fid===fid);if(e)e.focus();}
// la signature d'un panneau construit : son HTML et l'image de ses toiles (un portrait change sans changer le HTML)
let SIDE_SIG=null, SIDE_GEN=0;
function sideSig(box){
  let s=box.innerHTML;
  for(const c of box.querySelectorAll('canvas')){try{s+='|'+(c.toDataURL?c.toDataURL():'');}catch(e){s+='|?';}}
  return s;
}
// et ce qui défile (le panneau lui-même, le détail d'un ticket…) : une boîte retrouvée par sa classe et son texte, sinon
// elle repart en haut (un autre ticket ouvert)
const scrollKey=e=>e.className+'|'+e.textContent.length+'|'+e.textContent.slice(0,80);
function keepScroll(side){const k=[[null,side.scrollTop]];for(const e of side.querySelectorAll('*'))if(e.scrollTop>0)k.push([scrollKey(e),e.scrollTop]);return k;}
function restoreScroll(side,k){
  const all=k.length>1?[...side.querySelectorAll('*')]:[];
  for(const [key,v] of k){if(key==null){side.scrollTop=v;continue;}const cls=key.slice(0,key.indexOf('|')), e=all.find(x=>x.className===cls&&scrollKey(x)===key);if(e)e.scrollTop=v;}
}
let COLLAPSED=pref('collapsed',{})||{};
const saveCollapsed=()=>setPref('collapsed',COLLAPSED); // groupes repliés : panneau, fiches (60-fiches.js), « Qui fait quoi » (72-whoboard.js)
// titre d'un groupe repliable (#12) : un vrai titre <h2>, et dedans un bouton qui porte aria-expanded (role="button" sur
// le titre l'effaçait de la navigation par titres des lecteurs d'écran) ; le bouton n'a pas de style à lui (styles.css)
const grpBtn=(closed,inner,attrs='')=>`<button type="button" class="grp-b" aria-expanded="${!closed}"${attrs}><span class="chev">${closed?'▸':'▾'}</span>${inner}</button>`;
function grpHead(cls,closed,inner,onToggle,fid){
  const h=document.createElement('h2'), b=document.createElement('button');h.className=cls;
  b.type='button';b.className='grp-b';b.setAttribute('aria-expanded',String(!closed));if(fid)b.dataset.fid=fid;
  b.innerHTML=`<span class="chev">${closed?'▸':'▾'}</span>${inner}`;b.onclick=onToggle; // onToggle : this = le bouton
  h.appendChild(b);return h;
}
// appui en cours dans le panneau ou le panneau Fraîcheur (33-freshness.js) : pas de redessin automatique. Refait entre
// l'appui et le relâchement, il remplace le bouton, le « click » part alors à côté et la carte Kronn ne s'ouvre pas.
// Plafond de 10 s si le relâchement se perd (souris lâchée hors de la page), puis 400 ms après lui, le temps que le clic arrive.
let PRESS_HOLD=0;
function pressHold(down,now){if(down)PRESS_HOLD=now+1e4;else if(PRESS_HOLD>now)PRESS_HOLD=now+400;}
addEventListener('pointerdown',e=>{if(e.target&&e.target.closest&&e.target.closest('#side,#freshpop'))pressHold(true,performance.now());},true);
for(const ev of ['pointerup','pointercancel'])addEventListener(ev,()=>pressHold(false,performance.now()),true);
function renderSide(force){
  if(EDIT&&!force)return; // l'éditeur d'avatar ne se redessine pas tout seul (saisie en cours)
  if(!force&&performance.now()<PRESS_HOLD)return; // clic en cours dans le panneau
  if(!force&&(KM_OPEN||document.querySelector('#side [data-kronn-action-slot]')))return; // carte Kronn ouverte (fenêtre centrée)
  if(!force&&document.activeElement&&/^(SELECT|INPUT|TEXTAREA)$/.test(document.activeElement.tagName)&&document.activeElement.closest('#side'))return; // menu ouvert ou saisie en cours
  const side=document.getElementById('side'); if(!DATA)return;
  if(hudSideHeld())return; // 85-hud.js : le tiroir se ferme, il garde sa fiche jusqu'au bout
  // construit à part chaque seconde, posé seulement s'il a changé (#20) : sinon on ne touche à rien, et ce qu'on lit
  // garde sa place (le détail d'un ticket au 2e repartait en haut), le survol et la sélection de texte restent
  const gen=++SIDE_GEN, nx=document.createElement('div');
  const folded=SIDE_FOLDED&&innerWidth>980; // sous 980 px le panneau passe sous le plan : jamais replié
  if(innerWidth>980)sideFoldButton(nx);
  document.body.classList.toggle('sidefold',folded);
  if(!folded)(FLOOR===4?drawComblesSide:FLOOR===1?drawAtelierSide:FLOOR===-1?drawCaserneSide:FLOOR===3?drawRetoursSide:FLOOR===2?drawRedactionSide:drawSide)(nx); // sur le 1er étage, les bureaux de l'atelier (68-atelier.js) ; au -1, les baies (68-caserne.js)
  if(gen!==SIDE_GEN)return; // la construction a changé de vue (fiche du boss ouverte à un étage : retour au RDC) et redessiné
  if(FLOOR&&!folded)floorScene(nx); // 51-scene.js : la scène de l'étage en tête de sa liste
  sideNav(nx); // 51-scene.js : ‹ retour · ce qu'on regarde · Replier ›, collée en haut
  const sig=sideSig(nx);
  if(sig===SIDE_SIG&&side.firstChild)return;
  SIDE_SIG=sig;
  // l'élément qui a le focus clavier (data-fid), ce qui est saisi et ce qui défile survivent au remplacement
  const fid=side.contains(document.activeElement)&&document.activeElement.dataset?document.activeElement.dataset.fid:null;
  const kept=keepFields(side), sc=keepScroll(side);
  side.innerHTML='';
  side.append(...nx.childNodes);
  restoreFields(side,kept);
  restoreScroll(side,sc);
  refocus(side,fid);
}
// ligne d'état d'une fiche : une pastille d'une ligne (pill, sinon head, sinon label ; le libellé complet au survol), puis
// les compteurs de la semaine (facts) et les tickets concernés (chips : clé, clic = fiche du ticket)
function statusHtml(st){
  const txt=st.pill||st.head||st.label||'';
  let h=`<div class="status" title="${esc(st.label||'')}"><span class="dot" style="background:${ST_CSS[st.st]||'var(--idle)'}"></span><span class="stt">${esc(txt)}</span></div>`;
  if(st.facts&&st.facts.length)h+=`<div class="st-facts">${st.facts.map(f=>`<span><b>${esc(f.n)}</b> ${esc(f.t)}</span>`).join('')}</div>`;
  if(st.chips&&st.chips.length)h+=`<div class="st-chips">${st.chips.map(x=>`<a href="#" data-tk="${esc(x.key)}" title="${esc(tkComp(x.summary).title)}">${esc(x.key)}</a>`).join('')}</div>`;
  return h;
}
// le panneau ne se redessine pas quand un groupe dépliable y est ouvert (90-boot.js) : la ligne d'état, elle, suit l'heure
function refreshStatus(){
  const box=document.querySelector('#side .stbox'), c=box&&byKey[box.dataset.key]; if(!c)return;
  const h=statusHtml(c._st||stateAt(c,T)); if(box.dataset.sig!==h)box.innerHTML=box.dataset.sig=h;
}
// historique du panneau : « ← » ramène à la vue d'avant (une personne, un ticket, la Fiche de paie…), Échap aussi.
// Le Kanban et le calendrier s'ouvrent en fenêtre (WIN_VIEWS) : quand on en sort par un ticket ou un nom, ils entrent dans
// l'historique, et « ← » les rouvre par-dessus la vue d'où on les avait ouverts.
let SEL_BACK=[];
const WIN_VIEWS={kanban:keep=>openKanban(keep||undefined),calendar:()=>openCalendar()}; // keep : retour, la fenêtre telle qu'on l'a quittée
function backLabel(k){
  if(k==null)return FLOOR===4?"Les Combles":FLOOR===1?"L'atelier":FLOOR===-1?"La caserne":FLOOR===3?"Les retours":FLOOR===2?"La rédaction":"Toute l'équipe"; // 68-atelier.js, 68-caserne.js : la fiche du boss ouverte à un étage revient à cet étage
  if(byKey[k])return byKey[k].name;
  const s=String(k);
  if(s.startsWith('mail:'))return 'Courrier';
  if(s.startsWith('gate:'))return 'Validation';
  return {kanban:'Mur Kanban',calendar:'Calendrier',tv:'Mises en prod',emp:'Employé du sprint',planning:'Planning des crons',paie:'Fiche de paie',duck:'Le canard',support:'Support',balrog:'Le Balrog',nazgul:'Le Nazgûl',oeil:tx("L'Œil"),services:'Services extérieurs'}[s]||"Toute l'équipe";
}
function goBack(){
  if(SEL_BACK[SEL_BACK.length-1]==null&&!FLOOR&&typeof hudOn==='function'&&hudOn()){SEL_BACK=[];hudFiche(null);hudOpen('equipe');return;} // HUD : « ‹ Toute l'équipe » ouvre le panneau L'équipe (85-hud.js), la liste du panneau de droite n'y est pas
  const k=SEL_BACK.length?SEL_BACK.pop():null;
  if(WIN_VIEWS[k]){select(SEL_BACK.length?SEL_BACK.pop():null,true);WIN_VIEWS[k](true);return;}
  select(k,true);
}
// depuis une fenêtre large : elle se ferme, la fiche s'ouvre dans le panneau, et la fenêtre entre dans l'historique
function winGo(k){
  const w=WIN_OPEN;
  if(!w)return select(k);
  closeDialog(false);SEL_BACK.push(sel,w);select(k,true);
}
function backButton(side){
  const b=document.createElement('button');b.className='back';
  b.innerHTML='← '+esc(backLabel(SEL_BACK.length?SEL_BACK[SEL_BACK.length-1]:null))+'<kbd aria-hidden="true">Échap</kbd>';
  b.title='Revenir (Échap)';b.onclick=goBack;side.appendChild(b);return b;
}
// Échap revient en arrière dans le panneau (ou referme l'éditeur d'avatar) ; pas pendant une fenêtre, une carte Kronn, la
// loupe, le mode TV ou une saisie. En capture : on regarde avant que la fenêtre ou la loupe ne se referment sur la même touche.
addEventListener('keydown',e=>{
  const atPick=FLOOR&&sel==null&&!EDIT&&!!(FLOOR===-1?CS_SEL!=null||CS_PICK:FLOOR===3?RTSEL!=null:AT_PICK||ATSEL); // 68-atelier.js, 68-caserne.js : un agent, un bureau, une baie choisis à l'étage
  if(e.key!=='Escape'||TV||(sel==null&&!EDIT&&!atPick))return;
  if(hudOn()&&(HUD.panel||HUD.menu))return; // 85-hud.js : le panneau central ou le menu pause se ferment d'abord
  if(document.querySelector('.bp-modal')||KM_OPEN||(typeof LOUPE!=='undefined'&&LOUPE.cur))return;
  const a=document.activeElement;if(a&&/^(SELECT|INPUT|TEXTAREA)$/.test(a.tagName))return;
  e.preventDefault(); // le HUD (85-hud.js) n'ouvre pas son menu pause sur la même touche
  if(EDIT){closeEditor();renderSide(true);return;}
  if(atPick){AT_PICK=null;ATSEL=null;CS_SEL=null;CS_PICK=null;renderSide(true);return;}
  if(hudOn()&&!FLOOR&&SEL_BACK[SEL_BACK.length-1]==null){hudFiche(null);return;} // HUD : Échap ferme le tiroir (le bouton « ‹ Toute l'équipe », lui, ouvre L'équipe)
  goBack();
},true);
function drawSide(side){
  if(sel==='tv'||sel==='services'||sel==='emp'||sel==='planning'||sel==='paie'||sel==='duck'||sel==='balrog'||sel==='nazgul'||sel==='oeil'||sel==='support'||String(sel).startsWith('gate:')||String(sel).startsWith('mail:')){
    backButton(side);
    if(String(sel).startsWith('gate:')){renderLoneGate(side,sel.slice(5));return;}
    if(String(sel).startsWith('mail:')){renderMail(side,sel.slice(5));return;} // 48-mail.js
    if(sel==='support'){renderSupport(side);return;} // 48-support.js
    ({tv:renderTv,services:renderServices,emp:renderEmp,planning:renderPlanning,paie:renderPaie,duck:renderDuck,balrog:renderBalrog,nazgul:renderNazgul,oeil:renderOeil})[sel](side); // oeil : 69-oeil.js
    return;
  }
  if(!sel||!byKey[sel]){
    { // un seul contrôle : la famille choisie est mise en avant sur le plan, avec ses noms ; « Tous » = noms au survol
      const fb=document.createElement('div');
      fb.className='namesbar stack tabs';
      const seg=document.createElement('div');
      seg.className='seg';
      seg.setAttribute('role','group');
      seg.setAttribute('aria-label','Famille mise en avant sur le plan');
      for(const [v,t,tip] of [[null,'Tous','Tout le monde, noms au survol'],['team','Équipe',"L'équipe en avant, avec les noms"],['wf','⚙ Agents','Les agents en avant, avec les noms'],['vis','💬 Visiteurs','Les visiteurs en avant, avec les noms']]){
        const b=document.createElement('button');
        b.textContent=t;
        b.title=tip;
        const on=(FILTER&&FILTER.split(':')[0])===v||!FILTER&&!v; // une famille d'agents garde « Agents » allumé
        b.className=(on?'on ':'')+(v?'famb fam-'+v:'');
        b.setAttribute('aria-pressed',String(on));
        b.onclick=()=>{FILTER=v;if(!TV)NAMES=v?'all':'hover';renderSide();};
        seg.appendChild(b);
      }
      fb.appendChild(seg);side.appendChild(fb);
      if(FILTER&&FILTER.startsWith('wf')){ // agents en avant : une famille d'agents (32-familles.js)
        const s2=document.createElement('div');s2.className='seg famseg';s2.setAttribute('role','group');s2.setAttribute('aria-label',"Famille d'agents");
        for(const v of ['wf',...AFAM_ORDER.map(k=>'wf:'+k)]){
          const k=v.slice(3), b=document.createElement('button');
          b.innerHTML=k?`<i style="background:${AFAM[k].c}"></i>${AFAM[k].ico} ${AFAM[k].t}`:'Tous les agents';
          b.className=FILTER===v?'on':'';b.setAttribute('aria-pressed',String(FILTER===v));
          b.onclick=()=>{FILTER=v;renderSide();};s2.appendChild(b);
        }
        side.appendChild(s2);
      }
      whoSearch(side);} // 51-scene.js
    const groups=[["L'équipe",chars.filter(c=>c.person),'team'],['Les agents',chars.filter(c=>!c.person&&!c.visitor||cronGuest(c)),'wf'],['Les visiteurs du jour',chars.filter(c=>c.visitor&&!c.guest),'vis'],
      ['Et aussi',chars.filter(c=>c.guest&&c.present&&!cronGuest(c)),'misc']].filter(g=>!FILTER||g[2]===FILTER.split(':')[0]).map(([t,l,k])=>[t,l.filter(c=>inFilter(c)&&whoMatch(c)),k]); // misc : invités du moment + le canard, vue « Tous » seulement
    for(const [title,list,fk] of groups){
    if(!list.length&&(fk!=='misc'||WHO_Q.trim()))continue;
    const extra=fk==='misc'&&!WHO_Q.trim()?[balRow(),nazRow()].filter(Boolean):[]; // 69-balrog.js, 69-nazgul.js : sortis de leur trou, sans être des personnages
    const n=list.length+(fk==='misc'?1+extra.length:0); // le canard est toujours là
    const closed=!!COLLAPSED[title];
    const h=grpHead('grp',closed,`<span class="famdot fam-${fk}"></span>${esc(title)} <span class="cnt">${n}</span>`,()=>{COLLAPSED[title]=!closed;saveCollapsed();renderSide();},'grp:'+title);
    h.classList.toggle('first',title==="L'équipe");if(closed){side.appendChild(h);continue;}
    side.appendChild(h);
    if(title==='Les visiteurs du jour'){
      const n=document.createElement('div');
      n.className='note';
      n.textContent='Tes discussions Kronn du jour';
      side.appendChild(n);
    }
    const box=document.createElement('div');box.className='roster tiles';
    const fo=c=>fk==='wf'?(AFAM_ORDER.indexOf(famKind(c))+4)%4:0; // agents : par famille, un en-tête par famille (32-familles.js)
    const sorted=list.slice().sort((a,b)=>fo(a)-fo(b)||rank(a)-rank(b));
    for(const [i,c] of sorted.entries()){
      if(fk==='wf'&&famKind(c)&&(!i||fo(sorted[i-1])!==fo(c))){const k=famKind(c);box.insertAdjacentHTML('beforeend',famHead(k,sorted.filter(x=>famKind(x)===k).length));}
      const st=c._st||stateAt(c,T);
      const b=document.createElement('button');
      b.className='who fam-'+famOf(c);b.dataset.fid='who:'+c.key;
      b.onclick=()=>select(c.key);
      b.onmouseenter=b.onfocus=()=>{hoverKey=c.key;}; // au clavier aussi : la personne ressort sur le plan
      b.onmouseleave=b.onblur=()=>{if(hoverKey===c.key)hoverKey=null;};
      b.onkeydown=e=>{ // flèches : personne suivante ou précédente de la liste
        if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;
        const all=[...side.querySelectorAll('button.who')], i=all.indexOf(b), n=all[i+(e.key==='ArrowDown'?1:-1)];
        if(n){e.preventDefault();n.focus();}
      };
      b.appendChild(portrait(c,64));
      const t=document.createElement('div');t.className='t';
      const best=bestEmployee()[0];const trophy=best&&best.pts&&empChar(best)===c?' 🏆':'';
      t.innerHTML=`<div class="n">${esc(agentTag(c)+c.name)}${trophy}${c.apprentice?' <span class="appr" title="Apprenti">🎓 apprenti</span>':''}</div><div class="r">${esc(c.role)}</div>`;
      b.appendChild(t);
      const s=document.createElement('div');
      s.className='s';
      const nx=(famOf(c)==='wf'||cronGuest(c))&&cronTag(c); // agent cron au repos : son prochain passage sous son état
      s.innerHTML=`<span class="dot" style="background:${ST_CSS[st.st]||'var(--idle)'}"></span>${esc(shortSt(st))}${nx?`<small class="nx">${esc(nx)}</small>`:''}`;
      b.appendChild(s);b.title=c.name+' · '+c.role+(nx?' · '+nx:'');box.appendChild(b);
      whoTile(b,c.name+trophy,sceneTag(c,st),c.boss?'trone':null); // 51-scene.js : la ligne devient une tuile de plateau
    }
    if(fk==='misc'&&!WHO_Q.trim()){
      for(const r of extra){const k=r.dataset.fid.slice(4);whoTile(r,k==='balrog'?'Le Balrog':'Le Nazgûl',k==='balrog'?['Plus de jetons','err']:null,k==='balrog'?'lave':null);box.appendChild(r);}
      const d=duckRow();whoTile(d,'Le canard',null,'mare');box.appendChild(d);}
    side.appendChild(box);}
    if(WHO_Q.trim()&&!side.querySelector('button.who')){const e=document.createElement('div');e.className='empty';e.textContent='Personne ne s\'appelle comme ça.';side.appendChild(e);}
    return;
  }
  const c=byKey[sel], st=c._st||stateAt(c,T);
  if(EDIT&&EDIT.k===c.key){renderEditor(side,c);return;}
  backButton(side);
  // personnaliser : le crayon dans un coin de la scène (audit UX 4.6)
  let eb=null;
  if(!c.visitor){eb=document.createElement('button');eb.type='button';eb.className='edit-btn';eb.textContent='✎';
    eb.title=canLook(c)?'Personnaliser':'Renommer';eb.setAttribute('aria-label',eb.title);eb.onclick=()=>openEditor(c);}
  charScene(side,c,st,eb); // 51-scene.js : la scène de l'appli, la bulle dit ce qu'il fait
  if(!c.person&&!c.visitor)stepsStrip(side,c); // les étapes de son run en carrés
  famBlock(side,c); // 32-familles.js : à quoi il sert
  palpBlock(side,c); // 49-palpatine.js : le rejeu, ses notes, son bouton
  angelaBlock(side,c); // 49-angela.js : le récap Temps passé IA, son programme, ▶ Lancer
  if(!c.visitor){
    if(localOnly(c.key)){
      const n=document.createElement('div');
      n.className='note';
      n.textContent="Retouche visible seulement dans ton navigateur (pas encore enregistrée pour l'équipe).";
      side.appendChild(n);
    }
    }
  const s=document.createElement('div');
  s.className='stbox';s.dataset.key=c.key;
  s.innerHTML=s.dataset.sig=statusHtml(st);
  const alarm=st.st==='error'; // en panne : la ligne d'état devient un bandeau rouge, juste sous les étapes, avec l'erreur
  const row=document.createElement('div');row.className='st-row'+(alarm?' alarm':'');row.appendChild(s); // l'état, et les todos du boss en lien
  if(alarm&&st.step&&st.step.err){const e=document.createElement('div');e.className='al-e';e.textContent=st.step.err;row.appendChild(e);}
  const fw=side.querySelector('.famw');if(alarm&&fw)fw.before(row);else side.appendChild(row);
  if(c.boss&&todosOn()){const b=document.createElement('button');b.type='button';b.className='td-open lk-btn'; // 47-todos.js : le tableau en liège, au clavier aussi
    const n=tdIn('todo').length;b.textContent='📌 '+(n?plural(n,'todo à faire','todos à faire'):'Mes todos');b.onclick=openTodos;row.appendChild(b);}
  if(st.step&&st.step.err&&!alarm){
    const e=document.createElement('div');
    e.className='steps';
    e.innerHTML=`<div class="e" style="margin-left:0">${esc(st.step.err)}</div>`;
    side.appendChild(e);
  }
  if(c.boss){const pr=presenceAt(c,T); // le boss reste à son bureau sur le plan : son absence ne se lit qu'ici et au calendrier
    if(pr.abs||pr.tt){const n=document.createElement('p');n.className='note';n.textContent='📅 Selon le planning : '+(pr.abs?ABS_LABEL[pr.abs].toLowerCase():'en télétravail')+'.';side.appendChild(n);}
  }
  if(c.boss){const p=document.createElement('p');p.style.color='var(--muted)';const gates=chars.filter(x=>gateRunsOf(x).length), lone=loneGates();
    const qs=QUESTIONS.filter(q=>(ms(q.since)||0)<=T);
    const up=typeof atGateRooms==="function"?atGateRooms():[]; // 68-atelier.js : les bureaux du 1er dont une gate t'attend
    if(!gates.length&&!lone.length&&!qs.length&&!up.length){p.textContent="Personne n'attend ta validation. Le bureau tourne tout seul.";side.appendChild(p);}
    for(const x of gates)for(const r of gateRunsOf(x)){if(r)gateCard(side,r,x.name);else handCards(side,carriedFor(x,T));} // porteurs : les mails qu'ils remettent (48-mail.js)
    for(const g of lone)gateCard(side,{run:g.run,wf_name:g.wf_name,_s:ms(g.since)},null); // workflows sans personnage (« Le Bureau · plan »)
    for(const {r,i} of up){const g=atGate(r);if(!g)continue;gateCard(side,{...g,wf_name:'🏭 1er étage · bureau '+(i+1)+' · '+(r.ticket||'')+' · '+(AT_GATE_TXT[r.gate]||g.wf_name)},null);
      // le seul bouton primaire de la fiche : l'action de cette validation, dans sa carte
      const a=document.createElement('button');a.type='button';a.className='at-link on';a.textContent='Ouvrir le bureau '+(i+1)+' au 1er ›';a.onclick=()=>atGoto(r.run);
      const card=side.lastElementChild;(card&&card.classList.contains('gatecard')?card:side).appendChild(a);}
    for(const q of qs)questionCard(side,q,askerOf(q)); // questions des discussions (visiteurs, canard, « interroger »)
    const imp=chars.filter(x=>x.visitor&&x.disc&&x.disc.imp>0);
    if(imp.length){
      const box=foldSection(side,'alire','❗ À lire',imp.length,true);
      for(const v of imp){ // une carte de l'appli par discussion, le nombre d'importants en étiquette de coin
        const card=document.createElement('div');card.className='ap-card dk-card';
        card.innerHTML=`<span class="sctag" style="background:var(--env-red);color:#fff">${v.disc.imp} important${v.disc.imp>1?'s':''}</span>`+
          `<div class="tk-ht">${esc(clean(v.disc.title).replace(/\s+/g,' ').slice(0,70))}</div>${v.name?`<div class="ap-l"><span class="ap-c">${esc(clean(v.name))}</span></div>`:''}`+
          `<div class="ap-l ap-go">${discLink(v.disc.id,'Ouvrir ↗')}</div>`;
        box.appendChild(card);
      }}}
  if(st.st==='gate'&&st.run){for(const r of gateRunsOf(c))if(r)gateCard(side,r,null);} // toutes ses validations (deux MEP en même temps)
  else if(st.st==='gate'&&c.guest)handCards(side,carriedFor(c,T)); // porteur : les mails qu'il remet
  if(c.visitor&&c.disc)for(const q of discQuestions(c.disc.id,T))questionCard(side,q,null);
  musicCard(side,c);
  passionCards(side,c); // 38-passions.js : Smash, dramas, GitFut
  if(c.person){renderPerson(side,c);return;}
  if(cronGuest(c)&&!TV){programmeBlock(side,c);relaunchBlock(side,c);} // le marchand de sable : son cron et « ↻ Passer maintenant », même après un run en échec
  if(c.guest)return; // invité de passage : son état suffit
  if(c.visitor){renderVisitor(side,c);return;}
  const dur=(c.top||c.runs).filter(r=>r._s<=T).reduce((a,r)=>a+((r._e||T)-r._s),0);
  runsLine(side,c); // 51-scene.js : stats en une ligne, ses 30 derniers runs en carrés
  programmeBlock(side,c);
  runBlock(side,c);
  aitBlock(side,c); // 49-phyllis.js : sous « ▶ Lancer », tes tickets terminés dont le temps gagné par l'IA reste à estimer
  askBlock(side,c);
  relaunchBlock(side,c);
  addedAgentBlock(side,c); // 66-newagent.js : agent ajouté depuis une baie
  payBlock(side,c);
  const wfs=[...new Set(c.runs.map(r=>clean(r.wf_name)))];
  if(wfs.length){
    const p=document.createElement('div');
    p.className='note wfs';
    p.textContent=(c.visitor?'Discussion : ':'Workflows : ')+wfs.join(' / ')+(dur?' · '+fmtDur(dur)+' de travail':'');
    side.appendChild(p);
  }
  const top=(c.top||c.runs).slice().reverse();
  const jb=foldSection(side,'day','Sa journée',top.length);
  if(!top.length){const e=document.createElement('div');e.className='empty';e.textContent="Rien aujourd'hui.";jb.appendChild(e);}
  for(const r of top){
    const d=memoDetails(document.createElement('details'),'run:'+r.run,false);if(r._s>T)d.className='future';
    const kids=(c.kids&&c.kids[r.run])||[];
    d.innerHTML=`<summary><span class="dot" style="background:${STATUS_COL[r.status]||'var(--idle)'}"></span><span class="tm">${hm(r._s)}</span><span class="wn">${esc(STATUS_TXT[r.status]||r.status)}${kids.length?' · '+kids.length+' sous-run'+(kids.length>1?'s':''):''}${r.msgs?' · '+r.msgs+' messages':''}</span><span class="du">${esc(fmtDur((r._e||Date.now())-r._s))}${r.tok?' · '+fmtTok(r.tok)+' tok':''}</span></summary>`;
    const ul=document.createElement('ul');ul.className='steps';
    {const src=r.tby||r.parent, oc=src&&chars.find(x=>x!==c&&x.runs.some(z=>z.run===src));
     if(oc){
       const li=document.createElement('li');
       li.innerHTML=`<span class="dot" style="background:${MEP_COLOR}"></span><span>📁 Lancé par ${esc(oc.name)}</span>`;
       ul.appendChild(li);
     }
     }
    for(const s of (r.steps||[])){
      const li=document.createElement('li');
      li.innerHTML=`<span class="dot" style="background:${STATUS_COL[s.s]||'var(--idle)'}"></span><span>${esc(s.n)}</span><span class="k">${esc(s.k||'')}${s.md?' · '+esc(s.md):''}${s.ms?' · '+fmtDur(s.ms):''}${s.tok?' · '+fmtTok(s.tok)+' tok':''}</span>`;
      ul.appendChild(li);
      if(s.err){const e=document.createElement('li');e.className='e';e.textContent=s.err;ul.appendChild(e);}
    }
    for(const k of kids){
      const li=document.createElement('li');
      li.innerHTML=`<span class="dot" style="background:${STATUS_COL[k.status]||'var(--idle)'}"></span><span>Sous-run ${hm(k._s)}</span><span class="k">${esc(fmtDur((k._e||Date.now())-k._s))}${k.tok?' · '+fmtTok(k.tok)+' tok':''}</span>`;
      ul.appendChild(li);
    }
    const linked=[r.run,...kids.map(k=>k.run)].flatMap(id=>DISC_BY_RUN[id]||[]);
    for(const v of linked){
      const li=document.createElement('li');
      li.innerHTML=`<span class="dot" style="background:#d97757"></span><span>Discussion : ${esc(clean(v.disc.title).replace(/\s+/g,' ').slice(0,60))}</span>`;
      const a=document.createElement('span');
      a.innerHTML=discLink(v.disc.id,'ouvrir');
      li.appendChild(a);
      ul.appendChild(li);
    }
    d.appendChild(ul);jb.appendChild(d);
  }
}
