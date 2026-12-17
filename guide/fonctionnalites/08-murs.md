# Murs du bureau

Les objets du plan sont cliquables, et une règle dit où ils s'ouvrent :

- **Pour consulter**, la fiche, dans le tiroir à droite, le plan reste visible : mises en prod, Employé du sprint, post-it des crons, Fiche de paie, boîte aux lettres, console Support, canard. Échap ramène à la vue d'avant, puis ferme le tiroir.
- **Pour gérer, ou quand il faut de la place**, une fenêtre : Mur Kanban et calendrier (fenêtre large), Mes pages Kronn, Mes todos, Ajouter un agent. L'infobulle le dit (« ↗ s'ouvre en fenêtre ») ; Échap, × ou un clic à côté la referme.
- **Une seule fenêtre, partout** : toutes (celles du RDC, le Kanban d'un bureau du 3e, le digicode, les cartes Kronn) ont la même barre de titre, avec « Échap pour fermer » et × au même endroit ; seul leur contenu défile, sous la barre. Une seule est ouverte à la fois. Au clavier, le focus arrive sur le premier élément de la fenêtre (le champ quand il y en a un), Tab et Maj+Tab restent dedans, et à la fermeture il revient où il était ; le reste de la page attend.
- **Les actions Kronn** (lancer, relancer, valider…) s'ouvrent toujours dans la même fenêtre, avec ce que tu lances et les étapes (voir [Fiches](07-fiches.md)).

| Kanban du sprint | Planning des crons | Mises en prod du jour |
| --- | --- | --- |
| ![Kanban](../img/kanban.png) | ![Planning](../img/planning.png) | ![Mises en prod](../img/mep.png) |

- **Kanban** (à droite du bureau du boss) : un clic ouvre le mur en grand, dans une fenêtre large. En haut, une barre de personnes (portrait, prénom, nombre de tickets) : un clic filtre les colonnes sur ses tickets (ceux de sa fiche : la testeuse voit aussi ce qui attend en test), « Tous » revient au sprint entier, « Non assigné » montre les tickets sans personne. Une colonne par état Jira, une carte par ticket (priorité, clé, composant, titre, points, personne), 7 par colonne puis « + N autres » pour la déplier. Les cartes suivent **l'ordre du board Jira** (lu par le cron équipe sur l'API du board : la priorité d'abord si le filtre du board le dit, puis le rang), le plus prioritaire en haut ; la priorité Jira est en chevrons devant la clé, comme dans Jira (deux rouges : très haute, un orange : haute, = : moyenne, un bleu : basse, deux gris-bleu : très basse), et la fiche du ticket la dit avec son rang dans la colonne (« Priorité Haute · 1er de la colonne En cours »).

![Le Mur Kanban dans l'ordre du board, avec la priorité de chaque ticket](../img/kanban-priorite.png)
 Un ticket ouvre sa fiche dans un **volet**, à droite des colonnes : la même fiche que partout (PR, chaîne des agents, actions), la carte encadrée dans sa colonne. Les colonnes passent en cartes compactes et « Déployé » se replie en bande (un clic ferme le volet). Un lien du volet ouvre l'autre fiche dedans (sa PR, son ticket), « ← » revient ; × ou Échap ferme le volet, Échap encore la fenêtre. Un portrait d'agent dans le volet ouvre sa fiche dans le panneau (la fenêtre se ferme, « ← Mur Kanban » la rouvre telle quelle). Un lien vers un ticket ou une PR, où qu'il soit sur la page, ouvre aussi le Kanban, filtré sur la personne qui a le ticket ou sur l'auteur de la PR ; une PR qui ne cite aucun ticket du sprint (« Ses autres PR ouvertes » d'une fiche) s'ouvre dans le volet avec l'étiquette « PR sans ticket dans le sprint », sans carte encadrée.

![Le Mur Kanban filtré sur une personne](../img/kanban-personne.png)

Un ticket **réouvert** (statut `jira.flow.reopened`, « Reopen ») reste dans « En cours », comme dans Jira, mais sa carte porte une pastille rouge **« ↺ Réouvert »**, un liseré rouge et un fond rosé : on le repère d'un coup d'œil, en vue compacte comprise.

![Deux tickets réouverts dans la colonne En cours](../img/kanban-reouvert.png)

Un ticket qui **traîne** dans sa colonne se couvre d'une **toile d'araignée** : plus de 3 jours en revue, en test ou à déployer, plus de 10 jours en cours. Elle grandit avec le retard : un coin au seuil, la moitié de la carte au double, la carte entière au-delà de 60 jours, avec son araignée, et la carte se ternit. La carte porte aussi **« 🕸 N j »** ; au survol : « Dans « En cours » depuis 181 j (seuil 10 j) ». Les jours se comptent depuis le dernier changement de statut dans Jira, pas depuis la dernière modification du ticket (qu'un passage de sprint réécrit), à l'heure affichée : en rejeu, la toile est celle de ce moment-là. « À faire » et « Déployé » n'en ont jamais. Pour d'autres seuils : `ui.stale` dans la config ou le pack, en jours par colonne (`{"doing": 10, "review": 3, "test": 3, "deploy": 3}`).

![Trois tickets qui traînent : 6 j et 12 j à déployer, 181 j en cours avec son araignée](../img/kanban-traine.png)

Sous chaque carte qui a une **PR ouverte** (la prête plutôt qu'un brouillon, puis la plus récente), une rangée de pastilles : son numéro et l'état de sa **CI** (✓ verte, ✗ en échec, ⏳ en cours), **✎ brouillon** ou l'état de sa review (👀 à relire, 💬 à corriger, 👍 approuvée), **⛔ conflit**. Dessous, ce qui est **déployé**, toutes les PR du ticket confondues : une rangée par projet (son nom quand l'équipe suit plusieurs dépôts), avec les envs où tourne une de ses branches (**🧪 DEV ↗**, **🎭 STG ↗**, un lien vers l'env quand son adresse est connue, voir le [tableau des départs](21-departs.md) ; ⏳ pendant le déploiement : celui du bouton « 🚀 Déployer la branche ») et **🌿 env ↗**, le lien direct vers l'env de branche quand il est prêt (« 🌿 #n ↗ » quand plusieurs PR du projet en ont un). Rien de déployé : pas de rangée. Dans le volet du ticket, chaque PR montre les mêmes infos (la marque de l'env devient un lien vers lui) et l'adresse complète de l'env de branche, avec l'heure où il a été prêt.

![Les pastilles de PR sous les cartes : CI, review, DEV, STG et env de branche](../img/kanban-pr-env.png)

![Dans le volet : la PR du ticket, sa CI, DEV depuis 2 h et l'adresse de l'env de branche](../img/kanban-volet-env.png)

L'adresse de l'env de branche est relevée par le cron équipe dans les commentaires de la PR, seulement si elle porte le label d'env et que le pack donne son motif (`env.url`, une expression régulière : `"https://www\\.[a-z0-9-]+\\.preview\\.example\\.com"`) ; seule l'adresse est lue, jamais le reste du commentaire (souvent des mots de passe).

| Volet d'un ticket | Sa PR, dans le volet |
| --- | --- |
| ![Le volet d'un ticket](../img/kanban-volet.png) | ![La PR du ticket, « ← DM-7637 »](../img/kanban-volet-pr.png) |

![Une PR sans ticket dans le sprint, ouverte depuis la fiche de son auteur](../img/kanban-volet-pr-seule.png)
- **Prochains crons en post-it** (au fond de la salle Serveurs, entre les deux baies) : un post-it par cron à venir, les trois prochains de la journée (hors crons horaires), de la couleur de l'agent, avec l'heure dessus. Quand le cron a tourné, son post-it tombe et le suivant prend sa place. Au survol, la liste en clair (heure, agent) ; un clic ouvre le planning : les prochains crons de la journée et ceux déjà passés.

![Prochains crons en post-it, survolés](../img/postit-crons.png)

- **Calendrier de l'équipe** (au mur du bureau du boss, à gauche de son fauteuil) : un petit calendrier mural, affiché quand le planning des absences est branché ; un clic ouvre, dans une fenêtre large, qui est là cette semaine et la suivante, côte à côte. Voir [Absences et télétravail](14-absences.md).
- **Écran du plateau TV** : chaque mise en prod (release, staging, production) avec ses liens GitHub ; confettis quand elle arrive en prod, et le héraut des mises en prod qui vient féliciter l'auteur sur la scène (voir [le plan](01-plan.md)). Plateau fermé le vendredi et le week-end. Une mise en prod lancée à la main sur GitHub apparaît en moins d'une minute : les déploiements sont relus chaque minute par une requête conditionnelle, que GitHub ne décompte pas tant que rien ne bouge.
- **Employé du sprint** (mur de la cafétéria) : le plus de points déployés. Sa fiche s'ouvre sur sa scène : le premier sur un socle doré marqué « 1 », sous les confettis, ses points et ses tickets dans la bulle, l'étiquette « 🏆 N° 1 ». Dessous, le classement : une ligne par personne, médaille or, argent, bronze, son portrait, ses tickets et ses points ; un clic ouvre sa fiche.

![Fiche de l'employé du sprint : la scène du premier et le classement](../img/employe-sprint.png)
- **Enveloppe de paie** : la fiche de paie des agents.
- **Écran mural « Mes pages Kronn »** (au mur de la salle de réunion, à la place du tableau blanc) : tes autres pages Kronn, quatre miniatures à la fois (elles défilent s'il y en a plus) et une case « + ». Un clic ouvre la fenêtre « Mes pages Kronn » : une carte par page (miniature, titre, dernière mise à jour) qui l'ouvre dans un nouvel onglet de Kronn, un **×** pour la retirer de l'écran, et **+ Ajouter une page** (la liste de tes pages Kronn qui n'y sont pas encore). Ajout et retrait passent par une carte Kronn, comme les agents : un clic sur × ou sur « Ajouter » replie la grille et montre la page concernée, les trois étapes et, juste dessous, la carte Kronn ; le bouton a copié un **code page**, à y coller (workflow « Le Bureau · pages », 0 token), puis Lancer. « ↩ Annuler » referme la carte ; après le lancement, « ↩ Retour à mes pages » ramène la grille, déjà à jour. La case « + Ajouter » de la grille ouvre directement la liste des pages. La liste est rangée dans la page (dataset `pagelist`), sans republier : l'écran mural et la fenêtre suivent tout de suite, et le même workflow refait aussitôt les miniatures (« ⏳ Miniature en cours… » en attendant, une dizaine de secondes). La liste de départ est celle de l'installation (clé `boss_pages` de `bureau.config.json`). Les miniatures sont refaites seulement quand une page change, avec Chrome ou Chromium, réduites par Pillow (macOS ou Linux) ; sans Chrome, les cartes restent sans image. Quand un agent de page la met à jour (il est alors en salle de réunion, devant l'écran), sa page reste dans la dernière case, encadrée de violet avec un point vert ; au survol d'un agent de page, sa page s'y affiche aussi. Au survol d'une miniature, l'infobulle dit qui la remplit et quand il repasse, et l'agent ressort sur le plan. Rien en mode TV : ce sont tes pages. L'ordinateur du bureau du boss redevient un écran ordinaire.

![L'écran mural de la salle de réunion](../img/mur-pages.png)

![Mes pages Kronn, depuis l'écran mural](../img/pages-boss.png)

![Retirer une page : l'écran de validation](../img/pages-validation.png)

## Rafraîchir une page

Sous chaque carte de la fenêtre Mes pages Kronn, **↻ Rafraîchir** relance les workflows qui remplissent la page, sans attendre leur prochain passage. Sous le bouton, l'état du jour : **✓ Rafraîchie à 10:42**, **✗ Échec à 10:42**, ou **⏳ Rafraîchissement en cours depuis 10:58** (bouton grisé quand tous ses workflows tournent déjà).

![Mes pages Kronn : « ↻ Rafraîchir » et l'état du jour de chaque page](../img/pages-rafraichir.png)

Le bouton ouvre un écran, comme × et 📽 : une ligne par workflow de la page, avec

- son **coût** : **0 token**, ou pour un agent IA **🤖 IA · ~48 k jetons par run**, la moyenne des 7 derniers jours de la fiche de paie et son équivalent en dollars (« coût par run pas encore connu » sans run sur la semaine) ;
- son déclencheur (automatique ou manuel) et, s'il lance un sous-workflow, lequel ;
- son **dernier run** (heure, ✓ ou ✗) ;
- **↻ Relancer**, qui ouvre la carte Kronn du workflow de relance du Bureau (le même que « ↻ Relancer » de la Fraîcheur), puis Lancer. Pas de bouton pour un workflow qui tourne déjà (⏳ En cours) ni pour un workflow qui demande une saisie (à lancer depuis Kronn).

![Rafraîchir une page à deux workflows, dont un agent IA](../img/pages-rafraichir-ecran.png)

Les workflows d'une page sont ceux qui y publient (Kronn le sait, `GET /pages/{id}/workflows`), relevés chaque heure avec la miniature (`workflows/pages_snapshot.py`, champ `feeds`). Une page remplie par un sous-workflow (lancé pour chaque PR, par exemple) propose à sa place les workflows qui le lancent. La miniature suit au passage suivant de la fiche de paie.

## Projeter une page en TV

En mode TV, l'écran mural laisse la place à un **vidéoprojecteur** : posé sur la table de la salle de réunion, il projette sur une toile tendue devant le tableau blanc les pages cochées **📽 Projeter en TV** dans la fenêtre Mes pages Kronn, une toutes les 6 secondes (les points sous la toile disent laquelle). La salle passe dans la pénombre, le faisceau va du projecteur à la toile.

![Le vidéoprojecteur de la salle de réunion, en mode TV](../img/projecteur.png)

- **Ce qui est projeté** : le **chiffre clé** de la page, lisible de loin (son titre court, le chiffre en grand, ce qu'il compte, une barre). Sans chiffre, le haut de sa miniature et son titre.
- **En veille** dès que quelqu'un est dans la salle (une réunion, la scène d'un ticket réouvert…) : la toile remonte, le faisceau s'éteint, le voyant du projecteur passe à l'orange. Il reprend quand la salle se vide. Pendant le daily, le planning et la rétro, la TV montre ses scènes à la place du plan.
- **Cocher ou décocher** passe par une carte Kronn, comme l'ajout et le retrait (code page à coller). Hors mode TV, rien ne change : l'écran mural et ses miniatures.

![Mes pages Kronn : projeter en TV, et le chiffre de chaque page](../img/pages-projeter.png)

Sous chaque page, la fenêtre dit ce que la toile montrera : **📊 55 % blocks migrés** et son titre court, ou **pas de chiffre** (en orange, « ⚠ projetée en miniature », si la page est cochée), avec **ⓘ Comment ?** qui ouvre l'aide.

**Donner un chiffre à une page** : c'est la page qui le publie, dans un champ `kpi` d'un de ses datasets, rempli par le cron qui la met à jour. Le Bureau le relève chaque heure avec la miniature (`workflows/pages_snapshot.py`).

```json
"kpi": { "value": "55 %", "label": "blocks migrés", "pct": 54.9, "color": "#3fbf6a", "short": "Migration blocks" }
```

| Champ | Rôle |
|---|---|
| `value`, `label` | le chiffre et ce qu'il compte (obligatoires ; 16 et 40 caractères au plus) |
| `pct` | la barre, de 0 à 100 ; sa couleur : `color` (`#rrggbb`) |
| `parts` | à la place de `pct`, une barre en plusieurs couleurs : `[[45, "#3fbf6a"], [24, "#e0a020"], [16, "#e0614f"]]` (6 parts au plus) |
| `short` | le titre sur la toile, 18 caractères au plus (sinon le titre de la page, coupé) |

Exemples : un pourcentage (`"55 %"`, `pct`), un compteur (`"31 PR"`, `"relues, 7 j"`, `parts` par verdict).
