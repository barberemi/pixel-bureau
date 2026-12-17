# Les Combles, l'étage secret

Sous le toit du Bureau, il y a une chambre de geek : l'alphabet de Stranger Things au mur, le bouclier d'Hyrule et le Nimbus 2000, la carte de la Terre du Milieu, un lit Pac-Man, une table de jeu de rôle et une borne d'arcade. Elle n'a pas d'onglet : il faut la trouver.

![Les Combles le soir : l'équipe joue autour de la table et devant la borne](../img/combles.png)

## Trouver l'étage

Un digicode est accroché au mur, juste à côté de l'entrée principale du RDC. Au clic, son pavé s'ouvre dans une fenêtre « Digicode », comme les autres fenêtres du Bureau : quatre flèches et deux boutons, B et A. On tape au clavier (flèches, touches B et A) ou au clic, et chaque touche tapée s'affiche. À la dixième touche, le code est vérifié. Un mauvais code affiche « Accès refusé », et la touche suivante recommence la saisie. Le bon code ouvre une trappe au plafond et monte aux Combles. Échap, × ou un clic à côté referme la fenêtre.

![Le digicode de l'entrée, ouvert, quatre touches tapées](../img/digicode.png)

Le code n'est écrit nulle part dans la page : seule son empreinte y est, pour le plaisir de chercher (ce n'est pas une sécurité).

Trois indices, tant que l'étage n'a pas été trouvé :

- la diode du boîtier clignote ;
- une fois par jour, une minute, le canard en plastique dit quelque chose ;
- un post-it est posé sur le bureau du boss, entre l'écran et le clavier : son survol le lit.

Une fois trouvé, l'étage **🕹 Combles** s'ajoute en haut de la carte des étages, et sa tuile de 🗺 Étages perd son cadenas, jusqu'au rechargement de la page : le cadre de Kronn n'a pas de stockage local, il faut donc refaire le code après chaque rechargement (hors de Kronn, dans l'aperçu local, l'étage reste dans le navigateur). La trappe, au sol des Combles, redescend au RDC ; « Refermer la trappe », dans le panneau, cache de nouveau l'étage.

## Le soir, l'équipe monte

Des heures de bureau à 23 h, toute l'équipe présente ce jour-là est aux Combles, chacun à sa place. De temps en temps, quelqu'un se lève et va ailleurs : la table, la borne, le pied du lit. Le jour, la pièce est vide. Hors des heures de bureau, la lucarne montre la lune, une lettre du mur s'allume et la pièce passe en lumière de veillée. Le vif d'or, lui, se promène toute la journée.

Tout se déduit de l'heure : en rejeu, on voit la même soirée.

## La borne

Au clic, la borne ouvre sa fiche dans le panneau, avec le lien **▶ Jouer à Sprint Quest** : la rétro du sprint en jeu d'arcade, à plusieurs, sur claude.ai. Sans adresse réglée, la fiche explique comment la brancher.

## Le sapin de Noël

![Les Combles en décembre, le soir : le sapin à gauche de la borne](../img/combles-noel.png)

Du 1er décembre au 6 janvier (heure de Paris), un sapin se dresse à gauche de la borne : étoile, guirlande qui clignote, boules et cadeaux au pied ; le soir, il brille dans la lumière de veillée. Au clic, sa fiche ouvre **▶ Jouer à Pixel Noël**, la rétro de toute l'année en jeu, à plusieurs, sur claude.ai (un boss par membre, le traîneau de l'IA, le Père Noël en boss final). Sans adresse réglée (`combles.noel_url`), la fiche explique comment le brancher ; le sapin est là quand même.

![La fiche du sapin : le lien vers Pixel Noël et la demande pour Claude](../img/combles-sapin.png)

Les données de l'année demandent de lire les changements de statut de Jira et de faire valider les boss par l'hôte : elles se préparent dans Claude Code, pas par un workflow du Bureau. La fiche donne la phrase à lui passer, avec **📋 Copier la demande pour Claude** (si le cadre de Kronn refuse la copie, la phrase reste affichée pour un Cmd+C). Hors saison, les Combles ne changent pas.

## Préparer la partie du sprint

![La fiche de la borne : la partie du dernier sprint, prête à copier](../img/combles-borne.png)

En fin de sprint, sans session Claude :

1. **⚙ Préparer la partie**, dans la fiche de la borne, lance le workflow « Le Bureau · Sprint Quest » (0 jeton, une à deux minutes). La fiche dit « Préparation en cours » ; si rien n'arrive au bout de 10 minutes, elle dit que la préparation n'a pas abouti (le détail est dans le run Kronn).
2. Le workflow lit le **dernier sprint fermé** dans Jira (ses tickets et leurs changements de statut), les **PR mergées** et les **mises en prod** de sa fenêtre (`gh`), et les **pannes des services extérieurs** (pages de statut, réglage `statuts`). Il écrit les données de la partie avec des textes fixes : le face-à-face (tickets et points livrés, mises en prod, testés et réouverts, cafés), quatre ou cinq questions de quiz (le jour le plus productif, qui a livré le plus, les PR mergées, le ticket le plus long en cours, le type de ticket le plus fréquent), trois boss (l'escargot : le ticket resté le plus longtemps en route pendant le sprint, revue, test et attente de déploiement compris ; l'hydre : la PR la plus commentée pendant le sprint ; le fantôme : la pire panne d'un service qui touche l'équipe, pour GitHub Git, PR, Actions et API mais pas Copilot, sinon une mise en prod ratée ou le ticket le plus réouvert) et les vies de la carte. Une même préparation donne toujours la même partie.
3. Quand c'est prêt, la fiche résume la partie, sans recharger la page : **📋 Copier les données**. Si le cadre de Kronn refuse la copie, le texte s'affiche pour un Cmd+C.
4. Dans Sprint Quest, sur l'écran titre, l'hôte colle le texte, vérifie l'aperçu, puis **✓ Charger dans la partie**. Si le pack d'équipe a un `sprintquest.json`, l'équipe du jeu (persos, apparences, stats rigolotes) arrive avec le sprint (« équipe de 10 » dans la fiche et l'aperçu).

Une source en échec (gh absent, page de statut injoignable) laisse un avertissement dans [Fraîcheur](10-fraicheur.md), sous « Sprint Quest (borne) », et sa part du jeu se replie (pas de question sur les PR, pas d'hydre). Le bouton n'existe qu'avec Jira connecté ; après la mise à jour : `git pull && python3 tools/upgrade.py` (crée le workflow, puis publie les workflows et la page).

## Régler l'adresse de la borne

Dans `bureau.config.json` (une adresse `https://` seulement), puis republier la page. `company`, facultatif, met le nom de l'entreprise sur l'écran titre de Sprint Quest (« La rétro de Dunder Mifflin ») ; `noel_url`, facultatif, branche le sapin de Noël sur Pixel Noël :

```json
"combles": {"url": "https://claude.ai/artifact/…", "company": "Dunder Mifflin", "noel_url": "https://claude.ai/artifact/…"}
```

## Si le jeu se perd

La source de Sprint Quest est dans le dépôt, `arcade/sprint-quest/` : la page et ses capacités. Dans Claude Code, à la racine du dépôt, « republie Sprint Quest » la republie à son adresse, ou refait un artefact neuf s'il a disparu. Pour un artefact neuf : partage-le à l'équipe, mets son lien de partage dans `combles.url`, `publish.py page`, puis « Préparer la partie » et « Coller » remplissent le sprint et l'équipe. Seule une partie en cours est perdue ; son récap se garde par « Copier le mail ».

## Pixel Noël, la rétro de l'année

En décembre, une variante de Sprint Quest rejoue toute l'année au lieu d'un sprint : le calendrier de l'année, le quiz, le traîneau de l'IA (les points par sprint avant et après son arrivée), la hotte des cadeaux qu'on n'aurait pas faits sans IA, un boss par membre tiré de ses chiffres, le Père Noël en boss final, puis les trophées et les vœux pour l'année suivante. C'est un artefact à part, qu'ouvre [le sapin de Noël](#le-sapin-de-noël) ; sa source est dans `arcade/pixel-noel/`. Claude prépare ses données depuis Jira et GitHub, l'hôte valide les boss de chacun, puis Claude les écrit dans l'artefact. Dans Claude Code : « prépare les données de Pixel Noël », « republie Pixel Noël ».
