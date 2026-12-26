# Repository map (where things live)

> **TEMPLATE FILE.** If sections below are empty or contain `{{...}}`, say `NOT_FOUND`: never invent folder names or file paths.

- Focus: *where* code/config/tests live.
- For *how to run checks*: see [testing-quality](testing-quality.md).

## Stack overview

Live Page Kronn autonome : un seul fichier HTML (`dist/office.html`, sans `import` ni ressource externe) assemblé par `tools/assemble.py` à partir du squelette `page/office_template.html`, des CSS `page/src/*.css` et des scripts JS vanilla `page/src/NN-*.js` concaténés dans l'ordre des noms en un seul `<script>` à portée globale [src: file: tools/assemble.py:1] [src: file: tools/assemble.py:317]. La page lit des datasets Kronn publiés par des crons Kronn à 0 token : ***REDACTED*** faits d'étapes Exec qui lancent les scripts Python 3 de `workflows/` (stdlib, `_lib.py` et `_plan.py` recopiés au rendu) et étapes ApiCall Jira/GitHub/Graph, décrites par les modèles `workflows/templates/*.json` et rendus par `tools/templates.py` [src: file: guide/developpement.md:10] [src: file: tools/templates.py:3]. L'installation, la publication et les contrôles passent par les scripts Python de `tools/` ; les tests sont `node --test` (sans npm) pour la page et `unittest` pour les scripts [src: file: tools/test.sh:7]. Les avatars sont composés dans le navigateur à partir des calques LPC de `sprites/layers.json` et des recettes `cast.json` [src: file: tools/assemble.py:7]. Le décor du plan (sols, murs, meubles) est fait de tuiles LPC Revised (`sprites/decor/`, `DECOR`), posées et recolorées par `page/src/20-decor.js` [src: file: page/src/20-decor.js:1].

## Key folders

```
pixel-bureau/
├── page/                      # sources de la page (seul endroit à éditer pour la page)
│   ├── office_template.html   # squelette : canvas, panneau, blocs kronn-action, marqueurs /*__STYLES__*/ et /*__SCRIPTS__*/
│   ├── fonts/                 # PressStart2P (woff2 + licence OFL), intégrée en base64 à l'assemblage
│   ├── *bilan.html            # pages Kronn à part (templates.SIDE_PAGES) : chaîne, Support, rédaction, retours, revue, rejeu (rejeu-bilan.html)
│   └── src/
│       ├── NN-*.js            # 00 config, 10 plan, 20 sprites, 30-39 données/états/scènes/canard, 40-47 dessin,
│       │                      # 50-65 panneau/actions/fiches/éditeur, 69-72 récap/fil/Qui fait quoi, 75-76 TV, 80 souris,
│       │                      # 85 le HUD (l'écran par défaut), 86-hud-* ses panneaux, 87 kiosque (bandeau des alertes,
│       │                      # écran BREAKING NEWS ; 87-kiosque-carte.js généré), 90 boucle
│       ├── styles.css         # feuille de style principale
│       ├── pixel.css          # habillage pixel commun à tous les thèmes
│       ├── hud.css, hud-*.css # le HUD et une feuille par panneau, après styles.css
│       └── theme-*.css        # thème (couleurs seulement) : darkmode ; les autres viennent du pack d'équipe
├── workflows/                 # scripts Python des étapes Exec des crons Kronn
│   ├── _lecteurs.py           # « Ce qu'il fait » : lecteurs des journaux d'agents, recopié dans les seuls relevés qui l'importent
│   ├── _defs.py               # définitions des workflows en cache disque 10 min, partagé par gates_snapshot et office_snapshot (#17)
│   ├── _vars.py               # variables de lancement d'un run reconstituées (Kronn ne les rend plus), recopié dans office et live
│   ├── _lib.py, _plan.py      # socle commun et règles des plans, recopiés dans chaque script au rendu
│   ├── _cfg.py                # la config seule, pour un script qui ne lit que ses réglages et se relit en entier (deploy.py, fastly_purge.py, traductions.py, cve.py, kiosque.py)
│   ├── *_snapshot.py          # producteurs des datasets (office, live, gates, payroll, duck, absences, pages, github, gitfut, actions, statuts, oeil)
│   ├── cve.py                 # failles de sécurité des dépendances, dépôt par dépôt (composer audit dans Docker, cargo audit) : ta gate, un ticket Jira et sa PR ; le cron cve lance un run de cve_repo par dépôt (cve.repos)
│   ├── kiosque.py             # le kiosque : alertes d'info des sources du réglage kiosque (secours, pause sur refus), regroupées par alerte, dataset kiosque
│   ├── memoire.py, rejeu.py, rejeu_bilan.py # mémoire du soir (gates boss et boss_rejeu, écrit <rejeu.dossier>/lecons.json), rejeu de Palpatine, bilan du rejeu (datasets rejeu_bilan et rejeu_resume)
│   ├── *.py                   # autres étapes (team_shape, duck_start, todos, gate_decide et _discussion (💬 discuter la gate du plan), question_answer, relaunch, layout_save, agent_save…)
│   └── templates/*.json       # modèles des workflows et Quick Prompts (team, live, office, canard, absences, duck, gate…)
├── arcade/sprint-quest/       # source de l'artefact claude.ai Sprint Quest (borne des Combles) et ses capacités ; republié par la skill .claude/skills/sprint-quest
├── skills/*.md                # skills du Bureau, partagés par la revue de PR et la chaîne (publiés par publish.py, install.py et upgrade.py)
├── tools/                     # outillage local (lancé à la main, jamais par Kronn)
│   ├── assemble.py            # page -> dist/office.html
│   ├── install.py, upgrade.py, uninstall.py, publish.py, ci_main.py, templates.py
│   ├── plan.py, plan_prompt.md  # vérif/aperçu/partage des plans, brouillon depuis une image (CLI claude)
│   ├── test.sh, smoke.py, cdp.py  # tests + contrôle de fumée (Chrome headless) ; theme.py : contrastes d'un thème
│   ├── shots.py               # captures de la doc -> guide/img/
│   ├── carte.py               # terres de la carte du kiosque (Natural Earth) -> page/src/87-kiosque-carte.js, lancé à la main
│   └── lpc_sheet.py           # planche LPC générée -> planche du Bureau (marche de côté réparée), pour un pack
├── tests/                     # *.test.js (node --test), test_*.py (unittest), fixtures/, helpers/page.js
├── layouts/                   # plans de bureau bureau-layout/1 : darkmode (type), newsroom, exemple-startup
├── team/                      # defaults.json (valeurs proposées à l'installation), guests.json (invités communs)
├── teams/                     # (absent du dépôt) profils d'équipe locaux ; une équipe vit dans son pack (tests/fixtures/pack-exemple)
├── sprites/                   # build_sprites.py, build_layers.py, credits.py (CREDITS.md), heralds.py (recettes des hérauts LPC, GENERATED), decoupe.py (planches générées à fond magenta : Yoda, Palpatine), cast.json, layers.json, lpc_used.json, common/ (Gandalf, Yoda, Palpatine…), common.json, decor/ (feuilles de décor LPC Revised du plan : sols, murs, meubles, sapin ; embarquées en data URI par assemble.py, posées par page/src/20-decor.js)
├── data/                      # instantanés de démo (équipe fictive) : aperçu local, captures, tests
├── guide/                     # doc HUMAINE (ne pas réécrire) : developpement.md, fonctionnalites/NN-*.md, img/, exemples/
├── docs/                      # doc pour agents (ce dossier)
└── dist/                      # SORTIE générée, non versionnée (office.html, aperçus, brouillons de plan)
```

Sources : [src: file: guide/developpement.md:5] [src: file: .gitignore:2].

## Primary entrypoints

| Fichier | Rôle |
|---|---|
| `tools/assemble.py` | Assemble la page (modèle + CSS + JS + calques + recettes + plan + démo) dans `dist/office.html` ; `page_config()`, `roster()`, `guests()`, `defaults()` = seuls points d'accès à la config pour la page [src: file: tools/assemble.py:1] [src: file: tools/assemble.py:316] |
| `poche/` (`app.js`, `index.html`) · `workflows/poche.py` + `workflows/_poche.py` | Bureau de poche : l'appli du téléphone (GitHub Pages, `.github/workflows/poche.yml`, hors de la page Kronn) et son cron « Le Bureau · poche » qui parle par ntfy (commandes signées HMAC, vérifiées par `_poche.verify` ; état, catalogue, journal du jour par `_poche.journal`, récap du soir) ; têtes par `tools/poche_avatars.py`, icône de chacun par `tools/poche_icone.py` (Python pur, appelé par `tools/templates.py`) [src: file: workflows/poche.py:1] [src: file: poche/app.js:1] |
| `android/` · `tools/apk.py` + `tools/apk_icone.py` · `poche/apk.json` | Appli Android du Bureau de poche : une WebView autour de `poche/` et un pont natif (`window.BureauAndroid` : envoyer, installer, version). Sans Gradle : aapt2, javac, d8, apksigner du SDK. Monter `code` et `url` de `poche/apk.json` dès que `android/` change ; clé de signature hors du dépôt [src: file: tools/apk.py:1] |
| `page/office_template.html` | Squelette HTML de la page et blocs `kronn-action` des boutons [src: file: guide/developpement.md:7] |
| `page/src/00-config.js` / `page/src/90-boot.js` | Premier script (plan embarqué `__LAYOUT__`, `readLayout`) et dernier (boucle `loop` et démarrage) [src: file: page/src/00-config.js:1] [src: file: page/src/90-boot.js:1] |
| `page/src/85-hud.js` + `page/src/86-hud-*.js` | Le HUD, l'écran de la page : le plan en plein écran, barre du haut, carte des étages, barre d'actions, notifications, tiroir (le vrai `#side` déplacé), menu pause ; chaque panneau s'enregistre par `immB.register` (fil, étages, Kanban, équipe, temps, récap, scènes, Œil, recherche, thème). Il cache le reste de la page classique (`hud.css`), dont il réutilise des morceaux (`#side`, `#who`, le Mur) ; `?hud=0` rend la page classique, pour le dépannage seulement : les captures (`tools/shots.py`), la régression visuelle et le smoke prennent le HUD [src: file: page/src/85-hud.js:1] [src: file: tools/shots.py:705] |
| `page/src/00-prefs.js` | Préférences du navigateur (`pref`, `prefStr`, `setPref`, `dropPref`, clé `bureau:<k>`) : le seul accès à `localStorage` (#16) [src: file: page/src/00-prefs.js:1] |
| `bureau.config.json` | Config propre à chaque installation (non versionnée, créée par `tools/install.py`) ; copie de test dans `tests/fixtures/bureau.config.json` [src: file: .gitignore:1] |
| `workflows/templates/*.json` + `tools/templates.py` | Source des workflows Kronn et leur rendu (`@@…@@` remplacés), `check` et `export` [src: file: tools/templates.py:3] |
| `tools/partage.py` | Un workflow prêt à partager hors de l'installation (`mep`, `ai_time`, `deploy`, `env`, `estimate`, `fastly_purge`) : l'export de Kronn, la config de chaque script réduite aux réglages d'équipe qu'il lit (`GARDE`, ou la règle plus courte du modèle dans `REGLES`), refusé à la moindre fuite ; voir [operations/partage-workflow](operations/partage-workflow.md) [src: file: tools/partage.py:1] |
| `tools/publish.py` | Publication `page`, `workflows` ou `all` (les workflows, puis la page ; réservé à l'humain) [src: file: tools/publish.py:103] |
| `tools/ci_main.py` | Avant de publier (`publish.py`, `upgrade.py`) : le run « Tests » de `main` sur le commit publié ; rouge ou en cours = refusé sans `--sans-ci` (#39) [src: file: tools/ci_main.py:1] |
| `tools/upgrade.py` | Mise à jour d'une installation sans question : sauvegarde de la config, migrations, ce qui manque créé, puis publication (réservé à l'humain) [src: file: tools/upgrade.py:140] |
| `tools/test.sh` | Point d'entrée des tests : `node --test`, `tools/unittests.py` (tests Python en parallèle), `smoke.py` (normal et `--empty`) [src: file: tools/test.sh:7] |

## Auto-generated files (do NOT edit manually)

| Fichier | Généré par |
|---|---|
| `dist/office.html` (et tout `dist/`) | `tools/assemble.py` [src: file: tools/assemble.py:317] ; `tools/shots.py` y écrit aussi ses variantes `office-*.html` [src: file: tools/shots.py:184] ; `tools/plan.py preview` y écrit `dist/plan.png` [src: file: guide/developpement.md:99] |
| `dist/demo.html` | `tools/demo.py`, depuis `demo/` (config, pack d'équipe, `textes.json`, `visite.js`, `visite.css`) : la démo publique guidée, jamais dans la page d'une installation ; publiée sous `/demo/` du site GitHub Pages par `.github/workflows/poche.yml`, avec `poche/` [src: file: tools/demo.py:1] |
| `guide/img/demo.gif` | `tools/film.py` : les étapes 1 à 4 de la visite filmées dans Chrome headless, montées par ffmpeg ; le GIF en tête du README [src: file: tools/film.py:1] |
| `dist/video.mp4` (hors dépôt) | `tools/video.py` : la vidéo de présentation, les huit étapes de la visite filmées au ralenti dans Chrome headless ; caméra, curseur et textes au montage ; `--voix` ajoute la musique et la lecture des textes [src: file: tools/video.py:1] |
| `guide/img/readme/*.png` | `tools/readme_images.py` : le bandeau, les boutons et les cartes du README, l'aperçu des liens partagés (`partage.png`), dessinés dans Chrome headless avec de vrais morceaux du plan [src: file: tools/readme_images.py:1] |
| `sprites/layers.json`, `sprites/lpc_used.json` | `sprites/build_layers.py` [src: file: sprites/build_layers.py:132] |
| `CREDITS.md` | `sprites/credits.py` (fichiers LPC de `lpc_used.json` croisés avec le `CREDITS.csv` du générateur) [src: file: sprites/credits.py:1] |
| `sprites/common.json`, `teams/<équipe>/sprites.json`, `sprites/sprites.json` (local), `sprites/cast_preview.png` (local) | `sprites/build_sprites.py` [src: file: sprites/build_sprites.py:193] [src: file: sprites/build_sprites.py:196] |
| `sprites/lpc_cache/` | cache des téléchargements LPC de `build_sprites.py`, non versionné [src: file: .gitignore:9] |
| `guide/img/*.png` | `tools/shots.py` (ne commiter que les captures qui changent vraiment) [src: file: tools/shots.py:1] |
| `workflows/templates/*.json` | éditables à la main, mais régénérables par `python3 tools/templates.py export` après une modification dans l'interface de Kronn [src: file: tools/templates.py:3] |

## Notes
- `README.md` is not guaranteed to be up-to-date; prefer actual config files as source of truth.
