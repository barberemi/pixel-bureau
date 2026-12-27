"""Captures des pages de fonctionnalités (guide/img/*.png), sur la page de démo (data/), dans Chrome headless.

  .venv/bin/python tools/shots.py            # toutes les captures
  .venv/bin/python tools/shots.py plan tv    # seulement celles-ci
  .venv/bin/python tools/shots.py --team ~/Sites/bureau-monequipe [noms]   # la démo avec un pack, dans <pack>/guide/img
  .venv/bin/python tools/shots.py --galerie  # chaque plan du dépôt dans chaque thème (guide/habillages.md), refait aussi
                                             # par la CI avec le label « références visuelles »

Avec --team : roster, avatars, plan et thème du pack, la démo réattribuée à son équipe (assemble.demo_team), le boss
= la première personne du roster ; seulement les captures de TEAM_SHOTS par défaut (les autres visent la démo).

Chaque capture : page rechargée, mise en scène en JS (heure, sélection, mode), puis rognée sur un élément.
Démo du jeudi 1er octobre, plan à 11h sauf mention contraire. websocket-client requis (comme smoke.py --chrome).
"""
import argparse, base64, contextlib, json, os, shutil, subprocess, sys, tempfile, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble  # noqa: E402
from smoke import CHROME, CHROME_ARGS, TAB_WAIT, free_port, team_config, wait_tab  # noqa: E402

OUT = os.path.join(ROOT, "guide", "img")
PORT = 9335
# avant chaque capture : hors mode TV et au RDC (tous deux mémorisés par le navigateur, d'une capture à l'autre), lecture en
# pause à 11h, personnages posés à leur place
# récap du matin fermé : il s'ouvre seul avant midi (heure réelle), la capture ne dépend pas de l'heure où on la prend
AT = lambda h: f"applySkin('darkmode');if(TV)setTv(false);if(typeof CB_OPEN!=='undefined')CB_OPEN=false;try{{localStorage.removeItem('bureau:combles');}}catch(e){{}}setFloor(0);setMode('pause');T=DAY0+{h}*3600e3;needTeleport=true;RECAP_OPEN=false;renderRecap();"  # noqa: E731
# un blocage de quota commencé 10 min plus tôt et fini à l'instant, retour annoncé dans 3 h ; BALROG_AT % (scène, ms écoulées)
BALROG = ("LIVE={...(LIVE||{runs:[]}),quotas:[{provider:'ClaudeCode',from:new Date(T-600e3).toISOString(),to:new Date(T).toISOString(),"
          "reset_at:new Date(T+3*36e5).toISOString()}]};setSpeed(1);setMode('play');")
BALROG_AT = ("(()=>{const e=balFxEvents(()=>true).find(x=>x.kind==='%s');if(!e)return;Object.defineProperty(e,'t0',{get:()=>performance.now()-(%s)});"
             "FX.cur.set(e.id,e);})();")
WAIT = "new Promise(r=>setTimeout(r,2500))"
# le HUD à son état de départ : fenêtres repliées comme au premier passage, rien d'ouvert
HUD0 = ("try{localStorage.removeItem('bureau:immb:collapsed');}catch(e){}HUD.collapsed=new Set(['map','toi']);HUD.seen.clear();"
        "immB.close();immB.fiche(null);immB.menu(false);")
# nom -> (largeur, hauteur, JS de mise en scène, sélecteur à rogner ; None = la fenêtre[, échelle de la capture[, autre plan]])
# pages Kronn du boss simulées (#61) : 5 pages aux miniatures dessinées, le workflow pages branché, deux pages à ajouter
DEMO_PAGES = ("ACTIONS.pages=true;BOSS_CHOICES=[{id:'demo-a',title:'Planning des congés'},{id:'demo-b',title:'Suivi des commandes'}];"
              "BOSS_PAGES=" + "[['Ventes du trimestre','#2f6fd6',35],['Stock de papier','#2e9e5b',180],['Satisfaction clients','#e0a020',600],['Livraisons','#7a5cc8',1500],['Notes de frais','#c8456e',2900]].map(([t,c,m],i)=>{const k=document.createElement('canvas');k.width=320;k.height=200;const g=k.getContext('2d');g.fillStyle='#1c1f26';g.fillRect(0,0,320,200);g.fillStyle='#e8e2d0';g.fillRect(14,14,150,10);for(let j=0;j<4;j++){g.fillStyle='#2a2e37';g.fillRect(14+j*76,36,68,40);g.fillStyle=c;g.fillRect(20+j*76,58,20+j*9,8);}g.fillStyle='#2a2e37';g.fillRect(14,88,292,98);g.fillStyle=c;for(let j=0;j<12;j++){const h=18+((j*37+i*11)%60);g.fillRect(24+j*23,176-h,14,h);}return {id:'demo'+i,title:t,updated:new Date(Date.now()-m*60e3).toISOString(),img:k.toDataURL('image/jpeg',.8)};});")
# vidéoprojecteur (47-projo.js) : trois pages projetées en mode TV, deux avec un chiffre clé (kpi), une sans
DEMO_PROJO = (DEMO_PAGES + "BOSS_PAGES[0].kpi={value:'82 %',label:'du CA visé',pct:82,color:'#5b8def',short:'Ventes'};"
              "BOSS_PAGES[2].kpi={value:'46 avis',label:'cette semaine',parts:[[30,'#3fbf6a'],[10,'#e0a020'],[6,'#e0614f']],short:'Satisfaction'};"
              "PAGE_TV=['demo0','demo2','demo3'];")
# « ↻ Rafraîchir » (47-rafraichir.js) : les workflows de chaque page, pris parmi les agents de la démo et leurs runs du jour ;
# Livraisons a deux workflows, dont un agent IA (coût de la fiche de paie)
DEMO_REFRESH = (DEMO_PROJO + "ACTIONS.relaunch=true;const RA=chars.filter(c=>!c.person&&!c.visitor&&!c.temp&&c.runs.length),"
                "RF=(c,o={})=>({wf:c.runs[0].wf,name:clean(c.runs[0].wf_name),trigger:'cron',ai:false,via:null,last:null,...o});"
                "BOSS_PAGES.forEach((p,i)=>{p.feeds=[RF(RA[i%RA.length])];});const Z={tok:0,runs:0,fail:0};"
                "PAYROLL={...(PAYROLL||{}),rate_usd_per_mtok:3,agents:[...((PAYROLL||{}).agents||[]),{wf:'demo-ia',name:'Relecture des PR',today:Z,week:{tok:336e3,runs:7,fail:0},days:[]}]};"
                "BOSS_PAGES[3].feeds.push({wf:'demo-ia',name:'Relecture des PR',trigger:'cron',ai:true,via:'Relire une PR',last:{status:'Success',at:new Date(T-3*36e5).toISOString()}});"
                "RELAUNCH=[...RELAUNCH,...BOSS_PAGES.flatMap(p=>p.feeds).map(f=>({wf:f.wf,name:f.name,params:f.wf}))];")
# démo des fiches de ticket : actions et PR branchées (comme fiche-ticket), le ticket d'une PR en conflit et son personnage
# créer un ticket (#77) : Karen incarne le modèle ticket (CFG.ticket), son formulaire « ▶ Lancer » et l'aperçu de sa validation
TICKET_DEMO = ("applyAgents({a_karen_7c3a:{name:'Karen',role:'Créer un ticket',wf:['7c3a1b2e'],sprite:'p_karen',at:T-5*864e5}});CFG.ticket={wf:'7c3a1b2e'};"
               "COLLAPSED['fiche:added']=true;const TK_O=['site-web','intranet','api'].map(v=>({value:v,label:v}));"
               "LAUNCHABLE=[{wf:'7c3a1b2e-demo',name:'Le Bureau · créer un ticket',vars:[{name:'intention',label:'Intention',required:true,multiline:true,"
               "placeholder:'Ce qu\\'il faut faire, en quelques phrases'},{name:'type',label:'Type',required:true,options:['Story','Bug','Tâche'].map(v=>({value:v,label:v})),"
               "default:'Story'},{name:'points',label:'Story Points',required:true,placeholder:'3',pattern:'[0-9]+([.][0-9]+)?'},"
               "{name:'composant',label:'Composant',required:true,options:TK_O},{name:'composant_2',label:'Composant 2',required:false,options:TK_O},"
               "{name:'sprint',label:'Sprint',required:true,options:[{value:'backlog',label:'Backlog'},{value:'next',label:'Sprint suivant'}],default:'backlog'},"
               "{name:'parent',label:'Épic ou parent',required:false,placeholder:'ABC-123',pattern:'[A-Z][A-Z0-9]+-[0-9]+'}]}];const TK_C=byKey.a_karen_7c3a;"
               "const TICKET_MSG='🎫 [Recherche] Inclure les ramettes en promotion dans le filtre par grammage\\nBug · 3 pts · site-web · Sprint suivant\\n\\n"
               "▸ De quoi on parle ?\\n│ Le filtre par grammage ignore les ramettes en promotion.\\nSignalé par le service client : une ramette 80 g en promotion "
               "n\\'apparaît pas quand on filtre sur 80 g.\\n\\n▸ Qu\\'est-ce que l\\'on va faire ?\\n• Lire le grammage du produit d\\'origine pour les offres "
               "en promotion\\n• Ajouter le cas aux tests du filtre\\n\\n▸ Comment on teste ?\\n│ Env de test : {{Todo}}\\nFiltrer la recherche sur 80 g : la "
               "ramette en promotion est dans la liste.\\n\\n---\\n**Approuver** : le ticket est créé dans Jira, son lien revient sur la page. **Rejeter** : rien n\\'est créé.';")
KB_DEMO = ("ACTIONS.estimate=true;ACTION_BINDS['bureau-estimate']={jira_ticket_key:'key'};ACTIONS.move=true;ACTION_BINDS['bureau-move']={jira_ticket_key:'id',target_status:'id'};const _all=TEAM.people.flatMap(p=>p.tickets),_prs=TEAM.people.flatMap(p=>p.prs);"
           "const _st={todo:'À faire',doing:'En cours',review:'To Review',test:'To Test',deploy:'To Deploy',done:'Deployed'},_o=MV_ORDER;"
           "ACTS={tickets:_all.map(t=>({key:t.key})),prs:_prs.map(x=>({id:prId(x),n:String(x.n),repo:prRepo(x)})),"
           "moves:_all.flatMap(t=>{const i=_o.indexOf(t.cat);return [['prev',i>=1&&i<=4?_o[i-1]:null],['next',i<=4?_o[i+1]:null]].filter(([,c])=>c).map(([d,c])=>({id:t.key+'|'+d,key:t.key,dir:d,to:_st[c]}));})};"
           "const KB_P=_prs.find(x=>x.review==='changes'&&!x.draft&&(x.keys||[]).length),KB_K=KB_P.keys[0],"
           "KB_W=(kbPeople().find(c=>c.team.tickets.some(t=>t.key===KB_K))||{}).key;")
# « 🚀 Déployer la branche » : la PR du volet a une branche, DEV et STG réglés, occupés d'après le dataset live
DP_DEMO = ("ACTIONS.deploy=true;ACTION_BINDS['bureau-deploy']={pr_number:'id',repo:'id',env:'id'};"
           "KB_P.head='feat/'+KB_K+'-carrousel';const _r=prRepo(KB_P),_oc=chars.find(c=>c.person&&!c.boss&&c.github),_b=chars.find(c=>c.boss);"
           "CFG.deploy_envs={[_r]:['dev','stg']};ACTS.deploys=['dev','stg'].map(e=>({id:prId(KB_P)+'|'+e,n:String(KB_P.n),repo:_r,env:e}));"
           "const _t=h=>new Date(T-h*36e5).toISOString();LIVE=LIVE||{runs:[],discussions:[],deploys:{}};"
           "LIVE.envs={[_r+'|dev']:{ref:'feat/DM-6550-bouton',tag:false,by:_oc&&_oc.github,status:'completed',conclusion:'success',start:_t(2.2),end:_t(2),url:'#'},"
           "[_r+'|stg']:{ref:'17.122.1',tag:true,by:_b&&_b.github,status:'completed',conclusion:'success',start:_t(3.2),end:_t(3),url:'#'}};"
           "openTicket(KB_K);")
# la branche d'une PR de démo déployée sur DEV (dataset live), une autre en cours de déploiement sur STG
KB_PR_ENV = ("const _pe=TEAM.people.flatMap(p=>p.prs||[]),_p1=_pe.find(x=>x.n===2012),_p2=_pe.find(x=>x.n===1858),_r=prRepo(_p1),"
             "_tt=h=>new Date(T-h*36e5).toISOString();LIVE=LIVE||{runs:[],discussions:[],deploys:{}};"
             "LIVE.envs={[_r+'|dev']:{ref:_p1.head,tag:false,by:null,status:'completed',conclusion:'success',start:_tt(2.2),end:_tt(2),url:'#'},"
             "[_r+'|stg']:{ref:_p2.head,tag:false,by:null,status:'in_progress',conclusion:null,start:_tt(.1),end:null,url:'#'}};"
             "LIVE.departs=[{repo:_r,label:'site-web',urls:{dev:'https://www.dev.dunder-mifflin.com/',stg:'https://www.stg.dunder-mifflin.com/'}}];")
# tableau des départs (62-departs.js) : le panneau à la place de l'horloge de la cafétéria (le plan type n'en a pas :
# objects.departs facultatif), l'horloge et l'employé du sprint décalés, et les envs de cinq dépôts fictifs (dataset live),
# avec les adresses de trois d'entre eux
DEP_DEMO = ("applyLayout({...LAYOUT,clock:[9,11],plants:LAYOUT.plants.map(p=>p[0]===1&&p[1]===10?[1,9]:p),"
            "objects:{...LAYOUT.objects,emp:{...LAYOUT.objects.emp,x:314},departs:{x:38,y:334,w:150,h:50}}});"
            "const _dt=h=>new Date(T-h*36e5).toISOString(),_dv=(ref,tag,by,h)=>({ref,tag,by,end:_dt(h),url:'#'});"
            "LIVE={...(LIVE||{runs:[],discussions:[],deploys:{}}),departs:["
            "{repo:'dunder-mifflin/site-web',label:'site-web',urls:{dev:'https://www.dev.dunder-mifflin.com/',stg:'https://www.stg.dunder-mifflin.com/',prd:'https://www.dunder-mifflin.com/'},dev:_dv('feat/DM-6550-carrousel',false,'pambeesly',2),stg:_dv('17.122.2',true,'andybernard',20),prd:_dv('17.122.2',true,'andybernard',1.5)},"
            "{repo:'dunder-mifflin/intranet',label:'intranet',urls:{dev:'http://intranet.dev.dunder-mifflin.internal/',stg:'http://intranet.stg.dunder-mifflin.internal/',prd:'http://intranet.dunder-mifflin.internal/'},dev:_dv('feat/DM-6717-annuaire',false,'gabelewis',5),stg:_dv('3.121.0',true,'darrylphilbin',30),prd:_dv('3.121.3',true,'darrylphilbin',26)},"
            "{repo:'dunder-mifflin/api-ventes',label:'api-ventes',envs:['stg','prd'],urls:{stg:'https://api-ventes.stg.dunder-mifflin.com/',prd:'https://api-ventes.dunder-mifflin.com/'},dev:_dv('refactor/DM-7628-cache',false,'hollyflax',1),stg:_dv('2.5.0',true,'michaelscott',150),prd:_dv('2.5.0',true,'michaelscott',148)},"
            "{repo:'dunder-mifflin/catalogue',label:'catalogue',dev:_dv('6.8.0',true,'darrylphilbin',60),stg:_dv('fix/DM-7837-papier-recycle',false,'pambeesly',4),prd:_dv('6.8.0',true,'darrylphilbin',60)},"
            "{repo:'dunder-mifflin/appli-mobile',label:'appli-mobile',prd:_dv('2.6.0',true,'michaelscott',650)}]};")
# le coin de la cafétéria où pend le panneau, agrandi
DEP_ZOOM = ("const _q=document.getElementById('cv').getBoundingClientRect(),_k=_q.width/W,_z=document.createElement('div');_z.id='depzoom';"
            "Object.assign(_z.style,{position:'absolute',left:(_q.left+scrollX)+'px',top:(_q.top+scrollY+9.2*TS*_k)+'px',width:(13*TS*_k)+'px',"
            "height:(3.2*TS*_k)+'px',pointerEvents:'none'});document.body.appendChild(_z);")
# services extérieurs (48-statuts.js) : le plateau TV et son bandeau, agrandis, pendant l'incident Claude de la démo
SV_ZOOM = ("const _q=document.getElementById('cv').getBoundingClientRect(),_k=_q.width/W,_z=document.createElement('div');_z.id='svzoom';"
           "Object.assign(_z.style,{position:'absolute',left:(_q.left+scrollX+25.5*TS*_k)+'px',top:(_q.top+scrollY+1.6*TS*_k)+'px',width:(9*TS*_k)+'px',"
           "height:(2.6*TS*_k)+'px',pointerEvents:'none'});document.body.appendChild(_z);")
SHOTS = {
    "plan": (1400, 1000, AT(11), "#cv", 1.5),
    # les agents des étages (69-metiers.js) : à leur place au RDC
    "agents-etages": (1440, 900, AT(11) + HUD0, None),
    # ce qui t'attend, tous étages (69-attente.js) : « ✋ À toi » déroulé, au RDC
    "attente": (1440, 900, AT(11) + HUD0 + "immB.collapse('toi',false);", None),
    # agents mis en avant (« Sur le plan » : agents) : icône, prénom et métier de chacun
    "etiquettes-agents": (1400, 1000, AT(11) + "FILTER='wf';NAMES='all';renderSide();", "#cv", 1.5),
    # familles d'agents (32-familles.js) : deux pages de l'écran remplies par un cron de la démo (pages), un workflow sans
    # agent (autres) ; dans l'Équipe, « ⚙ Agents » puis la famille « Pages » (ses agents seuls, en avant sur le plan)
    "familles-agents": (1440, 1000, AT(11) + DEMO_PAGES + "const FA=chars.filter(c=>!c.person&&!c.visitor&&!c.temp&&c.runs.length);"
                        "FA.filter(c=>cronsOf(c).length).slice(0,3).forEach((c,i)=>{BOSS_PAGES[i].feeds=[{wf:c.runs[0].wf,trigger:'cron'}];});BOSS_PAGES[3].feeds=[{wf:'feedf00d-demo',trigger:'cron'}];"
                        "const FD=JSON.parse(JSON.stringify(DATA)),FT=new Date(T-6e4).toISOString();"
                        "FD.runs.push({wf:'feedf00d-demo',wf_name:'Stock de papier · refresh (page)',run:'r-fa1',status:'Running',start:FT,end:null,steps:[]},"
                        "{wf:'0ddba11-demo',wf_name:'Inventaire du mois',run:'r-fa2',status:'Success',start:FT,end:FT,steps:[]});"
                        "setData(FD,true);HEQ.view='tiles';HEQ.fam=null;HEQ.st=null;immB.open('equipe');document.querySelector('[data-heqo=\"fam:wf\"]').click();document.querySelector('[data-heqo=\"fam:wf:page\"]').click();", "#immb-panel"),
    # ticket réouvert à 10h50 : face-à-face de Pam avec Karen (testeuse) et le mage, devant le bureau du boss
    "reopen-testeur": (1400, 1000, AT(10 + 51 / 60), "#cv", 1.5),
    # mise en prod d'Andy finie à 10h42 : le sage le félicite sur la scène du plateau TV, Michael au sax
    "prod-heraut": (1400, 1000, AT(10 + 43.5 / 60), "#cv", 1.5),
    # scènes pop (43-pop.js) : l'amiral Ackbar devant une grosse PR, le verdict d'une revue en hologramme, les lettres de
    # Poudlard, l'hyperespace avant une scène
    "ackbar": (1400, 1000, AT(10 + 51 / 60) + "{const d=chars.find(c=>c.person&&c.seat&&c.team);TEAM={...TEAM,events:[...(TEAM.events||[]),"
               "{t:new Date(DAY0+10.83*36e5).toISOString(),kind:'pr',n:2042,repo:'',title:'Démo',author:d.team.id,author_name:d.person,lines:2140,files:48}]};"
               "BIGPR_MEMO={team:null,list:[]};}", "#cv", 1.5),
    "verdict": (1400, 1000, AT(11) + "setSpeed(1);setMode('play');{const d=chars.find(c=>c.person&&c.seat);"
                "FX.cur.set('s',{id:'s',kind:'holo',c:d,v:'request_changes',n:2042,ms:12e3,t0:performance.now()-3000});}", "#cv", 1.5),
    "lettres": (1400, 1000, AT(11) + "setSpeed(1);setMode('play');{const a=mailAccounts().find(a=>a.ok);"
                "FX.cur.set('l',{id:'l',kind:'letters',a,n:10,ms:9e3,t0:performance.now()-1000});}", "#cv", 1.5),
    "hyperespace": (1440, 900, AT(11) + HUD0 + "hyperGo('🎬 Démonstration','Gandalf','la scène commence…');HYPER.hold=.6;", None),
    # MEP d'un autre dépôt lancée par quelqu'un hors de l'équipe et du sprint : son visiteur sur la scène du plateau TV
    "mep-visiteur": (1400, 1000, AT(11) + "LIVE={deploys:{staging:{},prod:{'api 2.4.0':{status:'in_progress',conclusion:null,"
                     "start:'2026-10-01T08:55:00Z',end:null,url:'',project:'api',repo:'acme/front_api',by:'bobvance'}}}};"
                     "setTeam(mergedTeam());needTeleport=true;select('g_mep_bobvance');", "#cv", 1.5),
    # scènes d'équipe (37-scenes.js) : Gabe livre DM-6717 à Karen, Karen valide DM-6550 de Michael (le boss)
    "scene-livraison": (1400, 1000, AT(11 + 11 / 60), "#cv", 1.5),
    "scene-validation": (1400, 1000, AT(11 + 21 / 60), "#cv", 1.5),
    # dernier jour du sprint (fin du sprint ramenée au jour de la démo) et premier jour, après le daily
    "scene-pizza": (1400, 1000, AT(12 + 10 / 60) + "TEAM.sprint.end='2026-10-01T15:00:00Z';", "#cv", 1.5),
    "scene-kickoff": (1400, 1000, AT(9 + 56 / 60) + "TEAM.sprint.start='2026-10-01T07:00:00Z';", "#cv", 1.5),
    # 📡 Données en direct (clic sur la fraîcheur, en haut) : données live simulées, journée en retard, équipe en échec (Jira 401), « ↻ Relancer »,
    # un avertissement de la fiche de paie (tarif non mesuré, #8)
    "fraicheur": (1400, 1000, AT(11) + "LIVE_DATA=true;ACTIONS.relaunch=true;const now=Date.now(),iso=d=>new Date(now-d).toISOString();"
                  "LIVE={...(LIVE||{}),generated_at:iso(20e3)};OFFICE={...OFFICE,empty:false,generated_at:iso(42*60e3),"
                  "bureau_failed:{team:{at:iso(7*60e3),step:'jira_board',err:'HTTP 401 Unauthorized'}}};TEAM_BASE={...TEAM_BASE,generated_at:iso(17*60e3)};"
                  "PAYROLL={...(PAYROLL||{}),generated_at:iso(25*60e3)};DUCKGAME=null;"
                  "for(const d of [ATELIER,REDACTION,RETOURS])if(d)d.generated_at=iso(20e3);if(STATUTS)STATUTS.generated_at=iso(42*60e3);"
                  "RELAUNCH=['office','team','payroll'].map(k=>({wf:'wf-'+k,name:'Le Bureau · '+k,bureau:k}));"
                  "WARNINGS={payroll:['tarif non mesuré, coûts non estimés (HTTP Error 500: Internal Server Error)']};updateFresh();immB.live();", "#immb-panel"),
    "legende": (1440, 1100, AT(11) + "setFloor(0);immB.help();", ".hb-aide"),
    # thème Darkmode (le défaut du dépôt), fiche d'un collègue ouverte
    "theme-darkmode": (1400, 1000, AT(11) + "select((chars.find(c=>c.person&&c.team&&c.team.tickets.length)||{}).key);scrollTo(0,0);", None),
    # habillage Newsroom : son thème sur son plan, l'enseigne d'une équipe au mur (réglage enseigne), fiche d'un collègue ouverte
    "theme-newsroom": (1400, 1000, AT(11).replace("applySkin('darkmode');", "applySkin('newsroom');") + "CFG.enseigne={text:'DUNDER MIFFLIN'};buildBg();"
                       "select((chars.find(c=>c.person&&c.team&&c.team.tickets.length)||{}).key);scrollTo(0,0);", None, 1, "layouts/newsroom.json"),
    "qui-fait-quoi": (1440, 1000, AT(11) + "HEQ.view='who';HEQ.fam=null;HEQ.st=null;immB.open('equipe');", "#immb-panel"),
    # le Fil (F) à 18h30, onglet Tout : « En ce moment » (une validation de Dwight en attente depuis 17h52, ajoutée pour la démo,
    # et les repères du jeudi), les rétablissements de Creed et Meredith, la validation de 9h01 décidée en 2 min, Stanley lancé à la main
    "fil": (1400, 1400, AT(18.5) + "const dw=byKey.dwight.runs.filter(r=>r._s<=T),iso=h=>new Date(DAY0+h*3600e3).toISOString();"
            "dw[dw.length-1].status='WaitingApproval';dw[dw.length-1].steps=[...(dw[dw.length-1].steps||[]),{n:'publier_la_revue',k:'Gate',s:'WaitingApproval',at:iso(17+52/60),ms:0}];"
            "dw[0].steps=[...(dw[0].steps||[]),{n:'publier_la_revue',k:'Gate',s:'Success',at:iso(9+1/60),ms:120e3}];"
            "byKey.stanley.runs[0].man=1;renderFeed();HFIL.tab='tout';immB.open('fil');", "#immb-panel"),
    # le Fil à 15h20, onglet Équipe : la rétro de 15h, les visites (David, Gandalf à la réouverture, Yoda à la prod), un commentaire
    # et une question à Creed posés depuis la page (ajoutés pour la démo)
    "fil-tout": (1400, 1600, AT(15 + 20 / 60) + "const iso=h=>new Date(DAY0+h*3600e3).toISOString();DATA.actions=[{k:'comment',at:iso(11.5),ok:true,key:'DM-7089',"
                 "txt:'Je regarde avec Karen'},{k:'ask',at:iso(12.2),wf:byKey.creed.wf[0],q:'Pourquoi tes derniers runs échouent ?'}];renderFeed();HFIL.tab='equipe';immB.open('fil');", "#immb-panel"),
    # absences (démo : Clark absent, Darryl absent le matin, Holly en télétravail) : fiche du calendrier de l'équipe
    "calendrier": (1600, 1000, AT(11) + "select('calendar');", ".bp-wide"),
    "recap": (1440, 1000, AT(11) + HUD0 + "immB.open('recap');", "#immb-panel"),
    "rejouer": (1440, 900, AT(9.7) + HUD0 + "setMode('play');immB.open('temps');", None),
    # galerie des scènes (46-gallery.js), dans « Comment lire le plan » ouvert : ce que le bureau de démo sait jouer
    "galerie": (1440, 1000, AT(11) + HUD0 + "immB.open('scenes');", "#immb-panel"),
    # la même, onglet « Petits moments » : BREAKING NEWS (kiosque) et les autres petites scènes
    "galerie-moments": (1440, 1000, AT(11) + HUD0 + "SC_TAB='Petits moments';immB.open('scenes');", "#immb-panel"),
    "legende-etage": (1440, 1100, AT(11) + "setFloor(2);LEG_TAB='postes';renderLegend();immB.help();", ".hb-aide"),
    "tv": (1600, 900, AT(11) + "setTv(true);", None),
    # le HUD (85-hud.js) : la page en plein écran ; repli par défaut (carte et « À toi »), puis la mise en scène
    "hud": (1440, 900, AT(11) + HUD0 + "immB.collapse('map',false);", None),
    "hud-fiche": (1440, 900, AT(11) + HUD0 + "select(chars.find(c=>c.person&&!c.boss).key);", None),
    "hud-toi": (1440, 900, AT(11) + HUD0 + "setFloor(1);immB.collapse('toi',false);", None),
    "hud-live": (1440, 900, AT(11) + HUD0 + "immB.live();", None),
    "hud-menu": (1440, 900, AT(11) + HUD0 + "HUD.menuSel='options';immB.menu(true);", None),
    "hud-aide": (1440, 900, AT(11) + HUD0 + "immB.help();", None),
    "hud-tel": (390, 844, AT(11) + HUD0, None),
    # le kiosque (87-kiosque.js) : le bandeau des alertes d'info sous la barre de l'heure, puis l'écran BREAKING NEWS à sa fin
    # (globe posé sur la ville, article ouvert) ; trois alertes fictives de la démo
    "hud-kiosque": (1440, 900, AT(11) + HUD0 + "KQ.i=0;KQ.sig='';hudRender();", None),
    "hud-kiosque-ecran": (1440, 900, AT(11) + HUD0 + "kqOpen(kqItems()[0].id);KQ.t0=performance.now()-1e9;", None),
    "hud-fil": (1440, 900, AT(11) + HUD0 + "immB.open('fil');", None),
    "hud-recap": (1440, 900, AT(11) + HUD0 + "immB.open('recap');", None),
    "hud-etages": (1440, 900, AT(11) + HUD0 + "immB.open('etages');", None),
    # la rue d'en face (88-parallaxe.js) : au 1er, de jour et le soir ; une rame de MEP figée au passage ; l'ascenseur figé à
    # mi-chemin du RDC au 2e ; les Combles dans les étoiles (trajet sauté)
    "rue-en-face": (1440, 900, AT(11) + HUD0 + "setFloor(1);", None),
    "rue-en-face-soir": (1440, 900, AT(21.5) + HUD0 + "setFloor(1);", None),
    "rue-metro-mep": (1440, 1100, AT(11) + HUD0 + "setFloor(1);setTimeout(()=>{PX._.METRO.cur={kind:'mep',t0:performance.now()-.1e9,dur:1e9,hold:false,go:()=>0};},1500);", None),
    "rue-ascenseur": (1440, 900, AT(11) + HUD0 + "setTimeout(()=>{setFloor(2);PX.trans.dur=1e9;PX.trans.t0=performance.now()-.42e9;},1200);", None),
    "rue-combles": (1440, 900, AT(23) + HUD0 + "setPref('px-etoiles-vu','1');CB_OPEN=true;setFloor(4);if(PX.trans)PX.trans.t0-=1e6;", None),
    "hud-scenes": (1440, 900, AT(11) + HUD0 + "immB.open('scenes');", None),
    "hud-temps": (1440, 900, AT(11) + HUD0 + "immB.open('temps');", None),
    "hud-kanban": (1440, 900, AT(11) + HUD0 + "immB.open('kanban');", None),
    "hud-equipe": (1440, 900, AT(11) + HUD0 + "immB.open('equipe');", None),
    "hud-oeil": (1440, 900, AT(11) + HUD0 + "immB.open('oeil');", None),
    "hud-recherche": (1440, 900, AT(11) + HUD0 + "immB.open('recherche');const i=document.querySelector('#immb-q input');if(i){i.value='pa';i.dispatchEvent(new Event('input'));}", None),
    "hud-theme": (1440, 900, AT(11) + HUD0 + "immB.open('theme');", None),
    # les univers du plan (88-univers.js) : le RDC, le -1, un étage, les Combles, le choix ; chaque capture recharge la page
    "univers-ecole": (1440, 900, AT(11) + HUD0 + "UNI.set('ecole');", None),
    "univers-ecole-soir": (1440, 900, AT(21.5) + HUD0 + "UNI.set('ecole');", None),
    "univers-ecole-cachots": (1440, 900, AT(11) + HUD0 + "UNI.set('ecole');setFloor(-1);", None),
    "univers-ecole-combles": (1440, 900, AT(11) + HUD0 + "UNI.set('ecole');setPref('px-etoiles-vu','1');CB_OPEN=true;setFloor(4);if(PX.trans)PX.trans.t0-=1e6;", None),
    "univers-orbite": (1440, 900, AT(11) + HUD0 + "UNI.set('orbite');", None),
    "univers-orbite-generateur": (1440, 900, AT(11) + HUD0 + "UNI.set('orbite');setFloor(-1);", None),
    "univers-orbite-combles": (1440, 900, AT(11) + HUD0 + "UNI.set('orbite');setPref('px-etoiles-vu','1');CB_OPEN=true;setFloor(4);if(PX.trans)PX.trans.t0-=1e6;", None),
    "univers-choix": (1440, 900, AT(11) + HUD0 + "UNI.set('ecole');immB.open('theme');HT.sel=['univers','ecole'];htDraw(document.querySelector('#immb-panel .immb-pbody'));", None),
    # « Qui fait quoi » de l'écran mural, défilé jusqu'aux agents (actifs ou en panne, nommés par leur métier)
    # tableau des départs : le panneau du plan (mises en prod), la fenêtre (DEV, STG, PRD), « Les envs » en mode TV
    "departs-panneau": (1400, 1000, AT(11) + DEP_DEMO + "DEP_PIN=0;" + DEP_ZOOM, "#depzoom", 3),
    "departs": (1600, 1000, AT(11) + DEP_DEMO + "openDeparts();", ".bp-wide"),
    "services-bandeau": (1400, 1000, AT(10.4) + SV_ZOOM, "#svzoom", 3),
    "services": (1900, 1100, AT(10.4) + "select('services');", "#side"),
    "tv-envs": (1600, 900, AT(11) + DEP_DEMO + "setTv(true);setTimeout(()=>{TVSCROLL.hold=performance.now()+1e6;const b=document.querySelector('#tvwho'),"
                "h=[...b.querySelectorAll('h2')].pop();b.scrollTop=h.offsetTop-b.offsetTop-8;},600);", None),
    "tv-agents": (1600, 900, AT(11) + "setTv(true);setTimeout(()=>{TVSCROLL.hold=performance.now()+1e6;const b=document.querySelector('#tvwho'),"
                  "h=[...b.querySelectorAll('h2')][1];b.scrollTop=h?h.offsetTop-300:0;},1500);", "#tvwho"),
    # loupe (44-loupe.js) sur la réouverture de 10h50 : cadre sur la salle de réunion, fenêtre flottante agrandie et sa légende
    "loupe": (1400, 900, AT(10 + 51 / 60) + "setTimeout(()=>{LOUPE.seen=new Set();const ev=loupeScan().find(e=>e.kind==='reopen');LOUPE.resume=true;LOUPE.hoverUntil=0;loupeShow(ev,performance.now());},1200);", None),
    "loupe-daily": (1400, 900, AT(9.7) + "setTimeout(()=>{LOUPE.seen=new Set();const ev=loupeScan().find(e=>e.kind==='daily');LOUPE.resume=true;LOUPE.hoverUntil=0;loupeShow(ev,performance.now());},1200);", None),
    "loupe-tv": (1600, 900, AT(10 + 51 / 60) + "setTv(true);setTimeout(()=>{LOUPE.seen=new Set();const ev=loupeScan().find(e=>e.kind==='reopen');LOUPE.resume=true;LOUPE.hoverUntil=0;loupeShow(ev,performance.now());},1200);", None),
    # cérémonies en salle de réunion : rétro un jeudi sur deux à 15h (le jour de la démo en est un), planning le vendredi
    # à 10h (avancé au jeudi pour la démo) ; animateur en bout de table
    "scene-planning": (1400, 1000, AT(10 + 10 / 60) + "RHYTHM.planning.day='Thu';", "#cv", 1.5),
    "scene-retro": (1400, 1000, AT(15 + 10 / 60), "#cv", 1.5),
    # piles des bureaux à 11h : barres de tickets, feuilles de Kelly (tickets créés depuis le daily de 9h40), dossiers de Karen
    "piles-bureaux": (1400, 1000, AT(11), "#cv", 1.5),
    # écran mural : les autres pages Kronn du boss (dataset bosspages) ; miniatures dessinées pour la démo, fenêtre ouverte
    # passions (roster passion) : Gabe en séance de tirs au panier, à son créneau du jour
    "passions": (1400, 1000, AT(11) + "byKey.p_gabe.passion={moment:'basket'};T=passionSlot(byKey.p_gabe,T).s+40e3;needTeleport=true;", "#cv", 1.5),
    # « Mes pages Kronn » (#61) : la fenêtre de l'écran mural, avec × par page, « + Ajouter » et la liste des autres pages
    "pages-boss": (1400, 1000, AT(11) + DEMO_PAGES + "openBossPages();", None),
    "pages-projeter": (1400, 1100, AT(11) + DEMO_PROJO + "ACTIONS.pages=true;openBossPages();setTimeout(()=>{const i=document.querySelector('.pj-info');if(i)i.hidden=false;},200);", ".bp-modal"),
    "projecteur": (1600, 900, AT(11) + DEMO_PROJO + "setTv(true);setTimeout(()=>{const r=projoRoom(),c=document.querySelector('#cv'),b=c.getBoundingClientRect(),"
                   "k=b.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(b.left+scrollX+r.x*k)+'px',"
                   "top:(b.top+scrollY+(r.y-40)*k)+'px',width:r.w*k+'px',height:(r.h+48)*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 3),
    # écran de validation (#61) : clic sur × d'une page, la grille se replie ; la carte Kronn s'ouvre juste dessous (pas en démo)
    # « ↻ Rafraîchir » sur chaque carte et l'état du jour ; l'écran d'une page à deux workflows, dont un agent IA et son coût
    "pages-rafraichir": (1400, 1100, AT(11) + DEMO_REFRESH + "openBossPages();", ".bp-modal"),
    "pages-rafraichir-ecran": (1400, 900, AT(11) + DEMO_REFRESH + "openBossPages();document.querySelectorAll('.rf-btn')[3].click();", ".bp-modal"),
    "pages-validation": (1400, 1000, AT(11) + DEMO_PAGES + "openBossPages();document.querySelectorAll('.bp-del')[2].click();", ".bp-modal"),
    # l'écran mural de la salle de réunion (#61) : 4 miniatures et la case « + » (zoom sur la pièce)
    "mur-pages": (1400, 1000, AT(11) + DEMO_PAGES + "const r=wallRect(),c=cv.getBoundingClientRect(),k=c.width/W,d=document.createElement('div');d.id='zoom';"
                  "d.style.cssText=`position:absolute;pointer-events:none;left:${c.left+scrollX+(r.x-90)*k}px;top:${c.top+scrollY+(r.y-37)*k}px;width:${(r.w+180)*k}px;height:${120*k}px`;"
                  "document.body.appendChild(d);", "#zoom", 2),
    # « Nouvel agent » (#64) : clic sur le « + » de la baie ; workflows sans agent simulés, prénom tapé
    "nouvel-agent": (1400, 1000, AT(11) + "ASKABLE=[{wf:'e5ce6732-demo',name:'Issue GitHub'},{wf:'7f9e2b79-demo',name:'Mise en prod ticket'}];"
                     "openNewAgent();NA.look={...RECIPES.p_clark};const i=document.querySelector('.na-name');i.value='Clark';i.oninput();", ".na-modal", 1.5),
    # arrivée d'un agent ajouté (#64) : la baie s'allume, les pixels tombent, l'hologramme se forme (capturé à mi-chemin)
    "arrivee-agent": (1400, 1000, AT(11) + "applyAgents({a_clark:{name:'Clark',role:'Issue GitHub',wf:['e5ce6732'],sprite:'p_clark',at:T-30e3}});"
                      "needTeleport=false;const c=byKey.a_clark;c.present=false;c.pos=null;tick(0);setMode('pause');c.popAt=performance.now()+1750;", "#cv", 1.5),
    # fiche d'un agent ajouté depuis une baie (#64) : arrivé ce matin, « ▶ Lancer » avec un champ par paramètre (#67), l'intention
    # remplie, et « Agent ajouté » déplié
    # créer un ticket (#77) : l'agent du modèle ticket, son dernier ticket créé puis le « ▶ Lancer » ; sa validation, le ticket tel qu'il sera créé
    "creer-ticket": (1400, 1400, AT(11) + TICKET_DEMO + "TK_C.runs.push({wf:'7c3a1b2e-demo',run:'tk1',wf_name:'Le Bureau · créer un ticket',status:'Success',"
                     "_s:T-50*60e3,_e:T-44*60e3,_ve:T-44*60e3,steps:[],vars:{},res:{key:'DM-7958',url:'https://dunder-mifflin.atlassian.net/browse/DM-7958',"
                     "title:'[Panier] Ne plus proposer deux fois le même article dans « À lire aussi »',meta:'Bug · 3 pts · site-web · Sprint suivant'}});"
                     "select('a_karen_7c3a');const f=document.querySelector('.rl-f textarea');f.value='Le filtre par grammage de la recherche oublie les ramettes en promotion';f.oninput();"
                     "for(const [k,v] of [['points','3'],['composant','site-web'],['type','Bug']]){const x=document.querySelector(`[data-fid$=\":${k}\"]`);x.value=v;x.oninput();}", "#side"),
    "creer-ticket-validation": (1400, 1400, AT(11) + TICKET_DEMO + "ACTIONS.gate=true;TK_C.runs.push({wf:'7c3a1b2e-demo',run:'tk2',wf_name:'Le Bureau · créer un ticket',"
                                "status:'WaitingApproval',_s:T-4*60e3,_e:null,_ve:Infinity,steps:[],vars:{}});GATES=[{run:'tk2',wf:'7c3a1b2e-demo',"
                                "wf_name:'Le Bureau · créer un ticket',gate:'relire',since:new Date(T-60e3).toISOString(),message:TICKET_MSG}];"
                                "select('a_karen_7c3a');", "#side"),
    "fiche-agent-ajoute": (1400, 1400, AT(11) + "applyAgents({a_clark_e5ce:{name:'Clark',role:'Issue GitHub',wf:['e5ce6732'],sprite:'p_clark',at:T-2*3600e3}});"
                           "LAUNCHABLE=[{wf:'e5ce6732-demo',name:'Issue GitHub',vars:[{name:'intention',label:'Ce que tu veux faire',required:true,multiline:true,"
                           "placeholder:'Ex. pouvoir trier le kanban par priorité'},{name:'repo',label:'Dépôt',required:false,placeholder:'owner/dépôt'},"
                           "{name:'milestone',label:'Jalon',required:false}]}];COLLAPSED['fiche:added']=false;select('a_clark_e5ce');"
                           "const f=document.querySelector('.rl-f textarea');f.value='Pouvoir éditer une étape de workflow en arrivant directement dessus';f.oninput();", "#side"),
    # mise en prod d'une PR (#58) : « ▶ Lancer » de l'agent qui l'incarne, projet choisi dans la liste, n° de PR saisi
    "lancer-mep": (1400, 1200, AT(11) + "applyAgents({a_darryl_7f9e:{name:'Darryl',role:'Mise en prod',wf:['7f9e2b79'],sprite:'p_darryl',at:T-5*864e5}});"
                   "LAUNCHABLE=[{wf:'7f9e2b79-demo',name:'Mise en prod d\\'une PR',vars:[{name:'project',label:'Projet',required:true,options:"
                   "[{value:'dunder-mifflin/site-web',label:'site-web'},{value:'dunder-mifflin/intranet',label:'intranet'}],default:'dunder-mifflin/site-web'},"
                   "{name:'pr_number',label:'N° de PR',required:true,placeholder:'Ex. 2042',pattern:'\\\\d+'},"
                   "{name:'jira_ticket_key',label:'Ticket (si mal trouvé)',required:false,placeholder:'Ex. DM-7675'},"
                   "{name:'dry_run',label:'Simulation',required:false,options:[{value:'non',label:'Non, la vraie mise en prod'},{value:'oui',label:'Oui, simulation'}],default:'non'}]}];"
                   "COLLAPSED['fiche:added']=true;select('a_darryl_7f9e');const p=document.querySelector('.rl-f input');p.value='16';p.oninput();", "#side"),
    # historique du panneau : la fiche d'un agent ouverte depuis la Fiche de paie, « ← Fiche de paie » et son repère Échap
    "retour-panneau": (1400, 1000, AT(11) + "select('paie');select((chars.find(c=>!c.person&&!c.visitor&&c.runs.length)||{}).key);", "#side"),
    # carte Kronn (55-actions.js) : la fenêtre au gabarit des autres, ouverte par « ▶ Lancer… » (hors Kronn, sans la carte elle-même)
    "carte-kronn": (1400, 1000, AT(11) + "applyAgents({a_darryl_7f9e:{name:'Darryl',role:'Mise en prod',wf:['7f9e2b79'],sprite:'p_darryl',at:T-5*864e5}});"
                   "LAUNCHABLE=[{wf:'7f9e2b79-demo',name:'Mise en prod d\\'une PR',vars:[{name:'project',label:'Projet',required:true,options:"
                   "[{value:'dunder-mifflin/site-web',label:'site-web'},{value:'dunder-mifflin/intranet',label:'intranet'}],default:'dunder-mifflin/site-web'},"
                   "{name:'pr_number',label:'N° de PR',required:true,placeholder:'Ex. 2042',pattern:'\\\\d+'},"
                   "{name:'jira_ticket_key',label:'Ticket (si mal trouvé)',required:false,placeholder:'Ex. DM-7675'},"
                   "{name:'dry_run',label:'Simulation',required:false,options:[{value:'non',label:'Non, la vraie mise en prod'},{value:'oui',label:'Oui, simulation'}],default:'non'}]}];"
                   "COLLAPSED['fiche:added']=true;select('a_darryl_7f9e');const p=document.querySelector('.rl-f input');p.value='16';p.oninput();document.querySelector('#side .rl-form button[data-kronn-action]').click();", ".kmodal"),
    "fiche-agent": (1400, 1400, AT(11) + "select((chars.find(c=>!c.person&&!c.visitor&&c.runs.length)||{}).key);", "#side"),
    # Gabe : sa scène, son état, ses compteurs et le gros bouton « Ses tickets dans le Kanban »
    "fiche-collegue": (1400, 1200, AT(11) + "select('p_gabe');", "#side"),
    # le boss sur son trône doré, l'étiquette de son état ; la liste « Toute l'équipe » en tuiles de plateau (51-scene.js)
    # l'employé du sprint : le premier sur son socle doré, le classement en lignes à médailles (60-fiches.js)
    "employe-sprint": (1400, 1200, AT(11) + "select('emp');", "#side"),
    "fiche-boss": (1400, 1200, AT(11) + "select((chars.find(c=>c.boss)||{}).key);", "#side"),
    "panneau-equipe": (1440, 1000, AT(11) + HUD0 + "HEQ.view='tiles';HEQ.fam=null;HEQ.st=null;immB.open('equipe');", "#immb-panel"),
    # la testeuse avec 7 tickets en test et son travail Jira de la semaine (simulés) : ligne d'état courte, compteurs, tickets
    # la facilitatrice : ses tickets de la semaine (simulés) en bandeaux et lignes, puis le sprint en carte
    "fiche-facilitatrice": (1400, 1600, AT(11) + "const k=chars.find(c=>c.roleKind==='sm');k.jira_id=k.jira_id||'sm';TEAM.work=Object.assign({},TEAM.work,{[k.jira_id]:"
                            "{written:[{key:'DM-7820',summary:'[Panier] Garder le panier 30 jours'},{key:'DM-7821',summary:'[Compte client] Exporter ses factures en PDF'}],"
                            "triaged:[{key:'DM-7700',summary:'[Accueil] Bandeau des promotions du lundi'},{key:'DM-7701',summary:'[Paiement] Payer en trois fois'}],tested:[],reopened:[]}});select(k.key);", "#side"),
    "fiche-testeuse": (1400, 1200, AT(11) + "TEAM.people.flatMap(p=>p.tickets).filter(x=>x.cat==='done').slice(0,6).forEach(x=>{x.cat='test';x.status='To Test';});"
                       "const k=chars.find(c=>c.roleKind==='qa');k.jira_id=k.jira_id||'qa';TEAM.work=Object.assign({},TEAM.work,{[k.jira_id]:"
                       "{written:[{key:'DM-7801',summary:'[Stock] Alerter sous 10 ramettes'},{key:'DM-7802',summary:'[Panier] Garder le panier 30 jours'}],"
                       "triaged:[],tested:Array.from({length:7},(_,i)=>({key:'DM-75'+(10+i),summary:'Ticket testé'})),reopened:[]}});select(k.key);", "#side"),
    "kanban": (1600, 1000, AT(11) + "select('kanban');", ".bp-wide"),
    # volet du Kanban : la fiche d'un ticket à droite des colonnes compactes (démo : actions branchées, PR en conflit), puis sa PR
    "kanban-volet": (1600, 1000, AT(11) + KB_DEMO + "openKanban({who:KB_W,ticket:KB_K});", ".bp-wide"),
    "kanban-volet-pr": (1600, 1000, AT(11) + KB_DEMO + "openKanban({who:KB_W,ticket:KB_K});openPr(prId(KB_P));", ".bp-wide"),
    # une PR sans ticket dans le sprint (« Ses autres PR ouvertes ») : le Kanban filtré sur son auteur, la PR dans le volet
    "kanban-volet-pr-seule": (1600, 1000, AT(11) + KB_DEMO + "const _lp=p=>{const m=new Set(p.tickets.map(x=>x.key));return p.prs.filter(x=>!(x.keys||[]).some(k=>m.has(k)));},"
                              "_c=kbPeople().find(c=>_lp(c.team).length);openPr(prId(_lp(_c.team)[0]));", ".bp-wide"),
    # déplacer un ticket (◀ / ▶ de sa fiche, workflow « déplacer un ticket ») : le volet d'un ticket en review, puis la carte Kronn
    "kanban-deplacer": (1600, 1000, AT(11) + KB_DEMO + "openTicket(_all.find(t=>t.cat==='review').key);", ".kbv"),
    # un ticket à déployer : « Déployé ▶ » à la main, sa sous-ligne dit que la mise en prod le fait d'habitude
    "kanban-deployer": (1600, 1000, AT(11) + KB_DEMO + "openTicket(_all.find(t=>t.cat==='deploy').key);", ".kbv"),
    "carte-deplacer": (1400, 1000, AT(11) + KB_DEMO + "openTicket(_all.find(t=>t.cat==='review').key);document.querySelector('.kbv .mv-next').click();", ".kmodal"),
    # un ticket réouvert (statut jira.flow.reopened) : pastille « ↺ Réouvert » dans la colonne En cours
    # tickets qui traînent : DM-6551 ramené 181 j en arrière (en cours), à côté des deux « à déployer » de la démo (6 j, 12 j)
    "kanban-traine": (1600, 1000, AT(11) + "TEAM.people.flatMap(p=>p.tickets).filter(t=>t.key==='DM-6551').forEach(t=>{t.since=new Date(T-181*864e5).toISOString();});select('kanban');", ".bp-wide"),
    "kanban-reouvert": (1600, 1000, AT(11) + KB_DEMO + "TEAM.people.flatMap(p=>p.tickets).filter(x=>x.cat==='doing')[1].status=FLOW.reopened;openKanban();", ".bp-wide"),
    # le Kanban filtré sur une personne (barre de portraits en haut)
    # pastilles de la PR sous chaque carte : CI, review, conflit, 🧪 DEV (branche déployée, dataset live), « 🌿 env ↗ » ; puis
    # le volet du ticket : sa PR avec ces mêmes infos et l'adresse complète de l'env de branche
    "kanban-pr-env": (1600, 1000, AT(11) + KB_PR_ENV + "select('kanban');", ".bp-wide"),
    "kanban-volet-env": (1600, 1000, AT(11) + KB_DEMO + KB_PR_ENV + "openTicket('DM-7089');", ".kbv"),
    # ordre du board et priorité Jira (63-kanban.js) : rangs et priorités posés sur les tickets de la démo
    "kanban-priorite": (1600, 1000, AT(11) + "[...TEAM.people.flatMap(p=>p.tickets),...(TEAM.unassigned||[])].forEach((t,i)=>{t.rank=(i*7)%41;"
                       "t.prio=['Highest','High','Medium','Medium','Low','Lowest','High'][i%7];});select('kanban');", ".bp-wide"),
    "kanban-personne": (1600, 1000, AT(11) + "select('kanban');KB_WHO=kbPeople()[0].key;kanbanFill(document.querySelector('.bp-wbody'));", ".bp-wide"),
    # fiche d'un ticket : ses PR et les workflows à lancer (dataset actions simulé depuis l'équipe de démo)
    "fiche-ticket": (1400, 1400, AT(11) + "ACTIONS.estimate=true;ACTION_BINDS['bureau-estimate']={jira_ticket_key:'key'};const all=TEAM.people.flatMap(p=>p.tickets),prs=TEAM.people.flatMap(p=>p.prs);"
                     "ACTS={tickets:all.map(t=>({key:t.key})),prs:prs.map(x=>({id:prId(x),n:String(x.n),repo:prRepo(x)}))};"
                     "const pr=prs.find(x=>x.review==='changes'&&!x.draft&&(x.keys||[]).length);"
                     "openTicket(pr?pr.keys[0]:(all.find(t=>t.cat==='deploy')||all[0]).key);", ".kbv"),
    # temps gagné par l'IA (#79) : « ⏱ Temps gagné IA » sur la fiche d'un ticket terminé (modèle ai_time simulé)
    # 1er étage, l'atelier d'implémentation (#125) : les trois bureaux de la démo, puis la fiche du bureau qui a un bloquant
    "atelier": (1600, 1100, AT(11) + "setFloor(1);", None),
    "atelier-fiche": (1600, 1100, AT(11) + "setFloor(1);ATSEL='demo-a3';renderSide(true);", None),
    # le 1er étage au calme : deux bureaux libres, éteints, Bernard à l'entrepôt, personne en file
    # le ménage du soir au 1er étage : l'agent d'entretien balaie le bureau 4, son chariot à côté (bureaux libres)
    "atelier-menage": (1600, 1100, AT(11) + "ATELIER={...ATELIER,rooms:[],queue:[],pannes:[]};{const c=atCleaner(),u=atCleanVisit(c,DAY0+12*36e5);"
                      "T=u.s+AT_CLEAN_DUR/(atCleanStops().length-1)*1.6;}setFloor(1);", None),
    # une panne : sa cause, le conseil, le lien vers l'étape en échec ; un bureau repris (postes ↻ repris)
    # 💬 la gate du plan du bureau 1 (_discussion.py) : « Discuter… » en 4e bouton, puis la discussion en cours, l'agent qui répond
    "atelier-discuter": (1600, 1500, AT(11) + "ACTIONS.gate=true;GATES=[{run:'demo-a1',wf:'demo-chaine',wf_name:'Le Bureau · implémenter un ticket (chaîne)',"
                         "gate:'gate_plan',since:new Date(T-6*60e3).toISOString(),discutable:true,message:'🟠 TON PLAN · DM-7305 · mode complet\\n"
                         "Ajouter le lien « Gérer mon consentement » au pied de page : 1 lot, 2 fichiers.\\n\\n▶ On part sur ce plan ?\\n"
                         "  ✅ Approuver : le code commence\\n  ✏️ Changements : le poste Plan repart avec ton message\\n  ⛔ Rejeter : on arrête'}];"
                         "setFloor(1);ATSEL='demo-a1';renderSide(true);", "#side"),
    "atelier-discussion": (1600, 1500, AT(11) + "ACTIONS.gate=true;GATES=[{run:'demo-a1',wf:'demo-chaine',wf_name:'Le Bureau · implémenter un ticket (chaîne)',"
                           "gate:'gate_plan',since:new Date(T-14*60e3).toISOString(),discutable:true,disc:{id:'d-demo',n:4,last:new Date(T-60e3).toISOString(),writing:true},"
                           "message:'🟠 TON PLAN · DM-7305 · mode complet\\nAjouter le lien « Gérer mon consentement » au pied de page : 1 lot, 2 fichiers.'}];"
                           "setFloor(1);ATSEL='demo-a1';renderSide(true);", "#side"),
    "atelier-panne": (1600, 1100, AT(11) + "setFloor(1);AT_PICK={kind:'panne',run:'demo-p1'};renderSide(true);", None),
    "atelier-reprise": (1600, 1100, AT(11) + "setFloor(1);ATSEL='demo-a2';renderSide(true);", None),
    # l'orchestrateur écrit le plan : il vient au bureau 1, sa bulle dit ce qu'il fait (act du relevé)
    "atelier-orchestrateur": (1600, 1100, AT(11) + "Object.assign(ATELIER.rooms[0],{poste:null,gate:null,note:null,states:{cadrage:'ok'},tok:24.8e3,"
                              "etape:'orchestrateur_plan',act:{cat:'Execute',n:18,at:new Date(T-12e3).toISOString()}});setFloor(1);", None),
    "atelier-calme": (1600, 1100, AT(11) + "ATELIER={...ATELIER,rooms:ATELIER.rooms.slice(0,2),queue:[],pannes:[]};setFloor(1);", None),
    # le 1er en rejeu à 9 h 15 (audit produit F8) : les tableaux noirs à l'heure du curseur, le tour et les jetons de la
    # rédaction du relevé en ⏱ grisés, la légende « ⏱ = relevé de 11:00 » à côté de l'heure, en haut (85-hud.js, hudReleve)
    "atelier-rejeu": (1600, 1100, AT(9.25) + "setFloor(1);", None),
    # « 👁 Ce qu'il fait » (66-fait.js) : la fiche de l'agent du Code (bureau 3, lu par le lecteur Claude Code), celle de la
    # Sécurité qui a fini (son rapport), le bureau 2 aux contrôles (un sous-agent par poste) ; au 3e la correction, au 2e
    # une revue en lecture, au -1 le poste Cause (actions seulement)
    "fait-code": (1600, 2000, AT(11) + "setFloor(1);ATSEL='demo-a3';AT_PICK={kind:'agent',i:2,k:'code'};renderSide(true);", "#side"),
    "fait-fini": (1600, 1600, AT(11) + "setFloor(1);ATSEL='demo-a3';AT_PICK={kind:'agent',i:2,k:'securite'};renderSide(true);", "#side"),
    "fait-controles": (1600, 2200, AT(11) + "{const a=ATELIER.rooms.find(r=>r.run==='demo-a2');Object.assign(a,{poste:'regles',etape:'controles',lot:null,reprise:null,"
                       "act:{cat:'Agent',n:8,at:new Date(T-9e3).toISOString()},fait:atDemoFait(h=>new Date(DAY0+h*36e5).toISOString(),'ctrl'),"
                       "states:{cadrage:'ok',gate:'ok',code:'ok',regles:'run',securite:'ok',tests:'run',perf:'skip',besoin:'run',doc:'ok'}});}"
                       "setFloor(1);ATSEL='demo-a2';renderSide(true);", "#side"),
    "fait-retours": (1600, 1800, AT(11) + "setFloor(3);RTSEL='demo-f1';RTPOSTE='fix';renderSide(true);", "#side"),
    "fait-revue": (1600, 1800, AT(11) + "setFloor(2);RDF={k:'review',run:'demo-r1'};renderSide(true);", "#side"),
    "fait-caserne": (1600, 1400, AT(11) + "setFloor(-1);CS_SEL='d2';renderSide(true);", "#side"),
    # -1, la caserne Support : deux interventions de la démo (une au poste Cause, une réponse à valider, le capitaine à
    # la vanne) et une baie libre ; puis la caserne au calme, le soir : la garde dort sur les lits de camp
    "caserne": (1600, 1100, AT(11) + "setFloor(-1);", None),
    # 3e étage, les retours de PR : les cinq PR de la démo (deux validations, le boss à la plus ancienne, l'autre en file),
    # puis la fenêtre Kanban du bureau 1 (le fil traité encadré de rouge), puis l'étage le soir
    # 2e étage : une intention découpée en trois tickets (critique, tour 2), une autre en recherche ; trois revues en cours
    "redaction": (1600, 1100, AT(11) + "setFloor(2);", None),
    "redaction-tampon": (1600, 1100, AT(11) + "REDACTION.tables[0].poste='valider';REDACTION.tables[0].tickets.forEach((x,k)=>{x.etat='gate';});setFloor(2);", None),
    # l'Œil du RDC (69-oeil.js) : la tour de l'entrée regarde ce qui t'attend (démo : une relecture demandée, une PR avec
    # des retours, une PR en conflit), sa fiche, et l'œil fermé quand rien n'attend
    "oeil": (1400, 1000, AT(11), "#cv", 1.5),
    "oeil-fiche": (1440, 1000, AT(11) + HUD0 + "immB.open('oeil');", "#immb-panel"),
    # le Nazgûl, messager de l'Œil (69-nazgul.js) : il pose le rapport du matin sur le bureau du boss
    "nazgul": (1400, 1000, AT(11) + "setSpeed(1);setMode('play');FX.cur.set('n',{id:'n',kind:'nazgul',"
               "txt:'📜 Le rapport de l\\'Œil : 3 nouveautés depuis hier soir',ms:9e3,t0:performance.now()-1500});", "#cv", 1.5),
    "oeil-dort": (1400, 1000, AT(11) + "OEIL={...OEIL,mine:[],asked:[]};GATES=[];STATUTS=null;MAILS=null;", "#cv", 1.5),
    # le Balrog (69-balrog.js) : le quota de jetons épuisé, son coup de fouet ; puis le canard qui vient le payer. L'instant
    # de la scène est figé (t0 suit l'horloge), l'heure du plan tourne ; avec « réduire les animations » (tools/visual.py), pas
    # de scène : le cadre fixe et le bandeau
    "balrog": (1400, 1000, AT(11) + BALROG + "LIVE.quotas[0].to=null;" + BALROG_AT % ("bal_in", "14600"), "#cv", 1.5),
    "balrog-canard": (1400, 1000, AT(11) + BALROG + BALROG_AT % ("bal_out", "e.plan.a*1e3+1500"), "#cv", 1.5),
    # leurs fiches (panneau de droite) : le Balrog pendant un blocage, le Nazgûl et ses parchemins du jour
    "balrog-fiche": (1400, 1000, AT(11) + BALROG.replace("setSpeed(1);setMode('play');", "") + "LIVE.quotas[0].to=null;select('balrog');", "#side"),
    "nazgul-fiche": (1400, 1000, AT(11) + "select('nazgul');", "#side"),
    "retours": (1600, 1100, AT(11) + "setFloor(3);", None),
    "retours-kanban": (1600, 1100, AT(11) + "setFloor(3);rtKbOpen('demo-f1');", None),
    "retours-calme": (1600, 1100, AT(22.5) + "RETOURS={...RETOURS,rooms:RETOURS.rooms.filter(r=>r.poste==='fix'),events:RETOURS.events.filter(e=>e.run==='demo-f1')};setFloor(3);", None),
    "caserne-calme": (1600, 1100, AT(22.5) + "SUPPORT={...SUPPORT,threads:SUPPORT.threads.filter(t=>!['run','gate'].includes(t.state))};setFloor(-1);", None),
    # les Combles, l'étage secret (68-combles.js) : le soir, l'équipe y joue ; le digicode de l'entrée, ouvert, quatre touches tapées
    "combles": (1600, 1100, AT(22.5) + "comblesUnlock();setFloor(4);", None),
    # la borne : la partie du dernier sprint prête à copier pour Sprint Quest (dataset sprintquest simulé)
    "combles-borne": (1600, 1100, AT(17.7) + "ACTIONS.sprintquest=true;CFG.combles_url='https://claude.ai/artifact/exemple';"
                      "SPRINTQUEST={generated_at:new Date(T-60e3).toISOString(),warnings:[],data:{name:'SPRINT 26-45',dates:'30 OCT-13 NOV',life:[5,4,5,4,4],stops:[],vs:[{l:'TICKETS LIVRÉS',v:'22 / 31'},{l:'MISES EN PROD',v:'3'},{l:'POINTS LIVRÉS',v:'61 / 80'},{l:'TICKETS TESTÉS / RÉOPEN',v:'19 / 2'},{l:'CAFÉS (1/PR + 2/MEP)',v:'24'}],quiz:[{},{},{},{},{}],boss:[{t:'snail',n:'DM-7311',pv:'9 J'},{t:'hydra',n:'PR #2041',pv:'14 COMM.'},{t:'ghost',n:'GITHUB EN PANNE',pv:'2 H'}]}};"
                      "comblesUnlock();setFloor(4);CB_PICK='borne';immB.fiche('floor');", "#side", 1.5),
    # en décembre, le sapin de Noël à côté de la borne ouvre Pixel Noël (rétro de l'année) ; sa fiche et la demande pour Claude
    "combles-noel": (1600, 1100, AT(22.5) + "CB_NOEL_FORCE=true;comblesUnlock();setFloor(4);", None),
    "combles-sapin": (1600, 1100, AT(17.7) + "CB_NOEL_FORCE=true;CFG.noel_url='https://claude.ai/artifact/exemple';"
                      "comblesUnlock();setFloor(4);CB_PICK='sapin';immB.fiche('floor');", "#side", 1.5),
    "digicode": (1600, 1100, AT(11) + "digiOpen();for(const k of 'UUDD')digiPress(k);", ".bp-modal"),
    "temps-gagne-ia": (1400, 1000, AT(11) + "ACTIONS.ai_time=true;ACTION_BINDS['bureau-aitime']={ticket:'key'};"
                       "const all=[...TEAM.people.flatMap(p=>p.tickets),...(TEAM.unassigned||[])];ACTS={tickets:all.map(t=>({key:t.key})),prs:[]};"
                       "openTicket(all.find(t=>t.cat==='done').key);", ".kbv"),
    # fiche d'une PR (lien du fil) : la PR #2016 de Darryl, relue deux fois par Dwight (variables de run ajoutées pour la démo)
    "fiche-pr": (1400, 1200, AT(18.5) + "byKey.dwight.runs.filter(r=>r._s<=T&&r.status==='Success').slice(0,2).forEach(r=>r.vars={'current_task.number':'2016',"
                 "'current_task.repo':CFG.github_repo});const all=TEAM.people.flatMap(p=>p.tickets),prs=TEAM.people.flatMap(p=>p.prs);"
                 "ACTS={tickets:all.map(t=>({key:t.key})),prs:prs.map(x=>({id:prId(x),n:String(x.n),repo:prRepo(x)}))};openPr(CFG.github_repo+'#2016');", ".kbv"),
    "planning": (1400, 1400, AT(11) + "select('planning');", "#side"),
    # la fiche de paie (paie simulée : les agents de la démo, 7 jours) et une validation sans personnage (« Le Bureau · plan »)
    "fiche-paie": (1400, 1400, AT(11) + "PAYROLL={rate_usd_per_mtok:3,rate_source:'mesuré',generated_at:new Date(T-20*60e3).toISOString(),agents:chars.filter(c=>!c.person&&!c.visitor&&c.wf&&c.wf.length)"
                   ".map((c,i)=>({wf:c.wf[0],name:c.name,today:{tok:(i*37%9+1)*21e3,runs:i%4+1,fail:i%5?0:1},week:{tok:(i*53%11+2)*96e3,runs:(i%6+2)*5,fail:i%3?0:2},days:[]}))};select('paie');", "#side"),
    "validation": (1400, 1000, AT(11) + "ACTIONS.gate=true;GATES=[{run:'g-plan',wf:'demo-plan',wf_name:'Le Bureau · plan',gate:'approve',since:new Date(T-35*60e3).toISOString(),"
                   "message:'Nouveau plan proposé pour l\\'équipe : la salle de réunion passe à droite, deux postes de plus à l\\'open space.'}];select('gate:g-plan');", "#side"),
    # prochains crons en post-it au fond de la salle Serveurs (#60), survolés : la liste en clair (zoom sur la pièce)
    "postit-crons": (1400, 1000, AT(11) + "const r=cronNoteRect(),c=cv.getBoundingClientRect(),k=c.width/W;"
                     "cv.dispatchEvent(new MouseEvent('mousemove',{clientX:c.left+(r.x+r.w/2)*k,clientY:c.top+(r.y+7)*k,bubbles:true}));"
                     "const t=document.getElementById('tip').getBoundingClientRect(),x0=Math.min(t.left,c.left+(r.x-40)*k)-8,"
                     "x1=Math.max(t.right,c.left+(r.x+r.w+40)*k)+8,y0=Math.min(t.top,c.top+(r.y-20)*k)-8,d=document.createElement('div');d.id='zoom';"
                     "d.style.cssText=`position:absolute;pointer-events:none;left:${x0+scrollX}px;top:${y0+scrollY}px;width:${x1-x0}px;height:${c.top+(r.y+80)*k-y0}px`;"
                     "document.body.appendChild(d);", "#zoom", 2),
    "mep": (1400, 1400, AT(11.6) + "select('tv');", "#side"),
    "avatar": (1400, 1600, AT(11) + "select('jim');openEditor(byKey.jim);", "#side"),
    # plan d'équipe proposé par « python3 tools/plan.py share » : la validation dans la fiche du boss (pas de personnage pour ce workflow)
    "validation-plan": (1400, 1200, AT(11) + "GATES=[{run:'demo',wf:'00000000-demo',wf_name:'Le Bureau · plan',gate:'boss',"
                        "since:new Date(DAY0+10.8*36e5).toISOString(),message:\"Plan du bureau de toute l'équipe : valider pour l'appliquer, rejeter pour garder le plan actuel.\\n\\n"
                        "Nouveau plan : Plateau web, 2e étage (40 x 20 cases, 36 sièges, 22 places attribuées).\\n"
                        "Places qui changent : p_gabe I2.R3 → I3.R3, dwight I4.L1 → I6.L1.\"}];select(chars.find(c=>c.boss).key);", "#side"),
    # la même validation vue sur le plan : le boss reste à son bureau avec la bulle ✋1 (zone rognée posée sur la toile, comme canard-attend)
    # questions des discussions (KT-27) dans la fiche du boss : une simple d'un visiteur revenu de la veille, un formulaire
    # (lot de fiches d'un audit Kronn), une du canard ; workflow « réponse » supposé installé
    "questions": (1400, 2200, AT(11) + ("const iso=h=>new Date(DAY0+h*3600e3).toISOString();ACTIONS.answer=true;QUESTIONS=["
      "{id:'q1',disc:'5e7a91c2-demo',title:'Commandes bloquées au paiement',agent:'ClaudeCode',bureau:false,since:iso(-14),"
      "question:'Je purge la file des commandes bloquées ou je les rejoue une par une ?',context:'312 commandes bloquées depuis 9h ; rejouer une par une prend environ 20 min.',"
      "options:[{id:'purge',label:'Purger la file',desc:'rapide, perd l\\'historique'},{id:'replay',label:'Rejouer une par une',desc:'≈ 20 min'},{id:'wait',label:'Attendre le correctif',desc:''}],rec:['replay'],multiple:false,items:[]},"
      "{id:'q2',disc:'7b21d0e4-demo',title:'Validation de l\\'audit · Le Bureau',agent:'ClaudeCode',bureau:false,since:iso(9.5),"
      "question:'Lot 1/4 (accessibilité) : choisis un statut pour chaque fiche.',context:'',"
      "options:[{id:'confirm',label:'Confirmer',desc:''},{id:'reject',label:'Rejeter',desc:''},{id:'accept_decision',label:'Décision assumée',desc:''},{id:'defer',label:'Différer',desc:''}],rec:[],multiple:false,"
      "items:[{id:'a',label:'Modale « Mes pages » : focus ni piégé ni rendu (Low)'},{id:'b',label:'Plan accessible à la souris seulement (Medium)'},{id:'c',label:'Tuiles cliquables mais pas focalisables (Medium)'}]},"
      "{id:'q3',disc:'9c33aa10-demo',title:'🦆 Le bon de commande arrondit mal les ramettes',agent:'ClaudeCode',bureau:true,since:iso(10.7),"
      "question:'Je corrige l\\'arrondi côté panier ou côté facture ?',context:'',options:[{id:'cart',label:'Côté panier',desc:''},{id:'invoice',label:'Côté facture',desc:''}],rec:['cart'],multiple:false,items:[]}];"
      "refreshAll();needTeleport=true;") + "select(chars.find(c=>c.boss).key);", "#side"),
    "bulle-validation": (1400, 1000, AT(11) + "GATES=[{run:'demo',wf:'00000000-demo',wf_name:'Le Bureau · plan',gate:'boss',since:new Date(Date.now()-12*60e3).toISOString()}];"
                         "setTimeout(()=>{const [bx,by]=LAYOUT.boss.seat,c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,"
                         "d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(bx-4.5)*TS*k)+'px',"
                         "top:(r.top+scrollY+(by-3)*TS*k)+'px',width:10*TS*k+'px',height:6*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);",
                         "#shotclip", 1.5),
    "mobile": (390, 844, AT(11) + HUD0, None),
    # thèmes saisonniers (46-themes.js), forcés sur la journée de démo, de jour (11h) et le soir (20h15)
    **{f"theme-{name}": (1400, 1000, AT(h) + f"THEME_FORCE='{tid}';", "#cv", 1.5)
       for name, tid, h in (("halloween", "halloween", 20.25), ("halloween-jour", "halloween", 11), ("noel", "noel", 11),
                            ("noel-soir", "noel", 20.25), ("nouvel-an", "nouvel-an", 11), ("nouvel-an-soir", "nouvel-an", 20.25),
                            ("saint-valentin", "saint-valentin", 11))},
    # le décor suit les meubles et les îlots d'un autre plan
    "theme-noel-autre-plan": (1400, 1000, AT(20.25) + "THEME_FORCE='noel';", "#cv", 1.5, "layouts/exemple-startup.json"),
    # le canard en plastique (39-duck.js) sur le plan, sa fiche ouverte : projets et discussions simulés (dataset gates)
    # le canard attend ta réponse (discussion « 🦆 » awaiting, en direct) : arrivé devant le bureau du boss, bulle « ? » ;
    # horloge ramenée à T pour le « direct », trajet supposé fini, zone rognée posée sur la toile juste avant la capture (#shotclip : la toile bouge pendant le rendu)
    "canard-attend": (1400, 1000, AT(11) + "DUCKS=[{id:'k1',title:'🦆 Le bon de commande arrondit mal les ramettes',awaiting:true}];"
                      "Date.now=()=>T;setTimeout(()=>{if(DUCK_CALL)DUCK_CALL.since-=1e9;},300);"
                      "setTimeout(()=>{const [bx,by]=duckBossTile(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,"
                      "d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(bx-4.6)*TS*k)+'px',"
                      "top:(r.top+scrollY+(by-4)*TS*k)+'px',width:10.25*TS*k+'px',height:6.8*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);",
                      "#shotclip", 1.5),
    # canard d'équipe (39-duckgame.js, données de démo) : détective avec lunettes et loupe, ses 4 canetons en file derrière lui ;
    # instant où il marche depuis 10 s, zone rognée autour de lui posée sur la toile juste avant la capture
    "canard-canetons": (1400, 1000, AT(11) + "for(let t=T;t<T+3*3600e3;t+=1000){const a=duckWalk(t),b=duckWalk(t-10e3);"
                        "if(a&&b&&a.moving&&b.moving&&Math.hypot(a.x-b.x,a.y-b.y)>60){T=t;break;}}needTeleport=true;"
                        "setTimeout(()=>{const p=DUCK_POS,c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,"
                        "d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(p.x-7*TS)*k)+'px',"
                        "top:(r.top+scrollY+(p.y-4*TS)*k)+'px',width:14*TS*k+'px',height:6.5*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);",
                        "#shotclip", 2),
    # planche : ses 6 stades, puis les 6 accessoires des succès (dessins de la page, agrandis)
    "canard-stades": (1300, 700, AT(11) + "setTimeout(()=>{const W=1200,H=540,c=document.createElement('canvas');c.width=W;c.height=H;c.id='dgboard';"
                      "const g=c.getContext('2d'),cs=getComputedStyle(document.body);g.imageSmoothingEnabled=false;"
                      "g.fillStyle=cs.getPropertyValue('--panel');g.fillRect(0,0,W,H);const ink=cs.getPropertyValue('--ink'),mut=cs.getPropertyValue('--muted');"
                      "g.fillStyle=ink;g.font='600 20px sans-serif';g.fillText('Ses stades, en % de la cible du sprint',30,40);"
                      "DUCK_STAGES.forEach((s,i)=>{const x=30+i*190;g.drawImage(duckGameImg('front',s.id),x,56,144,144);"
                      "g.fillStyle=ink;g.font='600 15px sans-serif';g.fillText(s.name,x+8,222);g.fillStyle=mut;g.font='14px sans-serif';g.fillText('dès '+Math.round(s.at*100)+' %',x+8,242);});"
                      "g.fillStyle=ink;g.font='600 20px sans-serif';g.fillText('Les accessoires de ses succès',30,300);"
                      "DUCK_TROPHIES.forEach((t,i)=>{const x=30+i*190;['front','side','back'].forEach((v,j)=>g.drawImage(duckGameImg(v,'bain',[t.acc]),x+j*56,316,72,72));"
                      "g.fillStyle=ink;g.font='600 15px sans-serif';g.fillText(t.name,x+8,412);g.fillStyle=mut;g.font='13px sans-serif';"
                      "const ls=[''];t.what.split(' ').forEach(m=>{const k=ls.length-1;if((ls[k]+' '+m).trim().length>22)ls.push(m);else ls[k]=(ls[k]+' '+m).trim();});ls.forEach((l,j)=>g.fillText(l,x+8,432+j*18));});"
                      "Object.assign(c.style,{position:'absolute',left:'0',top:'0',zIndex:99999});document.body.appendChild(c);scrollTo(0,0);},500);",
                      "#dgboard"),
    # scènes de 3 s (43-fx.js), posées dans FX.cur à un instant choisi (le moteur figé) : la casquette de « Lève-tôt » vient de se poser,
    # l'œuf se fend (stade caneton atteint), et un agent rétabli applaudi par les agents au travail (premier rétablissement de la démo
    # mis en scène : Creed, rétabli à 18h05 dans la démo ; les agents présents applaudissent, comme ceux au travail)
    "canard-succes": (1400, 1000, AT(11) + "DUCKGAME=JSON.parse(JSON.stringify(DUCKGAME_DEMO));DUCKGAME.trophies.leve_tot={ok:true,period:'26-39',detail:'17.106.0 à 10:12'};for(let t=T;t<T+3*3600e3;t+=5000){const a=duckWalk(t),b=duckWalk(t+40e3);if(a&&!a.moving&&b&&!b.moving&&a.x>8*TS&&a.y>6*TS){T=t;break;}}needTeleport=true;" + "setTimeout(()=>{window.fxFrame=()=>{};setLoupe(false,false);FX.cur=new Map([['x',Object.assign({kind:'trophy',t0:performance.now()-3500},{tr:DUCK_TROPHIES[1]})]]);},1800);" + "setTimeout(()=>{const p=DUCK_POS,c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(p.x-6*TS)*k)+'px',top:(r.top+scrollY+(p.y-4.2*TS)*k)+'px',width:12*TS*k+'px',height:5.4*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    "canard-eclosion": (1400, 1000, AT(11) + "DUCKGAME=Object.assign({},DUCKGAME_DEMO,{target:400});for(let t=T;t<T+3*3600e3;t+=5000){const a=duckWalk(t),b=duckWalk(t+40e3);if(a&&!a.moving&&b&&!b.moving&&a.x>8*TS&&a.y>6*TS){T=t;break;}}needTeleport=true;" + "setTimeout(()=>{window.fxFrame=()=>{};setLoupe(false,false);FX.cur=new Map([['x',Object.assign({kind:'hatch',t0:performance.now()-1700},{from:'oeuf',to:'caneton'})]]);},1800);" + "setTimeout(()=>{const p=DUCK_POS,c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(p.x-6*TS)*k)+'px',top:(r.top+scrollY+(p.y-4.2*TS)*k)+'px',width:12*TS*k+'px',height:5.4*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    # soucoupe-mère (43-fx.js) : DM-7931 entre dans le sprint à 14h20 ; la soucoupe est allée chercher la facilitatrice à son
    # poste et l'a déposée devant le mur Kanban : « +13 pts » sur le mur et la bulle d'annonce (instant figé à 79 % de 13 s)
    "vaisseau-mere": (1400, 1000, AT(14 + 21 / 60) + "setTimeout(()=>{window.fxFrame=()=>{};setLoupe(false,false);"
                      "const e={id:'x',kind:'ufo',...ufoLandings()[0]};Object.defineProperty(e,'t0',{get:()=>performance.now()-.79*13e3});"
                      "FX.cur=new Map([['x',e]]);},1800);", "#cv", 1),
    # tournée de café (49-coffee.js) : Kevin apporte son café au boss, à gauche de son bureau ; les autres ont déjà leur tasse
    # ménage du soir (49-menage.js) : l'agent d'entretien et son chariot au bout du 4e îlot, 21 min après son arrivée
    "menage": (1400, 1000, AT(12) + "T=cleaningVisit(byKey.g_menage,T).s+0.35*36e5;needTeleport=true;", "#cv", 1.5),
    "tournee-cafe": (1400, 1000, AT(16) + "setTimeout(()=>{setLoupe(false,false);const r=coffeeTour(byKey.g_kevin,T);"
                     "T=r.at+(r.list.length-.5)*120e3;needTeleport=true;},1500);", "#cv", 1),
    "agent-retabli": (1400, 1000, AT(18 + 7 / 60) + "setTimeout(()=>{window.fxFrame=()=>{};setLoupe(false,false);FX_WORKING.push('idle');"
                      "FX.cur=new Map([['x',{kind:'recover',t0:performance.now()-800,c:chars.find(c=>c.name==='Creed')}]]);},1800);", "#cv", 1),
    # fiche du canard quand il attend ta réponse : la carte de la question en tête (démo : question ajoutée)
    "canard-question": (1440, 1100, AT(11) + "ACTIONS.duck=true;ACTIONS.answer=true;ACTION_BINDS['bureau-duck']={project_id:'id'};DUCK_PROJECTS=[{id:'none',name:'Sans projet'}];"
                        "const at=x=>new Date(DAY0+x*3600e3).toISOString();DUCKS=[{id:'k1',title:'🦆 Le bon de commande arrondit mal les ramettes',project:'Stock de papier',updated:at(10.6),awaiting:true}];"
                        "QUESTIONS=[{id:'q1',disc:'k1',title:'🦆 Le bon de commande arrondit mal les ramettes',agent:'ClaudeCode',bureau:true,since:at(10.6),"
                        "question:'J\\'arrondis au paquet supérieur ou je garde la quantité exacte demandée ?',"
                        "context:'Les ramettes sont vendues par 5 ; 3 commandes sur 40 ont une quantité qui n\\'est pas un multiple de 5.',"
                        "options:[{id:'up',label:'Arrondir au paquet supérieur',desc:''},{id:'exact',label:'Garder la quantité exacte',desc:'facturer à l\\'unité'}],rec:['up'],multiple:false,items:[]}];"
                        "select('duck');document.querySelector('#side').style.maxHeight='980px';document.querySelector('#side').style.overflow='hidden';", "#side"),
    "canard": (1440, 960, AT(11) + "ACTIONS.duck=true;ACTION_BINDS['bureau-duck']={project_id:'id'};DUCK_PROJECTS=[{id:'none',name:'Sans projet'},{id:'p1',name:'Site Dunder Mifflin'},"
               "{id:'p2',name:'Stock de papier'}];const at=x=>new Date(DAY0+x*3600e3).toISOString();DUCKS=["
               "{id:'k1',title:'🦆 Le bon de commande arrondit mal les ramettes',project:'Stock de papier',updated:at(10.6),awaiting:true},"
               "{id:'k2',title:'🦆 DM-6717',project:'Site Dunder Mifflin',updated:at(9.2),awaiting:false},"
               "{id:'k3',title:'🦆 Pourquoi le cache vide le panier ?',project:null,updated:at(-20),awaiting:false}];select('duck');"
               "scrollTo(0,document.querySelector('.main').offsetTop-8);", None),
    # invité de passage (clé guests du roster) : David Wallace, de 11h16 à 11h40 dans la démo, ici chez Jan
    # l'Équipe (Q), vue « Tous », défilée jusqu'en bas : les visiteurs (David Wallace, ici chez Jan) et « Le bureau » (le canard…)
    "panneau-et-aussi": (1440, 1000, AT(11.5) + HUD0 + "HEQ.view='tiles';HEQ.fam=null;HEQ.st=null;immB.open('equipe');"
                         "setTimeout(()=>{const b=document.querySelector('#immb-panel .immb-pbody');b.scrollTop=b.scrollHeight;},300);", "#immb-panel"),
    "invite": (1400, 1000, AT(11.5) + "select('g_david');", "#cv", 1.5),
    # brouillon tiré de guide/img/croquis.png par « python3 tools/plan.py from-image » (premier tour, sans retouche)
    # courrier (48-mail.js, démo : un compte de l'appli Mail et un Gmail) : les deux boîtes dehors, à droite du bureau du boss
    "courrier": (1400, 1000, AT(11) + "setTimeout(()=>{const [mx,my]=mailboxTile(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),"
                 "k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(mx-9)*TS*k)+'px',"
                 "top:(r.top+scrollY+(my-5)*TS*k)+'px',width:14*TS*k+'px',height:7*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    "fiche-courrier": (1400, 1400, AT(11) + "select('mail:pro');", "#side"),
    # Mes todos (47-todos.js, démo : 4 à faire, 1 avec le canard, 2 faites) : le tableau en liège au mur du boss, planning des
    # absences à sa gauche ; la fenêtre en colonnes, avec un ajout et une todo cochée pas encore enregistrés
    # Chercher (64-search.js) : « panier », les tickets et les PR qui en parlent
    "chercher": (1440, 900, AT(11) + HUD0 + "immB.open('recherche');const i=document.querySelector('#immb-q input');i.value='panier';i.dispatchEvent(new Event('input'));", "#immb-q"),
    # « 🌿 Générer l'env de branche » (launch.env) : sur la PR du ticket, dans le volet du Mur Kanban
    "env-branche": (1600, 1240, AT(11) + KB_DEMO + "ACTIONS.env=true;ACTION_BINDS['bureau-env']={pr_number:'id',action:'id'};CFG.env_repos=[CFG.github_repo];"
                   "ACTS.prs.forEach(p=>{p.env='reposer';});KB_P.env_url='https://www.carrousel.testing.dunder-mifflin.com';"
                   "LIVE=LIVE||{runs:[]};LIVE.branch_envs={[prRepo(KB_P)+'|'+KB_P.head]:{status:'in_progress',conclusion:null,start:new Date(T-2*60e3).toISOString(),"
                   "end:null,url:'https://github.com/dunder-mifflin/site-web/actions'}};openTicket(KB_K);", ".kbv"),
    # « 🚀 Déployer la branche » (modèle deploy) : DEV pris par la branche d'un collègue (Remplacer…), STG par une version ;
    # puis la fenêtre de « ⇄ Remplacer… », qui prévient avant la carte Kronn
    "deployer-branche": (1600, 1500, AT(11) + KB_DEMO + DP_DEMO + "setTimeout(()=>{const d=document.querySelector('.dp');d&&d.scrollIntoView({block:'end'});},1200);", ".kbv"),
    "deployer-remplacer": (1600, 1000, AT(11) + KB_DEMO + DP_DEMO + "setTimeout(()=>{document.querySelector('.dp [data-kronn-action]').click();},1200);", ".kmodal"),
    "todos-tableau": (1400, 1000, AT(11) + "setTimeout(()=>{const t=todoRect(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),"
                      "k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(t.x-70)*k)+'px',"
                      "top:(r.top+scrollY+(t.y-30)*k)+'px',width:(t.w+150)*k+'px',height:(t.h+90)*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 3),
    "todos-fenetre": (1400, 1000, AT(11) + "ACTIONS.todo=true;tdChange({op:'move',id:'t2',to:'done'});tdAdd('Appeler Jan pour la rétro','high');"
                      "DUCKS=[{id:'dd-demo-1',awaiting:true,created:new Date(DAY0+9.5*36e5).toISOString()}];setTimeout(openTodos,300);", ".td-modal"),
    # Temps passé IA (47-tempsia.js, démo : le récap du sprint à trier) : la fenêtre, puis une fusion en cours et les points modifiés
    "temps-ia-fenetre": (1400, 1100, AT(11) + "ACTIONS.temps_ia=true;setTimeout(tiOpen,300);", ".ti-modal"),
    "temps-ia-fusion": (1400, 1100, AT(11) + "ACTIONS.temps_ia=true;setTimeout(()=>{tiOpen();tiState();tiMerge(TI_ED,'L4','L3');TI_ED.points=8;TI_ED.n=2;"
                        "TI_ED.sel='L1';tiRender();},300);", ".ti-modal"),
    # console Support (#62, démo : un fil par état) : l'ordinateur du boss en alerte, survolé (zoom sur son bureau) ; la fenêtre
    "support-ecran": (1400, 1000, AT(11) + "setTimeout(()=>{const s=supportRect(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,"
                      "d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(s.x+14-9.5*TS)*k)+'px',"
                      "top:(r.top+scrollY+(s.y-2*TS)*k)+'px',width:19*TS*k+'px',height:5*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);"
                      "tip.style.display='block';tip.style.left=(r.left+(s.x+14)*k)+'px';tip.style.top=(r.top+(s.y+6)*k)+'px';tip.textContent=supportTip();},2000);", "#shotclip", 2),
    # l'agent Support en intervention (#62, démo : Nellie, holo « alerte ») : hologramme rouge sur son socle, « 🚨 2 à traiter »
    "support-agent": (1400, 1000, AT(11) + "setTimeout(()=>{const a=spAgent(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,"
                      "d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(a.pos.x-4*TS)*k)+'px',"
                      "top:(r.top+scrollY+(a.pos.y-3.6*TS)*k)+'px',width:8*TS*k+'px',height:4.6*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2200);", "#shotclip", 2),
    "support-panneau": (1400, 2400, AT(11) + "ACTIONS.support=true;ACTIONS.gate=true;ACTIONS.support_skip=true;SP_FOLD=true;DUCK_PROJECTS=[{id:'none',name:'Sans projet'},{id:'p1',name:'Site de Scranton'}];"
                        "openSupport();", "#side"),
    # règles du courrier en attente de validation (workflow « règles du courrier ») : le facteur attend devant le bureau du boss
    "facteur-regles": (1400, 1000, AT(11) + "GATES=[{run:'demo',wf:'00000000-demo',wf_name:'Le Bureau · règles du courrier',gate:'boss',"
                       "since:new Date(DAY0+10.5*36e5).toISOString(),message:'Le facteur te propose de trier ton courrier'}];refreshAll();needTeleport=true;"
                       "setTimeout(()=>{const [mx,my]=mailboxTile(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),"
                       "k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(mx-12)*TS*k)+'px',"
                       "top:(r.top+scrollY+(my-5)*TS*k)+'px',width:16*TS*k+'px',height:7*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    # porteur (mail.messengers, démo : la gazette, portée par David) : il attend devant le bureau du boss que le mail soit lu
    "porteur": (1400, 1000, AT(11 + 12 / 60) + "MAILS.accounts[0].carried=[{id:'y1',name:'Rédaction',addr:'gazette@dundermifflin.example',subject:'Gazette de Scranton : le programme de la semaine',at:new Date(DAY0+11.08*36e5).toISOString(),direct:true,rule:'gazette',carrier:'g_david',bubble:'📰 Gazette',when:'arrival',open:null}];refreshAll();needTeleport=true;"
                "setTimeout(()=>{const [mx,my]=mailboxTile(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),"
                "k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(mx-12)*TS*k)+'px',"
                "top:(r.top+scrollY+(my-5)*TS*k)+'px',width:16*TS*k+'px',height:7*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    "fiche-porteur": (1400, 1400, AT(11 + 12 / 60) + "MAILS.accounts[0].carried=[{id:'y1',name:'Rédaction',addr:'gazette@dundermifflin.example',subject:'Gazette de Scranton : le programme de la semaine',at:new Date(DAY0+11.08*36e5).toISOString(),direct:true,rule:'gazette',carrier:'g_david',bubble:'📰 Gazette',when:'arrival',open:null}];select('mail:pro');", "#side"),
    # le facteur dépose le courrier arrivé à 10h42 (démo), à côté des boîtes, puis repart
    "facteur": (1400, 1000, AT(10 + 43 / 60) + "setTimeout(()=>{const [mx,my]=mailboxTile(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),"
                "k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(mx-9)*TS*k)+'px',"
                "top:(r.top+scrollY+(my-5)*TS*k)+'px',width:14*TS*k+'px',height:7*TS*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    "croquis-brouillon": (1400, 1000, AT(11), "#cv", 1.5, "guide/exemples/plan-croquis.json"),
    # la mémoire du soir (49-marchand.js) : sa gate ouverte à 22 h, qui annonce 2 leçons du rejeu (les deux parchemins), le
    # marchand de sable sur son nuage au-dessus d'un îlot
    "marchand": (1400, 1000, AT(22) + "GATES=[...(GATES||[]),{run:'demo-mem',wf:'mem0demo',wf_name:SAND_WF,gate:'boss',"
                 "message:'🧠 **Mémoire du soir** · 3 leçons à valider, 1 retirée : la rédaction renomme ce qui est décidé.\\n\\n"
                 "⚡ **Rejeu de Palpatine** · 2 leçons à valider ensuite, à leur propre validation (fiche impl), juste après celle-ci.',"
                 "since:new Date(T-2*60e3).toISOString()}];needTeleport=true;setTimeout(()=>{const g=byKey.g_marchand,c=document.querySelector('#cv'),"
                 "r=c.getBoundingClientRect(),k=r.width/c.width,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',"
                 "left:(r.left+scrollX+(g.pos.x-150)*k)+'px',top:(r.top+scrollY+(g.pos.y-125)*k)+'px',width:330*k+'px',height:185*k+'px',"
                 "pointerEvents:'none'});document.body.appendChild(d);},1500);", "#shotclip", 2),
    # le rejeu (49-palpatine.js) : un run impl_rejeu en cours depuis 10h40, Palpatine foudroie la baie des serveurs (rafale figée)
    "palpatine": (1400, 1000, AT(11) + "const iso=h=>new Date(DAY0+h*36e5).toISOString();AT_RUNS=[...AT_RUNS,{wf:CFG.rejeu_wf+'-demo',"
                  "wf_name:'Le Bureau · rejouer (chaîne)',run:'demo-rejeu',status:'Running',start:iso(10+40/60),end:null,vars:{ticket:'DM-7457'},"
                  "steps:[{n:'ticket',k:'Exec',s:'Success',at:iso(10+40/60)},{n:'code',k:'Agent',s:'Running',at:iso(10+45/60)}]}];needTeleport=true;PALP_FX.hold=3000;"
                  "setTimeout(()=>{const g=palpChar(),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,"
                  "d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(g.pos.x-180)*k)+'px',"
                  "top:(r.top+scrollY+(g.pos.y-125)*k)+'px',width:280*k+'px',height:175*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    # sa fiche (49-palpatine.js, palpBlock) : maintenant, la dernière note, les leçons à valider, le bloc TÉMOIN (REJEU_SUM de démo)
    "fiche-palpatine": (1400, 1200, AT(11) + "REJEU_SUM={date:new Date(DAY0+9*36e5).toISOString(),temoin:{moyenne:74,ecart:6,version:'b2c3d4e',"
                        "version_prec:'a1b2c3d',n:5},dernier:{ticket:'DM-7457',pr:457,note:82,cible:true,fini_le:new Date(DAY0+9*36e5).toISOString()},"
                        "lecons:{a_valider:2,validees:5}};select(palpChar().key);", "#side"),
    # Angela (49-angela.js) : la scène du registre (démo de la galerie, posée à 11h) ; sa fiche, le récap installé et à sa gate
    "angela-registre": (1400, 1000, AT(11) + "SCENE_DEMO={n:'Le registre',flag:'angela',angela:'angela',s:T-1000,e:T+36e5,hard:performance.now()+1e9,saved:{}};"
                        "needTeleport=true;setTimeout(()=>{const o=furnAt('boss_desk'),c=document.querySelector('#cv'),r=c.getBoundingClientRect(),k=r.width/c.width,"
                        "x=21*TS+o.dx,y=9*TS+o.dy,d=document.createElement('div');d.id='shotclip';Object.assign(d.style,{position:'absolute',left:(r.left+scrollX+(x-170)*k)+'px',"
                        "top:(r.top+scrollY+(y-110)*k)+'px',width:330*k+'px',height:190*k+'px',pointerEvents:'none'});document.body.appendChild(d);},2000);", "#shotclip", 2),
    "fiche-angela": (1400, 1200, AT(11) + "CFG.tempsia_wf='a11ce0de';ACTIONS.relaunch=true;{const a=chars.find(c=>c.key==='angela');a.wf=['a11ce0de'];a.runs=[];a.role='Temps passé IA';}"
                     "RELAUNCH=[...RELAUNCH,{wf:'a11ce0de-0000-0000-0000-000000000000',name:'Le Bureau · temps passé IA',bureau:'temps_ia',params:''}];"
                     "DATA.crons=[...(DATA.crons||[]),{wf:'a11ce0de-0000',name:'Le Bureau · temps passé IA',schedule:'0 15 * * 4',loc:true}];"
                     "SCENE_DEMO={n:'Le registre',flag:'angela',angela:'angela',s:T-1000,e:T+36e5,hard:performance.now()+1e9,saved:{}};needTeleport=true;"
                     "setTimeout(()=>select('angela'),600);", "#side"),
    # Phyllis (49-phyllis.js) : sa fiche, le modèle ai_time installé, trois tickets terminés à estimer et un déjà fait
    "fiche-phyllis": (1400, 1700, AT(11) + "ACTIONS.ai_time=true;ACTION_BINDS['bureau-aitime']={ticket:'key'};CFG.action_wf={...CFG.action_wf,ai_time:'a17e0001'};"
                      "Object.assign(byKey.phyllis,{wf:['a17e0001'],runs:[],role:'Temps gagné IA',icon:'⏳'});"
                      "{const b=chars.find(c=>c.boss),d=b.team.tickets.filter(t=>t.cat==='done').slice(0,4);d[3]={...d[3],ai_fb:true};b.team={...b.team,tickets:d};"
                      "ACTS={tickets:d.map(t=>({key:t.key})),prs:[]};}ACTIONS.relaunch=true;"
                      "LAUNCHABLE=[{wf:'a17e0001-0000-0000-0000-000000000000',name:'Le Bureau · estimer le temps gagné par l\\'IA',vars:["
                      "{name:'ticket',label:'Clé du ticket',required:true,placeholder:'ABC-123',pattern:'^[A-Z][A-Z0-9]+-[0-9]+$'},"
                      "{name:'prs',label:'PR (si mal trouvées)',placeholder:'owner/depot#12, owner/depot#13'},"
                      "{name:'force',label:'Forcer',options:[{value:'non',label:'Non'},{value:'oui',label:'Oui, reposter'}],default:'non'},"
                      "{name:'gate',label:'Validation',options:[{value:'oui',label:'Oui, je relis'},{value:'non',label:'Non, poster directement'}],default:'oui'}]}];"
                      "needTeleport=true;setTimeout(()=>select('phyllis'),600);", "#side"),
    # cron du Bureau incarné par un agent : son programme à l'heure du bureau et « ↻ Passer maintenant » (55-actions.js)
    "fiche-hank": (1400, 1200, AT(11) + "ACTIONS.relaunch=true;{const a=chars.find(c=>c.key==='angela');a.name=a.baseName='Hank';a.sprite='hank';a.wf=['cafe1111'];a.runs=[];a.role='Failles de sécurité';}"
                   "RELAUNCH=[...RELAUNCH,{wf:'cafe1111-0000-0000-0000-000000000000',name:'Le Bureau · failles de sécurité',bureau:'cve',params:''}];"
                   "DATA.crons=[...(DATA.crons||[]),{wf:'cafe1111-0000-0000-0000-000000000000',name:'Le Bureau · failles de sécurité',schedule:'0 9 * * 1-4',loc:true}];"
                   "COLLAPSED['fiche:programme']=false;setTimeout(()=>select('angela'),600);", "#side"),
    # le marchand de sable, un invité rangé avec les agents (cronGuest) : son passage de 22 h a échoué, aucune gate n'attend
    "fiche-marchand": (1400, 1200, AT(23) + "ACTIONS.relaunch=true;{const W='mem0demo-0000-0000-0000-000000000000',N='Le Bureau · mémoire du soir';CFG.workflows={...CFG.workflows,memoire:W};"
                       "const c=byKey.g_marchand;c.wf=['mem0demo'];c.runs=c.top=[{run:'demo-mem',wf:W,wf_name:N,status:'Failed',steps:[],_s:T-36e5,_e:T-35e5,_ve:T-35e5}];"
                       "RELAUNCH=[...RELAUNCH,{wf:W,name:N,bureau:'memoire',params:''}];DATA.crons=[...(DATA.crons||[]),{wf:W,name:N,schedule:'0 22 * * 1-5',loc:true}];}"
                       "COLLAPSED['fiche:programme']=false;setTimeout(()=>select('g_marchand'),600);", "#side"),
}
# captures qui ne visent aucun personnage de la démo : valables avec n'importe quelle équipe (--team)
TEAM_SHOTS = ["plan", "qui-fait-quoi", "fil", "recap", "kanban", "mep", "calendrier", "fiche-agent", "scene-retro",
              "tv", "tv-agents"]


# galerie des habillages (guide/habillages.md) : chaque plan de layouts/ dans chaque thème de page/src/, la page entière à
# 11h, sans fiche ouverte, l'enseigne d'une équipe de démo au mur ; à mi-taille (Pillow), pour que le dépôt reste léger
GALERIE = os.path.join(OUT, "habillages")


def galerie():
    """[(nom de la capture, chemin du plan, id du thème)] : un plan du dépôt × un thème du dépôt, « <plan>--<thème> »."""
    plans = sorted(f[:-len(".json")] for f in os.listdir(os.path.join(ROOT, "layouts")) if f.endswith(".json"))
    return [(f"{L}--{t}", f"layouts/{L}.json", t) for L in plans for t in assemble.themes()]


def galerie_js(theme):
    return (AT(11).replace("applySkin('darkmode');", f"applySkin({theme!r});") + "CFG.enseigne={text:'DUNDER MIFFLIN'};buildBg();"
            "scrollTo(0,0);")


def half(png):
    """Le PNG à mi-taille (la galerie montre l'allure d'un habillage, pas le détail)."""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGB")
    out = io.BytesIO()
    im.resize((im.width // 2, im.height // 2), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()


def team_js(js):
    """Mise en scène d'une capture pour un pack : le thème de l'équipe (ui.skin de ses réglages) au lieu du Darkmode."""
    return js.replace("applySkin('darkmode');", "applySkin((CFG.ui||{}).skin);")

# aux étages, un clic sur un bureau ou un agent ouvre le panneau de l'étage dans le tiroir : ces captures choisissent la fiche
# par script, sans clic, et ouvrent donc le tiroir elles-mêmes (la sélection de l'étage est gardée)
for _n in ("atelier-fiche", "atelier-discuter", "atelier-discussion", "atelier-panne", "atelier-reprise", "fait-code", "fait-fini", "fait-controles", "fait-retours", "fait-revue", "fait-caserne"):
    SHOTS[_n] = (*SHOTS[_n][:2], SHOTS[_n][2] + "immB.fiche('floor');", *SHOTS[_n][3:])

# pages Kronn à part (templates.SIDE_PAGES) avec leur dataset de démo (data/<dataset>.json, équipe fictive) :
# nom -> (largeur, hauteur, fichier de page/, dataset) ; rognées sur #app
SIDE_SHOTS = {"rejeu-bilan": (1400, 1900, "rejeu-bilan.html", "rejeu_bilan")}


def build_side(fichier, dataset):
    """La page à part dans dist/, son dataset de démo posé comme Kronn le pose (window.KronnPageData)."""
    with open(os.path.join(ROOT, "data", dataset + ".json"), encoding="utf-8") as f:
        data = assemble.tight(f.read())
    with open(os.path.join(ROOT, "page", fichier), encoding="utf-8") as f:
        html = f.read().replace("<script>", f"<script>window.KronnPageData={{datasets:{{{dataset}:{data}}}}};</script>\n<script>", 1)
    path = os.path.join(ROOT, "dist", fichier)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


def build_page(cfg=None, variant=None):
    """Page de démo assemblée dans dist/ (cfg : config d'installation, défaut : l'installation de démonstration ;
    variant : nom de fichier distinct, pour garder plusieurs pages à la fois)."""
    path = os.path.join(ROOT, "dist", "office.html" if not variant else "office-" + os.path.splitext(os.path.basename(variant))[0] + ".html")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(assemble.build(demo=True, cfg=assemble.demo_config() if cfg is None else cfg))
    return path


@contextlib.contextmanager
def chrome(port=PORT):
    """Chrome headless jetable ; renvoie call(méthode, **paramètres) du protocole DevTools."""
    import websocket
    if not free_port(port):
        sys.exit(f"port {port} déjà occupé")
    user_dir = tempfile.mkdtemp(prefix="bureau-shots-")
    args = [CHROME, *CHROME_ARGS, "--headless=new", "--mute-audio", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            f"--remote-debugging-port={port}", f"--user-data-dir={user_dir}", "about:blank"]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        tab = wait_tab(port)
        if not tab:  # démarrage raté (vu une fois sur la CI) : une seconde tentative avant d'abandonner
            proc.kill()
            proc.wait(10)
            proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            tab = wait_tab(port)
        if not tab:
            sys.exit(f"Chrome n'a pas ouvert d'onglet en {TAB_WAIT} s, deux fois ({CHROME})")
        ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
        n = [0]

        def call(method, **params):
            n[0] += 1
            ws.send(json.dumps({"id": n[0], "method": method, "params": params}))
            while True:
                m = json.loads(ws.recv())
                if m.get("id") == n[0]:
                    return m.get("result", m.get("error"))
        yield call
        ws.close()
    finally:
        proc.terminate()
        proc.wait(10)
        shutil.rmtree(user_dir, ignore_errors=True)


def capture(call, page, w, h, js, sel, scale=1):
    """Recharge la page (le HUD, comme on la voit), joue la mise en scène, renvoie le PNG (bytes) de l'élément sel (None = la
    fenêtre), ou un message d'erreur."""
    call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=w < 600)
    call("Page.navigate", url="file://" + page)
    time.sleep(3)
    r = call("Runtime.evaluate", expression=js + WAIT, awaitPromise=True)
    if "exceptionDetails" in r:
        return json.dumps(r["exceptionDetails"])[:300]
    clip = None
    if sel:
        clip = call("Runtime.evaluate", returnByValue=True, expression=(
            f"(()=>{{const e=document.querySelector({sel!r});if(!e)return null;const r=e.getBoundingClientRect();"
            f"return {{x:r.left+scrollX,y:r.top+scrollY,width:r.width,height:r.height,scale:{scale},"
            f"fixed:(()=>{{for(let x=e;x;x=x.parentElement)if(getComputedStyle(x).position==='fixed')return true;return false;}})()}};}})()"))["result"].get("value")
        if not clip or not clip["width"]:
            return f"élément {sel} absent ou vide"
    # au-delà de la fenêtre, Chrome agrandit la vue à toute la page, sans barre de défilement : un élément fixe (une
    # fenêtre du Bureau, ou ce qu'elle contient) s'y recentre de 7 px et sortirait du cadre ; il tient dans la vue, on la garde
    beyond = bool(clip) and not clip.pop("fixed", False)
    shot = call("Page.captureScreenshot", format="png", captureBeyondViewport=beyond, **({"clip": clip} if clip else {}))
    if "data" not in shot:
        return f"capture refusée : {json.dumps(shot)[:200]}"
    return base64.b64decode(shot["data"])


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help="captures à refaire (défaut : toutes, ou TEAM_SHOTS avec --team)")
    ap.add_argument("--team", help="la démo avec ce pack d'équipe (chemin) ou ce profil de teams/")
    ap.add_argument("--out", help="dossier des PNG (défaut : guide/img, ou <pack>/guide/img avec --team)")
    ap.add_argument("--galerie", action="store_true", help="la galerie des habillages : guide/img/habillages/<plan>--<thème>.png")
    a = ap.parse_args(argv)
    if a.galerie:
        os.makedirs(GALERIE, exist_ok=True)
        pages = {}
        with chrome() as call:
            for name, layout, theme in galerie():
                if layout not in pages:
                    pages[layout] = build_page({**assemble.demo_config(), "layout": layout}, layout)
                png = capture(call, pages[layout], 1400, 1000, galerie_js(theme), None)
                if isinstance(png, str):
                    print(f"✗ {name} : {png}")
                    continue
                with open(os.path.join(GALERIE, name + ".png"), "wb") as f:
                    f.write(half(png))
                print(f"✓ {os.path.relpath(os.path.join(GALERIE, name + '.png'))}")
        return
    cfg = team_config(a.team) if a.team else None
    names = a.names or (TEAM_SHOTS if a.team else list(SHOTS) + list(SIDE_SHOTS))
    out = a.out or (os.path.join(assemble.team_dir(cfg), "guide", "img") if a.team else OUT)
    os.makedirs(out, exist_ok=True)
    pages = {None: build_page(cfg, "team") if a.team else build_page()}
    with chrome() as call:
        for name in names:
            if name in SIDE_SHOTS:
                w, h, fichier, dataset = SIDE_SHOTS[name]
                png = capture(call, build_side(fichier, dataset), w, h, "", "#app")
                if isinstance(png, str):
                    print(f"✗ {name} : {png}")
                    continue
                with open(os.path.join(out, name + ".png"), "wb") as f:
                    f.write(png)
                print(f"✓ {os.path.relpath(os.path.join(out, name + '.png'))}")
                continue
            w, h, js, sel, *rest = SHOTS[name]
            scale, layout = (rest + [1, None][len(rest):])[:2]
            if layout not in pages:  # même page de démo, sur un autre plan
                pages[layout] = build_page({**(cfg or assemble.demo_config()), "layout": layout}, layout)
            png = capture(call, pages[layout], w, h, team_js(js) if a.team else js, sel, scale)
            if isinstance(png, str):
                print(f"✗ {name} : {png}")
                continue
            with open(os.path.join(out, name + ".png"), "wb") as f:
                f.write(png)
            print(f"✓ {os.path.relpath(os.path.join(out, name + '.png'))}")


if __name__ == "__main__":
    main(sys.argv[1:])
