"""La démo publique guidée (python3 -m unittest tests/test_demo.py) : tools/demo.py n'embarque ni l'ancienne équipe ni les
personnages de films, et la visite n'entre jamais dans la page d'une installation."""
import json, os, re, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble, demo  # noqa: E402

NOMS = ("Michael Scott Levinson Philbin Gabe Kelly Kapoor Pam Beesly Andy Karen Filippelli Holly Flax Halpert Dwight Jim Stanley Phyllis Oscar "
        "Angela Kevin Creed Meredith Toby Erin Ryan Nellie Mose Nate Bernard Scranton Palpatine Gandalf Yoda Ackbar Poudlard Nazgûl Balrog").split()

# les fichiers du dépôt ouverts par l'assemblage de la démo, et les modules de tools/ qu'il importe
LUS = """
import json, os, sys
root, lus = sys.argv[1], set()
def note(ev, a):
    if ev == "open" and isinstance(a[0], (str, os.PathLike)):
        lus.add(os.path.relpath(os.path.realpath(a[0]), os.path.realpath(root)))
sys.addaudithook(note)
sys.path.insert(0, os.path.join(root, "tools"))
import demo
demo.build()
lus |= {os.path.relpath(os.path.realpath(m.__file__), os.path.realpath(root)) for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
print(json.dumps(sorted(f for f in lus if not f.startswith("..") and "__pycache__" not in f and ".venv" not in f)))
"""


class DemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = demo.build()

    def test_no_name_of_the_old_team_nor_of_a_film(self):
        rx = re.compile(r"(?<![\w-])(" + "|".join(NOMS) + r")(?!\w)|dunder.?mifflin|a trap!", re.I)
        # en minuscules, ce sont des clés du code (angela, balrog…), jamais affichées
        vus = [self.html[max(0, m.start() - 40):m.end() + 30] for m in rx.finditer(self.html) if m.group(0) != m.group(0).lower() or "mifflin" in m.group(0)]
        self.assertEqual(vus, [])

    def test_no_film_sprite_nor_artifact_link(self):
        cfg = demo.config()
        self.assertTrue(demo.SPRITES_OFF <= set(json.loads((assemble.Path(ROOT) / "sprites" / "common.json").read_text())), "planche renommée ?")
        for k in demo.SPRITES_OFF:
            self.assertNotIn(f'"{k}":"data:image', self.html)
        self.assertNotIn("https://claude.ai", self.html)
        self.assertNotIn("combles", cfg)

    def test_the_tour_never_ships_in_an_installation(self):
        self.assertIn("VISITE", self.html)
        for page in (assemble.build(demo=False, cfg=assemble.demo_config()), assemble.build(demo=True, cfg=assemble.demo_config())):
            for mot in ("VISITE", "vz-sp", "visite guidée"):
                self.assertNotIn(mot, page)

    def test_story_starts_with_one_ticket_to_do(self):
        t = demo.equipe()
        todo = [(p["name"], x["key"]) for p in t["people"] for x in p["tickets"] if x["key"] == demo.TICKET]
        self.assertEqual(todo, [("Salomé Ricard", demo.TICKET)])
        self.assertEqual((t["meps"], t["events"]), ([], []))
        self.assertTrue(all(r["status"] == "Success" for r in demo.bureau()["runs"]))

    def test_every_character_has_its_avatar(self):
        cfg = demo.config()
        got = demo.recettes(cfg).keys() | assemble.sprites(cfg).keys()
        qui = assemble.roster(cfg) + assemble.guests(cfg) + assemble.merged(cfg)["agents"]
        self.assertEqual([c["key"] for c in qui if (c.get("sprite") or c["key"]) not in got], [])

    def test_the_site_is_published_again_when_a_source_of_the_demo_changes(self):
        yml = (assemble.Path(ROOT) / ".github" / "workflows" / "poche.yml").read_text()
        paths = re.findall(r'^      - "([^"]+)"$', yml, re.M)
        # dans un autre Python : un audit hook ne s'enlève pas
        lus = json.loads(subprocess.run([sys.executable, "-c", LUS, ROOT], capture_output=True, text=True, check=True).stdout)
        self.assertIn("demo/visite.js", lus)
        self.assertIn("tools/assemble.py", lus)
        oublis = [f for f in lus if not any(f.startswith(p[:-2]) if p.endswith("/**") else f == p for p in paths)]
        self.assertEqual(oublis, [], "à ajouter aux paths de .github/workflows/poche.yml")

    def test_a_shared_link_shows_a_picture_and_the_root_leads_to_the_demo(self):
        tete = self.html[:self.html.index("<style")]
        og = dict(re.findall(r'<meta property="og:([\w:]+)" content="([^"]+)">', tete))
        self.assertEqual((og["url"], og["image"]), (demo.SITE + "demo/", demo.SITE + "partage.png"))
        self.assertIn(f"<title>{og['title']}</title>", tete)
        png = (assemble.Path(ROOT) / "guide" / "img" / "readme" / "partage.png").read_bytes()
        self.assertEqual([int.from_bytes(png[i:i + 4], "big") for i in (16, 20)], [int(og["image:width"]), int(og["image:height"])])
        self.assertLess(len(png), 1_000_000, "GitHub refuse une image d'aperçu de plus de 1 Mo")
        self.assertIn('content="0; url=demo/"', (assemble.Path(ROOT) / "demo" / "accueil.html").read_text())
        yml = (assemble.Path(ROOT) / ".github" / "workflows" / "poche.yml").read_text()
        for cp in ("demo/accueil.html site/index.html", "guide/img/readme/partage.png site/partage.png"):
            self.assertIn(f"cp {cp}\n", yml)
        self.assertRegex(yml, r"-o site/video\.mp4 https://github\.com/barberemi/pixel-bureau/releases/download/video-\d+/le-bureau\.mp4\n")
        self.assertIn(f'href="{demo.SITE}video.mp4"', (assemble.Path(ROOT) / "README.md").read_text())
        self.assertNotIn("og:image", assemble.build(cfg=demo.config()), "les balises de partage restent dans la démo publique")

    def test_the_demo_and_the_phone_app_share_the_site_not_their_storage(self):
        """Même domaine, donc même localStorage : l'appli y garde son secret sous « poche. », la page écrit sous « bureau: »."""
        cles = re.findall(r"localStorage\.\w+\(\s*(.{0,8})", self.html)
        self.assertTrue(cles)
        self.assertEqual([c for c in cles if not c.startswith("'bureau:")], [])
        self.assertNotRegex(self.html, r"localStorage\.clear|localStorage\[")
        self.assertIn("localStorage.getItem('poche.'", (assemble.Path(ROOT) / "poche" / "app.js").read_text())


if __name__ == "__main__":
    unittest.main()
