"""Preuve visuelle d'une PR (.github/workflows/captures.yml, et visual-refs.yml après le commit des références).

  python3 tools/captures_pr.py                    # commentaire « avant / après » + contrôle de la section 📸 Captures
  python3 tools/captures_pr.py --commentaire-seul  # le commentaire seulement (visual-refs.yml, après son commit)

Lit dans l'environnement : GH_TOKEN, REPO (owner/dépôt), PR (numéro), BASE_SHA, HEAD_SHA, et pour le contrôle PR_BODY
(corps de la PR) et LABELS (noms séparés par des virgules) ; COMMENTER=0 n'écrit rien sur la PR (branche d'un fork).

1. Avant / après : les PNG changés sous tests/visual/ et guide/img/ (comparaison base...tête de l'API GitHub) sont posés
   dans UN commentaire repéré par MARQUE, mis à jour sur place ; images servies par raw.githubusercontent.com (dépôt
   public), à leur commit exact, MAX_IMG au plus, le reste en liste.
2. Contrôle : un changement qui se voit (VISIBLE) demande une preuve. Elle vient d'une image dans la section 📸 Captures
   du corps, ou des PNG changés du point 1 ; « rien de visible » ne suffit pas, seul le label DISPENSE (posé par le
   mainteneur) lève la règle. Un changement invisible passe toujours.
"""
import json, os, re, subprocess, sys, urllib.parse

MARQUE = "<!-- avant-apres -->"
MAX_IMG = 8
DISPENSE = "rien de visible"
# ce qui change l'affichage : la page, ses sprites et plans, les jeux des Combles, les captures elles-mêmes
VISIBLE = ("page/src/", "sprites/", "layouts/", "arcade/", "guide/img/", "tests/visual/")
IMAGES = ("tests/visual/", "guide/img/")
TITRE = re.compile(r"^##\s*📸\s*Captures\s*$", re.M)
IMG = re.compile(r"!\[[^\]]*\]\([^)]+\)|<img\b|https://github\.com/user-attachments/\S+|\.(png|gif|webp|jpe?g|mp4|webm)\b", re.I)


def section(body):
    """Texte de la section « 📸 Captures » jusqu'au titre ## suivant, sans les commentaires HTML du modèle."""
    body = (body or "").replace("\r\n", "\n")
    m = TITRE.search(body)
    if not m:
        return ""
    reste = body[m.end():]
    fin = re.search(r"^##\s", reste, re.M)
    return re.sub(r"<!--.*?-->", "", reste[:fin.start()] if fin else reste, flags=re.S).strip()


def a_une_image(texte):
    return bool(IMG.search(texte or ""))


def visibles(fichiers):
    return [f["filename"] for f in fichiers if f["filename"].startswith(VISIBLE)]


def images(fichiers):
    """PNG changés sous IMAGES : [(chemin, statut, ancien chemin)] ; les références visuelles d'abord, puis les captures
    du guide, la galerie des habillages (refaite en entier à chaque label) en dernier."""
    rang = lambda x: (0 if x[0].startswith("tests/visual/") else 2 if x[0].startswith("guide/img/habillages/") else 1)
    return sorted([(f["filename"], f["status"], f.get("previous_filename") or f["filename"]) for f in fichiers
                   if f["filename"].startswith(IMAGES) and f["filename"].lower().endswith(".png")], key=rang)


def raw(repo, sha, chemin):
    return f"https://raw.githubusercontent.com/{repo}/{sha}/{urllib.parse.quote(chemin)}"


def commentaire(repo, base, tete, imgs):
    """Corps du commentaire ; None sans image changée."""
    if not imgs:
        return None
    lignes = [MARQUE, f"## 📸 Avant / après ({len(imgs)} image{'s' if len(imgs) > 1 else ''})", "",
              f"Captures changées entre `{base[:7]}` (base) et `{tete[:7]}` (tête), posées par la CI.", ""]
    for chemin, statut, ancien in imgs[:MAX_IMG]:
        av = "*(nouvelle)*" if statut == "added" else f'<img src="{raw(repo, base, ancien)}" width="400">'
        ap = "*(supprimée)*" if statut == "removed" else f'<img src="{raw(repo, tete, chemin)}" width="400">'
        lignes += [f"**`{chemin}`**", "", "| Avant | Après |", "|---|---|", f"| {av} | {ap} |", ""]
    if len(imgs) > MAX_IMG:
        lignes += [f"Et {len(imgs) - MAX_IMG} autre(s) :", ""] + [f"- `{c}`" for c, _, _ in imgs[MAX_IMG:]]
    return "\n".join(lignes).rstrip() + "\n"


def verdict(body, labels, fichiers):
    """(ok, message) du contrôle de la section 📸 Captures."""
    vus = visibles(fichiers)
    if not vus:
        return True, "Aucun fichier qui change l'affichage : pas de capture demandée."
    if DISPENSE in labels:
        return True, f"Label « {DISPENSE} » : contrôle levé par le mainteneur."
    if images(fichiers):
        return True, "Preuve : les captures changées sont posées en commentaire avant / après."
    if a_une_image(section(body)):
        return True, "Preuve : une image dans la section 📸 Captures."
    exemples = ", ".join(vus[:3]) + (" …" if len(vus) > 3 else "")
    return False, ("Cette PR change l'affichage (" + exemples + ") sans preuve : mets une capture avant / après dans la "
                   "section « 📸 Captures » (même vue, même thème, même heure de la démo), ou pose le label « références "
                   f"visuelles ». Si rien ne se voit vraiment, le mainteneur pose le label « {DISPENSE} ».")


def gh(*args, entree=None):
    r = subprocess.run(["gh", "api", *args], input=entree, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip())
    return json.loads(r.stdout) if r.stdout.strip() else None


def fichiers_pr(repo, base, tete):
    return (gh(f"repos/{repo}/compare/{base}...{tete}") or {}).get("files") or []


def poser(repo, pr, corps):
    """Crée ou met à jour le commentaire MARQUE ; sans image changée, retire l'ancien s'il y en a un."""
    vieux = [c for c in gh("--paginate", f"repos/{repo}/issues/{pr}/comments") or [] if MARQUE in (c.get("body") or "")]
    if corps is None:
        for c in vieux:
            gh("-X", "DELETE", f"repos/{repo}/issues/comments/{c['id']}")
        return "aucune capture changée"
    data = json.dumps({"body": corps})
    if vieux:
        gh("-X", "PATCH", f"repos/{repo}/issues/comments/{vieux[0]['id']}", "--input", "-", entree=data)
        return "commentaire mis à jour"
    gh("-X", "POST", f"repos/{repo}/issues/{pr}/comments", "--input", "-", entree=data)
    return "commentaire posé"


def main(argv):
    e = os.environ
    repo, pr, base, tete = e["REPO"], e["PR"], e["BASE_SHA"], e["HEAD_SHA"]
    fichiers = fichiers_pr(repo, base, tete)
    if e.get("COMMENTER", "1") != "0":
        print("avant / après :", poser(repo, pr, commentaire(repo, base, tete, images(fichiers))))
    if "--commentaire-seul" in argv:
        return 0
    labels = {x.strip() for x in (e.get("LABELS") or "").split(",") if x.strip()}
    ok, msg = verdict(e.get("PR_BODY") or "", labels, fichiers)
    print(msg if ok else f"::error title=Captures::{msg}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
