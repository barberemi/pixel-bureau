# Le kiosque

Les alertes d'info de tes éditions (les « breakings ») dans le Bureau : un bandeau rouge sous la barre de l'heure, et d'un clic l'écran BREAKING NEWS, où le globe tourne, se pose sur le pays puis zoome sur la ville, avant d'afficher l'article.

![Le bandeau sous la barre de l'heure : BREAKING, les éditions de l'alerte, le titre qui défile, 1/3 et « Voir ›»](../img/hud-kiosque.png)

## Le bandeau

- Sous la barre de l'heure du HUD, à tous les étages, tant qu'une alerte a moins de 2 heures. Sans alerte, il n'y a pas de bandeau.
- Les titres défilent l'un après l'autre, du plus récent au plus ancien (« 1/3 »). Au survol, le défilement s'arrête.
- L'étiquette dit dans quelles éditions l'alerte existe (`FR·EN`, `EN`…). Le titre est dans la langue du Bureau quand elle existe, sinon dans l'autre : on ne rate pas une alerte parce qu'elle n'est publiée que dans une édition.
- Un clic (ou Entrée) ouvre l'écran sur l'alerte qui passe.

## L'écran BREAKING NEWS

![L'écran BREAKING NEWS : le globe zoomé sur la ville, l'article à droite, les autres alertes en bas](../img/hud-kiosque-ecran.png)

1. Le carton BREAKING NEWS, rayé rouge.
2. Le globe tourne, ralentit sur le pays puis zoome sur la ville, qui clignote ; ses coordonnées s'affichent en bas.
3. L'article arrive à droite : « Édition FR | EN » pour passer d'une édition à l'autre (grisée quand elle n'existe pas), le lieu, l'heure, « ● En direct » pour un direct, le titre, l'image, le chapô et « Lire l'article ↗ » (« Suivre le direct ↗ »), qui ouvre le site dans un nouvel onglet.
4. En bas, les autres alertes des deux dernières heures, pour passer de l'une à l'autre.

Échap ou × ferme l'écran. Sans lieu connu, le globe continue de tourner et l'article s'affiche quand même. Avec « réduire les animations » dans ton système, l'écran s'ouvre directement sur la ville.

Pour voir l'écran sans attendre une vraie alerte : la galerie des scènes du RDC (« Comment lire le plan ») a une ligne « 📰 BREAKING NEWS » tant que le kiosque est réglé. « ▶ voir » montre trois alertes fictives : le bandeau d'abord, puis l'écran 4 secondes plus tard. À la fin de la scène (ou « ✕ Revenir »), l'écran se ferme et les vraies alertes reviennent.

![La galerie des scènes, onglet Petits moments : la ligne BREAKING NEWS](../img/galerie-moments.png)

La carte vient de Natural Earth (domaine public), en pixels : fine sur l'Europe (8 pixels par degré), plus grossière ailleurs (1,5° par pixel).

## Le réglage

Le cron « Le Bureau · kiosque » relève les alertes toutes les 2 minutes pendant les heures de bureau, sans jeton. Il n'est créé que si le réglage `kiosque` est là, dans le pack de l'équipe (`settings.json`) ou dans ta config. Le Bureau ne connaît aucun site : tout ce qui est propre à tes sources est dans ce réglage.

```json
"kiosque": {
  "langues": ["fr", "en"],
  "langue": "fr",
  "hotes": {"fr": "fr.news.example", "en": "www.news.example"},
  "source": {"url": "https://{hote}/api/alertes.json", "items": "",
             "champs": {"id": "storyId", "titre": "title", "lien": "path", "heure": "updatedAt"},
             "lien": "https://{hote}{lien}"},
  "secours": {"url": "https://api.news.example/alertes?lang={langue}", "items": "items",
              "champs": {"id": "storyId", "titre": "title", "lien": "url", "heure": "updatedAt"}},
  "detail": {"url": "https://api.news.example/articles?story={id}&lang={langue}", "items": "items",
             "champs": {"ville": "town.0.title", "pays": "country.0.title", "lat": "geo.lat", "lon": "geo.lon",
                        "chapo": "leadin", "image": "images.0.url", "direct": "isLiveCoverage"}}
}
```

- `langues` : les éditions suivies, un appel par langue ; `langue` : celle du Bureau (affichée d'abord).
- `source` : la liste des alertes. `secours` : essayé quand la source refuse (403, 406, 429) ou ne répond pas. Une source qui refuse est laissée tranquille 10 minutes (`pause`, en secondes). Si personne ne répond, la dernière liste connue reste affichée.
- `detail` : le lieu, le chapô, l'image et le direct de l'article lié, demandés une seule fois par alerte et par langue (redemandés au bout de 30 minutes s'ils étaient vides).
- `champs` : où lire chaque valeur dans la réponse (clés séparées par des points, un nombre pour un rang de liste) ; `items` : où est la liste (`""` = la réponse entière).
- Dans les adresses : `{langue}`, `{hote}` (de `hotes`) et `{id}`, l'identifiant de l'alerte, le même dans toutes les éditions : c'est lui qui regroupe les éditions d'une même alerte.
- Facultatif : `user_agent` (défaut `LeBureau-kiosque/1.0` : le Bureau se présente sous son nom, pas comme un navigateur), `duree` (défaut 7200 s), `timeout` (défaut 8 s).

Le cron garde son état dans `~/.cache/pixel-bureau/kiosque/etat.json` (dernières listes, pauses, détails). Une source joignable seulement par VPN marche tant que le VPN est actif sur la machine de Kronn ; sinon le secours ou la dernière liste prennent le relais.

La fraîcheur du kiosque a sa ligne dans « Données en direct » (📡).
