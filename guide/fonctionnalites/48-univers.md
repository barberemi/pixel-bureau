# Les univers du plan

Le Bureau peut changer de décor de la cave au toit : murs, sols, meubles, tenues, étages et paysage derrière les fenêtres. Rien d'autre ne change : les mêmes agents font le même travail aux mêmes places, et chaque clic ouvre la même fiche.

![L'école des Sortilèges, au RDC](../img/univers-ecole.png)

## Choisir un univers

- **Pour toi** : le bouton 🎨 de la barre du haut, rangée « Univers du plan ». Un clic montre l'univers, un second clic (ou Entrée) l'applique, sans recharger la page. « Le Bureau » rend le décor d'origine. Il est aussi dans le menu pause (Échap), « Options ». Dans Kronn, ce choix dure jusqu'au rechargement ([ce que la page garde](32-memoire.md)).
- **Pour l'installation** : `ui.univers` dans `bureau.config.json`, par exemple `"ui": {"univers": "ecole"}`. C'est le réglage durable ; sans lui, la page s'ouvre sur le Bureau.
- **Pour l'écran mural** : `&univers=ecole` dans son [adresse](06-mode-tv.md).

L'univers habille le plan ; le [thème](13-theme-page.md) garde les couleurs des panneaux. Les deux se marient librement.

![Le choix, dans le panneau Thème](../img/univers-choix.png)

## L'école des Sortilèges (`ecole`)

- **Au RDC** : la grande salle et ses chandelles, un tapis par maison sous chaque îlot, la taverne, la salle de potions, la volière. Une mise en prod fait décoller un hibou avec sa lettre. Le sable des quatre sabliers descend avec le temps du sprint.
- **Les gens** : l'équipe en robe et chapeau pointu, les agents en fantômes. Les chapeaux de métier et ceux des fêtes se retirent.
- **Le Grand-duc** remplace la tour de [l'Œil](36-oeil.md) : même ronde, même fiche, un autre regard.
- **Aux étages** : les cachots (-1), les sortilèges (1er), la bibliothèque (2e), les corrections (3e), la tour d'astronomie (Combles). L'ascenseur monte le long du château, jusqu'au-dessus des nuages.
- **Au -1**, un dragon sort de la baie à la place du camion.

![Les cachots : un dragon par intervention](../img/univers-ecole-cachots.png)

![Le soir, à la chandelle](../img/univers-ecole-soir.png)

![La tour d'astronomie](../img/univers-ecole-combles.png)

## Orbite (`orbite`)

- **Au RDC** : le pont d'une station spatiale, la passerelle et sa verrière sur la planète, la cantina, le réacteur, la salle du conseil et son hologramme, le hangar. Une mise en prod fait décoller le cargo.
- **Les gens** : l'équipe en combinaison, un casque-micro pour certains, les agents en droïdes.
- **La Sentinelle** remplace la tour de [l'Œil](36-oeil.md) : un mât et sa tête d'observation, même ronde, même fiche.
- **Aux étages** : le générateur (-1), les ateliers (1er), les transmissions (2e), les retours de mission (3e), le poste d'observation (Combles).
- **Au -1**, une navette sort de la baie à la place du camion.

![Orbite, au RDC](../img/univers-orbite.png)

![Le générateur : une navette par intervention](../img/univers-orbite-generateur.png)

![Le poste d'observation](../img/univers-orbite-combles.png)

## Sur ton plan

Sur les plans du dépôt (Darkmode et Newsroom), tout le décor est là. Sur un [plan à toi](../habillages.md), l'univers habille ce qui suit tes murs, tes meubles et tes fenêtres ; les pièces posées à une place fixe (le plafond enchanté, les sabliers, l'oiseau de feu, la verrière de la passerelle) n'y sont pas.

Les mots de la page suivent (« le dragon rentre ») ; tes tickets, tes messages et les noms de ton équipe ne sont jamais traduits. L'enseigne de ton équipe garde son texte.

Ajouter un univers : un fichier `page/src/89-<id>.js` qui le décrit, sur le modèle de `89-ecole.js` ; `88-univers.js` le pose et le retire.
