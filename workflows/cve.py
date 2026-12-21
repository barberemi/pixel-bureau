"""Les failles Composer du site, relevées chaque matin, corrigées en un ticket et une PR après ta validation (modèle cve).

  python3 -c <ce script> releve <run> [maintenant]   # composer audit sur la base à jour ; avis : mise à jour, carte de la gate
  python3 -c <ce script> doublon <run>               # (après ta gate) une PR ouverte entre-temps couvre déjà tout : code 3
  python3 -c <ce script> champs <run> <sprints> <epics> <moi>   # le corps de création du ticket (et du retrait de labels), en JSON
  python3 -c <ce script> pr <run> <ticket>            # branche, commit signé, push, PR assignée et étiquetée
  python3 -c <ce script> transition < transitions.json   # l'id de la transition vers En cours
  python3 -c <ce script> fin <run> <ticket>           # le compte rendu, copie de travail retirée
  python3 -c <ce script> rien <message du relevé> <run>   # rien à faire (code 3 du relevé ou de doublon) : succès

Un run = un relevé : toutes les failles vues ce matin-là dans UN ticket et UNE PR. Workflow partagé (plusieurs personnes
ont le cron) : un avis déjà cité dans le corps d'une PR ouverte du dépôt est déjà pris. Tous pris : le run s'arrête en
succès, au relevé comme juste après ta gate (elle peut attendre des heures) ; une partie : seuls les autres sont traités.

Le cron tourne aux deux heures UTC où il est cve.heure au bureau (hiver, été), du lundi au jeudi (pas le vendredi, veille de week-end) : le passage qui ne
tombe pas à cette heure-là s'arrête (code 3), comme la mémoire du soir ; « maintenant » passe toujours. Le code 3 mène à
l'étape rien (exit 0) : un matin sans faille finit en succès, pas en échec.

Composer tourne dans Docker (image composer:<cve.composer>, la version qui a écrit le lock, plugin-api-version) : ni PHP
ni Composer sur le poste. Sans plugins ni scripts, extensions PHP ignorées (config.platform du dépôt fait foi), aucun
vendor installé : seul composer.lock change. Copie de travail : un clone du Bureau (~/.cache/pixel-bureau/cve/repos),
jamais ta copie à toi.

Réglage cve (pack ou config) :
  {"repo": "owner/depot" (défaut : github.repo), "base": "main", "dossier": "application" (où sont composer.json et .lock),
   "heure": 9, "composer": "2.11", "type": "Story", "points": 1, "labels": ["CVE"], "composant": "",
   "labels_retires": [] (labels qu'une automatisation Jira pose à la création, retirés une fois la PR ouverte),
   "epic": "Maintenance {annee}" (résumé exact de l'épic parent de l'année, cherché dans Jira ; vide : sans parent),
   "priorite": "" (vide : celle par défaut de Jira), "champs": {} (autres champs de création, tels quels),
   "pr_labels": ["ci-test", "skip-auto-review"] (le label doit exister dans le dépôt GitHub),
   "job": "Composer audit" (le nom du job CI qui bloque, cité dans le ticket et la PR),
   "parcours": "les pages principales du site" (la recette sur l'env de branche),
   "verifs": [] (commandes de la CI citées dans la validation de la PR, ex. ["make test"])}
Codes de sortie (signaux exit_N de Kronn) : 2 réglage absent, 3 rien à faire (aucun avis, autre passage du cron),
4 Docker ou Composer en échec, 5 git ou gh en échec.
"""
import datetime, json, os, re, shutil, subprocess, sys, time
from zoneinfo import ZoneInfo
from _cfg import CFG
from _gate import carte

HOME = os.path.expanduser("~/.cache/pixel-bureau/cve")
GARDE_JOURS = 3  # copies de travail des runs plus anciens retirées au relevé (gate rejetée, run coupé)
GRAVE = {"critical": 0, "high": 1, "medium": 2, "low": 3}
# Kronn lance les scripts avec un PATH parfois vide : Docker est cherché aussi à ses places habituelles
DOCKERS = ("/usr/local/bin/docker", "/opt/homebrew/bin/docker", "/Applications/Docker.app/Contents/Resources/bin/docker")


def fail(code, msg):
    print(msg)
    sys.exit(code)


def reglage():
    r = dict(CFG.get("cve") or {})
    r.setdefault("repo", (CFG.get("github") or {}).get("repo") or "")
    r.setdefault("base", "main")
    r.setdefault("dossier", "application")
    r.setdefault("heure", 9)
    r.setdefault("composer", "2.11")
    r.setdefault("type", "Story")
    r.setdefault("points", 1)
    r.setdefault("labels", ["CVE"])
    r.setdefault("labels_retires", [])
    r.setdefault("epic", "")
    r.setdefault("pr_labels", ["ci-test", "skip-auto-review"])
    r.setdefault("job", "Composer audit")
    r.setdefault("parcours", "les pages principales du site")
    r.setdefault("verifs", [])
    return r


def tz():
    return ZoneInfo((CFG.get("rhythm") or {}).get("timezone") or "Europe/Paris")


def maintenant():
    return datetime.datetime.now(tz())


def autre_passage(local, h):
    """Le passage du cron qui ne tombe pas à cve.heure (il tourne aux deux heures UTC possibles, à la minute 0) ; un
    lancement à la main, à une autre minute ou une autre heure, passe toujours."""
    return local.minute < 15 and local.hour != h and abs(local.hour - h) == 1


def run(*args, cwd=None, ok=False, code=5, entree=None):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, input=entree)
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
        fail(3, f"Run {run_id} : aucun relevé trouvé, relance le workflow depuis le début.")


def garde(run_id, e):
    os.makedirs(dossier(run_id), exist_ok=True)
    with open(os.path.join(dossier(run_id), "etat.json"), "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)


def clone(repo):
    path = os.path.join(HOME, "repos", repo.replace("/", "__"))
    if not os.path.isdir(os.path.join(path, ".git")):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        run("gh", "repo", "clone", repo, path, "--", "--filter=blob:none")
    run("git", "fetch", "--prune", "origin", cwd=path)
    return path


def menage(src, garde_run):
    """Les copies des runs de plus de GARDE_JOURS jours : gate rejetée ou run coupé, rien ne les retire sinon."""
    limite = time.time() - GARDE_JOURS * 86400
    for nom in os.listdir(HOME) if os.path.isdir(HOME) else []:
        p = os.path.join(HOME, nom)
        if nom == "repos" or p == dossier(garde_run) or not os.path.isdir(p) or os.path.getmtime(p) > limite:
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
               "-v", f"{app}:/app", "-w", "/app", f"composer:{version}", *args, "--no-plugins", "--no-interaction",
               ok=ok, code=4)


def audit(app, version):
    """{paquet: [avis]} de composer audit sur le lock ; code 1 = des avis, pas une panne."""
    r = composer(app, version, "audit", "--locked", "--format=json", ok=True)
    try:
        d = json.loads(r.stdout[r.stdout.find("{"):])
    except ValueError:
        fail(4, f"composer audit illisible (code {r.returncode}) : {(r.stderr or r.stdout).strip()[-600:]}")
    a = d.get("advisories") or {}
    return {p: list(v.values()) if isinstance(v, dict) else list(v) for p, v in (a.items() if isinstance(a, dict) else [])}


def versions(lock):
    return {p["name"]: p.get("version", "") for k in ("packages", "packages-dev") for p in lock.get(k) or []}


def lock_lu(app):
    with open(os.path.join(app, "composer.lock"), encoding="utf-8") as f:
        return json.load(f)


def ecarts(avant, apres):
    """[(paquet, avant, après)] des paquets du lock qui changent, ajoutés (avant vide) ou retirés (après vide)."""
    a, b = versions(avant), versions(apres)
    return sorted((n, a.get(n, ""), b.get(n, "")) for n in set(a) | set(b) if a.get(n) != b.get(n))


def gid(avis):
    """L'identifiant lisible d'un avis : CVE, sinon GHSA, sinon celui de Packagist."""
    srcs = [s.get("remoteId") for s in avis.get("sources") or [] if str(s.get("remoteId") or "").startswith("GHSA-")]
    return avis.get("cve") or (srcs[0] if srcs else "") or avis.get("advisoryId") or "?"


def la_plus_grave(avis):
    return min((GRAVE.get(str(x.get("severity") or "").lower(), 4) for xs in avis.values() for x in xs), default=4)


def jour(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def projet(e):
    return e["repo"].split("/")[-1]


def cibles(e):
    """Les paquets visés par un avis, leur version après : [(paquet, avant, après)]."""
    bouge = {n: (a, b) for n, a, b in e["ecarts"]}
    return [(p, versions_avant(e).get(p, ""), bouge.get(p, (None, versions_avant(e).get(p, "")))[1]) for p in sorted(e["avis"])]


def versions_avant(e):
    return e.get("versions_avant") or {}


def liste_bumps(e, n=2):
    c = cibles(e)
    if len(c) > n:
        return f"{len(c)} packages"
    return ", ".join(f"{p} to {b}" for p, _, b in c)


def n_avis(e):
    return sum(len(x) for x in e["avis"].values())


def titre_ticket(e):
    c = cibles(e)
    quoi = f"Update {c[0][0]} to {c[0][2]}" if len(c) == 1 else f"Update {len(c)} packages ({', '.join(p for p, _, _ in c)})"
    s = f"[CVE] {projet(e)} Composer – {quoi}"
    if len(s) > 250:  # 255 au plus dans Jira
        s = f"[CVE] {projet(e)} Composer – Update {len(c)} packages"
    return s


def titre_pr(e, cle):
    return f"fix(CVE):{cle} bump {liste_bumps(e)}"


def branche(e, cle):
    c = cibles(e)
    if len(c) == 1:
        return f"fix/{cle}-bump-{c[0][0].split('/')[-1]}-{c[0][2]}"
    return f"fix/{cle}-composer-security-{e['date']}"


def lignes_avis(e):
    out = []
    for p, xs in sorted(e["avis"].items()):
        for x in xs:
            out.append((p, gid(x), str(x.get("severity") or "?"), x.get("title") or "", x.get("link") or "", x.get("affectedVersions") or "",
                        str(x.get("reportedAt") or "")[:16].replace("T", " ")))
    return sorted(out, key=lambda t: (GRAVE.get(t[2].lower(), 4), t[0]))


def tire_par(e, n):
    return "" if n in e["avis"] else " (dépendance)"


def description(e):
    """Le corps du ticket, au modèle de l'équipe, en wiki markup (l'API REST v2 de Jira)."""
    av, r = lignes_avis(e), reglage()
    job = r["job"]
    paquets = ", ".join(p for p, _, _ in cibles(e))
    out = ["h2. Besoin", "",
           f"Corriger les failles de sécurité Composer de {projet(e)} relevées le {jour(e['date'])} ({paquets}) et remettre au vert le job CI « {job} ».",
           "",
           f"*Pourquoi :* composer audit signale {len(av)} avis sur {e['base']} : le job « {job} » bloque toutes les PR.",
           "", "||Paquet||Avis||Sévérité||Versions touchées||Publié (UTC)||"]
    out += [f"|{p}|[{i}|{lien}]|{s}|{v.replace('|', ' ou ')}|{d}|" if lien else f"|{p}|{i}|{s}|{v.replace('|', ' ou ')}|{d}|" for p, i, s, _, lien, v, d in av]
    out += ["", "*Pour qui :* les visiteurs du site (correctif de sécurité en production) et l'équipe de développement (CI de nouveau lisible).",
            "", f"*Périmètre :* inclus la mise à jour des paquets ci-dessous dans {e['dossier']}/composer.lock / hors périmètre toute autre dépendance.",
            "", "*Questions ouvertes :* aucune.", "",
            "h2. Critères d'acceptation", "",
            f"* Étant donné la PR du ticket, quand la CI tourne, alors le job « {job} » est vert : composer audit ne signale plus aucun avis.",
            f"* Les paquets du tableau « Comment faire » sont aux versions indiquées dans {e['dossier']}/composer.lock ; aucun autre paquet du lock ne change.",
            f"* Étant donné l'environnement de branche, quand on ouvre {r['parcours']}, alors ils s'affichent normalement.",
            "", "h2. Mises à jour Squash", "",
            "h2. Exigences", "", "* À créer : aucune. Le ticket ne change aucun comportement fonctionnel attendu.", "",
            "h2. Tests", "", "* À ajouter : aucun. Les tests de non-régression existants et composer audit font foi.", "",
            "h2. Comment faire", "",
            f"* Approche retenue : composer update {' '.join(sorted(e['avis']))} --with-dependencies --no-install (Composer {e['composer']}). "
            f"Simulé le {jour(e['date'])} : {len(e['ecarts'])} paquet(s) change(nt), composer audit --locked "
            + ("sans avis." if not e["restants"] else f"signale encore {sum(len(x) for x in e['restants'].values())} avis."),
            "", "||Paquet||Avant||Après||"]
    out += [f"|{n}{tire_par(e, n)}|{a or '-'}|{b or '-'}|" for n, a, b in e["ecarts"]]
    out += ["", "h2. Comment tester", "",
            "* Environnement de recette : env de branche du ticket.",
            "* Comptes et données de test : aucun.",
            "* Navigateurs / appareils : un navigateur desktop.",
            "* Tests automatisés ajoutés : aucun. La CI existante couvre le ticket.",
            f"* Parcours : {r['parcours']} ; ils s'affichent sans erreur.",
            "", "----", "", "h2. Edit:", "",
            "Une ligne par modification du descriptif, la plus récente en haut. Pas de titre, statut, sprint, labels ni liens : "
            "ils sont dans les champs Jira. Laisser la table vide à la création.", "",
            "||Date||Par||Ce qui a été modifié||", "| | | |"]
    return "\n".join(out)


def corps_pr(e, cle):
    site = ((CFG.get("jira") or {}).get("site") or "").rstrip("/")
    t = f"[{cle}]({site}/browse/{cle})" if site else cle
    av, r = lignes_avis(e), reglage()
    liens = ", ".join(f"[{i}]({lien})" if lien else i for _, i, _, _, lien, _, _ in av)
    pire = av[0][2] if av else "?"
    out = ["## De quoi on parle ?",
           f"Du ticket {t}, qui concerne la porte CI « {r['job']} » : `composer audit` échoue sur {e['base']} "
           f"({len(av)} avis, le plus grave {pire} : {liens}) et bloque toutes les PR.", "",
           f"- Mise à jour ciblée du `composer.lock` : {len(e['ecarts'])} paquet(s), rien d'autre."]
    out += [f"- `{n}` {a or '∅'} → {b or '∅'}{' (tiré par la mise à jour)' if n not in e['avis'] else ''}" for n, a, b in e["ecarts"]]
    out += ["- Point à vérifier : aucune autre entrée du lock ne bouge (`content-hash` et `plugin-api-version` intacts).", "",
            "## Comment j'ai réglé le problème ?",
            f"- [x] `composer update {' '.join(sorted(e['avis']))} --with-dependencies --no-install` avec Composer {e['composer']}.",
            "- [x] Aucun test ajouté : pas de code applicatif touché ; les suites existantes et `composer audit` font foi.", "",
            "## Ce que le ticket demandait, et où ça atterrit",
            f"| Exigence ({cle}) | Statut |", "| --- | --- |",
            f"| ac-1 : job « {r['job']} » vert, `composer audit` sans avis | "
            + ("✅ `composer audit --locked` local ; CI à confirmer |" if not e["restants"] else "⚠️ des avis restent, voir plus bas |"),
            f"| ac-2 : versions cibles, aucun autre paquet ne change | ✅ `{e['dossier']}/composer.lock` |",
            f"| ac-3 : {r['parcours']} normaux sur l'env de branche | 🔁 recette à faire |", "",
            "## Comment on teste ?", f"1. Le check « {r['job']} » passe au vert.", "2. Les autres jobs de la CI restent verts.", "",
            "## Validation",
            "- [x] `composer audit --locked` : " + ("« No security vulnerability advisories found. »" if not e["restants"]
                                                  else "des avis restent : " + ", ".join(sorted(e["restants"]))),
            "- [x] Diff du lock relu : seuls les paquets listés changent."]
    if r["verifs"]:
        out.append("- [ ] " + " · ".join(f"`{v}`" for v in r["verifs"]) + " → en CI"
                   + (f" (label `{r['pr_labels'][0]}`)." if r["pr_labels"] else "."))
    return "\n".join(out) + "\n"


def prs_ouvertes(repo):
    """Les PR ouvertes du dépôt, avec leur corps (les avis qu'elles corrigent y sont cités) ; [] si gh échoue."""
    r = run("gh", "pr", "list", "-R", repo, "--state", "open", "--limit", "300", "--json", "number,title,url,body,author", ok=True)
    try:
        return json.loads(r.stdout or "[]")
    except ValueError:
        return []


def deja_pris(avis, prs):
    """{paquet: [n° de PR]} des paquets dont TOUS les avis sont cités dans le corps d'une même PR ouverte, et les PR qui en
    citent au moins un : [{number, title, url, login}]."""
    pris, citent = {}, {}
    for pr in prs:
        corps = pr.get("body") or ""
        ids = {gid(x) for xs in avis.values() for x in xs if gid(x) != "?" and gid(x) in corps}
        if not ids:
            continue
        citent[pr["number"]] = {"number": pr["number"], "title": pr.get("title") or "", "url": pr.get("url") or "",
                                "login": (pr.get("author") or {}).get("login") or ""}
        for p, xs in avis.items():
            if xs and all(gid(x) in ids for x in xs):
                pris.setdefault(p, []).append(pr["number"])
    return pris, list(citent.values())


def qui(prs):
    return ", ".join(f"#{x['number']}" + (f" (@{x['login']})" if x.get("login") else "") for x in prs)


def retire_copie(src, copie, d):
    run("git", "worktree", "remove", "--force", copie, cwd=src, ok=True)
    shutil.rmtree(d, ignore_errors=True)


def cmd_releve(run_id, force=False):
    r = reglage()
    if not r["repo"]:
        fail(2, "Réglage cve absent (dépôt) : rien n'est relevé.")
    h, local = int(r["heure"]) % 24, maintenant()
    if not force and autre_passage(local, h):
        fail(3, f"Pas {h} h au bureau (heure d'été ou d'hiver) : le relevé des failles passe à l'autre passage du cron.")
    src = clone(r["repo"])
    os.makedirs(HOME, exist_ok=True)
    menage(src, run_id)
    d = dossier(run_id)
    copie, temp = os.path.join(d, "copie"), f"cve/{os.path.basename(d)}"
    if os.path.isdir(copie):
        run("git", "worktree", "remove", "--force", copie, cwd=src, ok=True)
        shutil.rmtree(copie, ignore_errors=True)
    run("git", "worktree", "prune", cwd=src)
    run("git", "worktree", "add", "-f", "-B", temp, copie, f"origin/{r['base']}", cwd=src)
    app = os.path.join(copie, r["dossier"])
    if not os.path.exists(os.path.join(app, "composer.lock")):
        fail(2, f"Pas de composer.lock dans {r['dossier']}/ de {r['repo']} : réglage cve.dossier ?")
    avis = audit(app, r["composer"])
    if not avis:
        retire_copie(src, copie, d)
        fail(3, f"Aucun avis Composer sur {r['repo']} ({r['base']} à jour, {local:%d/%m %H:%M}) : rien à corriger.")
    pris, citent = deja_pris(avis, prs_ouvertes(r["repo"]))
    if set(pris) == set(avis):
        retire_copie(src, copie, d)
        fail(3, f"Déjà pris : {qui(citent)} corrige les {sum(len(x) for x in avis.values())} avis Composer de ce matin sur {r['repo']}.")
    avis = {p: xs for p, xs in avis.items() if p not in pris}  # les paquets déjà pris restent à leur PR
    avant = lock_lu(app)
    composer(app, r["composer"], "update", *sorted(avis), "--with-dependencies", "--no-install", "--no-scripts",
             "--ignore-platform-req=ext-*")
    apres = lock_lu(app)
    e = {"run": run_id, "repo": r["repo"], "base": r["base"], "dossier": r["dossier"], "composer": r["composer"],
         "clone": src, "copie": copie, "date": local.strftime("%Y-%m-%d"), "avis": avis, "versions_avant": versions(avant),
         "ecarts": ecarts(avant, apres), "restants": audit(app, r["composer"]),
         "hash_change": avant.get("content-hash") != apres.get("content-hash"),
         "api_change": [avant.get("plugin-api-version"), apres.get("plugin-api-version")] if avant.get("plugin-api-version") != apres.get("plugin-api-version") else [],
         "ouvertes": citent, "pris": pris}
    garde(run_id, e)
    print(carte_gate(e, r))


def carte_gate(e, r):
    av, restants = lignes_avis(e), e["restants"]
    hors = [n for n, _, _ in e["ecarts"] if n not in e["avis"] and not any(n.split("/")[0] == p.split("/")[0] for p in e["avis"])]
    figes = [p for p, a, b in cibles(e) if a == b]
    alertes = []
    if restants:
        alertes.append(f"⚠ Après la mise à jour, composer audit signale encore : {', '.join(sorted(restants))} (pas de version corrigée compatible ?).")
    if figes:
        alertes.append(f"⚠ Version inchangée pour {', '.join(figes)} : une contrainte de composer.json la bloque.")
    if e["hash_change"]:
        alertes.append("⚠ Le content-hash du lock change (composer.json et lock n'étaient pas d'accord).")
    if e["api_change"]:
        alertes.append(f"⚠ plugin-api-version change ({e['api_change'][0]} → {e['api_change'][1]}) : réglage cve.composer à revoir.")
    for p, ns in sorted((e.get("pris") or {}).items()):
        alertes.append(f"⚠ {p} : déjà corrigé par " + ", ".join(f"#{n}" for n in ns) + ", laissé de côté.")
    for x in e["ouvertes"]:
        alertes.append(f"⚠ PR ouverte qui cite déjà des avis du jour : #{x['number']} {x['title']}" + (f" (@{x['login']})" if x.get("login") else ""))
    etat = "risque" if restants or not e["ecarts"] else "regarder" if alertes or hors else "pret"
    n_av = len(av)
    pire = {0: "critical", 1: "high", 2: "medium", 3: "low"}.get(la_plus_grave(e["avis"]), "?")
    essentiel = [f"⚠ {p} · {i} · {s} · {t}" for p, i, s, t, _, _, _ in av]
    sections = [("Paquets du lock", "\n".join(f"{n}  {a or '∅'} → {b or '∅'}{tire_par(e, n)}" for n, a, b in e["ecarts"]) or "aucun ne change"),
                ("Le ticket", f"{titre_ticket(e)}\n{r['type']} · {r['points']:g} pt · labels {', '.join(r['labels'])}"
                 + (f" · composant {r['composant']}" if r.get("composant") else "")
                 + (f"\nParent : l'épic « {r['epic'].format(annee=e['date'][:4])} »" if r.get("epic") else "")
                 + "\nSprint actif du board, assigné à toi, passé En cours une fois la PR ouverte."),
                ("La PR", f"{titre_pr(e, 'CLE')}\nBranche {branche(e, 'CLE')} → {e['base']} ({e['repo']})\n"
                 f"Labels {', '.join(r['pr_labels'])}, assignée à toi, commit signé."),
                ("Avis", "\n".join(f"{p} · {i} · {s} · versions {v} · publié {d}\n  {lien}" for p, i, s, _, lien, v, d in av))]
    return carte(etat, f"{projet(e)} · {n_av} AVIS COMPOSER",
                 f"composer audit signale {n_av} avis sur {e['base']} (le plus grave : {pire}) ; la mise à jour ciblée change "
                 f"{len(e['ecarts'])} paquet(s) du lock" + (" et l'audit repasse au vert." if not restants else ", mais des avis restent."),
                 "Créer le ticket et la PR ?",
                 [("✅", "Approuver", "un ticket Jira (sprint actif, assigné à toi) puis la PR (labels, assignée à toi), ticket passé En cours"),
                  ("⛔", "Rejeter", "rien n'est créé ; le relevé de demain recommencera")],
                 essentiel=essentiel, sections=sections, alertes=alertes,
                 puces=[(None, f"{len(e['avis'])} paquet(s) visé(s)"), ("ok" if not restants else "warn", "audit vert après" if not restants else "avis restants"),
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
    e, r, j = lit(run_id), reglage(), CFG.get("jira") or {}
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
    relevé ? Code 3 (vers l'étape deja), copie de travail retirée ; sinon rien ne bloque."""
    e = lit(run_id)
    pris, citent = deja_pris(e["avis"], prs_ouvertes(e["repo"]))
    if set(pris) == set(e["avis"]):
        msg = f"Déjà pris pendant la gate : {qui(citent)} corrige ces avis. Ni ticket ni PR créés."
        run("git", "worktree", "remove", "--force", e["copie"], cwd=e["clone"], ok=True)
        run("git", "branch", "-D", f"cve/{os.path.basename(dossier(run_id))}", cwd=e["clone"], ok=True)
        e["deja"] = msg  # l'étape rien l'affiche à la place de la carte de la gate ; le dossier part au ménage
        garde(run_id, e)
        fail(3, msg)
    print("Aucune PR ouverte ne corrige déjà ces avis" + (f" (cités en partie par {qui(citent)})." if citent else "."))


def cmd_pr(run_id, cle):
    e, r = lit(run_id), reglage()
    if not re.fullmatch(r"[A-Z][A-Z0-9]+-\d+", cle or ""):
        fail(5, f"Ticket non créé (« {cle} ») : pas de PR.")
    copie, br = e["copie"], branche(e, cle)
    run("git", "checkout", "-B", br, cwd=copie)
    run("git", "add", "--", os.path.join(e["dossier"], "composer.lock"), cwd=copie)
    run("git", "commit", "--no-verify", "-s", "-m", titre_pr(e, cle), cwd=copie)
    run("git", "push", "-u", "origin", f"HEAD:{br}", cwd=copie)
    corps = os.path.join(dossier(run_id), "pr_body.md")
    with open(corps, "w", encoding="utf-8") as f:
        f.write(corps_pr(e, cle))
    args = ["gh", "pr", "create", "-R", e["repo"], "--base", e["base"], "--head", br, "--title", titre_pr(e, cle),
            "--body-file", corps, "--assignee", "@me"]
    url = run(*args, cwd=copie).stdout.strip().splitlines()[-1]
    poses = [x for x in r["pr_labels"] if run("gh", "pr", "edit", url, "--add-label", x, ok=True).returncode == 0]
    e.update(pr=url, branche=br, cle=cle, labels_poses=poses)
    garde(run_id, e)
    manque = [x for x in r["pr_labels"] if x not in poses]
    print(f"PR ouverte : {url}\nAssignée à toi, labels {', '.join(poses) or 'aucun'}" + (f" (non posés : {', '.join(manque)})" if manque else "") + ".")


def cmd_transition(texte, voulus=("En cours",)):
    """L'id de la transition vers En cours : un statut de catégorie « indeterminate », de préférence nommé ainsi."""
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
    print(f"PR : {e.get('pr') or 'non ouverte'}")
    print(f"Sprint : {e.get('sprint') or 'aucun sprint actif, ticket au backlog'} · parent : {e.get('parent') or 'aucun épic trouvé'}")
    run("git", "worktree", "remove", "--force", e["copie"], cwd=e["clone"], ok=True)
    run("git", "branch", "-D", f"cve/{os.path.basename(dossier(run_id))}", cwd=e["clone"], ok=True)


def cmd_rien(message, run_id=""):
    """Le message du relevé (code 3), ou celui de doublon quand une PR a tout pris pendant la gate."""
    try:
        with open(os.path.join(dossier(run_id), "etat.json"), encoding="utf-8") as f:
            deja = json.load(f).get("deja") if run_id else ""
    except (OSError, ValueError):
        deja = ""
    print(deja or message.strip() or "Rien à corriger ce matin.")


def main(argv):
    cmd, args = (argv[1] if len(argv) > 1 else ""), [a.strip() for a in argv[2:]] + ["", "", "", ""]
    if cmd == "releve":
        return cmd_releve(args[0], "maintenant" in args[1:])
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
