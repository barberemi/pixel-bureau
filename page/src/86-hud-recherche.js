// ---------- le HUD : 🔍 Chercher (touche /), une palette de jeu qui descend du haut sur le bureau assombri ----------
// Les résultats de la vraie recherche (srFind, 64-search.js) en deux colonnes : tickets, PR et tickets de la chaîne par
// étage à gauche ; personnes, agents, pages Kronn, les étages et les derniers résultats ouverts à droite. ↑ ↓ choisir,
// Tab groupe suivant, Entrée ouvrir (srOpen), ⇧ Entrée sur le plan, Échap fermer. Un élément à part (#immb-q) plutôt que
// le panneau central : la palette tombe sous la barre du haut, le plan reste derrière.
const HQ={open:false,q:'',tab:'Tout',i:0};
const HQ_PER=3, HQ_TAB=30, HQ_RECENT=6;
const HQ_LEFT=['Tickets','PR','Étages'], HQ_RIGHT=['Personnes','Agents','Pages Kronn'];
const HQ_ICO={Tickets:'🎫',PR:'🔀','Étages':'🏢',Personnes:'👤',Agents:'🤖','Pages Kronn':'📊'};
const hqGroup=r=>/étage$/.test(r.g)?'Étages':/^Agents/.test(r.g)?'Agents':r.g;
function hqGroups(q){const out={};for(const r of srFind(q)){const g=hqGroup(r);(out[g]=out[g]||[]).push(r);}return out;}
const hqWho=r=>r.g==='Personnes'||r.fam;
// les mots tapés en surbrillance (sur le texte échappé : un mot à accents différents reste simplement sans surbrillance)
function hqMark(s,q){
  const ws=String(q).trim().split(/\s+/).filter(Boolean).map(w=>esc(w).replace(/[.*+?^${}()|[\]\\]/g,'\\$&'));
  return ws.length?esc(s).replace(new RegExp('('+ws.join('|')+')','ig'),'<mark>$1</mark>'):esc(s);
}
function hqTicketKey(k){
  const t=TEAM?[...TEAM.people.flatMap(p=>p.tickets||[]),...(TEAM.unassigned||[])].find(x=>String(x.key).replace(/^[A-Z]+-/,'')===String(k)):null;
  return t?t.key:String(k);
}
// ce que la ligne choisie ouvre, écrit au pied de la palette
function hqGo(r){
  if(!r)return '';
  if(r.href)return 'Ouvrir la page dans Kronn';
  if(r.g==='Tickets')return 'Ouvrir '+hqTicketKey(r.k)+' dans le Kanban';
  if(r.g==='PR')return 'Ouvrir la PR '+r.k;
  if(/étage$/.test(r.g))return 'Aller au '+r.g;
  const c=r.who&&byKey[r.who];return c?'La fiche de '+c.name:'Ouvrir';
}
function hqRow(r,i,q){
  const c=r.who&&byKey[r.who], cat=r.cat&&TCAT[r.cat], rv=r.rev&&TK_REV[r.rev], pic=c?portraitUrl(c):'';
  const lead=r.g==='Personnes'?(pic?`<img class="a" src="${pic}" alt="">`:'<span class="ag">👤</span>'):r.fam?`<span class="ag">${esc(String(r.k).split(' ')[0])}</span>`:`<span class="k">${esc(r.k)}</span>`;
  const title=hqWho(r)?hqMark(r.g==='Personnes'?r.k:String(r.k).replace(/^\S+\s/,''),q)+(r.txt?`<small>${esc(r.txt)}</small>`:''):hqMark(r.txt,q);
  const side=(/étage$/.test(r.g)?`<span class="c fl">${esc(r.g.replace(' étage',''))}</span>`:'')+
    (cat?`<span class="c" style="background:${cat.c};color:${hudInk(cat.c)}">${esc(cat.t)}</span>`:'')+(rv?`<span class="c" style="background:${rv[1]};color:${hudInk(rv[1])}">${esc(rv[0])}</span>`:'')+
    (c&&!hqWho(r)&&pic?`<img class="a" src="${pic}" alt="" title="${esc(c.name)}">`:'');
  const a=`class="pq-r${i===HQ.i?' on':''}" id="sr-${i}" role="option" aria-selected="${i===HQ.i}" data-qi="${i}"`;
  const body=`${lead}<span class="t">${title}</span><span class="s">${side}</span>`;
  return r.href?`<a ${a} href="${esc(r.href)}" target="_blank" rel="noopener">${body}</a>`:`<div ${a}>${body}</div>`;
}
// les derniers résultats ouverts (ce navigateur) : on les retrouve par une nouvelle recherche, rien n'est gardé d'autre
const hqRecent=()=>{const v=pref('immb:recherche',[]);return Array.isArray(v)?v.filter(x=>x&&x.q&&x.g).slice(0,HQ_RECENT):[];};
function hqRemember(r){
  const g=hqGroup(r), c=r.who&&byKey[r.who];
  const q=hqWho(r)&&c?c.name:r.href?r.txt:String(r.k), l=r.g==='Tickets'?hqTicketKey(r.k):hqWho(r)&&c?c.name:r.href?clip(r.txt,24):String(r.k);
  setPref('immb:recherche',[{g,k:String(r.k),q,l},...hqRecent().filter(x=>!(x.g===g&&x.k===String(r.k)))].slice(0,HQ_RECENT));
}
function hqJump(){
  const fls=floorsOn().slice().sort((a,b)=>a-b);
  const rec=hqRecent();
  return `<div class="pq-g"><h4><span class="e">🛗</span>Aller à un étage</h4><div class="pq-fl">${fls.map(n=>hudBtn(n===FLOOR?'cur':'',
      `<b>${esc(ETAGES[n].n)}</b><span>${esc(ETAGES[n].nom)}</span>`,`data-qfl="${n}" title="${esc(hudFloorName(n))}"`)).join('')}</div></div>`+
    (rec.length?`<div class="pq-g"><h4><span class="e">🕘</span>Récemment ouverts</h4><div class="pq-rec">${rec.map((x,i)=>hudBtn('',esc(x.l||x.k),`data-qrec="${i}" title="${esc(x.g)}"`)).join('')}</div></div>`:'');
}
// tout sauf le champ (la frappe et le curseur restent) ; SR_ROWS suit l'ordre affiché, comme la fenêtre ⌘K
function hqFill(){
  const box=document.getElementById('immb-q');if(!box)return;
  const dyn=box.querySelector('.pq-dyn'), q=HQ.q, G=q.trim()?hqGroups(q):{}, all=Object.values(G).reduce((n,l)=>n+l.length,0);
  if(HQ.tab!=='Tout'&&!G[HQ.tab])HQ.tab='Tout';
  SR_ROWS=[];
  const grp=g=>{const list=G[g];if(!list)return '';
    const per=HQ.tab==='Tout'?HQ_PER:HQ_TAB, more=list.length-per;
    return `<div class="pq-g"><h4><span class="e">${HQ_ICO[g]||'•'}</span>${esc(g)}<b>${list.length}</b>${more>0&&HQ.tab==='Tout'?hudBtn('pq-more','+ '+more,`data-qtab="${esc(g)}" title="Tout voir : ${esc(g)}"`):''}</h4>`+
      list.slice(0,per).map(r=>hqRow(r,SR_ROWS.push(r)-1,q)).join('')+(more>0&&HQ.tab!=='Tout'?`<div class="pq-none">et ${more} de plus : précise ta recherche</div>`:'')+`</div>`;};
  let body;
  if(!q.trim())body=`<div class="pq-colm"><div class="pq-none big">Un ticket (7637), une PR (#2012), un prénom, un agent, une page Kronn ou un étage.</div></div><div class="pq-colm">${hqJump()}</div>`;
  else if(!all)body=`<div class="pq-colm"><div class="pq-none big">Rien pour « ${esc(q)} »</div></div><div class="pq-colm">${hqJump()}</div>`;
  else if(HQ.tab!=='Tout')body=`<div class="pq-colm one">${grp(HQ.tab)}</div>`;
  else body=`<div class="pq-colm">${HQ_LEFT.map(grp).join('')}</div><div class="pq-colm">${HQ_RIGHT.map(grp).join('')}${hqJump()}</div>`;
  HQ.i=Math.min(HQ.i,Math.max(0,SR_ROWS.length-1));
  const tabs=all?[['Tout',all],...[...HQ_LEFT,...HQ_RIGHT].filter(g=>G[g]).map(g=>[g,G[g].length])]:[];
  dyn.innerHTML=(tabs.length?`<div class="pq-tabs">${tabs.map(([t,n])=>hudBtn(t===HQ.tab?'on':'',`${esc(t)}<b>${n}</b>`,`data-qtab="${esc(t)}" aria-pressed="${t===HQ.tab}"`)).join('')}</div>`:'')+
    `<div class="pq-body${HQ.tab!=='Tout'&&all?' one':''}" role="listbox" id="pq-list" aria-label="Résultats">${body}</div>`+
    `<div class="pq-foot"><span><kbd>↑</kbd><kbd>↓</kbd>choisir</span><span class="w"><kbd>Tab</kbd>groupe suivant</span><span><kbd>Entrée</kbd>ouvrir</span>`+
    `<span class="w"><kbd>⇧</kbd><kbd>Entrée</kbd>sur le plan</span><span><kbd>Échap</kbd>fermer</span>${SR_ROWS.length?`<span class="go">▶ ${esc(hqGo(SR_ROWS[HQ.i]))}</span>`:''}</div>`;
  if(typeof pixHtml==='function')pixHtml(dyn);
  hqMark1();
}
// la ligne choisie, sans tout redessiner (↑ ↓ gardent le défilement)
function hqMark1(){
  const box=document.getElementById('immb-q');if(!box)return;
  for(const el of box.querySelectorAll('.pq-r')){const on=+el.dataset.qi===HQ.i;el.classList.toggle('on',on);el.setAttribute('aria-selected',String(on));if(on&&el.scrollIntoView)el.scrollIntoView({block:'nearest'});}
  const go=box.querySelector('.pq-foot .go');if(go)go.textContent='▶ '+hqGo(SR_ROWS[HQ.i]);
  const inp=box.querySelector('input');if(inp)inp.setAttribute('aria-activedescendant',SR_ROWS.length?'sr-'+HQ.i:'');
}
function hqMove(d){if(!SR_ROWS.length)return;HQ.i=(HQ.i+d+SR_ROWS.length)%SR_ROWS.length;hqMark1();}
// Tab : la première ligne du groupe suivant (⇧ Tab : du précédent)
function hqNextGroup(back){
  if(!SR_ROWS.length)return;
  const starts=SR_ROWS.map((r,i)=>i&&hqGroup(SR_ROWS[i-1])===hqGroup(r)?-1:i).filter(i=>i>=0);
  const cur=starts.filter(s=>s<=HQ.i).pop()||0, k=starts.indexOf(cur);
  HQ.i=starts[(k+(back?starts.length-1:1))%starts.length];hqMark1();
}
// un lien de page Kronn : le pont l'ouvre depuis le clic (lien encore dans la page), la palette se ferme ensuite
function hqPick(r,plan){
  if(!r)return;
  hqRemember(r);
  if(r.href){if(!plan)srOpen(r,false);setTimeout(hqClose);return;}
  hqClose();srOpen(r,plan);
}
function hqOpenRecent(x){
  const r=srFind(x.q).find(y=>hqGroup(y)===x.g&&String(y.k)===x.k);
  if(r){SR_ROWS=[r];HQ.i=0;hqPick(r,false);return;}
  const inp=document.querySelector('#immb-q .pq-f input');HQ.q=x.q;HQ.tab='Tout';HQ.i=0;if(inp)inp.value=x.q;hqFill(); // disparu des données : la recherche reste à l'écran
}
function hqOpen(){
  if(TV||document.querySelector('.bp-modal'))return;
  if(HUD.menu)hudMenuSet(false);if(HUD.panel)hudClose(); // une seule fenêtre à la fois : le panneau ouvert ou le menu se ferment
  HQ.open=true;HQ.tab='Tout';HQ.i=0;
  let bg=document.getElementById('immb-qbg');
  if(!bg){bg=document.createElement('div');bg.id='immb-qbg';bg.addEventListener('click',hqClose);document.body.appendChild(bg);}
  let box=document.getElementById('immb-q');
  if(!box){box=document.createElement('div');box.id='immb-q';box.className='hb-win';box.setAttribute('role','search');box.setAttribute('aria-label','Chercher dans le bureau');
    box.innerHTML=`<div class="pq-in"><span class="e" aria-hidden="true">🔍</span><label class="pq-f"><input type="text" role="combobox" aria-expanded="true" aria-controls="pq-list" aria-label="Chercher" autocomplete="off" spellcheck="false">`+
      `<small>Ticket, PR, prénom, agent, étage</small></label>${hudBtn('immb-x','×','data-qclose="1" title="Fermer (Échap)" aria-label="Fermer"')}</div><div class="pq-dyn"></div>`;
    document.body.appendChild(box);
    const inp=box.querySelector('input');
    inp.addEventListener('input',()=>{HQ.q=inp.value;HQ.i=0;hqFill();});
    inp.addEventListener('keydown',hqInputKey);
    box.addEventListener('click',hqClick);
    if(typeof pixHtml==='function')pixHtml(box.querySelector('.pq-in'));}
  const inp=box.querySelector('input');inp.value=HQ.q;
  document.body.classList.add('immb-q');box.classList.add('on');bg.classList.add('on');
  hqFill();
  inp.focus({preventScroll:true});if(inp.select)inp.select();
}
function hqClose(){
  if(!HQ.open)return;HQ.open=false;
  document.getElementById('immb-q')?.classList.remove('on');document.getElementById('immb-qbg')?.classList.remove('on');
  document.body.classList.remove('immb-q');
}
function hqInputKey(e){
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();hqMove(e.key==='ArrowDown'?1:-1);}
  else if(e.key==='Tab'&&SR_ROWS.length){e.preventDefault();hqNextGroup(e.shiftKey);}
  else if(e.key==='Enter'){e.preventDefault();hqPick(SR_ROWS[HQ.i],e.shiftKey);}
}
function hqClick(e){
  const t=e.target.closest('[data-qi],[data-qtab],[data-qfl],[data-qrec],[data-qclose]');if(!t)return;
  if(t.dataset.qi!=null){const r=SR_ROWS[+t.dataset.qi];HQ.i=+t.dataset.qi;
    if(r&&r.href){hqRemember(r);setTimeout(hqClose);return;} // le lien s'ouvre de lui-même
    e.preventDefault();hqPick(r,e.shiftKey);}
  else if(t.dataset.qtab){HQ.tab=t.dataset.qtab;HQ.i=0;hqFill();document.querySelector('#immb-q input')?.focus({preventScroll:true});}
  else if(t.dataset.qfl!=null){hqClose();immB.floor(+t.dataset.qfl);}
  else if(t.dataset.qrec!=null){const x=hqRecent()[+t.dataset.qrec];if(x)hqOpenRecent(x);}
  else if(t.dataset.qclose)hqClose();
  e.stopPropagation();
}
// avant les touches du HUD (85-hud.js, posées au démarrage) : la palette ouverte garde le clavier
addEventListener('keydown',e=>{
  if(!HQ.open)return;
  if(e.key==='Escape'){e.preventDefault();e.stopImmediatePropagation();hqClose();return;}
  const inp=document.querySelector('#immb-q input');
  if(!inp||e.target===inp||e.metaKey||e.ctrlKey||e.altKey)return;
  const b=e.target&&e.target.closest&&e.target.closest('#immb-q .hb-btn');
  if(b&&(e.key==='Enter'||e.key===' ')){e.preventDefault();e.stopImmediatePropagation();b.click();return;}
  if(e.key==='Tab')return;
  e.stopImmediatePropagation();inp.focus({preventScroll:true}); // une lettre tapée ailleurs dans la palette va au champ
},true);
immB.register('recherche',{title:'Chercher',icon:'🔍',action(){if(HQ.open)hqClose();else hqOpen();}});
