"""Régression visuelle, KT-57 (python3 -m unittest tests/test_visual.py) : règle de PR « références visuelles changées
=> guide/ changé » (tools/visual.py --guide-rule), sur un petit dépôt git jetable."""
import contextlib, io, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import visual  # noqa: E402


class GuideRuleTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        self.git("init", "-q", "-b", "main")

    def git(self, *a):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        subprocess.run(["git", "-c", "commit.gpgsign=false", *a], cwd=self.repo, check=True, capture_output=True, env=env)

    def commit(self, files):
        for path, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(self.repo, path)), exist_ok=True)
            with open(os.path.join(self.repo, path), "w") as f:
                f.write(text)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")

    def rule(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = visual.guide_rule("main", cwd=self.repo)
        return code, out.getvalue()

    def branch(self, files):
        self.git("checkout", "-q", "-b", "pr")
        self.commit(files)

    def test_first_references_need_no_guide(self):
        self.commit({"README.md": "x"})
        self.branch({"tests/visual/references.json": "{}", "tests/visual/plan.png": "a"})
        self.assertEqual(self.rule()[0], 0)

    def test_changed_reference_without_guide_fails(self):
        self.commit({"tests/visual/references.json": "{}", "tests/visual/plan.png": "a"})
        self.branch({"tests/visual/plan.png": "b", "page/src/x.js": "y"})
        code, out = self.rule()
        self.assertEqual(code, 1)
        self.assertIn("tests/visual/plan.png", out)

    def test_changed_reference_with_guide_passes(self):
        self.commit({"tests/visual/references.json": "{}", "tests/visual/plan.png": "a"})
        self.branch({"tests/visual/plan.png": "b", "guide/img/plan.png": "c"})
        self.assertEqual(self.rule()[0], 0)

    def test_no_visual_change_no_guide_needed(self):
        self.commit({"tests/visual/references.json": "{}", "tests/visual/plan.png": "a"})
        self.branch({"tools/x.py": "y"})
        self.assertEqual(self.rule()[0], 0)



class ParallelTest(unittest.TestCase):
    """Les captures sont partagées entre plusieurs Chrome : aucune perdue, l'ordre rendu, un port par Chrome ; le
    stockage est vidé avant chaque page (sinon le partage changerait l'image)."""

    def test_every_capture_once_in_order(self):
        seen = []

        def part(page, names, port):
            seen.append((port, names))
            return {n: n.upper() for n in names}
        with mock.patch.object(visual.shots, "build_page", return_value="p"), mock.patch.object(visual, "capture_part", part):
            out = visual.capture_all(visual.NAMES)
            self.assertEqual(visual.capture_all(["plan"]), {"plan": "PLAN"})
        self.assertEqual(list(out), visual.NAMES)
        self.assertEqual(len({p for p, _ in seen[:visual.CHROMES]}), visual.CHROMES)

    def test_storage_is_cleared_before_the_page(self):
        self.assertTrue(visual.frozen_clock().startswith("try{localStorage.clear();"))


class RefsWorkflowTest(unittest.TestCase):
    """.github/workflows/visual-refs.yml : après son commit, le run « Tests » de la PR créé par le push du robot (en
    attente d'approbation, il ne tournerait jamais) est supprimé ; les tests relancés par workflow_dispatch restent."""

    def test_awaiting_approval_run_is_deleted(self):
        wf = Path(os.path.join(ROOT, ".github", "workflows", "visual-refs.yml")).read_text()
        self.assertIn('echo "sha=$sha" >> "$GITHUB_OUTPUT"', wf)  # seulement si un commit a été créé

    def test_commit_is_signed_by_github_never_pushed(self):
        """Le ruleset de main exige des commits signés : le commit du robot est créé par l'API GraphQL
        (createCommitOnBranch, signé par GitHub), jamais par git commit + git push (non signé, il bloquait la PR)."""
        wf = Path(os.path.join(ROOT, ".github", "workflows", "visual-refs.yml")).read_text()
        step = wf[wf.index("- name: Commit signé sur la branche de la PR"):wf.index("- name: Retirer le label")]
        self.assertIn("createCommitOnBranch", step)
        self.assertIn("expectedHeadOid", step)
        self.assertNotIn("git push", step)
        self.assertNotIn("git -c user.name", step)
        step = wf[wf.index("- name: Supprimer le run en attente d'approbation"):]
        self.assertIn("if: steps.commit.outputs.sha != ''", step)
        self.assertIn("head_sha=$SHA&event=pull_request", step)  # jamais le run workflow_dispatch des tests relancés
        self.assertIn('select(.conclusion == "action_required" or .status == "waiting")', step)
        self.assertIn("gh api -X DELETE", step)
        self.assertIn("actions: write", wf)

    def test_relaunched_tests_publish_the_required_status(self):
        """Les tests relancés par workflow_dispatch ne comptent pas dans les contrôles de la PR (merge bloqué, vu sur
        la PR #104) : tests.yml publie leur résultat en statut de commit « tests », le contrôle obligatoire de main."""
        wf = Path(os.path.join(ROOT, ".github", "workflows", "tests.yml")).read_text()
        self.assertIn("statuses: write", wf)
        step = wf[wf.index("- name: Statut « tests » du commit"):]
        self.assertIn("if: always() && github.event_name == 'workflow_dispatch'", step)
        self.assertIn("/statuses/${{ github.sha }}", step)
        self.assertIn("-f context=tests", step)
        self.assertIn("job.status == 'success'", step)


if __name__ == "__main__":
    unittest.main()


class RatioTest(unittest.TestCase):
    """Comparaison d'une capture à sa référence : un arrondi d'1 ou 2 px de la zone capturée (Chrome 156 contre 155,
    contenu identique) ne vaut pas 100 % d'écart ; au-delà, si."""

    def setUp(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow absent")
        self.Image = Image

    def img(self, w, h, rows=()):
        im = self.Image.new("RGB", (w, h), (20, 20, 30))
        for y in rows:
            for x in range(w):
                im.putpixel((x, y), (250, 250, 250))
        return im

    def test_same_size(self):
        self.assertEqual(visual.ratio(self.img(100, 50), self.img(100, 50))[0], 0)
        self.assertAlmostEqual(visual.ratio(self.img(100, 50, rows=[3]), self.img(100, 50))[0], 0.02)

    def test_one_extra_row_is_a_rounding_not_a_change(self):
        r = visual.ratio(self.img(340, 652), self.img(340, 651))[0]
        self.assertLess(r, visual.TOLERANCE)  # la ligne en trop compte : 1/652
        self.assertAlmostEqual(r, 1 / 652)
        self.assertEqual(visual.ratio(self.img(340, 651), self.img(340, 652))[0], r)

    def test_real_size_change_still_fails(self):
        self.assertEqual(visual.ratio(self.img(340, 660), self.img(340, 651))[0], 1.0)
        self.assertGreater(visual.ratio(self.img(340, 652, rows=range(0, 40)), self.img(340, 651))[0], visual.TOLERANCE)
