"""tools/captures_pr.py : la section 📸 Captures du corps d'une PR, le commentaire avant / après, le contrôle."""
import os, sys, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import captures_pr as c  # noqa: E402

MODELE = Path(ROOT, ".github", "pull_request_template.md").read_text()
F = lambda *noms, st="modified": [{"filename": n, "status": st} for n in noms]


def corps(captures):
    return MODELE.replace("## 📸 Captures\n", "## 📸 Captures\n" + captures + "\n", 1)


class SectionTest(unittest.TestCase):
    def test_modele_vide(self):
        self.assertEqual(c.section(MODELE), "", "le commentaire du modèle ne compte pas")
        self.assertFalse(c.a_une_image(c.section(MODELE)))

    def test_section_jusquau_titre_suivant(self):
        b = corps("![avant](https://github.com/user-attachments/assets/abc)")
        self.assertIn("user-attachments", c.section(b))
        self.assertNotIn("Avant de merger", c.section(b))
        self.assertTrue(c.a_une_image(c.section(b)))

    def test_image_ailleurs_ne_compte_pas(self):
        b = MODELE.replace("## 🔧 Changements\n-", "## 🔧 Changements\n- ![x](a.png)")
        self.assertFalse(c.a_une_image(c.section(b)))

    def test_texte_seul_et_retours_windows(self):
        self.assertFalse(c.a_une_image(c.section(corps("Rien de visible"))))
        self.assertTrue(c.a_une_image(c.section(corps('<img src="x" width="300">').replace("\n", "\r\n"))))

    def test_sans_section(self):
        self.assertEqual(c.section("## 🎯 Quoi\nx"), "")
        self.assertEqual(c.section(None), "")


class CommentaireTest(unittest.TestCase):
    def test_png_seulement_sous_les_dossiers_de_captures(self):
        f = F("tests/visual/kanban.png", "guide/img/a.png", "guide/fonctionnalites/x.md", "sprites/a.png", "guide/img/n.svg")
        self.assertEqual([x[0] for x in c.images(f)], ["tests/visual/kanban.png", "guide/img/a.png"])
        f = F("guide/img/habillages/a--b.png", "guide/img/kanban.png", "tests/visual/kanban.png")
        self.assertEqual([x[0] for x in c.images(f)], ["tests/visual/kanban.png", "guide/img/kanban.png", "guide/img/habillages/a--b.png"])

    def test_liens_au_commit_exact(self):
        t = c.commentaire("o/r", "b" * 40, "t" * 40, c.images(F("guide/img/habillages/château--noël.png")))
        self.assertTrue(t.startswith(c.MARQUE))
        self.assertIn("https://raw.githubusercontent.com/o/r/" + "b" * 40 + "/guide/img/habillages/ch%C3%A2teau--no%C3%ABl.png", t)
        self.assertIn("/o/r/" + "t" * 40 + "/", t)

    def test_ajoute_supprime_renomme(self):
        f = F("guide/img/new.png", st="added") + F("guide/img/old.png", st="removed") + \
            [{"filename": "guide/img/b.png", "status": "renamed", "previous_filename": "guide/img/a.png"}]
        t = c.commentaire("o/r", "B" * 40, "T" * 40, c.images(f))
        self.assertIn("*(nouvelle)*", t)
        self.assertIn("*(supprimée)*", t)
        self.assertIn("/" + "B" * 40 + "/guide/img/a.png", t, "un renommage montre l'ancien chemin avant")

    def test_plafond(self):
        t = c.commentaire("o/r", "b" * 40, "t" * 40, c.images(F(*[f"tests/visual/{i}.png" for i in range(11)])))
        self.assertEqual(t.count("<img"), 2 * c.MAX_IMG)
        self.assertIn("Et 3 autre(s)", t)
        self.assertIn("- `tests/visual/10.png`", t)

    def test_rien_a_montrer(self):
        self.assertIsNone(c.commentaire("o/r", "b", "t", []))


class VerdictTest(unittest.TestCase):
    def test_invisible_passe(self):
        self.assertTrue(c.verdict(MODELE, set(), F("workflows/memoire.py", "docs/a.md"))[0])

    def test_visible_sans_preuve_echoue(self):
        ok, msg = c.verdict(corps("Rien de visible"), set(), F("page/src/63-kanban.js"))
        self.assertFalse(ok)
        self.assertIn("page/src/63-kanban.js", msg)

    def test_preuves(self):
        js = F("page/src/63-kanban.js")
        self.assertTrue(c.verdict(corps("![après](https://x/y.png)"), set(), js)[0])
        self.assertTrue(c.verdict(MODELE, {"rien de visible"}, js)[0])
        # le cas de la PR #383 : section oubliée, mais captures du guide et références refaites
        self.assertTrue(c.verdict(MODELE, set(), js + F("guide/img/kanban.png", "tests/visual/kanban.png"))[0])

    def test_dossiers_visibles(self):
        for f in ("sprites/x.png", "layouts/rdc.json", "arcade/sprint-quest/index.html", "page/src/styles.css"):
            self.assertFalse(c.verdict(MODELE, set(), F(f))[0], f)


if __name__ == "__main__":
    unittest.main()
