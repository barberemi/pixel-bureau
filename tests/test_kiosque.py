"""Le kiosque (python3 -m unittest tests/test_kiosque.py) : le modèle kiosque rendu (cron toutes les 2 min, 0 token, pas
créé sans réglage), et workflows/kiosque.py contre un faux site local : regroupement des éditions par alerte, secours
sur un refus (et pause de la source), dernière liste gardée quand personne ne répond, détail demandé une seule fois."""
import contextlib, copy, importlib, io, json, os, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import templates  # noqa: E402

BASE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
NOW = 1_800_000_000


class Site(BaseHTTPRequestHandler):
    """Faux site : /alertes/<langue>.json (source), /secours?l=<langue>, /detail?id=<id>&l=<langue>. Réponses réglées par
    Site.reponses[chemin] = (code, corps) ; chaque appel noté dans Site.appels."""
    reponses, appels = {}, []

    def do_GET(self):
        Site.appels.append((self.path, self.headers.get("User-Agent")))
        code, corps = Site.reponses.get(self.path, (404, None))
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        if corps is not None:
            self.wfile.write(json.dumps(corps).encode())

    def log_message(self, *a):
        pass


def alerte(i, titre, path, t=NOW - 60):
    return {"storyId": i, "title": titre, "path": path, "updatedAt": t}


class KiosqueTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{cls.srv.server_port}"
        cls.reglage = {"langues": ["fr", "en"], "langue": "fr", "hotes": {"fr": "fr.news.test", "en": "www.news.test"},
                       "source": {"url": base + "/alertes/{langue}.json", "items": "",
                                  "champs": {"id": "storyId", "titre": "title", "lien": "path", "heure": "updatedAt"},
                                  "lien": "https://{hote}{lien}"},
                       "secours": {"url": base + "/secours?l={langue}", "items": "items",
                                   "champs": {"id": "storyId", "titre": "title", "lien": "url", "heure": "updatedAt"}},
                       "detail": {"url": base + "/detail?id={id}&l={langue}", "items": "items",
                                  "champs": {"ville": "town.0.title", "pays": "country.0.title", "lat": "geo.lat", "lon": "geo.lon",
                                             "chapo": "leadin", "image": "images.0.url", "direct": "isLiveCoverage"}},
                       "pause": 600}
        cls.tmp = tempfile.mkdtemp()
        c = copy.deepcopy(BASE)
        c["kiosque"] = cls.reglage
        cls.cfg = c
        path = os.path.join(cls.tmp, "cfg.json")
        Path(path).write_text(json.dumps(c))
        with mock.patch.dict(os.environ, {"BUREAU_CONFIG": path}), mock.patch.object(sys, "path", [os.path.join(ROOT, "workflows")] + sys.path):
            sys.modules.pop("_cfg", None)
            sys.modules.pop("kiosque", None)
            cls.k = importlib.import_module("kiosque")

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.k.HOME = tempfile.mkdtemp(dir=self.tmp)
        Site.reponses, Site.appels = {}, []

    def site(self, **kw):
        for chemin, rep in kw.items():
            Site.reponses[chemin] = rep

    def test_model_is_a_two_minute_cron_without_agent_and_skipped_without_setting(self):
        d = templates.render(templates.load_templates()["kiosque"], self.cfg)
        self.assertNotIn("@@", json.dumps(d, ensure_ascii=False))
        f = d["trigger"]["schedule"].split()
        self.assertEqual((f[0], f[1]), ("*/2", templates.assemble.cron_hours(self.cfg)))
        st = {s["name"]: s for s in d["steps"]}
        self.assertEqual(list(st), ["releve", "publish"])
        self.assertEqual(st["publish"]["page_publish"]["writes"][0]["dataset"], "kiosque")
        self.assertFalse(templates.skipped("kiosque", self.cfg))
        self.assertTrue(templates.skipped("kiosque", BASE))  # pas de réglage : pas de cron
        self.assertTrue(templates.skipped("kiosque", {**BASE, "kiosque": {"langues": ["fr"]}}))  # ni source ni secours
        self.assertIn("kiosque", templates.assemble.cron_schedules(self.cfg))

    def test_editions_grouped_by_alert_mine_first_with_their_detail(self):
        self.site(**{"/alertes/fr.json": (200, [alerte("s1", "Séisme en Crète", "/2026/12/17/seisme")]),
                     "/alertes/en.json": (200, [alerte("s1", "Earthquake in Crete", "/2026/12/17/quake", NOW - 30),
                                                alerte("s2", "Storm in Dublin", "/2026/12/17/storm", NOW - 600)]),
                     "/detail?id=s1&l=fr": (200, {"items": [{"town": [{"title": "Héraklion"}], "country": [{"title": "Grèce"}],
                                                            "geo": {"lat": "35.34", "lon": "25.13"}, "leadin": "Un séisme…",
                                                            "images": [{"url": "https://img.test/{{w}}x{{h}}/a.jpg"}]}]}),
                     "/detail?id=s1&l=en": (200, {"items": [{"town": [{"title": "Heraklion"}], "leadin": "A quake…"}]}),
                     "/detail?id=s2&l=en": (200, {"items": [{"town": [{"title": "Dublin"}], "geo": {"lat": 53.35, "lon": -6.26},
                                                            "isLiveCoverage": True}]})})
        d = self.k.releve(NOW)
        self.assertEqual(d["sources"], {"fr": "source", "en": "source"})
        self.assertEqual([x["id"] for x in d["items"]], ["s1", "s2"])  # le plus récent d'abord
        s1, s2 = d["items"]
        self.assertEqual(s1["eds"], ["fr", "en"])
        self.assertEqual(s1["v"]["fr"], {"titre": "Séisme en Crète", "lien": "https://fr.news.test/2026/12/17/seisme",
                                         "chapo": "Un séisme…", "image": "https://img.test/640x360/a.jpg"})
        self.assertEqual((s1["ville"], s1["pays"], s1["lat"], s1["lon"]), ("Héraklion", "Grèce", 35.34, 25.13))  # ma langue d'abord
        self.assertEqual(s1["t"], NOW - 30)
        self.assertEqual((s2["eds"], s2["ville"], s2["v"]["en"].get("direct")), (["en"], "Dublin", True))
        self.assertTrue(all(ua == "LeBureau-kiosque/1.0" for _, ua in Site.appels))  # un client nommé, pas un navigateur
        n = len(Site.appels)
        self.k.releve(NOW + 120)  # passage suivant : les listes seules, le détail est gardé
        self.assertEqual(len(Site.appels) - n, 2)

    def test_refusal_switches_to_backup_and_pauses_the_source(self):
        self.site(**{"/alertes/fr.json": (406, None), "/alertes/en.json": (200, []),
                     "/secours?l=fr": (200, {"items": [{"storyId": "s3", "title": "Incendie", "url": "https://fr.news.test/x", "updatedAt": NOW}]})})
        d = self.k.releve(NOW)
        self.assertEqual(d["sources"], {"fr": "secours", "en": "source"})
        self.assertEqual(d["items"][0]["v"]["fr"]["lien"], "https://fr.news.test/x")
        Site.appels = []
        self.k.releve(NOW + 120)  # la source refusée n'est pas redemandée pendant la pause
        self.assertNotIn("/alertes/fr.json", [p for p, _ in Site.appels])
        Site.appels = []
        self.k.releve(NOW + 700)  # pause finie : on réessaie
        self.assertIn("/alertes/fr.json", [p for p, _ in Site.appels])

    def test_nobody_answers_keeps_last_list_and_old_alerts_drop(self):
        self.site(**{"/alertes/fr.json": (200, [alerte("s4", "Vote au Parlement", "/v")]), "/alertes/en.json": (204, None)})
        self.assertEqual(len(self.k.releve(NOW)["items"]), 1)
        Site.reponses = {}  # plus rien ne répond (404 partout)
        d = self.k.releve(NOW + 120)
        self.assertEqual((d["sources"]["fr"], [x["id"] for x in d["items"]]), ("cache", ["s4"]))
        self.assertEqual(self.k.releve(NOW + 7300)["items"], [])  # plus de 2 h : retirée

    def test_empty_204_from_backup_clears_the_alert_instead_of_keeping_the_last_list(self):
        self.site(**{"/alertes/fr.json": (406, None), "/alertes/en.json": (200, []),
                     "/secours?l=fr": (200, {"items": [{"storyId": "s6", "title": "Crue", "url": "https://fr.news.test/c", "updatedAt": NOW}]})})
        self.assertEqual([x["id"] for x in self.k.releve(NOW)["items"]], ["s6"])
        self.site(**{"/secours?l=fr": (204, None)})  # l'alerte est retirée : le secours n'a plus rien
        d = self.k.releve(NOW + 120)
        self.assertEqual((d["sources"]["fr"], d["items"]), ("secours", []))

    def test_alert_without_time_keeps_the_time_it_was_first_seen(self):
        self.site(**{"/alertes/fr.json": (200, [{"storyId": "s5", "title": "Sans heure", "path": "/x"}]), "/alertes/en.json": (200, [])})
        self.assertEqual(self.k.releve(NOW)["items"][0]["t"], NOW)
        self.assertEqual(self.k.releve(NOW + 600)["items"][0]["t"], NOW)  # pas « à l'instant » à chaque passage

    def test_script_exits_2_without_setting_and_prints_the_dataset_otherwise(self):
        with mock.patch.object(self.k, "CFG", {}), contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as e:
            self.k.releve(NOW)
        self.assertEqual(e.exception.code, 2)
        self.assertIn("kiosque", out.getvalue())
        code = templates.script_code("workflows/kiosque.py", self.cfg)
        self.assertNotIn("{{", code)  # Kronn rendrait ses propres variables
        self.assertIn('"kiosque"', code)


if __name__ == "__main__":
    unittest.main()
