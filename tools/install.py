"""Installe Le Bureau dans un Kronn : pose les questions, crée la page, ses datasets, les workflows et le Quick Prompt
depuis les modèles (workflows/templates), écrit bureau.config.json, publie la page et lance un premier rafraîchissement.

  python3 tools/install.py                      # interactif
  python3 tools/install.py --answers rep.json   # réponses données d'avance (tests, réinstallation)
  python3 tools/install.py --dry-run            # pose les questions et affiche ce qui serait fait, sans rien créer
  python3 tools/install.py --disabled           # crée les crons désactivés

Relançable : les réponses et les ids déjà dans la config sont repris, ce qui existe est mis à jour, pas recréé.
L'installateur ne crée jamais de connexion Jira ni ne se connecte à GitHub à ta place : il dit comment faire.
Python 3 seul, sans dépendance (Pillow seulement pour un sprite fourni).
"""
import argparse, getpass, imaplib, json, os, re, secrets, shutil, ssl, subprocess, sys, unicodedata, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble, plan, templates  # noqa: E402

LPC_GENERATOR = "https://liberatedpixelcup.github.io/Universal-LPC-Spritesheet-Character-Generator"
MIN_VERSION = (0, 15, 2)  # la page assemblée dépasse 1 000 000 octets, la limite des Kronn plus anciens (#252 de Kronn)
# personnages de The Office proposés pour les workflows de la personne (recettes dans sprites/cast.json)
OFFICE = [("dwight", "Dwight"), ("jim", "Jim"), ("stanley", "Stanley"), ("phyllis", "Phyllis"), ("oscar", "Oscar"),
          ("angela", "Angela"), ("kevin", "Kevin"), ("creed", "Creed"), ("meredith", "Meredith"), ("toby", "Toby"),
          ("erin", "Erin"), ("ryan", "Ryan")]
ASKS = ("ask", "ask_repo")  # Quick Prompts « interroger un agent » : créés seulement avec un agent IA
ROLES = {"dev": ("Développement", None), "lead": ("Tech Lead", "lead"), "qa": ("Test", "qa"), "po": ("Product owner", "po"),
         "sm": ("Facilitation", "sm")}  # libellés neutres : le rôle, pas la personne
DATASETS = ["office", "live", "team", "gates", "payroll", "avatars", "agents", "bosspages", "pagelist", "gitfut", "layout", "actions", "duck", "absences", "mails", "mail_rules", "support", "todos", "atelier", "retours", "redaction", "statuts", "sprintquest", "oeil", "rejeu_resume", "kiosque", "temps_ia"]
CRONS = ("office", "live", "team", "payroll", "canard", "absences", "courrier", "support_poll", "chaine_bilan", "support_bilan", "redaction_bilan", "retours_bilan", "revue_bilan", "rejeu_bilan", "kiosque")
# les lignes de la revue de PR : ajoutées une par revue (reviews, review_meta), ou mises à jour par session (review_sessions)
DATASET_KINDS = {"reviews": "time_series", "review_meta": "time_series", "review_sessions": "collection"}
DATASET = lambda name: {"name": name, "kind": DATASET_KINDS.get(name, "snapshot"), "max_points": 50000}  # noqa: E731


class InstallError(Exception):
    pass


def jload(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def jdump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


# ---------- Kronn ----------
class Kronn:
    def __init__(self, api):
        self.api = api.rstrip("/")

    def call(self, method, path, body=None, timeout=60):
        req = urllib.request.Request(self.api + path, method=method, headers={"content-type": "application/json"},
                                     data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raise InstallError(f"Kronn {method} {path} : HTTP {e.code} {e.read()[:300]!r}")
        except OSError as e:
            raise InstallError(f"Kronn injoignable ({self.api}) : {e}")
        d = json.loads(raw or b"{}")
        if isinstance(d, dict) and d.get("success") is False:
            raise InstallError(f"Kronn {method} {path} : {d.get('error')}")
        return d.get("data", d) if isinstance(d, dict) else d

    def get(self, path):
        return self.call("GET", path)


# ---------- questions ----------
class Asker:
    """Pose les questions dans le terminal, ou lit les réponses d'un fichier (clé = id de la question)."""

    def __init__(self, answers=None, previous=None):
        self.answers, self.previous = answers, previous or {}

    def _get(self, qid, prompt, default):
        if self.answers is not None:
            if qid in self.answers:
                return self.answers[qid]
            if default is not None:
                return default
            raise InstallError(f"réponse manquante dans le fichier : {qid} ({prompt})")
        suffix = f" [{default}]" if default not in (None, "") else ""
        v = input(f"{prompt}{suffix} : ").strip()
        return v if v else default

    def text(self, qid, prompt, default=None):
        return self._get(qid, prompt, self.previous.get(qid, default))

    def choice(self, qid, prompt, options, default=None):
        """options : [(valeur, libellé)] ; renvoie la valeur. Réponse : numéro, ou la valeur elle-même."""
        default = self.previous.get(qid, default)
        if self.answers is None:
            print(f"\n{prompt}")
            for i, (v, label) in enumerate(options, 1):
                print(f"  {i}) {label}" + ("   (actuel)" if v == default else ""))
        values = [v for v, _ in options]
        dflt = str(values.index(default) + 1) if default in values else None
        while True:
            a = self._get(qid, "Ton choix", dflt)
            if a in values:
                return a
            if isinstance(a, str) and a.isdigit() and 1 <= int(a) <= len(options):
                return values[int(a) - 1]
            if self.answers is not None:
                raise InstallError(f"réponse invalide pour {qid} : {a!r}")
            print("  Choix invalide.")

    def yes(self, qid, prompt, default=True):
        a = self._get(qid, prompt + (" (O/n)" if default else " (o/N)"), self.previous.get(qid, "o" if default else "n"))
        return a is True or str(a).strip().lower() in ("o", "oui", "y", "yes", "true", "1")


def say(msg):
    print(msg, flush=True)


# ---------- étapes ----------
def check_kronn(ask, defaults):
    api = ask.text("kronn_api", "Adresse de l'API Kronn", defaults["kronn"]["api"])
    k = Kronn(api)
    try:
        h = k.call("GET", "/health", timeout=10)
    except InstallError as e:
        raise InstallError(f"{e}\n  Lance Kronn, ou donne son adresse (question kronn_api).")
    v = tuple(int(x) for x in re.findall(r"\d+", str(h.get("version", "0")))[:3])
    if v < MIN_VERSION:
        raise InstallError(f"Kronn {h.get('version')} trop ancien : il faut {'.'.join(map(str, MIN_VERSION))} ou plus "
                           "(la page fait plus de 1 Mo, les versions précédentes la refusent).")
    say(f"✓ Kronn {h.get('version')} sur {api}")
    ui = ask.text("kronn_ui", "Adresse de l'interface Kronn (liens de la page)", defaults["kronn"]["ui"])
    return k, {"api": api, "ui": ui}


def layout(ask, default):
    """Plan du bureau : un plan du dépôt (layouts/) ou un fichier à soi, refusé s'il ne passe pas tools/plan.py check.
    Renvoie le chemin écrit dans la config (relatif au dépôt quand il y est)."""
    plans = sorted(f for f in os.listdir(os.path.join(ROOT, "layouts")) if f.endswith(".json"))
    opts = []
    for f in plans:
        L = jload(os.path.join(ROOT, "layouts", f))
        opts.append((f"layouts/{f}", f"{L.get('name') or f} ({L['size'][0]} x {L['size'][1]} cases)"))
    pack = os.path.dirname(default) if os.path.isabs(default) else None  # plan d'un pack d'équipe : ses plans aussi
    for f in sorted(os.listdir(pack)) if pack and os.path.isdir(pack) else []:
        if f.endswith(".json"):
            L = jload(os.path.join(pack, f))
            opts.append((os.path.join(pack, f), f"{L.get('name') or f} ({L['size'][0]} x {L['size'][1]} cases, pack d'équipe)"))
    v = ask.choice("layout", "Plan du bureau", opts + [("__file__", "Un plan à moi (fichier JSON bureau-layout/1)")], default)
    if v == "__file__":
        v = os.path.abspath(os.path.expanduser(ask.text("layout_file", "Chemin du plan")))
        if v.startswith(ROOT + os.sep):
            v = os.path.relpath(v, ROOT)
    try:
        L, size = plan.load(os.path.join(ROOT, v))
    except (OSError, ValueError) as e:
        raise InstallError(f"plan illisible ({v}) : {e}")
    err, _ = plan.validate(L, size)
    if err:
        raise InstallError(f"plan invalide ({v}), {len(err)} erreur(s) :\n  " + "\n  ".join(err[:10])
                           + f"\n  Détail : python3 tools/plan.py check {v}")
    say(f"✓ plan {v}")
    return v


def gh_login():
    """Login GitHub du compte connecté à gh, ou None (gh absent ou non connecté)."""
    try:
        r = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True, timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


CHROMES = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",  # comme workflows/pages_snapshot.py
           "/Applications/Chromium.app/Contents/MacOS/Chromium", "google-chrome", "chromium", "chromium-browser")


def gh_scopes():
    """Droits du jeton de gh (en-tête X-OAuth-Scopes), ou None (gh absent, non connecté, ou jeton sans cet en-tête)."""
    try:
        r = subprocess.run(["gh", "api", "-i", "user"], capture_output=True, text=True, timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"^x-oauth-scopes:(.*)$", r.stdout if r.returncode == 0 else "", re.I | re.M)
    return {x.strip() for x in m.group(1).split(",") if x.strip()} if m else None


def has_pillow():
    """Pillow importable par le python3 de Kronn ou par le venv du dépôt (jpeg() du socle essaie les deux)."""
    for py in (sys.executable, os.path.join(ROOT, ".venv", "bin", "python")):
        try:
            if os.path.exists(py) and subprocess.run([py, "-c", "import PIL"], capture_output=True, timeout=20).returncode == 0:
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
    return False


def check_tools(chrome=None):
    """Les outils de la machine : rien de bloquant, mais ce qui manque prive d'une fonction, dite ici plutôt qu'au
    premier cron en échec. Lignes à afficher."""
    found, missing = [], []
    scopes = gh_scopes()
    if scopes is not None:
        lack = [s for s in ("repo", "read:org", "workflow") if s not in scopes]
        if lack:
            missing.append(f"gh sans le droit {', '.join(lack)} : PR des dépôts privés, mise en prod (`gh auth refresh -s {','.join(lack)}`)")
        else:
            found.append("gh (repo, read:org, workflow)")
    for tool, what, how in (("az", "calendrier de l'équipe et annonce Teams de la mise en prod", "brew install azure-cli"),
                            ("claude", "relevé de la console Support, plan dessiné depuis une image", "https://claude.com/claude-code"),
                            ("docker", "contrôles de la chaîne d'implémentation", "Docker Desktop")):
        if shutil.which(tool):
            found.append(tool)
        else:
            missing.append(f"{tool} absent : pas de {what} ({how})")
    if any(c and (os.path.isfile(c) or shutil.which(c)) for c in (chrome,) + CHROMES):
        found.append("Chrome")
    else:
        missing.append("Chrome absent : pas d'aperçu des pages dans « Mes pages Kronn » (ou la clé chrome de la config)")
    if has_pillow():
        found.append("Pillow")
    else:
        missing.append("Pillow absent : miniatures et avatars non réduits (`python3 -m venv .venv && .venv/bin/pip install pillow websocket-client`)")
    return ([f"✓ outils : {', '.join(found)}"] if found else []) + [f"(i) {m}" for m in missing]


def org_member(org):
    """(membre actif, explication) : le compte connecté à gh appartient-il à l'organisation ? Marche aussi quand
    l'appartenance est masquée sur le profil public (il lit la sienne), avec le droit read:org."""
    try:
        r = subprocess.run(["gh", "api", f"user/memberships/orgs/{org}", "--jq", ".state"], capture_output=True, text=True, timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False, "gh introuvable : installe gh puis `gh auth login`"
    if r.returncode == 0:
        state = r.stdout.strip()
        return state == "active", "membre actif" if state == "active" else f"invitation {state or 'inconnue'} : accepte-la sur GitHub"
    err = (r.stderr or r.stdout).lower()
    if "read:org" in err or "403" in err:
        return False, "gh n'a pas le droit read:org : lance `gh auth refresh -s read:org`"
    if "auth" in err and "login" in err:
        return False, "gh non connecté : lance `gh auth login`"
    return False, f"ton compte GitHub n'est pas membre de {org}"


def team(ask):
    """Profil d'équipe (teams/<équipe>/), pack d'équipe (dossier hors du dépôt, KT-60) ou équipe neuve. Une équipe qui
    nomme une organisation GitHub n'est installable que par ses membres actifs (vérifié avec gh). Renvoie l'id du
    profil ou le chemin du pack (valeur de la clé team), ou None."""
    profiles = assemble.teams()
    opts = [("", "Une nouvelle équipe (plan type, tu démarres seul et ajoutes tes collègues ensuite)")]
    opts += [(t, f"Rejoindre {m.get('name') or t}" + (f" (membres de {m['github_org']})" if m.get("github_org") else ""))
             for t, m in profiles.items()]
    opts += [("__pack__", "Un pack d'équipe (le dossier de ton équipe, par exemple un dépôt privé cloné)")]
    t = ask.choice("team", "Ton équipe", opts, "")
    if t == "__pack__":
        t = ask.text("team_pack", "Chemin du pack d'équipe (dossier avec team.json)")
        if not assemble.is_pack(t):
            t = "./" + t  # un nom seul serait pris pour un profil de teams/
    try:
        meta = assemble.team_meta({"team": t}) if t else {}
    except ValueError as e:
        raise InstallError(str(e))
    org = meta.get("github_org")
    if org:
        ok, why = org_member(org)
        if not ok:
            raise InstallError(f"l'équipe « {meta.get('name') or t} » est réservée aux membres de {org} : {why}.")
        say(f"✓ GitHub : {why} de {org}")
    if t and assemble.is_pack(t):
        say(f"✓ pack d'équipe {meta.get('name') or t} ({assemble.team_dir({'team': t})})")
    return t or None


def who(ask, roster, login):
    """Qui installe : une personne de l'équipe, ou quelqu'un d'autre (gardé dans la config locale, jamais dans le
    roster partagé). Le login GitHub connu (champ github du roster) propose la bonne personne."""
    opts = [(p["key"], f"{p['name']} ({p['role']})") for p in roster] + [("__new__", "Quelqu'un d'autre (je m'ajoute, pour cette installation)")]
    guess = next((p["key"] for p in roster if login and str(p.get("github") or "").lower() == login.lower()), None)
    key = ask.choice("owner", "Qui es-tu ? Tu prendras le bureau du boss.", opts, guess)
    if key != "__new__":
        return key, None
    name = ask.text("new_name", "Ton prénom (affiché)")
    person = ask.text("new_person", "Ton nom exact dans Jira (pour retrouver tes tickets)", name)
    role = ask.choice("new_role", "Ton rôle", [(k, v[0]) for k, v in ROLES.items()], "dev")
    key = "p_" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    label, kind = ROLES[role]
    p = {"key": key, "name": name, "role": label, "person": person}  # sa place : celle que le plan lui donne
    if kind:
        p["roleKind"] = kind
    return key, p


def project(ask, k):
    projs = k.get("/projects")
    if not projs:
        raise InstallError("Aucun projet dans ce Kronn : crée-en un (les workflows y seront rangés).")
    return ask.choice("project_id", "Projet Kronn qui portera les workflows du Bureau", [(p["id"], p["name"]) for p in projs])


def jira(ask, k, project_id, defaults, tpl_team):
    configs = [c for c in (k.get("/mcps").get("configs") or []) if c.get("server_id") == "mcp-atlassian"
               and (c.get("is_global") or project_id in (c.get("project_ids") or []))]
    opts = [(c["id"], c.get("label") or c["id"][:8]) for c in configs] + [("", "Pas de Jira (le Bureau tournera sans tickets ni sprint)")]
    if not configs:
        say("\n(i) Aucune connexion Atlassian dans ce Kronn. Pour avoir les tickets : Kronn > MCP > Atlassian, puis relance l'installateur.")
    cid = ask.choice("jira_config", "Connexion Jira (dans Kronn)", opts, configs[0]["id"] if configs else "")
    j = dict(defaults["jira"])
    if not cid:
        return {}
    j["config_id"] = cid
    j["project"] = ask.text("jira_project", "Projet Jira", j["project"])
    j["board"] = int(ask.text("jira_board", "Board scrum (id)", str(j["board"])))
    # test : le sprint actif du board, à travers Kronn (le token reste dans Kronn)
    step = next(s for s in templates.render(tpl_team, {"jira": j, "kronn": {"project_id": project_id}, "rhythm": defaults["rhythm"],
                                                         "page_id": "x", "owner": None, "github": defaults["github"]})["steps"]
                if s["name"] == "sprint_info")
    try:
        r = k.call("POST", "/workflow-steps/test-api-call", {"step": step, "project_id": project_id})
        blob = json.dumps(r)
        m = re.search(r'https://[a-z0-9.-]+\.atlassian\.net', blob)
        if m:
            j["site"] = m.group(0)
        ok = bool(r.get("success", r.get("ok", True))) if isinstance(r, dict) else True
        say(("✓" if ok and "sprint" in blob.lower() else "(!)") + f" Jira : board {j['board']} interrogé" + (f" ({j['site']})" if m else ""))
    except InstallError as e:
        say(f"(!) Test Jira impossible : {e}. On garde la connexion, à vérifier au premier run.")
    j["site"] = ask.text("jira_site", "Adresse du site Jira (liens des tickets)", j["site"])
    board = board_statuses(k, step, project_id)
    if board:
        cols, names, cats = board
        statuses, flow, done = guess_statuses(cols, names, cats, j.get("statuses") or {}, j.get("done_status"))
        say(f"\nColonnes du board {j['board']}, et ce que Le Bureau en fera :")
        for c in cols:
            sts = [names.get(i, i) for i in c["statuses"]]
            say(f"  {c['name']:14} → {KIND_LABELS[statuses.get(sts[0], 'doing')] if sts else '?':11} ({', '.join(sts)})")
        if ask.yes("jira_statuses", "Garder ce classement des statuts ?"):
            j["statuses"], j["done_status"] = statuses, done
            j["flow"] = {**(j.get("flow") or {}), **flow}
        else:
            say("  (i) Classement par défaut gardé : à corriger dans bureau.config.json (jira.statuses, jira.flow).")
    return j


KIND_LABELS = {"todo": "à faire", "doing": "en cours", "review": "en review", "test": "en test", "deploy": "à déployer", "done": "terminé"}
# mots des noms de colonne, dans l'ordre où on les cherche (« Deployed » est terminé, « To Deploy » à déployer)
KIND_WORDS = (("done", ("deployed", "shipped", "done", "termin", "fini", "closed", "fermé", "résolu", "resolved")),
              ("review", ("review", "revue")), ("test", ("test", "qa", "recette")),
              ("deploy", ("deploy", "déploi", "release", "ship", "livr", "mep")),
              ("doing", ("progress", "en cours", "doing", "reopen", "rouvert", "réouvert", "dev")),
              ("todo", ("to do", "todo", "à faire", "a faire", "backlog", "open", "ouvert", "selected")))
CAT_KIND = {"new": "todo", "indeterminate": "doing", "done": "done"}


def guess_statuses(cols, names, cats, known, done_status=None):
    """Colonnes du board [{name, statuses[ids]}] -> ({statut: colonne du Bureau}, flow, done_status). La colonne se
    devine à son nom, sinon à la catégorie Jira de son premier statut ; les statuts connus hors du board sont gardés."""
    statuses, by_kind = dict(known), {}
    for c in cols:
        low = c["name"].lower()
        kind = next((k for k, words in KIND_WORDS if any(w in low for w in words)), None)
        kind = kind or CAT_KIND.get(cats.get(c["statuses"][0]) if c["statuses"] else None, "doing")
        for i in c["statuses"]:
            n = names.get(i)
            if n:
                statuses[n] = kind
                by_kind.setdefault(kind, []).append(n)
    first = lambda kind: (by_kind.get(kind) or [None])[0]
    on_board = [n for ns in by_kind.values() for n in ns]  # les statuts du board d'abord, puis ceux déjà connus
    reopened = next((n for n in on_board + list(known) if any(w in n.lower() for w in ("reopen", "rouvert", "réouvert"))), None)
    flow = {k: v for k, v in (("test", first("test")), ("validated", first("deploy")), ("reopened", reopened)) if v}
    dones = by_kind.get("done") or []
    done = done_status if done_status in dones else next((n for n in dones if "deploy" in n.lower()), dones[0] if dones else done_status)
    return statuses, flow, done


def board_statuses(k, step, project_id):
    """(colonnes du board, {id: nom de statut}, {id: catégorie}) lus à travers Kronn, ou None si Jira ne répond pas."""
    def get(path):
        s = {**step, "api_endpoint_path": path, "api_query": {}, "api_extract": {"path": "$", "fallback": None, "fail_on_empty": False}}
        r = k.call("POST", "/workflow-steps/test-api-call", {"step": s, "project_id": project_id})
        return ((r or {}).get("envelope") or {}).get("data") if isinstance(r, dict) else None
    try:
        conf = get(step["api_endpoint_path"].rsplit("/sprint", 1)[0] + "/configuration")
        sts = get("/rest/api/2/status")
    except InstallError:
        return None
    if not isinstance(conf, dict) or not isinstance(sts, list):
        return None
    cols = [{"name": c.get("name") or "?", "statuses": [x.get("id") for x in c.get("statuses") or [] if x.get("id")]}
            for c in (conf.get("columnConfig") or {}).get("columns") or []]
    names = {x["id"]: x.get("name") for x in sts if isinstance(x, dict) and x.get("id")}
    cats = {x["id"]: (x.get("statusCategory") or {}).get("key") for x in sts if isinstance(x, dict) and x.get("id")}
    return (cols, names, cats) if cols else None


def github(ask, defaults, login):
    g = dict(defaults["github"])
    if login:
        say(f"✓ gh connecté en tant que {login}")
    else:
        say("(i) GitHub : gh absent ou non connecté. Sans gh, pas de PR ni de MEP"
            " (installe gh puis `gh auth login`, rien d'autre à refaire).")
    g["repo"] = ask.text("github_repo", "Dépôt GitHub suivi (Entrée pour aucun)", g["repo"])
    if login and g["repo"]:
        r = subprocess.run(["gh", "repo", "view", g["repo"], "--json", "name"], capture_output=True, text=True, timeout=20)
        say(("✓" if r.returncode == 0 else "(!)") + f" accès au dépôt {g['repo']}" + ("" if r.returncode == 0 else " refusé"))
    if not g["repo"]:
        return g
    wfs = gh_workflows(g["repo"]) if login else []
    if wfs:
        say("  Workflows GitHub Actions du dépôt : " + ", ".join(wfs))
    # mises en prod : un run du jour de ces workflows dont le titre porte la version (x.y.z)
    g["staging_workflow"] = ask.text("github_staging", "Workflow de déploiement en staging (fichier .yaml, Entrée pour aucun)",
                                     g.get("staging_workflow") or "")
    g["prod_workflow"] = ask.text("github_prod", "Workflow de mise en prod (fichier .yaml, Entrée pour aucun)", g.get("prod_workflow") or "")
    known = {d["repo"]: d for d in g.get("deploys") or [] if d.get("repo")}
    repos = ask_repos(ask, "github_deploys", "Autres dépôts dont suivre les mises en prod (owner/repo, séparés par des virgules ; « - » pour aucun)",
                      ",".join(known) or "-")
    new = [x for x in repos if x not in known]
    if new and not g["prod_workflow"]:
        say("  (i) Pas de workflow de mise en prod : " + ", ".join(new) + " à compléter dans bureau.config.json (github.deploys).")
    # un nouveau dépôt reprend les workflows du dépôt principal ; un autre nom se règle dans la config
    g["deploys"] = [known.get(x) or {"repo": x, **({"staging_workflow": g["staging_workflow"]} if g["staging_workflow"] else {}),
                                      "prod_workflow": g["prod_workflow"]} for x in repos if x in known or g["prod_workflow"]]
    # PR suivies (#56, facultatif) : par défaut le dépôt principal et ceux des mises en prod (clé github.pr_repos absente,
    # elle suit alors github.deploys) ; une autre liste est gardée telle quelle, dépôt principal en tête
    default = [g["repo"]] + [d["repo"] for d in g["deploys"] if d["repo"] != g["repo"]]
    cur = g.get("pr_repos") if isinstance(g.get("pr_repos"), list) else default
    prs = ask_repos(ask, "github_pr_repos", "Dépôts dont lire les PR (owner/repo, séparés par des virgules ; Entrée : "
                    "le dépôt principal et ceux des mises en prod)", ",".join(cur))
    prs = [g["repo"]] + [x for x in dict.fromkeys(prs) if x.lower() != g["repo"].lower()]
    if prs == default:
        g.pop("pr_repos", None)
    else:
        g["pr_repos"] = prs
    return g


def unchecked(cfg):
    """Ce que l'installateur ne peut pas vérifier pour toi : les droits des fonctions qui écrivent ailleurs que dans Kronn."""
    out = []
    if templates.mep_projects(cfg):
        out.append("  - Mise en prod : sur chaque dépôt, pousser une branche, merger malgré la protection, créer une release et"
                   " lancer les workflows de déploiement (droits « maintain ») ; gh avec les droits repo et workflow.")
    if (cfg.get("mep") or {}).get("teams"):
        out.append("  - Annonce Teams de la mise en prod : `az login --allow-no-subscriptions`, et poster dans le canal de l'équipe.")
    if (cfg.get("microsoft") or {}).get("config_id"):
        out.append("  - Absences : lire le classeur SharePoint du planning avec ton compte (`az login` expire : relance-le si le cron échoue).")
    if (cfg.get("jira") or {}).get("config_id"):
        out.append("  - Jira : changer le statut, les points et commenter les tickets (seule la lecture du sprint est testée).")
    if (cfg.get("models") or {}).get("review_cron"):
        out.append("  - Revue de PR automatique : un seul cron actif dans l'équipe (deux posteraient chacun leur revue).")
    if (cfg.get("models") or {}).get("impl"):
        out.append("  - Chaîne d'implémentation : Docker, les images des contrôles et les dépôts clonés dans impl.clones.")
    return ["\nÀ vérifier toi-même (l'installateur ne le peut pas) :"] + out if out else []


def microsoft_config(ask, k, previous):
    """Connexion Microsoft 365 de Kronn (api-microsoft-365, globale) : le planning des absences du pack ; « » = aucune.
    Sans elle, le cron des absences n'est pas créé."""
    configs = [c for c in (k.get("/mcps").get("configs") or []) if c.get("server_id") == "api-microsoft-365"]
    if not configs:
        say("(i) Absences : pas de connexion Microsoft 365 dans Kronn (Kronn > MCP, sans clé, globale ; `az login"
            " --allow-no-subscriptions`). Sans elle, pas de calendrier de l'équipe ; relance l'installation après.")
        return ""
    opts = [(c["id"], c.get("label") or c["id"][:8]) for c in configs] + [("", "Aucune (pas de calendrier de l'équipe)")]
    return ask.choice("microsoft_config", "Connexion Microsoft 365 (dans Kronn) pour le planning des absences", opts,
                      previous if previous in [c["id"] for c in configs] else configs[0]["id"])


def github_config(ask, k, project_id, previous):
    """Connexion GitHub de Kronn (serveur mcp-github) : l'API GitHub des modèles de revue de PR (#78) ; « » = aucune."""
    configs = [c for c in (k.get("/mcps").get("configs") or []) if c.get("server_id") == "mcp-github"
               and (c.get("is_global") or project_id in (c.get("project_ids") or []))]
    if not configs:
        return ""
    opts = [(c["id"], c.get("label") or c["id"][:8]) for c in configs] + [("", "Aucune (pas de revue de PR par un agent)")]
    return ask.choice("github_config", "Connexion GitHub (dans Kronn) pour les revues de PR", opts,
                      previous if previous in [c["id"] for c in configs] else configs[0]["id"])


# modèles incarnés par des agents (#78), proposés à l'installation : (clé, question, oui par défaut). Un bouton dont tu as
# déjà ton propre workflow (launch.review, launch.estimate) ne se voit pas proposer le modèle.
MODELS = [("review_one", "Relire une PR à la demande (bouton « Faire relire »)", True),
          ("review_cron", "Relire automatiquement les PR ouvertes, plusieurs fois par jour (cron, avis posté sur GitHub)", False),
          ("estimate", "Réestimer un ticket (Story Points et commentaire dans Jira)", True),
          ("ai_time", "Estimer le temps gagné par l'IA sur un ticket terminé (commentaire et label dans Jira, aussi en fin de mise en prod)", True),
          ("issue", "Rédiger une issue GitHub depuis une intention", True),
          ("impl", "Implémenter un ticket en chaîne de postes (plan, ta validation, code, contrôles, PR ; 3 en parallèle)", False),
          ("ticket", "Créer un ticket Jira depuis une intention (rédigé au modèle de l'équipe, validé avant création)", True),
          ("assign", "M'affecter un ticket (assignation et passage En cours)", True),
          ("unassign", "Me désaffecter un ticket (retour à À faire)", True),
          ("support", "Investiguer les messages du canal Support et y répondre en fil (console Support)", True),
          ("env", "Générer l'env de branche d'une PR (label retiré puis reposé, bouton « 🌿 » des fiches)", None),
          ("deploy", "Déployer la branche d'une PR sur DEV ou STG, jamais la prod (bouton « 🚀 » des fiches)", None),
          ("fastly_purge", "Purger le cache Fastly en soft purge, par surrogate key ou par URL (services du réglage fastly)", None),
          ("traductions", "Poser les fichiers de traduction exportés par Tools et ouvrir leur PR (réglage traductions)", None)]
MODEL_LAUNCH = {"review_one": "review", "estimate": "estimate", "env": "env", "impl": "impl"}


def branch(k, cfg):
    """Branchements et boutons libres (lots 6 et 7 des habillages) : retrouve dans ce Kronn, par leur nom, les workflows
    que le pack ou la config branchent sur les boutons (launch : l'id d'ici, les variables) ou posent en boutons libres sur
    les fiches (boutons_wf) ; les modèles du Bureau ainsi remplacés ne sont plus proposés (MODEL_LAUNCH). Renvoie les
    problèmes (nom introuvable ou en double, variable absente, réglage faux)."""
    try:
        wanted, libres = assemble.branchements(cfg), assemble.boutons(cfg)
    except ValueError as e:
        return [str(e)]
    if not wanted and not libres:
        return []
    names = {v["wf"] for v in wanted.values()} | {b["wf"] for b in libres}
    wfs = [w for w in k.get("/workflows") or [] if (w.get("name") or "").strip() in names]
    for w in wfs:  # ses variables déclarées : dans le détail du workflow
        try:
            full = k.get(f"/workflows/{w['id']}") or {}
        except InstallError:
            full = {}
        w["variables"] = full.get("variables") if isinstance(full.get("variables"), list) else (full.get("definition") or {}).get("variables")
    found, problems = assemble.resolve_branchements(cfg, wfs)
    cfg["launch"] = {**(cfg.get("launch") or {}), **found}
    for b, v in found.items():
        say(f"✓ bouton {b} branché sur « {wanted[b]['wf']} » ({v['wf'][:8]})")
    ids = {}
    for b in libres:
        same = [w for w in wfs if (w.get("name") or "").strip() == b["wf"]]
        have = {x.get("name") for x in same[0].get("variables") or [] if isinstance(x, dict)} if len(same) == 1 else set()
        if len(same) != 1:
            problems.append(f"bouton « {b['label']} » : « {b['wf']} » " + ("introuvable dans Kronn" if not same else f"porté par {len(same)} workflows"))
        elif isinstance(same[0].get("variables"), list) and set(b["vars"]) - have:
            problems.append(f"bouton « {b['label']} » : « {b['wf']} » ne déclare pas {', '.join(sorted(set(b['vars']) - have))}")
        else:
            ids[b["id"]] = same[0]["id"]
            say(f"✓ bouton libre « {b['label']} » ({b['fiche']}) sur « {b['wf']} » ({same[0]['id'][:8]})")
    if libres:
        cfg["boutons_wf"] = ids
    for m in problems:
        say(f"✗ branchement {m}")
    return problems


BOUTONS = {"impl": "🛠 Implémenter (fiche d'un ticket)", "mep": "🚀 Mettre en prod (fiche d'un ticket)",
           "review": "🔎 Faire relire (fiche d'une PR)", "fix": "🛠 Corriger (fiche d'une PR)",
           "estimate": "📏 Réestimer (fiche d'un ticket)", "env": "🌿 Générer l'env de branche (fiche d'une PR)"}
ROLES_VAR = {"ticket": "la clé du ticket", "pr": "le numéro de la PR", "repo": "le dépôt (owner/nom)", "notes": "tes consignes",
             "points": "les Story Points", "reason": "la raison", "action": "l'action (poser ou reposer le label)"}


def skin(ask, team_id, layout_file, old, defaults):
    """Thème de la page (ui.skin) : celui de l'installation, sinon de l'équipe (defaults.json du pack), sinon celui que
    propose le plan choisi (skin), sinon Darkmode ; demandé seulement s'il y a plusieurs thèmes."""
    themes = assemble.themes({"team": team_id})
    try:
        proposed = (jload(os.path.join(ROOT, layout_file)) or {}).get("skin")
    except (OSError, ValueError):
        proposed = None
    dflt = next((t for t in ((old.get("ui") or {}).get("skin"), (defaults.get("ui") or {}).get("skin"), proposed) if t in themes), "darkmode")
    if len(themes) < 2:
        return dflt
    return ask.choice("skin", "Thème de la page (chacun peut en changer avec le bouton 🎨)",
                      [(t, n + (" (celui du plan)" if t == proposed else "")) for t, n in themes.items()], dflt)


def own_buttons(ask, k, old, bureau, team_id):
    """Tes workflows sur les boutons des fiches (lot 6 des habillages) : pour chaque bouton que ni le pack ni ta config ne
    branchent, le workflow de ton Kronn choisi et, s'il les déclare, ses variables. Écrit par nom (branchements) : la
    config reste valable si le workflow est recréé ; l'installateur et la mise à jour retrouvent son id (branch)."""
    out = dict(old.get("branchements") or {})
    try:
        have = assemble.branchements({**old, "team": team_id})
    except ValueError as e:
        say(f"✗ branchements : {e}")
        return out
    wfs = [w for w in k.get("/workflows") or [] if w.get("id") not in bureau and w.get("name") not in bureau and w.get("enabled", True)]
    todo = [b for b in BOUTONS if b not in have]
    if not wfs or not todo or not ask.yes("boutons_perso", "Brancher tes propres workflows Kronn sur les boutons des fiches "
                                          "(sinon : ceux du Bureau, ou pas de bouton) ?", False):
        return out
    names = [w["name"] for w in wfs]
    for b in todo:
        pick = ask.choice(f"bouton_{b}", f"« {BOUTONS[b]} » : quel workflow ?",
                          [("", "Aucun : celui du Bureau, ou pas de bouton")] + [(n, n) for n in dict.fromkeys(names)], "")
        if not pick:
            continue
        if names.count(pick) > 1:
            say(f"  ✗ « {pick} » : {names.count(pick)} workflows portent ce nom ; renomme l'un d'eux dans Kronn, puis relance")
            continue
        w = next(x for x in wfs if x["name"] == pick)
        try:
            full = k.get(f"/workflows/{w['id']}") or {}
        except InstallError:  # détail illisible : ses variables se tapent à la main
            full = {}
        declared = full.get("variables") if isinstance(full.get("variables"), list) else (full.get("definition") or {}).get("variables")
        have_vars = [x.get("name") for x in declared or [] if isinstance(x, dict) and x.get("name")]
        vars_ = {}
        for role, dflt in assemble.LAUNCH_VARS[b].items():
            opt = role in assemble.LAUNCH_OPTIONAL.get(b, ())
            if have_vars:
                v = ask.choice(f"bouton_{b}_{role}", f"  Sa variable qui reçoit {ROLES_VAR.get(role, role)}",
                               [(n, n) for n in have_vars] + [("", "Aucune : il ne la prend pas")],
                               dflt if dflt in have_vars else "" if opt else have_vars[0])
            else:
                v = ask.text(f"bouton_{b}_{role}", f"  Nom de sa variable qui reçoit {ROLES_VAR.get(role, role)} (- : aucune)", dflt)
                v = "" if v == "-" else v
            if v != dflt or opt and v:
                vars_[role] = v or None
        out[b] = {"wf": pick, **({"vars": vars_} if vars_ else {})}
        say(f"  ✓ {BOUTONS[b]} → « {pick} »")
    return out


def models(ask, cfg, old):
    """Modèles à créer ou garder : ceux déjà dans la config (models), plus ceux que tu acceptes ; le sous-workflow de
    revue suit la revue à la demande ou le cron. Renvoie les clés de TEMPLATES à installer."""
    have = {key for key, v in (old.get("models") or {}).items() if v}
    keep = set(have)
    for key, q, dflt in MODELS:
        if key in have or templates.skipped(key, cfg) or (cfg.get("launch") or {}).get(MODEL_LAUNCH.get(key, "")):
            continue
        if dflt is None:  # oui par défaut quand l'équipe le règle (env, deploy, fastly, traductions dans settings.json du pack)
            dflt = bool(assemble.merged(cfg).get({"fastly_purge": "fastly"}.get(key, key)))
        if ask.yes(f"model_{key}", q + " ?", dflt):
            keep.add(key)
    return with_posts(keep)


def with_posts(keep):
    """Les modèles choisis (clés de TEMPLATES) et ce qu'ils lancent : le sous-workflow de revue, les postes de chaque
    chaîne. Partagé avec tools/upgrade.py, qui complète ce qui est déjà installé."""
    keep = set(keep)
    if keep & {"review_one", "review_cron"}:
        keep.add("review_child")
    if "ticket" in keep:  # la salle de rédaction (2e étage) : un sous-workflow par poste, puis un par ticket
        keep |= {f"ticket_{p}" for p in templates.TICKET_POSTES} | {"ticket_un"}
    if "support" in keep:  # l'investigation Support : un sous-workflow par poste (tri, logs, cause, réponse, relecture)
        keep |= {f"support_{p}" for p in templates.SUPPORT_POSTES}
    if "impl" in keep:  # la chaîne : son lanceur, son parent, le poste des contrôles et chaque poste (sous-workflows) ;
        # le rejeu d'un ticket livré (sa variante sans gate, impl_rejeu, et son lanceur) vient avec
        keep |= {k for k in templates.TEMPLATES if k.startswith("impl_")} | {"rejeu"}
    if "review_child" in keep or "impl" in keep:  # la revue d'une PR (aussi celle de la chaîne) : un sous-workflow par poste
        keep |= {f"review_{p}" for p in templates.REVIEW_POSTES}
    return keep


def ask_repos(ask, key, prompt, default):
    """Liste de dépôts « owner/repo » (virgules, espaces ; « - » = aucun), redemandée tant qu'un nom est invalide."""
    while True:
        raw = ask.text(key, prompt, default)
        repos = [x for x in (raw if isinstance(raw, list) else re.split(r"[\s,;]+", str(raw or "").strip())) if x and x != "-"]
        bad = [x for x in repos if not re.fullmatch(r"[\w.-]+/[\w.-]+", x)]
        if not bad:
            return repos
        if ask.answers is not None:
            raise InstallError("dépôt invalide (owner/repo attendu) : " + ", ".join(bad))
        say("  dépôt invalide (owner/repo attendu) : " + ", ".join(bad))


def gh_workflows(repo):
    """Fichiers des workflows GitHub Actions du dépôt (pour aider à répondre), ou [] si gh ne répond pas."""
    try:
        r = subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows", "--jq", ".workflows[].path"],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return []
    return list(dict.fromkeys(os.path.basename(x) for x in r.stdout.split())) if r.returncode == 0 else []


def ai_agent(ask, k):
    agents = [a for a in k.get("/agents") if a.get("installed") and a.get("enabled")]
    opts = [(a["agent_type"], a["name"]) for a in agents] + [("", "Aucun (bouton « Lui poser une question » masqué)")]
    return ask.choice("ai_agent", "Agent IA pour « interroger un agent » (quelques centimes par question)", opts,
                      agents[0]["agent_type"] if agents else "")


def boss_pages(ask, k, previous, page_id):
    """Pages Kronn montrées en miniatures sur l'écran du bureau du boss (clé boss_pages), dans l'ordre donné :
    ids séparés par des virgules ou des espaces, un début d'id suffit s'il est unique ; « - » = aucune."""
    pages = {p["id"]: p.get("title") or p["id"][:8] for p in k.get("/pages") if p.get("id") and p["id"] != page_id}
    if not pages:
        return []
    if ask.answers is None:
        say("\nTes pages Kronn :")
        for i, t in pages.items():
            say(f"  {i}  {t}")
    while True:
        raw = ask.text("boss_pages", "Pages à montrer sur l'écran mural (ids, Entrée pour garder, « - » pour aucune)",
                       ",".join(previous or []) or "-")
        toks = raw if isinstance(raw, list) else re.split(r"[\s,;]+", str(raw or "").strip())
        toks = [t for t in toks if t and t != "-"]
        ids, bad = [], []
        for t in toks:
            hit = [i for i in pages if i == t] or [i for i in pages if i.startswith(t)]
            (ids.append(hit[0]) if len(hit) == 1 else bad.append(t))
        if not bad:
            return list(dict.fromkeys(ids))
        msg = "page inconnue ou début d'id ambigu : " + ", ".join(bad)
        if ask.answers is not None:
            raise InstallError(msg)
        say(f"  {msg}")


MAIL_COLORS = ("#1f3f8f", "#2e7d4f", "#8a3a8f", "#b0592c")  # boîte aux lettres de chaque compte, dans l'ordre


def mac_notify(ask, previous):
    """Notification du Mac quand une validation ou une question t'attend (gates_snapshot.py, clé notify_mac) : demandé
    seulement là où osascript existe ; ailleurs, le réglage d'avant est gardé tel quel (None : pas de clé)."""
    if not shutil.which("osascript"):
        return previous
    return ask.yes("notify_mac", "Te prévenir par une notification du Mac quand une validation ou une question t'attend ?", previous is not False)


def app_url():
    """Adresse de l'appli Bureau de poche : GitHub Pages du dépôt d'origine (poche/, publiée par .github/workflows/poche.yml)."""
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        url = ""
    m = re.search(r"github\.com[:/]([\w.-]+)/([\w.-]+?)(?:\.git)?$", url)
    return f"https://{m.group(1).lower()}.github.io/{m.group(2)}/poche/" if m else ""


def poche(ask, previous):
    """Bureau de poche (workflows/poche.py) : le Bureau sur le téléphone par ntfy. Oui : sujet et secret tirés au sort
    une fois puis gardés (le lien d'appairage du téléphone reste bon) ; non : None, la clé disparaît de la config."""
    previous = previous if isinstance(previous, dict) else {}
    if not ask.yes("poche", "Recevoir le Bureau sur ton téléphone (Bureau de poche : notifications et appli, par ntfy) ?",
                   bool(previous.get("topic"))):
        return None
    out = {"ntfy": previous.get("ntfy") or "https://ntfy.sh", "topic": previous.get("topic") or "bureau-" + secrets.token_urlsafe(18),
           "secret": previous.get("secret") or secrets.token_urlsafe(32), "app": previous.get("app") or app_url()}
    if "delay" in previous:
        out["delay"] = previous["delay"]
    return out


def poche_link(p):
    """Le lien d'appairage : l'appli lit sujet et secret dans l'ancre, jamais envoyée au serveur, puis les garde."""
    if not (p and p.get("app")):
        return ""
    other = p.get("ntfy") and p["ntfy"] != "https://ntfy.sh"
    return f"{p['app']}#t={p['topic']}&k={p['secret']}" + (f"&n={p['ntfy']}" if other else "")


def mac_mail_accounts():
    """Comptes de l'appli Mail du Mac (osascript), [] sans Mail ni osascript."""
    if not shutil.which("osascript"):
        return []
    try:
        r = subprocess.run(["osascript", "-e", 'tell application "Mail" to get name of every account'], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [x.strip() for x in r.stdout.strip().split(",") if x.strip()] if r.returncode == 0 else []


def keychain_set(service, user, password):
    """Mot de passe d'un compte IMAP dans le trousseau macOS (jamais dans la config) ; -U : remplace l'ancien."""
    r = subprocess.run(["security", "add-generic-password", "-U", "-s", service, "-a", user, "-w", password], capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise InstallError("trousseau : " + (r.stderr.strip() or "security a échoué"))


def imap_check(host, user, password):
    """Connexion IMAP d'essai (lecture seule) : None si elle passe, sinon l'erreur (l'installation continue)."""
    try:
        c = imaplib.IMAP4_SSL(host, 993, timeout=20, ssl_context=ssl.create_default_context())  # certificat vérifié
        c.login(user, password)
        c.select("INBOX", readonly=True)
        c.logout()
        return None
    except Exception as e:
        return str(e)[:160]


def slug(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "compte"


def mail(ask, previous, team_defaults=None):
    """Courrier (#30) : comptes à lire (clé mail.accounts) ; les règles, elles, sont proposées ensuite par le facteur.
    Comptes de l'appli Mail du Mac, puis comptes IMAP (mot de passe dans le trousseau). À la relance, règles gardées."""
    previous = previous or {}
    if not ask.yes("mail", "Afficher ton courrier dans Le Bureau (appli Mail du Mac, Gmail ou autre par IMAP) ?", bool(previous.get("accounts"))):
        return {}
    old = {a.get("account") or a.get("user"): a for a in previous.get("accounts") or []}
    accounts = []
    for name in mac_mail_accounts():
        if ask.yes(f"mail_mac_{slug(name)}", f"Lire le compte « {name} » de l'appli Mail ?", name in old or not previous.get("accounts")):
            o = old.get(name) or {}
            label = ask.text(f"mail_mac_{slug(name)}_label", "  Son nom dans la page", o.get("label") or name)
            accounts.append({"id": o.get("id") or slug(label), "label": label, "provider": "mac-mail", "account": name})
    for a in previous.get("accounts") or []:  # comptes IMAP d'avant : gardés (le mot de passe est déjà au trousseau)
        if a.get("provider") == "imap" and ask.yes(f"mail_keep_{a['id']}", f"Garder le compte IMAP « {a.get('label')} » ({a.get('user')}) ?", True):
            accounts.append({k_: v for k_, v in a.items() if k_ != "color"})
    n = 0
    while ask.yes(f"mail_imap_{n}", "Ajouter un compte IMAP (Gmail : mot de passe d'application, myaccount.google.com/apppasswords) ?", False):
        user = ask.text(f"mail_imap_{n}_user", "  Adresse")
        gmail = str(user).endswith(("@gmail.com", "@googlemail.com"))
        host = ask.text(f"mail_imap_{n}_host", "  Serveur IMAP", "imap.gmail.com" if gmail else None)
        label = ask.text(f"mail_imap_{n}_label", "  Son nom dans la page", "Perso")
        acc = {"id": slug(label), "label": label, "provider": "imap", "host": host, "user": user, "secret": "keychain:pixel-bureau-" + slug(label)}
        password = (ask.answers or {}).get(f"mail_imap_{n}_password") if ask.answers is not None else getpass.getpass("  Mot de passe (d'application) : ")
        keychain_set(acc["secret"].split(":", 1)[1], user, password or "")
        err = imap_check(host, user, password or "")
        say("  ✓ connexion IMAP réussie" if not err else f"  (!) connexion IMAP refusée : {err} (compte gardé, à corriger)")
        if "gmail" in str(host) and ask.yes(f"mail_imap_{n}_primary", "  Gmail : seulement l'onglet Principal ?", True):
            acc["only"] = "category:primary"
        accounts.append(acc)
        n += 1
    for i, a in enumerate(accounts):
        a["color"] = (old.get(a.get("account") or a.get("user")) or {}).get("color") or MAIL_COLORS[i % len(MAIL_COLORS)]
    if not accounts:
        return {}
    # porteurs proposés par le pack d'équipe (defaults.json, mail.messengers), si l'installation n'en a pas encore
    pack = ((team_defaults or {}).get("mail") or {}).get("messengers") or []
    return {**{k_: v for k_, v in previous.items() if k_ != "accounts"}, "accounts": accounts,
            **({"messengers": pack} if pack and not previous.get("messengers") else {})}


def _words(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z0-9]+", s) if len(w) > 2}


def persona_guess(persona, wfs):
    """Workflow le plus proche d'un personnage du pack : son nom ou son métier dans le nom du workflow ; None sinon."""
    want = _words(persona.get("role")) | _words(persona.get("name"))
    best = max(wfs, key=lambda w: len(want & _words(w.get("name"))), default=None)
    return best if best and want & _words(best.get("name")) else None


def pack_agents(ask, wfs, personas, previous):
    """Rattache chaque personnage du pack (settings.json, #32) à un workflow du Kronn de l'installation : celui d'avant
    s'il y est, sinon le plus proche par son nom, sinon aucun (le personnage n'apparaît pas). Renvoie (rattachements
    {key, wf} pour la config, workflows restés libres)."""
    prev = {a.get("key"): a for a in previous or [] if a.get("key")}
    full = {w["id"][:8]: w for w in wfs}
    out, used = [], set()
    if ask.answers is None and personas:
        say("\nLes agents de ton équipe : à quel workflow de ton Kronn rattacher chacun ?")
    for pa in personas:
        old = [x for x in (prev.get(pa["key"]) or {}).get("wf") or [] if x in full]
        free = [w for w in wfs if w["id"][:8] not in used]
        guess = persona_guess(pa, free)
        opts = ([("keep", "Garder : " + ", ".join(full[x]["name"] for x in old))] if old else []) \
            + [(w["id"][:8], w["name"]) for w in free] + [("", "Aucun : pas cet agent ici")]
        pick = ask.choice(f"agent_{pa['key']}", f"{pa.get('name')} ({pa.get('role') or 'agent'})", opts,
                          "keep" if old else guess["id"][:8] if guess else "")
        wf = old if pick == "keep" else [pick] if pick else []
        if wf:
            out.append({"key": pa["key"], "wf": wf})
            used |= set(wf)
    return out, [w for w in wfs if w["id"][:8] not in used]


def my_agents(ask, k, previous, bureau, personas=None):
    """bureau : ids et noms des workflows du Bureau (config, réutilisés, modèles) : jamais des agents.
    personas : personnages d'agents, le casting par défaut sous celui du pack (assemble.team_agents, #32), rattachés
    d'abord ; les workflows restés libres deviennent des agents neufs."""
    wfs = [w for w in k.get("/workflows") if w.get("id") not in bureau and w.get("name") not in bureau and w.get("enabled", True)]
    if not wfs:
        return [], None
    bound = []
    if personas:
        # un personnage qui incarne un modèle du Bureau (model : Jim au rebase, Pam au ticket…) s'y rattache tout seul
        # (assemble.merged) : il n'est demandé que s'il était déjà rattaché à un de tes workflows
        was = {a.get("key") for a in previous or [] if a.get("wf")}
        bound, wfs = pack_agents(ask, wfs, [p for p in personas if not p.get("model") or p["key"] in was], previous)
        taken = {a["key"] for a in personas}
        previous = [a for a in previous or [] if a.get("key") not in taken]
        if not wfs:
            return bound, None
    office = [o for o in OFFICE if o[0] not in {a["key"] for a in personas or []}]
    mode = ask.choice("agents", "Tes " + ("autres " if bound else "") + "agents : un personnage de The Office pour chacun de tes workflows",
                      [("auto", f"Oui, attribuer automatiquement ({min(len(wfs), len(office))} personnages)"),
                       ("keep", "Garder ceux de ma config actuelle"), ("none", "Non, des intérimaires suffisent")],
                      "keep" if previous else "auto")
    if mode == "keep":
        return bound + (previous or []), None
    if mode == "none":
        return bound, None
    def last(w):  # les plus actifs d'abord : date du dernier run
        lr = w.get("last_run")
        return str((lr or {}).get("started_at") or (lr or {}).get("finished_at") or "") if isinstance(lr, dict) else str(lr or "")
    picked = sorted(wfs, key=last, reverse=True)[:len(office)]
    agents = [{"key": office[i][0], "name": office[i][1], "role": re.sub(r"\s+", " ", w["name"])[:40], "wf": [w["id"][:8]]}
              for i, w in enumerate(picked)]  # leur place : celle que le plan leur donne
    for a in agents:
        say(f"  {a['name']:9} → {a['role']}")
    mep = ask.choice("mep_workflow", "Un de ces workflows pilote-t-il les mises en prod (scène MEP sur le plan) ?",
                     [("", "Non")] + [(w["id"][:8], w["name"]) for w in picked], "")
    return bound + agents, mep or None


def rhythm_of(old, defaults, team_settings):
    """Clé rhythm de la config : celle des valeurs proposées sans réglages d'équipe dans le pack ; avec eux (#32), ce que
    le pack ne dit pas (valeurs proposées) et les valeurs de l'ancienne config qui diffèrent du pack (une surcharge de
    l'installation) ; rien si le pack dit tout."""
    pack = team_settings.get("rhythm")
    if pack is None:
        return {"rhythm": defaults["rhythm"]}
    mine = {**{k_: v for k_, v in defaults["rhythm"].items() if k_ not in pack},
            **{k_: v for k_, v in (old.get("rhythm") or {}).items() if pack.get(k_) != v}}
    return {"rhythm": mine} if mine else {}


def reuse(ask, k, ids, tpls, with_ask, page_id):
    """Workflows et Quick Prompt existants à réutiliser au lieu d'en créer : homonymes laissés par une installation
    dont la config est perdue, ou les siens donnés par id. Seuls les éléments sans id dans la config sont proposés.
    Un homonyme qui sert la page d'une AUTRE installation encore présente (même Kronn) n'est jamais repris d'office.
    ids : {clé du modèle: id} (config actuelle). Renvoie (ids complétés, ids à garder tels quels)."""
    missing = [key for key in tpls if not ids.get(key) and (key not in ASKS or with_ask)]
    if not missing:
        return ids, set()
    existing = {"workflow": k.get("/workflows"), "quick_prompt": k.get("/quick-prompts")}
    kind_of = {key: templates.TEMPLATES[key][0] for key in tpls}
    same = {key: [x for x in existing[kind_of[key]] if x.get("name") == tpls[key]["definition"]["name"]] for key in missing}
    pages = {p["id"]: p.get("title") or p["id"][:8] for p in k.get("/pages")}

    def serves(wid):  # page encore présente servie par ce workflow (son id apparaît dans ses étapes ou ses scripts)
        text = json.dumps(k.get(f"/workflows/{wid}"))
        return next((t for pid, t in pages.items() if pid != page_id and pid in text), None)
    taken = {x["id"]: serves(x["id"]) for key in missing if kind_of[key] == "workflow" for x in same[key]}
    other = next((t for t in taken.values() if t), None)
    for x in (x for key in missing if kind_of[key] == "quick_prompt" for x in same[key]):
        taken[x["id"]] = other  # un QP ne dit pas sa page : il suit les workflows homonymes
    free = {key: [x for x in same[key] if not taken[x["id"]]] for key in missing}
    n = sum(1 for key in missing if free[key])
    if other:
        say(f"(i) Un autre Bureau est installé dans ce Kronn (page « {other} ») : ses workflows ne sont pas repris d'office.")
    mode = ask.choice("reuse", "Workflows et Quick Prompt du Bureau : en créer, ou réutiliser ceux qui existent déjà ?",
                      [("auto", f"Réutiliser les homonymes orphelins ({n}) et les mettre à jour, créer le reste"),
                       ("ask", "Choisir élément par élément (je peux donner l'id d'un des miens)"),
                       ("new", "Tout créer")], "auto" if n else "new")
    ids, own = dict(ids), set()
    for key in missing:
        if mode == "auto" and free[key]:
            ids[key] = free[key][0]["id"]
        if mode != "ask":
            continue
        label = tpls[key]["definition"]["name"]
        pick = ask.choice(f"reuse_{key}", f"« {label} »",
                          [("new", "Le créer")]
                          + [(x["id"], f"Réutiliser {x['id'][:8]} et le mettre à jour"
                              + (f" (ATTENTION : sert la page « {taken[x['id']]} »)" if taken[x["id"]] else "")) for x in same[key]]
                          + [("id", "Donner l'id d'un workflow ou Quick Prompt existant")], "new")
        if pick == "new":
            continue
        if pick == "id":
            pick = ask.text(f"reuse_{key}_id", "Son id (complet)")
            if not any(x.get("id") == pick for x in existing[kind_of[key]]):
                raise InstallError(f"{key} : aucun {'workflow' if kind_of[key] == 'workflow' else 'Quick Prompt'} d'id {pick} dans Kronn")
            if ask.choice(f"reuse_{key}_mode", "Ce workflow, on en fait quoi ?",
                          [("update", "Le remplacer par le modèle du Bureau (étapes, scripts, déclencheur)"),
                           ("own", "Le garder tel quel : je le branche moi-même (il doit publier ce qu'attend la page)")],
                          "update") == "own":
                own.add(pick)
        ids[key] = pick
    for key in missing:
        if ids.get(key):
            say(f"  {key:9} → {ids[key][:8]}" + (" (gardé tel quel)" if ids[key] in own else " (réutilisé, mis à jour)"))
    return ids, own


def avatar(ask, key, person, dry):
    """person : la fiche de la personne (roster du profil, ou config locale pour quelqu'un d'ajouté), modifiée sur place."""
    a = ask.choice("avatar", "Ton avatar",
                   [("editor", "Je le personnaliserai dans la page (éditeur intégré, bouton ✎)"),
                    ("lpc", f"J'ai fait un sprite sur le générateur LPC ({LPC_GENERATOR})"),
                    ("default", "Celui par défaut")], "editor")
    if a == "lpc":
        say(f"  Sur {LPC_GENERATOR} : compose ton personnage, puis « Export to PNG » (planche de 832 px de large).")
        png = os.path.expanduser(ask.text("avatar_png", "Chemin du PNG exporté"))
        if not os.path.isfile(png):
            raise InstallError(f"fichier introuvable : {png}")
        folder = f"{key}_lpc"
        if not dry:
            dest = os.path.join(ROOT, "sprites", "custom", folder)
            os.makedirs(dest, exist_ok=True)
            shutil.copy(png, os.path.join(dest, os.path.basename(png)))
            person["sprite"] = folder
            py = os.path.join(ROOT, ".venv", "bin", "python")
            r = subprocess.run([py if os.path.exists(py) else sys.executable, os.path.join(ROOT, "sprites", "build_sprites.py")],
                               capture_output=True, text=True)
            say("✓ sprite ajouté" if r.returncode == 0 else
                "(!) sprite copié, mais build_sprites.py a échoué (Pillow : python3 -m venv .venv && .venv/bin/pip install pillow) : "
                + r.stderr.strip()[-200:])
    music = ask.text("music", "Lien Suno de ta musique (facultatif, Entrée pour passer)", "")
    return music or None


# ---------- création dans Kronn ----------
def upsert_page(k, cfg, title, dry):
    if cfg.get("page_id"):
        try:
            page = k.get(f"/pages/{cfg['page_id']}")
            say(f"✓ page existante {cfg['page_id'][:8]}")
            have = {d.get("name") for d in page.get("datasets") or []}
            for n in DATASETS:  # datasets ajoutés depuis l'installation (ex. layout)
                if n not in have and not dry:
                    k.call("POST", f"/pages/{cfg['page_id']}/datasets", DATASET(n))
                    say(f"✓ dataset {n} ajouté")
            return cfg["page_id"]
        except InstallError:
            say("(i) la page de la config n'existe plus : nouvelle page")
    if dry:
        return "00000000-0000-0000-0000-000000000000"
    try:
        p = k.call("POST", "/pages", {"title": title, "html": "<!doctype html><p>Installation du Bureau en cours…</p>",
                                      "datasets": [DATASET(n) for n in DATASETS]})
    except InstallError as e:
        if "UNIQUE" in str(e) and "slug" in str(e):
            raise InstallError(f"une page « {title} » existe déjà dans ce Kronn : choisis un autre titre (--title \"…\")")
        raise
    say(f"✓ page créée {p['id'][:8]} ({len(DATASETS)} datasets)")
    return p["id"]


def side_html(key):
    """Une page à part (templates.SIDE_PAGES : page/<fichier>, autonome, ni assemblage ni donnée de démo)."""
    with open(os.path.join(ROOT, "page", templates.SIDE_PAGES[key][2]), encoding="utf-8") as f:
        return f.read()


def bilan_html():
    return side_html("bilan_page_id")


def upsert_side_page(k, cfg, key, dry):
    """Une page à part (« Chaîne · bilan », « Support · bilan », « Rédaction · bilan », « Retours · bilan », « Revue · bilan », « Rejeu · bilan ») : créée une fois (son id dans cfg[key]), ses datasets
    ajoutés s'ils manquent. Son HTML est publié avec la page du Bureau (install.py, publish.py page)."""
    title, datasets, _ = templates.SIDE_PAGES[key]
    pid = cfg.get(key)
    if pid:
        try:
            page = k.get(f"/pages/{pid}")
            have = {d.get("name") for d in page.get("datasets") or []}
            for n in datasets:
                if n not in have and not dry:
                    k.call("POST", f"/pages/{pid}/datasets", DATASET(n))
            return pid
        except InstallError:
            say(f"(i) la page « {title} » de la config n'existe plus : nouvelle page")
    if dry:
        return "00000000-0000-0000-0000-0000000000b" + str(list(templates.SIDE_PAGES).index(key) + 1)
    try:
        p = k.call("POST", "/pages", {"title": title, "html": side_html(key), "datasets": [DATASET(n) for n in datasets]})
    except InstallError as e:
        say(f"(!) page « {title} » non créée : {e}")
        return None
    say(f"✓ page « {title} » créée {p['id'][:8]} (à projeter depuis « Mes pages Kronn »)")
    return p["id"]


def side_pages(k, cfg, chosen, dry):
    """Les pages à part des modèles installés (chosen : clés de TEMPLATES), créées ou complétées, leur id rangé dans la
    config. Avant les workflows : le cron de chaque bilan publie dans sa page. Partagé avec tools/upgrade.py."""
    for model, key in (("impl_chain", "bilan_page_id"), ("support", "support_bilan_page_id"), ("ticket", "redaction_bilan_page_id"),
                       ("rejeu", "rejeu_bilan_page_id")):
        if model in chosen and not templates.skipped(model, cfg):
            bid = upsert_side_page(k, cfg, key, dry)
            if bid:
                cfg[key] = bid
    if "review_child" in chosen and not templates.skipped("review_child", cfg):  # la revue : la page « Revue · bilan »
        cfg.setdefault("revue_bilan_page_id", (cfg.get("review") or {}).get("page_id"))  # la page de récap déjà réglée, reprise
        bid = upsert_side_page(k, cfg, "revue_bilan_page_id", dry)
        if bid:
            cfg["revue_bilan_page_id"] = bid
            cfg.setdefault("review", {}).setdefault("page_id", bid)  # où la revue écrit ses lignes
    if not templates.skipped("fix", cfg):  # « corriger » (actions.fix_pr) : la page « Retours · bilan »
        bid = upsert_side_page(k, cfg, "retours_bilan_page_id", dry)
        if bid:
            cfg["retours_bilan_page_id"] = bid


def upsert_bilan_page(k, cfg, dry):
    """La page « Chaîne · bilan », quand la chaîne d'implémentation est installée."""
    return upsert_side_page(k, cfg, "bilan_page_id", dry)


def upsert_all(k, cfg, tpls, enabled, dry):
    """Crée ou met à jour chaque workflow et le QP. Deux passes : la config injectée dans les scripts contient tous les ids."""
    for pass_ in (1, 2):
        for key, tpl in tpls.items():
            kind, (sec, field), _ = templates.TEMPLATES[key]
            if (key in ASKS and not cfg.get("_ai_agent")) or templates.skipped(key, cfg):
                if sec == "actions" and key not in ("regles", "support_skip", "temps_ia_tri", "cve_repo", "ask_repo"):  # sans récap Temps passé IA : pas de tri
                    cfg.setdefault(sec, {})[field] = ""  # sans agent IA / sans Jira : pas de bouton
                else:  # sans planning Microsoft 365 : pas de cron des absences ; sans courrier : pas de règles ; sans console Support : pas de 🔕
                    (cfg.get(sec) or {}).pop(field, None)
                continue
            body = templates.render(tpl, cfg)
            if key in ASKS:
                body["agent"] = cfg["_ai_agent"]
            ident = (cfg.get(sec) or {}).get(field)
            if ident and ident in (cfg.get("own") or []):
                if pass_ == 2:
                    say(f"✓ {key:9} {ident[:8]} (gardé tel quel)")
                continue
            if dry:
                cfg.setdefault(sec, {})[field] = ident or f"dry-{key}"
                continue
            if kind == "workflow":
                # le cron des revues (#78) poste sur GitHub : créé désactivé, tu l'actives dans Kronn quand tu veux
                if key != "review_cron":
                    body["enabled"] = enabled if key in CRONS else True
                elif not ident:
                    body["enabled"] = False  # à sa création seulement : ensuite, ton choix dans Kronn est gardé
                if ident:
                    live = k.get(f"/workflows/{ident}")
                    ids = {s["name"]: s["id"] for s in live["steps"]}
                    for s in body["steps"]:
                        if s["name"] in ids:
                            s["id"] = ids[s["name"]]
                    k.call("PUT", f"/workflows/{ident}", body)
                else:
                    ident = k.call("POST", "/workflows", body)["id"]
            else:
                if ident:
                    k.call("PUT", f"/quick-prompts/{ident}", body)
                else:
                    ident = k.call("POST", "/quick-prompts", body)["id"]
            cfg.setdefault(sec, {})[field] = ident
            if pass_ == 2:
                say(f"✓ {key:9} {ident[:8]}" + ("" if kind != "workflow" or key not in CRONS or enabled else " (désactivé)"))


def rebind(ask, old, a):
    """--rattacher : agents (personnages du pack et autres) et pages de l'écran mural seulement, puis la config écrite
    et la page republiée. Le reste de l'installation ne bouge pas."""
    if not old.get("page_id") or not (old.get("kronn") or {}).get("api"):
        raise InstallError("pas encore installé : lance d'abord python3 tools/install.py")
    k = Kronn(old["kronn"]["api"])
    ids = {(old.get(sec) or {}).get(field) for _, (_, (sec, field), _) in templates.TEMPLATES.items()}
    bureau = {v for v in ids if v} | {t["definition"]["name"] for t in templates.load_templates().values()}
    agents, mep = my_agents(ask, k, old.get("agents"), bureau, assemble.team_agents(old))
    screens = boss_pages(ask, k, old.get("boss_pages"), old.get("page_id"))
    cfg = {**old, "agents": agents, "boss_pages": screens, **({"mep_workflow": mep} if mep else {})}
    say(f"\n  Agents : {len(agents)} · écran mural : {len(screens)} page(s)")
    if not ask.yes("confirm", "Écrire la config et republier la page ?"):
        say("Rien n'a été fait.")
        return 1
    if a.dry_run:
        say(json.dumps({"agents": agents, "boss_pages": screens}, ensure_ascii=False, indent=1)[:2500])
        return 0
    jdump(cfg, a.config)
    html = assemble.publishable(cfg)  # trop lourde : PageTooBig, Kronn la refuserait
    k.call("PUT", f"/pages/{cfg['page_id']}/html", {"html": html})
    say(f"✓ config écrite, page republiée ({len(html.encode()) // 1024} Ko)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=os.path.join(ROOT, "bureau.config.json"))
    ap.add_argument("--answers", help="fichier JSON de réponses (id de question -> réponse)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--disabled", action="store_true", help="crons créés désactivés")
    ap.add_argument("--title", help="titre de la page (défaut : team/defaults.json, ou celui du profil d'équipe)")
    ap.add_argument("--no-run", action="store_true", help="ne pas lancer le premier rafraîchissement")
    ap.add_argument("--rattacher", action="store_true",
                    help="refaire seulement le rattachement des agents à tes workflows et les pages de l'écran mural (#32)")
    a = ap.parse_args(argv)

    old = jload(a.config) if os.path.exists(a.config) else {}
    previous = old.get("_answers") or {}
    ask = Asker(jload(a.answers) if a.answers else None, previous)
    tpls = templates.load_templates()
    if a.rattacher:
        return rebind(ask, old, a)

    say("— Le Bureau : installation —")
    k, kronn = check_kronn(ask, assemble.defaults({}))
    for line in check_tools(old.get("chrome")):
        say(line)
    team_id = team(ask)
    defaults = assemble.defaults({"team": team_id})
    tdir = assemble.team_dir({"team": team_id})  # teams/<id> ou le pack
    roster_path = os.path.join(tdir, "roster.json") if tdir and os.path.exists(os.path.join(tdir, "roster.json")) else None
    roster_doc = jload(roster_path) if roster_path else {"people": []}
    people = [p for p in old.get("people") or [] if old.get("team") == team_id]  # personnes ajoutées à cette installation
    login = gh_login()
    owner, new_person = who(ask, roster_doc["people"] + people, login)
    if new_person:
        if login:
            new_person["github"] = login
        people = [p for p in people if p["key"] != new_person["key"]] + [new_person]
    layout_file = layout(ask, assemble.layout_path({"team": team_id}))
    ui = {**(defaults.get("ui") or {}), **(old.get("ui") or {}), "skin": skin(ask, team_id, layout_file, old, defaults)}
    project_id = project(ask, k)
    kronn["project_id"] = project_id
    j = jira(ask, k, project_id, defaults, tpls["team"])
    g = github(ask, defaults, login)
    gcfg = github_config(ask, k, project_id, ((old.get("github") or {}).get("config_id")))
    if gcfg:
        g["config_id"] = gcfg
    if login:
        g["login"] = login  # login du boss : « PR qui attendent ta review » dans la page
    ms = dict(old.get("microsoft") or {})
    if ((assemble.pack_settings({"team": team_id}).get("microsoft") or {}).get("planning") or ms.get("planning")):
        ms["config_id"] = microsoft_config(ask, k, ms.get("config_id"))
        if not ms["config_id"]:
            ms.pop("config_id")
    ai = ai_agent(ask, k)
    tpl_ids = {key: (old.get(sec) or {}).get(field) for key, (_, (sec, field), _) in templates.TEMPLATES.items()}
    tpl_ids, own = reuse(ask, k, tpl_ids, tpls, bool(ai), old.get("page_id"))
    own |= set(old.get("own") or []) & set(tpl_ids.values())
    bureau = {v for v in tpl_ids.values() if v} | {t["definition"]["name"] for t in tpls.values()}
    team_settings = assemble.pack_settings({"team": team_id})  # réglages d'équipe du pack (#32)
    agents, mep = my_agents(ask, k, old.get("agents"), bureau, assemble.team_agents({"team": team_id}))  # casting par défaut et pack
    branches = own_buttons(ask, k, old, bureau, team_id)  # tes workflows sur les boutons des fiches, par leur nom
    screens = boss_pages(ask, k, old.get("boss_pages"), old.get("page_id"))
    courrier = mail(ask, old.get("mail"), defaults)
    notify = mac_notify(ask, old.get("notify_mac"))
    pocket = poche(ask, old.get("poche"))
    me =next(p for p in roster_doc["people"] + people if p["key"] == owner)
    sprite_before = me.get("sprite")
    music = avatar(ask, owner, me, a.dry_run)

    cfg = {"_doc": "Propre à cette installation, jamais partagé. Créé par tools/install.py (relançable).",
           "owner": owner, "team": team_id, "people": people, "layout": layout_file, "kronn": kronn, "page_id": old.get("page_id"), "workflows": {}, "actions": {},
           "own": sorted(own), "jira": j, "github": g, **rhythm_of(old, defaults, team_settings),
           **({"branchements": branches} if branches else {}), "mep_workflow": mep, "agents": agents, "boss_pages": screens, **({"mail": courrier} if courrier else {}), **({"notify_mac": notify} if notify is not None else {}), **({"poche": pocket} if pocket else {}), "ui": ui, "music": old.get("music") or {},
           **({"microsoft": ms} if ms else {}), "_ai_agent": ai, **({"protect": True} if old.get("protect") else {})}
    # réglages posés à la main dans la config (gitfut, wiki_posters, chrome…) : gardés tels quels à la relance
    # (sauf rhythm quand le pack le porte : seule la surcharge calculée par rhythm_of reste, #32)
    cfg = {**{k_: v for k_, v in old.items() if not k_.startswith("_") and k_ not in cfg and k_ not in ("mail", "poche")
              and not (k_ == "rhythm" and "rhythm" in team_settings)}, **cfg}
    for key, (_, (sec, field), _) in templates.TEMPLATES.items():
        if tpl_ids.get(key):
            cfg[sec][field] = tpl_ids[key]
    say("\n— Récapitulatif —")
    say(f"  Équipe : {(assemble.team_meta(cfg).get('name') or team_id) if team_id else 'nouvelle'} · boss : {me['name']}"
        + (" (ajouté à cette installation)" if me in people else ""))
    say(f"  Plan {layout_file} · projet Kronn {project_id[:8]} · agent IA : {ai or 'aucun'}")
    say(f"  Jira : {j['project'] + ' (board ' + str(j['board']) + ')' if j else 'non connecté : sprint, tickets, kanban masqués'}")
    say(f"  GitHub : {g['repo'] or 'aucun dépôt suivi'}" + ("" if login else " (gh non connecté : PR et MEP vides)"))
    say(f"  Écran mural : {len(screens)} page(s) Kronn")
    if ms or "microsoft" in assemble.pack_settings({"team": team_id}):
        say("  Calendrier de l'équipe : " + ("oui" if ms.get("config_id") else "non (pas de connexion Microsoft 365)"))
    if notify is not None:
        say("  Notification du Mac quand une décision t'attend : " + ("oui" if notify else "non"))
    if pocket:
        say("  Bureau de poche : oui. Sur ton téléphone, installe l'appli ntfy, abonne-toi au sujet " + pocket["topic"]
            + (", puis ouvre ce lien et ajoute la page à l'écran d'accueil :\n    " + poche_link(pocket) if pocket.get("app") else ""))
    say("  Courrier : " + (", ".join(f"{a['label']} ({'appli Mail' if a['provider'] == 'mac-mail' else 'IMAP'})" for a in courrier["accounts"]) if courrier else "non"))
    say(f"  Agents : {len(agents)} personnage(s) · page : {'existante' if cfg['page_id'] else 'à créer'} · crons : "
        + ("désactivés" if a.disabled else "actifs"))
    if not ask.yes("confirm", "Créer ou mettre à jour tout ça dans Kronn ?"):
        say("Rien n'a été fait.")
        return 1

    title = a.title or defaults["page_title"]
    cfg["page_id"] = upsert_page(k, cfg, title, a.dry_run)
    branch(k, cfg)  # tes workflows branchés par nom (pack, config) : launch, avant de proposer les modèles qu'ils remplacent
    chosen = models(ask, cfg, old)  # modèles d'agents (#78) : seulement ceux acceptés
    side_pages(k, cfg, chosen, a.dry_run)  # pages à part, avant les workflows : le cron de chaque bilan publie dans sa page
    if not a.dry_run:  # skills du Bureau (revue et chaîne), avant les workflows qui les chargent : ids dans skills.<clé>
        templates.sync_skills(k.call, cfg, say=lambda m: say("  " + m))
    upsert_all(k, cfg, {key: t for key, t in tpls.items() if templates.TEMPLATES[key][1][0] != "models" or key in chosen},
               not a.disabled, a.dry_run)
    # réponses gardées pour la relance, jamais un mot de passe (comptes IMAP : il est au trousseau)
    cfg["_answers"] = {**{k_: v for k_, v in {**previous, **(ask.answers or {})}.items() if not k_.endswith("_password")}, "owner": owner, "project_id": project_id,
                       "jira_config": j.get("config_id", ""), "ai_agent": ai}
    cfg.pop("_ai_agent")
    if a.dry_run:
        say("\n(dry-run) Config qui serait écrite :")
        say(json.dumps({k_: v for k_, v in cfg.items() if not k_.startswith("_")}, ensure_ascii=False, indent=1)[:2500])
        return 0
    pack_changed = []
    if roster_path and me not in people and me.get("sprite") != sprite_before:
        jdump(roster_doc, roster_path)  # sprite LPC d'une personne de l'équipe : pour toute l'équipe
        pack_changed.append("roster.json")
    if music:
        sid = re.search(r"song/([0-9a-f-]{36})", music)
        song = {"title": "Sa musique", "url": music, **({"suno_id": sid.group(1)} if sid else {})}
        mp = os.path.join(tdir, "music", "music.json") if tdir and me not in people else None
        if mp:  # morceau d'une personne de l'équipe : partagé avec l'équipe
            os.makedirs(os.path.dirname(mp), exist_ok=True)
            m = jload(mp) if os.path.exists(mp) else {}
            m[owner] = song
            jdump(m, mp)
            pack_changed.append("music/music.json")
        else:
            cfg["music"][owner] = song
    jdump(cfg, a.config)
    say(f"✓ config écrite : {os.path.relpath(a.config, ROOT)}")
    html = assemble.publishable(cfg)  # trop lourde : PageTooBig, Kronn la refuserait
    k.call("PUT", f"/pages/{cfg['page_id']}/html", {"html": html})
    say(f"✓ page publiée ({len(html.encode()) // 1024} Ko)")
    for key, (title, _, _f) in templates.SIDE_PAGES.items():
        if cfg.get(key):
            k.call("PUT", f"/pages/{cfg[key]}/html", {"html": side_html(key)})
            say(f"✓ page « {title} » publiée")
    if not a.no_run and not a.disabled:
        for key in CRONS:
            wid = cfg["workflows"].get(key)
            if wid:
                try:
                    k.call("POST", "/mcp/workflow-trigger", {"workflow_id": wid})
                except InstallError as e:
                    say(f"(!) premier run de {key} : {e}")
        say("✓ premier rafraîchissement lancé (les données arrivent en 1 à 2 minutes)")
    if pack_changed:  # le pack est partagé : ces changements vont à l'équipe par une PR, pas restés dans la copie
        say(f"(i) Pack d'équipe modifié ({', '.join(pack_changed)}) : propose-le en PR dans le pack (branche, commit signé).")
    say(f"\nLe Bureau est prêt : {kronn['ui'].rstrip('/')}/#page/{cfg['page_id']}")
    for line in unchecked(cfg):
        say(line)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (InstallError, assemble.PageTooBig) as e:  # page trop lourde : la config est écrite, la page pas publiée
        print(f"\n✗ {e}", file=sys.stderr)
        sys.exit(2)
    except (KeyboardInterrupt, EOFError):
        print("\nInstallation interrompue, rien de plus n'a été fait.", file=sys.stderr)
        sys.exit(130)
