# Temps gagné par l'IA

Sur un ticket terminé, un commentaire qui dit combien de temps l'IA a fait gagner, estimé d'après ses PR mergées, avec un label de suivi pour les compter. Le Bureau trouve les PR lui-même, sans IA ; une seule étape IA lit leurs diffs et estime ; tu relis le commentaire tel qu'il sera posté.

![Fiche d'un ticket terminé : « ⏱ Temps gagné IA »](../img/temps-gagne-ia.png)

## Phyllis, au RDC

Le modèle est incarné par **Phyllis** (⏳ Temps gagné IA) : elle se met au travail à chaque estimation, que tu la lances ou que la mise en prod le fasse. Sa fiche liste **⏱ À estimer** : tes tickets terminés du sprint qui n'ont pas encore leur label de suivi, six au plus, chacun avec son bouton **⏱ Estimer**. Un ticket estimé quitte la liste au passage suivant du cron équipe.

![La fiche de Phyllis : les tickets à estimer](../img/fiche-phyllis.png)

À ne pas confondre avec Angela et son [temps passé IA](45-temps-ia.md) : elle fait le récap du sprint, Phyllis un ticket à la fois.

Elle arrive d'office à la publication quand le modèle est installé. Si un de tes agents porte déjà ce workflow (`agents[].wf` de la config), il le garde, et c'est sa fiche qui a la liste.

## Le lancer

- **Depuis la fiche de Phyllis** : **⏱ Estimer** sur un ticket de la liste, ou **▶ Lancer…**, juste au-dessus, pour le ticket de ton choix : tu écris sa clé (`ABC-123`), le tien ou celui d'un collègue, d'un ancien sprint aussi.
- **Depuis la fiche d'un ticket terminé** (volet du Kanban) : « ⏱ Temps gagné IA », dans « Sur le ticket ». Le bouton est grisé quand le label de suivi est déjà sur le ticket (relu par le cron équipe).
- **En fin de mise en prod** : quand tu réponds « le ticket est terminé » à la dernière validation de la [mise en prod d'une PR](16-mise-en-prod.md), elle lance le modèle sans sa validation (la tienne en tient lieu), attend sa fin (10 min au plus), puis passe le ticket au statut de fin : commentaire, label et points sont déjà dans Jira. Un calcul en échec ou trop long n'empêche pas le statut de fin. En simulation, rien n'est lancé.

La carte Kronn propose deux champs facultatifs :

| Champ | |
| --- | --- |
| PR (si mal trouvées) | `owner/dépôt#12, owner/dépôt#13` : exactement ces PR, sans recherche ni garde-fou |
| Forcer | Oui : reposte même si le label de suivi est déjà sur le ticket |

## Ce qui se passe

| Étape | |
| --- | --- |
| ticket, summary, instance, detail | le ticket dans Jira, puis ses PR dans le panneau Development (API dev-status : la clé d'instance GitHub est lue dans le résumé, « GitHub » seul renverrait une liste vide) |
| discover | sans PR liée dans Jira : recherche GitHub de la clé dans les dépôts suivis (`github.pr_repos`), PR qui la citent dans leur titre ou leur branche ; puis chaque PR par `gh` : état, volume, diff (fichiers générés réduits à leur nom, 60 Ko en tout), l'outil et le modèle qui ont écrit le code, la relecture par un autre modèle, les allers-retours de review |
| estimate | la seule étape IA (`tier: default`, sans outil) : pour chaque PR, le temps sans IA et avec IA, d'après la nature du travail plus que le nombre de lignes, allers-retours de review ajoutés au temps avec IA ; une phrase « ce qui a bien marché », une phrase « ce qui a moins bien marché » ; sa confiance |
| compose | le commentaire au gabarit de l'équipe, en wiki Jira |
| **validation** | le détail par PR, ses allers-retours et le commentaire tel qu'il sera posté : **Approuver** le poste, **Rejeter** n'écrit rien |
| comment, label | le commentaire (API REST v2 de Jira, mise en forme gardée), puis le label de suivi (ajouté, rien n'est retiré) |

Rien n'est écrit dans Jira quand :

- le label de suivi est déjà là (sauf « Forcer ») ;
- aucune PR mergée n'est trouvée : relance avec « PR » ;
- une PR du ticket est encore ouverte : le run donne la liste trouvée ; relance une fois tout mergé, ou avec « PR » = seulement celles à estimer. Une PR fermée sans merge est écartée.

### Outil, modèle et relecture

Pas devinés par l'IA :

- **outil et modèle** : les lignes `Co-Authored-By` des commits des PR (`Claude Opus 5.5 (1M context) <noreply@anthropic.com>` donne « Claude Code » et « Claude Opus 5.5 »), et « Generated with Claude Code » dans la description d'une PR ; sinon les valeurs par défaut du réglage. La mise en prod garde ces lignes dans son commit unique.
- **sans co-auteur IA dans tes commits** (`github.ai_coauthor` à `false`, voir plus bas) : le Bureau retire ces lignes et note à la place l'outil et le modèle dans la description de la PR, en commentaire invisible ; le temps gagné lit cette marque d'abord. Elle porte le nom du co-auteur retiré (« Claude Opus 5.5 »), ou, quand l'agent n'en avait pas mis, l'agent et le modèle de l'étape Kronn, en nom court (« opus »).
- **relu par un autre modèle** : « Copilot » si Copilot a laissé une review, « Claude (revue Kronn) » si le modèle de revue du Bureau en a laissé une (signée « Review automatique ») ; sinon « Non ».

### Allers-retours de review

Comptés par le Bureau, pas devinés par l'IA, pour chaque PR :

- les reviews « changements demandés » ;
- les commits poussés après la première review d'un autre que l'auteur (les merges de la base ne comptent pas ; une branche réécrite par un push forcé n'en garde qu'un, ce compte est alors un minimum) ;
- les passes de [corrections de la PR](07-fiches.md) faites par le Bureau, comptées dans la description de la PR. Avec `jira.review_version_field`, le n° de version du ticket est lu aussi : il l'emporte quand il compte plus de passes que les descriptions.

L'agent lit ces comptes et le texte des changements demandés : chaque aller-retour est du temps avec IA en plus (relire les remarques, corriger, retester), donc le gain baisse. Sans aller-retour, il n'ajoute rien. La validation montre le compte de chaque PR et celui du ticket.

## Réglages

Installation : `python3 tools/install.py` propose le modèle (« Estimer le temps gagné par l'IA », `models.ai_time`, Jira connecté) ; ensuite, chaque mise à jour se fait avec `git pull && python3 tools/upgrade.py`.

Gabarit : `jira.ai_feedback`, dans `bureau.config.json` ou dans `settings.json` du pack d'équipe (la config surcharge clé à clé).

```json
"jira": {"ai_feedback": {
  "label": "feedback_ia", "lang": "en", "title": "AI Usage Feedback",
  "tool": "Claude Code", "model": "Claude Opus 4.8",
  "fields": [["Tool used", "{tool}"], ["Model used", "{model}"],
             ["Were the suggestions challenged by another model?", "{challenged}"],
             ["What went well", "{went_well}"], ["Time saved (estimate)", "{saved}"],
             ["What didn't go well", "{went_wrong}"], ["Additional comments", "{per_pr}"]]}}
```

- `label` : le label de suivi (défaut `temps_gagne_ia`).
- `lang` : `fr` (défaut) ou `en` : langue de « ce qui a bien marché », des heures (`~1,5 h` ou `~1.5h`) et des valeurs calculées.
- `title` et `fields` : le titre en gras, puis une puce par champ `[libellé, valeur]` ; un libellé qui finit par « ? » n'a pas de deux-points. Valeurs : du texte fixe, ou `{tool}`, `{model}`, `{challenged}`, `{went_well}`, `{went_wrong}` (ce que les allers-retours ont fait reprendre, suivi de leur compte ; « Rien » sans aller-retour), `{round_trips}` (le compte seul), `{saved}` (total avec sans IA et avec IA), `{per_pr}` (gain par PR), `{confidence}` (confiance de l'estimation), `{ticket}`, `{ai_points}` (points avec l'IA).
- `tool`, `model` : quand aucun commit ni aucune marque de la PR ne le dit.

### Des commits à ton seul nom

```json
"github": {"ai_coauthor": false}
```

Avec ce réglage, ce que le Bureau commite ou réunit en un commit ne porte plus de `Co-Authored-By` d'un assistant IA (Claude, Copilot, Codex, Cursor, Gemini) :

- le commit de [« 🛠 Corriger »](07-fiches.md) ;
- le commit unique de la publication de la [chaîne d'implémentation](23-atelier.md), même quand la branche n'a qu'un commit ;
- le commit unique de la [mise en prod](16-mise-en-prod.md).

Un collègue en co-auteur et les `Signed-off-by` restent. « Generated with Claude Code » sort aussi de la description de la PR. À la place, la description garde une marque invisible par outil et modèle (`<!-- bureau-ia:outil|modèle -->`), que le temps gagné relit.

Limites : une chaîne réglée sans squash (`impl.squash` à `false`) garde les commits de ses agents tels quels jusqu'à la mise en prod ; les commits que tu fais toi-même avec un assistant, hors du Bureau, dépendent du réglage de cet assistant. Absent ou à `true`, rien ne change.
- `points` (facultatif) : `{"field": "customfield_…"}`, le champ Jira des **points avec l'IA** : l'effort qui reste à un humain quand l'IA aide, à côté des Story Points (l'effort sans IA). Calcul : les Story Points du ticket (`jira.points_fields`, le premier rempli) × heures avec IA / heures sans IA de l'estimation, arrondi à la valeur de Fibonacci la plus proche (0,5, 1, 2, 3, 5, 8…). On garde ainsi l'échelle de l'équipe ; l'IA ne mesure que la part d'effort qui reste. La validation montre le calcul avant l'écriture ; une valeur déjà posée est gardée, sauf « Forcer ». Sans Story Points sur le ticket, ou sans `points`, rien n'est écrit.
