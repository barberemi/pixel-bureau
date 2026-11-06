"""Modèles incarnés par des agents, #78 (python3 -m unittest tests/test_models.py) : revue de PR (cron, sous-workflow, à
la demande), réestimer, issue GitHub, m'affecter et me désaffecter, rendus sans valeur d'installation ; étapes
facultatives ; boutons en repli quand tu n'as pas ton workflow ; personnages du pack qui les incarnent."""
import contextlib, copy, importlib, io, json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble, templates  # noqa: E402

BASE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
TPL = templates.load_templates()
MODELS = ("review_child", "review_one", "review_cron", "estimate", "issue", "ticket", "assign", "unassign", "env", "deploy", "ai_time", "fastly_purge", "traductions")
GH = "12121212-3434-5656-7878-909090909090"
CHILD = "abababab-0000-4000-8000-000000000001"
PAGE = "cdcdcdcd-0000-4000-8000-000000000002"


def cfg(**over):
    c = copy.deepcopy(BASE)
    c["jira"] = {**c["jira"], "config_id": "abcdefab-cdef-abcd-efab-cdefabcdefab", "points_fields": ["customfield_200", "customfield_100"],
                 "statuses": {"À faire": "todo", "En cours": "doing", "Bloqué": "doing", "Fini": "done"}}
    c["github"] = {**c.get("github", {}), "repo": "vance/frigo", "config_id": GH}
    c["models"] = {"review_child": CHILD}
    c.update(over)
    return c


def steps(key, c):
    return {s["name"]: s for s in templates.render(TPL[key], c)["steps"]}


class ModelsTest(unittest.TestCase):
    def test_rendered_without_placeholders_nor_reference_installation(self):
        c = cfg(review={"page_id": PAGE})
        for key in MODELS:
            out = json.dumps(templates.render(TPL[key], c), ensure_ascii=False)
            self.assertNotIn("@@", out, key)
            text = json.dumps(TPL[key], ensure_ascii=False)
            self.assertFalse(re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", text), key)  # aucun id Kronn
            self.assertFalse(re.findall(r"customfield_\d+|/Users/|/home/", text), key)  # ni champ Jira ni chemin d'une machine
            local = os.path.join(ROOT, "bureau.config.json")  # l'installation de référence, quand elle est là
            if os.path.exists(local):
                inst = json.loads(Path(local).read_text())
                for word in {(inst.get("github") or {}).get("repo", "").split("/")[0], (inst.get("jira") or {}).get("project"),
                             (inst.get("github") or {}).get("login")} - {"", None}:
                    self.assertFalse(re.search(r"\b" + re.escape(word) + r"\b", text), f"{key} : {word}, valeur de l'installation")

    def test_review_uses_the_kronn_github_connection_child_and_team_guidance(self):
        c = cfg(review={"guidelines": "Tutoie l'auteur.", "skill_ids": ["php", "custom-maison"], "repos": ["vance/api", "vance/frigo"]})
        child = steps("review_child", c)
        self.assertEqual(child["fetch_files"]["api_config_id"], GH)
        avis = child["avis"]
        self.assertIn("Tutoie l'auteur.", avis["prompt_template"])
        self.assertIn("Grille de revue de PR", avis["prompt_template"])  # tools/review_rubric.md recopié
        self.assertTrue(avis["prompt_template"].startswith("Review la PR #{{state.pr}} (`{{state.repo}}`) · poste avis"))  # coût
        self.assertEqual((avis["agent_settings"]["tier"], avis["skill_ids"]), ("reasoning", ["php", "custom-maison"]))  # l'avis tranche
        self.assertIn("ticket.md", avis["prompt_template"])
        self.assertIn("observation.md", avis["prompt_template"])
        # postes : un sous-workflow chacun, leur modèle et leurs skills (l'équipe en plus pour ceux qui lisent le code)
        self.assertEqual([s["name"] for s in templates.render(TPL["review_child"], c)["steps"]][5:11],
                         ["write_ctx", "contexte", "docs", "lecture", "securite", "avis"])
        want = {"contexte": ("default", []), "docs": ("default", []), "lecture": ("reasoning", ["testing", "php", "custom-maison"]),
                "securite": ("default", ["security", "php", "custom-maison"])}
        for p, (tier, skills) in want.items():
            agent = steps(f"review_{p}", c)["agent"]
            self.assertEqual((agent["agent_settings"]["tier"], agent["skill_ids"]), (tier, skills), p)
            self.assertEqual(child[p]["sub_workflow_variables"], {"pr": "{{state.pr}}", "repo": "{{state.repo}}"})
        self.assertEqual(len(templates.render(TPL["review_child"], cfg(review={"page_id": PAGE}))["steps"]), 18)  # plafond de Kronn : 20
        # jamais une review vide (#2060) : l'avis sait où est sa copie de travail et dit son échec ; la garde de map_event
        # relance l'avis une fois, puis finit sans poster
        self.assertIn('echo "---STATE:root=$racine---"', child["setup"]["exec_args"][1])
        self.assertIn('{{state.root ?? "."}}/.kronn/pr-{{state.pr}}/.review-context.json', avis["prompt_template"])
        self.assertIn('statut: \"echec\"', avis["prompt_template"])
        self.assertEqual(avis["output_format"]["schema"]["properties"]["statut"]["enum"], ["ok", "echec"])
        me = child["map_event"]
        self.assertEqual(me["exec_args"][2:], ["garde", "{{state.pr}}", '{{steps.avis.data.verdict ?? ""}}', "{{state.is_own}}"])
        self.assertEqual(me["on_result"], [{"contains": "exit_7", "action": {"type": "Goto", "step_name": "avis", "max_iterations": 1}},
                                           {"contains": "exit_8", "action": {"type": "Goto", "step_name": "skip_note"}}])
        self.assertIn(".kronn/vide-$n", child["skip_note"]["exec_args"][1])
        # le contexte lit la PR (gh) puis son ticket dans Jira, avant l'agent ; sans Jira, le ticket n'est pas lu
        ctx = steps("review_contexte", c)
        self.assertEqual(list(ctx), ["cle", "jira", "ticket", "entree", "agent", "rapport"])
        self.assertEqual((ctx["jira"]["api_endpoint_path"], ctx["jira"]["api_method"]), ("{{steps.cle.data.stdout}}", "GET"))
        self.assertEqual(ctx["jira"]["on_result"], [{"contains": "ERROR", "action": {"type": "Goto", "step_name": "ticket"}}])
        self.assertEqual(ctx["ticket"]["exec_args"][-1], "{{steps.jira.data_json}}")
        self.assertEqual(list(steps("review_contexte", cfg(jira={}))), ["cle", "entree", "agent", "rapport"])
        self.assertEqual(child["write_ctx"]["exec_timeout_secs"], 120)
        tuned = steps("review_lecture", cfg(review={"postes": {"lecture": {"tier": "default", "model": "sonnet"}}}))["agent"]
        self.assertEqual(tuned["agent_settings"], {"tools": {"cli": ["Read", "Grep", "Glob", "Bash"], "kronn_internal": []}, "tier": "default", "model": "sonnet"})
        # la review vérifiée par la garde est postée par gh (signature reconnue par write_ctx), action externe pour le shadow
        self.assertEqual(child["post"]["exec_args"][2:], ["poster", "{{state.pr}}", "{{state.repo}}", "{{steps.whoami.data.login}}",
                                                          "{{state.head_sha}}", "{{steps.avis.agent}}", "{{steps.avis.model}}"])
        self.assertTrue(child["post"]["external_effect"])
        self.assertEqual([r["action"]["step_name"] for r in child["post"]["on_result"]], ["skip_note", "skip_note"])
        self.assertNotIn("post_fallback", child)
        self.assertIn("review.json", avis["prompt_template"] + child["map_event"]["description"])
        self.assertIn("toute la review est rédigée en FRANÇAIS", avis["prompt_template"])
        self.assertIn("dans la langue de la PR", steps("review_child", cfg(review={"langue": "pr"}))["avis"]["prompt_template"])
        cron = steps("review_cron", c)
        self.assertEqual(json.loads(cron["repos"]["json_data_payload"]), [{"repo": "vance/api"}, {"repo": "vance/frigo"}])
        self.assertEqual(cron["review_each"]["sub_workflow_id"], CHILD)
        self.assertEqual(json.loads(cron["prefilter"]["exec_args"][3]), ["skip-auto-review"])  # labels ignorés : défaut
        pack = steps("review_cron", cfg(review={"labels_ignores": ["skip-auto-review", "To-Test", " to-deploy ", ""]}))
        self.assertEqual(json.loads(pack["prefilter"]["exec_args"][3]), ["skip-auto-review", "to-test", "to-deploy"])
        self.assertEqual(steps("review_one", c)["review"]["sub_workflow_id"], CHILD)
        self.assertEqual(templates.render(TPL["review_cron"], c)["trigger"]["schedule"], templates.REVIEW_SCHEDULE)

    def test_without_recap_page_its_steps_go_and_jumps_follow(self):
        child = steps("review_child", cfg())
        for gone in ("build_row", "publish"):
            self.assertNotIn(gone, child)
        self.assertEqual(child["reply"]["on_result"][0]["action"]["step_name"], "skip_note")  # au lieu de build_row
        self.assertNotIn("cost", steps("review_one", cfg()))
        with_page = steps("review_child", cfg(review={"page_id": PAGE}))
        self.assertEqual(with_page["publish"]["page_publish"]["page_id"], PAGE)
        self.assertEqual([(w["dataset"], w["value_from"]) for w in with_page["publish"]["page_publish"]["writes"]],
                         [("reviews", "steps.build_row.data.stdout"), ("review_meta", "steps.post.data.stdout")])  # la page
        self.assertIn(f'"page_id": "{PAGE}"', steps("review_one", cfg(review={"page_id": PAGE}))["cost"]["exec_args"][1])

    def test_skipped_without_their_connection(self):
        no_gh = cfg(github={"repo": "vance/frigo"})
        for key in ("review_child", "review_one", "review_cron", *(f"review_{p}" for p in templates.REVIEW_POSTES)):
            self.assertTrue(templates.skipped(key, no_gh), key)
            self.assertFalse(templates.skipped(key, cfg()), key)
        no_jira = cfg(jira={})
        for key in ("estimate", "assign", "unassign"):
            self.assertTrue(templates.skipped(key, no_jira), key)
        self.assertFalse(templates.skipped("issue", no_jira))

    def test_estimate_writes_the_board_points_field(self):
        s = steps("estimate", cfg())
        self.assertEqual(s["set_sp"]["api_body"], {"fields": {"customfield_200": "{{steps.sp_num.data.sp}}"}})
        names = list(s)
        # tout ce qui peut échouer passe avant l'écriture : une réestimation n'est jamais posée sans son commentaire
        for avant in ("get_ticket", "old_label", "sp_text", "sp_num", "raison_txt"):
            self.assertLess(names.index(avant), names.index("set_sp"), avant)
        self.assertLess(names.index("set_sp"), names.index("comment"))
        body = s["comment"]["api_body"]["body"]
        self.assertIn("{{steps.sp_text.data.stdout}}", body)  # la nouvelle valeur normalisée, comme l'ancienne
        self.assertIn("{{steps.raison_txt.data.stdout}}", body)
        self.assertNotIn("{{raison}}", body)
        run = lambda step, v: subprocess.run([sys.executable, *s[step]["exec_args"][:2], v], capture_output=True, text=True)  # noqa: E731
        self.assertEqual([run("sp_text", v).stdout for v in ("05", "5.50", " 8 ", "0.5")], ["5", "5.5", "8", "0.5"])
        self.assertEqual(run("raison_txt", "  voir le player \n").stdout, "voir le player")
        self.assertNotIn("chr(92)", s["raison_txt"]["exec_args"][1])  # le script n'émet jamais de barre inversée : le formulaire la refuse
        vide = run("raison_txt", "   \n ")  # une raison faite d'espaces passe le formulaire : le run s'arrête avant l'écriture
        self.assertNotEqual(vide.returncode, 0)
        self.assertIn("Raison vide", vide.stderr)
        self.assertNotIn("jira.points_fields", s["get_ticket"]["description"])
        # tant qu'on ne sait pas ce que Kronn fait d'un guillemet dans le corps du commentaire, la saisie le refuse : le
        # commentaire ne peut pas échouer après l'écriture des points à cause de la raison
        motif = re.compile({x["name"]: x for x in templates.render(TPL["estimate"], cfg())["variables"]}["raison"]["pattern"])
        for ok in ("L'intégration du player demande aussi de reprendre le tracking.", "voir « DM-12 » [note] *x*"):
            self.assertTrue(motif.fullmatch(ok), ok)
        for ko in ('a"b', "a\nb", "a\rb", "a\\b", "", "reprise du {panel}", "a}b"):
            self.assertFalse(motif.fullmatch(ko), repr(ko))
        self.assertEqual(run("old_label", "8.0").stdout, "8")
        for vide in ("", '""', "null", "None", "  "):  # un champ sans valeur, quel que soit son rendu par Kronn
            self.assertEqual(run("old_label", vide).stdout, "non estimé", repr(vide))
        self.assertNotEqual(run("old_label", "beaucoup").returncode, 0)  # illisible : le run s'arrête, avant toute écriture
        v = {x["name"]: x for x in templates.render(TPL["estimate"], cfg())["variables"]}
        self.assertEqual(v["jira_ticket_key"]["pattern"], "^" + cfg()["jira"]["project"] + "-[0-9]+$")  # le projet du board seulement
        self.assertRegex(v["jira_ticket_key"]["placeholder"], v["jira_ticket_key"]["pattern"])  # l'exemple du formulaire passe le pattern
        self.assertEqual({x["name"]: x for x in templates.render(TPL["estimate"], cfg(jira={**cfg()["jira"], "project": ""}))["variables"]}
                         ["jira_ticket_key"]["pattern"], "^[A-Z][A-Z0-9]+-[0-9]+$")
        self.assertEqual([v["name"] for v in templates.render(TPL["estimate"], cfg())["variables"]],
                         list(assemble.LAUNCH_VARS["estimate"].values()))  # le bouton Réestimer le lance sans renommage

    def test_assign_picks_the_transition_without_hardcoded_id(self):
        transitions = {"transitions": [{"id": "5", "to": {"name": "Bloqué", "statusCategory": {"key": "indeterminate"}}},
                                       {"id": "11", "to": {"name": "En cours", "statusCategory": {"key": "indeterminate"}}},
                                       {"id": "2", "to": {"name": "À faire", "statusCategory": {"key": "new"}}}]}
        for key, want in (("assign", "5"), ("unassign", "2")):  # « Bloqué » est aussi « doing » chez cette équipe
            ch = steps(key, cfg())["choose"]
            r = subprocess.run(["python3", *ch["exec_args"]], input=json.dumps(transitions), capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (0, want), key)
            self.assertEqual(steps(key, cfg())["transition"]["api_body"]["bulkTransitionInputs"][0]["transitionId"], "{{steps.choose.data.stdout}}")
        ch = steps("assign", cfg(jira={**cfg()["jira"], "statuses": {"In Progress": "doing"}}))["choose"]
        r = subprocess.run(["python3", *ch["exec_args"]], input=json.dumps(transitions), capture_output=True, text=True)
        self.assertEqual(r.stdout, "5")  # aucun nom connu : la première de la bonne catégorie
        r = subprocess.run(["python3", *ch["exec_args"]], input=json.dumps({"transitions": []}), capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_move_goes_through_its_column_when_jira_has_no_direct_transition(self):
        """Déplacer un ticket : sans transition directe (Reopen -> To Review), un premier saut vers un statut de la même
        colonne (le principal d'abord), puis un second saut direct ; jamais par une autre colonne ; déjà arrivé : DEJA."""
        c = cfg(jira={**cfg()["jira"], "statuses": {"À faire": "todo", "En cours": "doing", "Bloqué": "doing", "Reopen": "doing",
                                                     "To Review": "review", "Fermé": "done"}})
        st = steps("move", c)
        tr = lambda *t: json.dumps({"transitions": [{"id": i, "to": {"name": n}} for i, n in t]})  # noqa: E731
        iss = lambda name: json.dumps({"fields": {"status": {"name": name}}})  # noqa: E731

        def choose(step, transitions, cur, want="To Review"):
            args = [a.replace("{{target_status}}", want) for a in st[step]["exec_args"]]
            r = subprocess.run(["python3", *args], input=transitions + "\n===SEP===\n" + iss(cur), capture_output=True, text=True)
            return r.returncode, r.stdout or r.stderr.strip()
        reopen = tr(("1", "Duplicate"), ("8", "Bloqué"), ("11", "En cours"), ("2", "Fermé"), ("4", "À faire"))
        self.assertEqual(choose("choose", reopen, "Reopen"), (0, "11"))  # En cours, le principal de la colonne, avant Bloqué
        self.assertEqual(choose("choose", tr(("21", "To Review"), ("4", "À faire")), "En cours"), (0, "21"))  # direct
        self.assertEqual(choose("choose", tr(("2", "Fermé"), ("4", "À faire")), "Reopen")[0], 1)  # jamais hors de la colonne
        self.assertEqual(choose("choose", reopen, "To Review"), (3, "DEJA"))  # code 3 : saut à « fin »
        self.assertEqual(choose("choose2", tr(("21", "To Review")), "En cours"), (0, "21"))  # second saut
        self.assertEqual(choose("choose2", reopen, "Reopen")[0], 1)  # le second saut ne fait jamais de détour
        self.assertEqual(choose("choose2", reopen, "To Review"), (3, "DEJA"))  # premier saut direct : saut à « fin »
        body = lambda n: st[n]["api_body"]["bulkTransitionInputs"][0]["transitionId"]  # noqa: E731
        self.assertEqual((body("transition"), body("transition2")), ("{{steps.choose.data.stdout}}", "{{steps.choose2.data.stdout}}"))
        self.assertTrue(st["choose2"]["exec_stdin"].endswith("{{steps.apres.data}}"))
        self.assertEqual(st["verifie"]["exec_stdin"], "{{steps.apres2.data}}")
        self.assertEqual(steps("move", cfg(jira={**cfg()["jira"], "statuses": {}}))["choose"]["exec_args"][3], "")  # sans réglage

    def test_move_to_doing_assigns_me_when_nobody_has_the_ticket(self):
        """Déplacer vers la colonne En cours : un ticket que personne n'a est affecté au compte de la connexion Jira (lu
        par /myself) avant la transition ; à moi ou à quelqu'un d'autre, ou vers une autre colonne : saut aux transitions."""
        c = cfg(jira={**cfg()["jira"], "statuses": {"À faire": "todo", "En cours": "doing", "Reopen": "doing", "To Review": "review"}})
        st = steps("move", c)
        self.assertEqual([s for s in st][:6], ["avant", "whoami", "qui", "affecte", "pris", "transitions"])
        self.assertIn("assignee", st["avant"]["api_query"]["fields"])
        self.assertEqual(st["qui"]["on_result"], [{"contains": "exit_3", "action": {"type": "Goto", "step_name": "transitions"}}])
        for n in ("choose", "choose2"):
            self.assertEqual(st[n]["on_result"], [{"contains": "exit_3", "action": {"type": "Goto", "step_name": "fin"}}])
        self.assertEqual(list(st)[-1], "fin")
        self.assertEqual(st["affecte"]["api_body"]["fields"]["assignee"]["accountId"], "{{steps.whoami.data.accountId}}")
        me = json.dumps({"accountId": "moi"})

        def qui(want, assignee=None, who=me, statuses=None):
            args = [a.replace("{{target_status}}", want) for a in (steps("move", cfg(jira={**c["jira"], "statuses": statuses}))
                                                                   if statuses is not None else st)["qui"]["exec_args"]]
            t = json.dumps({"fields": {"status": {"name": "À faire"}, "assignee": assignee}})
            r = subprocess.run(["python3", *args], input=who + "\n===SEP===\n" + t, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0 if r.stdout == "AFFECTER" else 3, r.stdout)  # PASSE : code 3, le signal de Kronn
            return r.stdout
        self.assertEqual(qui("En cours"), "AFFECTER")
        self.assertEqual(qui("en cours"), "AFFECTER")  # casse ignorée
        self.assertEqual(qui("Reopen"), "AFFECTER")  # tout statut de la colonne En cours
        self.assertIn("PASSE", qui("En cours", {"accountId": "autre", "displayName": "Pam"}))  # jamais volé
        self.assertIn("PASSE", qui("En cours", {"accountId": "moi", "displayName": "Michael"}))  # déjà à moi
        self.assertIn("PASSE", qui("To Review"))  # autre colonne
        self.assertIn("PASSE", qui("En cours", who="{}"))  # compte inconnu
        self.assertIn("PASSE", qui("En cours", statuses={}))  # sans jira.statuses
        pris = lambda got: subprocess.run(["python3", *st["pris"]["exec_args"]], input=me + "\n===SEP===\n" + json.dumps(  # noqa: E731
            {"fields": {"assignee": {"accountId": got}}}), capture_output=True, text=True)
        self.assertEqual((pris("moi").returncode, pris("moi").stdout), (0, "affecte"))
        self.assertEqual(pris("autre").returncode, 0)  # course perdue : le déplacement continue

    def test_workflows_stay_within_kronn_step_limit(self):
        """Kronn refuse un workflow de plus de 20 étapes (« Too many steps (21, max 20) » : le cron équipe n'a pas été
        publié le 2026-10-28)."""
        for key, tpl in TPL.items():
            self.assertLessEqual(len((tpl.get("definition") or {}).get("steps") or []), 20, key)

    def test_on_result_rules_only_match_kronn_signals(self):
        """Kronn ne compare on_result qu'aux lignes « [SIGNAL: …] » (OK, ERROR, exit_N, PARTIAL, PENDING ; SUBWF_FAILED d'un
        sous-workflow en échec), jamais au texte écrit par l'étape : une règle sur « DEJA » ou « PASSE » ne se déclenche
        jamais (move publié le 2026-10-28)."""
        for key, tpl in TPL.items():
            for s in (tpl.get("definition") or {}).get("steps") or []:
                for rule in s.get("on_result") or []:
                    self.assertRegex(rule["contains"], r"^(OK|ERROR|PARTIAL|PENDING|PAGINATION_TRUNCATED|TRIGGER_REFUSED|SUBWF_FAILED|exit_\d+|http_\d+)$",
                                     f"{key}.{s['name']}")

    def test_issue_finds_gh_and_its_recap_discussion_is_optional(self):
        s = steps("issue", cfg())
        self.assertNotIn("post", s)
        self.assertIn("vance/frigo", s["rediger"]["prompt_template"])  # dépôt par défaut : le dépôt principal
        self.assertIn("shutil.which('gh')", s["creer"]["exec_args"][1])
        self.assertIn("post", steps("issue", cfg(issue={"discussion": "dddddddd-0000-4000-8000-000000000003"})))

    def test_buttons_fall_back_to_the_models(self):
        c = cfg(models={"review_one": "aaaa0000-0000-4000-8000-000000000000", "estimate": "eeee0000-0000-4000-8000-000000000000"})
        c.pop("launch", None)
        ids = assemble.action_ids(c)
        self.assertEqual((ids["review"], ids["estimate"]), (c["models"]["review_one"], c["models"]["estimate"]))
        c["launch"] = {"review": "ffff0000-0000-4000-8000-000000000000"}
        self.assertEqual(assemble.action_ids(c)["review"], "ffff0000-0000-4000-8000-000000000000")  # ton workflow l'emporte
        self.assertIn('"review":true', assemble.build(demo=False, cfg={**c, "launch": {}}))

    def test_pack_persona_embodies_a_model(self):
        tmp = tempfile.mkdtemp()
        pack = os.path.join(tmp, "pack")
        import shutil
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), pack)
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"agents": [
            {"key": "mose", "name": "Mose", "role": "Relit une PR", "model": "review_one"},
            {"key": "dwight", "name": "Dwight", "role": "Revue des PR", "model": ["review_cron", "review_child"]}]}))
        c = {**cfg(models={"review_one": "aaaa1111-0000-4000-8000-000000000000", "review_cron": "bbbb2222-0000-4000-8000-000000000000",
                           "review_child": CHILD}), "team": pack, "agents": [{"key": "dwight", "wf": ["99999999"]}]}
        a = assemble.merged(c)["agents"]
        self.assertEqual(a[0], {"key": "dwight", "name": "Dwight", "role": "Revue des PR", "wf": ["99999999"]})  # rattaché par la config
        self.assertEqual(a[1], {"key": "mose", "name": "Mose", "role": "Relit une PR", "wf": ["aaaa1111"]})  # d'office, par son modèle
        # un bouton des fiches aussi : workflow du Bureau (actions.rebase) ou le tien (launch.env), jamais proposé par l'installateur
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"agents": [
            {"key": "jim", "name": "Jim", "role": "Remettre une PR à jour", "model": "rebase"},
            {"key": "kevin", "name": "Kevin", "role": "Env de branche", "model": "env"}]}))
        c = {**cfg(actions={"rebase": "cccc3333-0000-4000-8000-000000000000"}, launch={"env": {"wf": "dddd4444-0000-4000-8000-000000000000"}}),
             "team": pack, "agents": []}
        self.assertEqual([(x["key"], x["wf"]) for x in assemble.merged(c)["agents"]], [("jim", ["cccc3333"]), ("kevin", ["dddd4444"])])
        shutil.rmtree(tmp)

    def test_env_branch_model_relabels_the_pr_and_comes_from_the_team_pack(self):
        """Modèle env : label de l'équipe (env.label du pack, env-branch par défaut) en argument du script, jamais dans le
        code ; le bouton s'y rabat sans launch.env, avec le dépôt et le n° de la PR, sans variable action ; dépôts du pack."""
        tmp = tempfile.mkdtemp()
        pack = os.path.join(tmp, "pack")
        import shutil
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), pack)
        self.assertEqual(steps("env", cfg())["relabel"]["exec_args"][-4:], ["{{pr_number}}", "{{repo}}", "env-branch", "vance/frigo"])
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"env": {"label": "preview", "repos": ["vance/frigo", "vance/api"]}}))
        c = {**cfg(models={"env": "eeee1111-0000-4000-8000-000000000000"}), "team": pack}
        c.pop("launch", None)
        self.assertEqual(steps("env", c)["relabel"]["exec_args"][-2:], ["preview", "vance/frigo vance/api"])  # dépôts du pack : les seuls acceptés
        d = templates.render(TPL["env"], c)
        self.assertEqual((d["concurrency_limit"], d["concurrency_key"]), (1, "{{repo}}|{{pr_number}}"))  # deux lancements sur la même PR ne s'entrelacent pas
        self.assertEqual([v["name"] for v in templates.render(TPL["env"], c)["variables"]], ["pr_number", "repo"])
        self.assertEqual(assemble.action_ids(c)["env"], c["models"]["env"])
        html = assemble.build(demo=False, cfg=c)
        spec = json.loads(re.search(r'data-action-id="bureau-env">(.*?)</script>', html, re.S).group(1))
        self.assertEqual([v["name"] for v in spec["values"]], ["pr_number", "repo"])
        self.assertEqual(assemble.env_repos(c), ["vance/frigo", "vance/api"])
        self.assertFalse(templates.skipped("env", c))
        self.assertTrue(templates.skipped("env", cfg(github={})))  # aucun dépôt
        shutil.rmtree(tmp)

    def test_env_branch_script_relabels_without_failing_when_the_label_is_absent(self):
        """Le script : retrait du label sans erreur s'il est absent, puis ajout ; PR introuvable : code 2 (faux gh)."""
        tmp = tempfile.mkdtemp()
        log = os.path.join(tmp, "gh.log")
        Path(os.path.join(tmp, "gh")).write_text(f"""#!/bin/sh
echo "$*" >> {log}
case "$*" in *"--json state"*) [ "$3" = "404" ] && exit 1; [ "$3" = "7" ] && echo MERGED || echo OPEN; exit 0 ;;
  *"--json labels"*) [ "$3" = "15" ] && exit 1; [ "$3" = "13" -o "$3" = "14" ] && echo env-branch; echo autre-label; exit 0 ;;
  *--remove-label*) [ "$3" = "14" ] && exit 1; exit 0 ;; esac
exit 0
""")
        os.chmod(os.path.join(tmp, "gh"), 0o755)
        Path(os.path.join(tmp, "sleep")).write_text("#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(tmp, "sleep"), 0o755)
        args = steps("env", cfg())["relabel"]["exec_args"]
        env = {"PATH": tmp + ":/usr/bin:/bin"}
        r = subprocess.run(["bash", *args[:3], "12", "vance/frigo", "env-branch", "vance/frigo vance/api"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("env-branch reposé sur vance/frigo#12", r.stdout)
        self.assertIn("onglet Actions", r.stdout)
        self.assertNotIn("isDraft", Path(log).read_text())  # plus d'alerte sur les drafts : aucune CI de l'équipe ne les filtre
        calls = Path(log).read_text().splitlines()
        # label absent (PR 12) : rien à retirer, il est posé ; label présent (PR 13) : retiré puis reposé
        self.assertFalse(any("--remove-label" in c for c in calls))
        self.assertTrue(any("pr edit 12 -R vance/frigo --add-label env-branch" in c for c in calls))
        r = subprocess.run(["bash", *args[:3], "13", "vance/frigo", "env-branch", "vance/frigo"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        calls = Path(log).read_text().splitlines()
        self.assertLess(calls.index("pr edit 13 -R vance/frigo --remove-label env-branch"), calls.index("pr edit 13 -R vance/frigo --add-label env-branch"))
        # label présent mais retrait en échec (PR 14), labels illisibles (PR 15) : code 3, jamais reposé (le reposer ne relancerait rien)
        for n in ("14", "15"):
            r = subprocess.run(["bash", *args[:3], n, "vance/frigo", "env-branch", "vance/frigo"], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 3, (n, r.stdout))
            self.assertFalse(any(f"pr edit {n} -R vance/frigo --add-label" in c for c in Path(log).read_text().splitlines()), n)
        avant = len(Path(log).read_text().splitlines())
        # PR introuvable, PR mergée (son env ne serait jamais supprimé), dépôt hors du réglage (même préfixe compris) : code 2
        for n, repo in (("404", "vance/frigo"), ("7", "vance/frigo"), ("12", "vance/autre"), ("12", "vance/fri"), ("12", "")):
            r = subprocess.run(["bash", *args[:3], n, repo, "env-branch", "vance/frigo vance/api"], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 2, (n, repo, r.stdout))
        self.assertIn("MERGED", subprocess.run(["bash", *args[:3], "7", "vance/frigo", "env-branch", "vance/frigo"], capture_output=True, text=True, env=env).stdout)
        self.assertFalse(any("label" in c for c in Path(log).read_text().splitlines()[avant:]))  # aucun label touché après un refus
        import shutil
        shutil.rmtree(tmp)

    def test_deploy_model_targets_only_the_team_nonprod_envs(self):
        """Modèle deploy : dépôts et envs du réglage deploy (pack), workflow du réglage ou staging_workflow du dépôt ;
        bouton avec le n° de PR, le dépôt et l'env de la ligne actions.deploys ; rien sans dépôt réglé."""
        import shutil
        tmp = tempfile.mkdtemp()
        pack = os.path.join(tmp, "pack")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), pack)
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"deploy": {"repos": {
            "vance/frigo": {"envs": {"dev": {"envchoice": "dev"}, "stg": {"envchoice": "stg"}}},
            "vance/api": {"workflow": "Deploy-NonProd.yml", "envs": {"dev": {"env": "dev"}}},
            "vance/sans": {"envs": {"dev": {}}}}}}))  # ni workflow ni staging_workflow : ignoré
        c = {**cfg(models={"deploy": "dddd1111-0000-4000-8000-000000000000"}), "team": pack}
        c["github"] = {**c["github"], "staging_workflow": "CD-NONPROD.yml"}
        self.assertEqual(assemble.deploy_envs(c), {"vance/frigo": ["dev", "stg"], "vance/api": ["dev"]})
        self.assertEqual(steps("deploy", c)["dispatch"]["exec_args"][-3:], ["{{repo}}", "{{pr_number}}", "{{env}}"])
        self.assertEqual([v["name"] for v in templates.render(TPL["deploy"], c)["variables"]], ["pr_number", "repo", "env"])
        html = assemble.build(demo=False, cfg=c)
        spec = json.loads(re.search(r'data-action-id="bureau-deploy">(.*?)</script>', html, re.S).group(1))
        self.assertEqual(spec["target_id"], c["models"]["deploy"])
        self.assertEqual([v["source_ref"] for v in spec["values"]], ["<page.dataset.actions.deploys.find(id).n>",
                         "<page.dataset.actions.deploys.find(id).repo>", "<page.dataset.actions.deploys.find(id).env>"])
        self.assertFalse(templates.skipped("deploy", c))
        self.assertTrue(templates.skipped("deploy", cfg()))  # aucun réglage deploy
        self.assertEqual(assemble.deploy_envs({**c, "models": {}}), {})  # modèle pas installé : pas de bouton
        shutil.rmtree(tmp)

    def test_bureau_skills_are_shared_by_the_review_and_the_chain(self):
        """Un savoir-faire, un skill (skills/*.md) : la revue de PR et la chaîne chargent les mêmes, par leur id rangé
        dans skills.<clé> ; pas encore publiés, ils sont omis et la grille de l'avis est recopiée dans son prompt."""
        ids = {k: f"custom-bureau-{k}" for k in templates.BUREAU_SKILLS}
        c = cfg(skills=ids, review={"page_id": PAGE})
        skill_ids = lambda key, step: steps(key, c)[step]["skill_ids"]  # noqa: E731
        self.assertEqual(skill_ids("review_lecture", "agent"), ["testing", ids["recherches"], ids["tests"]])
        self.assertEqual(skill_ids("review_contexte", "agent"), [ids["exigences"]])
        self.assertEqual(skill_ids("review_docs", "agent"), [ids["doc"]])
        self.assertEqual(steps("review_child", c)["avis"]["skill_ids"][:3], [ids["grille"], ids["recherches"], ids["exigences"]])
        self.assertEqual(skill_ids("impl_tests", "propose")[-1:], [ids["tests"]])
        self.assertTrue({ids["recherches"], ids["exigences"], ids["doc"]} <= set(skill_ids("impl_controles", "parallele")))
        avis = steps("review_child", c)["avis"]["prompt_template"]
        self.assertIn("(le skill « Bureau · grille de revue de PR », chargé avec cette étape)", avis)
        self.assertNotIn("## Verdict", avis)  # la grille n'est plus recopiée
        sans = steps("review_child", cfg(review={"page_id": PAGE}))["avis"]
        self.assertIn("## Verdict", sans["prompt_template"])  # pas encore publiée : recopiée
        self.assertIn("Non vérifié, c'est une piste (`remarque`), pas un bloquant.", sans["prompt_template"])
        self.assertFalse([x for x in sans["skill_ids"] if x.startswith("bureau:")])
        # l'export remet l'emplacement, renvoi ou texte recopié
        live = templates.render(TPL["review_child"], c)
        back = templates.templatize("review_child", "workflow", live, c)["definition"]
        self.assertIn("@@skill:grille@@", next(x for x in back["steps"] if x["name"] == "avis")["prompt_template"])

    def test_bureau_skills_synced_before_the_workflows(self):
        calls, store = [], {}

        def call(method, path, body=None):
            calls.append((method, path))
            if method == "GET":
                return [{"id": i} for i in store]
            ident = path.split("/")[-1] if method == "PUT" else "custom-" + str(len(store))
            store[ident] = body
            return {"id": ident}
        c = {}
        ids = templates.sync_skills(call, c, say=lambda m: None)
        self.assertEqual(set(ids), set(templates.BUREAU_SKILLS))
        self.assertEqual(c["skills"], ids)
        self.assertEqual([m for m, _ in calls], ["GET"] + ["POST"] * len(ids))
        self.assertTrue(store[ids["grille"]]["content"].startswith("# Grille de revue de PR"))
        self.assertEqual(store[ids["grille"]]["category"], "Domain")
        calls.clear()
        templates.sync_skills(call, c, say=lambda m: None)
        self.assertEqual([m for m, _ in calls], ["GET"] + ["PUT"] * len(ids))  # déjà là : mis à jour, même id
        for k in templates.BUREAU_SKILLS:
            body = templates.skill_body(k)
            self.assertNotIn("@@", body["content"])
            self.assertNotIn("{{", body["content"])

    def test_no_gate_inside_a_sub_workflow(self):
        """Kronn refuse une gate dans un workflow lancé en sous-workflow (« un gate imbriqué n'est pas encore reprenable »)."""
        subs = {s.get("sub_workflow_id") for t in TPL.values() if t["kind"] == "workflow" for s in t["definition"].get("steps") or []
                if (s.get("step_type") or {}).get("type") == "SubWorkflow"}
        for key, t in TPL.items():
            if t["kind"] == "workflow" and f"@@models.{key}@@" in subs:
                gates = [s["name"] for s in t["definition"]["steps"] if (s.get("step_type") or {}).get("type") == "Gate"]
                self.assertEqual(gates, [], key)

    def test_chain_retours_runs_the_fix_steps_without_the_gate(self):
        """Le poste 💬 retours de la chaîne (sous-workflow, donc sans gate) enchaîne les mêmes sous-commandes de
        pr_update.py que « corriger les commentaires d'une PR », avec le même prompt ; la livraison repasse une fois."""
        def subs(key):
            return [s["exec_args"][2] for s in TPL[key]["definition"]["steps"]
                    if len(s.get("exec_args") or []) > 2 and "pr_update.py" in s["exec_args"][1]]
        # le n° de version dans le ticket (fix_jira_*) reste au workflow « corriger » : la chaîne suit le ticket à sa façon
        # fix_abort : « Changements » à la gate de corriger, que le poste de la chaîne n'a pas
        self.assertEqual(subs("impl_retours"), [x for x in subs("fix") if x.startswith("fix_") and not x.startswith("fix_jira_") and x != "fix_abort"])
        prompt = {(k, s["name"]): s.get("prompt_template") or "" for k in ("fix", "impl_retours") for s in TPL[k]["definition"]["steps"]}
        self.assertTrue(prompt[("impl_retours", "corrige")].startswith("@@text:tools/fix_prompt.md@@"))
        self.assertTrue(prompt[("fix", "fix")].startswith("@@text:tools/fix_prompt.md@@"))
        liv = {s["name"]: s for s in TPL["impl_livraison"]["definition"]["steps"]}
        self.assertEqual(list(liv)[-3:], ["retours", "repasse", "fin"])
        self.assertEqual(liv["repasse"]["on_result"][0]["action"], {"type": "Goto", "step_name": "revue", "max_iterations": 1})

    def test_ticket_model_follows_the_team_create_settings(self):
        """Modèle ticket (#77) : types et composants du réglage jira.create (pack), composant obligatoire avec une liste,
        points recopiés dans le champ du board seulement s'il n'est pas celui de l'écran de création ; rien sans Jira."""
        import shutil
        tmp = tempfile.mkdtemp()
        pack = os.path.join(tmp, "pack")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), pack)
        create = {"types": ["Story", "Bug", "Tâche"], "type": "Bug", "components": ["site-web", "intranet"],
                  "points_field": "customfield_100", "template": "~/Sites/frigo/docs/ticket.md"}
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"jira": {"create": create}}))
        c = {**cfg(models={"ticket": "tttt1111-0000-4000-8000-000000000000"}), "team": pack}
        out = templates.render(TPL["ticket"], c)
        var = {v["name"]: v for v in out["variables"]}
        self.assertEqual(list(var), ["intention", "discussion", "type", "points", "composant", "composant_2", "sprint", "parent"])
        # la discussion Kronn de l'investigation : facultative, son id ou son lien, passée au dossier qui la fige
        self.assertFalse(var["discussion"]["required"])
        for ok in ("5060c2da-c311-46e1-9afa-f4679b3743ac", "http://localhost:5173/discussions/5060c2da-c311-46e1-9afa-f4679b3743ac"):
            self.assertRegex(ok, "^(?:" + var["discussion"]["pattern"] + ")$")
        self.assertNotRegex("DM-1234", "^(?:" + var["discussion"]["pattern"] + ")$")
        self.assertEqual([o["value"] for o in var["type"]["control"]["options"]], ["Story", "Bug", "Tâche"])
        self.assertEqual(var["type"]["control"]["default_value"], "Bug")
        self.assertEqual([o["value"] for o in var["composant"]["control"]["options"]], ["site-web", "intranet"])
        self.assertTrue(var["composant"]["required"])
        self.assertFalse(var["composant_2"]["required"])
        self.assertEqual(var["intention"]["control"], {"type": "textarea"})
        st = {s["name"]: s for s in out["steps"]}
        # 2e étage : les postes (un sous-workflow chacun), l'aiguillage (3 tours au plus), puis un sous-workflow par ticket
        # le parent vérifié dans Jira dès le dossier, avant la rédaction (Jira n'accepte qu'une épic)
        self.assertEqual(list(st), ["dossier", "parent_cle", "parent_jira", "parent", "modele_cle", "modele_jira", "modele", "doublons_cle",
                                    "doublons_jira", "doublons", "recherche", "redaction", "critique", "aiguillage", "apercu", "relire",
                                    "chaque", "resultat"])
        # le ticket modèle du type demandé, lu dans Jira ; Jira en erreur : la structure par défaut
        self.assertEqual((st["modele_jira"]["api_endpoint_path"], st["modele_jira"]["api_query"]["fields"]),
                         ("{{steps.modele_cle.data.stdout}}", "summary,description"))
        self.assertEqual(st["modele_jira"]["on_result"][0]["action"]["step_name"], "modele")
        self.assertNotIn("external_effect", st["modele_jira"])
        self.assertEqual(st["parent_jira"]["api_endpoint_path"], "{{steps.parent_cle.data.stdout}}")
        self.assertEqual(st["dossier"]["exec_args"][-1], "{{discussion}}")
        self.assertNotIn("external_effect", st["parent_jira"])  # une lecture
        # les tickets ouverts proches, avant la rédaction ; Jira en erreur : on continue sans
        self.assertEqual((st["doublons_jira"]["api_endpoint_path"], st["doublons_jira"]["api_query"]["jql"]),
                         ("/rest/api/3/search/jql", "{{steps.doublons_cle.data.stdout}}"))
        self.assertEqual(st["doublons_jira"]["on_result"], [{"contains": "ERROR", "action": {"type": "Goto", "step_name": "doublons"}}])
        self.assertNotIn("external_effect", st["doublons_jira"])
        self.assertEqual(st["doublons"]["exec_args"][-1], "{{steps.doublons_jira.data_json}}")
        crit = next(s for s in templates.render(TPL["ticket_critique"], c)["steps"] if s["step_type"]["type"] == "Agent")
        self.assertNotIn("tools", crit["agent_settings"], "la critique relit le ticket source dans Jira, et le code")
        rech = next(s for s in templates.render(TPL["ticket_recherche"], c)["steps"] if s["step_type"]["type"] == "Agent")
        self.assertNotIn("tools", rech["agent_settings"], "la recherche a les MCP du projet, Jira compris")
        self.assertEqual(st["relire"]["gate_request_changes_target"], "redaction", "Changements : la rédaction reprend avec tes retours")
        self.assertIn("last_human_feedback", st["redaction"]["sub_workflow_variables"]["retours"])
        self.assertEqual(st["aiguillage"]["on_result"], [{"contains": "exit_3", "action": {"type": "Goto", "step_name": "redaction", "max_iterations": 2}}])
        self.assertEqual(st["chaque"]["sub_workflow_foreach_file"], ".kronn/tickets.json")
        self.assertTrue(out["workspace_config"]["require_isolation"], "le foreach écrit dans le dossier de travail du run")
        un = {s["name"]: s for s in templates.render(TPL["ticket_un"], c)["steps"]}
        self.assertEqual(list(un), ["sprints", "champs", "creer", "points_board", "resultat", "liens_corps", "liens"],
                         "chaque ticket : sa création, noté créé, puis ses liens « Blocks » avec ceux déjà créés")
        self.assertNotIn("on_result", un["resultat"], "les liens viennent après")
        self.assertEqual((un["liens"]["step_type"]["type"], un["liens"]["batch_items_from"]),
                         ("BatchApiCall", "{{steps.liens_corps.data.sources.l.items}}"), "un PUT par lien ; aucun lien, aucun appel")
        self.assertEqual((un["liens"]["api_method"], un["liens"]["api_endpoint_path"], un["liens"]["api_body"]),
                         ("PUT", "/rest/api/2/issue/{{steps.creer.data.key}}", "{{batch.item.body}}"))
        self.assertEqual(un["liens"]["batch_concurrent_limit"], 1, "même ticket : un appel à la fois")
        self.assertTrue(un["liens"]["external_effect"])
        self.assertEqual(un["liens_corps"]["collect_api_data"]["sources"][0]["quick_exec"]["args"][2:], ["lot", "liens", "{{steps.creer.data.key}}"])
        st = un
        self.assertEqual(st["points_board"]["api_body"], {"fields": {"customfield_200": "{{steps.champs.data.sources.f.board_sp}}"}})
        self.assertEqual(st["creer"]["api_body"], "{{steps.champs.data.sources.f.body}}")  # corps typé, jamais réinterprété
        self.assertEqual(assemble.page_config(assemble.merged(c))["ticket"], {"wf": "tttt1111", "postes_wf": []})
        # même champ à la création et sur le board : pas de recopie ; sans liste de composants : champ libre facultatif
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"jira": {"create": {"points_field": "customfield_200"}}}))
        out = templates.render(TPL["ticket"], c)
        self.assertNotIn("points_board", [s["name"] for s in templates.render(TPL["ticket_un"], c)["steps"]])
        # jira.create.board_copy à false : seule l'estimation de points_field est remplie, rien de recopié sur le board
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"jira": {"create": {"points_field": "customfield_300", "board_copy": False}}}))
        self.assertNotIn("points_board", [s["name"] for s in templates.render(TPL["ticket_un"], c)["steps"]])
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"jira": {"create": {"points_field": "customfield_200"}}}))
        var = {v["name"]: v for v in out["variables"]}
        self.assertNotIn("control", var["composant"])
        self.assertFalse(var["composant"]["required"])
        self.assertEqual([o["value"] for o in var["type"]["control"]["options"]], templates.CREATE_TYPES)
        self.assertTrue(templates.skipped("ticket", cfg(jira={})))
        self.assertTrue(templates.skipped("ticket_un", cfg(jira={})))
        self.assertIsNone(assemble.page_config(cfg())["ticket"])
        shutil.rmtree(tmp)

    def test_atelier_wf(self):
        """1er étage (#125) : préfixes des modèles impl* pour la page, qui sort leurs runs du RDC ; le lanceur (impl) reste
        au RDC, son agent y porte le carton de chaque ticket lancé (atelier_launcher)."""
        c = cfg(models={"impl": "aaaa1111-x", "impl_chain": "bbbb2222-x", "impl_code": "cccc3333-x", "review_child": "dddd4444-x"})
        self.assertEqual(assemble.page_config(c)["atelier_wf"], ["bbbb2222", "cccc3333"])
        self.assertEqual((assemble.page_config(c)["atelier_launcher"], assemble.page_config(cfg())["atelier_launcher"]), ("aaaa1111", ""))
        self.assertEqual(assemble.page_config(cfg())["atelier_wf"], [])
        self.assertEqual(assemble.page_config(c)["atelier_chain"], "bbbb2222")  # tickets sortis aujourd'hui
        self.assertEqual(assemble.page_config(cfg())["atelier_chain"], "")

    def test_revue_one_wf(self):
        """2e étage : la revue à la demande (review_one) lance un review_child par PR ; la page reconnaît son run pour
        ne pas lui donner un bureau en plus de celui de la PR."""
        c = cfg(models={"review_one": "aaaa1111-x", "review_child": "bbbb2222-x"})
        self.assertEqual(assemble.page_config(c)["revue_one_wf"], ["aaaa1111"])
        self.assertEqual(assemble.page_config(c)["revue_wf"], ["aaaa1111", "bbbb2222"])
        self.assertEqual(assemble.page_config(cfg())["revue_one_wf"], [])

    def test_deploy_script_dispatches_the_pr_branch_and_never_prod(self):
        """Le script : branche de la PR en --ref et inputs de l'env ; refus d'un env ou dépôt hors réglage (2), d'une PR
        fermée ou d'une fork (3), d'un workflow de prod (4) ; refus de GitHub (5). Faux gh."""
        import shutil
        tmp = tempfile.mkdtemp()
        log = os.path.join(tmp, "gh.log")
        Path(os.path.join(tmp, "gh")).write_text(f"""#!/bin/sh
echo "$*" >> {log}
case "$*" in
  *"pr view 7 "*) echo '{{"state":"CLOSED","headRefName":"x","isCrossRepository":false}}' ;;
  *"pr view 8 "*) echo '{{"state":"OPEN","headRefName":"x","isCrossRepository":true}}' ;;
  *"pr view 9 "*) exit 1 ;;
  *"pr view"*) echo '{{"state":"OPEN","headRefName":"feat/DM-1-carrousel","isCrossRepository":false}}' ;;
  *"workflow run"*vance/refus*) echo "HTTP 422" >&2; exit 1 ;;
esac
exit 0
""")
        os.chmod(os.path.join(tmp, "gh"), 0o755)
        c = cfg(deploy={"repos": {
            "vance/frigo": {"workflow": "CD-NONPROD.yml", "envs": {"dev": {"envchoice": "dev", "versiontags": "", "validation": "oui"}}},
            "vance/refus": {"workflow": "CD-NONPROD.yml", "envs": {"dev": {"envchoice": "dev"}}},
            "vance/prod1": {"workflow": "CD-PROD.yml", "envs": {"dev": {}}},
            "vance/prod2": {"workflow": "Deploy-NonProd.yml", "envs": {"dev": {}}}}})
        c["github"] = {**c["github"], "prod_workflow": "Deploy-NonProd.yml"}  # un prod_workflow, même nommé « nonprod »
        path = os.path.join(tmp, "bureau.config.json")
        Path(path).write_text(json.dumps(c))
        env = {"PATH": tmp + ":/usr/bin:/bin", "BUREAU_CONFIG": path}

        def run(*a):
            return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "deploy.py"), *a], capture_output=True, text=True, env=env)
        r = run("vance/frigo", "12", "dev")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("feat/DM-1-carrousel part sur DEV", r.stdout)
        self.assertIn("onglet Actions", r.stdout)  # le même script au Bureau et partagé : la relance de la page est une étape à part
        self.assertNotIn("Le Bureau", r.stdout)
        self.assertEqual([s_["name"] for s_ in templates.render(TPL["deploy"], c)["steps"]], ["dispatch", "refresh"])
        self.assertEqual(steps("deploy", c)["refresh"]["exec_args"][-1], "live")
        from unittest import mock
        with mock.patch.dict(os.environ, {"BUREAU_CONFIG": path}), mock.patch.object(sys, "path", [os.path.join(ROOT, "workflows")] + sys.path):
            sys.modules.pop("_cfg", None)
            deploy = importlib.import_module("deploy")
        self.assertFalse(deploy.is_prod(c, "CD_Deploy-NONPROD.yaml"))
        self.assertTrue(deploy.is_prod(c, "CD_Deploy-PRODUCTION.yaml"))
        self.assertTrue(deploy.is_prod(c, "Deploy-NonProd.yml"))  # le prod_workflow de la config, quel que soit son nom
        for nom in ("deploy-non-prod.yml", "deploy_non_prod.yml", "CD-NONPROD.yml"):  # « prod » précédé de non, non- ou non_ : hors prod
            self.assertFalse(deploy.is_prod(c, nom), nom)
        for nom in ("deploy-prod.yml", "production.yml", "nonstop-prod.yml"):
            self.assertTrue(deploy.is_prod(c, nom), nom)
        self.assertIn("workflow run CD-NONPROD.yml -R vance/frigo --ref feat/DM-1-carrousel -f envchoice=dev -f versiontags= -f validation=oui",
                      Path(log).read_text())
        for a, code in [(("vance/frigo", "12", "prod"), 2), (("vance/inconnu", "12", "dev"), 2), (("vance/frigo", "7", "dev"), 3),
                        (("vance/frigo", "8", "dev"), 3), (("vance/frigo", "9", "dev"), 3), (("vance/prod1", "12", "dev"), 4),
                        (("vance/prod2", "12", "dev"), 4), (("vance/refus", "12", "dev"), 5)]:
            self.assertEqual(run(*a).returncode, code, a)
        self.assertEqual(Path(log).read_text().count("workflow run"), 2)  # frigo, puis refus (refusé par GitHub)
        shutil.rmtree(tmp)

    def test_fastly_purge_model_offers_only_the_team_services(self):
        """Modèle fastly_purge : liste des services du réglage fastly (pack) dans le formulaire, type key ou url, valeur en
        argument du script ; rien sans service réglé."""
        import shutil
        tmp = tempfile.mkdtemp()
        pack = os.path.join(tmp, "pack")
        shutil.copytree(os.path.join(ROOT, "tests", "fixtures", "pack-exemple"), pack)
        Path(os.path.join(pack, "settings.json")).write_text(json.dumps({"fastly": {"services": ["fr.frigo.com", "hu.frigo.com"]}}))
        c = {**cfg(models={"fastly_purge": "ffff1111-0000-4000-8000-000000000000"}), "team": pack}
        d = templates.render(TPL["fastly_purge"], c)
        v = {x["name"]: x for x in d["variables"]}
        self.assertEqual(list(v), ["service", "kind", "value"])
        self.assertEqual([o["value"] for o in v["service"]["control"]["options"]], ["fr.frigo.com", "hu.frigo.com"])
        self.assertEqual(v["service"]["control"]["default_value"], "fr.frigo.com")
        self.assertEqual([o["value"] for o in v["kind"]["control"]["options"]], ["key", "url"])
        self.assertEqual(steps("fastly_purge", c)["purge"]["exec_args"][-3:], ["{{service}}", "{{kind}}", "{{value}}"])
        self.assertFalse(templates.skipped("fastly_purge", c))
        self.assertTrue(templates.skipped("fastly_purge", cfg()))  # aucun service réglé
        shutil.rmtree(tmp)

    def test_traductions_model_offers_the_tools_envs(self):
        """Modèle traductions : ticket et env de Tools (réglage traductions.envs, stg par défaut) au lancement ; une gate
        pour le VPN, la connexion et « Load » (cliqué par toi), aucun agent : 0 token ; rien sans adresse réglée."""
        url = "https://tools.{env}.frigo.test/frigo/news/translation"
        c = cfg(models={"traductions": "ffff2222-0000-4000-8000-000000000000"}, traductions={"url": url, "envs": ["dev", "stg", "prd"]})
        d = templates.render(TPL["traductions"], c)
        v = {x["name"]: x for x in d["variables"]}
        self.assertEqual(list(v), ["jira_ticket_key", "env", "simulation"])
        self.assertEqual(v["simulation"]["control"]["default_value"], "non")
        self.assertEqual([o["value"] for o in v["env"]["control"]["options"]], ["dev", "stg", "prd"])
        self.assertEqual(v["env"]["control"]["default_value"], "stg")
        st = steps("traductions", c)
        self.assertEqual(list(st), ["prepare", "vpn_connexion_load", "pose", "pr", "simulation"])
        self.assertEqual(st["pr"]["on_result"], [{"contains": "exit_6", "action": {"type": "Goto", "step_name": "simulation"}},
                                                 {"contains": "exit_0", "action": {"type": "Stop"}}])  # un vrai run s'arrête après la PR
        self.assertEqual(st["simulation"]["step_type"]["type"], "Gate")
        self.assertEqual(st["simulation"]["gate_message"], "{{steps.pr.data.stdout}}")
        self.assertEqual(st["prepare"]["exec_args"][-4:], ["prepare", "{{jira_ticket_key}}", "{{env}}", "{{simulation}}"])
        self.assertFalse([n for n, x in st.items() if x["step_type"]["type"] == "Agent"])
        self.assertNotIn("exec_stdin", st["pose"])
        self.assertFalse(templates.skipped("traductions", c))
        self.assertTrue(templates.skipped("traductions", cfg()))  # aucune adresse de Tools réglée

    def test_traductions_script_poses_the_tools_files_and_opens_the_pr(self):
        """Le script de bout en bout, faux open (Chrome) et faux gh : branche depuis la base à jour, fichiers téléchargés
        relus puis posés, écarts par langue, commit poussé, PR assignée, relecteurs sans toi, label de CI ; refus d'un
        ticket, d'un env, d'un fichier qui n'arrive pas ou d'une autre langue."""
        import shutil
        tmp = tempfile.mkdtemp()
        dl, fix, log = os.path.join(tmp, "dl"), os.path.join(tmp, "fix"), os.path.join(tmp, "calls.log")
        os.makedirs(dl)
        os.makedirs(fix)

        def xlf(lang, **keys):
            units = "".join(f'<trans-unit id="{k}" resname="{k}"><source>{k}</source><target>{t}</target></trans-unit>' for k, t in keys.items())
            return (f'<?xml version="1.0" encoding="utf-8"?><xliff xmlns="urn:oasis:names:tc:xliff:document:1.2" version="1.2">'
                    f'<file source-language="en" target-language="{lang}" datatype="plaintext" original="file.ext"><body>{units}</body></file></xliff>')
        Path(fix, "messages.fr.xlf").write_text(xlf("fr", hello="Bonjour", bye="Au revoir !", new="Nouveau"))
        Path(fix, "messages.nl.xlf").write_text(xlf("nl", hello="Hallo"))
        bin_ = os.path.join(tmp, "bin")
        os.makedirs(bin_)
        Path(bin_, "open").write_text(f"""#!/bin/sh
echo "open $*" >> {log}
case "$3" in */files/*) f=$(basename "$3"); [ -f {fix}/$f ] && cp {fix}/$f {dl}/$f ;; esac
exit 0
""")
        Path(bin_, "gh").write_text(f"""#!/bin/sh
echo "gh $*" >> {log}
case "$*" in "pr create"*) echo "https://github.com/vance/frigo/pull/42" ;; esac
exit 0
""")
        for b in ("open", "gh"):
            os.chmod(os.path.join(bin_, b), 0o755)
        git_env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        env = {"PATH": bin_ + ":/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin", "HOME": tmp, **git_env}

        def git(*a, cwd):
            subprocess.run(["git", *a], cwd=cwd, env=env, check=True, capture_output=True)
        bare, seed = os.path.join(tmp, "origin.git"), os.path.join(tmp, "seed")
        git("init", "-q", "--bare", "-b", "main", bare, cwd=tmp)
        git("clone", "-q", bare, seed, cwd=tmp)
        os.makedirs(os.path.join(seed, "app", "translations"))
        Path(seed, "app", "translations", "messages.fr.xlf").write_text(xlf("fr", hello="Bonjour", bye="Au revoir", old="Ancien"))
        Path(seed, "app", "translations", "messages.nl.xlf").write_text(xlf("nl", hello="Hallo"))
        git("add", "-A", cwd=seed)
        git("commit", "-q", "-m", "init", cwd=seed)
        git("push", "-q", "origin", "HEAD:main", cwd=seed)
        clone = os.path.join(tmp, ".cache", "pixel-bureau", "traductions", "clones", "vance__frigo")
        git("clone", "-q", bare, clone, cwd=tmp)
        c = cfg(traductions={"url": "https://tools.{env}.frigo.test/frigo/news/translation", "envs": ["stg", "prd"], "repo": "vance/frigo",
                             "dossier": "app/translations", "downloads": dl},
                impl={"ci_label": "ci-test", "repos": {"vance/frigo": {"reviewers": ["moi", "angela", "oscar"]}}})
        c["github"] = {**c["github"], "login": "Moi"}
        path = os.path.join(tmp, "bureau.config.json")
        Path(path).write_text(json.dumps(c))
        env["BUREAU_CONFIG"] = path

        def run(*a):
            return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "traductions.py"), *a], input="",
                                  capture_output=True, text=True, env=env)
        self.assertEqual(run("prepare", "pas-un-ticket", "stg").returncode, 3)
        self.assertEqual(run("prepare", "ABC-1", "dev").returncode, 3)  # env hors réglage
        r = run("prepare", "abc-1", "STG")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("🟠 À REGARDER · ABC-1", r.stdout)
        self.assertIn("feat/ABC-1-translations", r.stdout)
        self.assertIn("open -a Google Chrome https://tools.stg.frigo.test/frigo/news/translation", Path(log).read_text())
        self.assertIn("VPN + connexion + « Load » faits ?", r.stdout)
        r = run("pose", "ABC-1")  # les langues du dépôt, téléchargées après ton « Load »
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("messages.fr.xlf : +1 ~1 -1", r.stdout)
        self.assertIn("messages.nl.xlf : +0 ~0 -0", r.stdout)
        self.assertEqual(os.listdir(dl), [])  # les téléchargements posés ne restent pas
        r = run("pr", "ABC-1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("https://github.com/vance/frigo/pull/42", r.stdout)
        calls = Path(log).read_text()
        self.assertIn("--title feat(Wording):ABC-1 update the translation files from the Tools export", calls)
        self.assertIn("--assignee @me --reviewer angela,oscar", calls)  # sans toi
        self.assertIn("--add-label ci-test", calls)
        self.assertNotIn("--draft", calls)
        body = Path(tmp, ".cache", "pixel-bureau", "traductions", "ABC-1", "pr_body.md").read_text()
        self.assertIn("| fr | 1 | 1 | 1 |", body)
        self.assertIn("ajoutées : `new`", body)
        out = subprocess.run(["git", "log", "-1", "--format=%s", "feat/ABC-1-translations"], cwd=bare, capture_output=True, text=True).stdout
        self.assertEqual(out.strip(), "feat(Wording):ABC-1 update the translation files from the Tools export")
        self.assertEqual(run("prepare", "ABC-1", "stg").returncode, 3)  # branche déjà poussée : rien n'est refait
        r = run("prepare", "ABC-1", "stg", "oui")  # simulation : la branche poussée ne bloque pas, rien ne sera poussé
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ABC-1 · SIMULATION", r.stdout)
        self.assertEqual(run("pose", "ABC-1").returncode, 0)
        r = run("pr", "ABC-1")
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)  # vers la gate finale
        self.assertIn("🟢 PRÊT · ABC-1 · SIMULATION", r.stdout)
        self.assertIn("Rien n'est commité, poussé ni créé", r.stdout)
        self.assertIn("▶ Simulation lue ?", r.stdout)
        self.assertIn("relecture demandée à @angela, @oscar, label ci-test", r.stdout)
        self.assertIn("- messages.fr.xlf : +1 ~1 -1", r.stdout)
        self.assertIn("── Description de la PR ──\n## De quoi on parle ?", r.stdout)
        self.assertEqual(Path(log).read_text().count("gh pr create"), 1)  # la seule PR : celle d'avant la simulation
        self.assertEqual(subprocess.run(["git", "rev-list", "--count", "feat/ABC-1-translations"], cwd=bare, capture_output=True, text=True).stdout.strip(), "2")
        Path(fix, "messages.fr.xlf").write_text(xlf("fr", hello="Bonjour", bye="Au revoir", old="Ancien"))  # comme la base
        self.assertEqual(run("prepare", "ABC-3", "stg", "oui").returncode, 0)
        self.assertEqual(run("pose", "ABC-3").returncode, 0)
        r = run("pr", "ABC-3")  # rien ne change : la simulation montre quand même la PR
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn("Aucune traduction ne change", r.stdout)
        self.assertIn("── Description de la PR ──", r.stdout)
        self.assertEqual(run("prepare", "ABC-2", "stg").returncode, 0)
        Path(fix, "messages.nl.xlf").write_text(xlf("fr", hello="Hallo"))  # langue cible fausse
        self.assertEqual(run("pose", "ABC-2").returncode, 4)
        shutil.rmtree(tmp)

    def test_fastly_purge_script_is_always_soft_and_never_all(self):
        """Le script : --soft toujours, jamais --all ; clé ou URL du même domaine ; refus d'un service hors réglage (2),
        d'un type ou d'une valeur (3), de Fastly (4). Faux fastly."""
        import shutil
        tmp = tempfile.mkdtemp()
        log = os.path.join(tmp, "fastly.log")
        Path(os.path.join(tmp, "fastly")).write_text(f"""#!/bin/sh
echo "$*" >> {log}
case "$*" in *refus*) echo "ERROR: 403" >&2; exit 1 ;; esac
echo "SUCCESS: Purged (id: 123-abc)"
""")
        os.chmod(os.path.join(tmp, "fastly"), 0o755)
        c = cfg(fastly={"services": ["hu.frigo.com"]})
        path = os.path.join(tmp, "bureau.config.json")
        Path(path).write_text(json.dumps(c))
        env = {"PATH": tmp + ":/usr/bin:/bin", "BUREAU_CONFIG": path}

        def run(*a):
            return subprocess.run([sys.executable, os.path.join(ROOT, "workflows", "fastly_purge.py"), *a], capture_output=True, text=True, env=env)
        r = run("hu.frigo.com", "key", "g-all")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Soft purge de la clé g-all sur hu.frigo.com", r.stdout)
        self.assertIn("id: 123-abc", r.stdout)
        for value in ("/my-europe/2026/11/17/article?x=1", "https://hu.frigo.com/my-europe/2026/11/17/article?x=1"):
            self.assertEqual(run("hu.frigo.com", "url", value).returncode, 0, value)
        calls = Path(log).read_text().splitlines()
        self.assertEqual(calls[0], "purge --service-name hu.frigo.com --key g-all --soft --non-interactive")
        self.assertEqual(calls[1:], ["purge --service-name hu.frigo.com --url https://hu.frigo.com/my-europe/2026/11/17/article?x=1 "
                                     "--soft --non-interactive"] * 2)
        for a, code in [(("fr.frigo.com", "key", "g-all"), 2), (("", "key", "g-all"), 2), (("hu.frigo.com", "all", "x"), 3),
                        (("hu.frigo.com", "key", "--all"), 3), (("hu.frigo.com", "key", "a b"), 3),
                        (("hu.frigo.com", "url", "https://evil.com/x"), 3), (("hu.frigo.com", "url", "https://hu.frigo.com@evil.com/x"), 3),
                        (("hu.frigo.com", "url", ""), 3), (("hu.frigo.com", "key", "refus"), 4),
                        # une adresse sans « https:// » d'un autre domaine n'est jamais recollée au service (purge « faite » qui ne purge rien)
                        (("hu.frigo.com", "url", "fr.frigo.com/x"), 3), (("hu.frigo.com", "url", "//evil.com/x"), 3),
                        (("hu.frigo.com", "url", "my-europe/x"), 3), (("hu.frigo.com", "url", "user@hu.frigo.com/x"), 3),
                        (("hu.frigo.com", "key", "-x"), 3),
                        # une URL saisie en mode clé : purgée comme clé, elle ne toucherait aucune page (front_ai #9)
                        (("hu.frigo.com", "key", "https://hu.frigo.com/my-europe/x"), 3), (("hu.frigo.com", "key", "hu.frigo.com/x"), 3),
                        (("hu.frigo.com", "key", "fr.frigo.com/x"), 3), (("hu.frigo.com", "key", "/my-europe/x"), 3),
                        (("hu.frigo.com", "key", "HU.frigo.com"), 3), (("hu.frigo.com", "key", "http://x"), 3),
                        (("hu.frigo.com", "key", "hu.frigo.com:443"), 3), (("hu.frigo.com", "key", "HU.frigo.com:x"), 3),
                        # une adresse mal formée : le code 3 et sa raison, jamais une trace Python (code 1)
                        (("hu.frigo.com", "url", "hu.frigo.com[/x"), 3), (("hu.frigo.com", "url", "https://hu.frigo.com[/x"), 3),
                        (("hu.frigo.com", "url", "https://[hu.frigo.com/x"), 3),
                        # ce qui serait effacé en silence : un port, des identifiants vides, un chemin qui remonte
                        (("hu.frigo.com", "url", "hu.frigo.com:8080/x"), 3), (("hu.frigo.com", "url", "https://hu.frigo.com:abc/x"), 3),
                        (("hu.frigo.com", "url", "https://:@hu.frigo.com/x"), 3), (("hu.frigo.com", "url", "/../../x"), 3),
                        (("hu.frigo.com", "url", "/a/%2e%2e/x"), 3), (("hu.frigo.com", "url", "/a/./x"), 3)]:
            self.assertEqual(run(*a).returncode, code, a)
        self.assertNotIn("--all", Path(log).read_text())
        self.assertEqual(len(Path(log).read_text().splitlines()), 4)  # les trois purges, puis le refus de Fastly
        self.assertIn("Choisir « URL ou chemin »", run("hu.frigo.com", "key", "hu.frigo.com/x").stdout)
        for cle in ("article:123", "v1.2", "rubrique/europe", "g-all"):  # de vraies clés, même avec « : », « . » ou « / »
            self.assertNotIn("ressemble à une URL", run("hu.frigo.com", "key", cle).stdout, cle)
        self.assertEqual(run("hu.frigo.com", "url", "hu.frigo.com/x?y=1").returncode, 0)  # le bon domaine sans « https:// »
        self.assertEqual(Path(log).read_text().splitlines()[-1], "purge --service-name hu.frigo.com --url https://hu.frigo.com/x?y=1 --soft --non-interactive")
        self.assertTrue(all(c.endswith("--soft --non-interactive") for c in Path(log).read_text().splitlines()))
        # cas limites : un chemin non ASCII part encodé, un chemin déjà encodé reste tel quel, « :// » dans la requête d'un chemin ne le fait pas refuser
        for value, attendu in (("/été/à-voir", "https://hu.frigo.com/%C3%A9t%C3%A9/%C3%A0-voir"), ("/%C3%A9t%C3%A9", "https://hu.frigo.com/%C3%A9t%C3%A9"),
                               ("/r?u=https://x.test/y", "https://hu.frigo.com/r?u=https://x.test/y"), ("/a?q=é", "https://hu.frigo.com/a?q=%C3%A9"),
                               # « :// » ailleurs qu'en tête : une adresse sans schéma du bon domaine, pas un schéma inconnu
                               ("hu.frigo.com/r?u=https://x.test/y", "https://hu.frigo.com/r?u=https://x.test/y"), ("/a..b/c.d", "https://hu.frigo.com/a..b/c.d")):
            self.assertEqual(run("hu.frigo.com", "url", value).returncode, 0, value)
            self.assertEqual(Path(log).read_text().splitlines()[-1], f"purge --service-name hu.frigo.com --url {attendu} --soft --non-interactive")
        Path(os.path.join(tmp, "fastly")).write_text("pas un programme\n")  # exécutable mais illisible par le système : code 4, pas une trace
        casse = run("hu.frigo.com", "key", "x")
        self.assertEqual(casse.returncode, 4, casse.stdout + casse.stderr)
        self.assertIn("ne se lance pas", casse.stdout)
        Path(os.path.join(tmp, "fastly")).write_text("#!/bin/sh\nexec sleep 5\n")  # un CLI qui ne répond pas : code 4, pas une trace Python
        code = Path(ROOT, "workflows", "fastly_purge.py").read_text(encoding="utf-8").replace("timeout=60", "timeout=1")
        lent = subprocess.run([sys.executable, "-c", code.replace("from _cfg import CFG", "import json; CFG = json.load(open(%r))" % path),
                               "hu.frigo.com", "key", "x"], capture_output=True, text=True, env=env)
        self.assertEqual(lent.returncode, 4, lent.stdout + lent.stderr)
        self.assertIn("ne répond pas", lent.stdout)
        shutil.rmtree(tmp)

    def test_publish_never_creates_a_model(self):
        c = cfg()
        c.pop("models")
        tmp = tempfile.mkdtemp()
        path = os.path.join(tmp, "bureau.config.json")
        Path(path).write_text(json.dumps(c))
        os.environ["BUREAU_CONFIG"] = path
        try:
            publish = importlib.reload(importlib.import_module("publish"))
            calls = []

            def call(method, url, body=None):
                calls.append((method, url, body))
                return {"data": {"id": "11111111-2222-3333-4444-555555555555", "steps": []}, "success": True}
            publish.call = call
            with contextlib.redirect_stdout(io.StringIO()) as out:
                publish.workflows()
        finally:
            os.environ.pop("BUREAU_CONFIG", None)
        names = [b["name"] for m, u, b in calls if m == "POST"]
        self.assertFalse([n for n in names if n in {TPL[k]["definition"]["name"] for k in MODELS}], names)
        self.assertIn("modèles d'agents non installés", out.getvalue())
        self.assertNotIn("models", json.loads(Path(path).read_text()))


if __name__ == "__main__":
    unittest.main()
