# Partager un workflow du Bureau hors de l'installation

Un workflow du Bureau se donne d'habitude par l'installateur, qui le rend avec la config de chacun. Pour le déposer dans un dépôt d'équipe (un fichier à importer dans Kronn, sans le Bureau), `tools/partage.py` produit un export sans la config de l'installation [src: file: tools/partage.py:1].

## Pourquoi pas l'export de Kronn tel quel

Kronn exporte un workflow avec ceux qu'il lance (`GET /workflows/<id>/export`) [src: file: tools/partage.py:277]. Mais chaque script rendu porte la config entière dans `_CFG` [src: file: workflows/_lib.py:53] : le roster, les comptes de courrier, les chemins du poste, les ids. Une mise en prod, c'est une quinzaine de scripts, donc une quinzaine de copies.

## Ce que fait l'outil

```sh
python3 tools/partage.py mep <fichier.json>       # la mise en prod, avec le workflow qu'elle lance
python3 tools/partage.py ai_time <fichier.json>   # estimer le temps gagné par l'IA, seul
python3 tools/partage.py deploy <fichier.json>    # déployer la branche d'une PR hors prod ; de même env, estimate, fastly_purge
```

- La config de chaque script est réduite à `GARDE` : les réglages d'équipe que ces scripts lisent (dépôts et déploiements, champs Jira, canal Teams des annonces, fuseau, adresse de Kronn) [src: file: tools/partage.py:34].
- Un modèle qui lit moins a sa règle plus courte dans `REGLES` : un bouton de fiche (`deploy`, `env`, `estimate`, `fastly_purge`) n'emporte pas les réglages de la mise en prod, seulement ce que son script lit et le socle de `_lib.py` (fuseau, adresse de Kronn) [src: file: tools/partage.py:46].
- Les dépôts d'une autre organisation que le dépôt principal sont retirés [src: file: tools/partage.py:79].
- `project_id` est vidé : l'import rattache le workflow au projet choisi [src: file: tools/partage.py:233].
- Le reste de l'export ne change pas : étapes, gates, ids des connexions (Kronn les rebranche à l'import).
- Une étape qui ne fait que relancer un cron du Bureau (son script est `refresh.py`) est retirée du workflow : chez qui importe, elle ne ferait que dire « pas relancé ». Une étape lue ou visée par une autre n'est jamais retirée [src: file: tools/partage.py:141].
- Chaque script ne garde du socle recopié par le rendu (`_lib.py`) que les fonctions, classes et constantes qu'il appelle (`allege`) ; un nom qui apparaît en chaîne compte comme appelé, tout le reste du script est gardé [src: file: tools/partage.py:169].
- Il affiche la config gardée, à relire avant de partager.

Rien n'est à remplir après l'import : ce qui dépend du poste n'est pas lu par ces scripts (sans pack d'équipe, l'annonce Teams n'a pas de logo ; sans cron du Bureau, une relance de la page faite dans un script est sautée, et `deploy.py` dit de suivre le run dans l'onglet Actions).

## Les contrôles

Le fichier n'est écrit que si `fuites()` ne trouve rien [src: file: tools/partage.py:237] :

- une adresse e-mail (l'id d'un canal Teams, « …@thread.tacv2 », n'en est pas une) ;
- le chemin d'un poste (`/Users/…`, `/home/…`) ;
- une valeur personnelle de la config d'origine (`PERSONNEL` : propriétaire, pack, noms du roster, comptes de courrier), où qu'elle soit dans le fichier ;
- une clé de config hors de `GARDE` dans un script ;
- aucun script réduit (le format de l'export a changé).

Le refus ne recopie jamais la valeur personnelle en clair.

## Ajouter un workflow partageable

1. Relire ses scripts : chaque clé de config lue (`CFG.get(…)`), dans le script et dans `_lib.py`.
2. Lui écrire sa règle dans `REGLES` avec celles qui sont des réglages d'équipe, et seulement celles-là (sans règle, il part avec `GARDE`, celle de la mise en prod). Une clé personnelle lue par le script veut dire que ce workflow ne se partage pas ainsi.
3. Ajouter sa clé à `PARTAGEABLES`, et un cas dans `tests/test_partage.py`.
4. Vérifier le fichier avec l'aperçu d'import de Kronn (`POST /workflows/import/preview`, qui n'écrit rien).
