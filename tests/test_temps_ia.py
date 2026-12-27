"""Temps passé IA (python3 -m unittest tests/test_temps_ia.py) : le modèle temps_ia rendu (cron du jeudi, une seule étape
avec des jetons, deux gates, pas créé sans réglage ou sans Jira), et workflows/temps_ia.py : garde-fous du départ (pas de
ticket, pas la semaine de fin de sprint, tableau déjà rempli), relevé des sessions de Claude Code (projets d'outillage,
sans ticket, temps actif, déjà vues), proposition, tri de la page (code TPIA1), aperçu et corps du PUT Jira."""
import base64, contextlib, copy, datetime, importlib, io, json, os, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import templates  # noqa: E402

BASE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
TZP = datetime.timezone(datetime.timedelta(hours=1))
DESC = "Ce ticket centralise le temps passé.\n\n||*Date*||*Workflow*||*Action*||*Détail*||\n| | | | |\n\nFin."


def ms(y, mo, d, h, mi=0):
    return int(datetime.datetime(y, mo, d, h, mi, tzinfo=TZP).timestamp() * 1000)


class TempsIaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.hist = os.path.join(cls.tmp, "history.jsonl")
        c = copy.deepcopy(BASE)
        c["temps_ia"] = {"projets": ["pixel-bureau"], "historique": cls.hist, "cache": os.path.join(cls.tmp, "cache"),
                         "garde": os.path.join(cls.tmp, "garde"), "champs": ["customfield_10102", "customfield_11343"]}
        c.setdefault("workflows", {})["temps_ia"] = "wf-temps-ia"
        cls.cfg = c
        path = os.path.join(cls.tmp, "cfg.json")
        Path(path).write_text(json.dumps(c))
        with mock.patch.dict(os.environ, {"BUREAU_CONFIG": path}), mock.patch.object(sys, "path", [os.path.join(ROOT, "workflows")] + sys.path):
            for m in ("_lib", "_gate", "temps_ia"):
                sys.modules.pop(m, None)
            cls.t = importlib.import_module("temps_ia")

    def call(self, *argv, stdin=""):
        out = io.StringIO()
        code = 0
        with mock.patch.object(sys, "stdin", io.StringIO(stdin)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                self.t.main(["temps_ia.py", *argv])
            except SystemExit as e:
                code = e.code
        return code, out.getvalue()

    def sprint(self, end="2026-12-25T11:00:00.000Z"):
        return {"customfield_10020": [{"state": "closed", "name": "26-49"},
                                      {"state": "active", "name": "26-51", "startDate": "2026-12-11T10:00:00.000Z", "endDate": end}]}

    def test_model_thursday_cron_one_agent_two_gates_skipped_without_setting_or_jira(self):
        d = templates.render(templates.load_templates()["temps_ia"], self.cfg)
        s = json.dumps(d, ensure_ascii=False)
        self.assertNotIn("@@", s)
        self.assertTrue(d["trigger"]["schedule"].startswith("0 ") and d["trigger"]["schedule"].endswith(" * * 4"))
        st = {x["name"]: x for x in d["steps"]}
        self.assertEqual([n for n, x in st.items() if x["step_type"]["type"] == "Agent"], ["archiviste"])
        self.assertEqual([n for n, x in st.items() if x["step_type"]["type"] == "Gate"], ["tri", "validation"])
        self.assertEqual(st["tri"]["gate_request_changes_target"], "archiviste")
        self.assertIn('labels = \\"suivi-ia\\"', json.dumps(st["cherche"]["api_query"]))
        for n in ("cible", "garde", "releve"):  # garde-fous : fin sans agent
            self.assertEqual(st[n]["on_result"][0]["action"]["step_name"], "fin")
        self.assertTrue(st["poste"]["external_effect"])
        self.assertEqual([w["dataset"] for x in d["steps"] if x["step_type"]["type"] == "PublishPageData" for w in x["page_publish"]["writes"]],
                         ["temps_ia", "temps_ia"])
        self.assertTrue(d["workspace_config"]["main_tree_read_only"])
        self.assertFalse(templates.skipped("temps_ia", self.cfg))
        self.assertTrue(templates.skipped("temps_ia", BASE))
        self.assertTrue(templates.skipped("temps_ia_tri", {**self.cfg, "jira": {}}))
        tri = templates.render(templates.load_templates()["temps_ia_tri"], self.cfg)
        self.assertEqual(tri["variables"][0]["name"], "tri_code")

    def test_cible_no_ticket_or_not_end_of_sprint_week_stops(self):
        code, out = self.call("cible", "run-a1", stdin=json.dumps({"issues": []}))
        self.assertEqual(code, 3)
        issues = {"issues": [{"key": "DM-8107", "fields": self.sprint()}]}
        thursday = "2026-12-24T15:00:00+01:00"
        with mock.patch.object(self.t, "lance_par_cron", return_value=True):
            self.assertEqual(self.call("cible", "run-a2", "2026-12-17T15:00:00+01:00", stdin=json.dumps(issues))[0], 3, "fin de sprint pas cette semaine")
            code, out = self.call("cible", "run-a4", thursday, stdin=json.dumps(issues))
        self.assertEqual((code, out.strip()), (0, "DM-8107"))
        with mock.patch.object(self.t, "lance_par_cron", return_value=False):  # à la main : à toute heure
            self.assertEqual(self.call("cible", "run-a5", "2026-12-10T09:00:00+01:00", stdin=json.dumps(issues))[0], 0)

    def test_garde_stops_when_table_already_filled(self):
        self.call("cible", "run-b1", stdin=json.dumps({"issues": [{"key": "DM-8107", "fields": self.sprint()}]}))
        rempli = DESC.replace("| | | | |", "| 11/12 | Kronn | Réglage | x |")
        self.assertEqual(self.call("garde", "run-b1", stdin=json.dumps({"key": "DM-8107", "fields": {"description": rempli}}))[0], 3)
        code, out = self.call("garde", "run-b1", stdin=json.dumps({"key": "DM-8107", "fields": {"summary": "Suivi", "description": DESC}}))
        self.assertEqual(code, 0)

    def test_full_run_releve_propose_tri_apercu_champs_fin(self):
        rows = [  # deux sessions d'outillage, une qui cite un ticket du projet (DM), une hors projet, une hors sprint
            {"display": "ajoute le kiosque", "timestamp": ms(2026, 12, 12, 10), "project": "/Users/x/Sites/pixel-bureau", "sessionId": "s1"},
            {"display": "et le globe", "timestamp": ms(2026, 12, 12, 10, 20), "project": "/Users/x/Sites/pixel-bureau", "sessionId": "s1"},
            {"display": "pause déj", "timestamp": ms(2026, 12, 12, 13), "project": "/Users/x/Sites/pixel-bureau", "sessionId": "s1"},
            {"display": "regarde DM-7731", "timestamp": ms(2026, 12, 15, 9), "project": "/Users/x/Sites/pixel-bureau", "sessionId": "s2"},
            {"display": "corrige la gate", "timestamp": ms(2026, 12, 16, 9), "project": "/Users/x/Sites/pixel-bureau-retours", "sessionId": "s3"},
            {"display": "anime bleach", "timestamp": ms(2026, 12, 16, 9), "project": "/Users/x", "sessionId": "s4"},
            {"display": "vieux", "timestamp": ms(2026, 11, 1, 9), "project": "/Users/x/Sites/pixel-bureau", "sessionId": "s5"}]
        Path(self.hist).write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
        run = "run-c1"
        self.call("cible", run, stdin=json.dumps({"issues": [{"key": "DM-8107", "fields": self.sprint()}]}))
        self.call("garde", run, stdin=json.dumps({"key": "DM-8107", "fields": {"summary": "Suivi", "description": DESC}}))
        code, out = self.call("releve", run, "2026-12-18T15:00:00+01:00")
        self.assertEqual(code, 0)
        r = json.loads(out)
        self.assertEqual([s["id"] for s in r["sessions"]], ["s1", "s3"])
        self.assertEqual(r["sessions"][0]["minutes"], 20 + 30 + 10, "écarts bornés à 30 min, plus 10 min de queue")
        agent = {"lignes": [{"id": "L1", "date": "12/12", "workflow": "Le Bureau · kiosque", "action": "création", "detail": "Bandeau | alertes",
                             "minutes": 60, "pr": "PR #420", "sessions": ["s1"], "garder": True},
                            {"id": "L1", "date": "16/12", "workflow": "Le Bureau · corriger", "action": "Correction", "detail": "Gate",
                             "minutes": 10, "sessions": ["s3"], "garder": False, "raison": "à voir"}]}
        code, out = self.call("propose", run, stdin=json.dumps(agent))
        d = json.loads(out)
        self.assertEqual([l["id"] for l in d["lignes"]], ["L1", "L2"], "ids rendus uniques")
        self.assertEqual(d["lignes"][0]["action"], "Création")
        self.assertEqual(d["lignes"][0]["detail"], "Bandeau / alertes", "pas de | dans une cellule")
        self.assertEqual((d["statut"], d["minutes"], d["points_proposes"]), ("tri", 60, 2))
        self.assertIn("À TRIER · DM-8107", self.call("carte_tri", run)[1])
        # le tri de la page : fusion des deux lignes, points modifiés, approuve la gate tri
        tri = {"run": run, "points": 3, "lignes": [{"id": "L1", "garder": True, "date": "12 → 16/12", "workflow": "Le Bureau · kiosque",
                                                     "action": "Création", "detail": "Bandeau et gate", "minutes": 70, "pr": "PR #420",
                                                     "origines": ["L1", "L2"]}]}
        code_tri = "TPIA1:" + base64.b64encode(json.dumps(tri).encode()).decode()
        sent = []
        with mock.patch.object(self.t, "courant", return_value=d), mock.patch.object(self.t, "send", side_effect=lambda *a, **k: sent.append(a) or {}):
            code, out = self.call("tri", stdin=code_tri)
        self.assertEqual(code, 0)
        self.assertEqual(sent[0][1], f"/workflows/wf-temps-ia/runs/{run}/decide")
        self.assertEqual(sent[0][2]["gate_step"], "tri")
        self.assertEqual(json.loads(out)["statut"], "trie")
        with mock.patch.object(self.t, "courant", return_value={**d, "run": "autre"}):
            self.assertEqual(self.call("tri", stdin=code_tri)[0], 1, "un tri d'un autre run est refusé")
        self.assertEqual(self.call("tri", stdin="TODO1:xx")[0], 1)
        ap = self.call("apercu", run)[1]
        self.assertIn("Story Points et Story Points AI = 3 (proposé : 2)", ap)
        self.assertIn("12 → 16/12 | Le Bureau · kiosque | Création | Bandeau et gate (PR #420) · ~1 h 10", ap)
        code, out = self.call("champs", run)
        body = json.loads(out)
        self.assertEqual(body["key"], "DM-8107")
        f = body["body"]["fields"]
        self.assertEqual((f["customfield_10102"], f["customfield_11343"]), (3, 3))
        self.assertIn("||*Date*||*Workflow*||*Action*||*Détail*||\n| 12 → 16/12 | Le Bureau · kiosque | Création | Bandeau et gate (PR #420) · ~1 h 10 |\n\nFin.",
                      f["description"])
        code, out = self.call("fin", run, stdin=json.dumps({"key": "DM-8107"}))
        self.assertEqual(json.loads(out)["statut"], "poste")
        self.assertEqual(sorted(json.loads(Path(self.t.vus_path()).read_text())["sessions"]), ["s1", "s3"])
        self.assertEqual(self.call("releve", run, "2026-12-18T15:00:00+01:00")[0], 3, "sessions déjà postées : plus rien")
        self.assertEqual(json.loads(self.call("fin", "run-c9", stdin="null")[1])["statut"], "rien")

    def test_angela_runs_reach_the_snapshots_other_bureau_workflows_do_not(self):
        lib = sys.modules["_lib"]
        self.assertEqual(lib.AGENT_CRON_IDS, {"wf-temps-ia"})
        self.assertFalse(lib.bureau_hidden({"id": "wf-temps-ia"}), "Angela : ses runs vont au RDC")
        other = next(v for v in (self.cfg.get("actions") or {}).values() if v)
        self.assertTrue(lib.bureau_hidden({"id": other}))
        self.assertFalse(lib.bureau_hidden({"id": "pas-du-bureau"}))
        # Jim (rebase) et Nate (fix_pr) : boutons des fiches incarnés, leurs runs vont au RDC aussi
        for k in ("rebase", "fix_pr"):
            self.assertFalse(lib.bureau_hidden({"id": self.cfg["actions"][k]}), k)
        cast = {a["key"]: a for a in json.loads(Path(os.path.join(ROOT, "team", "agents.json")).read_text())["agents"]}
        self.assertEqual(cast["jim"]["model"], "rebase")  # Jim incarne le bouton
        self.assertEqual(cast["nate"]["metier"], "retours")  # Nate, agent des retours, rattaché à fix_pr à l'installation
        import assemble
        self.assertIn("temps_ia", assemble.CRON_MODELS)
        self.assertEqual(assemble.page_config(self.cfg)["tempsia_wf"], "wf-temps")
        cast = {a["key"]: a for a in json.loads(Path(os.path.join(ROOT, "team", "agents.json")).read_text())["agents"]}
        self.assertEqual((cast["angela"]["model"], cast["angela"]["role"], cast["angela"]["icon"]), ("temps_ia", "Temps passé IA", "⏱"))

    def test_table_appended_when_description_has_none_and_points_grid(self):
        l = {"date": "1/12", "workflow": "W", "action": "Création", "detail": "D", "minutes": 30, "pr": ""}
        self.assertTrue(self.t.tableau("Texte", [l]).endswith("||Date||Workflow||Action||Détail||\n| 1/12 | W | Création | D · ~30 min |"))
        self.assertEqual([self.t.points_de(m) for m in (30, 60, 150, 300, 419, 629, 630)], [1, 2, 3, 8, 8, 13, 21])


class TempsIaPublieTest(TempsIaTest):
    """Les mêmes passages avec le script publié dans Kronn (modules recopiés, config injectée), pas celui du dépôt."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.t = types.ModuleType("temps_ia_publie")
        exec(compile(templates.script_code("workflows/temps_ia.py", cls.cfg), "temps_ia_publie", "exec"), cls.t.__dict__)


if __name__ == "__main__":
    unittest.main()
