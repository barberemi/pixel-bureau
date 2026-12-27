"""CI GitHub (.github/workflows) : un nom de branche choisi par l'auteur d'une PR n'est jamais collé dans un script
(il passe par une variable d'environnement), et le checkout ne garde pas le jeton quand rien ne pousse."""
import os, re, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = Path(ROOT, ".github", "workflows")
AUTEUR = re.compile(r"\$\{\{\s*github\.(head_ref|event\.pull_request\.(title|body|head\.ref|head\.label))")


class CiTest(unittest.TestCase):
    def test_branch_names_only_through_env(self):
        for f in sorted(WF.glob("*.yml")):
            for n, line in enumerate(f.read_text().splitlines(), 1):
                if AUTEUR.search(line):
                    self.assertRegex(line, r"^\s+[A-Z_]+:\s*\$\{\{", f"{f.name}:{n} : valeur de l'auteur hors d'une variable d'env")

    def test_checkout_without_kept_token(self):
        for name in ("tests.yml", "visual-refs.yml", "captures.yml"):
            self.assertIn("persist-credentials: false", (WF / name).read_text(), name)
        self.assertIn("ref: ${{ github.event.pull_request.head.sha }}", (WF / "visual-refs.yml").read_text())

    def test_the_required_check_waits_for_every_part(self):
        """« tests » (contrôle exigé pour merger) n'est vert que si « code-1 », « code-2 » et « page » le sont ; à eux trois, ils lancent
        tout tools/test.sh."""
        t = (WF / "tests.yml").read_text()
        self.assertIn("partie: [code-1, code-2, page]", t)
        job = t[t.index("\n  tests:\n"):]
        self.assertIn("needs: partie\n    if: always()", job)
        self.assertIn('test "$RESULTAT" = success', job)
        with tempfile.TemporaryDirectory() as d:  # de faux node et python3 notent ce qui est lancé
            os.makedirs(os.path.join(d, "tools"))
            shutil.copy(os.path.join(ROOT, "tools", "test.sh"), os.path.join(d, "tools"))
            for x in ("node", "python3"):
                Path(d, x).write_text(f'#!/bin/sh\necho "{x} $*"\n')
                os.chmod(os.path.join(d, x), 0o755)
            env = {**os.environ, "PATH": d + os.pathsep + os.environ["PATH"]}
            lance = lambda *a: subprocess.run(["sh", "tools/test.sh", "--chrome", *a], cwd=d, env=env, capture_output=True, text=True, check=True).stdout.splitlines()  # noqa: E731
            code, page, tout = lance("--partie=code"), lance("--partie=page"), lance()
            un, deux = lance("--partie=code-1"), lance("--partie=code-2")
        self.assertEqual(code + page, tout)
        self.assertEqual((len(code), len(page)), (2, 4), tout)
        self.assertEqual(un, [code[0], code[1] + " --part=1/2"])
        self.assertEqual(deux, [code[1] + " --part=2/2"])

    def test_captures_body_and_fork(self):
        t = (WF / "captures.yml").read_text()
        self.assertIn("edited", t, "le contrôle se relance quand on complète le corps")
        self.assertRegex(t, r"\n\s+PR_BODY: \$\{\{ github\.event\.pull_request\.body \}\}")
        self.assertIn("head.repo.full_name == github.repository", t, "pas de commentaire depuis un fork")
        self.assertNotIn("pull_request_target", t)
        self.assertIn("captures_pr.py --commentaire-seul", (WF / "visual-refs.yml").read_text())


if __name__ == "__main__":
    unittest.main()
