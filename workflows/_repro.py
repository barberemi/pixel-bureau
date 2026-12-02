# Les tests de reproduction d'un correctif (« le test rouge d'abord »), tels que les lisent la gate du plan, l'orchestrateur,
# le Code et les Tests : recopié au rendu dans chaine.py, chaine_controles.py et chaine_repro.py (pas dans chaine_pr.py,
# au bord de la limite d'un argument « python3 -c »). repro.json est écrit par chaine_repro.py rouge. En commentaires, pas
# en docstrings : seules les lignes de commentaire sont retirées au rendu, et chaine.py compte ses octets.
from _chaine import cellule, load, section

REPRO = {"rouge": "✅ reproduit (rouge)", "vert": "❌ pas reproduit (le test passe déjà)", "non_lance": "❔ non lancé (aucune commande de test du dépôt ne prend ce fichier)",
         "absent": "❌ pas reproduit (fichier de test absent)"}


def repro_lignes():
    # une ligne par symptôme du ticket : reproduit par un test rouge avant le correctif, ou non ; vide : pas un correctif,
    # ou reproduction coupée (impl.repro)
    r = load("repro.json") or {}
    if "tests" not in r:
        return []
    out_ = [f"- {REPRO.get(t.get('etat'), '❔')} : {cellule(t.get('symptome') or '?', 200)} · `{t.get('fichier')}`" for t in r["tests"]]
    out_ += [f"- ❌ pas reproduit : {cellule(n.get('symptome') or '?', 200)} ({cellule(n.get('pourquoi') or 'sans raison', 240)})" for n in r.get("non_reproduits") or []]
    out_ += r.get("nav") or []  # scénarios de navigateur : lignes écrites par chaine_repro.py
    out_ = out_ or ["- ⚠ aucun test de reproduction rendu : la cause reste une hypothèse"]
    if r.get("hors_tests"):
        out_.append("- ⚠ fichiers hors tests modifiés par la reproduction : " + ", ".join(r["hors_tests"][:8]))
    return out_


def repro_md():
    # pour l'orchestrateur (dossier), le Code et les Tests (entree)
    lignes = repro_lignes()
    if not lignes:
        return ""
    r = load("repro.json") or {}
    echecs = "".join(f"\n\n`{t['fichier']}`, fin de sortie :\n{t['sortie']}" for t in r["tests"] if t.get("etat") == "rouge" and t.get("sortie"))
    return section("Tests de reproduction (écrits avant le correctif, lancés sur le code de départ)",
                   ("\n".join(lignes) + (f"\nCause observée : {r['cause_observee']}" if r.get("cause_observee") else "")
                    + "\nUn test rouge reproduit le défaut : le correctif est fait quand il passe, sans l'affaiblir. Un symptôme "
                    "non reproduit ou un test déjà vert : la cause n'est pas comprise, c'est une hypothèse à vérifier d'abord."
                    + echecs[:3000]).replace("{" + "{", "{ {"))
