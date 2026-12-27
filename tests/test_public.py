"""Dépôt public, KT-63 (python3 -m unittest tests/test_public.py) : rien de l'équipe d'origine dans l'arbre (son nom,
ses adresses), et les fichiers attendus d'un dépôt public sont là. Les noms réels vivent dans les packs d'équipe privés."""
import os, re, subprocess, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEAM = "euro" + "news"  # écrit en deux morceaux : ce fichier ne doit pas se trouver lui-même
TICKET = "E" + "W-[0-9]"  # clés Jira de l'équipe d'origine ; la démo et les exemples prennent DM-


class PublicTreeTest(unittest.TestCase):
    def grep(self, *pattern):
        r = subprocess.run(["git", "grep", "-n", "-i", *pattern], cwd=ROOT, capture_output=True, text=True)
        return r.stdout.strip()

    def test_no_trace_of_the_original_team(self):
        self.assertEqual(self.grep("-F", TEAM), "")  # ni dans le code, ni dans la doc, ni dans les données de démo
        self.assertEqual(self.grep("-F", "@" + TEAM + "."), "")  # aucune adresse pro

    def test_no_ticket_key_of_the_original_team(self):
        """Audit produit E5 : aucune clé de ticket réelle dans le dépôt public (doc, code, tests, CHANGELOG) ;
        les essais se racontent avec des clés DM- de la démo."""
        self.assertEqual(subprocess.run(["git", "grep", "-n", "-E", "(^|[^A-Za-z])" + TICKET], cwd=ROOT, capture_output=True,
                                        text=True).stdout.strip(), "")

    def test_public_repository_files(self):
        for f in ("README.md", "SECURITY.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, f)), f)
        sec = Path(os.path.join(ROOT, "SECURITY.md")).read_text()
        self.assertIn("security/advisories/new", sec)  # signalement privé, jamais une issue publique


    def test_readme_and_guide_lead_everywhere(self):
        """Le README mène à la démo et au guide ; le guide liste chaque page de fonctionnalité ; aucun lien relatif mort."""
        readme, guide = (Path(ROOT, f).read_text(encoding="utf-8") for f in ("README.md", "guide/README.md"))
        self.assertIn("https://barberemi.github.io/pixel-bureau/demo/", readme[:900])
        self.assertIn("\"guide/README.md\"", readme)
        pages = sorted(p.name for p in Path(ROOT, "guide", "fonctionnalites").glob("*.md"))
        self.assertEqual([p for p in pages if f"(fonctionnalites/{p}" not in guide], [])
        morts = [(d, x) for d, t in ((".", readme), ("guide", guide)) for x in re.findall(r"(?:\]\(|(?:src|href)=\")([^)#\s\"]+)", t)
                 if "://" not in x and not x.startswith("..") and not os.path.exists(os.path.join(ROOT, d, x))]
        self.assertEqual(morts, [])

    def test_license_and_credits(self):
        """KT-29 : AGPL 3.0 à la racine ; chaque fichier LPC embarqué (sprites/lpc_used.json) a son calque dans
        CREDITS.md, qui est à jour (python3 sprites/credits.py --check, quand le CSV du générateur est en cache)."""
        import json
        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", Path(os.path.join(ROOT, "LICENSE")).read_text())
        credits = Path(os.path.join(ROOT, "CREDITS.md")).read_text(encoding="utf-8")
        sys_path = os.path.join(ROOT, "sprites")
        import sys
        sys.path.insert(0, sys_path)
        import credits as cr
        used = json.loads(Path(os.path.join(sys_path, "lpc_used.json")).read_text())
        self.assertGreater(len(used), 100)
        missing = sorted({cr.asset(p) for p in used if f"| `{cr.asset(p)}` |" not in credits})
        self.assertEqual(missing, [])
        for s in ("Press Start 2P", "AGPL 3.0", "Planches fournies", "Personnages"):
            self.assertIn(s, credits)
        self.assertNotIn("à relever", credits)  # chaque planche fournie a ses calques (sprites/heralds.py)
        for name in cr.heralds.RECIPES:
            self.assertIn(f"`sprites/common/{name}/`, recette", credits)
        for part in (cr.decor(), cr.personnages()):  # un crédit ajouté à la main dans CREDITS.md serait effacé au prochain rendu
            titre = part[0]
            section = credits[credits.index(titre + "\n"):].split("\n## ", 1)[0]
            self.assertEqual(section.strip(), "\n".join(part).strip(), titre)
        if os.path.exists(cr.CSV):  # en local : CREDITS.md doit correspondre aux calques utilisés
            self.assertEqual(cr.main(["--check"]), 0)

    def test_lpc_pinned_on_a_commit(self):
        """#9 : sprites et crédits LPC lus sur un même commit figé du générateur, jamais sur une branche mobile."""
        import re
        pins = set()
        for f in ("build_sprites.py", "credits.py"):
            src = Path(os.path.join(ROOT, "sprites", f)).read_text(encoding="utf-8")
            self.assertNotIn("/master/", src, f)
            pins |= set(re.findall(r'^LPC_COMMIT = "([0-9a-f]{40})"', src, re.M))
            self.assertIn("{LPC_COMMIT}/", src, f)
        self.assertEqual(len(pins), 1, pins)


if __name__ == "__main__":
    unittest.main()
