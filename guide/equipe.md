# Le Bureau de ton équipe

Tu veux Le Bureau pour ton équipe, dans tes bureaux à toi : une agence à Lyon, un plateau chez Dunder Mifflin à Scranton, n'importe où. Ce guide va du dossier de ton équipe jusqu'à la page en ligne, dans l'ordre. L'exemple tout du long : Dunder Mifflin, l'équipe fictive de la démo.

Ton équipe vit dans un **pack d'équipe** : un dossier à toi, hors du dépôt du Bureau, en général un dépôt Git privé. Les vrais noms de tes collègues, leurs logins, le plan de tes bureaux et les couleurs de ton entreprise y restent, jamais dans le dépôt public du Bureau. C'est aussi là que va une marque : son nom, son logo, ses couleurs ne se publient pas sans l'accord de leur propriétaire.

## 1. Créer le pack

Pars du pack d'exemple, une petite équipe fictive (Vance Réfrigération, le voisin de Dunder Mifflin) avec un plan, un thème et une musique :

```sh
cp -R tests/fixtures/pack-exemple ~/Sites/bureau-dunder-mifflin
cd ~/Sites/bureau-dunder-mifflin && git init
```

Puis donne-lui son nom dans `team.json` :

```json
{
 "name": "Dunder Mifflin, Scranton",
 "layout": "layouts/plan.json",
 "github_org": "dunder-mifflin"
}
```

`github_org` est facultatif : s'il est là, seuls les membres actifs de cette organisation GitHub peuvent installer l'équipe (l'installateur le vérifie avec `gh`). Le format complet du pack, fichier par fichier : [docs/conventions/pack-equipe.md](../docs/conventions/pack-equipe.md).

## 2. Ajouter les collègues

Une entrée par personne dans `roster.json`, liste `people` :

```json
{"key": "p_pam", "name": "Pam", "role": "Développeuse", "person": "Pam Beesly", "github": "pambeesly"}
{"key": "p_jan", "name": "Jan", "role": "Product owner", "person": "Jan Levinson", "roleKind": "po"}
```

| Champ | Ce que c'est |
| --- | --- |
| `key` | identifiant stable, `p_` puis le prénom (avatars, places, musique s'y rattachent) |
| `name` | le prénom affiché sur le plan |
| `role` | le métier affiché dans sa fiche |
| `person` | son nom **exact dans Jira** : c'est par lui que Le Bureau retrouve ses tickets |
| `github` | son login GitHub : ses PR, et l'installateur le reconnaît quand c'est lui qui installe |
| `roleKind` | un rôle d'équipe qui change ce qu'il fait sur le plan : `po` (écrit et trie les tickets), `sm` (anime le daily et les cérémonies), `qa` (teste), `lead` ; rien pour un développeur |
| `seat` | facultatif, le siège qu'il préfère (« `I2.R2` » : îlot 2, côté droit, rang 2 ; `python3 tools/plan.py seats` les liste) ; sans lui, il s'assoit tout seul dans la zone de l'équipe du plan, dans l'ordre du roster |
| `near` | facultatif, à côté de qui il s'assoit (la clé d'un collègue ou d'un agent), quand il n'a pas de `seat` |

Les collègues de passage (dans le sprint mais pas dans le roster) apparaissent tout seuls, au fond de l'open space. Les invités (un héraut qui annonce les mises en prod, par exemple) vont dans la liste `guests` ; les communs, Yoda et Gandalf, sont déjà là.

## 3. Leur apparence

Le plus simple : sur la page une fois installée, le bouton ✏️ de la fiche de chacun ouvre l'éditeur d'avatar ; une apparence enregistrée « pour toute l'équipe » vaut pour tout le monde ([Avatars](fonctionnalites/09-avatars.md)).

Pour qu'elle soit dans le pack dès l'installation, une recette par personne dans `cast.json` (mêmes choix que l'éditeur) :

```json
{"p_pam": {"sex": "female", "skin": "light", "hair": "bangs_bun", "hair_color": "#a0522d", "shirt": "#d9c7a0", "legs": "pants", "legs_color": "#3b3f52"}}
```

Un costume sans planche à dessiner : la recette déclare des **zones** à recolorer sur les calques LPC (le haut d'un calque, les mains, une ligne pour une ceinture…), et au besoin une autre coiffure vue de dos (`hair_back`). Chaque zone : `layer` (`body`, `feet`, `legs`, `torso`, `head`, `hair`, `beard`, `hat`), `color`, et au choix `rows` et `cols` (`[min, max]`, en pixels de l'image de 64 px : le cou vers 33-35, le buste 34-47, les mains 43-50, les jambes 46-55), `dirs` (`up`, `down`, `left`, `right`), `every` (une ligne sur n, pour un lacet), `flat` (couleur pleine, sans le modelé), `skip_arm` (de profil, le bras reste hors de la zone : un gilet sur une chemise à manches). La dernière zone qui convient l'emporte. Par exemple, des gants et un corselet lacé :

```json
{"p_pam": {"sex": "female", "skin": "light", "hair": "curtains_long", "hair_back": "long_straight", "hair_color": "#141210",
  "shirt": "#f4f1ea", "legs": "pants", "legs_color": "#f08a1c",
  "zones": [
    {"layer": "body", "rows": [43, 50], "color": "#8e1f22"},
    {"layer": "torso", "rows": [39, 47], "cols": [25, 38], "dirs": ["up", "down"], "color": "#f08a1c"},
    {"layer": "torso", "rows": [39, 47], "dirs": ["left", "right"], "skip_arm": true, "color": "#f08a1c"},
    {"layer": "torso", "rows": [40, 46], "every": 2, "cols": [31, 32], "dirs": ["down"], "color": "#b8560e", "flat": true}
  ]}}
```

L'éditeur d'avatar ne montre pas les zones : une apparence enregistrée depuis la page garde celles de la recette.

Un personnage fait sur le [générateur LPC](https://liberatedpixelcup.github.io/Universal-LPC-Spritesheet-Character-Generator) (un costume, un accessoire que l'éditeur n'a pas) : sa planche exportée (832 px de large) dans un sous-dossier `sprites/<nom>/` du pack, puis `python3 sprites/build_sprites.py ~/Sites/bureau-dunder-mifflin` fabrique le `sprites.json` du pack ; la personne y renvoie par `"sprite": "<nom>"` ([Sprite fourni](fonctionnalites/09-avatars.md#sprite-fourni)). Une planche dessinée à la main qui répète la même enjambée sur ses images de marche de côté fait glisser le personnage : `build_sprites.py` l'avertit (« ⚠ <nom> : marche de côté figée »), il faut alors redessiner le pas avec une image où les jambes se rejoignent.

## 4. Le plan de tes bureaux

Le plus simple : un **habillage public** du Bureau, un plan déjà dessiné et son thème ([Les habillages](habillages.md), avec la galerie). Dans `team.json`, `"layout": "layouts/newsroom.json"` (une rédaction avec plateau TV) ou `"layouts/darkmode.json"` (l'open space type) : le chemin est lu dans le dépôt du Bureau quand le pack ne l'a pas. Le nom de ton équipe va sur le panneau mural du plan par le réglage `enseigne` de `settings.json` :

```json
"enseigne": {"text": "DUNDER MIFFLIN", "bg": "#1d2433", "accent": "#1f4e8c"}
```

Tes bureaux à toi, sinon : pas besoin d'écrire le plan à la main, Claude le dessine à partir d'un croquis ou d'une photo de l'étage, et le vérificateur le corrige ([Partir d'un croquis ou d'une photo](fonctionnalites/01-plan.md#partir-dun-croquis-ou-dune-photo)) :

```sh
python3 tools/plan.py from-image croquis-scranton.jpg   # brouillon dans dist/plan-brouillon.json
python3 tools/plan.py check dist/plan-brouillon.json     # ce qui bloque encore, avec les coordonnées
.venv/bin/python tools/plan.py preview dist/plan-brouillon.json   # le voir : dist/plan.png
```

Range le résultat dans le pack (`layouts/plan.json`, celui que nomme `team.json`). Le plan ne nomme personne : il réserve des îlots à l'équipe et aux agents (`zones`), chacun s'y range tout seul, et une préférence se donne dans le roster (`seat` : un siège, `near` : à côté de quelqu'un). Le résultat se vérifie avec `python3 tools/plan.py seats layouts/plan.json`. Le format en détail : [Plan du bureau](developpement.md#plan-du-bureau-layoutsjson). Plus tard, un nouveau plan se propose à toute l'équipe depuis la page ([Changer de plan pour toute l'équipe](fonctionnalites/01-plan.md#changer-de-plan-pour-toute-léquipe)).

## 5. Les couleurs de ton entreprise

Les thèmes du dépôt, Darkmode (sombre) et Newsroom (clair), sont proposés à tout le monde ; l'installateur demande lequel prendre, et chacun en change avec le bouton 🎨 (la carte « Plus de thèmes » du panneau Thème mène ici). Un thème aux couleurs de ton entreprise va dans le pack : il ne sera proposé qu'à ton équipe.

**1. Crée le fichier** `themes/theme-<id>.css` dans le pack. `<id>` en minuscules, sans espace ni accent (ici `dundermifflin`) : c'est lui qui relie le fichier, le bloc CSS et le réglage `ui.skin`.

**2. Écris-le.** Un thème ne contient que des couleurs (l'habillage pixel, les cadres et les boutons sont communs). Exemple complet d'un thème clair, qui passe le contrôle du point 3 :

```css
/* @nom: Dunder Mifflin */
/* Les couleurs de l'entreprise : papier blanc, bleu marine, vert du logo. Thème clair. */
:root[data-skin="dundermifflin"]{
  color-scheme:light;
  /* fonds et textes */
  --bg:#eef2f0; --panel:#ffffff; --chip:#e4ebe7; --ink:#13202a; --muted:#4f5f68;
  /* cadres pixel, barres de titre et traits fins */
  --line:#1d3a52; --on-line:#ffffff; --line-hover:#2a4f6e; --rule:#b7c6cf;
  /* couleurs d'état (texte et pastilles) et leur texte en aplat */
  --accent:#1d5e8c; --on-accent:#ffffff; --ok:#1a6e36; --warn:#9a4d00; --err:#c42a2a; --info:#1d5e8c; --idle:#4f5f68;
  --on-warn:#ffffff; --on-err:#ffffff;
  /* ombre dure des cadres */
  --shadow:none; --drop:calc(2*var(--px)) calc(2*var(--px)) 0 0 #1d3a52;
  /* boutons : vert oui, jaune modifier, rouge refuser */
  --b-ok:#1f7a3d; --on-b-ok:#ffffff; --b-warn:#ffc94d; --on-b-warn:#1d3a52; --b-err:#c42a2a; --on-b-err:#ffffff;
  /* la marque en aplat (le vert du logo) */
  --brand:#2e7d4f; --on-brand:#ffffff; --brand-lo:#21603b; --brand-hi:#4fa772;
}
```

- La première ligne `/* @nom: … */` donne son nom au bouton 🎨 et au panneau Thème.
- Le sélecteur `:root[data-skin="<id>"]` reprend l'`<id>` du nom de fichier.
- `color-scheme` : `light` pour un thème clair, `dark` pour un thème sombre (pour un thème sombre, pars plutôt de `page/src/theme-darkmode.css`).
- Les `--on-…` sont la couleur du texte posé **sur** la couleur de même nom (blanc sur un vert foncé, noir sur un jaune clair) : c'est ce qui garde les étiquettes, pastilles et boutons lisibles.
- Toutes les variables et leur rôle : [Ajouter un thème](developpement.md#ajouter-un-thème) (le mode TV, les polices, le tableau des départs y sont aussi, tous facultatifs).

**3. Vérifie-le** : le nom, les variables et les contrastes (texte au moins 4,5:1 sur chaque fond, texte des aplats sur son aplat).

```sh
python3 tools/theme.py check ~/Sites/bureau-monequipe/themes/theme-dundermifflin.css
```

Un contraste trop faible est nommé (`--ok sur --chip : 4.43:1`) : fonce ou éclaircis la couleur citée jusqu'à « ✓ thème valide ».

**4. Fais-en le thème de l'équipe** (facultatif) : `"ui": {"skin": "dundermifflin"}` dans `defaults.json` du pack ; sans lui, chacun le choisit au bouton 🎨.

**5. Publie** : `python3 tools/upgrade.py` (ou `publish.py`) reprend les thèmes du pack ; le nouveau thème apparaît dans le panneau Thème, à côté de Darkmode et Newsroom.

Une police de marque va dans `fonts/` du pack avec sa licence (une police de marque n'est pas toujours libre) ; les thèmes livrés en images : [Thème de la page](fonctionnalites/13-theme-page.md).

## 6. Le reste, facultatif

- `defaults.json` : le titre de la page, ton Jira et ton dépôt GitHub, proposés à l'installation (recopiés dans la config de chacun).
- `settings.json` : les réglages de toute l'équipe, lus à chaque publication de la page et des crons, sans rien recopier : le rythme (fuseau, heures de bureau, veille des crons de ce qui tourne (`veille`, heure locale, défaut 24 : minuit), heure et durée du daily, gel des mises en prod, week-end), les cartes GitFut, les affiches du Top 3, le planning des absences (site et classeur SharePoint) et les **personnages des agents** (clé, nom, métier, place, sprite). Pas d'id Kronn dedans : chacun rattache les personnages à ses propres workflows à l'installation (`python3 tools/install.py --rattacher` pour le refaire), et sa config peut surcharger n'importe quel réglage (un autre daily, par exemple). Sans personnages dans le pack, ce sont ceux du casting par défaut du Bureau (`team/agents.json` : Dwight à la revue, Jim pour remettre une PR à jour, Pam pour créer un ticket, le Pompier au Support…) ; un personnage du pack remplace celui du casting qui a la même clé. Un personnage peut incarner un modèle du Bureau (`"model": "review_one"`, ou une liste) : il est alors rattaché d'office au workflow que l'installateur a créé. Pareil pour un bouton des fiches (`"model": "rebase"`, `"env"`, `"deploy"`) : chacun a le même agent sur le même bouton, sans rien rattacher, un agent par bouton. Pour purger le cache Fastly (`"model": "fastly_purge"`), la clé `fastly` donne `services`, la liste des services Fastly que l'agent peut purger, nommés par leur domaine (`["hu.frigo.com", "fr.frigo.com", …]`) : son « ▶ Lancer… » demande le service, le type (surrogate key ou URL) et la valeur, puis purge toujours en soft purge, jamais tout le service, avec le jeton du CLI `fastly` de ta machine. Pour les traductions de Tools (`"model": "traductions"`, Erin dans le casting), la clé `traductions` donne `url`, l'adresse de la page des traductions de Tools avec `{env}` à la place de l'environnement (`"https://tools.{env}.frigo.test/frigo/news/translation"`), `envs` (défaut `["dev", "stg", "prd"]`), et au besoin `repo` (défaut : `github.repo`), `dossier` (défaut `application/translations`) et `downloads` (défaut `~/Downloads`) : son « ▶ Lancer… » demande le ticket, l'env et s'il s'agit d'une simulation (rien n'est poussé, la description de la PR est montrée), la PR demande les relecteurs de `impl.repos.<dépôt>.reviewers`. Pour les failles de sécurité des dépendances (cron du matin, créé seulement si la clé est là), la clé `cve` donne `heure` (défaut `9`, heure du bureau, du lundi au jeudi) et `repos`, un objet par dépôt : `repo` et `outil` (`composer`, par défaut, ou `cargo`), et au besoin `base` (défaut `main`), `dossier` (où est le lock : défaut `application` pour Composer, la racine pour cargo), `composer` (l'image Docker, défaut `2.11` : la version qui a écrit le lock), puis les champs du ticket : `type` (défaut `Story`), `points` (défaut `1`), `labels` (défaut `["CVE"]`), `labels_retires` (labels qu'une automatisation Jira pose à la création), `composant`, `epic` (le résumé exact de l'épic parent, `{annee}` remplacé, par exemple `"Maintenance {annee}"`), `priorite`, `champs` (d'autres champs de création, tels quels), et ceux de la PR : `titre_pr` (défaut `"fix(CVE):{cle} bump {paquets}"`), `pr_labels` (défaut `["ci-test", "skip-auto-review"]`), `label_ci` (celui de `pr_labels` qui lance la CI, posé en dernier, défaut `ci-test`), `job` (le nom du job CI d'audit, défaut `Composer audit` ou `Cargo audit`), `bloquant` (défaut `true` ; `false` si ce job n'empêche pas le merge : le ticket et la PR le disent, et un avis déjà pris reste à sa PR ; `true` : une seule PR corrige tout et remplace l'autre, sinon elles se bloqueraient), `env`, `parcours` et `appareils` (la recette : où, quoi, avec quoi ; défauts « l'env de branche », « les pages principales du site », « un navigateur desktop ») et `verifs` (commandes de la CI citées dans la PR, défaut aucune). Une clé écrite à la racine de `cve` vaut pour tous les dépôts ; sans `repos`, un seul dépôt se décrit à la racine (`repo`, défaut : `github.repo`). `composer` tourne dans Docker ; `cargo` demande Rust et `cargo-audit` sur le poste, et ne compte que les vulnérabilités, pas les avertissements. Hank, le vigile du casting, l'incarne : chaque matin, un run par dépôt fait l'audit sur la base à jour ; s'il signale des failles, toutes celles du dépôt sont corrigées d'un coup dans le lock et une validation te montre le relevé, puis un seul ticket (sprint actif, assigné à toi, passé En cours) et sa PR (assignée à toi) ; aucune faille, ou déjà corrigées par une PR ouverte : rien, sans jeton. Un dépôt qui attend ta validation ne bloque pas les autres. Sur sa fiche, « ↻ Passer maintenant » relève tous les dépôts, « ▶ Lancer… » un seul. La chaîne d'implémentation et « Corriger » ajoutent à tes consignes (`impl.guidelines`, `fix.guidelines`) les consignes de base du Bureau (`team/consignes.json` : DRY, le ticket d'abord, une doc fausse est bloquante, un fuseau fixé dans les tests…) ; `"sans_consignes_base": true` sous `impl` ou `fix` les coupe toutes, une liste de leurs id en coupe quelques-unes. La revue de PR par un agent lit aussi dans `settings.json` la clé `review` : `guidelines` (consignes de l'équipe ajoutées à la grille du Bureau, par exemple vos conventions ou la posture pour les débutants), `skill_ids` (skills Kronn de l'équipe), `repos` (dépôts relus par le cron, sinon les PR suivies), `schedule` (heures UTC du cron), `demandees` (`true` : le cron ne relit que les PR où toi ou une de tes `equipes` êtes demandés, et celles déjà relues qui ont un nouveau commit ; une re-demande au même commit est relue), `equipes` (slugs d'équipes GitHub, `org/slug` accepté), `labels_ignores` (labels qui écartent une PR du cron, par exemple `["skip-auto-review", "to-test", "to-deploy"]` ; défaut `["skip-auto-review"]`, sans distinction de casse ; une revue à la demande relit la PR quand même), `langue` (`"pr"` : la review dans la langue de la PR ; français sinon), `essai` (`true` ou une liste de dépôts : la revue va jusqu'au bout sans rien poster, gardée dans l'historique pour comparer) et `historique` (dossier des revues gardées, `~/.local/share/pixel-bureau/revues` par défaut). Le bouton « 🌿 Générer l'env de branche » des fiches lit la clé `env` : `label` (le label GitHub qui construit l'environnement d'une PR, `env-branch` par défaut), `repos` (les dépôts concernés) et `url` (le motif de l'adresse de l'env que la CI poste en commentaire de la PR : le Kanban en fait un lien) et `workflow` (le fichier du workflow GitHub qui construit l'env, par exemple `CD_Deploy_Branch.yaml` : la fiche suit son build) ; avec elle, l'installateur propose d'office le modèle qui le fait marcher, et chacun a le bouton sans rien régler. Le bouton « 🚀 Déployer la branche » lit la clé `deploy` : `repos`, chaque dépôt avec son workflow hors prod (`workflow`, sinon son `staging_workflow`) et ses envs (`envs` : les inputs envoyés au workflow pour chacun, par exemple `{"dev": {"envchoice": "dev", "versiontags": ""}}`) ; jamais la prod. Pour le kiosque (les alertes d'info en bandeau et l'écran BREAKING NEWS, cron créé seulement si la clé est là), la clé `kiosque` donne `langues`, `langue` (celle du Bureau), `hotes` et les sources : `source`, `secours` et `detail`, chacune avec son `url` (`{langue}`, `{hote}`, `{id}`), `items` et `champs` (voir [le kiosque](fonctionnalites/44-kiosque.md#le-réglage)).
- `settings.json`, clé `enseigne` : le nom de l'équipe sur le panneau mural du plan (le décor `sign`), un texte (`"enseigne": "DUNDER MIFFLIN"`) ou `{"text", "bg", "accent"}` avec ses couleurs en `#rrggbb` ; 24 signes au plus. Sans elle, le panneau garde ce que dit le plan (vide dans les plans livrés). Ta config peut la changer, champ à champ.
- `music/music.json` : le morceau de chacun, sur sa fiche (« Sa musique »).
- Les passions de chacun (`passion` dans le roster) : [Les passions de l'équipe](fonctionnalites/01-plan.md#les-passions-de-léquipe).

## 7. Brancher tes workflows

Le Bureau fait travailler des agents : des workflows de **ton** Kronn, chacun incarné par un personnage. Trois façons de les brancher, de la plus simple à la plus fine.

**Les agents.** À l'installation, chaque personnage (le casting du Bureau, `team/agents.json`, ou ceux de ton pack) est rattaché à un de tes workflows : l'installateur propose le plus proche par son nom, tu confirmes ou tu choisis. Ceux qui incarnent un modèle du Bureau (Jim pour remettre une PR à jour, Pam pour créer un ticket, le Pompier au Support…) s'y rattachent seuls. Tes autres workflows reçoivent un personnage de The Office. À refaire seul : `python3 tools/install.py --rattacher`.

**Les boutons des fiches.** « 🛠 Implémenter », « 🚀 Mettre en prod », « 🔎 Faire relire », « 🛠 Corriger », « 📏 Réestimer » et « 🌿 Générer l'env de branche » lancent par défaut les workflows du Bureau. Pour mettre les tiens à leur place, l'installateur le propose (« Brancher tes propres workflows Kronn sur les boutons ») : pour chaque bouton, ton workflow, et laquelle de ses variables reçoit la clé du ticket, le numéro de la PR ou le dépôt. Pour toute l'équipe, écris-le dans `settings.json` du pack, par **nom** de workflow (un id change d'un Kronn à l'autre) :

```json
"branchements": {
  "impl": {"wf": "deliver-ticket", "vars": {"ticket": "ticket_key"}, "postes": {"analyse": "plan", "develop": "code", "push_pr": "pr"}},
  "review": {"wf": "relire-une-pr"}
}
```

L'installateur et `python3 tools/upgrade.py` retrouvent chaque workflow dans le Kronn de chacun et vérifient ses variables ; un nom introuvable est signalé. `postes` (pour « Implémenter ») fait vivre le 1er étage avec ton workflow : quelle étape est quel poste. Le détail : [Les fiches](fonctionnalites/07-fiches.md).

**Des boutons à toi.** Un workflow sans bouton équivalent (une recette, une réouverture, la description d'une PR) se pose sur la fiche d'un ticket ou d'une PR, ses variables remplies depuis la fiche :

```json
"boutons": [
  {"id": "recette", "label": "🧪 Recette", "fiche": "ticket", "wf": "recette-ticket", "vars": {"ticket_key": "{ticket}"}, "agent": "holly"}
]
```

Ta config (`bureau.config.json`) peut porter les mêmes clés : elle l'emporte, bouton par bouton.

## 8. Valider le pack

Les outils du Bureau vérifient un pack sans rien publier : ses plans, les contrastes de ses thèmes (texte lisible sur chaque fond), puis la page de démo assemblée avec ton équipe, chargée dans Chrome (aucune erreur JS attendue) :

```sh
python3 tools/plan.py check ~/Sites/bureau-dunder-mifflin/layouts/plan.json
python3 tools/theme.py check ~/Sites/bureau-dunder-mifflin/themes/theme-*.css
.venv/bin/python tools/smoke.py --team ~/Sites/bureau-dunder-mifflin --chrome   # page dans dist/office_team.html
```

Pour documenter ton pack, les captures du guide se refont avec ton équipe : la démo lui est réattribuée (le boss de la démo devient la première personne de ton roster, chaque métier va au même métier), sur ton plan, avec tes avatars et ton thème. Seules les captures qui ne visent aucun personnage de la démo sont prises (plan, qui fait quoi, fil, récap, Kanban, MEP, calendrier, fiche d'un agent, rétro, mode TV, daily) :

```sh
.venv/bin/python tools/shots.py --team ~/Sites/bureau-dunder-mifflin          # dans <pack>/guide/img/
.venv/bin/python tools/shots.py --team ~/Sites/bureau-dunder-mifflin plan tv  # seulement celles-ci (--out : un autre dossier)
```

Le pack d'exemple apporte la même vérification en CI GitHub (`.github/workflows/pack.yml`, copiée avec lui) : sur chaque PR et chaque push sur `main`, elle clone le Bureau à côté du pack et lance ces trois contrôles.

## 9. Installer et partager

Pousse le pack dans un dépôt privé de ton organisation. Chaque personne qui veut la page dans son Kronn clone le pack, puis le Bureau, et lance l'installateur :

```sh
git clone git@github.com:dunder-mifflin/bureau-dunder-mifflin.git ~/Sites/bureau-dunder-mifflin
git clone https://github.com/barberemi/pixel-bureau.git && cd pixel-bureau
python3 tools/install.py   # « Ton équipe » : Un pack d'équipe, puis ~/Sites/bureau-dunder-mifflin
```

L'installateur lit l'équipe dans le pack, te demande qui tu es (tu prends le bureau du boss), propose le plan du pack, puis crée la page et ses workflows dans ton Kronn ([Installer](../README.md#installer)). Ta config garde le chemin du pack (clé `team`) : un `git pull` dans le pack, puis `python3 tools/publish.py all`, et la page et les crons suivent.

Une installation d'avant `settings.json` a ces réglages dans sa config : `python3 tools/split.py` montre ce qui partirait dans le pack et vérifie que la page et les workflows restent identiques octet pour octet, `--write` écrit `settings.json` dans le pack (à commiter) et allège la config (l'ancienne reste à côté, `bureau.config.json.avant-split`).
