"""L'état `root` de la revue survit à la lecture de Kronn (une valeur s'arrête au premier « --- »), et une revue sans matière échoue."""
import json, os, re, subprocess, tempfile, unittest
from pathlib import Path

STEPS = {s["name"]: s for s in json.loads((Path(__file__).resolve().parent.parent / "workflows/templates/review_child.json").read_text("utf-8"))["definition"]["steps"]}


def kronn_state(out):
    """Comme extract_state (Kronn 0.15.4, template.rs) : la valeur va du « = » au premier « --- »."""
    return {k: v for k, v in re.findall(r"---STATE:([^=\n]+)=(.*?)---", out)}


class ReviewRoot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.env = {**os.environ, "HOME": str(self.tmp / "home")}

    def git(self, *a, cwd):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], cwd=cwd, check=True, capture_output=True)

    def setup_root(self, name):
        """L'étape setup du modèle, avec un vrai git, dans une copie de travail nommée `name`."""
        remote = self.tmp / "acme" / "site.git"
        if not remote.exists():
            remote.mkdir(parents=True)
            self.git("init", "-q", cwd=remote)
            self.git("commit", "-q", "--allow-empty", "-m", "x", cwd=remote)
            self.git("update-ref", "refs/pull/7/head", "HEAD", cwd=remote)
        root = self.tmp / name
        self.git("clone", "-q", str(remote), str(root), cwd=self.tmp)
        (root / ".kronn").mkdir()
        (root / ".kronn" / "current_task.json").write_text(json.dumps({"number": 7, "repo": "acme/site", "author": "a", "baseRef": "main"}))
        r = subprocess.run(["bash", "-c", STEPS["setup"]["exec_args"][1]], cwd=root, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return root, kronn_state(r.stdout)["root"]

    def test_the_root_read_by_kronn_leads_to_the_worktree(self):
        root, lu = self.setup_root("Le-Bureau---relire-les-PR-ouvertes--cron--5f5dba8c")
        self.assertNotIn("---", lu)
        self.assertEqual(Path(lu).resolve(), root)
        self.assertTrue(Path(lu, ".kronn", "pr-7", ".git").exists())

    def test_dead_links_are_removed_and_live_ones_kept(self):
        _, un = self.setup_root("Le-Bureau---un")
        mort = Path(un).parent / "mort"
        mort.symlink_to(self.tmp / "absent")
        _, deux = self.setup_root("Le-Bureau---deux")
        self.assertFalse(mort.is_symlink())
        self.assertTrue(Path(un).exists() and Path(deux).exists() and un != deux)

    def test_a_plain_root_is_given_as_is(self):
        root, lu = self.setup_root("copie")
        self.assertEqual(lu, str(root))

    def test_a_review_without_matter_fails_and_the_others_do_not(self):
        (self.tmp / ".kronn").mkdir()
        run = lambda: subprocess.run(["bash", *STEPS["skip_note"]["exec_args"][:-1], "7"], cwd=self.tmp, capture_output=True, text=True)
        self.assertEqual(run().returncode, 0)
        (self.tmp / ".kronn" / "vide-7").write_text("rien à lire")
        r = run()
        self.assertEqual((r.returncode, "review non postée : avis sans matière (rien à lire)" in r.stdout), (1, True))


if __name__ == "__main__":
    unittest.main()
