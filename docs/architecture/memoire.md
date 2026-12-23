# Mémoire du soir : l'amélioration continue des agents

Chaque soir, les retours humains du jour deviennent des leçons courtes que les agents lisent à leur run suivant. Le boss valide chaque changement à une gate. Le rejeu d'un ticket livré (Palpatine, [rejeu](rejeu.md)) apprend aussi : les écarts que voit son juge deviennent des leçons, validées à une seconde gate. Le but n'est pas d'accumuler : une fiche courte et juste, réécrite (fusion, oubli) plutôt qu'allongée [src: file: tools/memoire_prompt.md:1]. Relevé le 2026-11-27.

## Trois niveaux

| Niveau | Où | Qui l'écrit | Taille |
|---|---|---|---|
| Journal (faits bruts) | `<memoire.dossier>/journal/<date>.jsonl` | `workflows/memoire.py` : `releve` les met en attente, `propose` les y écrit, 0 token | 60 jours gardés (`JOURNAL_JOURS`) [src: file: workflows/memoire.py:22] |
| Mémoire (leçons) | `<memoire.dossier>/{equipe,ticket,impl,revue,correction}.md` | l'agent `consolide`, après ta gate | 25 leçons pour `equipe`, 40 pour les autres, 400 caractères par leçon [src: file: workflows/memoire.py:25] |
| Règles du dépôt | `docs/`, skills, consignes du pack | toi, en PR, sur proposition de l'agent (« À graver dans le dépôt ») | stable |

`memoire.dossier` vaut `~/.local/share/pixel-bureau/memoire` par défaut (durable, comme les historiques) [src: file: workflows/_memoire.py:20].

## Le cron (`workflows/templates/memoire.json`)

```
releve (Exec, 0 token) ── code 3 : rien de nouveau ──────────────────────────┐
consolide (Agent, tier reasoning, sans outils)  ◄── Changements des deux gates │
propose (Exec, 0 token) ── code 3 : rien à changer ──────────────────────────┤
   │                    └─ code 4 : rien pour boss, des leçons du rejeu ──┐   │
boss (Gate) ── Rejeter : Kronn arrête le run                              │   │
applique (Exec, 0 token)                                                  │   │
propose_rejeu (Exec, 0 token) ◄───────────────────────────────────────────┘   │
   └─ code 3 : rien du rejeu ────────────────────────────────────────────────┤
boss_rejeu (Gate) ── Rejeter : Kronn arrête le run                            │
applique_rejeu (Exec, 0 token)                                               │
fin (Exec) ◄─────────────────────────────────────────────────────────────────┘
```

Les étapes Exec reçoivent l'id du run (`{{run.id}}`) : c'est lui qui relie `lecons.json`, `rejeu.json` et `passage.json` au run.

- Heure : `memoire.heure` (défaut 22, heure du bureau). Le modèle porte le fuseau du bureau (`timezone` : `@@rhythm.timezone@@`, heure `@@memoire.heure@@` = `assemble.heure_locale`) : Kronn le lance une fois, été comme hiver ; les autres crons du Bureau restent en UTC (`pin_tz`) [src: file: tools/assemble.py:heure_locale].
- `releve` lit ce que les workflows gardent déjà, sans leur demander de jetons : tes retours au tampon de la rédaction (historique de `ticket.py`, champ `retours`), tes retours aux gates de la chaîne (`retours.md` des dossiers en cache, un par texte ; un dossier en essai est écarté), les bloquants d'une revue que la passe suivante a réfutés avec leur preuve (historique des revues), ton message « Changements » à la gate de « corriger » (`retour_humain` dans l'état du run, écrit par `pr_update.py fix_abort` depuis `{{state.last_human_feedback}}`) [src: file: workflows/memoire.py:73] [src: file: workflows/pr_update.py:879]. Et les rejeux finis (`faits_rejeu`, ci-dessous).
- Un fait n'entre qu'une fois au journal (id stable). Le dossier de l'agent : les faits nouveaux, ceux déjà vus des 30 derniers jours (pour voir ce qui revient), les fiches actuelles avec leur limite.
- `propose` ne garde que des fiches connues et allumées, ramène chaque fiche à son format (un titre, une leçon par ligne « - … », doublons retirés, limites), écrit `proposition.json` et le message de la gate, en carte de décision (`_gate.carte`, voir [gates](../conventions/gates.md)) : pastille et libellé (« 🟠 3 LEÇONS · Mémoire du soir du 29/11 »), le compte dans le verdict (« 3 leçons à valider, 1 retirée : … », lignes `+- ` et `-- ` des diffs, une leçon reformulée compte dans les deux ; la page le lit dans le message), les remarques en alertes ⚠, une ligne par fiche dans l'essentiel, puis un diff par fiche (section « Fiche <nom> · +a −r ») et les promotions [src: file: workflows/memoire.py:275].
- Garde-fous de `propose` : une promotion dont la cible est une fiche de la mémoire (`vers_fiche` : « ticket », « fiche impl », « impl.md ») n'est pas une promotion, elle ne serait écrite nulle part ; elle sort de `promotions`, la gate reste ouverte même sans autre changement et le dit (alerte ⚠, puce « N mal rangées », ligne « ⚠ Écrite nulle part » dans l'essentiel) pour que tu demandes des Changements. Trois promotions au plus (`MAX_PROMOS`, la règle 8 du prompt). Sans fiche à réécrire, le verdict commence par « Aucune fiche ne change, 0 leçon à valider » (la bulle du marchand lit toujours le compte), la question et le bouton Approuver le disent aussi (« aucune fiche n'est réécrite ») [src: file: workflows/memoire.py:vers_fiche].
- `consolide` a une seconde tentative (`retry.max_retries` 1) : un échec de l'agent (erreur du fournisseur, filtre du modèle) après des Changements mettait le run en `Failed`, et les retours du jour, déjà au journal, ne revenaient plus qu'en « déjà vus » [src: file: workflows/templates/memoire.json:63].
- `applique` réécrit les fiches, garde les précédentes dans `versions/<horodatage>/` (30 validations au plus) [src: file: workflows/memoire.py:322].
- La gate attend jusqu'à 72 h (`guards.timeout_seconds`) : Kronn coupe un run au bout de 2 h par défaut, la proposition de 22 h serait perdue avant le matin, et celle du vendredi soir doit tenir jusqu'au lundi. `concurrency_limit` 1 : tant qu'une gate est ouverte, le soir suivant ne lance pas de second run ; les retours qu'il aurait relevés le sont au passage d'après (rien n'entre au journal sans relevé).
- Les deux gates s'affichent sur la page comme toute gate (relevé `gates_snapshot.py`, tous les workflows actifs qui ont une étape Gate) [src: file: workflows/gates_snapshot.py:40].

## Le rejeu qui apprend (Palpatine)

- **Relevé** (`faits_rejeu`) : les fichiers `<rejeu.dossier>/<ticket>/<run>.json` écrits par `rejeu.py range` ([rejeu](rejeu.md)), hors jeu témoin (`jeu == "temoin"` : il mesure, il n'apprend rien) et hors rejeu à angle imposé (champ `angle`, [rejeu](rejeu.md)), finis dans les 60 jours ; chaque écart du juge qui porte une `lecon` devient un fait, source « ⚡ <ticket> · <cause> », id stable (run, rang, leçon : une fois au journal). `acceptable` n'est jamais retenu. `ticket_vague` : fait du workflow `ticket` (poste `redaction`), dans la proposition classique. `choix_agent` et `convention` : fait du workflow `impl` (poste du juge s'il en donne un connu), dans une section à part du dossier de l'agent (« Leçons du rejeu de Palpatine »), et dans `rejeu.json` du dossier de la mémoire. `memoire.py` reçoit toute la config, `rejeu.dossier` compris (pas de part comme la chaîne) [src: file: workflows/memoire.py:faits_rejeu] [src: file: tools/templates.py:script_code].
- **Agent** : il rend ces leçons dans le champ facultatif `rejeu` (`{lecon, poste, source}`, la source recopiée du relevé), jamais dans `fiches` [src: file: tools/memoire_prompt.md:11].
- **propose** : garde les leçons de `rejeu` dont la source est une leçon du relevé de ce run (sans le champ, ou agent illisible : les leçons du juge telles quelles, avec un avis « non fusionnées » montré en alerte aux deux gates, car les Changements de la gate boss refont aussi le rejeu), retire celles déjà dans la fiche `impl`, écrit `a_valider` de `<rejeu.dossier>/lecons.json`, et annonce dans la gate boss une ligne « ⚡ **Rejeu de Palpatine** · N leçons à valider ensuite » (le second parchemin du marchand de sable). Rien pour la gate boss mais des leçons du rejeu : code 4, Goto `propose_rejeu`.
- **propose_rejeu** : le message de `boss_rejeu` (« 🟢 N LEÇONS DU REJEU · Mémoire du soir · rejeu de Palpatine », « N leçons à valider » dans le verdict, lu par la bulle du marchand ; des puces : la fiche impl +N, le nombre de leçons avant et après, les tickets rejoués ; l'essentiel, une ligne par ticket rejoué ; puis le diff de la fiche impl, ouvert, avec les leçons en entier telles qu'`applique_rejeu` les écrira : même choix des lignes, `rejeu_ajout`) ; écrit `passage.json` (ce run a ouvert la gate du rejeu). Rien : code 3, fin.
- **applique_rejeu** : ajoute les leçons validées à la fiche `impl` (« - [poste] … », sans doublon, dans la limite de 40 ; la fiche d'avant dans `versions/<horodatage>-rejeu/`), les passe dans `validees` (avec `le` et `run`, 300 au plus), vide `a_valider`.
- **Changements** à `boss_rejeu` : retour à `consolide` avec le message ; `propose` voit dans `passage.json` que la gate du rejeu s'est déjà ouverte dans ce run et saute la proposition classique (code 4), qui ne revient pas.

### Pourquoi boss, applique, puis boss_rejeu

Kronn arrête le run sur un « Rejeter » : la décision `reject` met le run en `Failed` et n'exécute plus aucune étape ; aucune option de gate ne continue après un refus (une gate n'a que `gate_request_changes_target`, la cible des Changements) [src: url: https://github.com/DocRoms/Kronn/blob/main/backend/src/workflows/runner.rs] (`resume_run`, `GateDecision::Reject`) [src: url: https://github.com/DocRoms/Kronn/blob/main/backend/src/models/workflows.rs] (champs `gate_*` d'une étape). Le modèle de la mise en prod le dit déjà (« Rejeter ferait finir le run en échec ») [src: file: workflows/templates/mep.json:449]. Deux gates à la suite dans un run ne peuvent donc pas être indépendantes ; on s'en approche ainsi :

- la proposition classique est écrite (`applique`) avant que la gate du rejeu ne s'ouvre : rejeter `boss_rejeu` ne défait rien de la mémoire ;
- rejeter `boss` arrête le run avant `boss_rejeu` : ses leçons restent dans `a_valider` ; au relevé suivant (`reportees`), une leçon dont la gate ne s'est jamais ouverte (pas de `passage.json` pour ce run) revient dans la seconde proposition ; une leçon dont la gate s'est ouverte puis n'a pas été validée (rejetée, ou laissée jusqu'au bout des 72 h) est jetée. Dans les deux cas `a_valider` est vidé ;
- mettre `boss_rejeu` avant `boss` ne réglait rien (le refus de l'une aurait jeté l'autre, dans l'autre sens), et deux workflows séparés coûtaient un second agent chaque soir.

### `<rejeu.dossier>/lecons.json` (lu par la page « Rejeu · bilan »)

```
{"a_valider": {"run": "<id du run mémoire>", "le": "<iso>", "lecons": [{"ticket", "cause", "lecon", "poste" (facultatif), "source"}]} ou null,
 "validees": [{"le": "<iso de la validation>", "ticket", "cause", "lecon", "poste", "source", "run"}]}
```

Écrit par `propose` (a_valider, null s'il n'y a rien du rejeu), `applique_rejeu` (validées) et `releve` (a_valider vidé) ; écriture atomique (`_lib.write_json`). Un lecteur ne compte `a_valider` comme en attente que si son run est encore actif dans Kronn.

## Qui lit quoi (`workflows/_memoire.py`)

Recopié au rendu dans les scripts qui l'importent (`LIB_IMPORT` de `tools/templates.py`). `memoire_texte(workflow, poste)` rend la fiche commune puis celle du workflow, au plus `MEM_MAX` caractères (coupé à une leçon entière) ; une ligne `- [poste] …` ne va qu'à ce poste ; sans poste, toutes les lignes [src: file: workflows/_memoire.py:41].

| Workflow | Où la mémoire entre | Poste |
|---|---|---|
| ticket | `ticket.py poste` : section « Mémoire de l'équipe », à la place des retours bruts de `lecons()` (gardés tant que la fiche est vide) | recherche, redaction, critique [src: file: workflows/ticket.py:747] |
| impl | `chaine.py entree`, après les retours de l'humain ; pour les contrôles en parallèle, `chaine_controles.py missions` (contexte commun : les leçons sans poste, et celles des seuls contrôles lancés) | le poste de l'entrée (cadrage, code, tests, livraison) ; règles, sécurité, perf, besoin, doc [src: file: workflows/chaine.py:431] [src: file: workflows/chaine_controles.py:memoire_controles] |
| revue | `review.py poste` (contexte, docs, lecture, securite) ; l'avis la lit dans `.review-context.json`, section `---MEMOIRE---` | le poste ; `avis` [src: file: workflows/review.py:304] |
| correction | `pr_update.py fix_prepare`, fin de la sortie (prompt de l'agent fix, et du poste 💬 retours de la chaîne) | aucun : toute la fiche [src: file: workflows/pr_update.py:560] |

## Un run qui plante ne perd rien

- `releve` range les faits nouveaux dans `<memoire.dossier>/attente.json` (`{run, faits}`), pas au journal. `propose` les passe au journal (`traites`), une fois la proposition de l'agent lue, « rien à changer » compris. Un run mort avant : ils sont relus au relevé suivant, même si leur source a été purgée. Les lignes d'un journal d'avant comptent comme traitées [src: file: workflows/memoire.py:traites].
- Proposition illisible : les retours reviennent ; les leçons du rejeu, elles, vont à leur gate telles quelles.
- Leçons du rejeu reportées (`reportees`) : `a_valider` de `lecons.json` reste en place jusqu'à ce que `propose` le remplace.
- Une gate rejetée n'est pas un plantage : `propose` est passé, les retours sont traités.

## Le marchand de sable (`page/src/49-marchand.js`)

Invité commun (`team/guests.json`, `on: "memoire"`), planche `sprites/common/marchand/` (recette `marchand` de `sprites/heralds.py` : calques LPC, écharpe dessinée par `echarpe()`) ; son ours et son nuage sont des cartes de pixels dessinées par la page (`SAND_BEAR`, `SAND_CLOUD`) [src: file: page/src/49-marchand.js:1].

- `sandmanState` : présent tant qu'une gate du workflow `Le Bureau · mémoire du soir` est ouverte (`boss` ou `boss_rejeu`) (`GATES`, relevé `gates_snapshot.py`), sinon `off` avec `cloud: true` (il repart par la porte sur son nuage, l'ours avec lui : sans `cloud`, il en descendait et repartait à pied, seul). Une halte par îlot (`sandStops`, en haut de l'îlot, au bout de sa table ; sinon à côté de la place du milieu ; en commençant par le bout le plus proche de la porte, `EXIT`, sinon la loupe figeait la scène le temps de sa traversée), dessiné devant tout (tri de profondeur de `41-render.js`), `SAND_STOP` (90 s) chacune, en boucle. État `gate`, `cloud: true` (de face au repos même en route, `frameFor` : c'est le nuage qui avance ; dessiné `SAND_LIFT` px plus haut, l'ours et le nuage par `drawSandman`, appelé par `drawChar`), bulle « 🧠 3 · ⚡ 2 à valider » (ou une seule partie : « 🧠 3 leçons à valider », « ⚡ 2 leçons à valider ») avec `hot` (le morceau en rouge, `drawOverlay`).
- Les nombres : `sandCounts(g)` ; `sandLessons` lit « N leçons à valider » dans la gate boss, l'alerte « ⚡ Rejeu de Palpatine · N » annonce les leçons du rejeu (en gras avant la carte de décision : les deux se lisent) ; la gate du rejeu (`gate: "boss_rejeu"`, ou message « … LEÇONS DU REJEU · » ou qui commence par ⚡, `sandIsRejeu`) n'a que celles-là.
- Les parchemins (`scrolls`, dessinés par `drawSandman` à sa gauche, sur le nuage) : `SAND_SCROLL` (cachet violet, la mémoire) tant que la gate boss attend, `SAND_SCROLL_R` (cachet rouge, petit éclair) tant que des leçons du rejeu attendent ; celui d'une gate décidée disparaît.
- `sandRejeuLessons()` : les leçons du rejeu à valider, lues en direct dans la gate ouverte du marchand (celle du rejeu, ou l'annonce de la gate boss), 0 sinon ; la fiche de Palpatine les montre en priorité, avant `REJEU_SUM.lecons.a_valider` [src: file: page/src/49-marchand.js:sandRejeuLessons].
- Les gates sont les siennes : `c.wf` et `run` (sa carte dans sa fiche), `sandmanOwns` (tout le workflow) dans `loneGates` (jamais orphelines chez le boss), comme `postmanOwns` du facteur [src: file: page/src/55-actions.js:121].
- Son cron : `cronGuest` (32-familles.js) le range dans Équipe › Agents, famille « Au quotidien », si `CFG.workflows.memoire` est posé ; sa fiche a « ⏰ Son programme » et « ↻ Passer maintenant », gate ou pas (jamais en mode TV). Il reste un invité : ni bureau, ni place sur le plan sans gate. Ses runs entrent dans les instantanés (`AGENT_CRONS`, `workflows/_lib.py`). Dernier run du jour en échec : « En panne » sur sa tuile (`sandFailed` ; une gate rejetée n'en est pas une).
- 🧠 : icône pixel de `PIX_ICONS` (46-icones.js), dessinée à la place de l'emoji dans toute toile. Galerie (`SCENE_DEMO.flag = 'memoire'` : 3 leçons et 2 du rejeu, les deux parchemins), loupe (`loupeKind` : `sand`), fil (`feedLifeEvents` : « arrive sur son nuage : 3 leçons à valider, puis 2 leçons du rejeu à valider », puis « 2 leçons du rejeu à valider » à l'ouverture de leur gate), légende du RDC (Invités), capture `marchand` de `tools/shots.py`.

## Réglage `memoire` (`bureau.config.json`)

`actif` (false : ni relevé ni lecture, cron pas créé), `workflows` (ceux qui lisent leur fiche et dont les retours sont relevés ; défaut les quatre), `dossier`, `heure`. Propre à chaque installation : pas dans le pack (`assemble.merged` ne le fusionne pas). Les scripts de la chaîne et de la revue ne reçoivent qu'une part de la config : `memoire` est dans `CHAINE_CFG` et `REVIEW_CFG` [src: file: tools/templates.py:294].

## Limites et pièges

- `chaine.py` rendu est proche de la limite d'un argument (128 Kio) : `_memoire.py` reste court, sa doc est en commentaires (retirés au rendu) [src: file: tools/templates.py:296].
- Un « Rejeter » arrête le run (Kronn) : voir « Pourquoi boss, applique, puis boss_rejeu ». Les leçons du rejeu d'une gate restée ouverte jusqu'au bout des 72 h sont jetées comme rejetées.
- Rien n'est appris d'un retour qui n'est gardé nulle part : un « Rejeter » sans « Changements » à la gate de « corriger », une remarque faite hors Kronn.
- Un run qui échoue après le relevé (agent en échec deux fois) : ses retours sont au journal, le soir suivant ne les donne plus à l'agent que comme « déjà vus » ; les leçons du rejeu, elles, reviennent (`reportees`). Rejouer alors la proposition à la main : `memoire.py propose <run>` (la sortie de l'agent sur l'entrée standard), puis `applique`, `propose_rejeu <run>`, `applique_rejeu <run>`.
- L'agent ne voit que des textes : il peut généraliser à tort. La gate est le garde-fou ; un mauvais apprentissage se défait en rejetant, ou en remettant une fiche de `versions/`.
- Mesurer l'effet : « Chaîne · bilan », « Rédaction · bilan » et « Retours · bilan » classent déjà les retours par cause ; une cause qui ne baisse pas après une leçon dit qu'elle ne sert pas.
