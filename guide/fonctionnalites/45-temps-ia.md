# Temps passé IA

Le récap de fin de sprint de ce que tu as fait sur l'outillage IA (workflows, agents, Le Bureau, Kronn) quand ce travail n'a pas son propre ticket Jira. Chaque sprint, une automatisation Jira te crée un ticket de suivi « [Suivi] Temps passé IA » avec un tableau vide Date | Workflow | Action | Détail ; le Bureau le remplit pour toi, après ton tri et ta validation.

## Angela, au RDC

Le récap est incarné par **Angela** (⏱ Temps passé IA), au RDC comme les autres agents.

![Angela pose son registre sur le bureau du boss](../img/angela-registre.png)

- **Le registre** : le jeudi, quand le récap attend ta validation, elle va au bureau du boss et y pose un registre ; sa bulle « ⏱ N pts à valider » reste jusqu'à ta décision. La loupe montre la scène quand elle commence, et la galerie du RDC la rejoue (« Le registre », ▶ voir).
- **Le fil** : « Angela a préparé le récap du sprint X (N lignes, ~H) » quand le tri t'attend, puis « posté dans <ticket> · N pts ».
- **Sa fiche** : ce qu'elle fait maintenant, son programme (le jeudi à 15 h, la semaine de fin de sprint), **🗂 Ouvrir le tri** quand sa gate attend, et **▶ Lancer** pour lancer le récap tout de suite, sans rien à remplir.

![La fiche d'Angela](../img/fiche-angela.png)

## Quand il passe

- **Le jeudi de la fin du sprint**, vers 15 h (réglage `temps_ia.heure`). Les autres jeudis, il ne fait rien.
- **À la main** quand tu veux : **▶ Lancer** sur la fiche d'Angela (ou ↻ Relancer sur la ligne « temps passé IA » du panneau 📡 Fraîcheur). Le garde-fou s'applique aussi.
- **Garde-fou dès le départ** : pas de ticket de suivi ouvert pour le sprint, ou un tableau qui a déjà une ligne remplie, et le récap s'arrête tout de suite, sans agent (0 jeton). Il ne réécrit jamais un tableau rempli.

## Ce qu'il relève

Sur les dates du sprint, l'historique de Claude Code des projets d'outillage IA (`temps_ia.projets`) et les commits de leurs dépôts (`temps_ia.depots`). Une session qui cite une clé de ticket du projet Jira a déjà son ticket : elle est écartée. Le temps compté est le temps actif (les écarts entre deux demandes, plafonnés à 30 min). Un agent, l'archiviste, regroupe ensuite ces sessions en lignes du tableau et écarte d'office ce qui n'est pas de l'outillage IA (une question perso, un réglage de la machine) : tu peux quand même le cocher.

## Le tri

Le récap t'attend dans « ✋ À toi » : sur sa carte de validation (ou la fiche d'Angela), **🗂 Ouvrir le tri** ouvre la fenêtre.

![La fenêtre du tri](../img/temps-ia-fenetre.png)

- **Une carte par ligne du tableau** : la date, le workflow, le temps à droite, le détail, puis les preuves (PR, sessions). L'étiquette en coin dit l'action : Création (vert), Amélioration (bleu), Correction (rouge), Cadrage (doré).
- **La case** garde ou écarte la ligne. Les lignes écartées d'office sont en bas, avec la raison de l'archiviste.
- **✏️ Modifier** ouvre la carte en formulaire aux colonnes du ticket (Date, Workflow, Action, Détail) et le temps.
- **⧉ Fusionner** : clique-le sur une carte, un bandeau te demande avec laquelle la fusionner, puis **⧉ Fusionner ici** sur l'autre. Les deux n'en font plus qu'une, pleine largeur, leurs temps additionnés et leurs origines en dessous ; **↩ Défaire** rend les deux. Annuler ou Échap sort de la fusion sans rien changer.
- **Les points** : le Bureau propose les points du temps gardé, avec les repères du ticket (moins d'1 h = 1, ½ jour = 3, 1 jour = 8, 1 jour ½ = 13, au-delà 21). Choisis-en un autre : l'étiquette devient « Modifié · proposé N », et ↺ revient à la proposition.

![Une fusion en cours, les points modifiés](../img/temps-ia-fusion.png)

**💾 Enregistrer le tri** copie le code du tri ; colle-le dans la carte Kronn qui s'ouvre (⌘V), puis Lancer. Le tri est gardé et l'étape suivante arrive : 0 jeton.

## La validation, puis le ticket

La carte de validation montre les lignes telles qu'elles seront ajoutées au tableau (le temps à la fin du détail : « … (PR #420) · ~5 h ») et les points. **Approuver** remplit le tableau à la place de la ligne vide et met **Story Points et Story Points AI au même nombre**. **Changements** renvoie à l'archiviste avec ton message, puis un nouveau tri ; **Rejeter** ne poste rien. Les sessions postées ou écartées ne te seront plus reproposées.

## Réglage

Le récap n'est créé qu'avec un réglage `temps_ia` (config ou pack) et une connexion Jira :

```json
"temps_ia": {"label": "suivi-ia", "heure": 15, "avant_fin": 2,
             "projets": ["pixel-bureau", "Kronn"], "depots": ["~/Sites/pixel-bureau"],
             "champs": ["customfield_10102", "customfield_11343"]}
```

`champs` : les champs de points à remplir (Story Points, Story Points AI), sinon `jira.points_fields`. `projets_jira` ajoute d'autres clés de projet dont une session citée a son propre ticket.
