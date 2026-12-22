# Partager un workflow du Bureau hors de l'installation

Un workflow du Bureau se donne d'habitude par l'installateur, qui le rend avec la config de chacun. Pour le déposer dans un dépôt d'équipe (un fichier à importer dans Kronn, sans le Bureau), `tools/partage.py` produit un export sans la config de l'installation [src: file: tools/partage.py:1].

## Pourquoi pas l'export de Kronn tel quel

Kronn exporte un workflow avec ceux qu'il lance (`GET /workflows/<id>/export`) [src: file: tools/partage.py:290]. Mais chaque script rendu porte la config entière dans `_CFG` [src: file: workflows/_lib.py:53] : le roster, les comptes de courrier, les chemins du poste, les ids. Une mise en prod, c'est une quinzaine de scripts, donc une quinzaine de copies.

## Ce que fait l'outil

```sh
python3 tools/partage.py mep <fichier.json>       # la mise en prod, avec le workflow qu'elle lance
python3 tools/partage.py ai_time <fichier.json>   # estimer le temps gagné par l'IA, seul
python3 tools/partage.py deploy <fichier.json>    # déployer la branche d'une PR hors prod ; de même env, estimate, fastly_purge, cve
```

- La config de chaque script est réduite à `GARDE` : les réglages d'équipe que ces scripts lisent (dépôts et déploiements, champs Jira, canal Teams des annonces, fuseau, adresse de Kronn) [src: file: tools/partage.py:34].
- Un modèle qui lit moins a sa règle plus courte dans `REGLES` : un bouton de fiche (`deploy`, `env`, `estimate`, `fastly_purge`) n'emporte pas les réglages de la mise en prod, seulement ce que son script lit. Pour `deploy`, `github.deploys` est réduit aux dépôts déployables hors prod (`deploy.repos`) [src: file: tools/partage.py:47].
- Les dépôts d'une autre organisation que le dépôt principal sont retirés [src: file: tools/partage.py:84].
- `project_id` est vidé : l'import rattache le workflow au projet choisi [src: file: tools/partage.py:246].
- Un workflow planifié (déclencheur `Cron`) est exporté désactivé : rien ne part avant les essais de qui importe [src: file: tools/partage.py:260].
- Le reste de l'export ne change pas : étapes, gates, ids des connexions (Kronn les rebranche à l'import).
- Une étape qui ne fait que relancer un cron du Bureau (son script est `refresh.py`) est retirée du workflow, ou de celui qu'il embarque (`EMBARQUES` : `cve` ne fait que lancer `cve_repo`) : chez qui importe, elle ne ferait que dire « pas relancé ». Une étape lue ou visée par une autre n'est jamais retirée. Si elle arrêtait le run (`on_result` : Stop, comme dans `cve_repo`), son arrêt passe à l'étape d'avant. Un programme que seule une étape retirée lançait sort de `exec_allowlist` [src: file: tools/partage.py:148].
- Chaque script ne garde du socle recopié par le rendu (`_lib.py`) que les fonctions, classes, constantes et imports qu'il appelle (`allege`) ; un nom qui apparaît en chaîne compte comme appelé, tout le reste du script est gardé [src: file: tools/partage.py:176].
- Un script qui lance un déploiement ou une purge ne lit que ses réglages : il importe `_cfg.py` (la config seule) et non le socle, pour se relire en entier (`templates.SANS_SOCLE` : `deploy.py`, `fastly_purge.py`). Dans le fichier partagé, le repli de `_cfg.py` sur un fichier du poste est retiré aussi : la config y est toujours injectée [src: file: workflows/_cfg.py:1].
- Il affiche la config gardée, à relire avant de partager.

Rien n'est à remplir après l'import : ce qui dépend du poste n'est pas lu par ces scripts (sans pack d'équipe, l'annonce Teams n'a pas de logo ; sans cron du Bureau, une relance de la page faite dans un script est sautée).

## Les contrôles

Le fichier n'est écrit que si `fuites()` ne trouve rien [src: file: tools/partage.py:250] :

- une adresse e-mail (l'id d'un canal Teams, « …@thread.tacv2 », n'en est pas une) ;
- le chemin d'un poste (`/Users/…`, `/home/…`) ;
- une valeur personnelle de la config d'origine (`PERSONNEL` : propriétaire, pack, noms du roster, comptes de courrier), où qu'elle soit dans le fichier ;
- une clé de config hors de `GARDE` dans un script ;
- aucun script réduit (le format de l'export a changé).

Le refus ne recopie jamais la valeur personnelle en clair.

## Ajouter un workflow partageable

1. Relire ses scripts : chaque clé de config lue (`CFG.get(…)`), dans le script et dans `_lib.py`. Un script qui écrit hors du poste (déploiement, purge) et ne lit que ses réglages : `from _cfg import CFG`, et son chemin dans `templates.SANS_SOCLE` ; la relance de la page devient une étape `refresh.py` du modèle, retirée au partage.
2. Lui écrire sa règle dans `REGLES` avec celles qui sont des réglages d'équipe, et seulement celles-là (sans règle, il part avec `GARDE`, celle de la mise en prod). Une clé personnelle lue par le script veut dire que ce workflow ne se partage pas ainsi.
3. Ajouter sa clé à `PARTAGEABLES`, et un cas dans `tests/test_partage.py`.
4. Vérifier le fichier avec l'aperçu d'import de Kronn (`POST /workflows/import/preview`, qui n'écrit rien).
