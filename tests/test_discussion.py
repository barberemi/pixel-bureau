"""💬 Discuter le plan d'un ticket à sa gate (_discussion.py) : le relevé des gates (gates_snapshot.py), l'action de la page
(gate_decide.py : ouvrir, reprendre, décider en emportant la discussion) et le Bureau de poche (poche.py), contre un faux Kronn."""
import json, os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_scripts as ts  # noqa: E402  (module seul : ses tests ne sont pas relancés ici)
from test_scripts import CLOCK, FIXTURE, ROOT, FakeKronn, iso, run_of  # noqa: E402

CHAIN = "cccccccc-1111-2222-3333-444444444444"
RUN = "12345678-0000-4000-8000-000000000000"
MSG = "🟠 TON PLAN · AB-12 · mode complet\nCorrectif : la recherche perd la langue.\n\n── Le plan ──\nLot 1"


class Fake(FakeKronn):
    """Le faux Kronn, avec un run de la chaîne arrêté à sa gate du plan et les routes des discussions de gate."""

    def __init__(self):
        super().__init__()
        self.workflows.append({"id": CHAIN, "name": "Le Bureau · implémenter un ticket (chaîne)", "enabled": True, "trigger_type": "manual",
                               "last_run": {"started_at": iso(3), "finished_at": None, "status": "WaitingApproval"}})
        run = dict(run_of(5678), id=RUN, status="WaitingApproval", project_id="p1", workspace_path=None,
                   step_results=[{"step_name": "gate_plan", "status": "WaitingApproval", "started_at": iso(3), "output": MSG}])
        self.runs[CHAIN] = [run]
        self.defs[CHAIN] = [{"name": "gate_plan", "step_type": {"type": "Gate"}}]
        self.running = []
        self.summary = "- réutiliser withQuery()\n- un seul lot"

    def with_disc(self, n=4, writing=False):
        d = {"id": "d9", "title": f"💬 Plan AB-12 · {RUN[:8]}", "agent": "ClaudeCode", "message_count": n, "non_system_message_count": n,
             "archived": False, "created_at": iso(10), "updated_at": iso(1), "awaiting_agent": writing, "project_id": "p1"}
        self.discussions.append(d)
        msgs = [{"role": "User" if i % 2 == 0 else "Agent", "channel": "main", "content": f"message {i}"} for i in range(n)]
        msgs.insert(1, {"role": "Agent", "channel": "note", "content": "note de travail"})
        self.disc_details["d9"] = dict(d, messages=msgs)
        return d

    def route(self, path):
        if path.split("?")[0].removeprefix("/api") == "/discussions/running":
            return self.running
        return super().route(path)

    def post(self, path, body):
        p = path.split("?")[0].removeprefix("/api")
        if p.endswith("/decide") or p.endswith("/summarize") or p.endswith("/worktree-unlock") or p.endswith("/messages"):
            self.posts.append((p, body))
            if p.endswith("/summarize"):
                return {"summary": self.summary}
            if p.endswith("/decide"):
                return {"new_status": "Running"}
            return None
        return super().post(path, body)


class DiscussionTest(unittest.TestCase):
    setUp, tearDown, kronn, run_script = ts.ScriptsTest.setUp, ts.ScriptsTest.tearDown, ts.ScriptsTest.kronn, ts.ScriptsTest.run_script
    def cfg(self, fake):
        """La config de la fixture, la chaîne installée (models.impl_chain) et le dataset gates tel que le cron le publie."""
        gates = self.run_script("gates_snapshot.py", api=self.kronn(fake), models=dict(FIXTURE["models"], impl_chain=CHAIN))
        fake.datasets = [{"name": "gates", "current": gates}]
        return gates

    def decide(self, fake, decision, comment=""):
        cfg_path = os.path.join(self.tmp, "bureau.config.json")
        with open(cfg_path, "w") as fh:
            json.dump(dict(FIXTURE, kronn=dict(FIXTURE["kronn"], api=self.kronn(fake)), models=dict(FIXTURE["models"], impl_chain=CHAIN)), fh)
        return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "gate_decide.py"), RUN, decision, comment], capture_output=True,
                              text=True, env={"BUREAU_CONFIG": cfg_path, "HOME": self.tmp, "PATH": "/usr/bin:/bin", **CLOCK}, timeout=60)

    def test_snapshot_marks_the_plan_gate_and_its_discussion(self):
        fake = Fake()
        g = next(x for x in self.cfg(fake)["gates"] if x["run"] == RUN)
        self.assertTrue(g["discutable"])
        self.assertNotIn("disc", g)
        rows = [r["decision"] for r in fake.datasets[0]["current"]["grows"] if r["run"] == RUN]
        self.assertEqual(rows, ["approve", "reject", "request_changes", "discuss"])
        fake.with_disc()
        fake.running = ["d9"]
        g = next(x for x in self.cfg(fake)["gates"] if x["run"] == RUN)
        self.assertEqual(g["disc"], {"id": "d9", "n": 4, "last": iso(1), "writing": True})
        gates = self.run_script("gates_snapshot.py", api=self.kronn(Fake()))  # sans la chaîne installée : rien à discuter
        self.assertFalse(any(x.get("discutable") for x in gates["gates"]))

    def test_discuss_opens_an_isolated_discussion_then_resumes_it(self):
        fake = Fake()
        self.cfg(fake)
        r = self.decide(fake, "discuss", "Pourquoi un nouveau helper ?")
        self.assertEqual(r.returncode, 0, r.stderr)
        body = next(b for p, b in fake.posts if p == "/discussions")
        self.assertEqual((body["title"], body["workspace_mode"], body["base_branch"], body["project_id"]),
                         (f"💬 Plan AB-12 · {RUN[:8]}", "Isolated", "kronn/AB-12", "p1"))
        self.assertIn("Lot 1", body["initial_prompt"])
        self.assertIn("Pourquoi un nouveau helper ?", body["initial_prompt"])
        self.assertIn("/discussions/dd000001/run", [p for p, _ in fake.posts])
        self.assertFalse([p for p, _ in fake.posts if p.endswith("/decide")], "la gate reste ouverte")
        fake.posts.clear()
        fake.with_disc()
        r = self.decide(fake, "discuss")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([p for p, _ in fake.posts], ["/discussions/d9/messages"])
        self.assertIn("Le plan a été refait", fake.posts[0][1]["content"])

    def test_decision_waits_for_the_agent_then_carries_the_discussion(self):
        fake = Fake()
        fake.with_disc(writing=True)
        self.cfg(fake)
        r = self.decide(fake, "approve")
        self.assertEqual(r.returncode, 1)
        self.assertIn("L'agent répond encore", r.stderr)
        self.assertFalse([p for p, _ in fake.posts if p.endswith("/decide")])
        fake.disc_details["d9"]["awaiting_agent"] = False
        r = self.decide(fake, "request_changes")  # sans commentaire : la discussion en tient lieu
        self.assertEqual(r.returncode, 0, r.stderr)
        dec = next(b for p, b in fake.posts if p.endswith("/decide"))
        self.assertEqual(dec["decision"], "request_changes")
        c = dec["comment"]
        self.assertTrue(c.startswith("### 💬 Ce qu'on s'est dit"), c)
        self.assertIn("Résumé :\n- réutiliser withQuery()", c)
        self.assertIn("- Humain : message 0", c)
        self.assertIn("- Agent : message 3", c)
        self.assertNotIn("note de travail", c)
        self.assertIn("/discussions/d9/worktree-unlock", [p for p, _ in fake.posts])

    def test_comment_comes_first_and_a_summary_failure_keeps_the_messages(self):
        fake = Fake()
        fake.with_disc()
        fake.summary = ""
        self.cfg(fake)
        r = self.decide(fake, "approve", "Go")
        self.assertEqual(r.returncode, 0, r.stderr)
        c = next(b for p, b in fake.posts if p.endswith("/decide"))["comment"]
        self.assertTrue(c.startswith("Go\n\n### 💬 Ce qu'on s'est dit"))
        self.assertNotIn("Résumé", c)
        self.assertIn("Les 4 derniers messages", c)

    def test_other_gates_do_not_discuss(self):
        fake = Fake()
        fake.runs[CHAIN][0]["step_results"][0]["step_name"] = "gate_pr"
        fake.defs[CHAIN] = [{"name": "gate_pr", "step_type": {"type": "Gate"}}]
        self.cfg(fake)
        r = self.decide(fake, "discuss")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Seule la gate du plan", r.stderr)


if __name__ == "__main__":
    unittest.main()
