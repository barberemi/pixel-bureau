"""Mise en prod d'une PR (#58, python3 -m unittest tests/test_mep.py) : workflows/mep.py étape par étape, avec un vrai git
(dépôt jetable et son remote nu) et un faux gh ; le modèle mep.json rendu pour une config à deux projets."""
import base64, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import templates  # noqa: E402
FIXTURE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
MEP = {"ci_workflow": "ci.yml", "ci_label": "ci-test", "staging_inputs": {"envchoice": "stg", "versionTag": "{tag}"},
       "prod_inputs": {"versionTag": "{tag}"}, "staging_url": "https://staging.example"}


def config(**extra):
    g = dict(FIXTURE["github"], mep=MEP, deploys=[{"repo": "dunder-mifflin/intranet", "prod_workflow": "deploy-production.yml",
                                                   "staging_workflow": "deploy-staging.yml", "mep": dict(MEP, ci_workflow="")},
                                                  {"repo": "dunder-mifflin/sans-mep", "prod_workflow": "x.yml"}])
    return dict(FIXTURE, github=g, jira=dict(FIXTURE.get("jira") or {}, project="DM"), **extra)


FAKE_GH = r'''#!PY
import json, os, subprocess, sys
from pathlib import Path
a = sys.argv[1:]
d = json.loads(Path(os.environ["FAKE_GH"]).read_text())
with open(os.environ["FAKE_GH"] + ".calls", "a") as fh:
    fh.write(json.dumps(a) + "\n")
if a[:2] == ["repo", "clone"]:  # le « dépôt GitHub » est le remote nu local
    sys.exit(subprocess.run(["git", "clone", d["remote"], a[3]], capture_output=True).returncode)
if a[:2] == ["pr", "view"] and a[-1] == "headRefOid":  # la tête vue par GitHub : le remote, en retard de d["lag"] lectures
    seen = Path(os.environ["FAKE_GH"] + ".calls").read_text().count('"headRefOid"]')
    sha = subprocess.run(["git", "--git-dir", d["remote"], "rev-parse", d["pr"]["headRefName"]], capture_output=True, text=True).stdout
    print(json.dumps({"headRefOid": "0" * 40 if seen <= d.get("lag", 0) else sha.strip()})); sys.exit(0)
if a[:2] == ["pr", "view"]:
    print(json.dumps(d["pr"])); sys.exit(0)
if a[:2] == ["pr", "list"]:
    print(json.dumps(d.get("list", {}).get(a[a.index("-R") + 1], []))); sys.exit(0)
if a[0] == "api" and a[1].endswith("releases/latest"):
    print(d["last"]); sys.exit(0)
if a[0] == "api" and a[1].endswith("/jobs"):  # les jobs d'un run de CI (d["jobs"] par id de run, sinon un job vert)
    rid = a[1].split("/runs/")[1].split("/")[0]
    print(json.dumps({"jobs": d.get("jobs", {}).get(rid) or [{"status": "completed", "conclusion": "success"}]})); sys.exit(0)
if a[0] == "api" and "/runs" in a[1] and "head_sha=" in a[1]:  # la CI du commit : ci_before avant le label, ci_after après
    calls = Path(os.environ["FAKE_GH"] + ".calls").read_text()
    after = '"--add-label"' in calls or calls.count("head_sha=") > d.get("ci_flip", 10 ** 6)
    # GitHub met un moment à créer le run du label : ci_lag lectures après le label, seul l'ancien run est encore là
    lag = '"--add-label"' in calls and calls.split('"--add-label"', 1)[1].count("head_sha=") <= d.get("ci_lag", 0)
    green = [{"id": 1, "status": "completed", "conclusion": d.get("conclusion", "success"), "created_at": "2099-01-01T00:00:00Z"}]
    runs = d.get("ci_before", []) if lag or not after else d.get("ci_before", []) * d.get("ci_keep", 0) + d.get("ci_after", green)
    print(json.dumps({"workflow_runs": runs})); sys.exit(0)
if a[0] == "api" and "/runs" in a[1]:
    print(json.dumps({"workflow_runs": d.get("runs") or [
        {"status": "completed", "conclusion": d.get("conclusion", "success"), "created_at": "2099-01-01T00:00:00Z", "display_title": "CD - Deploy stg Version: 2.4.1"},
        {"status": "completed", "conclusion": d.get("conclusion", "success"), "created_at": "2099-01-01T00:01:00Z", "display_title": "CD - Deploy V2.4.1 on PRODUCTION"}]}))
    sys.exit(0)
sys.exit(d.get("fail", {}).get(a[0] + " " + a[1], 0))
'''


class MepTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        for tool in ("git",):
            os.symlink(subprocess.run(["which", tool], capture_output=True, text=True).stdout.strip(), os.path.join(self.bin, tool))
        gh = os.path.join(self.bin, "gh")
        Path(gh).write_text(FAKE_GH.replace("#!PY", "#!" + sys.executable))
        os.chmod(gh, 0o755)
        # le dépôt « GitHub » : main avec un commit, la branche de la PR avec deux commits
        self.remote = os.path.join(self.tmp, "remote.git")
        work = os.path.join(self.tmp, "work")
        g = lambda *c, cwd=work: subprocess.run(["git", *c], cwd=cwd, capture_output=True, check=True, env=self.env())  # noqa: E731
        subprocess.run(["git", "init", "--bare", "-b", "main", self.remote], capture_output=True, check=True)
        subprocess.run(["git", "clone", self.remote, work], capture_output=True, check=True)
        Path(work, "a.txt").write_text("a\n"); g("add", "."); g("commit", "-m", "init"); g("push", "origin", "HEAD:main")
        g("checkout", "-b", "kronn/DM-7801")
        for i in (1, 2):
            Path(work, f"b{i}.txt").write_text(f"{i}\n"); g("add", "."); g("commit", "-m", f"wip {i}")
        g("push", "origin", "kronn/DM-7801")
        self.data = {"remote": self.remote, "last": "2.4.0", "pr": {"number": 16, "title": "fix(Articles): pagination des tags vide",
                     "body": "", "headRefName": "kronn/DM-7801", "baseRefName": "main", "state": "OPEN", "reviewDecision": "APPROVED",
                     "url": "https://github.com/dunder-mifflin/site-web/pull/16", "commits": [{}, {}]}}

    def env(self):
        return {"PATH": self.bin + os.pathsep + "/usr/bin:/bin", "HOME": self.tmp, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t", "MEP_POLL": "0"}

    def mep(self, step, project="site-web", pr="16", forced="", dry="non", stdin="", cfg=None, loader=""):
        Path(self.tmp, "gh.json").write_text(json.dumps(self.data))
        Path(self.tmp, "cfg.json").write_text(json.dumps(cfg or config()))
        env = dict(self.env(), BUREAU_CONFIG=os.path.join(self.tmp, "cfg.json"), FAKE_GH=os.path.join(self.tmp, "gh.json"))
        return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "mep.py"), step, project, pr, forced, "run-1", dry,
                               *([loader] if loader else [])],
                              input=stdin, capture_output=True, text=True, env=env, timeout=60)

    def calls(self):
        p = Path(self.tmp, "gh.json.calls")
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def test_full_run_rebases_squashes_and_deploys_with_project_inputs(self):
        r = self.mep("resolve")
        self.assertEqual((r.returncode, r.stdout), (0, "DM-7801"), r.stdout + r.stderr)  # ticket trouvé dans la branche
        r = self.mep("tag", stdin="Bug")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("`2.4.0` → **`2.4.1`**", r.stdout)  # Bug : correctif
        # la carte de la gate du début (docs/conventions/gates.md) : pastille, verdict, question, puis le détail d'avant
        head = r.stdout.splitlines()
        self.assertRegex(head[0], r"^(🟢 PRÊT|🟠 À REGARDER) · site-web#16 · mise en prod$")
        self.assertIn("Release 2.4.0 → 2.4.1", head[1])
        self.assertRegex(head[2], r"^◦ (✓|⚠) PR .+ · DM-7801 \(.+\) · 2\.4\.0 → 2\.4\.1$", "les puces sous le verdict")
        self.assertIn("▶ On lance la mise en prod ?", r.stdout.split("── L'essentiel ──")[0])
        self.assertLess(r.stdout.index("── La suite ──"), r.stdout.index("── Détails ──"))
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        log = subprocess.run(["git", "--git-dir", self.remote, "log", "--format=%s", "kronn/DM-7801"], capture_output=True, text=True).stdout.split("\n")
        self.assertEqual(log[:2], ["fix(Articles): pagination des tags vide", "init"], "deux commits squashés en un, au titre de la PR")
        for step in ("citest", "merge", "release", "staging", "prod"):
            r = self.mep(step)
            self.assertEqual(r.returncode, 0, step + " : " + r.stdout + r.stderr)
            if step != "release":  # une gate suit : sa carte en tête
                self.assertRegex(r.stdout.splitlines()[0], r"^(🟢|🟠) [^·]+ · site-web#16 · mise en prod$", step)
        c = self.calls()
        self.assertIn(["pr", "edit", "16", "-R", "dunder-mifflin/site-web", "--add-label", "ci-test"], c)
        self.assertIn(["release", "create", "2.4.1", "-R", "dunder-mifflin/site-web", "--target", "main", "--generate-notes", "--title", "2.4.1 - DM-7801"], c)
        self.assertIn(["workflow", "run", "deploy-staging.yml", "-R", "dunder-mifflin/site-web", "--ref", "main", "-f", "envchoice=stg", "-f", "versionTag=2.4.1"], c)
        self.assertIn(["workflow", "run", "deploy-production.yml", "-R", "dunder-mifflin/site-web", "--ref", "main", "-f", "versionTag=2.4.1"], c)
        self.assertIn("PR du ticket DM-7801", r.stdout)  # la liste lue par la gate de fin

    def test_label_waits_for_the_pushed_commit_to_be_the_pr_head(self):
        """#2055 : label posé 2 s après le push, GitHub voyait encore l'ancienne tête ; la CI a tourné sur l'ancien commit
        et l'attente sur le nouveau ne finissait pas. Le label attend que la PR pointe sur le commit poussé."""
        self.mep("resolve")
        self.mep("tag", stdin="Bug")
        self.mep("rebase")
        self.data["lag"] = 3
        r = self.mep("citest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c = [x for x in self.calls() if x[:2] in (["pr", "view"], ["pr", "edit"]) and x[-1] in ("headRefOid", "ci-test")]
        self.assertEqual([x[-1] for x in c], ["headRefOid"] * 4 + ["ci-test"] * 2, "label reposé après la 4e lecture, la bonne")
        self.assertNotIn("ne pointe toujours pas", r.stdout)
        self.data["lag"] = 100  # GitHub ne suit jamais : on n'attend pas plus de 2 min, le label part quand même
        Path(self.tmp, "gh.json.calls").unlink()  # sans CI sur le commit, comme avant le premier label
        r = self.mep("citest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ne pointe toujours pas", r.stdout)
        self.assertEqual(self.calls().count(["pr", "edit", "16", "-R", "dunder-mifflin/site-web", "--add-label", "ci-test"]), 1)

    def test_ready_branch_is_not_pushed_again_and_green_ci_is_not_relaunched(self):
        """Préparer la MEP (front_ai #10) laisse la PR à jour, en un commit, CI verte : la mise en prod ne repousse rien et ne
        relance pas 25 min de CI. Dès que la base bouge, le squash et le push reviennent."""
        git = lambda *c: subprocess.run(["git", "--git-dir", self.remote, *c], capture_output=True, text=True).stdout.strip()  # noqa: E731
        self.mep("resolve"); self.mep("tag", stdin="Bug"); self.mep("rebase")
        prepared = git("rev-parse", "kronn/DM-7801")
        Path(self.tmp, "gh.json.calls").unlink()
        self.data["ci_before"] = [{"id": 7, "status": "completed", "conclusion": "success", "created_at": "2099-01-01T00:00:00Z"}]
        self.mep("resolve"); self.mep("tag", stdin="Bug")
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Déjà prête", r.stdout)
        self.assertEqual(git("rev-parse", "kronn/DM-7801"), prepared, "rien repoussé")
        r = self.mep("citest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("déjà verte", r.stdout)
        self.assertFalse([c for c in self.calls() if c[:2] == ["pr", "edit"]], "label ni retiré ni reposé")
        # la base a bougé : la branche n'est plus prête
        work = os.path.join(self.tmp, "work")
        g = lambda *c: subprocess.run(["git", *c], cwd=work, capture_output=True, check=True, env=self.env())  # noqa: E731
        g("checkout", "main"); Path(work, "c.txt").write_text("c\n"); g("add", "."); g("commit", "-m", "autre PR"); g("push", "origin", "main")
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Déjà prête", r.stdout)
        self.assertEqual(git("rev-parse", "kronn/DM-7801^"), git("rev-parse", "main"), "reposée sur la nouvelle base")

    def test_ready_branch_still_cleans_the_pr_description(self):
        """Revue de l'export (front_ai #5) : une PR déjà prête sautait aussi le nettoyage de la description, et
        « Generated with Claude Code » restait, sans marque, alors que le squash l'aurait retirée."""
        cfg = config()
        cfg["github"]["ai_coauthor"] = False
        self.mep("resolve", cfg=cfg); self.mep("tag", stdin="Bug", cfg=cfg); self.mep("rebase", cfg=cfg)
        Path(self.tmp, "gh.json.calls").unlink()
        self.data["pr"]["body"] = "Ma description.\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"
        self.mep("resolve", cfg=cfg); self.mep("tag", stdin="Bug", cfg=cfg)
        r = self.mep("rebase", cfg=cfg)
        self.assertIn("Déjà prête", r.stdout)
        edit = next(c for c in self.calls() if c[:2] == ["pr", "edit"] and "--body" in c)
        self.assertEqual(edit[edit.index("--body") + 1], "Ma description.\n\n<!-- bureau-ia:Claude Code| -->\n")
        Path(self.tmp, "gh.json.calls").unlink()
        self.mep("rebase", cfg=cfg, dry="oui")
        self.assertFalse([c for c in self.calls() if c[:2] == ["pr", "edit"]], "simulation : description intacte")

    def test_ci_in_progress_is_awaited_and_a_skipped_run_does_not_count(self):
        self.mep("resolve"); self.mep("tag", stdin="Bug"); self.mep("rebase")
        Path(self.tmp, "gh.json.calls").unlink()
        self.data.update(ci_before=[{"id": 2, "status": "in_progress", "created_at": "2099-01-01T00:00:00Z"}], ci_flip=3)
        r = self.mep("citest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("déjà en cours", r.stdout)
        self.assertFalse([c for c in self.calls() if c[:2] == ["pr", "edit"]], "une CI en cours n'est pas relancée")
        # le run d'un autre label : vert, mais tous ses jobs sautés, il n'a rien testé
        Path(self.tmp, "gh.json.calls").unlink()
        self.data.update(ci_before=[{"id": 3, "status": "completed", "conclusion": "success", "created_at": "2099-01-01T00:00:00Z"}],
                         jobs={"3": [{"status": "completed", "conclusion": "skipped"}]}, ci_flip=10 ** 6)
        r = self.mep("citest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(["pr", "edit", "16", "-R", "dunder-mifflin/site-web", "--add-label", "ci-test"], self.calls())

    def test_relaunched_ci_is_not_read_on_the_old_failed_run(self):
        """Revue de l'export (front_ai #5) : une PR déjà prête garde son commit ; sa dernière CI a échoué (test instable),
        le label est reposé, mais tant que GitHub n'a pas créé le nouveau run, l'ancien échec arrêtait la mise en prod (❌)."""
        self.mep("resolve"); self.mep("tag", stdin="Bug"); self.mep("rebase")
        Path(self.tmp, "gh.json.calls").unlink()
        self.data.update(ci_before=[{"id": 5, "status": "completed", "conclusion": "failure", "created_at": "2000-01-01T00:00:00Z"}],
                         ci_lag=3, ci_keep=1)
        r = self.mep("citest")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(["pr", "edit", "16", "-R", "dunder-mifflin/site-web", "--add-label", "ci-test"], self.calls())
        self.assertIn("vert", r.stdout)

    def test_deploy_ignores_a_branch_named_after_the_tag(self):
        """Revue de l'export (front_ai #5) : « Branch: release/2.4.1 », fini, passait pour « Version: 2.4.1 », encore en cours,
        et la validation de la PRD arrivait avant la fin du bon STG."""
        for step, stdin in (("resolve", ""), ("tag", "Bug"), ("rebase", ""), ("merge", ""), ("release", "")):
            self.mep(step, stdin=stdin)
        run = lambda title, status, at: {"status": status, "conclusion": "success" if status == "completed" else None,  # noqa: E731
                                         "created_at": at, "display_title": title}
        self.data["runs"] = [run("CD - Deploy stg Version: 2.4.1", "in_progress", "2099-01-01T00:00:00Z"),
                             run("CD - Deploy stg Branch: release/2.4.1", "completed", "2099-01-01T00:05:00Z"),
                             run("CD - Deploy stg Branch: 2.4.1-fix", "completed", "2099-01-01T00:06:00Z")]
        self.assertEqual(self.mep("staging").returncode, 5, "le bon STG est encore en cours : on attend")
        for titre in ("CD - Deploy '2.4.1' to stg", "CD - FRONTIER deploy site V2.4.1 on stg"):
            self.data["runs"] = [run(titre, "completed", "2099-01-01T00:00:00Z")]
            self.assertEqual(self.mep("staging").returncode, 0, titre)

    def test_dev_before_stg_when_asked_and_only_where_there_is_a_dev(self):
        cfg = config()
        cfg["github"]["mep"] = dict(MEP, dev_inputs={"envchoice": "dev", "versionTag": "{tag}"})
        self.mep("resolve", stdin="oui", cfg=cfg)
        r = self.mep("tag", stdin="Bug", cfg=cfg)
        self.assertIn("DEV puis deploy-staging.yml", r.stdout)
        run = lambda title, at: {"status": "completed", "conclusion": "success", "created_at": at, "display_title": title}  # noqa: E731
        self.data["runs"] = [run("CD - Deploy stg Version: 2.4.1", "2099-01-01T00:00:00Z")]
        r = self.mep("release", cfg=cfg)
        self.assertEqual(r.returncode, 5, "le run STG du tag ne passe pas pour le DEV : " + r.stdout + r.stderr)
        self.data["runs"] = [run("CD - Deploy dev Version: 2.4.1", "2099-01-01T00:00:00Z")]
        r = self.mep("release", cfg=cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(["workflow", "run", "deploy-staging.yml", "-R", "dunder-mifflin/site-web", "--ref", "main", "-f", "envchoice=dev", "-f", "versionTag=2.4.1"], self.calls())
        self.data["runs"] = [run("CD - Deploy stg Version: 2.4.1", "2099-01-01T00:00:00Z"), run("CD - Deploy dev Version: 2.4.1", "2099-01-01T00:09:00Z")]
        self.assertEqual(self.mep("staging", cfg=cfg).returncode, 0, "le STG suit son run, pas le DEV plus récent")
        # sans DEV demandé, ou sans dev_inputs : rien en DEV
        for stdin, c in (("non", cfg), ("oui", config())):
            Path(self.tmp, "gh.json.calls").unlink()
            self.mep("resolve", stdin=stdin, cfg=c)
            r = self.mep("tag", stdin="Bug", cfg=c)
            self.assertNotIn("DEV puis", r.stdout)
            self.assertEqual(stdin == "oui", "n'a pas de DEV" in r.stdout)
            self.assertEqual(self.mep("release", cfg=c).returncode, 0)
            self.assertFalse([x for x in self.calls() if x[:2] == ["workflow", "run"]], stdin)

    def test_end_gate_lists_only_prs_with_the_key_in_title_or_branch(self):
        """La gate de fin : les PR qui ne font que citer le ticket (une autre PR qui le mentionne) ou qui portent une clé
        voisine (DM-78011) ne sont pas celles du ticket ; écartées et comptées."""
        self.data["list"] = {"dunder-mifflin/site-web": [
            {"number": 16, "state": "MERGED", "title": "fix(Articles): pagination des tags vide", "headRefName": "kronn/DM-7801"},
            {"number": 12, "state": "MERGED", "title": "feat: DM-7801 première partie", "headRefName": "feat/x"},
            {"number": 20, "state": "OPEN", "title": "fix: suite de DM-7802", "headRefName": "kronn/DM-7802"},
            {"number": 21, "state": "MERGED", "title": "chore: menu", "headRefName": "kronn/DM-78011"}],
            "dunder-mifflin/intranet": [{"number": 4, "state": "OPEN", "title": "fix: lien", "headRefName": "dm-7801-lien"}]}
        self.assertEqual(self.mep("resolve").returncode, 0)
        self.mep("tag", stdin="Bug")
        out = self.mep("prod", dry="oui").stdout
        self.assertIn("- site-web#12 : mergée · feat: DM-7801 première partie", out)
        self.assertIn("- intranet#4 : **encore ouverte** · fix: lien", out)
        self.assertTrue(out.startswith("🟠 EN PROD · site-web#16 · mise en prod · simulation"), out[:80])  # une autre PR encore ouverte
        self.assertIn("⚠ intranet#4 : encore ouverte · fix: lien", out.split("── L'essentiel ──")[1].split("──")[0])
        self.assertIn("🧪 Simulation : rien n'est poussé", out)
        self.assertNotIn("#20", out)
        self.assertNotIn("#21", out)
        self.assertIn("(2 PR écartées : DM-7801 seulement cité dans le texte.)", out)

    def test_squash_keeps_co_authors_and_sign_offs_without_duplicates(self):
        """Le commit unique garde qui a écrit le code (trailers des commits squashés, une fois chacun) : le modèle « temps
        gagné par l'IA » y lit l'outil et le modèle."""
        work = os.path.join(self.tmp, "work")
        g = lambda *c: subprocess.run(["git", *c], cwd=work, capture_output=True, check=True, env=self.env())  # noqa: E731
        claude = "Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
        Path(work, "c.txt").write_text("c\n"); g("add", "."); g("commit", "-m", f"feat: c\n\nCo-Authored-By: {claude}\nSigned-off-by: Pam <pam@dm.test>")
        Path(work, "d.txt").write_text("d\n"); g("add", "."); g("commit", "-m", f"fix: d\n\nco-authored-by: {claude}")
        g("push", "origin", "kronn/DM-7801")
        self.mep("resolve")
        self.mep("tag", stdin="Bug")
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        body = subprocess.run(["git", "--git-dir", self.remote, "log", "-1", "--format=%B", "kronn/DM-7801"], capture_output=True, text=True).stdout
        self.assertEqual(body.strip().split("\n"), ["fix(Articles): pagination des tags vide", "", f"Co-Authored-By: {claude}",
                                                     "Signed-off-by: Pam <pam@dm.test>"])

    def test_squash_without_ai_co_authors_notes_them_in_the_pr(self):
        """github.ai_coauthor à false : le commit unique ne garde ni Claude ni Copilot (un collègue et les Signed-off-by
        restent), et la description de la PR reçoit une marque par co-auteur retiré, sans « Generated with Claude Code »."""
        work = os.path.join(self.tmp, "work")
        g = lambda *c: subprocess.run(["git", *c], cwd=work, capture_output=True, check=True, env=self.env())  # noqa: E731
        claude = "Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
        Path(work, "c.txt").write_text("c\n"); g("add", "."); g("commit", "-m", f"feat: c\n\nCo-Authored-By: {claude}\nSigned-off-by: Pam <pam@dm.test>")
        Path(work, "d.txt").write_text("d\n"); g("add", "."); g("commit", "-m", "fix: d\n\nCo-Authored-By: Jim <jim@dm.test>")
        g("push", "origin", "kronn/DM-7801")
        self.data["pr"]["body"] = "Ma description.\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)"
        cfg = config()
        cfg["github"]["ai_coauthor"] = False
        self.mep("resolve", cfg=cfg)
        self.mep("tag", stdin="Bug", cfg=cfg)
        r = self.mep("rebase", cfg=cfg)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        body = subprocess.run(["git", "--git-dir", self.remote, "log", "-1", "--format=%B", "kronn/DM-7801"], capture_output=True, text=True).stdout
        self.assertEqual(body.strip().split("\n"), ["fix(Articles): pagination des tags vide", "", "Co-Authored-By: Jim <jim@dm.test>",
                                                     "Signed-off-by: Pam <pam@dm.test>"])
        edit = next(c for c in self.calls() if c[:2] == ["pr", "edit"] and "--body" in c)
        self.assertEqual(edit[edit.index("--body") + 1], "Ma description.\n\n<!-- bureau-ia:|Claude Opus 5.5 (1M context) -->\n"
                                                         "<!-- bureau-ia:Claude Code| -->\n")

    def test_deploy_follows_the_run_of_its_tag_not_someone_else_s(self):
        """Le workflow de staging déploie aussi une branche en dev : un run lancé par quelqu'un d'autre pendant l'attente
        passait pour le nôtre (faux vert, ou faux échec). Seul le run qui porte le tag dans son titre compte."""
        for step, stdin in (("resolve", ""), ("tag", "Bug"), ("rebase", ""), ("merge", ""), ("release", "")):
            self.mep(step, stdin=stdin)
        run = lambda title, conclusion, at: {"status": "completed", "conclusion": conclusion, "created_at": at, "display_title": title}  # noqa: E731
        ours = run("CD - Deploy stg Version: 2.4.1", "success", "2099-01-01T00:00:00Z")
        self.data["runs"] = [ours, run("CD - Deploy dev Branch: feat/DM-1", "failure", "2099-01-01T00:05:00Z")]
        r = self.mep("staging")
        self.assertEqual(r.returncode, 0, "le run dev d'un autre, plus récent et en échec, ne compte pas : " + r.stdout + r.stderr)
        self.data["runs"] = [dict(ours, conclusion="failure"), run("CD - Deploy dev Branch: feat/DM-1", "success", "2099-01-01T00:05:00Z")]
        self.assertEqual(self.mep("staging").returncode, 4, "notre run en échec arrête, même si celui d'un autre est vert")
        self.data["runs"] = [run("CD - Deploy V2.4.1 for site on PRODUCTION", "success", "2099-01-01T00:00:00Z")]
        self.assertEqual(self.mep("prod").returncode, 0, "le titre de la prod porte le tag avec un V devant")
        self.data["runs"] = [run("CD - Deploy dev Branch: feat/DM-1", "success", "2099-01-01T00:05:00Z")]
        r = self.mep("prod")
        self.assertEqual(r.returncode, 5, "aucun run au tag : on attend, on ne lit pas celui d'un autre")

    def test_squash_keeps_the_author_of_the_commits(self):
        """La PR d'un collègue arrivait sur la base au nom de qui lance la mise en prod (git blame perdait l'auteur). Le
        commit unique garde l'auteur qui a le plus de commits, les autres passent en co-auteurs, qui lance est committer."""
        work = os.path.join(self.tmp, "work")
        def commit(name, who):  # noqa: E306
            Path(work, name + ".txt").write_text(name + "\n")
            env = dict(self.env(), GIT_AUTHOR_NAME=who, GIT_AUTHOR_EMAIL=who.lower() + "@dm.test")
            subprocess.run(["git", "add", "."], cwd=work, capture_output=True, check=True, env=env)
            subprocess.run(["git", "commit", "-m", "feat: " + name], cwd=work, capture_output=True, check=True, env=env)
        subprocess.run(["git", "reset", "--hard", "main"], cwd=work, capture_output=True, check=True, env=self.env())
        for name, who in (("c", "Jim"), ("d", "Pam"), ("e", "Pam")):
            commit(name, who)
        subprocess.run(["git", "push", "--force", "origin", "kronn/DM-7801"], cwd=work, capture_output=True, check=True, env=self.env())
        self.mep("resolve")
        self.mep("tag", stdin="Bug")
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = subprocess.run(["git", "--git-dir", self.remote, "log", "-1", "--format=%an <%ae>|%cn|%B", "kronn/DM-7801"], capture_output=True, text=True).stdout
        self.assertEqual(got.strip().split("|"), ["Pam <pam@dm.test>", "t", "fix(Articles): pagination des tags vide\n\nCo-Authored-By: Jim <jim@dm.test>"])

    def test_ticket_from_title_then_body_or_forced_and_refusals(self):
        self.data["pr"].update(headRefName="feature/DM-12_fix", title="Sans clé", body="")
        self.assertEqual(self.mep("resolve").stdout, "DM-12", "une clé suivie d'un « _ » est lue dans la branche")
        self.data["pr"].update(headRefName="feature/ADM-12", title="Sans clé")
        self.assertEqual(self.mep("resolve").returncode, 6, "ADM-12 n'est pas DM-12")
        self.data["pr"].update(headRefName="feature/x", title="Corrige DM-12 et DM-13", body="")
        self.assertEqual(self.mep("resolve").stdout, "DM-12")
        self.data["pr"].update(title="Sans clé", body="Voir dm-99")
        self.assertEqual(self.mep("resolve").stdout, "DM-99")
        self.assertEqual(self.mep("resolve", forced="dm-5").stdout, "DM-5", "le ticket forcé passe avant")
        self.data["pr"]["body"] = ""
        r = self.mep("resolve")
        self.assertEqual(r.returncode, 6)
        self.assertIn("relance avec « Ticket »", r.stdout)
        self.data["pr"]["state"] = "MERGED"
        self.assertEqual(self.mep("resolve").returncode, 3)
        self.assertEqual(self.mep("resolve", project="sans-mep").returncode, 2, "un dépôt sans clé mep n'est pas un projet")
        self.assertEqual(self.mep("resolve", pr="16; rm").returncode, 3)

    def test_feature_bump_project_by_full_name_and_no_ci(self):
        self.mep("resolve", project="dunder-mifflin/intranet")
        r = self.mep("tag", project="dunder-mifflin/intranet", stdin="null")  # pas de Jira : fonctionnalité
        self.assertIn("`2.4.0` → **`2.5.0`**", r.stdout)
        r = self.mep("citest", project="dunder-mifflin/intranet")
        self.assertEqual(r.returncode, 0)
        self.assertIn("Pas de CI déclarée", r.stdout)

    def test_dry_run_writes_nothing(self):
        self.mep("resolve", dry="oui")
        self.mep("tag", dry="oui", stdin="Story")
        before = subprocess.run(["git", "--git-dir", self.remote, "rev-parse", "kronn/DM-7801"], capture_output=True, text=True).stdout
        for step in ("rebase", "citest", "merge", "release", "staging", "prod"):
            r = self.mep(step, dry="oui")
            self.assertEqual(r.returncode, 0, step + " : " + r.stdout + r.stderr)
        after = subprocess.run(["git", "--git-dir", self.remote, "rev-parse", "kronn/DM-7801"], capture_output=True, text=True).stdout
        self.assertEqual(before, after, "rien poussé")
        writes = [c for c in self.calls() if c[:2] in (["pr", "edit"], ["pr", "merge"], ["release", "create"], ["workflow", "run"])]
        self.assertEqual(writes, [])
        # Jira : le garde-fou de fin sort en 9 (renvoi vers done) pour sauter retour IA et statut de fin, sans être un échec
        r = self.mep("dry_guard", dry="oui")
        self.assertEqual(r.returncode, 9, r.stdout + r.stderr)
        self.assertIn("ni commenté (retour IA) ni passé au statut de fin", r.stdout + r.stderr)
        self.assertEqual(self.mep("dry_guard").returncode, 0, "vraie MEP : on continue vers le retour IA")

    def push_to_main_then_merge_it_into_the_branch(self):
        """Comme front_api#16 : la branche et main modifient a.txt, la branche a fusionné main en résolvant le conflit.
        Un rebase rejouerait le commit de la branche sur le main modifié et re-conflicterait."""
        work = os.path.join(self.tmp, "work")
        g = lambda *c: subprocess.run(["git", *c], cwd=work, capture_output=True, check=True, env=self.env())  # noqa: E731
        Path(work, "a.txt").write_text("branche\n"); g("commit", "-am", "branche touche a")
        g("checkout", "main"); Path(work, "a.txt").write_text("main\n"); g("commit", "-am", "main touche a"); g("push", "origin", "main")
        g("checkout", "kronn/DM-7801")
        subprocess.run(["git", "merge", "main"], cwd=work, capture_output=True, env=self.env())
        Path(work, "a.txt").write_text("résolu\n"); g("commit", "-am", "Merge main"); g("push", "origin", "kronn/DM-7801")
        return work, g

    def test_base_already_merged_into_the_branch_squashes_without_conflict(self):
        self.push_to_main_then_merge_it_into_the_branch()
        self.mep("resolve")
        self.mep("tag", stdin="Bug")
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        git = lambda *c: subprocess.run(["git", "--git-dir", self.remote, *c], capture_output=True, text=True).stdout  # noqa: E731
        self.assertEqual(git("show", "kronn/DM-7801:a.txt"), "résolu\n", "la résolution du merge est gardée")
        self.assertEqual(git("rev-parse", "kronn/DM-7801^"), git("rev-parse", "main"), "un seul commit, posé sur main")
        self.assertEqual(git("rev-list", "--count", "--merges", "main..kronn/DM-7801"), "0\n", "aucun commit de merge poussé")

    def test_real_conflict_with_the_base_gives_exit_7(self):
        work, g = self.push_to_main_then_merge_it_into_the_branch()
        g("checkout", "main"); Path(work, "a.txt").write_text("main encore\n"); g("commit", "-am", "main retouche a"); g("push", "origin", "main")
        self.mep("resolve")
        self.mep("tag", stdin="Bug")
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 7, r.stdout + r.stderr)
        self.assertIn("rien poussé", r.stdout + r.stderr)

    def test_failures_give_their_exit_code(self):
        self.mep("resolve")
        self.mep("tag", stdin="Bug")
        self.mep("rebase")
        self.data["conclusion"] = "failure"
        self.assertEqual(self.mep("citest").returncode, 4)
        self.data["fail"] = {"pr merge": 1, "release create": 1, "workflow run": 1}
        self.assertEqual(self.mep("merge").returncode, 9)
        self.assertEqual(self.mep("release").returncode, 11)
        self.assertEqual(self.mep("staging").returncode, 12)
        self.data["last"] = "pas-une-version"
        self.assertEqual(self.mep("tag", stdin="Bug").returncode, 10)


class MepTemplateTest(unittest.TestCase):
    def test_rendered_for_two_projects(self):
        cfg = config(launch={"mep_pr": "w"}, mep={"done_transition": "3"}, models={"ai_time": "wf-ai"})
        d = templates.render(templates.load_templates()["mep"], cfg)
        names = [s["name"] for s in d["steps"]]
        self.assertLessEqual(len(names), 20, "limite Kronn")
        self.assertEqual(names[-1], "teams_failed", "atteinte seulement par Goto, après done (Stop)")
        # Kronn compare une ligne qui finit par « [SIGNAL: <contains>] » : ERROR (tout code non nul), jamais « exit_ » seul
        for s in d["steps"]:
            if s["name"] in ("rebase", "citest", "merge", "release", "staging", "prod"):
                self.assertEqual(s["on_result"], [{"contains": "ERROR", "action": {"type": "Goto", "step_name": "teams_failed"}}])
        self.assertNotIn("teams_post", names, "l'annonce part à la fin de l'étape rebase (20 étapes au plus)")
        # simulation : rien dans Jira après la gate de fin (retour IA et statut sautés par dry_guard)
        i = names.index("dry_guard")
        self.assertEqual(names[i - 1:i + 5], ["gate_ticket_done", "dry_guard", "ai_time", "ai_wait", "transition_deployed", "done"])
        self.assertEqual(d["steps"][i]["on_result"], [{"contains": "exit_9", "action": {"type": "Goto", "step_name": "done"}}])
        self.assertIn("{{dry_run}}", d["steps"][i]["exec_args"])
        merge = d["steps"][names.index("merge")]["exec_args"]  # chargeur de l'annonce : passé à la seule étape merge
        loader = Path(ROOT, "sprites", "teams", "loader.png").read_bytes()
        self.assertEqual(base64.b64decode(merge[-1].split(",", 1)[1]), loader)
        self.assertEqual(sum(a.startswith("data:image/png") for s in d["steps"] for a in s.get("exec_args") or []), 1)
        self.assertEqual(names[0], "resolve")
        for s in d["steps"]:
            for target in [s.get("gate_request_changes_target")] + [(r["action"].get("step_name")) for r in s.get("on_result") or []]:
                if target:
                    self.assertIn(target, names, s["name"])
        project = d["variables"][0]
        self.assertEqual([o["value"] for o in project["control"]["options"]], ["dunder-mifflin/site-web", "dunder-mifflin/intranet"])
        self.assertEqual(project["control"]["default_value"], "dunder-mifflin/site-web")
        self.assertEqual(next(s for s in d["steps"] if s["name"] == "transition_deployed")["api_body"], {"transition": {"id": "3"}})
        self.assertNotIn("@@", json.dumps(d))
        bare = templates.render(templates.load_templates()["mep"], dict(config(), jira={}))
        self.assertEqual({"fetch_ticket_type", "gate_ticket_done", "ai_time", "ai_wait", "transition_deployed"} & {s["name"] for s in bare["steps"]}, set(),
                         "sans Jira (ni retour IA ni transition) : ces étapes sont retirées")
        self.assertTrue(templates.skipped("mep", FIXTURE), "aucun projet avec une clé mep : pas créé")
        self.assertFalse(templates.skipped("mep", cfg))

    def test_ai_time_model_launched_at_the_end(self):
        """#79 : modèle du Bureau installé, la mise en prod le lance (TriggerWorkflow : un sous-workflow ne peut pas avoir de
        gate) sans sa validation ; sans le modèle, pas de temps gagné en fin de mise en prod. 20 étapes au plus."""
        tpl = templates.load_templates()["mep"]
        mep = {"done_transition": "3"}
        for models, has in (({"ai_time": "wf-ai"}, True), ({}, False)):
            names = [s["name"] for s in templates.render(tpl, config(launch={"mep_pr": "w"}, mep=mep, models=models))["steps"]]
            self.assertLessEqual(len(names), 20, "limite Kronn")
            self.assertEqual("ai_time" in names, has)
            self.assertEqual("ai_wait" in names, has, "attente seulement avec le modèle")
            self.assertNotIn("ai_feedback", names, "plus de Quick Prompt de retour IA")
        step = next(s for s in templates.render(tpl, config(mep=mep, models={"ai_time": "wf-ai"}))["steps"] if s["name"] == "ai_time")
        self.assertEqual(step["step_type"], {"type": "TriggerWorkflow"})
        self.assertEqual((step["sub_workflow_id"], step["sub_workflow_variables"]), ("wf-ai", {"ticket": "{{steps.resolve.data.stdout}}", "gate": "non"}))
        self.assertEqual(step["on_result"][0]["action"], {"type": "Goto", "step_name": "transition_deployed"}, "refusé : pas d'attente")
        wait = next(s for s in templates.render(tpl, config(mep=mep, models={"ai_time": "wf-ai"}))["steps"] if s["name"] == "ai_wait")
        self.assertEqual((wait["exec_stdin"], wait.get("on_result")), ("{{steps.ai_time.data_json}}", None), "jamais un échec")
        self.assertLessEqual(wait["exec_timeout_secs"], 1800)
        self.assertEqual(set(step["sub_workflow_variables"]) - {v["name"] for v in templates.load_templates()["ai_time"]["definition"]["variables"]},
                         set(), "Kronn refuse une variable que le modèle ne déclare pas")
        bare = [s["name"] for s in templates.render(tpl, dict(config(models={"ai_time": "wf-ai"}), jira={}))["steps"]]
        self.assertNotIn("ai_time", bare, "sans Jira : pas de temps gagné")
        self.assertNotIn("_fallback", json.dumps(tpl))

    def test_project_carries_the_team_github_connection(self):
        """Projet Kronn du workflow : celui de la revue (dépôts de l'équipe) plutôt que celui de Kronn, sauf mep.project_id
        explicite."""
        tpl = templates.load_templates()["mep"]
        kronn = dict(FIXTURE.get("kronn") or {}, project_id="p-kronn")
        self.assertEqual(templates.render(tpl, config(kronn=kronn))["project_id"], "p-kronn")
        self.assertEqual(templates.render(tpl, config(kronn=kronn, review={"project_id": "p-front"}))["project_id"], "p-front")
        self.assertEqual(templates.render(tpl, config(kronn=kronn, review={"project_id": "p-front"},
                                                      mep={"project_id": "p-mep"}))["project_id"], "p-mep")

    def test_its_id_never_counts_as_a_bureau_workflow(self):
        """Rangé dans launch (jamais workflows ni actions) : l'agent qui l'incarne garde sa fiche et « ▶ Lancer… »."""
        self.assertEqual(templates.TEMPLATES["mep"][1][0], "launch")


if __name__ == "__main__":
    unittest.main()


class MepTeamsTest(MepTest):
    """Annonce Teams (#59) : faux Microsoft Graph local, faux az ; carte postée, éditée, ❌ et raison en réponse."""
    def setUp(self):
        super().setUp()
        import http.server, threading
        self.got = got = []

        class H(http.server.BaseHTTPRequestHandler):
            def handle_one(self):
                n = int(self.headers.get("Content-Length") or 0)
                got.append((self.command, self.path, json.loads(self.rfile.read(n) or b"null"), self.headers.get("Authorization")))
                self.send_response(201 if self.command == "POST" else 204)
                self.end_headers()
                if self.command == "POST":
                    self.wfile.write(json.dumps({"id": "m1"}).encode())
            do_POST = do_PATCH = handle_one

            def log_message(self, *a):
                pass
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        az = os.path.join(self.bin, "az")
        Path(az).write_text("#!/bin/sh\necho jeton-az\n")
        os.chmod(az, 0o755)
        self.pack = os.path.join(self.tmp, "pack")
        os.makedirs(os.path.join(self.pack, "logos"))
        Path(self.pack, "logos", "site.png").write_bytes(Path(ROOT, "sprites", "teams", "loader.png").read_bytes()[:2000])

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def env(self):
        return dict(super().env(), MEP_GRAPH=f"http://127.0.0.1:{self.srv.server_port}" if hasattr(self, "srv") else "")

    def cfg(self):
        c = config(team=self.pack, root=ROOT, mep={"teams": {"team": "T1", "channel": "19:annonces@thread", "test_channel": "19:test@thread"}})
        c["github"]["mep"] = dict(MEP, logo="logos/site.png")
        return c

    def test_card_posted_then_edited_then_failed_with_reason_in_thread(self):
        for step, stdin in (("resolve", ""), ("tag", "Bug"), ("rebase", "")):  # la carte part à la fin du rebase
            r = self.mep(step, stdin=stdin, cfg=self.cfg())
            self.assertEqual(r.returncode, 0, step + " : " + r.stdout + r.stderr)
        method, path, body, auth = self.got[0]
        self.assertEqual((method, path, auth), ("POST", "/teams/T1/channels/19%3Aannonces%40thread/messages", "Bearer jeton-az"))
        content = json.loads(body["attachments"][0]["content"])
        cols = content["body"][0]["columns"]
        self.assertEqual(cols[0]["items"][0]["text"], "⏳")
        self.assertEqual((cols[1]["items"][0]["width"], cols[1]["items"][0]["height"]), ("36px", "36px"), "logo du projet en 36 px")
        self.assertEqual([x["text"] for x in cols[2]["items"]], ["site-web", "MEP `2.4.1`", "fix(Articles): pagination des tags vide"])
        self.mep("citest", cfg=self.cfg())
        self.mep("merge", cfg=self.cfg())
        method, path, body, _ = self.got[1]
        self.assertEqual((method, path), ("PATCH", "/teams/T1/channels/19%3Aannonces%40thread/messages/m1"))
        run_cols = json.loads(body["attachments"][0]["content"])["body"][0]["columns"]
        self.assertTrue(run_cols[0]["items"][0]["url"].startswith("data:image/png;base64,"), "chargeur animé à la place de l'état")
        self.assertEqual(run_cols[1], cols[1], "le logo ne change ni de taille ni de place")
        self.assertLess(len(json.dumps(body).encode()), 28_000, "édition limitée à 28 Ko par Teams")
        # dans Kronn (« python3 -c »), le chargeur vient du modèle (7e argument), jamais du dossier qui a publié
        self.mep("merge", cfg=dict(self.cfg(), root="/dossier/supprime"), loader="data:image/png;base64,QUJD")
        self.assertEqual(json.loads(self.got[2][2]["attachments"][0]["content"])["body"][0]["columns"][0]["items"][0]["url"],
                         "data:image/png;base64,QUJD")
        self.data["fail"] = {"release create": 1}
        self.assertEqual(self.mep("release", cfg=self.cfg()).returncode, 11)
        r = self.mep("teams_failed", cfg=self.cfg())
        self.assertEqual(r.returncode, 1, "le run finit en échec")
        ko = json.loads(self.got[3][2]["attachments"][0]["content"])["body"][0]["columns"][0]["items"][0]["text"]
        method, path, body, _ = self.got[4]
        self.assertEqual((ko, method, path), ("❌", "POST", "/teams/T1/channels/19%3Aannonces%40thread/messages/m1/replies"))
        self.assertIn("Release 2.4.1 refusée", body["body"]["content"])
        self.assertIn("<code>release</code>", body["body"]["content"])

    def test_dry_run_uses_the_test_channel_and_done_step_ends(self):
        for step, stdin in (("resolve", ""), ("tag", "Story"), ("rebase", "")):
            self.mep(step, stdin=stdin, dry="oui", cfg=self.cfg())
        self.assertIn("19%3Atest%40thread", self.got[0][1])
        r = self.mep("done", cfg=self.cfg())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_teams_settings_no_announce(self):
        self.mep("resolve")
        self.mep("tag", stdin="Bug")
        r = self.mep("rebase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Pas d'annonce Teams", r.stdout)
        self.assertEqual(self.got, [])

    def test_rebase_run_again_edits_the_card(self):
        """Étape rebase relancée par Kronn après sa réussite : la carte déjà postée est éditée, jamais doublée."""
        for step, stdin in (("resolve", ""), ("tag", "Bug"), ("rebase", ""), ("rebase", "")):
            self.assertEqual(self.mep(step, stdin=stdin, cfg=self.cfg()).returncode, 0, step)
        self.assertEqual([m for m, *_ in self.got], ["POST", "PATCH"])

    def test_conflict_announces_nothing(self):
        self.mep("resolve", cfg=self.cfg())
        self.mep("tag", stdin="Bug", cfg=self.cfg())
        work, env = os.path.join(self.tmp, "work"), self.env()
        run = lambda *c: subprocess.run(["git", *c], cwd=work, capture_output=True, check=True, env=env)  # noqa: E731
        Path(work, "a.txt").write_text("branche\n"); run("commit", "-am", "branche"); run("push", "origin", "kronn/DM-7801")
        run("checkout", "main"); Path(work, "a.txt").write_text("main\n"); run("commit", "-am", "main"); run("push", "origin", "main")
        self.assertEqual(self.mep("rebase", cfg=self.cfg()).returncode, 7)
        self.assertEqual(self.got, [], "un conflit n'annonce rien")


class MepAiWaitTest(MepTest):
    """ai_wait : attend la fin du run du temps gagné par l'IA (faux Kronn local) ; jamais un échec."""
    def setUp(self):
        super().setUp()
        import http.server, threading
        self.statuses, self.seen = statuses, seen = [], []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                status = statuses.pop(0) if len(statuses) > 1 else statuses[0]
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"success": True, "data": {"id": "r-ai", "status": status}}).encode())

            def log_message(self, *a):
                pass
        self.srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def wait(self, statuses, stdin=json.dumps({"child_run_id": "r-ai", "child_workflow_id": "wf-ai"})):
        self.statuses[:] = statuses
        cfg = dict(config(), kronn=dict(FIXTURE.get("kronn") or {}, api=f"http://127.0.0.1:{self.srv.server_port}/api"))
        return self.mep("ai_wait", stdin=stdin, cfg=cfg)

    def test_waits_until_the_run_ends(self):
        r = self.wait(["Running", "Pending", "Running", "Success"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.seen, ["/api/workflows/wf-ai/runs/r-ai"] * 4)
        self.assertIn("fini (Success)", r.stdout)

    def test_never_fails(self):
        for statuses in (["Failed"], ["WaitingApproval"], ["Running"]):  # échec, validation attendue, trop long
            self.seen.clear()
            r = self.wait(statuses)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertLessEqual(len(self.seen), 30, "10 min au plus")
        self.assertIn("toujours Running", r.stdout)
        self.seen.clear()
        for stdin in ("", "null", "pas du json", "{}"):  # sortie de ai_time absente (étape sautée) : pas d'attente
            r = self.wait(["Running"], stdin=stdin)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.seen, [])
        self.srv.shutdown()
        self.srv.server_close()
        r = self.wait(["Running"])  # Kronn injoignable
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("illisible", r.stdout)
        self.srv = type("S", (), {"shutdown": lambda s: None, "server_close": lambda s: None})()


try:
    from PIL import Image
except ImportError:  # Pillow : dans le venv du dépôt et sur la CI
    Image = None


@unittest.skipUnless(Image, "Pillow absent")
class TeamsLogoTest(unittest.TestCase):
    def test_loader_is_an_animated_png_and_stays_small(self):
        path = os.path.join(ROOT, "sprites", "teams", "loader.png")
        with Image.open(path) as im:
            self.assertEqual((im.format, im.size, getattr(im, "n_frames", 1)), ("PNG", (48, 48), 12))
        self.assertLess(os.path.getsize(path), 14_000, "carte éditée sous 28 Ko avec un logo")


@unittest.skipUnless(Image, "Pillow absent")
class BadgeInkTest(unittest.TestCase):
    def test_initials_dark_on_a_light_badge_white_on_a_dark_one(self):
        """Pastille jaune (africanews) : initiales foncées, lisibles ; pastille foncée : initiales blanches."""
        import io
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import teams_logo

        def darkest(color):
            with Image.open(io.BytesIO(teams_logo.badge("AN", color))) as im:
                px = [p for p in im.convert("RGBA").getdata() if p[3] > 200]
            return min(sum(p[:3]) for p in px), max(sum(p[:3]) for p in px)
        self.assertLess(darkest("#ffc20e")[0], 200, "écriture foncée sur le jaune")
        self.assertGreater(darkest("#495057")[1], 700, "écriture blanche sur le gris foncé")
