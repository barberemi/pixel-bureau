# Pull requests

> **TEMPLATE FILE.** Fill `{{...}}` with the actual project convention. If it isn't formalized yet, write `Not formalized: ask before assuming.` instead of guessing.

## Title & description

<!-- Fill: title format, required description sections, template file if any -->
Depuis le 2026-10-12 (KT-58), tout changement passe par une branche et une PR (première : #1). Titre au format des commits (`type(portée): sujet` en français), description qui dit quoi et pourquoi ; modèle `.github/pull_request_template.md` (KT-30). La PR est **assignée au mainteneur** (`gh pr create --fill --assignee @me`) [src: user:mainteneur:2026-10-12: KT-58].

## Review

<!-- Fill: required approvals, who reviews what, draft-PR conventions -->
Le mainteneur relit et merge ; il pousse lui-même les branches (`git push` reste humain) [src: file: docs/briefing.md:23]. Ne merger que CI « Tests » verte (`gh pr checks <n>`), exigée par le ruleset de `main` depuis que le dépôt est public (KT-64).

## Captures (preuve visuelle)

Une PR qui change l'affichage (`page/src/`, `sprites/`, `layouts/`, `arcade/`, `guide/img/`, `tests/visual/`) montre une preuve, contrôlée par le workflow « Captures » (`tools/captures_pr.py`) [src: file: tools/captures_pr.py:1] :
- les PNG changés sous `tests/visual/` et `guide/img/` sont posés seuls en un commentaire « avant / après » (liens `raw.githubusercontent.com` au commit exact), mis à jour à chaque push et après le commit du label « références visuelles » ; ils valent preuve ;
- sinon, une image dans la section « 📸 Captures » du corps : même vue, même thème, même heure de la démo, avant puis après ;
- « rien de visible » écrit dans le corps ne suffit pas quand un de ces dossiers change : seul le mainteneur pose le label « rien de visible ».

## Merge strategy

<!-- Fill: squash / rebase / merge commit, branch naming, who is allowed to merge -->
Squash seulement (réglage du dépôt : merge commit et rebase désactivés, branche supprimée après le merge) : un commit par PR sur `main`, signé par GitHub. Branches nommées `type/sujet` (ex. `ci/actions-node24`). Push direct sur `main` refusé par le hook local `.githooks/pre-push`, à activer une fois par clone : `git config core.hooksPath .githooks` [src: file: .githooks/pre-push:1]. Publication (`tools/publish.py`) depuis `main` à jour, après le merge.
