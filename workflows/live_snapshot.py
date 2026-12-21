"""Instantané « live » (toutes les minutes) : runs en cours ou récents, discussions récentes, déploiements du jour.

Entrée : aucune (déploiements lus chaque minute avec `gh api` et un ETag : GitHub répond 304 sans le décompter tant que rien ne change)
Sortie (stdout) : {generated_at, day, runs[], discussions[], deploys{staging{clé:run}, prod{clé:run}}, envs{…}, branch_envs{…}, warnings[texte]}
Clé = la version pour le dépôt principal (github.repo, ses MEP ont ticket et release dans le dataset team), « projet version »
pour les autres dépôts suivis (github.deploys : [{repo, label?, staging_workflow?, prod_workflow}]) ; run.project = ce projet,
run.by = le login GitHub de qui a lancé le déploiement (la page en fait l'auteur de la MEP s'il n'en a pas d'autre).
envs : avec le modèle deploy (models.deploy), ce qui occupe chaque env hors prod du réglage deploy, « dépôt|env » ->
{ref, tag, by, status, conclusion, start, end, url} du dernier run de son workflow dont le titre nomme l'env (mot
entier) ; ref = la branche déployée, ou la version (tag vrai) quand le titre en porte une et pas la branche.
Même format de runs et de discussions que office_snapshot.py, pour que la page les superpose.
branch_envs : avec le réglage env.workflow (le workflow GitHub qui construit l'env de branche d'une PR quand son label
est posé), « dépôt|branche » -> {status, conclusion, start, end, url, by} du dernier build de cette branche ; les runs
« skipped » ne comptent pas (le workflow démarre à chaque événement de la PR et ne construit qu'avec le label).
departs : le tableau des départs, [{repo, label, dev?, stg?, prd?}] dans l'ordre des dépôts suivis, chaque env =
{ref, tag, by, end, url} de son dernier déploiement réussi (DEV/STG : titre du workflow hors prod, PRD : workflow de prod) ;
urls : les adresses des envs du dépôt ({dev?, stg?, prd?}, réglage `urls` du dépôt dans github ou github.deploys), si connues ;
envs : les envs du dépôt (réglage `envs`, par exemple ["stg", "prd"] sans DEV), si le réglage les restreint : les autres ne sont pas relus.
warnings (#8) : déploiements non relus (gh absent, accès refusé…), republiés depuis la lecture précédente ; écrit aussi
sur stderr (run Kronn). Un 304 (rien n'a changé) n'en est pas un.
"""
import json, os as _os, re, subprocess, sys, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from _lib import CFG, TZ, ACTIVE, dumps, get, bureau_hidden, is_bureau_disc, run_row, disc_row, read_json
from _lecteurs import detail, menage
from _vars import run_vars

now = datetime.now(TZ)
# « 👁 Ce qu'il fait » au -1 (_lecteurs.py) : run.fait d'un poste du Support au travail (sous-workflow support_<poste>),
# ACTIONS SEULEMENT (ni phrase de l'agent, ni motif cherché : la demande vient d'un canal ouvert, données client possibles)
SP_POSTES = {v for k, v in (CFG.get("models") or {}).items() if k.startswith("support_") and v}
SP_PROJETS = {}


def support_fait(wf, r):
    """Ce que fait l'agent d'un poste du Support : compteur de Kronn et actions lues par le lecteur de son agent. Son
    journal est rangé sous le dossier du projet (partagé) : il doit citer l'heure du message de son fil (support.json)."""
    try:
        full = get(f"/workflows/{wf}/runs/{r['id']}") or r
        s = next((x for x in reversed(full.get("step_results") or []) if x.get("status") in ("Running", "WaitingQuota")
                  and (x.get("step_kind") == "Agent" or x.get("step_agent"))), None)
        if not s:
            return None
        try:
            sp = read_json(_os.path.join(_os.path.expanduser("~"), ".cache", "pixel-bureau", "support.json"))
        except (OSError, ValueError):
            sp = {}
        msg = ((sp.get("runs") or {}).get(full.get("parent_run_id") or "") or {}).get("msg")
        at = ((sp.get("threads") or {}).get(str(msg)) or {}).get("at") if msg else None
        if not SP_PROJETS:
            SP_PROJETS.update({p.get("id"): p.get("path") for p in get("/projects") or [] if isinstance(p, dict)} or {"": None})
        ws = full.get("workspace_path") or SP_PROJETS.get(full.get("project_id"))
        f = detail(s, ws, run=full, indice=at or "Demande arrivée sur le canal", texte=False)
        return f
    except Exception as e:  # le live passe avant « Ce qu'il fait »
        print(f"support : ce qu'il fait illisible ({type(e).__name__} {str(e)[:120]})", file=sys.stderr)
        return None
day_start = now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)
since = day_start.isoformat().replace("+00:00", "Z")
recent = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat().replace("+00:00", "Z")


runs = []
for wf in get("/workflows"):
    # un workflow désactivé garde ses runs : couper un cron n'arrête pas son passage en cours (la file de la revue, 2e)
    if bureau_hidden(wf):  # sauf les crons du Bureau incarnés au RDC (Angela, temps_ia)
        continue
    lr = wf.get("last_run") or {}
    if lr.get("status") not in ACTIVE and (lr.get("started_at") or "") < recent and (lr.get("finished_at") or "") < recent:
        continue
    for r in get(f"/workflows/{wf['id']}/runs?limit=5"):
        if (r.get("started_at") or "") < since:
            continue
        if r.get("status") not in ACTIVE and (r.get("finished_at") or "") < recent:
            continue
        runs.append(run_row(wf, r))
        runs[-1]["vars"] = run_vars(wf, r, runs[-1]["vars"])  # Kronn ne les rend plus (_vars.py)
        if wf["id"] in SP_POSTES and r.get("status") in ACTIVE:
            f = support_fait(wf["id"], r)
            if f:
                runs[-1]["fait"] = f
if SP_POSTES:
    menage()

discs = [disc_row(d) for d in get("/discussions?page=1&per_page=20")
         if d["updated_at"] >= since and not d.get("archived") and not is_bureau_disc(d)]

VER = re.compile(r"(\d+\.\d+\.\d+)")
# Déploiements staging/prod : derniers runs des workflows de déploiement GitHub Actions, relus à chaque passage. La
# requête est conditionnelle (If-None-Match) : tant que rien ne bouge, GitHub répond 304 sans la compter dans la limite
# d'appels. Les runs et leur ETag sont gardés hors du dépôt, puis republiés tels quels sur un 304 ou une erreur.
DEPLOY_CACHE = _os.path.join(_os.path.expanduser("~"), ".cache", "pixel-bureau", "deploys.json")
FAILED = []  # (dépôt, workflow, raison) des lectures en échec, remplie par les lectures parallèles


def targets():
    """[(projet, dépôt, environnement, workflow)] à suivre : le dépôt principal (projet vide), puis github.deploys."""
    g = CFG.get("github") or {}
    repos = ([("", g["repo"], g.get("staging_workflow"), g.get("prod_workflow"))] if g.get("repo") else []) + [
        (d.get("label") or d["repo"].split("/")[-1].replace("front_", ""), d["repo"], d.get("staging_workflow"), d.get("prod_workflow"))
        for d in g.get("deploys") or [] if d.get("repo") and d["repo"] != g.get("repo")]
    out = [(label, repo, env, wf) for label, repo, st, pr in repos for env, wf in (("staging", st), ("prod", pr)) if wf]
    # déployer la branche d'une PR (modèle deploy) : le workflow hors prod de chaque dépôt réglé, s'il n'est pas déjà lu
    seen = {(r, w) for _, r, _, w in out}
    out += [("", r, "nonprod", w) for r, w in DEPLOY.items() if (r, w) not in seen]
    out += [("", r, "branch", w) for r, w in BRANCH_ENV.items() if (r, w) not in seen]
    return out


def branch_env_targets():
    """{dépôt: workflow} de l'env de branche : env.workflow sur les dépôts du bouton (launch.env.repos, sinon env.repos,
    sinon le principal, comme assemble.env_repos) ; {} sans ce réglage ni bouton."""
    wf, own = (CFG.get("env") or {}).get("workflow"), (CFG.get("launch") or {}).get("env")
    if not isinstance(wf, str) or not wf or not (own or (CFG.get("models") or {}).get("env")):
        return {}
    repos = (own.get("repos") if isinstance(own, dict) else None) or (CFG.get("env") or {}).get("repos") \
        or [r for r in [(CFG.get("github") or {}).get("repo")] if r]
    return {r: wf for r in repos if isinstance(r, str) and r}


def deploy_targets():
    """{dépôt: workflow} du réglage deploy (workflow, sinon le staging_workflow du dépôt) ; {} sans le modèle deploy."""
    if not (CFG.get("models") or {}).get("deploy"):
        return {}
    g = CFG.get("github") or {}
    staging = {d["repo"]: d.get("staging_workflow") for d in [g] + list(g.get("deploys") or []) if d.get("repo")}
    return {r: t.get("workflow") or staging.get(r) for r, t in ((CFG.get("deploy") or {}).get("repos") or {}).items()
            if isinstance(t, dict) and isinstance(t.get("envs"), dict) and (t.get("workflow") or staging.get(r))}


def gh_runs(repo, workflow, prev, per_page=10):
    """{runs, etag} : les per_page derniers runs du workflow (champs de « gh run list »). prev = la lecture précédente,
    rendue telle quelle si GitHub répond 304 (rien n'a changé) ou si la lecture échoue."""
    prev = prev if isinstance(prev, dict) else {"runs": [], "etag": None}
    cmd = ["gh", "api", "-i", f"repos/{repo}/actions/workflows/{workflow}/runs?per_page={per_page}"]
    if prev.get("etag") and all("branch" in r for r in prev.get("runs") or []):  # cache d'avant « branch » : relu en entier
        cmd[3:3] = ["-H", f"If-None-Match: {prev['etag']}"]
    try:  # gh sort en erreur sur un 304 : seule la ligne d'état compte
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        out = res.stdout.replace("\r\n", "\n")
        head, _, body = out.partition("\n\n")
        status = head.split("\n", 1)[0]
        if " 304" in status or "HTTP 304" in (res.stderr or ""):  # rien n'a changé : la lecture précédente reste
            return prev
        if " 200" not in status:  # erreur (pas d'accès, workflow inconnu…) : la lecture précédente reste, signalée
            FAILED.append((repo, workflow, status.strip()[:80] or (res.stderr or "").strip()[-120:] or f"gh : code {res.returncode}"))
            return prev
        etag = next((h.split(":", 1)[1].strip() for h in head.split("\n") if h.lower().startswith("etag:")), None)
        runs = [{"status": r.get("status"), "conclusion": r.get("conclusion"), "createdAt": r.get("created_at"),
                 "updatedAt": r.get("updated_at"), "displayTitle": r.get("display_title"), "url": r.get("html_url"),
                 "by": (r.get("triggering_actor") or r.get("actor") or {}).get("login"), "branch": r.get("head_branch")}
                for r in json.loads(body).get("workflow_runs") or []]
        return {"runs": runs, "etag": etag}
    except FileNotFoundError:
        FAILED.append((repo, workflow, "gh introuvable sur la machine"))
        return prev
    except Exception as e:
        FAILED.append((repo, workflow, str(e)[:120] or type(e).__name__))
        return prev


try:
    cache = read_json(DEPLOY_CACHE)
except (OSError, ValueError):
    cache = {}
DEPLOY = deploy_targets()
BRANCH_ENV = branch_env_targets()
TARGETS = targets()
READS = sorted({(t[1], t[3]) for t in TARGETS})  # un workflow lu une fois, même suivi deux fois
# env de branche : 30 runs, la plupart « skipped » (un par événement de chaque PR) ; hors prod : 20, pour retrouver DEV
# et STG du tableau des départs derrière une série de déploiements de branche
NONPROD = {(t[1], t[3]) for t in TARGETS if t[2] in ("staging", "nonprod")}
with ThreadPoolExecutor(max_workers=8) as pool:  # un dépôt lent ne retarde pas les autres
    reads = list(pool.map(lambda t: gh_runs(t[0], t[1], cache.get(t[0] + "|" + t[1]),
                                            30 if BRANCH_ENV.get(t[0]) == t[1] else 20 if t in NONPROD else 10), READS))
D = {t[0] + "|" + t[1]: r for t, r in zip(READS, reads)}
warnings = []
if FAILED:  # une ligne pour toutes les lectures en échec (gh absent : chaque workflow suivi échoue pareil)
    repo, workflow, why = FAILED[0]
    warnings.append(f"déploiements non relus ({len(FAILED)} workflow{'s' if len(FAILED) > 1 else ''}) : {repo} {workflow} : {why}"[:240])
    for repo, workflow, why in FAILED:
        print(f"live : déploiements de {repo} ({workflow}) non relus : {why}", file=sys.stderr)
try:  # cache seulement : un échec coûte une lecture complète au passage suivant, rien de faux n'est publié
    _os.makedirs(_os.path.dirname(DEPLOY_CACHE), exist_ok=True)
    with open(DEPLOY_CACHE, "w") as fh:
        json.dump(D, fh)
except OSError:
    pass


def by_tag(env):
    """Déploiements du jour d'un environnement, par version (« projet version » hors dépôt principal)."""
    out = {}
    for label, repo, e, wf in TARGETS:
        if e != env:
            continue
        for r in sorted(D[repo + "|" + wf]["runs"], key=lambda x: x.get("createdAt") or ""):
            m = VER.search(r.get("displayTitle") or "")
            if m and (r.get("createdAt") or "") >= since:
                out[(label + " " if label else "") + m.group(1)] = {
                    "status": r.get("status"), "conclusion": r.get("conclusion"), "start": r.get("createdAt"),
                    "end": r.get("updatedAt") if r.get("status") == "completed" else None, "url": r.get("url"),
                    "project": label or None, "repo": repo, "by": r.get("by")}
    return out


def occupants():
    """Ce qui occupe chaque env hors prod du réglage deploy : « dépôt|env » -> le dernier run qui le nomme."""
    out = {}
    for repo, wf in DEPLOY.items():
        runs = sorted(D[repo + "|" + wf]["runs"], key=lambda x: x.get("createdAt") or "", reverse=True)
        for env in ((CFG.get("deploy") or {}).get("repos") or {})[repo]["envs"]:
            r = next((x for x in runs if re.search(r"(?<![\w-])" + re.escape(env) + r"(?![\w-])",  # hors du nom de la branche
                                                   (x.get("displayTitle") or "").replace(x.get("branch") or "\0", " "), re.I)), None)
            if not r:
                continue
            title, branch, m = r.get("displayTitle") or "", r.get("branch") or "", VER.search(r.get("displayTitle") or "")
            tag = bool(m) and not (branch and branch in title)
            out[repo + "|" + env] = {"ref": m.group(1) if tag else branch or None, "tag": tag, "by": r.get("by"),
                                     "status": r.get("status"), "conclusion": r.get("conclusion"), "start": r.get("createdAt"),
                                     "end": r.get("updatedAt") if r.get("status") == "completed" else None, "url": r.get("url")}
    return out


# ---------- tableau des départs : ce qui tourne sur DEV, STG et PRD de chaque dépôt suivi ----------
DEPART_ENVS = (("dev", ("dev",)), ("stg", ("stg", "staging")))
# image de test, construite depuis un ticket sur la branche principale (« dev_DM-7712-2 », « Vdev-DM-7638 »)
TEST_TAG = re.compile(r"(?<![\w-])V?(\w*[_-]?[A-Za-z]+-\d+[\w-]*)")


def names_env(run, words):
    """Le titre du run nomme-t-il l'un de ces envs (mot entier, hors du nom de la branche) ?"""
    title = (run.get("displayTitle") or "").replace(run.get("branch") or "\0", " ")
    return any(re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", title, re.I) for w in words)


def deployed(run):
    """{ref, tag, by, end, url} d'un déploiement réussi : la version (tag vrai) quand le titre en porte une et pas la
    branche, sinon la branche, sinon l'image de test nommée dans le titre (tag vrai aussi)."""
    title, branch = run.get("displayTitle") or "", run.get("branch") or ""
    m = VER.search(title)
    if m and not (branch and branch in title):
        ref, tag = m.group(1), True
    elif branch and branch not in ("main", "master"):
        ref, tag = branch, False
    else:
        t = TEST_TAG.search(title.replace(branch or "\0", " "))
        ref, tag = (t.group(1), True) if t else (branch or None, False)
    return {"ref": ref, "tag": tag, "by": run.get("by"), "end": run.get("updatedAt"), "url": run.get("url")}


def env_urls(conf):
    """Les adresses DEV, STG et PRD d'un dépôt (réglage `urls`), en http(s) seulement."""
    u = conf.get("urls") if isinstance(conf.get("urls"), dict) else {}
    return {e: u[e] for e in ("dev", "stg", "prd") if isinstance(u.get(e), str) and re.match(r"https?://", u[e])}


ALL_ENVS = ("dev", "stg", "prd")


def env_list(conf):
    """Les envs d'un dépôt (réglage `envs`), dans l'ordre DEV, STG, PRD ; les trois sans réglage."""
    e = conf.get("envs")
    return tuple(x for x in ALL_ENVS if x in e) if isinstance(e, list) else ALL_ENVS


def departs():
    """[{repo, label, dev?, stg?, prd?}] dans l'ordre des dépôts suivis : le dernier déploiement réussi de chaque env
    (un essai annulé ou en échec ne change pas ce qui tourne). PRD : le workflow de prod, une version dans le titre."""
    g, out = CFG.get("github") or {}, []
    rows = ([(g["repo"], "", g.get("staging_workflow"), g.get("prod_workflow"), env_urls(g), env_list(g))] if g.get("repo") else []) + [
        (d["repo"], d.get("label") or "", d.get("staging_workflow"), d.get("prod_workflow"), env_urls(d), env_list(d))
        for d in g.get("deploys") or [] if d.get("repo") and d["repo"] != g.get("repo")]
    for repo, label, st, pr, urls, has in rows:
        row = {"repo": repo, "label": label or repo.split("/")[-1].replace("front_", "")}
        if urls:
            row["urls"] = urls
        if has != ALL_ENVS:
            row["envs"] = list(has)
        ok = lambda wf: sorted((r for r in D.get(repo + "|" + (wf or ""), {}).get("runs") or []
                                if r.get("status") == "completed" and r.get("conclusion") == "success"),
                               key=lambda x: x.get("createdAt") or "", reverse=True)
        for env, words in DEPART_ENVS:
            if env not in has:
                continue
            r = next((x for x in ok(DEPLOY.get(repo) or st) if names_env(x, words)), None)
            if r:
                row[env] = deployed(r)
        r = "prd" in has and next((x for x in ok(pr) if VER.search(x.get("displayTitle") or "")), None)
        if r:
            row["prd"] = dict(deployed(r), ref=VER.search(r["displayTitle"]).group(1), tag=True)
        out.append(row)
    return out


def branch_envs():
    """Dernier build de l'env de branche de chaque branche : « dépôt|branche » -> run, hors runs « skipped »."""
    out = {}
    for repo, wf in BRANCH_ENV.items():
        for r in sorted(D[repo + "|" + wf]["runs"], key=lambda x: x.get("createdAt") or ""):  # le plus récent l'emporte
            if r.get("conclusion") == "skipped" or not r.get("branch"):
                continue
            out[repo + "|" + r["branch"]] = {"status": r.get("status"), "conclusion": r.get("conclusion"), "start": r.get("createdAt"),
                                             "end": r.get("updatedAt") if r.get("status") == "completed" else None,
                                             "url": r.get("url"), "by": r.get("by")}
    return out


# ---------- quota des fournisseurs (le Balrog du RDC) ----------
QUOTA_CACHE = _os.path.join(_os.path.expanduser("~"), ".cache", "pixel-bureau", "quotas.json")


def quotas():
    """Blocages de quota du jour, par fournisseur : [{provider, from, to, reset_at}], to à None tant qu'il dure. Kronn ne
    dit que l'état du moment (bloqué ou non, heure de retour annoncée) : le début et la fin sont datés ici, d'un passage
    à l'autre (cache). Un Kronn d'avant la route (404) : rien, sans avertissement."""
    at, day = datetime.now(timezone.utc).isoformat(), now.strftime("%Y-%m-%d")
    try:
        prev = read_json(QUOTA_CACHE)
    except (OSError, ValueError):
        prev = {}
    # un blocage fini hier ne se rejoue pas aujourd'hui ; celui qui dure encore est gardé
    blocks = [b for b in prev.get("blocks") or [] if prev.get("day") == day or not b.get("to")]
    try:
        states = get("/orchestration/provider-quotas", timeout=10) or []
    except urllib.error.HTTPError as e:
        if e.code != 404:
            warnings.append(f"quota des fournisseurs non relu : HTTP {e.code}")
            print(f"live : quota des fournisseurs non relu : {e}", file=sys.stderr)
        return blocks
    except (OSError, ValueError) as e:
        warnings.append(f"quota des fournisseurs non relu : {e}"[:240])
        print(f"live : quota des fournisseurs non relu : {e}", file=sys.stderr)
        return blocks
    for st in states:
        name = st.get("provider")
        cur = next((b for b in blocks if b["provider"] == name and not b.get("to")), None)
        if st.get("blocked") and cur:
            cur["reset_at"] = st.get("reset_at") or cur.get("reset_at")
        elif st.get("blocked"):
            blocks.append({"provider": name, "from": at, "to": None, "reset_at": st.get("reset_at")})
        elif cur:
            cur["to"] = at
    blocks = blocks[-20:]
    try:
        _os.makedirs(_os.path.dirname(QUOTA_CACHE), exist_ok=True)
        with open(QUOTA_CACHE, "w") as fh:
            json.dump({"day": day, "blocks": blocks}, fh)
    except OSError:
        pass
    return blocks


print(dumps({"generated_at": datetime.now(timezone.utc).isoformat(), "day": now.strftime("%Y-%m-%d"),
             "runs": runs, "discussions": discs,
             "deploys": {"staging": by_tag("staging"), "prod": by_tag("prod")}, "envs": occupants(), "branch_envs": branch_envs(), "departs": departs(), "quotas": quotas(), "warnings": warnings}))
