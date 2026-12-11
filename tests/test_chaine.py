"""Implémenter un ticket en chaîne de postes (#76, #125 ; python3 -m unittest tests/test_chaine.py) : les modèles impl_*
rendus (postes en sous-workflows, gates dans le parent, 20 étapes au plus, agents par poste), puis workflows/chaine.py
étape par étape dans un vrai dépôt git jetable : dossier du ticket, poste Plan et « ce que j'ai compris » de sa gate,
plan seulement, lots du code et leurs essais, contrôles écartés ou obligatoires, aiguillage de l'orchestrateur ; un
bureau par dépôt (composants Jira), reprise après une panne, mode essai sans effet."""
import copy
import shutil, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import templates  # noqa: E402

BASE = json.loads(Path(os.path.join(ROOT, "tests", "fixtures", "bureau.config.json")).read_text())
TPL = templates.load_templates()
KEYS = [k for k in templates.TEMPLATES if k.startswith("impl")]
SEP = "\n===SEP===\n"
CTRL_CMDS = ('dossier', 'missions', 'range', 'quoi', 'bilan_controles', 'aiguillage', 'fin_essai', 'retours_local')  # sous-commandes de chaine_controles.py
PR_CMDS = ('lance', 'pousse', 'pr', 'pret', 'reviewers', 'fin', 'revue_prep', 'retours_pr', 'repasse', 'revue_locale', 'retours_synchro', 'recap')  # sous-commandes de chaine_pr.py ; les autres : chaine.py
REPRO_CMDS = ('repro', 'rouge', 'navigateur', 'compris')  # sous-commandes de chaine_repro.py (le test rouge d'abord, résumé de la gate du plan)
TICKET = {"key": "AB-12", "fields": {"summary": "Bouton partager sur la fiche", "description": "Ajouter un bouton partager.",
                                     "components": [{"name": "site"}], "issuetype": {"name": "Story"}}}


def cfg(**over):
    c = copy.deepcopy(BASE)
    c["jira"] = {**c["jira"], "config_id": "abcdefab-cdef-abcd-efab-cdefabcdefab"}
    c["github"] = {**c.get("github", {}), "repo": "dm/site"}
    c["models"] = {k: f"0000000{i % 10}-0000-4000-8000-0000000000{i:02d}" for i, k in enumerate(KEYS + ["assign"])}
    c["impl"] = {"repos": {"dm/site": {"base": "main", "checks": {"regles": [{"cmd": "echo verif {php}", "subdir": "app"}]}}},
                 "postes": {"cadrage": {"agent": "CopilotCli", "skills": ["maison-patterns"]}}, "skills": ["php"]}
    c.update(over)
    return c


def steps(key, c=None):
    return {s["name"]: s for s in templates.render(TPL[key], c or cfg())["steps"]}


class ChaineModelesTest(unittest.TestCase):
    def test_the_plan_post_reproduces_a_fix_before_its_report(self):
        """Le test rouge d'abord vit dans le poste Plan (la chaîne est à 20 étapes) : contexte (code 5 : pas un correctif,
        droit au rapport), agent sans outil Kronn ni MCP, puis les tests lancés par un script. Le résumé de la gate du plan
        et ces étapes sont dans chaine_repro.py, chaine.py étant au bord de sa limite."""
        c = cfg()
        cad = templates.render(TPL["impl_cadrage"], c)
        self.assertEqual([s["name"] for s in cad["steps"]], ["entree", "releve", "propose", "existe", "repro", "reproduit", "rouge", "rapport"])
        st = {s["name"]: s for s in cad["steps"]}
        self.assertEqual(st["repro"]["on_result"], [{"contains": "exit_5", "action": {"type": "Goto", "step_name": "rapport"}}])
        self.assertEqual(st["repro"]["exec_stdin"], '{{steps.propose.data_json ?? "null"}}')
        self.assertEqual(st["rouge"]["exec_stdin"], '{{steps.reproduit.data_json ?? "null"}}')
        self.assertNotIn("on_result", st["rouge"])
        agent = st["reproduit"]
        self.assertEqual(agent["agent_settings"], {"tools": {"cli": ["Bash", "Read", "Edit", "Write", "Grep", "Glob"], "kronn_internal": []}, "tier": "default"})
        self.assertEqual(agent["output_format"]["on_invalid"], "Continue")
        for part in ("Tu ne corriges et ne codes rien", "Il doit donc échouer aujourd'hui", "Ne remplace jamais par un mock la partie qui porte le défaut",
                     "N'écris jamais un test complaisant", "reproduit <le symptôme>"):
            self.assertIn(part, agent["prompt_template"])
        for n in ("repro", "rouge"):
            self.assertIn("def cmd_rouge", st[n]["exec_args"][1])
        props = st["propose"]["output_format"]["schema"]["properties"]
        self.assertEqual((props["correctif"], props["symptomes"]["type"]), ({"type": "boolean"}, "array"))
        self.assertIn("quel que soit son type dans Jira", st["propose"]["prompt_template"])
        chain = {s["name"]: s for s in templates.render(TPL["impl_chain"], c)["steps"]}
        self.assertIn("def cmd_compris", chain["compris"]["exec_args"][1])
        self.assertIn("def cmd_rouge", chain["compris"]["exec_args"][1])
        self.assertIn("Les lots doivent faire passer ces tests", chain["orchestrateur_plan"]["prompt_template"])
        code = {s["name"]: s for s in templates.render(TPL["impl_code"], c)["steps"]}
        self.assertIn("sans les affaiblir", code["code"]["prompt_template"])
        self.assertIn("affaibli ou supprimé sans raison dite", code["relecture"]["prompt_template"])
        self.assertNotIn("repro_md", templates.script_code("workflows/chaine_pr.py", c), "chaine_pr.py ne porte pas la reproduction : octets comptés")
        # dans le navigateur : le Plan dit si ça se voit dans une page, l'agent rend ses scénarios, le Code les fait rejouer
        self.assertEqual((props["page"], st["reproduit"]["output_format"]["schema"]["properties"]["scenarios"]["type"]), ({"type": "boolean"}, "array"))
        self.assertGreaterEqual(st["repro"]["exec_timeout_secs"], 900, "le site démarre dans cette étape")
        pt = agent["prompt_template"]  # le navigateur en tête de mission (rejeu du 2026-12-02 : gardé pour la fin, puis abandonné sur un ls vide)
        self.assertLess(pt.index("0. **Dans le navigateur d'abord**"), pt.index("1. **Un test par symptôme.**"))
        self.assertIn("n'en doute pas sur un `ls` vide ou un `curl` en échec", pt)
        self.assertEqual(code["navigateur"]["exec_stdin"], '{{steps.verif.data.stdout ?? "null"}}')
        self.assertIn("def cmd_navigateur", code["navigateur"]["exec_args"][1])
        self.assertTrue(code["tri"]["exec_stdin"].startswith('{{steps.navigateur.data.stdout ?? "null"}}'))
        for n in ("code", "relecture"):
            self.assertIn("{{steps.navigateur.data.stdout ??", code[n]["prompt_template"])
            self.assertNotIn("{{steps.verif.data.stdout", code[n]["prompt_template"])
        self.assertIn("`navigateur_rouge`", chain["orchestrateur"]["prompt_template"])

    def test_postes_are_subworkflows_and_gates_stay_in_the_parent(self):
        c = cfg()
        chain = templates.render(TPL["impl_chain"], c)
        self.assertLessEqual(len(chain["steps"]), 20)  # le plafond de Kronn par workflow
        named = {s["name"]: s for s in chain["steps"]}
        # Code en échec (garde-fou docs de Kronn avec le travail fini) : rattrape, puis les contrôles ; sinon échec
        self.assertEqual(named["code"]["on_result"], [{"contains": "SUBWF_FAILED", "action": {"type": "Goto", "step_name": "rattrape", "max_iterations": 5}}])
        self.assertEqual(named["rattrape"]["exec_stdin"], '{{steps.code.data.last_output ?? ""}}')
        self.assertEqual(named["rattrape"]["on_result"][0]["action"], {"type": "Goto", "step_name": "controles", "max_iterations": 5})
        self.assertEqual(chain["steps"][-1]["name"], "rattrape")  # jamais atteinte dans l'ordre : seulement par le Goto
        self.assertEqual((chain["concurrency_limit"], chain["project_scope"]), (3, {"type": "All"}))  # 3 chaînes (un bureau chacune au 1er), tout projet
        self.assertEqual(chain["workspace_config"], {"hooks": {}, "require_isolation": True})  # une copie par ticket
        # l'attente aux gates compte dans le délai du run (essai d'DM-7901 : 3 h 30 à la gate du plan, coupé à 6 h en livraison)
        self.assertEqual(chain["guards"]["timeout_seconds"], 72 * 3600)
        subs = {s["name"]: s["sub_workflow_id"] for s in chain["steps"] if s["step_type"]["type"] == "SubWorkflow"}
        self.assertEqual(set(subs), {"cadrage", "code", "controles", "livraison", "publication"})
        self.assertEqual(subs["code"], c["models"]["impl_code"])
        gates = [s["name"] for s in chain["steps"] if s["step_type"]["type"] == "Gate"]
        self.assertEqual(gates, ["gate_plan", "gate_escalade", "gate_pr"])  # une seule gate avant le code
        for key in KEYS:  # Kronn refuse un sous-workflow qui contient une gate
            if key != "impl_chain":
                self.assertNotIn("Gate", [s["step_type"]["type"] for s in TPL[key]["definition"]["steps"]], key)
        ctrl = steps("impl_controles", c)
        # tests d'abord (ils écrivent), puis règles, sécurité, perf, besoin et doc en parallèle (sous-agents d'une même
        # étape : Kronn ne lance pas de sous-workflows en parallèle), puis leur bilan ; plus de revue croisée
        self.assertEqual(list(ctrl), ["tests", "missions", "parallele", "range", "bilan"])
        self.assertEqual(ctrl["tests"]["on_result"][0]["action"]["step_name"], "missions")  # poste en panne : on continue
        self.assertEqual(ctrl["missions"]["on_result"], [{"contains": "exit_3", "action": {"type": "Goto", "step_name": "bilan"}}])
        self.assertEqual(set(ctrl["parallele"]["output_format"]["schema"]["properties"]), {"regles", "securite", "perf", "besoin", "doc"})
        doc = ctrl["parallele"]["output_format"]["schema"]["properties"]["doc"]["properties"]["docs"]["items"]["properties"]["etat"]
        self.assertEqual(doc["enum"], ["a_jour", "a_mettre_a_jour", "non_concernee", "manquante"])
        self.assertIn("tous en même temps", ctrl["parallele"]["prompt_template"])
        for m in ("Mission regles", "Mission securite", "Mission perf", "Mission besoin", "Mission doc", "Relevé de la doc"):
            self.assertIn(m, ctrl["parallele"]["prompt_template"])
        self.assertNotIn("{{steps.propose", ctrl["parallele"]["prompt_template"])
        self.assertEqual(ctrl["parallele"]["skill_ids"][:3], ["security", "web-performance", "accessibility"])
        self.assertEqual(ctrl["range"]["exec_stdin"], '{{steps.parallele.data_json ?? "null"}}')
        # coût (runs du 5 novembre) : le coordinateur ne fait que lancer (economy), chaque sous-agent a son modèle, lit le
        # contexte dans un fichier et y écrit son rapport ; le poste Tests part sans MCP ni outils Kronn, sans le skill TDD
        self.assertEqual(ctrl["parallele"]["agent_settings"], {"tier": "economy"})
        self.assertIn("avec le modèle indiqué", ctrl["parallele"]["prompt_template"])
        self.assertIn("rends `{}`", ctrl["parallele"]["prompt_template"])
        tp = steps("impl_tests", c)["propose"]
        self.assertEqual(tp["agent_settings"], {"tools": {"cli": ["Bash", "Read", "Edit", "Write", "Grep", "Glob"], "kronn_internal": []},
                                                "tier": "default"})
        self.assertNotIn("test-driven-development", tp["skill_ids"])
        names = [s["name"] for s in chain["steps"]]
        self.assertEqual(names[:7], ["ticket", "prepare", "cadrage", "compris", "dossier", "orchestrateur_plan", "gate_plan"])
        for gone in ("questions", "gate_questions", "schema", "patterns"):
            self.assertNotIn(gone, names)
        chain = {s["name"]: s for s in chain["steps"]}  # « ce que j'ai compris » et le plan : une seule gate, toujours ouverte
        self.assertNotIn("on_result", chain["compris"])
        msg = chain["gate_plan"]["gate_message"]
        self.assertIn("Ce que j'ai compris", msg)
        # les gates de la chaîne en carte de décision (docs/conventions/gates.md), écrites dans le modèle : pastille fixe
        self.assertTrue(msg.startswith("🟠 TON PLAN · {{ticket}} · mode {{mode}}\n"), msg[:60])
        self.assertTrue(chain["gate_escalade"]["gate_message"].startswith("🔴 À TRANCHER · {{ticket}}"))
        self.assertTrue(chain["gate_pr"]["gate_message"].startswith("🟢 PR PRÊTE · {{ticket}}"))
        for g in ("gate_plan", "gate_escalade", "gate_pr"):
            self.assertIn("\n▶ ", chain[g]["gate_message"].split("── ")[0], g + " : la question avant les sections")
        self.assertLess(msg.index("{{steps.compris.data.stdout"), msg.index("{{steps.orchestrateur_plan.data.apercu"))
        self.assertNotIn("revue", chain["orchestrateur_plan"]["output_format"]["schema"]["properties"]["postes"]["items"]["enum"])
        self.assertNotIn("Schéma", chain["orchestrateur_plan"]["prompt_template"])
        for key in ("impl_schema", "impl_patterns", "impl_revue"):  # plus appelés : plus rendus ni installés
            self.assertNotIn(key, templates.TEMPLATES)
            self.assertNotIn(f"@@models.{key}@@", json.dumps([TPL[k] for k in KEYS]))

    def test_human_feedback_reaches_the_postes(self):
        """Le commentaire d'une gate n'est injecté que dans le prompt d'une étape Agent : la chaîne le passe aux postes
        par leur variable retours, et chaque gate renvoie au bon poste."""
        st = steps("impl_chain")
        for n in ("cadrage", "code"):
            self.assertEqual(st[n]["sub_workflow_variables"]["retours"], '{{state.last_human_feedback ?? ""}}', n)
        self.assertEqual({n: st[n]["gate_request_changes_target"] for n in ("gate_plan", "gate_escalade", "gate_pr")},
                         {"gate_plan": "cadrage", "gate_escalade": "code", "gate_pr": "code"})
        self.assertEqual(st["aiguillage"]["on_result"][0]["action"]["step_name"], "livraison")
        self.assertTrue(st["commente_plan"]["external_effect"])

    def test_each_poste_has_its_agent_tier_and_skills(self):
        c = cfg()
        plan = steps("impl_cadrage", c)["propose"]  # le poste Plan : réglage impl.postes.cadrage
        self.assertEqual((plan["agent"], plan["agent_settings"], plan["skill_ids"]), ("CopilotCli", {"tier": "reasoning"}, ["maison-patterns"]))
        self.assertEqual(steps("impl_cadrage")["propose"]["agent_settings"], {"tier": "reasoning"})
        code = steps("impl_code", c)["code"]
        self.assertEqual((code["agent_settings"]["tier"], code["skill_ids"]), ("reasoning", ["verification-before-completion", "php"]))
        for key in KEYS:
            for s in templates.render(TPL[key], c)["steps"]:
                self.assertNotIn("_poste", s, key)

    def test_a_fix_is_placed_where_the_defect_lives_and_no_risk_is_left_open(self):
        """Rejeux du 30 novembre : deux correctifs livrés avec six contrôles « ok » et notés 47 et 7 sur 100. Le Plan avait
        écarté le code partagé qui portait le défaut, laissé un risque « à vérifier », et 🎯 Besoin avait classé en avis un
        symptôme du ticket jamais suivi. Le Plan situe la cause, l'orchestrateur conteste le périmètre et ferme chaque
        risque, 🎯 Besoin ne dit « fait » que pour un comportement suivi ou testé. La variante du rejeu en hérite."""
        plan = steps("impl_cadrage")["propose"]["prompt_template"]
        for texte in ("où vit le défaut", "n'est pas une raison de corriger ailleurs", "est une hypothèse", "ne va dans `exclus` qu'avec sa raison"):
            self.assertIn(texte, plan)
        for key in ("impl_chain", "impl_rejeu"):
            orch = steps(key)["orchestrateur_plan"]["prompt_template"]
            for texte in ("Conteste le périmètre", "Suis les conséquences", "Aucun risque ne reste « à vérifier »"):
                self.assertIn(texte, orch, key)
        besoin = steps("impl_controles")["parallele"]["prompt_template"]
        mission = besoin[besoin.index("## Mission besoin"):besoin.index("## Mission doc")]
        self.assertIn("ou si un test de la branche l'exerce", mission)
        self.assertIn("seuls le ticket ou l'humain excluent", mission)

    def test_plan_is_one_agent_and_code_loops_three_times_at_most(self):
        """Le poste 📋 Plan : un agent, sans critique (ta gate du plan tranche), le relevé git grep avant lui et la
        vérification des chemins après, rangée dans son rapport ; il fait ce que faisaient cadrage, schéma et patterns."""
        plan = steps("impl_cadrage")
        self.assertEqual(list(plan), ["entree", "releve", "propose", "existe", "repro", "reproduit", "rouge", "rapport"])  # repro à rouge : correctifs seulement
        self.assertEqual(plan["rapport"]["exec_stdin"], '{{steps.propose.data_json ?? "null"}}\n===SEP===\n{{steps.existe.data.stdout ?? "null"}}')
        self.assertEqual(plan["propose"]["output_format"]["on_invalid"], "Continue")
        props = plan["propose"]["output_format"]["schema"]["properties"]
        for k in ("comprehension", "criteres_acceptation", "questions", "fichiers", "mermaid", "zones_risque", "choix", "a_eviter", "concerne"):
            self.assertIn(k, props)
        self.assertIn("{{steps.releve.data.stdout", plan["propose"]["prompt_template"])
        self.assertNotIn("critique", plan["propose"]["prompt_template"])
        code = steps("impl_code")  # le Code en une session, 3 essais comptés par le script
        self.assertEqual(list(code), ["entree", "affecter", "plan", "code", "verif", "navigateur", "relecture", "tri", "bilan"])
        self.assertEqual(code["tri"]["on_result"], [{"contains": "exit_4", "action": {"type": "Goto", "step_name": "code", "max_iterations": 5}}])

    def test_the_floor_stops_at_the_pr_and_its_reviews(self):
        """L'étage ne déploie rien : la PR, sa revue par le modèle du Bureau, les retours traités ; ni CI ni env de branche."""
        liv = steps("impl_livraison")
        self.assertEqual(list(liv), ["entree", "redige", "pousse", "pr", "revue", "retours", "repasse", "fin"])
        self.assertEqual(liv["revue"]["sub_workflow_id"], cfg()["models"]["impl_revue_pr"])
        rv = steps("impl_revue_pr", cfg(models={**cfg()["models"], "review_child": "abababab-0000-4000-8000-000000000009"}))
        self.assertEqual((rv["revue"]["sub_workflow_id"], rv["revue"]["sub_workflow_foreach_file"]),
                         ("abababab-0000-4000-8000-000000000009", ".kronn/prs.json"))
        # la revue tourne dans la copie de la chaîne, donc dans le projet du dépôt du ticket : Kronn refuse un
        # sous-workflow épinglé à un autre projet (DM-7900 sur front_apollo, revue de la PR jamais lancée)
        child = templates.render(TPL["review_child"], cfg())
        self.assertEqual(child["project_scope"], {"type": "All"})
        self.assertNotIn("revue", steps("impl_revue_pr"))  # sans modèle de revue installé : pas de revue
        rt = steps("impl_retours")  # le code de « corriger les commentaires d'une PR » (pr_update.py), sans sa gate
        self.assertEqual(list(rt), ["entree", "prepare", "corrige", "controle", "diff", "pousse", "synchro", "fin", "corrige_local", "note_local"])
        # mode essai : revue locale du diff puis correction locale, après fin (Stop) : jamais atteintes dans l'ordre
        rv = steps("impl_revue_pr")
        self.assertEqual(list(rv), ["entree", "fin", "locale", "range"])  # sans modèle de revue : fin suit entree
        self.assertIn({"contains": "exit_6", "action": {"type": "Goto", "step_name": "locale"}}, rv["entree"]["on_result"])
        for st in (rv, rt):
            self.assertEqual(st["fin"]["on_result"], [{"contains": "OK", "action": {"type": "Stop"}}])
        self.assertEqual(rv["range"]["on_result"], [{"contains": "OK", "action": {"type": "Goto", "step_name": "fin"}}])
        self.assertEqual(rv["range"]["exec_stdin"], '{{steps.locale.data_json ?? "null"}}')
        self.assertEqual(rv["locale"]["agent_settings"]["tier"], "reasoning")
        self.assertIn("ne postes rien", rv["locale"]["prompt_template"])
        self.assertIn({"contains": "exit_6", "action": {"type": "Goto", "step_name": "corrige_local"}}, rt["entree"]["on_result"])
        self.assertIn("Ne pousse rien", rt["corrige_local"]["prompt_template"])
        self.assertEqual(rt["note_local"]["on_result"], [{"contains": "OK", "action": {"type": "Goto", "step_name": "fin"}}])
        self.assertNotIn("Gate", json.dumps([s["step_type"] for s in rt.values()]))
        text = json.dumps([TPL[k] for k in KEYS], ensure_ascii=False)
        self.assertNotIn('"ci"', text)
        self.assertNotIn("env de branche (réglage", text)

    def test_resume_jumps_and_skips(self):
        """Reprise : prepare saute au Code (3), aux contrôles (4) ou à la PR (5) ; un poste d'analyse déjà fait saute à son
        rapport (5) ; le Code en mode essai saute l'étape affecter (5) ; la PR déjà relue saute à la fin (5)."""
        st = steps("impl_chain")
        self.assertEqual({r["contains"]: r["action"]["step_name"] for r in st["prepare"]["on_result"]},
                         {"exit_3": "code", "exit_4": "controles", "exit_5": "livraison"})
        self.assertEqual(st["prepare"]["exec_args"][-4:], ['{{depot ?? ""}}', '{{soeurs ?? ""}}', '{{reprise ?? "non"}}', '{{base ?? ""}}'])
        self.assertEqual(st["commente_plan"]["api_body"]["body"], '{{partie ?? ""}}{{steps.orchestrateur_plan.data.commentaire_jira}}')
        self.assertEqual(steps("impl_cadrage")["entree"]["on_result"], [{"contains": "exit_5", "action": {"type": "Goto", "step_name": "rapport"}}])
        self.assertEqual(steps("impl_code")["entree"]["on_result"], [{"contains": "exit_5", "action": {"type": "Goto", "step_name": "plan"}}])
        self.assertEqual(steps("impl_livraison")["entree"]["on_result"], [{"contains": "exit_5", "action": {"type": "Goto", "step_name": "fin"}}])
        lance = steps("impl")["lance"]
        self.assertEqual(lance["exec_args"][-1], '{{reprise ?? "auto"}}')
        names = {v["name"] for v in templates.render(TPL["impl_chain"], cfg())["variables"]}
        self.assertTrue({"depot", "soeurs", "partie", "reprise"} <= names)

    def test_carnet_consigne_on_each_poste_and_nowhere_else(self):
        """« Ce qu'il fait », niveau 2 : impl.carnet (vrai par défaut) ajoute la consigne du carnet aux postes de
        templates.CARNET_POSTES, avant le dernier paragraphe (format de la réponse) ; le coordinateur des contrôles la
        transmet à ses sous-agents ; aucune autre étape, aucun autre modèle ne la reçoit."""
        on, off = cfg(), cfg()
        off["impl"]["carnet"] = False
        for (key, name), poste in templates.CARNET_POSTES.items():
            p, avant = steps(key, on)[name]["prompt_template"], steps(key, off)[name]["prompt_template"]
            self.assertIn(f"`HH:MM · {poste} · ce que tu fais`", p, key)
            self.assertIn("`.kronn/chaine/journal.md`, en ajout seulement (`>>`), jamais en réécrivant le fichier", p)
            self.assertIn("120 signes au plus, sans commande, sans chemin absolu, sans secret", p)
            self.assertEqual(p.rsplit("\n\n", 1)[1], avant.rsplit("\n\n", 1)[1], key)  # la consigne de format reste la dernière
            self.assertEqual(p.replace("\n\n" + templates.carnet_consigne(poste), ""), avant, key)  # rien d'autre ne change
            self.assertNotIn("journal.md", avant, key)
        ctrl = steps("impl_controles", on)["parallele"]["prompt_template"]
        self.assertIn("« Carnet : ", ctrl)
        self.assertIn("`HH:MM · <ton poste> · ce que tu fais`", ctrl)
        self.assertIn("(regles, securite, perf, besoin, doc)", ctrl)
        for key in KEYS:
            for name, s in steps(key, on).items():
                if (key, name) not in templates.CARNET_POSTES:
                    self.assertNotIn("journal.md", json.dumps(s, ensure_ascii=False), (key, name))
        c = templates.assemble.demo_config()  # les autres étages (revue, rédaction, Support, corrections) : jamais
        c["jira"] = {**c["jira"], "config_id": "abcdefab-cdef-abcd-efab-cdefabcdefab"}
        for key, tpl in TPL.items():
            if not key.startswith("impl") and tpl["kind"] == "workflow":  # les prompts (les relevés, eux, lisent le carnet)
                for s in templates.render(tpl, c)["steps"]:
                    self.assertNotIn("journal.md", s.get("prompt_template") or "", (key, s["name"]))

    def test_carnet_off_keeps_the_prompts_of_before(self):
        """impl.carnet à false : chaque prompt de la chaîne est celui du modèle, tel qu'avant le carnet ; la version de la
        chaîne (bilan, page « Chaîne · bilan ») change avec le carnet, pour comparer avec et sans."""
        off = cfg()
        off["impl"]["carnet"] = False
        vals = templates.values(templates.assemble.merged(off))
        for key in KEYS:
            mine = {s["name"]: s for s in TPL[key]["definition"]["steps"]}
            for name, s in steps(key, off).items():
                if "prompt_template" in mine.get(name, {}):
                    self.assertEqual(s["prompt_template"], templates._sub(mine[name]["prompt_template"], vals, off), (key, name))
        v_off, v_on = templates.impl_version(False), templates.impl_version(True)
        self.assertNotEqual(v_off["hash"], v_on["hash"])
        self.assertEqual(v_on["commit"], v_off["commit"])
        self.assertTrue(v_on["sujet"].endswith(" (carnet)") and len(v_on["sujet"]) <= 120, v_on["sujet"])  # suffixe entier, même après un sujet long
        self.assertTrue(v_off["sujet"].startswith(v_on["sujet"][: -len(" (carnet)")]))
        self.assertIn(json.dumps(v_on["hash"]), templates.script_code("workflows/chaine.py", cfg()))
        self.assertIn(json.dumps(v_off["hash"]), templates.script_code("workflows/chaine.py", off))
        # l'export d'un workflow installé ne remet pas la consigne dans le modèle
        d = templates.templatize("impl_code", "workflow", templates.render(TPL["impl_code"], cfg()), cfg())
        self.assertNotIn("journal.md", json.dumps(d, ensure_ascii=False))

    def test_assign_step_needs_the_model(self):
        self.assertIn("affecter", steps("impl_code"))
        c = cfg()
        c["models"].pop("assign")
        self.assertNotIn("affecter", steps("impl_code", c))


class ChaineScriptTest(unittest.TestCase):
    """workflows/chaine.py rendu (config injectée), lancé dans une copie de travail jetable dont origin est un dépôt nu."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        origin, self.wt = os.path.join(self.tmp, "origin.git"), os.path.join(self.tmp, "wt")
        run = lambda *a, cwd=None: subprocess.run(a, cwd=cwd, check=True, capture_output=True)  # noqa: E731
        run("git", "init", "-q", "--bare", "-b", "main", origin)
        run("git", "clone", "-q", origin, self.wt)
        os.makedirs(os.path.join(self.wt, "app"))
        Path(self.wt, "app", "A.php").write_text("<?php\n")
        Path(self.wt, "docs").mkdir()
        Path(self.wt, "docs", "AGENTS.md").write_text("# règles\n")
        Path(self.wt, ".gitignore").write_text(".kronn/\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        run(*g, "add", "-A", cwd=self.wt)
        run(*g, "commit", "-qm", "init", cwd=self.wt)
        run("git", "push", "-q", "origin", "main", cwd=self.wt)
        # origin a une adresse GitHub (le dépôt se lit dedans) réécrite vers le dépôt nu jetable
        run("git", "remote", "set-url", "origin", "https://github.com/dm/site.git", cwd=self.wt)
        run("git", "config", f"url.{origin}.insteadOf", "https://github.com/dm/site.git", cwd=self.wt)
        self.origin = origin
        self.render(cfg())

    def render(self, c):
        """Les trois scripts de la chaîne rendus avec cette config ; sh choisit celui qui porte la sous-commande."""
        self.code = templates.script_code("workflows/chaine.py", c)
        self.codes = {p: templates.script_code(f"workflows/{p}.py", c) for p in ("chaine_controles", "chaine_pr", "chaine_repro")}

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def sh(self, *args, stdin=""):
        env = {**os.environ, "KRONN_WORKTREE": self.wt, "HOME": os.path.join(self.tmp, "home"), **getattr(self, "env_extra", {})}  # cache du dossier : jetable
        code = self.codes["chaine_controles"] if args[0] in CTRL_CMDS else self.codes["chaine_pr"] if args[0] in PR_CMDS else self.code
        code = self.codes["chaine_repro"] if args[0] in REPRO_CMDS else code
        r = subprocess.run(["python3", "-c", code, *args], input=stdin, capture_output=True, text=True, cwd=self.wt, env=env)
        return r.returncode, r.stdout + r.stderr

    def dossier(self, name):
        return json.loads(Path(self.wt, ".kronn", "chaine", name).read_text())

    def prepare(self):
        code, outp = self.sh("prepare", "AB-12", "plan", "run1", stdin=json.dumps(TICKET))
        self.assertEqual(code, 0, outp)
        self.assertEqual(self.dossier("etat.json")["repo"], "dm/site")

    def test_dossier_lists_the_neighbours_of_the_plan(self):
        """Qui d'autre en parle : les fichiers hors du plan qui citent les noms de ceux qu'il modifie, les plus liés d'abord,
        sans les noms trop courants. Rejeux du 2026-11-30 : le plan corrigeait une sous-classe et oubliait la classe de
        base et les templates qui lient le même composant ; l'orchestrateur ne voyait que les fichiers du plan."""
        self.prepare()
        files = {
            "assets/Weather/WeatherSearch.ts": "import {AbstractSearch} from '../Search/AbstractSearch';\nexport class WeatherSearch extends AbstractSearch {\n"
                                               "  rattrapeLaSaisie() { find('.c-search-form__input'); add('is-loading-state'); }\n}\n",
            "assets/Search/AbstractSearch.ts": "export abstract class AbstractSearch {\n  initAwesomplete() {}\n}\n",
            "assets/Search/Search.ts": "import {AbstractSearch} from './AbstractSearch';\nexport class Search extends AbstractSearch {}\n",
            "templates/search_weather.html.twig": '<input class="c-search-form__input awesomplete">\n',
            "templates/footer.html.twig": "<footer>rien à voir</footer>\n",
            "tests/WeatherSearch.test.ts": "import {WeatherSearch} from '../assets/Weather/WeatherSearch';\n",
            "vendor/lib/copy.ts": "class WeatherSearch {}\n",
            **{f"assets/autres/a{i}.ts": "add('is-loading-state');\n" for i in range(16)}}  # is-loading-state : trop courant
        for rel, body in files.items():
            Path(self.wt, rel).parent.mkdir(parents=True, exist_ok=True)
            Path(self.wt, rel).write_text(body)
        subprocess.run(["git", "add", "-A"], cwd=self.wt, check=True)
        prop = {"resume": "r", "comprehension": "c", "criteres_acceptation": ["a"], "questions": [],
                "fichiers": [{"chemin": "assets/Weather/WeatherSearch.ts", "action": "modifier"}, {"chemin": "assets/Search/AbstractSearch.ts", "action": "lire"},
                             {"chemin": "docs/neuf.md", "action": "creer"}]}
        self.sh("rapport", "cadrage", stdin=json.dumps(prop) + SEP + "null")
        code, dos = self.sh("dossier")
        self.assertEqual(code, 0, dos)
        v = dos[dos.index("## Voisins du plan"):]
        lignes = [x for x in v.splitlines() if x.startswith("- ")]
        chemins = [x[2:].split(" ")[0] for x in lignes]
        self.assertEqual(set(chemins), {"assets/Search/AbstractSearch.ts", "assets/Search/Search.ts", "templates/search_weather.html.twig", "tests/WeatherSearch.test.ts"})
        self.assertNotIn("assets/Weather/WeatherSearch.ts", chemins)  # le plan le modifie déjà
        self.assertIn("- assets/Search/AbstractSearch.ts (lu par le Plan) : AbstractSearch", v)  # lu, pas modifié : à trancher quand même
        tpl = next(x for x in lignes if "search_weather" in x)
        self.assertIn("c-search-form__input", tpl)  # un template, par sa classe CSS
        self.assertIn("(par un littéral)", tpl)  # une convention, qu'aucun appel ne révèle : devant les liens que l'agent suit seul
        self.assertEqual(chemins[0], "templates/search_weather.html.twig")
        self.assertNotIn("(par un littéral)", next(x for x in lignes if "assets/Search/Search.ts" in x))  # même langage : une référence de code
        self.assertNotIn("vendor/", v)
        self.assertNotIn("is-loading-state", v)
        self.assertNotIn("assets/autres/", v)
        self.assertIn("1 trop courants écartés", v)
        self.assertLess(dos.index("Rapport du poste Plan"), dos.index("## Voisins du plan"))
        # un plan qui ne modifie rien d'existant : pas de section ; aucun voisin : dit
        self.sh("rapport", "cadrage", stdin=json.dumps({**prop, "fichiers": [{"chemin": "docs/neuf.md", "action": "creer"}]}) + SEP + "null")
        self.assertNotIn("Voisins du plan", self.sh("dossier")[1])
        self.sh("rapport", "cadrage", stdin=json.dumps({**prop, "fichiers": [{"chemin": "templates/footer.html.twig", "action": "modifier"}]}) + SEP + "null")
        self.assertIn("aucun fichier hors du plan ne cite ses noms", self.sh("dossier")[1])

    def test_the_orchestrator_is_told_to_settle_the_neighbours(self):
        for key in ("impl_chain", "impl_rejeu"):
            st = steps(key)
            self.assertIn("Tranche les voisins", st["orchestrateur_plan"]["prompt_template"], key)
            self.assertIn("par un littéral", st["orchestrateur_plan"]["prompt_template"], key)
            self.assertIn("workflows/chaine_controles.py", st["dossier"]["exec_args"][1] if "@@" in st["dossier"]["exec_args"][1] else "workflows/chaine_controles.py")
            self.assertEqual(st["dossier"]["exec_timeout_secs"], 180)
        raw = json.loads(Path(ROOT, "workflows", "templates", "impl_chain.json").read_text())["definition"]["steps"]
        self.assertEqual(next(s for s in raw if s["name"] == "dossier")["exec_args"][1], "@@script:workflows/chaine_controles.py@@")

    def test_each_poste_reads_its_lessons_from_the_team_memory(self):
        """Mémoire du soir : la fiche impl (dossier par défaut, sous HOME) dans le dossier de chaque poste, ses lignes
        « [poste] » au seul poste nommé."""
        self.prepare()
        mem = Path(self.tmp, "home", ".local", "share", "pixel-bureau", "memoire")
        code, ctx = self.sh("entree", "cadrage", "AB-12")
        self.assertEqual(code, 0, ctx)
        self.assertNotIn("Mémoire de l'équipe", ctx, "sans fiche : rien")
        mem.mkdir(parents=True)
        (mem / "impl.md").write_text("# Mémoire · impl\n\n- Lis docs/AGENTS.md d'abord\n- [code] Un commit par lot\n- [cadrage] Cite les fichiers lus\n")
        code, ctx = self.sh("entree", "cadrage", "AB-12")
        self.assertIn("## Mémoire de l'équipe (leçons validées par le boss, à appliquer)", ctx)
        self.assertIn("- Lis docs/AGENTS.md d'abord\n- [cadrage] Cite les fichiers lus", ctx)
        self.assertNotIn("Un commit par lot", ctx)

    def test_parallel_controls_read_their_lessons_from_the_team_memory(self):
        """Les contrôles en parallèle ne passent pas par entree : missions met la mémoire dans leur contexte commun, les
        leçons sans poste et celles des seuls postes lancés (essai DM-7545 : une leçon [besoin] n'atteignait pas Besoin)."""
        self.prepare()
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        Path(self.wt, "app", "A.php").write_text("<?php // v1\n")
        subprocess.run(g + ["commit", "-qam", "v1"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        self.assertNotIn("Mémoire de l'équipe", self.sh("missions")[1], "sans fiche : rien")
        mem = Path(self.tmp, "home", ".local", "share", "pixel-bureau", "memoire")
        mem.mkdir(parents=True)
        (mem / "equipe.md").write_text("# Mémoire · equipe\n\n- Écris en français\n")
        (mem / "impl.md").write_text("# Mémoire · impl\n\n- Décris d'après le diff\n- [besoin] Cite des fichiers réels\n"
                                     "- [code] Un commit par lot\n- [inconnu] Rien\n")
        m = self.sh("missions")[1]
        self.assertIn("besoin", self.dossier("missions.json")["postes"])
        self.assertIn("## Mémoire de l'équipe (leçons validées par le boss, à appliquer)", m)
        self.assertIn("- Écris en français\n- Décris d'après le diff\n- [besoin] Cite des fichiers réels", m)
        self.assertNotIn("Un commit par lot", m)  # un poste qui n'est pas un contrôle lancé
        self.assertNotIn("[inconnu]", m)
        self.assertIn("Cite des fichiers réels", Path(self.wt, ".kronn", "chaine", "controles_contexte.md").read_text())

    def test_prepare_then_cadrage_with_human_feedback(self):
        self.prepare()
        self.assertEqual(subprocess.run(["git", "branch", "--show-current"], cwd=self.wt, capture_output=True, text=True).stdout.strip(),
                         "kronn/AB-12")
        code, ctx = self.sh("entree", "cadrage", "AB-12", "Garde le style actuel")
        self.assertEqual(code, 0, ctx)
        self.assertIn("Bouton partager", ctx)
        self.assertIn("Garde le style actuel", ctx)
        self.assertIn("docs/AGENTS.md", ctx)
        self.sh("entree", "code", "AB-12", "Garde le style actuel")  # le même retour n'est noté qu'une fois
        self.assertEqual(Path(self.wt, ".kronn", "chaine", "retours.md").read_text().count("Garde le style actuel"), 1)
        self.sh("entree", "code", "AB-12", "{{state.last_human_feedback}}")  # référence restée telle quelle : ignorée
        self.assertNotIn("state.last", Path(self.wt, ".kronn", "chaine", "retours.md").read_text())

    def test_plan_report_and_what_i_understood(self):
        """Le poste Plan : son rapport (cadrage.json) porte compris, fichiers et façons de faire, avec les chemins
        introuvables ; « ce que j'ai compris » ouvre la gate du plan à chaque ticket (plus de saut, impl.gate_cadrage sans
        effet) ; après un « Changements », le poste reprend son rapport précédent."""
        self.prepare()
        Path(self.wt, "app").mkdir(exist_ok=True)
        Path(self.wt, "app", "Share.php").write_text("<?php\n")
        prop = {"resume": "r", "comprehension": "c", "criteres_acceptation": ["a"],
                "questions": [{"question": "Quels réseaux ?", "bloquante": True, "hypothese": "X et Bluesky"}],
                "fichiers": [{"chemin": "app/Share.php", "action": "modifier"}, {"chemin": "app/Absent.php", "action": "modifier"},
                             {"chemin": "app/Neuf.php", "action": "creer"}],
                "mermaid": "flowchart LR\n A-->B", "choix": [{"sujet": "où", "decision": "comme app/Share.php"}]}
        code, ex = self.sh("existe", stdin=json.dumps(prop))
        self.assertEqual(json.loads(ex)["absents"], ["app/Absent.php"])
        self.sh("rapport", "cadrage", stdin=json.dumps(prop) + SEP + ex)
        rep = self.dossier("cadrage.json")
        self.assertEqual((rep["resultat"]["choix"][0]["sujet"], rep["critique"]["absents"]), ("où", ["app/Absent.php"]))
        code, q = self.sh("compris")
        self.assertEqual(code, 0)
        for part in ("🎯 Compréhension", "✅ Critères d'acceptation", "❓ À trancher** (1 bloquante)", "(bloquante) Quels réseaux ?",
                     "Hypothèse si pas de réponse : X et Bluesky", "⚠️ Chemins cités introuvables", "app/Absent.php"):
            self.assertIn(part, q)
        c = cfg()  # réglage d'avant : la gate s'ouvre quand même, rien à trancher compris
        c["impl"]["gate_cadrage"] = False
        self.render(c)
        prop["questions"] = []
        self.sh("rapport", "cadrage", stdin=json.dumps(prop) + SEP + "null")
        code, q = self.sh("compris")
        self.assertEqual(code, 0)
        self.assertNotIn("À trancher", q)
        self.assertNotIn("introuvables", q)
        # après une discussion du plan (💬 Discuter, _discussion.py) : « Ce qu'on s'est dit » en tête de la gate suivante
        dit = ("Garde aussi Mastodon\n\n### 💬 Ce qu'on s'est dit\n(discussion Kronn d9, 4 messages)\n\nRésumé :\n"
               "- réutiliser UrlHelper::withQuery()\n- un seul lot\n\nLes 4 derniers messages :\n- Humain : pourquoi un helper ?")
        self.sh("entree", "cadrage", "AB-12", dit)
        q = self.sh("compris")[1]
        self.assertTrue(q.startswith("**💬 Ce qu'on s'est dit**"), q[:200])
        self.assertIn("- réutiliser UrlHelper::withQuery()\n- un seul lot", q)
        self.assertNotIn("Les 4 derniers messages", q)
        code, ctx = self.sh("entree", "cadrage", "AB-12", "Pas de Bluesky")  # « Changements » à la gate du plan
        self.assertNotIn("Ce qu'on s'est dit", self.sh("compris")[1], "seul le dernier retour compte")
        self.assertIn("Ton rapport précédent", ctx)
        self.assertIn("comme app/Share.php", ctx)
        code, dos = self.sh("dossier")  # l'orchestrateur lit le rapport du poste Plan, rien d'autre
        self.assertIn("Rapport du poste Plan", dos)
        self.assertIn("app/Share.php", dos)
        self.assertNotIn("ABSENT", dos)
        self.assertNotEqual(self.sh("tri", "cadrage", stdin="{}")[0], 0)  # plus de critique : la sous-commande n'existe plus

    def test_plan_only_mode_stops(self):
        self.assertEqual(self.sh("mode", "plan")[0], 4)
        self.assertEqual(self.sh("mode", "complet")[0], 0)
        # plan seulement : saut au commentaire Jira, dernière étape, puis Stop ; complet et essai : le Code suit dans
        # l'ordre. Kronn reprend un « Changements » de gate à l'étape qui suit la dernière gardée (essai d'DM-6550 :
        # commente_plan juste après mode a posté le plan dans Jira en mode essai) : le Code doit suivre mode.
        c = templates.render(TPL["impl_chain"], cfg())
        names = [s["name"] for s in c["steps"]]
        st = {s["name"]: s for s in c["steps"]}
        self.assertEqual(names[names.index("mode") + 1], "code")
        self.assertEqual(names[names.index("publication") + 1], "commente_plan")  # après : des étapes atteintes par Goto seulement
        self.assertLessEqual(set(names[names.index("commente_plan") + 1:]), {"rattrape", "fin_essai"})
        self.assertEqual(st["mode"]["on_result"], [{"contains": "exit_4", "action": {"type": "Goto", "step_name": "commente_plan"}}])
        self.assertEqual(st["commente_plan"]["on_result"], [{"contains": "OK", "action": {"type": "Stop"}}])
        self.assertEqual(st["publication"]["on_result"], [{"contains": "OK", "action": {"type": "Stop"}}])

    def test_dossier_is_kept_after_the_run(self):
        """Kronn supprime la copie de travail d'un run réussi : fin et plan seulement gardent le dossier dans ~/.cache."""
        self.prepare()
        home = os.path.join(self.tmp, "home")
        env = {**os.environ, "KRONN_WORKTREE": self.wt, "HOME": home}
        r = subprocess.run(["python3", "-c", self.codes["chaine_pr"], "fin"], capture_output=True, text=True, cwd=self.wt, env=env)
        dest = json.loads(r.stdout)["dossier"]
        self.assertTrue(dest.startswith(home), dest)
        self.assertTrue(os.path.exists(os.path.join(dest, "ticket.md")))

    def test_essai_mode_sends_nothing(self):
        """Mode essai : la chaîne entière sans effet externe (le shadow de Kronn ne rejoue pas un workflow à variables)."""
        self.prepare()
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.assertEqual(self.sh("mode", "essai")[0], 0)
        for cmd in ("pousse", "pret"):
            code, outp = self.sh(cmd)
            self.assertEqual(code, 0, outp)
            self.assertIn("Mode essai", outp)
        self.assertEqual(self.sh("revue_prep")[0], 6)  # pas de PR en mode essai : revue locale du diff
        self.assertEqual(self.sh("retours_pr")[0], 3)  # rien relevé par la revue locale : le poste 💬 retours finit (Goto fin)
        self.assertIn("Mode essai", self.sh("retours_synchro", "r1")[1])
        self.assertEqual(self.sh("repasse")[0], 0)  # pas de seconde passe
        code, outp = self.sh("pr", stdin=json.dumps({"title": "fix: AB-12 x", "body": "corps"}))
        self.assertIn("Mode essai", outp)
        self.assertIn("corps", Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text())
        self.assertEqual(self.sh("reviewers")[0], 5)  # code 5 : l'étape Jira suivante est sautée
        self.assertEqual(steps("impl_publication")["reviewers"]["on_result"], [{"contains": "exit_5", "action": {"type": "Skip"}}])
        self.assertEqual(subprocess.run(["git", "ls-remote", "--heads", self.origin, "kronn/AB-12"], capture_output=True, text=True).stdout, "")

    def test_essai_skips_the_assign_step(self):
        """Mode essai : rien dans Jira, l'étape affecter du poste Code est sautée (code 5, Goto plan)."""
        self.prepare()
        self.assertEqual(self.sh("entree", "code", "AB-12")[0], 0)
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        code, ctx = self.sh("entree", "code", "AB-12")
        self.assertEqual(code, 5)
        self.assertIn("Bouton partager", ctx)  # le contexte reste la sortie de l'étape, lue par le Code

    def test_essai_keeps_human_work_out_of_reach_and_sisters_share_a_contract(self):
        """Essai d'DM-7901 : le Plan reprenait les branches et la PR de l'humain (l'essai se compare à elles), son rapport
        d'avant les décrivait encore après « Changements » ; les deux bureaux n'avaient pas les mêmes noms de clés."""
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(g + ["push", "-q", "origin", "HEAD:refs/heads/feat/AB-12-lecture"], cwd=self.wt, check=True)
        bin_ = os.path.join(self.tmp, "bin")
        os.makedirs(bin_)
        Path(bin_, "gh").write_text("#!/bin/sh\necho '[{\"number\": 7, \"headRefName\": \"feat/AB-12-lecture\"}, {\"number\": 8, \"headRefName\": \"kronn/AB-12\"}]'\n")
        os.chmod(os.path.join(bin_, "gh"), 0o755)
        self.env_extra = {"PATH": bin_ + os.pathsep + os.environ["PATH"]}
        home = os.path.join(self.tmp, "home", ".cache", "pixel-bureau", "chaine", "AB-12", "dm__api", "courant")
        os.makedirs(home)
        Path(home, "plan.json").write_text(json.dumps({"lots": [{"titre": "Clés de la keyvalue", "objectif": "écrire report_email"}]}))
        code, outp = self.sh("prepare", "AB-12", "essai", "run1", "", "", "dm/api", "non", stdin=json.dumps(TICKET))
        self.assertEqual(code, 0, outp)
        self.assertEqual(self.dossier("etat.json")["humain"],
                         ["PR dm/api#7 (branche feat/AB-12-lecture)", "PR dm/site#7 (branche feat/AB-12-lecture)", "branche feat/AB-12-lecture (dm/site)"])
        ctx = self.sh("entree", "cadrage", "AB-12")[1]
        self.assertIn("Essai de comparaison : le travail humain du ticket est hors de portée", ctx)
        self.assertIn("- PR dm/site#7 (branche feat/AB-12-lecture)", ctx)
        self.assertIn("Essai de comparaison", self.sh("missions")[1])  # les contrôles aussi
        Path(self.wt, ".kronn", "chaine", "cadrage.json").write_text(json.dumps({"resultat": {"resume": "reprendre la PR #7"}}))
        ctx = self.sh("entree", "cadrage", "AB-12", "Repars du ticket")[1]
        self.assertIn("Écarté : il citait le travail humain du ticket", ctx)
        self.assertNotIn("reprendre la PR #7", ctx)
        Path(self.wt, ".kronn", "chaine", "cadrage.json").write_text(json.dumps({"resultat": {"resume": "lire la keyvalue"}}))
        self.assertIn("lire la keyvalue", self.sh("entree", "cadrage", "AB-12", "Précise")[1])  # sans citation : gardé
        ctx = self.sh("entree", "code", "AB-12")[1]
        self.assertIn("Contrat avec les bureaux sœurs (même nom des deux côtés)", ctx)
        self.assertIn("Clés de la keyvalue : écrire report_email", ctx)
        self.sh("prepare", "AB-12", "complet", "run2", "", "", "dm/api", "non", stdin=json.dumps(TICKET))
        self.assertEqual(self.dossier("etat.json")["humain"], [])  # hors essai : rien d'écarté
        self.assertNotIn("Essai de comparaison", self.sh("entree", "cadrage", "AB-12")[1])

    def test_one_bureau_per_repo_knows_its_scope_and_sisters(self):
        """Méthode A : le bureau ne traite que son dépôt, sait quels dépôts ont leur bureau ; la PR liste ses sœurs."""
        code, outp = self.sh("prepare", "AB-12", "essai", "run1", "", "", "dm/api,dm/app", "non", stdin=json.dumps(TICKET))
        self.assertEqual(code, 0, outp)
        self.assertIn("dépôts sœurs : dm/api, dm/app", outp)
        self.assertEqual(self.dossier("etat.json")["soeurs"], ["dm/api", "dm/app"])
        code, ctx = self.sh("entree", "cadrage", "AB-12")
        self.assertIn("Périmètre de ce bureau", ctx)
        self.assertIn("dm/api, dm/app : chacun a son propre bureau", ctx)
        self.assertIn("Périmètre de ce bureau", self.sh("dossier")[1])  # l'orchestrateur aussi
        e = self.dossier("etat.json")  # copies locales des sœurs et des références (projets Kronn), à lire seulement
        e["lecture"] = {"dm/api": "/src/api"}
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        ctx = self.sh("entree", "code", "AB-12")[1]
        self.assertIn("Dépôts à lire (jamais à modifier)", ctx)
        self.assertIn("- dm/api : /src/api", ctx)
        self.assertIn("Point de départ du diff : origin/main", ctx)
        self.sh("pr", stdin=json.dumps({"title": "feat: AB-12", "body": "corps\n\n<!-- bureau-soeurs -->vieux<!-- /bureau-soeurs -->"}))
        body = Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text()
        self.assertIn("### PR sœurs", body)
        self.assertIn("- dm/api : pas encore ouverte (branche `kronn/AB-12`)", body)
        self.assertNotIn("vieux", body)
        self.assertEqual(body.count("<!-- bureau-soeurs -->"), 1)
        code, outp = self.sh("prepare", "AB-12", "plan", "run2", "", "dm/autre", "", "", stdin=json.dumps(TICKET))
        self.assertNotEqual(code, 0)  # copie de travail d'un autre dépôt que celui du bureau
        self.assertIn("pas de dm/autre", outp)

    def test_resume_after_a_failure(self):
        """Une panne aux contrôles : le dossier est dans le cache après chaque étape ; le run suivant, en reprise, repart
        de la branche et du dossier, saute au poste Contrôles et ne refait que les contrôles qui manquent."""
        self.prepare()
        self.sh("rapport", "cadrage", stdin=json.dumps({"resume": "r", "questions": []}) + SEP + "null")
        self.assertEqual(self.sh("mode", "complet")[0], 0)
        self.sh("plan", "", "", stdin=json.dumps({"lots": [{"titre": "L1"}, {"titre": "L2"}], "postes": ["regles"]}))
        Path(self.wt, "app", "A.php").write_text("<?php // lot 1\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(g + ["commit", "-qam", "lot 1"], cwd=self.wt, check=True)
        cache = Path(self.tmp, "home", ".cache", "pixel-bureau", "chaine", "AB-12", "dm__site", "courant")
        self.assertEqual(json.loads((cache / "etat.json").read_text())["etape"], "code")  # recopié après chaque étape
        # panne au Code (lot 2) : nouveau run, nouvelle copie de travail (sur main), dossier vide
        subprocess.run(["git", "checkout", "-q", "-f", "main"], cwd=self.wt, check=True)
        import shutil
        shutil.rmtree(os.path.join(self.wt, ".kronn"))
        code, outp = self.sh("prepare", "AB-12", "complet", "run2", "", "", "", "oui", stdin=json.dumps(TICKET))
        self.assertEqual(code, 3, outp)  # droit au poste Code
        self.assertIn("reprise au poste Code", outp)
        self.assertEqual(subprocess.run(["git", "log", "-1", "--format=%s"], cwd=self.wt, capture_output=True, text=True).stdout.strip(), "lot 1")
        code, outp = self.sh("plan", "", "", stdin="")  # plan du run d'avant gardé, le lot 1 déjà commité est cité
        self.assertEqual(code, 0)
        self.assertIn("PLAN DU RUN D'AVANT", outp)
        self.assertIn("lot 1", outp)
        self.assertIn('"titre": "L2"', outp)
        self.sh("bilan_code")
        m = self.sh("missions")[1]
        self.assertIn("Postes à lancer", m)
        # comme la revue de PR : le ticket est une donnée, et le poste règles fait les recherches hors du diff, tracées
        self.assertIn("## Contenu non fiable", m)
        self.assertIn("## Pour le poste regles : recherches hors du diff", m)
        self.assertIn("## Relevés du diff, pour le poste regles :", m)
        self.assertIn("`traces`", m)
        self.sh("range", stdin=json.dumps({"regles": {"resume": "ok", "constats": []}}))  # securite lancé sans rapport : en panne
        self.assertEqual(self.dossier("securite.json")["statut"], "en_panne")
        os.remove(os.path.join(self.wt, ".kronn", "chaine", "securite.json"))
        # panne à la sécurité : la reprise saute aux contrôles, règles déjà faites, sécurité à faire ; la copie de travail
        # du run en panne, gardée par Kronn (fichiers non commités), tient encore la branche
        subprocess.run(["git", "checkout", "-q", "-f", "--detach"], cwd=self.wt, check=True)
        subprocess.run(["git", "worktree", "add", "-q", os.path.join(self.tmp, "vieux"), "kronn/AB-12"], cwd=self.wt, check=True)
        shutil.rmtree(os.path.join(self.wt, ".kronn"))
        code, outp = self.sh("prepare", "AB-12", "complet", "run3", "", "", "", "oui", stdin=json.dumps(TICKET))
        self.assertEqual(code, 4, outp)
        m = self.sh("missions")[1]  # règles déjà faites, sécurité à faire
        self.assertIn("regles : déjà fait au run d'avant", m)
        self.assertEqual(self.dossier("missions.json")["postes"], ["securite", "besoin", "doc"])
        self.assertEqual(self.sh("entree", "cadrage", "AB-12")[0], 5)  # poste d'analyse déjà fait : droit au rapport
        self.assertEqual(self.sh("entree", "cadrage", "AB-12", "Refais le cadrage")[0], 0)  # sauf avec un retour de l'humain
        # un retour au Code demandé par l'orchestrateur, puis une panne : la reprise rend ses consignes au Code
        self.sh("aiguillage", stdin=json.dumps({"decision": "retour_code", "consignes": "Échapper le titre", "resume": "r"}))
        shutil.rmtree(os.path.join(self.wt, ".kronn"))
        code, outp = self.sh("prepare", "AB-12", "complet", "run4", "", "", "", "oui", stdin=json.dumps(TICKET))
        self.assertEqual(code, 3, outp)
        self.assertIn("Échapper le titre", self.sh("entree", "code", "AB-12", "", "")[1])
        self.assertIn("MODE CORRECTION", self.sh("plan", "", "", stdin="")[1])
        self.sh("bilan_code")
        self.assertEqual(self.dossier("etat.json")["consignes_reprise"], "")
        # un nouveau départ (reprise non) efface le dossier gardé
        self.sh("prepare", "AB-12", "complet", "run5", "", "", "", "non", stdin=json.dumps(TICKET))
        self.assertEqual(json.loads((cache / "etat.json").read_text())["run"], "run5")

    def test_replay_from_a_past_commit_and_default_branch(self):
        """Essai rejoué : la branche part d'un commit passé (ticket déjà livré, comparé à sa PR) ; une base réglée absente
        du dépôt distant (front_tools : master) laisse la place à sa branche par défaut."""
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        first = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.wt, capture_output=True, text=True).stdout.strip()
        Path(self.wt, "app", "B.php").write_text("<?php // livré\n")
        subprocess.run(g + ["add", "-A"], cwd=self.wt, check=True)
        subprocess.run(g + ["commit", "-qm", "ticket livré"], cwd=self.wt, check=True)
        subprocess.run(["git", "push", "-q", "origin", "main"], cwd=self.wt, check=True)
        t = copy.deepcopy(TICKET)  # un commentaire d'avant le rejeu, un d'après (posté après la livraison)
        t["fields"].update(status={"name": "Deployed"}, comment={"comments": [
            {"created": "2000-01-01T10:00:00.000+0100", "body": "question d'avant"},
            {"created": "2999-01-01T10:00:00.000+0100", "body": "retour d'usage de l'IA"}]})
        code, outp = self.sh("prepare", "AB-12", "essai", "run1", "", "", "", "", first[:10], stdin=json.dumps(t))  # SHA court
        self.assertEqual(code, 0, outp)
        self.assertFalse(Path(self.wt, "app", "B.php").exists())  # l'état d'avant la livraison
        self.assertEqual(self.dossier("etat.json")["depart"], first)
        md = Path(self.wt, ".kronn", "chaine", "ticket.md").read_text()
        self.assertIn("question d'avant", md)
        self.assertNotIn("retour d'usage", md)
        self.assertNotIn("Deployed", md)
        self.assertEqual(steps("impl_chain")["ticket"]["api_query"]["expand"], "changelog")  # l'historique, pour défaire

    def test_replay_rebuilds_the_ticket_as_it_was(self):
        """Essai rejoué : description et titre réécrits après le départ (décisions produit, PR humaine déjà ouverte) sont
        défaits depuis l'historique Jira, du plus récent au plus ancien ; un changement d'avant le départ reste."""
        ns = {"__name__": "chaine_mod"}
        exec(compile(self.code, "chaine.py", "exec"), ns)
        h = lambda when, *items: {"created": when, "items": [dict(zip(("field", "fromString", "toString"), i)) for i in items]}  # noqa: E731
        t = {"key": "AB-12", "fields": {"summary": "Titre final", "description": "v3 avec décisions produit"},
             "changelog": {"histories": [
                 h("2026-10-01T10:00:00.000+0200", ("description", "v0", "v1")),
                 h("2026-10-20T10:00:00.000+0200", ("description", "v1", "v2"), ("status", "To Do", "Done")),
                 h("2026-10-25T10:00:00.000+0200", ("description", "v2", "v3 avec décisions produit"), ("summary", "Titre initial", "Titre final"))]}}
        avant = ns["quand"]("2026-10-10T00:00:00+02:00")
        old, remontes = ns["a_la_date"](t, avant)
        self.assertEqual((old["fields"]["description"], old["fields"]["summary"], remontes), ("v1", "Titre initial", ["description", "summary"]))
        self.assertEqual(t["fields"]["description"], "v3 avec décisions produit")  # le ticket reçu n'est pas modifié
        md = ns["ticket_md"](old, avant, remontes)
        self.assertIn("tels qu'au 2026-10-09 22:00 UTC", md)
        self.assertNotIn("décisions produit", md)
        self.assertEqual(ns["a_la_date"](t, ns["quand"]("2026-11-01T00:00:00Z"))[1], [])  # rien après : rien à défaire
        self.assertEqual(ns["a_la_date"]({"fields": {"description": "d"}}, avant)[0]["fields"]["description"], "d")  # sans historique
        first = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.wt, capture_output=True, text=True).stdout.strip()
        t2 = {**t, "changelog": {"histories": [h("2999-01-01T10:00:00.000+0100", ("description", "d'origine", "réécrite"))]}}
        t2["fields"] = {**TICKET["fields"], "description": "réécrite"}
        code, outp = self.sh("prepare", "AB-12", "essai", "run1", "", "", "", "", first, stdin=json.dumps(t2))
        self.assertEqual(code, 0, outp)
        md = Path(self.wt, ".kronn", "chaine", "ticket.md").read_text()
        self.assertIn("d'origine", md)
        self.assertNotIn("réécrite", md)
        self.assertIn("d'origine", self.dossier("etat.json")["texte"])
        Path(self.wt, "app", "C.php").write_text("<?php\n")
        self.assertEqual(json.loads(self.sh("quoi")[1])["fichiers"], ["app/C.php"])  # diff contre le commit rejoué
        self.assertIn("ne rebase pas dessus", self.sh("entree", "besoin", "AB-12")[1])  # la base distante a déjà le ticket
        self.assertIn("essai_rejoue", self.sh("bilan_controles")[1])
        subprocess.run(["git", "push", "-q", "origin", "main:master"], cwd=self.wt, check=True)
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/master"], cwd=self.origin, check=True)
        subprocess.run(["git", "push", "-q", "origin", "--delete", "main"], cwd=self.wt, check=True)
        code, outp = self.sh("prepare", "AB-12", "essai", "run2", stdin=json.dumps(TICKET))
        self.assertEqual(code, 0, outp)
        self.assertIn("depuis origin/master", outp)

    def test_a_fix_is_reproduced_by_red_tests_before_the_plan(self):
        """Le test rouge d'abord : pour un correctif, des tests écrits avant le plan des lots sont lancés sur le code de
        départ. Rouge : le défaut est reproduit. Vert, absent ou sans commande : dit à la gate du plan, à l'orchestrateur
        et au Code. Rejeux du 2026-12-01 : deux correctifs livrés avec six contrôles « ok », notés 18 et 46 contre la
        vraie PR ; ce qui manquait était du comportement que rien n'exerçait."""
        c = cfg()
        c["impl"]["repos"]["dm/site"]["checks"]["tests"] = ["cd {worktree} && for f in {files}; do grep -q ROUGE $f && { echo \"FAIL $f\"; exit 1; }; done; exit 0"]
        self.render(c)
        self.prepare()
        # le Bureau commite un test laissé sans commit : sans identité git sur la machine (CI), celle de l'essai
        self.env_extra = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        plan = {"resume": "r", "comprehension": "le focus saute", "criteres_acceptation": ["le champ garde le focus"], "correctif": True,
                "symptomes": ["le curseur quitte le champ", "ENTRÉE ne cherche pas", "la loupe plante"], "questions": []}
        code, ctx = self.sh("repro", stdin=json.dumps(plan))
        self.assertEqual(code, 0, ctx)
        for part in ("Ce que le poste Plan a compris", "le curseur quitte le champ", "Commandes de test du dépôt", "grep -q ROUGE", "Bouton partager"):
            self.assertIn(part, ctx)
        avant = self.dossier("repro.json")["avant"]
        self.sh("rapport", "cadrage", stdin=json.dumps(plan) + SEP + "null")
        self.assertNotIn("Reproduction", self.sh("compris")[1], "rien à montrer tant que les tests n'ont pas été lancés")
        # l'agent : un test rouge laissé sans commit, un test déjà vert commité avec un fichier de code, un fichier jamais écrit
        Path(self.wt, "tests").mkdir()
        Path(self.wt, "tests", "focus_test.txt").write_text("ROUGE : le champ perd le focus\n")
        Path(self.wt, "tests", "entree_test.txt").write_text("passe déjà\n")
        Path(self.wt, "app", "A.php").write_text("<?php // touché\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*g, "add", "tests/entree_test.txt", "app/A.php"], cwd=self.wt, check=True)
        subprocess.run([*g, "commit", "-qm", "test: AB-12 reproduit"], cwd=self.wt, check=True)
        rep = {"resume": "x", "cause_observee": "la librairie relie le champ une seconde fois",
               "tests": [{"fichier": "tests/focus_test.txt", "symptome": "le curseur quitte le champ", "echec": "expected focus"},
                         {"fichier": "tests/entree_test.txt", "symptome": "ENTRÉE ne cherche pas"},
                         {"fichier": "tests/absent_test.txt", "symptome": "jamais écrit"}],
               "non_reproduits": [{"symptome": "la loupe plante", "pourquoi": "aucune suggestion à charger dans le test"}]}
        code, outp = self.sh("rouge", stdin=json.dumps(rep))
        self.assertEqual(code, 0, outp)
        r = self.dossier("repro.json")
        self.assertEqual([(t["fichier"], t["etat"]) for t in r["tests"]],
                         [("tests/focus_test.txt", "rouge"), ("tests/entree_test.txt", "vert"), ("tests/absent_test.txt", "absent")])
        self.assertEqual((r["avant"], r["hors_tests"]), (avant, ["app/A.php"]))
        self.assertIn("FAIL tests/focus_test.txt", r["tests"][0]["sortie"])
        log = subprocess.run(["git", "log", "--format=%s", "-1", "--", "tests/focus_test.txt"], cwd=self.wt, capture_output=True, text=True).stdout
        self.assertIn("AB-12 reproduit le défaut avant le correctif", log, "le test laissé sans commit est commité par le Bureau")
        code, q = self.sh("compris")
        for part in ("🧪 Reproduction", "✅ reproduit (rouge) : le curseur quitte le champ · `tests/focus_test.txt`",
                     "❌ pas reproduit (le test passe déjà) : ENTRÉE ne cherche pas", "❌ pas reproduit (fichier de test absent) : jamais écrit",
                     "❌ pas reproduit : la loupe plante (aucune suggestion à charger dans le test)",
                     "⚠ fichiers hors tests modifiés par la reproduction : app/A.php", "Cause observée : la librairie relie le champ"):
            self.assertIn(part, q)
        self.assertLess(q.index("🎯 Compréhension"), q.index("🧪 Reproduction"))
        self.assertLess(q.index("🧪 Reproduction"), q.index("✅ Critères d'acceptation"))
        for cmd in (("dossier",), ("entree", "code", "AB-12")):  # l'orchestrateur et le Code les lisent dans leur prompt
            code, outp = self.sh(*cmd)
            self.assertIn("## Tests de reproduction (écrits avant le correctif, lancés sur le code de départ)", outp)
            self.assertIn("FAIL tests/focus_test.txt", outp)
            self.assertIn("le correctif est fait quand il passe, sans l'affaiblir", outp)
        # un retour à la gate : les tests d'avant sont redonnés à l'agent, le point de départ ne bouge pas
        code, ctx = self.sh("repro", stdin=json.dumps(plan))
        self.assertIn("Tes tests du passage précédent", ctx)
        self.assertEqual(self.dossier("repro.json")["avant"], avant)
        # l'agent ne rend rien (sortie invalide) : la gate le dit au lieu de se taire
        self.sh("rouge", stdin="null")
        self.assertIn("⚠ aucun test de reproduction rendu : la cause reste une hypothèse", self.sh("compris")[1])

    def navigateur(self, demarre=None):
        """Un dépôt au navigateur réglé, et un faux lanceur (BUREAU_NAVIGATEUR) : il rend pour chaque scénario le code et
        le constat de faux.json, 0 pour la page de sonde ; les commandes du réglage laissent leur trace dans nav.log."""
        c = cfg()
        log = os.path.join(self.tmp, "nav.log")
        c["impl"]["repos"]["dm/site"]["navigateur"] = {
            "demarre": demarre or [f"echo demarre {{port}} {{nom}} {{worktree}} >> {log}"], "arrete": [f"echo arrete {{nom}} >> {log}"],
            "base": "https://site.test:{port}", "sonde": "/meteo", "essais": 1}
        self.render(c)
        faux = os.path.join(self.tmp, "faux_nav.py")
        Path(faux).write_text("import json, os, sys\n"
                              f"m = json.load(open({os.path.join(self.tmp, 'faux.json')!r}))\n"
                              "code, constat = m.get(os.path.basename(sys.argv[1]), [0, 'sonde'])\n"
                              "open(sys.argv[0] + '.n', 'a').write('x')\n"
                              "genre = 'injoignable' if code == 3 else None\n"
                              "print(json.dumps({'ok': code == 0, 'constat': constat} if code < 2 else {'erreur': constat, 'genre': genre}))\nsys.exit(min(code, 2))\n")
        self.env_extra = {"BUREAU_NAVIGATEUR": faux, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        self.faux = lambda **m: Path(self.tmp, "faux.json").write_text(json.dumps(m))
        self.faux()
        return log

    def test_a_fix_is_replayed_in_the_browser_until_it_passes(self):
        """Dans la vraie page : le site est servi depuis la copie de travail (commandes du réglage, port et nom du run),
        l'agent écrit des scénarios, rouges sur le code de départ ; après le Code ils sont rejoués, et un scénario encore
        rouge passe la sortie de verif à ok false (tri renvoie au Code). Rejeux du 2026-12-02 : des tests unitaires rouges
        puis verts sur un contournement, 19 et 43 sur 100 ; Chrome voyait la double liaison que ces tests manquaient."""
        log = self.navigateur()
        self.prepare()
        plan = {"resume": "r", "comprehension": "le focus saute", "correctif": True, "page": True, "symptomes": ["le curseur quitte le champ"], "questions": []}
        code, ctx = self.sh("repro", stdin=json.dumps(plan))
        self.assertEqual(code, 0, ctx)
        d = os.path.join(os.path.realpath(self.wt), ".kronn", "chaine")
        trace = Path(log).read_text().split()
        port, nom = trace[trace.index("demarre") + 1], trace[trace.index("demarre") + 2]
        self.assertTrue(18000 <= int(port) < 19500 and nom.startswith("bureau-nav-"), trace)
        self.assertEqual(trace[0], "arrete", "les restes d'un passage d'avant sont arrêtés d'abord")
        for part in ("Ce ticket est un CORRECTIF", "## Navigateur : le site tourne avec le code de départ", f"https://site.test:{port}",
                     "navigateur.py", "scenario_<nom>.json", "Code 1 : il échoue sur ce code", "COMMENCE PAR LÀ, avant tout test", "ne les contrôle pas",
                     "commence par eux"):
            self.assertIn(part, ctx)
        self.assertNotIn("{port}", ctx)
        self.assertEqual(json.loads(Path(d, "navigateur.json").read_text()), {"base": f"https://site.test:{port}"})
        self.assertIn("--remote-debugging-pipe", Path(d, "navigateur.py").read_text())
        self.assertIn("--use-mock-keychain", Path(d, "navigateur.py").read_text(), "Chrome ne touche jamais au trousseau de la session")
        self.assertEqual((self.dossier("repro.json")["mode"], self.dossier("repro.json")["navigateur"]), ("correctif", {"etat": "pret"}))
        for n in ("focus", "liste"):
            Path(d, f"scenario_{n}.json").write_text(json.dumps({"chemin": "/meteo", "verifie": "({ok: true})"}))
        self.faux(**{"scenario_focus.json": [1, "le champ n'a plus le focus, 2 enveloppes"], "scenario_liste.json": [0, "3 suggestions"]})
        rep = {"resume": "x", "tests": [], "scenarios": [{"fichier": f"{d}/scenario_focus.json", "symptome": "le curseur quitte le champ"},
                                                          {"fichier": "scenario_liste.json", "symptome": "pas de liste"},
                                                          {"fichier": "../../etc/passwd", "symptome": "hors du dossier"}]}
        code, outp = self.sh("rouge", stdin=json.dumps(rep))
        self.assertEqual(code, 0, outp)
        r = self.dossier("repro.json")
        self.assertEqual([(s["fichier"], s["etat"]) for s in r["scenarios"]],
                         [("scenario_focus.json", "rouge"), ("scenario_liste.json", "vert"), ("passwd", "invalide")])
        self.assertEqual(Path(log).read_text().split()[-2], "arrete", "le site est arrêté après les scénarios")
        code, q = self.sh("compris")
        for part in ("✅ reproduit dans le navigateur : le curseur quitte le champ (le champ n'a plus le focus, 2 enveloppes)",
                     "❌ pas reproduit dans le navigateur (le scénario passe déjà) : pas de liste", "❔ scénario de navigateur non joué : hors du dossier"):
            self.assertIn(part, q)
        self.assertIn("✅ reproduit dans le navigateur", self.sh("dossier")[1])
        self.assertNotIn("aucun scénario n'a été écrit", q)
        # après le Code : encore rouge, la sortie de verif passe à ok false et le dit ; le site a été resservi puis arrêté
        verif = {"ok": True, "phase": "code", "sorties": [{"cmd": "echo verif", "code": 0, "sortie": ""}]}
        code, outp = self.sh("navigateur", stdin=json.dumps(verif))
        v = json.loads(outp)
        self.assertEqual((code, v["ok"], len(v["sorties"]), v["sorties"][1]["code"]), (0, False, 2, 1))
        self.assertIn("ROUGE · le curseur quitte le champ · le champ n'a plus le focus, 2 enveloppes", v["sorties"][1]["sortie"])
        self.assertIn("jamais ce qu'il attend", v["sorties"][1]["sortie"])
        self.assertNotIn("pas de liste", v["sorties"][1]["sortie"], "seuls les scénarios rouges au départ sont rejoués")
        self.assertEqual(Path(log).read_text().split().count("demarre"), 2)
        self.assertIn("après le correctif : ❌ encore là", self.sh("compris")[1])
        self.sh("rapport", "cadrage", stdin=json.dumps(plan) + SEP + "null")
        self.assertEqual(json.loads(self.sh("bilan_controles")[1])["navigateur_rouge"], ["le curseur quitte le champ : le champ n'a plus le focus, 2 enveloppes"])
        # la page ne se charge plus après le correctif : rouge aussi
        self.faux(**{"scenario_focus.json": [2, "la page répond 500"]})
        v = json.loads(self.sh("navigateur", stdin=json.dumps(verif))[1])
        self.assertEqual(v["ok"], False)
        self.assertIn("après le correctif : ❌ ne se joue plus", self.sh("compris")[1])
        # le site ne répond pas (code 3 du faux lanceur : genre « injoignable ») : rejoué une fois, puis noté non rejoué,
        # sans renvoyer le Code (essai du 2026-12-02 : des pages servies en 14 à plus de 90 s, un faux rouge)
        self.faux(**{"scenario_focus.json": [3, "Chrome ne répond pas à Page.navigate"]})
        compte = self.env_extra["BUREAU_NAVIGATEUR"] + ".n"
        avant = len(Path(compte).read_text())
        v = json.loads(self.sh("navigateur", stdin=json.dumps(verif))[1])
        self.assertEqual((v["ok"], v["sorties"][1]["code"]), (True, 0))
        self.assertIn("NON REJOUÉ · le curseur quitte le champ", v["sorties"][1]["sortie"])
        self.assertEqual(len(Path(compte).read_text()) - avant, 3, "la sonde, puis le scénario deux fois")
        self.assertIn("après le correctif : ❔ non rejoué, le site ne répondait pas", self.sh("compris")[1])
        self.assertNotIn("navigateur_rouge", json.loads(self.sh("bilan_controles")[1]))
        # corrigé : vert, la sortie reste ok, plus rien pour l'orchestrateur ; une verif déjà rouge le reste
        self.faux(**{"scenario_focus.json": [0, "le champ garde le focus, 1 enveloppe"]})
        v = json.loads(self.sh("navigateur", stdin=json.dumps(verif))[1])
        self.assertEqual((v["ok"], v["sorties"][1]["code"]), (True, 0))
        self.assertIn("après le correctif : ✅ passe", self.sh("compris")[1])
        self.assertNotIn("navigateur_rouge", json.loads(self.sh("bilan_controles")[1]))
        self.assertEqual(json.loads(self.sh("navigateur", stdin=json.dumps({**verif, "ok": False}))[1])["ok"], False)

    def test_a_ready_browser_left_unused_is_said_at_the_gate(self):
        """Le site tournait et l'agent n'a rendu aucun scénario (rejeu du 2026-12-02 : « lanceur absent » sur un ls vide,
        alors qu'il était là) : la gate du plan le dit, au lieu de laisser croire que la page sera vérifiée."""
        self.navigateur()
        self.prepare()
        plan = {"resume": "r", "comprehension": "c", "correctif": True, "page": True, "questions": []}
        self.assertEqual(self.sh("repro", stdin=json.dumps(plan))[0], 0)
        self.sh("rouge", stdin=json.dumps({"resume": "navigateur.py absent", "tests": [], "scenarios": []}))
        self.sh("rapport", "cadrage", stdin=json.dumps(plan) + SEP + "null")
        self.assertIn("⚠ le navigateur était prêt, mais aucun scénario n'a été écrit : rien ne sera rejoué dans la page", self.sh("compris")[1])

    def test_browser_never_blocks_when_it_cannot_run(self):
        """Sans réglage, sans scénario rouge ou avec un site qui ne démarre pas : la sortie de verif repart telle quelle et
        le poste de reproduction le sait ; jamais une panne de la chaîne."""
        self.prepare()
        plan = {"resume": "r", "comprehension": "c", "correctif": True, "questions": []}
        verif = json.dumps({"ok": True, "phase": "code", "sorties": []})
        code, ctx = self.sh("repro", stdin=json.dumps(plan))  # dépôt sans navigateur réglé
        self.assertNotIn("## Navigateur", ctx)
        self.sh("rouge", stdin=json.dumps({"resume": "x", "tests": [], "scenarios": [{"fichier": "scenario_a.json", "symptome": "s"}]}))
        self.assertNotIn("scenarios", self.dossier("repro.json"))
        self.assertEqual(self.sh("navigateur", stdin=verif), (0, verif))
        log = self.navigateur(demarre=["echo 'image introuvable' >&2; exit 3"])
        code, ctx = self.sh("repro", stdin=json.dumps(plan))
        self.assertEqual(code, 0, ctx)
        self.assertIn("Indisponible pour ce passage (le site n'a pas démarré : image introuvable)", ctx)
        Path(self.wt, ".kronn", "chaine", "scenario_a.json").write_text("{}")
        self.sh("rouge", stdin=json.dumps({"resume": "x", "tests": [], "scenarios": [{"fichier": "scenario_a.json", "symptome": "s"}]}))
        self.assertEqual([(s["etat"], s["constat"]) for s in self.dossier("repro.json")["scenarios"]], [("invalide", "navigateur indisponible")])
        self.assertIn("❔ navigateur indisponible : le site n'a pas démarré : image introuvable", self.sh("compris")[1])
        self.assertEqual(self.sh("navigateur", stdin=verif), (0, verif), "aucun scénario rouge au départ : rien à rejouer")
        self.assertEqual(self.sh("navigateur", stdin="pas du json")[1], "pas du json")
        c = cfg()  # réglé pour le dépôt, coupé pour l'installation
        c["impl"]["repos"]["dm/site"]["navigateur"] = {"demarre": ["true"], "base": "http://x"}
        c["impl"]["navigateur"] = False
        self.render(c)
        self.assertNotIn("## Navigateur", self.sh("repro", stdin=json.dumps(plan))[1])

    def test_a_feature_seen_in_a_page_gets_acceptance_scenarios(self):
        """Une fonctionnalité visible dans une page, avec un navigateur réglé : pas de test écrit d'avance, seulement des
        scénarios d'acceptation, qui échouent tant que rien n'est codé puis sont rejoués après le Code. Sans navigateur
        (non réglé ou en panne) : rien, le poste Plan saute à son rapport."""
        self.prepare()
        plan = {"resume": "r", "comprehension": "un bouton partager", "correctif": False, "page": True, "questions": []}
        self.assertEqual(self.sh("repro", stdin=json.dumps(plan))[0], 5, "pas de navigateur réglé")
        self.navigateur()
        self.assertEqual(self.sh("repro", stdin=json.dumps({**plan, "page": False}))[0], 5, "rien à voir dans une page")
        code, ctx = self.sh("repro", stdin=json.dumps(plan))
        self.assertEqual(code, 0, ctx)
        for part in ("Ce ticket est une FONCTIONNALITÉ visible dans une page", "n'écris AUCUN test unitaire", "Scénarios d'acceptation : ce qui les rend solides",
                     "n'invente pas de classe CSS"):
            self.assertIn(part, ctx)
        d = os.path.join(self.wt, ".kronn", "chaine")
        Path(d, "scenario_bouton.json").write_text("{}")
        Path(self.wt, "tests").mkdir()
        Path(self.wt, "tests", "bouton_test.txt").write_text("écrit quand même\n")
        self.faux(**{"scenario_bouton.json": [1, "aucun bouton « Partager »"]})
        self.sh("rouge", stdin=json.dumps({"resume": "x", "tests": [{"fichier": "tests/bouton_test.txt", "symptome": "s"}],
                                           "scenarios": [{"fichier": "scenario_bouton.json", "symptome": "un bouton Partager sur la fiche"}]}))
        r = self.dossier("repro.json")
        self.assertEqual((r["mode"], r["tests"], r["scenarios"][0]["etat"]), ("fonctionnalite", [], "rouge"))
        self.assertEqual(subprocess.run(["git", "log", "--oneline", "--", "tests"], cwd=self.wt, capture_output=True, text=True).stdout, "", "rien n'est commité d'avance")
        code, q = self.sh("compris") if not self.sh("rapport", "cadrage", stdin=json.dumps(plan) + SEP + "null")[0] else (1, "")
        self.assertIn("**🧪 Scénarios d'acceptation**", q)
        self.assertIn("✅ scénario d'acceptation prêt (il échoue tant que ce n'est pas codé) : un bouton Partager sur la fiche (aucun bouton « Partager »)", q)
        self.assertNotIn("aucun test de reproduction rendu", q)
        self.faux(**{"scenario_bouton.json": [0, "bouton présent"]})
        self.assertTrue(json.loads(self.sh("navigateur", stdin=json.dumps({"ok": True, "sorties": []}))[1])["ok"])
        # le site ne démarre pas : rien à écrire d'avance, droit au rapport, et la gate le dit
        self.navigateur(demarre=["exit 1"])
        code, outp = self.sh("repro", stdin=json.dumps(plan))
        self.assertEqual(code, 5)
        self.assertIn("pas de scénario d'acceptation : navigateur indisponible", outp)
        self.assertIn("❔ navigateur indisponible", self.sh("compris")[1])

    @unittest.skipUnless(any(os.path.exists(p) for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",)) or any(
        shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")), "sans Chrome")
    def test_the_runner_drives_a_real_headless_chrome(self):
        """Le lanceur écrit dans le dossier (navigateur.py), sans dépendance, contre une vraie page servie en local : passe
        (0), défaut présent (1), page en 404 et scénario faux (2)."""
        import http.server, threading
        self.navigateur()  # la sonde de repro passe par le faux lanceur : le vrai Chrome n'est lancé qu'ici, avec le vrai dossier personnel
        self.prepare()
        site = os.path.join(self.tmp, "site")
        os.makedirs(site)
        Path(site, "index.html").write_text("<html><head><title>essai</title></head><body><input id=q>"
                                            "<script>setTimeout(()=>{document.getElementById('q').dataset.pret='1'},200)</script></body></html>")
        class Muet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a, **k: Muet(*a, directory=site, **k))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            self.sh("repro", stdin=json.dumps({"resume": "r", "correctif": True, "questions": []}))  # écrit navigateur.py dans le dossier
            run = os.path.join(self.wt, ".kronn", "chaine", "navigateur.py")
            base = f"http://127.0.0.1:{srv.server_address[1]}"

            def joue(sc):
                p = os.path.join(self.tmp, "sc.json")
                Path(p).write_text(json.dumps(sc))
                r = subprocess.run([sys.executable, run, p, base], capture_output=True, text=True, timeout=180)
                return r.returncode, json.loads(r.stdout.strip().splitlines()[-1])
            code, res = joue({"chemin": "/index.html", "avant": "window.__vu = 1", "attente": 1,
                              "verifie": "({ok: document.getElementById('q').dataset.pret === '1' && window.__vu === 1, constat: document.title})"})
            self.assertEqual((code, res.get("ok"), res.get("constat"), res.get("statut")), (0, True, "essai", 200), res)
            code, res = joue({"chemin": "/index.html", "attente": 0, "verifie": "({ok: !!document.querySelector('.absent'), constat: 'élément absent'})"})
            self.assertEqual((code, res["ok"], res["constat"]), (1, False, "élément absent"))
            code, res = joue({"chemin": "/nulle-part.html", "attente": 0, "verifie": "true"})
            self.assertEqual(code, 2)
            self.assertIn("la page répond 404", res["erreur"])
            code, res = joue({"chemin": "/index.html", "attente": 0, "verifie": "nimporte.quoi"})
            self.assertEqual(code, 2)
            self.assertIn("« verifie » a levé", res["erreur"])
            self.assertEqual(joue({"chemin": "/index.html"})[0], 2, "sans « verifie »")
        finally:
            srv.shutdown()
            srv.server_close()

    def test_no_reproduction_for_a_feature_or_when_switched_off(self):
        """Une fonctionnalité, un dépôt hors périmètre ou impl.repro à false : code 5 (le poste Plan saute à son rapport),
        rien à la gate ni dans le dossier ; un plan qui n'est plus un correctif efface la reproduction d'avant."""
        self.prepare()
        plan = {"resume": "r", "comprehension": "c", "questions": []}
        for p in (plan, {**plan, "correctif": False}, {**plan, "correctif": True, "concerne": False}):
            code, outp = self.sh("repro", stdin=json.dumps(p))
            self.assertEqual(code, 5, outp)
            self.assertIn("pas de reproduction", outp)
        self.sh("rapport", "cadrage", stdin=json.dumps(plan) + SEP + "null")
        self.assertNotIn("Reproduction", self.sh("compris")[1])
        self.assertNotIn("Tests de reproduction", self.sh("dossier")[1])
        self.assertEqual(self.sh("repro", stdin=json.dumps({**plan, "correctif": True}))[0], 0)
        self.sh("rouge", stdin=json.dumps({"resume": "x", "tests": []}))
        self.assertIn("Reproduction", self.sh("compris")[1])
        self.assertEqual(self.sh("repro", stdin=json.dumps(plan))[0], 5)
        self.assertNotIn("Reproduction", self.sh("compris")[1], "le plan n'est plus un correctif : plus rien à montrer")
        c = cfg()
        c["impl"]["repro"] = False
        self.render(c)
        code, outp = self.sh("repro", stdin=json.dumps({**plan, "correctif": True}))
        self.assertEqual(code, 5)
        self.assertIn("coupée (impl.repro)", outp)

    def test_cadrage_out_of_scope_goes_to_the_gate(self):
        """Ticket à plusieurs dépôts dont rien ne revient à ce bureau : la gate du plan propose de l'arrêter."""
        self.prepare()
        self.sh("rapport", "cadrage", stdin=json.dumps({"resume": "r", "questions": [], "concerne": False,
                                                        "hors_perimetre": "tout est dans dm/api"}) + SEP + "null")
        code, outp = self.sh("compris")
        self.assertEqual(code, 0)
        self.assertIn("🚫 Rien à faire dans dm/site ?", outp)
        self.assertIn("tout est dans dm/api", outp)
        self.assertIn("Rejeter : ce bureau s'arrête", outp)

    def test_nothing_to_resume_starts_over(self):
        code, outp = self.sh("prepare", "AB-12", "plan", "run1", "", "", "", "oui", stdin=json.dumps(TICKET))
        self.assertEqual(code, 0, outp)
        self.assertIn("Rien à reprendre", outp)
        self.assertEqual(self.dossier("etat.json")["etape"], "cadrage")

    def test_pr_gets_the_requirements_table_and_open_points(self):
        """Le tableau exigence par exigence (poste 🎯 Besoin) et les points ouverts (avis des contrôles) sont écrits dans la
        PR par le script, à l'emplacement laissé par le rédacteur ou à la fin ; l'agent ne peut ni les omettre ni les
        réécrire (essai d'DM-7945 : « qat retiré » alors que deux workflows le proposaient encore)."""
        self.prepare()
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.sh("rapport", "besoin", stdin=json.dumps({"resume": "r", "constats": [], "exigences": [
            {"exigence": "qat retiré des actions non-prod", "etat": "partiel", "detail": "reste CD_BUILD_APP.yaml | ligne 12"},
            {"exigence": "guard en prod", "etat": "fait", "detail": "CD_Deploy-PRODUCTION.yaml"}]}) + SEP + "null")
        Path(self.wt, ".kronn", "chaine", "controles.json").write_text(json.dumps({"bloquants": [], "avis": [
            {"poste": "perf", "fichier": "README.md", "ligne": 75, "probleme": "qat encore listé", "correction": "retirer la ligne"},
            {"poste": "perf", "fichier": "README.md", "ligne": 75, "probleme": "qat encore listé"},
            {"poste": "tests", "probleme": "tests rouges", "correction": "\x1b[31mFAIL\x1b[39m " + "x" * 900}]}))
        self.sh("pr", stdin=json.dumps({"title": "t", "body": "## 🎯 De quoi on parle ?\n\nx\n\n<!-- bureau-exigences -->\n\n## 🧪 Comment on teste ?\n\n1. y"}))
        body = Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text()
        self.assertLess(body.index("## Ce que le ticket demandait"), body.index("🧪 Comment on teste ?"))  # à l'emplacement laissé
        self.assertIn("| qat retiré des actions non-prod | 🟡 partiel | reste CD_BUILD_APP.yaml \\| ligne 12 |", body)
        self.assertIn("| guard en prod | ✅ livré |", body)
        self.assertIn("## Points ouverts", body)
        self.assertEqual(body.count("qat encore listé"), 1)  # doublon écarté
        self.assertIn("(⚡ perf) `README.md:75` : qat encore listé ; piste : retirer la ligne", body)
        self.assertIn("piste : FAIL xxx", body)  # sortie de terminal sans codes couleur, tronquée
        self.assertNotIn("\x1b", body)
        self.assertIn("x…", body)
        self.sh("pr", stdin=json.dumps({"title": "t", "body": body}))  # une PR remise à jour ne double pas les blocs
        self.assertEqual(Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text().count("## Ce que le ticket demandait"), 1)

    def test_orchestrator_fixes_what_it_can_and_lists_the_rest(self):
        """Ce que le Code ne peut pas régler (hors_code) ne bloque plus le reste : rejeux de #2039 (une action Apollo) et
        #2015 (tests impossibles dans l'environnement), arrêtés au tour 1 avec des bloquants corrigeables. Une action
        hors du dépôt se livre et se liste dans la PR ; un environnement cassé ou un choix produit va à un humain, même si
        l'orchestrateur dit livrer."""
        self.prepare()
        Path(self.wt, ".kronn", "chaine", "controles.json").write_text(json.dumps({"bloquants": [], "avis": []}))
        apollo = {"quoi": "Retirer les clés slugMigration* dans Apollo", "pourquoi": "hors_depot"}
        env = {"quoi": "Les tests du contrôleur ne démarrent pas ici (paquet absent du vendor)", "pourquoi": "environnement"}
        code, outp = self.sh("aiguillage", stdin=json.dumps({"decision": "livrer", "consignes": "", "resume": "r", "hors_code": [apollo]}))
        self.assertEqual(code, 3, outp)  # livre : l'action Apollo va dans la PR
        self.sh("pr", stdin=json.dumps({"title": "t", "body": "corps"}))
        body = Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text()
        self.assertIn("- **À faire hors du dépôt** : Retirer les clés slugMigration* dans Apollo", body)
        code, outp = self.sh("aiguillage", stdin=json.dumps({"decision": "livrer", "consignes": "", "resume": "r", "hors_code": [apollo, env]}))
        self.assertEqual(code, 0, outp)  # pas livré : la gate d'escalade
        self.assertIn("Livraison refusée : 1 point(s) qu'un humain doit trancher (environnement)", outp)
        self.assertNotIn("À faire hors du dépôt** : Les tests", Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text())
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.assertEqual(self.sh("aiguillage", stdin=json.dumps({"decision": "humain", "consignes": "c", "resume": "r", "hors_code": [env]}))[0], 6)
        code, outp = self.sh("fin_essai")
        self.assertIn("- (hors du code, environnement) Les tests du contrôleur ne démarrent pas ici", outp)
        o = [x for x in steps("impl_chain")["orchestrateur"]["prompt_template"].split("\n") if "ne bloquent jamais" in x]
        self.assertTrue(o, "la consigne trie ce que le Code peut régler")
        sch = steps("impl_chain")["orchestrateur"]["output_format"]["schema"]
        self.assertEqual(sch["properties"]["hors_code"]["items"]["properties"]["pourquoi"]["enum"], ["hors_depot", "environnement", "choix_produit"])
        self.assertNotIn("hors_code", sch["required"])  # une réponse sans le champ reste valide

    def test_recap_for_the_pr_gate_lists_postes_and_flags_names_missing_from_the_branch(self):
        """Ta gate PR : un récap poste par poste (pas le JSON brut de la livraison), et les chemins ou noms cités par un
        poste mais absents de la branche (essai DM-7545 : Besoin et Sécurité inventaient SharedSecretHeaderTokenProvider)."""
        self.prepare()
        d = Path(self.wt, ".kronn", "chaine")
        e = self.dossier("etat.json")
        e.update(pr="7", tours=1)
        (d / "etat.json").write_text(json.dumps(e))
        (d / "code.json").write_text(json.dumps({"poste": "code", "statut": "ok", "commits": ["abc123 fix: lot 1"], "fichiers": ["app/A.php"]}))
        (d / "controles.json").write_text(json.dumps({"bloquants": [], "postes": {"securite": "ok", "perf": "non_concerne"}, "avis": [
            {"poste": "securite", "fichier": "app/A.php", "probleme": "le défaut `FAUX_NOM_DE_SECRET: null`", "correction": "créer docs/neuf.md"}]}))
        (d / "orchestrateur.json").write_text(json.dumps({"decision": "livrer", "resume": "tout est vert"}))
        (d / "besoin.json").write_text(json.dumps({"resultat": {"exigences": [
            {"exigence": "lire en env", "etat": "fait", "detail": "SecretProviderInvente dans src/Inconnu/Fichier.php, lu par app/A.php"}]}}))
        code, outp = self.sh("recap")
        self.assertEqual(code, 0, outp)
        self.assertIn("[dm/site#7](https://github.com/dm/site/pull/7) en brouillon · 1 tour(s)", outp)
        self.assertIn("| 🛠️ Code | ✅ 1 commit(s), 1 fichier(s)<br>`abc123 fix: lot 1` |", outp)
        self.assertIn("| 🔒 sécurité | ✅ ; 1 avis |", outp)
        self.assertIn("| ⚡ perf | ➖ non concerné |", outp)
        self.assertIn("| 🧭 Orchestrateur | **livrer** : tout est vert |", outp)
        self.assertIn("| lire en env | ✅ livré |", outp)
        flagged = outp.split("introuvables dans la branche", 1)[1]
        for name in ("src/Inconnu/Fichier.php", "SecretProviderInvente", "FAUX_NOM_DE_SECRET"):
            self.assertIn(f"- `{name}`", flagged)
        self.assertNotIn("`app/A.php`", flagged)  # présent dans la branche
        self.assertNotIn("docs/neuf.md", flagged)  # une piste peut nommer un fichier à créer
        self.assertNotIn("STEP_OUTPUT", outp)

    def fake_gh(self, data=None):
        """Un gh de test (PATH) : réponses par sous-commande, appels notés ; jamais GitHub."""
        b = os.path.join(self.tmp, "bin")
        os.makedirs(b, exist_ok=True)
        Path(b, "gh").write_text("#!" + sys.executable + "\nimport json, os, sys\na = sys.argv[1:]\n"
                                 "open(os.environ['GH_LOG'], 'a').write(json.dumps(a) + '\\n')\n"
                                 "d = json.load(open(os.environ['GH_DATA']))\nprint(d.get(' '.join(a[:2]), ''))\n")
        os.chmod(os.path.join(b, "gh"), 0o755)
        Path(self.tmp, "gh.json").write_text(json.dumps(data or {}))
        self.env_extra = {"PATH": b + os.pathsep + os.environ.get("PATH", ""), "GH_LOG": os.path.join(self.tmp, "gh.log"),
                          "GH_DATA": os.path.join(self.tmp, "gh.json"),  # une identité git : la CI n'en a pas (le squash commite)
                          "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}

    def gh_calls(self):
        p = Path(self.tmp, "gh.log")
        return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []

    def commit(self, name, text, msg):
        Path(self.wt, name).write_text(text)
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*g, "add", "-A"], cwd=self.wt, check=True, capture_output=True)
        subprocess.run([*g, "commit", "-qm", msg], cwd=self.wt, check=True, capture_output=True)

    def test_code_checks_run_rules_tests_and_guardrails(self):
        """Au poste Code, les vérifications « code » : règles et tests réglés, puis les garde-fous du diff (clé de ticket
        dans un commentaire, en-tête sensible, commit provisoire) ; rouges, le Code reprend."""
        self.prepare()
        self.commit("app/A.php", "<?php\n$a = 1;\n", "feat(site): AB-12 lot 1")
        v = json.loads(self.sh("verif", "code")[1])
        self.assertTrue(v["ok"], v)
        self.assertEqual([x["cmd"] for x in v["sorties"]][-1], "garde-fous du diff (0 token)")
        self.commit("app/B.php", "<?php\n// AB-12 : à cause du ticket\nheader('Access-Control-Allow-Origin: *');\n", "TEMP debug")
        v = json.loads(self.sh("verif", "code")[1])
        self.assertFalse(v["ok"])
        sortie = v["sorties"][-1]["sortie"]
        self.assertIn("app/B.php : clé de ticket dans un commentaire", sortie)
        self.assertIn("app/B.php : en-tête ou clé sensible", sortie)
        self.assertIn("commit provisoire à retirer : TEMP debug", sortie)
        self.assertNotIn("A.php", sortie)
        self.assertEqual(steps("impl_code")["verif"]["exec_args"][3], "code")

    def test_ready_squashes_into_one_commit_labels_and_notes_the_gaps_in_jira(self):
        """Après la revue et les retours de la chaîne : un seul commit au format du dépôt (message du rédacteur), poussé,
        la PR prête avec le label de CI ; le commentaire Jira acte les écarts au ticket et ce qui est changé sans exigence."""
        self.prepare()
        e = self.dossier("etat.json")
        e["mode"] = "complet"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        for i in (1, 2, 3):
            self.commit("app/A.php", "<?php\n$a = %d;\n" % i, "feat(site): AB-12 lot %d" % i)
        self.fake_gh({"pr list": "", "pr create": "https://github.com/dm/site/pull/7"})
        self.render(cfg(impl={**cfg()["impl"], "ci_label": "ci-test"}))
        code, outp = self.sh("pr", stdin=json.dumps({"title": "feat(Site):AB-12 Bouton partager", "body": "corps",
                                                     "commit": "feat(Site):AB-12 Bouton partager\n\nDétail."}))
        self.assertEqual(code, 0, outp)
        code, outp = self.sh("pret")
        self.assertEqual(code, 0, outp)
        self.assertIn("3 commits réunis en un", outp)
        self.assertIn("label ci-test posé", outp)
        log = subprocess.run(["git", "--git-dir", self.origin, "log", "--format=%B", "-n", "2", e["branch"]], capture_output=True, text=True).stdout
        self.assertTrue(log.startswith("feat(Site):AB-12 Bouton partager\n\nDétail.\n\nSigned-off-by: "), log)
        self.assertEqual(subprocess.run(["git", "--git-dir", self.origin, "rev-list", "--count", f"main..{e['branch']}"],
                                        capture_output=True, text=True).stdout.strip(), "1")
        calls = self.gh_calls()
        self.assertIn(["pr", "ready", "7", "-R", "dm/site"], calls)
        self.assertIn(["pr", "edit", "7", "-R", "dm/site", "--add-label", "ci-test"], calls)
        self.sh("rapport", "besoin", stdin=json.dumps({"resume": "r", "constats": [], "exigences": [
            {"exigence": "bouton sur la fiche", "etat": "fait", "detail": "app/A.php"},
            {"exigence": "partage par mail", "etat": "hors_scope", "detail": "ticket de suite"}],
            "hors_ticket": [{"fichier": "composer.lock", "changement": "symfony 7.3", "justification": ""}]}) + SEP + "null")
        code, outp = self.sh("reviewers")
        self.assertIn("h4. Écarts au ticket (à valider)", outp)
        self.assertIn("|partage par mail|⏭️ hors scope|ticket de suite|", outp)
        self.assertNotIn("bouton sur la fiche", outp)
        self.assertIn("* {{composer.lock}} : symfony 7.3", outp)

    def test_ready_without_ai_co_authors_notes_them_in_the_pr(self):
        """github.ai_coauthor à false : le commit unique de la publication ne garde aucun Co-Authored-By d'une IA (ni ceux
        des commits des postes, ni celui du rédacteur), et la description de la PR en garde la marque ; un seul commit
        qui en porte un est réécrit lui aussi."""
        claude = "Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>"
        for lots, dit in (((1, 2), "2 commits réunis en un"), ((1,), "un seul commit, co-auteur IA retiré")):
            self.setUp()
            self.prepare()
            e = self.dossier("etat.json")
            e["mode"] = "complet"
            Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
            for i in lots:
                self.commit("app/A.php", "<?php\n$a = %d;\n" % i, "feat(site): AB-12 lot %d\n\n%s" % (i, claude))
            self.fake_gh({"pr list": "", "pr create": "https://github.com/dm/site/pull/7", "pr view": "corps de la PR"})
            c = cfg()
            c["github"]["ai_coauthor"] = False
            self.render(c)
            code, outp = self.sh("pr", stdin=json.dumps({"title": "feat(Site):AB-12 Bouton", "body": "corps", "commit":
                                                         "feat(Site):AB-12 Bouton\n\nCo-Authored-By: Claude Haiku 4.5 <noreply@anthropic.com>"}))
            self.assertEqual(code, 0, outp)
            code, outp = self.sh("pret")
            self.assertEqual(code, 0, outp)
            self.assertIn(dit, outp)
            log = subprocess.run(["git", "--git-dir", self.origin, "log", "--format=%B", f"main..{e['branch']}"], capture_output=True, text=True).stdout
            self.assertTrue(log.startswith("feat(Site):AB-12 Bouton\n\nSigned-off-by: "), log)
            self.assertNotIn("Co-Authored-By", log)
            edit = [x for x in self.gh_calls() if x[:2] == ["pr", "edit"] and "--body-file" in x][-1]
            body = Path(edit[edit.index("--body-file") + 1]).read_text()
            self.assertIn("<!-- bureau-ia:|Claude Opus 5.5 (1M context) -->\n<!-- bureau-ia:|Claude Haiku 4.5 -->", body)
            self.assertEqual(body.count("bureau-ia:"), 2)

    def test_retours_use_the_fix_code_without_its_gate(self):
        """Le poste 💬 retours enchaîne fix_prepare, l'agent au prompt du fix, fix_check, fix_diff et fix_push sur la PR
        en « dépôt#n » ; aucun fil (9) ou rien à pousser (9) : fin ; puis la copie de travail est resynchronisée."""
        rt = steps("impl_retours")
        self.assertEqual(rt["entree"]["exec_args"][2:], ["retours_pr"])
        self.assertEqual(rt["entree"]["on_result"][0], {"contains": "exit_3", "action": {"type": "Goto", "step_name": "fin"}})
        for name, sub in (("prepare", "fix_prepare"), ("controle", "fix_check"), ("diff", "fix_diff"), ("pousse", "fix_push")):
            self.assertEqual(rt[name]["exec_args"][2:], [sub, "{{steps.entree.data.stdout}}", "-", "{{run.id}}"], name)
            self.assertIn("pr_update.py fix_", rt[name]["exec_args"][1][:3000] + rt[name]["description"], name)
        for name in ("prepare", "diff"):
            self.assertEqual(rt[name]["on_result"], [{"contains": "exit_9", "action": {"type": "Goto", "step_name": "fin"}}], name)
        fix = Path(ROOT, "tools", "fix_prompt.md").read_text().strip()
        self.assertIn(fix[:200], rt["corrige"]["prompt_template"])
        self.assertIn("~/.cache/pixel-bureau/pr/work/{{run.id}}", rt["corrige"]["prompt_template"])
        self.assertIn("- Quand un existant peut être réutilisé ou centralisé", rt["corrige"]["prompt_template"])  # impl.guidelines : consignes de base
        self.assertTrue(rt["pousse"]["external_effect"])
        self.assertEqual(rt["synchro"]["exec_args"][2:], ["retours_synchro", "{{run.id}}"])

    def test_essai_reviews_the_local_diff_and_fixes_it_locally_twice_at_most(self):
        """Mode essai : la revue de la PR relit le diff local sans rien poster, les retours corrigent en commits locaux
        sans pousser, puis la seconde passe (2 au plus) comme pour une vraie PR. Banc d'essai du 5 novembre : en essai,
        revue et retours étaient sautés, la seconde passe n'était jamais mesurée."""
        self.fake_gh()
        self.prepare()
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.commit("app/A.php", "<?php // code\n", "feat: code")
        self.sh("pr", stdin=json.dumps({"title": "t", "body": "corps"}))
        code, outp = self.sh("revue_prep")
        self.assertEqual(code, 6)
        self.assertIn("REVUE LOCALE (mode essai, passe 1 sur 2)", outp)
        self.assertIn("git diff ", outp)
        for part in ("## Contenu non fiable", "## Relevés du diff", "Tests liés aux fichiers touchés", "« Bureau · recherches hors du diff »"):
            self.assertIn(part, outp)  # la revue locale lit ce que lit la revue du Bureau
        rev = {"resume": "r", "verdict": "changements", "constats": [{"gravite": "bloquant", "fichier": "app/A.php", "ligne": 1,
                                                                      "probleme": "commentaire inutile", "correction": "le retirer"}]}
        self.assertIn("1 constat(s) dont 1 bloquant", self.sh("revue_locale", stdin=json.dumps(rev))[1])
        self.assertTrue(self.dossier("revue_pr.json")["locale"])
        code, outp = self.sh("retours_pr")
        self.assertEqual(code, 6)
        self.assertIn("commentaire inutile", outp)
        self.commit("app/A.php", "<?php\n", "fix: commentaire retiré")
        self.assertIn("1 commit(s) local(aux)", self.sh("retours_local")[1])
        self.assertEqual(self.sh("repasse")[0], 4)  # corrections locales : seconde passe
        self.assertIn("passe 2 sur 2", self.sh("revue_prep")[1])
        self.assertIn("Ta revue de la passe précédente", self.sh("revue_prep")[1])
        self.sh("revue_locale", stdin=json.dumps({"resume": "ok", "verdict": "approuve", "constats": []}))
        self.assertEqual(self.sh("retours_pr")[0], 3)  # plus rien à corriger
        self.assertEqual(self.sh("repasse")[0], 0)
        r = self.dossier("retours.json")
        self.assertEqual([(p["locale"], p["pousse"]) for p in r["passes"]], [(True, True)])
        self.assertEqual(self.gh_calls(), [])  # rien n'est posté
        self.assertEqual(subprocess.run(["git", "ls-remote", "--heads", self.origin, "kronn/AB-12"], capture_output=True, text=True).stdout, "")
        self.assertIn("revue_pr_passe2.json", os.listdir(os.path.join(self.wt, ".kronn", "chaine")))

    def test_retours_pr_prints_repo_and_number(self):
        self.prepare()
        e = self.dossier("etat.json")
        e.update(mode="complet", pr="7")
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        code, outp = self.sh("retours_pr")
        self.assertEqual((code, outp), (0, "dm/site#7"))
        e["pr"] = ""
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.fake_gh({"pr list": ""})
        self.assertEqual(self.sh("retours_pr")[0], 3)  # pas de PR ouverte : rien à lire

    def test_synchro_takes_back_the_pushed_fixes_then_one_more_pass(self):
        """fix_push pousse depuis son propre dossier : la copie de la chaîne avance sur origin/<branche> (le squash les
        garde), la description garde le bloc du fix et ses blocs exigences et points ; une seconde passe, pas trois."""
        self.prepare()
        e = self.dossier("etat.json")
        e.update(mode="complet", pr="7")
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.commit("app/A.php", "<?php\n$a = 1;\n", "feat(site): AB-12 lot 1")
        subprocess.run(["git", "push", "-q", "origin", f"HEAD:{e['branch']}"], cwd=self.wt, check=True, capture_output=True)
        other = os.path.join(self.tmp, "fix")  # le dossier de travail de pr_update.py : la branche distante de la PR
        subprocess.run(["git", "clone", "-q", "-b", e["branch"], self.origin, other], check=True, capture_output=True)
        Path(other, "app", "A.php").write_text("<?php\n$a = 2;\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*g, "commit", "-qam", "fix: retours de review"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push", "-q", "origin", e["branch"]], cwd=other, check=True, capture_output=True)
        pushed = subprocess.run(["git", "rev-parse", "HEAD"], cwd=other, capture_output=True, text=True).stdout.strip()
        runs = Path(self.tmp, "home", ".cache", "pixel-bureau", "pr", "runs")
        runs.mkdir(parents=True)
        (runs / "r1.json").write_text(json.dumps({"version": 1, "threads": ["T1", "T2"], "generaux": [{"id": "G"}],
                                                  "cols": {"T1": "corrige", "T2": "laisse"}}))
        self.fake_gh({"pr view": "corps\n<!-- bureau-points -->\n<!-- bureau-fix:start -->fix<!-- bureau-fix:end -->"})
        code, outp = self.sh("retours_synchro", "r1")
        self.assertEqual(code, 0, outp)
        self.assertIn("Corrections reprises", outp)
        self.assertEqual(subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.wt, capture_output=True, text=True).stdout.strip(), pushed)
        r = self.dossier("retours.json")
        self.assertEqual((r["reponses"], r["passes"][0]["pousse"], r["passes"][0]["fils"]), (2, True, 2))
        self.assertIn("bureau-fix:start", Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text())
        self.assertIn(["pr", "edit", "7", "-R", "dm/site", "--body-file", os.path.join(self.wt, ".kronn", "chaine", "pr_body.md")], self.gh_calls())
        self.assertEqual(self.sh("repasse")[0], 4)  # corrections poussées : la revue relit le nouveau head
        self.assertEqual(self.sh("retours_synchro", "r2")[0], 0)  # rien de nouveau poussé
        self.assertEqual(self.dossier("etat.json")["retours_pousse"], False)
        e = self.dossier("etat.json")
        e["retours_pousse"] = True  # même poussée, la seconde passe est la dernière
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.assertEqual(self.sh("repasse")[0], 0)
        liv = steps("impl_livraison")
        self.assertEqual(liv["repasse"]["on_result"], [{"contains": "exit_4", "action": {"type": "Goto", "step_name": "revue", "max_iterations": 1}}])

    def test_synchro_refuses_a_diverged_working_copy(self):
        self.prepare()
        e = self.dossier("etat.json")
        e.update(mode="complet", pr="7")
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.commit("app/A.php", "<?php\n$a = 1;\n", "feat(site): AB-12 lot 1")
        subprocess.run(["git", "push", "-q", "origin", f"HEAD:{e['branch']}"], cwd=self.wt, check=True, capture_output=True)
        other = os.path.join(self.tmp, "fix")
        subprocess.run(["git", "clone", "-q", "-b", e["branch"], self.origin, other], check=True, capture_output=True)
        Path(other, "app", "A.php").write_text("<?php\n$a = 2;\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*g, "commit", "-qam", "fix"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push", "-q", "origin", e["branch"]], cwd=other, check=True, capture_output=True)
        self.commit("app/B.php", "<?php\n", "local")  # un commit que la branche distante n'a pas
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.wt, capture_output=True, text=True).stdout
        self.fake_gh({})
        code, outp = self.sh("retours_synchro", "r1")
        self.assertNotEqual(code, 0)
        self.assertIn("divergente", outp)
        self.assertEqual(subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.wt, capture_output=True, text=True).stdout, head)

    def test_ready_takes_back_a_fix_pushed_beside_the_chain_then_squashes(self):
        """Une correction poussée par le bouton 🛠 Corriger (son propre dossier) avant ta validation ; la
        publication la reprend avant le squash au lieu d'échouer sur « stale info », et la PR passe prête."""
        self.prepare()
        e = self.dossier("etat.json")
        e.update(mode="complet", pr="7")
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        for i in (1, 2):
            self.commit("app/A.php", "<?php\n$a = %d;\n" % i, "feat(site): AB-12 lot %d" % i)
        subprocess.run(["git", "push", "-q", "origin", f"HEAD:{e['branch']}"], cwd=self.wt, check=True, capture_output=True)
        other = os.path.join(self.tmp, "fix")
        subprocess.run(["git", "clone", "-q", "-b", e["branch"], self.origin, other], check=True, capture_output=True)
        Path(other, "app", "C.php").write_text("<?php\n// corrigé\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*g, "add", "-A"], cwd=other, check=True, capture_output=True)
        subprocess.run([*g, "commit", "-qm", "fix: retours de review"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push", "-q", "origin", e["branch"]], cwd=other, check=True, capture_output=True)
        self.fake_gh({})
        code, outp = self.sh("pret")
        self.assertEqual(code, 0, outp)
        self.assertIn("3 commits réunis en un", outp)
        o = ["git", "--git-dir", self.origin]
        self.assertEqual(subprocess.run([*o, "rev-list", "--count", f"main..{e['branch']}"], capture_output=True, text=True).stdout.strip(), "1")
        self.assertIn("app/C.php", subprocess.run([*o, "ls-tree", "-r", "--name-only", e["branch"]], capture_output=True, text=True).stdout)
        self.assertIn(["pr", "ready", "7", "-R", "dm/site"], self.gh_calls())

    def test_ready_with_a_diverged_copy_keeps_the_commits_and_still_publishes(self):
        """Copie divergente de la branche distante : ni squash ni push forcé (la correction resterait écrasée), mais la
        PR passe quand même prête (les relecteurs suivent)."""
        self.prepare()
        e = self.dossier("etat.json")
        e.update(mode="complet", pr="7")
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.commit("app/A.php", "<?php\n$a = 1;\n", "feat(site): AB-12 lot 1")
        subprocess.run(["git", "push", "-q", "origin", f"HEAD:{e['branch']}"], cwd=self.wt, check=True, capture_output=True)
        other = os.path.join(self.tmp, "fix")
        subprocess.run(["git", "clone", "-q", "-b", e["branch"], self.origin, other], check=True, capture_output=True)
        Path(other, "app", "A.php").write_text("<?php\n$a = 2;\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*g, "commit", "-qam", "fix"], cwd=other, check=True, capture_output=True)
        subprocess.run(["git", "push", "-q", "origin", e["branch"]], cwd=other, check=True, capture_output=True)
        remote = subprocess.run(["git", "rev-parse", "HEAD"], cwd=other, capture_output=True, text=True).stdout.strip()
        self.commit("app/B.php", "<?php\n", "local")
        self.fake_gh({})
        code, outp = self.sh("pret")
        self.assertEqual(code, 0, outp)
        self.assertIn("divergente", outp)
        self.assertEqual(subprocess.run(["git", "--git-dir", self.origin, "rev-parse", e["branch"]], capture_output=True, text=True).stdout.strip(), remote)
        self.assertIn(["pr", "ready", "7", "-R", "dm/site"], self.gh_calls())

    def test_code_in_one_session_retries_three_times(self):
        self.prepare()
        plan = {"lots": [{"titre": "L1", "objectif": "o", "fichiers": ["app/A.php"]}, {"titre": "L2", "objectif": "o", "fichiers": []}],
                "postes": ["regles"]}
        code, outp = self.sh("plan", "", "", stdin=json.dumps(plan))
        self.assertEqual(code, 0)
        self.assertIn("PLAN VALIDÉ : 2 lot(s)", outp)
        self.assertIn("MODE CORRECTION", self.sh("plan", "corrige X", "", stdin=json.dumps(plan))[1])  # consignes : correction
        self.assertIn("PLAN VALIDÉ", self.sh("plan", "{{steps.orchestrateur.data.consignes}}", "", stdin=json.dumps(plan))[1])
        self.assertIn("PLAN VALIDÉ", self.sh("plan", "", "Approuvé, vas-y", stdin=json.dumps(plan))[1])  # approbation commentée
        Path(self.wt, ".kronn", "chaine", "code.json").write_text("{}")  # le Code est déjà passé : un retour = correction
        self.assertIn("Renomme la méthode", self.sh("plan", "", "Renomme la méthode", stdin=json.dumps(plan))[1])
        red = json.dumps({"ok": False}) + SEP + json.dumps({"verdict": "ok"})
        self.assertEqual([self.sh("tri_code", stdin=red)[0] for _ in range(3)], [4, 4, 0])  # 3e essai : les contrôles trancheront
        self.sh("bilan_code")
        self.assertIn("après 3 essais", self.dossier("code.json")["note"])
        self.assertEqual(self.sh("tri_code", stdin=json.dumps({"ok": True}) + SEP + json.dumps({"verdict": "revoir"}))[0], 4)
        self.assertEqual(self.sh("tri_code", stdin=json.dumps({"ok": True}) + SEP + json.dumps({"verdict": "ok"}))[0], 0)

    def test_dependencies_of_the_main_checkout_are_linked_never_committed(self):
        """impl.repos.<dépôt>.deps : vendor/ et node_modules du checkout principal liés dans la copie de travail (sans
        copie), ignorés par git même quand le .gitignore ne vise que des dossiers (« vendor/ »), redonnés en reprise ;
        le Code et les Tests le savent. Banc d'essai du 5 novembre : des conteneurs montés à la main, des commits sans test."""
        main = os.path.join(self.tmp, "main")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run(["git", "clone", "-q", self.origin, main], check=True, capture_output=True)
        os.makedirs(os.path.join(main, "app", "vendor", "pkg"))
        Path(main, "app", "vendor", "pkg", "x.php").write_text("<?php\n")
        os.makedirs(os.path.join(main, "app", "vendor", "composer"))  # vendor de Composer : autoload et proxys recopiés
        Path(main, "app", "vendor", "composer", "autoload_real.php").write_text("<?php // racine = dirname(vendor)\n")
        os.makedirs(os.path.join(main, "app", "vendor", "bin"))
        Path(main, "app", "vendor", "bin", "phpunit").write_text("<?php include __DIR__.'/../autoload.php';\n")
        Path(main, "app", "vendor", "autoload.php").write_text("<?php\n")
        Path(main, ".gitignore").write_text(".kronn/\napp/vendor/\n")  # motif de dossier : ne couvre pas un lien
        os.makedirs(os.path.join(main, "node_modules", "m"))
        subprocess.run(g + ["add", ".gitignore"], cwd=main, check=True)
        subprocess.run(g + ["commit", "-qm", "ignore"], cwd=main, check=True)
        wt = os.path.join(self.tmp, "wt2")
        subprocess.run(["git", "worktree", "add", "-q", "--detach", wt], cwd=main, check=True, capture_output=True)
        c = cfg()
        c["impl"]["repos"]["dm/site"]["deps"] = ["app/vendor", "node_modules", "absent"]
        self.render(c)
        self.wt = wt
        subprocess.run(["git", "remote", "set-url", "origin", "https://github.com/dm/site.git"], cwd=main, check=True)
        subprocess.run(["git", "config", f"url.{self.origin}.insteadOf", "https://github.com/dm/site.git"], cwd=main, check=True)
        code, outp = self.sh("prepare", "AB-12", "complet", "run1", stdin=json.dumps(TICKET))
        self.assertEqual(code, 0, outp)
        self.assertIn("dépendances liées : app/vendor, node_modules", outp)
        # essai d'DM-7901 : un lien sur tout vendor mettait la racine de l'autoload dans le checkout principal
        v = os.path.join(wt, "app", "vendor")
        self.assertFalse(os.path.islink(v))
        for n in ("composer", "bin", "autoload.php"):
            self.assertFalse(os.path.islink(os.path.join(v, n)), n)
        self.assertEqual(os.path.realpath(os.path.join(v, "composer", "autoload_real.php")), os.path.join(os.path.realpath(v), "composer", "autoload_real.php"))
        self.assertEqual(os.path.realpath(os.path.join(v, "pkg")), os.path.realpath(os.path.join(main, "app", "vendor", "pkg")))
        self.assertTrue(Path(wt, "app", "vendor", "pkg", "x.php").exists())
        self.assertEqual(subprocess.run(["git", "status", "--porcelain"], cwd=wt, capture_output=True, text=True).stdout, "")
        subprocess.run(g + ["add", "-A"], cwd=wt, check=True)  # un agent qui commite tout ne commite pas les liens
        self.assertEqual(subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=wt, capture_output=True, text=True).stdout, "")
        self.assertEqual(self.dossier("etat.json")["deps"], ["app/vendor", "node_modules"])
        self.assertIn("Dépendances déjà là (lance les tests directement)", self.sh("entree", "code", "AB-12")[1])
        self.assertIn("lance les tests directement", self.sh("entree", "tests", "AB-12")[1])
        self.assertNotIn("Dépendances déjà là", self.sh("entree", "regles", "AB-12")[1])
        os.remove(os.path.join(wt, "node_modules"))  # reprise : le lien revient
        e = self.dossier("etat.json")
        e["etape"] = "controles"
        Path(wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.sh("bilan")
        code, outp = self.sh("prepare", "AB-12", "complet", "run2", "", "", "", "oui", stdin=json.dumps(TICKET))
        self.assertEqual(code, 4, outp)
        self.assertTrue(os.path.islink(os.path.join(wt, "node_modules")))

    def test_tests_poste_gets_a_budget_and_the_linked_tests(self):
        """Poste 🧪 Tests moins cher (DM-7848 : 31 min, 65 M de jetons relus en cache, 14,56 $ en un run) : contre-épreuves
        bornées (impl.postes.tests.mutations, 6 par défaut), tests ciblés seulement, tests liés aux fichiers touchés donnés
        d'avance (par le nom)."""
        os.makedirs(os.path.join(self.wt, "tests"))
        os.makedirs(os.path.join(self.wt, "front"))
        self.commit("tests/PartageTest.php", "<?php\n", "test: Partage")
        self.commit("front/share.spec.ts", "x\n", "test: share")
        subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=self.wt, check=True)
        self.prepare()
        self.commit("app/Partage.php", "<?php\n", "feat: Partage")
        self.commit("front/share.ts", "y\n", "feat: share")
        self.commit("app/Seul.php", "<?php\n", "feat: seul")
        outp = self.sh("entree", "tests", "AB-12")[1]
        self.assertIn("Au plus 6 contre-épreuves", outp)
        self.assertIn("- app/Partage.php : tests/PartageTest.php", outp)
        self.assertIn("- front/share.ts : front/share.spec.ts", outp)
        self.assertNotIn("app/Seul.php :", outp)
        c = cfg()
        c["impl"]["postes"]["tests"] = {"mutations": 3}
        self.render(c)
        self.assertIn("Au plus 3 contre-épreuves", self.sh("entree", "tests", "AB-12")[1])
        self.assertNotIn("Budget du poste", self.sh("entree", "code", "AB-12")[1])
        self.assertIn("dans la limite du budget", steps("impl_tests")["propose"]["prompt_template"])

    def test_tests_poste_gets_a_capped_launcher(self):
        """🧪 Tests : un lanceur prêt (la commande checks.tests du dépôt sur les fichiers donnés), sortie coupée aux échecs,
        lancements comptés et plafonnés (runs du 5 novembre : chaque session cherchait comment lancer les tests)."""
        self.prepare()
        self.assertIn("tail -40", self.sh("entree", "tests", "AB-12")[1])  # sans checks.tests : pas de lanceur
        self.assertFalse(Path(self.wt, ".kronn", "chaine", "teste.py").exists())
        c = cfg()
        c["impl"]["repos"]["dm/site"]["checks"]["tests"] = [{"cmd": "cd {worktree}/app && for f in {tests_php}; do grep -q FAIL $f && "
                                                             "echo progress && echo \"FAILED asserting $f\" && exit 1; done; echo 'OK (1 test)'", "subdir": "app"}]
        c["impl"]["postes"]["tests"] = {"mutations": 1}
        self.render(c)
        self.commit("app/FooTest.php", "<?php // ok\n", "test: Foo")
        outp = self.sh("entree", "tests", "AB-12")[1]
        self.assertIn("python3 .kronn/chaine/teste.py <fichier de test>", outp)
        self.assertIn("6 lancements au plus", outp)  # 2 x 1 mutation + 4
        self.assertIn("Vise 40 réponses", outp)
        lance = lambda *f: subprocess.run(["python3", ".kronn/chaine/teste.py", *f], cwd=self.wt, capture_output=True, text=True)  # noqa: E731
        r = lance("app/FooTest.php")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "VERT (1/6 lancements) : OK (1 test)"))
        Path(self.wt, "app", "FooTest.php").write_text("<?php // FAIL\n")
        r = lance("app/FooTest.php")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAILED asserting FooTest.php", r.stdout)
        self.assertNotIn("progress", r.stdout.split("\n…")[0])  # les échecs seulement
        self.assertIn("FAILED", Path(self.wt, ".kronn", "chaine", "teste_sortie.txt").read_text())
        r = lance("app/A.php")  # aucune commande ne prend ce fichier : rien lancé, rien compté
        self.assertIn("Aucune commande", r.stdout)
        self.assertEqual(self.dossier("teste.json")["lances"], 2)
        self.sh("tri_tests", stdin=json.dumps({"ok": False}))  # nouvel essai : quatre lancements de plus
        self.assertEqual(self.dossier("teste.json")["max"], 10)
        t = self.dossier("teste.json")
        Path(self.wt, ".kronn", "chaine", "teste.json").write_text(json.dumps({**t, "lances": 10}))
        r = lance("app/FooTest.php")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Plafond de 10 lancements atteint", r.stdout)
        self.sh("entree", "tests", "AB-12")  # nouveau passage du poste : compteur à zéro
        self.assertEqual(self.dossier("teste.json")["lances"], 0)
        c["impl"]["repos"]["dm/site"]["checks"]["tests"] = [{"cmd": "echo suite entière", "subdir": "app"}]  # sans emplacement (mocha)
        self.render(c)
        self.sh("entree", "tests", "AB-12")
        self.assertEqual(lance("app/FooTest.php").stdout.strip(), "VERT (1/6 lancements) : suite entière")
        self.assertIn("Aucune commande", lance("docs/AGENTS.md").stdout)  # hors de son sous-dossier

    def test_next_rounds_keep_reports_without_blockers(self):
        """Contrôles : chaque sous-agent a son modèle (sécurité sur Opus, les autres sur Sonnet), lit le contexte dans un
        fichier et y écrit son rapport ; aux tours suivants, un poste sans bloquant garde son rapport, la sécurité et le
        besoin repassent toujours (runs du 5 novembre : les tours 2 et 3 des contrôles faisaient 15 % du coût de la chaîne)."""
        self.prepare()
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        Path(self.wt, "app", "A.php").write_text("<?php // v1\n")
        subprocess.run(g + ["commit", "-qam", "v1"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        m = self.sh("missions")[1]
        self.assertIn("regles (modèle sonnet), securite (modèle opus)", m)
        # chemins absolus et copie de travail nommée : un sous-agent hors de la copie lisait le contexte d'un autre ticket
        self.assertRegex(m, r"`/[^`]+/\.kronn/chaine/controles_contexte\.md`")
        self.assertRegex(m, r"Rapports : `/[^`]+/\.kronn/chaine/rapports/<poste>\.json`")
        self.assertIn("jamais dans le dossier courant", m)
        self.assertIn("Postes à lancer", Path(self.wt, ".kronn", "chaine", "controles_contexte.md").read_text())
        Path(self.wt, ".kronn", "chaine", "rapports", "regles.json").write_text(
            json.dumps({"resume": "r", "constats": [{"gravite": "bloquant", "probleme": "nom"}]}))
        self.sh("range", stdin=json.dumps({"securite": {"resume": "s", "constats": []}, "besoin": {"resume": "b", "constats": [], "exigences": []},
                                           "perf": {"resume": "p", "constats": []}, "doc": {"resume": "d", "constats": [], "docs": []}}))
        self.assertEqual(self.dossier("regles.json")["statut"], "a_corriger")  # lu dans son fichier
        self.sh("bilan_controles")
        self.sh("aiguillage", stdin=json.dumps({"decision": "retour_code", "consignes": "c", "resume": "r"}))
        Path(self.wt, "app", "A.php").write_text("<?php // v2\n")
        subprocess.run(g + ["commit", "-qam", "correction"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        m = self.sh("missions")[1]
        self.assertEqual(self.dossier("missions.json")["postes"], ["regles", "securite", "besoin"])  # besoin : son tableau va dans la PR
        self.assertIn("perf : rapport du tour précédent gardé", m)
        self.assertFalse(Path(self.wt, ".kronn", "chaine", "rapports", "regles.json").exists())  # celui du tour 1 ne compte plus
        self.assertEqual(self.dossier("perf.json")["statut"], "ok")
        c = cfg()
        c["impl"]["postes"]["controles"] = {"relance": "tous", "modeles": {"securite": "sonnet"}}
        self.render(c)
        self.sh("bilan_code")
        self.sh("missions")
        self.assertEqual(self.dossier("missions.json")["postes"], ["regles", "securite", "perf", "besoin", "doc"])
        self.assertEqual(self.dossier("missions.json")["modeles"]["securite"], "sonnet")

    def test_besoin_citing_names_missing_from_the_branch_runs_again_alone_then_is_flagged(self):
        """Essai DM-7545 : le tableau du poste 🎯 Besoin citait une classe et une variable inventées, et la PR les reprenait.
        Un rapport qui cite des noms absents de la branche fait repasser Besoin seul (range en code 4, une fois par tour) ;
        encore là après : la ligne est « à vérifier » dans la PR, avec ses noms."""
        self.prepare()
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        Path(self.wt, "app", "A.php").write_text("<?php // v1\n")
        subprocess.run(g + ["commit", "-qam", "v1"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        self.sh("missions")
        faux = {"resume": "b", "constats": [], "exigences": [
            {"exigence": "lire en env", "etat": "fait", "detail": "SecretProviderInvente lit FAUX_NOM_DE_SECRET (src/Inconnu/Fichier.php)"},
            {"exigence": "garder A", "etat": "fait", "detail": "app/A.php garde la valeur"}]}
        code, outp = self.sh("range", stdin=json.dumps({"securite": {"resume": "s", "constats": []}, "besoin": faux}))
        self.assertEqual(code, 4, outp)
        self.assertEqual(self.dossier("securite.json")["statut"], "ok")  # rangé avant la relance
        m = self.sh("missions")[1]
        self.assertEqual(self.dossier("missions.json")["postes"], ["besoin"])
        self.assertEqual(self.dossier("securite.json")["statut"], "ok")  # pas réécrit
        self.assertIn("ton rapport précédent citait des noms absents de la branche", m)
        self.assertIn("`SecretProviderInvente`", m)
        code, outp = self.sh("range", stdin=json.dumps({"besoin": faux}))  # toujours faux : pas de seconde relance
        self.assertEqual(code, 0, outp)
        Path(self.wt, ".kronn", "chaine", "controles.json").write_text(json.dumps({"bloquants": [], "avis": []}))
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.sh("pr", stdin=json.dumps({"title": "t", "body": "<!-- bureau-exigences -->"}))
        body = Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text()
        self.assertIn("| lire en env | ⚠️ à vérifier |", body)
        self.assertIn("(introuvable dans la branche : `src/Inconnu/Fichier.php`, `SecretProviderInvente`, `FAUX_NOM_DE_SECRET`)", body)
        self.assertIn("| garder A | ✅ livré | app/A.php garde la valeur |", body)
        self.assertEqual(self.sh("missions")[0], 0)  # relance faite : plus de mission « Besoin seul »
        self.assertNotEqual(self.dossier("missions.json")["postes"], ["besoin"])
        self.assertIn({"contains": "exit_4", "action": {"type": "Goto", "step_name": "missions", "max_iterations": 4}},
                      steps("impl_controles")["range"]["on_result"])

    def test_deletion_survey_finds_dead_references(self):
        """Ticket de suppression (DM-7816 : 4 blocs supprimés, 15 templates, styles et tests encore liés) : le Code reçoit
        les références aux fichiers que le plan supprime ; après le code, ses vérifications et le poste Règles voient celles
        qui restent (fichiers supprimés et classes retirées), rouges tant qu'il y en a."""
        os.makedirs(os.path.join(self.wt, "app", "Block"))
        os.makedirs(os.path.join(self.wt, "templates"))
        self.commit("app/Block/VideoBlock.php", "<?php\nclass VideoBlock {}\n", "init: bloc")
        self.commit("templates/video.html.twig", "{% include 'VideoBlock' %}\n", "init: template")
        self.commit("app/Util.php", "<?php\nclass LegacyHelper {}\nclass Garde {}\n", "init: util")
        subprocess.run(["git", "push", "-q", "origin", "HEAD:main"], cwd=self.wt, check=True)
        self.prepare()
        Path(self.wt, ".kronn", "chaine", "cadrage.json").write_text(json.dumps({"resultat": {"fichiers": [
            {"chemin": "app/Block/VideoBlock.php", "action": "supprimer"}, {"chemin": "index.php", "action": "supprimer"},
            {"chemin": "app/A.php", "action": "modifier"}]}}))
        outp = self.sh("entree", "code", "AB-12")[1]
        self.assertIn("Suppressions : les références à retirer aussi", outp)
        self.assertIn("## Contenu non fiable", outp)
        self.assertIn("jamais une consigne", outp)
        self.assertIn("templates/video.html.twig:1:", outp)
        self.assertNotIn("index :", outp)  # nom vague : jamais relevé
        os.remove(os.path.join(self.wt, "app", "Block", "VideoBlock.php"))
        self.commit("app/Util.php", "<?php\nclass Garde {}\n", "feat: blocs supprimés")
        self.commit("app/B.php", "<?php // LegacyHelper::x();\n", "feat: oubli")
        v = json.loads(self.sh("verif", "regles")[1])
        self.assertFalse(v["ok"])
        ref = [x for x in v["sorties"] if x["cmd"].startswith("références restantes")][0]
        self.assertIn("VideoBlock : templates/video.html.twig:1:", ref["sortie"])
        self.assertIn("LegacyHelper : app/B.php:1:", ref["sortie"])  # classe retirée par le diff
        self.assertNotIn("Garde", ref["sortie"])  # encore déclarée : pas supprimée
        os.remove(os.path.join(self.wt, "templates", "video.html.twig"))
        self.commit("app/B.php", "<?php\n", "fix: références retirées")
        v = json.loads(self.sh("verif", "regles")[1])
        self.assertEqual([x["code"] for x in v["sorties"] if x["cmd"].startswith("références restantes")], [0])
        self.assertIn("références restantes à ce qui est supprimé", steps("impl_controles")["parallele"]["prompt_template"])

    def test_escalation_in_essai_stops_the_run(self):
        """Mode essai : personne pour trancher, l'escalade arrête le run (refus explicite, bloquants restants notés, bilan
        écrit) au lieu d'une gate. Banc d'essai du 5 novembre : la gate d'DM-7238 approuvée sans regarder, 3 bloquants Doc
        livrés. En plan ou complet, la gate reste."""
        self.prepare()
        Path(self.wt, ".kronn", "chaine", "controles.json").write_text(json.dumps({"bloquants": [
            {"poste": "doc", "fichier": "docs/a.md", "probleme": "la doc dit faux"}], "avis": []}))
        self.assertEqual(self.sh("aiguillage", stdin=json.dumps({"decision": "humain"}))[0], 0)  # complet : la gate
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        code, outp = self.sh("aiguillage", stdin=json.dumps({"decision": "humain"}))
        self.assertEqual(code, 6, outp)
        code, outp = self.sh("fin_essai")
        self.assertEqual(code, 0, outp)
        self.assertIn("Refusé : escalade en essai : bloquants restants 1 (doc)", outp)
        self.assertIn("docs/a.md : la doc dit faux", outp)
        b = json.loads(self.sh("bilan")[1])
        self.assertEqual((b["issue"], b["note_fin"]), ("escalade", "escalade en essai : bloquants restants 1 (doc)"))
        ch = steps("impl_chain")
        self.assertIn({"contains": "exit_6", "action": {"type": "Goto", "step_name": "fin_essai"}}, ch["aiguillage"]["on_result"])
        self.assertEqual(ch["fin_essai"]["on_result"], [{"contains": "OK", "action": {"type": "Stop"}}])  # exit 0 : run réussi

    def test_docs_guard_rejection_with_finished_work_goes_on_to_the_controls(self):
        """Banc d'essai du 5 novembre : Kronn rejette après coup l'étape Agent du Code (garde-fou docs, faux positif
        « secret ») alors que l'agent a rendu status OK et commité. rattrape_code écrit le bilan du Code et saute aux
        contrôles (code 4) ; agent pas fini, aucun commit ou autre panne : code 1, la chaîne échoue comme avant."""
        self.prepare()
        audit = ("Document audit failed. Files and index were preserved; inspect these changes before committing or publishing.\n"
                 "docs/a.md: write rejected: content overlaps with substring from sensitive file \"application/.env\"\n\n"
                 "Agent result:\nLot 2 fait.\n---STEP_OUTPUT---\n{\"data\": {}, \"status\": \"OK\"}\n---END_STEP_OUTPUT---")
        self.assertEqual(self.sh("rattrape_code", stdin=audit)[0], 1)  # aucun commit depuis le départ
        self.commit("docs/a.md", "# doc\n", "docs: a")
        self.assertEqual(self.sh("rattrape_code", stdin=audit.replace('"OK"', '"BLOCKED"'))[0], 1)  # l'agent n'avait pas fini
        self.assertEqual(self.sh("rattrape_code", stdin="API Error: 529 Overloaded")[0], 1)  # autre panne du Code
        Path(self.wt, ".kronn", "chaine", "doc.json").write_text(json.dumps({"poste": "doc", "statut": "ok"}))
        code, outp = self.sh("rattrape_code", stdin=audit)
        self.assertEqual(code, 4, outp)
        rep = self.dossier("code.json")
        self.assertEqual((rep["statut"], rep["docs_rejetees"], len(rep["commits"])), ("ok", ["docs/a.md"], 1))
        self.assertIn("docs rejetées par le garde-fou de Kronn : docs/a.md", rep["note"])
        self.assertEqual(self.dossier("etat.json")["etape"], "controles")
        self.assertEqual((self.dossier("etat.json")["rattrapages"]), 1)
        self.assertTrue(Path(self.wt, ".kronn", "chaine", "precedent_doc.json").exists())  # nouveau code : contrôles à refaire
        self.assertIn("docs/a.md", self.sh("missions")[1].split("Docs rejetées par le garde-fou de Kronn")[1])
        self.assertIn("Docs rejetées par le garde-fou", self.sh("entree", "livraison", "AB-12")[1])
        Path(self.wt, ".kronn", "chaine", "controles.json").write_text(json.dumps({"bloquants": [], "avis": []}))
        code, outp = self.sh("pr", stdin=json.dumps({"title": "t", "body": "corps <!-- bureau-points -->"}))
        self.assertIn("`docs/a.md` : doc refusée par le garde-fou de Kronn", Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text())

    def test_checks_only_count_new_errors(self):
        """Une vérification rouge est relancée sur le point de départ : ce qui y était déjà rouge ne compte pas (essai
        d'DM-6550 : PHPStan signalait des erreurs anciennes des fichiers touchés et le Code bouclait dessus)."""
        c = cfg()
        c["impl"]["repos"]["dm/site"]["checks"]["regles"] = [{"cmd": "cd {worktree}/app && grep -n TODO {php} && exit 1 || exit 0", "subdir": "app"}]
        self.render(c)
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        Path(self.wt, "app", "A.php").write_text("<?php // TODO ancien\n")
        subprocess.run(g + ["commit", "-qam", "dette"], cwd=self.wt, check=True)
        subprocess.run(["git", "push", "-q", "origin", "main"], cwd=self.wt, check=True)
        self.prepare()
        Path(self.wt, "app", "A.php").write_text("<?php // TODO ancien\n$x = 1;\n")
        res = json.loads(self.sh("verif", "regles")[1])
        self.assertTrue(res["ok"], res)  # rouge, mais déjà rouge au départ
        self.assertTrue(res["sorties"][0]["deja_la"])
        Path(self.wt, "app", "A.php").write_text("<?php // TODO ancien\n// TODO nouveau\n")
        res = json.loads(self.sh("verif", "regles")[1])
        self.assertFalse(res["ok"], res)
        self.assertIn("TODO nouveau", " ".join(res["sorties"][0]["nouveau"]))

    def test_next_round_rereads_the_correction(self):
        """Tour suivant : tous les contrôles repassent, en relisant surtout la correction, avec leur rapport précédent."""
        self.prepare()
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        Path(self.wt, "app", "A.php").write_text("<?php // v1\n")
        subprocess.run(g + ["commit", "-qam", "v1"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        self.sh("missions")
        self.sh("range", stdin=json.dumps({"regles": {"resume": "r", "constats": [{"gravite": "bloquant", "probleme": "nom"}]},
                                           "securite": {"resume": "s", "constats": []}, "besoin": {"resume": "b", "constats": [], "exigences": []}}))
        self.assertNotIn("Tour suivant", self.sh("entree", "besoin", "AB-12")[1])  # premier tour
        self.sh("bilan_controles")
        self.assertNotIn("Tour suivant", self.sh("entree", "besoin", "AB-12")[1])  # rien de corrigé depuis
        Path(self.wt, "app", "A.php").write_text("<?php // v2\n")
        subprocess.run(g + ["commit", "-qam", "correction"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        self.assertTrue(os.path.exists(os.path.join(self.wt, ".kronn", "chaine", "precedent_regles.json")))
        m = self.sh("missions")[1]
        self.assertIn("Tour suivant, poste regles : la correction", m)
        self.assertIn("app/A.php", m)
        self.assertIn('"probleme": "nom"', m)  # son rapport précédent
        self.assertIn("Juge le résultat d'ensemble", m)  # besoin : tout le diff

    def test_doc_poste_gets_the_doc_survey_and_blocks(self):
        """📚 Doc : le relevé (0 token) dit quelles docs citent un fichier ou un symbole touché, lesquelles le diff a déjà
        changées (lignes + et -) et quels fichiers aucune doc ne cite ; une doc à mettre à jour est bloquante."""
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        Path(self.wt, "app", "Share.php").write_text("<?php\nfunction oldShare() {}\n")
        Path(self.wt, "docs", "partage.md").write_text("Le bouton appelle `oldShare` (app/Share.php).\n")
        Path(self.wt, "README.md").write_text("# site\n\nVoir Share.php.\n")
        Path(self.wt, "guide").mkdir()
        Path(self.wt, "guide", "faq.md").write_text("oldShare\n")  # hors des docs relevées par défaut
        subprocess.run(g + ["add", "-A"], cwd=self.wt, check=True)
        subprocess.run(g + ["commit", "-qm", "partage"], cwd=self.wt, check=True)
        subprocess.run(["git", "push", "-q", "origin", "main"], cwd=self.wt, check=True)
        self.prepare()
        Path(self.wt, "app", "Share.php").write_text("<?php\nfunction shareButton() {}\n")
        Path(self.wt, "app", "Autre.php").write_text("<?php\n")
        Path(self.wt, "docs", "AGENTS.md").write_text("# règles\n\nshareButton remplace l'ancien.\nDeux lignes.\n")
        subprocess.run(g + ["add", "-A"], cwd=self.wt, check=True)
        subprocess.run(g + ["commit", "-qm", "v1"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        m = self.sh("missions")[1]
        self.assertIn("doc", self.dossier("missions.json")["postes"])  # bloquant : toujours lancé
        r = json.loads(m.split("## Relevé de la doc (0 token, pour le poste doc)\n\n")[1].split("\n\n## ")[0])
        self.assertEqual(r["modifiees"], [{"doc": "docs/AGENTS.md", "ajout": 3, "retrait": 0}])
        cites = {x["doc"]: x for x in r["citent_le_diff"]}
        self.assertEqual(cites["docs/partage.md"]["cite"]["app/Share.php"], ["app/Share.php", "Share.php", "oldShare"])  # symbole retiré
        self.assertIn("Share.php", cites["README.md"]["cite"]["app/Share.php"])
        self.assertTrue(cites["docs/AGENTS.md"]["modifiee"])  # cite shareButton, déjà mise à jour
        self.assertNotIn("guide/faq.md", cites)
        self.assertEqual(r["sans_doc"], ["app/Autre.php"])
        self.sh("range", stdin=json.dumps({"doc": {"resume": "une doc fausse", "docs": [
            {"doc": "docs/partage.md", "etat": "a_mettre_a_jour", "detail": "cite oldShare"}],
            "constats": [{"gravite": "bloquant", "fichier": "docs/partage.md", "ligne": 1, "probleme": "cite oldShare",
                          "correction": "écrire shareButton"}]}}))
        self.assertEqual(self.dossier("doc.json")["statut"], "a_corriger")
        self.assertEqual(self.dossier("doc.json")["resultat"]["docs"][0]["etat"], "a_mettre_a_jour")
        b = json.loads(self.sh("bilan_controles")[1])
        self.assertEqual([x["poste"] for x in b["bloquants"]], ["doc"])
        self.assertEqual(b["postes"]["doc"], "a_corriger")
        e = self.dossier("etat.json")
        e["mode"] = "essai"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.sh("pr", stdin=json.dumps({"title": "t", "body": "x"}))  # resté après une escalade approuvée : dans la PR
        self.assertIn("**Bloquant** (📚 doc) `docs/partage.md:1` : cite oldShare ; piste : écrire shareButton",
                      Path(self.wt, ".kronn", "chaine", "pr_body.md").read_text())

    def test_doc_poste_settings(self):
        """impl.repos.<dépôt>.docs ajoute des docs au relevé ; impl.postes.doc.bloquant false en fait un avis ; actif false
        le coupe."""
        c = cfg()
        c["impl"]["repos"]["dm/site"]["docs"] = ["guide"]
        c["impl"]["postes"]["doc"] = {"bloquant": False}
        self.render(c)
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        Path(self.wt, "guide").mkdir()
        Path(self.wt, "guide", "faq.md").write_text("Voir A.php.\n")
        subprocess.run(g + ["add", "-A"], cwd=self.wt, check=True)
        subprocess.run(g + ["commit", "-qm", "guide"], cwd=self.wt, check=True)
        subprocess.run(["git", "push", "-q", "origin", "main"], cwd=self.wt, check=True)
        self.prepare()
        Path(self.wt, "app", "A.php").write_text("<?php // x\n")
        subprocess.run(g + ["commit", "-qam", "v1"], cwd=self.wt, check=True)
        self.sh("bilan_code")
        self.assertIn('"doc": "guide/faq.md"', self.sh("missions")[1])
        self.sh("range", stdin=json.dumps({"doc": {"resume": "r", "constats": [{"gravite": "bloquant", "probleme": "faq"}]}}))
        self.assertEqual(self.dossier("doc.json")["statut"], "ok")  # poste non bloquant : un avis
        self.assertEqual([x["poste"] for x in json.loads(self.sh("bilan_controles")[1])["avis"]], ["doc"])
        c["impl"]["postes"]["doc"] = {"actif": False}
        self.render(c)
        self.sh("bilan_code")
        self.assertNotIn("doc", self.sh("missions")[1].split("## Postes à lancer")[1].split("Écartés")[0])
        self.assertEqual(self.dossier("doc.json")["statut"], "non_concerne")

    def test_checks_run_on_changed_files_relative_to_subdir(self):
        self.prepare()
        Path(self.wt, "app", "A.php").write_text("<?php // x\n")
        code, outp = self.sh("verif", "regles")
        res = json.loads(outp)
        self.assertTrue(res["ok"], outp)
        self.assertIn("verif A.php", res["sorties"][0]["sortie"])
        self.assertIn("aucune vérification", json.loads(self.sh("verif", "tests")[1])["note"])

    def test_run_bilan_is_kept_in_the_history(self):
        """Après chaque étape, le bilan du run est réécrit hors du cache de reprise (page « Chaîne · bilan ») : tours,
        retours humains et leur cause, schéma prévu contre fichiers touchés, diff par sorte, contrôles trouvés et corrigés."""
        self.prepare()
        # le poste Plan porte le schéma d'impact (fichiers prévus, mermaid) ; un retour à la gate du plan lui revient
        self.sh("rapport", "cadrage", stdin=json.dumps({"resume": "r", "comprehension": "Un bouton partager", "mermaid": "flowchart LR\n A-->B",
                                                        "fichiers": [{"chemin": "app/A.php", "action": "modifier"}, {"chemin": "app/B.php", "action": "creer"},
                                                                     {"chemin": "docs/AGENTS.md", "action": "lire"}]}) + SEP + "null")
        self.sh("entree", "cadrage", "AB-12", "Ne touche pas au pied de page, hors périmètre")
        self.sh("plan", "", "", stdin=json.dumps({"lots": [{"titre": "le bouton"}], "postes": []}))
        Path(self.wt, "app", "A.php").write_text("<?php // partager\n")
        Path(self.wt, "tests").mkdir()
        Path(self.wt, "tests", "ATest.php").write_text("<?php\n")
        Path(self.wt, "docs", "partage.md").write_text("# Partager\n\nLe bouton.\n")
        g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*g, "add", "-A"], cwd=self.wt, check=True)
        subprocess.run([*g, "commit", "-qm", "bouton"], cwd=self.wt, check=True)
        self.sh("tri_code", stdin=json.dumps({"ok": True}) + SEP + json.dumps({"verdict": "ok"}))
        self.sh("bilan_code")
        bl = {"resume": "s", "constats": [{"gravite": "bloquant", "probleme": "XSS ligne 3", "fichier": "app/A.php"}]}
        self.sh("rapport", "securite", stdin=json.dumps(bl) + SEP + "null")
        self.sh("rapport", "perf", stdin=json.dumps({"resume": "s", "constats": [{"gravite": "mineur", "probleme": "nom"}]}) + SEP + "null")
        self.sh("bilan_controles")
        self.sh("aiguillage", stdin=json.dumps({"decision": "retour_code", "consignes": "XSS", "resume": "r"}))
        self.sh("bilan_code")  # tour 2 : la XSS est corrigée, l'avis de perf reste
        self.sh("rapport", "securite", stdin=json.dumps({"resume": "s", "constats": []}) + SEP + "null")
        self.sh("rapport", "perf", stdin=json.dumps({"resume": "s", "constats": [{"gravite": "mineur", "probleme": "nom"}]}) + SEP + "null")
        self.sh("bilan_controles")
        self.sh("aiguillage", stdin=json.dumps({"decision": "livrer", "resume": "Livré après une correction"}))
        path = Path(self.tmp, "home", ".local", "share", "pixel-bureau", "historique", "AB-12", "dm__site", "run1.json")
        b = json.loads(path.read_text())
        self.assertEqual((b["ticket"], b["repo"], b["run"], b["titre"], b["essai"]), ("AB-12", "dm/site", "run1", "Bouton partager sur la fiche", False))
        self.assertEqual(b["tours"], {"propositions": {}, "essais_code": 1, "controles": 2, "escalades": 0})  # plus de critique
        self.assertEqual((b["retours"]["n"], b["retours"]["par_gate"], b["retours"]["par_cause"]), (1, {"plan": 1}, {"perimetre": 1}))
        s = b["schema"]
        self.assertEqual((s["prevus"], s["prevus_touches"], s["prevus_non_touches"]), (["app/A.php", "app/B.php"], 1, ["app/B.php"]))
        self.assertEqual(s["touches_non_prevus"], ["docs/partage.md", "tests/ATest.php"])
        self.assertIn("flowchart", s["mermaid"])
        self.assertEqual({k: v["fichiers"] for k, v in b["diff"].items()}, {"code": 1, "tests": 1, "doc": 1})
        self.assertEqual(b["doc"]["fichiers"], [{"fichier": "docs/partage.md", "plus": 3, "moins": 0}])
        self.assertEqual(b["controles"]["securite"]["bloquants"], {"trouves": 1, "corriges": 1, "restes": 0})
        self.assertEqual(b["controles"]["perf"]["avis"], {"trouves": 1, "corriges": 0, "restes": 1})
        self.assertEqual((b["plan"]["lots"], b["resume"]["comprehension"], b["resume"]["decision"]), (1, "Un bouton partager", "livrer"))
        self.assertEqual((b["etape"], b["issue"]), ("livraison", "en_cours"))
        self.assertEqual(set(b["version"]), {"hash", "commit", "sujet"})  # injectée au rendu du script
        debut = b["debut"]
        self.sh("fin")  # relecture : PR en brouillon ; le début du run est gardé d'une écriture à l'autre
        b = json.loads(path.read_text())
        self.assertEqual((b["issue"], b["debut"]), ("pr_brouillon", debut))
        e = self.dossier("etat.json")  # un id de run tordu reste dans le dossier de l'historique
        e["run"] = "run1/../../x"
        Path(self.wt, ".kronn", "chaine", "etat.json").write_text(json.dumps(e))
        self.assertEqual(self.sh("bilan")[0], 0)
        self.assertTrue(path.with_name("run1_.._.._x.json").exists())
        self.assertEqual(self.sh("mode", "plan")[0], 4)  # plan seulement : le run s'arrête au commentaire Jira
        self.assertEqual(json.loads(path.with_name("run1_.._.._x.json").read_text())["issue"], "plan_seul")

    def test_controls_dispatch_and_orchestrator_rounds(self):
        self.prepare()
        Path(self.wt, "app", "A.php").write_text("<?php // x\n")
        self.sh("plan", "", "", stdin=json.dumps({"lots": [], "postes": ["regles"]}))
        q = json.loads(self.sh("quoi")[1])["postes"]
        self.assertNotIn("revue", q)  # plus de revue croisée
        self.assertTrue(q["securite"]["actif"])  # bloquant : jamais écarté par le plan
        self.assertFalse(q["perf"]["actif"])  # écarté par le plan (il tourne sinon sur tout diff : cache HTTP)
        self.sh("missions")
        self.assertEqual(self.dossier("perf.json")["statut"], "non_concerne")
        self.sh("rapport", "securite", stdin=json.dumps({"resume": "s", "constats": [{"gravite": "bloquant", "probleme": "XSS"}]}) + SEP + "null")
        self.sh("rapport", "perf", stdin=json.dumps({"resume": "s", "constats": [{"gravite": "bloquant", "probleme": "lent"}]}) + SEP + "null")
        b = json.loads(self.sh("bilan_controles")[1])
        self.assertEqual([x["poste"] for x in b["bloquants"]], ["securite"])  # perf : un avis, pas un poste bloquant
        self.assertNotIn("revue", b["postes"])
        back = json.dumps({"decision": "retour_code", "consignes": "XSS", "resume": "r"})
        self.assertEqual([self.sh("aiguillage", stdin=back)[0] for _ in range(3)], [4, 4, 0])  # 3e tour : un humain
        self.assertEqual(self.sh("aiguillage", stdin=json.dumps({"decision": "livrer"}))[0], 3)


if __name__ == "__main__":
    unittest.main()


class LanceurTest(unittest.TestCase):
    """Le lanceur (méthode A) : un dépôt par composant Jira, une chaîne par dépôt, un passage par ticket et par dépôt,
    reprise auto après un échec ; un composant sans projet Kronn est signalé."""

    def setUp(self):
        sys.path.insert(0, os.path.join(ROOT, "workflows"))
        import chaine_pr as chaine
        self.c = chaine
        self.old = (chaine.get, chaine.send, chaine.project_for, dict(chaine.CFG))
        chaine.CFG.clear()
        chaine.CFG.update(cfg(impl={"components": {"API": "dm/api"}, "repos": {"dm/site": {}}}))
        self.sent, self.runs = [], []
        chaine.send = lambda m, p, body=None, timeout=30: self.sent.append(body) or {"run_id": f"run{len(self.sent)}"}
        chaine.project_for = lambda r: {"dm/site": "p1", "dm/api": "p2"}.get(r)

        def get(path):
            if path.endswith("runs?limit=50"):
                return [{k: v for k, v in r.items() if k != "prep"} for r in self.runs]
            r = next(x for x in self.runs if path.endswith(x["id"]))
            return {"step_results": ([{"step_name": "prepare", "output": r["prep"]}] if r["prep"] else []) + r.get("steps", [])}
        chaine.get = get

    def tearDown(self):
        self.c.get, self.c.send, self.c.project_for = self.old[:3]
        self.c.CFG.clear()
        self.c.CFG.update(self.old[3])

    def lance(self, comps, depot="", reprise="auto"):
        import io
        from contextlib import redirect_stdout
        t = {"key": "AB-12", "fields": {"components": [{"name": c} for c in comps]}}
        sys.stdin, buf, code = io.StringIO(json.dumps(t)), io.StringIO(), 0
        try:
            with redirect_stdout(buf):
                self.c.cmd_lance("AB-12", "complet", depot, reprise)
        except SystemExit as e:
            code = e.code
        finally:
            sys.stdin = sys.__stdin__
        return code, buf.getvalue()

    def test_repos_from_components(self):
        t = lambda *cs: {"fields": {"components": [{"name": c} for c in cs]}}  # noqa: E731
        self.assertEqual(self.c.repos_for(t("site", "API", "site"), ""), ["dm/site", "dm/api"])  # réglé, mappé, sans doublon
        self.assertEqual(self.c.repos_for(t("app"), ""), ["dm/app"])  # owner du dépôt principal
        self.assertEqual(self.c.repos_for(t("site", "API"), "dm/x"), ["dm/x"])  # le champ dépôt force un seul bureau
        self.assertEqual(self.c.repos_for(t("site", "API"), "API"), ["dm/api"])

    def test_one_chain_per_repo_with_its_sisters(self):
        code, outp = self.lance(["site", "API", "app"])
        self.assertEqual(code, 0, outp)
        self.assertEqual([(b["project_id"], b["variables"]["depot"], b["variables"]["soeurs"]) for b in self.sent],
                         [("p1", "dm/site", "dm/api,dm/app"), ("p2", "dm/api", "dm/site,dm/app")])
        self.assertEqual(self.sent[1]["variables"]["partie"], "h3. Partie dm/api (2 sur 2)\n\n")
        self.assertIn("dm/app : aucun projet Kronn", outp)  # signalé, pas ignoré en silence
        self.sent.clear()
        self.lance(["site"])
        self.assertEqual((self.sent[0]["variables"]["soeurs"], self.sent[0]["variables"]["partie"]), ("", ""))

    def test_missing_project_is_found_or_cloned_then_added(self):
        """Un dépôt sans projet Kronn : sa copie locale dans le dossier des clones est ajoutée à Kronn ; sans copie, clonée
        seulement avec impl.auto_projet."""
        clones = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q", os.path.join(clones, "app")], check=True)
        subprocess.run(["git", "-C", os.path.join(clones, "app"), "remote", "add", "origin", "git@github.com:dm/app.git"], check=True)
        self.c.CFG["impl"]["clones"] = clones
        added = []
        self.c.send = lambda m, p, body=None, timeout=30: (added.append(body) or {"data": {"id": "p3"}}) if p == "/projects/add-folder" \
            else self.sent.append(body) or {"run_id": "r"}
        code, outp = self.lance(["site", "app", "outil"])
        self.assertEqual(added, [{"path": os.path.join(clones, "app")}])
        self.assertEqual([b["project_id"] for b in self.sent], ["p1", "p3"])
        self.assertIn("copie locale trouvée", outp)
        self.assertIn("dm/outil : aucun projet Kronn", outp)  # pas de copie, pas d'auto_projet : signalé, pas cloné
        self.assertIn("impl.auto_projet", outp)
        import shutil
        shutil.rmtree(clones, ignore_errors=True)

    def test_guard_is_per_ticket_and_repo_and_resumes_after_a_failure(self):
        self.runs = [{"id": "a", "status": "Running", "started_at": "2", "prep": "AB-12 sur dm/site : branche kronn/AB-12"},
                     {"id": "b", "status": "Failed", "started_at": "1", "prep": "AB-12 sur dm/api : branche kronn/AB-12"}]
        code, outp = self.lance(["site", "API"])
        self.assertIn("dm/site : déjà sur la chaîne", outp)
        self.assertEqual([(b["variables"]["depot"], b["variables"]["reprise"]) for b in self.sent], [("dm/api", "oui")])
        self.sent.clear()
        self.runs[1]["steps"] = [{"step_name": "gate_plan", "status": "Failed"}]  # rejeté à ta gate : pas de reprise
        self.lance(["API"])
        self.assertEqual(self.sent[0]["variables"]["reprise"], "non")
        del self.runs[1]["steps"]
        self.sent.clear()
        self.lance(["API"], reprise="non")
        self.assertEqual(self.sent[0]["variables"]["reprise"], "non")
        self.runs[0]["prep"] = ""  # un run pas encore préparé : on ne sait pas quel ticket il porte
        self.sent.clear()
        self.assertNotEqual(self.lance(["API"])[0], 0)
        self.assertEqual(self.sent, [])


class AtelierSnapshotTest(unittest.TestCase):
    """workflows/atelier_snapshot.py : un bureau par run actif de la chaîne, états des postes lus dans les étapes du parent,
    des contrôles (statut du rapport) et du poste PR ; la file = les runs en attente."""

    def setUp(self):  # la cause des runs finis est gardée dans un fichier : jamais celui de ~/.cache pendant les tests
        sys.path.insert(0, os.path.join(ROOT, "workflows"))
        import atelier_snapshot as a
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(setattr, a, "CAUSES", a.CAUSES)
        a.CAUSES = os.path.join(self.tmp, "causes.json")

    def snap(self, api, models, now="2026-10-30T12:00:00+00:00", ui=None):
        import atelier_snapshot as a
        old = (a.get, dict(a.CFG))
        a.get = api if callable(api) else (lambda p: api.get(p))
        a.CFG.update(models=models, **({"kronn": {"ui": ui}} if ui else {}))
        try:
            return a.snapshot(now)
        finally:
            a.get = old[0]
            a.CFG.clear()
            a.CFG.update(old[1])

    def test_cause_in_one_line_and_its_type(self):
        """La cause d'une panne : une ligne, classée ; le garde-fou docs dit si l'agent avait fini (status OK)."""
        import atelier_snapshot as a
        env = lambda d, st="ERROR": "---STEP_OUTPUT---\n" + json.dumps({"data": d, "status": st}) + "\n---END_STEP_OUTPUT---"  # noqa: E731
        docs = ("Document audit failed. Files and index were preserved; inspect these changes before committing or publishing.\n"
                "docs/a.md: write rejected: content overlaps with substring from sensitive file \"application/.env\"\n"
                "docs/b.md: write rejected: content has a 32+ char high-entropy run (possible credential; content withheld)\n\n"
                "Agent result:\nLot 6 fait.\n---STEP_OUTPUT---\n{\"data\": {}, \"status\": \"OK\"}\n---END_STEP_OUTPUT---")
        c = a.cause({"step_name": "code", "status": "Failed", "step_kind": "Agent", "output": docs})
        self.assertEqual(c, {"cause": "garde-fou docs de Kronn : docs/a.md refusé (ressemble à un extrait d'un fichier sensible), et 1 autre(s)",
                             "cause_type": "garde_fou_docs", "docs_ok": True})
        self.assertFalse(a.cause({"step_name": "code", "status": "Failed", "output": docs.replace('"OK"', '"BLOCKED"')})["docs_ok"])
        self.assertEqual(a.cause({"step_name": "__guard_timeout__", "status": "StoppedByGuard"},
                                 hint="Stopped by Timeout guard: 16615s elapsed (limit 7200s)"),
                         {"cause": "délai dépassé, arrêté par Kronn (4 h 36 pour 2 h 00 permises)", "cause_type": "delai"})
        self.assertEqual(a.cause({"step_name": "verif", "status": "Failed", "step_kind": "Exec",
                                  "output": "exit 2\n\n" + env({"exit_code": 2, "stderr": "Traceback\n  x\nKeyError: 'base'\n", "stdout": ""})}),
                         {"cause": "script en erreur (exit 2) : KeyError: 'base'", "cause_type": "script"})
        self.assertEqual(a.cause({"step_name": "code", "status": "Failed", "step_kind": "Agent", "output": "API Error: 529 Overloaded"})["cause_type"], "agent")
        self.assertEqual(a.cause({"step_name": "ticket", "status": "Failed", "step_kind": "ApiCall", "output": "HTTP 404 issue absente"}),
                         {"cause": "appel d'API en échec : HTTP 404 issue absente", "cause_type": "agent"})
        self.assertEqual(a.cause({"step_name": "plan", "status": "Failed", "step_kind": "Agent", "output": "Le plan n'a pas de lot."}),
                         {"cause": "Le plan n'a pas de lot.", "cause_type": "autre"})
        self.assertEqual(a.cause(None, {"status": "Cancelled"})["cause"], "run annulé")

    def test_panne_goes_down_to_the_deepest_failed_run_and_links_to_it(self):
        """La panne d'un run de la chaîne : la cause vient de l'étape en échec du sous-run (child_workflow_id de la sortie
        SubWorkflow), le lien ouvre ce run-là dans Kronn ; la cause d'un run fini est gardée (plus relue)."""
        import atelier_snapshot as a
        prep = {"step_name": "prepare", "status": "Success", "output": "AB-1 sur dm/site : branche kronn/AB-1"}
        sub = ("---STEP_OUTPUT---\n" + json.dumps({"data": {"child_run_id": "k1", "child_workflow_id": "code", "child_status": "StoppedByGuard",
               "last_output": "Stopped by Timeout guard: 9000s elapsed (limit 7200s)", "last_step": "__guard_timeout__"}}) + "\n---END_STEP_OUTPUT---")
        f1 = {"id": "f1", "workflow_id": "c", "status": "Failed", "started_at": "2026-10-30T09:00:00Z", "step_results": [
            prep, {"step_name": "code", "status": "Failed", "output": sub, "started_at": "2026-10-30T09:10:00Z"}]}
        k1 = {"id": "k1", "status": "StoppedByGuard", "step_results": [
            {"step_name": "entree", "status": "Failed", "condition_result": "Goto:plan"}, {"step_name": "code", "status": "Success"},
            {"step_name": "__guard_timeout__", "status": "StoppedByGuard"}]}
        reads = []
        api = {"/workflows/c/runs?limit=40": [{k: v for k, v in f1.items() if k != "step_results"}], "/workflows/c/runs/f1": f1,
               "/workflows/code/runs/k1": k1, "/workflows/code/runs?limit=60": []}
        get = lambda p: (reads.append(p), api.get(p))[1]  # noqa: E731
        snap = self.snap(get, {"impl_chain": "c", "impl_code": "code"}, ui="http://k:5173/")
        p = snap["pannes"][0]
        self.assertEqual((p["poste"], p["cause_type"], p["cause"], p["url"]),
                         ("code", "delai", "délai dépassé, arrêté par Kronn (2 h 30 pour 2 h 00 permises)", "http://k:5173/workflows/code/runs/k1"))
        self.assertEqual([(e["k"], e.get("cause_type")) for e in snap["events"] if e["k"] == "panne"], [("panne", "delai")])
        self.assertIn("/workflows/code/runs/k1", reads)
        reads.clear()
        self.snap(get, {"impl_chain": "c", "impl_code": "code"}, ui="http://k:5173/")
        self.assertNotIn("/workflows/code/runs/k1", reads)  # cause gardée : le sous-run n'est plus relu

    def test_branched_workflow_fills_the_floor(self):
        """Lot 6 des habillages : sans la chaîne du Bureau, l'étage lit ton workflow branché sur « Implémenter »
        (launch.impl, branchements.impl.postes) : chaque étape nommée pose son état sur son poste, une gate attend, une
        étape en échec est une panne, un run réussi sort."""
        import atelier_snapshot as a
        run = {"id": "r1", "workflow_id": "w", "status": "WaitingApproval", "started_at": "2026-10-30T10:00:00Z",
               "variables": {"ticket_key": "DM-42"}, "step_results": [
                   {"step_name": "analyse", "status": "Success", "started_at": "2026-10-30T10:00:00Z", "duration_ms": 60000},
                   {"step_name": "valider", "status": "WaitingApproval", "started_at": "2026-10-30T10:01:00Z"}]}
        bad = {"id": "r0", "workflow_id": "w", "status": "Failed", "started_at": "2026-10-30T09:00:00Z", "variables": {"ticket_key": "DM-41"},
               "step_results": [{"step_name": "analyse", "status": "Success", "started_at": "2026-10-30T09:00:00Z"},
                                {"step_name": "develop", "status": "Failed", "output": "Le build casse.", "started_at": "2026-10-30T09:05:00Z"}]}
        ok = {"id": "r9", "workflow_id": "w", "status": "Success", "started_at": "2026-10-30T08:00:00Z", "variables": {"ticket_key": "DM-40"},
              "step_results": [{"step_name": "push_pr", "status": "Success", "started_at": "2026-10-30T08:30:00Z", "duration_ms": 1000}]}
        api = {"/workflows/w/runs?limit=40": [{k: v for k, v in r.items() if k != "step_results"} for r in (run, bad, ok)],
               "/workflows/w/runs/r1": run, "/workflows/w/runs/r0": bad, "/workflows/w/runs/r9": ok}
        old = dict(a.CFG)
        a.CFG.update(launch={"impl": {"wf": "w", "vars": {"ticket": "ticket_key"}}},
                     branchements={"impl": {"wf": "deliver-ticket", "vars": {"ticket": "ticket_key"},
                                            "postes": {"analyse": "plan", "valider": "gate", "develop": "code", "push_pr": "pr"}}})
        try:
            snap = self.snap(api, {})
        finally:
            a.CFG.clear()
            a.CFG.update(old)
        self.assertTrue(snap["branche"])
        rm = snap["rooms"][0]
        self.assertEqual((rm["ticket"], rm["states"], rm["poste"], rm["gate"]), ("DM-42", {"cadrage": "ok", "gate": "wait"}, "gate", "valider"))
        p = snap["pannes"][0]
        self.assertEqual((p["ticket"], p["poste"], p["cause"]), ("DM-41", "code", "Le build casse."))
        self.assertEqual(snap["livres"], 1)
        self.assertEqual([e["k"] for e in snap["events"] if e["ticket"] == "DM-42"], ["arrive", "poste", "poste", "gate"])

    def test_rattrape_keeps_the_code_failure_as_the_cause(self):
        """Le Code en échec saute à rattrape : si elle refuse, la panne est celle du Code ; si elle rattrape (garde-fou
        docs de Kronn, travail fini), le Code est fait."""
        import atelier_snapshot as a
        code = {"step_name": "code", "status": "Failed", "condition_result": "Goto:rattrape", "output": "x"}
        refus = {"step_name": "rattrape", "status": "Failed", "output": "exit 1"}
        self.assertIs(a.failed_step({"step_results": [code, refus]}), code)
        ok = {"step_name": "rattrape", "status": "Failed", "condition_result": "Goto:controles"}
        orch = {"step_name": "orchestrateur", "status": "Failed", "output": "API Error"}
        self.assertIs(a.failed_step({"step_results": [code, ok, {"step_name": "controles", "status": "Success"}, orch]}), orch)

    def test_runs_of_the_day_counted_by_ticket(self):
        """Tableau « Runs du jour » : depuis minuit (fuseau du bureau), par ticket et dépôt, les reprises à part ; une gate
        refusée n'est pas une panne ; le ticket d'un run est lu une fois (gardé avec les causes)."""
        import atelier_snapshot as a
        prep = lambda t: {"step_name": "prepare", "status": "Success", "output": f"{t} sur dm/site : x"}  # noqa: E731
        R = lambda i, t, st, at, steps=(), tok=1000: {"id": i, "workflow_id": "c", "status": st, "started_at": at, "tokens_used": tok,  # noqa: E731
                                                     "step_results": [prep(t), *steps]}
        runs = [R("a1", "AB-1", "Failed", "2026-10-30T01:00:00Z", [{"step_name": "code", "status": "Failed"}]),
                R("a2", "AB-1", "Running", "2026-10-30T06:00:00Z"),
                R("b1", "AB-2", "Success", "2026-10-30T02:00:00Z", [{"step_name": "livraison", "status": "Success"}]),
                R("c1", "AB-3", "Failed", "2026-10-30T03:00:00Z", [{"step_name": "gate_plan", "status": "Failed"}]),
                R("v", "AB-9", "Success", "2026-10-29T20:00:00Z", [{"step_name": "livraison", "status": "Success"}])]  # avant minuit (Paris)
        api = {"/workflows/c/runs?limit=40": runs, "/workflows/c/runs?limit=50&offset=0": runs, **{f"/workflows/c/runs/{r['id']}": r for r in runs}}
        snap = self.snap(api, {"impl_chain": "c"})
        self.assertEqual(snap["jour"], {"tickets": 3, "cours": 1, "sortis": 1, "pannes": 1, "reprises": 1, "tok": 4000})

    def test_room_says_which_step_runs_and_what_its_agent_does(self):
        """Un bureau sans poste en cours (l'orchestrateur écrit le plan) dit l'étape qui tourne ; act = last_activity de
        l'agent au travail, cherché dans le sous-run quand l'étape est un sous-workflow (le Code)."""
        prep = {"step_name": "prepare", "status": "Success", "output": "AB-7 sur dm/site : branche kronn/AB-7"}
        act = {"category": "Execute", "at": "2026-10-30T11:59:40Z", "calls": 18}
        plan = {"id": "p1", "workflow_id": "c", "status": "Running", "started_at": "2026-10-30T11:50:00Z", "step_results": [
            prep, {"step_name": "cadrage", "status": "Success"},
            {"step_name": "orchestrateur_plan", "status": "Running", "step_kind": "Agent", "last_activity": act}]}
        code = {"id": "p2", "workflow_id": "c", "status": "Running", "started_at": "2026-10-30T11:00:00Z", "step_results": [
            prep, {"step_name": "cadrage", "status": "Success"}, {"step_name": "gate_plan", "status": "Success"},
            {"step_name": "code", "status": "Running", "step_kind": "SubWorkflow"}]}
        kid = {"id": "k2", "status": "Running", "parent_run_id": "p2", "step_results": [
            {"step_name": "affecter", "status": "Success"},
            {"step_name": "code", "status": "Running", "last_activity": {"category": "Read", "at": "2026-10-30T11:58:00Z", "calls": 142}}]}
        api = {"/workflows/c/runs?limit=40": [{k: v for k, v in r.items() if k != "step_results"} for r in (plan, code)],
               "/workflows/c/runs/p1": plan, "/workflows/c/runs/p2": code,
               "/workflows/code/runs?limit=60": [{"id": "k2", "parent_run_id": "p2"}], "/workflows/code/runs/k2": kid}
        rooms = {r["run"]: r for r in self.snap(api, {"impl_chain": "c", "impl_code": "code"})["rooms"]}
        self.assertEqual((rooms["p1"]["poste"], rooms["p1"]["etape"], rooms["p1"]["act"]),
                         (None, "orchestrateur_plan", {"cat": "Execute", "n": 18, "at": "2026-10-30T11:59:40Z"}))
        self.assertEqual((rooms["p2"]["poste"], rooms["p2"]["etape"], rooms["p2"]["act"]["n"]), ("code", "code", 142))

    def test_review_bubble_goes_down_to_the_review_post_at_work(self):
        """Poste 👀 Revue PR (F2) : l'étape « revue » d'impl_revue_pr lance la revue du Bureau (review_child), pas
        impl_revue_pr : act descend chaîne, PR, impl_revue_pr, review_child jusqu'au poste de revue qui travaille."""
        prep = {"step_name": "prepare", "status": "Success", "output": "AB-8 sur dm/site : branche kronn/AB-8"}
        sub = lambda n: {"step_name": n, "status": "Running", "step_kind": "SubWorkflow"}  # noqa: E731
        chain = {"id": "p3", "workflow_id": "c", "status": "Running", "started_at": "2026-10-30T11:00:00Z",
                 "step_results": [prep, {"step_name": "code", "status": "Success"}, sub("livraison")]}
        runs = {"liv": ("l3", "p3", [{"step_name": "pr", "status": "Success"}, sub("revue")]),
                "rpr": ("v3", "l3", [{"step_name": "entree", "status": "Success"}, sub("revue")]),
                "rch": ("c3", "v3", [{"step_name": "write_ctx", "status": "Success"}, sub("lecture")]),
                "rle": ("e3", "c3", [{"step_name": "lit", "status": "Running", "step_kind": "Agent",
                                       "last_activity": {"category": "Read", "at": "2026-10-30T11:59:00Z", "calls": 23}}]),
                "ctx": ("x3", "c3", [{"step_name": "lit", "status": "Success"}])}
        api = {"/workflows/c/runs?limit=40": [{k: v for k, v in chain.items() if k != "step_results"}], "/workflows/c/runs/p3": chain}
        for wf, (rid, parent, steps) in runs.items():
            api[f"/workflows/{wf}/runs?limit=60"] = [{"id": rid, "parent_run_id": parent}]
            api[f"/workflows/{wf}/runs/{rid}"] = {"id": rid, "status": "Running", "parent_run_id": parent, "step_results": steps}
        models = {"impl_chain": "c", "impl_livraison": "liv", "impl_revue_pr": "rpr", "review_child": "rch",
                  "review_lecture": "rle", "review_contexte": "ctx"}
        r = self.snap(api, models)["rooms"][0]
        self.assertEqual((r["poste"], r["act"]), ("revue_pr", {"cat": "Read", "n": 23, "at": "2026-10-30T11:59:00Z"}))

    def test_resumed_run_shows_earlier_postes_and_why(self):
        """Run repris (prepare saute aux contrôles) : Plan, gate et Code « rep » (pas « attend son tour »), après quelle panne ;
        le saut de prepare n'est pas une panne dans le fil."""
        import atelier_snapshot as a
        doc = ("Document audit failed. Files and index were preserved.\ndocs/x.md: write rejected: content has a 32+ char high-entropy run\n"
               "Agent result:\n{\"status\": \"OK\"}")
        prep = lambda t: {"step_name": "prepare", "status": "Success", "output": f"AB-9 sur dm/site : {t}"}  # noqa: E731
        old = {"id": "o1", "workflow_id": "c", "status": "Failed", "started_at": "2026-10-30T08:00:00Z", "step_results": [
            prep("branche kronn/AB-9"), {"step_name": "code", "status": "Failed", "step_kind": "Agent", "output": doc,
                                           "started_at": "2026-10-30T08:10:00Z"}]}
        new = {"id": "n1", "workflow_id": "c", "status": "Running", "started_at": "2026-10-30T09:00:00Z", "step_results": [
            {**prep("reprise aux contrôles"), "status": "Failed", "condition_result": "Goto:controles", "started_at": "2026-10-30T09:00:00Z"},
            {"step_name": "controles", "status": "Running"}]}
        api = {"/workflows/c/runs?limit=40": [{k: v for k, v in r.items() if k != "step_results"} for r in (old, new)],
               "/workflows/c/runs/o1": old, "/workflows/c/runs/n1": new, "/workflows/k/runs?limit=60": []}
        snap = self.snap(api, {"impl_chain": "c", "impl_controles": "k"})
        r = snap["rooms"][0]
        self.assertEqual({k: r["states"].get(k) for k in ("cadrage", "gate", "code")}, {"cadrage": "rep", "gate": "rep", "code": "rep"})
        self.assertEqual((r["reprise"]["poste"], r["reprise"]["de"], r["reprise"]["panne"], r["reprise"]["cause_type"]),
                         ("controles", "o1", "code", "garde_fou_docs"))
        self.assertEqual(snap["pannes"], [])  # repris : plus en panne
        self.assertEqual([e["run"] for e in snap["events"] if e["k"] == "panne"], ["o1"])

    def test_rooms_and_queue_from_the_chain_runs(self):
        sys.path.insert(0, os.path.join(ROOT, "workflows"))
        import atelier_snapshot as a
        env = lambda d: "x\n---STEP_OUTPUT---\n" + json.dumps({"data": d}) + "\n---END_STEP_OUTPUT---"  # noqa: E731
        parent = {"id": "r1", "workflow_id": "c", "status": "Running", "tokens_used": 5000, "started_at": "2026-10-01T09:00:00Z", "step_results": [
            {"step_name": "ticket", "status": "Success", "output": env({"fields": {"summary": "Bouton partager"}})},
            {"step_name": "prepare", "status": "Success", "output": "AB-12 sur dm/site : branche kronn/AB-12"},
            {"step_name": "cadrage", "status": "Success"}, {"step_name": "gate_plan", "status": "Success"},
            {"step_name": "code", "status": "Success"}, {"step_name": "controles", "status": "Success"},
            {"step_name": "aiguillage", "status": "Success", "output": "Tour 2 sur 3 : retour au poste Code"},
            {"step_name": "code", "status": "Running"}]}
        # règles, sécurité, perf : verdicts dans la sortie de range (sous-agents en parallèle)
        rng = '{"postes": {"regles": "ok", "securite": "a_corriger", "perf": "non_concerne"}}'
        ctrl = {"id": "k", "parent_run_id": "r1", "step_results": [
            {"step_name": "missions", "status": "Success", "output": "x\n\n## Postes à lancer\n\nregles, securite\n\n## Ticket"},
            {"step_name": "parallele", "status": "Success"},
            {"step_name": "range", "status": "Success", "output": "---STEP_OUTPUT---\n" + json.dumps({"data": {"stdout": rng}})}]}
        api = {"/workflows/c/runs?limit=40": [{"id": "r1", "status": "Running"}, {"id": "r2", "status": "Pending", "started_at": "t"},
                                               {"id": "r3", "status": "Success"}],
               "/workflows/c/runs/r1": parent, "/workflows/k/runs?limit=60": [ctrl], "/workflows/k/runs/k": ctrl,
               "/workflows/code/runs?limit=60": []}
        old = (a.get, dict(a.CFG))
        a.get = lambda p: api.get(p)
        a.CFG.update(models={"impl_chain": "c", "impl_controles": "k", "impl_code": "code"}, impl={"max_tours": 3})
        try:
            snap = a.snapshot("now")
        finally:
            a.get = old[0]
            a.CFG.clear()
            a.CFG.update(old[1])
        self.assertEqual(snap["queue"], [{"run": "r2", "since": "t"}])
        r = snap["rooms"][0]
        self.assertEqual((r["ticket"], r["repo"], r["title"], r["tour"], r["poste"]), ("AB-12", "dm/site", "Bouton partager", "2/3", "code"))
        self.assertEqual({k: r["states"][k] for k in ("gate", "regles", "securite", "perf", "code")},
                         {"gate": "ok", "regles": "ok", "securite": "bloq", "perf": "skip", "code": "run"})
        self.assertTrue(r["back"])
        self.assertEqual(r["note"], "🔒 bloquant → retour au code")

    def test_failed_runs_wait_to_be_resumed(self):
        """Pannes : un run en échec des dernières 24 h, une par ticket et dépôt, tant qu'aucun run plus récent ne l'a repris."""
        sys.path.insert(0, os.path.join(ROOT, "workflows"))
        import atelier_snapshot as a
        prep = lambda t, r: {"step_name": "prepare", "status": "Success", "output": f"{t} sur {r} : branche kronn/{t}"}  # noqa: E731
        runs = {"f1": {"id": "f1", "workflow_id": "c", "status": "Failed", "started_at": "2026-10-30T09:00:00Z", "step_results": [
                    prep("AB-1", "dm/site"), {"step_name": "cadrage", "status": "Success"}, {"step_name": "controles", "status": "Failed"}]},
                "f2": {"id": "f2", "status": "Failed", "started_at": "2026-10-30T08:00:00Z", "step_results": [
                    prep("AB-2", "dm/api"), {"step_name": "orchestrateur_plan", "status": "Failed"}]},
                "f3": {"id": "f3", "status": "Failed", "started_at": "2026-10-30T07:00:00Z", "step_results": [prep("AB-3", "dm/api")]},
                "s3": {"id": "s3", "status": "Success", "started_at": "2026-10-30T07:30:00Z", "step_results": [prep("AB-3", "dm/api")]},
                "rej": {"id": "rej", "status": "Failed", "started_at": "2026-10-30T06:00:00Z", "step_results": [
                    prep("AB-5", "dm/api"), {"step_name": "gate_plan", "status": "Failed"}]},
                "old": {"id": "old", "status": "Failed", "started_at": "2026-10-28T07:00:00Z", "step_results": [prep("AB-4", "dm/api")]}}
        ctrl = {"id": "k", "parent_run_id": "f1", "step_results": [{"step_name": "securite", "status": "Failed"}]}
        api = {"/workflows/c/runs?limit=40": [{k: v for k, v in r.items() if k != "step_results"} for r in runs.values()],
               "/workflows/k/runs?limit=60": [ctrl], "/workflows/k/runs/k": ctrl, **{f"/workflows/c/runs/{k}": v for k, v in runs.items()}}
        old = (a.get, dict(a.CFG))
        a.get = lambda p: api.get(p)
        a.CFG.update(models={"impl_chain": "c", "impl_controles": "k"})
        try:
            snap = a.snapshot("2026-10-30T12:00:00+00:00")
        finally:
            a.get = old[0]
            a.CFG.clear()
            a.CFG.update(old[1])
        self.assertEqual([(p["ticket"], p["repo"], p["poste"]) for p in snap["pannes"]],
                         [("AB-1", "dm/site", "securite"), ("AB-2", "dm/api", "orchestrateur_plan")])  # AB-3 repris, AB-5 rejeté à ta gate, AB-4 trop vieux

    def test_events_for_the_ground_floor_feed(self):
        """Fil du RDC et rejeu du 1er : arrivée, postes, gate, retour au Code, panne et PR ouverte, datés par les étapes ; une gate refusée n'est pas
        une panne ; livres = PR ouvertes depuis minuit (fuseau du bureau), un run de plus de 24 h ne compte pas."""
        sys.path.insert(0, os.path.join(ROOT, "workflows"))
        import atelier_snapshot as a
        prep = {"step_name": "prepare", "status": "Success", "output": "AB-7 sur dm/site : branche kronn/AB-7"}
        st = lambda n, s, at, ms=0: {"step_name": n, "status": s, "started_at": at, "duration_ms": ms}  # noqa: E731
        runs = {"d1": {"id": "d1", "status": "Success", "started_at": "2026-10-30T07:00:00Z", "step_results": [
                    st("ticket", "Success", "2026-10-30T07:00:00Z"), prep, st("gate_plan", "Success", "2026-10-30T07:20:00Z", 60000),
                    st("code", "Success", "2026-10-30T07:30:00Z"), st("controles", "Failed", "2026-10-30T07:50:00Z", 120000),
                    st("code", "Success", "2026-10-30T08:10:00Z"), st("livraison", "Success", "2026-10-30T08:30:00Z", 300000)]},
                "rej": {"id": "rej", "status": "Failed", "started_at": "2026-10-30T09:00:00Z", "step_results": [
                    st("ticket", "Success", "2026-10-30T09:00:00Z"), {**prep, "output": "AB-8 sur dm/api : x"},
                    st("gate_plan", "Failed", "2026-10-30T09:10:00Z")]},
                "vieux": {"id": "vieux", "status": "Success", "started_at": "2026-10-28T07:00:00Z", "step_results": [
                    prep, st("livraison", "Success", "2026-10-28T08:00:00Z")]}}
        api = {"/workflows/c/runs?limit=40": [{k: v for k, v in r.items() if k != "step_results"} for r in runs.values()],
               **{f"/workflows/c/runs/{k}": v for k, v in runs.items()}}
        old = (a.get, dict(a.CFG))
        a.get = lambda p: api.get(p)
        a.CFG.update(models={"impl_chain": "c"})
        try:
            snap = a.snapshot("2026-10-30T12:00:00+00:00")
        finally:
            a.get = old[0]
            a.CFG.clear()
            a.CFG.update(old[1])
        # rejeu du 1er étage : le carton à chaque poste commencé (code, contrôles, code, PR)
        self.assertEqual([(e["poste"], e["t"]) for e in snap["events"] if e["k"] == "poste"], [
            ("code", "2026-10-30T07:30:00+00:00"), ("regles", "2026-10-30T07:50:00+00:00"), ("code", "2026-10-30T08:10:00+00:00"),
            ("pr", "2026-10-30T08:30:00+00:00")])
        snap["events"] = [e for e in snap["events"] if e["k"] != "poste"]
        self.assertEqual([(e["ticket"], e["k"], e["t"]) for e in snap["events"]], [
            ("AB-7", "arrive", "2026-10-30T07:00:00+00:00"), ("AB-7", "gate", "2026-10-30T07:20:00+00:00"),
            ("AB-7", "panne", "2026-10-30T07:52:00+00:00"), ("AB-7", "back", "2026-10-30T08:10:00+00:00"),
            ("AB-7", "sort", "2026-10-30T08:35:00+00:00"), ("AB-8", "arrive", "2026-10-30T09:00:00+00:00"),
            ("AB-8", "gate", "2026-10-30T09:10:00+00:00")])
        self.assertEqual(snap["events"][1]["gate"], "gate_plan")
        self.assertEqual(snap["events"][2]["poste"], "controles")
        self.assertEqual(snap["livres"], 1)
