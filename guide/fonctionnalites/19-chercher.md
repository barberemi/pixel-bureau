# Chercher

Un ticket, une PR, un ticket d'un étage, un collègue, un agent, une de tes pages Kronn ou un étage, sans parcourir le Kanban ni l'équipe : une palette qui descend sous la barre du haut, le bureau assombri derrière, et les résultats au fil de la frappe.

![Chercher « panier » : les tickets et les PR qui en parlent](../img/chercher.png)

## L'ouvrir

- **🔍 Chercher**, dans la barre du haut.
- Au clavier, n'importe où : **/**. (⌘K, ou Ctrl+K hors Mac, ouvre l'ancienne fenêtre de recherche, mêmes résultats.)
- Pas en mode TV : l'écran d'open space ne se pilote pas au clavier.

Une seule fenêtre à la fois : Chercher ferme le panneau ouvert, et un panneau ou le menu ferment Chercher. Sans rien taper, la palette propose « Aller à un étage » et tes derniers résultats ouverts.

## Ce qu'elle trouve

Chaque mot tapé doit se trouver dans la ligne, sans tenir compte des accents ni des majuscules : « cedric test » trouve Cédric, le testeur.

| Groupe | Cherché dans | La ligne montre |
| --- | --- | --- |
| Tickets | le numéro (7637 ou DM-7637) et le titre, tickets du sprint et non assignés | numéro, titre, colonne, personne ; ceux en cours d'abord, les déployés à la fin |
| PR | le numéro (#2012) et le titre, PR de l'équipe et des autres dépôts suivis | numéro, titre, état de la review, auteur |
| Personnes | le prénom et le rôle | prénom, rôle |
| Agents | le nom, le métier et le titre de sa page | icône, nom ; son bouton, ou « 📺 remplit sa page, sur l'écran » |
| Étages | les tickets et les PR de la chaîne, de la rédaction, des retours (clé, titre, dépôt, poste en cours) | ce qu'il est et son étage ; « Aller au 1er étage » |
| Pages Kronn | le titre des pages de l'écran mural | titre |

Les résultats tiennent en deux colonnes : tickets, PR et étages à gauche ; personnes, agents et pages Kronn à droite. Trois lignes par groupe ; « + n » ouvre l'onglet du groupe (les onglets, en haut, comptent les résultats de chacun), jusqu'à trente lignes, puis la palette invite à préciser.

## Ouvrir un résultat

| Touche | Effet |
| --- | --- |
| ↑ ↓ | choisir une ligne |
| Tab | passer au groupe suivant |
| ↵ ou clic | ouvrir : un ticket ou une PR dans le volet du [Mur Kanban](08-murs.md), filtré sur sa personne ; un collègue ou un agent dans sa [fiche](07-fiches.md) ; une page Kronn dans un onglet de Kronn |
| ⇧↵ ou ⇧ clic | le montrer sur le plan : la personne du ticket ou l'auteur de la PR, dans sa fiche, le plan assombri autour d'elle |
| Échap | fermer |
