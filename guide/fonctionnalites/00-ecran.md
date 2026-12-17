# L'écran : se repérer

Le Bureau, c'est le plan en plein écran, piloté comme un jeu vidéo. Par-dessus, une barre fine en haut, la carte des étages à droite, une barre d'actions en bas ; le reste (le fil, le Kanban, l'équipe, le temps, les fiches) s'ouvre à une touche, dans des fenêtres pixel posées sur le plan. Les autres pages du guide partent de cet écran.

![Le Bureau à 11 h, la carte des étages dépliée](../img/hud.png)

**En haut, une seule ligne fine** pour cacher le moins de plan possible. À gauche, **la fiche compacte** : ton portrait (un clic, ta fiche), le sprint (avancement en points et jours restants, « Sprint 45 % · J-2 »), les mises en prod du jour (🚀) et, s'il y en a, les agents en panne (☠) ; chacun ouvre son détail dans le tiroir. Au téléphone, elle montre aussi les agents en forme (« Agents 12/14 »).

**« ✋ À toi »**, juste à côté : le nombre de décisions qui t'attendent, tous étages (la même liste que la tuile « À toi »). Un clic la déroule ; à un étage, ce qui t'attend ici passe d'abord (« dont 1 ici »). Une ligne mène à l'étage, la décision ouverte.

| À un étage, « À toi » déroulé | La fiche d'un collègue en tiroir |
| --- | --- |
| ![À toi au 1er étage](../img/hud-toi.png) | ![La fiche dans le tiroir](../img/hud-fiche.png) |

**En haut au centre** : l'heure (point rouge en direct, ambre en rejeu), l'étage (au-dessus du RDC, un clic ouvre le panneau de l'étage), la fraîcheur des données (📡), « 🔍 Chercher » (touche /) et le thème (🎨).

**À droite, la carte des étages** (repliée au premier passage, en pastille 🗺) : un étage par ligne, l'étage affiché en jaune, ses pannes ou ses décisions en étiquette, un voyant vert s'il s'y passe quelque chose. Un clic change d'étage ; sur l'étage affiché, il ouvre son panneau.

**Les notifications**, en bas à droite, deux au plus : ce qui t'attend (« Pour toi », reste jusqu'à ce que tu cliques ×) et le dernier événement du fil, qui s'efface en 9 s.

**La barre d'actions**, en bas : 📰 Fil (F), 🗺 Étages (E), 📋 Kanban (K), 👥 Équipe (Q), ⏪ Temps (H), ☰ Menu (Échap). Un bouton ouvre son panneau au centre, par-dessus le plan assombri ; un second clic, ×, Échap ou un clic à côté le ferme (la barre du temps reste ouverte quand on clique sur le plan : Échap ou H la ferment). Un clic à côté replie aussi la liste « À toi ».

## Les panneaux

- **📰 Le fil (F)** : la journée en journal de bord, « En ce moment » en tête, huit onglets comptés (Tout, ⭐ Important comme le filtre du fil, Équipe, Agents, Tickets, PR, Mises en prod, Toi ; ← → pour passer de l'un à l'autre). Une ligne fait ce que fait le fil (la fiche dans le tiroir, l'étage et son panneau), ⏪ rejoue le moment sur le plan.
- **🗺 Les étages (E)** : une tuile par étage, des Combles (sous cadenas tant que le digicode n'est pas trouvé) au -1 : bureaux occupés, ce qui t'attend, pannes, agents de l'étage, et la vignette de l'étage (tel que tu l'as vu en dernier, ou dessiné à l'ouverture de la carte s'il ne l'a pas encore été). Un clic y va.
- **📋 Le Mur Kanban (K)** : les colonnes du board, un onglet par personne (et « Non assigné »), une carte par ticket (clé, points, composant, titre, portrait, sa PR colorée selon la revue, « ↺ Réouvert ») ; Déployé replié en bande. Un clic ouvre la fiche du ticket dans le Mur, avec ◀ ▶ et « Lancer un workflow ».
- **👥 L'équipe (Q)** : en tuiles (familles, mises en avant sur le plan avec leurs noms comme dans le panneau ; états comptés : au travail, t'attend, en panne, en réunion, absents) puis « Le bureau » (l'Œil, le Balrog, le Nazgûl, le canard, les services, le courrier, les post-it des crons, la paie, le plateau TV, l'employé du sprint, le Support) ; ou en « Qui fait quoi ». Un clic ouvre la fiche.
- **⏪ Le temps (H)** : une barre de replay au-dessus de la barre d'actions : Direct, Rejouer, ±15 min, vitesse, loupe, la frise de la journée à glisser ou cliquer, ses moments forts (mises en prod, réouvertures, tes validations, pannes) et « ⏭ Moment fort ».
- **👁 L'Œil (O, ou un clic sur sa tour, au plan ou dans l'Équipe)**, **☀ le Récap (R)** et **🎬 les Scènes (S)**, ces deux-là aussi depuis le menu pause : la tour et ses parchemins (avec leurs boutons Corriger, Faire relire…), l'écran de fin de journée (compteurs, moments forts, ce qui reste à faire, chaque ligne menant où elle se règle), la galerie des scènes à jouer.
- **🔍 Chercher (/)** : une palette qui descend sur le bureau assombri : tickets, PR, tickets des étages, personnes, agents, pages Kronn, « Aller à un étage » ; ↑ ↓, Tab pour le groupe suivant, Entrée ouvre, ⇧ Entrée montre sur le plan. ⌘K garde la fenêtre classique. Une seule fenêtre à la fois : Chercher ferme le panneau ouvert, et un panneau ou le menu ferment Chercher.
- **🎨 Le thème** : le thème de la page (Darkmode, Newsroom, ceux du pack) et le décor de saison (selon la date, forcé, ou aucun), avec un aperçu et sa palette ; un second clic ou « Appliquer » le pose.

| Fil | Étages |
| --- | --- |
| ![Le fil](../img/hud-fil.png) | ![Les étages](../img/hud-etages.png) |

| Mur Kanban | L'équipe |
| --- | --- |
| ![Le Mur Kanban](../img/hud-kanban.png) | ![L'équipe](../img/hud-equipe.png) |

| Le temps | Chercher |
| --- | --- |
| ![La barre du temps](../img/hud-temps.png) | ![Chercher](../img/hud-recherche.png) |

| L'Œil | Récap |
| --- | --- |
| ![L'Œil](../img/hud-oeil.png) | ![Le récap](../img/hud-recap.png) |

| Scènes | Thème |
| --- | --- |
| ![Les scènes](../img/hud-scenes.png) | ![Le thème](../img/hud-theme.png) |

**Les fiches** s'ouvrent dans un tiroir à droite : un clic sur un collègue, un agent ou un objet du plan (le canard, une boîte aux lettres…), sur une ligne du fil ou d'un panneau. C'est la fiche de toujours, avec ses boutons (valider, relancer, lancer un workflow). Échap revient à la vue d'avant, puis ferme le tiroir. Aux étages, un clic sur un bureau, un agent ou une table ouvre le panneau de l'étage.

**📡 Données en direct** (clic sur la fraîcheur) : chaque source, son dernier relevé, son prochain passage, en retard ou en échec, et « ↻ Relancer » sur celles qui traînent (la carte Kronn de la relance, comme dans la [fraîcheur des données](10-fraicheur.md)) ; puis le diagnostic et l'état de l'installation.

| Données en direct | Le menu pause, les options |
| --- | --- |
| ![Données en direct](../img/hud-live.png) | ![Menu pause et options](../img/hud-menu.png) |

**Le menu pause** (Échap quand rien n'est ouvert, ou ☰) : Reprendre, le Récap du matin (R), les Scènes (S), les Options (thème, loupe, noms sur le plan, mode TV), l'Aide (la légende, « Comment lire le plan » et toutes les touches) et le Mode TV (T). ↑ ↓ pour choisir, Entrée pour valider.

**Le mode TV** (T, ou l'adresse `?tv=1` de l'écran mural) reste l'[écran d'open space](06-mode-tv.md) ; T ou Échap ramène à cet écran.

**Au téléphone**, le plan zoomé, la fiche compacte en haut, la barre d'actions en bas sur une rangée (voir [Téléphone](11-mobile.md)).

| Aide | Téléphone |
| --- | --- |
| ![L'aide du menu](../img/hud-aide.png) | ![Au téléphone](../img/hud-tel.png) |

Le repli des fenêtres est gardé par le navigateur.
