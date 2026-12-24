# Tableau des départs

Ce qui tourne sur **DEV**, **STG** et **PRD**, pour tous les projets suivis, d'un coup d'œil. Un panneau d'aéroport pend au mur du bureau ; un clic ouvre le tableau complet.

![Le panneau des départs au mur de la cafétéria](../img/departs-panneau.png)

## Le panneau, sur le plan

- Les **mises en prod**, la plus récente en haut : le projet, la version en prod, et l'heure du départ s'il a eu lieu aujourd'hui, sinon le jour (JJ/MM).
- Trois projets à la fois ; le panneau passe aux suivants toutes les 5 secondes, en lettres qui défilent comme dans un hall d'aéroport. Les points en bas disent sur quelle page on est.
- Au survol, une infobulle ; au clic, la fenêtre « Tableau des départs ». En relecture de la journée, une mise en prod d'après l'heure rejouée n'est pas encore partie.

Le panneau est un objet **facultatif** du plan : le rectangle `objects.departs` (`x`, `y`, `w`, `h`, en pixels ; 150 × 50 conviennent). Le plan type n'en a pas ; le plan d'une équipe le place où il veut, par exemple à la place de l'horloge de la cafétéria (horloge et employé du sprint décalés à droite de la porte).

## La fenêtre

![Les tuiles des projets, et la fiche du projet choisi](../img/departs.png)

Une **tuile** par dépôt suivi (`github.repo` puis `github.deploys`), le dernier qui a bougé en premier :

- le logo du projet, son nom et sa version en prod ;
- en étiquette, **l'âge de la prod** : « 12 j en prod », en jours du calendrier, ou « En prod ce jour » ;
- un carré par env : **jaune**, il a bougé aujourd'hui ; **vert**, il est plus récent que la prod ; **gris**, rien de neuf ; **gris foncé**, rien de déployé.

Un clic sur une tuile ouvre sa **fiche**, à droite (au-dessus sur un petit écran) :

- la version en prod dans la bulle, liée à sa release sur GitHub, sa date et qui l'a déployée ;
- pour STG et DEV, ce qui y tourne : la clé du ticket, liée à Jira, et sa PR à côté quand le Bureau la connaît ; une branche sans ticket est liée à la branche sur GitHub, une version à sa release ;
- qui l'a déployé (son avatar s'il est dans l'équipe) et quand : l'heure si c'est aujourd'hui, sinon le jour ;
- **« DEV ↗ », « STG ↗ », « PRD ↗ »** quand l'adresse de l'env est connue : un clic ouvre l'env lui-même, même si on ne sait pas ce qui y tourne.

Le **logo** est celui des cartes Teams de mise en prod : la clé `mep.logo` du dépôt, un PNG du pack d'équipe (48 px, 20 Ko au plus). Il donne aussi sa couleur au décor de la fiche. Sans logo, la tuile porte les initiales du projet. Il est posé dans la page à la publication : après un changement de logo, republier la page.

Les adresses se donnent une fois, dans la config locale (`bureau.config.json`) : une clé `urls` à côté du dépôt principal (`github.urls`) ou d'un dépôt suivi (`github.deploys[].urls`), avec `dev`, `stg` et `prd`, en `https://` ou `http://` (envs internes). Un env sans adresse n'a pas de bouton. Un projet qui n'a pas tous les envs le dit avec la clé `envs` (par exemple `["stg", "prd"]` sans DEV) : l'env absent n'a pas de carré sur la tuile et la fiche dit « pas de DEV », même si un vieux déploiement le nomme encore, et le mode TV n'en a pas la ligne. Ces adresses servent aussi au Mur Kanban : sur la carte d'un ticket, la pastille 🧪 DEV ou 🎭 STG d'une branche déployée mène à l'env, et dans la fiche, la marque de l'env de sa PR aussi.

```json
"github": {"repo": "acme/site", "urls": {"dev": "https://www.dev.acme.com/", "stg": "https://www.stg.acme.com/"},
           "deploys": [{"repo": "acme/api", "urls": {"stg": "http://api.stg.acme.internal/"}, "…": "…"}]}
```

Ce qui tourne sur un env, c'est son **dernier déploiement réussi** : un essai annulé ou en échec ne change rien. La fenêtre suit les données (relues chaque minute).

## En mode TV

![« Les envs » au bout de la colonne qui défile](../img/tv-envs.png)

Au bout de « Qui fait quoi » (après l'équipe et les agents), le bloc **Les envs** : trois lignes par projet (DEV, STG, PRD), la clé du ticket plutôt que la branche, et qui a déployé. Le défilement automatique y passe à chaque tour.

## D'où viennent les données

Le cron live (chaque minute) relit déjà les workflows de déploiement de GitHub Actions de chaque dépôt suivi, avec un ETag (GitHub répond 304 tant que rien ne bouge) : le tableau n'ajoute **aucun appel**. Il publie `departs` dans le dataset `live` :

- **DEV** et **STG** : le dernier run réussi du workflow hors prod (`staging_workflow`, ou le workflow du réglage `deploy`) dont le titre nomme l'env (`dev` ; `stg` ou `staging`), hors nom de la branche ; 20 runs lus ;
- **PRD** : le dernier run réussi du workflow de prod (`prod_workflow`) dont le titre porte une version ;
- la valeur : la version quand le titre en porte une et pas la branche, sinon la branche, sinon l'image de test nommée dans le titre (« dev_DM-12-2 »).

## Couleurs

Le panneau au mur a ses propres couleurs, des variables `--dep-*` de la feuille de style (fond, bandeau, nom, version en prod, quand). Le thème d'un pack les surcharge (par exemple un bandeau à la couleur de l'équipe et les versions en prod en jaune). La fenêtre suit le thème de la page, comme celle de l'équipe.
