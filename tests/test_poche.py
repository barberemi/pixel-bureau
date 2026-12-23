"""Bureau de poche (python3 -m unittest tests/test_poche.py) : commandes signées, haut de carte des gates, état et
catalogue sous la limite de ntfy, puis workflows/poche.py lancé comme dans Kronn contre un faux Kronn et un faux ntfy."""
import json, os, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "workflows"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
os.environ.setdefault("BUREAU_CONFIG", os.path.join(ROOT, "tests", "fixtures", "bureau.config.json"))
import _poche  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "tools"))
import poche_icone  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402
from test_scripts import CLOCK, FIXTURE, NOW, FakeKronn, iso, serve  # noqa: E402

SECRET = "s3cr3t-de-test"
DWIGHT_WF = "0c20b83e-0000-4000-8000-000000000001"  # préfixe d'un workflow de Dwight (fixture)
RUN = "11111111-2222-4333-8444-555555555555"
GREEN = """🟢 PRÊT · PR #412
Approuve : 0 bloquant, 2 remarques facultatives.
◦ ✓ CI verte · ⚠ 1 fichier sans test

▶ Poster la revue ?
  ✅ Approuver : postée sous ton nom

── L'essentiel ──
💬 header.js : nom de variable
💬 styles.css : couleur en dur
💬 page.js : test manquant
💬 api.js : timeout
+ 2 autre(s), dans les détails

── Détails ──
du texte"""


class CommandTest(unittest.TestCase):
    def test_signed_command_is_accepted_once(self):
        cmd = _poche.command(SECRET, "gate", {"run": RUN, "d": "approve"}, 1000, 600)
        self.assertIsNone(_poche.verify(SECRET, cmd, 1000, {}))
        self.assertEqual(_poche.verify(SECRET, cmd, 1000, {cmd["n"]: cmd["exp"]}), "déjà reçue")

    def test_forged_expired_or_unknown_commands_are_refused(self):
        cmd = _poche.command(SECRET, "gate", {"run": RUN, "d": "approve"}, 1000, 600)
        self.assertEqual(_poche.verify("autre-secret", cmd, 1000, {}), "signature fausse")
        self.assertEqual(_poche.verify(SECRET, dict(cmd, a={"run": RUN, "d": "reject"}), 1000, {}), "signature fausse")
        self.assertEqual(_poche.verify(SECRET, cmd, 1700, {}), "expirée")
        far = _poche.command(SECRET, "gate", {}, 1000, 30 * 86400)
        self.assertEqual(_poche.verify(SECRET, far, 1000, {}), "expiration trop lointaine")
        odd = _poche.command(SECRET, "rm", {}, 1000, 60)
        self.assertEqual(_poche.verify(SECRET, odd, 1000, {}), "commande inconnue")
        self.assertEqual(_poche.verify(SECRET, "texte", 1000, {}), "pas une commande signée")

    def test_canonical_text_matches_the_app(self):
        """L'appli signe JSON.stringify des clés triées, sans échapper l'unicode : même texte ici."""
        self.assertEqual(_poche.canon({"b": 1, "a": {"é": "✅", "c": [1, "x"]}}), '{"a":{"c":[1,"x"],"é":"✅"},"b":1}')
        # même signature recalculée par l'appli (tests/poche.test.js) : les deux côtés s'entendent
        self.assertEqual(_poche.signature("k", {"c": "stop", "a": {"run": "r", "m": "é✅"}, "exp": 5, "n": "abcdefgh"}),
                         "1ed7a68fd58a80401ccb0666f9007a1c631f2cc3ee4efc5241c907535a36d99f")


class CardTest(unittest.TestCase):
    def test_card_top(self):
        c = _poche.card(GREEN)
        self.assertEqual((c["p"], c["ref"]), ("vert", "PR #412"))
        self.assertEqual(c["ver"], "Approuve : 0 bloquant, 2 remarques facultatives.")
        self.assertEqual(c["ess"], ["💬 header.js : nom de variable", "💬 styles.css : couleur en dur", "💬 page.js : test manquant"])

    def test_free_text_gate_has_no_light(self):
        c = _poche.card("## Valider le plan ?\nDétails…")
        self.assertIsNone(c["p"])
        self.assertEqual(c["ver"], "Valider le plan ?")
        self.assertEqual(c["txt"], "Détails…")  # la suite du texte : de quoi décider depuis le téléphone
        long = _poche.card("Règles ?\n\n\n\nGarder : " + "x" * 3000)
        self.assertEqual(long["txt"][:12], "Garder : xxx")
        self.assertLessEqual(len(long["txt"]), _poche.TXT_MAX + 1)
        self.assertNotIn("txt", _poche.card("Une seule ligne"))
        self.assertEqual(_poche.light("🔴 RISQUÉ · MEP"), "rouge")


class StateTest(unittest.TestCase):
    def ags(self):
        return _poche.agents(FIXTURE["agents"], {"a_tom": {"name": "Tom", "wf": ["deadbeef"], "sprite": "../x"}, "pirate": {"wf": ["x"]}})

    def test_agents_from_config_and_page(self):
        ags = self.ags()
        self.assertEqual(ags[0]["k"], "dwight")
        self.assertEqual(next(a for a in ags if a["k"] == "palpatine")["s"], "palpatine")
        tom = ags[-1]
        self.assertEqual((tom["k"], tom["s"]), ("a_tom", "temp"))  # un dessin au nom douteux ne devient pas un chemin
        self.assertNotIn("pirate", [a["k"] for a in ags])

    def test_statuses(self):
        ags = self.ags()
        wfs = [{"id": DWIGHT_WF, "name": "Revue", "last_run": {"id": "r1", "status": "Running", "started_at": iso(3)}},
               {"id": "9d26248e-0000", "name": "Veille", "last_run": {"status": "Failed", "started_at": iso(9), "finished_at": iso(8)}},
               {"id": "181cf6e5-0000", "name": "Perf", "last_run": {"status": "Success", "started_at": iso(9)}}]
        st = {s["k"]: s for s in _poche.statuses(ags, wfs, [{"wf": "ea46f49f-0000"}])}
        self.assertEqual(st["dwight"]["st"], "run")
        self.assertEqual(st["dwight"]["run"]["id"], "r1")
        self.assertEqual(st["jim"]["st"], "fail")
        self.assertEqual(st["stanley"]["st"], "idle")
        self.assertEqual(st["phyllis"]["st"], "wait")
        yesterday = {s["k"]: s for s in _poche.statuses(ags, wfs, [], since=iso(7))}  # l'échec est d'avant minuit
        self.assertEqual(yesterday["jim"]["st"], "idle")

    def test_running_agent_tells_its_step_and_ticket(self):
        wfs = [{"id": DWIGHT_WF, "name": "MEP", "step_count": 20, "last_run": {"id": "r1", "status": "Running", "started_at": iso(3)}}]
        live = {"r1": {"run": "r1", "steps": [{"n": "a"}] * 6 + [{"n": "Attendre la CI"}], "vars": {"jira_ticket_key": "AB-123"}}}
        run = next(s for s in _poche.statuses(self.ags(), wfs, [], live=live) if s["k"] == "dwight")["run"]
        self.assertEqual((run["x"], run["of"], run["sn"], run["tk"]), (7, 20, "Attendre la CI", "AB-123"))
        pr = {"r1": {"run": "r1", "steps": [], "vars": {"pr": "2081"}}}
        run = next(s for s in _poche.statuses(self.ags(), wfs, [], live=pr) if s["k"] == "dwight")["run"]
        self.assertEqual(run["tk"], "PR #2081")
        self.assertNotIn("x", run)  # sans étape connue : pas de x/of

    def test_journal_of_the_day(self):
        runs = [{"run": "r1", "wf": DWIGHT_WF, "wf_name": "MEP", "status": "Running", "start": iso(1)},
                {"run": "r1", "wf": DWIGHT_WF, "wf_name": "MEP", "status": "Success", "start": iso(1)},  # office, plus vieux : ignoré
                {"run": "r2", "wf": DWIGHT_WF, "wf_name": "MEP", "status": "Failed", "start": iso(5)},
                {"run": "r3", "wf": DWIGHT_WF, "wf_name": "Étape", "status": "Success", "start": iso(2), "parent": "r1"},  # sous-run
                {"run": "r4", "wf": "622338c5-x", "wf_name": "office", "status": "Success", "start": iso(2)},  # sans agent
                {"run": "r5", "wf": DWIGHT_WF, "wf_name": "Hier", "status": "Success", "start": iso(30)}]
        j = _poche.journal(self.ags(), runs, since=iso(10), me=[{"h": iso(3), "n": "✅ Oui · PR #1"}, {"h": iso(40), "n": "vieux"}])
        self.assertEqual([(e["a"], e["s"]) for e in j["ev"]], [("dwight", "run"), ("boss", "me"), ("dwight", "ko")])
        self.assertEqual(j["n"], {"runs": 2, "ok": 0, "ko": 1, "me": 1})
        self.assertEqual(len(_poche.journal(self.ags(), [dict(runs[0], run=f"x{i}") for i in range(30)], n=15)["ev"]), 15)

    def test_journal_tells_where_a_run_failed_and_shows_the_sandman(self):
        runs = [{"run": "r1", "wf": DWIGHT_WF, "wf_name": "Revue", "status": "Failed", "start": iso(20), "end": iso(8),
                 "steps": [{"n": "lire", "s": "Success"}, {"n": "tests", "s": "Failed"}]},
                {"run": "r2", "wf": "bbbb0000-x", "wf_name": "Le Bureau · mémoire du soir", "status": "Success", "start": iso(5)}]
        ev = _poche.journal(self.ags(), runs)["ev"]
        self.assertEqual([e["a"] for e in ev], ["marchand", "dwight"])
        self.assertEqual((ev[1]["e"], ev[1]["m"], ev[1]["w"]), ("tests", 12, DWIGHT_WF[:8]))
        self.assertNotIn("e", ev[0])

    def test_programme_of_the_agents_crons(self):
        paris = ZoneInfo("Europe/Paris")
        mid = int(datetime(2026, 12, 23, tzinfo=paris).timestamp())  # un mercredi
        cr = [{"wf": DWIGHT_WF, "name": "Revue", "schedule": "30 7,10 * * 1-5"},  # en UTC : 8 h 30 et 11 h 30 à Paris
              {"wf": "bbbb0000-x", "name": "Le Bureau · mémoire du soir", "schedule": "0 22 * * 1-5", "loc": True},
              {"wf": "9d26248e-0001", "name": "Toutes les minutes", "schedule": "*/10 * * * *"},  # trop fréquent : pas d'heure
              {"wf": "181cf6e5-0001", "name": "Illisible", "schedule": "0 9 * * MON"},
              {"wf": "cccc0000-x", "name": "Sans personnage", "schedule": "0 9 * * *"}]
        p = _poche.programme(self.ags(), cr, mid, paris)
        self.assertEqual([(c["a"], c["d"]) for c in p["c"]], [("dwight", "12345"), ("marchand", "12345")])
        self.assertEqual(p["c"][0]["at"][:3], [510, 690, 510 + 1440])
        self.assertEqual(p["c"][1]["at"][0], 22 * 60)
        self.assertEqual(p["c"][1]["at"][3], 5 * 1440 + 22 * 60)  # après vendredi, lundi
        many = [dict(cr[0], schedule="0 6-17 * * *", name="x" * 50) for _ in range(20)]
        self.assertLessEqual(len(_poche.canon(_poche.programme(self.ags(), many, mid, paris)).encode()), _poche.MAX_BYTES)

    def test_cron_fields_read_like_the_page(self):
        self.assertEqual(_poche.cron_values("8-59/15", 0, 59), {8, 23, 38, 53})
        self.assertEqual(_poche.cron_values("*/20", 0, 59), {0, 20, 40})
        self.assertEqual(_poche.cron_values("7,10", 0, 23), {7, 10})
        sunday = _poche.passages("0 9 * * 7", timezone.utc, 1798156800, 8)  # 7 est aussi dimanche
        self.assertEqual([datetime.fromtimestamp(t, timezone.utc).isoweekday() for t in sunday], [7])

    def test_starts_of_the_programme_only(self):
        wfs = [{"id": DWIGHT_WF, "last_run": {"started_at": "2026-12-23T07:43:56.456961Z"}}, {"id": "autre000-1", "last_run": {"started_at": iso(1)}}]
        self.assertEqual(_poche.starts(wfs, {"c": [{"w": DWIGHT_WF[:8]}]}), {DWIGHT_WF[:8]: 1798011836})

    def test_gate_without_agent_goes_to_its_character(self):
        gates = {"gates": [{"run": "r1", "wf": "aaaa0000-x", "wf_name": "Le Bureau · règles du courrier", "message": "📮 Règles ?\nGarder : a"},
                           {"run": "r2", "wf": "bbbb0000-x", "wf_name": "Le Bureau · mémoire du soir", "message": "Leçon ?"},
                           {"run": "r3", "wf": "cccc0000-x", "wf_name": "Un workflow à moi", "message": "Ok ?"}]}
        st = _poche.state(self.ags(), [], gates, False)
        self.assertEqual([g["a"] for g in st["gates"]], ["facteur", "marchand", "boss"])

    def test_catalogue_by_agent(self):
        gd = {"workflows": [{"wf": DWIGHT_WF, "name": "Revue"}, {"wf": "622338c5-x", "name": "office", "bureau": "office"}],
              "launchable": [{"wf": "9d26248e-0001", "name": "Veille ciblée", "vars": [{"name": "sujet", "label": "Sujet", "required": True}]}]}
        cat = {a["k"]: a for a in _poche.catalogue(self.ags(), gd)["agents"]}
        self.assertEqual(cat["dwight"]["w"], [{"id": DWIGHT_WF, "n": "Revue"}])
        self.assertEqual(cat["jim"]["w"][0]["v"], [{"name": "sujet", "label": "Sujet", "req": 1}])

    def test_catalogue_keeps_the_bureau_crons_an_agent_plays(self):
        """Hank (failles) et Angela (temps passé IA) incarnent un cron du Bureau : lançable, comme sur la page ; un cron
        sans agent (live, courrier) n'apparaît chez personne."""
        ags = _poche.agents([{"key": "hank", "name": "Hank", "wf": ["0c89f8c9"]}, {"key": "angela", "name": "Angela", "wf": ["8fe43539"]}], {})
        gd = {"workflows": [{"wf": "0c89f8c9-x", "name": "Failles", "bureau": "cve"}, {"wf": "8fe43539-x", "name": "Temps IA", "bureau": "temps_ia"},
                            {"wf": "d1128ffe-x", "name": "Live", "bureau": "live"}]}
        self.assertEqual([(a["k"], a["w"]) for a in _poche.catalogue(ags, gd)["agents"]],
                         [("hank", [{"id": "0c89f8c9-x", "n": "Failles"}]), ("angela", [{"id": "8fe43539-x", "n": "Temps IA"}])])

    def test_big_catalogue_goes_in_parts_without_cutting_forms(self):
        """Quatorze agents aux formulaires complets (listes de projets…) : plusieurs messages, aucun « trop »."""
        form = [{"name": f"v{i}", "label": "Projet " * 5, "options": [{"value": f"o{j}", "label": "Option " * 4} for j in range(10)]} for i in range(3)]
        cat = {"t": "catalogue", "agents": [{"k": f"a{i}", "n": "Agent", "r": "rôle", "s": "temp", "w": [{"id": f"wf{i}", "n": "Lancer", "v": form}]} for i in range(14)]}
        ps = _poche.parts(cat)
        self.assertGreater(len(ps), 1)
        self.assertTrue(all(len(_poche.canon(p).encode()) <= _poche.MAX_BYTES - 40 for p in ps))
        self.assertEqual([a for p in ps for a in p["agents"]], cat["agents"])
        self.assertEqual({(p["id"], p["of"]) for p in ps}, {(ps[0]["id"], len(ps))})
        self.assertEqual([p["p"] for p in ps], list(range(len(ps))))

    def test_big_state_fits_in_one_ntfy_message(self):
        gd = {"gates": [{"run": f"r{i}", "wf": DWIGHT_WF, "gate": "g", "wf_name": "Revue " + "x" * 50, "message": GREEN} for i in range(40)],
              "questions": [{"id": f"q{i}", "title": "t" * 60, "question": "q" * 300, "options": [{"id": "a", "label": "A"}]} for i in range(20)]}
        st = _poche.fit(_poche.state(self.ags(), [], gd, False))
        self.assertLessEqual(len(_poche.canon(st).encode()), _poche.MAX_BYTES)
        self.assertEqual(st.get("cut"), 1)
        self.assertGreaterEqual(len(st["gates"]), 1)


class AvatarsTest(unittest.TestCase):
    def test_every_common_recipe_has_its_head(self):
        """Une tête par recette de sprites/cast.json (tools/poche_avatars.py) et les deux icônes de l'appli."""
        with open(os.path.join(ROOT, "sprites", "cast.json"), encoding="utf-8") as f:
            keys = list(json.load(f))
        missing = [k for k in keys if not os.path.isfile(os.path.join(ROOT, "poche", "avatars", k + ".png"))]
        self.assertEqual(missing, [], "à refaire : .venv/bin/python tools/poche_avatars.py")
        for size in (192, 512):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "poche", f"icon-{size}.png")))


class IconeTest(unittest.TestCase):
    """Icône de l'écran d'accueil (tools/poche_icone.py) : composée sans Pillow, à chaque publication du cron."""
    RED = (200, 30, 30, 255)

    def sheet(self):
        clear = (0, 0, 0, 0)
        rows = [[clear] * 64 for _ in range(192)]
        for y in range(128 + 8, 128 + 60):  # le personnage de face : rangée 2, image 0
            for x in range(26, 38):
                rows[y][x] = self.RED
        return poche_icone.encode(rows)

    def test_label_fits_the_top(self):
        self.assertEqual(poche_icone.label("Équipe Web"), "EQUIPE WEB")
        self.assertEqual(poche_icone.label(None), "LE BUREAU")
        self.assertEqual(poche_icone.label("Atelier Lumière & Fils 2026"), "ATELIER")
        self.assertEqual(poche_icone.label("Anticonstitutionnellement"), "ANTICONSTITUTI")

    def test_boss_bust_outlined_in_white(self):
        png = poche_icone.icon("Équipe", self.sheet())
        w, h, rows = poche_icone.decode(png)
        flat = {p for r in rows for p in r}
        self.assertEqual((w, h), (64, 64))
        self.assertIn(self.RED, flat)
        self.assertIn(poche_icone.WHITE, flat)
        self.assertLess(len(png), 1500)  # un message ntfy, en base64, avec le reste de l'état
        red = [y for y, r in enumerate(rows) for p in r if p == self.RED]
        self.assertEqual(max(red) - min(red) + 1, poche_icone.BUST)  # le buste, pas le corps entier

    def test_without_a_readable_sheet_the_name_alone(self):
        for sheet in (None, b"pas un png", poche_icone.encode([[(0, 0, 0, 0)] * 64] * 64)):
            _, _, rows = poche_icone.decode(poche_icone.icon("Équipe", sheet))
            self.assertNotIn(poche_icone.WHITE, {p for r in rows for p in r})

    def test_page_names_used_to_draw_the_heads_still_exist(self):
        """tools/poche_tetes.py dessine chaque agent avec les fonctions de la page : un renommage la casserait sans bruit."""
        import re
        import poche_tetes
        src = ""
        for f in sorted(os.listdir(os.path.join(ROOT, "page", "src"))):
            if f.endswith(".js"):
                with open(os.path.join(ROOT, "page", "src", f), encoding="utf-8") as fh:
                    src += fh.read()
        for name in ("spriteOf", "ready", "mtKit", "drawGear", "atIsLauncher", "METIERS", "byKey", "sel", "ctx", "CFG"):
            self.assertIn(name, poche_tetes.JS)
            self.assertTrue(re.search(r"function " + name + r"\b|\b" + name + r"\s*=[^=]", src), name + " : plus défini par la page")
        self.assertTrue(re.search(r"let ctx\b", src), "ctx doit rester réassignable (let)")
        self.assertTrue(re.search(r"let [^;]*\bsel\b|let sel\b", src), "sel doit rester réassignable (let)")

    def test_the_cron_script_carries_the_heads_of_its_agents(self):
        import templates
        import poche_tetes
        keep = poche_tetes.cached
        poche_tetes.cached = lambda: {"dwight": "iVBORaaa", "inconnu": "iVBORbbb"}
        try:
            code = templates.script_code("workflows/poche.py", dict(FIXTURE, poche={"topic": "t", "secret": "s"}))
        finally:
            poche_tetes.cached = keep
        self.assertIn('"poche_heads": {"dwight": "iVBORaaa"}', code)

    def test_the_cron_script_carries_the_icon(self):
        import templates
        code = templates.script_code("workflows/poche.py", dict(FIXTURE, poche={"topic": "t", "secret": "s"}))
        self.assertIn('"poche_icon": "iVBOR', code)


class FakeNtfy:
    def __init__(self):
        self.posts, self.replies, self.polls = [], [], []

    def serve(self):
        fake = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                fake.posts.append(json.loads(self.rfile.read(int(self.headers.get("content-length") or 0))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"id":"x"}')

            def do_GET(self):
                u = urlparse(self.path)
                fake.polls.append((u.path, parse_qs(u.query)))
                lines = [json.dumps({"id": f"m{i}", "event": "message", "message": m}) for i, m in enumerate(fake.replies)]
                self.send_response(200)
                self.end_headers()
                self.wfile.write(("\n".join(lines) + "\n").encode())

            def log_message(self, *a):
                pass
        srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return srv


class Kronn(FakeKronn):
    def post(self, path, body):
        p = urlparse(path).path.removeprefix("/api")
        if p.endswith("/decide") or p.endswith("/cancel"):
            self.posts.append((p, body))
            return {"new_status": "Running"}
        if p.endswith("/summarize") or p.endswith("/worktree-unlock"):  # 💬 gate du plan discutée (_discussion.py)
            self.posts.append((p, body))
            return {"summary": "un seul lot"} if p.endswith("/summarize") else None
        return super().post(path, body)


class PocheScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.kr, self.nt = Kronn(), FakeNtfy()
        self.ksrv, self.nsrv = serve(self.kr), self.nt.serve()
        self.base = f"http://127.0.0.1:{self.nsrv.server_address[1]}"

    def tearDown(self):
        for s in (self.ksrv, self.nsrv):
            s.shutdown()
            s.server_close()
        shutil.rmtree(self.tmp)

    def gates(self, message=GREEN):
        self.kr.datasets = [{"name": "gates", "current": {"gates": [{"run": RUN, "wf": DWIGHT_WF, "wf_name": "Revue de PR", "gate": "gate",
                                                                    "message": message, "since": iso(4)}],
                                                         "questions": [], "qrows": [], "workflows": [], "launchable": []}}]

    def run_poche(self, poche=True, delay=0, icon=None, heads=None, clock=None):
        cfg = dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=f"http://127.0.0.1:{self.ksrv.server_address[1]}/api"))
        if icon:
            cfg["poche_icon"] = icon
        if heads:
            cfg["poche_heads"] = heads
        if poche:
            cfg["poche"] = {"ntfy": self.base, "topic": "bureau-test", "secret": SECRET, "app": "https://ex.github.io/b/poche/", "delay": delay}
        path = os.path.join(self.tmp, "bureau.config.json")
        with open(path, "w") as fh:
            json.dump(cfg, fh)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "poche.py")], capture_output=True, text=True, timeout=60,
                           env={"BUREAU_CONFIG": path, "HOME": self.tmp, "PATH": os.environ.get("PATH", ""), **CLOCK,
                                **({"BUREAU_TEST_NOW": clock} if clock else {})})
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.stderr = r.stderr
        return json.loads(r.stdout)

    def notifs(self):
        return [m for m in self.nt.posts if m["topic"] == "bureau-test"]

    def discussed(self, writing):
        self.gates()
        self.kr.datasets[0]["current"]["gates"][0]["disc"] = {"id": "d9", "n": 2, "last": iso(1), "writing": writing}
        self.kr.disc_details["d9"] = {"id": "d9", "awaiting_agent": writing, "messages": [
            {"role": "User", "channel": "main", "content": "pourquoi ?"}, {"role": "Agent", "channel": "main", "content": "parce que"}]}
        self.run_poche()
        self.nt.replies.append(self.notifs()[0]["actions"][0]["body"])  # ✅ Oui depuis le téléphone
        return self.run_poche()

    def test_a_discussed_plan_gate_carries_its_discussion_from_the_phone(self):
        """💬 Comme sur la page (gate_decide.py) : Oui depuis le téléphone emporte « Ce qu'on s'est dit »."""
        self.discussed(writing=False)
        dec = [b for p, b in self.kr.posts if p.endswith("/decide")]
        self.assertEqual(len(dec), 1)
        self.assertTrue(dec[0]["comment"].startswith("### 💬 Ce qu'on s'est dit"), dec[0]["comment"])
        self.assertIn("Résumé :\nun seul lot", dec[0]["comment"])
        self.assertIn("/discussions/d9/worktree-unlock", [p for p, _ in self.kr.posts])

    def test_a_discussed_plan_gate_is_not_decided_while_the_agent_answers(self):
        self.discussed(writing=True)
        self.assertFalse([p for p, _ in self.kr.posts if p.endswith("/decide")])
        self.assertIn("l'agent répond encore", " ".join(m.get("message", "") + m.get("title", "") for m in self.notifs()) + self.stderr)

    def test_without_settings_nothing_happens(self):
        self.assertIn("skipped", self.run_poche(poche=False))
        self.assertEqual(self.nt.posts, [])

    def test_green_gate_rings_once_with_yes_and_no_then_yes_is_applied(self):
        self.gates()
        self.run_poche()
        n = self.notifs()
        self.assertEqual(len(n), 1)
        self.assertEqual(n[0]["title"], "Dwight : 🟢 PR #412")
        self.assertEqual(n[0]["icon"], "https://ex.github.io/b/poche/avatars/dwight.png")
        self.assertEqual([a["label"] for a in n[0]["actions"]], ["✅ Oui", "⛔ Non", "Ouvrir"])
        etat = [json.loads(m["message"]) for m in self.nt.posts if m["topic"] == "bureau-test-etat"]
        self.assertEqual({e["t"] for e in etat}, {"etat", "catalogue"})
        self.assertEqual(next(e for e in etat if e["t"] == "etat")["gates"][0]["ref"], "PR #412")
        # le téléphone appuie sur Oui : ntfy reçoit le corps du bouton, le Mac le lit au passage suivant
        self.nt.replies.append(n[0]["actions"][0]["body"])
        self.nt.posts.clear()
        out = self.run_poche()
        self.assertEqual(out["done"], ["gate"])
        self.assertIn((f"/workflows/{DWIGHT_WF}/runs/{RUN}/decide", {"decision": "approve", "gate_step": "gate", "comment": None}), self.kr.posts)
        self.assertEqual([m["title"] for m in self.notifs()], ["✓ ✅ Oui · PR #412"])  # pas de seconde sonnerie pour la même gate
        # rejouer le même bouton ne refait rien
        self.kr.posts.clear()
        self.nt.replies.append(self.nt.replies[0])
        self.run_poche()
        self.assertEqual(self.kr.posts, [])
        self.assertIn("déjà reçue", self.stderr)

    def test_journal_is_published_and_the_evening_recap_rings_once(self):
        self.gates()
        self.kr.datasets.append({"name": "office", "current": {"runs": [{"run": "r9", "wf": DWIGHT_WF, "wf_name": "Revue", "status": "Success", "start": iso(30)}]}})
        self.run_poche()
        js = [json.loads(m["message"]) for m in self.nt.posts if m["topic"] == "bureau-test-etat" and m["title"] == "journal"]
        self.assertEqual([(e["a"], e["n"], e["s"]) for e in js[-1]["ev"]], [("dwight", "Revue", "ok")])
        self.assertNotIn("📒 Ta journée au Bureau", [m["title"] for m in self.notifs()])  # midi : pas de récap
        evening = NOW.replace(hour=23, minute=30).isoformat()  # 21 h passées à l'heure du Mac, en CI (UTC) comme ici
        self.kr.datasets[-1]["current"]["runs"][0]["start"] = NOW.replace(hour=18).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        for _ in range(2):
            self.run_poche(clock=evening)
        recap = [m for m in self.notifs() if m["title"] == "📒 Ta journée au Bureau"]
        self.assertEqual(len(recap), 1)
        self.assertIn("1 run(s) des agents, dont 1 réussi(s) et 0 en échec", recap[0]["message"])

    def test_programme_is_published_once_with_the_last_starts(self):
        self.gates()
        self.kr.datasets.append({"name": "office", "current": {"runs": [], "crons": [{"wf": DWIGHT_WF, "name": "Revue", "schedule": "30 7 * * *"}]}})
        self.run_poche()
        self.run_poche()  # rien de neuf : pas republié
        sent = {t: [json.loads(m["message"]) for m in self.nt.posts if m["title"] == t] for t in ("programme", "etat")}
        self.assertEqual([[c["a"] for c in p["c"]] for p in sent["programme"]], [["dwight"]])
        self.assertIn("cr", sent["etat"][0])

    def test_heads_ride_with_the_catalogue(self):
        self.gates()
        self.run_poche(heads={"dwight": "iVBORw0KGgo"})
        cats = [json.loads(m["message"]) for m in self.nt.posts if m["topic"] == "bureau-test-etat" and m["title"] == "catalogue"]
        agents = {a["k"]: a for c in cats for a in c["agents"]}
        self.assertEqual(agents["dwight"]["i"], "iVBORw0KGgo")
        self.assertTrue(all("i" not in a for k, a in agents.items() if k != "dwight"))

    def test_postman_gate_rings_with_his_head_and_his_face_goes_to_the_app(self):
        self.kr.datasets = [{"name": "gates", "current": {"gates": [{"run": RUN, "wf": "eeee0000-0000-4000-8000-000000000001",
                                                                    "wf_name": "Le Bureau · règles du courrier", "gate": "boss",
                                                                    "message": "📮 Le facteur te propose de trier ton courrier\n\nGarder : x", "since": iso(1)}],
                                                         "questions": [], "qrows": [], "workflows": [], "launchable": []}}]
        self.run_poche(heads={"g:facteur": "iVBORfac", "dwight": "iVBORdw"})
        n = [m for m in self.notifs() if "facteur" in m["title"].lower()]
        self.assertEqual(len(n), 1)
        self.assertTrue(n[0]["icon"].endswith("avatars/facteur.png"))
        inv = [json.loads(m["message"]) for m in self.nt.posts if m.get("title") == "invites"]
        self.assertEqual(inv[0]["x"], {"facteur": "iVBORfac"})

    def test_icon_is_published_for_the_app(self):
        self.gates()
        cfg_icon = poche_icone.icon("Équipe")
        import base64
        self.run_poche(icon=base64.b64encode(cfg_icon).decode())
        icons = [json.loads(m["message"]) for m in self.nt.posts if m["topic"] == "bureau-test-etat" and m["title"] == "icone"]
        self.assertEqual(len(icons), 1)
        self.assertEqual(base64.b64decode(icons[0]["png"]), cfg_icon)
        self.run_poche(icon=base64.b64encode(cfg_icon).decode())  # inchangée : pas republiée
        self.assertEqual(len([m for m in self.nt.posts if m["title"] == "icone"]), 1)

    def test_red_gate_only_opens_the_card(self):
        self.gates("🔴 RISQUÉ · MEP\nCI rouge sur 1 test.")
        self.run_poche()
        self.assertEqual([a["label"] for a in self.notifs()[0]["actions"]], ["Ouvrir la carte"])
        self.assertEqual(self.notifs()[0]["actions"][0]["url"], f"https://ex.github.io/b/poche/#gate-{RUN}")

    def test_forged_answer_is_ignored(self):
        self.gates()
        self.nt.replies.append(json.dumps({"c": "gate", "a": {"run": RUN, "d": "approve"}, "exp": 9999999999, "n": "abcdefghij", "s": "0" * 64}))
        out = self.run_poche()
        self.assertEqual(out["done"], [])
        self.assertFalse([p for p in self.kr.posts if p[0].endswith("/decide")])
        self.assertIn("signature fausse", self.stderr)

    def test_delay_then_undo(self):
        self.gates()
        self.run_poche(delay=100)
        yes = self.notifs()[0]["actions"][0]["body"]
        self.nt.replies.append(yes)
        self.nt.posts.clear()
        out = self.run_poche(delay=100)
        self.assertEqual(out["pending"], 1)
        ack = self.notifs()[0]
        self.assertEqual(ack["title"], "⏳ ✅ Oui · PR #412")
        etat = next(json.loads(m["message"]) for m in self.nt.posts if m["topic"] == "bureau-test-etat" and m["title"] == "etat")
        self.assertEqual(etat["busy"][0]["run"], RUN)
        self.nt.replies.append(ack["actions"][0]["body"])  # ↩️ Annuler
        out = self.run_poche(delay=100)
        self.assertEqual((out["pending"], out["done"]), (0, ["annulé"]))
        self.assertFalse([p for p in self.kr.posts if p[0].endswith("/decide")])

    def test_stop_only_for_a_running_agent_run(self):
        self.gates()
        self.kr.runs[DWIGHT_WF] = [{"id": "run-1", "status": "Running"}]
        self.nt.replies = [_poche.canon(_poche.command(SECRET, "stop", {"wf": DWIGHT_WF, "run": "run-1"}, _now(), 60)),
                           _poche.canon(_poche.command(SECRET, "stop", {"wf": FIXTURE["workflows"]["office"], "run": "x"}, _now(), 60))]
        out = self.run_poche()
        self.assertEqual(out["done"], ["stop"])
        self.assertIn((f"/workflows/{DWIGHT_WF}/runs/run-1/cancel", {}), self.kr.posts)
        self.assertIn("seuls les runs des agents", self.stderr)


def _now():
    from datetime import datetime
    return datetime.fromisoformat(CLOCK["BUREAU_TEST_NOW"]).timestamp()


if __name__ == "__main__":
    unittest.main()
