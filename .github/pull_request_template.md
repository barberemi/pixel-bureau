<!-- Titre au format des commits : type(portée): sujet, en français (feat, fix, perf, docs, style, chore…) -->

## 🎯 Quoi et pourquoi
<!-- Le problème ou le besoin, en deux ou trois phrases. -->

## 🔧 Changements
-

## 🧪 Tests
- [ ] `sh tools/test.sh --chrome` vert (aucun `console.error`)
- [ ] Un test ajouté ou adapté pour ce changement

## 📸 Captures
<!-- Si c'est visible : avant / après (même vue, même thème Darkmode, même heure de la démo). Les captures du guide et les références visuelles changées sont posées seules en commentaire par la CI. Contrôlé par le workflow « Captures » : page/src, sprites, layouts, arcade ou captures changés => une image ici ou des captures changées ; sinon « rien de visible ». -->

## ✅ Avant de merger
- [ ] Guide (`guide/fonctionnalites/`), ligne de `guide/README.md` et captures (`tools/shots.py`) dans la même PR si c'est visible
- [ ] Un événement nouveau : sa scène dans la galerie de l'étage (« ▶ voir ») et sa loupe ; un objet ou un état nouveau : sa ligne dans la légende « Comment lire le plan » ; ce qui arrive : une ligne du fil
- [ ] Affichage changé exprès : label « références visuelles » posé (la CI refait `tests/visual/`)
- [ ] `docs/` à jour si une règle ou la structure change
- [ ] Une ligne dans `CHANGELOG.md`, section « Unreleased » (Ajouté, Modifié, Corrigé…), sauf changement invisible pour qui installe
- [ ] Un commit par changement, commits signés
- [ ] CI « Tests » verte, PR assignée au mainteneur

## 🔗 Lien
Closes #
