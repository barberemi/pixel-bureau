# Fil de la journée et récap

Le fil raconte la journée, heure par heure ; le récap la résume. Le fil s'ouvre par 📰 Fil dans la barre d'actions (touche F), au centre de l'écran, par-dessus le plan ; un second appui, × ou Échap le ferme. Le dernier événement passe aussi en notification, en bas à droite, quelques secondes.

![Fil de la journée](../img/fil.png)

- **Les onglets**, en haut, chacun avec son nombre de lignes : ✦ Tout (par défaut), ⭐ Important, 👥 Équipe (daily, sprint, cérémonies, visites, canard), 🤖 Agents (runs, pannes, visiteurs), 📝 Tickets, ⇡ PR, 🚀 Mises en prod, 🙋 Toi (tes actions et tes validations). ← → passent de l'un à l'autre ; l'onglet choisi est gardé jusqu'au rechargement dans Kronn ([ce que la page garde](32-memoire.md)).
- **Le journal**, la ligne la plus récente en haut, une barre par heure ; 40 lignes, puis « ▼ Voir plus ». Un clic sur une ligne y va : la fiche de la personne ou de l'agent dans le tiroir, ou l'étage et son panneau (« ▶ au 1er »). ⏪, au bout de la ligne, rejoue le moment sur le plan ([Rejouer la journée](05-rejouer.md)).

- Chaque ligne porte la tête de qui agit, cadrée de noir comme dans le journal de l'appli de poche, et un trait relie les têtes d'une même heure. Une ligne sans personnage (une version qui part en prod, la PR d'un collègue hors de l'équipe) met son icône dans le cadre. L'heure est en police pixel.

- **⚑ En ce moment**, en tête de l'onglet Tout (quatre lignes au plus), un clic y mène : ce qui t'attend, avec depuis quand (« ✋ Dwight attend ta validation « publier_la_revue » · depuis 17:52 · 38 min », un visiteur, le canard ou un agent interrogé qui attend ta réponse, depuis l'heure de sa question), puis une seule ligne de repères déduite du calendrier : « 📌 Dernière MEP de la semaine · Fin du sprint 26-39 demain », « Pas de MEP aujourd'hui (vendredi) », « Premier jour du sprint », « Bon week-end » (le dernier jour ouvré, à partir de 15 h). Le nom du sprint ouvre son détail dans le tiroir. Calculé pour l'heure affichée : le rejeu montre ce qui attendait à ce moment-là.
- Tes actions : en « Important », ce que tu lances à la main (bouton Relancer, lancement depuis une page, ou dans Kronn) : « 🔁 Tu relances Kevin · Migration des blocks », « 🤖 Tu lances Implémentation ticket sur DM-7852 · Ryan s'y met » ; dans « Tout », ce que tu poses depuis Le Bureau : « 💬 Tu commentes DM-7089 », « ❓ Tu interroges Creed », « 🦆 Tu ouvres une discussion avec le canard ». Les commentaires et les questions arrivent avec le cron du bureau (toutes les 10 min).
- Une validation décidée quitte « En ce moment » et entre dans le fil : « ✅ Tu valides la gate de Dwight · « publier_la_revue » · après 25 min d'attente » (ou « ⛔ Tu refuses »), datée par l'étape Gate du run.
- Événements : runs d'agents (regroupés au-delà de 4 runs par jour : « Creed ×38, 31 ✓ 7 ✗ »), tickets créés par l'équipe (« 📝 Jan crée DM-7910 », aussi dans le bandeau du mode TV), tickets Jira qui changent de statut, la tournée de café (« ☕ Kevin apporte le café à sa meilleure équipe de la journée », à son arrivée), tickets qui entrent dans le sprint en cours de route (« 🛸 DM-7931 arrive en cours de sprint (13 pts) pour Andy »), PR ouvertes, relues et mergées, releases, staging et prod, daily, discussions.
- Pannes des agents, avec la règle de l'alarme du plan (3 échecs d'affilée) : « 🚨 Creed en panne · 3 échecs d'affilée sur Erreurs prod » au 3e échec, puis « ✅ Creed rétabli · après 18 échecs d'affilée » au premier succès. En « Important », ces deux lignes remplacent le regroupement « Creed ×16 · 0 ✓ · 16 ✗ » ; « Tout » garde le regroupement pour les chiffres.
- Le canard d'équipe : « 🏆 Le canard débloque un succès » et « 🐣 Un caneton est né » (début d'un sprint qui suit un sprint tenu) en « Important » ; ses changements de stade et sa mue au début du sprint dans « Tout ».
- Dans « Tout » seulement : le sprint planning et la rétrospective à leur heure (« 🔁 Rétrospective en salle de réunion · animée par Clark · 1 h 00 ») et les visites : le gardien des reopens à chaque réouverture, le héraut des mises en prod à chaque prod réussie, les invités à leur arrivée (« 👋 David passe au bureau · jusqu'à 11:40 », ou « passe voir » le collègue qu'il salue en premier).

![Fil, filtre « Tout »](../img/fil-tout.png)
- Liens dans chaque ligne :
  - un nom en gras ouvre la fiche de la personne ou de l'agent ;
  - une étiquette ouvre une fiche dans la page : ticket du sprint, PR (toujours la fiche de la PR, voir [Fiches](07-fiches.md)), version (la fiche de la mise en prod) ;
  - une PR porte toujours le nom de son dépôt, celui de l'équipe comme les autres (revue multi-dépôts) : « front_web#2033 », « front_images#36 » ; « Dwight a relu la PR front_api#16 de Pam » se lit pareil quel que soit le dépôt ;
  - une étiquette avec ↗ s'ouvre dehors : Jira pour un ticket créé aujourd'hui ou hors du sprint ;
  - un collègue cité par son login GitHub (relecteur d'une PR, auteur d'une PR relue par un agent) est retrouvé par le `github` du roster ou les comptes `gh` de l'équipe : son nom, celui de sa fiche, partout ;
  - un nom grisé n'a pas de fiche (relecteur hors de l'équipe, par exemple) : la raison s'affiche au survol.

  Un clic ailleurs sur la ligne fait ce que fait la ligne : la fiche de la personne principale, celle de la mise en prod, ou l'étage.

## Le récap

![Récap de la journée](../img/recap.png)

☀ Récap du matin (touche R, ou le menu ☰) : l'écran de fin de niveau de la journée, depuis minuit. Le score (compteurs du jour), les moments forts (ceux de l'onglet Important), puis ce qui reste à faire : validations, questions, PR et tickets en cours, échecs d'agents. Chaque ligne mène où elle se règle (la liste « ✋ À toi », ta fiche, le Kanban, la fiche de l'agent).
