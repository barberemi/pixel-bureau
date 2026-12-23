"""Les failles de sécurité des dépendances, relevées chaque matin dépôt par dépôt, corrigées en un ticket et une PR après ta
validation (modèles cve, le cron, et cve_repo, un run par dépôt).

  python3 -c <ce script> lances                      # (cron) le compte rendu : quels dépôts ont eu leur run
  python3 -c <ce script> releve <run> <dépôt>        # l'audit sur la base à jour ; avis : mise à jour, carte de la gate
  python3 -c <ce script> doublon <run>               # (après ta gate) une PR ouverte entre-temps couvre déjà tout : code 3
  python3 -c <ce script> champs <run> <sprints> <epics> <moi>   # le corps de création du ticket (et du retrait de labels), en JSON
  python3 -c <ce script> pr <run> <ticket>            # branche, commit signé, push, PR assignée et étiquetée
  python3 -c <ce script> transition < transitions.json   # l'id de la transition vers En cours
  python3 -c <ce script> fin <run> <ticket>           # le compte rendu, copie de travail retirée
  python3 -c <ce script> rien <message du relevé> <run>   # rien à faire (code 3 du relevé ou de doublon) : succès

Un run de cve_repo = un relevé d'un dépôt : toutes ses failles du matin dans UN ticket et UNE PR, à SA gate ; un dépôt qui
attend ta validation ne bloque pas les autres. Workflow partagé (plusieurs personnes ont le cron) : un avis déjà cité dans
le corps d'une PR ouverte du dépôt est déjà pris. Tous pris : le run s'arrête en succès, au relevé comme juste après ta gate
(elle peut attendre des heures) ; une partie : seuls les autres sont traités, sauf si
le job est un check requis (bloquant) : des PR partielles se bloqueraient, une seule corrige alors tout
et remplace les autres (sauf une PR qui corrige un avis que la mise à jour laisse : à garder, et dite).
Le lock de la base a changé pendant l'attente (correctif mergé) : échec, à relancer.

Le cron tourne à cve.heure, heure du bureau (fuseau posé sur le déclencheur), du lundi au jeudi (pas le vendredi, veille de
week-end). Le code 3 mène à l'étape rien (exit 0) : un matin sans faille finit en succès, pas en échec.

L'outil de chaque dépôt (cve.repos[].outil) :
- composer : dans Docker (image composer:<composer>, la version qui a écrit le lock, plugin-api-version), ni PHP ni Composer
  sur le poste ; sans plugins ni scripts, extensions PHP ignorées (config.platform du dépôt fait foi), aucun vendor installé ;
- cargo : cargo et cargo-audit du poste (~/.cargo/bin), toolchain du dépôt (rust-toolchain.toml). Seules les vulnérabilités
  comptent, comme en CI ; pas les avertissements (paquet non maintenu, version retirée).
Seul le lock change. Copie de travail : un clone du Bureau (~/.cache/pixel-bureau/cve/clones), jamais ta copie à toi.

Réglage cve (pack ou config) : repos, un objet par dépôt ; toute clé d'un dépôt peut aussi s'écrire à la racine de cve, elle
vaut alors pour tous. Sans repos : un seul dépôt, décrit à la racine.
  {"heure": 9, "repos": [{"repo": "owner/depot" (sans repos, défaut : github.repo), "outil": "composer" ou "cargo",
   "base": "main", "dossier": "application" (où est le lock ; cargo : la racine), "composer": "2.11",
   "type": "Story", "points": 1, "labels": ["CVE"], "composant": "",
   "labels_retires": [] (labels qu'une automatisation Jira pose à la création, retirés une fois la PR ouverte),
   "epic": "Maintenance {annee}" (résumé exact de l'épic parent de l'année, cherché dans Jira ; vide : sans parent),
   "priorite": "" (vide : celle par défaut de Jira), "champs": {} (autres champs de création, tels quels),
   "titre_pr": "fix(CVE):{cle} bump {paquets}", "pr_labels": ["ci-test", "skip-auto-review"] (labels du dépôt GitHub),
   "label_ci": "ci-test" (celui de pr_labels qui lance la CI : posé en dernier, un label posé après relancerait une CI vide),
   "job": "Composer audit" (le nom du job CI d'audit, cité dans le ticket et la PR ; cargo : « Cargo audit »),
   "bloquant": true (ce job est un check requis : il empêche le merge ; false : il est rouge, sans empêcher le merge),
   "env": "l'env de branche" (où se fait la recette), "parcours": "les pages principales du site" (ce qu'on y vérifie),
   "appareils": "un navigateur desktop",
   "verifs": [] (commandes de la CI citées dans la validation de la PR, ex. ["make test"])}]}
Codes de sortie (signaux exit_N de Kronn) : 2 réglage absent, 3 rien à faire (aucun avis, ou tous déjà pris),
4 outil d'audit en échec (Docker, Composer, cargo), 5 git ou gh en échec, ou relevé introuvable après ta gate, 6 des avis
qu'aucune mise à jour compatible ne corrige : à traiter à la main, ni ticket ni PR proposés. Seul le 3 finit en succès.
"""
import datetime, json, os, re, shutil, subprocess, sys, time
from zoneinfo import ZoneInfo
from _cfg import CFG
from _gate import carte

HOME = os.path.expanduser("~/.cache/pixel-bureau/cve")
GARDE_JOURS = 30  # relevés plus anciens effacés (gate rejetée, run coupé) ; un relevé en attente ne garde que son état et son lock
GRAVE = {"critical": 0, "high": 1, "medium": 2, "low": 3}
# Kronn lance les scripts avec un PATH parfois vide : Docker est cherché aussi à ses places habituelles
DOCKERS = ("/usr/local/bin/docker", "/opt/homebrew/bin/docker", "/Applications/Docker.app/Contents/Resources/bin/docker")


def fail(code, msg):
    print(msg)
    sys.exit(code)


# ce qui change d'un outil à l'autre ; dossier et job : défauts du réglage
OUTILS = {"composer": {"nom": "Composer", "lock": "composer.lock", "audit": "composer audit", "dossier": "application", "job": "Composer audit"},
          "cargo": {"nom": "Cargo", "lock": "Cargo.lock", "audit": "cargo audit", "dossier": ".", "job": "Cargo audit"}}


def depots():
    """Le réglage de chaque dépôt, les clés communes de cve dessous ; sans cve.repos : le seul dépôt décrit à la racine."""
    c = dict(CFG.get("cve") or {})
    liste = c.pop("repos", None) or [{"repo": c.get("repo") or (CFG.get("github") or {}).get("repo") or ""}]
    return [{**c, **d} for d in liste if d.get("repo")]


def reglage(repo):
    r = next((d for d in depots() if d["repo"] == repo), None)
    if r is None:
        fail(2, f"Dépôt « {repo} » absent du réglage cve : rien n'est relevé.")
    r.setdefault("outil", "composer")
    if r["outil"] not in OUTILS:
        fail(2, f"Outil « {r['outil']} » inconnu pour {repo} (réglage cve) : {', '.join(OUTILS)}.")
    r.setdefault("base", "main")
    r.setdefault("dossier", OUTILS[r["outil"]]["dossier"])
    r.setdefault("composer", "2.11")
    r.setdefault("type", "Story")
    r.setdefault("points", 1)
    r.setdefault("labels", ["CVE"])
    r.setdefault("labels_retires", [])
    r.setdefault("epic", "")
    r.setdefault("titre_pr", "fix(CVE):{cle} bump {paquets}")
    r.setdefault("pr_labels", ["ci-test", "skip-auto-review"])
    r.setdefault("label_ci", "ci-test")
    r.setdefault("bloquant", True)
    r.setdefault("job", OUTILS[r["outil"]]["job"])
    r.setdefault("env", "l'env de branche")
    r.setdefault("parcours", "les pages principales du site")
    r.setdefault("appareils", "un navigateur desktop")
    r.setdefault("verifs", [])
    return r


def outil(e):
    return OUTILS[e.get("outil") or "composer"]


def lock_de(e):
    """Le chemin du lock dans le dépôt."""
    return os.path.normpath(os.path.join(e["dossier"], outil(e)["lock"]))


def tz():
    return ZoneInfo((CFG.get("rhythm") or {}).get("timezone") or "Europe/Paris")


def maintenant():
    return datetime.datetime.now(tz())


def run(*args, cwd=None, ok=False, code=5, entree=None, env=None):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, input=entree, env=env)
    if r.returncode and not ok:
        fail(code, f"`{' '.join(args[:4])}…` en échec : {(r.stderr or r.stdout).strip()[-600:]}")
    return r


def dossier(run_id):
    return os.path.join(HOME, re.sub(r"[^\w.-]", "_", run_id or "sans-run"))


def lit(run_id):
    try:
        with open(os.path.join(dossier(run_id), "etat.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        fail(5, f"Run {run_id} : relevé introuvable, rien n'est créé. Relance le workflow depuis le début.")  # jamais 3 : un succès


def garde(run_id, e):
    os.makedirs(dossier(run_id), exist_ok=True)
    with open(os.path.join(dossier(run_id), "etat.json"), "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)


def clone(repo):
    path = os.path.join(HOME, "clones", repo.replace("/", "__"))
    if not os.path.isdir(os.path.join(path, ".git")):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        run("gh", "repo", "clone", repo, path)  # complet : Kronn 0.15.4 interdit à git de compléter un clone partiel
    # fetch et push passent par git seul : gh lui prête sa connexion (poste sans credential helper, GH_TOKEN)
    # la valeur vide d'abord : elle écarte les helpers du poste, dont un vieux jeton passerait avant gh
    run("git", "config", "--replace-all", "credential.https://github.com.helper", "", cwd=path)
    run("git", "config", "--add", "credential.https://github.com.helper", "!gh auth git-credential", cwd=path)
    run("git", "fetch", "--prune", "origin", cwd=path)
    return path


def menage(src, garde_run):
    """Les relevés de plus de GARDE_JOURS jours : gate rejetée ou run coupé, rien ne les retire sinon."""
    limite = time.time() - GARDE_JOURS * 86400
    for nom in os.listdir(HOME) if os.path.isdir(HOME) else []:
        p = os.path.join(HOME, nom)
        try:
            if nom in ("clones", "repos") or p == dossier(garde_run) or not os.path.isdir(p) or os.path.getmtime(p) > limite:
                continue
        except OSError:  # retiré entre-temps par le run d'un autre dépôt, lancé au même moment
            continue
        run("git", "worktree", "remove", "--force", os.path.join(p, "copie"), cwd=src, ok=True)
        shutil.rmtree(p, ignore_errors=True)
    run("git", "worktree", "prune", cwd=src, ok=True)


def docker():
    for d in [shutil.which("docker")] + list(DOCKERS):
        if d and os.path.exists(d):
            return d
    fail(4, "Docker introuvable : Composer tourne dans un conteneur (image composer). Lance Docker Desktop puis relance.")


def composer(app, version, *args, ok=False):
    """Composer dans Docker sur le dossier du dépôt (composer.json et .lock) : ton uid (fichiers à toi), sans plugins."""
    return run(docker(), "run", "--rm", "-u", f"{os.getuid()}:{os.getgid()}", "-e", "COMPOSER_HOME=/tmp/composer",
               # sans elle, un seul paquet sans version saine fait refuser toute la mise à jour ; le second audit juge le résultat.
               # Les avis seulement : les versions signalées malveillantes restent bloquées
               "-e", "COMPOSER_POLICY_ADVISORIES_BLOCK=0",
               "-v", f"{app}:/app", "-w", "/app", f"composer:{version}", *args, "--no-plugins", "--no-interaction",
               ok=ok, code=4)


def audit_composer(app, version):
    """{paquet: [avis]} de composer audit sur le lock ; code 1 = des avis, pas une panne."""
    r = composer(app, version, "audit", "--locked", "--format=json", ok=True)
    try:
        d = json.loads(r.stdout[r.stdout.find("{"):])
    except ValueError:
        fail(4, f"composer audit illisible (code {r.returncode}) : {(r.stderr or r.stdout).strip()[-600:]}")
    a = d.get("advisories") or {}
    return {p: list(v.values()) if isinstance(v, dict) else list(v) for p, v in (a.items() if isinstance(a, dict) else [])}


def cargo(app, *args, ok=False):
    """cargo du poste, dans le dossier du dépôt (sa toolchain) ; ~/.cargo/bin en tête du PATH, parfois vide sous Kronn."""
    path = os.pathsep.join([os.path.expanduser("~/.cargo/bin"), os.environ.get("PATH") or "/usr/bin:/bin", "/opt/homebrew/bin", "/usr/local/bin"])
    exe = shutil.which("cargo", path=path)
    if not exe:
        fail(4, "cargo introuvable (~/.cargo/bin) : installe Rust (rustup), puis `cargo install cargo-audit --locked`.")
    return run(exe, *args, cwd=app, ok=ok, code=4, env={**os.environ, "PATH": path})


def severite(cvss):
    """La sévérité d'un vecteur CVSS 3 ; "" sans vecteur ou dans une autre version (RustSec publie aussi du CVSS 4) : non notée."""
    v = dict(x.split(":", 1) for x in str(cvss or "").split("/") if ":" in x)
    if not str(v.get("CVSS")).startswith("3"):
        return ""
    try:
        large = v["S"] == "C"
        cia = {"H": .56, "L": .22, "N": 0}
        iss = 1 - (1 - cia[v["C"]]) * (1 - cia[v["I"]]) * (1 - cia[v["A"]])
        impact = 7.52 * (iss - .029) - 3.25 * (iss - .02) ** 15 if large else 6.42 * iss
        pr = {"N": .85, "L": .68 if large else .62, "H": .5 if large else .27}[v["PR"]]
        expl = 8.22 * {"N": .85, "A": .62, "L": .55, "P": .2}[v["AV"]] * {"L": .77, "H": .44}[v["AC"]] * pr * {"N": .85, "R": .62}[v["UI"]]
    except KeyError:
        return ""
    note = 0 if impact <= 0 else min((1.08 if large else 1) * (impact + expl), 10)
    note = -(-round(note * 100000) // 10000) / 10  # arrondi au dixième supérieur, comme la norme
    return "critical" if note >= 9 else "high" if note >= 7 else "medium" if note >= 4 else "low" if note > 0 else ""


def audit_cargo(app):
    """{paquet: [avis]} de cargo audit, à la forme de Composer ; les vulnérabilités seulement, pas les avertissements."""
    r = cargo(app, "audit", "--json", ok=True)
    try:
        liste = json.loads(r.stdout[r.stdout.find("{"):])["vulnerabilities"]["list"]
    except (ValueError, KeyError, TypeError):
        fail(4, f"cargo audit illisible (code {r.returncode}) : {(r.stderr or r.stdout).strip()[-600:]}")
    out = {}
    for x in liste:
        a, v = x["advisory"], x.get("versions") or {}
        sures = ", ".join(list(v.get("patched") or []) + list(v.get("unaffected") or []))
        out.setdefault(x["package"]["name"], []).append({
            "advisoryId": a["id"], "aliases": list(a.get("aliases") or []), "title": a.get("title") or "", "severity": severite(a.get("cvss")),
            "link": f"https://rustsec.org/advisories/{a['id']}.html", "affectedVersions": f"toutes sauf {sures}" if sures else "toutes",
            "reportedAt": a.get("date") or "", "version": x["package"].get("version") or ""})
    return out


def audit(app, r):
    return audit_cargo(app) if r["outil"] == "cargo" else audit_composer(app, r["composer"])


def paquets_maj(e):
    """Les paquets visés, comme la commande de mise à jour les attend : cargo veut la version (un lock peut en avoir deux)."""
    if e.get("outil") == "cargo":
        return sorted({f"{p}@{x['version']}" for p, xs in e["avis"].items() for x in xs})
    return sorted(e["avis"])


def commande(e):
    if e.get("outil") == "cargo":
        return "cargo update " + " ".join(f"-p {p}" for p in paquets_maj(e))
    return f"composer update {' '.join(paquets_maj(e))} --with-dependencies --no-install"


def met_a_jour(app, e):
    if e["outil"] == "cargo":
        cargo(app, "update", *[a for p in paquets_maj(e) for a in ("-p", p)])
    else:
        composer(app, e["composer"], "update", *paquets_maj(e), "--with-dependencies", "--no-install", "--no-scripts",
                 "--ignore-platform-req=ext-*")


def versions(texte, nom):
    """{paquet: version} d'un lock ; plusieurs versions du même paquet (cargo) : « 1.0.0, 2.1.0 »."""
    if nom == "cargo":
        out = {}
        for p, v in re.findall(r'\[\[package\]\]\nname = "([^"]+)"\nversion = "([^"]+)"', texte):
            out.setdefault(p, []).append(v)
        return {p: ", ".join(vs) for p, vs in out.items()}
    lock = json.loads(texte)
    return {p["name"]: p.get("version", "") for k in ("packages", "packages-dev") for p in lock.get(k) or []}


def lock_lu(app, nom):
    with open(os.path.join(app, OUTILS[nom]["lock"]), encoding="utf-8", newline="") as f:
        return f.read()


def ecarts(a, b):
    """[(paquet, avant, après)] des paquets du lock qui changent, ajoutés (avant vide) ou retirés (après vide)."""
    return sorted((n, a.get(n, ""), b.get(n, "")) for n in set(a) | set(b) if a.get(n) != b.get(n))


def gid(avis):
    """L'identifiant lisible d'un avis : CVE, sinon GHSA, sinon celui de sa base (Packagist, RustSec)."""
    srcs = [s.get("remoteId") for s in avis.get("sources") or [] if str(s.get("remoteId") or "").startswith("GHSA-")]
    return avis.get("cve") or (srcs[0] if srcs else "") or avis.get("advisoryId") or "?"


def pire_dit(avis):
    """« le plus grave : high » ; un avis non noté peut être pire que les autres : toujours dit, jamais compté comme bénin."""
    notes = [str(x.get("severity") or "").lower() for xs in avis.values() for x in xs]
    connus = sorted((n for n in notes if n in GRAVE), key=GRAVE.get)
    sans = len(notes) - len(connus)
    if not sans:
        return f"le plus grave : {connus[0]}" if connus else "aucun avis"
    return (f"le plus grave noté : {connus[0]}, " if connus else "") + f"{sans} avis non noté{'s' if sans > 1 else ''}"


def jour(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def projet(e):
    return e["repo"].split("/")[-1]


def cibles(e):
    """Les paquets visés par un avis, leur version après : [(paquet, avant, après)]."""
    bouge, out = {n: b for n, _, b in e["ecarts"]}, []
    for p in sorted(e["avis"]):
        a = versions_avant(e).get(p, "")
        b = bouge.get(p, a)
        neuves = [v for v in b.split(", ") if v not in a.split(", ")]  # cargo : un lock peut garder une autre version saine
        out.append((p, a, ", ".join(neuves) or b))
    return out


def bumps(e):
    """Les paquets visés dont la version change : une version bloquée ne s'annonce pas dans un titre."""
    return [c for c in cibles(e) if c[1] != c[2]] or cibles(e)


def corriges(e):
    """{paquet: [avis]} des avis que la mise à jour corrige (absents du second audit)."""
    reste = {(p, gid(x)) for p, xs in e["restants"].items() for x in xs}
    out = {p: [x for x in xs if (p, gid(x)) not in reste] for p, xs in e["avis"].items()}
    return {p: xs for p, xs in out.items() if xs}


def noms_avis(avis):
    return ", ".join(f"{p} ({', '.join(gid(x) for x in xs)})" for p, xs in sorted(avis.items()))


def autres_pr(e, cle="pris"):
    """« #5 (crate-b) » : les paquets laissés à une autre PR ouverte, ou repris d'elle (cle « remplace ») ; "" sans."""
    par = {}
    for p, ns in sorted((e.get(cle) or {}).items()):
        for n in ns:
            par.setdefault(n, []).append(p)
    return ", ".join(f"#{n} ({', '.join(ps)})" for n, ps in sorted(par.items()))


def remplace_dit(e):
    """Job requis : deux PR partielles resteraient rouges toutes les deux, celle-ci corrige donc tout ; "" sans objet."""
    a = autres_pr(e, "remplace")
    fin = "Les autres PR sont à fermer." if len({n for ns in (e.get("remplace") or {}).values() for n in ns}) > 1 else "L'autre PR est à fermer."
    return f"Reprend aussi ce que corrige déjà {a} : le job est requis, deux PR partielles se bloqueraient. {fin}" if a else ""


def garder_dit(e):
    """Job requis : l'autre PR corrige un avis que cette mise à jour laisse, la fermer perdrait ce correctif ; "" sans objet."""
    a = autres_pr(e, "garder")
    n = len({n for ns in (e.get("garder") or {}).values() for n in ns})
    return (f"{a} {'corrigent' if n > 1 else 'corrige'} ce que cette mise à jour ne peut pas corriger : ne pas fermer "
            f"{'ces autres PR' if n > 1 else 'cette autre PR'}. Le job est requis, il ne sera vert qu'avec tous les correctifs réunis dans une même PR.") if a else ""


def partage_prs(avis, restants, prs):
    """Job requis : ({paquet: PR} à remplacer, {paquet: PR} à garder). À garder : une PR qui cite un avis restant."""
    seuls = [(p, deja_pris({p: [x]}, prs)[0].get(p, [])) for p, xs in restants.items() for x in xs]
    garder = {}
    for p, ns in seuls:
        garder[p] = sorted({*garder.get(p, []), *ns})
    garder = {p: ns for p, ns in garder.items() if ns}
    gardees = {n for ns in garder.values() for n in ns}
    pris = {p: [n for n in ns if n not in gardees] for p, ns in deja_pris(avis, prs)[0].items()}
    return {p: ns for p, ns in pris.items() if ns}, garder


def job_dit(r):
    return f"le job « {r['job']} » " + ("bloque toutes les PR" if r["bloquant"] else "est rouge, sans empêcher le merge")


def versions_avant(e):
    return e.get("versions_avant") or {}


def liste_bumps(e, n=2):
    c = bumps(e)
    if len(c) > n:
        return f"{len(c)} packages"
    return ", ".join(f"{p} to {b}" for p, _, b in c)


def n_avis(e):
    return sum(len(x) for x in e["avis"].values())


def titre_ticket(e):
    c = bumps(e)
    quoi = f"Update {c[0][0]} to {c[0][2]}" if len(c) == 1 else f"Update {len(c)} packages ({', '.join(p for p, _, _ in c)})"
    s = f"[CVE] {projet(e)} {outil(e)['nom']} – {quoi}"
    if len(s) > 250:  # 255 au plus dans Jira
        s = f"[CVE] {projet(e)} {outil(e)['nom']} – Update {len(c)} packages"
    return s


def titre_pr(e, cle):
    return reglage(e["repo"])["titre_pr"].format(cle=cle, paquets=liste_bumps(e))


def branche(e, cle):
    c = bumps(e)
    if len(c) == 1:
        return f"fix/{cle}-bump-" + re.sub(r"[^\w.-]+", "-", f"{c[0][0].split('/')[-1]}-{c[0][2]}")
    return f"fix/{cle}-{outil(e)['nom'].lower()}-cve-{e['date']}"


def lignes_avis(e, avis=None):
    out = []
    for p, xs in sorted((e["avis"] if avis is None else avis).items()):
        for x in xs:
            out.append((p, gid(x), str(x.get("severity") or "non notée"), x.get("title") or "", x.get("link") or "", x.get("affectedVersions") or "",
                        str(x.get("reportedAt") or "")[:16].replace("T", " ")))
    return sorted(out, key=lambda t: (GRAVE.get(t[2].lower(), -1), t[0]))  # non notés en tête : leur gravité est à regarder


def tire_par(e, n):
    return "" if n in e["avis"] else " (dépendance)"


def avec(e):
    """La version de l'outil qui a fait la mise à jour, quand elle compte (Composer écrit la sienne dans le lock)."""
    return "" if e.get("outil") == "cargo" else f" (Composer {e['composer']})"


def description(e):
    """Le corps du ticket, au modèle de l'équipe, en wiki markup (l'API REST v2 de Jira)."""
    av, r, o = lignes_avis(e, corriges(e)), reglage(e["repo"]), outil(e)
    job, lock, autres, restants = r["job"], lock_de(e), autres_pr(e), e["restants"]
    paquets = ", ".join(p for p, _, _ in bumps(e))
    seul = not autres and not restants  # la PR du ticket suffit à remettre l'audit au vert
    out = ["h2. Besoin", "",
           f"Corriger les failles de sécurité {o['nom']} de {projet(e)} relevées le {jour(e['date'])} ({paquets})" + (f" et remettre au vert le job CI « {job} »." if seul else "."),
           "",
           f"*Pourquoi :* {o['audit']} signale {'ces ' if not seul else ''}{len(av)} avis sur {e['base']} : {job_dit(r)}.",
           "", "||Paquet||Avis||Sévérité||Versions touchées||Publié (UTC)||"]
    out += [f"|{p}|[{i}|{lien}]|{s}|{v.replace('|', ' ou ')}|{d}|" if lien else f"|{p}|{i}|{s}|{v.replace('|', ' ou ')}|{d}|" for p, i, s, _, lien, v, d in av]
    out += ["", "*Pour qui :* les utilisateurs en production (correctif de sécurité en production) et l'équipe de développement (CI de nouveau lisible).",
            "", f"*Périmètre :* inclus la mise à jour des paquets ci-dessous dans {lock} / hors périmètre toute autre dépendance.",
            *[f"* {x}" for x in (remplace_dit(e), garder_dit(e)) if x],
            *([f"* Laissé à une autre PR ouverte : {autres}. Le job « {job} » ne sera vert qu'une fois les deux PR mergées."] if autres else []),
            *([f"* Sans version corrigée compatible, à traiter à part : {noms_avis(restants)}. Le job « {job} » reste rouge d'ici là."] if restants else []),
            "", "*Questions ouvertes :* aucune.", "",
            "h2. Critères d'acceptation", "",
            f"* Étant donné la PR du ticket, quand la CI tourne, alors "
            + (f"le job « {job} » est vert : {o['audit']} ne signale plus aucun avis." if seul else f"{o['audit']} ne signale plus aucun des avis du tableau ci-dessus."),
            f"* Les paquets du tableau « Comment faire » sont aux versions indiquées dans {lock} ; aucun autre paquet du lock ne change.",
            f"* Étant donné {r['env']}, quand on vérifie {r['parcours']}, alors tout répond comme avant.",
            "", "h2. Mises à jour Squash", "",
            "h2. Exigences", "", "* À créer : aucune. Le ticket ne change aucun comportement fonctionnel attendu.", "",
            "h2. Tests", "", "* À ajouter : aucun. Les tests de non-régression existants et " + o["audit"] + " font foi.", "",
            "h2. Comment faire", "",
            f"* Approche retenue : {commande(e)}{avec(e)}. "
            f"Simulé le {jour(e['date'])} : {len(e['ecarts'])} paquet(s) change(nt), {o['audit']} "
            + ("sans avis." if seul else "sans aucun des avis de ce ticket."),
            "", "||Paquet||Avant||Après||"]
    out += [f"|{n}{tire_par(e, n)}|{a or '-'}|{b or '-'}|" for n, a, b in e["ecarts"]]
    out += ["", "h2. Comment tester", "",
            f"* Environnement de recette : {r['env']}.",
            "* Comptes et données de test : aucun.",
            f"* Navigateurs / appareils : {r['appareils']}.",
            "* Tests automatisés ajoutés : aucun. La CI existante couvre le ticket.",
            f"* Parcours : {r['parcours']} ; tout répond comme avant, sans erreur.",
            "", "----", "", "h2. Edit:", "",
            "Une ligne par modification du descriptif, la plus récente en haut. Pas de titre, statut, sprint, labels ni liens : "
            "ils sont dans les champs Jira. Laisser la table vide à la création.", "",
            "||Date||Par||Ce qui a été modifié||", "| | | |"]
    return "\n".join(out)


RESTE = ("<!-- avis-restants -->", "<!-- /avis-restants -->")  # entre les deux : cités, pas corrigés (deja_pris les ignore)


def corps_pr(e, cle):
    site = ((CFG.get("jira") or {}).get("site") or "").rstrip("/")
    t = f"[{cle}]({site}/browse/{cle})" if site else cle
    av, r, o = lignes_avis(e, corriges(e)), reglage(e["repo"]), outil(e)
    autres, restants = autres_pr(e), e["restants"]
    liens = ", ".join(f"[{i}]({lien})" if lien else i for _, i, _, _, lien, _, _ in av)
    out = ["## De quoi on parle ?",
           f"Du ticket {t}, qui concerne le job CI « {r['job']} » : `{o['audit']}` échoue sur {e['base']}, {job_dit(r)}. "
           f"Cette PR corrige {len(av)} avis ({pire_dit(corriges(e))}) : {liens}.", "",
           f"- Mise à jour ciblée du `{o['lock']}` : {len(e['ecarts'])} paquet(s), rien d'autre."]
    out += [f"- `{n}` {a or '∅'} → {b or '∅'}{' (tiré par la mise à jour)' if n not in e['avis'] else ''}" for n, a, b in e["ecarts"]]
    out += [f"- ⚠️ {x}" for x in (remplace_dit(e), garder_dit(e)) if x]
    if autres:
        out.append(f"- ⚠️ Laissé à une autre PR ouverte : {autres}. « {r['job']} » ne sera vert qu'une fois les deux PR mergées.")
    if restants:
        out += [RESTE[0], f"- ⚠️ Pas corrigé ici, faute de version compatible : {noms_avis(restants)}. « {r['job']} » reste rouge.", RESTE[1]]
    out += [f"- {x}" for x in alertes_lock(e)]
    intact = " (`content-hash` et `plugin-api-version` intacts)" if o["nom"] == "Composer" and not alertes_lock(e) else ""
    seul = not autres and not restants
    out += [f"- Point à vérifier : aucune autre entrée du lock ne bouge{intact}.", "",
            "## Comment j'ai réglé le problème ?",
            f"- [x] `{commande(e)}`{avec(e)}.",
            f"- [x] Aucun test ajouté : pas de code applicatif touché ; les suites existantes et `{o['audit']}` font foi.", "",
            "## Ce que le ticket demandait, et où ça atterrit",
            f"| Exigence ({cle}) | Statut |", "| --- | --- |",
            (f"| ac-1 : job « {r['job']} » vert, `{o['audit']}` sans avis | ✅ `{o['audit']}` local ; CI à confirmer |" if seul else
             f"| ac-1 : `{o['audit']}` sans aucun des avis du ticket | ✅ en local ; le job reste rouge, voir plus haut |"),
            f"| ac-2 : versions cibles, aucun autre paquet ne change | ✅ `{lock_de(e)}` |",
            f"| ac-3 : {r['parcours']}, comme avant sur {r['env']} | 🔁 recette à faire |", "",
            "## Comment on teste ?",
            f"1. Le check « {r['job']} » passe au vert." if seul else f"1. Le check « {r['job']} » ne signale plus les avis de cette PR.",
            "2. Les autres jobs de la CI restent verts.", "",
            "## Validation",
            f"- [x] `{o['audit']}` en local : " + ("aucun avis." if seul else "plus aucun des avis de cette PR."),
            "- [ ] Diff du lock à relire : seuls les paquets listés changent."]
    if r["verifs"]:
        out.append("- [ ] " + " · ".join(f"`{v}`" for v in r["verifs"]) + " → en CI"
                   + (f" (label `{r['label_ci']}`)." if r["label_ci"] in r["pr_labels"] else "."))
    return "\n".join(out) + "\n"


def prs_ouvertes(repo):
    """Les PR ouvertes du dépôt, avec leur corps (les avis qu'elles corrigent y sont cités) ; None si gh échoue : à dire."""
    r = run("gh", "pr", "list", "-R", repo, "--state", "open", "--limit", "300", "--json", "number,title,url,body,author", ok=True)
    try:
        return None if r.returncode else json.loads(r.stdout or "[]")
    except ValueError:
        return None


def ids(avis):
    """Tous les identifiants d'un avis : une PR peut citer l'un ou l'autre."""
    srcs = [s.get("remoteId") for s in avis.get("sources") or []]
    return {i for i in [gid(avis), avis.get("advisoryId"), *srcs, *(avis.get("aliases") or [])] if i and i != "?"}


def deplie(corps):
    """Le corps d'une PR, ses listes abrégées en plus en entier : « RUSTSEC-2026-0650, -0649 » cite aussi RUSTSEC-2026-0649."""
    plus = [m[1] + x for m in re.finditer(r"\b((?:RUSTSEC|CVE)-\d{4})-\d+((?:(?:[\s,]|et|and)+-\d+)+)", corps) for x in re.findall(r"-\d+", m[2])]
    return " ".join([corps, *plus])


def deja_pris(avis, prs):
    """{paquet: [n° de PR]} des paquets dont TOUS les avis sont cités dans le corps d'une même PR ouverte, et les PR qui en
    citent au moins un : [{number, title, url, login}]."""
    pris, citent = {}, {}
    for pr in prs:
        # la part que cette PR dit ne pas corriger ne compte pas, paquet par paquet : un CVE peut en toucher deux, dont un corrigé
        bloc = re.escape(RESTE[0]) + r".*?" + re.escape(RESTE[1])
        reste = {(p, i) for b in re.findall(bloc, pr.get("body") or "", flags=re.S)
                 for p, l in re.findall(r"([\w./-]+) \(([^)]*)\)", b) for i in l.split(", ")}
        corps = deplie(re.sub(bloc, "", pr.get("body") or "", flags=re.S))
        cites = {gid(x) for xs in avis.values() for x in xs if any(re.search(re.escape(i) + r"(?!\w)", corps) for i in ids(x))}
        if not cites:
            continue
        citent[pr["number"]] = {"number": pr["number"], "title": pr.get("title") or "", "url": pr.get("url") or "",
                                "login": (pr.get("author") or {}).get("login") or ""}
        for p, xs in avis.items():
            if xs and all(gid(x) in cites and (p, gid(x)) not in reste for x in xs):
                pris.setdefault(p, []).append(pr["number"])
    return pris, list(citent.values())


def tout_pris(pris, avis, r):
    """Rien à proposer : tous les paquets sont pris ; job requis : par une même PR, deux PR partielles se bloqueraient."""
    return bool(avis) and set(pris) == set(avis) and (not r["bloquant"] or bool(set.intersection(*map(set, pris.values()))))


def qui(prs):
    return ", ".join(f"#{x['number']}" + (f" (@{x['login']})" if x.get("login") else "") for x in prs)


def libere(src, copie):
    """La copie de travail retirée, le relevé (état et lock) gardé."""
    run("git", "worktree", "remove", "--force", copie, cwd=src, ok=True)
    shutil.rmtree(copie, ignore_errors=True)
    run("git", "worktree", "prune", cwd=src, ok=True)


def retire_copie(src, copie, d):
    libere(src, copie)
    shutil.rmtree(d, ignore_errors=True)


def cmd_releve(run_id, repo):
    r, local = reglage(repo), maintenant()
    o = OUTILS[r["outil"]]
    src = clone(r["repo"])
    os.makedirs(HOME, exist_ok=True)
    menage(src, run_id)
    d = dossier(run_id)
    copie = os.path.join(d, "copie")
    libere(src, copie)
    sha = run("git", "rev-parse", f"origin/{r['base']}", cwd=src).stdout.strip()
    run("git", "worktree", "add", "-f", "--detach", copie, sha, cwd=src)
    app = os.path.join(copie, r["dossier"])
    if not os.path.exists(os.path.join(app, o["lock"])):
        fail(2, f"Pas de {o['lock']} dans {r['dossier']}/ de {r['repo']} : réglage dossier du dépôt ?")
    avis = audit(app, r)
    if not avis:
        retire_copie(src, copie, d)
        fail(3, f"Aucun avis {o['nom']} sur {r['repo']} ({r['base']} à jour, {local:%d/%m %H:%M}) : rien à corriger.")
    prs = prs_ouvertes(r["repo"])
    pris, citent = deja_pris(avis, prs or [])
    if tout_pris(pris, avis, r):
        retire_copie(src, copie, d)
        fail(3, f"Déjà pris : {qui(citent)} corrige les {sum(len(x) for x in avis.values())} avis {o['nom']} de ce matin sur {r['repo']}.")
    if r["bloquant"]:  # job requis : une PR partielle ne passerait jamais, celle-ci corrige tout ce qui peut l'être
        pris = {}
    avis = {p: xs for p, xs in avis.items() if p not in pris}  # sinon, les paquets déjà pris restent à leur PR
    e = {"run": run_id, "repo": r["repo"], "outil": r["outil"], "base": r["base"], "dossier": r["dossier"], "composer": r["composer"],
         "clone": src, "copie": copie, "sha": sha, "prs_lues": prs is not None, "date": local.strftime("%Y-%m-%d"), "avis": avis, "hash_change": False, "api_change": [],
         "ouvertes": citent, "pris": pris, "remplace": {}, "garder": {}}
    avant = lock_lu(app, r["outil"])
    met_a_jour(app, e)
    apres = lock_lu(app, r["outil"])
    va = versions(avant, r["outil"])
    e.update(versions_avant=va, ecarts=ecarts(va, versions(apres, r["outil"])), 
             restants={p: xs for p, xs in audit(app, r).items() if p not in pris})  # ceux laissés à une autre PR n'y sont pas
    if r["outil"] == "composer":  # le lock de Composer porte l'empreinte de composer.json et la version de l'outil
        a, b = json.loads(avant), json.loads(apres)
        api = [a.get("plugin-api-version"), b.get("plugin-api-version")]
        e.update(hash_change=a.get("content-hash") != b.get("content-hash"), api_change=api if api[0] != api[1] else [])
    fait = corriges(e)
    if not fait or not e["ecarts"]:  # rien à mettre dans une PR : jamais de ticket sans PR possible
        retire_copie(src, copie, d)
        fail(6, f"Aucune mise à jour compatible ne corrige les avis {o['nom']} de {r['repo']} : {noms_avis(avis)}. "
                f"À traiter à la main (contrainte de {manifeste(e)} à lever, ou pas encore de correctif). Ni ticket ni PR.")
    if r["bloquant"]:
        e["remplace"], e["garder"] = partage_prs(avis, e["restants"], prs or [])
    pris_faits, par = deja_pris(fait, prs or [])
    if tout_pris(pris_faits, fait, r):  # le corrigeable est déjà dans une PR ouverte, le reste ne se corrige pas tout seul
        retire_copie(src, copie, d)
        fail(6, f"{qui(par)} corrige déjà ce qui peut l'être sur {r['repo']}. Restent à traiter à la main : {noms_avis(e['restants'])}. "
                + (f"{garder_dit(e)} " if garder_dit(e) else "") + "Ni ticket ni PR.")
    garde(run_id, e)
    # ta gate peut attendre des jours : le relevé ne garde que l'état et le lock, la copie est refaite à l'étape pr
    with open(os.path.join(d, "lock"), "w", encoding="utf-8", newline="") as f:
        f.write(apres)
    libere(src, copie)
    print(carte_gate(e, r))


def manifeste(e):
    return "composer.json" if outil(e)["nom"] == "Composer" else "Cargo.toml"


def alertes_lock(e):
    """Ce qui change dans l'en-tête du lock de Composer, sur la carte comme dans la PR."""
    out = []
    if e["hash_change"]:
        out.append("⚠ Le content-hash du lock change (composer.json et lock n'étaient pas d'accord).")
    if e["api_change"]:
        out.append(f"⚠ plugin-api-version change ({e['api_change'][0]} → {e['api_change'][1]}) : réglage cve.composer à revoir.")
    return out


def carte_gate(e, r):
    av, restants, o = lignes_avis(e), e["restants"], outil(e)
    hors = [n for n, _, _ in e["ecarts"] if n not in e["avis"] and not any(n.split("/")[0] == p.split("/")[0] for p in e["avis"])]
    figes = [p for p, a, b in cibles(e) if a == b]
    alertes = []
    if not e.get("prs_lues", True):
        alertes.append("⚠ Les PR ouvertes n'ont pas pu être lues (gh en échec) : regarde à la main si l'une corrige déjà ces avis.")
    if restants:
        alertes.append(f"⚠ Après la mise à jour, {o['audit']} signale encore : {', '.join(sorted(restants))} (pas de version corrigée compatible ?).")
    if figes:
        alertes.append(f"⚠ Version inchangée pour {', '.join(figes)} : une contrainte de {manifeste(e)} la bloque.")
    alertes += alertes_lock(e)
    if restants and r["bloquant"]:
        alertes.append(f"⚠ « {r['job']} » est un check requis : cette PR ne pourra pas être mergée tant que ces avis restent.")
    alertes += [f"⚠ {x}" for x in (remplace_dit(e), garder_dit(e)) if x]
    for p, ns in sorted((e.get("pris") or {}).items()):
        alertes.append(f"⚠ {p} : déjà corrigé par " + ", ".join(f"#{n}" for n in ns) + ", laissé de côté.")
    for x in e["ouvertes"]:
        alertes.append(f"⚠ PR ouverte qui cite déjà des avis du jour : #{x['number']} {x['title']}" + (f" (@{x['login']})" if x.get("login") else ""))
    etat = "risque" if restants else "regarder" if alertes or hors else "pret"
    n_av = len(av)
    essentiel = [f"⚠ {p} · {i} · {s} · {t}" for p, i, s, t, _, _, _ in av]
    sections = [("Paquets du lock", "\n".join(f"{n}  {a or '∅'} → {b or '∅'}{tire_par(e, n)}" for n, a, b in e["ecarts"]) or "aucun ne change"),
                ("Le ticket", f"{titre_ticket(e)}\n{r['type']} · {r['points']:g} pt · labels {', '.join(r['labels'])}"
                 + (f" · composant {r['composant']}" if r.get("composant") else "")
                 + (f"\nParent : l'épic « {r['epic'].format(annee=e['date'][:4])} »" if r.get("epic") else "")
                 + "\nSprint actif du board, assigné à toi, passé En cours une fois la PR ouverte."),
                ("La PR", f"{titre_pr(e, 'CLE')}\nBranche {branche(e, 'CLE')} → {e['base']} ({e['repo']})\n"
                 f"Labels {', '.join(r['pr_labels'])}, assignée à toi, commit signé."),
                ("Avis", "\n".join(f"{p} · {i} · {s} · versions {v} · publié {d}\n  {lien}" for p, i, s, _, lien, v, d in av))]
    return carte(etat, f"{projet(e)} · {n_av} AVIS {o['nom'].upper()}",
                 f"{o['audit']} signale {n_av} avis sur {e['base']} ({pire_dit(e['avis'])}) ; la mise à jour ciblée change "
                 f"{len(e['ecarts'])} paquet(s) du lock" + (", mais des avis restent." if restants else " et corrige ces avis ; l'audit sera vert avec l'autre PR." if e.get("pris")
                                                                           else " et l'audit repasse au vert."),
                 "Créer le ticket et la PR ?",
                 [("✅", "Approuver", "un ticket Jira (sprint actif, assigné à toi) puis la PR (labels, assignée à toi), ticket passé En cours"),
                  ("⛔", "Rejeter", "rien n'est créé ; le relevé de demain recommencera")],
                 essentiel=essentiel, sections=sections, alertes=alertes,
                 puces=[(None, f"{len(e['avis'])} paquet(s) visé(s)"), ("warn", "avis restants") if restants else ("warn", "vert avec l'autre PR") if e.get("pris") else ("ok", "audit vert après"),
                        ("warn" if hors else "ok", f"{len(hors)} hors famille" if hors else "rien d'autre ne bouge")])


def un(raw, defaut):
    try:
        return json.loads(raw) if str(raw or "").strip() else defaut
    except ValueError:
        return defaut


def sprint_actif(sprints):
    vs = [s for s in (sprints or {}).get("values") or [] if s.get("state") == "active"]
    return vs[0] if vs else None


def epic_de(issues, motif, annee):
    voulu = motif.format(annee=annee).strip().lower() if motif else ""
    lst = issues.get("issues") if isinstance(issues, dict) else issues
    for i in lst or []:
        if voulu and str((i.get("fields") or {}).get("summary") or "").strip().lower() == voulu:
            return i.get("key")
    return ""


def cmd_champs(run_id, sprints, epics, moi):
    e, j = lit(run_id), CFG.get("jira") or {}
    r = reglage(e["repo"])
    s = sprint_actif(un(sprints, {}))
    parent = epic_de(un(epics, {}), r.get("epic"), e["date"][:4])
    me = (un(moi, {}) or {}).get("accountId")
    f = {"project": {"key": j.get("project")}, "issuetype": {"name": r["type"]}, "summary": titre_ticket(e),
         "description": description(e), "labels": list(r["labels"])}
    if r.get("composant"):
        f["components"] = [{"name": r["composant"]}]
    if r.get("priorite"):
        f["priority"] = {"name": r["priorite"]}
    if me:
        f["assignee"] = {"accountId": me}
    if parent:
        f["parent"] = {"key": parent}
    pts = (j.get("points_fields") or [])[:1]
    if pts:
        f[pts[0]] = r["points"]
    if s and j.get("sprint_field"):
        f[j["sprint_field"]] = s["id"]
    f.update(r.get("champs") or {})
    e.update(sprint=(s or {}).get("name") or "", parent=parent)
    garde(run_id, e)
    # labels qu'une automatisation Jira pose juste après la création : retirés à l'étape etiquettes, après la PR
    retrait = {"update": {"labels": [{"remove": x} for x in r["labels_retires"] if x not in r["labels"]]}}
    print(json.dumps({"body": {"fields": f}, "retrait": retrait}, ensure_ascii=False))


def cmd_doublon(run_id):
    """Juste après ta gate : une PR ouverte entre-temps (un collègue qui a le même cron) couvre déjà tous les avis du
    relevé ? Code 3 (vers l'étape rien) ; PR illisibles : échec, avant toute écriture ; sinon rien ne bloque."""
    e = lit(run_id)
    prs, fait, r = prs_ouvertes(e["repo"]), corriges(e), reglage(e["repo"])
    if prs is None:
        fail(5, f"Les PR ouvertes de {e['repo']} n'ont pas pu être lues (gh en échec) : ni ticket ni PR créés, pour ne pas faire de doublon. Relance le workflow.")
    pris, citent = deja_pris(fait, prs)
    if tout_pris(pris, fait, r):
        msg = f"Déjà pris pendant la gate : {qui(citent)} corrige ces avis. Ni ticket ni PR créés."
        e["deja"] = msg  # l'étape rien l'affiche à la place de la carte de la gate ; le dossier part au ménage
        garde(run_id, e)
        fail(3, msg)
    # un correctif mergé pendant l'attente n'est plus dans les PR ouvertes : le lock de la base, lui, a changé
    run("git", "fetch", "origin", e["base"], cwd=e["clone"])
    lock = lambda ref: run("git", "rev-parse", f"{ref}:{lock_de(e)}", cwd=e["clone"]).stdout.strip()  # noqa: E731
    if lock("FETCH_HEAD") != lock(e["sha"]):
        fail(5, f"{lock_de(e)} a changé sur {e['base']} depuis le relevé (correctif déjà mergé ?) : ni ticket ni PR créés. Relance le workflow pour un relevé à jour.")
    if r["bloquant"]:  # une PR partielle ouverte pendant l'attente : le ticket et la PR en parlent aussi
        e["remplace"], e["garder"] = partage_prs(e["avis"], e["restants"], prs)
        garde(run_id, e)
    print("Aucune PR ouverte ne corrige déjà tous ces avis" + (f" (cités en partie par {qui(citent)})." if citent else "."))


def cmd_pr(run_id, cle):
    e = lit(run_id)
    r = reglage(e["repo"])
    if not re.fullmatch(r"[A-Z][A-Z0-9]+-\d+", cle or ""):
        fail(5, f"Ticket non créé (« {cle} ») : pas de PR.")
    copie, br = e["copie"], branche(e, cle)
    try:
        with open(os.path.join(dossier(run_id), "lock"), encoding="utf-8", newline="") as f:
            lock = f.read()
    except OSError:
        fail(5, f"Run {run_id} : lock du relevé introuvable, pas de PR. Relance le workflow depuis le début.")
    libere(e["clone"], copie)
    run("git", "worktree", "add", "-f", "-B", br, copie, e["sha"], cwd=e["clone"])
    with open(os.path.join(copie, lock_de(e)), "w", encoding="utf-8", newline="") as f:
        f.write(lock)
    run("git", "add", "--", lock_de(e), cwd=copie)
    run("git", "commit", "--no-verify", "-s", "-m", titre_pr(e, cle), cwd=copie)
    run("git", "push", "-u", "origin", f"HEAD:{br}", cwd=copie)
    corps = os.path.join(dossier(run_id), "pr_body.md")
    with open(corps, "w", encoding="utf-8") as f:
        f.write(corps_pr(e, cle))
    args = ["gh", "pr", "create", "-R", e["repo"], "--base", e["base"], "--head", br, "--title", titre_pr(e, cle),
            "--body-file", corps, "--assignee", "@me"]
    url = run(*args, cwd=copie).stdout.strip().splitlines()[-1]
    # par l'API REST (`gh pr edit` échoue avec gh 2.46) ; label_ci en dernier : un label posé après lui relancerait une CI vide
    voulus = sorted(r["pr_labels"], key=lambda x: x == r["label_ci"])
    labels = f"repos/{e['repo']}/issues/{url.rstrip('/').split('/')[-1]}/labels"
    poses = [x for x in voulus if run("gh", "api", "-X", "POST", labels, "-f", f"labels[]={x}", ok=True).returncode == 0]
    e.update(pr=url, branche=br, cle=cle, labels_poses=poses, labels_manquants=[x for x in voulus if x not in poses])
    garde(run_id, e)
    print(f"PR ouverte : {url}\nAssignée à toi, labels {', '.join(poses) or 'aucun'}." + labels_dit(e, r))


def labels_dit(e, r):
    """L'alerte des labels non posés, "" sinon."""
    m = e.get("labels_manquants") or []
    return (f"\n⚠ Labels non posés, à mettre à la main : {', '.join(m)}." + (" Sans eux, la CI ne démarre pas." if r["label_ci"] in m else "")) if m else ""


def cmd_transition(texte, voulus=("En cours", "In Progress")):
    """L'id de la transition vers En cours : un statut de catégorie « indeterminate », de préférence nommé ainsi (en
    anglais pour un compte Jira en anglais)."""
    d = un(texte, {})
    ts = [t for t in d.get("transitions") or [] if ((t.get("to") or {}).get("statusCategory") or {}).get("key") == "indeterminate"]
    ts.sort(key=lambda t: (t.get("to") or {}).get("name") not in voulus)
    if not ts:
        fail(5, "Aucune transition vers un statut « en cours » : le ticket reste à son statut de création.")
    # Sans saut de ligne : la sortie va telle quelle dans transitionId, et Jira refuse « 17\n » (HTTP 400).
    print(ts[0]["id"], end="")


def cmd_fin(run_id, cle):
    e = lit(run_id)
    site = ((CFG.get("jira") or {}).get("site") or "").rstrip("/")
    print(f"Ticket {cle} : {site}/browse/{cle}" if site else f"Ticket {cle}")
    print(f"PR : {e.get('pr') or 'non ouverte'}{labels_dit(e, reglage(e['repo']))}")
    print(f"Sprint : {e.get('sprint') or 'aucun sprint actif, ticket au backlog'} · parent : {e.get('parent') or 'aucun épic trouvé'}")
    libere(e["clone"], e["copie"])
    if e.get("branche"):
        run("git", "branch", "-D", e["branche"], cwd=e["clone"], ok=True)


def cmd_rien(message, run_id=""):
    """Le message du relevé (code 3), ou celui de doublon quand une PR a tout pris pendant la gate."""
    try:
        with open(os.path.join(dossier(run_id), "etat.json"), encoding="utf-8") as f:
            deja = json.load(f).get("deja") if run_id else ""
    except (OSError, ValueError):
        deja = ""
    print(deja or message.strip() or "Rien à corriger ce matin.")


def cmd_lances():
    print("Failles de sécurité, relevé demandé pour : " + ", ".join(d["repo"].split("/")[-1] for d in depots())
          + ".\nUn dépôt dont le run d'avant attend encore ta validation n'est pas relancé : son étape « lance_… » le dit (TRIGGER_REFUSED).")


def main(argv):
    cmd, args = (argv[1] if len(argv) > 1 else ""), [a.strip() for a in argv[2:]] + ["", "", "", ""]
    if cmd == "releve":
        return cmd_releve(args[0], args[1])
    if cmd == "lances":
        return cmd_lances()
    if cmd == "doublon":
        return cmd_doublon(args[0])
    if cmd == "champs":
        return cmd_champs(*args[:4])
    if cmd == "pr":
        return cmd_pr(args[0], args[1].upper())
    if cmd == "transition":
        return cmd_transition(sys.stdin.read())
    if cmd == "fin":
        return cmd_fin(args[0], args[1].upper())
    if cmd == "rien":
        return cmd_rien(args[0], args[1])
    fail(2, f"sous-commande inconnue : {cmd!r}")


if __name__ == "__main__":
    main(sys.argv)
