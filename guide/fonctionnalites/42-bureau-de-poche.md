# Le Bureau de poche

Le Bureau sur ton téléphone : tes agents à leur bureau, ce qu'ils font, un bouton pour lancer leurs workflows, et les gates et questions qui t'attendent. Une notification sonne avec la tête du personnage qui t'appelle.

Rien n'entre sur ton Mac : il publie sur ntfy (un service de notifications gratuit) et va lui-même y chercher tes réponses, chaque minute. Pas de VPN, aucun port ouvert, rien à payer.

| L'accueil | Une gate | La fiche d'un agent | Le journal |
|---|---|---|---|
| ![L'accueil : l'enseigne, les tuiles du jour, le plateau avec l'heure des prochains passages et le direct](../img/poche-plateau.png) | ![Deux gates : le personnage parle, la lettre, glisser pour dire oui](../img/poche-gates.png) | ![La fiche d'un agent : son programme, ses workflows et Lancer](../img/poche-fiche.png) | ![Le journal : ce qui vient, maintenant, puis la journée, un échec déplié](../img/poche-journal.png) |

## Ce que tu vois

Quatre onglets en bas : **Accueil**, **Gates**, **Lancer**, **Journal**.

- **Accueil** : l'enseigne de ton équipe avec ta tête, et si le Mac est à jour. Trois tuiles : ce qui t'attend, les runs du jour, les échecs du jour. Puis les gates et questions en cartes qui défilent, le plateau et les trois derniers événements du jour (**En direct**).
- **Le plateau** : chaque agent à son bureau. Son badge dit ce qu'il fait : **!** une gate l'attend (il sautille), **KO** son dernier run du jour a échoué ; au travail, sa bulle dit le ticket ou la PR de son run, sinon son étape (7/20), comme sur la page. Touche un agent : **sa feuille** monte du bas, avec sa bulle (ce qu'il fait), son run en cours (étapes, **Arrêter**) et **ce qu'il sait faire**, prêt à lancer. Un workflow déjà en cours est marqué « occupé ».
- **Le prochain passage** : un agent qui part tout seul (un cron) porte son heure sous sa tête, « 14H30 », « DEM. 9H » ou « LUN. 9H ». Quinze minutes après l'heure sans départ, l'étiquette passe en orange, **RETARD**, et une ligne dit l'heure manquée (le Mac dormait, ou Kronn était arrêté). Sa fiche montre **son programme** : ses jours, et ses heures teintées par ce que chacune a donné (vert réussi, rouge en échec, gris arrêté, jaune la prochaine). Un cron qui passe plus de douze fois par jour n'a pas d'heure affichée.
- **Gates** : chaque gate et chaque question. Le personnage qui la pose parle (l'agent, le facteur pour les règles du courrier, le marchand de sable pour la mémoire du soir, sinon toi), puis la carte en lettre avec son tampon (**Simple**, **À valider**, **À lire**). **Glisse** le curseur jusqu'au bout pour dire oui ; **Non** et **Modifier** (tu écris ce qu'il faut changer) en dessous. Une question à plusieurs réponses se décide depuis le Bureau.
- **Lancer** : tes agents ; touche-en un pour sa **fiche** (la même que la feuille du plateau) : le run en cours avec son étape et **Arrêter**, puis ses workflows avec **Lancer**. Un champ à six options ou moins se choisit en pastilles ; tes derniers choix sont repris la fois d'après (gardés sur le téléphone). Ce sont les mêmes que « ↻ Relancer » et « ▶ Lancer… » des fiches du Bureau, crons incarnés par un agent compris (Hank, les failles de sécurité ; Angela, le temps passé IA). Jim (remettre une PR à jour) et Nate (corriger les commentaires) s'y lancent aussi : un dépôt suivi, en pastilles, et un numéro de PR. En bas, ses runs du jour.
- **Journal** : la journée en frise. Au-dessus de la ligne **Maintenant**, ce qui part encore aujourd'hui (agents et marchand de sable) ; en dessous, du plus récent : les runs des agents (sans les sous-étapes), ceux du marchand et tes décisions prises du téléphone. Touche un échec : l'étape qui a lâché, au bout de combien de temps, **Relancer** (ou sa fiche, si le workflow demande une valeur) et la fiche de l'agent. Le Mac le republie au plus toutes les 10 minutes.

Le [Balrog](41-balrog.md) s'affiche en haut de l'accueil, des gates et du journal quand les agents n'ont plus de jetons. Si le Mac n'a rien publié depuis 45 minutes (il dort, ou le cron ne tourne plus), un bandeau orange le dit ; l'appli garde le dernier état connu.

## Les notifications

Chaque nouvelle gate, question, échec d'un agent et panne de jetons (le [Balrog](41-balrog.md)) sonne une seule fois.

- Sur une gate 🟢 ou 🟠 : **✅ Oui** et **⛔ Non** directement depuis la notification, sans ouvrir l'appli.
- Sur une gate 🔴, ou une gate sans pastille : seulement **Ouvrir la carte**. On la lit avant de décider.
- Sur une question à une ou deux options : un bouton par option.
- Le soir (à 21 h, réglage `poche.recap`), une seule notification : le récap de ta journée (runs des agents, réussis, en échec, tes décisions), avec **Voir le journal**.

## Trente secondes pour changer d'avis

Une décision ne part pas tout de suite. Le Mac la reçoit, t'envoie « ⏳ … Exécuté dans 30 s, sauf si tu annules » avec **↩️ Annuler**, puis l'applique et confirme par « ✓ … C'est fait. ». Si elle ne passe pas (la gate a déjà été décidée depuis le Bureau, le run est fini…), tu reçois « ⚠️ Pas fait » avec la raison. Compte 30 secondes à une minute et demie entre ton geste et l'exécution : le Mac passe chaque minute.

## Installer

1. Sur le Mac : `python3 tools/install.py`, réponds **oui** à « Recevoir le Bureau sur ton téléphone ». L'installateur crée le cron « Le Bureau · poche » et te donne deux choses : le sujet ntfy et un lien.
2. Sur le téléphone : installe l'appli **ntfy** (App Store ou Google Play, gratuite) et abonne-toi au sujet donné. C'est elle qui sonne.
3. Ouvre le lien sur le téléphone, une seule fois, attends que le plateau s'affiche, puis « Ajouter à l'écran d'accueil ». L'appli s'ouvre alors en plein écran, comme une autre.

Son icône porte l'enseigne de ton équipe (réglage `enseigne` du pack, « LE BUREAU » sans réglage), ton boss en buste détouré de blanc, et « PIXEL ». Le Mac la compose à chaque publication et l'envoie à l'appli avec l'état : c'est pour ça qu'il faut attendre le plateau avant d'ajouter l'appli à l'écran d'accueil. Un boss fait d'une recette seulement (sans planche fournie) laisse l'enseigne seule.

Le lien contient la clé qui signe tes décisions : ne le partage pas. Il reste le même aux relances de l'installateur. Répondre non le retire : le sujet et la clé sont oubliés, l'ancien lien ne sert plus.

## L'appli Android

Depuis le 16 décembre 2026, ntfy.sh refuse les envois faits depuis une page web : ouverte dans le navigateur, l'appli montre tout, mais ne peut plus lancer ni décider. L'appli Android envoie elle-même et n'est pas concernée. (Sur iPhone, ou sans elle : un serveur ntfy à toi accepte encore les pages web, réglage `poche.ntfy`.)

1. Sur le Mac, il faut Android Studio (pour son SDK). `python3 tools/apk.py installer` fabrique l'appli et l'installe sur le téléphone branché ; `python3 tools/apk.py publier` la met sur GitHub Releases, d'où le téléphone la télécharge.
2. Sur le téléphone, ouvre le Bureau de poche dans Chrome, où il est déjà relié : l'accueil propose **Installer**, puis **Relier**. L'appli demande confirmation et reprend ton appairage.
3. Pour que les notifications ouvrent l'appli et non Chrome : Réglages, Applications, Bureau, « Ouvrir par défaut », et ajoute l'adresse proposée.

**Les mises à jour.** Les écrans viennent toujours de GitHub Pages : ils changent sans rien réinstaller. Quand la partie Android change (`code` monte dans `poche/apk.json`), l'accueil affiche **Nouvelle version** et **Mettre à jour** ; Android demande de confirmer. La première fois, il demande aussi d'autoriser « Bureau » à installer. L'appairage est gardé.

**La clé de signature** est créée la première fois dans `~/.config/pixel-bureau/` (deux fichiers). Sauvegarde-les hors du Mac : sans eux, il faut désinstaller l'appli et la relier de nouveau. L'icône montre ton boss : `publier` la rend visible de tous.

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
