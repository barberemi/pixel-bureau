// ---------- icônes pixel du plan (audit UX 8.2) ----------
// Les emojis du système changent d'un OS à l'autre (Apple, Noto, Segoe) et jurent avec le pixel art : dans les toiles, chaque
// emoji de PIX_ICONS est dessiné en icône de 12 × 12 (1 px d'icône = 1 px de toile ; ×2 à partir d'une police de 24 px, ×½ sous 9 px).
// fillText et measureText de CanvasRenderingContext2D sont enveloppés une fois : une chaîne sans ces emojis passe telle quelle ;
// avec, l'icône prend la place de l'emoji, centrée dans sa largeur d'origine (la mise en page ne bouge pas). emo() (46-themes.js)
// en profite aussi. Le texte de la page (HTML) les reçoit aussi, en <img> (pixHtml, plus bas). ✓ ✗ et les flèches restent du texte : la police les rend nettement.
const PIX_PAL={"k":"#1c1f26","w":"#f4efe4","W":"#ffffff","g":"#a7adb8","G":"#5f6672","r":ST_VIF.err,"R":ST_FONCE.err,"y":"#f2c94c","o":ST_VIF.warn,"O":"#a8701a","b":ST_VIF.info,"B":"#2f4f9a","n":ST_VIF.ok,"N":ST_FONCE.ok,"t":"#d6a868","T":"#8a5a30","s":"#f2c9a0","S":"#c98f62","c":"#8fdcf0","p":"#f2a0b4","P":"#c86a86","q":"#ffd6e0"};
const PIX_ICONS={
  '✋':[ // t'attend, ta décision : quatre doigts fins de hauteurs différentes et un pouce écarté (plus de moufle)
    '......k.....','....kkskk...','...kskskskk.','...ksksksksk','...ksksksksk','.kkksksksksk','ksskssssssSk','.kssssssssSk','..ksssssssSk','..ksssssssSk','...kssssSSk.','....kkkkkk..'],
  '⏱':[ // relevé, durée
    '....kkkk....','.....kk.....','...kkkkkk.k.','..kwwwwwwkk.','.kwwwkwwwwk.','.kwwwkwwwwk.','.kwwwkkwwwk.','.kwwwwwwwwk.','.kwwwwwwwwk.','..kwwwwwwk..','...kkkkkk...','............'],
  '🧯':[ // poste en panne
    '....kkk.....','...kGGGkkk..','....kGk..k..','...kRRRk..k.','..kRrrrRk.k.','..krrwrrk.k.','..krrwrrkk..','..krrrrrk...','..krrrrrk...','..krrrrrk...','..kRRRRRk...','...kkkkk....'],
  '📦':[ // carton, entrepôt
    '............','..kkkkkkkk..','.ktttyyttTk.','kttttyytttTk','kkkkkkkkkkkk','ktttTyytttTk','ktttTyytttTk','ktttTyytttTk','ktttTwwttTTk','ktttTwwtTTTk','kTTTTTTTTTTk','.kkkkkkkkkk.'],
  '📤':[ // sortie, postées
    '.....kk.....','....knnk....','...knnnnk...','..kkknnkkk..','....knnk....','....knnk....','kkk.kkkk.kkk','kgk......kgk','kgkkkkkkkkgk','kgggggggggGk','kGGGGGGGGGGk','.kkkkkkkkkk.'],
  '📥':[ // appel à prendre
    '....knnk....','....knnk....','....knnk....','..kkknnkkk..','...knnnnk...','....knnk....','kkk..kk..kkk','kgk......kgk','kgkkkkkkkkgk','kgggggggggGk','kGGGGGGGGGGk','.kkkkkkkkkk.'],
  '🔒':[ // sécurité
    '....kkkk....','...kggggk...','..kgk..kgk..','..kgk..kgk..','..kgk..kgk..','.kkkkkkkkkk.','.kyyyyyyyOk.','.kyyykkyyOk.','.kyyykkyyOk.','.kyyyykyyOk.','.kOOOOOOOOk.','..kkkkkkkk..'],
  '🧪':[ // tests
    '...kkkkkk...','....kwwk....','....kwwk....','....kwwk....','....kwwk....','...kwwwwk...','...knnnnk...','..knnwnnnk..','..knnnnnnk..','..knNnnnNk..','...kNNNNk...','....kkkk....'],
  '👀':[ // relecture
    '............','.kkkk..kkkk.','kwwwwkkwwwwk','kwwwwkkwwwwk','kwbWbkkwbWbk','kwbkkkkwbkkk','kwbkkkkwbkkk','kwbbbkkwbbbk','kwwwwkkwwwwk','.kkkk..kkkk.','............','............'],
  '💬':[ // réponse, commentaire
    '............','..kkkkkkkk..','.kwwwwwwwwk.','kwwwwwwwwwwk','kwkkwkkwkkwk','kwwwwwwwwwwk','kwwwwwwwwwwk','.kwwwwwwwwk.','..kkwkkkkk..','...kwk......','...kk.......','............'],
  '📋':[ // plan, interventions
    '....kkkk....','.kkkkggkkkk.','.kTTkkkkTTk.','.kTwwwwwwTk.','.kTwkkkkwTk.','.kTwwwwwwTk.','.kTwkkkwwTk.','.kTwwwwwwTk.','.kTwkkkkwTk.','.kTwwwwwwTk.','.kTTTTTTTTk.','.kkkkkkkkkk.'],
  '✏':[ // fichiers modifiés
    '........kk..','.......krRk.','......kgkRk.','.....kykgk..','....kyyyk...','...kyyOk....','..kyyOk.....','.kyyOk......','.ktOk.......','.ktkk.......','.kk.........','............'],
  '⚡':[ // perf
    '......kkkk..','.....kyyyk..','....kyyyk...','...kyyyk....','..kyyyykkk..','.kyyyyyyyk..','.kkkkyyyk...','....kyyk....','...kyyk.....','...kyk......','..kyk.......','..kk........'],
  '🎯':[ // besoin
    '...kkkkkk...','..krrrrrrk..','.krrwwwwrrk.','krrwrrrrwrrk','krwrrwwrrwrk','krwrwkkwrwrk','krwrwkkwrwrk','krwrrwwrrwrk','krrwrrrrwrrk','.krrwwwwrrk.','..krrrrrrk..','...kkkkkk...'],
  '📏':[ // règles
    '............','............','............','kkkkkkkkkkkk','kyyyyyyyyyyk','kykykykykyOk','kykyyykyyyOk','kyyyyyyyyyOk','kOOOOOOOOOOk','kkkkkkkkkkkk','............','............'],
  '🔍':[ // lecture, loupe
    '..kkkkk.....','.kcccwwk....','kccccwcck...','kcccccccck..','kcccccccck..','kcccccccck..','.kcccccck...','..kkkkkkGk..','.......kGGk.','........kGGk','.........kGk','..........k.'],
  '🔎':[ // enquête
    '..kkkkk.....','.kcccwwk....','kccccwcck...','kcccccccck..','kcccccccck..','kcccccccck..','.kcccccck...','..kkkkkkGk..','.......kGGk.','........kGGk','.........kGk','..........k.'],
  '🛠':[ // correction
    'kkkk.....kk.','kGgGk...kgGk','kkgkk..kgk..','..kTk.kgk...','...kTkgk....','....kTk.....','...kgkTk....','..kgk.kTk...','.kgGk..kTk..','kgGk....kTk.','kGk......kk.','.k..........'],
  '🗂':[ // Kanban des fils
    '............','.kkk.kkk.kkk','.kbk.kok.knk','kkkkkkkkkkkk','kooooooooOOk','kowwwwwwwwOk','kowkkkkkkwOk','kowwwwwwwwOk','kowkkkkwwwOk','kowwwwwwwwOk','kOOOOOOOOOOk','kkkkkkkkkkkk'],
  '📚':[ // dépôts, docs
    '............','.kkk........','.krk.kkk....','.krk.kbkkkk.','.kRkkkbknnk.','.krkokbknnk.','.kRkokbkNnk.','.krkokBknnk.','.krkOkbknNk.','.kRkokbknnk.','kkkkkkkkkkkk','kTTTTTTTTTTk'],
  '✍':[ // rédaction
    '..........Rr','.........Oyk','kkkkkkkkOyk.','kwwwwwwOyk..','kwggggOyk...','kwwwwkykk...','kwgggggwk...','kwwwwtkwk...','kwwbwkwwk...','kwbwbwwwk...','kwwwwwwwk...','kkkkkkkkk...'],
  '🎫':[ // ticket Jira
    '............','............','kkkkkkkkkkkk','kooooowoooOk','.koooowoooOk','..kooowoOOk.','..kooowoOOk.','.koooowoooOk','kooooowoooOk','kkkkkkkkkkkk','............','............'],
  '📌':[ // intention épinglée
    '....kkkk....','...krrwrk...','...krrrRk...','....krRk....','...krrrRk...','..krrrrrRk..','..kkkkkkkk..','.....kk.....','.....kg.....','.....kg.....','.....k......','............'],
  '🗺':[ // contexte : bordée des deux côtés (sans trait à droite, elle paraissait coupée)
    '............','kkkkk...kkkk','knnnkkkkknnk','knnnktttkrnk','knnnknntrWrk','knnnknntwrnk','knnnknwtkRnk','knnwkwntknnk','knwnktttknnk','knnnktttknnk','kkkkktttkkkk','....kkkkk...'],
  '🤖':[ // remplaçant
    '.....kk.....','.....rk.....','.....kk.....','.kkkkkkkkkk.','kggggggggggk','kgkkkggkkkgk','kgkcckkcckgk','kgkkkggkkkgk','kggggggggggk','kgggkkkkgggk','kGGGGGGGGGGk','.kkkkkkkkkk.'],
  '🧐':[ // critique
    '.kkkkkkkkkk.','.kwwwwwwwwk.','.kwggggggwk.','.kwwwwwwwwk.','.kwrrrrggwk.','.kwwwwwwwwk.','.kwggggggwk.','.kwwwwwrwrk.','.kwgggggrwk.','.kwrwwwrwrk.','.krwwwwwwwk.','.kkkkkkkkkk.'],
  '🪑':[ // salle d'attente
    '..kkkkkkk...','..ktttttk...','..kTkkkTk...','..ktttttk...','..kTkkkTk...','..ktttttk...','..kkkkkkkkk.','..kttttttTk.','..kkkkkkkkk.','..kTk...kTk.','..kTk...kTk.','..kkk...kkk.'],
  '🚨':[ // alerte, incident
    '.k...kk...k.','..k......k..','....kkkk....','...krwrrk...','..krwrrrRk..','..krwrrrRk..','..krrrrrRk..','..krrrrrRk..','.kkkkkkkkkk.','.kgggggggGk.','.kkkkkkkkkk.','............'],
  '🌙':[ // la garde dort
    '....kkkk....','..kkyyyk....','.kyyyyk.....','.kyyyk......','kyyyyk......','kyyyyk......','kyyyyk......','kyyyyyk.....','.kyyyyykkkk.','.kOyyyyyyyk.','..kkOOOOkk..','....kkkk....'],
  '📟':[ // bipeur, appel
    '............','.kkkkkkkkkk.','kGGGGGGGGGGk','kGkkkkkkkkGk','kGknnNnnnkGk','kGknNnnNnkGk','kGkkkkkkkkGk','kGGGGGGGGGGk','kGgGgGrGgGGk','kGGGGGGGGGGk','.kkkkkkkkkk.','............'],
  '📣':[ // annonce
    '.........kk.','.......kkrk.','.....kkrrrk.','.kkkkrrrrrk.','kwwkrrrrrrk.','kwwkrrrrrrk.','kwwkrrrrrrk.','.kkkkRrrrrk.','...kTkkRrrk.','...kTk.kkRk.','...kkk...kk.','............'],
  '🏷':[ // étiquette
    '............','.kkkkkk.....','.kttttTk....','.ktkktttk...','.ktkktttTk..','.kttttttttk.','.kttttttttTk','..kTtttttTk.','...kTtttTk..','....kTtTk...','.....kTk....','......k.....'],
  '🧩':[ // cause
    '............','...kkk......','..kbbbk.....','kkkbbbkkkk..','kbbbbbbbbk..','kbbbbbbbbkk.','kbbbbbbbbbbk','kbbbbbbbbbbk','kbbbbbbbbkk.','kbbbbbbbbk..','kBBBBBBBBk..','kkkkkkkkkk..'],
  '✉':[ // courrier
    '............','............','kkkkkkkkkkkk','kwkwwwwwwkwk','kwwkwwwwkwwk','kwwwkwwkwwwk','kwwwwkkwwwwk','kwwwwwwwwwwk','kwwwwwwwwwwk','kkkkkkkkkkkk','............','............'],
  '🔧':[ // en cours (Kanban)
    '.......kkk..','......kgk.k.','......kgkkgk','......kgggGk','.....kgggGk.','....kgGkkk..','...kgGk.....','..kgGk......','.kgGk.......','kgGk........','kGk.........','.k..........'],
  '📗':[ // fait (Kanban)
    '............','.kkkkkkkkk..','knnnnnnnnNk.','knwwwwwwnNk.','knnnnnnnnNk.','knnnnnnnnNk.','knnnnnnnnNk.','knnnnnnnnNk.','knnnnnnnnNk.','kNNNNNNNNNk.','kwwwwwwwwwk.','.kkkkkkkkk..'],
  '🧠':[ // la mémoire du soir : leçons à valider (49-marchand.js)
    '............','..kkkk.kkk..','.kqppkkppqk.','kqpPppkpPppk','kpPpPpkpPpPk','kppPppkppPpk','kpPpPpkpPppk','.kppPpkpPpk.','..kkppkppkk.','....kkkkk...','......kPk...','......kk....'],
  '🧻':[ // toilettes
    '............','...kkkkkk...','..kwwwwwwk..','.kwwkkwwwwk.','.kwkggkwwwk.','.kwkggkwwwk.','.kwwkkwwwwk.','.kwwwwwwwwk.','.kwwwwwwwwk.','.kwwwwwwwwwk','..kkkkkkkkkk','............'],
  // tour UI de décembre (lot A) : les émojis les plus fréquents du panneau et du fil, aussi dessinés dans le texte (pixHtml)
  '🦆':[ // canard (jeu du canard, mascotte)
    '............','....kkk.....','...kyyyk....','..kyykyk....','..kyyyyykk..','...kyyykook.','....kyykkk..','.kkkyyyyk...','kyyyyyyyyk..','kyyyyyyyyyk.','.kyyyyyyyk..','..kkkkkkk...'],
  '✅':[ // fait, validé
    'kkkkkkkkkkkk','knnnnnnnnnnk','knnnnnnnnWnk','knnnnnnnWWnk','knnnnnnWWnnk','knWnnnWWnnnk','knWWnWWnnnnk','knnWWWnnnnnk','knnnWnnnnnnk','knnnnnnnnnnk','kNNNNNNNNNNk','kkkkkkkkkkkk'],
  '🚀':[ // mise en prod
    '.....kk.....','....kwwk....','...kwwwwk...','...kwbbwk...','...kwbbwk...','...kwwwwk...','..kkwwwwkk..','.krkwwwwkrk.','.krkkkkkkrk.','.kk.koOk.kk.','....kook....','.....kk.....'],
  '⏳':[ // en attente, durée
    '.kkkkkkkkkk.','.kTTTTTTTTk.','..kwyyyywk..','..kwyyyywk..','...kwyywk...','....kwyk....','....kwyk....','...kwwywk...','..kwwyywwk..','..kwyyyyyk..','.kTTTTTTTTk.','.kkkkkkkkkk.'],
  '🚒':[ // caserne Support (-1)
    '............','............','..gggggg....','.kkkkkkkkk..','.krrrrrrkcck','.krrrrrrkcck','.krWWrrrrrrk','.kRRRRRRRRRk','.kkkkkkkkkkk','..kGGk..kGGk','..kGGk..kGGk','...kk....kk.'],
  '☕':[ // pause
    '............','...g..g.....','...g..g.....','....g..g....','............','.kkkkkkkk...','.kwwwwwwkkk.','.kTTTTTTk.k.','.kTTTTTTkkk.','.kTTTTTTk...','..kkkkkk....','.kkkkkkkkk..'],
  '🧹':[ // ménage, nettoyage : un balai, manche en bois, lien rouge, paille en éventail
    '.........kk.','........kTTk','.......kTTk.','......kTTk..','.....kTTk...','....kTTk....','...kkkkk....','..krrrrrk...','.kyOyOyOyk..','.kyOyOyOyk..','kyOyOyOyOyk.','kkkkkkkkkkk.'],
  '⚙':[ // réglages, agents
    '....kkkk....','.kk.kggk.kk.','.kgkggggkgk.','..kggkkggk..','kkggk..kggkk','kgggk..kgggk','kgggk..kgggk','kkggk..kggkk','..kggkkggk..','.kgkggggkgk.','.kk.kggk.kk.','....kkkk....'],
  '⚠':[ // attention
    '.....kk.....','....kyyk....','....kyyk....','...kyyyyk...','...kykkyk...','..kyykkyyk..','..kyykkyyk..','.kyyyyyyyyk.','.kyyykkyyyk.','kyyyyyyyyyyk','kyyyyyyyyyyk','kkkkkkkkkkkk'],
  '🎉':[ // fête, réussite
    '.r....b..y..','....y.....r.','.b.....kk...','......kpk.n.','..y..kppk...','....kpppk.b.','...kppqpk...','..kppqppk.r.','.kpqpppk....','kpppppk..y..','kppppk......','kkkkk.......'],
  '⛔':[ // refusé, arrêt
    '...kkkkkk...','..krrrrrrk..','.krrrrrrrrk.','krrrrrrrrrrk','krrrrrrrrrrk','krWWWWWWWWrk','krWWWWWWWWrk','krrrrrrrrrrk','krrrrrrrrrrk','.krrrrrrrrk.','..krrrrrrk..','...kkkkkk...'],
  '🔥':[ // incident, chaud
    '.....k......','....kok.....','...kook..k..','...koook.kk.','..koooookok.','..kooyyoook.','.kooyyyyook.','.koyyWWyyok.','.koyWWWWyok.','.koyWWWWyok.','..koyyyyok..','...kkkkkk...'],
  '☀':[ // récap du matin, beau temps
    '.....yy.....','.y...yy...y.','..y......y..','....kkkk....','...kyyyyk...','yy.kyyyyk.yy','yy.kyyyyk.yy','...kyyyyk...','....kkkk....','..y......y..','.y...yy...y.','.....yy.....'],
  '📝':[ // notes, rédaction
    '.kkkkkkkk...','.kwwwwwwk.k.','.kwggggwkkyk','.kwwwwwkkyk.','.kwggggkyk..','.kwwwwkyk...','.kwggkTk....','.kwwwwwwk...','.kwggggwk...','.kwwwwwwk...','.kkkkkkkk...','............'],
  '🏆':[ // trophée, meilleur
    '..kkkkkkkk..','kkkyyyyyykkk','k.kyWyyyyk.k','k.kyyyyyyk.k','.kkyyyyyykk.','...kyyyyk...','....kyyk....','.....kk.....','....kyyk....','...kOOOOk...','..kOOOOOOk..','..kkkkkkkk..'],
  '🏭':[ // implémentation (1er)
    '.kk.........','.kGk........','.kGk........','.kGk..k...k.','.kGk.kgk.kgk','.kGkkggkkggk','kggggggggggk','kgcckgcckggk','kgcckgcckggk','kggggggggTTk','kggggggggTTk','kkkkkkkkkkkk'],
  '🏁':[ // fini, arrivée
    '.T..........','.kWWkkWWkk..','.kWWkkWWkk..','.kkkWWkkWW..','.kkkWWkkWW..','.kWWkkWWkk..','.kWWkkWWkk..','.T..........','.T..........','.T..........','.T..........','TTT.........'],
  '📊':[ // chiffres, bilan
    '............','........kkk.','........kbk.','....kkk.kbk.','....knk.kbk.','....knk.kbk.','kkk.knk.kbk.','kok.knk.kbk.','kok.knk.kbk.','kok.knk.kbk.','kkkkkkkkkkkk','............'],
  '🎓':[ // apprenti
    '............','............','.....kk.....','...kkGGkk...','.kkGGGGGGkk.','kGGGGGGGGGGk','.kkGGGGGGkky','..kGkkkkGk.y','..kGGGGGGk.y','...kkkkkk..y','...........y','............'],
  '⏰':[ // programmé, réveil
    '.kk......kk.','kyyk....kyyk','kyykkkkkkyyk','.kkwwwwwwkk.','.kwwwkwwwwk.','kwwwwkwwwwwk','kwwwwkkkwwwk','kwwwwwwwwwwk','.kwwwwwwwwk.','.kkwwwwwwkk.','..kkkkkkkk..','.kk......kk.'],
  '📮':[ // courrier, règles du tri
    '..kkkkkkkk..','.krrrrrrrrk.','.krrrrrrrrk.','.krkkkkkkrk.','.krrrrrrrrk.','.krrrWWrrrk.','.krrrrrrrrk.','.krrrrrrrrk.','.kRRRRRRRRk.','..kkkkkkkk..','....kGGk....','...kkkkkk...'],
  '🏠':[ // perso, maison
    '.....kk.....','....krrk....','...krrrrk...','..krrrrrrk..','.krrrrrrrrk.','kkkkkkkkkkkk','.kwwwwwwwwk.','.kwccwwTTwk.','.kwccwwTTwk.','.kwwwwwTTwk.','.kwwwwwTTwk.','.kkkkkkkkkk.'],
  '📅':[ // calendrier
    '..k....k....','.kkkkkkkkkk.','.krrrrrrrrk.','.kkkkkkkkkk.','.kwwwwwwwwk.','.kwgwgwgwgk.','.kwwwwwwwwk.','.kwgwgwgwgk.','.kwwwwwwwwk.','.kwgwgwgwgk.','.kwwwwwwwwk.','.kkkkkkkkkk.'],
};
PIX_ICONS['🗓']=PIX_ICONS['📅']; // même calendrier
const PIX_IMG={};
function pixIcon(k){
  if(PIX_IMG[k])return PIX_IMG[k];
  const c=document.createElement('canvas');c.width=c.height=12;const g=c.getContext('2d');
  PIX_ICONS[k].forEach((r,y)=>{for(let x=0;x<12;x++)if(r[x]!=='.'){g.fillStyle=PIX_PAL[r[x]];g.fillRect(x,y,1,1);}});
  return PIX_IMG[k]=c;
}
const PIX_RX=new RegExp('('+Object.keys(PIX_ICONS).join('|')+')️?','gu');
const pixHas=s=>{PIX_RX.lastIndex=0;return PIX_RX.test(s);};
// la chaîne en morceaux : du texte, ou {ic, src} (l'emoji d'origine, pour garder sa largeur)
function pixParts(s){const out=[];let last=0;PIX_RX.lastIndex=0;
  for(const m of s.matchAll(PIX_RX)){if(m.index>last)out.push(s.slice(last,m.index));out.push({ic:m[1],src:m[0]});last=m.index+m[0].length;}
  if(last<s.length)out.push(s.slice(last));return out;}
const pixFont=g=>{const m=/(\d+(?:\.\d+)?)px/.exec(g.font);return m?+m[1]:12;};
const pixSize=px=>px<9?6:px>=24?24:12;
// ---------- les mêmes icônes dans le texte de la page (lot A du tour UI, 2026-12) ----------
// Le panneau, « Qui fait quoi », le fil et les cartes du haut écrivent leurs émojis en texte : chaque émoji de PIX_ICONS y
// devient une <img class="pxi"> (pixel.css : à la taille du texte, nette), alt = l'émoji (copier-coller et lecteurs d'écran).
// Les émojis sans icône restent des émojis. Pas dans l'écran mural (#tv*), les champs, les toiles, ni les boutons d'action
// (data-px, 46-boutons.js : sans émoji). Au démarrage puis à chaque ajout ou changement de texte.
const PIX_URL={};
function pixUrl(k){return PIX_URL[k]||(PIX_URL[k]=pixIcon(k).toDataURL());}
const PIX_HTML_SKIP='script,style,textarea,input,select,canvas,svg,code,pre,[contenteditable],button[data-px],[id^="tv"]';
function pixHtml(root){
  if(!root||typeof document==='undefined'||!document.createTreeWalker)return;
  const nodes=[];
  if(root.nodeType===3)nodes.push(root);
  else if(root.nodeType===1){const w=document.createTreeWalker(root,4);let n;while((n=w.nextNode()))nodes.push(n);}
  for(const n of nodes){
    const el=n.parentElement;
    if(!el||!pixHas(n.nodeValue)||(el.closest&&el.closest(PIX_HTML_SKIP)))continue;
    const f=document.createDocumentFragment();
    for(const p of pixParts(n.nodeValue)){
      if(typeof p==='string'){f.appendChild(document.createTextNode(p));continue;}
      const i=document.createElement('img');i.className='pxi';i.src=pixUrl(p.ic);i.alt=p.src;i.draggable=false;f.appendChild(i);
    }
    n.parentNode.replaceChild(f,n);
  }
}
function pixHtmlWatch(){
  if(typeof MutationObserver==='undefined'||!document.body)return;
  pixHtml(document.body);
  new MutationObserver(ms=>{for(const m of ms){
    if(m.type==='characterData')pixHtml(m.target);
    for(const n of m.addedNodes||[])pixHtml(n);
  }}).observe(document.body,{childList:true,subtree:true,characterData:true});
}
if(typeof document!=='undefined'&&document.addEventListener&&typeof CanvasRenderingContext2D!=='undefined'){
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',pixHtmlWatch);else pixHtmlWatch();
}
(()=>{
  if(typeof CanvasRenderingContext2D==='undefined')return; // tests sans navigateur
  const P=CanvasRenderingContext2D.prototype, ft=P.fillText, mt=P.measureText;
  const width=(g,ps)=>ps.reduce((w,p)=>w+(typeof p==='string'?mt.call(g,p).width:Math.max(mt.call(g,p.src).width,pixSize(pixFont(g)))),0);
  P.measureText=function(t){const s=String(t);if(!pixHas(s))return mt.call(this,t);
    const m=mt.call(this,s), w=width(this,pixParts(s));
    return {width:w,actualBoundingBoxLeft:0,actualBoundingBoxRight:w,actualBoundingBoxAscent:m.actualBoundingBoxAscent,actualBoundingBoxDescent:m.actualBoundingBoxDescent,
      fontBoundingBoxAscent:m.fontBoundingBoxAscent,fontBoundingBoxDescent:m.fontBoundingBoxDescent};};
  P.fillText=function(t,x,y,mw){const s=String(t);if(!pixHas(s))return ft.call(this,t,x,y,mw);
    const ps=pixParts(s), w=width(this,ps), al=this.textAlign, bl=this.textBaseline, px=pixFont(this), d=pixSize(px);
    let cx=al==='center'?x-w/2:al==='right'||al==='end'?x-w:x;
    // milieu de la ligne de texte, selon la ligne de base
    const cy=bl==='middle'?y:bl==='top'||bl==='hanging'?y+px*.5:bl==='bottom'||bl==='ideographic'?y-px*.5:y-px*.36;
    const sm=this.imageSmoothingEnabled;this.textAlign='left';this.imageSmoothingEnabled=false;
    for(const p of ps){
      if(typeof p==='string'){ft.call(this,p,cx,y);cx+=mt.call(this,p).width;continue;}
      const aw=Math.max(mt.call(this,p.src).width,d);this.drawImage(pixIcon(p.ic),Math.round(cx+(aw-d)/2),Math.round(cy-d/2),d,d);cx+=aw;}
    this.textAlign=al;this.imageSmoothingEnabled=sm;};
})();
