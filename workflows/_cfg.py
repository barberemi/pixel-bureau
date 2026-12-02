# Config d'installation seule, pour un script qui ne lit que ses réglages (deploy.py, fastly_purge.py) : il se relit en
# entier, sans le socle (_lib.py). Recopié par tools/templates.py à la place de la ligne qui l'importe, comme le socle ;
# en commentaires et non en docstring : le rendu les retire, le script rendu ne garde que ses lignes utiles.
# Config : injectée au rendu dans _CFG ; en local, le fichier de la variable d'environnement BUREAU_CONFIG, sinon
# bureau.config.json à la racine du dépôt.
import json
import os as _os


def _fichier():
    path = _os.environ.get("BUREAU_CONFIG") or _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), _os.pardir, "bureau.config.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


_CFG = r"""__BUREAU_CONFIG__"""
CFG = json.loads(_CFG) if not _CFG.startswith("__") else _fichier()
