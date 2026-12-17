# Les agents des étages

Chaque étage a son agent au RDC : 🚒 Support (-1), ✍ Ticket (2e), 🔍 Revue (2e), 🛠 Retours (3e), 🏭 Implémentation (1er) : l'icône est celle de l'onglet de son étage (la Revue, seconde salle du 2e, garde la sienne), et sur le plan l'Implémentation s'écrit « Implé ». Il reste toujours à sa place, même sans run du jour, pour qu'on le trouve et qu'on lance son workflow d'un clic.

![Les agents des étages à leur place, au RDC](../img/agents-etages.png)

## Au RDC

- **Toujours là** : sans run du jour, ou reparti, l'agent est à son bureau, au repos. Il garde ses états habituels quand il travaille (au travail, t'attend, en panne).
- **En couleurs pleines**, pas en hologramme, mais **avec un petit robot hologramme à l'épaule** (celui du soir en hologramme), du côté où il regarde : on ne le prend pas pour un collègue. Et **dans la tenue de son étage** : le casque de pompier, le chapeau mou et la carte de presse des reporters, la visière verte de la revue, le calot, la blouse et le masque du chirurgien (les retours, « les retouches »), le casque et le gilet de chantier.
- **Son métier pour étiquette** (« 🔍 Revue »), pas son prénom. Sa fiche garde son nom.
- **Sa place** est dans la zone des agents du plan (`zones.agents`) : les agents s'y rangent tout seuls.

## Le lancer

Un clic sur l'agent, au RDC, ou sur sa tuile dans 👥 L'équipe (touche Q, depuis n'importe quel étage ; son état y est en étiquette : au travail, t'attend, en panne) :

- **Support** : la console Support (le fil à investiguer, le projet, puis la carte Kronn).
- **Les autres** : sa fiche au RDC, avec en tête « À lancer » : les PR ouvertes à relire (Revue), les PR qui ont des fils de review à traiter (Retours), les tickets à faire ou en cours sans PR (Implé), six au plus, chacun avec son bouton. Le Ticket a son « ▶ Lancer… » (l'intention, le type, les points).

## Ce qui t'attend, tous étages

En haut à gauche, à côté de la fiche compacte, « ✋ À toi » compte tout ce qui attend ta validation : les gates du RDC (celles de tes agents, et les workflows sans personnage), ton plan au 1er, le tampon du 2e, les corrections du 3e avant le push, la réponse Support du -1. Un clic déroule la liste ; à un étage, ce qui t'attend ici passe d'abord (« dont 1 ici »), puis ailleurs ; huit lignes au plus, avec depuis quand. Une ligne t'emmène à l'étage, la décision ouverte. Sans décision, pas de pastille. Elle est à tous les étages, sauf en mode TV ; la dernière décision arrivée passe aussi en notification, en bas à droite, jusqu'à ce que tu cliques ×.

![« ✋ À toi » déroulé au RDC](../img/attente.png)

## Réglage

Dans `settings.json` du pack, la clé `metier` d'un agent : `support`, `ticket`, `revue`, `retours` ou `impl`. Un agent par métier (le premier de la liste). Pour un agent qui fait la revue du cron et la revue à la demande, son `wf` dans la config réunit les deux.
