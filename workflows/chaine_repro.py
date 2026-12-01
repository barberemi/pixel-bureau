"""Chaîne d'implémentation (#76), « le test rouge d'abord » et le résumé de ta gate du plan : une sous-commande par étape Exec.

Quatrième script de la chaîne (chaine.py est au bord des 128 Kio d'un argument « python3 -c ») ; le commun est dans
_chaine.py, recopié au rendu.

  repro                             # stdin rapport du poste Plan : contexte du poste 🧪 Reproduction ; pas un correctif, ou
                                    # impl.repro à false : code 5 (le poste Plan saute à son rapport)
  rouge                             # stdin sortie de l'agent : ses tests commités puis lancés sur le code de départ ; chacun
                                    # doit être rouge (repro.json : rouge, vert, non_lance, absent)
  compris                           # « ce que j'ai compris », la reproduction et les questions à trancher, en tête de ta gate du plan

Un correctif livré sans que le défaut ait été reproduit corrige une cause supposée (rejeux du 2026-12-01 : deux correctifs
livrés avec six contrôles « ok », notés 18 et 46 contre la vraie PR ; ce qui manquait était du comportement non couvert).
Le test est écrit avant le plan des lots, par un agent qui n'a pas encore choisi sa solution, et un script vérifie qu'il
échoue sur le code de départ. Les vérifications du Code le relancent ensuite avec les autres tests du diff.
"""
import json, os, re, subprocess, sys, time
from _lib import CFG, get, read_json, send, write_json, write_text
from _chaine import *  # noqa: F401,F403  (recopié au rendu, comme _lib)
from _checks import CHECK_NEEDS, check_fill, check_lance  # noqa: F401  (recopié au rendu)
from _repro import repro_lignes, repro_md  # noqa: F401  (recopié au rendu)

MAX_TESTS = 3  # fichiers de test de reproduction lancés (les suivants : non lancés)
BUDGET = 1500  # secondes pour lancer les tests (l'étape Exec en a 1800 dans Kronn)


def actif_repro():
    return (CFG.get("impl") or {}).get("repro") is not False


def commandes_tests():
    return [c for c in (reglages().get("checks") or {}).get("tests") or [] if (c if isinstance(c, str) else c.get("cmd"))]


def cmd_repro():
    plan = parse(read_stdin()) or {}
    if not actif_repro() or plan.get("correctif") is not True or plan.get("concerne") is False:
        if os.path.exists(dossier("repro.json")):
            os.remove(dossier("repro.json"))  # le plan a changé d'avis (retour à la gate) : plus de reproduction à montrer
        print("pas de reproduction : " + ("coupée (impl.repro)" if not actif_repro() else "le poste Plan ne dit pas que c'est un correctif"))
        sys.exit(5)
    e, prev = etat(), load("repro.json") or {}
    avant = prev.get("avant") or git("rev-parse", "HEAD").strip()
    write_json(dossier("repro.json"), {"avant": avant})  # sans « tests » : rien à montrer tant que rouge n'a pas tourné
    parts = [f"Ticket {e.get('ticket')}, dépôt {e.get('repo')}, branche {e.get('branch')}. Copie de travail : {root()}.",
             perimetre(), rejoue(), non_fiable(),
             section("Ticket", open(dossier("ticket.md"), encoding="utf-8").read() if os.path.exists(dossier("ticket.md")) else "")]
    if os.path.exists(dossier("retours.md")):
        parts.append(section("Retours de l'humain (à respecter en priorité)", open(dossier("retours.md"), encoding="utf-8").read()))
    parts.append(section("Ce que le poste Plan a compris (une hypothèse tant qu'aucun test ne l'a montrée)", json.dumps(
        {k: plan.get(k) for k in ("comprehension", "symptomes", "criteres_acceptation", "fichiers", "zones_risque", "risques")},
        ensure_ascii=False, indent=1)[:12000]))
    cmds = [c if isinstance(c, str) else c.get("cmd") for c in commandes_tests()]
    parts.append(section("Commandes de test du dépôt", ("\n".join(f"- `{c}`" for c in cmds) + "\nLe Bureau relance tes fichiers de test avec "
                         "elles après toi ({worktree} = la copie de travail, {main} = le dépôt principal, {tests_php}, {tests_ts}, "
                         "{files} = tes fichiers). Un fichier qu'aucune ne prend ne sera pas lancé.") if cmds else
                         "aucune réglée (impl.repos.<dépôt>.checks.tests) : tes tests ne seront pas relancés, dis comment tu les as lancés"))
    if e.get("deps"):
        parts.append(section("Dépendances", "Déjà liées dans la copie de travail : " + ", ".join(e["deps"]) + ". Lance les tests directement, sans rien installer."))
    if prev.get("tests"):
        parts.append(section("Tes tests du passage précédent (déjà commités : corrige-les d'après les retours, ne repars pas de zéro)",
                             "\n".join(repro_lignes())))
    out("".join(parts))


def cmd_rouge():
    rep = parse(read_stdin()) or {}
    r = {"avant": (load("repro.json") or {}).get("avant") or depart(), "tests": [], "resume": rep.get("resume") or "",
         "cause_observee": cellule(rep.get("cause_observee") or "", 600),
         "non_reproduits": [n for n in rep.get("non_reproduits") or [] if isinstance(n, dict) and n.get("symptome")][:8]}
    tests = [t for t in rep.get("tests") or [] if isinstance(t, dict) and t.get("fichier")]
    la = [t["fichier"] for t in tests if os.path.exists(os.path.join(root(), t["fichier"]))]
    if la and git("status", "--porcelain", "--", *la).strip():  # l'agent n'a pas commité : le Bureau le fait, tests seuls
        git("add", "--", *la)
        git("commit", "--no-verify", "-s", "-m", f"test: {etat().get('ticket')} reproduit le défaut avant le correctif")
    r["hors_tests"] = [f for f in git("diff", "--name-only", f"{r['avant']}..HEAD").splitlines() if f and sorte(f) != "tests"]
    t0 = time.time()
    for i, t in enumerate(tests):
        f, item = t["fichier"], {"fichier": t["fichier"], "symptome": t.get("symptome") or "", "attendu": cellule(t.get("echec") or "", 300)}
        if f not in la:
            item["etat"] = "absent"
        elif i >= MAX_TESTS or time.time() - t0 > BUDGET:
            item["etat"] = "non_lance"
        else:
            codes, txt = [], ""
            for c in commandes_tests():
                raw = c if isinstance(c, str) else c.get("cmd") or ""
                cmd, kinds = fill(c, [f])
                need = CHECK_NEEDS.findall(raw)
                if not kinds["files"] or (need and not any(kinds[k] for k in need)):
                    continue
                code, sortie = check_lance(cmd, root(), 600)
                codes.append(code)
                txt = sortie if code else txt
            item["etat"] = "non_lance" if not codes else "rouge" if any(codes) else "vert"
            if txt:
                item["sortie"] = ANSI.sub("", txt)[-700:]
        r["tests"].append(item)
    write_json(dossier("repro.json"), r)
    print("\n".join(repro_lignes()).replace("{" + "{", "{ {"))


def liste(items):
    return "\n".join(f"- {x}" for x in items if x) or "- (rien)"


def cmd_compris():
    """« ✋ Ce que j'ai compris », en tête de ta gate du plan (une seule gate avant le code, à chaque ticket) : la
    compréhension du poste Plan, ce qui est à trancher, les chemins qu'il cite et qui n'existent pas. Changements = ta
    correction repart au poste Plan puis à l'orchestrateur, autant de tours que tu veux. Essai d'DM-6550 : le cadrage avait
    compris de travers, la chaîne a filé jusqu'au code ; la gate s'ouvre donc toujours (impl.gate_cadrage n'a plus d'effet)."""
    r = load("cadrage.json") or {}
    c = r.get("resultat") or {}
    qs = [q for q in c.get("questions") or [] if isinstance(q, dict) and q.get("question")]
    absents = (r.get("critique") or {}).get("absents") if isinstance(r.get("critique"), dict) else None
    parts = []
    if c.get("concerne") is False:
        parts.append(f"**🚫 Rien à faire dans {etat().get('repo')} ?** {c.get('hors_perimetre') or '(sans raison)'}\n"
                     "Rejeter : ce bureau s'arrête sans PR. Approuver : on continue quand même.")
    parts.append("**🎯 Compréhension**\n" + (c.get("comprehension") or c.get("resume") or "(absente)"))
    rep = repro_lignes()
    if rep:  # un correctif : ce que les tests écrits avant le code ont reproduit (chaine_repro.py rouge)
        cause = (load("repro.json") or {}).get("cause_observee")
        parts.append("**🧪 Reproduction** (tests écrits avant le correctif, lancés sur le code d'aujourd'hui)\n" + "\n".join(rep)
                     + (f"\nCause observée : {cause}" if cause else ""))
    if c.get("inclus") or c.get("exclus"):
        parts.append("**📦 Inclus**\n" + liste(c.get("inclus") or []) + "\n\n**🚧 Exclus**\n" + liste(c.get("exclus") or []))
    parts.append("**✅ Critères d'acceptation**\n" + liste(c.get("criteres_acceptation") or []))
    if qs:
        bloq = [q for q in qs if q.get("bloquante")]
        parts.append(f"**❓ À trancher** ({len(bloq)} bloquante{'s' if len(bloq) > 1 else ''})\n" + "\n".join(
            f"{i}. {'(bloquante) ' if q.get('bloquante') else ''}{q.get('question')}"
            + (f"\n   Hypothèse si pas de réponse : {q['hypothese']}" if q.get("hypothese") else "") for i, q in enumerate(qs, 1)))
    if absents:
        parts.append("**⚠️ Chemins cités introuvables** (l'orchestrateur les a vus)\n" + liste(absents[:10]))
    print("\n\n".join(parts))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    simple = {"repro": cmd_repro, "rouge": cmd_rouge, "compris": cmd_compris}
    if cmd in simple:
        return simple[cmd]()
    sys.exit(f"sous-commande inconnue : {cmd!r}")


if __name__ == "__main__":
    try:
        main(sys.argv)
    finally:  # même en sortie 5 ou en erreur : la reprise relit le dossier dans le cache
        try:
            sauve()
        except OSError:
            pass
