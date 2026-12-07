"""Co-auteur IA des commits et marque de la PR (workflows/_ia.py, réglage github.ai_coauthor ;
python3 -m unittest tests/test_ia.py) : ce qui est retiré d'un message de commit, ce qui reste dans la description."""
import importlib, json, os, sys, tempfile, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "workflows"))
import templates  # noqa: E402

FIXTURE = json.loads(Path(ROOT, "tests", "fixtures", "bureau.config.json").read_text())
CLAUDE = "Claude Opus 5.5 (1M context) <noreply@anthropic.com>"


def module(cfg):
    """_ia chargé avec cette config (BUREAU_CONFIG lu à l'import de _lib)."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(cfg, f)
    old = os.environ.get("BUREAU_CONFIG")
    os.environ["BUREAU_CONFIG"] = f.name
    try:
        import _lib, _ia
        importlib.reload(_lib)
        return importlib.reload(_ia)
    finally:
        os.environ.pop("BUREAU_CONFIG") if old is None else os.environ.__setitem__("BUREAU_CONFIG", old)
        os.remove(f.name)


class IaTest(unittest.TestCase):
    def test_setting_is_off_only_when_false(self):
        self.assertTrue(module(FIXTURE).coauteur_ia(), "sans réglage : rien ne change")
        self.assertTrue(module(dict(FIXTURE, github=dict(FIXTURE["github"], ai_coauthor=True))).coauteur_ia())
        self.assertFalse(module(dict(FIXTURE, github=dict(FIXTURE["github"], ai_coauthor=False))).coauteur_ia())

    def test_ai_co_authors_leave_the_message_humans_and_sign_offs_stay(self):
        ia = module(FIXTURE)
        msg = (f"fix(export): colonne\n\nDétail.\n\nCo-Authored-By: {CLAUDE}\nco-authored-by: Pam <pam@dm.test>\n"
               "Co-authored-by: Copilot <175728472+Copilot@users.noreply.github.com>\nSigned-off-by: Jim <jim@dm.test>\n")
        out, vus = ia.sans_coauteur_ia(msg)
        self.assertEqual(out, "fix(export): colonne\n\nDétail.\n\nco-authored-by: Pam <pam@dm.test>\nSigned-off-by: Jim <jim@dm.test>\n")
        self.assertEqual(vus, [("", "Claude Opus 5.5 (1M context)"), ("", "Copilot")])
        self.assertEqual(ia.sans_coauteur_ia("fix: rien\n"), ("fix: rien\n", []))

    def test_an_ai_is_recognised_by_its_address_never_by_a_name(self):
        """front_ai #5 : un collègue prénommé Claude (ou claude.x@…) sortait du commit et passait pour un modèle IA."""
        ia = module(FIXTURE)
        humains = "Co-Authored-By: Claude Martin <claude.martin@dm.test>\nCo-Authored-By: Pam <12345+claudepam@users.noreply.github.com>\n"
        out, vus = ia.sans_coauteur_ia(f"fix: x\n\n{humains}Co-Authored-By: {CLAUDE}\n")
        self.assertEqual((out, vus), (f"fix: x\n\n{humains}", [("", "Claude Opus 5.5 (1M context)")]))
        cas = {"noreply@anthropic.com": "Claude Code", "175728472+Copilot@users.noreply.github.com": "GitHub Copilot",
               "Copilot@users.noreply.github.com": "GitHub Copilot", "cursoragent@cursor.com": "Cursor",
               "199175422+chatgpt-codex-connector[bot]@users.noreply.github.com": "Codex",
               "gemini-code-assist[bot]@users.noreply.github.com": "Gemini", "claude.martin@dm.test": None,
               "12345+claude@users.noreply.github.com": None, "49699333+dependabot[bot]@users.noreply.github.com": None,
               "": None, "anthropic.com@dm.test": None}
        for mail, outil in cas.items():
            self.assertEqual(ia.outil_ia(mail), outil, mail)

    def test_pr_body_gets_one_mark_per_tool_and_model_and_loses_the_signature(self):
        ia = module(FIXTURE)
        body = "Ma description.\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n"
        out = ia.marque_ia(body, [("", "Claude Opus 5.5 (1M context)"), ("ClaudeCode", "opus"), ("ClaudeCode", "opus"), ("", "")])
        self.assertEqual(out, "Ma description.\n\n<!-- bureau-ia:|Claude Opus 5.5 (1M context) -->\n<!-- bureau-ia:ClaudeCode|opus -->\n"
                              "<!-- bureau-ia:Claude Code| -->\n")
        self.assertEqual(ia.marque_ia(out, [("ClaudeCode", "opus")]), out, "rejouable sans empiler")
        self.assertEqual(ia.MARQUE_IA.findall(out), [("", "Claude Opus 5.5 (1M context)"), ("ClaudeCode", "opus"), ("Claude Code", "")])
        self.assertEqual(ia.marque_ia("Rien à dire.", []), "Rien à dire.", "sans rien à noter : description intacte")
        self.assertNotIn("-->x", ia.marque_ia("", [("a|b-->x", "m")]), "une valeur ne ferme jamais la marque")

    def test_embedded_in_the_scripts_that_commit_or_read_it(self):
        for rel in ("workflows/pr_update.py", "workflows/chaine_pr.py", "workflows/mep.py", "workflows/ai_time.py"):
            code = templates.script_code(rel, FIXTURE)
            self.assertIn("def marque_ia(", code, rel)
            self.assertNotIn("from _ia import", code, rel)
            compile(code, rel, "exec")
        self.assertNotIn("def marque_ia(", templates.script_code("workflows/chaine.py", FIXTURE), "chaine.py est à sa limite de taille")


if __name__ == "__main__":
    unittest.main()
