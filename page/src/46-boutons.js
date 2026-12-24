// ---------- le sens des boutons : vert oui, jaune modifier, rouge refuser (style A, 2026-12) ----------
// Les boutons naissent à des dizaines d'endroits (fiches, fenêtres, gates, Kanban…) : leur couleur se lit sur leur libellé,
// en un seul endroit. data-tone ("ok", "warn", "err") que pixel.css peint en --b-ok, --b-warn, --b-err ; un data-tone posé
// à la main (sans data-tone-auto) l'emporte. Les autres boutons restent neutres (naviguer, filtrer, Annuler), l'onglet ou
// le mode choisi reste à la couleur de la marque (.on). Le rouge passe en premier : « Arrêter le lancement » est un arrêt.
// Un mot se lit seul (pas « Lancement », pas « Stopper ») : précédé d'un début, d'une espace ou d'un signe, suivi d'autre
// chose qu'une lettre. Seuls ✅ ⛔ ✏️ comptent en tête : 🛠 et 🚀 sont aussi des icônes d'étage et d'agent (3e, Ryan, MEP).
const TONE_WORD=w=>new RegExp('(?:^|[\\s(«"\'’:·])(?:'+w+')(?![\\p{L}\\p{N}])','iu');
const TONES=[
  ['err',/^\s*⛔/u,TONE_WORD('Rejeter|Refuser|Arrêter|Supprimer|Stop')],
  ['warn',/^\s*✏/u,TONE_WORD('Changements|Corriger|Modifier|Faire relire|Remettre à jour')],
  ['ok',/^\s*✅/u,TONE_WORD('Approuver|Lancer|Relancer|Valider|Mettre en prod|Implémenter|Ouvrir|Envoyer|Accepter')],
];
function toneOf(label){
  const s=String(label||'').replace(/\s+/g,' ').trim();
  if(!s||s.length>60)return ''; // un long texte cliquable (carte, ligne) n'est pas un bouton d'action
  for(const [t,ico,word] of TONES)if(ico.test(s)||word.test(s))return t;
  return '';
}
// pas des actions : titres repliables, liens d'action, lignes de L'immeuble, ⏪ du fil, filtres, cartes et personnes
const TONE_SKIP='h2 button,.dep-t,.grp-b,.lk-btn,.im-fl,.rv,.who,.wc,.in-chip,.feedtypes button,.seg button,.sidefold-btn,.back';
function toneButton(b){
  if(b.dataset.tone&&!b.dataset.toneAuto)return; // posé à la main
  if(b.matches&&b.matches(TONE_SKIP)){if(b.dataset.toneAuto){delete b.dataset.tone;delete b.dataset.toneAuto;}return;}
  // libellé dont pxButton a retiré les émojis : le sens se lit encore sur l'icône d'origine (✅ ⛔ ✏️), tant que le texte
  // n'a pas été réécrit depuis
  const ico=b.dataset.pxIco&&b.textContent===b.dataset.pxText?b.dataset.pxIco+' ':'';
  const t=toneOf(ico+b.textContent);
  if(t){if(b.dataset.tone!==t){b.dataset.tone=t;b.dataset.toneAuto='1';}}
  else if(b.dataset.toneAuto){delete b.dataset.tone;delete b.dataset.toneAuto;}
}
// boutons de l'appli de poche (2026-12) : un bouton d'action au libellé court (data-px) prend Silkscreen en majuscules
// (pixel.css), sans émoji ni pictogramme (☀ 🛠 ⚙ ✍ compris) ; un bouton fait d'une seule icône (×, ⏪) la garde. Les flèches
// et signes de sens restent (PX_KEEP : ← ↗ ↩ ▶ ; ▸ ✓ ⟩ ne sont pas des pictogrammes). Cartes, lignes, personnes et titres
// repliables gardent leur texte normal.
const PX_SKIP='h2 button,.dep-t,.grp-b,.lk-btn,.im-fl,.rv,.who,.wc,.mt-a,.mv button,.po-c,.po-card'; // .mv : ◀ / ▶ du ticket, style fixe (styles.css)
const PX_MAX=26;
const EMOJI=/(?:\p{Extended_Pictographic}|\p{Emoji_Presentation}|\p{Regional_Indicator})\p{Emoji_Modifier}?\uFE0F?(?:\u200D(?:\p{Extended_Pictographic}|\p{Emoji_Presentation})\p{Emoji_Modifier}?\uFE0F?)*/gu;
const PX_KEEP=new Set([...'↔↕↖↗↘↙↩↪▶◀']);
const pxStrip=s=>String(s||'').replace(EMOJI,m=>PX_KEEP.has(m)?m:'');
function pxLabel(s){return pxStrip(s).replace(/\s+/g,' ').trim();}
function pxButton(b){
  if(b.matches&&b.matches(PX_SKIP)){delete b.dataset.px;return;}
  if(b.querySelector&&b.querySelector('div,p,br,img,canvas')){delete b.dataset.px;return;}
  const lab=pxLabel(b.textContent);
  if(!lab||lab.length>PX_MAX){delete b.dataset.px;return;}
  if(!b.dataset.px)b.dataset.px='1';
  // émojis retirés des nœuds de texte (le libellé peut mêler texte et <span class="cnt">)
  const w=document.createTreeWalker(b,4);let n,first=true,ico='';
  while((n=w.nextNode())){
    if(!ico){const m=(n.nodeValue.match(EMOJI)||[]).find(x=>!PX_KEEP.has(x));if(m)ico=m;}
    let v=pxStrip(n.nodeValue);
    if(first&&v.trim())v=v.replace(/^\s+/,'');
    if(v.trim())first=false;
    if(v!==n.nodeValue)n.nodeValue=v;
  }
  if(ico){b.dataset.pxIco=ico;b.dataset.pxText=b.textContent;}
}
function toneAll(root){
  if(!root||!root.querySelectorAll)return;
  if(root.tagName==='BUTTON'){toneButton(root);pxButton(root);}
  for(const b of root.querySelectorAll('button')){toneButton(b);pxButton(b);}
}
// au démarrage puis à chaque ajout ou changement de libellé (MutationObserver : un panneau redessiné, un bouton renommé)
function toneWatch(){
  if(typeof MutationObserver==='undefined'||typeof document==='undefined'||!document.body)return;
  toneAll(document.body);
  new MutationObserver(ms=>{
    for(const m of ms){
      const t=m.target, host=t&&(t.nodeType===1?t:t.parentElement), b=host&&host.closest&&host.closest('button');
      if(b){toneButton(b);pxButton(b);}
      for(const n of m.addedNodes||[])if(n.nodeType===1)toneAll(n);
    }
  }).observe(document.body,{childList:true,subtree:true,characterData:true});
}
if(typeof document!=='undefined'&&document.addEventListener){
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',toneWatch);else toneWatch();
}
