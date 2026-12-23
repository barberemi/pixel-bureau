"""Les fichiers de traduction exportés par Tools, posés dans le dépôt du site et livrés en PR (modèle traductions).

  python3 -c <ce script> prepare <ticket> <env> [oui]   # copie à jour de la base, Tools ouvert dans Chrome, carte de la gate
  python3 -c <ce script> pose <ticket>            # (après « Load », cliqué par toi à la gate) téléchargements posés
  python3 -c <ce script> pr <ticket>              # commit, push, PR prête, assignée, relecteurs demandés

Simulation (« oui » en 3e argument de prepare, gardé pour la suite) : tout tourne jusqu'à la pose des fichiers dans la
copie du Bureau, puis pr n'écrit rien sur GitHub (ni commit, ni push, ni PR) et rend la carte d'une gate finale : le
titre, la branche, les relecteurs, les langues et la description qu'aurait la PR, même quand rien ne change.

Réglage traductions (pack ou config) :
  {"url": "https://tools.{env}.exemple.test/projet/rubrique/translation", "envs": ["dev", "stg", "prd"],
   "repo": "owner/depot" (défaut : github.repo), "dossier": "application/translations", "downloads": "~/Downloads"}
Chaque fichier se télécharge par <url>/files/messages.<langue>.xlf, ouvert dans ton Chrome (ta session Tools) : il
arrive dans ton dossier de téléchargements, d'où il est relu (XLIFF, langue cible) puis copié sur l'existant.
Relecteurs : impl.repos.<dépôt>.reviewers, sans toi (github.login) ; label : impl.repos.<dépôt>.ci_label, sinon
impl.ci_label. Copie de travail : un clone du Bureau (~/.cache/pixel-bureau/traductions/repos), jamais ta copie à toi.
Codes de sortie (signaux exit_N de Kronn) : 2 réglage absent, 3 ticket, env ou branche refusés, 4 export Tools
incomplet ou illisible, 5 git ou gh en échec, 6 simulation finie (la carte de la gate finale, pas une panne).
"""
import glob, json, os, re, shutil, subprocess, sys, time
import xml.etree.ElementTree as ET
from _cfg import CFG
from _gate import carte

HOME = os.path.expanduser("~/.cache/pixel-bureau/traductions")
TICKET = re.compile(r"[A-Z][A-Z0-9]+-\d+")
FICHIER = re.compile(r"messages\.([a-z]{2,3}(?:[_-][A-Za-z]{2,4})?)\.xlf")
ATTENTE = 90  # secondes pour qu'un téléchargement arrive
TITRE = "feat(Wording):{t} update the translation files from the Tools export"


def fail(code, msg):
    print(msg)
    sys.exit(code)


def reglage():
    r = dict(CFG.get("traductions") or {})
    r.setdefault("repo", (CFG.get("github") or {}).get("repo") or "")
    r.setdefault("envs", ["dev", "stg", "prd"])
    r.setdefault("dossier", "application/translations")
    r.setdefault("downloads", "~/Downloads")
    return r


def depot(repo):
    """impl.repos.<dépôt> : base, relecteurs, label de CI."""
    impl = CFG.get("impl") or {}
    r = dict((impl.get("repos") or {}).get(repo) or {})
    r.setdefault("base", "main")
    if "ci_label" not in r:
        r["ci_label"] = impl.get("ci_label") or ""
    return r


def run(*args, cwd=None, ok=False):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if r.returncode and not ok:
        fail(5, f"`{' '.join(args[:4])}…` en échec : {(r.stderr or r.stdout).strip()[:400]}")
    return r


def dossier(ticket):
    return os.path.join(HOME, ticket)


def etat(ticket):
    try:
        with open(os.path.join(dossier(ticket), "etat.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        fail(3, f"{ticket} : aucune préparation trouvée, relance le workflow depuis le début.")


def garde(ticket, e):
    os.makedirs(dossier(ticket), exist_ok=True)
    with open(os.path.join(dossier(ticket), "etat.json"), "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)


def url_tools(r, env):
    return r["url"].replace("{env}", env).rstrip("/")


def clone(repo):
    path = os.path.join(HOME, "clones", repo.replace("/", "__"))
    if not os.path.isdir(os.path.join(path, ".git")):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        run("gh", "repo", "clone", repo, path)  # complet : Kronn 0.15.4 interdit à git de compléter un clone partiel
    run("git", "fetch", "--prune", "origin", cwd=path)
    return path


def ouvre(url):
    """L'adresse dans ton Chrome (ta session Tools, ton certificat), sans attendre."""
    return run("open", "-a", "Google Chrome", url, ok=True).returncode == 0


def cmd_prepare(ticket, env, simulation=False):
    r = reglage()
    if not r.get("url") or not r["repo"]:
        fail(2, "Réglage traductions absent (url de Tools, dépôt) : rien n'est préparé.")
    if not TICKET.fullmatch(ticket):
        fail(3, f"« {ticket} » n'est pas un ticket (ex. ABC-123) : rien n'est préparé.")
    if env not in r["envs"]:
        fail(3, f"Environnement « {env} » hors du réglage ({', '.join(r['envs'])}) : rien n'est préparé.")
    base, branche = depot(r["repo"])["base"], f"feat/{ticket}-translations"
    src = clone(r["repo"])
    existe = run("git", "ls-remote", "--exit-code", "--heads", "origin", branche, cwd=src, ok=True).returncode == 0
    if existe and not simulation:  # en simulation rien n'est poussé : la branche distante reste telle quelle
        fail(3, f"La branche {branche} existe déjà sur {r['repo']} (une PR en cours ?) : rien n'est préparé.")
    copie = os.path.join(dossier(ticket), "copie")
    if os.path.isdir(copie):  # un essai précédent du même ticket : repart de la base à jour
        run("git", "worktree", "remove", "--force", copie, cwd=src, ok=True)
        shutil.rmtree(copie, ignore_errors=True)
    run("git", "worktree", "prune", cwd=src)
    run("git", "worktree", "add", "-f", "-B", branche, copie, f"origin/{base}", cwd=src)
    url = url_tools(r, env)
    garde(ticket, {"ticket": ticket, "env": env, "url": url, "repo": r["repo"], "base": base, "branche": branche,
                   "clone": src, "copie": copie, "debut": time.time(), "simulation": simulation})
    chrome = ouvre(url)
    print(carte("regarder", ticket + (" · SIMULATION" if simulation else ""),
                f"Tools {env.upper()} {'ouvert dans ton Chrome' if chrome else 'à ouvrir dans ton Chrome'} : 1. allume le VPN, "
                "2. connecte-toi à Tools, 3. clique sur « Load latest translation files » et attends que « Last import » "
                "change, puis valide.",
                "VPN + connexion + « Load » faits ?",
                [("✅", "Approuver", "chaque langue est téléchargée dans ton Chrome et posée sur la branche ; "
                  + ("simulation : rien n'est poussé, la description de la PR est montrée à la fin" if simulation
                     else "la PR part ensuite, prête à relire")),
                 ("⛔", "Rejeter", "rien n'est chargé ni poussé")],
                essentiel=[f"🌐 {url}", f"🌿 {branche} depuis origin/{base} à jour ({r['repo']})"],
                alertes=(() if chrome else ("⚠ Chrome ne s'est pas ouvert : ouvre l'adresse toi-même.",))
                + (("⚠ La branche existe déjà sur GitHub : sans la simulation, ce ticket serait refusé.",) if existe else ())))


def arrive(dl, nom, depuis, fin):
    """Le fichier téléchargé (« messages.nl.xlf », ou « messages.nl (1).xlf » si un plus ancien est là), le plus récent
    arrivé depuis le lancement ; None une fois le délai passé."""
    racine, ext = os.path.splitext(nom)
    while True:
        vus = [p for p in glob.glob(os.path.join(glob.escape(dl), glob.escape(racine) + "*" + ext))
               if re.fullmatch(re.escape(racine) + r"(?: \(\d+\))?" + re.escape(ext), os.path.basename(p))
               and os.path.getmtime(p) >= depuis]
        if vus:
            return max(vus, key=os.path.getmtime)
        if time.time() > fin:
            return None
        time.sleep(1)


def cles(xml):
    """{resname ou id : texte cible} d'un XLIFF 1.2, et sa langue cible ; ValueError s'il n'en est pas un."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as e:
        raise ValueError(f"XML illisible ({e})")
    if not root.tag.endswith("xliff"):
        raise ValueError("pas un XLIFF")
    f = next((x for x in root.iter() if x.tag.endswith("}file") or x.tag == "file"), None)
    out = {}
    for u in root.iter():
        if u.tag.endswith("trans-unit"):
            t = next((x for x in u if x.tag.endswith("target")), None)
            out[u.get("resname") or u.get("id")] = "".join(t.itertext()) if t is not None else ""
    return out, (f.get("target-language") if f is not None else None)


def ecarts(avant, apres):
    return ({k for k in apres if k not in avant}, {k for k in apres if k in avant and apres[k] != avant[k]},
            {k for k in avant if k not in apres})


def cmd_pose(ticket):
    e, r = etat(ticket), reglage()
    dest = os.path.join(e["copie"], r["dossier"])
    noms = sorted(os.path.basename(p) for p in glob.glob(os.path.join(dest, "messages.*.xlf"))
                  if FICHIER.fullmatch(os.path.basename(p)))  # les langues du dépôt : celles que Tools exporte
    if not noms:
        fail(4, f"Aucun messages.<langue>.xlf dans {r['dossier']} : aucune langue à télécharger, rien n'est posé.")
    dl, depuis = os.path.expanduser(r["downloads"]), time.time() - 1
    for n in noms:
        ouvre(f"{e['url']}/files/{n}")
        time.sleep(0.3)  # les onglets un par un, pas en rafale
    fin, lignes, manquants, recus = time.time() + ATTENTE, [], [], []
    for n in noms:
        p = arrive(dl, n, depuis, fin)
        if not p:
            manquants.append(n)
            continue
        recus.append(p)
        with open(p, encoding="utf-8") as f:
            nouveau = f.read()
        lang = FICHIER.fullmatch(n).group(1)
        try:
            apres, cible = cles(nouveau)
        except ValueError as err:
            fail(4, f"{n} : {err}. Rien n'est poussé.")
        if cible and cible.replace("_", "-").lower() != lang.replace("_", "-").lower():
            fail(4, f"{n} : langue cible {cible}, pas {lang}. Rien n'est poussé.")
        cible_p = os.path.join(dest, n)
        try:
            with open(cible_p, encoding="utf-8") as f:
                avant = cles(f.read())[0]
        except (OSError, ValueError):
            avant = {}
        os.makedirs(dest, exist_ok=True)
        with open(cible_p, "w", encoding="utf-8") as f:
            f.write(nouveau)
        aj, mo, su = ecarts(avant, apres)
        lignes.append({"langue": lang, "fichier": n, "nouveau": not avant, "cles": len(apres),
                       "ajoutees": sorted(aj), "modifiees": sorted(mo), "supprimees": sorted(su)})
    if manquants:
        fail(4, f"Téléchargement(s) non arrivé(s) en {ATTENTE} s dans {dl} : {', '.join(manquants)}. Rien n'est poussé.")
    for p in recus:  # les copies posées dans le dépôt : le dossier de téléchargements reste propre pour la prochaine fois
        os.remove(p)
    change = bool(run("git", "status", "--porcelain", "--", r["dossier"], cwd=e["copie"]).stdout.strip())
    e.update(langues=lignes, change=change)
    garde(ticket, e)
    print(f"{len(lignes)} langue(s) posée(s) dans {r['dossier']} ({e['branche']}).")
    for x in lignes:
        print(f"- {x['fichier']} : +{len(x['ajoutees'])} ~{len(x['modifiees'])} -{len(x['supprimees'])}" + (" (nouvelle langue)" if x["nouveau"] else ""))
    if not change:
        print("Aucune traduction ne change par rapport à la base : pas de commit, pas de PR.")


def liste(cles_, n=15):
    return ", ".join(f"`{k}`" for k in cles_[:n]) + (f" et {len(cles_) - n} autre(s)" if len(cles_) > n else "")


def corps(e):
    site = ((CFG.get("jira") or {}).get("site") or "").rstrip("/")
    t = f"[{e['ticket']}]({site}/browse/{e['ticket']})" if site else e["ticket"]
    ls = e.get("langues") or []
    touchees = [x for x in ls if x["ajoutees"] or x["modifiees"] or x["supprimees"]]
    out = ["## De quoi on parle ?",
           f"Du ticket {t} : les fichiers de traduction mis à jour depuis l'export Tools ({e['env'].upper()}).", "",
           "## Comment j'ai réglé le problème ?",
           f"- [x] Remplacé les {len(ls)} `{reglage()['dossier']}/messages.*.xlf` par l'export Tools, sur la base de `{e['base']}` à jour.",
           "- [x] Tests : rien à couvrir, ce sont des fichiers générés.", "",
           "## Ce qui change", "", "| Langue | Ajoutées | Modifiées | Supprimées |", "|---|---|---|---|"]
    out += [f"| {x['langue']}{' (nouvelle)' if x['nouveau'] else ''} | {len(x['ajoutees'])} | {len(x['modifiees'])} | {len(x['supprimees'])} |" for x in ls]
    if touchees:
        out += ["", "<details><summary>Clés par langue</summary>", ""]
        for x in touchees:
            parts = [f"{nom} : {liste(x[k])}" for nom, k in (("ajoutées", "ajoutees"), ("modifiées", "modifiees"), ("supprimées", "supprimees")) if x[k]]
            out.append(f"- **{x['langue']}** : " + " ; ".join(parts))
        out += ["", "</details>"]
    sup = sorted({k for x in ls for k in x["supprimees"]})
    out += ["", "## Comment on teste ?",
            "1. Ouvrir une page qui affiche une clé modifiée, sur une édition de la langue concernée : le nouveau texte s'affiche.",
            "2. Rejouer sur une édition RTL (AR, FA) si elle est touchée."]
    if sup:
        out.append(f"3. Clés supprimées ({liste(sup, 10)}) : vérifier qu'aucun code ne les lit encore (`git grep`).")
    return "\n".join(out) + "\n"


def relecteurs(d):
    moi = ((CFG.get("github") or {}).get("login") or "").lower()
    return [x for x in d.get("reviewers") or [] if x and x.lower() != moi]


def simulation(ticket, e):
    """Rien sur GitHub : la carte de la gate finale (titre, branche, relecteurs, langues, description qu'aurait la PR),
    même quand rien ne change ; code 6 pour que Kronn aille à cette gate (un vrai run s'arrête après la PR)."""
    d, change = depot(e["repo"]), bool(e.get("change"))
    qui = relecteurs(d)
    stat = run("git", "diff", "--stat", "--", reglage()["dossier"], cwd=e["copie"]).stdout.rstrip() if change else ""
    langues = "\n".join(f"- {x['fichier']} : +{len(x['ajoutees'])} ~{len(x['modifiees'])} -{len(x['supprimees'])}"
                         + (" (nouvelle langue)" if x["nouveau"] else "") for x in e.get("langues") or [])
    print(carte("pret" if change else "regarder", ticket + " · SIMULATION",
                f"Rien n'est commité, poussé ni créé sur {e['repo']} : voici la PR qui serait partie."
                if change else "Aucune traduction ne change par rapport à la base : sans simulation, aucune PR ne partirait. "
                "Voici ce qu'elle aurait été.",
                "Simulation lue ?",
                [("✅", "Approuver", "fin du run, rien n'est fait"), ("⛔", "Rejeter", "fin du run, rien n'est fait non plus")],
                essentiel=[f"📝 {TITRE.format(t=ticket)}", f"🌿 {e['branche']} -> {e['base']} ({e['repo']})",
                           "👤 Assignée à toi" + (f", relecture demandée à {', '.join('@' + x for x in qui)}" if qui else "")
                           + (f", label {d['ci_label']}" if d.get("ci_label") else "")],
                sections=[("Fichiers", stat), ("Langues", langues), ("Description de la PR", corps(e))]))
    sys.exit(6)


def cmd_pr(ticket):
    e = etat(ticket)
    if e.get("simulation"):
        return simulation(ticket, e)
    if not e.get("change"):
        print(f"{ticket} : aucune traduction ne change, pas de PR.")
        return
    copie, d = e["copie"], depot(e["repo"])
    qui = relecteurs(d)
    run("git", "add", "--", os.path.join(reglage()["dossier"], "messages.*.xlf"), cwd=copie)
    run("git", "commit", "--no-verify", "-m", TITRE.format(t=ticket), cwd=copie)
    run("git", "push", "-u", "origin", f"HEAD:{e['branche']}", cwd=copie)
    corps_p = os.path.join(dossier(ticket), "pr_body.md")
    with open(corps_p, "w", encoding="utf-8") as f:
        f.write(corps(e))
    args = ["gh", "pr", "create", "-R", e["repo"], "--base", e["base"], "--head", e["branche"], "--title", TITRE.format(t=ticket),
            "--body-file", corps_p, "--assignee", "@me"] + (["--reviewer", ",".join(qui)] if qui else [])
    url = run(*args, cwd=copie).stdout.strip().splitlines()[-1]
    label = ""
    if d.get("ci_label"):
        ok = run("gh", "pr", "edit", url, "--add-label", d["ci_label"], ok=True).returncode == 0
        label = f", label {d['ci_label']} {'posé' if ok else 'non posé'}"
    e["pr"] = url
    garde(ticket, e)
    print(f"PR prête à relire : {url}\nAssignée à toi{', relecture demandée à ' + ', '.join('@' + x for x in qui) if qui else ''}{label}.")


def main(argv):
    cmd, args = (argv[1] if len(argv) > 1 else ""), [a.strip() for a in argv[2:]] + ["", "", ""]
    if cmd == "prepare":
        return cmd_prepare(args[0].upper(), args[1].lower(), args[2].lower() == "oui")
    if cmd == "pose":
        return cmd_pose(args[0].upper())
    if cmd == "pr":
        return cmd_pr(args[0].upper())
    fail(3, f"sous-commande inconnue : {cmd!r}")


if __name__ == "__main__":
    main(sys.argv)
