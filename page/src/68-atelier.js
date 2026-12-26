// ---------- 1er étage : l'atelier d'implémentation (#76, #125) ----------
// Un bureau par ticket sur la chaîne de postes (models.impl_chain, 3 en parallèle) et, au mur, le tableau postes × tickets.
// L'étage ne traite que l'implémentation, la PR et ses retours : ni CI, ni env, ni déploiement (le RDC s'en charge).
// Données : dataset atelier (workflows/atelier_snapshot.py, cron live) ; démo : atelierDemo(). Un ticket à plusieurs
// dépôts occupe un bureau par dépôt ; un run en échec reste dans « En panne » : relancer le ticket le reprend là. Onglets d'étage au-dessus
// du plan ; sur le 1er, la toile prend la taille de l'étage (AT_W × AT_H) et le panneau montre les bureaux et leur fiche.
// d : ce que fait le poste, en une phrase ; « Comment lire le plan » (46-legende.js) la montre, un poste ajouté y apparaît
const AT_POSTES=[
  {k:'cadrage',i:'📋',n:'Plan',d:'lit le ticket, trouve où le changement passe et comment le dépôt fait, propose les lots'},
  {k:'gate',i:'✋',n:'Ton plan',gate:true,d:'tu valides le plan avant le code'},
  {k:'code',i:'⌨',n:'Code',d:'écrit le changement, lot par lot'},{k:'regles',i:'📏',n:'Règles',d:'passe les règles du dépôt'},
  {k:'securite',i:'🔒',n:'Sécurité',d:'cherche les failles du changement'},{k:'tests',i:'🧪',n:'Tests',d:'écrit et lance les tests'},
  {k:'perf',i:'⚡',n:'Perf·a11y',d:'vérifie la performance et l\'accessibilité'},
  {k:'besoin',i:'🎯',n:'Besoin',d:'confronte le diff aux exigences du ticket'},{k:'doc',i:'📚',n:'Doc',bureau:false,d:'vérifie que la doc a suivi'},
  {k:'pr',i:'📤',n:'PR',d:'pousse la branche et ouvre la PR brouillon'},{k:'revue_pr',i:'👀',n:'Revue PR',d:'fait la revue de la PR'},
  {k:'retours',i:'💬',n:'Retours',d:'traite les commentaires de la revue'}];
const AT_ST={ok:[ST_VIF.ok,'validé'],run:[ST_VIF.info,'en cours'],bloq:[ST_VIF.err,'bloquant'],avis:[ST_VIF.warn,'avis'],wait:[WAIT_BG,'t\'attend'],
  skip:[ST_FONCE.idle,'sauté'],err:[ST_VIF.err,'en panne'],rep:['#6fae8c','fait avant la reprise']};
// cause d'une panne (atelier_snapshot.py : cause_type) : son icône, son nom et ce qu'il faut faire
const AT_CAUSE={garde_fou_docs:['🛡','garde-fou docs de Kronn'],delai:['⏱','délai dépassé'],agent:['🔌','agent ou API indisponible'],script:['📜','script en erreur'],autre:['❔','autre']};
function atConseil(p){
  const t=p&&p.cause_type;
  if(t==='garde_fou_docs')return p.docs_ok?'Le travail est commité : Kronn a refusé un fichier de doc après coup. Relance le ticket en reprise : le Code retrouve ses lots déjà faits et passe vite aux contrôles.'
    :'Kronn a refusé un fichier de doc avant la fin du Code. Relance le ticket en reprise : le Code reprend ses lots là où il en était.';
  if(t==='delai')return 'Le run a dépassé sa durée permise (coupure réseau, agent figé…). Relance le ticket : la chaîne reprend au poste arrêté.';
  if(t==='agent'){const c=svClaudeNow(T); // 48-statuts.js : la page de statut de Claude à l'heure affichée
    return c?'Claude signale un incident depuis '+hm(ms(c.from))+' (« '+c.name+' ») : ce n\'est pas le ticket. Attends la fin de l\'incident, puis relance le ticket.'
      :'L\'agent ou l\'API n\'a pas répondu (quota, réseau, service en panne). Attends qu\'il revienne, puis relance le ticket.';}
  if(t==='script')return 'Un script de la chaîne a échoué : lis l\'étape dans Kronn avant de relancer.';
  return 'Lis l\'étape en échec dans Kronn avant de relancer le ticket.';
}
const atCauseTxt=p=>p&&p.cause?(AT_CAUSE[p.cause_type]||AT_CAUSE.autre)[0]+' '+p.cause:'';
// « Comment lire le plan » au 1er (46-legende.js) : la légende sous le plan, puis les onglets ; les postes viennent d'AT_POSTES
const AT_HELP={bar:()=>legSwatches(AT_ST)+'<span>🧯 fumée : poste en panne</span>',postes:()=>[['',AT_POSTES]],
  qui:'<p><b>Agents</b> : un par poste, en hologramme bleu, casque jaune et gilet orange ; ceux des côtés sont de profil, tournés vers le tapis.</p><p><b>Bernard</b> n\'entre par la sortie que pour une livraison : il prend le ticket sur sa palette et le pose à la trappe d\'entrée, ou emporte le carton qui sort.</p><p>Un agent en gris pâle : son poste attend, personne n\'y travaille en ce moment (au RDC, la couleur d\'un hologramme dit sa famille, pas son activité).</p>'+
    '<p><b>Le boss</b>, à son bureau dans le couloir, va devant le bureau qui attend ta décision.</p><p><b>Le pompier</b> vient quand un poste est en panne ; le soir, <b>l\'agent d\'entretien</b> passe.</p>',
  ou:'<p><b>Trois bureaux</b> côte à côte : un ticket par bureau, trois à la fois ; le nom du bureau est au milieu de son tapis.</p><p><b>Le tapis en U</b> : le carton entre par la trappe verte en bas à gauche, monte, longe le fond et ressort par la trappe sombre en bas à droite ; deux postes de chaque côté, six au fond.</p>'+
    '<p><b>Le grand tableau</b> de l\'orchestrateur, en haut : le poste, le tour et les jetons de chaque bureau.</p><p><b>Le couloir</b>, de gauche à droite : l\'entrepôt (une palette par ticket en attente, en rouge ceux en panne, à relancer), « Runs du jour », le boss, le café, les canapés, la sortie.</p>'+
    '<p><b>Les fenêtres</b> : la rue d\'en face ; en bas, le métro aérien : une rame orange pour une mise en prod, à liseré vert pour une PR mergée (clic : sa fiche).</p>',
  moments:'<p><b>✋ Une gate</b> : ton plan (avec ce que j\'ai compris), la relecture de la PR ; le boss va devant le bureau.</p><p><b>🚨 L\'escalade</b> : après trois tours, la chaîne demande un humain (gyrophare au bas du U).</p>'+
    '<p><b>↩ Retour au code</b> : un contrôle a bloqué, le carton recule.</p><p><b>🧯 Une panne</b> : un poste a échoué, le pompier arrive.</p>'};
const AT_TS=32, AT_W=40*AT_TS;
// hauteur de chaque étage en cases (une rangée de pièces et un couloir) : chaque 68-*.js y pose la sienne ; AT_H suit l'étage
// affiché (setFloor), 27 cases par défaut (les Combles)
const AT_ROWS={};
let AT_H=27*AT_TS;
const atRows=f=>AT_ROWS[f]||27;
// le 1er : trois bureaux d'une rangée (cases 2 à 13) et le couloir dessous ; la chaîne en fait tourner autant (impl_chain.json)
AT_ROWS[1]=17;
const AT_NB=3, atNone=()=>Array(AT_NB).fill(null);
let FLOOR=0, ATELIER=null, ATSEL=null;
{const f=+prefStr('floor','0');FLOOR=f===1||f===-1||f===2||f===3||f===4?f:0;} // -1 : la caserne Support (68-caserne.js) ; 3 : les retours de PR (68-retours.js)
function readAtelier(src){
  try{
    if(!src||!src.datasets)return null;
    let d=src.datasets.atelier;
    if(d&&d.current!==undefined)d=d.current;
    if(typeof d==='string')d=JSON.parse(d);
    return d&&Array.isArray(d.rooms)?atLegacy(d):null;
  }catch(e){return null;}
}
// postes retirés (schéma et patterns fondus dans le poste Plan, revue croisée retirée) : un run d'avant qui y est encore
// est ramené au poste voisin ; ses états pour ces postes sont ignorés (on ne parcourt qu'AT_POSTES)
const AT_OLD={schema:'cadrage',patterns:'cadrage',revue:'besoin'};
function atLegacy(d){
  for(const o of [...d.rooms,...(d.pannes||[]),...(d.events||[])])if(o&&AT_OLD[o.poste])o.poste=AT_OLD[o.poste];
  return d;
}
// démo : les trois bureaux occupés, deux tickets dans la file (équipe fictive, dépôts dm/*)
function atelierDemo(){
  const ok=n=>Object.fromEntries(AT_POSTES.slice(0,n).map(p=>[p.k,'ok'])), at=h=>new Date(DAY0+h*3600e3).toISOString();
  return {generated_at:at(11),rooms:[
    {run:'demo-a1',ticket:'DM-7305',title:'Lien « Gérer mon consentement » dans le pied de page',repo:'dm/site',poste:'gate',gate:'gate_plan',
     states:{...ok(1),gate:'wait'},tour:null,tok:97e3,since:at(9.2),note:'✋ ton plan'},
    {run:'demo-a2',ticket:'DM-7911',title:'Passer les tests du site sur la nouvelle version du framework',repo:'dm/site',poste:'code',
     states:{cadrage:'rep',gate:'rep',code:'run'},tour:'1/3',tok:64e3,since:at(9.6),lot:'essai 2/3',etape:'code',act:{cat:'Read',n:142,at:at(10.998)},
     reprise:{poste:'code',de:'demo-a2-0',panne:'code',cause:'délai dépassé, arrêté par Kronn (2 h 10 pour 2 h 00 permises)',cause_type:'delai'},
     fait:atDemoFait(at,'a2')},
    {run:'demo-a3',ticket:'DM-7854',title:'Retirer un attribut codé en dur du bloc média',repo:'dm/site',poste:'code',back:true,
     states:{...ok(4),securite:'bloq',code:'run'},tour:'2/3',tok:121e3,since:at(8.4),note:'🔒 bloquant → retour au code',etape:'code',act:{cat:'Execute',n:56,at:at(11-12/3600)},
     fait:atDemoFait(at,'a3')}],
    queue:[{run:'demo-q1',ticket:'DM-7606',since:at(10.5)},{run:'demo-q2',ticket:'DM-7948',since:at(10.8)}],
    livres:3,jour:{tickets:7,cours:3,sortis:3,pannes:1,reprises:0,tok:474e3},runs:atDemoRuns(at),pannes:[{run:'demo-p1',ticket:'DM-7702',title:'Bandeau d\'alerte sur les pages direct',repo:'dm/api',poste:'securite',since:at(8.1),
      cause:'garde-fou docs de Kronn : docs/cache.md refusé (une suite de caractères qui ressemble à un secret)',cause_type:'garde_fou_docs',docs_ok:true}]};
}
// « 👁 Ce qu'il fait » de la démo (contenus fictifs) : a3 au Code, lu par le lecteur Claude Code, après le bloquant de la
// Sécurité ; a2 au Code avec un agent sans lecteur (niveau 1 seul) ; ctrl : a2 aux contrôles
function atDemoFait(at,k){
  const s=x=>at(11-x/3600), A=l=>l.map(([x,c,t])=>[s(x),c,t]);
  if(k==='a2')return {ag:'Codex',lu:false,poste:'code',k:{cat:'Read',n:142,at:s(7)},diff:{n:3,plus:61,moins:40,encours:3,commits:[],
    l:[['tests/bootstrap.php',12,9,40],['phpunit.xml.dist',6,6,410],['composer.json',3,3,1210]]}};
  if(k==='ctrl')return {ag:'ClaudeCode',lu:true,poste:'regles',k:{cat:'Agent',n:8,at:s(9)},sous:[
    {poste:'regles',modele:'sonnet',n:41,at:s(9),a:[s(9),'recherche','->getContainer('],p:'Deux appels à l\'ancien conteneur restent dans les tests fonctionnels.'},
    {poste:'securite',modele:'opus',n:14,at:s(290),a:[s(290),'rapport','.kronn/chaine/rapports/securite.json'],p:'Aucune faille : ni entrée utilisateur ni dépendance touchée.'},
    {poste:'besoin',modele:'sonnet',n:27,at:s(22),a:[s(22),'lecture','docs/montee-de-version.md'],p:'5 exigences sur 6 couvertes, je cherche la dernière dans le diff.'},
    {poste:'doc',modele:'sonnet',n:12,at:s(140),a:[s(140),'rapport','.kronn/chaine/rapports/doc.json'],p:'docs/montee-de-version.md cite encore l\'ancienne version : un avis.'}]};
  return {ag:'ClaudeCode',lu:true,poste:'code',k:{cat:'Execute',n:56,at:s(12)},
    diff:{n:7,plus:142,moins:18,encours:3,commits:[[s(1700),'feat(bloc-media)']],l:[['tests/Block/MediaBlockTest.php',58,0,31],['templates/blocks/media.html.twig',4,4,140],
      ['src/Block/MediaBlock.php',44,12,243],['src/Player/PlayerOptions.php',19,2,1905],['docs/blocs.md',9,0,1960],['translations/messages.fr.yaml',5,0,2010],['config/blocks.yaml',3,0,2050]]},
    d:{depuis:s(2810),compte:{lecture:23,recherche:14,modification:9,commande:10},actions:A([[12,'commande','phpunit'],[31,'modification','tests/Block/MediaBlockTest.php'],
      [66,'lecture','tests/Block/MediaBlockTest.php'],[101,'commande','phpstan'],[140,'modification','templates/blocks/media.html.twig'],[179,'recherche','data-autoplay'],
      [204,'lecture','templates/blocks/media.html.twig'],[243,'modification','src/Block/MediaBlock.php'],[291,'lecture','src/Block/MediaBlock.php'],[328,'commande','git log']]),
      phrases:['Le lot 2 retire data-autoplay du gabarit : le bloc lit maintenant l\'option du lecteur.','phpstan passe sans erreur sur les 3 fichiers du lot.',
        'Je relance les tests du bloc média avant de commiter le lot 2.']},
    fini:{poste:'securite',ag:'ClaudeCode',lu:true,rapport:{statut:'a_corriger',at:s(1720),n:{bloquant:1,avis:1},
      resume:'L\'attribut retiré était écrit en dur ; l\'option qui le remplace arrive du back-office et s\'affiche brute dans le gabarit.',
      constats:[['bloquant','media.html.twig:14','valeur de l\'option affichée avec |raw','l\'échapper avec |e(\'html_attr\')'],['avis','PlayerOptions.php:31','liste des valeurs permises ouverte','la fermer (autoplay, muted, loop)']]},
      d:{compte:{lecture:9,recherche:6,commande:3},actions:A([[1720,'rapport','.kronn/chaine/rapports/securite.json'],[1745,'lecture','templates/blocks/media.html.twig'],
        [1790,'recherche','|raw'],[1830,'lecture','src/Player/PlayerOptions.php']])}}};
}
// les runs de la chaîne de la démo, datés par des étapes d'une demi-heure (le rejeu des jetons) : un par bureau (en cours
// jusqu'au relevé de 11 h), la file, la panne et les trois sorties de atDemoEvents ; leurs jetons font ceux du jour
function atDemoRuns(at){
  const mk=(run,s,e,tok,status)=>{const n=Math.max(1,Math.round((e-s)/.5)), w=(e-s)/n, live=status==='Running', per=Math.round(tok/n);
    return {run,wf:'demo',status,start:at(s),end:live?null:at(e),tok,steps:Array.from({length:n},(_,k)=>({n:'etape'+(k+1),s:live&&k===n-1?'Running':'Success',at:at(s+k*w),ms:live&&k===n-1?0:Math.round(w*36e5),tok:k===n-1?tok-per*(n-1):per}))};};
  return [mk('demo-a1',9.2,11,97e3,'Running'),mk('demo-a2',9.6,11,64e3,'Running'),mk('demo-a3',8.4,11,121e3,'Running'),
    {run:'demo-q1',wf:'demo',status:'Pending',start:at(10.5),end:null,tok:0,steps:[]},{run:'demo-q2',wf:'demo',status:'Pending',start:at(10.8),end:null,tok:0,steps:[]},
    mk('demo-p1',7.3,8.1,40e3,'Failed'),mk('demo-l0',7.1,8.6,50e3,'Success'),mk('demo-l1',8.4,9.9,48e3,'Success'),mk('demo-l2',9.1,10.6,54e3,'Success')];
}
const atelierOn=()=>!!(CFG.atelier||DEMO);
// workflows de l'étage (modèles impl*, CFG.atelier_wf) : leurs runs, et les sous-runs qu'ils lancent (revue de la PR),
// quittent le RDC (setData) ; leurs gates ne sont pas comptées chez le boss et « Nouvel agent » ne les propose pas
const atWf=w=>!!w&&(CFG.atelier_wf||[]).includes(String(w).slice(0,8));
function atelierRunIds(runs){
  const ids=new Set((runs||[]).filter(r=>atWf(r.wf)).map(r=>r.run));
  for(let n=-1;n!==ids.size;){n=ids.size;for(const r of runs)if(!ids.has(r.run)&&(ids.has(r.parent)||ids.has(r.tby)))ids.add(r.run);}
  return ids;
}
// poste ou étape où un run en échec s'est arrêté : nom du poste, sinon celui de l'étape du parent
const AT_STEP={prepare:'Préparation',orchestrateur_plan:'Plan de l\'orchestrateur',orchestrateur:'Orchestrateur',livraison:'PR',publication:'Publication',
  controles:'Contrôles',ticket:'Lecture du ticket',dossier:'Dossier',aiguillage:'Aiguillage',compris:'Ce que j\'ai compris',questions:'Questions',mode:'Mode'};
const atStepName=k=>{const p=AT_POSTES.find(x=>x.k===k);return p?p.i+' '+p.n:AT_STEP[k]||k||'?';};
// ce que fait l'agent au travail (act du relevé : last_activity de Kronn) ; en direct seulement : le relevé dit ce qu'il
// fait maintenant, pas à l'heure du rejeu. Sans action depuis AT_STALE, la bulle passe au jaune.
const AT_ACT={Read:['📖','lit un fichier'],Execute:['⌨','lance une commande'],Edit:['✏','écrit un fichier'],Write:['✏','écrit un fichier'],Search:['🔎','cherche']};
const AT_STALE=5*60e3;
function atAct(r){const a=r&&r.act, g=ATELIER&&ATELIER.generated_at;if(!a||!a.at||!g||Math.abs(T-Date.parse(g))>180e3)return null;
  const age=Math.max(0,T-Date.parse(a.at)), [ico,txt]=AT_ACT[a.cat]||['⚙','travaille'];return {ico,txt,n:a.n||0,age,stale:age>AT_STALE};}
const atActBubble=a=>a.stale?'⏳ rien depuis '+Math.floor(a.age/60e3)+' min':a.txt2||a.ico+' '+a.n+' action'+(a.n>1?'s':'');
// « 👁 Ce qu'il fait » (66-fait.js) : le fait du bureau, en direct seulement (comme atAct)
const AT_CTRL=['regles','securite','tests','perf','besoin','doc'];
const atFait=r=>r&&r.fait&&faNear(ATELIER)?r.fait:null;
const atCtrlPostes=()=>AT_POSTES.filter(p=>AT_CTRL.includes(p.k));
// la bulle d'un agent du bureau : le compteur de Kronn (atAct) et son texte selon « Ce qu'il fait » (carnet, phrase lue,
// fichiers modifiés) ; aux contrôles, une bulle par sous-agent lu, sinon « n/m rapports rendus » au poste du run
function atActFor(r,k){
  const f=atFait(r), a=atAct(r);
  if(f&&r.etape==='controles'&&AT_CTRL.includes(k)){
    const x=(f.sous||[]).find(y=>y.poste===k), st=r.states||{};
    if(x&&st[k]==='run'){const age=x.at?Math.max(0,T-Date.parse(x.at)):a?a.age:0;
      return {ico:'👥',txt:'',n:x.n||0,age,stale:age>AT_STALE,txt2:x.p?'« '+faShort(x.p)+' »':null};}
    if(!(f.sous||[]).length&&r.poste===k&&a){const ks=AT_CTRL.filter(c=>st[c]);return {...a,txt2:'👥 '+ks.filter(c=>st[c]!=='run').length+'/'+ks.length+' rapports rendus'};}
    return null;
  }
  if(r.poste!==k||!a)return null;
  const t=f&&(!f.poste||f.poste===k)?faBulle(f):null;return t?{...a,txt2:t}:a;
}
// la section « Ce qu'il fait » de la fiche d'un agent : au travail, aux contrôles (un sous-agent par poste), ou poste fini
function atFaitAgent(r,k){
  const f=atFait(r);if(!f)return '';
  if(r.etape==='controles'&&AT_CTRL.includes(k)&&(r.states||{})[k])return faitSousHtml(f,atCtrlPostes(),r.states,k);
  if(f.fini&&f.fini.poste===k)return faitRapportHtml(f.fini);
  return r.poste===k&&(f.ag||f.diff||f.carnet)?faitHtml(f):'';
}
const atAgo=ms=>ms<60e3?'il y a '+Math.round(ms/1e3)+' s':'il y a '+Math.floor(ms/60e3)+' min';
// l'orchestrateur, hors des postes : il vient dans le bureau pendant ses étapes (un bureau sans poste en cours paraissait vide)
const AT_ORCH={orchestrateur_plan:'🧠 l\'orchestrateur écrit le plan',orchestrateur:'🧠 l\'orchestrateur décide : livrer ou renvoyer au code'};
// les bureaux : en direct, ceux du relevé ; en rejeu, l'étage reconstruit à l'heure du curseur (atRoomsAt)
const atLive=()=>typeof mode==='undefined'||mode==='live'||(typeof SCENE_DEMO!=='undefined'&&!!SCENE_DEMO); // une scène de la galerie joue sur sa copie
const atRooms=()=>(atLive()?((ATELIER&&ATELIER.rooms)||[]):atRoomsAt(T)).slice(0,AT_NB);
// l'étage à l'heure t, d'après les moments datés du relevé (atEvents, 24 h) : un ticket occupe un bureau de son arrivée à
// sa sortie (ou sa panne) ; son carton est au dernier poste commencé, une gate ouverte t'attend jusqu'à l'étape suivante ;
// un ticket encore là garde ce que le relevé en sait (titre, dépôt, jetons)
function atRoomsAt(t){
  const by={}, now={}, later=new Set();
  for(const r of (ATELIER&&ATELIER.rooms)||[])now[r.run]=r;
  for(const e of atEvents()){const a=ms(e.t);if(!a)continue;if(a>t){later.add(e.run);continue;}(by[e.run]||(by[e.run]={e:[],b:e})).e.push(e);}
  const out=[];
  for(const [run,{e,b}] of Object.entries(by)){
    e.sort((x,y)=>ms(x.t)-ms(y.t));
    if(!e.some(x=>x.k==='arrive')||e.some(x=>x.k==='sort'||x.k==='panne'))continue;
    if(now[run]&&!later.has(run)){out.push(now[run]);continue;} // rien de plus tard : l'état du relevé, tel quel
    const base=now[run]||{run,ticket:b.ticket,title:b.title,repo:b.repo,tok:0}, last=e[e.length-1];
    const pos=e.filter(x=>x.k==='poste').pop(), poste=pos?pos.poste:base.poste||'cadrage', i=AT_POSTES.findIndex(p=>p.k===poste);
    const gate=last.k==='gate'?last.gate:null, states={};
    // à une gate, ce qui la précède est fait (tout le plan pour « ton plan », le poste en cours sinon)
    const done=gate?(gate==='gate_plan'?AT_POSTES.findIndex(p=>p.k==='gate'):i+1):i;
    AT_POSTES.forEach((p,k)=>{if(k<done)states[p.k]='ok';else if(k===i&&!gate)states[p.k]='run';});
    out.push({...base,run,poste:gate?'gate':poste,gate,back:last.k==='back',states,since:e.find(x=>x.k==='arrive').t,note:null});
  }
  const runs=atChainRuns(), g=ms((ATELIER||{}).generated_at)||t, near=releveNear(ATELIER,t);
  return out.sort((a,b)=>ms(a.since)-ms(b.since)).map(r=>near?r:atRoomAt(r,t,runs,g));
}
// ---------- les tableaux noirs en rejeu (audit produit F8) ----------
// En rejeu, ce qui est daté se recalcule à l'heure du curseur ; ce qui ne l'est pas garde la valeur du relevé, grisée et
// précédée de ⏱ (la légende « ⏱ = relevé de hh:mm » est au bout de la pastille du rejeu, replayMark). En direct, rien ne change.
const REL_INK='#8e9a90', relTxt=v=>'⏱'+v;
// à 3 min près de l'heure de son relevé (comme atAct), le relevé est l'état de l'heure du curseur : les tableaux de l'étage
// restent ceux du direct (une pause juste après le direct ne grise rien)
const RELEVE_NEAR=180e3, releveNear=(d,t)=>!!d&&Math.abs((t??T)-ms(d.generated_at))<=RELEVE_NEAR, boardLive=d=>atLive()||releveNear(d);
const tokK=n=>n>=1e6?(n/1e6).toFixed(1).replace('.',',')+' M':Math.round(n/1e3)+' k';
// un texte en morceaux [texte, couleur] à la suite, aligné à gauche
function atSegs(segs,x,y,font){for(const [s,c] of segs){atTxt(s,x,y,c,font,'left');ctx.font=font;x+=ctx.measureText(s).width;}}
// les runs de la chaîne (AT_RUNS, mis de côté par setData), datés par leurs étapes ; la démo a les siens (atelierDemo)
function atChainRuns(){
  const p=String(CFG.atelier_chain||''), l=p?AT_RUNS.filter(r=>String(r.wf||'').startsWith(p)):[];
  return l.length||!DEMO?l:(ATELIER&&ATELIER.runs)||[];
}
// jetons d'un run à l'heure t : son total une fois fini ; avant, ses étapes finies et, au prorata du temps, celle en cours
// (jusqu'à sa fin, ou jusqu'au relevé g si elle tournait encore) ; part : une étape en cours, le chiffre est approché (« ~ »)
function atRunTokAt(r,t,g){
  const s0=ms(r.start);if(!s0||s0>t)return {tok:0,part:false};
  if(!RUN_ACTIVE.includes(r.status)&&ms(r.end)&&ms(r.end)<=t)return {tok:+r.tok||0,part:false};
  let tok=0, part=false;
  for(const s of r.steps||[]){const a=ms(s.at), n=+s.tok||0;if(!a||a>t)continue;
    const e=RUN_ACTIVE.includes(s.s)?g:a+(+s.ms||0);
    if(e<=t)tok+=n;else{part=true;tok+=n*(t-a)/Math.max(1,e-a);}}
  return {tok,part};
}
// un bureau à l'heure t : ses jetons rejoués par les étapes de son run, sinon ceux du relevé (tokRel) ; le lot est celui du
// relevé, pas de l'heure t : la bulle retombe sur le poste, le grand tableau le montre en ⏱ (lotRel)
function atRoomAt(r,t,runs,g){
  const x=runs.find(y=>y.run===r.run), k=x&&atRunTokAt(x,t,g);
  return {...r,lot:null,lotRel:r.lot||null,...(k?{tok:Math.round(k.tok),tokPart:k.part}:{tokRel:true})};
}
// les moments datés ne couvrent que les 12 derniers runs de 24 h (atelier_snapshot.py), les chiffres du jour tous les runs
// depuis minuit : s'il y a moins de runs du jour dans les moments que de runs comptés (tickets + reprises), le compte
// rejoué serait faux, et le tableau garde le relevé. Sans chiffres du jour : 12 runs dans les moments, la limite est atteinte.
const AT_EV_RUNS=12;
function atDayCovered(){
  const d=ATELIER||{}, first={};
  if(!Array.isArray(d.events)&&!DEMO)return false;
  for(const e of atEvents()){const a=ms(e.t);if(a&&!(first[e.run]<=a))first[e.run]=a;}
  const n=Object.values(first).filter(a=>a>=DAY0).length;
  return d.jour?n>=(+d.jour.tickets||0)+(+d.jour.reprises||0):Object.keys(first).length<AT_EV_RUNS;
}
// « Runs du jour » à l'heure t, par ticket comme le relevé ; rel : tickets, sorties, pannes et reprises restent ceux du
// relevé (moments incomplets) ; tokRel : les jetons aussi (pas de runs datés)
function atJourAt(t){
  const j=(ATELIER&&ATELIER.jour)||{}, n=k=>+j[k]||0, runs=atChainRuns(), out={cours:atRoomsAt(t).length};
  if(atDayCovered()){
    const ev=atEvents().filter(e=>{const a=ms(e.t);return a>=DAY0&&a<=t;}), key=e=>(e.ticket||e.run)+'|'+(e.repo||'');
    const arr=ev.filter(e=>e.k==='arrive'), tk=new Set(arr.map(key));
    Object.assign(out,{tickets:new Set(ev.map(key)).size,reprises:arr.length-tk.size,sortis:new Set(ev.filter(e=>e.k==='sort').map(key)).size,
      pannes:new Set(ev.filter(e=>e.k==='panne').map(e=>e.run)).size});
  }else Object.assign(out,{tickets:n('tickets'),reprises:n('reprises'),sortis:n('sortis'),pannes:n('pannes'),rel:true});
  if(!runs.length)return Object.assign(out,{tok:n('tok'),tokRel:true});
  const g=ms((ATELIER||{}).generated_at)||t;let tok=0, part=false;
  for(const r of runs){if(ms(r.start)<DAY0)continue;const k=atRunTokAt(r,t,g);tok+=k.tok;part=part||k.part;}
  return Object.assign(out,{tok,part});
}
// l'entrepôt à l'heure t : en file, les runs commencés dont la première étape n'a pas commencé (sans runs datés : ceux du
// relevé déjà là) ; en panne, les pannes datées que rien n'a reprises depuis, la plus récente d'abord
function atQueueAt(t){
  const d=ATELIER||{}, ev=atEvents(), runs=atChainRuns();
  if(!runs.length)return (d.queue||[]).filter(x=>ms(x.since)<=t);
  return runs.filter(r=>{const s=ms(r.start), e=RUN_ACTIVE.includes(r.status)?Infinity:ms(r.end)||Infinity, a=(r.steps||[]).map(x=>ms(x.at)).filter(Boolean);
    return s&&s<=t&&e>t&&!(a.length&&Math.min(...a)<=t);}).sort((a,b)=>ms(a.start)-ms(b.start))
    .map(r=>(d.queue||[]).find(x=>x.run===r.run)||{run:r.run,ticket:(ev.find(e=>e.run===r.run)||{}).ticket||'...',since:r.start});
}
function atPannesAt(t){
  const d=ATELIER||{}, ev=atEvents().filter(e=>ms(e.t)<=t), key=e=>(e.ticket||e.run)+'|'+(e.repo||'');
  return ev.filter(e=>e.k==='panne'&&!ev.some(x=>x.k==='arrive'&&key(x)===key(e)&&ms(x.t)>ms(e.t))).reverse()
    .map(e=>(d.pannes||[]).find(p=>p.run===e.run)||{run:e.run,ticket:e.ticket,repo:e.repo,title:e.title,poste:e.poste,since:e.t,cause:e.cause,cause_type:e.cause_type});
}
// la pastille SORTIE : en rejeu, les sorties datées jusqu'au curseur ; rel : le relevé (moments incomplets)
function atDeliveredAt(){
  if(boardLive(ATELIER))return {n:atDelivered()};
  if(!atDayCovered())return {n:atDelivered(),rel:true};
  return {n:atEvents().filter(e=>e.k==='sort'&&ms(e.t)>=DAY0&&ms(e.t)<=T).length};
}
// ce qui change sur l'étage : à chaque changement (relevé ou curseur), atDiff joue les scènes
const atSig=()=>atRooms().map(r=>r.run+':'+(r.gate||r.poste)+(r.back?'!':'')).join('|');
// ---------- onglets d'étage ----------
// RDC (l'open space, par défaut), 1er (l'atelier, s'il existe), -1 (la caserne Support, si la console Support existe)
function atelierTabs(){ // le gyrophare du -1 suit csAlarm à chaque relevé
  let t=document.getElementById('floors');
  if(!atelierOn()&&!caserneOn()&&!retoursOn()&&!redactionOn()&&!comblesOn()){const r=document.querySelector('.floorbar');if(r)r.remove();return;}
  if(!t){t=document.createElement('div');t.id='floors';t.className='floors';t.setAttribute('role','tablist');
    // la rangée : les onglets, puis au bout la pastille de ce qui t'attend (69-attente.js)
    const row=document.createElement('div');row.className='floorbar';row.appendChild(t);
    const w=document.querySelector('.stage .cv-wrap');w.parentElement.insertBefore(row,w);
    t.addEventListener('click',e=>{const b=e.target.closest('button[data-floor]');if(b)setFloor(+b.dataset.floor);});}
  const h=floorTabsHtml();
  if(t.dataset.sig!==h)t.innerHTML=t.dataset.sig=h;
  if(typeof waitChip==='function')waitChip(); // 69-attente.js : une décision arrive ou part avec le relevé
}
// identité de chaque étage, la même partout (onglets, tuile L'immeuble, barre AGENTS, ce qui t'attend, mode TV, titre du plan) ;
// c : le liseré de la plaque du titre (floorTitle)
const ETAGES={'-1':{ico:'🚒',n:'-1',nom:'caserne Support',tv:'-1 caserne',c:'#d1453b'},0:{ico:'🏢',n:'RDC',nom:'open space',tv:'RDC',c:'#0172f0'},
  1:{ico:'🏭',n:'1er',nom:'atelier',tv:'1er étage',c:'#f2c230'},2:{ico:'✍',n:'2e',nom:'rédaction et revue',tv:'2e rédaction',c:'#b08a50'},
  3:{ico:'🛠',n:'3e',nom:'retours de PR',tv:'3e retours',c:'#4fb3a3'},4:{ico:'🕹',n:'Combles',nom:'étage secret',tv:'Combles',c:'#9a62d6'}};
// ce qui tourne à chaque étage (cnt, sur cap bureaux quand l'étage en a un nombre fixe) et ce qui t'attend (wait)
function floorLoad(f){
  if(f===1){const r=atRooms();return {cnt:r.length,cap:AT_NB,wait:r.filter(x=>x.gate).length};}
  if(f===3){const r=rtRooms();return {cnt:r.length,cap:RT_N,wait:r.filter(x=>x.gate).length};}
  if(f===2){const t=rdTables();return {cnt:t.length+rvActive().length,wait:t.reduce((a,x)=>a+(x.tickets||[]).filter(y=>y.etat==='gate').length,0)};}
  if(f===-1){const c=csActive();return {cnt:c.length,wait:c.filter(x=>x.s.k==='gate').length};}
  return {cnt:0,wait:0};
}
// en court : l'icône et le numéro de l'étage, ce qui y tourne, ✋ ce qui t'attend ; son nom en entier au survol (et lu)
function floorTabsHtml(){
  const tab=(f,pre)=>{const e=ETAGES[f], {cnt,wait}=floorLoad(f), tip=e.n+' · '+e.nom+(cnt?' · '+cnt+' en cours':'')+(wait?' · ✋ '+wait+' t\'attend':'');
    return `<button role="tab" data-floor="${f}" aria-selected="${FLOOR===f}" title="${esc(tip)}" aria-label="${esc(tip)}"${FLOOR===f?' class="on"':''}>${pre||`<span class="fi" aria-hidden="true">${e.ico}</span>`}${e.n}${cnt?`<b>${cnt}</b>`:''}${wait?`<b class="h">✋${wait}</b>`:''}</button>`;};
  // dans l'ordre des étages, comme les boutons d'un ascenseur ; au -1, le gyrophare remplace l'icône tant qu'un appel attend
  // ou qu'une intervention est en cours (csAlarm)
  return (caserneOn()?tab(-1,csAlarm()?'<span class="gyro" role="img" aria-label="à traiter"></span>':''):'')+
    tab(0)+(atelierOn()?tab(1):'')+(redactionOn()?tab(2):'')+(retoursOn()?tab(3):'')+(comblesOn()?tab(4):''); // 68-redaction.js, 68-retours.js ; les Combles (68-combles.js), sous le toit, une fois le digicode trouvé
}
// étages qui existent, de haut en bas
const floorsOn=()=>[...(retoursOn()?[3]:[]),...(redactionOn()?[2]:[]),...(atelierOn()?[1]:[]),0,...(caserneOn()?[-1]:[])];
function setFloor(f){
  FLOOR=f===4&&comblesOn()?4:f===1&&atelierOn()?1:f===-1&&caserneOn()?-1:f===3&&retoursOn()?3:f===2&&redactionOn()?2:0;ATSEL=null;AT_PICK=null;if(FLOOR){SEL_BACK=[];if(!(byKey[sel]&&byKey[sel].boss))sel=null;} // hors du RDC, seul le boss garde sa fiche du RDC (drawAtelierSide, drawCaserneSide)
  setPref('floor',String(FLOOR));
  if(FLOOR)AT_H=atRows(FLOOR)*AT_TS;
  if(FLOOR){cv.width=AT_W;cv.height=AT_H;ctx.imageSmoothingEnabled=false;document.documentElement.style.setProperty('--plan-ratio',String(AT_W/AT_H));}
  else{cv.width=W;cv.height=H;ctx.imageSmoothingEnabled=false;document.documentElement.style.setProperty('--plan-ratio',String(W/H));}
  // pas sizeCanvas() : il redimensionne aussi bg, le décor du RDC cuit une fois, et redimensionner une toile l'efface
  // seul l'étage affiché vit : en arrivant à un étage, il se pose sans rejouer ce qui s'est passé ; au RDC, chacun reprend sa place
  if(FLOOR===1){AT_MEM.fresh=true;AT_MEM.src=null;AT_MEM.boss=null;AT_MEM.scenes=[];AT_MEM.leaving=atNone();}
  else if(FLOOR===-1)csReset();else if(FLOOR===3)rtReset();else if(FLOOR===2)rdReset();else if(FLOOR===4)cbReset();else needTeleport=true;
  if(typeof LOUPE!=='undefined'){LOUPE.seen=null;LOUPE.settle=performance.now()+600;LOUPE.queue=[];if(LOUPE.cur)loupeHide();}
  atelierTabs();renderSide(true);if(TV)updateTv(true); // 75-tv.js : la colonne et le bouton d'étage
  if(typeof renderLegend==='function')renderLegend(); // 46-legende.js : la légende et « Comment lire le plan » de cet étage, ses scènes
  hudFloorChanged(); // 85-hud.js : la carte, l'étage du haut et le tiroir suivent tout de suite
}
// ---------- le plan de l'étage ----------
// Une rangée de trois bureaux (cases 2 à 13), séparés par des cloisons vitrées et ouverts sur le couloir du bas. Dans un
// bureau, un tapis en U ouvert vers le bas : le carton du ticket entre par la trappe verte en bas à gauche, monte le long du
// côté gauche, longe le fond et redescend à droite jusqu'à la trappe de sortie, côté couloir. Dix postes autour du U, dans
// l'ordre du flux : deux à gauche (de bas en haut), six au fond derrière le tapis, deux à droite (de haut en bas) ; ceux des
// côtés de profil, tournés vers le tapis. Un agent par poste : au travail (lumière, écran, bulle), a travaillé (✓ ou !),
// attend son tour (silhouette grise). En haut, le grand tableau de l'orchestrateur, une colonne par bureau. Le couloir, de
// gauche à droite : l'entrepôt (palettes au sol), « Runs du jour », le boss à son bureau, le café, les canapés, la sortie.
const atTxt=(s,x,y,col,font,al)=>{ctx.font=font||`bold 12px ${FONT_MONO}`;ctx.fillStyle=col;ctx.textAlign=al||'center';ctx.fillText(s,x,y);ctx.textAlign='left';};
// un poste au repos, fini ou sauté ne montre que son icône (le ✓ au-dessus de l'agent dit qu'il a fini) ; le nom reste sur le poste
// actif, en panne ou qui attend ta décision : les rangées de postes restent lisibles en grand (1er, 3e, -1)
const atPosteLbl=(p,on)=>on?p.i+' '+p.n:p.i;
// la hauteur de l'étiquette suit sa police (base y : la ligne du texte) ; au bord de l'étage, elle rentre dans le plan au lieu d'être coupée
function atPill(s,x,y,bgc,fg,font){ctx.font=font||`bold 12px ${FONT_MONO}`;const w=ctx.measureText(s).width+10, px=+(/(\d+)px/.exec(ctx.font)||[0,12])[1];
  x=Math.max(w/2+2,Math.min(AT_W-w/2-2,x));R(ctx,x-w/2,y-px-1,w,px+6,bgc);atTxt(s,x,y,fg||'#fff',font);}
const AT_DESKS=AT_POSTES.filter(p=>p.bureau!==false), AT_WORK=AT_DESKS.filter(p=>!p.gate);
// les postes autour du U, dans l'ordre du flux : AT_SIDE à gauche (de bas en haut), le reste au fond, AT_SIDE à droite (de haut en bas)
const AT_SIDE=2, AT_BACK=AT_WORK.length-2*AT_SIDE;
// en px : le haut et le bas des bureaux (le couloir dessous), la ligne de marche du couloir (devant le mobilier du bas)
const AT_Y0=2*AT_TS, AT_Y1=13*AT_TS, AT_MY=13.75*AT_TS;
// au fond : étiquette, bureau, pieds (sous le grand tableau), l'allée devant les bureaux, le haut du tapis ; sur les côtés, les
// pieds des agents (en haut, en bas) ; au milieu du U, le bandeau et le nom du bureau
const AT_LAB1=156, AT_DESK1=200, AT_FEET1=206, AT_AISLE=228, AT_B1=238, AT_SIDE_FEET=[318,398], AT_NOTE_Y=322, AT_HEAD_Y=346;
const AT_CHAIR={x:22.2*AT_TS,y:16*AT_TS}, AT_EXIT={x:AT_W-.7*AT_TS,y:AT_MY}, AT_OUT={x:AT_W+40,y:AT_MY}; // AT_OUT : derrière la porte, hors du plan
const AT_WANDER_MAX=4, AT_WANDER_ROOM=2; // promeneurs des bureaux libres : sur tout l'étage, et par bureau
// géométrie d'un bureau : ses bords, le tapis (gauche lx, droite rx, haut b1, épaisseur H), ses trappes, les allées des côtés (ax)
function atGeo(i){
  const T=AT_TS, X0=Math.round(i*AT_W/AT_NB), X1=Math.round((i+1)*AT_W/AT_NB), H=.6*T, lx=X0+68, rx=X1-68-H;
  const g={i,X0,X1,cx:(X0+X1)/2,H,lx,rx,b1:AT_B1,cxL:lx+H/2,cxR:rx+H/2,yTop:AT_B1+H/2,yBot:AT_Y1-6,axL:X0+12,axR:X1-12,
    sw:(X1-X0-100)/AT_BACK,bx0:X0+50,gateY:358};
  g.door={x:g.cx,y:AT_MY}; // devant l'ouverture du U, dans le couloir : le boss y attend ta décision
  g.hatch=n=>({x:n===1?g.cxL:g.cxR,y:AT_MY}); // 1 : la trappe d'entrée, 2 : celle de sortie ; Bernard s'y tient, dans le couloir
  g.inX0=lx+H+4;g.inX1=rx-4; // l'intérieur du U, où vont les bulles
  return g;
}
const AT_G=Array.from({length:AT_NB},(_,i)=>atGeo(i));
// place d'un poste : x, pieds, côté (L, B au fond, R ; gate : la barrière sur le tapis de gauche) ; 📚 Doc (bureau:false) n'a pas de
// bureau, il est au poste d'avant
function atSpot(g,k){
  const d=AT_POSTES.findIndex(p=>p.k===k);if(d>0&&AT_POSTES[d].bureau===false)k=AT_POSTES[d-1].k;
  if(AT_DESKS.some(p=>p.gate&&p.k===k))return {x:g.cxL,feet:g.gateY,side:'gate',j:0};
  const j=Math.max(0,AT_WORK.findIndex(p=>p.k===k));
  if(j<AT_SIDE)return {x:g.X0+24,feet:AT_SIDE_FEET[AT_SIDE-1-j],side:'L',j};
  if(j<AT_SIDE+AT_BACK)return {x:g.bx0+(j-AT_SIDE+.5)*g.sw,feet:AT_FEET1,side:'B',j:j-AT_SIDE};
  return {x:g.X1-24,feet:AT_SIDE_FEET[j-AT_SIDE-AT_BACK],side:'R',j:j-AT_SIDE-AT_BACK};
}
// le tapis comme une ligne : distance parcourue depuis la trappe d'entrée (0) jusqu'à la trappe de sortie (atBeltLen)
const atBeltLeg=g=>g.yBot-g.yTop, atBeltLen=g=>2*atBeltLeg(g)+(g.cxR-g.cxL);
function atBeltS(g,k){const s=atSpot(g,k), a=atBeltLeg(g);
  if(s.side==='gate')return g.yBot-s.feet;
  if(s.side==='L')return g.yBot-(s.feet-20);
  if(s.side==='B')return a+(s.x-g.cxL);
  return a+(g.cxR-g.cxL)+(s.feet-20-g.yTop);}
function atBeltAt(g,s){
  const a=atBeltLeg(g), b=g.cxR-g.cxL;s=Math.max(0,Math.min(atBeltLen(g),s));
  if(s<=a)return {x:g.cxL,y:g.yBot-s};
  if(s<=a+b)return {x:g.cxL+(s-a),y:g.yTop};
  return {x:g.cxR,y:g.yTop+(s-a-b)};
}
// la ligne du tapis entre deux distances, décalée vers l'intérieur du U (off px) : le trajet du carton qui recule au code
function atBeltPath(g,s0,s1,off){
  const a=atBeltLeg(g), b=g.cxR-g.cxL, P=s=>{const p=atBeltAt(g,s);return s<=a?{x:p.x+off,y:p.y}:s<=a+b?{x:p.x,y:p.y+off}:{x:p.x-off,y:p.y};};
  const pts=[P(s0)];if(s0<a&&s1>a)pts.push({x:g.cxL+off,y:g.yTop+off});if(s0<a+b&&s1>a+b)pts.push({x:g.cxR-off,y:g.yTop+off});pts.push(P(s1));return pts;
}
// ---------- mémoire de l'étage : bureaux stables, scènes, promeneurs ----------
// Un ticket garde son bureau tant qu'il est sur la chaîne (le suivant prend le premier bureau libre). Les scènes se
// jouent seulement quand on regarde l'étage : en y montant (fresh), tout est posé sans rejouer ce qui s'est passé avant.
const AT_MEM={src:null,fresh:true,slot:{},rooms:{},cart:{},okAt:{},backAt:{},lit:Array(AT_NB).fill(0),scenes:[],leaving:atNone(),
  wander:[],boss:null,ext:{},last:0,arrivedAt:{},crew:{occ:Array.from({length:AT_NB},(_,i)=>i===0),walk:[]}};
// ---------- les équipes : seul le bureau 1 garde la sienne (elle somnole quand il est libre, et parfois se promène) ; les
// autres bureaux sont vides sans ticket : l'équipe monte par la porte de sortie, l'un après l'autre, quand un ticket
// arrive, et redescend quand Bernard emporte le carton ----------
const atCrewOcc=(slots,i)=>i===0||!!(slots[i]||AT_MEM.leaving[i]);
function atCrewTick(slots,dt,fresh){
  const C=AT_MEM.crew;
  for(let i=1;i<AT_NB;i++){const o=atCrewOcc(slots,i);
    if(fresh||REDUCED_MOTION){C.occ[i]=o;C.walk=C.walk.filter(w=>w.i!==i);continue;}
    if(o===C.occ[i])continue;
    C.occ[i]=o;C.walk=C.walk.filter(w=>w.i!==i);let n=0;
    for(const p of AT_WORK){const out=atRouteOut(i,p.k);
      C.walk.push({i,k:p.k,in:o,delay:(o?.7:.35)*n++,w:atWalker(o?[AT_OUT,AT_EXIT,...out.slice().reverse()]:[...out,AT_EXIT,AT_OUT],95)});}}
  for(const w of C.walk){if(w.delay>0){w.delay-=dt;continue;}if(atStep(w.w,dt))w.done=true;}
  C.walk=C.walk.filter(w=>!w.done);
}
// à son poste : son bureau a une équipe et il n'est pas encore dans l'escalier ou en chemin
const atAtDesk=(i,k)=>AT_MEM.crew.occ[i]&&!AT_MEM.crew.walk.some(w=>w.i===i&&w.k===k);
const AT_IDX=Array.from({length:AT_NB},(_,i)=>i);
function atSlots(){
  const rooms=atRooms(), out=atNone(), live=new Set(rooms.map(r=>r.run));
  for(const run of Object.keys(AT_MEM.slot))if(!live.has(run))delete AT_MEM.slot[run];
  for(const r of rooms){const i=AT_MEM.slot[r.run];if(i!=null&&i<AT_NB&&!out[i])out[i]=r;}
  for(const r of rooms){if(out.includes(r))continue;const i=AT_IDX.find(k=>!out[k]&&!AT_MEM.leaving[k]);const j=i!=null?i:AT_IDX.find(k=>!out[k]);if(j!=null){out[j]=r;AT_MEM.slot[r.run]=j;}}
  return out;
}
const atLabel=k=>{const p=AT_POSTES.find(x=>x.k===k);return p?p.i+' '+p.n:'';};
// état d'un poste dans un bureau : run (au travail), bloq, err (en panne), ok, avis, skip, wait (attend son tour), idle (libre)
function atState(r,p){
  if(!r)return 'idle';
  const s=(r.states||{})[p.k];
  if(s==='err'||s==='bloq')return s;
  if(r.poste===p.k&&!r.gate)return 'run';
  return s==='run'?'run':s||'wait';
}
// compare le dataset à ce qu'on a vu : arrivées, sorties, ✓ qui apparaissent, retours au code
function atDiff(now){
  const seen=AT_MEM.rooms, next={}, fresh=AT_MEM.fresh, pannes=new Set(((ATELIER&&ATELIER.pannes)||[]).map(p=>p.run)), live=new Set(atRooms().map(r=>r.run));
  // d'abord les sorties : le bureau que le transporteur vide n'est pas donné au ticket suivant
  for(const [run,prev] of Object.entries(seen)){
    if(live.has(run))continue;
    delete AT_MEM.cart[run];
    if(!fresh&&!pannes.has(run)&&!REDUCED_MOTION&&!AT_MEM.leaving[prev.i]){AT_MEM.leaving[prev.i]={ticket:prev.ticket,t0:now};AT_MEM.scenes.push({kind:'exit',i:prev.i,ticket:prev.ticket,t0:now});}
  }
  if(fresh&&!REDUCED_MOTION)for(const e of atEvents()){ // une sortie toute récente, vue en arrivant : Bernard emporte quand même le carton
    if(e.k!=='sort'||!atRecent(e.t)||live.has(e.run))continue;
    const used=Object.values(AT_MEM.slot), i=AT_IDX.find(k=>!AT_MEM.leaving[k]&&!used.includes(k));if(i==null)continue;
    AT_MEM.leaving[i]={ticket:e.ticket,t0:now};AT_MEM.scenes.push({kind:'exit',i,ticket:e.ticket,t0:now});
  }
  const slots=atSlots();
  slots.forEach((r,i)=>{if(!r)return;const g=AT_G[i], prev=seen[r.run], k=r.gate?'gate':r.poste, target=atBeltS(g,k||'cadrage');
    next[r.run]={i,poste:r.poste,states:{...(r.states||{})},back:!!r.back,ticket:r.ticket};
    const c=AT_MEM.cart[r.run];
    if(!prev){
      if((fresh&&!atRecent(r.since))||REDUCED_MOTION)AT_MEM.cart[r.run]={s:target,target};
      else{AT_MEM.cart[r.run]={s:0,target,hidden:true};AT_MEM.arrivedAt[r.run]=now;AT_MEM.scenes.push({kind:'arrive',i,run:r.run,ticket:r.ticket,t0:now});}
      return;
    }
    if(c)c.target=target;
    for(const p of AT_POSTES){const s=(r.states||{})[p.k];if((s==='ok'||s==='avis')&&prev.states[p.k]!==s)AT_MEM.okAt[r.run+'|'+p.k]=now;}
    if(r.back&&!prev.back)AT_MEM.backAt[r.run]=now;
  });
  AT_MEM.rooms=next;AT_MEM.fresh=false;
  return slots;
}
// arrivé ou sorti il y a moins de 2 min (heure du plan) : la scène se joue même en arrivant à l'étage ou après un saut
const atRecent=iso=>{const a=ms(iso);return !!a&&a<=T&&T-a<120e3;};
// un marcheur : suit une ligne de points à vitesse constante
function atWalker(path,speed){return {path:path.slice(1).map(p=>({x:p.x,y:p.y})),pos:{x:path[0].x,y:path[0].y},speed:speed||95,dir:'down'};}
function atStep(w,dt){
  if(!w.path.length)return true;
  const p=w.path[0], dx=p.x-w.pos.x, dy=p.y-w.pos.y, d=Math.hypot(dx,dy), m=w.speed*dt;
  if(Math.abs(dx)>.5||Math.abs(dy)>.5)w.dir=Math.abs(dx)>Math.abs(dy)?(dx>0?'right':'left'):(dy>0?'down':'up');
  if(d<=m){w.pos={x:p.x,y:p.y};w.path.shift();}else{w.pos.x+=dx/d*m;w.pos.y+=dy/d*m;}
  return !w.path.length;
}
// chemins : tout passe par la ligne de marche du couloir (AT_MY)
function atBossPath(from,i){
  const pts=[{...from}];
  if(Math.abs(from.y-AT_MY)>2)pts.push({x:from.x,y:AT_MY});
  if(i==null)pts.push({x:AT_CHAIR.x,y:AT_MY},AT_CHAIR);else pts.push({...AT_G[i].door});
  return pts;
}
// promeneurs : dans un bureau libre, de temps en temps un agent sort (café, canapé, couloir), puis revient à sa place
const AT_SOFA={x:28.8*AT_TS,y:15.5*AT_TS}, AT_CAFE={x:25.4*AT_TS,y:16.1*AT_TS};
const AT_SPOTS=[{x:AT_SOFA.x-.7*AT_TS,y:AT_SOFA.y+17,dir:'down',sit:1},{x:AT_SOFA.x+.7*AT_TS,y:AT_SOFA.y+17,dir:'down',sit:1}, // assis : descendus dans l'assise
  {x:AT_CAFE.x-.9*AT_TS,y:AT_CAFE.y+6,dir:'right',cafe:1},{x:19.5*AT_TS,y:AT_MY,dir:'down'},{x:33*AT_TS,y:AT_MY,dir:'down'}];
function atHome(i,k){const s=atSpot(AT_G[i],k);return {x:s.x,y:s.feet};}
// de sa place au couloir, par les allées (jamais à travers le tapis) : ceux du fond passent devant leurs bureaux, au-dessus
// du tapis, jusqu'à l'allée du côté le plus proche (entre la cloison et le tapis), puis descendent ; ceux des côtés y vont directement
function atRouteOut(i,k){
  const g=AT_G[i], h=atHome(i,k), s=atSpot(g,k), left=s.side==='L'||s.side==='B'&&s.j<AT_BACK/2, ax=left?g.axL:g.axR, pts=[h];
  if(s.side==='B')pts.push({x:h.x,y:AT_AISLE},{x:ax,y:AT_AISLE});else pts.push({x:ax,y:h.y});
  pts.push({x:ax,y:AT_MY});
  return pts;
}
function atWanderPath(i,k,spot){return [...atRouteOut(i,k),{x:spot.x,y:AT_MY},{x:spot.x,y:spot.y}];}
// une image : sorties, retours à la place, nouveaux promeneurs (rnd : tirage, remplaçable pour les tests)
function atWanderTick(slots,now,dt,rnd){
  if(REDUCED_MOTION&&!rnd){AT_MEM.wander=[];return;}
  rnd=rnd||Math.random;
  const free=i=>!slots[i]&&!AT_MEM.leaving[i];
  for(const w of AT_MEM.wander){
    if(w.phase!=='back'&&(!free(w.i)||now>w.until)){w.phase='back';w.walk=atWalker([w.walk.pos,...atWanderPath(w.i,w.k,w.spot).reverse().slice(1)],free(w.i)?70:150);}
    if(atStep(w.walk,dt)){if(w.phase==='out'){w.phase='stay';w.walk.dir=w.spot.dir;}else if(w.phase==='back')w.done=true;}
  }
  AT_MEM.wander=AT_MEM.wander.filter(w=>!w.done);
  if(AT_MEM.wander.length>=AT_WANDER_MAX||rnd()>dt*.25)return;
  const rooms=AT_IDX.filter(i=>free(i)&&AT_MEM.crew.occ[i]&&AT_MEM.wander.filter(w=>w.i===i).length<AT_WANDER_ROOM&&AT_MEM.lit[i]<.05);if(!rooms.length)return;
  const i=rooms[Math.floor(rnd()*rooms.length)], ks=AT_WORK.filter(p=>!AT_MEM.wander.some(w=>w.i===i&&w.k===p.k));
  const spots=AT_SPOTS.filter(s=>!AT_MEM.wander.some(w=>w.spot===s));if(!ks.length||!spots.length)return;
  const k=ks[Math.floor(rnd()*ks.length)].k, spot=spots[Math.floor(rnd()*spots.length)];
  AT_MEM.wander.push({i,k,spot,phase:'out',walk:atWalker(atWanderPath(i,k,spot),60),until:now+40e3+rnd()*50e3});
}
const atWandering=(i,k)=>AT_MEM.wander.find(w=>w.i===i&&w.k===k)||null;
// ---------- décor ----------
// fond d'un étage en tuiles (20-decor.js), le même du 1er au 3e : mur du haut en lambris sous un chapeau sombre bordé
// de bois, son ombre sur le sol ; cloisons épaisses bordées de bois (wallV) ; cuits une fois
function floorWall(g,rows){const T=AT_TS;
  for(let i=0;i<6;i++)R(g,0,2*T+i,AT_W,1,`rgba(10,8,6,${(.32-i*.05).toFixed(2)})`);
  R(g,0,0,AT_W,T,'#2b2420');R(g,0,T-4,AT_W,3,'#6b4a2e');R(g,0,T-1,AT_W,1,'#3a2618');
  for(let x=0;x<AT_W/T;x++){tuile(g,'panel',(x%3)*32,32,32,32,x*T,T);R(g,x*T,T,T,3,'#6b4a2e');R(g,x*T,T+3,T,1,'#3a2618');}
}
function wallV(g,px,y0,y1){for(let i=0;i<4;i++)R(g,px+8+i,y0,1,y1-y0,`rgba(10,8,6,${(.22-i*.05).toFixed(2)})`);
  R(g,px-8,y0,16,y1-y0,'#2b2420');R(g,px-8,y0,2,y1-y0,'#8a5a36');R(g,px+6,y0,2,y1-y0,'#6b4a2e');R(g,px-8,y0,16,2,'#8a5a36');}
function atBackground(){ // sols, mur du haut, cloisons entre les bureaux (ouverts sur le couloir) : cuits une fois
  const c=document.createElement('canvas'), T=AT_TS, rows=atRows(1);c.width=AT_W;c.height=rows*T;const g=c.getContext('2d');
  for(let y=0;y<rows;y++)for(let x=0;x<AT_W/T;x++)drawFloor(g,x,y,y*T>=AT_Y1?'wood':'carpet');
  floorWall(g,rows);
  R(g,0,AT_Y1-3,AT_W,3,'rgba(0,0,0,.12)'); // le seuil des bureaux, ouverts sur le couloir
  for(let i=1;i<AT_NB;i++)wallV(g,AT_G[i].X0,AT_Y0,AT_Y1);
  return c;
}
let AT_BG=null;
function atBelt(x,y,w,h,run,now,dir){ // dir : 1 vers la droite, -1 vers la gauche, 2 vers le bas, -2 vers le haut
  R(ctx,x,y,w,h,'#3b3f48');
  const v=Math.abs(dir)===2;
  if(v){R(ctx,x,y,3,h,'#5a606c');R(ctx,x+w-3,y,3,h,'#5a606c');}else{R(ctx,x,y,w,3,'#5a606c');R(ctx,x,y+h-3,w,3,'#23262c');}
  const off=run&&!REDUCED_MOTION?Math.floor(now/60)%12:0;ctx.fillStyle='#2a2d34';
  if(v)for(let k=(dir>0?off:(12-off)%12);k<h;k+=12)ctx.fillRect(x+3,y+k,w-6,2);
  else for(let k=(dir>0?off:(12-off)%12);k<w;k+=12)ctx.fillRect(x+k,y+3,2,h-6);
  ctx.fillStyle=run?'#9aa3b5':'#5d6370';
  if(v){const d=dir>0?1:-1;for(let k=30;k<h-10;k+=84){const cx=x+w/2,cy=y+k;ctx.beginPath();ctx.moveTo(cx-4,cy-3*d);ctx.lineTo(cx,cy+3*d);ctx.lineTo(cx+4,cy-3*d);ctx.fill();}}
  else for(let k=30;k<w-10;k+=84){const cx=x+k,cy=y+h/2;ctx.beginPath();ctx.moveTo(cx-3*dir,cy-4);ctx.lineTo(cx+3*dir,cy);ctx.lineTo(cx-3*dir,cy+4);ctx.fill();}
}
function atCarton(x,y,label,col,dy){
  R(ctx,x-14,y-12,28,19,'#b98a4e');R(ctx,x-14,y-12,28,4,'#d4a868');R(ctx,x-2,y-12,4,19,'#e8d29a');R(ctx,x-14,y+5,28,2,'#7d5a2c');
  if(themeIs('noel')){R(ctx,x-14,y-12,28,19,'#c8323a');R(ctx,x-2,y-12,4,19,'#f2c230');R(ctx,x-14,y-4,28,3,'#f2c230');}
  else if(themeIs('halloween')){R(ctx,x-14,y-12,28,19,'#e07a1a');R(ctx,x-9,y-7,4,3,'#1c1c1c');R(ctx,x+5,y-7,4,3,'#1c1c1c');R(ctx,x-6,y,12,2,'#1c1c1c');}
  else if(themeIs('saint-valentin'))E('❤',x,y-2,10);
  if(label)atPill(label,x,y+(dy||24),col||'#0b2a4a','#fff',`bold 12px ${FONT_MONO}`);
}
function atBadge(x,y,ch,bgc,k){const s=k==null?1:k;if(s<=0)return;ctx.fillStyle=bgc;ctx.beginPath();ctx.arc(x,y,8*s,0,7);ctx.fill();ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.stroke();
  if(s>.6)atTxt(ch,x,y+4,'#fff',`bold 12px ${FONT_UI}`);}
const AT_BOARD={x:9.2*AT_TS,y:1.15*AT_TS,w:21.6*AT_TS,h:3.15*AT_TS};
// dot : pastille d'activité (live : action de moins de 30 s, clignote ; calm ; stale : jaune). Par défaut au-dessus du point
// (x, y : la pointe), et une bulle sous le grand tableau descend juste sous son cadre, plus serrée. o (1er) : dir 'down' sous le
// point, 'right' / 'left' à côté de lui ; x0..x1 : la place où elle doit tenir. Rend sa boîte {x, y, w, h}.
function atBubble(x,y,s,col,dot,o){
  const B=AT_BOARD, by1=B.y+B.h+6, dir=o&&o.dir||'up', tight=dir==='up'&&y-19<by1&&x>B.x-90&&x<B.x+B.w+90, h=tight?18:19, f=`bold 12px ${FONT_UI}`;
  if(tight)y=by1+h;
  ctx.font=f;const d=dot?14:0, w=ctx.measureText(s).width+12+d, st=dot==='stale', ink=st?'#7a5200':col||'#1c1f26', bg=st?'#fff1c9':'#ffffff';
  const x0=Math.max(2,o&&o.x0!=null?o.x0:2), x1=Math.min(AT_W-2,o&&o.x1!=null?o.x1:AT_W-2), fit=c=>Math.max(x0+w/2,Math.min(x1-w/2,c));
  let bx, by;
  if(dir==='right'||dir==='left'){bx=dir==='right'?Math.min(x+5,x1-w):Math.max(x-5-w,x0);by=y-h/2;
    R(ctx,bx-1,by-1,w+2,h+2,ink);R(ctx,bx,by,w,h,bg);
    if(dir==='right'){R(ctx,x+1,y-3,4,6,ink);R(ctx,x+2,y-2,4,4,bg);}else{R(ctx,x-5,y-3,4,6,ink);R(ctx,x-6,y-2,4,4,bg);}}
  else if(dir==='down'){bx=fit(x)-w/2;by=y+4;R(ctx,bx-1,by-1,w+2,h+2,ink);R(ctx,bx,by,w,h,bg);R(ctx,x-3,y,6,3,ink);R(ctx,x-2,y+2,4,2,bg);}
  else{bx=(o?fit(x):x)-w/2;by=y-h;R(ctx,bx-1,by-1,w+2,h+2,ink);R(ctx,bx,by,w,h,bg);R(ctx,x-3,y+1,6,3,ink);R(ctx,x-2,y+1,4,2,bg);}
  if(dot){const on=dot!=='live'||REDUCED_MOTION||Math.floor(performance.now()/500)%2===0;ctx.fillStyle=st?ST_FONCE.warn:on?ST_VIF.ok:'#a8e6bb';ctx.beginPath();ctx.arc(bx+9,by+h/2,4,0,7);ctx.fill();}
  atTxt(s,bx+w/2+d/2,by+h/2+5,ink,f);
  return {x:bx,y:by,w,h};}
// meubles des étages en tuiles LPC (20-decor.js) : petit bureau et son écran
function atDesk(x,y,on,col){tuile(ctx,'desk',131,80,58,35,x-29,y-10);
  R(ctx,x-9,y-12,18,12,'#2b2e36');R(ctx,x-7,y-10,14,8,on?(col||'#7dffb0'):'#3d4250');if(on){R(ctx,x-5,y-8,7,1,'#0b3a1a');R(ctx,x-5,y-5,10,1,'#0b3a1a');}}
// bureau d'un poste des côtés, vu de profil (bureau LPC vertical, portable posé dessus) : x le milieu de la table, y les
// pieds de l'agent ; f 1 : l'agent est à gauche de la table (l'écran le regarde), -1 : à droite
function atDeskSide(x,y,on,col,f){x=Math.round(x);y=Math.round(y);const x0=x-16;
  R(ctx,x0+2,y+2,28,4,'rgba(20,10,4,.25)');
  tuile(ctx,'desk',192,0,32,16,x0,y-46);tuile(ctx,'desk',192,54,32,32,x0,y-30);
  const lx=x-7, py=y-44, st=on?(col||'#7dffb0'):'#3d4250';
  if(f>0){tuile(ctx,'laptop',on?105:73,67,15,19,lx,py);R(ctx,lx+11,py+3,2,12,st);}
  else{tuile(ctx,'laptop',on?104:72,35,15,19,lx,py);R(ctx,lx+1,py+3,2,12,st);}}
// fontaine à eau des étages (2e, 3e, -1)
function atCoffee(x,y){x=Math.round(x);y=Math.round(y);ctx.fillStyle='rgba(20,12,6,.25)';ctx.beginPath();ctx.ellipse(x,y+1,16,4,0,0,7);ctx.fill();
  tuile(ctx,'cooler',32,0,32,64,x-16,y-62);}
// le café du 1er : machine à café et tasses sur un petit bureau
function atCafeMachine(x,y){x=Math.round(x);y=Math.round(y);ctx.fillStyle='rgba(20,12,6,.25)';ctx.beginPath();ctx.ellipse(x,y+1,22,4,0,0,7);ctx.fill();
  tuile(ctx,'desk',131,80,58,35,x-29,y-22);tuile(ctx,'coffee',8,2,15,29,x-14,y-47);R(ctx,x+6,y-25,5,6,'#f4f1e8');R(ctx,x+6,y-25,5,1,'#8a5a36');R(ctx,x+12,y-24,4,5,'#d1453b');}
function atPlant(x,y){tuile(ctx,'planter',128,32,32,62,x-16,y+4-62);}
// canapé LPC vu de face, contre le mur du couloir : le canapé derrière ceux qui s'y assoient, puis le rebord de l'assise
// devant eux (il cache leurs jambes)
function atSofa(x,y){tuile(ctx,'sofa',161,17,95,38,x-48,y-24);}
function atSofaFront(x,y){tuile(ctx,'sofa',161,44,95,11,x-48,y+3);}
function atDoor(x,y){R(ctx,x-10,y-2,10,2*AT_TS+4,'#3a2a1e');R(ctx,x-8,y,8,2*AT_TS,'#6b4a2e');R(ctx,x-8,y+AT_TS-2,8,4,'#8a6040');R(ctx,x-6,y+AT_TS+8,3,4,'#e0c070');}
// la trappe au bout du tapis, au seuil du couloir : verte pour l'entrée, sombre pour la sortie
function atHatch(x,y,entry){R(ctx,x-15,y-8,30,16,'#2b2e36');R(ctx,x-13,y-6,26,12,entry?'#1f5a35':'#1a1c22');R(ctx,x-13,y-6,26,2,entry?'#3f8a55':'#30343c');}
function atPallet(x,y){R(ctx,x-18,y,36,6,'#a8824e');R(ctx,x-18,y+2,36,1,'#7d5a2c');R(ctx,x-16,y+6,6,3,'#7d5a2c');R(ctx,x-3,y+6,6,3,'#7d5a2c');R(ctx,x+10,y+6,6,3,'#7d5a2c');}
function atJack(x,y,dir,load){ // transpalette devant l'agent : timon, fourches, palette et carton s'il est chargé
  const d=dir==='left'?-1:dir==='right'?1:0, v=dir==='up'?-1:dir==='down'?1:0;
  if(d){const fx=x+d*30;R(ctx,x+d*8-(d<0?16:0),y-22,16,4,'#1c1c1c');R(ctx,x+d*20-2,y-20,4,18,'#d0392b');R(ctx,Math.min(x+d*20,fx+d*16),y-4,Math.abs(fx+d*16-x-d*20),6,'#d0392b');
    if(load){atPallet(fx,y-12);atCarton(fx,y-21,null);}}
  else{const fy=y+v*26;R(ctx,x-3,Math.min(y,fy)-2,6,Math.abs(fy-y)+4,'#d0392b');R(ctx,x-9,y-(v>0?4:0)-2,18,4,'#1c1c1c');
    if(load){atPallet(x,fy-4);atCarton(x,fy-13,null);}}
}
function atSmoke(x,y,now){for(let k=0;k<4;k++){const t=((now/900)+k/4)%1;ctx.fillStyle=`rgba(90,90,96,${.55*(1-t)})`;ctx.beginPath();ctx.arc(x+Math.sin(now/300+k)*4,y-t*30,4+t*6,0,7);ctx.fill();}
  if(Math.floor(now/120)%3===0)for(let k=0;k<3;k++)R(ctx,x-8+((now/37+k*13)%16),y+2-((now/23+k*7)%10),2,2,'#ffd84a');}
function atBeacon(x,y,now){const a=now/250;R(ctx,x-6,y-4,12,8,'#5a3a10');ctx.fillStyle='#ff9a1a';ctx.beginPath();ctx.arc(x,y-6,6,0,7);ctx.fill();
  ctx.fillStyle='rgba(255,154,26,.25)';ctx.beginPath();ctx.moveTo(x,y-6);ctx.arc(x,y-6,60,a,a+.6);ctx.fill();ctx.beginPath();ctx.moveTo(x,y-6);ctx.arc(x,y-6,60,a+Math.PI,a+Math.PI+.6);ctx.fill();}
// l'étage est un chantier : bande jaune et noire au seuil de la sortie, panneau « casque obligatoire », deux plots
function atChantier(T){
  const x0=AT_W-.45*T, y0=AT_Y1+2, y1=17*T-2;
  for(let y=y0,k=0;y<y1;y+=8,k++)R(ctx,x0,y,8,8,k%2?'#1c1c1c':'#f2c200');
  const sx=AT_W-2.6*T, sy=15.75*T;R(ctx,sx-1,sy+18,2,10,'#6b6f7a');
  R(ctx,sx-17,sy-2,34,22,'#1c4fa0');R(ctx,sx-16,sy-1,32,20,'#2f6fd6');
  ctx.fillStyle='#ffffff';ctx.beginPath();ctx.arc(sx,sy+9,6,Math.PI,0);ctx.fill();R(ctx,sx-8,sy+9,16,2,'#ffffff');
  atTxt('CASQUE',sx,sy+17,'#ffffff',`bold 5px ${FONT_MONO}`);
  const py=16.75*T;for(const cx of [AT_W-5.3*T,AT_W-4.5*T]){ctx.fillStyle='#ff7a1a';ctx.beginPath();ctx.moveTo(cx-5,py);ctx.lineTo(cx,py-14);ctx.lineTo(cx+5,py);ctx.fill();
    R(ctx,cx-3,py-8,6,2,'#ffffff');R(ctx,cx-7,py,14,2,'#c85a10');}
}
// tenue de chantier, dessinée par-dessus le personnage (drawChar, 41-people.js) : casque (jaune, blanc pour la sécurité)
// et gilet orange à bandes réfléchissantes ; assis à son poste, la tête est plus bas ; up : haut du gilet debout, en px
// au-dessus des pieds (26 par défaut, au 1er comme pour l'agent Implé du RDC, 69-metiers.js : il dégage le menton)
const GEAR={chantier:'#f6c419',securite:'#f2f2f2'};
function drawGear(c,gear,up){
  gear=gear||c.gear;const col=GEAR[gear];if(!col)return;
  const seated=c.pose==='type'&&!c.moving, x=Math.round(c.pos.x), y=Math.round(c.pos.y), dir=c.dir;
  const top=seated?y-23:y-(up||26);
  R(ctx,x-8,top,16,13,'#ff7a1a');if(dir!=='up')R(ctx,x-2,top,4,13,'#3f5a7a');
  R(ctx,x-8,top+5,16,2,'#e6eef2');R(ctx,x-8,top+9,16,2,'#e6eef2');
  const hx=x+(dir==='left'?-2:dir==='right'?2:0), hy=y-(seated?36:42), rim=gear==='securite'?'#9aa2ac':'#b8860b';
  ctx.fillStyle=rim;ctx.beginPath();ctx.arc(hx,hy,11,Math.PI,0);ctx.fill();
  ctx.fillStyle=col;ctx.beginPath();ctx.arc(hx,hy,10,Math.PI,0);ctx.fill();
  R(ctx,hx-13,hy-1,26,3,col);R(ctx,hx-13,hy+2,26,1,rim);R(ctx,hx-1,hy-10,2,10,'rgba(0,0,0,.18)');R(ctx,hx-6,hy-7,3,4,'rgba(255,255,255,.55)');
  themeHat(ctx,hx,hy-9,dir,x); // 46-themes.js : le chapeau du thème, sur le casque
}
// un agent de l'étage : l'apparence d'un agent du Bureau (un intérimaire en dernier recours), le nom de ce qu'il fait,
// l'hologramme bleu des agents du quotidien, en tenue de chantier (le pompier : casque blanc de la sécurité) ; gear :
// une autre tenue, ou null pour aucune (aux 2e et 3e, l'étage pose la sienne : 67-vie.js)
function atWorker(k,x,y,dir,err,name,gear){
  const all=chars.filter(c=>!c.person&&!c.visitor&&!c.boss&&c.sprite), named=all.filter(c=>!c.temp&&c.sprite!=='temp'), ag=named.length?named:all;
  if(!ag.length)return null;
  const src=ag[k%ag.length];
  return Object.assign(Object.create(Object.getPrototypeOf(src)),src,{key:'at_'+k,name,baseName:name,role:name,temp:false,family:'jour',holo:null,
    pos:{x,y},tile:null,dir,moving:false,pose:'type',present:true,_st:{st:err?'error':'work'},phase:(x*7+y)%5,gear:gear!==undefined?gear:name==='Pompier'?'securite':'chantier'});
}
let AT_OFF=null;
function atLayer(){if(!AT_OFF||AT_OFF.height!==AT_H){AT_OFF=document.createElement('canvas');AT_OFF.width=AT_W;AT_OFF.height=AT_H;}const g=AT_OFF.getContext('2d');g.imageSmoothingEnabled=false;g.clearRect(0,0,AT_W,AT_H);return g;}
function atDrawInto(g,c,now){const s=ctx;ctx=g;try{drawChar(c,now);}finally{ctx=s;}}
let AT_HITS=[], AT_PICK=null, AT_LIT=[]; // zones cliquables de l'image ; agent, ticket en attente ou panne choisi (sinon ATSEL : un bureau) ;
// AT_LIT : où sont les personnages qui marchent ou se promènent, et le boss, pour la lumière du soir (atNight)
const atHit=(kind,x,y,w,h,ref)=>AT_HITS.push({kind,x,y,w,h,...ref});
// ---------- un bureau ----------
// le nom du bureau, au milieu du U : trop long pour l'intérieur du tapis, il perd ses jetons (le grand tableau les donne), puis le dépôt
function atHead(g,parts){
  const room=g.inX1-g.inX0-8;ctx.font=`bold 12px ${FONT_MONO}`;
  for(const drop of [[],[4],[4,2]]){const t=parts.filter((p,k)=>p&&!drop.includes(k)).join(' · ');if(ctx.measureText(t).width<=room||drop.length===2)return t;}
}
// la bulle d'un agent : au fond, sous lui dans le U ; sur les côtés, à côté de lui, dans le U. Aux contrôles, plusieurs
// postes du fond parlent ensemble : une bulle qui en toucherait une autre du bureau descend d'un cran (g.boxes, remis à
// chaque image par atRoom)
function atSpeak(g,sp,s,col,dot){
  const o={x0:g.inX0,x1:g.inX1}, keep=b=>{(g.boxes||(g.boxes=[])).push(b);return b;};
  if(sp.side!=='B'){const y=sp.feet-(sp.feet>AT_SIDE_FEET[0]?24:28);
    return keep(sp.side==='L'?atBubble(g.lx+g.H+3,y,s,col,dot,{...o,dir:'right'}):atBubble(g.rx-3,y,s,col,dot,{...o,dir:'left'}));}
  ctx.font=`bold 12px ${FONT_UI}`;const w=ctx.measureText(s).width+12+(dot?14:0), x=Math.max(o.x0+w/2,Math.min(o.x1-w/2,sp.x))-w/2;
  let y=g.b1+g.H+3;
  for(let n=0;n<3&&(g.boxes||[]).some(b=>x<b.x+b.w+3&&x+w+3>b.x&&y+4<b.y+b.h+3&&y+4+19+3>b.y);n++)y+=23;
  return keep(atBubble(sp.x,y,s,col,dot,{...o,dir:'down'}));
}
function atRoom(r,i,now,dt){
  const g=AT_G[i], T=AT_TS, H=g.H, leave=AT_MEM.leaving[i], live=r&&!r.gate, hf=`bold 12px ${FONT_MONO}`;g.boxes=[];
  if(r){atTxt(atHead(g,['BUREAU '+(i+1),r.ticket,String(r.repo||'').split('/').pop(),r.tour?'tour '+r.tour:'',Math.round((r.tok||0)/1e3)+' k jetons']),g.cx,AT_HEAD_Y,'#1c1f26',hf);
    const nt=r.note||(r.lot?'⌨ Code · '+r.lot:'')||(!r.poste&&AT_ORCH[r.etape])||'';
    if(nt)atPill(nt,g.cx,AT_NOTE_Y,r.gate?WAIT_BG:r.back?'#a8323a':'#2a4a7a',r.gate?WAIT_INK:'#fff');}
  else atTxt('BUREAU '+(i+1)+' · '+(leave?leave.ticket+' · sorti':'libre'),g.cx,AT_HEAD_Y,'#8a8478',hf);
  // le tapis : le fond d'un bout à l'autre, les côtés jusqu'au seuil ; les trappes au seuil du couloir
  const bot=AT_Y1-2;
  atBelt(g.lx,g.b1+H,H,bot-g.b1-H,live,now,-2);atBelt(g.rx,g.b1+H,H,bot-g.b1-H,live,now,2);atBelt(g.lx,g.b1,g.rx+H-g.lx,H,live,now,1);
  atHatch(g.cxL,AT_Y1-4,true);atHatch(g.cxR,AT_Y1-4,false);
  const people=[], ghosts=[], sleepers=[], late=[];
  AT_DESKS.forEach((p,idx)=>{
    const sp=atSpot(g,p.k), s=atState(r,p), back=sp.side==='B', f=sp.side==='L'?1:-1, feet=sp.feet;
    if(p.gate){const y=g.gateY;R(ctx,g.lx-4,y-4,4,10,'#8a8478');R(ctx,g.lx+H,y-4,4,10,'#8a8478');for(let k=0;k<4;k++)R(ctx,g.lx-4+k*(H+8)/4,y-2,(H+8)/4,5,k%2?'#1c1c1c':'#f2c230');
      late.push(()=>{const t=r&&r.gate?(r.gate==='gate_pr'?'✋ La PR':'✋ Ton plan'):'✋', f=`bold 12px ${FONT_UI}`;ctx.font=f; // dans le U, contre la barrière, sous le nom du bureau
        atPill(t,g.inX0+(ctx.measureText(t).width+10)/2,y+3,r&&r.gate?WAIT_BG:'#e9dcb8',r&&r.gate?WAIT_INK:'#6a5a30',f);});return;}
    const dx=back?sp.x:sp.x+f*26, desk=(on,col)=>back?atDesk(sp.x,AT_DESK1,on,col):atDeskSide(dx,feet,on,col,f), labelY=feet-50;
    const col={run:ST_FONCE.info,bloq:ST_FONCE.err,err:ST_FONCE.err,ok:ST_FONCE.ok,avis:ST_FONCE.warn,skip:'#d8d2c4',rep:'#4f7a64'}[s]||'#f4efe4';
    late.push(()=>atPill(atPosteLbl(p,['run','bloq','err','avis'].includes(s)),sp.x,labelY,col,['run','bloq','err','ok','avis','rep'].includes(s)?'#fff':s==='skip'?'#8a8478':'#3a3530',`bold 12px ${FONT_UI}`));
    if(!atAtDesk(i,p.k)){desk(false);return;} // personne (bureau vide, ou il monte encore) : le bureau seul
    const a=atWorker(i*20+idx,sp.x,feet,back?'down':sp.side==='L'?'right':'left',false,p.n);if(!a)return;
    a._at={i,k:p.k,s};
    if(s==='skip'){desk(false);return;}
    const wand=s==='idle'&&atWandering(i,p.k);
    if(wand){desk(false);return;}
    atHit('agent',sp.x-14,feet-56,28,58,{i,k:p.k});
    if(s==='run'){
      const gl=ctx.createRadialGradient(sp.x,feet-24,4,sp.x,feet-24,46);gl.addColorStop(0,'rgba(255,246,190,.65)');gl.addColorStop(1,'rgba(255,246,190,0)');ctx.fillStyle=gl;ctx.fillRect(sp.x-48,feet-72,96,96);
      a._st={st:'work'};a.pose='type';people.push([a,()=>desk(true),back]);
      const bk=AT_MEM.backAt[r.run], sigh=p.k==='code'&&bk&&now-bk<8e3;
      const act=atActFor(r,p.k);
      late.push(()=>atSpeak(g,sp,sigh?'encore ?':act?atActBubble(act):r.lot||(p.k==='retours'?'retours de la revue':'au travail'),null,!sigh&&act?act.stale?'stale':act.age<30e3?'live':'calm':null));
    }else if(s==='bloq'||s==='err'){
      a._st={st:'error'};a.pose=s==='bloq'&&AT_MEM.backAt[r.run]&&now-AT_MEM.backAt[r.run]<8e3?'hands':'stand';people.push([a,()=>desk(true,'#ff9a8a'),back]);
      late.push(()=>atBadge(sp.x+18,feet-42,'!','#d0392b'));
      if(s==='err'){late.push(()=>{atSmoke(dx,back?AT_DESK1-12:feet-40,now);atPill('🧯 '+p.n+' en panne : le pompier arrive',g.cx,AT_Y1-24,'#a8323a');});atExtinguisher(r,i,p.k,sp.x,feet,now,dt,people);}
    }else if(s==='ok'||s==='avis'||s==='rep'){ // rep : fait par le run d'avant la reprise, ↻ (pas de saut : rien de neuf)
      const t=s==='rep'?0:AT_MEM.okAt[r.run+'|'+p.k], age=t?now-t:1e9, pop=age<600?Math.min(1,age/300)*(1+.4*Math.sin(age/600*Math.PI)):1;
      a._st={st:'idle'};a.pose=age<1800?'hands':'stand';people.push([a,()=>desk(false),back]);
      late.push(()=>{atBadge(sp.x+18,feet-42,s==='ok'?'✓':s==='rep'?'↻':'!',s==='ok'?ST_FONCE.ok:s==='rep'?'#4f7a64':ST_FONCE.warn,pop);if(themeIs('saint-valentin')&&age<2500)E('❤',sp.x,feet-70-age/40,12,1-age/2500);});
    }
    else if(s==='idle'){a._st={st:'idle'};a.pose='stand';sleepers.push([a,sp.x,feet,()=>desk(false),back]);}
    else {a._st={st:'idle'};a.pose='stand';ghosts.push([a,()=>desk(false)]);}
  });
  if(r&&!r.gate&&!r.poste&&AT_ORCH[r.etape]){ // dans le U, à côté de la barrière, son bloc-notes à la main
    const x=g.inX0+50, feet=AT_SIDE_FEET[1]+6;
    const o=atWorker(i*20+19,x,feet,'down',false,'Orchestrateur','securite');
    if(o){o._st={st:'work'};o.pose='hands';
      const gl=ctx.createRadialGradient(x,feet-24,4,x,feet-24,46);gl.addColorStop(0,'rgba(255,246,190,.65)');gl.addColorStop(1,'rgba(255,246,190,0)');ctx.fillStyle=gl;ctx.fillRect(x-48,feet-72,96,96);
      people.push([o,()=>{},false]);
      late.push(()=>{R(ctx,x+12,feet-34,14,18,'#8a6a3a');R(ctx,x+13,feet-32,12,15,'#fbfbf6');
        const n=REDUCED_MOTION?3:1+Math.floor(now/700)%4;for(let k=0;k<n;k++)R(ctx,x+15,feet-29+k*3,8,1,'#5a5a5a');
        const act=atAct(r);atBubble(x+28,feet-26,act?atActBubble(act):r.etape==='orchestrateur'?'je décide…':'ton plan…',null,act?act.stale?'stale':act.age<30e3?'live':'calm':null,{dir:'right',x0:g.inX0,x1:g.inX1});});}}
  if(ghosts.length){const gg=atLayer();ghosts.forEach(([a])=>atDrawInto(gg,a,now));ctx.save();ctx.globalAlpha=.38;ctx.filter='grayscale(1)';ctx.drawImage(AT_OFF,0,0);ctx.restore();ghosts.forEach(([,d])=>d());}
  people.forEach(([c,d,top])=>{if(top){drawChar(c,now);d();}else{d();drawChar(c,now);}});
  sleepers.forEach(([a,x,f,d,top])=>{if(top){drawChar(a,now);d();}else{d();drawChar(a,now);}});
  // le carton : glisse vers son poste (recule au code après un bloquant), ou attend la livraison à la trappe de sortie
  if(r){const c=AT_MEM.cart[r.run];
    if(c&&!c.hidden){const d=c.target-c.s, v=(d<0?170:110)*dt;c.s=Math.abs(d)<=v||REDUCED_MOTION?c.target:c.s+Math.sign(d)*v;}
    if(r.back){const bq=AT_POSTES.find(p=>(r.states||{})[p.k]==='bloq');if(bq){const pts=atBeltPath(g,atBeltS(g,'code'),atBeltS(g,bq.k),H/2+7);
      ctx.strokeStyle=ST_VIF.err;ctx.lineWidth=2;ctx.setLineDash([4,3]);ctx.beginPath();ctx.moveTo(pts[0].x,pts[0].y);for(const q of pts.slice(1))ctx.lineTo(q.x,q.y);ctx.stroke();ctx.setLineDash([]);
      const [a,b]=pts, ux=Math.sign(a.x-b.x), uy=Math.sign(a.y-b.y);ctx.fillStyle=ST_VIF.err;ctx.beginPath();ctx.moveTo(a.x+ux*4,a.y+uy*4);
      ctx.lineTo(a.x-ux*3+uy*4,a.y-uy*3+ux*4);ctx.lineTo(a.x-ux*3-uy*4,a.y-uy*3-ux*4);ctx.fill();}}
    if(c&&!c.hidden){const pt=atBeltAt(g,c.s);late.push(()=>atCarton(pt.x,pt.y+2,null));atHit('room',pt.x-14,pt.y-12,28,20,{i});}}
  if(leave&&!leave.picked){const pt=atBeltAt(g,atBeltLen(g));late.push(()=>atCarton(pt.x,pt.y+2,null));}
  if(r&&r.gate==='gate_escalade')late.push(()=>atBeacon(g.cx,AT_Y1-34,now));
  late.forEach(f=>f());
  // lumières : s'allument à l'arrivée d'un ticket, s'éteignent doucement quand le bureau se libère
  const want=r||leave?1:0;AT_MEM.lit[i]+=Math.sign(want-AT_MEM.lit[i])*Math.min(Math.abs(want-AT_MEM.lit[i]),dt/(REDUCED_MOTION?.01:2.5));
  const sweep=AT_MEM.clean&&!AT_MEM.clean.moving&&AT_MEM.clean.stop.i===i, dark=(1-AT_MEM.lit[i])*(sweep?.35:1);
  if(dark>.01){ctx.fillStyle=`rgba(10,14,34,${(.55*dark).toFixed(3)})`;ctx.fillRect(g.X0+5,AT_Y0+2,g.X1-g.X0-10,AT_Y1-AT_Y0-2);
    if((dark>.9||sweep&&!r)&&sleepers.length){sleepers.forEach(([,x,f],k)=>atTxt('z Z',x+12,f-58-(Math.floor(now/800+k)%2)*4,'#bfe6ff',`bold 13px ${FONT_MONO}`));
      atPill('💤 Libre : ils somnolent à leur poste',g.cx,AT_NOTE_Y-22,'#1c2440','#bfe6ff');}}
  atHit('room',g.X0,AT_Y0,g.X1-g.X0,AT_Y1-AT_Y0,{i});
}
// poste en panne : un agent arrive de la porte avec un extincteur et arrose l'écran tant que le poste reste en panne ; il se
// tient dans l'allée devant un poste du fond, sous un poste des côtés
function atExtinguisher(r,i,k,x,feet,now,dt,people){
  const key=r.run+'|'+k, sp=atSpot(AT_G[i],k), back=sp.side==='B';
  let e=AT_MEM.ext[key];
  if(!e){const rt=atRouteOut(i,k).reverse(), side=back?{x:x+30,y:AT_AISLE}:{x,y:feet+30};rt[rt.length-1]=side;
    e=AT_MEM.ext[key]={walk:atWalker(REDUCED_MOTION?[side]:rt,80),face:back?'left':'up'};}
  e.seen=now;
  const done=atStep(e.walk,dt), a=atWorker(90+i,e.walk.pos.x,e.walk.pos.y,done?e.face:e.walk.dir,false,'Pompier');if(!a)return;
  atHit('pompier',e.walk.pos.x-14,e.walk.pos.y-56,28,58,{i,k});
  a.moving=!done;a.pose='stand';a._st={st:'work'};
  const [vx,vy]=e.face==='up'?[0,-1]:[-1,0];
  people.push([a,()=>{R(ctx,e.walk.pos.x-14,e.walk.pos.y-26,6,14,'#d0392b');if(done)for(let n=0;n<4;n++){const t=((now/400)+n/4)%1;ctx.fillStyle=`rgba(255,255,255,${.8*(1-t)})`;ctx.beginPath();ctx.arc(e.walk.pos.x-2+vx*(14+t*18),e.walk.pos.y-34+vy*(8+t*18)-(vx?t*8:0),3+t*4,0,7);ctx.fill();}},true]);
}
// ---------- le grand tableau, le boss, l'entrepôt, le couloir ----------
function atBoard(slots){
  const bx=AT_BOARD.x, by=AT_BOARD.y, bw=AT_BOARD.w, bh=AT_BOARD.h, cw=bw/AT_NB;
  R(ctx,bx-6,by-6,bw+12,bh+12,'#3a3530');R(ctx,bx,by,bw,bh,'#10141c');R(ctx,bx,by,bw,16,'#1c2230');
  atTxt('ORCHESTRATEUR',bx+bw/2,by+12,'#9fc4ff',`bold 12px ${FONT_MONO}`);
  if(themeIs('noel'))for(let k=0;k<26;k++){ctx.fillStyle=['#ff4a4a','#ffd84a','#4aff8a','#4ac8ff'][(k+Math.floor(performance.now()/500))%4];ctx.beginPath();ctx.arc(bx+8+k*(bw-16)/25,by-4,3,0,7);ctx.fill();}
  if(themeIs('halloween')){ctx.strokeStyle='rgba(230,230,230,.7)';ctx.lineWidth=1;for(let k=0;k<5;k++){ctx.beginPath();ctx.moveTo(bx+bw,by);ctx.lineTo(bx+bw-30+k*6,by+30-k*6);ctx.stroke();}}
  slots.forEach((r,k)=>{const x=bx+k*cw, col=!r?'#4a5060':r.gate?WAIT_BG:r.back?'#ff8a80':'#8fe3a8';
    if(k)R(ctx,x,by+18,1,bh-22,'#2b3240');
    atTxt('B'+(k+1)+(r?' · '+r.ticket:' · libre'),x+10,by+34,col,`bold 13px ${FONT_MONO}`,'left');
    if(!r){atTxt('rien en cours',x+10,by+52,'#6b7280',`12px ${FONT_UI}`,'left');return;}
    // le titre du ticket est dans le panneau de droite : ici le bureau, l'état, l'avancée, le tour et les jetons, en grand
    const p=AT_POSTES.find(q=>q.k===r.poste);
    const pe=AT_POSTES.find(q=>(r.states||{})[q.k]==='err');
    // en rejeu, le lot et le tour sont ceux du relevé (⏱) ; les jetons, ceux de l'heure du curseur
    const f=`bold 12px ${FONT_UI}`, lot=r.lotRel&&p&&!r.gate&&!r.back&&!pe;
    atSegs([[r.gate==='gate_escalade'?'🚨 demande un humain':r.gate?'✋ attend ta décision':r.back?'↩ renvoyé au code':pe?'🧯 '+pe.n+' en panne':p?p.i+' '+p.n+(r.lot?' · '+r.lot:''):AT_ORCH[r.etape]?'🧠 '+AT_STEP[r.etape]:'',col],
      ...(lot?[[' · '+relTxt(r.lotRel),REL_INK]]:[])],x+10,by+54,f);
    const sw=(cw-20)/AT_POSTES.length;AT_POSTES.forEach((q,j)=>{const s=(r.states||{})[q.k];R(ctx,x+10+j*sw,by+64,sw-2,6,(AT_ST[s]||['#2b3240'])[0]);});
    if(boardLive(ATELIER))atTxt((r.tour?'tour '+r.tour+' · ':'')+Math.round((r.tok||0)/1e3)+' k jetons',x+10,by+90,'#b8c0d0',f,'left');
    else atSegs([r.tokRel?[relTxt(Math.round((r.tok||0)/1e3)+' k jetons'),REL_INK]:[(r.tokPart?'~':'')+tokK(r.tok||0)+' jetons','#b8c0d0'],
      ...(r.tour?[[' · ','#b8c0d0'],[relTxt('tour '+r.tour),REL_INK]]:[])],x+10,by+90,f);
    atHit('room',x,by,cw,bh,{i:k});
  });
}
// la porte en bois de l'entrée du RDC (le sol 'mat' de 40-floor.js : cadre #5a4636, panneau #6b5543), posée dans
// l'ouverture d'un mur ; n panneaux côte à côte (mur horizontal) ou l'un sous l'autre (vert : mur vertical)
function woodDoor(g,x,y,w,h,n,vert){R(g,x,y,w,h,'#5a4636');
  for(let k=0;k<n;k++){if(vert){const ph=h/n;R(g,x+3,y+k*ph+3,w-6,ph-6,'#6b5543');}else{const pw=w/n;R(g,x+k*pw+3,y+3,pw-6,h-6,'#6b5543');}}}
// ---------- la porte de l'escalier (2e, 3e) : la porte de l'entrée du RDC, dans le mur du bord du plan ----------
// Ceux qui montent partent de derrière elle, hors du plan : dessinée après les personnages, avec son pan de mur, elle cache
// ce qui est encore dans l'escalier ; elle s'ouvre (battants rabattus contre le mur) quand quelqu'un passe à moins d'une
// case. d : {x,y,w,h,vert, wall:[x,y,w,h]} ; pts : les pieds de ceux qui marchent sur l'étage
const stairOpen=(d,pts)=>pts.some(p=>Math.abs(p.x-(d.x+d.w/2))<(d.vert?70:40)&&Math.abs(p.y-(d.y+d.h/2))<(d.vert?40:70));
function stairDoor(d,pts){
  R(ctx,...d.wall,'#7d776c');
  if(!stairOpen(d,pts)){woodDoor(ctx,d.x,d.y,d.w,d.h,2,d.vert);return;}
  R(ctx,d.x,d.y,d.w,d.h,'#5a4636');R(ctx,d.x+2,d.y+2,d.w-4,d.h-4,'#2a2420');
  if(d.vert){R(ctx,d.x-14,d.y+2,14,4,'#6b5543');R(ctx,d.x-14,d.y+d.h-6,14,4,'#6b5543');}
  else{R(ctx,d.x+2,d.y-14,4,14,'#6b5543');R(ctx,d.x+d.w-6,d.y-14,4,14,'#6b5543');}
}
// le panneau « Sortie » au-dessus de la porte, net par-dessus le voile du soir, comme celui de l'entrée du RDC (42-light.js)
function exitSign(x,y){ctx.fillStyle='#1d7a3c';ctx.fillRect(x,y,26,9);
  ctx.fillStyle='#d8ffe2';ctx.font=`bold 6px ${FONT_MONO}`;ctx.textAlign='left';ctx.fillText('SORTIE',x+2,y+7);}
const exitHalo=(x,y)=>({x:x+13,y:y+4,r:26,a:.4,c:'rgba(80,230,120,.22)'});
// ---------- le bureau du boss, le même à chaque étage (le 1er, le 2e, le 3e) : celui du RDC (40-furniture.js) ----------
// Le fauteuil 44 px au-dessus des pieds du boss (F), le bureau de 100 px 16 px au-dessus ; mid(x0,top) pose ce qui est
// propre à l'étage au milieu du bureau (sinon la feuille du RDC) ; la tasse à x0+mug.
function atBossChair(ox,F){bossChair(ctx,ox,F-44);}
function atBossDesk(ox,F,now,boss,mid,mug){ // le bureau LPC, 8 px plus bas que l'ancien (BOSS_DY, 40-furniture.js) : le buste dépasse
  F+=BOSS_DY;tuile(ctx,'desk',96,12,96,39,ox-48,F-22);
  const x0=ox-50, top=F-16, m=mug||76, sx=x0+7, sy=top-11+BOSS_SCREEN_DY;
  R(ctx,x0,top+30,3*AT_TS+4,3,'rgba(0,0,0,.2)');
  R(ctx,sx+5,sy+12,6,4,'#1e2026');R(ctx,sx+2,sy+15,12,3,'#2a2c32');R(ctx,sx+2,sy+15,12,1,'#4a4d56');R(ctx,sx-2,sy-2,20,14,'#1e2026');R(ctx,sx-1,sy-1,18,1,'#4a4d56'); // l'écran sur son pied
  drawScreen(sx,sy,16,10,boss?screenState(boss):'off',now,97);R(ctx,x0+12,top+1,5,3,'#2c2f38');
  if(mid)mid(x0,top);else R(ctx,x0+44,top+4,15,5,'#e6e6e6');
  R(ctx,x0+m,top+2,6,7,'#fbfbf6');R(ctx,x0+m+1,top+4,4,2,'#d1453b');
  if(themeIs('saint-valentin'))E('🌹',x0+92,top-2,12);
  ctx.fillStyle='#f3e6d2';ctx.font=`bold 8px ${FONT_MONO}`;ctx.textAlign='center';ctx.fillText("WORLD'S BEST BOSS",ox,top+27);ctx.textAlign='left';
}
// le dessin du boss à un étage : la clé du roster (captain_sprite au -1, atelier_sprite au 1er, redaction_sprite au 2e) si
// elle est réglée et son sprite embarqué, sinon null (il garde le sien). Sa fiche garde son portrait de partout.
const bossFloorSprite=(b,k)=>b&&b[k]&&(SPR[b[k]]||RECIPES[b[k]])?b[k]:null;
const withFloorSprite=(c,b,k)=>{const s=bossFloorSprite(b,k);if(s)c.sprite=s;return c;};
// le boss assis à son bureau : la case BOSS_SEAT le fait descendre de 9 px dans le fauteuil (41-people.js), de face, sans
// la pose de frappe (ses deux images alternées le faisaient danser)
const atSeatedBoss=(boss,ox,F,st)=>Object.assign(Object.create(Object.getPrototypeOf(boss)),boss,{pos:{x:ox,y:F},tile:BOSS_SEAT.slice(),moving:false,pose:'stand',dir:'down',present:true,_st:{st}});
// le boss : dans son fauteuil (de face, comme au RDC), dans le couloir ; quand une gate attend, il se lève et va devant ce bureau,
// à l'ouverture de son U, tourné vers lui
function atBoss(slots,now,dt,people){
  const boss=chars.find(c=>c.boss), gates=slots.map((r,i)=>r&&r.gate?{i,t:ms(r.since)||0}:null).filter(Boolean).sort((a,b)=>a.t-b.t);
  const target=gates.length?gates[0].i:null;
  let b=AT_MEM.boss;
  if(!b||REDUCED_MOTION&&b.target!==target)b=AT_MEM.boss={target,walk:atWalker(target==null?[AT_CHAIR]:[atBossPath(AT_CHAIR,target).pop()])};
  if(b.target!==target){b.target=target;b.walk=atWalker(atBossPath(b.walk.pos,target),90);}
  const arrived=atStep(b.walk,dt), seated=arrived&&target==null;
  // bureau, fauteuil et boss aux mesures du RDC (atBossChair, atBossDesk) ; un voyant par bureau à la place de la feuille
  const ox=AT_CHAIR.x, F=AT_CHAIR.y;
  atBossChair(ox,F);
  const desk=()=>atBossDesk(ox,F,now,boss,(x0,top)=>slots.forEach((r,k)=>{const x=x0+42+k*8, on=r&&r.gate;R(ctx,x-3,top+4,7,7,'#1c1c1c');
    R(ctx,x-2,top+5,5,5,!r?'#555':on?(waitOn(now)?WAIT_BG:WAIT_DIM):r.back?ST_VIF.err:ST_VIF.ok);atHit('room',x-4,top+2,9,11,{i:k});}));
  if(!boss){desk();return;}
  const c=Object.assign(Object.create(Object.getPrototypeOf(boss)),boss,{pos:{x:b.walk.pos.x,y:b.walk.pos.y},tile:seated?BOSS_SEAT.slice():null,moving:!arrived,pose:'stand',present:true,
    dir:arrived?(target==null?'down':'up'):b.walk.dir,_st:{st:gates.length?'gate':'idle'}});
  withFloorSprite(c,boss,'atelier_sprite'); // au 1er, son dessin de l'étage s'il en a un
  // à la porte d'un bureau qui l'attend, le boss et son étiquette mènent à la décision (atelierClick : kind gate)
  const at=arrived&&target!=null&&slots[target], gl=at?'✋ '+(at.ticket||'')+' · '+(AT_GATE_TXT[at.gate]||'à décider')+' · décider ›':'';
  AT_LIT.push(c.pos);atHit(at?'gate':'boss',c.pos.x-14,c.pos.y-56,28,58,at?{i:target}:{});
  if(seated){drawChar(c,now);desk();}
  else{desk();people.push([c,null,false,()=>{if(at){const g=AT_G[target], q=atBubble(c.pos.x,c.pos.y-48,gl,WAIT_TXT,null,{x0:g.X0+4,x1:g.X1-4});
    atHit('gate',q.x,q.y,q.w,q.h,{i:target});}}]);}
  if(seated&&gates.length)atBubble(ox,F-58,'✋ '+gates.length);
}
// l'entrepôt : une zone de palettes au sol, au bout gauche du couloir, balisée par une bande jaune et noire, sans murs ; une
// palette par ticket en attente (son étiquette au-dessus), puis celles en panne en rouge ; le panneau au-dessus, au milieu
const AT_ZONE={x0:.45*AT_TS,x1:12.2*AT_TS,y0:14.25*AT_TS,y1:16.85*AT_TS}, AT_PAL_N=4;
// le colis d'un ticket lancé : Ryan l'a sorti par l'entrée du RDC, il apparaît au bout de la zone, à côté des palettes
const AT_POP={x:AT_ZONE.x1-30,y:AT_ZONE.y1-34};
const atPalX=k=>AT_ZONE.x0+12+(k+.5)*(AT_ZONE.x1-AT_ZONE.x0-72)/AT_PAL_N;
function atWarehouse(q,pn,now){
  const {x0,x1,y0,y1}=AT_ZONE, b=6;
  R(ctx,x0,y0,x1-x0,y1-y0,'rgba(60,50,40,.12)');
  for(let x=x0,k=0;x<x1;x+=12,k++){const c=k%2?'#1c1c1c':'#f2c230', w=Math.min(12,x1-x);R(ctx,x,y0,w,b,c);R(ctx,x,y1-b,w,b,c);}
  for(let y=y0+b,k=1;y<y1-b;y+=12,k++){const c=k%2?'#1c1c1c':'#f2c230', h=Math.min(12,y1-b-y);R(ctx,x0,y,b,h,c);R(ctx,x1-b,y,b,h,c);}
  atPill('📦 ENTREPÔT · '+q.length+' en attente',(x0+x1)/2,y0-5,'#5a4636');
  const all=[...q.map(t=>({t,k:'queue'})),...pn.map(t=>({t,k:'panne'}))], n=all.length>AT_PAL_N?AT_PAL_N-1:all.length, py=y1-22;
  all.slice(0,n).forEach(({t,k},j)=>{const x=atPalX(j), red=k==='panne';atPallet(x,py);atCarton(x,py-9,(red?'🧯 ':'')+(t.ticket||'…'),red?'#a8323a':'#5b6070',-22);
    if(red)atSmoke(x+8,py-24,now+j*300);atHit(k,x-18,py-22,36,30,{run:t.run});});
  if(all.length>n)atPill('+'+(all.length-n),atPalX(AT_PAL_N-1),py-8,'#5b6070');
  if(!all.length){atPallet(atPalX(1),py);atPallet(atPalX(1),py-8);atPallet(atPalX(2),py);}
  if(themeIs('halloween'))[[x0+16,y0+16],[x1-16,y0+16]].forEach(([x,y])=>E('🎃',x,y,14));
}
// tickets sortis aujourd'hui (runs de la chaîne terminés, mis de côté par setData) ; la démo en invente
let AT_RUNS=[];
function atDelivered(){
  const p=String(CFG.atelier_chain||'');
  const n=p?AT_RUNS.filter(r=>String(r.wf||'').startsWith(p)&&r.status==='Success'&&ms(r.end)>=DAY0).length:0;
  return n||(ATELIER&&ATELIER.livres)||0;
}
function atCorridor(now){
  const T=AT_TS;
  // le café : la machine sur son petit bureau, l'étiquette au-dessus
  atCafeMachine(AT_CAFE.x,AT_CAFE.y);atPill('☕ CAFÉ',AT_CAFE.x,14.3*T+6,'#5a4636','#fff',`bold 12px ${FONT_MONO}`);
  atSofa(AT_SOFA.x,AT_SOFA.y);
  atDoor(AT_W,AT_Y1+8);const {n,rel}=atDeliveredAt();
  {const s='SORTIE'+(n?' · 📦 '+(rel?relTxt(n):n)+' aujourd\'hui':''), f=`bold 12px ${FONT_MONO}`;ctx.font=f; // calée à droite, contre la porte
   atPill(s,AT_W-.6*T-(ctx.measureText(s).width+10)/2,15*T,n?'#2f7a45':'#5a4636','#fff',f);}
  atPlant(19.9*T,16.6*T);atPlant(31.6*T,16.6*T);
  atChantier(T);
  if(themeIs('noel')){xmasTreeAt(32.7*T,16.7*T,now);}
  if(themeIs('nouvel-an')||themeIs('saint-valentin'))[[19.9*T,14.9*T],[33*T,14.9*T]].forEach(([x,y],k)=>balloon(themeIs('nouvel-an')?'🎈':'💗',x,y,now,k));
}
function xmasTreeAt(x,y,now){ // le sapin LPC du RDC (20-decor.js), aux trois quarts pour tenir dans le couloir, ses boules qui clignotent
  const f=REDUCED_MOTION?0:Math.floor(now/700)%2, im=DIMG.xtree;
  ctx.fillStyle='rgba(20,12,6,.25)';ctx.beginPath();ctx.ellipse(x,y+2,26,5,0,0,7);ctx.fill();
  if(im&&im.complete&&im.naturalWidth)ctx.drawImage(im,f*96,0,96,128,Math.round(x-36),Math.round(y+6-96),72,96);
  tuile(ctx,'presents',32,0,32,32,x-40,y-16);}
// ---------- Bernard : il apporte les tickets de l'entrepôt et emporte ceux qui sortent ----------
// Un vrai personnage (pas un hologramme) : homme âgé, dégarni, lunettes, blouse de travail. Un seul Bernard, à la demande : il
// n'entre par la porte de sortie que pour une livraison (l'une après l'autre) et repart par elle ; sinon il n'est pas sur le plan.
// Noël : il devient le Père Noël (tenue rouge, barbe blanche, le bonnet du thème) ; Halloween : un fantôme sous son drap
RECIPES.at_bernard=RECIPES.at_bernard||{sex:'male',head:'male_elderly',skin:'light',hair:'high_and_tight',hair_color:'#c9c9c9',glasses:'glasses',
  torso:'longsleeve/longsleeve',shirt:'#4a6b8a',legs:'pants',legs_color:'#3a3f4a',shoes:'#2a1f18'};
RECIPES.at_bernard_noel=RECIPES.at_bernard_noel||{...RECIPES.at_bernard,hair_color:'#f4f4f4',beard:'beard/basic',shirt:'#c8323a',legs_color:'#c8323a',shoes:'#1c1c1c'};
function atPop(now,ticket){
  const k=(now/600)%1;ctx.fillStyle=`rgba(255,240,160,${(.7*(1-k)).toFixed(3)})`;ctx.beginPath();ctx.arc(AT_POP.x,AT_POP.y+6,10+k*16,0,7);ctx.fill();
  for(let n=0;n<6;n++){const a=n/6*6.28+now/500;R(ctx,AT_POP.x+Math.cos(a)*(14+k*10),AT_POP.y+6+Math.sin(a)*(10+k*8),2,2,'#ffe27a');}
  R(ctx,AT_POP.x-9,AT_POP.y,18,13,'#b7864b');R(ctx,AT_POP.x-9,AT_POP.y,18,2,'#8a6232');R(ctx,AT_POP.x-1,AT_POP.y,2,13,'#d9c39a');
  const t='✨ '+(ticket||'')+' arrive du RDC';ctx.font=`bold 12px ${FONT_MONO}`; // dans la zone des palettes
  atPill(t,Math.min(AT_POP.x,AT_ZONE.x1-6-(ctx.measureText(t).width+10)/2),AT_POP.y-12,'#2f6fd6');
}
function atBernard(pos,dir,moving){return {key:'at_bernard',sprite:themeIs('noel')?'at_bernard_noel':'at_bernard',ghost:themeIs('halloween'),name:'Bernard',role:'Manutentionnaire',person:true,pos:{x:pos.x,y:pos.y},tile:null,
  dir:dir||'down',moving:!!moving,pose:'stand',present:true,phase:1.3,_st:{st:moving?'work':'idle'}};}
function atGhost(c,now){
  const x=Math.round(c.pos.x), y=Math.round(c.pos.y)-4-Math.round(Math.sin(now/300)*2), side=c.dir==='left'?-1:c.dir==='right'?1:0;
  ctx.fillStyle='rgba(0,0,0,.18)';ctx.beginPath();ctx.ellipse(x,c.pos.y+1,11,4,0,0,7);ctx.fill();
  ctx.fillStyle='#f4f2ee';ctx.beginPath();ctx.arc(x,y-36,13,Math.PI,0);ctx.lineTo(x+13,y-4);
  for(let k=0;k<4;k++){const w=26/4;ctx.lineTo(x+13-w*(k+.5),y-(k%2?6:0)-((Math.floor(now/200)+k)%2)*2);ctx.lineTo(x+13-w*(k+1),y-4);}ctx.closePath();ctx.fill();
  ctx.strokeStyle='#c9c4ba';ctx.lineWidth=1;ctx.stroke();
  if(c.dir!=='up'){R(ctx,x-6+side*3,y-40,3,5,'#1c1c1c');R(ctx,x+3+side*3,y-40,3,5,'#1c1c1c');R(ctx,x-2+side*3,y-31,4,3,'#1c1c1c');}
  E('🎃',x+(side||1)*14,y-12,12);
}
// ---------- scènes : livraison d'un ticket (palettes -> trappe d'entrée), sortie (trappe de sortie -> porte) ----------
// Bernard entre par la porte de sortie, fait la livraison et repart par elle ; sans scène, il n'est pas là (ni dessin ni clic)
function atScenes(now,dt,people){
  const sc=AT_MEM.scenes[0];
  if(!sc)return;
  {
    const g=AT_G[sc.i], hin=g.hatch(1), hout=g.hatch(2);
    if(!sc.walk){
      if(sc.kind==='arrive'){sc.walk=atWalker([AT_OUT,AT_EXIT,{x:AT_POP.x,y:AT_MY},AT_POP],95);sc.phase=-1;}
      else{sc.walk=atWalker([AT_OUT,AT_EXIT,hout],90);sc.phase=0;}
    }
    let arrived=atStep(sc.walk,dt);
    if(sc.phase===-1){people.push([{pos:{x:AT_POP.x,y:AT_POP.y+13}},null,false,()=>atPop(now,sc.ticket)]);if(arrived){sc.phase=0;sc.walk=atWalker([AT_POP,{x:AT_POP.x,y:AT_MY},hin],85);arrived=false;}}
    if(arrived&&sc.phase===0){sc.phase=1;sc.hold=now;
      if(sc.kind==='arrive'){const c=AT_MEM.cart[sc.run];if(c)c.hidden=false;}
      else{const l=AT_MEM.leaving[sc.i];if(l)l.picked=true;}}
    let turned=false;
    if(sc.phase===1&&now-sc.hold>1200){sc.phase=2;turned=true;sc.walk=atWalker([sc.walk.pos,AT_EXIT,AT_OUT],sc.kind==='arrive'?100:85);}
    if(sc.phase===2&&arrived&&!turned){if(sc.kind==='exit')AT_MEM.leaving[sc.i]=null;sc.done=true;}
    const load=sc.kind==='arrive'?sc.phase===0:sc.phase===2, dir=sc.phase===1?'up':sc.walk.dir, a=atBernard(sc.walk.pos,dir,!arrived&&sc.phase!==1);
    atHit('bernard',a.pos.x-14,a.pos.y-56,28,58,{});
    const pos={...sc.walk.pos};
    people.push([a,()=>atJack(pos.x,pos.y,dir,load),dir==='up',()=>{if(load&&sc.kind==='exit')atPill('📦 '+sc.ticket+' · PR ouverte → sortie',pos.x,pos.y-66,'#2f7a45');}]);
  }
  AT_MEM.scenes=AT_MEM.scenes.filter(s=>!s.done);
  if(AT_MEM.scenes.length>8)AT_MEM.scenes.splice(0,AT_MEM.scenes.length-8);
}
// ---------- le ménage du soir (49-menage.js) : après le RDC, l'agent d'entretien fait le 1er étage ----------
// Rejouable comme au RDC : tout se lit dans l'heure du plan (T) et la tournée du RDC (cleaningVisit, tirée au sort pour la
// date). Il entre par la porte de sortie, passe dans chaque bureau (3, 2, 1), puis à l'entrepôt, et repart par la
// porte : un quart de chaque étape à marcher, le reste à balayer. Le bureau où il passe s'éclaire.
const AT_CLEAN_DUR=40*60e3;
const atCleaner=()=>chars.find(c=>c.on==='cleaning')||null;
function atCleanVisit(c,t){const v=c&&atelierOn()&&cleaningVisit(c,t);return v?{s:v.e,e:v.e+AT_CLEAN_DUR}:null;}
function atCleanStops(){
  const st=[{p:AT_EXIT,room:'la porte',i:null}];
  for(const i of AT_IDX.slice().reverse()){const g=AT_G[i], y=AT_Y1-22, p={x:g.cx,y}, a=g.inX0+20, b=g.inX1-20;
    st.push({p,room:'le bureau '+(i+1),i,sweep:[p,{x:a,y},{x:b,y},p]});} // le bas du U, d'un bout à l'autre
  const {x0,x1}=AT_ZONE, e={x:(x0+x1)/2,y:AT_MY};
  return st.concat([{p:e,room:'l\'entrepôt',i:null,sweep:[e,{x:x0+30,y:AT_MY},{x:x1-30,y:AT_MY},e]},{p:AT_EXIT,room:'la porte',i:null}]);
}
// point à la fraction f d'une ligne brisée, et la direction du segment
function atAlong(pts,f){
  const seg=[];let tot=0;for(let k=1;k<pts.length;k++){const d=Math.hypot(pts[k].x-pts[k-1].x,pts[k].y-pts[k-1].y);seg.push(d);tot+=d;}
  let r=Math.max(0,Math.min(1,f))*tot;
  for(let k=0;k<seg.length;k++){const a=pts[k], b=pts[k+1];if(r<=seg[k]||k===seg.length-1){const u=seg[k]?r/seg[k]:1, dx=b.x-a.x, dy=b.y-a.y;
    return {x:a.x+dx*u,y:a.y+dy*u,dir:Math.abs(dx)>Math.abs(dy)?(dx>0?'right':'left'):(dy>0?'down':'up')};}r-=seg[k];}
  return {...pts[pts.length-1],dir:'down'};
}
// où il est à l'heure t : null hors de sa tournée du 1er étage
function atCleanerAt(c,t){
  const v=atCleanVisit(c,t);if(!v||t<v.s||t>=v.e)return null;
  const st=atCleanStops(), n=st.length-1, k=(t-v.s)/(v.e-v.s)*n, j=Math.min(n-1,Math.floor(k)), f=k-j, a=st[j].p, b=st[j+1].p;
  if(f<.25){const q=atAlong([a,{x:a.x,y:AT_MY},{x:b.x,y:AT_MY},b],f/.25);return {x:q.x,y:q.y,dir:q.dir,moving:true,stop:st[j+1],v};}
  // il balaie en avançant lentement dans la pièce (jamais planté à la porte à se tourner de gauche à droite)
  const sw=st[j+1].sweep;if(!sw)return null; // arrivé à la porte de sortie : il est reparti (jamais planté à l'attendre)
  const q=atAlong(sw,(f-.25)/.75);return {x:q.x,y:q.y,dir:q.dir,moving:false,sweeping:true,stop:st[j+1],v};
}
const atCleanLabel=m=>m.moving?'Fait le ménage du 1er étage : va vers '+m.stop.room:'Fait le ménage du 1er étage : '+m.stop.room+' · repart vers '+hm(m.v.e);
// ---------- loupe (44-loupe.js) au 1er étage : les événements forts de l'atelier ----------
// Un ticket qui sort (Bernard l'emporte), qui arrive, le boss à la porte d'un bureau qui l'attend, un retour au code, un
// poste en panne, le ménage du soir. Chaque événement : des points du plan (le cadre les englobe), une légende.
const atPt=(x,y,name,label,kind)=>({pos:{x,y},moving:false,name,_st:{st:kind,label}});
function atLoupeEvents(now){
  const out=[], slots=atSlots(), add=(id,kind,cs)=>out.push({id,kind,cs});
  for(const sc of AT_MEM.scenes){const g=AT_G[sc.i];
    if(sc.kind==='exit'){const h=g.hatch(2);add('atx:'+sc.ticket+':'+sc.t0,'at_exit',[atPt(h.x,h.y,'Bernard','📦 '+sc.ticket+' sort du bureau '+(sc.i+1)+' : PR ouverte, Bernard l\'emporte','at_exit'),atPt(AT_EXIT.x,AT_EXIT.y,'','','at_exit')]);}
    else{const h=g.hatch(1);add('ata:'+sc.run+':'+sc.t0,'at_arrive',[atPt(AT_POP.x,AT_POP.y,'Bernard','🎫 '+sc.ticket+' arrive au bureau '+(sc.i+1),'at_arrive'),atPt(h.x,h.y,'','','at_arrive')]);}}
  slots.forEach((r,i)=>{if(!r)return;const g=AT_G[i], boss=chars.find(c=>c.boss);
    if(r.gate)add('atg:'+r.run+':'+r.gate,'at_gate',[atPt(g.door.x,g.door.y,boss?boss.name:'Le boss',(r.gate==='gate_escalade'?'🚨 La chaîne demande un humain : ':'✋ Ta décision : ')+r.ticket+' au bureau '+(i+1),'at_gate'),atPt(g.door.x,AT_HEAD_Y,'','','at_gate')]);
    const b=AT_MEM.backAt[r.run];
    if(b&&now-b<30e3){const q=AT_POSTES.find(p=>(r.states||{})[p.k]==='bloq'), a=q&&atSpot(g,q.k), c=atSpot(g,'code');
      if(a)add('atb:'+r.run+':'+b,'at_back',[atPt(a.x,a.feet,'Retour au code',q.i+' '+q.n+' bloque '+r.ticket+' : retour au code','at_back'),atPt(c.x,c.feet,'','','at_back')]);}
    for(const p of AT_POSTES){if((r.states||{})[p.k]!=='err')continue;const sp=atSpot(g,p.k), y=sp.feet;
      add('ate:'+r.run+':'+p.k,'at_err',[atPt(sp.x,y,'Pompier','🧯 '+p.i+' '+p.n+' en panne au bureau '+(i+1)+' : le pompier arrive','at_err'),atPt(g.door.x,g.door.y,'','','at_err')]);}
  });
  if(AT_MEM.clean){const m=AT_MEM.clean, c=atCleaner();add('atc:'+m.v.s,'at_clean',[atPt(m.x,m.y,c?c.name:'L\'agent d\'entretien',atCleanLabel(m),'at_clean')]);}
  return out;
}
// ---------- scènes de l'étage pour la galerie (46-gallery.js), jouables par « ▶ voir » ----------
// Chacune joue sur une copie du dataset atelier (rendue à la fin de la démonstration) : la page voit un ticket arriver,
// sortir, une gate, un retour au code, une panne, comme si le cron l'avait publié. Comme au RDC, toutes se jouent à toute
// heure : sans ticket sur la chaîne, la copie part des bureaux de la démo ; un jour sans ménage, sa tournée est inventée.
// prep : la copie de départ (posée sans scène, comme au chargement), mut : ce que la scène change ensuite
function atDemo(mut,prep){return ()=>{const src=ATELIER&&(ATELIER.rooms||[]).length?ATELIER:atelierDemo(), cp=x=>JSON.parse(JSON.stringify(x));
  const base=cp(src);base.rooms=base.rooms||[];base.queue=base.queue||[];base.pannes=base.pannes||[];if(prep)prep(base);
  ATELIER=base;AT_MEM.fresh=true;atDiff(performance.now());loupeNoteSeen();
  const d=cp(base);mut(d);ATELIER=d;AT_MEM.lastT=null;};} // passer en démonstration (depuis la pause, ou à 11 h le soir) n'est pas un saut du curseur : la scène se joue au premier clic
const atFirst=d=>d.rooms.find(r=>!r.gate)||d.rooms[0];
const atNoGate=d=>{for(const r of d.rooms)if(r.gate){r.gate=null;r.note='';if(r.poste==='gate'){r.poste='code';r.states={...(r.states||{}),gate:'ok',code:'run'};}}};
const atFromChair=f=>s=>{f(s);AT_MEM.boss={target:null,walk:atWalker([AT_CHAIR])};}; // il se lève de son fauteuil, pas de la porte d'à côté
function atGalleryScenes(){
  const fam='1er étage', ok=true, cl=atCleaner(), out=[];
  out.push({fam,ico:'🎫',n:'Un ticket arrive',d:'Bernard entre par la sortie, prend le carton aux palettes et le pose à la trappe d\'entrée, le bureau s\'allume',w:'Un ticket lancé (▶ Implémenter) trouve un bureau libre',ok,
    play:{len:25e3,speed:1,setup:atDemo(d=>{const q=d.queue.shift();d.rooms.push({run:'demo-arrive',ticket:q?q.ticket:'DM-1000',title:'Démonstration',repo:'dm/site',poste:'cadrage',states:{cadrage:'run'},tok:0,since:new Date().toISOString()});},d=>{d.rooms=d.rooms.slice(0,AT_NB-1);})}}); // tous les bureaux pris : un se libère d'abord, sans scène
  out.push({fam,ico:'📦',n:'Un ticket sort',d:'PR ouverte : Bernard récupère le carton à la trappe de sortie et l\'emporte par la porte',w:'Fin de la chaîne (PR, revue et retours traités)',ok,
    play:{len:45e3,speed:1,setup:atDemo(d=>{const r=atFirst(d);d.rooms=d.rooms.filter(x=>x!==r);})}});
  out.push({fam,ico:'✓',n:'Un poste rend son verdict',d:'Le ✓ apparaît, l\'agent s\'étire, le carton glisse au poste suivant',w:'Chaque poste qui finit',ok,
    play:{len:12e3,speed:1,setup:atDemo(d=>{const r=atFirst(d), ks=AT_DESKS.filter(p=>!p.gate).map(p=>p.k), j=Math.max(0,ks.indexOf(r.poste));r.states=r.states||{};r.states[ks[j]]='ok';r.poste=ks[Math.min(ks.length-1,j+1)];r.states[r.poste]='run';r.gate=null;r.back=false;})}});
  out.push({fam,ico:'✋',n:'Le boss va à la porte',d:'Une gate t\'attend : il quitte son fauteuil et va devant le bureau, son bouton clignote',w:'Ton plan (avec ce que j\'ai compris), l\'escalade, la relecture de la PR',ok,
    play:{len:25e3,speed:1,setup:atFromChair(atDemo(d=>{const r=d.rooms.filter(x=>!x.gate).pop()||d.rooms[0];r.gate='gate_plan';r.poste='gate';r.states=r.states||{};r.states.gate='wait';r.note='✋ ton plan';},atNoGate))}});
  out.push({fam,ico:'🚨',n:'Escalade',d:'Après 3 tours, la chaîne demande un humain : gyrophare au bas du U',w:'L\'orchestrateur n\'arrive pas à conclure',ok,
    play:{len:20e3,speed:1,setup:atFromChair(atDemo(d=>{const r=atFirst(d);r.gate='gate_escalade';r.note='🧑‍⚖️ la chaîne demande un humain';},atNoGate))}});
  out.push({fam,ico:'↩',n:'Retour au code',d:'Un contrôle bloque : le carton recule jusqu\'au Code, « encore ? »',w:'Un poste de contrôle rend un bloquant',ok,
    play:{len:15e3,speed:1,setup:atDemo(d=>{const r=atFirst(d);r.states=r.states||{};for(const k of ['cadrage','gate','code','regles'])r.states[k]='ok';r.states.securite='bloq';r.poste='code';r.back=true;r.gate=null;r.note='🔒 bloquant → retour au code';})}});
  out.push({fam,ico:'🧯',n:'Poste en panne',d:'Son sous-workflow a échoué : fumée sur l\'écran, un pompier arrive avec un extincteur',w:'Un poste plante (API d\'un agent indisponible…)',ok,
    play:{len:20e3,speed:1,setup:atDemo(d=>{const r=atFirst(d);r.states=r.states||{};r.states.tests='err';})}});
  out.push({fam,ico:'🌙',n:'Le soir au 1er',d:'Le soir et le week-end, comme au RDC : les bureaux où un ticket tourne restent éclairés, chaque poste sous sa lampe, le boss sous la sienne ; Bernard est rentré',w:'Hors des heures de bureau',ok,
    play:{len:20e3,speed:60,setup:s=>{atDemo(()=>{},d=>{d.rooms=d.rooms.slice(0,1);})();T=parisMidnight(s)+22.5*36e5;SCENE_DEMO.e=T+20e3*60;}}}); // deux bureaux libres, pour voir ceux qui restent éclairés
  if(cl)out.push({fam,ico:'🧹',n:cl.name+' · ménage du 1er',d:'Après le RDC, chaque bureau et l\'entrepôt, avec son chariot',w:'Le soir des jours ouvrés, après le RDC',c:cl,ok,
    play:{len:AT_CLEAN_DUR,speed:60,setup:s=>{const u=atCleanVisit(cl,s);
      if(!u){SCENE_DEMO.visit={c:cl,v:{s:s-CLEAN_DUR,e:s,r:rng(keySeed(cl.key)*7919+daySeed(s))}};SCENE_DEMO.e=s+AT_CLEAN_DUR;return;} // pas de ménage ce jour-là : il monte maintenant
      T=u.s;SCENE_DEMO.e=u.e;needTeleport=true;}}});
  return out;
}
// ---------- jour et nuit (42-light.js) : fenêtres, voile du soir ----------
// Comme au RDC : le ciel des fenêtres suit le soleil à Paris, le voile de nuit s'ouvre seulement là où ça travaille.
// Comme au RDC aussi, le boss et les agents restent le soir et le week-end (la chaîne tourne à toute heure) : seul
// Bernard, un humain, rentre chez lui hors des heures de bureau.
const AT_WINDOWS=[1,3.5,6,32.5,35,37.5]; // en cases : de part et d'autre du grand tableau
// le tableau noir « Runs du jour », dans le couloir entre l'entrepôt et le bureau du boss, sous la ligne de marche (hors de
// tout chemin), purement indicatif comme ceux des autres étages : rien au clic, l'historique est dans « Chaîne · bilan ».
// Compté par ticket (dataset atelier, jour), les reprises à part ; en rejeu, à l'heure du curseur (atJourAt).
const AT_JOUR={x:12.9*AT_TS,y:14.4*AT_TS,w:6.5*AT_TS,h:1.62*AT_TS};
function atJourBoard(){
  const {x:bx,y:by,w:bw,h:bh}=AT_JOUR, d=(ATELIER&&ATELIER.jour)||{}, f=`12px ${FONT_MONO}`, ink='#e8e2d0';
  const j=boardLive(ATELIER)?{...Object.fromEntries(['tickets','cours','sortis','pannes','reprises','tok'].map(k=>[k,+d[k]||0])),part:true}:atJourAt(T), v=(s,rel)=>rel?[relTxt(s),REL_INK]:[s,ink];
  R(ctx,bx-4,by-3,bw+8,bh+6,'#8a6040');R(ctx,bx,by,bw,bh,'#24352c');R(ctx,bx+6,by+bh-4,bw-12,3,'#a37650');
  atTxt('RUNS DU JOUR',bx+8,by+13,'#f4efe4',`bold 12px ${FONT_MONO}`,'left');
  let rp=j.reprises?'↻ '+plural(j.reprises,'reprise','reprises'):'';ctx.font=f;if(ctx.measureText(rp).width>bw-110)rp='↻ '+j.reprises+' repr.'; // 2 chiffres : abrégé
  atTxt(rp&&j.rel?relTxt(rp):rp,bx+bw-8,by+13,j.rel?REL_INK:'#c9c2ae',f,'right');
  R(ctx,bx+8,by+17,bw-16,1,'rgba(244,239,228,.4)');
  [[ST_VIF.info,j.cours+' en cours',ink],[ST_VIF.ok,...v(j.sortis+'/'+j.tickets+' sortis',j.rel)],[ST_VIF.err,...v(plural(j.pannes,'panne','pannes'),j.rel)],
   [ST_VIF.warn,...v((j.part&&!j.tokRel?'~':'')+tokK(j.tok)+' jet.',j.tokRel)]]
    .forEach(([c,t,i],k)=>{const cx=bx+8+(k%2)*(bw/2-6), cy=by+30+Math.floor(k/2)*15;R(ctx,cx,cy-7,7,7,c);atTxt(t,cx+11,cy,i,f,'left');});
}
const atOpen=()=>officeOpen(T);
// le titre de l'étage affiché, RDC compris : une plaque au début du bandeau sombre du haut, même place et même dessin
// partout, le nom tiré de ETAGES (audit UX 4.2) ; seulement quand l'immeuble a plusieurs étages
function floorTitle(){
  if(floorsOn().length<2)return;
  if(typeof hudOn==='function'&&hudOn()&&!TV)return; // le HUD dit l'étage en haut et sur sa carte : la plaque passerait sous la fiche compacte
  const e=ETAGES[FLOOR];if(e)plaque(ctx,10,6,(e.n+' · '+e.nom).toUpperCase(),e.c);
}
// l'heure du relevé de l'étage affiché (1er, 2e, 3e) : celle des valeurs ⏱ de ses tableaux noirs en rejeu ; '' ailleurs, et
// à l'heure du relevé (rien n'y est marqué)
function floorReleve(){const d=FLOOR===1?ATELIER:FLOOR===2?REDACTION:FLOOR===3?RETOURS:null, g=d&&ms(d.generated_at);return g&&!releveNear(d)?hm(g):'';}
const releveTxt=()=>{const h=floorReleve();return h?' · ⏱ = relevé de '+h:'';};
// en rejeu : un liseré ambre autour du plan et « ⏪ Rejeu 11:00 » au bout des onglets d'étage, hors du dessin, au même endroit
// à chaque étage (audit UX 4.3), suivi de la légende des ⏱ aux étages qui en ont ; chaque seconde (90-boot.js)
function replayMark(){
  const on=!atLive(), w=document.querySelector('.stage .cv-wrap');if(w&&w.classList)w.classList.toggle('rejeu',on);
  const bar=document.querySelector('.floorbar');if(!bar)return;
  let p=document.getElementById('rejeu');
  if(!p){p=document.createElement('span');p.id='rejeu';p.className='rejeu-pill';bar.appendChild(p);}
  const t=on?'⏪ Rejeu '+hm(T)+' · '+((ETAGES[FLOOR]||{}).n||'')+releveTxt():'';
  p.hidden=!on;if(p.textContent!==t)p.textContent=t;
}
// xs : les fenêtres d'un étage, en cases (celles du 1er par défaut)
function atWindows(now,xs){
  const sky=skyColor(T), T_=AT_TS;
  for(const x of xs||AT_WINDOWS){R(ctx,x*T_+4,T_+4,T_*1.5,20,'#e7e1d3');R(ctx,x*T_+6,T_+6,T_*1.5-4,16,sky);drawStars(x*T_+6,T_+6,T_*1.5-4,16,now);
    themeWindow(x*T_+6,T_+6,T_*1.5-4,16,now,x);R(ctx,x*T_+4+T_*.75,T_+4,2,20,'#e7e1d3');}
}
// La nuit des étages, la même au 1er, au 2e, au 3e et au -1 : le voile du RDC (42-light.js), qui suit le soleil.
// S : la mémoire de l'étage ; o.rooms : ses pièces [x0,y0,x1,y1,allumée] en cases (bornes comprises, comme
// LAYOUT.light_rooms), qui s'allument et s'éteignent en fondu avec leurs plafonniers, comme la cantine du RDC ; o.rects :
// des aplats retirés au voile [x,y,w,h,a] ; o.spots : {x,y,r,a,c} (c : halo coloré, comme les lampes du RDC) ; o.track :
// ceux qui marchent (le masque se refait plus souvent quand ils bougent, pour que leur lumière les suive) ; o.closed :
// hors des heures de bureau, la veilleuse même si le soleil est levé (le soir d'été, le week-end)
function floorNight(S,o,now){
  const d=daylight(T), dark=Math.max((1-d.k)*NIGHT_MAX,o.closed?NIGHT_MAX:0);if(dark<.02){S.lv=null;return;}
  const W_=AT_W/LQ, H_=AT_H/LQ, rooms=o.rooms||[], spots=o.spots||[], halo=rooms.length>0||spots.some(q=>q.c);
  if(!S.cv||S.cv[2].height!==AT_H)S.cv=[lightCanvas(W_,H_),lightCanvas(W_,H_),lightCanvas(AT_W,AT_H)];
  if(!S.lv||S.lv.length!==rooms.length)S.lv=rooms.map(z=>z[4]?1:0);
  const sig=(o.track||[]).map(q=>Math.round(q.x/4)+','+Math.round(q.y/4)).join(' ');
  if(now-S.at>200||!S.at||sig!==S.sig&&now-S.at>40){const dt=S.at?Math.min(1000,now-S.at):LIGHT_FADE;S.at=now;S.sig=sig;
    rooms.forEach((z,i)=>{S.lv[i]+=((z[4]?1:0)-S.lv[i])*Math.min(1,dt/LIGHT_FADE);});
    const tint=mixC([10,14,40],d.morning?[70,40,24]:[66,30,52],d.twi*.7), m=S.cv[0].getContext('2d');
    m.setTransform(1,0,0,1,0,0);m.globalCompositeOperation='source-over';m.clearRect(0,0,W_,H_);
    m.fillStyle=`rgba(${tint[0]},${tint[1]},${tint[2]},${dark})`;m.fillRect(0,0,W_,H_);
    m.setTransform(1/LQ,0,0,1/LQ,0,0);m.globalCompositeOperation='destination-out';
    for(const [x,y,w,h,a] of o.rects||[]){m.fillStyle=`rgba(0,0,0,${a})`;m.fillRect(x,y,w,h);}
    rooms.forEach((z,i)=>{const lv=S.lv[i];if(lv<.01)return;const [x0,y0,x1,y1]=z;
      m.fillStyle=`rgba(0,0,0,${(.22*lv).toFixed(3)})`;m.fillRect(x0*AT_TS,y0*AT_TS-6,(x1-x0+1)*AT_TS,(y1-y0+1)*AT_TS+6);
      for(const [x,y] of floorLamps(z))softSpot(m,x,y,2.6*AT_TS,.7*lv);});
    for(const q of spots)softSpot(m,q.x,q.y,q.r,q.a);
    const l=S.cv[1].getContext('2d');l.clearRect(0,0,W_,H_);l.filter='blur(3px)';l.drawImage(S.cv[0],0,0);l.filter='none';
    const h=S.cv[2].getContext('2d'), f=Math.min(1,dark/NIGHT_MAX*1.4);h.clearRect(0,0,AT_W,AT_H);
    if(halo){for(const q of spots)if(q.c)softSpot(h,q.x,q.y,q.r*.9,0,q.c.replace(/[\d.]+\)$/,mm=>(parseFloat(mm)*f).toFixed(3)+')'));
      rooms.forEach((z,i)=>{const lv=S.lv[i];if(lv<.01)return;for(const [x,y] of floorLamps(z))softSpot(h,x,y,2.2*AT_TS,0,`rgba(255,226,170,${(.07*lv*f).toFixed(3)})`);});}}
  const sm=ctx.imageSmoothingEnabled;ctx.imageSmoothingEnabled=true;ctx.drawImage(S.cv[1],0,0,AT_W,AT_H);ctx.imageSmoothingEnabled=sm;
  if(halo){ctx.save();ctx.globalCompositeOperation='lighter';ctx.drawImage(S.cv[2],0,0);ctx.restore();}
}
// les plafonniers d'une pièce : une flaque de lumière toutes les 3 cases (ceilingLamps du RDC, aux cases des étages)
function floorLamps([x0,y0,x1,y1]){const xs=[], ys=[], w=x1-x0+1, h=y1-y0+1;
  if(w<=3)xs.push((x0+x1+1)/2);else for(let x=x0+1.5;x<=x1+.5;x+=3)xs.push(x);
  if(h<=3)ys.push((y0+y1+1)/2);else for(let y=y0+1.5;y<=y1+.5;y+=3)ys.push(y);
  return xs.flatMap(x=>ys.map(y=>[x*AT_TS,y*AT_TS]));}
// chacun lisible (le voile s'ouvre autour de lui, comme au RDC) ; ceux qui travaillent ont leur lampe de bureau et leur écran
function floorPeopleSpots(people){const out=[];
  for(const [c] of people){if(!c.sprite||!c.pos||c.ghost)continue;const {x,y}=c.pos;out.push({x,y:y-26,r:30,a:.8});
    if(c._st&&['run','gate','err'].includes(c._st.st)&&!c.moving)out.push({x:x+10,y:y-20,r:30,a:.85,c:'rgba(255,214,150,.18)'},{x,y:y-34,r:16,a:.6,c:'rgba(120,200,255,.14)'});}
  return out;}
// la lampe du bureau du boss, toujours allumée (comme au RDC)
const floorBossLamp=(x,F)=>({x,y:F-14,r:46,a:.85,c:'rgba(255,214,150,.2)'});
const AT_NIGHT={};
function atNight(slots,now){
  const rects=[], spots=[];
  slots.forEach((r,i)=>{const sweep=AT_MEM.clean&&AT_MEM.clean.stop.i===i;if(!r&&!sweep)return;const g=AT_G[i];
    rects.push([g.X0,AT_Y0,g.X1-g.X0,AT_Y1-AT_Y0,r?.45:.25]);
    if(!r)return;
    for(const p of AT_WORK){const s=atSpot(g,p.k);spots.push({x:s.x,y:s.feet-24,r:1.7*AT_TS,a:.9});} // chaque poste, sous sa lampe
    spots.push({x:g.cx,y:(g.yTop+g.yBot)/2,r:(g.cxR-g.cxL)/2,a:.5});}); // le tapis
  for(const h of AT_HITS)if(h.kind==='agent'||h.kind==='bernard'||h.kind==='cleaner'||h.kind==='pompier')spots.push({x:h.x+14,y:h.y+30,r:42,a:.95});
  for(const q of AT_LIT)spots.push({x:q.x,y:q.y-26,r:42,a:.95}); // comme au RDC (42-light.js) : le boss, et ceux qui marchent, dans leur lumière
  spots.push({x:AT_CHAIR.x,y:AT_CHAIR.y-14,r:3.2*AT_TS,a:.9}, // la lampe du bureau du boss, toujours allumée
    {x:AT_W/2,y:2.6*AT_TS,r:6*AT_TS,a:.7}, // le grand tableau
    {x:AT_W-10,y:AT_Y1+40,r:40,a:.5},{x:AT_CAFE.x,y:AT_CAFE.y-20,r:30,a:.5}); // la sortie, la machine à café
  floorNight(AT_NIGHT,{rects,spots,track:AT_LIT},now);
}
// ---------- l'image ----------
function renderAtelier(now){
  // en rejeu rapide, on marche plus vite, comme au RDC (walkBoost, 35-state.js) : les scènes suivent le curseur
  const dt=(AT_MEM.last?Math.min(.1,(now-AT_MEM.last)/1000):0)*walkBoost();AT_MEM.last=now;
  AT_H=atRows(1)*AT_TS; // le 1er seul se dessine ici, même appelé sans setFloor (tests, galerie)
  if(!AT_BG)AT_BG=atBackground();
  ctx.drawImage(AT_BG,0,0);atWindows(now);atJourBoard();AT_HITS=[];AT_LIT=[];
  // un saut du curseur (plus de 2 min de l'heure du plan) ou un passage du direct au rejeu : l'étage se pose sans rejouer
  const live=atLive(), jump=AT_MEM.lastT!=null&&(Math.abs(T-AT_MEM.lastT)>120e3||live!==AT_MEM.live), sig=atSig();
  if(jump){AT_MEM.fresh=true;AT_MEM.scenes=[];AT_MEM.leaving=atNone();AT_MEM.rooms={};AT_MEM.cart={};}
  AT_MEM.lastT=T;AT_MEM.live=live;
  const crewFresh=AT_MEM.fresh;
  if(AT_MEM.src!==ATELIER||AT_MEM.sig!==sig){AT_MEM.src=ATELIER;AT_MEM.sig=sig;atDiff(now);}

  const slots=atSlots(), d=ATELIER||{}, cl=atCleaner();AT_MEM.clean=cl&&atCleanerAt(cl,T);
  atCrewTick(slots,dt,crewFresh);
  atCorridor(now);
  for(const k of Object.keys(AT_MEM.ext))if(now-AT_MEM.ext[k].seen>3e3)delete AT_MEM.ext[k];
  slots.forEach((r,i)=>atRoom(r,i,now,dt));
  if(boardLive(ATELIER))atWarehouse(d.queue||[],d.pannes||[],now);else atWarehouse(atQueueAt(T),atPannesAt(T),now);
  atWanderTick(slots,now,dt);
  const people=[];
  for(const w of AT_MEM.wander){const a=atWorker(w.i*20+AT_POSTES.findIndex(p=>p.k===w.k),w.walk.pos.x,w.walk.pos.y,w.walk.dir,false,(AT_POSTES.find(p=>p.k===w.k)||{}).n);
    if(!a)continue;a.moving=w.phase!=='stay';a.pose='stand';a._st={st:'idle'};a._at={i:w.i,k:w.k,s:'wander'};people.push([a,null,false]);
    atHit('agent',w.walk.pos.x-14,w.walk.pos.y-56,28,58,{i:w.i,k:w.k});}
  for(const w of AT_MEM.crew.walk){if(w.delay>0)continue;const p=w.w.pos, a=atWorker(w.i*20+AT_DESKS.findIndex(q=>q.k===w.k),p.x,p.y,w.w.dir,false,(AT_POSTES.find(q=>q.k===w.k)||{}).n);
    if(!a)continue;a.moving=true;a.pose='stand';a._st={st:'idle'};people.push([a,null,false]);} // les équipes qui montent ou redescendent
  atScenes(now,dt,people);
  if(AT_MEM.clean){const m=AT_MEM.clean, a=Object.assign(Object.create(Object.getPrototypeOf(cl)),cl,{pos:{x:m.x,y:m.y},tile:null,dir:m.dir,moving:m.moving||!!m.sweeping,pose:'stand',present:true,_st:{st:'idle'}});
    const [dx,dy]={left:[-20,0],right:[20,0]}[m.dir]||[20,2];
    people.push([a,()=>drawCart({x:m.x+dx,y:m.y+dy}),false,()=>{if(!m.moving)E('🧹',m.x,m.y-66,12);}]);atHit('cleaner',m.x-14,m.y-56,28,58,{});}
  atBoss(slots,now,dt,people);
  people.push([{pos:{x:0,y:AT_SOFA.y+18}},null,false,()=>atSofaFront(AT_SOFA.x,AT_SOFA.y+10)]); // devant ceux qui y sont assis, derrière ceux qui passent
  people.sort((a,b)=>a[0].pos.y-b[0].pos.y).forEach(([c,d,before,after])=>{if(before&&d)d();if(c.ghost)atGhost(c,now);else drawChar(c,now);if(!before&&d)d();if(after)after();});
  for(const [c] of people)if(c.name&&!c.ghost)AT_LIT.push(c.pos); // promeneurs, Bernard, l'agent d'entretien, le boss en route
  atNight(slots,now);
  atBoard(slots);
  const hp=atPickedAt();if(hp)selHalo(hp.x,hp.y-26,AT_W,AT_H); // comme au RDC : le plan s'assombrit autour de celui qu'on a choisi
  atPicked(slots,now);
  floorTitle();
}
// où est celui qu'on a choisi : un agent (à sa place ou en promenade), ou le boss (sa fiche ouverte à l'étage)
function atPickedAt(){
  if(AT_PICK&&AT_PICK.kind==='agent'){const w=atWandering(AT_PICK.i,AT_PICK.k);return w?w.walk.pos:atHome(AT_PICK.i,AT_PICK.k);}
  const b=chars.find(c=>c.boss);return b&&sel===b.key&&AT_MEM.boss?AT_MEM.boss.walk.pos:null;
}
// l'agent choisi : un anneau sous ses pieds, et le chemin jusqu'à sa place quand il n'y est pas
function atPicked(slots,now){
  if(!AT_PICK||AT_PICK.kind!=='agent')return;
  const w=atWandering(AT_PICK.i,AT_PICK.k), home=atHome(AT_PICK.i,AT_PICK.k), at=w?w.walk.pos:home, p=(Math.sin(now/260)+1)/2;
  ctx.save();ctx.strokeStyle='#ffffff';ctx.lineWidth=2;ctx.globalAlpha=.6+.4*p;ctx.beginPath();ctx.ellipse(at.x,at.y+1,16+p*3,6+p,0,0,7);ctx.stroke();ctx.restore();
  if(w){const path=atWanderPath(AT_PICK.i,AT_PICK.k,w.spot).reverse();path[0]=at;
    ctx.save();ctx.setLineDash([4,6]);ctx.lineDashOffset=-now/50;ctx.strokeStyle='rgba(255,255,255,.85)';ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(path[0].x,path[0].y);for(const q of path.slice(1))ctx.lineTo(q.x,q.y-4);ctx.stroke();ctx.restore();
    ctx.strokeStyle='#ffffff';ctx.strokeRect(home.x-14,home.y-24,28,26);atPill('sa place',home.x,home.y-30,'#1c1f26');}
}
// ---------- clic et survol ----------
function atHitAt(e){
  const r=cv.getBoundingClientRect(), mx=(e.clientX-r.left)*AT_W/r.width, my=(e.clientY-r.top)*AT_H/r.height;
  for(let k=AT_HITS.length-1;k>=0;k--){const h=AT_HITS[k];if(h.kind!=='room'&&mx>=h.x&&mx<h.x+h.w&&my>=h.y&&my<h.y+h.h)return h;}
  for(let k=AT_HITS.length-1;k>=0;k--){const h=AT_HITS[k];if(mx>=h.x&&mx<h.x+h.w&&my>=h.y&&my<h.y+h.h)return h;}
  return null;
}
function atelierClick(e){
  const h=atHitAt(e), slots=atSlots();AT_PICK=null;ATSEL=null;sel=null;SEL_BACK=[];
  if(h&&h.kind==='boss'){const b=chars.find(c=>c.boss);if(b){select(b.key);return;}} // la même fiche qu'au RDC, dans le panneau
  if(h&&h.kind==='gate'){ATSEL=slots[h.i]?slots[h.i].run:null;renderSide(true);atGateFocus();return;} // la décision, en haut de la fiche du bureau
  if(h&&h.kind==='agent'){AT_PICK={kind:'agent',i:h.i,k:h.k};ATSEL=slots[h.i]?slots[h.i].run:null;}
  else if(h&&(h.kind==='queue'||h.kind==='panne'))AT_PICK={kind:h.kind,run:h.run};
  else if(h&&h.kind==='room')ATSEL=slots[h.i]?slots[h.i].run:null;
  renderSide(true);
}
function atelierHover(e){
  const h=atHitAt(e), slots=atSlots();cv.style.cursor=h&&(h.kind!=='room'||slots[h.i])?'pointer':'default';
  let s='';
  if(h&&h.kind==='agent'){const r=slots[h.i], w=atWandering(h.i,h.k);s=atLabel(h.k)+' · bureau '+(h.i+1)+' · '+(w?'se promène':atStateText(r,h.k));}
  else if(h&&h.kind==='cleaner'&&AT_MEM.clean)s=(atCleaner()||{}).name+' · '+atCleanLabel(AT_MEM.clean);
  else if(h&&h.kind==='pompier')s='Pompier · le poste '+atLabel(h.k)+' du bureau '+(h.i+1)+' est en panne (son sous-workflow a échoué) : il éteint le feu tant que la panne dure';
  else if(h&&h.kind==='boss')s=((chars.find(c=>c.boss)||{}).name||'Le boss')+' · sa fiche, comme au RDC';
  else if(h&&h.kind==='gate'){const r=atSlots()[h.i];s=r?'✋ '+r.ticket+' · '+(AT_GATE_TXT[r.gate]||'à décider')+' : clique pour décider':'';}
  else if(h&&h.kind==='bernard')s='Bernard · apporte les tickets de l\'entrepôt et emporte ceux qui sortent';
  else if(h&&h.kind==='queue'){const q=((ATELIER&&ATELIER.queue)||[]).find(x=>x.run===h.run);s=q?q.ticket+' · attend un bureau libre':'';}
  else if(h&&h.kind==='panne'){const p=((ATELIER&&ATELIER.pannes)||[]).find(x=>x.run===h.run);s=p?p.ticket+' · en panne à '+atStepName(p.poste)+(p.cause?' · '+atCauseTxt(p):''):'';}
  else if(h&&slots[h.i]){const r=slots[h.i];s=(r.ticket||'')+' · '+atLabel(r.poste)+(r.note?' · '+r.note:'');}
  if(s){tip.style.display='block';tip.style.left=e.clientX+'px';tip.style.top=e.clientY+'px';tip.textContent=s;}else tip.style.display='none';
}
function atStateText(r,k){
  const s=atState(r,AT_POSTES.find(p=>p.k===k)||{k});
  return {idle:'somnole à sa place',run:'au travail'+(r&&r.lot?' : '+r.lot:''),bloq:'bloquant : renvoie au code',err:'en panne (son sous-workflow a échoué) : un pompier arrive avec un extincteur',ok:'a rendu son verdict : validé',
    avis:'a rendu un avis',skip:'sauté pour ce ticket',wait:'attend son tour',rep:'fait par le run d\'avant la reprise'}[s]||'';
}
// ---------- panneau : les bureaux, la fiche d'un ticket ----------
const atBar=r=>'<div class="at-bar">'+AT_POSTES.map(p=>{const s=(r.states||{})[p.k];return `<i class="${s||''}" title="${esc(p.n+(s?' : '+AT_ST[s][1]:''))}"></i>`;}).join('')+'</div>';
function atTag(r){const p=AT_POSTES.find(x=>x.k===r.poste);
  return r.gate?'<span class="at-tag wait">✋ t\'attend</span>':r.back?'<span class="at-tag bloq">🔒 retour au code</span>':p?`<span class="at-tag run">${p.i} ${esc(p.n)}</span>`:'';}
function atelierListHtml(rooms,q,pn){pn=pn||[];
  return `<h2 class="at-h">🏭 Atelier d'implémentation <span class="cnt">${rooms.length}/${AT_NB}</span></h2>`+
    (rooms.length?rooms.map((x,i)=>`<button class="at-room" data-run="${esc(x.run)}"><span class="at-top"><span><span class="mut">Bureau ${x._b||i+1}</span> · <b class="mono">${esc(x.ticket||'…')}</b></span>${atTag(x)}</span>
      <span class="at-title">${esc(x.title||'')}</span>${atBar(x)}<span class="mut">${esc(String(x.repo||'').split('/').pop())}${x.tour?' · tour '+esc(x.tour):''} · ${Math.round((x.tok||0)/1e3)} k jetons${x.lot?' · '+esc(x.lot):''}</span></button>`).join('')
    :'<div class="note">Aucun ticket sur la chaîne. Lance-le depuis la fiche d\'un ticket (▶ Implémenter) : plan seulement, complet ou essai.</div>')+
    `<h2 class="at-h">⏳ File d'attente <span class="cnt">${q.length}</span></h2>`+
    (q.length?q.map(x=>`<div class="ap-row"><span class="ap-k">${esc(x.ticket||'…')}</span><span class="ap-t">attend un bureau libre</span><span class="ap-k">${esc(hm(ms(x.since)))}</span></div>`).join(''):'<div class="mut">Personne n\'attend.</div>')+
    (pn.length?`<h2 class="at-h">🧯 En panne <span class="cnt">${pn.length}</span></h2>`+pn.map(x=>`<div class="ap-card"><span class="sctag err">en panne</span><div class="ap-l"><span class="ap-k">${esc(x.ticket||'…')}</span><span class="ap-c">${esc(String(x.repo||'').split('/').pop())}</span></div><div class="ap-t">Arrêté à <b>${esc(atStepName(x.poste))}</b>${x.url?` <a href="${esc(x.url)}" target="_blank" rel="noopener" title="L'étape en échec dans Kronn">↗</a>`:''}${x.cause?`<br><span class="at-cause">${esc(atCauseTxt(x))}</span>`:''}<br><span class="mut">${esc(x.title||'')}</span></div></div>`).join('')+
      '<div class="note">Relance le ticket (▶ Implémenter) : la chaîne reprend où elle s\'est arrêtée, avec le dossier et la branche du run en panne.</div>':'')+
    '<div class="note at-scope">Cet étage implémente, ouvre la PR et traite sa revue et ses retours. La CI, l\'env de branche et les mises en prod restent au RDC.</div>';
}
// les postes du bureau pour sa fiche (postesHtml, 51-scene.js) ; le poste en cours dit sa dernière action
const atDoing=a=>a?(a.stale?'rien depuis '+Math.floor(a.age/60e3)+' min':a.ico+' '+a.txt+' · '+a.n+' actions, la dernière '+atAgo(a.age)):'';
function atPosteRows(r){
  const st=r.states||{}, doing=atDoing(atAct(r));
  return AT_POSTES.map(p=>{const s=st[p.k]||'';return {...p,s,tag:s?AT_ST[s][1]:'',t:s==='run'&&r.poste===p.k?doing:s==='bloq'&&r.back?'bloquant : retour au code':''};});
}
// « En ce moment » : seulement ce qu'aucune carte de poste ne dit (l'orchestrateur, les contrôles en parallèle)
function atNowHtml(r){
  if(r.gate)return '';
  const s=r.states||{}, a=atAct(r), st=r.poste?atStepName(r.poste):AT_ORCH[r.etape]?'🧠 '+AT_STEP[r.etape]:'';
  if(r.etape==='controles'&&atFait(r)){const ks=AT_CTRL.filter(c=>s[c]);
    return `<div class="at-box run">En ce moment : <b>👥 Contrôles</b> · ${plural(ks.length,'poste lancé','postes lancés')} en parallèle, ${plural(ks.filter(c=>s[c]!=='run').length,'rapport rendu','rapports rendus')}</div>`;}
  if(!(a||st)||(r.poste&&s[r.poste]==='run'&&Object.values(s).filter(x=>x==='run').length<=PO_RUN_MAX))return '';
  return `<div class="at-box run">En ce moment : <b>${esc(st||'…')}</b>${a?' · '+esc(atDoing(a)):''}</div>`;
}
function atelierFicheHtml(r,i){
  const rows=atPosteRows(r), cap=[r.tour?'tour '+r.tour:'',r.lot||'',Math.round((r.tok||0)/1e3)+' k jetons',r.since?'depuis '+hm(ms(r.since)):''].filter(Boolean).join(' · ');
  const gate=r.gate?`<div class="at-gate"></div>${r.url?`<a class="at-link" href="${esc(r.url)}" target="_blank" rel="noopener">↗ Lire en entier dans Kronn</a>`:''}`:'';
  const note=r.note&&!r.gate&&!(r.back&&rows.some(x=>x.s==='bloq'))?`<div class="at-box${r.back?' bloq':''}">${esc(r.note)}</div>`:'';
  return `<button class="at-back">‹ L'atelier</button>
    <div class="ap-l po-head"><span class="ap-k">${esc(r.ticket||'…')}</span><span class="ap-k">Bureau ${i+1}</span>${r.repo?`<span class="ap-c">${esc(r.repo)}</span>`:''}</div>
    <div class="at-title big po-title">${esc(r.title||'')}</div>${postesHtml(rows,{gate:!!r.gate,cap,mid:gate+atNowHtml(r)+note})}
    ${r.reprise?`<div class="at-box rep">↻ Repris ${esc(r.reprise.poste==='controles'?'aux contrôles':r.reprise.poste==='livraison'?'à la PR':'au '+atStepName(r.reprise.poste))} après : <b>${esc(atStepName(r.reprise.panne))}</b> en panne${r.reprise.cause?' ('+esc(atCauseTxt(r.reprise))+')':''}.${r.reprise.url?` <a href="${esc(r.reprise.url)}" target="_blank" rel="noopener">↗ le run d'avant</a>`:''}</div>`:''}`+
    (r.url?`<a class="at-link" href="${esc(r.url)}" target="_blank" rel="noopener">↗ Le run dans Kronn</a>`:'')+
    (r.etape==='controles'&&atFait(r)?faitSousHtml(atFait(r),atCtrlPostes(),r.states,null):'');
}
function atRoomScene(box,r,i){
  const a=atAct(r);
  roomScene(box,'Bureau '+(i+1)+' · Atelier',atPosteRows(r),{gate:!!r.gate,ask:r.gate==='gate_plan'?"Mon plan est prêt. Je t'attends.":'',back:r.back,
    say:a&&!a.stale?a.txt:!r.poste&&AT_ORCH[r.etape]?AT_STEP[r.etape]:'',sub:a&&!r.gate?(a.stale?'rien depuis '+Math.floor(a.age/60e3)+' min':atAgo(a.age)):''});
}
// les bureaux dont une gate t'attend : comptés et décidés aussi depuis la fiche du boss (50-panel.js, gateTotal)
const atGateRooms=()=>typeof atelierOn==='function'&&atelierOn()?atSlots().map((r,i)=>r&&r.gate?{r,i}:null).filter(Boolean):[];
// la carte de décision de la fiche ouverte, montrée (clic sur le boss à la porte ou sur son étiquette)
function atGateFocus(){const n=document.querySelector('.atelier .gatecard');if(n&&n.scrollIntoView)n.scrollIntoView({block:'nearest'});}
// gate du bureau : la carte de décision du Bureau (55-actions.js), ou null quand rien n'attend
const atGate=r=>{if(!r.gate)return null;const g=GATES.find(x=>x.run===r.run);return {run:r.run,wf_name:g?g.wf_name:'Implémenter un ticket',_s:ms(r.since)};};
// fiche d'un agent de l'étage : son poste, son bureau, ce qu'il fait, et où est sa place
function atAgentHtml(pick,slots){
  const r=slots[pick.i], w=atWandering(pick.i,pick.k), p=AT_POSTES.find(x=>x.k===pick.k)||{i:'',n:pick.k}, g=AT_G[pick.i];
  const where=w?(w.spot.sit?'sur le canapé':w.spot.cafe?'au café':'dans le couloir'):'';
  return `<button class="at-back">‹ L'atelier</button><h2 class="at-h">${p.i} ${esc(p.n)} <span class="cnt">bureau ${pick.i+1}</span></h2>
    <div class="at-box${atState(r,p)==='bloq'||atState(r,p)==='err'?' bloq':''}">${esc(w?'Se promène '+where+' : le bureau est libre, il reviendra à sa place.':atStateText(r,pick.k))}</div>
    <div class="mut">${r?'Sur <b class="mono">'+esc(r.ticket||'')+'</b> · '+esc(r.title||''):'Bureau libre'}</div>
    <div class="mut">Sa place : bureau ${pick.i+1}, ${({L:'côté gauche du tapis',R:'côté droit du tapis'})[atSpot(g,pick.k).side]||'au fond, derrière le tapis'}${w?' (le chemin est tracé sur le plan)':''}.</div>`+(r&&!w?atFaitAgent(r,pick.k):'');
}
// fiche d'une palette en panne : où et pourquoi, le conseil selon la cause, le lien vers l'étape en échec dans Kronn
const atPanneHtml=pn=>`<h2 class="at-h">🧯 ${esc(pn.ticket||'…')} <span class="cnt">en panne</span></h2><div class="at-box bloq">Arrêté à <b>${esc(atStepName(pn.poste))}</b>${pn.cause?' : '+esc(pn.cause):''}.</div>`+
  (pn.cause_type?`<div class="mut">Cause : ${esc((AT_CAUSE[pn.cause_type]||AT_CAUSE.autre).join(' '))}</div>`:'')+
  `<div class="at-box">${esc(pn.cause_type?atConseil(pn):'Relance le ticket (▶ Implémenter) : la chaîne reprend là, avec le dossier et la branche du run en panne.')}</div><div class="mut">${esc(pn.title||'')}</div>${pn.url?`<a class="at-link" href="${esc(pn.url)}" target="_blank" rel="noopener">↗ L'étape en échec dans Kronn</a>`:''}`;
function drawAtelierSide(side){
  const boss=chars.find(c=>c.boss);
  // la fiche du boss, la même qu'au RDC ; un de ses liens qui mène ailleurs (un collègue, un agent, une fiche du RDC) redescend
  // au RDC, où il s'ouvre ; ses tickets et ses PR ouvrent le Kanban, en fenêtre, à n'importe quel étage
  if(sel!=null&&!(boss&&sel===boss.key)){setFloor(0);return;}
  if(sel!=null){drawSide(side);return;}
  const box=document.createElement('div');box.className='atelier';side.appendChild(box);
  const slots=atSlots(), back=()=>box.querySelector('.at-back').addEventListener('click',()=>{ATSEL=null;AT_PICK=null;renderSide(true);});
  if(AT_PICK&&AT_PICK.kind==='agent'){box.innerHTML=atAgentHtml(AT_PICK,slots);back();return;}
  if(AT_PICK&&(AT_PICK.kind==='queue'||AT_PICK.kind==='panne')){
    const q=AT_PICK.kind==='queue'?((ATELIER&&ATELIER.queue)||[]).find(x=>x.run===AT_PICK.run):null, pn=AT_PICK.kind==='panne'?((ATELIER&&ATELIER.pannes)||[]).find(x=>x.run===AT_PICK.run):null;
    box.innerHTML=`<button class="at-back">‹ L'atelier</button>`+(q?`<h2 class="at-h">📦 ${esc(q.ticket||'…')} <span class="cnt">entrepôt</span></h2><div class="at-box">Attend un bureau libre depuis ${esc(hm(ms(q.since)))}. Il entre dans le premier bureau qui se libère.</div>`
      :pn?atPanneHtml(pn)
      :'<div class="note">Ce ticket n\'est plus là.</div>');
    back();return;
  }
  const i=slots.findIndex(x=>x&&x.run===ATSEL), r=i>=0?slots[i]:null;
  if(r){
    box.innerHTML=atelierFicheHtml(r,i);atRoomScene(box,r,i);
    back();
    const g=atGate(r), slot=box.querySelector('.at-gate');if(g)gateCard(slot||box,g,null);
    return;
  }
  box.innerHTML=atelierListHtml(slots.map((x,k)=>x&&{...x,_b:k+1}).filter(Boolean),(ATELIER&&ATELIER.queue)||[],(ATELIER&&ATELIER.pannes)||[]);
  box.querySelectorAll('.at-room').forEach(b=>b.addEventListener('click',()=>{ATSEL=b.dataset.run;renderSide(true);}));
}
