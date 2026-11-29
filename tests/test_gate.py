"""La gate en carte de décision (workflows/_gate.py) : la ligne de puces sous le verdict, lue par gateFmt (55-actions.js)."""
import os, sys, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "workflows"))
from _gate import carte  # noqa: E402

BOUTONS = [("✅", "Approuver", "créés"), ("⛔", "Rejeter", "rien")]


class CarteTest(unittest.TestCase):
    def test_puces_under_the_verdict_with_their_tone_empty_ones_skipped(self):
        out = carte("regarder", "réf", "Le verdict.", "On y va ?", BOUTONS, ["✅ fait"],
                    puces=[("ok", "contrôles verts"), (None, "2 fichiers · +6 −2"), ("warn", "1 hors du dépôt"), ("warn", ""), (None, None)]).splitlines()
        self.assertEqual(out[:3], ["🟠 À REGARDER · réf", "Le verdict.", "◦ ✓ contrôles verts · 2 fichiers +6 −2 · ⚠ 1 hors du dépôt"])
        self.assertIn("▶ On y va ?", out)

    def test_no_puces_no_line(self):
        out = carte("pret", "réf", "Le verdict.", "On y va ?", BOUTONS, puces=[("warn", "")]).splitlines()
        self.assertEqual(out[:3], ["🟢 PRÊT · réf", "Le verdict.", ""])


if __name__ == "__main__":
    unittest.main()
