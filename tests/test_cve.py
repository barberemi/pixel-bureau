"""Failles de sécurité (python3 -m unittest tests/test_cve.py) : les modèles cve (cron du matin, du lundi au jeudi, un run par
dépôt) et cve_repo (une gate, aucun agent), et workflows/cve.py : titres, branche, corps du ticket et de la PR, champs de création, choix de la
transition, passage du cron, PR avec un vrai git (remote nu) et un faux gh. Ni Composer (Docker) ni cargo ne sont lancés ici."""
import contextlib, copy, importlib, io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import templates  # noqa: E402

BASE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
REGLAGE = {"repo": "vance/frigo", "labels": ["CVE", "PHP"], "labels_retires": ["Unspecified"], "composant": "frigo", "epic": "Maintenance {annee}",
           "champs": {"customfield_300": {"value": "Tech"}}}


def cfg(**over):
    c = copy.deepcopy(BASE)
    c["jira"] = {**c["jira"], "config_id": "abcdefab-cdef-abcd-efab-cdefabcdefab", "project": "DM", "board": 7,
                 "site": "https://jira.frigo.test", "points_fields": ["customfield_200", "customfield_100"], "sprint_field": "customfield_400"}
    c["github"] = {**c.get("github", {}), "repo": "vance/frigo"}
    c["cve"] = copy.deepcopy(REGLAGE)
    c.update(over)
    return c


def avis(**kw):
    return {"advisoryId": "PKSA-1", "cve": None, "title": "Proxy header", "severity": "high", "affectedVersions": ">=7.0.0,<7.19.1",
            "reportedAt": "2026-12-17T00:48:11+00:00", "link": "https://github.com/x/y/security/advisories/GHSA-aaaa-bbbb-cccc",
            "sources": [{"name": "GitHubRepository", "remoteId": "GHSA-aaaa-bbbb-cccc"}], **kw}


def etat(**kw):
    e = {"run": "r1", "repo": "vance/frigo", "base": "main", "dossier": "application", "composer": "2.11", "date": "2026-12-17",
         "avis": {"guzzlehttp/guzzle": [avis()]}, "versions_avant": {"guzzlehttp/guzzle": "7.18.0", "guzzlehttp/psr7": "2.13.7"},
         "ecarts": [["guzzlehttp/guzzle", "7.18.0", "7.19.1"], ["guzzlehttp/psr7", "2.13.7", "2.13.8"]], "restants": {},
         "hash_change": False, "api_change": [], "ouvertes": []}
    e.update(kw)
    return e


class CveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.cfg_path = os.path.join(cls.tmp, "cfg.json")
        Path(cls.cfg_path).write_text(json.dumps(cfg()))
        with mock.patch.dict(os.environ, {"BUREAU_CONFIG": cls.cfg_path}), mock.patch.object(sys, "path", [os.path.join(ROOT, "workflows")] + sys.path):
            sys.modules.pop("_cfg", None)
            sys.modules.pop("cve", None)
            cls.cve = importlib.import_module("cve")
        cls.cve.HOME = os.path.join(cls.tmp, "home")

    def test_model_is_a_weekday_morning_cron_with_one_gate_and_no_agent(self):
        c = cfg()
        d = templates.render(templates.load_templates()["cve"], c)
        self.assertNotIn("@@", json.dumps(d, ensure_ascii=False))
        f = d["trigger"]["schedule"].split()
        self.assertEqual((f[0], f[2:]), ("0", ["*", "*", "1-4"]))  # pas le vendredi
        self.assertEqual((f[1], d["trigger"]["timezone"]), ("9", "Europe/Paris"))  # 9 h au bureau, un seul passage
        soir = templates.render(templates.load_templates()["cve"], {**c, "cve": {**c["cve"], "heure": 7}, "rhythm": {**(c.get("rhythm") or {}), "timezone": "America/New_York"}})
        self.assertEqual((soir["trigger"]["schedule"], soir["trigger"]["timezone"]), ("0 7 * * 1-4", "America/New_York"))
        back = templates.templatize("cve", "workflow", d, c)["definition"]["trigger"]
        self.assertEqual((back["schedule"], back["timezone"]), ("0 @@cve.heure@@ * * 1-4", "@@rhythm.timezone@@"))
        d = templates.render(templates.load_templates()["cve_repo"], c)  # le relevé d'un dépôt, lancé par ce cron
        self.assertNotIn("@@", json.dumps(d, ensure_ascii=False))
        self.assertEqual((d["trigger"], d["concurrency_limit"], d["concurrency_key"]), ({"type": "Manual"}, 1, "{" + "{repo}" + "}"))
        self.assertEqual([o["value"] for o in d["variables"][0]["control"]["options"]], ["vance/frigo"])
        st = {s["name"]: s for s in d["steps"]}
        self.assertEqual(list(st)[:2], ["releve", "validation"])  # rien n'est créé avant ta gate
        self.assertEqual([n for n, s in st.items() if s["step_type"]["type"] == "Gate"], ["validation"])
        self.assertFalse([n for n, s in st.items() if s["step_type"]["type"] == "Agent"])  # 0 token
        # ce qui écrit hors de Kronn est déclaré : un shadow ne pousse pas de PR
        self.assertEqual([n for n, s in st.items() if s.get("external_effect")], ["creer", "pr", "etiquettes", "transition"])
        # rien à corriger : vers l'étape rien (exit 0), le run finit en succès ; le vrai chemin s'arrête après refresh
        self.assertEqual(st["releve"]["on_result"], [{"contains": "exit_3", "action": {"type": "Goto", "step_name": "rien"}}])
        self.assertEqual(list(st)[-2:], ["refresh", "rien"])
        self.assertEqual(st["refresh"]["on_result"], [{"contains": "OK", "action": {"type": "Stop"}}])
        self.assertEqual(st["rien"]["exec_args"][-3:], ["rien", "{{steps.releve.data.stdout}}", "{{run.id}}"])
        self.assertEqual(st["validation"]["gate_message"], "{{steps.releve.data.stdout}}")
        self.assertEqual(st["releve"]["exec_args"][-3:], ["releve", "{{run.id}}", "{{repo}}"])
        # workflow partagé : juste après la gate, une PR ouverte entre-temps qui corrige tout mène à rien (succès)
        self.assertEqual(list(st)[2], "doublon")
        self.assertEqual(st["doublon"]["on_result"], [{"contains": "exit_3", "action": {"type": "Goto", "step_name": "rien"}}])
        # Unspecified (automatisation Jira à la création) retiré après la PR, en 200 (returnIssue) ; sans réglage : pas d'étape
        self.assertEqual(list(st)[list(st).index("pr") + 1], "etiquettes")
        self.assertEqual((st["etiquettes"]["api_method"], st["etiquettes"]["api_query"]["returnIssue"]), ("PUT", "true"))
        self.assertEqual(st["etiquettes"]["api_body"], "{{steps.champs.data.sources.f.retrait}}")
        sans = templates.render(templates.load_templates()["cve_repo"], cfg(cve={k: v for k, v in REGLAGE.items() if k != "labels_retires"}))
        self.assertNotIn("etiquettes", [s["name"] for s in sans["steps"]])
        self.assertEqual(st["creer"]["api_endpoint_path"], "/rest/api/2/issue")
        self.assertEqual(st["sprints"]["api_endpoint_path"], "/rest/agile/1.0/board/7/sprint")
        self.assertIn("project = DM", st["epics"]["api_query"]["jql"])
        self.assertEqual(st["refresh"]["exec_args"][-1], "team")
        self.assertFalse(templates.skipped("cve", c))
        self.assertTrue(templates.skipped("cve", {k: v for k, v in c.items() if k != "cve"}))  # sans réglage cve : pas créé
        self.assertTrue(templates.skipped("cve", cfg(jira={})))  # sans Jira non plus
        text = json.dumps([templates.load_templates()[k] for k in ("cve", "cve_repo")], ensure_ascii=False)
        self.assertNotRegex(text, r"customfield_\d+|/Users/|/home/")  # aucune valeur d'installation dans le modèle

    def test_team_pack_setting_creates_the_cron_and_the_config_overrides_it(self):
        """Le réglage cve vient du pack (settings.json, comme traductions) : sans lui dans la config, le cron est créé
        quand même ; la config surcharge clé à clé."""
        import shutil
        tmp = tempfile.mkdtemp()
        pack = os.path.join(tmp, "pack")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), pack)
        Path(pack, "settings.json").write_text(json.dumps({"cve": {"repo": "vance/frigo", "labels": ["PHP"], "composant": "frigo"}}))
        c = {k: v for k, v in cfg(team=pack).items() if k != "cve"}
        self.assertEqual(templates.assemble.merged(c)["cve"]["labels"], ["PHP"])
        self.assertFalse(templates.skipped("cve", c))
        self.assertEqual(templates.assemble.merged({**c, "cve": {"labels": ["X"]}})["cve"], {"repo": "vance/frigo", "labels": ["X"], "composant": "frigo"})
        shutil.rmtree(tmp)

    def test_titles_and_branch_follow_the_team_examples(self):
        cve, e = self.cve, etat()
        self.assertEqual(cve.titre_ticket(e), "[CVE] frigo Composer – Update guzzlehttp/guzzle to 7.19.1")
        self.assertEqual(cve.titre_pr(e, "DM-12"), "fix(CVE):DM-12 bump guzzlehttp/guzzle to 7.19.1")
        self.assertEqual(cve.branche(e, "DM-12"), "fix/DM-12-bump-guzzle-7.19.1")
        # toutes les failles du relevé dans un seul ticket et une seule PR
        e3 = etat(avis={"a/one": [avis()], "b/two": [avis(severity="critical")], "c/three": [avis(), avis(cve="CVE-2026-1")]},
                  versions_avant={"a/one": "1.0.0", "b/two": "2.0.0", "c/three": "3.0.0"},
                  ecarts=[["a/one", "1.0.0", "1.0.1"], ["b/two", "2.0.0", "2.0.5"], ["c/three", "3.0.0", "3.1.0"]])
        self.assertEqual(cve.titre_ticket(e3), "[CVE] frigo Composer – Update 3 packages (a/one, b/two, c/three)")
        self.assertEqual(cve.titre_pr(e3, "DM-12"), "fix(CVE):DM-12 bump 3 packages")
        self.assertEqual(cve.branche(e3, "DM-12"), "fix/DM-12-composer-cve-2026-12-17")
        self.assertEqual(cve.lignes_avis(e3)[0][1:3], ("GHSA-aaaa-bbbb-cccc", "critical"))  # le plus grave d'abord
        self.assertIn("CVE-2026-1", [x[1] for x in cve.lignes_avis(e3)])  # le n° CVE quand il existe
        long = etat(avis={f"vendor/package-with-a-long-name-{i}": [avis()] for i in range(12)})
        self.assertLessEqual(len(cve.titre_ticket(long)), 255)

    def test_ticket_fields_sprint_epic_points_and_me(self):
        cve = self.cve
        self.cve.garde("r1", etat())
        sprints = {"values": [{"id": 5, "name": "26-50", "state": "closed"}, {"id": 6, "name": "26-51", "state": "active"}]}
        epics = {"issues": [{"key": "DM-1", "fields": {"summary": "Maintenance 2025"}}, {"key": "DM-2", "fields": {"summary": "Maintenance 2026"}}]}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cve.cmd_champs("r1", json.dumps(sprints), json.dumps(epics), json.dumps({"accountId": "moi-123"}))
        sortie = json.loads(out.getvalue())
        f = sortie["body"]["fields"]
        self.assertEqual(sortie["retrait"], {"update": {"labels": [{"remove": "Unspecified"}]}})
        self.assertEqual(f["project"], {"key": "DM"})
        self.assertEqual(f["issuetype"], {"name": "Story"})
        self.assertEqual(f["parent"], {"key": "DM-2"})  # l'épic de l'année, par son résumé exact
        self.assertEqual(f["customfield_400"], 6)  # le sprint actif, en id
        self.assertEqual(f["customfield_200"], 1)  # 1 point, premier champ de points
        self.assertEqual(f["assignee"], {"accountId": "moi-123"})
        self.assertEqual(f["labels"], ["CVE", "PHP"])
        self.assertEqual(f["components"], [{"name": "frigo"}])
        self.assertEqual(f["customfield_300"], {"value": "Tech"})
        self.assertIn("h2. Critères d'acceptation", f["description"])
        self.assertIn("|guzzlehttp/psr7 (dépendance)|2.13.7|2.13.8|", f["description"])
        self.assertIn("[GHSA-aaaa-bbbb-cccc|https://github.com/x/y/security/advisories/GHSA-aaaa-bbbb-cccc]", f["description"])
        self.assertNotIn("parent", self.champs_sans({"issues": []}))  # pas d'épic trouvé : sans parent, pas d'échec
        self.assertNotIn("customfield_400", self.champs_sans({"issues": []}, {"values": []}))  # pas de sprint actif : backlog

    def champs_sans(self, epics, sprints=None):
        self.cve.garde("r2", etat())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.cve.cmd_champs("r2", json.dumps(sprints or {"values": [{"id": 6, "state": "active"}]}), json.dumps(epics), "{}")
        return json.loads(out.getvalue())["body"]["fields"]

    def test_gate_card_flags_what_needs_a_look(self):
        cve, r = self.cve, self.cve.reglage("vance/frigo")
        ok = cve.carte_gate(etat(), r)
        self.assertTrue(ok.startswith("🟢 PRÊT · frigo · 1 AVIS COMPOSER"))
        self.assertIn("▶ Créer le ticket et la PR ?", ok)
        risque = cve.carte_gate(etat(restants={"guzzlehttp/guzzle": [avis()]}), r)
        self.assertTrue(risque.startswith("🔴"))
        self.assertIn("composer audit signale encore : guzzlehttp/guzzle", risque)
        autre = cve.carte_gate(etat(ecarts=[["guzzlehttp/guzzle", "7.18.0", "7.19.1"], ["symfony/polyfill", "1.0", "1.1"]],
                                    ouvertes=[{"number": 7, "title": "fix(CVE):DM-3 bump", "url": "u", "login": "pam"}],
                                    pris={"symfony/http": [7]}), r)
        self.assertTrue(autre.startswith("🟠"))
        self.assertIn("PR ouverte qui cite déjà des avis du jour : #7 fix(CVE):DM-3 bump (@pam)", autre)
        self.assertIn("symfony/http : déjà corrigé par #7, laissé de côté.", autre)
        self.assertIn("1 hors famille", autre)

    def test_team_wording_comes_from_the_setting(self):
        """Nom du job CI, recette et commandes de la CI : génériques par défaut, ceux de l'équipe par le réglage."""
        cve, e = self.cve, etat()
        body, desc = cve.corps_pr(e, "DM-12"), cve.description(e)
        self.assertIn("« Composer audit »", body)
        self.assertNotIn("→ en CI", body)  # aucune commande réglée : pas de ligne
        self.assertIn("quand on vérifie les pages principales du site", desc)
        with mock.patch.dict(cve.CFG, {"cve": {**REGLAGE, "job": "Prevent CVE / PHP", "parcours": "la home et un article",
                                               "verifs": ["make test", "make lint"]}}):
            body, desc = cve.corps_pr(e, "DM-12"), cve.description(e)
        self.assertIn("1. Le check « Prevent CVE / PHP » passe au vert.", body)
        self.assertIn("- [ ] `make test` · `make lint` → en CI (label `ci-test`).", body)
        self.assertIn("quand on vérifie la home et un article, alors", desc)
        self.assertIn("le job « Prevent CVE / PHP » bloque toutes les PR", desc)

    def test_hank_embodies_the_cron(self):
        """Hank (casting par défaut, clé model cve) est rattaché au cron, rangé sous workflows et non sous models."""
        c = cfg(workflows={"cve": "abcd1234-0000-4000-8000-000000000000"}, actions={"cve_repo": "beef5678-0000-4000-8000-000000000000"}, agents=[])
        hank = [a for a in templates.assemble.merged(c)["agents"] if a.get("key") == "hank"]
        self.assertEqual([(a["name"], a["wf"]) for a in hank], [("Hank", ["abcd1234", "beef5678"])])
        self.assertEqual(hank[0]["role"], "Failles de sécurité")  # pas « Composer » : tous les outils
        self.assertFalse([a for a in templates.assemble.merged(cfg(agents=[]))["agents"] if a.get("key") == "hank"])  # sans le cron
        # ses runs vont dans les instantanés (sinon jamais de run du jour : absent du RDC) ; tout cron incarné y est
        import ast
        src = ast.parse(Path(os.path.join(ROOT, "workflows", "_lib.py")).read_text())
        crons = next(ast.literal_eval(n.value) for n in src.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "AGENT_CRONS")
        self.assertIn("cve", crons)
        self.assertEqual(set(crons), set(templates.assemble.CRON_MODELS))
        boutons = next(ast.literal_eval(n.value) for n in src.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "AGENT_ACTIONS")
        self.assertIn("cve_repo", boutons)  # le run d'un dépôt aussi : c'est lui qui attend ta gate

    def test_pr_body_points_to_the_ticket_and_the_advisories(self):
        body = self.cve.corps_pr(etat(), "DM-12")
        self.assertIn("[DM-12](https://jira.frigo.test/browse/DM-12)", body)
        self.assertIn("`guzzlehttp/psr7` 2.13.7 → 2.13.8 (tiré par la mise à jour)", body)
        self.assertIn("[GHSA-aaaa-bbbb-cccc](https://github.com/x/y/security/advisories/GHSA-aaaa-bbbb-cccc)", body)
        self.assertIn("`composer update guzzlehttp/guzzle --with-dependencies --no-install` (Composer 2.11)", body)

    def test_transition(self):
        tr = {"transitions": [{"id": "11", "to": {"name": "À faire", "statusCategory": {"key": "new"}}},
                              {"id": "21", "to": {"name": "Bloqué", "statusCategory": {"key": "indeterminate"}}},
                              {"id": "31", "to": {"name": "En cours", "statusCategory": {"key": "indeterminate"}}}]}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.cve.cmd_transition(json.dumps(tr))
        self.assertEqual(out.getvalue(), "31")  # exact : un saut de ligne casse le transitionId de Jira
        for msg, attendu in (("Aucun avis Composer : rien à corriger.\n", "Aucun avis Composer : rien à corriger."),
                             ("", "Rien à corriger ce matin.")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.cve.main(["cve.py", "rien", msg])  # exit 0 : un matin sans faille finit en succès
            self.assertEqual(out.getvalue().strip(), attendu)

    def test_pr_commits_only_the_lock_signed_pushes_and_labels(self):
        tmp = tempfile.mkdtemp()
        log = os.path.join(tmp, "gh.log")
        git = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout
        env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        remote, copie = os.path.join(tmp, "remote.git"), os.path.join(tmp, "copie")
        git("init", "-q", "--bare", remote)
        git("clone", "-q", remote, copie)
        os.makedirs(os.path.join(copie, "application"))
        Path(copie, "application", "composer.lock").write_text("{}\n")
        Path(copie, "autre.txt").write_text("x\n")
        with mock.patch.dict(os.environ, env):
            git("add", "-A", cwd=copie)
            git("commit", "-qm", "init", cwd=copie)
            git("push", "-q", "origin", "HEAD:main", cwd=copie)
            bin_ = os.path.join(tmp, "bin")
            os.makedirs(bin_)
            Path(bin_, "gh").write_text(f'#!/bin/sh\necho "gh $*" >> {log}\ncase "$*" in "pr create"*) echo "https://github.com/vance/frigo/pull/42" ;; esac\nexit 0\n')
            os.chmod(os.path.join(bin_, "gh"), 0o755)
            # la copie du relevé n'existe plus après la gate : refaite ici depuis le commit audité et le lock gardé
            self.cve.garde("r3", etat(copie=os.path.join(tmp, "travail"), clone=copie, sha=git("rev-parse", "HEAD", cwd=copie).strip()))
            Path(self.cve.dossier("r3"), "lock").write_text('{"a": 1}\n')
            out = io.StringIO()
            with mock.patch.dict(os.environ, {"PATH": bin_ + ":" + os.environ["PATH"]}), contextlib.redirect_stdout(out):
                self.cve.cmd_pr("r3", "DM-12")
        self.assertIn("PR ouverte : https://github.com/vance/frigo/pull/42", out.getvalue())
        msg = git("log", "-1", "--format=%B", "origin/fix/DM-12-bump-guzzle-7.19.1", cwd=copie)
        self.assertTrue(msg.startswith("fix(CVE):DM-12 bump guzzlehttp/guzzle to 7.19.1\n"))
        self.assertIn("Signed-off-by: t <t@t>", msg)
        self.assertNotIn("Co-Authored-By", msg)
        self.assertEqual(git("show", "--name-only", "--format=", "origin/fix/DM-12-bump-guzzle-7.19.1", cwd=copie).split(), ["application/composer.lock"])
        calls = Path(log).read_text()
        self.assertIn("--assignee @me", calls)
        self.assertIn("--head fix/DM-12-bump-guzzle-7.19.1", calls)
        # par l'API REST, ci-test en dernier (un label posé après lui relancerait une CI vide)
        poses = [x.split("labels[]=")[1] for x in calls.splitlines() if x.startswith("gh api -X POST repos/vance/frigo/issues/42/labels ")]
        self.assertEqual(poses, ["skip-auto-review", "ci-test"])
        self.assertEqual(self.cve.lit("r3")["pr"], "https://github.com/vance/frigo/pull/42")

    def test_missing_labels_are_reported_until_the_end(self):
        cve = self.cve
        cve.garde("r6", etat(pr="u", cle="DM-1", copie="/x", clone=self.tmp, labels_manquants=["ci-test"]))
        with mock.patch.object(cve, "run"), contextlib.redirect_stdout(io.StringIO()) as out:
            cve.cmd_fin("r6", "DM-1")
        self.assertIn("Labels non posés, à mettre à la main : ci-test. Sans eux, la CI ne démarre pas.", out.getvalue())

    def test_lost_audit_or_unreadable_prs_fail_after_the_gate(self):
        """Jamais le code 3, qui finit en succès : tu as approuvé et rien n'est créé, ça doit se voir."""
        cve = self.cve
        for prepare in (lambda: None, lambda: cve.garde("perdu", etat())):
            prepare()
            with mock.patch.object(cve, "run", return_value=mock.Mock(returncode=1, stdout="", stderr="gh")), \
                    contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as fin:
                cve.cmd_doublon("perdu")
            self.assertEqual(fin.exception.code, 5, out.getvalue())
        carte = cve.carte_gate(etat(prs_lues=False), cve.reglage("vance/frigo"))
        self.assertTrue(carte.startswith("🟠"))
        self.assertIn("n'ont pas pu être lues", carte)

    def test_partial_fix_never_claims_what_stays(self):
        """Un avis sans correctif reste cité, mais pas compté comme pris ; un paquet laissé à une autre PR est annoncé."""
        cve = self.cve
        seul = lambda n: [avis(cve=f"CVE-2026-{n}", advisoryId=f"PKSA-{n}", link="", sources=[])]
        av = {"a/one": seul(1), "b/two": seul(2)}
        e = etat(avis=av, versions_avant={"a/one": "1.0", "b/two": "2.0"}, ecarts=[["a/one", "1.0", "1.1"]], restants={"b/two": av["b/two"]})
        body, desc = cve.corps_pr(e, "DM-12"), cve.description(e)
        self.assertIn("b/two (CVE-2026-2)", body)
        self.assertEqual(cve.deja_pris(av, [{"number": 3, "body": body}])[0], {"a/one": [3]})
        self.assertEqual(cve.titre_ticket(e), "[CVE] frigo Composer – Update a/one to 1.1")  # pas « b/two to 2.0 »
        self.assertNotIn("ne signale plus aucun avis", desc)
        e = etat(pris={"c/three": [5]})
        body, desc = cve.corps_pr(e, "DM-12"), cve.description(e)
        for t in (body, desc):
            self.assertIn("#5 (c/three)", t)
        self.assertNotIn("ne signale plus aucun avis", desc)
        carte = cve.carte_gate(e, cve.reglage("vance/frigo"))
        self.assertTrue(carte.startswith("🟠"))
        self.assertNotIn("audit vert après", carte)

    def test_a_cve_shared_by_two_packages_is_taken_for_the_fixed_one_only(self):
        cve = self.cve
        x = avis(cve="CVE-2026-9", link="", sources=[])
        av = {"a/one": [x], "a/one-more": [x]}
        e = etat(avis=av, versions_avant={"a/one": "1.0", "a/one-more": "1.0"}, ecarts=[["a/one-more", "1.0", "1.1"]], restants={"a/one": [x]})
        self.assertEqual(cve.corriges(e), {"a/one-more": [x]})
        self.assertEqual(cve.deja_pris(av, [{"number": 3, "body": cve.corps_pr(e, "DM-1")}])[0], {"a/one-more": [3]})

    def test_required_job_takes_over_the_other_pr(self):
        cve, r = self.cve, self.cve.reglage("vance/frigo")
        e = etat(remplace={"c/three": [5]})
        for t in (cve.carte_gate(e, r), cve.description(e), cve.corps_pr(e, "DM-1")):
            self.assertIn("Reprend aussi ce que corrige déjà #5 (c/three)", t)
        bloque = cve.carte_gate(etat(restants={"b/two": [avis()]}), r)
        self.assertIn("ne pourra pas être mergée tant que ces avis restent", bloque)
        with mock.patch.object(cve, "run") as run:
            cve.composer("/x", "2.11", "audit")
        self.assertIn("COMPOSER_POLICY_ADVISORIES_BLOCK=0", run.call_args[0])  # un paquet bloqué n'empêche pas les autres
        self.assertNotIn("COMPOSER_NO_SECURITY_BLOCKING=1", run.call_args[0])  # elle lèverait aussi le blocage des paquets malveillants

    def test_required_job_closes_only_what_it_replaces(self):
        """Job requis : pris seulement si une même PR couvre tout ; une PR qui corrige un avis restant est à garder."""
        cve, r = self.cve, self.cve.reglage("vance/frigo")
        seul = lambda n: [avis(cve=f"CVE-2026-{n}", advisoryId=f"PKSA-{n}", link="", sources=[])]
        av = {"a/one": seul(1), "b/two": seul(2)}
        cinq, six = {"number": 5, "body": "CVE-2026-1"}, {"number": 6, "body": "CVE-2026-2"}
        for prs, requis, libre in (([cinq, six], False, True), ([cinq], False, False), ([{"number": 7, "body": "CVE-2026-1 CVE-2026-2"}], True, True)):
            pris = cve.deja_pris(av, prs)[0]
            self.assertEqual((cve.tout_pris(pris, av, r), cve.tout_pris(pris, av, {**r, "bloquant": False})), (requis, libre))
        self.assertEqual(cve.partage_prs(av, {}, [cinq, six]), ({"a/one": [5], "b/two": [6]}, {}))
        self.assertEqual(cve.partage_prs(av, {"b/two": av["b/two"]}, [cinq, six]), ({"a/one": [5]}, {"b/two": [6]}))
        self.assertIn("Les autres PR sont à fermer", cve.remplace_dit({"remplace": {"a/one": [5], "b/two": [6]}}))
        deux = {"b/two": seul(2) + seul(3)}  # deux avis d'un même paquet, chacun dans sa PR : les deux sont à garder
        self.assertEqual(cve.partage_prs(deux, deux, [six, {"number": 8, "body": "CVE-2026-3"}]), ({}, {"b/two": [6, 8]}))
        self.assertIn("ne pas fermer ces autres PR", cve.garder_dit({"garder": {"b/two": [6, 8]}}))
        e = etat(garder={"b/two": [6]})
        for t in (cve.carte_gate(e, r), cve.description(e), cve.corps_pr(e, "DM-1")):
            self.assertIn("#6 (b/two) corrige ce que cette mise à jour ne peut pas corriger : ne pas fermer", t)
            self.assertNotIn("à fermer.", t)

    def test_an_unrated_advisory_is_said_and_listed_first(self):
        cve = self.cve
        self.assertEqual(cve.severite("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H"), "")
        av = {"a/one": [avis(severity="low")], "b/two": [avis(severity="")]}
        self.assertEqual(cve.pire_dit(av), "le plus grave noté : low, 1 avis non noté")
        self.assertEqual(cve.pire_dit({"b/two": [avis(severity=""), avis(severity=None)]}), "2 avis non notés")
        self.assertEqual(cve.pire_dit({"a/one": [avis(severity="low"), avis(severity="High")]}), "le plus grave : high")
        self.assertEqual([x[0] for x in cve.lignes_avis(etat(avis=av))], ["b/two", "a/one"])

    def test_old_audits_are_cleaned_but_never_the_clones(self):
        cve = self.cve
        with tempfile.TemporaryDirectory() as home, mock.patch.object(cve, "HOME", home), mock.patch.object(cve, "run"):
            for nom, jours in (("clones", 90), ("vieux", 31), ("recent", 29)):
                os.makedirs(os.path.join(home, nom))
                t = cve.time.time() - jours * 86400
                os.utime(os.path.join(home, nom), (t, t))
            cve.menage(home, "r1")
            self.assertEqual(sorted(os.listdir(home)), ["clones", "recent"])

    def test_pr_body_says_what_the_audit_saw(self):
        cve = self.cve
        self.assertIn("`plugin-api-version` intacts", cve.corps_pr(etat(), "DM-1"))
        body = cve.corps_pr(etat(hash_change=True, api_change=["2.10.0", "2.11.0"]), "DM-1")
        self.assertNotIn("intacts", body)
        self.assertIn("content-hash du lock change", body)
        self.assertIn("2.10.0 → 2.11.0", body)
        self.assertIn("- [ ] Diff du lock à relire", body)
        self.assertIn("bloque toutes les PR", body)
        with mock.patch.dict(cve.CFG, {"cve": {**REGLAGE, "bloquant": False}}):
            for t in (cve.corps_pr(etat(), "DM-1"), cve.description(etat())):
                self.assertNotIn("bloque toutes les PR", t)
                self.assertIn("sans empêcher le merge", t)

    def test_shared_workflow_skips_advisories_an_open_pr_already_fixes(self):
        """Workflow partagé : un avis cité dans le corps d'une PR ouverte est pris. Tous pris : arrêt (code 3) au relevé
        comme après la gate ; une partie : seuls les autres paquets sont traités."""
        cve = self.cve
        av = {"a/one": [avis(cve="CVE-2026-1")], "b/two": [avis(cve="CVE-2026-2"), avis(cve="CVE-2026-3")]}
        prs = [{"number": 9, "title": "fix(CVE):DM-3 bump a/one", "url": "u9", "body": "[CVE-2026-1](l) [CVE-2026-2](l)",
                "author": {"login": "pam"}},
               {"number": 4, "title": "autre", "url": "u4", "body": "rien à voir"}]
        pris, citent = cve.deja_pris(av, prs)
        self.assertEqual(pris, {"a/one": [9]})  # b/two : un seul de ses deux avis cité, pas pris
        self.assertEqual([(x["number"], x["login"]) for x in citent], [(9, "pam")])
        self.assertEqual(cve.qui(citent), "#9 (@pam)")
        tout = prs + [{"number": 11, "title": "t", "url": "u11", "body": "CVE-2026-2, CVE-2026-3"}]
        self.assertEqual(set(cve.deja_pris(av, tout)[0]), {"a/one", "b/two"})
        # après la gate : tout pris pendant l'attente -> code 3, et l'étape rien affiche pourquoi
        tmp = tempfile.mkdtemp()
        self.cve.garde("r4", etat(avis=av, copie=os.path.join(tmp, "copie"), clone=tmp))
        with mock.patch.dict(cve.CFG, {"cve": {**REGLAGE, "bloquant": False}}), \
                mock.patch.object(cve, "prs_ouvertes", return_value=tout), mock.patch.object(cve, "run"), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as fin:
            cve.cmd_doublon("r4")
        self.assertEqual(fin.exception.code, 3)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cve.main(["cve.py", "rien", "la carte de la gate", "r4"])
        self.assertIn("Déjà pris pendant la gate : #9 (@pam), #11", out.getvalue())
        # une partie seulement : la suite continue
        self.cve.garde("r5", etat(avis=av, copie=tmp, clone=tmp))
        out = io.StringIO()
        self.cve.garde("r5", etat(avis=av, copie=tmp, clone=tmp, sha="abc"))
        with mock.patch.object(cve, "prs_ouvertes", return_value=prs), mock.patch.object(cve, "run", return_value=mock.Mock(stdout="blob")), \
                contextlib.redirect_stdout(out):
            cve.cmd_doublon("r5")
        self.assertIn("cités en partie par #9 (@pam)", out.getvalue())
        # un correctif mergé pendant l'attente : le lock de la base a changé, rien n'est créé
        vu = lambda *a, **k: mock.Mock(stdout=a[-1])
        with mock.patch.object(cve, "prs_ouvertes", return_value=[]), mock.patch.object(cve, "run", side_effect=vu), \
                contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as fin:
            cve.cmd_doublon("r5")
        self.assertEqual(fin.exception.code, 5)
        self.assertIn("a changé sur main depuis le relevé", out.getvalue())

    # ---------- plusieurs dépôts, plusieurs outils ----------
    DEUX = {"epic": "Maintenance {annee}", "labels_retires": ["Unspecified"], "repos": [
        {"repo": "vance/frigo", "labels": ["CVE", "PHP"]},
        {"repo": "vance/api", "outil": "cargo", "points": 0, "labels": ["CVE", "RUST"], "titre_pr": "fix(deps):{cle} bump {paquets} for cargo audit",
         "job": "Security Audit", "env": "STG", "parcours": "un appel à /search", "appareils": "aucun, c'est une API"}]}

    def cargo_etat(self, **kw):
        return etat(repo="vance/api", outil="cargo", dossier=".", versions_avant={"serde_json": "1.0.151"},
                    avis={"serde_json": [{"advisoryId": "RUSTSEC-2026-0650", "aliases": ["CVE-2026-77"], "title": "Stack overflow", "severity": "",
                                          "link": "l", "affectedVersions": "toutes sauf >=1.0.157", "reportedAt": "2026-12-06", "version": "1.0.151"}]},
                    ecarts=[["serde_json", "1.0.151", "1.0.157"]], **kw)

    def test_cron_launches_one_detached_run_per_repo(self):
        c = cfg(cve=self.DEUX, actions={"cve_repo": "beef5678"})
        d = templates.render(templates.load_templates()["cve"], c)
        self.assertEqual([(s["name"], s["step_type"]["type"]) for s in d["steps"]],
                         [("lance_frigo", "TriggerWorkflow"), ("lance_api", "TriggerWorkflow"), ("fin", "Exec")])
        self.assertEqual([(s["sub_workflow_id"], s["sub_workflow_variables"]) for s in d["steps"][:2]],
                         [("beef5678", {"repo": "vance/frigo"}), ("beef5678", {"repo": "vance/api"})])
        # un dépôt dont la gate d'hier attend encore est refusé (clé repo) : les suivants partent quand même
        self.assertEqual([s["on_result"][0]["action"]["step_name"] for s in d["steps"][:2]], ["lance_api", "fin"])
        self.assertEqual(templates.templatize("cve", "workflow", copy.deepcopy(d), c)["definition"], templates.load_templates()["cve"]["definition"])
        noms = [s["name"] for s in templates.render(templates.load_templates()["cve"], cfg(cve={"repos": [{"repo": "a/x"}, {"repo": "b/x"}]}))["steps"]]
        self.assertEqual(noms, ["lance_x_1", "lance_x_2", "fin"])
        ordre = list(templates.TEMPLATES)
        self.assertLess(ordre.index("cve_repo"), ordre.index("cve"))  # l'enfant créé d'abord
        for k in ("cve", "cve_repo"):
            self.assertTrue(templates.skipped(k, {k: v for k, v in c.items() if k != "cve"}))

    def test_each_repo_has_its_own_settings_over_the_common_ones(self):
        cve = self.cve
        with mock.patch.dict(cve.CFG, {"cve": self.DEUX}):
            a, b = cve.reglage("vance/frigo"), cve.reglage("vance/api")
            self.assertEqual((a["outil"], a["dossier"], a["points"], a["epic"]), ("composer", "application", 1, "Maintenance {annee}"))
            self.assertEqual((b["outil"], b["dossier"], b["points"], b["labels_retires"]), ("cargo", ".", 0, ["Unspecified"]))
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as fin:
                cve.reglage("vance/inconnu")
            self.assertEqual(fin.exception.code, 2)
            self.assertIn("vance/inconnu", out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()) as out:
                cve.main(["cve.py", "lances"])
            self.assertIn("relevé demandé pour : frigo, api", out.getvalue())
            self.assertNotIn("un run par dépôt", out.getvalue())  # un lancement a pu être refusé

    def test_cargo_wording_follows_the_repo(self):
        cve, e = self.cve, self.cargo_etat()
        with mock.patch.dict(cve.CFG, {"cve": self.DEUX}):
            self.assertEqual(cve.titre_ticket(e), "[CVE] api Cargo – Update serde_json to 1.0.157")
            self.assertEqual(cve.titre_pr(e, "DM-12"), "fix(deps):DM-12 bump serde_json to 1.0.157 for cargo audit")
            self.assertEqual(cve.branche(e, "DM-12"), "fix/DM-12-bump-serde_json-1.0.157")
            self.assertEqual((cve.lock_de(e), cve.lock_de(etat())), ("Cargo.lock", "application/composer.lock"))
            textes = [cve.description(e), cve.corps_pr(e, "DM-12"), cve.carte_gate(e, cve.reglage("vance/api"))]
        for t in textes:
            self.assertNotRegex(t, r"(?i)composer")
        self.assertIn("cargo update -p serde_json@1.0.151", textes[0])
        self.assertIn("Étant donné STG, quand on vérifie un appel à /search", textes[0])
        self.assertIn("`Cargo.lock`", textes[1])
        self.assertIn("1 AVIS CARGO", textes[2])
        self.assertIn("non notée", textes[2])  # RustSec sans vecteur CVSS

    def test_cargo_audit_reads_vulnerabilities_only(self):
        cve = self.cve
        rapport = {"vulnerabilities": {"list": [{"advisory": {"id": "RUSTSEC-2026-1", "title": "t", "date": "2026-12-06", "aliases": ["CVE-2026-9"],
                                                             "cvss": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"},
                                                "versions": {"patched": [">=1.2.0"], "unaffected": ["<1.0.0"]}, "package": {"name": "a", "version": "1.1.0"}}]},
                   "warnings": {"unmaintained": [{"advisory": {"id": "RUSTSEC-2026-2"}}], "yanked": [{}]}}
        with mock.patch.object(cve, "cargo", return_value=mock.Mock(stdout=json.dumps(rapport), stderr="", returncode=1)):
            av = cve.audit_cargo("/x")
        self.assertEqual(list(av), ["a"])
        self.assertEqual((cve.gid(av["a"][0]), av["a"][0]["severity"], av["a"][0]["affectedVersions"]), ("RUSTSEC-2026-1", "high", "toutes sauf >=1.2.0, <1.0.0"))
        with mock.patch.object(cve, "cargo", return_value=mock.Mock(stdout="", stderr="no such command: `audit`", returncode=101)), \
                contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as fin:
            cve.audit_cargo("/x")
        self.assertEqual(fin.exception.code, 4)  # une panne n'est jamais « aucun avis »
        self.assertIn("no such command", out.getvalue())

    def test_severity_from_the_cvss_vector(self):
        for v, attendu in (("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", "critical"), ("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", "medium"),
                           ("CVSS:3.0/AV:L/AC:H/PR:L/UI:N/S:U/C:L/I:N/A:N", "low"), ("CVSS:4.0/AV:N/AC:L", ""), (None, "")):
            self.assertEqual(self.cve.severite(v), attendu, v)

    def test_cargo_lock_with_two_versions_of_a_package(self):
        cve = self.cve
        lock = lambda *vs: "version = 4\n\n" + "\n".join(f'[[package]]\nname = "a"\nversion = "{v}"\n' for v in vs)
        av, ap = cve.versions(lock("1.0.0", "2.0.0"), "cargo"), cve.versions(lock("1.0.0", "2.0.5"), "cargo")
        self.assertEqual(av, {"a": "1.0.0, 2.0.0"})
        e = etat(outil="cargo", avis={"a": [{"advisoryId": "R", "version": "2.0.0"}]}, versions_avant=av, ecarts=cve.ecarts(av, ap))
        self.assertEqual(cve.cibles(e), [("a", "1.0.0, 2.0.0", "2.0.5")])  # la version saine n'est pas une cible
        self.assertEqual(cve.commande(e), "cargo update -p a@2.0.0")

    def test_open_pr_citing_an_alias_or_a_shortened_list_counts(self):
        """Vu le 2026-12-22 : une PR écrite à la main cite « RUSTSEC-2026-0650, -0649, -0659 »."""
        cve = self.cve
        av = {"a": [{"advisoryId": "RUSTSEC-2026-0650"}, {"advisoryId": "RUSTSEC-2026-0649"}, {"advisoryId": "RUSTSEC-2026-0659"}]}
        pr = lambda corps: [{"number": 24, "body": corps}]
        self.assertEqual(cve.deja_pris(av, pr("(RUSTSEC-2026-0650, -0649, -0659), 0 après"))[0], {"a": [24]})
        self.assertEqual(cve.deja_pris(av, pr("RUSTSEC-2026-0650 et -0649"))[0], {})
        self.assertEqual(cve.deja_pris({"a": [{"advisoryId": "RUSTSEC-2026-1", "aliases": ["CVE-2026-12"]}]}, pr("corrige CVE-2026-12"))[0], {"a": [24]})
        self.assertEqual(cve.deja_pris({"a": [{"advisoryId": "CVE-2026-12"}]}, pr("corrige CVE-2026-123"))[1], [])  # un autre avis


if __name__ == "__main__":
    unittest.main()
