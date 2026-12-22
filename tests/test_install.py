"""Installateur (python3 -m unittest tests/test_install.py) : déroulé complet contre un faux Kronn, sans réseau."""
import copy, io, json, os, re, shutil, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import install, templates  # noqa: E402

PROJECT = "99999999-8888-7777-6666-555555555555"
JIRA = "abcdefab-cdef-abcd-efab-cdefabcdefab"


class FakeKronn:
    LIVE = "bbbbbbbb-1111-2222-3333-444444444444"  # homonyme du cron live : reste d'une installation sans config

    def __init__(self, api):
        self.calls, self.n = [], 0
        self.store = {self.LIVE: {"name": "Le Bureau · live (1 min)", "steps": [{"name": "snapshot"}]}}
        self.qps = {}
        self.skills = {}

    def _id(self):
        self.n += 1
        return f"{self.n:08d}-0000-4000-8000-000000000000"

    def call(self, method, path, body=None, timeout=60):
        self.calls.append((method, path, body))
        if path == "/health":
            return {"ok": True, "version": "0.15.2"}
        if path == "/projects":
            return [{"id": PROJECT, "name": "Front"}]
        if path == "/mcps":
            return {"configs": [{"id": JIRA, "server_id": "mcp-atlassian", "label": "Jira", "is_global": True}]}
        if path == "/skills":  # skills du Bureau (revue et chaîne), publiés avant les workflows
            if method == "GET":
                return [{"id": i, **b} for i, b in self.skills.items()]
            i = "custom-" + body["name"].split("· ")[-1].replace(" ", "-")
            self.skills[i] = body
            return {"id": i, **body}
        if method == "PUT" and path.startswith("/skills/"):
            self.skills[path.split("/")[2]] = body
            return {"id": path.split("/")[2], **body}
        if path == "/agents":
            return [{"agent_type": "ClaudeCode", "name": "Claude Code", "installed": True, "enabled": True}]
        if path == "/workflows" and method == "GET":
            return [{"id": "aaaaaaaa-1111-2222-3333-444444444444", "name": "Revue de PR", "trigger_type": "Cron"}] + \
                   [{"id": i, "name": b["name"], "trigger_type": "Cron"} for i, b in self.store.items() if "steps" in b]
        if path == "/pages" and method == "GET":
            return [{"id": i, "title": b.get("title")} for i, b in self.store.items() if "datasets" in b]
        if path == "/quick-prompts" and method == "GET":
            return [{"id": i, "name": b["name"], "agent": b.get("agent")} for i, b in self.qps.items()]
        if path == "/workflow-steps/test-api-call":
            ep = body["step"]["api_endpoint_path"]
            if ep.endswith("/configuration"):
                return {"success": True, "envelope": {"data": {"columnConfig": {"columns": [
                    {"name": "Backlog", "statuses": [{"id": "1"}]}, {"name": "Doing", "statuses": [{"id": "2"}]},
                    {"name": "Code review", "statuses": [{"id": "3"}]}, {"name": "QA", "statuses": [{"id": "4"}, {"id": "9"}]},
                    {"name": "Ready to ship", "statuses": [{"id": "5"}]}, {"name": "Shipped", "statuses": [{"id": "6"}]}]}}}}
            if ep == "/rest/api/2/status":
                return {"success": True, "envelope": {"data": [
                    {"id": "1", "name": "Open", "statusCategory": {"key": "new"}}, {"id": "2", "name": "Building", "statusCategory": {"key": "indeterminate"}},
                    {"id": "3", "name": "Peer review", "statusCategory": {"key": "indeterminate"}},
                    {"id": "4", "name": "In QA", "statusCategory": {"key": "indeterminate"}}, {"id": "9", "name": "Reopened", "statusCategory": {"key": "indeterminate"}},
                    {"id": "5", "name": "Ready", "statusCategory": {"key": "indeterminate"}}, {"id": "6", "name": "Live", "statusCategory": {"key": "done"}}]}}
            return {"success": True, "data": {"self": "https://acme.atlassian.net/rest/agile/1.0/sprint/1", "name": "S1"}}
        if method == "POST" and path.startswith("/pages/") and path.endswith("/datasets"):
            self.store[path.split("/")[2]]["datasets"].append(body)
            return body
        if method == "POST" and path in ("/pages", "/workflows", "/quick-prompts"):
            i = self._id(); (self.qps if path == "/quick-prompts" else self.store)[i] = body
            return {"id": i}
        if method in ("GET", "DELETE") and path.startswith(("/pages/", "/workflows/", "/quick-prompts/")):
            i = path.split("/")[2]
            box = self.qps if path.startswith("/quick-prompts/") else self.store
            if i not in box:
                raise install.InstallError("404")
            if method == "DELETE":
                del box[i]
                return {}
            b = box[i]
            return {"id": i, "name": b.get("name"), "title": b.get("title"), "datasets": b.get("datasets"),
                    "steps": [{**s, "id": "s-" + s["name"]} for s in b.get("steps", [])]}
        if method == "PUT" or path == "/mcp/workflow-trigger":
            return {}
        raise AssertionError(f"appel inattendu {method} {path}")

    def get(self, path):
        return self.call("GET", path)


# l'équipe installée : le pack fictif (tests/fixtures/pack-exemple) posé en profil « vance » d'un teams/ temporaire
ANSWERS = {"team": "vance", "owner": "p_lynn", "project_id": "1", "reuse": "new", "jira_config": "1", "github_repo": "vance/frigo",
           "ai_agent": "1", "agents": "auto", "mep_workflow": "", "avatar": "editor", "music": "", "confirm": "o"}


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg_path = os.path.join(self.tmp, "bureau.config.json")
        self.teams = os.path.join(self.tmp, "teams")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), os.path.join(self.teams, "vance"))
        self.roster = Path(os.path.join(self.teams, "vance", "roster.json")).read_text()
        self.fakes = []

        def make(api):
            f = FakeKronn(api); self.fakes.append(f); return f
        self.patches = [mock.patch.object(install, "Kronn", side_effect=make),
                        mock.patch.object(install.subprocess, "run", side_effect=FileNotFoundError()),
                        mock.patch.object(install, "org_member", return_value=(True, "membre actif")),
                        mock.patch.object(install.assemble, "TEAMS", self.teams)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        shutil.rmtree(self.tmp)

    def write_answers(self, answers):
        ap = os.path.join(self.tmp, "answers.json")
        Path(ap).write_text(json.dumps(answers))
        return ap

    def run_install(self, answers, *extra):
        ap = self.write_answers(answers)
        with mock.patch("sys.stdout", new=io.StringIO()):
            return install.main(["--config", self.cfg_path, "--answers", ap, *extra])

    def test_full_install_creates_everything_and_writes_config(self):
        self.assertEqual(self.run_install(ANSWERS), 0)
        k = self.fakes[-1]
        posts = [(p, b) for m, p, b in k.calls if m == "POST"]
        page = next(b for p, b in posts if p == "/pages")
        self.assertEqual([d["name"] for d in page["datasets"]], install.DATASETS)
        self.assertEqual(sum(1 for p, _ in posts if p == "/workflows"), 32)  # Mes todos compris ; la mémoire du soir ; Sprint Quest (borne des Combles) ; créer un ticket avec ses 4 sous-workflows (2e étage) et le cron du bilan de la rédaction (avec sa page) ; le cron du bilan des retours (avec sa page, comme corriger) ; déplacer un ticket (Jira connecté) ; dont les 6 modèles d'agents proposés par défaut avec Jira (réestimer, temps gagné par l'IA, issue GitHub, créer un ticket, m'affecter, me désaffecter ; pas la revue de PR sans connexion GitHub), puis remettre une PR à jour et corriger ses commentaires, les agents et les pages de l'écran mural ajoutés depuis la page, commenter un ticket (Jira connecté), parler au canard, le canard d'équipe et répondre aux questions
        self.assertEqual(sum(1 for p, _ in posts if p == "/quick-prompts"), 2)  # interroger un agent, plan vers brouillon
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["owner"], "p_lynn")
        self.assertEqual(cfg["jira"]["config_id"], JIRA)
        self.assertEqual(cfg["jira"]["site"], "https://acme.atlassian.net")  # déduit de la réponse Jira
        self.assertEqual(set(cfg["workflows"]), {"office", "live", "team", "payroll", "canard", "redaction_bilan", "retours_bilan", "memoire"})
        self.assertEqual(set(cfg["skills"]), set(install.templates.BUREAU_SKILLS))  # skills du Bureau, avant les workflows
        self.assertTrue(all(cfg["actions"].values()))
        self.assertEqual(cfg["agents"], [{"key": "dwight", "wf": ["aaaaaaaa"]}])  # ses workflows, pas ceux du Bureau ;
        # Dwight du casting par défaut (team/agents.json), rattaché à « Revue de PR » par son métier : son nom vient du casting
        self.assertEqual(install.assemble.merged(cfg)["agents"][0]["name"], "Dwight")
        self.assertNotIn("seat", cfg["agents"][0])  # sa place : celle que le plan lui donne
        self.assertEqual(os.path.realpath(cfg["layout"]), os.path.realpath(os.path.join(self.teams, "vance", "layouts", "plan.json")))  # plan du profil
        # deuxième passe : les scripts reçoivent la config complète (ids de tous les crons)
        office_put = [b for m, p, b in k.calls if m == "PUT" and p == f"/workflows/{cfg['workflows']['office']}"][-1]
        script = office_put["steps"][0]["collect_api_data"]["sources"][0]["quick_exec"]["args"][1]
        self.assertIn(cfg["workflows"]["live"], script)
        html = next(b for m, p, b in k.calls if m == "PUT" and p.endswith("/html"))["html"]
        self.assertIn('"p_lynn"', html)
        self.assertIn(cfg["actions"]["gate"], html)
        self.assertNotIn(json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())["page_id"], html)  # pas l'id de la démo
        self.assertEqual(sum(1 for m, p, _ in k.calls if p == "/mcp/workflow-trigger"), 7)  # les crons lancés, dont les bilans de la rédaction et des retours

    def test_refuses_kronn_too_old_for_the_page(self):
        """Un Kronn d'avant 0.15.2 refuse une page de plus de 1 Mo : l'installateur s'arrête avant de rien créer."""
        orig = FakeKronn.call

        def call(self_, method, path, body=None, timeout=60):
            return {"ok": True, "version": "0.15.1"} if path == "/health" else orig(self_, method, path, body, timeout)
        with mock.patch.object(FakeKronn, "call", call), self.assertRaisesRegex(install.InstallError, "0.15.2 ou plus"):
            self.run_install(ANSWERS)
        self.assertFalse([1 for m, _p, _b in self.fakes[-1].calls if m == "POST"])

    def test_page_states_the_same_kronn_minimum(self):
        """L'État de l'installation dit le même minimum que l'installateur."""
        js = Path(ROOT, "page", "src", "47-installation.js").read_text()
        self.assertIn(f"KRONN_MIN='{'.'.join(map(str, install.MIN_VERSION))}'", js)

    def test_comment_workflow_only_with_jira(self):
        """« Commenter un ticket » : un ApiCall Jira (POST commentaire), créé seulement si Jira est connecté."""
        self.assertEqual(self.run_install(ANSWERS), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        wf = self.fakes[-1].store[cfg["actions"]["comment"]]
        step = wf["steps"][0]
        self.assertEqual((step["api_method"], step["api_endpoint_path"], step["api_config_id"]), ("POST", "/rest/api/2/issue/{key}/comment", JIRA))
        self.assertTrue(step["api_body"]["body"].startswith("{{comment}}"))  # jamais le placeholder seul : reste du texte
        os.remove(self.cfg_path)  # installation neuve, sans Jira : pas de workflow de commentaire
        self.assertEqual(self.run_install({**ANSWERS, "jira_config": "2"}), 0)  # « Pas de Jira »
        self.assertEqual(json.loads(Path(self.cfg_path).read_text())["actions"]["comment"], "")
        self.assertFalse([b for m, p, b in self.fakes[-1].calls if m == "POST" and p == "/workflows" and "commenter" in b["name"]])

    def test_without_jira_team_cron_has_no_jira_steps(self):
        self.assertEqual(self.run_install({**ANSWERS, "jira_config": "2"}), 0)
        k = self.fakes[-1]
        team = [b for m, p, b in k.calls if m == "POST" and p == "/workflows" and b["name"].startswith("Le Bureau · équipe")][0]
        self.assertNotIn("jira_team", [s["name"] for s in team["steps"]])
        self.assertEqual(json.loads(Path(self.cfg_path).read_text())["jira"], {})

    def test_relaunch_updates_instead_of_creating(self):
        self.run_install(ANSWERS)
        first = self.fakes[-1]
        with mock.patch.object(install, "Kronn", return_value=first):
            self.assertEqual(self.run_install(ANSWERS), 0)
        posts = [p for m, p, _ in first.calls if m == "POST" and p in ("/pages", "/workflows", "/quick-prompts")]
        self.assertEqual(len(posts), 3 + 32 + 2)  # rien de recréé à la relance (la page du Bureau, « Rédaction · bilan » et « Retours · bilan »)

    def test_relaunch_adds_missing_datasets(self):
        self.run_install(ANSWERS)
        first = self.fakes[-1]
        page_id = json.loads(Path(self.cfg_path).read_text())["page_id"]
        first.store[page_id]["datasets"] = [d for d in first.store[page_id]["datasets"] if d["name"] not in ("layout", "actions", "duck", "absences", "mails", "mail_rules", "support", "todos", "atelier", "retours", "redaction", "statuts", "sprintquest", "oeil", "rejeu_resume", "kiosque", "temps_ia")]  # page d'avant
        with mock.patch.object(install, "Kronn", return_value=first):
            self.assertEqual(self.run_install(ANSWERS), 0)
        self.assertEqual([d["name"] for d in first.store[page_id]["datasets"]], install.DATASETS)

    def test_agent_models_proposed_with_the_github_connection(self):
        """#78 : avec une connexion GitHub dans Kronn, la revue de PR est proposée (le cron, accepté, est créé désactivé) ;
        un bouton qui a déjà ton workflow (launch.estimate) ne se voit pas proposer le modèle."""
        gh = "12121212-3434-5656-7878-909090909090"
        orig = FakeKronn.call

        def call(self_, method, path, body=None, timeout=60):
            if path == "/mcps":
                return {"configs": [{"id": JIRA, "server_id": "mcp-atlassian", "label": "Jira", "is_global": True},
                                    {"id": gh, "server_id": "mcp-github", "label": "GitHub", "is_global": True}]}
            return orig(self_, method, path, body, timeout)
        Path(self.cfg_path).write_text(json.dumps({"launch": {"estimate": "e5e5e5e5-0000-4000-8000-000000000000"}}))
        with mock.patch.object(FakeKronn, "call", call):
            self.assertEqual(self.run_install({**ANSWERS, "model_review_cron": "o"}), 0)
        k = self.fakes[-1]
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["github"]["config_id"], gh)
        self.assertEqual(set(cfg["models"]), {"review_child", "review_one", "review_cron", "review_contexte", "review_docs", "review_lecture", "review_securite", "issue",
                                              "ticket", "ticket_recherche", "ticket_redaction", "ticket_critique", "ticket_un", "assign", "unassign", "ai_time"})
        made = {b["name"]: b for m, p_, b in k.calls if m == "POST" and p_ == "/workflows"}
        self.assertIs(made["Le Bureau · relire les PR ouvertes (cron)"]["enabled"], False)
        cron = made["Le Bureau · relire les PR ouvertes (cron)"]
        self.assertTrue(all(s.get("sub_workflow_id") != "" for s in cron["steps"]))
        # la revue d'une PR : ses postes créés avant elle (Kronn vérifie la cible d'un SubWorkflow à l'enregistrement)
        names = [b["name"] for m, p_, b in k.calls if m == "POST" and p_ == "/workflows"]
        child = names.index("Le Bureau · relire une PR (étape commune)")
        self.assertTrue(all(names.index(f"Le Bureau · revue de PR · {t}") < child for t in ("🗺 contexte", "📚 docs", "🔍 lecture", "🔒 sécurité")))
        steps = {s["name"]: s for s in made["Le Bureau · relire une PR (étape commune)"]["steps"]}
        self.assertTrue(all(steps[p]["sub_workflow_id"] for p in templates.REVIEW_POSTES))
        self.assertNotIn("Le Bureau · réestimer un ticket", made)

    def test_microsoft_connection_asked_when_the_pack_has_a_planning(self):
        """Absences : le pack porte le planning, l'installateur propose la connexion Microsoft 365 de Kronn (sans elle, le
        cron n'était jamais créé, sans un mot) ; la fin liste ce qu'il ne peut pas vérifier (droits Jira, SharePoint…)."""
        ms = "31313131-0000-4000-8000-000000000000"
        sp = os.path.join(self.teams, "vance", "settings.json")
        Path(sp).write_text(json.dumps({**json.loads(Path(sp).read_text()),
                                        "microsoft": {"planning": {"site": "vance.sharepoint.com,1,2", "item": "01ABC"}}}))
        orig = FakeKronn.call

        def call(self_, method, path, body=None, timeout=60):
            if path == "/mcps":
                return {"configs": [{"id": JIRA, "server_id": "mcp-atlassian", "label": "Jira", "is_global": True},
                                    {"id": ms, "server_id": "api-microsoft-365", "label": "Microsoft 365", "is_global": True}]}
            return orig(self_, method, path, body, timeout)
        out = io.StringIO()
        with mock.patch.object(FakeKronn, "call", call), mock.patch("sys.stdout", new=out):
            self.assertEqual(install.main(["--config", self.cfg_path, "--answers", self.write_answers(ANSWERS)]), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["microsoft"], {"config_id": ms})  # le planning reste dans le pack
        self.assertIn("absences", cfg["workflows"])
        self.assertIn("Calendrier de l'équipe : oui", out.getvalue())
        self.assertIn("À vérifier toi-même", out.getvalue())
        self.assertIn("SharePoint", out.getvalue())
        self.assertIn("Jira : changer le statut", out.getvalue())

    def test_no_microsoft_connection_says_how_to_get_the_calendar(self):
        sp = os.path.join(self.teams, "vance", "settings.json")
        Path(sp).write_text(json.dumps({**json.loads(Path(sp).read_text()),
                                        "microsoft": {"planning": {"site": "vance.sharepoint.com,1,2", "item": "01ABC"}}}))
        out = io.StringIO()
        with mock.patch("sys.stdout", new=out):
            self.assertEqual(install.main(["--config", self.cfg_path, "--answers", self.write_answers(ANSWERS)]), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertNotIn("microsoft", cfg)
        self.assertNotIn("absences", cfg["workflows"])
        self.assertIn("pas de connexion Microsoft 365 dans Kronn", out.getvalue())
        self.assertIn("Calendrier de l'équipe : non", out.getvalue())

    def test_tools_check_says_what_each_missing_tool_takes_away(self):
        """Outils de la machine (az, claude, docker, Chrome, Pillow, droits de gh) : rien de bloquant, mais dit à
        l'installation plutôt qu'au premier cron en échec."""
        def run(cmd, **kw):
            if cmd[:3] == ["gh", "api", "-i"]:
                return mock.Mock(returncode=0, stdout="HTTP/2.0 200 OK\nX-Oauth-Scopes: gist, read:org\n\n{}")
            raise FileNotFoundError()
        with mock.patch.object(install.subprocess, "run", side_effect=run), \
                mock.patch.object(install.shutil, "which", side_effect=lambda t: "/usr/bin/az" if t == "az" else None), \
                mock.patch.object(install.os.path, "isfile", return_value=False):
            lines = install.check_tools()
        text = "\n".join(lines)
        self.assertEqual(lines[0], "✓ outils : az")
        self.assertIn("gh sans le droit repo, workflow", text)
        self.assertIn("gh auth refresh -s repo,workflow", text)
        self.assertIn("claude absent", text)
        self.assertIn("docker absent : pas de contrôles de la chaîne", text)
        self.assertIn("Chrome absent", text)
        self.assertIn("Pillow absent", text)
        with mock.patch.object(install.subprocess, "run", side_effect=FileNotFoundError()), \
                mock.patch.object(install.shutil, "which", return_value="/x"), mock.patch.object(install, "has_pillow", return_value=True):
            self.assertEqual(install.check_tools(), ["✓ outils : az, claude, docker, Chrome, Pillow"])  # sans gh : dit ailleurs

    def test_reuses_same_named_workflow_instead_of_creating(self):
        answers = {k: v for k, v in ANSWERS.items() if k != "reuse"}  # défaut : homonymes réutilisés
        self.assertEqual(self.run_install(answers), 0)
        k = self.fakes[-1]
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["workflows"]["live"], FakeKronn.LIVE)
        self.assertEqual(sum(1 for m, p, _ in k.calls if m == "POST" and p == "/workflows"), 31)
        self.assertTrue([1 for m, p, _ in k.calls if m == "PUT" and p == f"/workflows/{FakeKronn.LIVE}"])  # mis à jour
        self.assertEqual([a["key"] for a in cfg["agents"]], ["dwight"])

    def test_never_takes_over_another_installation(self):
        k = FakeKronn("http://x")
        k.store["cccccccc-0000-4000-8000-000000000000"] = {"title": "Le Bureau de Michael", "datasets": []}
        k.store[FakeKronn.LIVE]["steps"][0]["page_id"] = "cccccccc-0000-4000-8000-000000000000"
        answers = {kk: v for kk, v in ANSWERS.items() if kk != "reuse"}
        with mock.patch.object(install, "Kronn", return_value=k):
            self.assertEqual(self.run_install(answers), 0)
        self.assertNotEqual(json.loads(Path(self.cfg_path).read_text())["workflows"]["live"], FakeKronn.LIVE)
        self.assertFalse([1 for m, p, _ in k.calls if m == "PUT" and p == f"/workflows/{FakeKronn.LIVE}"])

    def test_own_workflows_on_the_buttons_by_name(self):
        """« Brancher tes propres workflows sur les boutons » : le choix est écrit par nom (branchements), puis l'id de ce
        Kronn va dans launch ; sans réponse, rien n'est branché."""
        self.assertEqual(self.run_install({**ANSWERS, "boutons_perso": "o", "bouton_review": "Revue de PR",
                                           "bouton_review_repo": "projet", "bouton_review_pr": "pr"}), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["branchements"], {"review": {"wf": "Revue de PR", "vars": {"repo": "projet"}}})
        self.assertEqual(cfg["launch"]["review"], {"wf": "aaaaaaaa-1111-2222-3333-444444444444", "vars": {"repo": "projet"}})
        # relance sans y toucher : gardé tel quel, et la question ne porte plus que sur les boutons non branchés
        k = mock.Mock(get=lambda p: [{"id": "aaaaaaaa-1", "name": "Revue de PR"}])
        with mock.patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(install.own_buttons(install.Asker({}), k, cfg, set(), None), cfg["branchements"])

    def test_theme_question(self):
        """Le thème de la page : celui du pack par défaut, ou celui qu'on choisit parmi ceux du dépôt et du pack."""
        self.assertEqual(self.run_install({**ANSWERS, "skin": "newsroom"}), 0)
        self.assertEqual(json.loads(Path(self.cfg_path).read_text())["ui"]["skin"], "newsroom")

    def test_casting_personas_of_a_model_are_not_asked(self):
        """Les personnages qui incarnent un modèle du Bureau (Jim au rebase, Pam au ticket…) se rattachent seuls : pas
        de question pour eux, sauf s'ils étaient déjà rattachés à un de tes workflows."""
        asked = []

        class Ask:
            answers = {}

            def choice(self, qid, prompt, options, default=None):
                asked.append(qid)
                return default

        wfs = [{"id": "aaaaaaaa-1", "name": "Revue de PR"}]
        k = mock.Mock(get=lambda p: wfs)
        with mock.patch("sys.stdout", new=io.StringIO()):
            install.my_agents(Ask(), k, [], set(), install.assemble.team_agents({}))
        self.assertIn("agent_dwight", asked)
        self.assertFalse({"agent_jim", "agent_pam", "agent_pompier", "agent_stanley"} & set(asked))
        asked.clear()
        with mock.patch("sys.stdout", new=io.StringIO()):
            install.my_agents(Ask(), k, [{"key": "jim", "wf": ["aaaaaaaa"]}], set(), install.assemble.team_agents({}))
        self.assertIn("agent_jim", asked)  # déjà rattaché : on lui redemande

    def test_own_workflow_by_id_is_kept_as_is(self):
        mine = "aaaaaaaa-1111-2222-3333-444444444444"
        answers = {**ANSWERS, "reuse": "ask", **{f"reuse_{k}": "new" for k in ("office", "live", "payroll", "avatar", "gate", "relaunch", "ask")},
                   "reuse_team": "id", "reuse_team_id": mine, "reuse_team_mode": "own"}
        self.assertEqual(self.run_install(answers), 0)
        k = self.fakes[-1]
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["workflows"]["team"], mine)
        self.assertEqual(cfg["own"], [mine])
        self.assertFalse([1 for m, p, _ in k.calls if m in ("PUT", "DELETE") and p == f"/workflows/{mine}"])  # jamais touché
        self.assertEqual(cfg["agents"], [])  # branché comme cron équipe : plus un agent
        # désinstallation : tout le Bureau part, sauf le workflow branché tel quel
        import uninstall
        with mock.patch.object(uninstall, "Kronn", return_value=k), mock.patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(uninstall.main(["--config", self.cfg_path, "--dry-run"]), 0)
            self.assertFalse([1 for m, _, _ in k.calls if m == "DELETE"])
            self.assertEqual(uninstall.main(["--config", self.cfg_path, "--yes"]), 0)
        deleted = [p for m, p, _ in k.calls if m == "DELETE"]
        self.assertEqual(len(deleted), 31 + 2 + 1)  # 31 workflows (dont la mémoire du soir, Sprint Quest, les 4 sous-workflows de créer un ticket, les bilans de la rédaction et des retours), les 2 QP, la page
        self.assertNotIn(f"/workflows/{mine}", deleted)
        self.assertEqual(deleted[-1], f"/pages/{cfg['page_id']}")  # la page en dernier
        after = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual((after["page_id"], after["workflows"], after["actions"]), (None, {"team": mine}, {}))
        self.assertEqual(after["owner"], "p_lynn")  # réponses gardées pour une réinstallation

    def test_uninstall_refuses_a_protected_installation(self):
        import uninstall
        install.jdump({"page_id": "11111111-0000-4000-8000-000000000000", "protect": True, "kronn": {"api": "http://x"}}, self.cfg_path)
        with self.assertRaises(install.InstallError):
            uninstall.main(["--config", self.cfg_path, "--yes"])

    def test_own_layout_file(self):
        """Un plan à soi : chemin absolu hors du dépôt, relatif au dépôt dedans (la config reste valable si on le déplace).
        Les deux cas sont posés explicitement : TMPDIR peut être dans le dépôt (agents lancés par Kronn, KT-42)."""
        L = json.loads(Path(os.path.join(ROOT, "layouts", "exemple-startup.json")).read_text())
        inside = tempfile.mkdtemp(dir=ROOT, prefix=".test-plan-")
        self.addCleanup(shutil.rmtree, inside, True)
        outside = self.tmp if not os.path.abspath(self.tmp).startswith(ROOT + os.sep) else tempfile.mkdtemp(dir=os.path.dirname(ROOT))
        if outside != self.tmp:
            self.addCleanup(shutil.rmtree, outside, True)
        for where, expect in ((outside, lambda f: f), (inside, lambda f: os.path.relpath(f, ROOT))):
            mine = os.path.join(where, "mon-plan.json")
            Path(mine).write_text(json.dumps(L))
            if os.path.exists(self.cfg_path):
                os.remove(self.cfg_path)  # une installation neuve par cas
            self.assertEqual(self.run_install({**ANSWERS, "layout": "__file__", "layout_file": mine}), 0)
            self.assertEqual(json.loads(Path(self.cfg_path).read_text())["layout"], expect(mine))
            html = next(b for m, p, b in self.fakes[-1].calls if m == "PUT" and p.endswith("/html"))["html"]
            self.assertIn('"exemple-startup"', html)  # la page embarque ce plan

    def test_invalid_layout_is_refused_before_anything_is_created(self):
        L = json.loads(Path(os.path.join(ROOT, "layouts", "exemple-startup.json")).read_text())
        L["exit"] = [5, 5]
        bad = os.path.join(self.tmp, "casse.json")
        Path(bad).write_text(json.dumps(L))
        with self.assertRaises(install.InstallError) as e:
            self.run_install({**ANSWERS, "layout": "__file__", "layout_file": bad})
        self.assertIn("plan invalide", str(e.exception))
        self.assertFalse([c for c in self.fakes[-1].calls if c[0] in ("POST", "PUT")])

    def test_settings_survive_a_relaunch(self):
        self.run_install(ANSWERS)
        cfg = json.loads(Path(self.cfg_path).read_text())
        hand = {"gitfut": {"p_bob": "bobvance"}, "wiki_posters": ["Five_(2016_film)"], "chrome": False}  # posés à la main
        Path(self.cfg_path).write_text(json.dumps({**cfg, "ui": {"agent_label": "office"}, "protect": True, **hand}))
        with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):
            self.assertEqual(self.run_install(ANSWERS), 0)
        after = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(after["ui"], {"skin": "menthe", "agent_label": "office"})  # thème du profil ajouté, réglage gardé
        self.assertTrue(after["protect"])
        # un thème choisi à la main l'emporte sur celui du profil
        Path(self.cfg_path).write_text(json.dumps({**after, "ui": {"skin": "darkmode"}}))
        with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):
            self.assertEqual(self.run_install(ANSWERS), 0)
        self.assertEqual(json.loads(Path(self.cfg_path).read_text())["ui"], {"skin": "darkmode"})
        self.assertEqual({k: after.get(k) for k in hand}, hand)

    def test_boss_screen_pages_asked_by_id(self):
        """Écran mural : ids complets ou débuts d'id uniques, dans l'ordre donné ; la page du Bureau n'est pas proposée."""
        pages = {"cccc1111-0000-4000-8000-000000000000": {"title": "Revue de PR", "datasets": []},
                 "cccc2222-0000-4000-8000-000000000000": {"title": "CWV", "datasets": []},
                 "dddd3333-0000-4000-8000-000000000000": {"title": "SCSS", "datasets": []}}
        init = FakeKronn.__init__

        def with_pages(f, api):
            init(f, api)
            f.store.update(copy.deepcopy(pages))
        with mock.patch.object(FakeKronn, "__init__", with_pages):
            self.assertEqual(self.run_install({**ANSWERS, "boss_pages": "dddd, cccc2222-0000-4000-8000-000000000000"}), 0)
            self.assertEqual(json.loads(Path(self.cfg_path).read_text())["boss_pages"],
                             ["dddd3333-0000-4000-8000-000000000000", "cccc2222-0000-4000-8000-000000000000"])
        with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):  # relance sur le même Kronn
            with self.assertRaises(install.InstallError):  # « cccc » : deux pages
                self.run_install({**ANSWERS, "boss_pages": "cccc"})
            self.assertEqual(self.run_install({**ANSWERS, "boss_pages": "-"}), 0)
            self.assertEqual(json.loads(Path(self.cfg_path).read_text())["boss_pages"], [])

    def test_mail_accounts_from_mac_mail_and_imap(self):
        """Courrier (#30) : comptes de l'appli Mail et IMAP ; mot de passe au trousseau, jamais dans la config ; cron courrier
        créé ; à la relance, règles gardées ; refuser le courrier retire la clé mail."""
        keys = []
        with mock.patch.object(install, "mac_mail_accounts", return_value=["Exchange", "iCloud"]), \
                mock.patch.object(install, "keychain_set", side_effect=lambda *a: keys.append(a)), \
                mock.patch.object(install, "imap_check", return_value=None):
            answers = {**ANSWERS, "mail": "o", "mail_mac_exchange": "o", "mail_mac_exchange_label": "Pro", "mail_mac_icloud": "n",
                       "mail_imap_0": "o", "mail_imap_0_user": "lynn@gmail.com", "mail_imap_0_label": "Perso",
                       "mail_imap_0_password": "abcd efgh ijkl mnop", "mail_imap_0_primary": "o", "mail_imap_1": "n"}
            self.assertEqual(self.run_install(answers), 0)
            cfg = json.loads(Path(self.cfg_path).read_text())
            pro, perso = cfg["mail"]["accounts"]
            self.assertEqual((pro["id"], pro["provider"], pro["account"]), ("pro", "mac-mail", "Exchange"))
            self.assertEqual((perso["provider"], perso["host"], perso["secret"], perso["only"]),
                             ("imap", "imap.gmail.com", "keychain:pixel-bureau-perso", "category:primary"))
            self.assertNotEqual(pro["color"], perso["color"])
            self.assertEqual(keys, [("pixel-bureau-perso", "lynn@gmail.com", "abcd efgh ijkl mnop")])
            self.assertNotIn("abcd efgh ijkl mnop", Path(self.cfg_path).read_text())  # le mot de passe n'est jamais écrit (_answers compris)
            self.assertIn("courrier", cfg["workflows"])
            # relance : règles posées depuis gardées, compte IMAP gardé sans redemander son mot de passe
            cfg["mail"]["ignore"] = ["atlassian.net"]
            Path(self.cfg_path).write_text(json.dumps(cfg))
            with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):
                self.assertEqual(self.run_install({**answers, "mail_keep_perso": "o", "mail_imap_0": "n"}), 0)
                cfg = json.loads(Path(self.cfg_path).read_text())
                self.assertEqual(cfg["mail"]["ignore"], ["atlassian.net"])
                self.assertEqual([a["id"] for a in cfg["mail"]["accounts"]], ["pro", "perso"])
                self.assertEqual(len(keys), 1)
                # porteurs du pack (defaults.json, mail.messengers) : repris s'il n'y en a pas encore
                with mock.patch.object(install.assemble, "defaults", side_effect=lambda c, f=install.assemble.defaults: {**f(c), "mail": {"messengers": [{"id": "gazette", "carrier": "g_x"}]}}):
                    self.assertEqual(self.run_install({**answers, "mail_keep_perso": "o", "mail_imap_0": "n"}), 0)
                self.assertEqual(json.loads(Path(self.cfg_path).read_text())["mail"]["messengers"], [{"id": "gazette", "carrier": "g_x"}])
                self.assertEqual(self.run_install({**ANSWERS, "mail": "n"}), 0)
                self.assertNotIn("mail", json.loads(Path(self.cfg_path).read_text()))

    def test_env_branch_model_offered_when_the_team_sets_it(self):
        """Modèle env : oui par défaut quand le pack règle env (settings.json), non sinon ; jamais proposé à qui a launch.env."""
        base = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
        ask = lambda: install.Asker(answers={})  # noqa: E731 : chaque question prend sa valeur par défaut
        with mock.patch.object(install.templates, "skipped", return_value=False):
            with mock.patch.object(install.assemble, "merged", side_effect=lambda c: {**c, "env": {"label": "env-branch"}}):
                self.assertIn("env", install.models(ask(), base, {}))
                self.assertNotIn("env", install.models(ask(), {**base, "launch": {"env": "wf-env"}}, {}))
            with mock.patch.object(install.assemble, "merged", side_effect=lambda c: {k: v for k, v in c.items() if k != "env"}):
                self.assertNotIn("env", install.models(ask(), base, {}))

    def test_deploy_model_offered_when_the_team_sets_it(self):
        """Modèle deploy : oui par défaut quand le pack règle deploy (settings.json), non sinon."""
        base = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
        ask = lambda: install.Asker(answers={})  # noqa: E731 : chaque question prend sa valeur par défaut
        with mock.patch.object(install.templates, "skipped", return_value=False):
            with mock.patch.object(install.assemble, "merged", side_effect=lambda c: {**c, "deploy": {"repos": {"a/b": {"envs": {"dev": {}}}}}}):
                self.assertIn("deploy", install.models(ask(), base, {}))
            with mock.patch.object(install.assemble, "merged", side_effect=lambda c: {k: v for k, v in c.items() if k != "deploy"}):
                self.assertNotIn("deploy", install.models(ask(), base, {}))

    def test_support_model_brings_its_posts(self):
        """Modèle support : ses postes (tri, logs, cause, réponse, relecture) viennent avec lui, y compris pour qui l'avait déjà
        (une installation d'avant le découpage les reçoit en relançant install.py)."""
        base = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
        ask = lambda: install.Asker(answers={})  # noqa: E731
        posts = {"support_" + p for p in install.templates.SUPPORT_POSTES}
        with mock.patch.object(install.templates, "skipped", return_value=False):
            self.assertLessEqual(posts, install.models(ask(), base, {"models": {"support": "wf-support"}}))
        self.assertFalse(posts & install.models(install.Asker(answers={"model_support": "n"}), {**base, "support": {}}, {}))
        keys = list(install.templates.TEMPLATES)
        self.assertTrue(all(keys.index(p) < keys.index("support") for p in posts), "enfants créés avant le parent")

    def test_mac_notification_asked_only_with_osascript(self):
        """notify_mac : demandé sur Mac (osascript), oui par défaut, le non est retenu ; ailleurs, aucune question ni clé."""
        which = shutil.which  # le vrai, pris avant le mock (qui remplace shutil.which lui-même)
        with mock.patch.object(install.shutil, "which", side_effect=lambda c: "/usr/bin/osascript" if c == "osascript" else which(c)):
            self.assertEqual(self.run_install(ANSWERS), 0)
            self.assertIs(json.loads(Path(self.cfg_path).read_text())["notify_mac"], True)
            with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):  # relance sur la même installation
                self.assertEqual(self.run_install({**ANSWERS, "notify_mac": "n"}), 0)
            self.assertIs(json.loads(Path(self.cfg_path).read_text())["notify_mac"], False)
        with mock.patch.object(install.shutil, "which", side_effect=lambda c: None if c == "osascript" else which(c)):
            os.remove(self.cfg_path)
            self.assertEqual(self.run_install(ANSWERS), 0)
            self.assertNotIn("notify_mac", json.loads(Path(self.cfg_path).read_text()))

    def test_poche_draws_its_topic_once_and_forgets_it_on_no(self):
        """Bureau de poche : non par défaut ; oui tire un sujet et un secret, gardés à la relance (le téléphone reste
        appairé) ; non retire la clé, même posée avant."""
        self.assertEqual(self.run_install(ANSWERS), 0)
        self.assertNotIn("poche", json.loads(Path(self.cfg_path).read_text()))
        with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):
            self.assertEqual(self.run_install({**ANSWERS, "poche": "o"}), 0)
        first = json.loads(Path(self.cfg_path).read_text())["poche"]
        self.assertRegex(first["topic"], r"^bureau-[\w-]{20,}$")
        self.assertGreaterEqual(len(first["secret"]), 40)
        self.assertEqual(first["ntfy"], "https://ntfy.sh")
        with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):
            self.assertEqual(self.run_install(ANSWERS), 0)  # relance sans réponse : oui gardé, même sujet
        self.assertEqual(json.loads(Path(self.cfg_path).read_text())["poche"], first)
        with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):
            self.assertEqual(self.run_install({**ANSWERS, "poche": "n"}), 0)
        self.assertNotIn("poche", json.loads(Path(self.cfg_path).read_text()))
        self.assertEqual(install.poche_link({"app": "https://x.github.io/b/poche/", "topic": "t", "secret": "k"}),
                         "https://x.github.io/b/poche/#t=t&k=k")

    def test_new_team_by_default_with_the_type_plan(self):
        answers = {k: v for k, v in ANSWERS.items() if k not in ("team", "owner")}
        answers.update(owner="__new__", new_name="Pam", new_person="Pam Beesly", new_role="dev", github_repo="")
        self.assertEqual(self.run_install(answers), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertIsNone(cfg["team"])
        self.assertEqual(cfg["layout"], "layouts/darkmode.json")
        self.assertEqual([p["key"] for p in cfg["people"]], ["p_pam"])
        self.assertEqual(cfg["jira"]["project"], "")  # défauts neutres : rien du profil
        html = next(b for m, p, b in self.fakes[-1].calls if m == "PUT" and p.endswith("/html"))["html"]
        self.assertIn('"p_pam"', html)
        self.assertNotIn("Bob Vance", html)  # pas le roster du profil
        self.assertNotIn('"vance-plan"', html)

    def test_from_scratch_without_any_team_pack_the_page_is_valid_and_starts(self):
        """Installation de zéro, sans profil d'équipe (KT-57) : la page que l'installateur publie passe les contrôles
        du smoke (taille, scripts, blocs d'action, marqueurs) et démarre avec la config écrite, sans démo ni données."""
        import smoke, subprocess
        answers = {k: v for k, v in ANSWERS.items() if k not in ("team", "owner")}
        answers.update(owner="__new__", new_name="Pam", new_person="Pam Beesly", new_role="dev", github_repo="")
        self.assertEqual(self.run_install(answers), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        html = next(b for m, p, b in self.fakes[-1].calls if m == "PUT" and p.endswith("/html"))["html"]
        self.patches[1].stop()  # le vrai subprocess pour node (setUp le remplace pour l'installateur)
        try:
            smoke.fails.clear()
            with mock.patch("sys.stdout", new=io.StringIO()):
                smoke.static_checks(html, cfg)
            self.assertEqual(smoke.fails, [])
            js = ("const {load}=require(process.argv[1]);const cfg=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
                  "const p=load({config:cfg,demo:false,owner:cfg.owner});"
                  "process.stdout.write(p.run('JSON.stringify({data:!!DATA,boss:(chars.find(c=>c.boss)||{}).key||null,keys:chars.filter(c=>c.person).map(c=>c.key)})'))")
            r = subprocess.run(["node", "-e", js, os.path.join(ROOT, "tests", "helpers", "page.js"), self.cfg_path],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr[-800:])
            page = json.loads(r.stdout)
            self.assertTrue(page["data"])  # bureau vide (pas encore de données) mais la page tourne
            self.assertEqual(page["boss"], "p_pam")
            self.assertEqual(page["keys"], ["p_pam"])
        finally:
            self.patches[1].start()  # remis avant tearDown, qui l'arrête

    def test_team_pack_outside_the_repo(self):
        """Pack d'équipe (KT-60) : l'installateur prend le chemin d'un dossier hors du dépôt, y lit l'équipe et son plan,
        écrit ce chemin dans la clé team, et la page publiée a l'équipe, le plan et le thème du pack."""
        pack = os.path.join(self.tmp, "bureau-vance")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), pack)
        answers = dict(ANSWERS, team="__pack__", team_pack=pack, owner="p_bob", github_repo="")
        self.assertEqual(self.run_install(answers), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["team"], pack)
        self.assertEqual(cfg["layout"], os.path.join(pack, "layouts", "plan.json"))  # le plan du pack, proposé par défaut
        html = next(b for m, p, b in self.fakes[-1].calls if m == "PUT" and p.endswith("/html"))["html"]
        self.assertIn('"p_lynn"', html)
        self.assertIn('data-skin="menthe"', html)

    def test_missing_team_pack_is_refused(self):
        answers = dict(ANSWERS, team="__pack__", team_pack=os.path.join(self.tmp, "absent"))
        with self.assertRaisesRegex(install.InstallError, "pack d'équipe introuvable"):
            self.run_install(answers)
        self.assertFalse(os.path.exists(self.cfg_path))  # rien d'écrit

    def test_newcomer_stays_in_the_local_config(self):
        answers = dict(ANSWERS, owner="__new__", new_name="Jan", new_person="Jan Levinson", new_role="po")
        self.assertEqual(self.run_install(answers), 0)
        cfg = json.loads(Path(self.cfg_path).read_text())
        self.assertEqual(cfg["people"], [{"key": "p_jan", "name": "Jan", "role": "Product owner", "person": "Jan Levinson", "roleKind": "po"}])
        self.assertEqual(Path(os.path.join(self.teams, "vance", "roster.json")).read_text(), self.roster)  # roster partagé intact
        html = next(b for m, p, b in self.fakes[-1].calls if m == "PUT" and p.endswith("/html"))["html"]
        self.assertIn('"p_jan"', html)
        self.assertIn('"p_bob"', html)

    def test_team_reserved_to_its_github_organisation(self):
        with mock.patch.object(install, "org_member", return_value=(False, "ton compte GitHub n'est pas membre de vance-refrigeration")):
            with self.assertRaises(install.InstallError) as e:
                self.run_install(ANSWERS)
        self.assertIn("réservée aux membres de vance-refrigeration", str(e.exception))
        self.assertFalse([c for c in self.fakes[-1].calls if c[0] in ("POST", "PUT")])

    def test_github_login_suggests_who_you_are(self):
        roster = [{"key": "p_a", "name": "A", "role": "Dev"}, {"key": "p_b", "name": "B", "role": "Dev", "github": "BeeGH"}]
        asker = install.Asker({})
        with mock.patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(install.who(asker, roster, "beegh"), ("p_b", None))

    def test_dry_run_creates_nothing(self):
        self.assertEqual(self.run_install(ANSWERS, "--dry-run"), 0)
        k = self.fakes[-1]
        self.assertFalse([1 for m, p, _ in k.calls if m in ("POST", "PUT") and p != "/workflow-steps/test-api-call"])
        self.assertFalse(os.path.exists(self.cfg_path))


    def test_jira_statuses_proposed_from_the_board_columns(self):
        """Colonnes du board lues à travers Kronn : chaque statut classé par le nom de sa colonne, sinon sa catégorie Jira."""
        self.assertEqual(self.run_install(ANSWERS), 0)
        j = json.loads(Path(self.cfg_path).read_text())["jira"]
        self.assertEqual({k: j["statuses"][k] for k in ("Open", "Building", "Peer review", "In QA", "Reopened", "Ready", "Live")},
                         {"Open": "todo", "Building": "doing", "Peer review": "review", "In QA": "test", "Reopened": "test",
                          "Ready": "deploy", "Live": "done"})  # « Backlog » et « Doing » : par leur nom ; colonne inconnue : catégorie
        self.assertEqual((j["flow"]["test"], j["flow"]["reopened"], j["done_status"]), ("In QA", "Reopened", "Live"))
        with mock.patch.object(install, "Kronn", return_value=self.fakes[-1]):  # refusé : le classement du profil reste
            self.assertEqual(self.run_install({**ANSWERS, "jira_statuses": "n"}), 0)
        self.assertNotIn("Live", json.loads(Path(self.cfg_path).read_text())["jira"]["statuses"])

    def test_deploy_workflows_and_other_repos_asked(self):
        self.assertEqual(self.run_install({**ANSWERS, "github_prod": "deploy-prod.yml", "github_staging": "",
                                           "github_deploys": "vance/api, acme/new-repo"}), 0)
        g = json.loads(Path(self.cfg_path).read_text())["github"]
        self.assertEqual(g["prod_workflow"], "deploy-prod.yml")
        by = {d["repo"]: d for d in g["deploys"]}
        self.assertEqual(list(by), ["vance/api", "acme/new-repo"])
        self.assertEqual(by["vance/api"]["prod_workflow"], "CD_Deploy-PROD.yaml")  # celui du profil, gardé
        self.assertEqual(by["acme/new-repo"], {"repo": "acme/new-repo", "prod_workflow": "deploy-prod.yml"})
        with self.assertRaises(install.InstallError):
            self.run_install({**ANSWERS, "github_deploys": "pas-un-depot"})
        self.assertNotIn("pr_repos", g)  # PR : par défaut le principal et les dépôts de mises en prod, sans clé (#56)

    def test_pr_repos_asked_main_repo_first(self):
        """#56 : dépôts dont lire les PR, facultatif ; une liste différente du défaut est écrite, dépôt principal en tête."""
        self.assertEqual(self.run_install({**ANSWERS, "github_prod": "deploy-prod.yml", "github_deploys": "vance/api",
                                           "github_pr_repos": "vance/api, acme/outils, vance/api"}), 0)
        g = json.loads(Path(self.cfg_path).read_text())["github"]
        self.assertEqual(g["pr_repos"], ["vance/frigo", "vance/api", "acme/outils"])
        with self.assertRaises(install.InstallError):
            self.run_install({**ANSWERS, "github_pr_repos": "pas-un-depot"})


class GuestsTest(unittest.TestCase):
    """Invités de passage : les communs (hérauts), ceux du profil d'équipe, puis ceux de l'installation, embarqués avec le roster."""

    def test_common_then_profile_then_installation(self):
        import assemble
        pack = os.path.join(ROOT, "tests", "fixtures", "pack-exemple")
        cfg = {"team": pack, "guests": [{"key": "g_x", "name": "X"}]}
        profile = [g["key"] for g in json.loads(Path(os.path.join(pack, "roster.json")).read_text())["guests"]]
        self.assertEqual([g["key"] for g in assemble.guests(cfg)], ["g_gandalf", "g_yoda", "g_facteur", "g_ackbar", "g_marchand", "g_menage"] + profile + ["g_x"])
        self.assertIn("g_hank", profile)
        self.assertEqual([g["key"] for g in assemble.guests({})], ["g_gandalf", "g_yoda", "g_facteur", "g_ackbar", "g_marchand", "g_menage"])  # toute installation, même sans équipe
        self.assertEqual(assemble.guests({"common_guests": False}), [])
        renamed = assemble.guests({"guests": [{"key": "g_yoda", "name": "Le sage", "sprite": "yoda", "on": "prod"}]})
        self.assertEqual([(g["key"], g["name"]) for g in renamed], [("g_gandalf", "Gandalf"), ("g_facteur", "Le facteur"), ("g_ackbar", "L'amiral Ackbar"), ("g_marchand", "Le marchand de sable"), ("g_menage", "L'agent d'entretien"), ("g_yoda", "Le sage")])  # même clé : remplacé (et passé en dernier)
        self.assertTrue({"yoda", "mage", "facteur"} <= set(assemble.sprites({})))  # planches communes (sprites/common.json)
        self.assertIn("sorcier", assemble.sprites(cfg))  # sa planche, tirée de sprites/sorcier/ du pack
        html = assemble.build(demo=False, cfg=dict(json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text()), team=pack))
        self.assertIn('"guests":[{"key":"g_gandalf"', html)



class LaunchTest(unittest.TestCase):
    """Clé launch : les workflows lancés depuis la fiche d'un ticket, avec les noms de variables de chaque installation."""

    def block(self, cfg, aid):
        import assemble
        html = assemble.build(demo=False, cfg=cfg)
        m = re.search(r'<script type="application/kronn-action" data-action-id="' + aid + r'">(.*?)</script>', html, re.S)
        return json.loads(m.group(1)) if m else None

    def test_id_alone_keeps_the_default_variable_names(self):
        cfg = dict(json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text()))
        cfg["launch"] = {"mep": "wf-mep"}
        spec = self.block(cfg, "bureau-mep")
        self.assertEqual(spec["target_id"], "wf-mep")
        self.assertEqual([v["name"] for v in spec["values"]], ["jira_ticket_key", "pr_number"])
        self.assertIsNone(self.block(cfg, "bureau-impl"))  # pas configuré : pas de bouton

    def test_variables_renamed_or_dropped_for_your_workflows(self):
        cfg = dict(json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text()))
        cfg["launch"] = {"mep": {"wf": "wf-mep", "vars": {"ticket": "issue_key", "pr": None}},
                         "review": {"wf": "wf-rev", "vars": {"repo": "project", "pr": "mr"}}}
        mep = self.block(cfg, "bureau-mep")
        self.assertEqual([(v["name"], v["source_ref"]) for v in mep["values"]],
                         [("issue_key", "<page.dataset.actions.tickets.find(key).key>")])  # pr retiré, liaison gardée
        rev = self.block(cfg, "bureau-review")
        self.assertEqual([v["name"] for v in rev["values"]], ["project", "mr"])
        import assemble  # la page reçoit les noms renommés comme clés de data-kronn-bindings
        binds = assemble.action_binds(assemble.build(demo=False, cfg=cfg))
        self.assertEqual((binds["bureau-mep"], binds["bureau-review"]), ({"issue_key": "key"}, {"project": "id", "mr": "id"}))

    def test_env_branch_action_binds_the_pr_and_its_fixed_action(self):
        """launch.env : n° de PR et action relus dans la ligne de la PR (actions.prs[].env), dépôt seulement s'il est nommé ;
        la page reçoit les dépôts du bouton (launch.env.repos, sinon le dépôt principal)."""
        import assemble
        cfg = dict(json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text()))
        self.assertIsNone(self.block(cfg, "bureau-env"))
        self.assertEqual(assemble.env_repos(cfg), [])
        cfg["launch"] = {"env": {"wf": "wf-env", "vars": {"pr": "pr_number", "action": "action"}, "repos": ["acme/front"]}}
        spec = self.block(cfg, "bureau-env")
        self.assertEqual(spec["target_id"], "wf-env")
        self.assertEqual([(v["name"], v["source_ref"]) for v in spec["values"]],
                         [("pr_number", "<page.dataset.actions.prs.find(id).n>"), ("action", "<page.dataset.actions.prs.find(id).env>")])
        self.assertEqual(assemble.env_repos(cfg), ["acme/front"])
        self.assertEqual(assemble.env_repos({**cfg, "launch": {"env": "wf-env"}}), [cfg["github"]["repo"]])

    def test_unknown_role_is_refused(self):
        import assemble
        with self.assertRaises(ValueError) as e:
            assemble.launch({"launch": {"impl": {"wf": "x", "vars": {"pr": "pr"}}}})
        self.assertIn("rôles : ticket", str(e.exception))


class ChaineParalleleTest(unittest.TestCase):
    def test_trois_tickets_en_parallele(self):
        """Le 1er étage a 3 bureaux : la chaîne en fait tourner 3 à la fois (concurrency_limit), l'installateur le dit."""
        impl = next(q for k, q, _ in install.MODELS if k == "impl")
        self.assertIn("3 en parallèle", impl)
        with open(os.path.join(ROOT, "workflows", "templates", "impl_chain.json"), encoding="utf-8") as f:
            d = json.load(f)
        self.assertEqual(d["definition"]["concurrency_limit"], 3)
        self.assertIn("3 en parallèle", d["doc"])


if __name__ == "__main__":
    unittest.main()
