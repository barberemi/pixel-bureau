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
  ['warn',/^\s*✏/u,TONE_WORD('Changements|Corriger|Modifier|Faire relire')],
  ['ok',/^\s*✅/u,TONE_WORD('Approuver|Lancer|Relancer|Valider|Mettre en prod|Implémenter|Ouvrir|Envoyer|Accepter')],
];
function toneOf(label){
  const s=String(label||'').replace(/\s+/g,' ').trim();
  if(!s||s.length>60)return ''; // un long texte cliquable (carte, ligne) n'est pas un bouton d'action
  for(const [t,ico,word] of TONES)if(ico.test(s)||word.test(s))return t;
  return '';
}
// pas des actions : titres repliables, liens d'action, lignes de L'immeuble, ⏪ du fil, filtres, cartes et personnes
const TONE_SKIP='h2 button,.grp-b,.lk-btn,.im-fl,.rv,.who,.wc,.in-chip,.feedtypes button,.seg button,.sidefold-btn,.back';
function toneButton(b){
  if(b.dataset.tone&&!b.dataset.toneAuto)return; // posé à la main
  if(b.matches&&b.matches(TONE_SKIP)){if(b.dataset.toneAuto){delete b.dataset.tone;delete b.dataset.toneAuto;}return;}
  const t=toneOf(b.textContent);
  if(t){if(b.dataset.tone!==t){b.dataset.tone=t;b.dataset.toneAuto='1';}}
  else if(b.dataset.toneAuto){delete b.dataset.tone;delete b.dataset.toneAuto;}
}
function toneAll(root){
  if(!root||!root.querySelectorAll)return;
  if(root.tagName==='BUTTON')toneButton(root);
  for(const b of root.querySelectorAll('button'))toneButton(b);
}
// au démarrage puis à chaque ajout ou changement de libellé (MutationObserver : un panneau redessiné, un bouton renommé)
function toneWatch(){
  if(typeof MutationObserver==='undefined'||typeof document==='undefined'||!document.body)return;
  toneAll(document.body);
  new MutationObserver(ms=>{
    for(const m of ms){
      const t=m.target, host=t&&(t.nodeType===1?t:t.parentElement), b=host&&host.closest&&host.closest('button');
      if(b)toneButton(b);
      for(const n of m.addedNodes||[])if(n.nodeType===1)toneAll(n);
    }
  }).observe(document.body,{childList:true,subtree:true,characterData:true});
}
if(typeof document!=='undefined'&&document.addEventListener){
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',toneWatch);else toneWatch();
}
