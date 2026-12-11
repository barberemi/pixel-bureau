# Le Bureau de poche

Le Bureau sur ton téléphone : tes agents à leur bureau, ce qu'ils font, un bouton pour lancer leurs workflows, et les gates et questions qui t'attendent. Une notification sonne avec la tête du personnage qui t'appelle.

Rien n'entre sur ton Mac : il publie sur ntfy (un service de notifications gratuit) et va lui-même y chercher tes réponses, chaque minute. Pas de VPN, aucun port ouvert, rien à payer.

| Le plateau | Une gate | La fiche d'un agent |
|---|---|---|
| ![Le plateau : chaque agent à son bureau avec sa bulle](../img/poche-plateau.png) | ![Deux gates, une verte et une rouge, avec Oui, Changer et Non](../img/poche-gates.png) | ![La fiche de Dwight : ses workflows et Lancer](../img/poche-fiche.png) |

## Ce que tu vois

- **Le plateau** : chaque agent à son bureau. Sa bulle dit ce qu'il fait : ✋ une gate l'attend, ⚙ il travaille, ! son dernier run du jour a échoué, z au repos. Celui qui t'attend sautille. Touche-le pour ouvrir sa fiche.
- **La fiche d'un agent** : le run en cours avec **■ Stop**, puis ses workflows avec **▶ Lancer**. Un workflow qui demande une valeur (un numéro de PR…) a son champ. Ce sont les mêmes que « ↻ Relancer » et « ▶ Lancer… » des fiches du Bureau.
- **Gates** : le personnage qui la pose (l'agent, le facteur pour les règles du courrier, le marchand de sable pour la mémoire du soir, sinon toi), le haut de la carte (pastille, référence, verdict, l'essentiel), et **Oui**, **Changer** (tu écris ce qu'il faut changer) ou **Non**.
- **Questions** : les questions des agents, une réponse par bouton, ou en quelques mots. Une question à plusieurs réponses se décide depuis le Bureau.

En haut, l'heure du dernier état publié par le Mac. Le Mac la republie au moins toutes les 30 minutes ; au-delà de 45 minutes, elle passe en orange : le Mac dort, ou le cron ne tourne plus. L'appli garde alors le dernier état connu.

## Les notifications

Chaque nouvelle gate, question, échec d'un agent et panne de jetons (le [Balrog](41-balrog.md)) sonne une seule fois.

- Sur une gate 🟢 ou 🟠 : **✅ Oui** et **⛔ Non** directement depuis la notification, sans ouvrir l'appli.
- Sur une gate 🔴, ou une gate sans pastille : seulement **Ouvrir la carte**. On la lit avant de décider.
- Sur une question à une ou deux options : un bouton par option.

## Trente secondes pour changer d'avis

Une décision ne part pas tout de suite. Le Mac la reçoit, t'envoie « ⏳ … Exécuté dans 30 s, sauf si tu annules » avec **↩️ Annuler**, puis l'applique et confirme par « ✓ … C'est fait. ». Si elle ne passe pas (la gate a déjà été décidée depuis le Bureau, le run est fini…), tu reçois « ⚠️ Pas fait » avec la raison. Compte 30 secondes à une minute et demie entre ton geste et l'exécution : le Mac passe chaque minute.

## Installer

1. Sur le Mac : `python3 tools/install.py`, réponds **oui** à « Recevoir le Bureau sur ton téléphone ». L'installateur crée le cron « Le Bureau · poche » et te donne deux choses : le sujet ntfy et un lien.
2. Sur le téléphone : installe l'appli **ntfy** (App Store ou Google Play, gratuite) et abonne-toi au sujet donné. C'est elle qui sonne.
3. Ouvre le lien sur le téléphone, une seule fois, attends que le plateau s'affiche, puis « Ajouter à l'écran d'accueil ». L'appli s'ouvre alors en plein écran, comme une autre.

Son icône porte l'enseigne de ton équipe (réglage `enseigne` du pack, « LE BUREAU » sans réglage), ton boss en buste détouré de blanc, et « PIXEL ». Le Mac la compose à chaque publication et l'envoie à l'appli avec l'état : c'est pour ça qu'il faut attendre le plateau avant d'ajouter l'appli à l'écran d'accueil. Un boss fait d'une recette seulement (sans planche fournie) laisse l'enseigne seule.

Le lien contient la clé qui signe tes décisions : ne le partage pas. Il reste le même aux relances de l'installateur. Répondre non le retire : le sujet et la clé sont oubliés, l'ancien lien ne sert plus.

## Sécurité

- Le sujet ntfy est un nom long tiré au sort. ntfy.sh ne demande pas de compte : qui connaît le nom peut lire les messages. Ils ne portent que ce que montre l'appli (noms des agents et des workflows, haut des cartes), jamais de code ni de jeton.
- Chaque réponse est signée par la clé (HMAC-SHA256). Le Mac n'exécute qu'une réponse bien signée, pas expirée (15 minutes depuis l'appli, une journée depuis un bouton de notification) et jamais vue. Une réponse inventée ou rejouée est ignorée.
- Ce qui s'exécute passe par les mêmes contrôles que les boutons du Bureau : la gate doit encore attendre, le workflow doit être celui d'un agent, le run à arrêter doit tourner.

## Limites

- ntfy.sh accepte 250 messages par jour. Au-delà de 180, l'état de l'appli n'est plus republié ; les notifications gardent la réserve.
- Le cron tourne aux heures de veille du Bureau (jusqu'à minuit par défaut), comme « Le Bureau · live ».
- Les têtes sont celles que dessine ta page : tenue du métier, planche fournie (Palpatine…), retouches, pack d'équipe. À chaque publication, le Mac ouvre sa page dans Chrome sans écran et les découpe (`tools/poche_tetes.py`, avec le venv du dépôt). Sans Chrome, l'appli prend les têtes communes du dépôt. Les notifications, elles, montrent toujours les têtes communes : ntfy ne prend qu'une image en ligne.

## Régler

Dans `bureau.config.json`, clé `poche` (écrite par l'installateur) : `topic` et `secret`, `ntfy` (un autre serveur ntfy que ntfy.sh), `app` (l'adresse de l'appli, GitHub Pages du dépôt par défaut), `delay` (secondes avant d'exécuter, 30 par défaut, 0 pour tout de suite).

Les têtes et l'icône par défaut de l'appli se refont avec `.venv/bin/python tools/poche_avatars.py`. L'icône de chacun vient de `tools/poche_icone.py` (sans Pillow).
