"""La démo publique guidée (python3 -m unittest tests/test_demo.py) : tools/demo.py n'embarque ni l'ancienne équipe ni les
personnages de films, et la visite n'entre jamais dans la page d'une installation."""
import json, os, re, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble, demo  # noqa: E402

NOMS = ("Michael Scott Levinson Philbin Gabe Kelly Kapoor Pam Beesly Andy Karen Filippelli Holly Flax Halpert Dwight Jim Stanley Phyllis Oscar "
        "Angela Kevin Creed Meredith Toby Erin Ryan Nellie Mose Nate Bernard Scranton Palpatine Gandalf Yoda Ackbar Poudlard Nazgûl Balrog").split()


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


if __name__ == "__main__":
    unittest.main()
