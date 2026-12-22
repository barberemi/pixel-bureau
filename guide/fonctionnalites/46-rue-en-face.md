# La rue d'en face

Derrière les fenêtres du Bureau, il y a une rue. En face, un immeuble à l'américaine : des boutiques à stores rayés au rez-de-chaussée, de la brique et des escaliers de secours au-dessus, une corniche et des châteaux d'eau sur le toit. Entre les deux, un métro aérien passe sur son viaduc d'acier.

![Le 1er étage, la façade d'en face floutée au-dessus et au-dessous du plan](../img/rue-en-face.png)

## Ce qu'on voit

- **Par les fenêtres**, la vue dépend de l'étage : au RDC, les vitrines et le trottoir ; au 1er et au 2e, la brique ; au 3e, les toits et enfin le ciel. Elle glisse un peu quand la souris passe sur le plan.
- **Elle suit l'heure** du plan, en direct comme dans le [rejeu](05-rejouer.md) : le ciel, le soleil couchant, puis la nuit avec les vitrines et les fenêtres d'en face allumées, les lampadaires du viaduc.
- **Autour du plan**, tous les étages ont la même largeur à l'écran : celle du plus haut. Un étage moins haut laisse une bande au-dessus et au-dessous, où l'on voit la même façade en grand, floutée et assombrie pour que le plan reste devant. Les clics sur le plan ne changent pas.

![Le soir : vitrines, fenêtres et lampadaires allumés](../img/rue-en-face-soir.png)

## L'ascenseur

Changer d'étage prend l'ascenseur : l'étage quitté glisse, les étages traversés passent avec leur nom sur la dalle, la façade défile derrière la cage. Un étage prend moins d'une seconde. Le HUD reste affiché pendant le trajet.

![À mi-chemin entre le RDC et le 2e](../img/rue-ascenseur.png)

Sur le HUD, les flèches **↑** et **↓** du clavier montent et descendent d'un étage. Elles ne font rien quand elles servent déjà ailleurs : le digicode, le menu pause, un panneau ouvert, une fenêtre, la loupe, le mode TV, une saisie ou un bouton qui a le focus (clique sur le plan d'abord). Tout en haut ou tout en bas, le plan rebondit.

Les [Combles](34-combles.md), une fois découvertes par le digicode, sont au bout de l'ascenseur, au-dessus des toits : la cage monte dans la nuit et les étoiles. La première montée de la visite est lente (cinq secondes), les suivantes rapides. Là-haut, les bandes autour du plan restent étoilées.

![Les Combles, dans les étoiles](../img/rue-combles.png)

## Le métro

Le viaduc est entre le RDC et le 1er : du RDC, les rames passent en haut des fenêtres ; du 1er, en bas ; dans les bandes autour du plan, en grand.

- **À l'horaire**, comme un vrai métro, à un moment tiré au hasard : toutes les 2 à 3 minutes aux heures de pointe (8 h à 9 h 30, 17 h 30 à 19 h 30), 5 à 8 minutes en journée, 8 à 12 le matin et le soir, 15 à 20 après 23 h. De 1 h à 5 h, aucune rame.
- **Quand il se passe quelque chose au Bureau**, une rame spéciale, avec son bandeau dans les bandes :

| Rame | Quand | Au clic |
|---|---|---|
| Orange, « MEP 🚀 » | une mise en prod part en prod | le plateau TV et ses mises en prod |
| Liseré vert, « PR mergée ✓ » | une PR de l'équipe est mergée | la fiche de la PR |
| À quai, feux rouges, « Plus de jetons » | tant que le [Balrog](41-balrog.md) est là | |
| Sombre et tout allumée, « Dernière rame » | à minuit ; ensuite, plus rien jusqu'à 5 h | |

![Une rame de MEP passe sous le 1er](../img/rue-metro-mep.png)

Comme les autres scènes, une rame d'événement passe quand l'heure du plan atteint l'événement, pas quand on fait glisser l'heure ; à l'ouverture de la page, ce qui est déjà arrivé ne repasse pas. Deux rames qui arrivent ensemble passent l'une après l'autre.

## Régler

Dans le menu pause (Échap), ⚙ Options :

- **La rue d'en face** : Non remet les fenêtres d'avant (le ciel seul), sans bandes autour du plan ni ascenseur.
- **Le métro** : Normal ; Événements (seulement les rames spéciales) ; Aucun.

Avec « réduire les animations » du système, la façade reste, immobile : ni souris, ni ascenseur, ni rame, ni étoiles qui filent. En mode TV, pas de bandes autour du plan. Dans Kronn, la page ne garde ces choix que jusqu'au rechargement (voir [Ce que la page garde](32-memoire.md)).
