"""PR depuis le Bureau : la remettre à jour de sa base (#74) et corriger ses commentaires de review (#75).

Remettre à jour (page action « bureau-rebase ») : rebase sans squash, push protégé, CI relancée.

Sous-commandes (python3 pr_update.py <étape> <dépôt owner/name> <n° de PR> <id du run>) :
  prepare  PR ouverte et pas d'un fork ; copie du dépôt sous ~/.cache/pixel-bureau/pr/repos (clone partiel, gardé), puis
           un dossier de travail par run (worktree détaché sur la tête de la PR) sous ~/.cache/pixel-bureau/pr/work/<run>.
  rebase   rebase sur la base de la PR, commits gardés tels quels. Déjà à jour : rien à faire. Conflit : le rebase reste
           en cours pour l'agent qui le résout, code 3 (renvoi vers resolve).
  verify   après l'agent : plus de rebase en cours ni de marqueur de conflit (sinon code 4) ; résumé de la résolution.
  check    après un conflit seulement : les contrôles du dépôt (voir checks_of), dépendances reliées depuis ton dossier
           local du dépôt s'il est un projet Kronn ; leur résultat part dans la validation, jamais bloquant.
  push     push protégé (--force-with-lease sur la tête lue au départ), label de CI retiré puis reposé, dossier de travail
           retiré, cron office relancé (l'Œil). Rien de nouveau : rien poussé.
  done     fin du chemin sans conflit (message seulement).
  abort    rebase abandonné et dossier de travail retiré : rien poussé.
Corriger les commentaires d'une PR (#75, page action « bureau-fixpr ») :
  fix_prepare  fils de review non résolus (aucun : code 9, renvoi vers la fin), dossier de travail, dépendances reliées
               depuis ton dossier local du dépôt, contexte de l'agent (.bureau-fix.json, jamais commité), version de
               la passe (voir version_of).
  fix_check    après l'agent : les contrôles du dépôt (voir checks_of) sur les fichiers de la PR ; une commande rouge
               est relancée sur la tête de la PR d'avant les corrections (déjà rouge pareil : rien de nouveau) ; le
               verdict part en tête de la validation, jamais bloquant.
  fix_diff     après l'agent : verdict des contrôles, fichiers changés, diff et réponse prévue à chaque fil, pour la
               validation (rien : code 9).
  fix_push     validé : commit signé (-s, message de l'agent), push protégé, une réponse dans chaque fil (résolu s'il est
               corrigé), signée en pied (voir signe : agent, modèle et « Version N », 4e et 5e arguments), bloc
               « Corrections de review » (et le compteur des versions) dans la description de la PR, CI relancée, review
               redemandée à chaque reviewer humain (voir reviewers) quand du code est poussé ; cron office relancé (l'Œil)
               dès que quelque chose est posté.
  fix_jira_cle après fix_push : le chemin REST du ticket Jira de la PR (clé dans son titre, sinon sa branche) ; rien de
               posté ou pas de clé : code 3 (renvoi vers la fin).
  fix_jira_num le numéro à écrire dans le champ de version du ticket (jira.review_version_field) : le plus grand de
               celui de cette passe et de celui déjà posé (stdin : le ticket lu par l'API), il ne redescend jamais.
  fix_jira_txt le commentaire de traçabilité du ticket : version, PR, fils traités, commit.
  fix_abort    « Changements » à la gate : ton message (stdin) gardé dans l'état du run (retour_humain) pour la mémoire
               du soir (workflows/memoire.py), puis abort.
Le poste 💬 retours de la chaîne d'implémentation (impl_retours.json) enchaîne fix_prepare, fix_check, fix_diff et fix_push
sans la gate : la PR lui arrive en « dépôt#n » (sortie de chaine.py retours_pr), le n° de PR passé à « - ».
Codes : 2 réglage ou PR refusés, 3 conflit ou pas de ticket (renvoi), 4 conflit non résolu, 5 push refusé, 9 rien à faire (renvoi), 1 autre échec.
"""
import datetime, difflib, glob, hashlib, json, os, re, shutil, stat, subprocess, sys, time
from _lib import CFG, fil_col, get, read_json, refresh, write_json, write_text
from _checks import check_run
from _memoire import MEM_TITRE, memoire_texte
from _ia import coauteur_ia, marque_ia, sans_coauteur_ia

HOME = os.path.expanduser("~/.cache/pixel-bureau/pr")
GH = CFG.get("github") or {}
DEPS = ("vendor", "node_modules")  # dépendances non versionnées, reliées depuis ton dossier local du dépôt pour le contrôle


def read_nofollow(path):
    """Texte d'un fichier ordinaire lu sans suivre de lien symbolique (SRV-02) ; un lien, un tube ou un dossier : OSError,
    comme un fichier absent (même garde dans retours_snapshot.progress)."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with open(fd, encoding="utf-8") as f:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(f"{path} : pas un fichier ordinaire")
        return f.read()


def lit(work, name):
    """Un fichier d'échange avec l'agent (.bureau-*, à la racine du dossier de travail), lu sans suivre de lien (SRV-02) :
    un lien posé par la PR ou par l'agent ne fait jamais lire un fichier hors du dossier (OSError, comme absent)."""
    path = os.path.join(work, name)
    if os.path.realpath(path) != os.path.join(os.path.realpath(work), name):
        raise OSError(f"{name} : lien symbolique refusé")
    return read_nofollow(path)


def fail(code, msg):
    print(msg)
    sys.exit(code)


def run(*cmd, cwd=None, check=True, timeout=600, env=None):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:3])} : {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def state_path(run_id):
    return os.path.join(HOME, "runs", re.sub(r"[^\w-]", "", run_id) + ".json")


def load(run_id):
    try:
        return read_json(state_path(run_id))
    except (OSError, ValueError):
        fail(1, "État du run introuvable : l'étape prepare n'a pas tourné.")


def save(run_id, st):
    os.makedirs(os.path.dirname(state_path(run_id)), exist_ok=True)
    write_json(state_path(run_id), st)


def ci_label(repo):
    """Label qui relance la CI du dépôt : github.ci_labels, sinon celui de ses réglages de mise en prod (mep.ci_label)."""
    labels = GH.get("ci_labels") or {}
    if repo in labels:
        return labels[repo] or ""
    for d in [GH] + list(GH.get("deploys") or []):
        if (d.get("repo") or "").lower() == repo.lower():
            return ((d.get("mep") or {}).get("ci_label")) or ""
    return ""


def local_checkout(repo):
    """Ton dossier local du dépôt, s'il est un projet Kronn (remote origin = le dépôt), pour ses dépendances ; sinon None."""
    try:
        projects = get("/projects")
    except Exception:  # noqa: BLE001 : Kronn injoignable, le contrôle tourne sans les dépendances
        return None
    for p in projects or []:
        path = p.get("path") or ""
        if not os.path.isdir(os.path.join(path, ".git")):
            continue
        url = subprocess.run(["git", "-C", path, "remote", "get-url", "origin"], capture_output=True, text=True).stdout
        if re.search(r"[:/]" + re.escape(repo) + r"(\.git)?\s*$", url, re.I):
            return path
    return None


def link_deps(src, dst):
    """Relie vendor et node_modules de ton dossier local (3 niveaux au plus) dans le dossier de travail ; liste des liens."""
    linked = []
    for depth in ("", "*/", "*/*/", "*/*/*/"):
        for d in DEPS:
            for path in glob.glob(os.path.join(src, depth + d)):
                rel = os.path.relpath(path, src)
                if "node_modules" in rel.split(os.sep)[:-1] or "vendor" in rel.split(os.sep)[:-1]:
                    continue
                target = os.path.join(dst, rel)
                if os.path.isdir(path) and not os.path.lexists(target) and os.path.isdir(os.path.dirname(target)):
                    os.symlink(path, target)
                    linked.append(rel)
    return linked


def prune(clone):
    """Dossiers de travail de plus d'un jour retirés (runs refusés ou interrompus)."""
    for path in glob.glob(os.path.join(HOME, "work", "*")):
        if time.time() - os.path.getmtime(path) > 86400:
            subprocess.run(["git", "-C", clone, "worktree", "remove", "--force", path], capture_output=True)
            shutil.rmtree(path, ignore_errors=True)
    subprocess.run(["git", "-C", clone, "worktree", "prune"], capture_output=True)


def setup(repo, n, run_id):
    """PR ouverte et pas d'un fork, copie du dépôt en cache, dossier de travail de ce run ; l'état du run."""
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"\d+", n):
        fail(2, f"PR invalide : « {repo}#{n} ».")
    try:
        pr = json.loads(run("gh", "pr", "view", n, "-R", repo, "--json",
                            "number,title,state,headRefName,headRefOid,baseRefName,isCrossRepository,url,author,body,comments"))
    except (RuntimeError, ValueError) as e:
        fail(2, f"PR {repo}#{n} introuvable ({e}).")
    if pr.get("state") != "OPEN":
        fail(2, f"PR {repo}#{n} : état {pr.get('state')}, une PR ouverte est attendue.")
    if pr.get("isCrossRepository"):
        fail(2, f"PR {repo}#{n} : elle vient d'un fork, sa branche n'est pas poussable d'ici.")
    clone = os.path.join(HOME, "clones", repo.replace("/", "__"))
    if not os.path.isdir(os.path.join(clone, ".git")):
        os.makedirs(os.path.dirname(clone), exist_ok=True)
        run("gh", "repo", "clone", repo, clone)  # complet : Kronn 0.15.4 interdit à git de compléter un clone partiel
    run("git", "fetch", "--prune", "origin", cwd=clone)
    prune(clone)
    work = os.path.join(HOME, "work", re.sub(r"[^\w-]", "", run_id))
    subprocess.run(["git", "-C", clone, "worktree", "remove", "--force", work], capture_output=True)
    run("git", "worktree", "add", "--detach", work, f"origin/{pr['headRefName']}", cwd=clone)
    reserves = run("git", "ls-files", "--", ".bureau-*", cwd=work).splitlines()
    if reserves:  # SRV-02 : un fichier suivi (ou un lien) à la place d'un fichier d'échange ferait lire ou écrire ailleurs
        subprocess.run(["git", "-C", clone, "worktree", "remove", "--force", work], capture_output=True)
        shutil.rmtree(work, ignore_errors=True)
        fail(2, f"PR {repo}#{n} refusée : elle suit {', '.join(reserves[:5])}, des noms réservés aux fichiers d'échange du "
                f"Bureau (.bureau-*). Rien n'a été fait ; retire ces fichiers de la PR pour la relancer.")
    st = {"repo": repo, "pr": int(n), "title": pr["title"], "branch": pr["headRefName"], "base": pr["baseRefName"],
          "author": (pr.get("author") or {}).get("login"),
          "expected": run("git", "rev-parse", f"origin/{pr['headRefName']}", cwd=clone), "clone": clone, "work": work}
    common = run("git", "rev-parse", "--git-common-dir", cwd=work)
    common = common if os.path.isabs(common) else os.path.join(work, common)
    os.makedirs(os.path.join(common, "info"), exist_ok=True)
    with open(os.path.join(common, "info", "exclude"), "a", encoding="utf-8") as f:
        f.write("\n/.bureau-*\n")  # fichiers d'échange avec l'agent (résumé, réponses) : jamais commités
    save(run_id, st)
    # description et commentaires de la PR : pour le compteur des versions (version_of), jamais gardés dans l'état du run
    return dict(st, body=pr.get("body") or "", comments=[str((c or {}).get("body") or "") for c in pr.get("comments") or []])


def prepare(repo, n, run_id):
    st = setup(repo, n, run_id)
    work = st["work"]
    behind = run("git", "rev-list", "--count", f"HEAD..origin/{st['base']}", cwd=work)
    print(f"{repo}#{n} : {st['title']}\nBranche {st['branch']} sur {st['base']} : {behind} commit(s) de retard. Dossier de travail : {work}")


def rebase(repo, n, run_id):
    st = load(run_id)
    work, base = st["work"], st["base"]
    if run("git", "rev-list", "--count", f"HEAD..origin/{base}", cwd=work) == "0":
        print(f"Déjà à jour de {base} : rien à faire.")
        return
    count = run("git", "rev-list", "--count", f"origin/{base}..HEAD", cwd=work)
    env = dict(os.environ, GIT_EDITOR="true")  # auteurs gardés ; committer = l'identité git de la machine, comme un rebase à la main
    r = subprocess.run(["git", "rebase", f"origin/{base}"], cwd=work, capture_output=True, text=True, env=env)
    if r.returncode:
        files = run("git", "diff", "--name-only", "--diff-filter=U", cwd=work, check=False)
        st["conflict"] = True
        save(run_id, st)
        fail(3, f"Conflit en rejouant les {count} commit(s) de {st['branch']} sur {base} : "
                f"{', '.join(files.splitlines()) or 'fichiers inconnus'}. Résolution par l'agent, puis ta validation.")
    print(f"Rebase sans conflit : {count} commit(s) de {st['branch']} rejoués sur {base}, gardés tels quels.")


def in_rebase(work):
    git_dir = run("git", "rev-parse", "--git-dir", cwd=work)
    git_dir = git_dir if os.path.isabs(git_dir) else os.path.join(work, git_dir)
    return any(os.path.isdir(os.path.join(git_dir, d)) for d in ("rebase-merge", "rebase-apply"))


def verify(repo, n, run_id):
    st = load(run_id)
    work = st["work"]
    if in_rebase(work):
        fail(4, "Le rebase est toujours en cours : conflit non résolu par l'agent. Rien n'a été poussé.")
    marks = run("git", "grep", "-l", "-E", "^(<<<<<<<|>>>>>>>)( |$)", "HEAD", cwd=work, check=False)
    if marks.strip():
        fail(4, f"Marqueurs de conflit restés dans : {', '.join(marks.splitlines()[:5])}. Rien n'a été poussé.")
    note = os.path.join(work, ".bureau-resolution.md")
    try:
        summary = lit(work, ".bureau-resolution.md").strip()[:1500]
    except OSError:
        summary = ""
    if os.path.lexists(note):
        os.remove(note)
    count = run("git", "rev-list", "--count", f"origin/{st['base']}..HEAD", cwd=work)
    print(f"Conflit résolu : {count} commit(s) rejoués sur {st['base']}.\n\n{summary or '(pas de résumé de l’agent)'}")


def checks_of(repo):
    """Les contrôles du dépôt et d'où ils viennent : github.checks de ta config, sinon fix.checks du pack d'équipe, sinon
    ceux de la chaîne d'implémentation (impl.repos.<dépôt>.checks, règles puis tests, mêmes emplacements {worktree},
    {main}, {php}, {tests_php}…) ; ([], "") sans réglage."""
    for src, cmds in (("github.checks", GH.get("checks")), ("fix.checks", (CFG.get("fix") or {}).get("checks"))):
        own = next((v for k, v in (cmds or {}).items() if k.lower() == repo.lower()), None)
        if own:
            return ([own] if isinstance(own, (str, dict)) else list(own)), src
    conf = next((v for k, v in ((CFG.get("impl") or {}).get("repos") or {}).items() if k.lower() == repo.lower()), None) or {}
    c = conf.get("checks") or {}
    cmds = list(c.get("regles") or []) + list(c.get("tests") or [])
    return cmds, ("impl.repos" if cmds else "")


TOOLS = re.compile(r"\b(phpstan|phpunit|vitest|jest|eslint|stylelint|tsc|psalm|php-cs-fixer|(?:make|npm run|yarn|pnpm|composer) [\w:.-]+)")


def label(cmd):
    """Nom court d'une commande pour la validation et la PR : l'outil lancé (phpstan, vitest…), sinon la commande."""
    raw = cmd if isinstance(cmd, str) else cmd.get("cmd") or ""
    found = TOOLS.findall(raw)
    return found[-1] if found and len(raw) > 60 else raw[:60]


def pr_files(st):
    """Fichiers de la PR après les corrections (modifiés par rapport à sa base, ou nouveaux), sans les liens de dépendances."""
    work = st["work"]
    mb = run("git", "merge-base", f"origin/{st['base']}", "HEAD", cwd=work)
    out = run("git", "diff", "--name-only", mb, cwd=work).splitlines() + run("git", "ls-files", "--others", "--exclude-standard", cwd=work).splitlines()
    skip = set(st.get("linked") or [])
    return sorted({f for f in out if f and f not in skip and not f.startswith(".bureau-")})


def depart(st):
    """Copie de la tête de la PR d'avant le run (worktree détaché, dépendances reliées) pour relancer un contrôle rouge."""
    path = st["work"] + "-depart"
    if not os.path.exists(os.path.join(path, ".git")):
        shutil.rmtree(path, ignore_errors=True)
        if subprocess.run(["git", "-C", st["clone"], "worktree", "add", "--detach", path, st["expected"]], capture_output=True).returncode:
            return None
        if st.get("src"):
            link_deps(st["src"], path)
    return path


def controle(repo, st):
    """Les contrôles du dépôt sur la copie de travail : {cmd, verdict, tail} (cmd : les outils et leur source)."""
    cmds, src = checks_of(repo)
    if not cmds:
        return {"verdict": "non lancés par le Bureau (aucune commande pour ce dépôt : impl.repos.<dépôt>.checks, fix.checks ou github.checks)"}
    names = ", ".join(dict.fromkeys(label(c) for c in cmds)) + ("" if src in ("github.checks", "fix.checks") else f" · {src}")
    if not st.get("src") and any("{main}" in (c if isinstance(c, str) else c.get("cmd") or "") for c in cmds):
        return {"cmd": names, "verdict": "non lancés : ton dossier local du dépôt est inconnu de Kronn (les commandes ont besoin de {main})"}
    # l'étape check a 1800 s au plus (le maximum de Kronn) : une commande lancée juste avant la fin du budget peut encore
    # durer 600 s, d'où 1100 s de budget (1700 s au pire, avec la marge du reste de l'étape)
    r = check_run(cmds, pr_files(st), st["work"], st.get("src") or "", st["base"], depart=lambda: depart(st), budget=1100, timeout=600)
    lanc = [x for x in r["sorties"] if "saute" not in x]
    if not lanc:
        return {"cmd": names, "verdict": "rien à contrôler (aucun fichier concerné)"}
    rouges = [x for x in lanc if x["code"]]
    if rouges:
        verdict = f"en échec ❌ ({len(rouges)} sur {len(lanc)})" + (" ⏱ délai dépassé" if any(x["code"] == 124 for x in rouges) else "")
    else:
        verdict = "verts ✅" + (" (déjà rouge avant les corrections, rien de nouveau)" if any(x.get("deja_la") for x in lanc) else "")
    tail = "\n\n".join(f"$ {label(x['cmd'])}\n" + ("\n".join(x["nouveau"]) if x.get("nouveau") else
                                                  "\n".join(x["sortie"].strip().splitlines()[-12:])) for x in rouges)
    return {"cmd": names, "verdict": verdict, "tail": tail[-2400:]}


def check(repo, n, run_id):
    st = load(run_id)
    if not st.get("conflict") or not checks_of(repo)[0]:
        print("Pas de contrôle : " + ("aucun conflit." if not st.get("conflict") else f"aucune commande pour {repo} (impl.repos, fix.checks ou github.checks)."))
        return
    st["src"] = local_checkout(repo)
    linked = link_deps(st["src"], st["work"]) if st["src"] else []
    st["linked"] = linked
    save(run_id, st)
    c = controle(repo, st)
    deps = f" ; dépendances reliées depuis {st['src']} ({len(linked)})" if st["src"] else " ; dépendances absentes (dépôt local inconnu de Kronn)"
    print(f"Contrôles ({c.get('cmd', '')}) : {c['verdict']}{deps}.\n{c.get('tail', '')}"[:2500])


def cleanup(st):
    for path in (st["work"], st["work"] + "-depart"):
        subprocess.run(["git", "-C", st["clone"], "worktree", "remove", "--force", path], capture_output=True)
        shutil.rmtree(path, ignore_errors=True)


def push(repo, n, run_id):
    st = load(run_id)
    head = run("git", "rev-parse", "HEAD", cwd=st["work"])
    if head == st["expected"]:
        cleanup(st)
        print(f"{repo}#{n} déjà à jour de {st['base']} : rien poussé.")
        return
    r = subprocess.run(["git", "push", "--no-verify", f"--force-with-lease=refs/heads/{st['branch']}:{st['expected']}",
                        "origin", f"HEAD:refs/heads/{st['branch']}"], cwd=st["work"], capture_output=True, text=True)
    if r.returncode:
        fail(5, f"Push refusé : la branche {st['branch']} a bougé depuis le début du run (rien écrasé). {r.stderr.strip()[-200:]}")
    label, ci = ci_label(repo), ""
    if label:
        subprocess.run(["gh", "pr", "edit", n, "-R", repo, "--remove-label", label], capture_output=True)
        ok = subprocess.run(["gh", "pr", "edit", n, "-R", repo, "--add-label", label], capture_output=True).returncode == 0
        ci = f" Label {label} reposé : CI relancée." if ok else f" Label {label} non reposé (relance la CI à la main)."
    cleanup(st)
    print(f"{repo}#{n} à jour de {st['base']} ({head[:8]}), poussé.{ci}")
    refresh("office")  # l'Œil du RDC (cron office) la revoit tout de suite, sauf s'il tourne déjà ; jamais d'échec


def abort(repo, n, run_id):
    st = load(run_id)
    subprocess.run(["git", "rebase", "--abort"], cwd=st["work"], capture_output=True)
    cleanup(st)
    print(f"Rebase abandonné : rien poussé, {repo}#{n} reste en l'état.")


# ---------- corriger les commentaires d'une PR (#75, page action « bureau-fixpr ») ----------
THREADS_Q = ("query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){reviewThreads(first:100){nodes{"
             "id isResolved isOutdated path line comments(first:30){nodes{author{login __typename} authorAssociation body createdAt url}}}} "
             "reviews(last:50){nodes{id state body submittedAt author{login __typename} authorAssociation}} "
             "comments(last:100){nodes{id body createdAt author{login __typename} authorAssociation}}}}}")
# AI-03 : seuls ces comptes parlent à l'agent (voir fiable) ; les autres commentaires sont écartés par le script, comptés
FIABLES = ("OWNER", "MEMBER", "COLLABORATOR")


def equipe(moi=""):
    """Les logins GitHub dont les commentaires vont à l'agent même sans droit sur le dépôt : les personnes du roster
    (team_github, injecté au rendu ; en local, les people de la config) et toi (moi : ta revue), en minuscules."""
    logins = CFG.get("team_github") or [p.get("github") for p in CFG.get("people") or [] if isinstance(p, dict)]
    return {str(x).lower() for x in list(logins) + [moi] if x}


def fiable(c, garde):
    """AI-03 : un commentaire dont le texte peut aller à l'agent : son auteur a des droits sur le dépôt
    (authorAssociation OWNER, MEMBER, COLLABORATOR), est de l'équipe ou toi (garde, voir equipe) ; jamais une app GitHub
    (__typename Bot : Copilot, github-actions…, dont le texte peut reprendre celui d'un compte extérieur)."""
    who = c.get("author") or {}
    return who.get("__typename") != "Bot" and (c.get("authorAssociation") in FIABLES or str(who.get("login") or "").lower() in garde)


def pr_feedback(repo, n):
    """Ce que le fix relit de la PR, en une requête : ses fils de review, le corps de ses reviews, ses commentaires."""
    owner, name = repo.split("/", 1)
    raw = run("gh", "api", "graphql", "-f", "query=" + THREADS_Q, "-F", "o=" + owner, "-F", "r=" + name, "-F", "n=" + n)
    return ((json.loads(raw).get("data") or {}).get("repository") or {}).get("pullRequest") or {}


def deja(comments):
    """Le fil a déjà une réponse du Bureau (signée « Version N », voir bureau_version) : « Version N », et relance = quelqu'un a écrit depuis."""
    last = max((i for i, c in enumerate(comments) if bureau_version(c.get("body")) is not None), default=None)
    if last is None:
        return None, False
    return f"Version {bureau_version(comments[last].get('body'))}", any(c.get("author") != comments[last].get("author") for c in comments[last + 1:])


def threads(repo, n, resolved=False, pr=None, garde=None, ecartes=None):
    """Fils de review non résolus de la PR (resolved : tous) : [{id, kind « fil », path, line, outdated, resolved,
    deja_repondu (« Version N » de la dernière réponse du Bureau, ou None), relance (écrit depuis par un autre),
    comments: [{author, body}]}]. garde (AI-03, voir fiable) : les commentaires d'un compte extérieur sont retirés et
    comptés dans ecartes (fils non résolus seulement) ; un fil qui n'en garde aucun est retiré."""
    nodes = ((pr if pr is not None else pr_feedback(repo, n)).get("reviewThreads") or {}).get("nodes") or []
    out = []
    for t in nodes:
        if not resolved and t.get("isResolved"):
            continue
        nodes_c = (t.get("comments") or {}).get("nodes") or []
        if garde is not None:
            if ecartes is not None and not t.get("isResolved"):
                ecartes += [c for c in nodes_c if not fiable(c, garde)]
            nodes_c = [c for c in nodes_c if fiable(c, garde)]
            if not nodes_c:
                continue
        cs = [{"author": (c.get("author") or {}).get("login"), "body": c.get("body"), "url": c.get("url")} for c in nodes_c]
        v, relance = deja(cs)
        out.append({"id": t["id"], "kind": "fil", "path": t.get("path"), "line": t.get("line"), "outdated": t.get("isOutdated"),
                    "resolved": bool(t.get("isResolved")), "deja_repondu": v, "relance": relance, "comments": cs})
    return out


REVIEW_STATES = {"CHANGES_REQUESTED": "changements demandés", "COMMENTED": "commentaire de review"}


def generaux(pr, garde=None, ecartes=None):
    """Ce qui est dit hors des fils : le corps des reviews (changements demandés, commentaire) et les commentaires de la
    PR, sans les bots, postés après la dernière réponse générale du Bureau (« Version N » en tête : ce qui vient avant est
    déjà traité) ; [{id, kind « general », quoi, comments: [{author, body}]}], du plus ancien au plus récent. garde
    (AI-03, voir fiable) : ceux d'un compte extérieur sont écartés, comptés dans ecartes."""
    coms = ((pr.get("comments") or {}).get("nodes")) or []
    if garde is not None:  # un « Version N » d'un compte extérieur ne fait pas oublier ce qui précède
        coms = [c for c in coms if fiable(c, garde) or bureau_version(c.get("body")) is None]
    depuis = max((c.get("createdAt") or "" for c in coms if bureau_version(c.get("body")) is not None), default="")
    items = []
    for r in ((pr.get("reviews") or {}).get("nodes")) or []:
        items.append((r.get("submittedAt") or "", "review:" + str(r.get("id")), REVIEW_STATES.get(r.get("state")), r))
    for c in coms:
        items.append((c.get("createdAt") or "", "comment:" + str(c.get("id")), "commentaire de la PR", c))
    out = []
    for at, id_, quoi, x in sorted(items, key=lambda i: i[0]):
        body, who = str(x.get("body") or "").strip(), x.get("author") or {}
        if not quoi or not body or at <= depuis or who.get("__typename") == "Bot" or str(who.get("login") or "").endswith("[bot]"):
            continue
        if bureau_version(body) is not None:
            continue
        if garde is not None and not fiable(x, garde):
            if ecartes is not None:
                ecartes.append(x)
            continue
        out.append({"id": id_, "kind": "general", "quoi": quoi, "path": None, "line": None, "comments": [{"author": who.get("login"), "body": body}]})
    return out


def humain(who):
    """Un auteur GitHub qui n'est pas un bot (Copilot, github-actions…)."""
    login = str((who or {}).get("login") or "")
    return bool(login) and (who or {}).get("__typename") != "Bot" and not login.endswith("[bot]")


def reviewers(pr, exclus=()):
    """Les personnes à qui redemander une review après une passe poussée : qui a rendu une review (approuvée, changements
    demandés, commentaire, approbation retirée) ou écrit dans un fil, sans les bots ni les logins exclus (l'auteur de la
    PR, toi) ; dans l'ordre de leur première apparition."""
    out, skip = [], {str(x).lower() for x in exclus if x}
    whos = [r.get("author") for r in ((pr.get("reviews") or {}).get("nodes")) or [] if r.get("state") != "PENDING"]
    whos += [c.get("author") for t in ((pr.get("reviewThreads") or {}).get("nodes")) or [] for c in (t.get("comments") or {}).get("nodes") or []]
    for who in whos:
        login = str((who or {}).get("login") or "")
        if humain(who) and login.lower() not in skip and login not in out:
            out.append(login)
    return out


VERSION_MARK = re.compile(r"<!-- bureau-fix:version=(\d+) -->")
VERSION_HEAD = re.compile(r"^\W*Version\s+(\d+)\b", re.I)  # avant la signature : « **Version N** » en tête
SIGNE = "Corrections automatiques · Le Bureau"
VERSION_FOOT = re.compile(re.escape(SIGNE) + r"[^\n]*?·\s*Version\s+(\d+)\W*\Z")


def bureau_version(body):
    """Le n° de version d'une réponse du Bureau (signature en pied, ou « Version N » en tête des anciennes), sinon None."""
    body = str(body or "").strip()
    m = VERSION_FOOT.search(body) or VERSION_HEAD.match(body)
    return int(m.group(1)) if m else None


def version_of(st, ts):
    """Numéro de cette passe de corrections (passe n : Version n) : la dernière version comptée dans la description de
    la PR (bloc bureau-fix), ou le plus grand « Version N » d'une réponse ou d'un commentaire déjà posté (signature en
    pied, ou en tête : passes faites à la main ou d'avant la signature), plus un."""
    seen = [int(v) for v in VERSION_MARK.findall(st.get("body") or "")]
    texts = list(st.get("comments") or []) + [c.get("body") or "" for t in ts for c in t["comments"]]
    seen += [v for v in map(bureau_version, texts) if v is not None]
    return max(seen, default=0) + 1


def ignores(k):
    """AI-03 : rien ne disparaît en silence, la ligne qui dit combien de commentaires extérieurs ont été écartés."""
    return f"{k} commentaire(s) d'un compte extérieur ignoré(s)" if k else ""


def me():
    """Ton login GitHub (celui du jeton de gh), pour signaler à la validation une PR qui n'est pas la tienne ; inconnu : « »."""
    r = subprocess.run(["gh", "api", "user", "-q", ".login"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def checks_hint(repo, st):
    """Pour l'agent : les contrôles que le Bureau lancera après lui (checks_of), dossiers déjà remplis, pour qu'il vérifie
    avec les mêmes commandes que le verdict de la validation."""
    cmds, src = checks_of(repo)
    if not cmds:
        return "Contrôles du Bureau : aucun réglé pour ce dépôt ; lance ceux que décrit docs/AGENTS.md."
    lines = []
    for c in cmds:
        raw, sub = (c, "") if isinstance(c, str) else (c.get("cmd") or "", (c.get("subdir") or "").strip("/"))
        cmd = raw.replace("{worktree}", st["work"]).replace("{main}", st.get("src") or "{main}").replace("{base}", st["base"])
        lines.append(f"- `{cmd}`" + (f" (chemins relatifs au sous-dossier {sub}/)" if sub else ""))
    return ("Contrôles que le Bureau lancera après toi sur les fichiers de la PR (" + src + ") : lance les MÊMES sur ce que tu "
            "touches, en remplaçant {files}, {php}, {ts}, {tests}, {tests_php}, {tests_ts} par les fichiers concernés "
            "(séparés par une espace ; aucun fichier de ce type : saute la commande).\n" + "\n".join(lines))


def fix_prepare(repo, n, run_id):
    """Les fils non résolus (aucun : code 9, renvoi vers la fin), le dossier de travail et ses dépendances, le contexte de l'agent."""
    pr = pr_feedback(repo, n)
    moi, ecartes = me(), []
    garde = equipe(moi)  # AI-03 : seuls les commentaires de l'équipe et des comptes ayant des droits vont à l'agent
    tous = threads(repo, n, resolved=True, pr=pr, garde=garde, ecartes=ecartes)
    ts = [t for t in tous if not t["resolved"]]
    gs = generaux(pr, garde, ecartes)
    ign = ignores(len(ecartes))
    if not ts and not gs:
        fail(9, f"{repo}#{n} : aucun fil de review non résolu ni commentaire de review, rien à corriger." + (f" ({ign}.)" if ign else ""))
    st = setup(repo, n, run_id)
    st["ignores"] = len(ecartes)
    src = st["src"] = local_checkout(repo)
    st["linked"] = link_deps(src, st["work"]) if src else []
    st["comments"] = list(st.get("comments") or []) + [str(c.get("body") or "") for c in (pr.get("comments") or {}).get("nodes") or []]
    st["version"] = version_of(st, tous)
    write_text(os.path.join(st["work"], ".bureau-pr-body.md"), st.get("body") or "")  # pour l'agent : la description à corriger au besoin
    st["body_sha"] = hashlib.sha1((st.get("body") or "").encode()).hexdigest()  # changée sur GitHub pendant le run : pas réécrite
    for k in ("body", "comments"):
        st.pop(k, None)
    st["threads"] = [t["id"] for t in ts]
    st["generaux"] = [{"id": g["id"], "quoi": g["quoi"], "who": g["comments"][0]["author"], "text": g["comments"][0]["body"][:160]} for g in gs]
    st["me"] = moi
    st["reviewers"] = reviewers(pr, (st.get("author"), st["me"]))
    # le Kanban du 3e étage (retours_snapshot.py) : chaque fil en bref, gardé après le dossier de travail
    st["fils"] = [{"id": t["id"], "path": t.get("path"), "line": t.get("line"), "who": (t["comments"][0] if t["comments"] else {}).get("author"),
                   "text": str((t["comments"][0] if t["comments"] else {}).get("body") or "").strip()[:160],
                   "url": (t["comments"][0] if t["comments"] else {}).get("url")} for t in ts]
    save(run_id, st)
    write_json(os.path.join(st["work"], ".bureau-fix.json"), ts + gs)
    deps = f"dépendances reliées depuis {src}" if src else "sans dépendances (dossier local du dépôt inconnu de Kronn)"
    dj = sum(1 for t in ts if t["deja_repondu"] and not t["relance"])
    print(f"{repo}#{n} : {st['title']}\n{len(ts)} fil(s) de review non résolu(s)" + (f" (dont {dj} déjà répondu(s) par le Bureau, sans relance)" if dj else "")
          + (f", {len(gs)} commentaire(s) hors fil" if gs else "") + (f", {ign}" if ign else "") + f", branche {st['branch']} ; {deps}.\n"
          f"Passe de corrections : Version {st['version']}.\n\n" + checks_hint(repo, st)
          + ("\n\n## " + MEM_TITRE + "\n" + memoire_texte("correction") if memoire_texte("correction") else ""))


def fix_check(repo, n, run_id):
    """Après l'agent : les contrôles du dépôt sur la PR corrigée ; verdict gardé pour la validation et la PR."""
    st = load(run_id)
    st["check"] = controle(repo, st)
    save(run_id, st)
    c = st["check"]
    print(f"Contrôles ({c['cmd']}) : {c['verdict']}.\n{c.get('tail', '')}"[:2500] if c.get("cmd") else f"Pas de contrôle : {c['verdict']}.")


def check_line(st):
    c = st.get("check") or {}
    if not c:
        return ""
    return f"🧪 **Contrôles du Bureau** : {c['verdict']}" + (f" (`{c['cmd']}`)" if c.get("cmd") else "")


def versioned(st, reply):
    """La réponse postée, signée en pied comme la revue : agent et modèle de l'étape fix, « Version N » (la passe de
    corrections, voir version_of)."""
    reply = str(reply).strip()
    qui = " - ".join(x for x in (st.get("agent"), st.get("model")) if x)
    ver = f" · Version {st['version']}" if st.get("version") else ""
    return f"{reply}\n\n— 🤖 *{SIGNE}{f' ({qui})' if qui else ''}{ver}*"


def replies(st):
    try:
        out = json.loads(lit(st["work"], ".bureau-fix-replies.json"))
    except (OSError, ValueError):
        return []
    ids = set(st.get("threads", [])) | {g["id"] for g in st.get("generaux") or []}
    return [r for r in out if isinstance(r, dict) and r.get("thread") in ids and str(r.get("reply") or "").strip()]


DESC_MARK = re.compile(r"<!--\s*/?bureau-[\w:=-]*\s*-->")  # blocs de la description tenus par le Bureau (exigences, points…)


def sans_bloc(body):
    """La description sans le bloc « Corrections de review » (pr_body le repose à chaque passe)."""
    for a, b in ((START, END), OLD):
        body = re.sub(re.escape(a) + ".*?" + re.escape(b), "", body or "", flags=re.S)
    return body.strip()


def description(st):
    """La description de la PR corrigée par l'agent (.bureau-fix-description.md : un relecteur la demande, ou la passe en
    rend un passage faux), sans le bloc « Corrections de review » ; None sans fichier, vide ou inchangée, ou si un
    marqueur <!-- bureau-… --> a disparu ou bougé (st["desc_refus"] : la validation le dit, la description reste)."""
    try:
        new, old = sans_bloc(lit(st["work"], ".bureau-fix-description.md")), sans_bloc(lit(st["work"], ".bureau-pr-body.md"))
    except OSError:
        return None
    if not new or new == old:
        return None
    if DESC_MARK.findall(new) != DESC_MARK.findall(old):
        st["desc_refus"] = True
        return None
    return new


def a_resoudre(st):
    """Les fils que l'agent marque résolus sans rien changer (.bureau-fix-resolve.json, [{thread, why}]) : l'auteur de
    la remarque l'abandonne, ou la discussion l'a tranché ; seulement des fils non résolus au départ, pas déjà corrigés."""
    try:
        out = json.loads(lit(st["work"], ".bureau-fix-resolve.json"))
    except (OSError, ValueError):
        return []
    ids, res = set(st.get("threads", [])) - {r["thread"] for r in replies(st) if r.get("fixed")}, []
    for x in out if isinstance(out, list) else []:
        if isinstance(x, dict) and x.get("thread") in ids and x["thread"] not in {y["thread"] for y in res}:
            res.append({"thread": x["thread"], "why": re.sub(r"\s+", " ", str(x.get("why") or "")).strip()[:200]})
    return res


def declares(st):
    """Les fichiers nouveaux que l'agent a déclarés (.bureau-fix-new.txt, un chemin par ligne) : seuls ceux-là sont commités."""
    try:
        return {ln.strip().lstrip("./") for ln in lit(st["work"], ".bureau-fix-new.txt").splitlines() if ln.strip() and not ln.strip().startswith("#")}
    except OSError:
        return set()


def staged(st):
    """Ce que l'agent a changé : les fichiers suivis modifiés ou supprimés, et les nouveaux qu'il a déclarés ; un nouveau
    fichier non déclaré (cache, rapport de tests…) reste hors du commit, noté dans st["ecartes"]. La liste des fichiers."""
    work = st["work"]
    run("git", "add", "-u", cwd=work)
    linked, new = set(st.get("linked") or []), declares(st)
    ecartes = []
    for rel in run("git", "ls-files", "--others", "--exclude-standard", cwd=work).splitlines():
        if rel in linked or rel.startswith(".bureau-"):
            continue
        if rel in new:
            run("git", "add", "--", rel, cwd=work)
        else:
            ecartes.append(rel)
    st["ecartes"] = ecartes[:30]
    return run("git", "diff", "--cached", "--name-only", cwd=work).splitlines()


# la validation (gate) : du texte brut, lu dans une boîte de 240 px dans Kronn ; ce qui sert à décider tient dans les dix
# premières lignes (pastille, verdict, ce que fait chaque bouton, l'essentiel), le reste suit par sections « ── titre ── »
# que la page du Bureau reconnaît (gateFmt, 55-actions.js) : pastille colorée, diff rouge et vert, détails repliés
GATE_ORDRE = "⚠💬⏭✅☑·"  # ce qui demande l'attention d'abord
GATE_ETATS = {"⚠": "à trancher", "💬": "réponse(s) sans changement", "⏭": "laissé(s) de côté", "✅": "corrigé(s)",
              "☑": "résolu(s) sans changement", "·": "sans réponse"}
GATE_VUS = 5  # lignes de l'essentiel visibles, le reste dans les détails
GATE_DIFF = 3500  # caractères de diff montrés


def gate_phrase(txt, n=170):
    """La première phrase d'une réponse, sans son icône de section ni le markdown : une ligne de l'essentiel."""
    t = re.sub(r"\*\*|`", "", str(txt or "")).strip().split("\n")[0]
    t = re.sub(r"^\s*(✅|🧪|⏭️?|💬)\s*(Corrigé|Test|Laissé tel quel|Réponse)\s*:\s*", "", t).strip()
    m = re.search(r"[.!?](\s|$)", t[:n])
    t = t[:m.end()].strip() if m else t
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def gate_etat(r, hors_fil=False):
    """L'état d'un fil d'après la réponse prévue : corrigé, à trancher (deux avis), laissé de côté, ou réponse. Un
    commentaire hors fil n'a rien à résoudre (fixed toujours faux) : son « ✅ Corrigé » fait foi."""
    t = str(r.get("reply") or "")
    corrige = r.get("fixed") or hors_fil and t.lstrip().startswith("✅")
    return "✅" if corrige else "⚠" if "à trancher" in t else "⏭" if "⏭" in t else "💬"


def gate_items(st, rs, sol):
    """Chaque fil et commentaire hors fil, une ligne : [état, où, qui, phrase], dans l'ordre de GATE_ORDRE."""
    fils = {f["id"]: f for f in st.get("fils") or []}
    gens = {g["id"]: g for g in st.get("generaux") or []}
    court = lambda p: "/".join(str(p or "?").split("/")[-2:])  # noqa: E731
    out, vus = [], set()
    for r in rs:
        f, g = fils.get(r["thread"]), gens.get(r["thread"])
        ou_ = f"{court(f.get('path'))}:{f.get('line') or '·'}" if f else "hors fil"
        out.append([gate_etat(r, bool(g)), ou_, (f or g or {}).get("who") or "?", gate_phrase(r["reply"])])
        vus.add(r["thread"])
    for x in sol:
        f = fils.get(x["thread"], {})
        out.append(["☑", f"{court(f.get('path'))}:{f.get('line') or '·'}", f.get("who") or "?", x["why"] or "tranché dans le fil"])
        vus.add(x["thread"])
    for t in st.get("threads", []):
        if t not in vus:
            f = fils.get(t, {})
            out.append(["·", f"{court(f.get('path'))}:{f.get('line') or '·'}", f.get("who") or "?", "pas de réponse : rien à faire selon l'agent"])
    return sorted(out, key=lambda x: GATE_ORDRE.index(x[0]))


def gate_controles(c):
    v = str(c.get("verdict") or "")
    if v.startswith("en échec"):
        return "Contrôles " + v.replace(" ❌", "") + "."
    if v.startswith("verts"):
        return "Contrôles verts" + (", erreurs déjà là avant inchangées." if "déjà rouge" in v else ".")
    return "Rien à contrôler." if v.startswith("rien") else "Contrôles non lancés."


def gate_diff(work, files):
    """Le diff fichier par fichier, le plus gros d'abord, sans les en-têtes git ; ce qui dépasse GATE_DIFF est seulement listé."""
    stats = []
    for ln in run("git", "diff", "--cached", "--numstat", cwd=work).splitlines():
        a, d, f = (ln.split("\t") + ["", "", ""])[:3]
        if f:
            stats.append((f, int(a) if a.isdigit() else 0, int(d) if d.isdigit() else 0))
    stats.sort(key=lambda x: -(x[1] + x[2]))
    plus, moins = sum(x[1] for x in stats), sum(x[2] for x in stats)
    out, reste = [], GATE_DIFF
    for f, a, d in stats:
        out.append(f"{f}  +{a} −{d}")
        if reste <= 0:
            continue
        body = [ln for ln in run("git", "diff", "--cached", "-U2", "--", f, cwd=work).splitlines()
                if not ln.startswith(("diff --git", "index ", "--- ", "+++ ", "new file", "deleted file", "similarity", "rename "))]
        txt = "\n".join("  " + ln for ln in body)
        if len(txt) > reste:
            txt = txt[:reste].rsplit("\n", 1)[0] + "\n  (… coupé)"
        reste -= len(txt)
        out.append(txt)
    return f"{len(stats)} fichier(s), +{plus} −{moins}", "\n".join(out)


def fix_diff(repo, n, run_id):
    """Ce que la validation montre (voir GATE_ORDRE) ; rien changé ni répondu : code 9."""
    st = load(run_id)
    files, rs, desc, sol = staged(st), replies(st), description(st), a_resoudre(st)
    by = {r["thread"]: r["reply"] for r in rs}
    st["cols"] = {t: fil_col(by.get(t)) for t in st.get("threads", [])}  # la colonne de chaque fil, pour le Kanban du 3e étage
    st["reponses"] = {t: str(by[t])[:600] for t in st.get("threads", []) if by.get(t)}  # la réponse prévue, pour « Retours · bilan »
    save(run_id, st)
    if not files and not rs and not desc and not sol:
        cleanup(st)
        fail(9, "L'agent n'a rien changé ni rien répondu : rien à pousser.")
    try:
        summary = lit(st["work"], ".bureau-fix-summary.md").strip()[:1200]
    except OSError:
        summary = ""
    c = st.get("check") or {}
    items = gate_items(st, rs, sol)
    gids = {g["id"] for g in st.get("generaux") or []}
    nb = {k: sum(1 for x in items if x[0] == k) for k in GATE_ORDRE}
    warn = []
    if st.get("author") and st.get("me") and st["author"].lower() != st["me"].lower():
        warn.append(f"⚠ PR de {st['author']} : le commit et le push iront sur sa branche, signés de ton nom.")
    if st.get("ecartes"):
        warn.append("⚠ Fichiers nouveaux non déclarés, laissés hors du commit : " + ", ".join(st["ecartes"]))
    if st.get("desc_refus"):
        warn.append("⚠ Description proposée par l'agent écartée : un bloc tenu par le Bureau y a disparu ou bougé.")
    if st.get("ignores"):
        warn.append(f"🚫 {ignores(st['ignores'])} (ni membre ni collaborateur du dépôt) : jamais donnés à l'agent.")
    rouge, sans = str(c.get("verdict") or "").startswith("en échec"), not str(c.get("verdict") or "").startswith(("verts", "rien"))
    regarder = nb["⚠"] or nb["💬"] or nb["⏭"] or warn or (files and sans)
    pastille = "🔴 RISQUÉ" if rouge else "🟠 À REGARDER" if regarder else "🟢 PRÊT"
    compte = ", ".join(f"{nb[k]} {GATE_ETATS[k]}" for k in GATE_ORDRE if nb[k] and k != "·")
    qui = f"{len(st.get('threads', []))} fil(s)" + (f" et {len(gids)} commentaire(s) hors fil" if gids else "")
    out = [f"{pastille} · {repo}#{n}" + (f" · passe {st['version']}" if st.get("version") else ""),
           f"{qui} : {compte or 'rien à traiter'}. {gate_controles(c)}"]
    titre, corps = gate_diff(st["work"], files) if files else ("", "")
    # les puces sous le verdict (_gate.carte) : contrôles, fichiers, ce qui demande l'attention
    v = str(c.get("verdict") or "")
    tags = (["✓ contrôles verts"] if v.startswith("verts") else ["⚠ contrôles en échec"] if rouge else []) + ([titre] if titre else []) \
        + [f"⚠ {nb[k]} {GATE_ETATS[k]}" for k in "⚠⏭" if nb[k]] + ([f"{nb['💬']} {GATE_ETATS['💬']}"] if nb["💬"] else [])
    if tags:
        out.append("◦ " + " · ".join(tags))
    if warn:
        out += [""] + warn
    oui = (["commit signé, push"] if files else []) + ["une réponse par fil (résolu s'il est corrigé)"] \
        + (["description de la PR mise à jour"] if desc else []) + (["CI relancée"] if files else []) \
        + ([f"review redemandée à {', '.join('@' + x for x in st['reviewers'])}"] if files and st.get("reviewers") else [])
    out += ["", "▶ " + ("On pousse ces corrections ?" if files else "On poste ces réponses ?"),
            "  ✅ Approuver : " + ", ".join(oui),
            "  ✏️ Changements : ton commentaire repart à l'agent, rien n'est poussé",
            "  ⛔ Rejeter : rien n'est poussé ni posté",
            "", "── L'essentiel ──"]
    out += [f"{e} {o} · {w} : {t}" for e, o, w, t in items[:GATE_VUS]]
    if len(items) > GATE_VUS:
        out.append(f"+ {len(items) - GATE_VUS} autre(s), dans les détails")
    if files:
        out += ["", f"── Le changement · {titre} ──", "Commit : " + commit_message(st).splitlines()[0], corps]
    if desc:
        old = sans_bloc(lit(st["work"], ".bureau-pr-body.md"))
        dd = "\n".join("  " + ln for ln in difflib.unified_diff(old.splitlines(), desc.splitlines(), lineterm="", n=1)
                       if not ln.startswith(("---", "+++")))
        out += ["", "── Description de la PR, appliquée à l'approbation ──", dd[:3000]]
    out += ["", "── Détails ──", "Tous les fils :"] + [f"{e} {o} · {w} : {t}" for e, o, w, t in items]
    out += ["", f"Contrôles : {c.get('verdict') or 'aucun'}" + (f" ({c['cmd']})" if c.get("cmd") else "")]
    if c.get("tail") and rouge:
        out += ["  " + ln for ln in c["tail"][-800:].splitlines()]
    if st.get("version"):
        out.append(f"Version {st['version']} : dans la signature de chaque réponse, passe n° {st['version']} de corrections sur cette PR.")
    if summary:
        out += ["", "Résumé de l'agent :", summary]
    print("\n".join(out))


def commit_message(st):
    """Message de commit écrit par l'agent (.bureau-fix-commit.txt, conventions du dépôt), sinon un message par défaut."""
    try:
        msg = lit(st["work"], ".bureau-fix-commit.txt").strip()
    except OSError:
        msg = ""
    lines = msg.splitlines()
    if not lines or not lines[0].strip():
        return f"fix: retours de review de #{st['pr']}"
    return "\n".join([lines[0].strip()[:100]] + lines[1:])[:4000]


START, END = "<!-- bureau-fix:start -->", "<!-- bureau-fix:end -->"
OLD = ("<!-- kronn-fix:start -->", "<!-- kronn-fix:end -->")  # bloc de l'ancien workflow « Fix comments on Review »


def pr_body(body, st, rs, sha):
    """Description de la PR avec le bloc « Corrections de review » à jour : l'ancien bloc (le sien ou celui de l'ancien
    workflow) retiré, puis reposé en fin ; rejouable sans empiler."""
    for a, b in ((START, END), OLD):
        body = re.sub(re.escape(a) + ".*?" + re.escape(b), "", body or "", flags=re.S)
    try:
        summary = lit(st["work"], ".bureau-fix-summary.md").strip()[:1500]
    except OSError:
        summary = ""
    gids = {g["id"] for g in st.get("generaux") or []}
    fils = [r for r in rs if r["thread"] not in gids]
    fixed = sum(1 for r in fils if r.get("fixed"))
    lines = [f"- ✅ {fixed} fil(s) corrigé(s) et résolu(s) · ⏭️ {len(fils) - fixed} laissé(s) ouvert(s) avec une réponse"
             + (f" · 💬 {len(rs) - len(fils)} commentaire(s) hors fil, réponse en commentaire de la PR" if len(rs) > len(fils) else "")]
    if st.get("ignores"):
        lines.append(f"- 🚫 {ignores(st['ignores'])}")
    if sha:
        lines.append(f"- 📦 Commit {sha}")
    if check_line(st):
        lines.append("- " + check_line(st))
    ver = f" · Version {st['version']}" if st.get("version") else ""
    mark = f"<!-- bureau-fix:version={st['version']} -->\n" if st.get("version") else ""  # compteur des passes (version_of)
    blk = (START + "\n" + mark + "---\n### 🤖 Corrections de review" + ver + "\n\n" + (summary + "\n\n" if summary else "")
           + "\n".join(lines) + "\n" + END)
    body = body.rstrip()
    return (body + "\n\n" + blk) if body else blk


REPLY_Q = "mutation($t:ID!,$b:String!){addPullRequestReviewThreadReply(input:{pullRequestReviewThreadId:$t,body:$b}){comment{id}}}"
RESOLVE_Q = "mutation($t:ID!){resolveReviewThread(input:{threadId:$t}){thread{isResolved}}}"


def gh_ok(args, tries=2):
    """Un appel gh d'écriture, relancé une fois s'il échoue (réseau) : réussi ou non."""
    for i in range(tries):
        if subprocess.run(["gh", *args], capture_output=True).returncode == 0:
            return True
        if i + 1 < tries:
            time.sleep(2)
    return False


def fix_push(repo, n, run_id, agent="", model=""):
    """Validé : commit des corrections, push protégé, une réponse dans chaque fil (résolu s'il est corrigé), CI relancée.
    agent, model : ceux de l'étape fix (steps.fix.agent, steps.fix.model de Kronn), pour la signature des réponses."""
    st = load(run_id)
    st["agent"], st["model"] = agent.strip(), model.strip()
    work, files = st["work"], staged(st)
    pushed, sha = "", ""
    if files:
        msg = os.path.join(HOME, "runs", re.sub(r"[^\w-]", "", run_id) + ".msg")
        texte = commit_message(st) + "\n"
        if not coauteur_ia():  # github.ai_coauthor à false : le commit ne garde que toi, l'outil et le modèle vont dans la PR
            texte, vus = sans_coauteur_ia(texte)
            st["ia"] = vus or [(st["agent"], st["model"])]
        with open(msg, "w", encoding="utf-8") as f:
            f.write(texte)
        run("git", "commit", "--no-verify", "--signoff", "-F", msg, cwd=work)  # signé (DCO) avec ton identité git
        os.remove(msg)
        r = subprocess.run(["git", "push", "--no-verify", f"--force-with-lease=refs/heads/{st['branch']}:{st['expected']}",
                            "origin", f"HEAD:refs/heads/{st['branch']}"], cwd=work, capture_output=True, text=True)
        if r.returncode:
            fail(5, f"Push refusé : la branche {st['branch']} a bougé depuis le début du run (rien écrasé). {r.stderr.strip()[-200:]}")
        sha = run("git", "rev-parse", "--short", "HEAD", cwd=work)
        pushed = f"{len(files)} fichier(s) poussé(s) ({sha}). "
    done, failed, unresolved, rs = 0, 0, 0, replies(st)
    gens = {g["id"]: g for g in st.get("generaux") or []}
    for r in [r for r in rs if r["thread"] not in gens]:
        ok = gh_ok(["api", "graphql", "-f", "query=" + REPLY_Q, "-F", "t=" + r["thread"], "-f", "b=" + versioned(st, r["reply"])[:4000]])
        if ok and r.get("fixed") and not gh_ok(["api", "graphql", "-f", "query=" + RESOLVE_Q, "-F", "t=" + r["thread"]]):
            unresolved += 1
        done, failed = done + ok, failed + (not ok)
    sol = a_resoudre(st)
    tranches = sum(gh_ok(["api", "graphql", "-f", "query=" + RESOLVE_Q, "-F", "t=" + x["thread"]]) for x in sol)
    hors = [r for r in rs if r["thread"] in gens]
    if hors:  # les commentaires hors fil : une seule réponse, un commentaire de la PR qui cite chacun
        body = "\n\n".join(f"> **@{gens[r['thread']]['who']}** ({gens[r['thread']]['quoi']}) : "
                            + re.sub(r"\s+", " ", gens[r["thread"]]["text"])[:160] + "\n\n" + str(r["reply"]).strip() for r in hors)
        ok = gh_ok(["pr", "comment", n, "-R", repo, "--body", versioned(st, body)[:60000]])
        done, failed = done + (len(hors) if ok else 0), failed + (0 if ok else len(hors))
    label, ci = ci_label(repo), ""
    if label and files:
        subprocess.run(["gh", "pr", "edit", n, "-R", repo, "--remove-label", label], capture_output=True)
        ok = subprocess.run(["gh", "pr", "edit", n, "-R", repo, "--add-label", label], capture_output=True).returncode == 0
        ci = f" Label {label} reposé : CI relancée." if ok else f" Label {label} non reposé (relance la CI à la main)."
    revs = ""
    if files and st.get("reviewers"):  # nouveau code : chaque reviewer est sollicité de nouveau (approbation à redonner)
        ko = [x for x in st["reviewers"] if not gh_ok(["pr", "edit", n, "-R", repo, "--add-reviewer", x])]
        ok = [x for x in st["reviewers"] if x not in ko]
        revs = ((f" Review redemandée à {', '.join('@' + x for x in ok)}." if ok else "")
                + (f" Review non redemandée à {', '.join('@' + x for x in ko)} (à faire sur GitHub)." if ko else ""))
    desc, neuve = "", description(st)
    if files or done or neuve or tranches:  # description (celle de l'agent, validée) et bloc « Corrections de review », best-effort
        try:
            body = json.loads(run("gh", "pr", "view", n, "-R", repo, "--json", "body")).get("body") or ""
            garde = neuve and hashlib.sha1(body.encode()).hexdigest() != st.get("body_sha")  # changée pendant le run : la tienne gagne
            texte = pr_body(neuve if neuve and not garde else body, st, rs, sha)
            run("gh", "pr", "edit", n, "-R", repo, "--body", texte if coauteur_ia() else marque_ia(texte, st.get("ia") or []))
            desc = (" Description de la PR corrigée et mise à jour." if neuve and not garde else
                    " Description de la PR mise à jour (changée sur GitHub pendant le run : la proposition de l'agent n'est pas appliquée)."
                    if garde else " Description de la PR mise à jour.")
        except (RuntimeError, ValueError):
            desc = " Description de la PR non mise à jour."
    cleanup(st)
    if files or done or tranches:  # pour le ticket Jira (fix_jira_*) : ce qui a vraiment été posté
        st["posted"] = {"files": len(files), "replies": done, "sha": sha}
    save(run_id, st)
    print(f"{repo}#{n} : {pushed}{done} réponse(s) postée(s){f', {failed} en échec' if failed else ''}"
          f"{f', {unresolved} fil(s) corrigé(s) non marqué(s) résolu(s) (à faire sur GitHub)' if unresolved else ''}"
          f"{f', {tranches} fil(s) tranché(s) résolu(s) sans changement' if tranches else ''}.{desc}{ci}{revs}")
    if files or done or tranches:
        refresh("office")  # l'Œil du RDC (cron office) revoit la PR tout de suite, sauf s'il tourne déjà ; jamais d'échec


def fix_jira_cle(repo, n, run_id):
    """Le chemin REST du ticket de la PR (« /rest/api/2/issue/DM-12 »), sans retour à la ligne : l'entrée des appels Jira
    qui suivent. Rien de posté par fix_push, ou aucune clé du projet Jira dans le titre ni la branche : code 3."""
    st = load(run_id)
    if not st.get("posted"):
        fail(3, f"{repo}#{n} : rien de posté, le ticket Jira n'est pas touché.")
    proj = (CFG.get("jira") or {}).get("project") or r"[A-Z][A-Z0-9]+"
    key = next((m.group(0).upper() for x in (st.get("title"), st.get("branch"))
                for m in [re.search(r"\b(?:" + proj + r")-\d+\b", str(x or ""), re.I)] if m), None)
    if not key:
        fail(3, f"{repo}#{n} : pas de clé de ticket dans le titre ni la branche, le ticket Jira n'est pas touché.")
    st["ticket"] = key
    save(run_id, st)
    sys.stdout.write(f"/rest/api/2/issue/{key}")


def fix_jira_num(repo, n, run_id):
    """Le numéro à poser dans le champ de version du ticket (jira.review_version_field) : celui de cette passe, ou celui
    déjà posé s'il est plus grand (deux PR du même ticket ont chacune leur compteur) ; stdin : le ticket lu par l'API."""
    st = load(run_id)
    field = (CFG.get("jira") or {}).get("review_version_field") or ""
    try:
        cur = ((json.loads(sys.stdin.read() or "{}").get("fields") or {}).get(field))
    except ValueError:
        cur = None
    cur = int(cur) if isinstance(cur, (int, float)) else 0
    sys.stdout.write(str(max(cur, int(st.get("version") or 0))))


def fix_jira_txt(repo, n, run_id):
    """Le commentaire de traçabilité du ticket : version de la passe, PR, fils traités, commit."""
    st = load(run_id)
    p = st.get("posted") or {}
    quoi = [f"{p['replies']} réponse(s) postée(s)" if p.get("replies") else "",
            f"{p['files']} fichier(s) poussé(s) ({p['sha']})" if p.get("files") else ""]
    sys.stdout.write(f"🛠 Corrections de review · Version {st.get('version') or '?'} : {repo}#{n}, " + ", ".join(x for x in quoi if x) + ".")


def done(repo, n, run_id):
    st = load(run_id)
    print(f"Fin : {repo}#{n} ({st['branch']}) remise à jour de {st['base']}, sans conflit.")


def fix_abort(repo, n, run_id):
    """« Changements » à la gate de corriger : ton message (stdin) gardé dans l'état du run pour la mémoire du soir
    (workflows/memoire.py), puis abort."""
    retour = sys.stdin.read().strip()
    if retour and retour != "null":
        st = load(run_id)
        st["retour_humain"] = {"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "texte": retour[:4000],
                               "repo": repo, "pr": n}
        save(run_id, st)
    abort(repo, n, run_id)


def end(repo, n, run_id):
    print(f"Fin : {repo}#{n}, rien de plus à faire.")


STEPS = {"end": end, "prepare": prepare, "rebase": rebase, "verify": verify, "check": check, "push": push, "done": done, "abort": abort,
         "fix_prepare": fix_prepare, "fix_abort": fix_abort, "fix_check": fix_check, "fix_diff": fix_diff, "fix_push": fix_push,
         "fix_jira_cle": fix_jira_cle, "fix_jira_num": fix_jira_num, "fix_jira_txt": fix_jira_txt}

if __name__ == "__main__":
    step, repo, n, run_id, *extra = (sys.argv[1:] + [""] * 4)
    extra = extra[:2] if step == "fix_push" else []  # agent et modèle de l'étape fix, pour la signature
    if n.strip() in ("", "-") and "#" in repo:  # « dépôt#n » d'une seule sortie d'étape (poste 💬 retours de la chaîne)
        repo, n = repo.split("#", 1)
    if step not in STEPS:
        fail(2, f"Étape inconnue : « {step} ».")
    try:
        STEPS[step](repo.strip(), n.strip().lstrip("#"), run_id.strip(), *extra)
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        fail(1, str(e))
