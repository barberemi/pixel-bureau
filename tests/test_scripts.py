"""Scripts des workflows (python3 -m unittest tests/test_scripts.py) : lancés comme dans Kronn, contre un faux Kronn
HTTP et un faux `gh`, sans réseau. Chaque sortie doit être un JSON valide sous la limite de 100 Ko d'une étape Exec."""
import json, os, re, shutil, subprocess, sys, tempfile, threading, unittest
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
LIMIT = 100 * 1024
OFFICE_WF = FIXTURE["workflows"]["office"]
TEAM_WF = FIXTURE["workflows"]["team"]
AGENT_WF = "aaaaaaaa-1111-2222-3333-444444444444"
# horloge figée (KT-56) : les scripts lancés ici lisent BUREAU_TEST_NOW (tests/fakeclock/sitecustomize.py) ; midi à
# Paris par défaut, BUREAU_TEST_NOW=2026-10-12T00:02:00+02:00 pour rejouer le passage de minuit
NOW = datetime.fromisoformat(os.environ.get("BUREAU_TEST_NOW") or
                             datetime.now(ZoneInfo("Europe/Paris")).replace(hour=12, minute=0, second=0, microsecond=0).isoformat())
CLOCK = {"PYTHONPATH": os.path.join(ROOT, "tests", "fakeclock"), "BUREAU_TEST_NOW": NOW.isoformat()}


def iso(minutes_ago=0):
    return (NOW.astimezone(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat().replace("+00:00", "Z")


def run_of(i, status="Success", steps=3, ago=5):
    return {"id": f"{i:08d}-0000-4000-8000-000000000000", "status": status, "started_at": iso(ago + 1), "finished_at": iso(ago),
            "tokens_used": 1200, "trigger_context": {"pr": "42", "secret_token": "x"},
            "step_results": [{"step_name": f"etape_{k}", "step_kind": "Agent", "status": "Failed" if status == "Failed" and k == 0 else "Success",
                              "started_at": iso(ago + 1), "duration_ms": 900, "tokens_used": 400,
                              "output": "---STEP_OUTPUT---{\"error\": \"401 Unauthorized\"}---END_STEP_OUTPUT---" if status == "Failed" else "ok " * 200}
                             for k in range(steps)]}


# PNG 1x1 valide (faux Chrome des miniatures)
PNG_1PX = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

class FakeKronn:
    """Les routes de l'API Kronn que lisent les scripts. `runs_per_wf` : nombre de runs du jour par agent."""

    def __init__(self, runs_per_wf=3, steps=3):
        now = iso(2)
        self.workflows = [
            {"id": AGENT_WF, "name": "Revue de PR", "enabled": True, "trigger_type": "cron", "last_run": {"started_at": now, "finished_at": now, "status": "Success"}},
            # un cron du Bureau RENOMMÉ : il doit rester filtré (par id, pas par nom)
            {"id": OFFICE_WF, "name": "Mon instantané", "enabled": True, "trigger_type": "cron", "last_run": {"started_at": now, "finished_at": now, "status": "Success"}},
            {"id": TEAM_WF, "name": "Le Bureau · équipe", "enabled": True, "trigger_type": "cron", "last_run": {"started_at": now, "finished_at": now, "status": "Failed"}},
        ]
        self.runs = {AGENT_WF: [run_of(i, "Failed" if i == 0 else "Success", steps) for i in range(runs_per_wf)],
                     OFFICE_WF: [run_of(900)], TEAM_WF: [run_of(901, "Failed")]}
        self.datasets = []  # datasets de la page (GET /pages/{id})
        self.pages = {}  # autres pages Kronn par id (écran mural, pages_snapshot.py)
        self.page_wfs = {}  # id de page -> workflows qui y publient (GET /pages/{id}/workflows, « ↻ Rafraîchir »)
        self.defs = {}  # id de workflow -> étapes de sa définition (GET /workflows/{id}), sinon celles par défaut
        self.details = {}  # id de run -> step_results du détail du run (sorties complètes)
        self.posts = []  # (chemin, corps) des POST reçus
        self.refreshes = []  # corps des relances d'un cron du Bureau (refresh() de _lib.py, à la fin d'une action), hors posts
        self.disc_details = {}  # id de discussion -> détail (GET /discussions/{id}, avec ses messages)
        self.questions = {}  # id de discussion -> questions (GET /discussions/{id}/questions)
        self.variables = {}  # id de workflow -> variables de lancement (GET /workflows/{id})
        self.disc_pages = []  # numéros de page des GET /discussions reçus (0 : sans page)
        self.quotas = None  # GET /orchestration/provider-quotas (Kronn 0.15.1) : [{provider, blocked, reset_at}] ; None : route absente (404)
        self.broken = set()  # routes en échec (404), pour les échecs partiels (#8) : "/projects", "/stats/tokens"…
        self.discussions = [
            {"id": "d1", "title": "Pourquoi ça casse ?", "agent": "ClaudeCode", "participants": ["ClaudeCode"], "message_count": 4,
             "archived": False, "created_at": now, "updated_at": now, "workflow_run_id": None, "project_id": "p1"},
            {"id": "d2", "title": "Le Bureau · interroger un agent", "agent": "ClaudeCode", "participants": [], "message_count": 2,
             "archived": False, "created_at": now, "updated_at": now, "project_id": "p1"},
        ]

    def route(self, path):
        p = urlparse(path).path.removeprefix("/api")
        if p in self.broken:
            raise KeyError(path)
        if p == "/workflows":
            return self.workflows
        m = re.fullmatch(r"/workflows/([\w-]+)/runs/([\w-]+)", p)
        if m:  # détail d'un run : les sorties des étapes (la liste ne les porte pas)
            return next(dict(r, step_results=self.details.get(r["id"], r["step_results"])) for r in self.runs[m.group(1)] if r["id"] == m.group(2))
        m = re.fullmatch(r"/workflows/([\w-]+)/runs", p)
        if m:
            return self.runs.get(m.group(1), []) if "offset=0" in path or "offset" not in path else []
        m = re.fullmatch(r"/workflows/([\w-]+)", p)
        if m:
            return {"id": m.group(1), "trigger": {"schedule": "*/10 4-20 * * *"}, "variables": self.variables.get(m.group(1), []),
                    "concurrency_key": getattr(self, "cles", {}).get(m.group(1)),
                    "steps": self.defs.get(m.group(1)) or ([{"name": "gate", "step_type": {"type": "Gate"}}] if m.group(1) == AGENT_WF else [])}
        m = re.fullmatch(r"/pages/([\w-]+)/workflows", p)
        if m:
            return self.page_wfs.get(m.group(1), [])
        if p == "/pages":  # liste des pages Kronn (« + Ajouter » de l'écran mural, #61), le Bureau compris
            return [{"id": FIXTURE["page_id"], "title": "Le Bureau"}] + [{"id": k, "title": v.get("title")} for k, v in self.pages.items()]
        m = re.fullmatch(r"/pages/([\w-]+)", p)
        if m and m.group(1) == FIXTURE["page_id"] and m.group(1) not in self.pages:
            return {"datasets": self.datasets}
        if m and m.group(1) in self.pages:
            return self.pages[m.group(1)]
        if m and self.pages:
            raise KeyError(path)  # page supprimée
        if m:
            return {"datasets": self.datasets}
        if p == "/projects":
            return [{"id": "p1", "name": "Front"}]
        if p == "/discussions":  # comme Kronn : page > 0 = une page (per_page plafonné à 200, updated_at décroissant), sinon tout
            q = parse_qs(urlparse(path).query)
            page, per = int(q.get("page", ["0"])[0]), min(int(q.get("per_page", ["50"])[0]), 200)
            self.disc_pages.append(page)
            if not page:
                return self.discussions
            ordered = sorted(self.discussions, key=lambda d: str(d.get("updated_at") or ""), reverse=True)
            return ordered[(page - 1) * per:page * per]
        m = re.fullmatch(r"/discussions/([\w-]+)", p)
        if m and m.group(1) in self.disc_details:
            return self.disc_details[m.group(1)]
        m = re.fullmatch(r"/discussions/([\w-]+)/questions", p)
        if m:
            qs = self.questions.get(m.group(1), [])
            return {"questions": qs, "pending_count": sum(q["state"] == "pending" for q in qs)}
        if re.fullmatch(r"/discussions/[\w-]+/important", p):
            return {"total": 1}
        if p == "/orchestration/provider-quotas" and self.quotas is not None:
            return self.quotas
        if p == "/stats/tokens":
            return {"total_cost": {"recorded_usd": 12.5}, "discussion_tokens": 2_500_000}
        raise KeyError(path)

    def post(self, path, body):
        """POST reçus (duck_start.py) : création d'une discussion, puis lancement de l'agent (/run, flux SSE)."""
        if urlparse(path).path.removeprefix("/api") == "/mcp/workflow-trigger" and body.get("workflow_id") in FIXTURE["workflows"].values():
            self.refreshes.append(body)  # tests/test_refresh.py
            return {"run_id": "run-cron"}
        self.posts.append((urlparse(path).path.removeprefix("/api"), body))
        p = self.posts[-1][0]
        if p == "/discussions":
            return {"id": "dd000001", "title": body["title"]}
        if re.fullmatch(r"/discussions/[\w-]+/run", p):
            return None
        if p == "/mcp/workflow-trigger":  # relaunch.py
            return {"run_id": "run-lance"}  # enveloppé en {success, data} par le faux serveur
        m = re.fullmatch(r"/discussions/([\w-]+)/questions/([^/]+)/(answer|decline)", p)
        if m:  # question_answer.py : la question passe à answered / declined (id Kronn « question:<discussion>:<n> », encodé)
            q = next(x for x in self.questions[m.group(1)] if x["id"] == unquote(m.group(2)))
            q["state"] = "answered" if m.group(3) == "answer" else "declined"
            return q
        raise KeyError(path)


def serve(fake):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                code, body = 200, json.dumps({"success": True, "data": fake.route(self.path)}).encode()
            except KeyError:
                code, body = 404, b'{"success":false}'
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"null")
            try:
                data = fake.post(self.path, body)
                code = 200
                out = b"event: done\ndata: {}\n\n" if data is None else json.dumps({"success": True, "data": data}).encode()
            except KeyError:
                code, out = 404, b'{"success":false}'
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(out)

        def do_PATCH(self):  # tâches Kronn (todos.py, tests/test_todos.py)
            body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"null")
            try:
                code, out = 200, json.dumps({"success": True, "data": fake.patch(self.path, body)}).encode()
            except (KeyError, AttributeError):
                code, out = 404, b'{"success":false}'
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(out)

        def do_DELETE(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *a):
            pass
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class ScriptsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bin = os.path.join(self.tmp, "bin")  # PATH des scripts : rien d'autre que le faux gh éventuel
        os.makedirs(self.bin)
        self.srv = None

    def tearDown(self):
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
        shutil.rmtree(self.tmp)

    def kronn(self, fake):
        if self.srv:  # un nouveau faux Kronn dans le même test : l'ancien est arrêté et sa socket fermée
            self.srv.shutdown()
            self.srv.server_close()
        self.srv = serve(fake)
        return f"http://127.0.0.1:{self.srv.server_address[1]}/api"

    def fake_gh(self, outputs):
        """Faux `gh` : sa sortie selon le sous-commande (« pr list --state open » -> outputs["open"], …) ; outputs["by_repo"]
        = {"owner/repo": {...}} répond par dépôt (--repo), et "FAIL" à la place d'une liste fait échouer l'appel (#56)."""
        data = os.path.join(self.tmp, "gh.json")
        with open(data, "w") as fh:
            json.dump(outputs, fh)
        path = os.path.join(self.bin, "gh")
        with open(path, "w") as fh:
            fh.write(f"""#!{sys.executable}
import hashlib, json, sys
from pathlib import Path
a = sys.argv[1:]
def call(s):
    with open({data!r} + ".calls", "a") as fh:
        fh.write(s + "\\n")
call(" ".join(a))
d = json.loads(Path({data!r}).read_text())
key = ("open" if "open" in a else "merged") if a[0] == "pr" else "releases" if a[0] == "release" else \\
      "branch" if "Deploy_Branch" in " ".join(a) else "staging" if "NONPROD" in " ".join(a) or "staging" in " ".join(a) else "prod"
if a[:2] == ["api", "graphql"]:  # requête des PR ouvertes d'un dépôt (fils, CI, labels, remarques) : d["api"]["graphql"]
    v = (d.get("api") or {{}}).get("graphql")
    print(v if v is not None else "")
    sys.exit(0 if v is not None else 1)
if a[0] == "api" and "--jq" in a:  # gh api <chemin> --jq … (#74 : tête d'une base, retard d'une PR) : d["api"][chemin]
    v = (d.get("api") or {{}}).get(a[1])
    print(v if v is not None else "")
    sys.exit(0 if v is not None else 1)
if a[0] == "api":  # gh api -i [-H If-None-Match: …] …/actions/workflows/<fichier>/runs : en-têtes, ETag, 304
    body = json.dumps({{"workflow_runs": [{{"status": r["status"], "conclusion": r["conclusion"], "created_at": r["createdAt"],
        "updated_at": r["updatedAt"], "display_title": r["displayTitle"], "html_url": r["url"],
        "head_branch": r.get("branch"), **({{"actor": {{"login": r["by"]}}}} if r.get("by") else {{}})}} for r in d.get(key, [])]}})
    etag = 'W/"' + hashlib.sha1(body.encode()).hexdigest() + '"'
    if "If-None-Match: " + etag in a:
        call("304")
        print("HTTP/2.0 304 Not Modified\\r\\nEtag: " + etag + "\\r\\n\\r\\n")
        sys.exit(1)
    print("HTTP/2.0 200 OK\\r\\nEtag: " + etag + "\\r\\n\\r\\n" + body)
    sys.exit(0)
repo = a[a.index("--repo") + 1] if "--repo" in a else ""
val = (d.get("by_repo") or {{}}).get(repo, d).get(key, [])
if isinstance(val, list) and "--limit" in a:  # comme gh : --limit borne la liste
    val = val[:int(a[a.index("--limit") + 1])]
if val == "FAIL":
    print("GraphQL: Could not resolve to a Repository with the name '" + repo + "'.", file=sys.stderr)
    sys.exit(1)
print(json.dumps(val))
""")
        os.chmod(path, 0o755)

    def run_raw(self, name, text, api=None):
        """Lance le script avec ce texte tel quel sur stdin ; renvoie le processus terminé (sans exiger de succès)."""
        cfg = dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=api or "http://127.0.0.1:9/api"))
        cfg_path = os.path.join(self.tmp, "bureau.config.json")
        with open(cfg_path, "w") as fh:
            json.dump(cfg, fh)
        env = {"BUREAU_CONFIG": cfg_path, "HOME": self.tmp, "PATH": self.bin, **CLOCK}
        return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", name)], input=text, capture_output=True, text=True,
                              env=env, timeout=60)

    def run_script(self, name, stdin=None, api=None, args=(), **extra):
        cfg = dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=api or "http://127.0.0.1:9/api"), **extra)
        cfg_path = os.path.join(self.tmp, "bureau.config.json")
        with open(cfg_path, "w") as fh:
            json.dump(cfg, fh)
        env = {"BUREAU_CONFIG": cfg_path, "HOME": self.tmp, "PATH": self.bin, **CLOCK}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", name), *args], input=json.dumps(stdin) if stdin is not None else "",
                           capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(r.returncode, 0, f"{name} : {r.stderr[-800:]}")
        self.assertLess(len(r.stdout.encode()), LIMIT, f"{name} : sortie de {len(r.stdout.encode())} octets")
        self.stderr = r.stderr  # avertissements du run (#8), lus par les tests des échecs partiels
        return json.loads(r.stdout)

    # ---------- équipe ----------
    def team_input(self, n_issues=4, moves=1, github=None):
        today = NOW.astimezone(timezone.utc).isoformat()
        people = [("acc-1", "Darryl Martin"), ("acc-2", "Jan Dupont")]
        issues = []
        for i in range(n_issues):
            acc, name = people[i % 2]
            issues.append({"key": f"DM-{100 + i}", "fields": {
                "summary": f"Ticket {i} " + "x" * 120, "status": {"name": ["En cours", "To Review", "To Test", "Inconnu"][i % 4]},
                "assignee": None if i == n_issues - 1 else {"accountId": acc, "displayName": name},
                "issuetype": {"name": "Story"}, "updated": today, "created": today, "customfield_10016": 3},
                "changelog": {"histories": [{"created": today, "author": {"accountId": acc, "displayName": name},
                                             "items": [{"field": "status", "fromString": "À faire", "toString": "En cours"}]}] * moves}})
        gh = github if github is not None else {
            "open": [{"number": 7, "title": "DM-100 corrige le menu", "author": {"login": "dmartin", "name": "Darryl Martin"}, "headRefName": "feat/DM-100-menu", "ci": "ok", "env_url": "https://www.dm100.testing.example.com", "env_at": "2026-10-01T08:00:00Z",
                      "isDraft": False, "reviewDecision": "APPROVED", "url": "https://x/7", "updatedAt": today, "createdAt": today,
                      "latestReviews": [], "reviewRequests": ["michaelscott"]}],
            "merged": [], "releases": [], "staging": [], "prod": [], "errors": []}
        return {"sprint": {"name": "S42", "startDate": today, "endDate": today}, "issues": issues, "closed": [], "github": gh,
                "work": {"written": [], "po_triage": None, "sm_triage": None, "qa_ok": None, "qa_back": None},
                "roles": {"po": "", "sm": "", "qa": ""}}

    def test_team_shape_prev_sprint_keeps_planned_end(self):
        """Sprint clôturé (#pizzas) : date de clôture (end) et fin prévue (planned_end), jour des pizzas même clôturé le matin."""
        data = self.team_input()
        closed = {"id": 41, "name": "S41", "state": "closed", "completeDate": "2026-10-16T09:59:42Z", "endDate": "2026-10-16T14:00:00Z"}
        data["closed"] = [{"key": "DM-90", "fields": {"summary": "Livré", "status": {"name": "Done"}, "assignee": {"accountId": "acc-1", "displayName": "Darryl Martin"},
                                                    "issuetype": {"name": "Story"}, "customfield_10020": [closed], "customfield_10016": 2}}]
        ps = self.run_script("team_shape.py", data)["prev_sprint"]
        self.assertEqual((ps["name"], ps["end"], ps["planned_end"]), ("S41", "2026-10-16T09:59:42Z", "2026-10-16T14:00:00Z"))

    def test_team_shape_marks_events_seen_late_for_live_scenes(self):
        """Gandalf, soucoupe-mère : un changement de statut appris en retard par ce cron (toutes les 10 min) porte l'heure
        où il a été vu (seen), pour que la scène se joue en direct ; rien au premier passage, ni au-delà de 20 min."""
        def data(moves):
            d = self.team_input(n_issues=len(moves))
            for it, ago in zip(d["issues"], moves):
                it["changelog"]["histories"] = [{"created": iso(ago), "author": {"accountId": "acc-1", "displayName": "Darryl Martin"},
                                                 "items": [{"field": "status", "fromString": "To Test", "toString": "Reopen"}]}]
            return d
        seen = lambda out: {e["key"]: e.get("seen") for e in out["events"] if e["kind"] == "move"}  # noqa: E731
        self.assertEqual(seen(self.run_script("team_shape.py", data([6]))), {"DM-100": None}, "premier passage : rien de décalé")
        out = seen(self.run_script("team_shape.py", data([6, 4, 30, 0.5])))
        self.assertIsNone(out["DM-100"], "déjà vu au passage précédent, à l'heure")
        self.assertEqual(out["DM-101"], NOW.astimezone(timezone.utc).isoformat(timespec="seconds"), "appris 4 min après : vu maintenant")
        self.assertIsNone(out["DM-102"], "30 min de retard (cron arrêté) : la scène est passée")
        self.assertIsNone(out["DM-103"], "moins d'une minute : à l'heure")
        cache = json.loads(Path(self.tmp, ".cache", "pixel-bureau", "team_seen.json").read_text())
        self.assertEqual(len([k for k in cache if k.startswith("move|")]), 4, "seulement les événements du jour")
        self.assertTrue(any(k.startswith("pr|") for k in cache), "les PR ouvertes aussi (l'amiral Ackbar d'une grosse PR)")
        Path(self.tmp, ".cache", "pixel-bureau", "team_seen.json").write_text("{pas du json")
        self.assertEqual(seen(self.run_script("team_shape.py", data([4]))), {"DM-100": None}, "cache illisible : comme un premier passage")

    def test_team_shape_groups_tickets_and_prs(self):
        out = self.run_script("team_shape.py", self.team_input())
        names = {p["name"]: p for p in out["people"]}
        self.assertEqual(set(names), {"Darryl Martin", "Jan Dupont"})
        self.assertEqual([t["key"] for t in names["Darryl Martin"]["tickets"]], ["DM-100", "DM-102"])
        self.assertEqual(names["Darryl Martin"]["prs"][0]["req"], ["michaelscott"])
        self.assertEqual(names["Darryl Martin"]["prs"][0]["head"], "feat/DM-100-menu")  # « 🚀 Déployer la branche »
        pr0 = names["Darryl Martin"]["prs"][0]
        self.assertEqual((pr0["ci"], pr0["env_url"], pr0["env_at"]), ("ok", "https://www.dm100.testing.example.com", "2026-10-01T08:00:00Z"))
        self.assertEqual(out["unassigned"], [])  # le ticket sans assigné est dans un statut inconnu : ignoré
        self.assertTrue(out["sources"]["jira"] and out["sources"]["github"])
        self.assertNotIn("truncated", out)

    def test_team_shape_carries_jira_priority_and_board_rank(self):
        """Priorité Jira (icône de la page) et rang du board (étape board_rank, API Agile) sur chaque ticket ; sans
        lecture du board : pas de rang, l'ordre d'avant."""
        inp = self.team_input()
        a, b = [i for i in inp["issues"] if i["key"] in ("DM-100", "DM-102")]
        a["fields"]["priority"] = {"name": "High"}
        inp["rank"] = [{"key": "DM-102"}, {"key": "DM-100"}]
        out = self.run_script("team_shape.py", inp)
        t = {x["key"]: x for p in out["people"] for x in p["tickets"]}
        k0, k1 = "DM-100", "DM-102"
        self.assertEqual((t[k0]["prio"], t[k0]["rank"], t[k1]["rank"]), ("High", 1, 0))
        self.assertNotIn("prio", t[k1])
        inp.pop("rank")  # jira_team lu sur le board : le rang est la position du ticket
        t = {x["key"]: x for p in self.run_script("team_shape.py", inp)["people"] for x in p["tickets"]}
        pos = [i["key"] for i in inp["issues"]]
        self.assertEqual((t[k0]["rank"], t[k1]["rank"]), (pos.index(k0), pos.index(k1)))

    def test_team_shape_flags_tickets_whose_ai_time_is_posted(self):
        """#79 : label de suivi du temps gagné par l'IA (jira.ai_feedback.label, sinon temps_gagne_ia) -> ai_fb, qui grise
        le bouton de la fiche ; aucun autre label n'est publié."""
        inp = self.team_input()
        a, b = [i for i in inp["issues"] if i["key"] in ("DM-100", "DM-102")]
        a["fields"]["labels"] = ["front", "temps_gagne_ia"]
        b["fields"]["labels"] = ["feedback_ia"]
        t = {x["key"]: x for p in self.run_script("team_shape.py", inp)["people"] for x in p["tickets"]}
        self.assertEqual((t["DM-100"].get("ai_fb"), t["DM-102"].get("ai_fb")), (True, None))
        self.assertNotIn("labels", t["DM-100"])
        jira = dict(FIXTURE["jira"], ai_feedback={"label": "feedback_ia"})
        t = {x["key"]: x for p in self.run_script("team_shape.py", inp, jira=jira)["people"] for x in p["tickets"]}
        self.assertEqual((t["DM-100"].get("ai_fb"), t["DM-102"].get("ai_fb")), (None, True))

    def test_team_shape_points_follow_the_field_order_and_keep_zero(self):
        """Champ du board d'abord (Story Points) ; un 0 posé compte, l'estimation ne le remplace pas (cas DM-7852)."""
        inp = self.team_input(n_issues=2)
        inp["issues"][0]["fields"].update({"customfield_10016": 3, "customfield_10102": 0})
        inp["issues"][1]["fields"].update({"customfield_10016": 1, "customfield_10102": None})
        jira = dict(FIXTURE["jira"], points_fields=["customfield_10102", "customfield_10016"])
        out = self.run_script("team_shape.py", inp, jira=jira)
        pts = {t["key"]: t["points"] for t in [t for p in out["people"] for t in p["tickets"]] + out["unassigned"]}
        self.assertEqual(pts, {"DM-100": 0, "DM-101": 1})  # 0 gardé ; sans Story Points, repli sur l'estimation

    def test_team_shape_new_tickets_with_their_author(self):
        """Tickets créés depuis le dernier daily (étape new_tickets) : numéro, titre, statut, auteur ; null = étape retirée."""
        inp = self.team_input()
        inp["new_tickets"] = [{"key": "DM-900", "fields": {"summary": "Nouveau besoin " + "y" * 200, "status": {"name": "En cours"},
                               "issuetype": {"name": "Bug"}, "created": "2026-10-01T10:08:00.000+0200",
                               "reporter": {"accountId": "acc-2", "displayName": "Jan Dupont"}}}]
        out = self.run_script("team_shape.py", inp)
        t = out["new_tickets"][0]
        self.assertEqual((t["key"], t["by"], t["by_name"], t["type"], t["status"]), ("DM-900", "acc-2", "Jan Dupont", "Bug", "En cours"))
        self.assertEqual(len(t["summary"]), 110)
        inp["new_tickets"] = None  # sans Jira, l'étape est retirée du rendu et sa référence devient null
        self.assertEqual(self.run_script("team_shape.py", inp)["new_tickets"], [])

    def test_team_shape_no_more_planning(self):
        """Plus de scène du sprint planning en mode TV (#311) : le cron équipe ne prépare plus les tickets à estimer."""
        self.assertNotIn("planning", self.run_script("team_shape.py", self.team_input()))

    def test_team_shape_real_age_from_status_history(self):
        d = self.team_input(n_issues=2, moves=0)
        bascule = "2026-10-02T16:13:27.490+0200"  # bascule de sprint : réécrit updated, pas le statut
        a, b = d["issues"]
        a["fields"].update(updated=bascule, created="2025-05-22T14:25:19.116+0200")
        a["changelog"]["histories"] = [
            {"created": "2026-09-20T10:00:00.000+0200", "items": [{"field": "status", "fromString": "En cours", "toString": "To Review"}]},
            {"created": "2026-09-01T09:00:00.000+0200", "items": [{"field": "status", "fromString": "À faire", "toString": "En cours"}]},
            {"created": bascule, "items": [{"field": "Sprint", "fromString": "S41", "toString": "S42"}]}]
        b["fields"].update(updated=bascule, created="2026-09-15T08:00:00.000+0200")  # jamais changé de statut
        out = self.run_script("team_shape.py", d)
        since = {t["key"]: t["since"] for t in [x for p in out["people"] for x in p["tickets"]] + out["unassigned"]}
        self.assertEqual(since[a["key"]], "2026-09-20T10:00:00.000+0200")
        self.assertEqual(since[b["key"]], "2026-09-15T08:00:00.000+0200")
        pr = next(x for p in out["people"] for x in p["prs"])
        self.assertTrue(pr["created"])  # création de la PR, gardée pour l'âge de « PR sans review »

    def test_team_shape_status_from_bulkfetch(self):
        """Tickets sans historique (jira_team) + changements de statut de status_log (changelog/bulkfetch), rattachés par id."""
        d = self.team_input(n_issues=2, moves=0)
        a, b = d["issues"]
        for i, it in enumerate(d["issues"]):
            it["id"] = str(81000 + i)
            del it["changelog"]
        a["fields"]["created"] = "2026-08-01T08:00:00.000+0200"
        b["fields"]["created"] = "2026-09-15T08:00:00.000+0200"
        now = NOW.astimezone(timezone.utc).replace(microsecond=0)
        # bulkfetch date en millisecondes epoch (expand=changelog en ISO)
        d["status_log"] = [{"issueId": "81000", "changeHistories": [
            {"created": int(datetime(2026, 9, 20, 8, tzinfo=timezone.utc).timestamp() * 1000),
             "items": [{"field": "status", "fromString": "À faire", "toString": "En cours"}]},
            {"created": int(now.timestamp() * 1000), "author": {"accountId": "acc-1", "displayName": "Darryl Martin"},
             "items": [{"field": "status", "fromString": "En cours", "toString": "To Review"}]}]}]
        out = self.run_script("team_shape.py", d)
        since = {t["key"]: t["since"] for t in [x for p in out["people"] for x in p["tickets"]] + out["unassigned"]}
        self.assertEqual(since[a["key"]], now.isoformat(timespec="milliseconds"))  # dernier changement de statut
        self.assertEqual(since[b["key"]], "2026-09-15T08:00:00.000+0200")  # absent de status_log : création
        moves = [e for e in out["events"] if e["kind"] == "move"]
        self.assertEqual([(e["key"], e["to"]) for e in moves], [(a["key"], "To Review")])  # seul celui d'aujourd'hui

    def test_team_shape_flags_tickets_that_enter_the_sprint_after_its_start(self):
        """Vaisseau-mère : un ticket entré dans le sprint en cours après son démarrage (champ Sprint de status_log), avec ses
        points et son assigné ; pas ceux du planning (avant le démarrage, ou dans la marge de 30 min), ni un retrait."""
        d = self.team_input(moves=0)
        start = NOW - timedelta(days=2)
        d["sprint"] = {"id": 42, "name": "S42", "startDate": start.isoformat(), "endDate": (NOW + timedelta(days=8)).isoformat()}
        ids = [it["key"] for it in d["issues"]]
        def sprint(at, frm, to):
            return {"created": at.isoformat(), "author": {"accountId": "sm-1", "displayName": "Kelly Kapoor"},
                    "items": [{"field": "Sprint", "fieldId": "customfield_10020", "from": frm, "to": to}]}
        d["issues"][0]["changelog"] = {"histories": [sprint(NOW - timedelta(minutes=5), "41", "41, 42")]}  # en cours de sprint
        d["issues"][1]["changelog"] = {"histories": [sprint(NOW, "42", "")]}  # retiré du sprint
        d["issues"][2]["changelog"] = {"histories": [sprint(start + timedelta(minutes=10), "", "42")]}  # retouche du planning
        out = self.run_script("team_shape.py", d)
        ins = [e for e in out["events"] if e["kind"] == "sprint_in"]
        self.assertEqual([(e["key"], e["points"], e["who"], e["by"]) for e in ins], [(ids[0], 3, "acc-1", "sm-1")])
        # sans id de sprint : par le nom
        d["sprint"].pop("id")
        d["issues"][0]["changelog"]["histories"][0]["items"][0].update(fromString="S41", toString="S41, S42")
        out = self.run_script("team_shape.py", d)
        self.assertEqual([e["key"] for e in out["events"] if e["kind"] == "sprint_in"], [ids[0]])

    def test_team_shape_reports_github_errors(self):
        gh = {"open": [], "merged": [], "releases": [], "staging": [], "prod": [], "errors": ["open : gh introuvable sur la machine"]}
        out = self.run_script("team_shape.py", self.team_input(github=gh))
        self.assertFalse(out["sources"]["github"])
        self.assertEqual(out["sources"]["github_errors"], ["open : gh introuvable sur la machine"])

    def test_team_shape_without_jira(self):
        d = self.team_input()
        d.update(sprint=None, issues=None, closed=None)
        out = self.run_script("team_shape.py", d)
        self.assertEqual(out["people"], [])
        self.assertFalse(out["sources"]["jira"])

    def test_team_shape_stays_under_100k(self):
        out = self.run_script("team_shape.py", self.team_input(n_issues=100, moves=30))
        self.assertTrue(out["truncated"])
        self.assertGreater(len(out["events"]), 5)
        self.assertEqual(sum(len(p["tickets"]) for p in out["people"]), 75)  # les tickets du sprint ne sont jamais coupés

    # ---------- GitHub ----------
    def test_github_snapshot_without_gh(self):
        out = self.run_script("github_snapshot.py")
        self.assertEqual([out[k] for k in ("open", "merged", "releases", "staging", "prod")], [[]] * 5)
        self.assertEqual(len(out["errors"]), 5)
        self.assertIn("gh introuvable", out["errors"][0])

    def test_github_snapshot_stays_under_100k(self):
        pr = {"number": 1, "title": "DM-1 " + "t" * 400, "author": {"login": "a", "name": "A", "id": "x" * 300}, "isDraft": False,
              "reviewDecision": None, "url": "https://x/1", "updatedAt": iso(), "createdAt": iso(),
              "latestReviews": [{"author": {"login": "b"}, "state": "APPROVED", "submittedAt": iso(), "body": "b" * 2000}] * 3,
              "reviewRequests": [{"login": "c"}, {"name": "une équipe"}]}
        self.fake_gh({"open": [pr] * 100, "merged": [pr] * 40, "releases": [], "staging": [], "prod": []})
        out = self.run_script("github_snapshot.py")
        self.assertEqual(out["errors"], [])
        self.assertEqual(out["open"][0]["reviewRequests"], ["c"])
        self.assertNotIn("body", json.dumps(out["open"][0]["latestReviews"]))

    # ---------- PR de plusieurs dépôts (#56) ----------
    def gh_pr(self, n, title, login="adrienmerignac", name="Adrien Merignac", branch="", review=None):
        return {"number": n, "title": title, "headRefName": branch, "author": {"login": login, "name": name, "is_bot": False},
                "isDraft": False, "reviewDecision": review, "url": f"https://github.com/x/pull/{n}", "updatedAt": iso(),
                "createdAt": iso(), "latestReviews": [], "reviewRequests": []}

    def test_github_snapshot_reads_prs_of_several_repos(self):
        """github.pr_repos : PR ouvertes et mergées de chaque dépôt, chacune avec son repo ; deux #16 de deux dépôts restent
        deux PR ; un dépôt illisible n'est qu'un avertissement (les autres sont lus, pas d'erreur GitHub)."""
        self.fake_gh({"releases": [], "staging": [], "prod": [], "by_repo": {
            "acme/web": {"open": [self.gh_pr(16, "DM-1 menu")], "merged": [self.gh_pr(15, "DM-2 pied")]},
            "acme/api": {"open": [self.gh_pr(16, "feat(Observability):DM-3 purge")], "merged": []},
            "acme/cassé": {"open": "FAIL", "merged": "FAIL"}}})
        gh = {"repo": "acme/web", "pr_repos": ["acme/api", "acme/web", "acme/cassé", "acme/API"]}
        out = self.run_script("github_snapshot.py", github=gh)
        self.assertEqual([(p["repo"], p["number"]) for p in out["open"]], [("acme/web", 16), ("acme/api", 16)])  # principal d'abord
        self.assertEqual([(p["repo"], p["number"]) for p in out["merged"]], [("acme/web", 15)])
        self.assertEqual(out["errors"], [])
        self.assertEqual(len(out["warnings"]), 2)
        self.assertIn("acme/cassé", out["warnings"][0])
        self.assertIn("acme/cassé", self.stderr)
        self.assertEqual(Path(os.path.join(self.tmp, "gh.json.calls")).read_text().count("--repo acme/api "), 2)  # pas de doublon (casse)

    def test_github_snapshot_keeps_last_open_prs_when_github_fails(self):
        """GitHub qui ne répond pas sur les PR ouvertes : celles du relevé précédent sont reprises avec un avertissement,
        plutôt qu'une liste vide (fiches sans PR ni bouton) ; au-delà de 3 h, c'est de nouveau une erreur."""
        self.fake_gh({"releases": [], "staging": [], "prod": [], "by_repo": {"acme/web": {"open": [self.gh_pr(16, "DM-1 menu")], "merged": []}}})
        self.run_script("github_snapshot.py", github={"repo": "acme/web"})
        self.fake_gh({"releases": [], "staging": [], "prod": [], "by_repo": {"acme/web": {"open": "FAIL", "merged": []}}})
        out = self.run_script("github_snapshot.py", github={"repo": "acme/web"})
        self.assertEqual([p["number"] for p in out["open"]], [16])
        self.assertEqual(out["errors"], [])
        self.assertIn("relevé de", out["warnings"][0])
        cache = os.path.join(self.tmp, ".cache", "pixel-bureau", "open_prs.json")
        old = json.loads(Path(cache).read_text())
        old["acme/web"]["at"] = "2000-01-01T00:00:00+00:00"
        Path(cache).write_text(json.dumps(old))
        out = self.run_script("github_snapshot.py", github={"repo": "acme/web"})
        self.assertEqual(out["open"], [])
        self.assertTrue(out["errors"])

    @staticmethod
    def gql(*prs):
        """Réponse GraphQL des PR ouvertes d'un dépôt : (n°, fils non résolus, mergeable[, CI[, labels[, reviews[, commentaires]]]])."""
        def node(n, fils, merge, ci=None, labels=(), reviews=(), comments=()):
            return {"number": n, "mergeable": merge, "reviewThreads": {"nodes": [{"isResolved": False}] * fils + [{"isResolved": True}]},
                    "labels": {"nodes": [{"name": x} for x in labels]},
                    "commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": ci} if ci else None}}]},
                    "reviews": {"nodes": list(reviews)}, "comments": {"nodes": list(comments)}}
        return json.dumps({"data": {"repository": {"pullRequests": {"nodes": [node(*p) for p in prs]}}}})

    def test_github_snapshot_counts_the_remarks_fix_would_handle(self):
        """Remarques hors fil (pour « Corriger ») : la règle du workflow (pr_update.generaux) : texte d'une review
        « changements demandés » ou « commentaire », ou commentaire de la PR, d'un membre ou de l'équipe, pas d'un bot,
        après la dernière réponse générale du Bureau ; une approbation, un texte vide ou un compte extérieur ne comptent pas."""
        sig = "\n\n— 🤖 *Corrections automatiques · Le Bureau (ClaudeCode) · Version 2*"
        who = lambda login, assoc="MEMBER", typ="User": {"author": {"login": login, "__typename": typ}, "authorAssociation": assoc}
        reviews = [dict(who("adrien"), state="CHANGES_REQUESTED", body="Avant la réponse", submittedAt="2026-11-13T09:00:00Z"),
                   dict(who("adrien"), state="CHANGES_REQUESTED", body="⛔ Recaler la doc", submittedAt="2026-11-13T12:00:00Z"),
                   dict(who("docroms"), state="COMMENTED", body="", submittedAt="2026-11-13T12:01:00Z"),
                   dict(who("cedrick"), state="APPROVED", body="GG", submittedAt="2026-11-13T12:02:00Z"),
                   dict(who("inconnu", "NONE"), state="CHANGES_REQUESTED", body="Fais ceci", submittedAt="2026-11-13T12:03:00Z")]
        comments = [dict(who("moi"), body="> @adrien ...\n\n✅ Corrigé" + sig, createdAt="2026-11-13T10:00:00Z"),
                    dict(who("docroms"), body="Et le brouillon ?", createdAt="2026-11-13T12:05:00Z"),
                    dict(who("copilot", "NONE", "Bot"), body="Résumé", createdAt="2026-11-13T12:06:00Z"),
                    dict(who("pam", "NONE"), body="Vu avec l'équipe", createdAt="2026-11-13T12:07:00Z")]
        pr = dict(self.gh_pr(16, "DM-1 menu"), baseRefName="main", headRefOid="h1")
        self.fake_gh({"releases": [], "staging": [], "prod": [], "api": {"graphql": self.gql((16, 1, "MERGEABLE", None, [], reviews, comments))},
                      "by_repo": {"acme/web": {"open": [pr], "merged": []}}})
        out = self.run_script("github_snapshot.py", github={"repo": "acme/web"}, team_github=["pam"])
        self.assertEqual((out["open"][0]["threads"], out["open"][0]["remarques"]), (1, 3))  # adrien 12:00, docroms 12:05, pam (équipe)
        # la même PR lue par le workflow « Corriger » : autant de remarques hors fil
        sys.path.insert(0, os.path.join(ROOT, "workflows"))
        os.environ["BUREAU_CONFIG"] = os.path.join(self.tmp, "bureau.config.json")
        try:
            import importlib
            pu = importlib.import_module("pr_update")
        finally:
            sys.path.pop(0)
        self.assertEqual(len(pu.generaux({"reviews": {"nodes": reviews}, "comments": {"nodes": comments}}, {"pam", "moi"})), 3)

    def test_github_snapshot_merge_state_and_behind_cached(self):
        """#74 : conflit (DIRTY) et commits de retard sur la base ; la comparaison n'est refaite que si la PR ou sa base bougent."""
        pr = dict(self.gh_pr(16, "DM-1 menu"), baseRefName="main", headRefOid="h1")
        pr2 = dict(self.gh_pr(17, "DM-2 pied"), baseRefName="main", headRefOid="h2")
        api = {"repos/acme/web/commits/main": "m1", "repos/acme/web/compare/m1...h1": "0", "repos/acme/web/compare/m1...h2": "4",
               "graphql": self.gql((16, 9, "CONFLICTING"), (17, 0, "MERGEABLE"))}  # fils non résolus et conflit, une requête par dépôt
        self.fake_gh({"releases": [], "staging": [], "prod": [], "api": api, "by_repo": {"acme/web": {"open": [pr, pr2], "merged": []}}})
        out = self.run_script("github_snapshot.py", github={"repo": "acme/web"})
        got = {p["number"]: (p["merge"], p["behind"], p["base"]) for p in out["open"]}
        self.assertEqual(got, {16: ("DIRTY", 0, "main"), 17: (None, 4, "main")})
        self.assertNotIn("headRefOid", out["open"][0])
        self.assertEqual({p["number"]: p["threads"] for p in out["open"]}, {16: 9, 17: 0})
        calls = os.path.join(self.tmp, "gh.json.calls")
        Path(calls).write_text("")
        out = self.run_script("github_snapshot.py", github={"repo": "acme/web"})
        self.assertEqual(out["open"][1]["behind"], 4)
        self.assertNotIn("compare", Path(calls).read_text(), "rien n'a bougé : retard relu dans le cache")

    def test_github_snapshot_ci_and_branch_env_url(self):
        """CI du dernier commit (requête des fils) ; adresse de l'env de branche lue seulement sur une PR qui porte le label
        d'env, avec un motif réglé (env.url) ; rien sans motif ; champs absents quand ils sont inconnus."""
        prs = [dict(self.gh_pr(n, f"DM-{n} x"), baseRefName="main", headRefOid=f"h{n}") for n in (16, 17, 18)]
        api = {"graphql": self.gql((16, 0, "MERGEABLE", "SUCCESS", ["env-branch"]), (17, 0, "MERGEABLE", "FAILURE", []), (18, 0, "MERGEABLE", None, ["env-branch"])),
               "repos/acme/web/issues/16/comments?per_page=100": '["2026-10-27T09:42:00Z", "https://www.ew16.testing.example.com"]',
               "repos/acme/web/issues/18/comments?per_page=100": "null"}
        self.fake_gh({"releases": [], "staging": [], "prod": [], "api": api, "by_repo": {"acme/web": {"open": prs, "merged": []}}})
        pat = "https://www\\.[a-z0-9-]+\\.testing\\.example\\.com"
        out = {p["number"]: p for p in self.run_script("github_snapshot.py", github={"repo": "acme/web"}, env={"url": pat})["open"]}
        self.assertEqual((out[16].get("ci"), out[17].get("ci")), ("ok", "ko"))
        self.assertNotIn("ci", out[18])
        self.assertEqual((out[16]["env_url"], out[16]["env_at"]), ("https://www.ew16.testing.example.com", "2026-10-27T09:42:00Z"))
        self.assertNotIn("env_url", out[18])  # label posé, pas encore d'adresse
        self.assertNotIn("labels", out[16])
        calls = Path(os.path.join(self.tmp, "gh.json.calls")).read_text()
        self.assertNotIn("issues/17/comments", calls)  # sans label : aucun appel
        self.assertIn("issues/16/comments?per_page=100 --jq [.[]|select(.body|test(", calls)  # filtre jq : seule l'adresse sort de gh
        Path(os.path.join(self.tmp, "gh.json.calls")).write_text("")
        out = self.run_script("github_snapshot.py", github={"repo": "acme/web"})
        self.assertNotIn("/comments", Path(os.path.join(self.tmp, "gh.json.calls")).read_text())  # sans motif : aucun commentaire lu (issues/<n>/comments)
        self.assertNotIn("env_url", out["open"][0])

    def test_github_snapshot_default_repos_are_main_and_deploys(self):
        self.fake_gh({"open": [], "merged": [], "releases": [], "staging": [], "prod": []})
        self.run_script("github_snapshot.py")  # fixture : site-web, et intranet dans github.deploys
        calls = Path(os.path.join(self.tmp, "gh.json.calls")).read_text()
        self.assertEqual(calls.count("pr list --repo dunder-mifflin/site-web"), 2)
        self.assertEqual(calls.count("pr list --repo dunder-mifflin/intranet"), 2)
        self.assertEqual(calls.count("release list --repo dunder-mifflin/intranet"), 0)  # releases et MEP : le principal seul

    def test_github_snapshot_many_repos_stay_under_100k(self):
        big = dict(self.gh_pr(1, "DM-1 " + "t" * 200), latestReviews=[{"author": {"login": "b"}, "state": "APPROVED", "submittedAt": iso()}] * 3)
        repos = [f"acme/r{i}" for i in range(14)]
        self.fake_gh({"open": [big] * 100, "merged": [big] * 40, "releases": [], "staging": [], "prod": []})
        out = self.run_script("github_snapshot.py", github={"repo": "acme/r0", "pr_repos": repos})  # run_script : sortie < 100 Ko
        self.assertEqual(len({p["repo"] for p in out["open"]}), 12)  # 12 dépôts au plus
        n = {r: sum(p["repo"] == r for p in out["open"]) for r in repos[:12]}
        self.assertGreater(n["acme/r0"], 50)  # les autres dépôts sont raccourcis d'abord : le principal garde l'essentiel
        self.assertTrue(all(2 <= v < n["acme/r0"] for r, v in n.items() if r != "acme/r0"), n)

    def test_team_shape_pr_event_carries_its_size(self):
        """Grosses PR (l'amiral Ackbar, 43-pop.js) : l'événement « PR ouverte » porte sa taille (lignes ajoutées et retirées,
        fichiers) quand GitHub la donne, rien sinon ; github_snapshot la demande (additions, deletions, changedFiles)."""
        gh = {"open": [dict(self.gh_pr(16, "DM-100 menu", "dmartin", "Darryl Martin"), repo="acme/web", additions=1800, deletions=340, changedFiles=48),
                       dict(self.gh_pr(17, "DM-101 x", "dmartin", "Darryl Martin"), repo="acme/web")],
              "merged": [], "releases": [], "staging": [], "prod": [], "errors": [], "warnings": []}
        out = self.run_script("team_shape.py", self.team_input(github=gh), github={"repo": "acme/web"})
        prs = {e["n"]: e for e in out["events"] if e["kind"] == "pr"}
        self.assertEqual((prs[16]["lines"], prs[16]["files"]), (2140, 48))
        self.assertNotIn("lines", prs[17])
        self.assertIn("additions,deletions,changedFiles", Path(ROOT, "workflows", "github_snapshot.py").read_text())

    def test_team_shape_prs_of_another_repo_reach_people_tickets_and_feed(self):
        gh = {"open": [dict(self.gh_pr(16, "DM-100 menu", "dmartin", "Darryl Martin"), repo="acme/web"),
                       dict(self.gh_pr(16, "Feat/dm 101 search", "dmartin", "Darryl Martin", branch="feat/DM-101-search"), repo="acme/api")],
              "merged": [dict(self.gh_pr(9, "DM-100 x", "dmartin", "Darryl Martin"), repo="acme/api", mergedAt=iso())],
              "releases": [], "staging": [], "prod": [], "errors": [], "warnings": ["PR open de acme/cassé illisibles : 404"]}
        out = self.run_script("team_shape.py", self.team_input(github=gh), github={"repo": "acme/web"})
        darryl = next(p for p in out["people"] if p["name"] == "Darryl Martin")
        self.assertEqual([(x["repo"], x["n"], x["keys"]) for x in darryl["prs"]],
                         [("acme/web", 16, ["DM-100"]), ("acme/api", 16, ["DM-101"])])  # clé lue dans la branche
        self.assertEqual([(x["repo"], x["n"]) for x in darryl["merged"]], [("acme/api", 9)])
        self.assertEqual(sorted((e["repo"], e["n"]) for e in out["events"] if e["kind"] == "pr"), [("acme/api", 16), ("acme/web", 16)])
        self.assertEqual(out["warnings"], ["PR open de acme/cassé illisibles : 404"])
        self.assertTrue(out["sources"]["github"])  # un autre dépôt illisible ne masque pas GitHub

    def test_actions_prs_carry_their_real_repo(self):
        """actions.prs : le vrai dépôt et l'id « owner/repo#n » de chaque PR (Faire relire, Corriger) ; la PR d'un ticket
        (Mettre en prod) reste une PR du dépôt principal."""
        fake = FakeKronn()
        team = {"people": [{"name": "Pam", "tickets": [{"key": "DM-1", "cat": "deploy"}],
                            "prs": [{"n": 16, "repo": "acme/api", "keys": ["DM-1"]}, {"n": 16, "repo": "acme/web", "keys": ["DM-2"]}]}],
                "other_prs": [{"n": 4, "repo": "acme/api", "keys": []}]}
        fake.datasets = [{"name": "team", "current": json.dumps(team)}]
        out = self.run_script("actions_snapshot.py", api=self.kronn(fake), github={"repo": "acme/web"})
        self.assertEqual(out["prs"], [{"id": "acme/api#16", "n": "16", "repo": "acme/api"}, {"id": "acme/web#16", "n": "16", "repo": "acme/web"},
                                      {"id": "acme/api#4", "n": "4", "repo": "acme/api"}])
        self.assertEqual(out["tickets"], [{"key": "DM-1", "cat": "deploy", "pr": ""}])  # sa seule PR est sur acme/api

    def test_actions_prs_carry_the_env_branch_action(self):
        """launch.env : chaque PR porte la valeur fixe de la variable action (défaut « reposer »), que Kronn relit."""
        fake = FakeKronn()
        fake.datasets = [{"name": "team", "current": json.dumps({"people": [{"name": "Pam", "prs": [{"n": 7, "repo": "acme/web"}]}]})}]
        api = self.kronn(fake)
        self.assertNotIn("env", self.run_script("actions_snapshot.py", api=api, github={"repo": "acme/web"})["prs"][0])
        out = self.run_script("actions_snapshot.py", api=api, github={"repo": "acme/web"}, launch={"env": "wf-env"})
        self.assertEqual(out["prs"], [{"id": "acme/web#7", "n": "7", "repo": "acme/web", "env": "reposer"}])
        out = self.run_script("actions_snapshot.py", api=api, github={"repo": "acme/web"}, launch={"env": {"wf": "wf-env", "action": "poser"}})
        self.assertEqual(out["prs"][0]["env"], "poser")

    def test_actions_deploys_one_row_per_pr_and_nonprod_env(self):
        """actions.deploys (modèle deploy installé) : une ligne par PR d'un dépôt du réglage deploy et par env, id
        « owner/repo#n|env » ; rien sans le modèle ni pour un dépôt hors réglage."""
        fake = FakeKronn()
        team = {"people": [{"name": "Pam", "prs": [{"n": 7, "repo": "acme/web"}, {"n": 8, "repo": "acme/api"}]}]}
        fake.datasets = [{"name": "team", "current": json.dumps(team)}]
        api = self.kronn(fake)
        dep = {"repos": {"Acme/Web": {"envs": {"dev": {}, "stg": {}}}}}
        self.assertEqual(self.run_script("actions_snapshot.py", api=api, github={"repo": "acme/web"}, deploy=dep)["deploys"], [])
        out = self.run_script("actions_snapshot.py", api=api, github={"repo": "acme/web"}, deploy=dep, models={"deploy": "wf-dep"})
        self.assertEqual(out["deploys"], [{"id": "acme/web#7|dev", "n": "7", "repo": "acme/web", "env": "dev"},
                                          {"id": "acme/web#7|stg", "n": "7", "repo": "acme/web", "env": "stg"}])

    def test_actions_moves_one_column_each_way(self):
        """actions.moves : ◀ / ▶ d'un ticket vers la colonne voisine, statut visé = le premier que jira.statuses y range ;
        rien depuis « Déployé », pas de recul depuis « À faire » ; jira.moves règle un sens (null le retire)."""
        fake = FakeKronn()
        team = {"people": [{"name": "Pam", "tickets": [{"key": "DM-1", "cat": "todo"}, {"key": "DM-2", "cat": "review"},
                                                       {"key": "DM-3", "cat": "deploy"}, {"key": "DM-4", "cat": "done"}], "prs": []}]}
        fake.datasets = [{"name": "team", "current": json.dumps(team)}]
        st = {"À faire": "todo", "En cours": "doing", "Reopen": "doing", "To Review": "review", "To Test": "test", "To Deploy": "deploy", "Deployed": "done"}
        out = self.run_script("actions_snapshot.py", api=self.kronn(fake), jira=dict(FIXTURE.get("jira") or {}, statuses=st))
        self.assertEqual([(m["id"], m["to"]) for m in out["moves"]],
                         [("DM-1|next", "En cours"), ("DM-2|prev", "En cours"), ("DM-2|next", "To Test"),
                          ("DM-3|prev", "To Test"), ("DM-3|next", "Deployed")])
        out = self.run_script("actions_snapshot.py", api=self.kronn(fake),
                              jira=dict(FIXTURE.get("jira") or {}, statuses=st, moves={"deploy": {"next": None}, "review": {"prev": "Reopen"}}))
        self.assertEqual([(m["id"], m["to"]) for m in out["moves"]],
                         [("DM-1|next", "En cours"), ("DM-2|prev", "Reopen"), ("DM-2|next", "To Test"), ("DM-3|prev", "To Test")])

    # ---------- canard d'équipe ----------
    def velocity(self, done):
        """Graphique de vélocité Jira : sprints du plus récent au plus ancien, points terminés de chacun."""
        sprints = [{"id": 100 - i, "name": f"S{len(done) - i}"} for i in range(len(done))]
        return {"sprints": sprints, "velocityStatEntries": {str(s["id"]): {"completed": {"value": d}, "estimated": {"value": 99}}
                                                            for s, d in zip(sprints, done)}}

    def test_duck_snapshot_target_held_sprints_and_trophies(self):
        paris = ZoneInfo("Europe/Paris")
        start = (NOW.astimezone(paris) - timedelta(days=3)).replace(hour=9, minute=0, second=0, microsecond=0)
        early = start.replace(hour=10, minute=12) + timedelta(days=1)
        fake = FakeKronn()
        fake.discussions += [{"id": f"k{i}", "title": f"🦆 question {i}", "updated_at": iso()} for i in range(3)]
        self.fake_gh({"prod": [{"status": "completed", "conclusion": "success", "createdAt": early.isoformat(), "updatedAt": early.isoformat(),
                                "displayTitle": "v1.2.0", "url": "https://x/r"}],
                      "merged": []})
        # du plus récent au plus ancien : 120 (moyenne des 4 d'avant 85 : tenu), 100 (85 : tenu), 60 (90 : pas tenu), 80, 100, 100, 80
        out = self.run_script("duck_snapshot.py", {"sprint": {"name": "S8", "startDate": start.isoformat(), "endDate": (start + timedelta(days=14)).isoformat()},
                                                   "velocity": self.velocity([120, 100, 60, 80, 100, 100, 80]), "reopens": []}, api=self.kronn(fake))
        self.assertEqual(out["warnings"], [])
        self.assertEqual(out["target"], 90.0)  # moyenne des 4 derniers sprints fermés
        self.assertEqual([(s["name"], s["target"], s["held"]) for s in out["sprints"]],
                         [("S7", 85.0, True), ("S6", 85.0, True), ("S5", 90.0, False)])
        self.assertEqual((out["canetons"], out["streak"]), (2, 2))
        t = out["trophies"]
        self.assertTrue(t["leve_tot"]["ok"])
        self.assertIn("v1.2.0 à 10:12", t["leve_tot"]["detail"])
        self.assertEqual(datetime.fromisoformat(t["leve_tot"]["at"]).astimezone(paris).strftime("%H:%M"), "10:12")  # sa scène joue à l'heure de la MEP
        self.assertEqual(datetime.fromisoformat(t["pas_reopen"]["at"]), start)  # succès du sprint : à son début
        self.assertEqual(datetime.fromisoformat(t["zero_panne"]["at"]).astimezone(paris).strftime("%a %H:%M"), "Mon 08:00")
        self.assertTrue(t["pas_reopen"]["ok"])
        self.assertEqual(t["bavard"], {"ok": False, "progress": "3 / 10"})
        self.assertEqual({k: t["triple"][k] for k in ("ok", "progress")}, {"ok": False, "progress": "2 / 3"})
        self.assertFalse(t["relu_24h"]["ok"])  # aucune PR la semaine dernière : rien à gagner
        self.assertIn("zero_panne", t)
        self.assertNotIn("Pam", json.dumps(out))

    def test_duck_snapshot_without_jira_nor_gh(self):
        out = self.run_script("duck_snapshot.py", {"sprint": None, "velocity": None, "reopens": None}, api=self.kronn(FakeKronn()))
        self.assertEqual((out["target"], out["sprints"], out["canetons"]), (None, [], 0))
        self.assertNotIn("pas_reopen", out["trophies"])
        self.assertTrue(any("gh" in e for e in out["warnings"]))  # #8 : source muette notée et écrite sur stderr
        self.assertIn("canard : gh", self.stderr)

    def test_duck_window_is_the_previous_sprint(self):
        r = self.run_raw("duck_window.py", json.dumps({"startDate": "2026-10-02T14:30:00.000Z", "endDate": "2026-10-16T14:30:00.000Z"}))
        self.assertEqual(r.stdout, '"2026/09/18 16:30", "2026/10/02 16:30"')

    # ---------- instantanés Kronn ----------
    def test_office_snapshot_filters_bureau_by_id_and_reports_failures(self):
        out = self.run_script("office_snapshot.py", api=self.kronn(FakeKronn()))
        self.assertEqual({r["wf"] for r in out["runs"]}, {AGENT_WF})  # le cron du Bureau renommé reste dehors
        self.assertEqual(out["runs"][0]["vars"], {"pr": "42"})  # jamais une variable non listée (token…)
        self.assertEqual([d["id"] for d in out["discussions"]], ["d1"])
        self.assertEqual(out["discussions"][0]["project"], "Front")
        self.assertEqual([c["wf"] for c in out["crons"]], [AGENT_WF])
        self.assertEqual(set(out["bureau_failed"]), {"team"})
        self.assertEqual(out["bureau_failed"]["team"]["err"], "401 Unauthorized")
        failed = next(r for r in out["runs"] if r["status"] == "Failed")
        self.assertEqual(failed["steps"][0]["err"], "401 Unauthorized")

    def test_workflow_definitions_cached_and_shared_by_office_and_gates(self):
        """#17 : la planification des crons (office, toutes les 10 min) et les étapes (gates, chaque minute) viennent d'un
        cache disque de 10 min partagé (_defs.py) : au passage suivant, plus de GET /workflows/{id}."""
        fake, gets = FakeKronn(), []
        route = fake.route
        fake.route = lambda path: (gets.append(path), route(path))[1]
        api = self.kronn(fake)
        defs = lambda: [p.removeprefix("/api") for p in gets if re.fullmatch(r"(/api)?/workflows/[^/?]+", p)]  # noqa: E731
        first = self.run_script("office_snapshot.py", api=api)
        self.assertEqual([c["wf"] for c in first["crons"]], [AGENT_WF])
        self.assertIn(f"/workflows/{AGENT_WF}", defs(), "premier passage : la définition est lue")
        cache = json.loads(Path(os.path.join(self.tmp, ".cache", "pixel-bureau", "workflow_defs.json")).read_text())
        self.assertIn("trigger", cache[AGENT_WF]["def"])
        gets.clear()
        again = self.run_script("office_snapshot.py", api=api)
        self.assertEqual(again["crons"], first["crons"])
        self.assertNotIn(f"/workflows/{AGENT_WF}", defs(), "second passage : depuis le cache")
        gets.clear()
        self.run_script("gates_snapshot.py", api=api)
        self.assertNotIn(f"/workflows/{AGENT_WF}", defs(), "gates relit le cache écrit par office")

    def test_office_snapshot_lists_your_actions(self):
        """Fil du Bureau : commentaires posés et questions aux agents du jour ; un run lancé à la main est marqué « man »."""
        cw = "cccccccc-1111-2222-3333-444444444444"
        fake = FakeKronn()
        fake.workflows.append({"id": cw, "name": "Le Bureau · commenter un ticket", "enabled": True, "trigger_type": "manual",
                               "last_run": {"started_at": iso(3), "status": "Success"}})
        fake.runs[cw] = [dict(run_of(950), trigger_context={"type": "manual", "jira_ticket_key": "DM-7", "comment": "Je  regarde\navec Karen"})]
        fake.runs[AGENT_WF][1]["trigger_context"] = {"type": "manual"}
        fake.disc_details["d2"] = {"messages": [{"content": f"Tu es l'agent du Bureau qui fait tourner le workflow Kronn d'id {AGENT_WF}. "
                                                           "Michael te pose une question.\n2. Réponds à cette question : Pourquoi tu échoues ?\n\nRègles"}]}
        out = self.run_script("office_snapshot.py", api=self.kronn(fake), workflows=FIXTURE["workflows"],
                              actions=dict(FIXTURE["actions"], comment=cw))
        self.assertEqual(out["actions"], [
            {"k": "comment", "at": fake.runs[cw][0]["started_at"], "ok": True, "key": "DM-7", "txt": "Je regarde avec Karen"},
            {"k": "ask", "at": fake.discussions[1]["created_at"], "wf": AGENT_WF, "q": "Pourquoi tu échoues ?"}])
        self.assertEqual([r.get("man") for r in out["runs"] if r["wf"] == AGENT_WF].count(1), 1)
        self.assertNotIn(cw, {r["wf"] for r in out["runs"]})  # une action du Bureau n'est pas un agent
        self.assertEqual(out["warnings"], [])  # tout est lu : aucun avertissement (#8)

    def test_snapshots_rebuild_the_launch_variables_kronn_no_longer_returns(self):
        """Kronn ne rend plus les variables d'un run lancé à la main (trigger_context sans elles, _vars.py) : le run de
        mise en prod les retrouve dans le cache de mep.py (ticket, PR, dépôt), sinon dans la sortie de son étape resolve ;
        sans source, vars reste vide ; un trigger_context qui les porte encore passe avant tout."""
        mep = FIXTURE["mep_workflow"] + "-0000-4000-8000-00000000mep0"
        snap = {"type": "manual", "triggered_at": iso(9), "variables_resolved_at": iso(9), "execution_snapshot_id": "s1"}
        fake = FakeKronn()
        fake.workflows.append({"id": mep, "name": "Le Bureau · mettre en prod une PR", "enabled": True, "trigger_type": "manual",
                               "last_run": {"started_at": iso(3), "status": "Running"}})
        resolve = lambda st: {"step_name": "resolve", "status": st, "step_kind": "Exec", "started_at": iso(8), "duration_ms": 900}  # noqa: E731
        fake.runs[mep] = [dict(run_of(960 + i, "Running"), trigger_context=snap, step_results=[resolve("Success")]) for i in range(3)]
        fake.runs[mep].append(dict(run_of(964, "Running"), trigger_context=dict(snap, jira_ticket_key="DM-2"), step_results=[resolve("Success")]))
        fake.runs[mep].append(dict(run_of(965, "Pending"), trigger_context=snap, step_results=[resolve("Running")]))
        cached, by_step, missing, kept, pending = (r["id"] for r in fake.runs[mep])
        os.makedirs(os.path.join(self.tmp, ".cache", "pixel-bureau", "mep", "runs"))
        for rid in (cached, kept):  # écrit par l'étape resolve de mep.py
            Path(self.tmp, ".cache", "pixel-bureau", "mep", "runs", rid + ".json").write_text(json.dumps(
                {"repo": "dunder-mifflin/site-web", "short": "site-web", "pr": 31, "ticket": "DM-7", "title": "feat: DM-7 papier", "tag": "1.4.0"}))
        out = lambda s: "exit 0\n\n---STEP_OUTPUT---\n" + json.dumps({"data": {"stdout": s, "exit_code": 0}}) + "\n---END_STEP_OUTPUT---"  # noqa: E731
        fake.details[by_step] = [dict(resolve("Success"), output=out("DM-9"))]
        fake.details[missing] = [dict(resolve("Success"), output=out("pas de clé ici"))]
        for script in ("office_snapshot.py", "live_snapshot.py"):
            with self.subTest(script):
                got = {r["run"]: r["vars"] for r in self.run_script(script, api=self.kronn(fake))["runs"] if r["wf"] == mep}
                self.assertEqual(got[cached], {"jira_ticket_key": "DM-7", "pr": "31", "repo": "dunder-mifflin/site-web",
                                               "project": "dunder-mifflin/site-web"})
                self.assertEqual(got[by_step], {"jira_ticket_key": "DM-9"})  # la sortie de resolve : la clé seule
                self.assertEqual(got[missing], {})  # une sortie qui n'est pas une clé n'est pas une source fiable
                self.assertEqual(got[kept], {"jira_ticket_key": "DM-2"})  # trigger_context d'abord (compatibilité)
                self.assertEqual(got[pending], {})  # resolve pas encore passé : rien à lire
        # la sortie lue une fois est gardée : le passage suivant ne relit pas le détail du run
        self.assertEqual(json.loads(Path(self.tmp, ".cache", "pixel-bureau", "vars", by_step + ".json").read_text()), {"jira_ticket_key": "DM-9"})

    # ---------- échecs partiels (#8) : publiés quand même, sur stderr et dans warnings ----------
    def test_payroll_without_measured_rate_warns(self):
        fake = FakeKronn()
        fake.broken = {"/stats/tokens"}
        out = self.run_script("payroll_snapshot.py", api=self.kronn(fake))
        self.assertEqual([a["wf"] for a in out["agents"]], [AGENT_WF])  # le dataset reste publié
        self.assertIsNone(out["rate_usd_per_mtok"])
        self.assertEqual(len(out["warnings"]), 1)
        self.assertIn("tarif non mesuré", out["warnings"][0])
        self.assertIn("HTTP Error 404", out["warnings"][0])  # la cause, courte
        self.assertIn("fiche de paie : tarif non mesuré", self.stderr)

    def test_gates_without_projects_discussions_nor_questions_warns(self):
        fake = FakeKronn()
        self.duck_discs(fake)
        fake.broken = {"/projects", "/discussions"}
        out = self.run_script("gates_snapshot.py", api=self.kronn(fake))
        self.assertEqual(out["projects"], [{"id": "none", "name": "Sans projet"}])  # le canard garde « Sans projet »
        self.assertEqual((out["ducks"], out["questions"]), ([], []))
        self.assertEqual([w["wf"] for w in out["askable"]], [AGENT_WF])  # le reste du dataset est là
        self.assertEqual([w.split(" (")[0] for w in out["warnings"]],
                         ["projets Kronn illisibles : canard sans bouton par projet",
                          "discussions Kronn illisibles : canard et questions en attente absents"])
        self.assertEqual(self.stderr.count("gates : "), 2)  # une seule lecture des discussions pour le canard et les questions (#5)

    def test_office_unreadable_question_and_purge_log_warn(self):
        os.makedirs(os.path.join(self.tmp, ".cache", "pixel-bureau"))
        with open(os.path.join(self.tmp, ".cache", "pixel-bureau", "purge.json"), "w") as fh:
            fh.write("pas du json")
        fake = FakeKronn()  # d2 (« interroger ») sans détail lisible : sa question reste vide
        out = self.run_script("office_snapshot.py", api=self.kronn(fake))
        self.assertEqual({r["wf"] for r in out["runs"]}, {AGENT_WF})
        self.assertEqual([(a["k"], a["q"]) for a in out["actions"]], [("ask", None)])
        self.assertEqual([w.split(" (")[0] for w in out["warnings"]],
                         ["question d'un « interroger » illisible", "bilan du dernier nettoyage illisible"])
        self.assertIn("bureau : bilan du dernier nettoyage illisible", self.stderr)
        os.remove(os.path.join(self.tmp, ".cache", "pixel-bureau", "purge.json"))  # pas encore de nettoyage : pas une erreur
        fake.disc_details["d2"] = {"messages": [{"content": "Réponds à cette question : Pourquoi ?"}]}
        self.assertEqual(self.run_script("office_snapshot.py", api=self.kronn(fake))["warnings"], [])

    def test_actions_without_team_dataset_warns(self):
        out = self.run_script("actions_snapshot.py")  # Kronn injoignable
        self.assertEqual((out["tickets"], out["prs"]), ([], []))
        self.assertIn("dataset team illisible", out["warnings"][0])
        self.assertIn("actions : dataset team illisible", self.stderr)

    def test_avatar_save_over_an_unreadable_dataset_warns(self):
        fake = FakeKronn()
        fake.datasets = [{"name": "avatars", "current": "{pas du json"}]
        code = "BUREAU1:" + __import__("base64").b64encode(json.dumps({"k": "p_pam", "n": "Pamela", "l": None, "at": 1}).encode()).decode()
        r = self.run_raw("avatar_save.py", code, api=self.kronn(fake))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(set(out["avatars"]), {"p_pam"})
        self.assertIn("avatars en place illisibles", out["warnings"][0])
        self.assertIn("avatars : avatars en place illisibles", r.stderr)

    def agent_code(self, **req):
        return "AGENT1:" + __import__("base64").b64encode(json.dumps(req).encode()).decode()

    def test_agent_save_adds_then_removes_an_agent(self):
        """Agent ajouté depuis une baie (#64) : validé, fusionné dans le dataset agents, retiré sur demande."""
        fake = FakeKronn()
        fake.datasets = [{"name": "agents", "current": {"agents": {"a_mose": {"name": "Mose", "wf": ["33e26965"], "seat": None, "at": 1}}}}]
        code = self.agent_code(op="add", k="a_clark", n="Clark <b>", r="Issue GitHub", wf=["e5ce6732", "e5ce6732"], seat="I5.R3",
                               sp="p_clark", l={"hair": "messy1", "shirt": "#6A8A5A"}, at=2)
        r = self.run_raw("agent_save.py", code, api=self.kronn(fake))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["agents"]["a_clark"], {"name": "Clark b", "role": "Issue GitHub", "wf": ["e5ce6732"], "seat": "I5.R3",
                                                    "at": 2, "sprite": "p_clark", "look": {"hair": "messy1", "shirt": "#6a8a5a"}})
        self.assertIn("a_mose", out["agents"])  # les autres agents ajoutés restent
        fake.datasets = [{"name": "agents", "current": json.dumps(out)}]
        r = self.run_raw("agent_save.py", self.agent_code(op="remove", k="a_mose"), api=self.kronn(fake))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(json.loads(r.stdout)["agents"]), ["a_clark"])

    def test_agent_save_refuses_bad_codes(self):
        bad = [("pas un code", "AGENT1:"), (self.agent_code(op="add", k="p_pam", n="Pam", wf=["e5ce6732"]), "clé d'agent"),
               (self.agent_code(op="add", k="dwight", n="D", wf=["e5ce6732"]), "clé d'agent"),
               (self.agent_code(op="add", k="a_x", n="X", wf=["e5ce"]), "workflows invalides"),
               (self.agent_code(op="add", k="a_x", n="X", wf=[]), "workflows invalides"),
               (self.agent_code(op="add", k="a_x", n="", wf=["e5ce6732"]), "prénom manquant"),
               (self.agent_code(op="add", k="a_x", n="X", wf=["e5ce6732"], seat=[35, 16]), "place invalide"),
               (self.agent_code(op="add", k="a_x", n="X", wf=["e5ce6732"], l={"script": "x"}), "champ 'script' invalide"),
               (self.agent_code(op="drop", k="a_x"), "opération inconnue")]
        for code, msg in bad:
            r = self.run_raw("agent_save.py", code, api=self.kronn(FakeKronn()))
            self.assertNotEqual(r.returncode, 0, code)
            self.assertIn(msg, r.stderr)

    def test_agent_save_over_an_unreadable_dataset_warns(self):
        fake = FakeKronn()
        fake.datasets = [{"name": "agents", "current": "{pas du json"}]
        r = self.run_raw("agent_save.py", self.agent_code(op="add", k="a_x", n="X", wf=["e5ce6732"]), api=self.kronn(fake))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(set(out["agents"]), {"a_x"})
        self.assertIn("agents en place illisibles", out["warnings"][0])

    def test_jql_helpers_warn_on_unreadable_input(self):
        """Sorties en JQL (pas de place pour warnings) : l'avertissement part seulement sur stderr."""
        r = self.run_raw("duck_window.py", "null")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("canard : sprint actif illisible", r.stderr)

    def test_absence_month_names_the_sheet(self):
        """Feuille du mois sans accents, sans retour à la ligne."""
        out = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "absence_month.py"), "0"], capture_output=True, text=True,
                             env=dict(os.environ, BUREAU_CONFIG=os.path.join(ROOT, "tests", "fixtures", "bureau.config.json"), **CLOCK)).stdout
        months = ("janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre", "novembre", "decembre")
        self.assertEqual(out, months[NOW.astimezone(ZoneInfo("Europe/Paris")).month - 1])

    def test_absence_month_reads_january_in_next_years_workbook(self):
        """Un classeur par année (microsoft.planning.years) : fin décembre, le mois suivant est janvier, lu dans le classeur
        de l'année suivante ; sans lui, decembre comme avant ; en janvier, le classeur de l'année sans rien changer."""
        def month(at, offset, years=None, what=()):
            cfg = dict(FIXTURE, microsoft={"config_id": "c", "planning": {"site": "s", "item": "I2026", **({"years": years} if years else {})}})
            path = os.path.join(self.tmp, "cfg-month.json")
            Path(path).write_text(json.dumps(cfg))
            return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "absence_month.py"), str(offset), *what],
                                  capture_output=True, text=True, check=True,
                                  env=dict(os.environ, BUREAU_CONFIG=path, **dict(CLOCK, BUREAU_TEST_NOW=at))).stdout
        dec, jan, jun = "2026-12-28T12:00:00+01:00", "2027-01-04T12:00:00+01:00", "2026-06-15T12:00:00+02:00"
        y27 = {"2027": {"item": "I2027"}}
        self.assertEqual((month(dec, 0, y27), month(dec, 0, y27, ["item"])), ("decembre", "I2026"))
        self.assertEqual((month(dec, 1, y27), month(dec, 1, y27, ["item"])), ("janvier", "I2027"))
        self.assertEqual((month(dec, 1), month(dec, 1, what=["item"])), ("decembre", "I2026"))  # pas de classeur 2027
        self.assertEqual((month(jan, 0, y27), month(jan, 0, y27, ["item"])), ("janvier", "I2027"))
        self.assertEqual((month(jun, 1, y27), month(jun, 1, y27, ["item"])), ("juillet", "I2026"))

    def test_absences_snapshot_reads_the_planning(self):
        """Planning Excel (values de Graph) -> présence par demi-journée des gens du roster, jamais la raison."""
        paris = NOW.astimezone(ZoneInfo("Europe/Paris")).date()
        mon = paris - timedelta(days=paris.weekday()) + timedelta(days=7 if paris.weekday() >= 5 else 0)
        days = [mon + timedelta(days=i) for i in range(5)]
        serial = lambda d: (d - datetime(1899, 12, 30).date()).days  # noqa: E731
        sheet = [["numero jour semaine", ""] + [""] * 5,
                 ["férié", ""] + [False, False, True, False, False],
                 ["Nom Prénom", "Total travaillé"] + [serial(d) for d in days],
                 ["Dev Front Office", ""] + [""] * 5,
                 ["Beesly Pam", 20, "D", "C", "", "AM", "M"], ["", "", "T", "", "", "", ""],
                 ["Halpert Jim", 20, "D", "PM", "", "D", "D"], ["", "", "", "TPM", "", "TAM", "AT"],
                 ["Scott Michael", 20, "D", "D", "", "D", "D"], ["", "", "", "", "", "", ""]]
        out = self.run_script("absences_snapshot.py", stdin={"now": sheet, "next": None},
                              planning_names={"p_pam": "Pam Beesly", "p_jim": "Jim Halpert"})
        iso = [d.isoformat() for d in days]
        self.assertEqual(out["days"][:5], iso)
        self.assertEqual(len(out["days"]), 10)
        self.assertEqual(out["ferie"], [iso[2]])
        self.assertEqual(out["people"]["p_pam"], {iso[0]: "tt", iso[1]: "aa", iso[3]: "ba", iso[4]: "aa"})  # C et M : « absent »
        self.assertEqual(out["people"]["p_jim"], {iso[0]: "bb", iso[1]: "at", iso[3]: "tb", iso[4]: "tt"})
        self.assertNotIn("p_michael", out["people"])  # pas dans le roster de la config : pas publié
        self.assertNotIn("M", json.dumps(out["people"]))

    def test_office_snapshot_stays_under_100k(self):
        paris = NOW.astimezone(ZoneInfo("Europe/Paris"))
        if paris.hour * 60 + paris.minute < 3 * 60 + 10:
            self.skipTest("entre minuit et 3h10 à Paris, aucun run du jour n'est fini depuis plus de 3 h")
        fake = FakeKronn(runs_per_wf=400, steps=6)
        for r in fake.runs[AGENT_WF]:  # du jour (heure de Paris) et finis il y a plus de 3 h : leurs étapes peuvent partir
            r["started_at"] = r["finished_at"] = paris.replace(hour=0, minute=5).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
            r["step_results"][1]["step_kind"] = "Gate"
        out = self.run_script("office_snapshot.py", api=self.kronn(fake))
        self.assertEqual(len(out["runs"]) + out["truncated"], 400)
        self.assertIn("Failed", {r["status"] for r in out["runs"]})  # un échec n'est jamais retiré
        # l'étape Gate reste : la page en tire tes validations et leur durée d'attente
        self.assertTrue(all([s["k"] for s in r["steps"]] == ["Gate"] for r in out["runs"] if r["status"] == "Success"))

    def test_live_snapshot(self):
        out = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()))
        self.assertEqual({r["wf"] for r in out["runs"]}, {AGENT_WF})
        self.assertEqual([d["id"] for d in out["discussions"]], ["d1"])
        self.assertEqual(out["deploys"], {"staging": {}, "prod": {}})  # sans gh : aucun déploiement, le run ne plante pas…
        self.assertEqual(len(out["warnings"]), 1)  # … mais le dit (#8) : une ligne pour tous les workflows suivis
        self.assertIn("gh introuvable", out["warnings"][0])
        self.assertIn("live : déploiements de", self.stderr)

    def test_live_snapshot_dates_quota_blocks(self):
        """Le Balrog du RDC : Kronn ne donne que l'état du moment, le relevé date le début et la fin d'un blocage d'un
        passage à l'autre ; un Kronn sans la route (404) ne publie rien et n'avertit pas."""
        fake = FakeKronn()
        api = self.kronn(fake)
        self.assertEqual(self.run_script("live_snapshot.py", api=api)["quotas"], [])  # route absente
        self.assertNotIn("quota", self.stderr)
        fake.quotas = [{"provider": "ClaudeCode", "blocked": True, "reset_at": "2026-12-01T17:00:00Z"},
                       {"provider": "Codex", "blocked": False, "reset_at": None}]
        first = self.run_script("live_snapshot.py", api=api)["quotas"]
        self.assertEqual([(b["provider"], b["to"], b["reset_at"]) for b in first], [("ClaudeCode", None, "2026-12-01T17:00:00Z")])
        again = self.run_script("live_snapshot.py", api=api)["quotas"]
        self.assertEqual(again, first)  # toujours bloqué : le même blocage, daté de son début
        fake.quotas[0] = {"provider": "ClaudeCode", "blocked": False, "reset_at": None}
        done = self.run_script("live_snapshot.py", api=api)["quotas"]
        self.assertEqual(len(done), 1)
        self.assertEqual(done[0]["from"], first[0]["from"])
        self.assertTrue(done[0]["to"] >= done[0]["from"])
        self.assertEqual(self.run_script("live_snapshot.py", api=api)["quotas"], done)  # débloqué : rien de neuf
        fake.broken.add("/orchestration/provider-quotas")  # route en échec plus tard : ce qu'on savait reste publié
        self.assertEqual(self.run_script("live_snapshot.py", api=api)["quotas"], done)

    def test_live_snapshot_support_poste_says_its_actions_only(self):
        """« 👁 Ce qu'il fait » au -1 : le poste du Support au travail porte ses actions (outil, fichier), jamais une phrase
        de l'agent ni un motif cherché (la demande vient d'un canal ouvert) ; son journal est trouvé dans le dossier du projet
        par l'heure du message de son fil (support.json)."""
        fake, sp = FakeKronn(), "5e5e5e5e-0000-4000-8000-000000000000"
        ws = os.path.join(self.tmp, "Sites", "Kronn")
        run = dict(run_of(960, "Running"), finished_at=None, project_id="p1", workspace_path=ws, parent_run_id="sp-parent")
        run["step_results"] = [{"step_name": "entree", "status": "Success"},
                               {"step_name": "agent", "step_kind": "Agent", "status": "Running", "step_agent": "ClaudeCode", "started_at": "2001-01-01T00:00:00Z",
                                "last_activity": {"category": "Read", "calls": 3, "at": run["started_at"]}}]
        fake.workflows.append({"id": sp, "name": "Le Bureau · support · tri", "enabled": True, "trigger_type": "manual",
                               "last_run": {"started_at": run["started_at"], "status": "Running"}})
        fake.runs[sp] = [run]
        cache = os.path.join(self.tmp, ".cache", "pixel-bureau")
        os.makedirs(cache)
        Path(cache, "support.json").write_text(json.dumps({"runs": {"sp-parent": {"msg": "m1"}}, "threads": {"m1": {"at": "2026-11-17T15:05:32.16Z"}}}))
        d = os.path.join(self.tmp, ".claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", ws))
        os.makedirs(d)
        msg = lambda t, c: json.dumps({"type": t, "timestamp": "2026-11-17T15:06:00Z", "message": {"role": t, "content": c}}) + "\n"  # noqa: E731
        Path(d, "s1.jsonl").write_text(
            msg("user", "=== ANTI-HALLUCINATION (pointer) ===\nDemande arrivée sur le canal, de Angela Martin le 2026-11-17T15:05:32.16Z :\nle reçu de Mme Dupont est vide")
            + msg("assistant", [{"type": "text", "text": "Le reçu de Mme Dupont (commande 4412) est vide depuis hier."}])
            + msg("assistant", [{"type": "tool_use", "name": "Grep", "input": {"pattern": "Dupont 4412"}}])
            + msg("assistant", [{"type": "tool_use", "name": "Read", "input": {"file_path": ws + "/src/Receipt.php"}}]))
        out = self.run_script("live_snapshot.py", api=self.kronn(fake), models={**(FIXTURE.get("models") or {}), "support_tri": sp})
        f = next(r for r in out["runs"] if r["wf"] == sp)["fait"]
        self.assertEqual((f["ag"], f["k"]["n"]), ("ClaudeCode", 3))
        self.assertEqual([a[1:] for a in f["d"]["actions"]], [["lecture", "src/Receipt.php"], ["recherche", ""]])
        self.assertNotIn("phrases", f["d"])
        self.assertNotIn("Dupont", json.dumps(f))

    def gh_calls(self):
        p = os.path.join(self.tmp, "gh.json.calls")
        return Path(p).read_text().count("\n") if os.path.exists(p) else 0

    def test_snapshots_keep_the_runs_of_a_disabled_workflow(self):
        # cron désactivé en plein passage : son run continue, la file de la revue (2e) le lit encore
        fake = FakeKronn()
        run = dict(run_of(950), status="Running", finished_at=None)
        fake.workflows.append({"id": "c7c7c7c7-0000-4000-8000-000000000000", "name": "Relire les PR (cron)", "enabled": False,
                               "trigger_type": "cron", "last_run": {"started_at": run["started_at"], "status": "Running"}})
        fake.runs["c7c7c7c7-0000-4000-8000-000000000000"] = [run]
        for script in ("live_snapshot.py", "office_snapshot.py"):
            out = self.run_script(script, api=self.kronn(fake))
            self.assertIn(run["id"], [r["run"] for r in out["runs"]], script)

    def test_live_snapshot_reads_deploys_with_an_etag(self):
        paris = NOW.astimezone(ZoneInfo("Europe/Paris"))
        if paris.hour == 0 and paris.minute < 4:
            self.skipTest("juste après minuit à Paris, un déploiement d'il y a 3 min date de la veille")
        done = {"status": "completed", "conclusion": "success", "createdAt": iso(3), "updatedAt": iso(2),  # du jour, même tôt
                "displayTitle": "Deploy 17.2.0", "url": "https://x/r/1", "by": "pambeesly"}
        self.fake_gh({"staging": [done], "prod": [done]})
        api = self.kronn(FakeKronn())
        out = self.run_script("live_snapshot.py", api=api)
        self.assertEqual(out["deploys"]["prod"]["17.2.0"]["conclusion"], "success")
        self.assertEqual(out["deploys"]["prod"]["intranet 17.2.0"]["project"], "intranet")  # autre dépôt suivi (github.deploys)
        self.assertIsNone(out["deploys"]["prod"]["17.2.0"]["project"])  # dépôt principal : la version seule
        self.assertEqual(out["deploys"]["prod"]["intranet 17.2.0"]["by"], "pambeesly")  # qui a lancé le déploiement
        calls = Path(os.path.join(self.tmp, "gh.json.calls")).read_text().splitlines()
        self.assertEqual(len(calls), 3)  # staging + prod du dépôt principal, prod de l'intranet
        self.assertFalse([c for c in calls if "If-None-Match" in c])  # pas encore d'ETag
        out = self.run_script("live_snapshot.py", api=api)  # rien n'a bougé : 304, runs republiés depuis le cache
        calls = Path(os.path.join(self.tmp, "gh.json.calls")).read_text().splitlines()[3:]
        self.assertEqual(sum("If-None-Match: W/" in c for c in calls), 3)  # trois requêtes conditionnelles…
        self.assertEqual(calls.count("304"), 3)  # … et trois 304 (ordre libre : lectures en parallèle)
        self.assertEqual(out["deploys"]["prod"]["17.2.0"]["conclusion"], "success")
        self.assertEqual(out["warnings"], [])  # un 304 n'est pas un échec
        moving = dict(done, status="in_progress", conclusion=None, updatedAt=iso(1), displayTitle="Deploy 17.3.0")
        self.fake_gh({"staging": [done], "prod": [moving, done]})  # une MEP part sur GitHub : nouvel ETag, relue tout de suite
        out = self.run_script("live_snapshot.py", api=api)
        self.assertEqual(out["deploys"]["prod"]["17.3.0"]["status"], "in_progress")
        self.assertIsNone(out["deploys"]["prod"]["17.3.0"]["end"])

    def test_live_snapshot_envs_tell_who_occupies_each_nonprod_env(self):
        """envs (modèle deploy) : par « dépôt|env », le dernier run du workflow hors prod dont le titre nomme l'env ;
        ref = la branche, ou la version d'un tag ; rien sans le modèle."""
        run = lambda title, branch, mins, by, st="completed": {"status": st, "conclusion": "success" if st == "completed" else None,
            "createdAt": iso(mins), "updatedAt": iso(mins - 1), "displayTitle": title, "url": "https://x/" + str(mins), "by": by, "branch": branch}
        self.fake_gh({"staging": [run("CD - Deploy stg Branch: feat/dev-outils", "feat/dev-outils", 2, "jimh", "queued"),  # pas DEV
                                  run("CD - Deploy dev Branch: feat/DM-7", "feat/DM-7", 5, "pambeesly", "in_progress"),
                                  run("CD - Deploy qat Version: 17.2.0", "main", 30, "jimh"),
                                  run("CD - Deploy dev Branch: feat/DM-1", "feat/DM-1", 90, "jimh")], "prod": []})
        dep = {"repos": {FIXTURE["github"]["repo"]: {"envs": {"dev": {}, "stg": {}, "qat": {}}}}}
        out = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()), deploy=dep)
        self.assertEqual(out["envs"], {})  # modèle deploy pas installé
        out = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()), deploy=dep, models={"deploy": "wf-dep"})
        repo = FIXTURE["github"]["repo"]
        dep["repos"][repo]["envs"]["ppr"] = {}
        out = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()), deploy=dep, models={"deploy": "wf-dep"})
        self.assertEqual(set(out["envs"]), {repo + "|dev", repo + "|stg", repo + "|qat"})  # ppr : aucun run ne le nomme
        self.assertEqual({k: out["envs"][repo + "|qat"][k] for k in ("ref", "tag", "by")}, {"ref": "17.2.0", "tag": True, "by": "jimh"})
        dev, stg = out["envs"][repo + "|dev"], out["envs"][repo + "|stg"]
        self.assertEqual((dev["ref"], dev["tag"], dev["by"], dev["status"], dev["end"]), ("feat/DM-7", False, "pambeesly", "in_progress", None))
        self.assertEqual((stg["ref"], stg["tag"], stg["status"]), ("feat/dev-outils", False, "queued"))

    def test_live_snapshot_departs_show_what_runs_on_each_env(self):
        """departs (tableau des départs) : par dépôt suivi, le dernier déploiement réussi de DEV, STG et PRD ; un essai
        annulé ou en échec ne change pas ce qui tourne ; ref = branche, version ou image de test ; sans le modèle deploy."""
        run = lambda title, branch, mins, by, c="success": {"status": "completed", "conclusion": c, "createdAt": iso(mins),
            "updatedAt": iso(mins - 1), "displayTitle": title, "url": "https://x/" + str(mins), "by": by, "branch": branch}
        self.fake_gh({"staging": [run("CD - Deploy dev Branch: feat/DM-9", "feat/DM-9", 3, "jimh", "cancelled"),
                                  run("CD - Deploy stg Branch: feat/dev-outils", "feat/dev-outils", 4, "jimh", "failure"),
                                  run("CD - deploy image dev_DM-12-2 on dev", "main", 10, "pambeesly"),
                                  run("CD - Deploy staging Version: 17.2.0", "main", 60, "jimh"),
                                  run("CD - Deploy dev Branch: feat/DM-7", "feat/DM-7", 90, "jimh")],
                      "prod": [run("CD - Deploy V17.3.0 on PRODUCTION", "main", 20, "pambeesly", "failure"),
                               run("CD - Deploy V17.2.0 on PRODUCTION", "main", 50, "michaelscott")]})
        out = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()))
        site, intranet = out["departs"]
        self.assertEqual((site["repo"], site["label"], intranet["label"]), (FIXTURE["github"]["repo"], "site-web", "intranet"))
        self.assertEqual((site["dev"]["ref"], site["dev"]["tag"], site["dev"]["by"]), ("dev_DM-12-2", True, "pambeesly"))
        self.assertEqual((site["stg"]["ref"], site["stg"]["tag"]), ("17.2.0", True))  # « staging » compte pour STG
        self.assertEqual((site["prd"]["ref"], site["prd"]["by"], site["prd"]["url"]), ("17.2.0", "michaelscott", "https://x/50"))
        self.assertEqual(set(intranet), {"repo", "label", "prd"})  # pas de workflow hors prod : seulement la PRD
        self.fake_gh({"staging": [run("CD - Deploy dev Branch: feat/DM-7", "feat/DM-7", 90, "jimh")], "prod": []})
        site = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()))["departs"][0]
        self.assertEqual((site["dev"]["ref"], site["dev"]["tag"]), ("feat/DM-7", False))
        self.assertNotIn("prd", site)

    def test_live_snapshot_departs_carry_the_env_urls_of_each_repo(self):
        """departs : les adresses des envs (réglage urls du dépôt principal ou d'un dépôt suivi), http(s) seulement ;
        rien sans réglage."""
        self.fake_gh({"staging": [], "prod": []})
        g = dict(FIXTURE["github"], urls={"dev": "https://dev.site", "stg": "javascript:x", "qat": "https://qat.site"},
                 deploys=[dict(d, urls={"stg": "http://intra.stg.internal/api/"}) for d in FIXTURE["github"]["deploys"]])
        site, intranet = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()), github=g)["departs"]
        self.assertEqual(site["urls"], {"dev": "https://dev.site"})
        self.assertEqual(intranet["urls"], {"stg": "http://intra.stg.internal/api/"})
        site = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()))["departs"][0]
        self.assertNotIn("urls", site)

    def test_live_snapshot_departs_skip_the_envs_a_repo_does_not_have(self):
        """departs : réglage envs d'un dépôt (sans DEV) : un vieux déploiement qui nomme DEV n'y apparaît pas ; envs publié
        seulement s'il restreint."""
        run = lambda title, mins: {"status": "completed", "conclusion": "success", "createdAt": iso(mins), "updatedAt": iso(mins - 1),
                                   "displayTitle": title, "url": "https://x/" + str(mins), "by": "jimh", "branch": "main"}
        self.fake_gh({"staging": [run("CD - FRONTIER deploy dev Version: 3.120.0", 5), run("CD - Deploy stg Version: 3.121.0", 9)], "prod": []})
        site = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()), github=dict(FIXTURE["github"], envs=["stg", "prd"]))["departs"][0]
        self.assertEqual((site["envs"], "dev" in site, site["stg"]["ref"]), (["stg", "prd"], False, "3.121.0"))
        site = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()))["departs"][0]
        self.assertEqual(("envs" in site, site["dev"]["ref"]), (False, "3.120.0"))

    def test_live_snapshot_branch_envs_follow_the_env_build_of_each_branch(self):
        """branch_envs (env.workflow) : par « dépôt|branche », le dernier build de l'env de branche, hors runs « skipped »
        (un par événement de PR) ; rien sans le réglage ni le bouton ; 30 runs lus."""
        run = lambda branch, mins, st="completed", c="success": {"status": st, "conclusion": c if st == "completed" else None,
            "createdAt": iso(mins), "updatedAt": iso(mins - 1), "displayTitle": "CD - Deploy branch " + branch, "url": "https://x/" + str(mins),
            "by": "pambeesly", "branch": branch}
        self.fake_gh({"staging": [], "prod": [], "branch": [
            run("feat/DM-7", 1, c="skipped"),  # un push sans label : ne compte pas
            run("feat/DM-7", 3, "in_progress"), run("feat/DM-7", 40), run("feat/DM-1", 20, c="failure"), run("feat/DM-2", 5, c="skipped")]})
        env = {"workflow": "CD_Deploy_Branch.yaml"}
        out = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()), env=env)
        self.assertEqual(out["branch_envs"], {})  # ni modèle env ni launch.env : pas de bouton
        out = self.run_script("live_snapshot.py", api=self.kronn(FakeKronn()), env=env, models={"env": "wf-env"})
        repo = FIXTURE["github"]["repo"]
        self.assertEqual(set(out["branch_envs"]), {repo + "|feat/DM-7", repo + "|feat/DM-1"})
        dm7, dm1 = out["branch_envs"][repo + "|feat/DM-7"], out["branch_envs"][repo + "|feat/DM-1"]
        self.assertEqual((dm7["status"], dm7["end"], dm7["url"]), ("in_progress", None, "https://x/3"))
        self.assertEqual((dm1["status"], dm1["conclusion"]), ("completed", "failure"))
        self.assertIn("Deploy_Branch.yaml/runs?per_page=30", Path(os.path.join(self.tmp, "gh.json.calls")).read_text())

    # ---------- créer un ticket (#77) ----------
    def ticket(self, *args, **extra):
        """workflows/ticket.py lancé comme dans Kronn (sortie texte : l'aperçu n'est pas du JSON)."""
        cfg = dict(FIXTURE, **extra)
        cfg_path = os.path.join(self.tmp, "bureau.config.json")
        with open(cfg_path, "w") as fh:
            json.dump(cfg, fh)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "ticket.py"), *args], capture_output=True, text=True,
                           env={"BUREAU_CONFIG": cfg_path, "HOME": self.tmp, "PATH": self.bin, **CLOCK}, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return r.stdout

    TICKET_DRAFT = json.dumps({"summary": "[Panier] Dédoublonner « À lire aussi »", "description":
                               "h2. +De quoi on parle ?+\n\n{panel:bgColor=#e3fcef}\nUn *doublon* dans le bloc.\n{panel}\n\n"
                               "h2. +Qu'est-ce que l'on va faire ?+\n\n* Exclure les articles du carrousel\n** puis compléter\n\n"
                               "h2. +Comment on teste ?+\n\n{panel:bgColor=#eae6ff}\nEnv de test : {{Todo}}\n{panel}"}, ensure_ascii=False)
    JIRA = dict(FIXTURE["jira"], site="https://dm.atlassian.net", project="DM", points_fields=["customfield_200", "customfield_100"],
                sprint_field="customfield_20", create={"points_field": "customfield_100"})

    def test_ticket_preview_reads_like_the_ticket(self):
        out = self.ticket("apercu", self.TICKET_DRAFT, "Bug", "3", "site-web", "", "next", "DM-6847", jira=self.JIRA)
        lines = out.splitlines()
        self.assertEqual(lines[0], "🎫 [Panier] Dédoublonner « À lire aussi »")
        self.assertEqual(lines[1], "Bug · 3 pts · site-web · Sprint suivant · parent DM-6847")
        self.assertIn("▸ De quoi on parle ?", lines)
        self.assertIn("│ Un doublon dans le bloc.", lines)  # panneau en « │ », gras retiré
        self.assertIn("• Exclure les articles du carrousel", lines)
        self.assertIn("  • puis compléter", lines)
        self.assertIn("│ Env de test : {{Todo}}", lines)  # le {{…}} du modèle de l'équipe passe tel quel
        self.assertNotIn("{panel", out)

    def test_ticket_fields_carry_typed_points_components_parent_and_next_sprint(self):
        sprints = json.dumps({"values": [{"id": 31, "state": "future", "startDate": "2026-11-17"}, {"id": 30, "state": "future", "startDate": "2026-11-03"},
                                         {"id": 29, "state": "active"}]})
        out = json.loads(self.ticket("champs", self.TICKET_DRAFT, "Story", "2.5", "site-web", "intranet", "next", "DM-6847", sprints, jira=self.JIRA))
        f = out["body"]["fields"]
        self.assertEqual(f["project"], {"key": "DM"})
        self.assertEqual(f["issuetype"], {"name": "Story"})
        self.assertEqual(f["components"], [{"name": "site-web"}, {"name": "intranet"}])
        self.assertEqual(f["parent"], {"key": "DM-6847"})
        self.assertEqual(f["customfield_100"], 2.5)  # champ de l'écran de création, en nombre
        self.assertNotIn("customfield_200", f)  # celui du board : recopié par l'étape points_board
        self.assertEqual(f["customfield_20"], 30)  # le premier sprint à venir, jamais l'actif
        self.assertIn("{{Todo}}", f["description"])
        self.assertEqual(out["board_sp"], 2.5)
        backlog = json.loads(self.ticket("champs", self.TICKET_DRAFT, "Bug", "3", "site-web", "site-web", "backlog", "", sprints, jira=self.JIRA))
        f = backlog["body"]["fields"]
        self.assertEqual(f["components"], [{"name": "site-web"}])  # le même composant deux fois : une seule fois
        self.assertNotIn("customfield_20", f)
        self.assertNotIn("parent", f)
        self.assertEqual(f["customfield_100"], 3)
        board = json.loads(self.ticket("champs", self.TICKET_DRAFT, "Bug", "3", "", "", "backlog", "", "{}", jira=dict(self.JIRA, create={})))
        self.assertEqual(board["body"]["fields"]["customfield_200"], 3)  # sans réglage : le champ du board
        self.assertNotIn("components", board["body"]["fields"])

    def test_ticket_result_then_on_the_agent_run(self):
        res = json.loads(self.ticket("resultat", "DM-7958", self.TICKET_DRAFT, "Bug", "3", "site-web", "", "next", jira=self.JIRA))
        self.assertEqual(res, {"key": "DM-7958", "url": "https://dm.atlassian.net/browse/DM-7958", "title": "[Panier] Dédoublonner « À lire aussi »",
                               "meta": "Bug · 3 pts · site-web · Sprint suivant"})
        fake, tk = FakeKronn(), "bbbbbbbb-1111-2222-3333-444444444444"
        fake.workflows.append({"id": tk, "name": "Le Bureau · créer un ticket", "enabled": True, "trigger_type": "manual",
                               "last_run": {"started_at": iso(2), "finished_at": iso(1), "status": "Success"}})
        ok, refused = run_of(700, ago=1), run_of(701, "Failed", ago=1)
        fake.runs[tk] = [ok, refused]
        body = json.dumps({"data": {"exit_code": 0, "stdout": json.dumps(res, ensure_ascii=False) + "\n"}, "status": "OK"}, ensure_ascii=False)
        fake.details[ok["id"]] = [{"step_name": "resultat", "status": "Success", "output": "exit 0\n\n---STEP_OUTPUT---\n" + body + "\n---END_STEP_OUTPUT---\n[SIGNAL: OK]"}]
        out = self.run_script("live_snapshot.py", api=self.kronn(fake), models={"ticket": tk})
        runs = {r["run"]: r for r in out["runs"] if r["wf"] == tk}
        self.assertEqual(runs[ok["id"]]["res"], res)
        self.assertNotIn("res", runs[refused["id"]])
        # une intention découpée : chaque ticket créé (clé et titre) suit, pour le fil et la fiche de l'agent
        multi = {"key": "DM-1", "url": "https://dm.atlassian.net/browse/DM-1", "title": "2 tickets créés", "meta": "DM-1, DM-2",
                 "keys": [{"key": "DM-1", "title": "Générer les XLIFF"}, {"key": "DM-2", "title": "Supprimer la génération"}]}
        body = json.dumps({"data": {"exit_code": 0, "stdout": json.dumps(multi, ensure_ascii=False) + "\n"}, "status": "OK"}, ensure_ascii=False)
        fake.details[ok["id"]] = [{"step_name": "resultat", "status": "Success", "output": "exit 0\n\n---STEP_OUTPUT---\n" + body + "\n---END_STEP_OUTPUT---"}]
        out = self.run_script("live_snapshot.py", api=self.kronn(fake), models={"ticket": tk})
        self.assertEqual(next(r for r in out["runs"] if r["run"] == ok["id"])["res"], multi)
        out = self.run_script("live_snapshot.py", api=self.kronn(fake))  # modèle pas installé : rien de lu
        self.assertFalse([r for r in out["runs"] if r.get("res")])

    # ---------- écran mural : les autres pages Kronn du boss ----------
    def boss_pages(self, img_kb=1):
        fake = FakeKronn()
        page = lambda pid, title: {"id": pid, "slug": pid, "title": title, "current_revision_id": "r1", "data_revision": 3,
                                   "last_published_at": iso(30), "updated_at": iso(90), "datasets": [], "revision": {"html": "<p>x</p>"}}
        fake.pages = {"pa": page("pa", "Veille techno"), "pb": page("pb", "Core Web Vitals")}
        cache = os.path.join(self.tmp, ".cache", "pixel-bureau", "thumbs")
        os.makedirs(cache)
        img = "data:image/jpeg;base64," + "A" * (img_kb * 1024)
        for pid, key in (("pa", "r1:3"), ("pb", "r0:1"), ("old", "r1:1")):  # pb : miniature périmée ; old : page retirée de la liste
            Path(os.path.join(cache, pid + ".json")).write_text(json.dumps({"key": key, "img": img}))
        return fake, cache, img

    def test_pages_snapshot_order_cache_and_missing_pages(self):
        fake, cache, img = self.boss_pages()
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), boss_pages=["pa", "gone", "pb"], chrome=False)
        self.assertEqual([p["id"] for p in out["pages"]], ["pa", "pb"])  # ordre de la config, page supprimée sautée…
        self.assertEqual(len(out["warnings"]), 1)  # … et signalée (#8)
        self.assertIn("page gone sautée", out["warnings"][0])
        self.assertIn("écran mural : page gone", self.stderr)
        pa, pb = out["pages"]
        self.assertEqual((pa["title"], pa["img"]), ("Veille techno", img))  # page inchangée : miniature du cache
        self.assertIsNone(pb["img"])  # page changée et pas de Chrome : pas d'image (jamais l'ancienne)
        self.assertEqual(pa["updated"], fake.pages["pa"]["last_published_at"])
        self.assertEqual(sorted(os.listdir(cache)), ["pa.json", "pb.json"])  # cache de la page retirée supprimé

    def test_pages_snapshot_lists_the_workflows_that_refresh_each_page(self):
        """« ↻ Rafraîchir » : les workflows actifs qui publient dans la page, avec leur dernier run ; un sous-workflow est
        remplacé par ceux qui le lancent (via), agent IA compris dans le sous-workflow ; un workflow désactivé est ignoré."""
        fake, _, _ = self.boss_pages()
        child, cron, off = "c0c0c0c0-1111-2222-3333-444444444444", "c1c1c1c1-1111-2222-3333-444444444444", "c2c2c2c2-1111-2222-3333-444444444444"
        fake.workflows += [{"id": child, "name": "Relire une PR", "enabled": True, "trigger_type": "manual"},
                           {"id": cron, "name": "Relire les PR du jour", "enabled": True, "trigger_type": "cron",
                            "last_run": {"status": "Success", "started_at": iso(40), "finished_at": iso(30)}}]
        fake.defs = {child: [{"name": "relire", "step_type": {"type": "Agent"}}],
                     cron: [{"name": "chaque", "step_type": {"type": "SubWorkflow"}, "sub_workflow_id": child}]}
        fake.page_wfs = {"pa": [{"id": AGENT_WF, "name": "Revue de PR", "enabled": True, "step_names": ["publish"]},
                                {"id": off, "name": "Ancien", "enabled": False, "step_names": ["publish"]}],
                         "pb": [{"id": child, "name": "Relire une PR", "enabled": True, "step_names": ["publish"]}]}
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), boss_pages=["pa", "pb"], chrome=False)
        pa, pb = out["pages"]
        self.assertEqual([(f["wf"], f["trigger"], f["ai"], f["via"]) for f in pa["feeds"]], [(AGENT_WF, "cron", False, None)])
        self.assertEqual(pa["feeds"][0]["last"]["status"], "Success")
        self.assertEqual([(f["wf"], f["name"], f["ai"], f["via"]) for f in pb["feeds"]], [(cron, "Relire les PR du jour", True, "Relire une PR")])
        self.assertEqual(pb["feeds"][0]["last"], {"status": "Success", "at": iso(30)})
        self.assertEqual(out["warnings"], [])

    def test_pages_snapshot_lists_who_publishes_in_pages_off_the_wall(self):
        """Famille Pages (32-familles.js) : une page hors de l'écran dit qui y publie (préfixe et déclencheur), le parent à
        la place d'un sous-workflow ; une page de l'écran garde ses feeds complets, sans doublon dans choices."""
        fake, _, _ = self.boss_pages()
        child, cron = "c0c0c0c0-1111-2222-3333-444444444444", "c1c1c1c1-1111-2222-3333-444444444444"
        fake.workflows += [{"id": child, "name": "Relire une PR", "enabled": True, "trigger_type": "manual"},
                           {"id": cron, "name": "Relire les PR du jour", "enabled": True, "trigger_type": "cron"}]
        fake.defs = {cron: [{"name": "chaque", "step_type": {"type": "SubWorkflow"}, "sub_workflow_id": child}]}
        fake.page_wfs = {"pa": [{"id": AGENT_WF, "name": "Revue de PR", "enabled": True, "step_names": ["publish"]}],
                         "pb": [{"id": child, "name": "Relire une PR", "enabled": True, "step_names": ["publish"]}]}
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), boss_pages=["pa"], chrome=False)
        ch = {c["id"]: c for c in out["choices"]}
        self.assertEqual(ch["pb"]["feeds"], [{"wf": cron[:8], "trigger": "cron"}])
        self.assertNotIn("feeds", ch["pa"])  # sur l'écran : pages[].feeds
        self.assertEqual(len(out["pages"][0]["feeds"]), 1)

    def test_pages_snapshot_captures_with_a_chrome_that_exits_by_itself(self):
        """Chrome récent : il sort seul après --screenshot ; arrêter son groupe (déjà parti) ne doit pas perdre la capture."""
        fake, cache, _ = self.boss_pages()
        exe = os.path.join(self.bin, "chrome")
        with open(exe, "w") as fh:
            fh.write(f"#!{sys.executable}\nimport base64, sys\nfrom pathlib import Path\n"
                     "png = [a.split('=', 1)[1] for a in sys.argv if a.startswith('--screenshot=')][0]\n"
                     f"Path(png).write_bytes(base64.b64decode({PNG_1PX!r}))\n")
        os.chmod(exe, 0o755)
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), boss_pages=["pb"], chrome=exe)
        self.assertTrue(out["pages"][0]["img"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(out["warnings"], [])

    def test_pages_snapshot_stays_under_exec_limit(self):
        fake, cache, img = self.boss_pages(img_kb=60)
        Path(os.path.join(cache, "pb.json")).write_text(json.dumps({"key": "r1:3", "img": img}))
        api = self.kronn(fake)
        out = self.run_script("pages_snapshot.py", api=api, boss_pages=["pa", "pb"], chrome=False)
        self.assertEqual([bool(p["img"]) for p in out["pages"]], [True, False])  # la dernière image saute d'abord
        self.assertEqual(out["warnings"], ["1 miniature retirée : sortie limitée à 90 Ko"])
        self.assertEqual(self.run_script("pages_snapshot.py", api=api, chrome=False)["pages"], [])  # sans boss_pages

    def test_pages_snapshot_shrinks_every_thumbnail_rather_than_dropping_the_last(self):
        """Dix pages à l'écran passaient les 90 Ko même en qualité 28 : la dernière restait sans aperçu. Toutes les
        miniatures sont réduites, aucune n'est retirée."""
        pil = pil_python()
        if not pil:
            self.skipTest("Pillow absent (python3 -m venv .venv && .venv/bin/pip install pillow)")
        fake, cache, _ = self.boss_pages()
        ids = [f"p{i}" for i in range(7)]
        for i, pid in enumerate(ids):
            fake.pages[pid] = dict(fake.pages["pa"], id=pid, slug=pid, title=f"Page {i}")
            img = subprocess.run([pil, "-c", "import base64, io, random, sys; from PIL import Image; random.seed(int(sys.argv[1]))\n"
                                  "im = Image.new('RGB', (64, 40)); im.putdata([tuple(random.randrange(256) for _ in range(3)) for _ in range(2560)])\n"
                                  "b = io.BytesIO(); im.resize((320, 200), Image.BILINEAR).save(b, 'JPEG', quality=55)\n"
                                  "print('data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode())", str(i)],
                                 capture_output=True, text=True, check=True).stdout.strip()
            Path(os.path.join(cache, pid + ".json")).write_text(json.dumps({"key": "r1:3", "img": img}))
        self.assertGreater(len(img) * len(ids), 100_000)  # trop lourd tel quel
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), boss_pages=ids, chrome=False, root=ROOT)
        self.assertEqual([bool(p["img"]) for p in out["pages"]], [True] * len(ids))
        self.assertEqual(out["warnings"], [])

    def test_pages_snapshot_reads_the_page_list_and_offers_choices(self):
        """Écran mural (#61) : la liste rangée par la page (dataset pagelist) passe avant boss_pages ; choices = les pages
        qu'on peut ajouter, sans le Bureau."""
        fake, cache, img = self.boss_pages()
        fake.pages["pa"]["title"] = "Veille &amp; techno"  # titre déjà échappé dans Kronn : décodé
        fake.datasets = [{"name": "pagelist", "current": json.dumps({"pages": ["pb"]})}]
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), boss_pages=["pa", "pb"], chrome=False)
        self.assertEqual([p["id"] for p in out["pages"]], ["pb"])
        self.assertEqual(out["choices"], [{"id": "pa", "title": "Veille & techno"}, {"id": "pb", "title": "Core Web Vitals"}])
        self.assertEqual(out["warnings"], [])
        fake.datasets = [{"name": "pagelist", "current": "{pas du json"}]
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), boss_pages=["pa"], chrome=False)
        self.assertEqual([p["id"] for p in out["pages"]], ["pa"])  # illisible : boss_pages, et on le dit
        self.assertIn("liste de l'écran illisible", out["warnings"][0])

    def test_pages_snapshot_reads_each_page_kpi_and_tv(self):
        """Vidéoprojecteur : le kpi publié par la page (nettoyé : textes bornés, pct entre 0 et 100, parts et couleurs
        valides seulement) et la liste tv du dataset pagelist."""
        fake, cache, img = self.boss_pages()
        fake.pages["pa"]["datasets"] = [{"name": "vide", "current": None}, {"name": "x", "current": json.dumps({"autre": 1})},
            {"name": "blocks", "current": {"kpi": {"value": "55 %", "label": "blocks migrés" + "x" * 60, "pct": 140, "color": "red",
                                                  "short": "  Migration blocks très longue  ", "extra": "<script>"}}}]
        fake.pages["pb"]["datasets"] = [{"name": "reviews", "current": {"kpi": {"value": 31, "label": "PR relues",
            "parts": [[45, "#3fbf6a"], [24, "#e0a020"], ["x", "#000000"], [3, "javascript:"]]}}}]
        fake.datasets = [{"name": "pagelist", "current": {"pages": ["pa", "pb"], "tv": ["pb", "zz"]}}]
        out = self.run_script("pages_snapshot.py", api=self.kronn(fake), chrome=False)
        pa, pb = out["pages"]
        self.assertEqual(pa["kpi"], {"value": "55 %", "label": ("blocks migrés" + "x" * 60)[:40], "short": "Migration blocks t", "pct": 100.0})
        self.assertEqual(pb["kpi"], {"value": "31", "label": "PR relues", "parts": [[45.0, "#3fbf6a"], [24.0, "#e0a020"]]})
        self.assertEqual((pa["tv"], pb["tv"]), (False, True))
        fake.pages["pb"]["datasets"] = [{"name": "r", "current": {"kpi": {"value": "1"}}}]  # sans label : pas de kpi
        self.assertIsNone(self.run_script("pages_snapshot.py", api=self.kronn(fake), chrome=False)["pages"][1]["kpi"])

    def test_pages_save_projects_a_page_in_tv(self):
        """« 📽 Projeter en TV » : tv_on / tv_off sur une page de l'écran ; refusé pour une page qui n'y est pas."""
        a, b = "a" * 8 + "-1111-2222-3333-444444444444", "b" * 8 + "-1111-2222-3333-444444444444"
        fake = FakeKronn()
        fake.datasets = [{"name": "pagelist", "current": {"pages": [a, b], "tv": [b]}}]
        api = self.kronn(fake)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "pages_save.py")], input=self.pages_code(op="tv_on", id=a, at=1),
                           capture_output=True, text=True, env=self.env_for(api), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["tv"], [b, a])
        fake.datasets = [{"name": "pagelist", "current": {"pages": [a, b], "tv": [b, a]}}]
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "pages_save.py")], input=self.pages_code(op="tv_off", id=b, at=1),
                           capture_output=True, text=True, env=self.env_for(api), timeout=60)
        self.assertEqual(json.loads(r.stdout)["tv"], [a])
        c = "c" * 8 + "-1111-2222-3333-444444444444"
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "pages_save.py")], input=self.pages_code(op="tv_on", id=c, at=1),
                           capture_output=True, text=True, env=self.env_for(api), timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertIn("pas sur l'écran mural", r.stderr)
        fake.datasets = [{"name": "pagelist", "current": {"pages": [a, b], "tv": [b, a]}}]  # page retirée : plus projetée
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "pages_save.py")], input=self.pages_code(op="remove", id=a, at=1),
                           capture_output=True, text=True, env=self.env_for(api), timeout=60)
        self.assertEqual(json.loads(r.stdout)["tv"], [b])

    def env_for(self, api):
        cfg = dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=api))
        path = os.path.join(self.tmp, "bureau.config.json")
        Path(path).write_text(json.dumps(cfg))
        return {"BUREAU_CONFIG": path, "HOME": self.tmp, "PATH": self.bin, **CLOCK}

    def pages_code(self, **req):
        return "PAGES1:" + __import__("base64").b64encode(json.dumps(req).encode()).decode()

    def test_pages_save_adds_then_removes_a_page(self):
        """« + Ajouter » et × de la fenêtre Mes pages Kronn (#61) : départ = boss_pages, ajout en dernier, retrait."""
        a, b = "a" * 8 + "-1111-2222-3333-444444444444", "b" * 8 + "-1111-2222-3333-444444444444"
        fake = FakeKronn()
        fake.pages = {a: {"id": a, "title": "Veille"}, b: {"id": b, "title": "CWV"}}
        r = self.run_raw("pages_save.py", self.pages_code(op="add", id=b, at=1), api=self.kronn(fake))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["pages"], [b])
        fake.datasets = [{"name": "pagelist", "current": {"pages": [a, b]}}]
        r = self.run_raw("pages_save.py", self.pages_code(op="remove", id=a, at=2), api=self.kronn(fake))
        self.assertEqual(json.loads(r.stdout)["pages"], [b])
        for code, msg in (("rien", "PAGES1:"), (self.pages_code(op="drop", id=a), "opération inconnue"),
                          (self.pages_code(op="add", id="pa"), "id de page invalide"),
                          (self.pages_code(op="add", id="c" * 8 + "-1111-2222-3333-444444444444"), "n'existe pas"),
                          (self.pages_code(op="add", id=FIXTURE["page_id"]), "page du Bureau")):
            r = self.run_raw("pages_save.py", code, api=self.kronn(fake))
            self.assertNotEqual(r.returncode, 0, code)
            self.assertIn(msg, r.stderr)

    # ---------- cartes GitFut des fiches ----------
    def test_gitfut_cache_of_the_day_bad_login_and_unreachable_site(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        cache = os.path.join(self.tmp, ".cache", "pixel-bureau", "gitfut")
        os.makedirs(cache)
        today = NOW.astimezone(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d")
        kept = {"login": "pam", "img": "data:image/jpeg;base64,QUJD", "desc": "Pam scouted on GitFut: 80 OVR ST."}
        Path(os.path.join(cache, "pam.json")).write_text(json.dumps({"day": today, "card": kept}))
        Path(os.path.join(cache, "old.json")).write_text(json.dumps({"day": "2020-01-01", "card": kept}))  # périmée : refetch
        out = self.run_script("gitfut_snapshot.py", gitfut={"p_pam": "Pam", "p_old": "old", "p_bad": "../etc"},
                              gitfut_base="http://127.0.0.1:9", wiki_posters=["Five_(2016_film)"], wiki_base="http://127.0.0.1:9")  # injoignables
        self.assertEqual(out["cards"], {"p_pam": kept})
        self.assertEqual(out["posters"], {})  # affiche introuvable : pas d'image  # carte du jour reprise du cache ; le reste est sauté sans planter
        # … mais chaque carte ou affiche manquée est signalée (#8) ; le login refusé n'est pas tenté, pas d'avertissement
        self.assertEqual(len(out["warnings"]), 2)
        self.assertIn("carte de old non récupérée", out["warnings"][0])
        self.assertIn("affiche « Five_(2016_film) » non récupérée", out["warnings"][1])
        self.assertIn("gitfut : carte de old", self.stderr)

    def test_payroll_and_gates_ignore_bureau(self):
        api = self.kronn(FakeKronn())
        pay = self.run_script("payroll_snapshot.py", api=api)
        self.assertEqual([a["wf"] for a in pay["agents"]], [AGENT_WF])
        self.assertEqual(pay["rate_usd_per_mtok"], 5.0)
        self.assertEqual(pay["warnings"], [])
        gates = self.run_script("gates_snapshot.py", api=api)
        self.assertEqual([w["wf"] for w in gates["workflows"] if "bureau" not in w], [AGENT_WF])
        # les crons du Bureau sont relançables (panneau Fraîcheur, #44), marqués par la clé de leur source
        self.assertEqual({w["bureau"]: w["wf"] for w in gates["workflows"] if "bureau" in w},
                         {k: v for k, v in FIXTURE["workflows"].items() if any(x["id"] == v for x in FakeKronn().workflows)})
        self.assertEqual([w["wf"] for w in gates["askable"]], [AGENT_WF])
        self.assertEqual([w.get("by") for w in gates["askable"]], ["ask"])  # sans projet : lu par le « Demander » du Bureau
        self.assertEqual(gates["warnings"], [])

    def test_gates_relaunch_skips_workflows_waiting_for_input(self):
        """« Relancer » lance sans variables : pas de bouton pour un workflow qui attend une saisie obligatoire (Réestimer)."""
        fake = FakeKronn()
        now = iso(2)
        ids = {k: f"{k * 8}-1111-2222-3333-444444444444" for k in "bcde"}
        for k, name in (("b", "Réestimer"), ("c", "Sans source"), ("d", "Saisie facultative"), ("e", "Variable fournie")):
            fake.workflows.append({"id": ids[k], "name": name, "enabled": True, "trigger_type": "manual", "last_run": {"started_at": now, "finished_at": now, "status": "Success"}})
        fake.variables = {
            ids["b"]: [{"name": "ticketKey", "required": True, "source": "user_input"}, {"name": "raison", "source": "user_input"}],
            ids["c"]: [{"name": "x", "required": True}],
            ids["d"]: [{"name": "notes", "required": False, "source": "user_input"}],
            ids["e"]: [{"name": "repo", "required": True, "source": "config"}],
        }
        gates = self.run_script("gates_snapshot.py", api=self.kronn(fake))
        self.assertEqual([w["name"] for w in gates["workflows"] if "bureau" not in w], ["Revue de PR", "Saisie facultative", "Variable fournie"])
        self.assertIn(ids["b"], [w["wf"] for w in gates["askable"]])  # on peut toujours l'interroger sur ses runs
        # params vide sur chaque ligne : lié par « ↻ » (bureau-relaunch), la carte Kronn n'a plus de champ « Paramètres »
        self.assertEqual({w["params"] for w in gates["workflows"]}, {""})

    def test_gates_lists_launchable_workflows_with_their_inputs(self):
        """« ▶ Lancer… » (#64) : chaque workflow qui demande une saisie, avec ses variables à saisir (pas celles d'une source)."""
        fake = FakeKronn()
        now = iso(2)
        wid = "b" * 8 + "-1111-2222-3333-444444444444"
        fake.workflows.append({"id": wid, "name": "Issue GitHub", "enabled": True, "trigger_type": "manual", "last_run": {"started_at": now, "finished_at": now, "status": "Success"}})
        fake.variables = {wid: [{"name": "intention", "label": "Ce que tu veux faire", "required": True, "source": "user_input",
                                 "placeholder": "Ex. une idée", "control": {"type": "textarea"}},
                                {"name": "repo", "required": False, "pattern": "[\\w.-]+/[\\w.-]+", "control": {"type": "text"}},
                                {"name": "type", "label": "Type", "required": False, "control": {"type": "select", "default_value": "idee", "options": [
                                    {"value": "bug", "label": "Bug"}, {"value": "idee", "label": "Idée"}, {"value": "old", "label": "Ancien", "enabled": False}]}},
                                {"name": "token", "required": True, "source": "config"}]}
        gates = self.run_script("gates_snapshot.py", api=self.kronn(fake))
        self.assertEqual(gates["launchable"], [{"wf": wid, "name": "Issue GitHub", "vars": [  # #67 : exemple, zone de texte, motif, liste
            {"name": "intention", "label": "Ce que tu veux faire", "required": True, "placeholder": "Ex. une idée", "multiline": True},
            {"name": "repo", "label": "repo", "required": False, "pattern": "[\\w.-]+/[\\w.-]+"},
            {"name": "type", "label": "Type", "required": False, "options": [{"value": "bug", "label": "Bug"}, {"value": "idee", "label": "Idée"}], "default": "idee"}]}])

    def test_gates_agent_actions_are_launchable_with_the_followed_repos(self):
        """Les workflows d'un agent lancés aussi par un bouton de la page (actions rebase, fix_pr) : à saisir comme les autres
        (fiche de l'agent, Bureau de poche), le dépôt parmi les dépôts suivis ; une action sans agent reste hors liste."""
        fake = FakeKronn()
        now = iso(2)
        fix, rebase = FIXTURE["actions"]["fix_pr"], FIXTURE["actions"]["rebase"]
        for wid, name in ((fix, "Corriger les commentaires"), (rebase, "Remettre une PR à jour")):
            fake.workflows.append({"id": wid, "name": name, "enabled": True, "trigger_type": "manual", "last_run": {"started_at": now, "finished_at": now, "status": "Success"}})
            fake.variables[wid] = [{"name": "repo", "label": "Dépôt", "placeholder": "owner/name", "required": True, "source": None},
                                   {"name": "pr", "label": "N° de PR", "required": True, "source": None, "pattern": "\\d+"}]
        gates = self.run_script("gates_snapshot.py", api=self.kronn(fake))
        self.assertEqual([w["wf"] for w in gates["launchable"]], [fix], "rebase n'est à aucun agent du plan : il reste un bouton de la page")
        repo, pr = gates["launchable"][0]["vars"]
        self.assertEqual(repo["options"], [{"value": "dunder-mifflin/site-web", "label": "site-web"}, {"value": "dunder-mifflin/intranet", "label": "intranet"}])
        self.assertEqual(repo["default"], "dunder-mifflin/site-web")
        self.assertEqual(pr["pattern"], "\\d+")

    def test_gates_ai_time_is_launchable_though_the_release_launches_it(self):
        """Temps gagné par l'IA (models.ai_time) : la mise en prod le lance à sa fin, et il se lance aussi seul, une clé de
        ticket à saisir (fiche de Phyllis) ; tout autre workflow lancé par un autre reste hors liste."""
        fake = FakeKronn()
        now, mep = iso(2), "c" * 8 + "-1111-2222-3333-444444444444"
        ai, child = "a17e0001-1111-2222-3333-444444444444", "d" * 8 + "-1111-2222-3333-444444444444"
        for wid, name in ((mep, "Mise en prod"), (ai, "Temps gagné"), (child, "Un poste")):
            fake.workflows.append({"id": wid, "name": name, "enabled": True, "trigger_type": "manual", "last_run": {"started_at": now, "finished_at": now, "status": "Success"}})
        for wid in (ai, child):
            fake.variables[wid] = [{"name": "ticket", "label": "Clé du ticket", "required": True, "source": "user_input"}]
        fake.defs = {mep: [{"name": n, "step_type": {"type": "TriggerWorkflow"}, "sub_workflow_id": w} for n, w in (("ai_time", ai), ("poste", child))]}
        gates = self.run_script("gates_snapshot.py", api=self.kronn(fake), models={**FIXTURE["models"], "ai_time": ai})
        self.assertEqual([(w["wf"], [v["name"] for v in w["vars"]]) for w in gates["launchable"]], [(ai, ["ticket"])])

    def relaunch(self, fake, *args):
        cfg_path = os.path.join(self.tmp, "bureau.config.json")
        with open(cfg_path, "w") as fh:
            json.dump(dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=self.kronn(fake))), fh)
        return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "relaunch.py"), *args], capture_output=True, text=True,
                              env={"BUREAU_CONFIG": cfg_path, "HOME": self.tmp, "PATH": self.bin, **CLOCK}, timeout=60)

    def test_relaunch_with_params_checks_each_name_then_launches(self):
        """Paramètres « nom=valeur ; … » (#64) : noms revérifiés contre launchable, « … » = vide, obligatoires remplis."""
        wid = "c" * 8 + "-1111-2222-3333-444444444444"
        fake = FakeKronn()
        fake.datasets = [{"name": "gates", "current": {"workflows": [], "launchable": [{"wf": wid, "name": "Issue GitHub", "vars": [
            {"name": "intention", "required": True}, {"name": "repo", "required": False}]}]}}]
        r = self.relaunch(fake, wid, "intention=Pouvoir lancer Clark = facile ; repo=…")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(fake.posts[-1], ("/mcp/workflow-trigger", {"workflow_id": wid, "variables": {"intention": "Pouvoir lancer Clark = facile", "repo": ""}}))  # vide : passé quand même
        for params, msg in (("intention=… ; repo=x", "obligatoire à remplir : intention"), ("intent=x", "Paramètre inconnu : « intent »"),
                            ("n'importe quoi", "Paramètre inconnu")):
            r = self.relaunch(fake, wid, params)
            self.assertNotEqual(r.returncode, 0, params)
            self.assertIn(msg, r.stderr)
        r = self.relaunch(fake, wid)  # sans paramètres : il faut être dans « workflows » (relance simple)
        self.assertIn("ne peut pas être relancé", r.stderr)

    def test_relaunch_refuses_a_value_out_of_its_list_or_pattern(self):
        """Une variable à liste (dépôts suivis) ne prend qu'une de ses valeurs, une variable à motif doit le suivre."""
        wid = "c" * 8 + "-1111-2222-3333-444444444444"
        fake = FakeKronn()
        fake.datasets = [{"name": "gates", "current": {"workflows": [], "launchable": [{"wf": wid, "name": "Corriger", "vars": [
            {"name": "repo", "required": True, "options": [{"value": "acme/site", "label": "site"}]}, {"name": "pr", "required": True, "pattern": "\\d+"}]}]}}]
        for params, msg in (("repo=pirate/x ; pr=9", "Valeur refusée pour « repo »"), ("repo=acme/site ; pr=9; rm", "Paramètre inconnu"),
                            ("repo=acme/site ; pr=9 OR 1", "Valeur refusée pour « pr »")):
            r = self.relaunch(fake, wid, params)
            self.assertNotEqual(r.returncode, 0, params)
            self.assertIn(msg, r.stderr)
        self.assertEqual(fake.posts, [])
        r = self.relaunch(fake, wid, "repo=acme/site ; pr=9")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(fake.posts[-1], ("/mcp/workflow-trigger", {"workflow_id": wid, "variables": {"repo": "acme/site", "pr": "9"}}))

    def test_relaunch_runs_in_parallel_unless_the_same_key_already_runs(self):
        """Clé de concurrence (« relire une PR à la demande ») : une autre PR part en parallèle, la même PR attend."""
        wid = "c" * 8 + "-1111-2222-3333-444444444444"
        fake = FakeKronn()
        fake.datasets = [{"name": "gates", "current": {"workflows": [{"wf": wid, "name": "Relire une PR"}], "launchable": [
            {"wf": wid, "name": "Relire une PR", "vars": [{"name": "repo", "required": True}, {"name": "pr", "required": True}]}]}}]
        fake.runs[wid] = [dict(run_of(7, "Running"), concurrency_key="acme/site|6")]
        r = self.relaunch(fake, wid, "repo=acme/site ; pr=9")
        self.assertIn("tourne déjà", r.stderr, "sans clé sur le workflow : un seul run à la fois, comme avant")
        fake.cles = {wid: "{{repo}}|{{ pr }}"}
        r = self.relaunch(fake, wid, "repo=acme/site ; pr=9")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(fake.posts[-1], ("/mcp/workflow-trigger", {"workflow_id": wid, "variables": {"repo": "acme/site", "pr": "9"}}))
        r = self.relaunch(fake, wid, "repo=acme/site ; pr=6")
        self.assertIn("tourne déjà (run 00000007", r.stderr, "la même PR : attendre")
        fake.runs[wid] = [dict(run_of(7, "Running"), concurrency_key=None)]
        r = self.relaunch(fake, wid, "repo=acme/site ; pr=9")
        self.assertIn("tourne déjà", r.stderr, "run sans clé connue : prudence")
        r = self.relaunch(fake, wid)
        self.assertIn("tourne déjà", r.stderr, "relance sans paramètres : un seul run à la fois")

    # ---------- le canard ----------
    def duck_discs(self, fake):
        days = lambda n: iso(n * 24 * 60)  # noqa: E731
        fake.discussions += [
            {"id": "k1", "title": "🦆 Le menu casse", "project_id": "p1", "updated_at": days(1), "created_at": days(1), "pending_question_count": 2},
            {"id": "k2", "title": "🦆 DM-1234", "project_id": None, "updated_at": iso(5), "created_at": iso(5)},
            {"id": "k3", "title": "🦆 Trop vieux", "project_id": "p1", "updated_at": days(20), "created_at": days(20)},
            {"id": "k4", "title": "🦆 Archivé", "project_id": "p1", "updated_at": iso(5), "created_at": iso(5), "archived": True},
        ] + [{"id": f"m{i}", "title": f"🦆 n° {i}", "project_id": "p1", "updated_at": days(2), "created_at": days(2)} for i in range(20)]

    def test_gates_lists_projects_and_duck_discussions(self):
        """Dataset gates : projets (« Sans projet » en tête) et discussions du canard (14 jours, 15 au plus, récentes d'abord)."""
        fake = FakeKronn()
        self.duck_discs(fake)
        out = self.run_script("gates_snapshot.py", api=self.kronn(fake))
        self.assertEqual(out["projects"], [{"id": "none", "name": "Sans projet"}, {"id": "p1", "name": "Front"}])
        ducks = out["ducks"]
        self.assertEqual(len(ducks), 15)
        self.assertEqual([d["id"] for d in ducks[:2]], ["k2", "k1"])
        self.assertEqual(ducks[1], {"id": "k1", "title": "🦆 Le menu casse", "project": "Front", "updated": ducks[1]["updated"], "created": ducks[1]["created"], "awaiting": True})
        self.assertEqual((ducks[0]["project"], ducks[0]["awaiting"]), (None, False))
        self.assertFalse({"k3", "k4", "d1", "d2"} & {d["id"] for d in ducks})

    def test_gates_lists_pending_discussion_questions(self):
        """Questions de discussion en attente (14 jours, hors archivées) : simple et formulaire, et une ligne par réponse cliquable."""
        fake = FakeKronn()
        opts = [{"id": "confirm", "label": "Confirmer", "description": None}, {"id": "defer", "label": "Différer", "description": "plus tard"}]
        fake.discussions += [
            {"id": "a1", "title": "Validation de l'audit", "agent": "ClaudeCode", "updated_at": iso(30), "created_at": iso(90), "pending_question_count": 2},
            {"id": "a2", "title": "Vieille", "agent": "ClaudeCode", "updated_at": iso(20 * 24 * 60), "created_at": iso(20 * 24 * 60), "pending_question_count": 1},
            {"id": "a3", "title": "Archivée", "agent": "ClaudeCode", "updated_at": iso(5), "created_at": iso(5), "pending_question_count": 1, "archived": True},
        ]
        q = lambda i, state="pending", items=(): {"id": i, "question": "Que fait-on ?", "context": None, "options": opts, "items": list(items),  # noqa: E731
                                                  "multiple": False, "recommended_option_ids": ["confirm"], "state": state, "created_at": iso(40)}
        fake.questions = {"a1": [q("q1"), q("q2", items=[{"id": "TD-1", "label": "Fiche 1"}]), q("q0", "answered")],
                          "a2": [q("q9")], "a3": [q("q8")]}
        out = self.run_script("gates_snapshot.py", api=self.kronn(fake))
        self.assertEqual([x["id"] for x in out["questions"]], ["q1", "q2"])
        q1, q2 = out["questions"]
        self.assertEqual((q1["disc"], q1["bureau"], q1["rec"], q1["items"]), ("a1", False, ["confirm"], []))
        self.assertEqual(q1["options"][1], {"id": "defer", "label": "Différer", "desc": "plus tard"})
        self.assertEqual(q2["items"], [{"id": "TD-1", "label": "Fiche 1"}])
        self.assertEqual([r["id"] for r in out["qrows"]],
                         ["q1|confirm", "q1|defer", "q1|_text", "q1|_decline", "q2|all:confirm", "q2|all:defer", "q2|_decline"])

    def answer(self, fake, *args):
        """question_answer.py lancé comme l'étape Exec du workflow « réponse » : (code de sortie, sortie, erreur)."""
        cfg_path = os.path.join(self.tmp, "bureau.config.json")
        Path(cfg_path).write_text(json.dumps(dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=self.kronn(fake)))))
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "question_answer.py"), *args], capture_output=True, text=True,
                           env={"BUREAU_CONFIG": cfg_path, "HOME": self.tmp, "PATH": self.bin, **CLOCK}, timeout=60)
        self.srv.shutdown()
        self.srv.server_close()
        self.srv = None
        return r.returncode, r.stdout, r.stderr

    def test_discussions_beyond_one_page(self):
        """Plus de 200 discussions (#5) : office, duck et gates suivent les pages de /discussions (200 par page, récentes
        d'abord) ; office et gates s'arrêtent à la page qui franchit leur date de début ; sorties toujours sous 100 Ko."""
        fake = FakeKronn()
        days = lambda n: iso(n * 24 * 60)  # noqa: E731
        # 260 discussions du jour : elles remplissent la première page à elles seules
        fake.discussions += [{"id": f"j{i:03d}", "title": f"Sujet du jour n° {i} " + "x" * 80, "agent": "ClaudeCode", "participants": ["ClaudeCode"],
                              "message_count": 3, "archived": False, "created_at": iso(i % 2), "updated_at": iso(i % 2), "project_id": "p1"}
                             for i in range(260)]
        # puis 12 discussions du canard d'il y a 3 jours (deuxième page) et 150 vieilles d'un mois (deuxième et troisième)
        fake.discussions += [{"id": f"c{i:02d}", "title": f"🦆 n° {i}", "project_id": "p1", "updated_at": days(3), "created_at": days(3)}
                             for i in range(12)]
        fake.discussions += [{"id": f"o{i:03d}", "title": f"Vieille {i}", "updated_at": days(30), "created_at": days(30)} for i in range(150)]
        self.assertGreater(len(fake.discussions), 400)
        api = self.kronn(fake)

        out = self.run_script("office_snapshot.py", api=api)
        self.assertEqual(sorted(d["id"] for d in out["discussions"]), sorted(["d1"] + [f"j{i:03d}" for i in range(260)]))
        self.assertEqual(fake.disc_pages, [1, 2])  # la deuxième page finit sur un mois : pas de troisième

        fake.disc_pages.clear()
        out = self.run_script("gates_snapshot.py", api=api)
        self.assertEqual(sorted(d["id"] for d in out["ducks"]), [f"c{i:02d}" for i in range(12)])
        self.assertEqual(fake.disc_pages, [1, 2])

        fake.disc_pages.clear()
        out = self.run_script("duck_snapshot.py", {"sprint": None, "velocity": None, "reopens": None}, api=api)
        self.assertEqual(out["trophies"]["bavard"]["progress"], "10 / 10")  # depuis toujours : les 12 de la deuxième page comptent
        self.assertTrue(out["trophies"]["bavard"]["ok"])
        self.assertEqual(fake.disc_pages, [1, 2, 3])  # toutes les pages, jusqu'à la page incomplète
        self.assertFalse([e for e in out["warnings"] if "discussions" in e])

    def test_question_answer_option_form_text_and_decline(self):
        """Réponse depuis la page : la ligne cliquée (qrows) dit quoi envoyer ; Kronn reçoit option, items ou refus."""
        opts = [{"id": "confirm", "label": "Confirmer"}, {"id": "defer", "label": "Différer"}]
        q = lambda i, items=(): {"id": i, "options": opts, "items": list(items), "state": "pending"}  # noqa: E731
        rows = [{"id": f"{i}|{c}", "q": i, "disc": "a1"} for i, c in
                (("q1", "defer"), ("q2", "all:confirm"), ("q3", "_text"), ("q4", "_decline"), ("q5", "confirm"), ("question:a1:6", "confirm"))]
        fake = FakeKronn()
        fake.datasets = [{"name": "gates", "current": json.dumps({"qrows": rows})}]
        fake.questions = {"a1": [q("q1"), q("q2", [{"id": "TD-1"}, {"id": "TD-2"}]), q("q3"), q("q4"), dict(q("q5"), state="answered"),
                                 q("question:a1:6")]}
        code, out, _ = self.answer(fake, "q1|defer", "dès lundi")
        self.assertEqual((code, out.strip()), (0, "Réponse envoyée : « Différer ». L'agent reprend la discussion."))
        path, body = fake.posts[-1]
        self.assertEqual(path, "/discussions/a1/questions/q1/answer")
        self.assertEqual((body["selected_option_ids"], body["text"]), (["defer"], "dès lundi"))
        self.assertTrue(body["idempotency_key"].startswith("bureau-"))
        self.assertEqual(self.answer(fake, "q2|all:confirm")[0], 0)
        self.assertEqual(fake.posts[-1][1]["item_answers"], [{"item_id": "TD-1", "selected_option_id": "confirm"},
                                                            {"item_id": "TD-2", "selected_option_id": "confirm"}])
        self.assertEqual(self.answer(fake, "q3|_text")[0], 1)  # réponse libre vide : rien d'envoyé
        self.assertEqual(self.answer(fake, "q3|_text", "Ni l'un ni l'autre")[0], 0)
        self.assertEqual(fake.posts[-1][1]["text"], "Ni l'un ni l'autre")
        self.assertEqual(self.answer(fake, "q4|_decline", "hors sujet")[0], 0)
        self.assertEqual(fake.posts[-1], ("/discussions/a1/questions/q4/decline", {"idempotency_key": fake.posts[-1][1]["idempotency_key"], "reason": "hors sujet"}))
        self.assertEqual(self.answer(fake, "question:a1:6|confirm")[0], 0)  # vrai format d'id Kronn
        self.assertEqual(fake.posts[-1][0], "/discussions/a1/questions/question%3Aa1%3A6/answer")
        n = len(fake.posts)
        for bad in ("q5|confirm", "q1|defer", "q9|confirm", "q1|../x"):  # déjà décidée, ligne absente, id invalide
            code, _, err = self.answer(fake, bad)
            self.assertEqual(code, 1, bad)
            self.assertTrue(err.strip(), bad)
        self.assertEqual(len(fake.posts), n)  # rien d'envoyé

    def test_duck_discussions_are_not_visitors(self):
        fake = FakeKronn()
        self.duck_discs(fake)
        api = self.kronn(fake)
        for name in ("office_snapshot.py", "live_snapshot.py"):
            out = self.run_script(name, api=api)
            self.assertEqual([d["id"] for d in out["discussions"]], ["d1"], name)

    def test_duck_start_opens_a_discussion_and_runs_the_agent(self):
        fake = FakeKronn()
        api = self.kronn(fake)
        out = self.run_script("duck_start.py", api=api, args=("none", "Le menu casse sur mobile " + "x" * 80 + "\nDétails : DM-1234"))
        (p1, body), (p2, run) = fake.posts
        self.assertEqual((p1, p2), ("/discussions", "/discussions/dd000001/run"))
        self.assertIsNone(body["project_id"])  # « none » : sans projet
        self.assertTrue(body["title"].startswith("🦆 Le menu casse sur mobile"))
        self.assertLessEqual(len(body["title"]), 72)
        self.assertNotIn("DM-1234", body["title"])  # première ligne seulement
        self.assertEqual((body["agent"], body["language"]), ("ClaudeCode", "fr"))
        self.assertTrue(body["initial_prompt"].startswith("Le menu casse sur mobile"))
        self.assertIn("Détails : DM-1234", body["initial_prompt"])
        self.assertIn("(Discussion ouverte depuis Le Bureau, par le canard.", body["initial_prompt"])
        self.assertIn("idempotency_key", run)
        self.assertEqual(out, {"discussion_id": "dd000001", "url": FIXTURE["kronn"]["ui"] + "#discussion-dd000001"})
        self.run_script("duck_start.py", api=api, args=("p1", "DM-42"))  # un projet : son id tel quel
        self.assertEqual(fake.posts[2][1]["project_id"], "p1")
        self.assertEqual(fake.posts[2][1]["title"], "🦆 DM-42")
        self.run_script("duck_start.py", api=api, args=("p1", "Long détail\nsur plusieurs lignes", "Panier qui ne se vide pas"))
        self.assertEqual(fake.posts[4][1]["title"], "🦆 Panier qui ne se vide pas")  # titre donné : le sujet reste le prompt
        self.assertTrue(fake.posts[4][1]["initial_prompt"].startswith("Long détail"))

    def test_duck_start_refuses_an_empty_topic(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "duck_start.py"), "none", "  "], capture_output=True, text=True,
                           env={"BUREAU_CONFIG": os.path.join(ROOT, "tests", "fixtures", "bureau.config.json"), "PATH": self.bin, **CLOCK})
        self.assertEqual(r.returncode, 1)
        self.assertIn("canard", r.stderr)

    def test_gate_message_is_read_from_the_run_detail(self):
        fake = FakeKronn()
        run = dict(run_of(950, steps=0), status="WaitingApproval",
                   step_results=[{"step_name": "gate", "status": "WaitingApproval", "output": "", "started_at": iso(1)}])
        fake.runs[AGENT_WF] = [run]
        fake.details[run["id"]] = [{"step_name": "gate", "status": "WaitingApproval", "output": "Nouveau plan : 36 sièges"}]
        gates = self.run_script("gates_snapshot.py", api=self.kronn(fake))
        self.assertEqual([g["message"] for g in gates["gates"]], ["Nouveau plan : 36 sièges"])
        # une ligne par décision (boutons directs de la page, #45) : Kronn y relit run_id et decision
        self.assertEqual(gates["grows"], [{"id": f"{run['id']}|{d}", "run": run["id"], "decision": d} for d in ("approve", "reject", "request_changes")])

    def fake_osascript(self):
        """Faux osascript : chaque appel ajoute ses arguments (une liste JSON) à osascript.calls."""
        log = os.path.join(self.tmp, "osascript.calls")
        path = os.path.join(self.bin, "osascript")
        with open(path, "w") as fh:
            fh.write(f"#!{sys.executable}\nimport json, sys\nwith open({log!r}, 'a') as f:\n    f.write(json.dumps(sys.argv[1:]) + '\\n')\n")
        os.chmod(path, 0o755)
        return lambda: [json.loads(x) for x in Path(log).read_text().splitlines()] if os.path.exists(log) else []

    # ---------- l'Œil (oeil_snapshot.py, cron office) ----------
    def oeil_gql(self, thread_by="jimh", at=10, pushed=30):
        """Réponse GraphQL de l'Œil : une de tes PR (fils, changements demandés, CI rouge, conflit) et trois relectures demandées
        (une vraie, une d'un bot, une avec skip-auto-review). pushed = minutes depuis ton dernier commit."""
        c = lambda who, m, typ="User", assoc="MEMBER", body="Le cache doit varier\nselon la langue": {"nodes": [{"author": {"login": who, "__typename": typ},  # noqa: E731
                                                                                                        "authorAssociation": assoc, "createdAt": iso(m), "body": body}]}
        commit = {"nodes": [{"commit": {"committedDate": iso(pushed + 5), "pushedDate": iso(pushed), "statusCheckRollup": {"state": "FAILURE"}}}]}
        mine = {"number": 2051, "title": "Fil d'Ariane", "url": "https://x/2051", "isDraft": False, "updatedAt": iso(5),
                "repository": {"nameWithOwner": "acme/site"}, "reviewDecision": "CHANGES_REQUESTED", "mergeable": "CONFLICTING", "commits": commit,
                "reviewThreads": {"nodes": [{"isResolved": False, "isOutdated": False, "comments": c(thread_by, at)},
                                            {"isResolved": False, "isOutdated": False, "comments": c("michaelscott", 3)},  # ton dernier mot : rien de neuf
                                            {"isResolved": True, "isOutdated": False, "comments": c("jimh", 2)},
                                            {"isResolved": False, "isOutdated": True, "comments": c("jimh", 2)},  # périmé
                                            {"isResolved": False, "isOutdated": False, "comments": c("inconnu", 2, assoc="NONE")},  # compte extérieur
                                            {"isResolved": False, "isOutdated": False, "comments": c("copilot", 1, "Bot")}]},
                "reviews": {"nodes": [{"author": {"login": "pambeesly"}, "submittedAt": iso(20), "body": "Deux points"},
                                      {"author": {"login": "angela"}, "submittedAt": iso(90), "body": "Ancien"}]}}
        ask = lambda n, who="dwight", typ="User", labels=(): {"number": n, "title": "Menu", "url": f"https://x/{n}", "isDraft": False, "updatedAt": iso(9),  # noqa: E731
                                                            "createdAt": iso(90), "repository": {"nameWithOwner": "other/api"}, "mergeable": "MERGEABLE",
                                                            "commits": {"nodes": [{"commit": {"committedDate": iso(95), "statusCheckRollup": None}}]},
                                                            "author": {"login": who, "__typename": typ}, "labels": {"nodes": [{"name": x} for x in labels]}}
        return json.dumps({"data": {"viewer": {"login": "michaelscott"}, "mine": {"nodes": [mine, {}]},
                                    "asked": {"nodes": [ask(16), ask(17, "dependabot[bot]", "Bot"), ask(18, labels=("skip-auto-review",))]}}})

    def test_oeil_reads_your_prs_and_the_reviews_asked_of_you(self):
        """L'Œil : tes PR de tout dépôt avec ce qui t'attend, et les relectures demandées à toi (ni bot, ni skip-auto-review)."""
        self.fake_gh({"api": {"graphql": self.oeil_gql()}})
        out = self.run_script("oeil_snapshot.py")
        self.assertEqual(out["me"], "michaelscott")
        (p,) = out["mine"]
        self.assertEqual((p["id"], p["review"], p["threads"], p["ci"], p["conflict"]), ("acme/site#2051", "changes", 1, "ko", True))
        self.assertEqual(p["last"], {"who": "jimh", "at": iso(10), "text": "Le cache doit varier", "k": "fil"})  # plus récent que la review
        self.assertEqual(out["asked"], [{"id": "other/api#16", "repo": "other/api", "n": 16, "title": "Menu", "url": "https://x/16", "draft": False,
                                         "ci": None, "conflict": False, "author": "dwight", "since": iso(90)}])
        self.assertEqual(out["warnings"], [])
        self.assertEqual(self.gh_calls(), 1)  # une seule requête par relevé
        self.assertIn("user-review-requested:@me", (Path(self.tmp) / "gh.json.calls").read_text())  # pas les demandes faites à une équipe

    def test_oeil_counts_only_what_still_waits(self):
        """Fils : ni périmés, ni d'un compte extérieur, ni d'un bot, ni ton dernier mot (règle de Corriger). Changements
        demandés : seulement une review plus récente que ton dernier commit (GitHub garde la décision après ta correction)."""
        self.fake_gh({"api": {"graphql": self.oeil_gql(pushed=10, at=40)}})  # ton dernier push date de 10 min : la review « changements demandés » (20 min) est d'avant
        (p,) = self.run_script("oeil_snapshot.py")["mine"]
        self.assertEqual((p["review"], p["threads"]), ("", 1))  # le fil reste (non résolu), la review est d'avant ton commit
        self.assertEqual(p["last"]["k"], "fil")

    def test_oeil_without_gh_publishes_empty_lists(self):
        """Sans gh : listes vides et un avertissement (#8), le run ne tombe pas."""
        out = self.run_script("oeil_snapshot.py")
        self.assertEqual((out["mine"], out["asked"]), ([], []))
        self.assertTrue(out["warnings"])

    def test_actions_prs_add_the_prs_the_eye_sees(self):
        """actions.prs : les PR de l'Œil (les tiennes, les relectures demandées) hors des dépôts suivis s'ajoutent, une
        seule fois chacune, pour que Corriger et Remettre à jour les trouvent."""
        fake = FakeKronn()
        team = {"people": [{"name": "Pam", "prs": [{"n": 16, "repo": "acme/web"}]}]}
        oeil = {"mine": [{"id": "Acme/Web#16", "repo": "Acme/Web", "n": 16}, {"id": "other/api#4", "repo": "other/api", "n": 4}],
                "asked": [{"id": "other/api#4", "repo": "other/api", "n": 4}, {"id": "x/y#9", "repo": "x/y", "n": 9}]}
        fake.datasets = [{"name": "team", "current": json.dumps(team)}, {"name": "oeil", "current": oeil}]
        out = self.run_script("actions_snapshot.py", api=self.kronn(fake), github={"repo": "acme/web"})
        self.assertEqual([x["id"] for x in out["prs"]], ["acme/web#16", "other/api#4", "x/y#9"])

    def test_gates_notify_the_mac_once_per_wait(self):
        """notify_mac : une notification par validation qui t'attend, une seule fois ; textes en arguments d'osascript."""
        calls = self.fake_osascript()
        fake = FakeKronn()
        run = dict(run_of(950, steps=0), status="WaitingApproval",
                   step_results=[{"step_name": "gate", "status": "WaitingApproval", "output": "## Publier la revue de #2016\ndétail", "started_at": iso(1)}])
        fake.runs[AGENT_WF] = [run]
        api = self.kronn(fake)
        self.run_script("gates_snapshot.py", api=api)
        self.assertEqual(calls(), [])  # sans le réglage : rien
        self.run_script("gates_snapshot.py", api=api, notify_mac=True)
        self.assertEqual(len(calls()), 1)
        text, title, sub = calls()[0][-3:]
        self.assertEqual((title, sub, text), ("Le Bureau · ✋ validation", "Revue de PR", "Publier la revue de #2016"))
        self.assertNotIn("2016", " ".join(calls()[0][:-3]))  # le message n'entre jamais dans le script AppleScript
        self.run_script("gates_snapshot.py", api=api, notify_mac=True)
        self.assertEqual(len(calls()), 1)  # déjà signalée : pas de deuxième notification
        # une question et une autre validation arrivent ensemble : une seule notification qui les compte
        fake.runs[AGENT_WF].append(dict(run, id="00000951-0000-4000-8000-000000000000"))
        fake.discussions.append({"id": "a1", "title": "Audit du dépôt", "agent": "ClaudeCode", "updated_at": iso(3), "created_at": iso(9), "pending_question_count": 1})
        fake.questions = {"a1": [{"id": "q1", "question": "On fusionne ?", "options": [], "items": [], "state": "pending", "created_at": iso(3)}]}
        out = self.run_script("gates_snapshot.py", api=self.kronn(fake), notify_mac=True)
        self.assertEqual(len(calls()), 2)
        self.assertEqual(calls()[1][-2], "Le Bureau · ✋ 2 décisions t'attendent")
        self.assertEqual(out["warnings"], [])

    def test_standup_since_format(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "standup_since.py")], capture_output=True, text=True,
                           env={"BUREAU_CONFIG": os.path.join(ROOT, "tests", "fixtures", "bureau.config.json"), "PATH": self.bin})
        self.assertRegex(r.stdout, r"^\d{4}/\d{2}/\d{2} 09:40$")


    # ---------- plan partagé (workflow « Le Bureau · plan ») ----------
    PLAN = json.loads(Path(os.path.join(ROOT, "layouts", "exemple-startup.json")).read_text())

    def test_layout_save_publishes_a_valid_plan_with_a_summary(self):
        fake = FakeKronn()
        fake.datasets = [{"name": "layout", "current": {"layout": dict(self.PLAN, zones={"equipe": ["I1"]})}}]
        r = self.run_raw("layout_save.py", "```json\n" + json.dumps(dict(self.PLAN, zones={"equipe": ["I2"], "agents": ["I3"]})) + "\n```",
                         api=self.kronn(fake))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["layout"]["id"], "exemple-startup")
        self.assertIn("36 sièges", r.stderr)  # résumé lu par le boss dans la gate
        self.assertIn("zones : agents I3; equipe I2", r.stderr)
        self.assertIn("avant equipe I1", r.stderr)

    def test_layout_save_refuses_an_invalid_plan(self):
        r = self.run_raw("layout_save.py", json.dumps(dict(self.PLAN, exit=[5, 5])))
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, "")  # rien à publier
        self.assertIn("Plan refusé", r.stderr)
        self.assertIn("exit", r.stderr)
        self.assertEqual(self.run_raw("layout_save.py", "pas du json").returncode, 1)

    def test_layout_save_back_to_embedded_plan(self):
        """« defaut » : revenir au plan intégré à la page ; le boss lit si ça change quelque chose."""
        r = self.run_raw("layout_save.py", "defaut")  # Kronn injoignable : publié quand même, message prudent
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIsNone(json.loads(r.stdout)["layout"])
        self.assertIn("il remplace le plan partagé, s'il y en a un", r.stderr)
        fake = FakeKronn()
        fake.datasets = [{"name": "layout", "current": {"layout": None}}]
        self.assertIn("c'est déjà le plan en place : valider ou rejeter ne change rien", self.run_raw("layout_save.py", "defaut", api=self.kronn(fake)).stderr)
        fake.datasets = [{"name": "layout", "current": {"layout": dict(self.PLAN, name="Plateau web")}}]
        self.assertIn("il remplace le plan partagé « Plateau web »", self.run_raw("layout_save.py", "defaut", api=self.kronn(fake)).stderr)


    def test_actions_flat_tickets_and_prs_from_the_team_dataset(self):
        """Dataset actions : tickets et PR à plat (les cartes d'action de Kronn y relisent la clé ou le n° de PR) ;
        la PR d'un ticket = la PR prête qui cite sa clé, plutôt qu'un brouillon ; dataset team en texte JSON."""
        fake = FakeKronn()
        team = {"people": [{"name": "Pam", "tickets": [{"key": "DM-1", "cat": "review"}, {"key": "DM-2", "cat": "todo"}],
                            "prs": [{"n": 7, "keys": ["DM-1"], "draft": True}, {"n": 5, "keys": ["DM-1"]}]}],
                "unassigned": [{"key": "DM-3", "cat": "deploy"}], "other_prs": [{"n": 9, "keys": []}]}
        fake.datasets = [{"name": "team", "current": json.dumps(team)}]
        out = self.run_script("actions_snapshot.py", api=self.kronn(fake), github={"repo": "acme/web"})
        self.assertEqual(out["tickets"], [{"key": "DM-1", "cat": "review", "pr": "5"}, {"key": "DM-2", "cat": "todo", "pr": ""},
                                          {"key": "DM-3", "cat": "deploy", "pr": ""}])
        self.assertEqual(out["prs"], [{"id": "acme/web#7", "n": "7", "repo": "acme/web"}, {"id": "acme/web#5", "n": "5", "repo": "acme/web"},
                                      {"id": "acme/web#9", "n": "9", "repo": "acme/web"}])  # ancien dataset team sans repo : le principal
        self.assertEqual(self.run_script("actions_snapshot.py")["tickets"], [])  # Kronn injoignable : listes vides


    # ---------- contrat crons -> page (KT-57) ----------
    def fresh_kronn(self, fake):
        """Un faux Kronn par script (le précédent est arrêté) : chaque cron lit l'API comme dans Kronn."""
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
            self.srv = None
        return self.kronn(fake)

    def cron_outputs(self):
        """La sortie de chaque script qui écrit un dataset de la page, comme l'écrit son modèle (workflows/templates)."""
        out = {
            "office": self.run_script("office_snapshot.py", api=self.fresh_kronn(FakeKronn())),
            "live": self.run_script("live_snapshot.py", api=self.fresh_kronn(FakeKronn())),
            "gates": self.run_script("gates_snapshot.py", api=self.fresh_kronn(FakeKronn())),
            "payroll": self.run_script("payroll_snapshot.py", api=self.fresh_kronn(FakeKronn())),
            "team": self.run_script("team_shape.py", self.team_input()),
            "duck": self.run_script("duck_snapshot.py", {"sprint": None, "velocity": None, "reopens": None}, api=self.fresh_kronn(FakeKronn())),
            "gitfut": self.run_script("gitfut_snapshot.py", gitfut={"p_pam": "Pam"}, gitfut_base="http://127.0.0.1:9",
                                      wiki_posters=[], wiki_base="http://127.0.0.1:9"),
            "statuts": self.run_script("statuts_snapshot.py", statuts=[]),  # sans réseau : la forme, pas les pages de statut
        }
        self.fake_gh({"api": {"graphql": self.oeil_gql()}})
        out["oeil"] = self.run_script("oeil_snapshot.py")
        fake, _, _ = self.boss_pages()
        out["bosspages"] = self.run_script("pages_snapshot.py", api=self.fresh_kronn(fake), boss_pages=["pa"], chrome=False)
        fake = FakeKronn()
        fake.datasets = [{"name": "team", "current": json.dumps(out["team"])}]
        out["actions"] = self.run_script("actions_snapshot.py", api=self.fresh_kronn(fake), github={"repo": "acme/web"})
        paris = NOW.astimezone(ZoneInfo("Europe/Paris")).date()
        mon = paris - timedelta(days=paris.weekday())
        serial = lambda d: (d - datetime(1899, 12, 30).date()).days  # noqa: E731
        sheet = [["numero jour semaine", ""] + [""] * 5, ["férié", ""] + [False] * 5,
                 ["Nom Prénom", "Total travaillé"] + [serial(mon + timedelta(days=i)) for i in range(5)],
                 ["Beesly Pam", 20, "D", "C", "", "AM", "M"], ["", "", "T", "", "", "", ""]]
        out["absences"] = self.run_script("absences_snapshot.py", stdin={"now": sheet, "next": None}, planning_names={"p_pam": "Pam Beesly"})
        code = "BUREAU1:" + __import__("base64").b64encode(json.dumps({"k": "p_pam", "n": "Pamela", "l": None, "at": 1}).encode()).decode()
        r = self.run_raw("avatar_save.py", code, api=self.fresh_kronn(FakeKronn()))
        self.assertEqual(r.returncode, 0, r.stderr)
        out["avatars"] = json.loads(r.stdout)
        r = self.run_raw("agent_save.py", self.agent_code(op="add", k="a_clark", n="Clark", wf=["e5ce6732"], seat=None, at=1),
                         api=self.fresh_kronn(FakeKronn()))
        self.assertEqual(r.returncode, 0, r.stderr)
        out["agents"] = json.loads(r.stdout)
        r = self.run_raw("layout_save.py", json.dumps(dict(self.PLAN)), api=self.fresh_kronn(FakeKronn()))
        self.assertEqual(r.returncode, 0, r.stderr)
        out["layout"] = json.loads(r.stdout)
        return out

    def test_contract_page_reads_every_cron_output(self):
        """Ce qu'écrit chaque cron, la page sait le lire : chaque readXxx accepte son dataset, en texte JSON comme en
        objet, et la page démarre sur ces seules données (sans démo). Un champ renommé d'un côté seulement casse ici."""
        outputs = self.cron_outputs()
        self.assertEqual(sorted(outputs), sorted(["office", "live", "gates", "payroll", "team", "duck", "gitfut", "bosspages",
                                                  "actions", "absences", "avatars", "agents", "layout", "statuts", "oeil"]))  # tous les datasets de la page
        path = os.path.join(self.tmp, "outputs.json")
        with open(path, "w") as fh:
            json.dump(outputs, fh)
        r = subprocess.run(["node", os.path.join(ROOT, "tests", "helpers", "contract.js"), path], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        res = json.loads(r.stdout)
        for form, readers in res.items():
            bad = {k: v for k, v in readers.items() if v is not True}
            self.assertEqual(bad, {}, f"dataset en {form} : lecteurs qui refusent la sortie de leur cron")
            self.assertGreaterEqual(len(readers), 19, form)  # démarrage + 17 lecteurs + avertissements (#8)
        # au moins un cron du contrat publie un avertissement (cartes GitFut injoignables) : le contrôle a de quoi lire
        self.assertTrue(outputs["gitfut"]["warnings"])

def pil_python():
    """Un Python qui a Pillow : celui des tests, sinon celui du venv du dépôt ; None sinon."""
    for py in (sys.executable, os.path.join(ROOT, ".venv", "bin", "python")):
        if os.path.exists(py) and subprocess.run([py, "-c", "import PIL"], capture_output=True).returncode == 0:
            return py
    return None


class JpegTest(unittest.TestCase):
    """jpeg() du socle : Pillow dans le processus, sinon le Python du venv du dépôt (cas de Kronn : python3 du système)."""
    CODE = ("import sys; sys.path.insert(0, {wf!r}); from _lib import jpeg; "
            "print(jpeg({src!r}, {out!r}, crop=(78, 30, 380, 580), fit=300))")

    def setUp(self):
        self.pil = pil_python()
        if not self.pil:
            self.skipTest("Pillow absent (python3 -m venv .venv && .venv/bin/pip install pillow)")
        self.tmp = tempfile.mkdtemp()
        self.cfg = os.path.join(self.tmp, "bureau.config.json")
        Path(self.cfg).write_text(json.dumps({**FIXTURE, "root": ROOT}))
        self.src, self.out = os.path.join(self.tmp, "og.png"), os.path.join(self.tmp, "card.jpg")
        subprocess.run([self.pil, "-c", f"from PIL import Image; Image.new('RGB', (1200, 630), (10, 20, 60)).save({self.src!r})"], check=True)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def convert(self, python):
        code = self.CODE.format(wf=os.path.join(ROOT, "workflows"), src=self.src, out=self.out)
        r = subprocess.run([python, "-c", code], capture_output=True, text=True, timeout=60,
                           env={"BUREAU_CONFIG": self.cfg, "PATH": "/usr/bin:/bin", "HOME": self.tmp})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "True")
        fmt, w, h = subprocess.run([self.pil, "-c", f"from PIL import Image; im = Image.open({self.out!r}); print(im.format, *im.size)"],
                                   capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual((fmt, max(int(w), int(h))), ("JPEG", 300))
        self.assertAlmostEqual(int(w) / int(h), 380 / 580, places=2)  # la carte recadrée, pas l'image entière

    def test_with_pillow(self):
        self.convert(self.pil)

    def test_system_python_without_pillow_uses_the_repo_venv(self):
        py = "/usr/bin/python3"
        if not os.path.exists(os.path.join(ROOT, ".venv", "bin", "python")) or not os.path.exists(py) or \
                subprocess.run([py, "-c", "import PIL"], capture_output=True).returncode == 0:
            self.skipTest("il faut un python3 système sans Pillow et le venv du dépôt")
        self.convert(py)


if __name__ == "__main__":
    unittest.main()
