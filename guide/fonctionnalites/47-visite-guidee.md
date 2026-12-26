# La visite guidée

Une démo à montrer à quelqu'un qui n'a pas le Bureau : la vraie page, une équipe fictive, et un seul ticket, DM-7305, suivi du Kanban à la prod. Elle est à part : ta page n'en contient rien.

**[Essayer la démo en ligne](https://barberemi.github.io/pixel-bureau/demo/)** : rien à installer, sur ordinateur ou sur téléphone.

![Étape 3 : l'agent a écrit son plan, le visiteur le valide](../img/visite-plan.png)

## Les huit étapes

| | Étape | Ce que fait le visiteur |
|---|---|---|
| 1 | Équipe | Continuer |
| 2 | Ticket | clique sur la carte DM-7305 du Mur Kanban |
| 3 | Plan | « Valider le plan » |
| 4 | Code | Continuer : un test a échoué, le ticket est reparti au code |
| 5 | Contrôles | « Valider la PR » |
| 6 | Départ | « Mettre en prod », dans la fiche du ticket |
| 7 | Feu vert | « Valider la mise en prod » |
| 8 | En prod | Me promener : la visite se ferme, l'heure repart, tout le bureau s'ouvre au clic |

La bulle est accrochée à ce qu'elle montre, entouré d'un cadre jaune. Pendant la visite, seul le cadre répond : un clic ailleurs le fait clignoter. Les carrés en haut de la bulle reviennent à une étape déjà vue, × quitte. Au clavier : **Entrée** avance, **←** revient, **→** passe une étape sans clic, **Échap** quitte. Sur un téléphone, un dialogue en bas de l'écran remplace la bulle.

Une fois la visite quittée (à la fin, par × ou par **Échap**), l'heure reprend là où elle en était et le bouton jaune **Revoir la visite** la relance à la première étape.

![Étape 8 : le ticket est en prod, le plateau TV s'allume](../img/visite-prod.png)

## L'assembler

```sh
python3 tools/demo.py                    # dist/demo.html, à ouvrir dans un navigateur ; ne publie rien
.venv/bin/python tools/demo.py --chrome  # et joue la visite puis la promenade (étages, scènes, fenêtres) au clic, sur trois tailles d'écran
```

La version en ligne est sur GitHub Pages, à côté du [Bureau de poche](42-bureau-de-poche.md) : `.github/workflows/poche.yml` l'assemble et la republie à chaque merge sur `main` qui change la démo, la page ou ce qu'elles lisent.

`?etape=5` au bout de l'adresse démarre à la cinquième étape. Dans la démo, les boutons qui lanceraient un agent le disent, et rien ne part.

L'équipe est dans `demo/equipe/` (un [pack d'équipe](../equipe.md)), l'installation inventée dans `demo/config.json`, les étapes dans `demo/visite.js`.
