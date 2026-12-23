"""Mise en prod d'une PR, pour tout projet de la config (#58) : une sous-commande par étape Exec du modèle mep.json.

  python3 -c <ce script> <étape> <projet> <n° de PR> <ticket forcé> <id du run> <simulation>

Projets : le dépôt principal (github) et ceux de github.deploys qui ont une clé « mep » :
  {"ci_workflow": "CI_Quality-test.yaml", "ci_label": "ci-test", "staging_inputs": {"envchoice": "stg",
   "versiontags": "{tag}"}, "prod_inputs": {"versiontags": "{tag}"}, "staging_url": "https://…", "logo": "…"}
  {tag} est remplacé par le tag de la release ; staging_workflow et prod_workflow restent ceux de github / github.deploys.
  "dev_inputs" (facultatif) : le DEV du projet, déployé par son staging_workflow à l'étape release, avant le STG, quand
  le lancement le demande (variable deploy_dev, lue sur l'entrée de resolve) ; sans dev_inputs, le projet n'a pas de DEV.
Le projet s'écrit owner/dépôt ou par son nom court (label, sinon le nom du dépôt).
Le ticket est déduit de la PR (branche, puis titre, puis description : première clé du projet Jira) ; « ticket forcé »
passe avant. Simulation (« oui ») : rien n'est poussé, mergé, créé ni déployé ; tout le reste est lu pour de vrai.
Git : une copie du dépôt dans ~/.cache/pixel-bureau/mep/repos (jamais le dossier du projet) ; état du run dans
~/.cache/pixel-bureau/mep/runs/<run>.json.
Annonce Teams (#59, clé mep.teams : {team, channel, test_team?, test_channel}) : une carte adaptative postée à la fin de
l'étape rebase (⏳ : un conflit n'annonce rien), éditée au merge (chargeur animé, sprites/teams/loader.png en data URI : 7e argument de l'étape), en prod (✅) ou en échec
(❌ et la raison en réponse dans le fil). Logo du projet : mep.logo (PNG, chemin relatif au pack d'équipe). Simulation : le canal de test.
Jeton : « az account get-access-token » (Microsoft Graph), gardé en mémoire le temps de l'étape. Sans mep.teams : rien.
Temps gagné par l'IA (#79) : lancé après la gate de fin (étape ai_time), attendu par ai_wait (10 min au plus, jamais un
échec) avant le statut de fin, pour que Jira ait commentaire, label et points quand le ticket passe au statut de fin.
Codes de sortie (signaux exit_N de Kronn) : 2 projet inconnu, 3 PR introuvable ou fermée, 6 ticket introuvable,
7 conflit avec la base, 8 push refusé, 9 merge refusé, 10 tag illisible, 11 release refusée, 12 déploiement non lancé,
4 CI ou déploiement en échec, 5 délai dépassé.
"""
import base64, contextlib, io, json, os, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from _lib import ACTIVE, CFG, get, read_json, refresh, write_json
from _gate import carte
from _ia import coauteur_ia, marque_ia, sans_coauteur_ia

HOME = os.path.expanduser("~/.cache/pixel-bureau/mep")
POLL, TRIES = int(os.environ.get("MEP_POLL", "20")), 75  # 25 min au plus par attente (exec_timeout_secs plafonné à 1800 s) ; MEP_POLL : tests
AI_TRIES = 30  # temps gagné par l'IA : 10 min au plus d'attente avant le statut de fin


LAST = [""]  # dernier message d'échec : la raison de la réponse ❌ dans le fil Teams (#59)


def fail(code, msg):
    print(msg)
    LAST[0] = msg
    sys.exit(code)


def projects():
    """[{repo, short, staging_workflow, prod_workflow, mep}] : les projets qu'on peut mettre en prod."""
    g = CFG.get("github") or {}
    out = []
    for d in [g] + list(g.get("deploys") or []):
        if d.get("repo") and isinstance(d.get("mep"), dict) and d.get("prod_workflow") and d["repo"] not in [p["repo"] for p in out]:
            out.append({"repo": d["repo"], "short": d.get("label") or d["repo"].split("/")[-1],
                        "staging_workflow": d.get("staging_workflow"), "prod_workflow": d["prod_workflow"], "mep": d["mep"]})
    return out


def project_of(name):
    name = (name or "").strip()
    return next((p for p in projects() if name in (p["repo"], p["short"], p["repo"].split("/")[-1])), None)


def run(*cmd, check=True, cwd=None, input=None):
    """Commande (gh, git) ; sa sortie, ou l'arrêt du script si elle échoue et que check est vrai."""
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd, input=input)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:3])} : {(r.stderr or r.stdout).strip()[:400]}")
    return r.stdout.strip()


def state_path(run_id):
    return os.path.join(HOME, "runs", re.sub(r"[^\w-]", "", run_id or "local") + ".json")


def load(run_id):
    try:
        return read_json(state_path(run_id))
    except (OSError, ValueError):
        return {}


def save(run_id, st):
    os.makedirs(os.path.dirname(state_path(run_id)), exist_ok=True)
    write_json(state_path(run_id), st)


def ticket_of(pr, forced):
    """Clé du ticket : forcée, sinon la première clé du projet Jira dans la branche, le titre puis la description."""
    if forced.strip():
        return forced.strip().upper()
    key = (CFG.get("jira") or {}).get("project") or "[A-Z][A-Z0-9]+"
    rx = re.compile(r"(?<![A-Za-z0-9])(" + key + r"-\d+)(?!\d)", re.I)  # pas de \b : « _ » est un caractère de mot (DM-12_fix)
    for text in (pr.get("headRefName"), pr.get("title"), pr.get("body")):
        m = rx.search(text or "")
        if m:
            return m.group(1).upper()
    return ""


def bump(last, issue_type):
    """Tag suivant : Bug -> correctif (A.B.C+1), sinon fonctionnalité (A.B+1.0) ; None si la dernière version est illisible."""
    m = re.match(r"^(v?)(\d+)\.(\d+)\.(\d+)", last or "")
    if not m:
        return None
    pfx, a, b, c = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
    return f"{pfx}{a}.{b}.{c + 1}" if (issue_type or "").strip().lower() == "bug" else f"{pfx}{a}.{b + 1}.0"


def inputs(p, env, tag):
    return {k: str(v).replace("{tag}", tag) for k, v in (p["mep"].get(env + "_inputs") or {}).items()}


def porte_tag(titre, tag):
    """Le titre d'un run cite le tag comme version, pas dans un nom de branche : « Version: 2.4.1 », « V2.4.1 »,
    « '2.4.1' » oui ; « Branch: release/2.4.1 » ou « 2.4.1-fix » non (le STG d'une branche passait pour le nôtre)."""
    return not tag or bool(re.search(rf"(?<![\w/.-])v?{re.escape(tag)}(?![\w.-])", titre or "", re.I))


def latest_run(repo, workflow, since, head_sha=None, tag="", env=""):
    """'pending', 'success' ou 'failed' : le dernier run du workflow créé après since (ou sur ce commit). Avec tag, seuls
    les runs qui le portent dans leur titre comptent : le même workflow déploie aussi une branche en dev, et le run de
    quelqu'un d'autre lancé pendant l'attente passait pour le nôtre. Avec env (l'envchoice envoyé), le titre doit aussi
    citer cet env : le DEV puis le STG d'un même tag passent par le même workflow."""
    q = f"repos/{repo}/actions/workflows/{workflow}/runs?per_page=10" + (f"&head_sha={head_sha}" if head_sha else "&event=workflow_dispatch")
    try:
        runs = json.loads(run("gh", "api", q)).get("workflow_runs") or []
    except (RuntimeError, ValueError):
        return "pending"
    runs = sorted((r for r in runs if (head_sha or (r.get("created_at") or "") > since)
                   and porte_tag(r.get("display_title"), tag)
                   and (not env or re.search(rf"\b{re.escape(env)}\b", r.get("display_title") or "", re.I))),
                  key=lambda r: r.get("created_at") or "")
    if not runs or runs[-1].get("status") != "completed":
        return "pending"
    return "success" if runs[-1].get("conclusion") == "success" else "failed"


def ci_state(repo, workflow, sha, since=""):
    """'success', 'failed', 'pending' ou 'none' : la CI du commit sha, d'après son dernier run qui a vraiment testé. Le
    workflow part sur l'ajout de n'importe quel label et saute ses jobs hors du label de la CI : un run dont tous les jobs
    sont sautés finit « success » sans rien avoir testé, il ne compte pas. Avec since, seuls les runs créés après comptent :
    une CI relancée sur un commit déjà testé n'est pas lue sur l'ancien run en échec avant que GitHub crée le nouveau."""
    try:
        runs = json.loads(run("gh", "api", f"repos/{repo}/actions/workflows/{workflow}/runs?per_page=10&head_sha={sha}")).get("workflow_runs") or []
    except (RuntimeError, ValueError):
        return "pending"
    for r in sorted((r for r in runs if (r.get("created_at") or "") >= since), key=lambda r: r.get("created_at") or "", reverse=True)[:5]:
        if r.get("status") == "completed":
            try:
                jobs = json.loads(run("gh", "api", f"repos/{repo}/actions/runs/{r.get('id')}/jobs")).get("jobs") or []
            except (RuntimeError, ValueError):
                return "pending"
            if jobs and all(j.get("conclusion") == "skipped" for j in jobs):
                continue
            return "success" if r.get("conclusion") == "success" else "failed"
        return "pending"
    return "none"


def head_of(repo, pr):
    """Le commit de tête de la PR vu par GitHub ('' si illisible)."""
    try:
        return json.loads(run("gh", "pr", "view", str(pr), "-R", repo, "--json", "headRefOid")).get("headRefOid") or ""
    except (RuntimeError, ValueError):
        return ""


def wait(what, check):
    for i in range(1, TRIES + 1):
        res = check()
        if res == "success":
            print(f"{what} : vert (tentative {i})")
            return
        if res == "failed":
            fail(4, f"{what} : ÉCHEC, arrêt.")
        time.sleep(POLL)
    fail(5, f"{what} : délai dépassé (~{TRIES * POLL // 60} min).")


def now(back=0):
    return (datetime.now(timezone.utc) - timedelta(seconds=back)).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- annonce Teams (#59) ----------
GRAPH = os.environ.get("MEP_GRAPH") or "https://graph.microsoft.com/v1.0"  # MEP_GRAPH : tests
TOKEN = [None]
LOADER = [""]  # chargeur animé en data URI : 7e argument de l'étape merge (modèle mep.json, emplacement mep.loader)
STATUS = {"wait": "⏳", "ok": "✅", "ko": "❌"}


def channel(dry):
    t = (CFG.get("mep") or {}).get("teams") or {}
    team, chan = (t.get("test_team") or t.get("team"), t.get("test_channel")) if dry == "oui" else (t.get("team"), t.get("channel"))
    return (team, chan) if team and chan else None


def graph(method, path, body=None):
    if not TOKEN[0]:
        TOKEN[0] = run("az", "account", "get-access-token", "--resource", "https://graph.microsoft.com", "--query", "accessToken", "-o", "tsv")
    req = urllib.request.Request(GRAPH + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + TOKEN[0], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def data_uri(path):
    try:
        with open(path, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()
    except OSError:
        return None


def logo_of(p):
    path = p["mep"].get("logo") or ""
    if path and not os.path.isabs(path):
        path = os.path.join(os.path.expanduser(str(CFG.get("team") or "")), path)
    return data_uri(path) if path else None


def card(p, st, state):
    """Le message Teams : une carte adaptative sur trois lignes (projet, MEP tag, titre de la PR) à côté du logo ; devant,
    l'état (⏳ ✅ ❌) ou le chargeur animé pendant la mise en prod. Le logo ne change jamais de taille ni de place."""
    mid = lambda items: {"type": "Column", "width": "auto", "verticalContentAlignment": "Center", "items": items}  # noqa: E731
    loader = LOADER[0] or data_uri(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0]))), "sprites", "teams", "loader.png"))
    cols = [mid([{"type": "Image", "url": loader, "width": "22px", "height": "22px"}] if state == "run" and loader
                else [{"type": "TextBlock", "text": STATUS.get(state, "⏳"), "size": "Medium"}])]
    logo = logo_of(p)
    if logo:
        cols.append(mid([{"type": "Image", "url": logo, "width": "36px", "height": "36px"}]))
    cols.append({"type": "Column", "width": "stretch", "verticalContentAlignment": "Center", "items": [
        {"type": "TextBlock", "text": p["short"], "weight": "Bolder"},
        {"type": "TextBlock", "text": f"MEP `{st.get('tag', '')}`", "spacing": "None"},
        {"type": "TextBlock", "text": st.get("title", ""), "wrap": True, "spacing": "None", "isSubtle": True}]})
    return {"body": {"contentType": "html", "content": '<attachment id="mep"></attachment>'},
            "attachments": [{"id": "mep", "contentType": "application/vnd.microsoft.card.adaptive", "content": json.dumps(
                {"type": "AdaptiveCard", "version": "1.4", "body": [{"type": "ColumnSet", "columns": cols}]})}]}


def announce(p, st, state, run_id, reply=None):
    """Poste la carte (première fois) ou l'édite ; une réponse dans le fil si reply. Une erreur Teams n'arrête jamais
    la mise en prod : elle est seulement signalée dans le run."""
    ch = channel(st.get("dry", "non"))
    if not ch:
        return
    base = f"/teams/{ch[0]}/channels/{urllib.parse.quote(ch[1])}/messages"
    try:
        if st.get("msg"):
            graph("PATCH", f"{base}/{st['msg']}", card(p, st, state))
        else:
            st["msg"] = graph("POST", base, card(p, st, state))["id"]
            save(run_id, st)
        if reply:
            graph("POST", f"{base}/{st['msg']}/replies", {"body": {"contentType": "html", "content": reply}})
    except (urllib.error.URLError, RuntimeError, KeyError, ValueError) as e:
        print(f"(annonce Teams non mise à jour : {str(e)[:200]})")


def teams_post(p, n, forced, run_id, dry):
    st = load(run_id)
    if not channel(dry):
        print("Pas d'annonce Teams (mep.teams absent).")
        return
    announce(p, st, "wait", run_id)
    print(f"Annonce Teams postée{' (canal de test)' if dry == 'oui' else ''} : ⏳ {p['short']} · MEP {st['tag']}.")


def teams_failed(p, n, forced, run_id, dry):
    """Atteinte seulement par Goto, après l'échec d'une étape : carte ❌ et la raison en réponse ; le run finit en échec."""
    st = load(run_id)
    err = st.get("error") or {}
    reason = (err.get("msg") or "étape en échec").replace("<", "&lt;")
    if st.get("msg"):
        announce(p, st, "ko", run_id, reply=f"❌ {reason} (étape <code>{err.get('step', '?')}</code>, run {run_id[:8]} dans Kronn)")
    fail(1, f"Mise en prod en échec à l'étape {err.get('step', '?')} : {reason}")


# ---------- les étapes ----------
def resolve(p, n, forced, run_id, dry):
    """PR ouverte, ticket déduit ; sortie = la clé du ticket seule (lue par l'étape Jira)."""
    if not re.fullmatch(r"\d+", n):
        fail(3, f"N° de PR invalide : « {n} ».")
    try:
        pr = json.loads(run("gh", "pr", "view", n, "-R", p["repo"], "--json",
                            "number,title,body,headRefName,headRefOid,baseRefName,state,url,reviewDecision,commits"))
    except (RuntimeError, ValueError) as e:
        fail(3, f"PR {p['repo']}#{n} introuvable ({e}).")
    if pr.get("state") != "OPEN":
        fail(3, f"PR {p['repo']}#{n} : état {pr.get('state')}, une PR ouverte est attendue.")
    key = ticket_of(pr, forced)
    if not key:
        fail(6, f"Aucun ticket trouvé dans la branche, le titre ni la description de {p['repo']}#{n} : relance avec « Ticket ».")
    save(run_id, {"repo": p["repo"], "short": p["short"], "pr": int(n), "ticket": key, "title": pr.get("title") or "",
                  "branch": pr.get("headRefName"), "base": pr.get("baseRefName") or "main", "url": pr.get("url"),
                  "review": pr.get("reviewDecision") or "", "commits": len(pr.get("commits") or []), "dry": dry,
                  "dev": "oui" if sys.stdin.read().strip().lower() in ("oui", "yes", "true", "1") else "non"})
    sys.stdout.write(key)


def tag(p, n, forced, run_id, dry):
    """Tag de la release d'après le type Jira (stdin) ; sortie = le résumé que montre la gate du début."""
    st = load(run_id)
    issue_type = sys.stdin.read().strip()
    issue_type = "" if issue_type in ("", "null") else issue_type
    last = run("gh", "api", f"repos/{p['repo']}/releases/latest", "--jq", ".tag_name", check=False)
    new = bump(last, issue_type)
    if not new:
        fail(10, f"Dernière release illisible : « {last} ».")
    st.update(tag=new, tag_prev=last, type=issue_type)
    save(run_id, st)
    review = {"APPROVED": "approuvée", "CHANGES_REQUESTED": "changements demandés", "REVIEW_REQUIRED": "relecture attendue"}.get(st["review"], st["review"] or "pas de relecture")
    print(f"**{st['short']}#{st['pr']}** : {st['title']}")
    print(f"Branche `{st['branch']}` vers `{st['base']}` · {st['commits']} commit(s), squashés en 1 · {review}")
    print(f"Ticket **{st['ticket']}** · type {issue_type or 'inconnu (fonctionnalité)'}")
    print(f"Release : `{last}` → **`{new}`** (« {new} - {st['ticket']} »)")
    dev = st.get("dev") == "oui" and p["mep"].get("dev_inputs") and p["staging_workflow"]
    if st.get("dev") == "oui" and not dev:
        print("DEV demandé, mais ce projet n'a pas de DEV (mep.dev_inputs) : STG directement.")
    print(f"Déploiements : {'DEV puis ' if dev else ''}{p['staging_workflow'] or 'pas de staging'} puis {p['prod_workflow']}")
    ch = channel(dry)
    if ch:
        print(f"Annonce Teams{' (canal de test)' if dry == 'oui' else ''}, postée à l'approbation : ⏳ **{p['short']}** · MEP `{new}` · {st['title']}")
    if dry == "oui":
        print("**Simulation** : rien ne sera poussé, mergé, créé ni déployé.")


def clone(repo):
    path = os.path.join(HOME, "clones", repo.replace("/", "__"))
    if not os.path.isdir(os.path.join(path, ".git")):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        run("gh", "repo", "clone", repo, path)  # complet : Kronn 0.15.4 interdit à git de compléter un clone partiel
    run("git", "fetch", "--prune", "origin", cwd=path)
    return path


TRAILER = re.compile(r"^\s*(co-authored-by|signed-off-by)\s*:\s*(.+?)\s*$", re.I | re.M)


def trailers(log):
    """Lignes Co-Authored-By et Signed-off-by des commits squashés, sans doublon : le commit unique garde qui a écrit le
    code (un modèle d'IA compris, relu ensuite par le modèle « temps gagné par l'IA » ; github.ai_coauthor à false :
    rebase retire les co-auteurs IA et les note dans la description de la PR, voir _ia.py)."""
    seen = {}
    for kind, who in TRAILER.findall(log or ""):
        name = "Co-Authored-By" if kind.lower() == "co-authored-by" else "Signed-off-by"
        seen.setdefault((name, who.lower()), f"{name}: {who}")
    return sorted(seen.values(), key=lambda t: not t.startswith("Co-"))


def auteurs(log):
    """Les auteurs des commits squashés (« Nom <mail> », un par ligne, du plus ancien au plus récent) : celui qui en a
    le plus d'abord, le plus ancien à égalité."""
    vus = {}
    for a in (log or "").splitlines():
        if a.strip():
            vus[a.strip()] = vus.get(a.strip(), 0) + 1
    return sorted(vus, key=lambda a: -vus[a])


def deja_prete(path, base, count, title):
    """La branche n'a rien à refaire : à jour avec sa base, un seul commit, au titre de la PR, sans co-auteur IA à retirer
    (github.ai_coauthor à false)."""
    if count != "1" or subprocess.run(["git", "merge-base", "--is-ancestor", f"origin/{base}", "HEAD"], cwd=path).returncode:
        return False
    msg = run("git", "log", "-1", "--format=%B", cwd=path)
    if msg.splitlines()[0].strip() != title.strip():
        return False
    return coauteur_ia() or sans_coauteur_ia(msg)[1] == []


def description_sans_ia(p, n, vus):
    """github.ai_coauthor à false : « Generated with Claude Code » sort de la description de la PR, et ce que disaient les
    co-auteurs IA retirés (vus) y reste en marque invisible ; jamais un échec."""
    if coauteur_ia():
        return
    try:
        body = json.loads(run("gh", "pr", "view", str(n), "-R", p["repo"], "--json", "body")).get("body") or ""
        if marque_ia(body, vus) != body:
            run("gh", "pr", "edit", str(n), "-R", p["repo"], "--body", marque_ia(body, vus))
    except (RuntimeError, ValueError) as e:
        print(f"Marque de l'outil IA non posée dans la description : {e}")


def rebase(p, n, forced, run_id, dry):
    """Branche remise sur sa base et squashée en un commit au titre de la PR (Co-Authored-By et Signed-off-by des commits
    gardés), push protégé (force-with-lease).
    Merge de la base puis squash, pas de rebase : un rebase rejoue les commits un par un et re-conflicte quand la base
    a déjà été fusionnée dans la branche (conflits résolus dans ce merge, perdus au rejeu), alors que la PR est propre."""
    st = load(run_id)
    path = clone(p["repo"])
    b, base = st["branch"], st["base"]
    expected = run("git", "rev-parse", f"origin/{b}", cwd=path)
    run("git", "checkout", "-f", "--detach", f"origin/{b}", cwd=path)
    count = run("git", "rev-list", "--count", f"origin/{base}..HEAD", cwd=path)
    # le commit unique garde l'auteur des commits (qui lance la mise en prod n'est que committer) : sans ça, la PR d'un
    # collègue arrivait sur la base au nom de qui la met en prod ; les autres auteurs passent en co-auteurs
    qui = auteurs(run("git", "log", "--no-merges", "--reverse", "--format=%an <%ae>", f"origin/{base}..HEAD", cwd=path))
    if deja_prete(path, base, count, st["title"]):
        # déjà remise à jour (Préparer la MEP, ou une MEP relancée) : un nouveau push relancerait la CI pour rien
        st["sha"] = expected
        save(run_id, st)
        print(f"Déjà prête : 1 commit au titre de la PR, posé sur origin/{base} ({expected[:8]}) : rien repoussé.")
        if dry != "oui":  # la description aussi, comme au squash : « Generated with Claude Code » ne reste pas
            description_sans_ia(p, n, [])
        teams_post(p, n, forced, run_id, dry)
        return
    if subprocess.run(["git", "merge", "--no-edit", f"origin/{base}"], cwd=path, capture_output=True).returncode:
        subprocess.run(["git", "merge", "--abort"], cwd=path, capture_output=True)
        fail(7, f"CONFLIT entre {b} et origin/{base} : abandon, rien poussé.")
    kept = trailers(run("git", "log", "--format=%B", f"origin/{base}..HEAD", cwd=path) + "".join(f"\nCo-Authored-By: {a}" for a in qui[1:]))
    kept = [k for k in kept if not (qui and k.lower() == f"co-authored-by: {qui[0]}".lower())]
    vus = []
    if not coauteur_ia():  # github.ai_coauthor à false : le commit unique ne garde que toi, l'outil et le modèle vont dans la PR
        texte, vus = sans_coauteur_ia("\n".join(kept))
        kept = texte.strip().splitlines()
    run("git", "reset", "--soft", f"origin/{base}", cwd=path)
    run("git", "commit", "--no-verify", *(["--author", qui[0]] if qui else []), "-m", st["title"] + ("\n\n" + "\n".join(kept) if kept else ""), cwd=path)
    sha = run("git", "rev-parse", "HEAD", cwd=path)
    if dry == "oui":
        print(f"Simulation : rebase et squash faits en local ({count} commit(s) → 1, {sha[:8]}), rien poussé.")
        st["sha"] = expected
    else:
        r = subprocess.run(["git", "push", "--no-verify", f"--force-with-lease=refs/heads/{b}:{expected}", "origin", f"HEAD:refs/heads/{b}"],
                           cwd=path, capture_output=True, text=True)
        if r.returncode:
            fail(8, f"Push refusé (force-with-lease) : la branche distante a bougé. {r.stderr.strip()[:300]}")
        st["sha"] = sha
        print(f"Rebase et squash : {count} commit(s) de {b} → 1 commit sur origin/{base} ({sha[:8]}), poussé.")
        description_sans_ia(p, n, vus)
    save(run_id, st)
    teams_post(p, n, forced, run_id, dry)  # pas d'étape à part (20 étapes, le plafond de Kronn) : un conflit n'annonce rien


def citest(p, n, forced, run_id, dry):
    """Label de la CI reposé (tests relancés sur le commit final), puis attente du résultat."""
    st, wf, label = load(run_id), p["mep"].get("ci_workflow"), p["mep"].get("ci_label")
    if not wf:
        print("Pas de CI déclarée pour ce projet (mep.ci_workflow) : étape passée.")
        return
    etat, since = ci_state(p["repo"], wf, st["sha"]), ""
    if etat == "success":
        print(f"CI {wf} déjà verte sur {st['sha'][:8]} : pas relancée.")
        return
    if dry == "oui":
        print(f"Simulation : label {label} non reposé ; CI {wf} lue sur le commit actuel.")
        if etat == "none":
            print(f"Aucune CI {wf} sur {st['sha'][:8]} : rien à attendre en simulation.")
            return
    elif etat == "pending":
        print(f"CI {wf} déjà en cours sur {st['sha'][:8]} : attendue, label pas reposé.")
    elif label:
        # le push du squash met quelques secondes à devenir la tête de la PR : un label posé avant lance la CI sur l'ancien
        # commit, et l'attente sur le nouveau ne finit jamais (#2055 du 2026-11-17)
        for _ in range(24):  # 2 min au plus
            if head_of(p["repo"], st["pr"]) == st["sha"]:
                break
            time.sleep(POLL / 4)
        else:
            print(f"La PR ne pointe toujours pas sur {st['sha'][:8]} après 2 min : label reposé quand même.")
        since = now(60)  # une minute de marge (horloges) ; le run du label reposé, pas celui d'avant (un échec sur ce même commit, s'il n'a pas été repoussé)
        run("gh", "pr", "edit", str(st["pr"]), "-R", p["repo"], "--remove-label", label, check=False)
        run("gh", "pr", "edit", str(st["pr"]), "-R", p["repo"], "--add-label", label)
    wait(f"CI {wf}", lambda: ci_state(p["repo"], wf, st["sha"], since))


def merge(p, n, forced, run_id, dry):
    st = load(run_id)
    announce(p, st, "run", run_id)  # merge cliqué : la mise en prod est en cours (chargeur)
    if dry == "oui":
        print(f"Simulation : {p['repo']}#{st['pr']} non mergée.")
        return
    try:
        run("gh", "pr", "merge", str(st["pr"]), "-R", p["repo"], "--rebase")
    except RuntimeError as e:
        fail(9, f"Merge (rebase) refusé pour #{st['pr']} : {e}")
    print(f"{p['repo']}#{st['pr']} mergée en rebase sur {st['base']}.")


def release(p, n, forced, run_id, dry):
    st = load(run_id)
    title = f"{st['tag']} - {st['ticket']}"
    if dry == "oui":
        print(f"Simulation : release « {title} » non créée.")
        return dev(p, st, dry)
    try:
        run("gh", "release", "create", st["tag"], "-R", p["repo"], "--target", st["base"], "--generate-notes", "--title", title)
    except RuntimeError as e:
        fail(11, f"Release {st['tag']} refusée : {e}")
    print(f"Release créée : {title} (notes générées).")
    dev(p, st, dry)


def dev(p, st, dry):
    """Le DEV avant le STG, quand le lancement le demande (deploy_dev) : dans l'étape release et pas dans staging, pour
    que chaque attente ait ses 25 min (exec_timeout_secs plafonné à 1800 s) ; pas d'étape à part (20, le plafond)."""
    if st.get("dev") != "oui":
        return
    if not (p["mep"].get("dev_inputs") and p["staging_workflow"]):
        print("DEV demandé, mais ce projet n'a pas de DEV (mep.dev_inputs) : passé.")
        return
    launch(p, st, "dev", p["staging_workflow"], dry)


def launch(p, st, env, wf, dry):
    """Lance le déploiement env du tag (gh workflow run sur la base) et attend son run, reconnu au tag et à l'env."""
    ins = inputs(p, env, st["tag"])
    args = [x for k, v in ins.items() for x in ("-f", f"{k}={v}")]
    if dry == "oui":
        print(f"Simulation : {wf} non lancé (gh workflow run {wf} --ref {st['base']} {' '.join(args)}).")
        return
    t0 = now(60)  # une minute de marge : l'horloge du poste contre celle de GitHub (le tag écarte les runs d'avant)
    try:
        run("gh", "workflow", "run", wf, "-R", p["repo"], "--ref", st["base"], *args)
    except RuntimeError as e:
        fail(12, f"Déploiement {env} non lancé : {e}")
    print(f"{wf} lancé (tag {st['tag']}{', ' + env if env == 'dev' else ''}).")
    wait(f"Déploiement {env} ({wf})", lambda: latest_run(p["repo"], wf, t0, tag=st["tag"], env=ins.get("envchoice", "")))


def deploy(env):
    def step(p, n, forced, run_id, dry):
        st, wf = load(run_id), p[env + "_workflow"]
        if not wf:
            print(f"Pas de déploiement {env} pour ce projet : étape passée.")
            return
        launch(p, st, env, wf, dry)
        if env == "staging" and p["mep"].get("staging_url"):
            print(f"À vérifier : {p['mep']['staging_url']}")
        if env == "prod":
            announce(p, st, "ok", run_id)
            print(others(st))
    return step


def others(st):
    """Les PR du ticket dans les projets, pour la gate de fin (ticket terminé ou pas). La recherche GitHub ramène aussi les
    PR qui ne font que citer le ticket (celle d'un autre ticket qui le mentionne) et les clés voisines (DM-785 pour DM-7851) :
    on ne garde que celles qui ont la clé entière dans leur titre ou leur branche, comme le retour IA (ai_time.py)."""
    key = st["ticket"].upper()
    lines, cited = [f"- {st['short']}#{st['pr']} : en prod à l'instant ({st['tag']})"], 0
    for q in projects():
        try:
            found = json.loads(run("gh", "pr", "list", "-R", q["repo"], "--state", "all", "--search", f"{key} in:title,body",
                                   "-L", "20", "--json", "number,state,title,headRefName", check=False) or "[]")
        except ValueError:
            continue
        for x in found:
            if q["repo"] == st["repo"] and x["number"] == st["pr"]:
                continue
            if not re.search(r"(?<![A-Z0-9])" + re.escape(key) + r"(?!\d)",
                             (x.get("title") or "").upper() + " " + (x.get("headRefName") or "").upper()):
                cited += 1
                continue
            what = {"OPEN": "**encore ouverte**", "MERGED": "mergée", "CLOSED": "fermée sans merge"}.get(x["state"], x["state"])
            lines.append(f"- {q['short']}#{x['number']} : {what} · {x.get('title') or ''}".rstrip(" ·"))
    if cited:
        lines.append(f"({cited} PR écartée{'s' if cited > 1 else ''} : {key} seulement cité dans le texte.)")
    return f"PR du ticket {key} :\n" + "\n".join(lines)


def dry_guard(p, n, forced, run_id, dry):
    """Après la gate de fin : en simulation, sort en 9 (renvoi vers done) pour sauter le retour IA et le statut de fin,
    seules étapes qui écrivent dans Jira ; sinon continue."""
    st = load(run_id)
    if dry == "oui":
        fail(9, f"Simulation : {st.get('ticket', 'le ticket')} ni commenté (retour IA) ni passé au statut de fin.")
    print(f"{st.get('ticket', 'Le ticket')} : retour IA puis statut de fin.")


def ai_wait(p, n, forced, run_id, dry):
    """Après le lancement du temps gagné par l'IA (stdin : la sortie de l'étape ai_time, child_run_id et child_workflow_id) :
    attend la fin de son run, pour que commentaire, label et points soient dans Jira avant le statut de fin. Jamais un
    échec : run en échec, en attente d'une validation, illisible ou plus long que 10 min, le statut de fin passe quand même."""
    try:
        child = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        child = {}
    rid, wid = (child or {}).get("child_run_id"), (child or {}).get("child_workflow_id")
    if not (rid and wid):
        print("Temps gagné par l'IA : run lancé introuvable, statut de fin sans attendre.")
        return
    status = "?"
    for i in range(AI_TRIES):
        try:
            status = (get(f"/workflows/{wid}/runs/{rid}", timeout=30) or {}).get("status") or "?"
        except (OSError, ValueError) as e:
            print(f"Temps gagné par l'IA : run {rid[:8]} illisible ({str(e)[:120]}), statut de fin sans attendre.")
            return
        if status not in ACTIVE or status == "WaitingApproval":
            break
        time.sleep(POLL)
    else:
        print(f"Temps gagné par l'IA : run {rid[:8]} toujours {status} après {AI_TRIES * POLL // 60} min, statut de fin sans attendre.")
        return
    print(f"Temps gagné par l'IA : run {rid[:8]} fini ({status}), statut de fin.")


def end(p, n, forced, run_id, dry):
    st = load(run_id)
    what = "simulation de la MEP" if dry == "oui" else "MEP"
    print(f"Fin : {what} de {st.get('short')}#{st.get('pr')} réussie ; {st.get('ticket', 'le ticket')} n'a pas été touché par cette étape.")
    if dry != "oui":  # PR mergée, release, ticket : le cron équipe les relit tout de suite (sauf s'il tourne déjà), sans
        refresh("team")  # étape de plus (20 étapes, le plafond de Kronn) ; jamais d'échec de la MEP à cause de lui


# ---------- les gates en carte de décision (_gate, docs/conventions/gates.md) ----------
# chaque étape suivie d'une gate écrit sa carte ; ce qu'elle imprime d'habitude (attente de la CI, lancement d'un
# déploiement) passe dans la section « Détails », pour que ce qui sert à décider reste en tête de la boîte de Kronn
REFUS = ("⛔", "Rejeter", "la mise en prod s'arrête là ; l'annonce Teams reste en l'état (édite-la ou supprime-la dans Teams)")
REVUE = {"APPROVED": "approuvée", "CHANGES_REQUESTED": "changements demandés", "REVIEW_REQUIRED": "relecture attendue"}


def mep_carte(step, p, st, dry, sortie):
    tag, ref = st.get("tag") or "?", f"{p['short']}#{st.get('pr')} · mise en prod" + (" · simulation" if dry == "oui" else "")
    al = ["🧪 Simulation : rien n'est poussé, mergé, créé ni déployé ; Jira n'est pas touché."] if dry == "oui" else []
    det = [("Détails", sortie)]
    sim = [("warn", "simulation")] if dry == "oui" else []
    if step == "tag":
        ok, rv = st.get("review") == "APPROVED", REVUE.get(st.get("review"), st.get("review") or "pas de relecture")
        suite = "\n".join(["1. Rebase et squash sur " + (st.get("base") or "main") + ", annonce Teams", "2. La CI, puis le merge : ta validation",
                            f"3. La release {tag} et le staging : ta validation", "4. La production : ta validation", "5. Le ticket est-il terminé ?"])
        return carte("pret" if ok else "regarder", ref, f"{st.get('title')}. Release {st.get('tag_prev')} → {tag}, {st.get('commits')} commit(s) "
                     f"squashés en 1, PR {rv}.", "On lance la mise en prod ?",
                     [("✅", "Approuver", "rebase et squash, l'annonce part sur Teams, puis la CI ; tu valides chaque étape suivante"),
                      ("✏️", "Changements", "relance la lecture de la PR"), REFUS],
                     [f"🎫 Ticket {st.get('ticket')} · {st.get('type') or 'type inconnu (fonctionnalité)'}", f"🌿 {st.get('branch')} → {st.get('base')}",
                      f"🚀 Déploiements : {p['staging_workflow'] or 'pas de staging'} puis {p['prod_workflow']}"],
                     [("La suite", suite)] + det, al + ([] if ok else [f"⚠ PR {rv} : vérifie les approbations avant de lancer."]),
                     puces=[("ok" if ok else "warn", f"PR {rv}"), (None, f"{st.get('ticket')} ({st.get('type') or '?'})"), (None, f"{st.get('tag_prev')} → {tag}")] + sim)
    if step == "citest":
        ci = p["mep"].get("ci_workflow")
        return carte("pret" if ci else "regarder", ref, f"La CI {ci} est verte sur le commit final. Vérifie les approbations de la PR." if ci
                     else "Pas de CI déclarée pour ce projet (mep.ci_workflow) : rien n'a été testé ici.", "On merge la PR (rebase) ?",
                     [("✅", "Approuver", f"{p['short']}#{st.get('pr')} mergée en rebase sur {st.get('base')}"), REFUS],
                     sections=det, alertes=al, libelle="TESTS VERTS" if ci else "SANS CI", puces=[(None, tag)] + sim)
    if step == "merge":
        return carte("pret", ref, f"{p['short']}#{st.get('pr')} mergée en rebase sur {st.get('base')}.", f"On crée la release {tag} et on déploie en staging ?",
                     [("✅", "Approuver", f"release « {tag} - {st.get('ticket')} » (notes générées), puis {p['staging_workflow'] or 'pas de staging'}"), REFUS],
                     sections=det, alertes=al, libelle="MERGÉE", puces=[(None, tag)] + sim)
    if step == "staging":
        url = p["mep"].get("staging_url")
        return carte("pret" if p["staging_workflow"] else "regarder", ref,
                     (f"Staging déployé ({p['staging_workflow']}, tag {tag})." if p["staging_workflow"] else "Pas de staging pour ce projet.")
                     + (f" À vérifier : {url}" if url else ""), "On déploie en PRODUCTION ?",
                     [("✅", "Approuver", f"{p['prod_workflow']} lancé avec le tag {tag}"), REFUS],
                     sections=det, alertes=al, libelle="STAGING DÉPLOYÉ" if p["staging_workflow"] else "SANS STAGING", puces=[(None, tag)] + sim)
    prs = [ln[2:] for ln in sortie.splitlines() if ln.startswith("- ")]
    ouvertes = [x for x in prs if "encore ouverte" in x]
    return carte("regarder" if ouvertes else "pret", ref, f"{p['short']}#{st.get('pr')} est en prod ({tag}). Le ticket {st.get('ticket')} est-il terminé ?",
                 "Le ticket est terminé ?",
                 [("✅", "Approuver", "ticket terminé : retour IA, puis statut de fin (en simulation, rien n'est écrit dans Jira)"),
                  ("✏️", "Changements", "pas encore : le ticket reste en l'état, le run finit en succès"),
                  ("⛔", "Rejeter", "à éviter : le run finirait en échec alors que la mise en prod a réussi")],
                 [f"⚠ {x.replace('**', '')}" for x in ouvertes] + [f"✅ {x}" for x in prs if x not in ouvertes], det, al, libelle="EN PROD",
                 puces=[("ok", f"en prod {tag}"), ("warn", f"{len(ouvertes)} PR encore ouverte(s)" if ouvertes else "")] + sim)


CARTES = ("tag", "citest", "merge", "staging", "prod")


STEPS = {"resolve": resolve, "tag": tag, "rebase": rebase, "citest": citest, "merge": merge, "release": release,
         "staging": deploy("staging"), "prod": deploy("prod"), "done": end, "dry_guard": dry_guard,
         "ai_wait": ai_wait, "teams_failed": teams_failed}

if __name__ == "__main__":
    step, name, n, forced, run_id, dry, LOADER[0] = (sys.argv[1:] + [""] * 7)[:7]
    dry = "oui" if dry.strip().lower() in ("oui", "yes", "true", "1") else "non"
    proj = project_of(name)
    if not proj:
        fail(2, f"Projet inconnu : « {name} » (projets : {', '.join(x['short'] for x in projects()) or 'aucun'}).")
    buf = io.StringIO()
    try:
        try:
            with contextlib.redirect_stdout(buf) if step in CARTES else contextlib.nullcontext():
                STEPS[step](proj, n.strip().lstrip("#"), forced, run_id, dry)
        except RuntimeError as e:  # une commande gh ou git a échoué hors des cas prévus
            sys.stdout.write(buf.getvalue())
            fail(1, str(e))
        except SystemExit:  # un échec (fail) garde sa sortie telle quelle, sans carte
            sys.stdout.write(buf.getvalue())
            raise
        if step in CARTES:
            print(mep_carte(step, proj, load(run_id), dry, buf.getvalue().strip()))
    except SystemExit as e:  # échec : étape et raison gardées pour teams_failed (#59)
        if e.code and step not in ("teams_failed", "dry_guard"):  # dry_guard : renvoi voulu, pas un échec
            st = load(run_id)
            st["error"] = {"step": step, "msg": LAST[0][:300]}
            save(run_id, st)
        raise
