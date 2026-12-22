"""Workflow prêt à partager (python3 -m unittest tests/test_partage.py) : la config de chaque script réduite, rien de
personnel dans le fichier, et un fichier refusé dès qu'un contrôle trouve une fuite."""
import copy, json, os, sys, unittest
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import partage  # noqa: E402

# config d'une installation fictive, telle qu'un script rendu la porte (équipe de la démo)
CFG = {
    "owner": "p_michael", "team": "~/Bureaux/dunder-mifflin", "root": "/srv/depots/le-bureau", "protect": True,
    "github": {"repo": "dunder-mifflin/site", "login": "mscott-dm", "config_id": "11111111-2222-3333-4444-555555555555",
               "staging_workflow": "staging.yaml", "prod_workflow": "prod.yaml", "mep": {"ci_label": "ci-test", "logo": "logos/site.png"},
               "urls": {"prd": "https://exemple.test/"},
               "deploys": [{"repo": "dunder-mifflin/api", "label": "api", "prod_workflow": "prod.yaml", "mep": {"prod_inputs": {"tag": "{tag}"}},
                            "checks": "make test"},
                           {"repo": "mscott-dm/threat-level-midnight", "prod_workflow": "prod.yaml", "mep": {}}]},
    "jira": {"config_id": "99999999-8888-7777-6666-555555555555", "site": "https://exemple.atlassian.test", "project": "DM",
             "points_fields": ["customfield_1"], "ai_feedback": {"label": "feedback_ia"}, "create": {"labels": ["cadré"]}},
    "mep": {"done_transition": "3", "teams": {"team": "t-1", "channel": "19:abc@thread.tacv2"}, "project_id": "p-1"},
    "rhythm": {"timezone": "Europe/Paris", "daily": "09:40"},
    "kronn": {"api": "http://127.0.0.1:3140/api", "ui": "http://localhost:5173/", "project_id": "p-1"},
    "planning_names": {"p_michael": "Scott, Michael", "p_dwight": "Schrute, Dwight"},
    "gitfut": {"p_michael": 3},
    "mail": {"accounts": [{"id": "perso", "user": "michael.scott@exemple.test", "secret": "keychain:le-bureau-perso", "show": "list"}]},
    "models": {"ai_time": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"},
    "deploy": {"repos": {"dunder-mifflin/site": {"envs": {"stg": {"envchoice": "stg"}}},
                         "mscott-dm/threat-level-midnight": {"workflow": "nonprod.yaml", "envs": {"dev": {}}}}},
    "fastly": {"services": ["www.exemple.test"]},
    "workflows": {"live": "ffffffff-0000-1111-2222-333333333333"},
}


def script(cfg=CFG, corps="print(CFG)"):
    return 'import json\n_CFG = r"""' + json.dumps(cfg, ensure_ascii=False) + '"""\nCFG = json.loads(_CFG)\n' + corps


def export(cfg=CFG, corps="print(CFG)"):
    step = lambda n, **k: {"id": n, "name": n, "step_type": {"type": "Exec"}, "exec_command": "python3", **k}  # noqa: E731
    return {"kind": "kronn.workflow", "version": 4,
            "workflow": {"id": "w-1", "name": "Mise en prod", "project_id": "p-1", "steps": [
                step("resolve", exec_args=["-c", script(cfg, corps), "resolve", "{{project}}"]),
                {"id": "g", "name": "gate", "step_type": {"type": "Gate"}, "description": "On merge ?"}]},
            "referenced_workflows": [{"id": "w-2", "name": "Temps gagné", "project_id": "p-2", "steps": [
                step("discover", exec_args=["-c", script(cfg)])]}]}


def configs(out):
    w = [out["workflow"]] + out["referenced_workflows"]
    return [json.loads(partage.BLOB.search(a).group(2)) for x in w for s in x["steps"] for a in s.get("exec_args") or [] if partage.BLOB.search(a)]


class PartageTest(unittest.TestCase):
    def test_config_reduite_a_ce_que_les_scripts_lisent(self):
        out, origines = partage.partage(export())
        self.assertEqual(len(origines), 2)
        for c in configs(out):
            self.assertEqual(sorted(c), ["github", "jira", "kronn", "mep", "rhythm"])
            self.assertEqual(c["jira"], {"project": "DM", "points_fields": ["customfield_1"], "ai_feedback": {"label": "feedback_ia"}})
            self.assertEqual(c["mep"], {"done_transition": "3", "teams": {"team": "t-1", "channel": "19:abc@thread.tacv2"}})
            self.assertEqual(c["kronn"], {"api": "http://127.0.0.1:3140/api"})
            self.assertEqual(c["rhythm"], {"timezone": "Europe/Paris"})
            self.assertNotIn("login", c["github"])
            self.assertNotIn("config_id", c["github"])
            self.assertEqual(c["github"]["mep"], CFG["github"]["mep"])

    def test_depots_d_une_autre_organisation_retires(self):
        out, _ = partage.partage(export())
        deploys = configs(out)[0]["github"]["deploys"]
        self.assertEqual([d["repo"] for d in deploys], ["dunder-mifflin/api"])
        self.assertEqual(sorted(deploys[0]), ["label", "mep", "prod_workflow", "repo"])  # « checks » : pas lu, pas partagé

    def test_le_reste_de_l_export_ne_change_pas(self):
        src = export()
        out, _ = partage.partage(copy.deepcopy(src))
        self.assertIsNone(out["workflow"]["project_id"])
        self.assertIsNone(out["referenced_workflows"][0]["project_id"])
        self.assertEqual(out["workflow"]["steps"][1], src["workflow"]["steps"][1])
        args = out["workflow"]["steps"][0]["exec_args"]
        self.assertEqual(args[2:], ["resolve", "{{project}}"])
        self.assertTrue(args[1].endswith("print(CFG)"))
        compile(args[1], "<script>", "exec")

    def test_fichier_partageable(self):
        out, origines = partage.partage(export())
        self.assertEqual(partage.fuites(out, origines), [])  # l'id du canal Teams (« @thread.tacv2 ») n'est pas une adresse

    def test_fuites_refusees(self):
        cas = {"adresse e-mail": 'print("ecris a dwight@exemple.test")', "chemin d'un poste": 'open("/Users/michael/notes")',
               "valeur personnelle": 'print("Schrute, Dwight")'}
        for attendu, corps in cas.items():
            out, origines = partage.partage(export(corps=corps))
            bad = partage.fuites(out, origines)
            self.assertTrue(any(attendu in b for b in bad), (attendu, bad))
        out, origines = partage.partage(export(corps='print("p_dwight")'))  # un identifiant du roster, clé de planning_names
        self.assertTrue(partage.fuites(out, origines))

    def test_valeur_personnelle_jamais_ecrite_en_clair_dans_le_refus(self):
        out, origines = partage.partage(export(corps='print("Schrute, Dwight")'))
        self.assertFalse(any("Schrute" in b for b in partage.fuites(out, origines)))

    def test_cle_hors_de_garde_refusee(self):
        out, origines = partage.partage(export())
        s = out["workflow"]["steps"][0]
        s["exec_args"][1] = script({"github": {"repo": "dunder-mifflin/site", "login": "x"}, "owner": "p_y"})  # un script non réduit
        bad = partage.fuites(out, origines)
        self.assertIn("clé de config hors de GARDE : github.login", bad)
        self.assertIn("clé de config hors de GARDE : owner", bad)

    def test_export_sans_script_refuse(self):
        out, origines = partage.partage({"kind": "kronn.workflow", "workflow": {"steps": []}, "referenced_workflows": []})
        self.assertTrue(any("aucun script" in b for b in partage.fuites(out, origines)))

    def test_reglages_d_un_compte_ne_sont_pas_des_valeurs_personnelles(self):
        perso = partage.personnelles(CFG)
        self.assertIn("michael.scott@exemple.test", perso)
        self.assertIn("p_dwight", perso)
        self.assertNotIn("list", perso)  # « show: list » : un mot du réglage, présent dans tout script

    def test_aucune_adresse_en_clair_dans_les_scripts_partages(self):
        """Le contrôle des fuites refuse toute adresse e-mail : une adresse écrite dans le code d'un script partageable ou
        du socle recopié (une docstring de _ia.py, 2026-12-07) bloquait l'export de la mise en prod."""
        fichiers = [Path(ROOT, "workflows", f"{k}.py") for k in partage.PARTAGEABLES] + sorted(Path(ROOT, "workflows").glob("_*.py"))
        for f in fichiers:
            if f.exists():
                self.assertEqual(partage.EMAIL.findall(f.read_text(encoding="utf-8")), [], f.name)

    def test_garde_ne_nomme_que_des_cles_lues_par_les_scripts_partageables(self):
        """Une clé de GARDE que plus aucun script partageable ne lit n'a plus de raison de partir."""
        lus = "".join(Path(ROOT, "workflows", f).read_text(encoding="utf-8") for f in ("mep.py", "ai_time.py", "_lib.py"))
        for k in partage.GARDE:
            self.assertIn(f'"{k}"', lus, k)
        for key, regle in partage.REGLES.items():
            self.assertIn(key, partage.PARTAGEABLES)
            fichier = Path(ROOT, "workflows", f"{key}.py")
            lu = (fichier.read_text(encoding="utf-8") if fichier.exists() else "") + Path(ROOT, "workflows", "_lib.py").read_text(encoding="utf-8")
            for k in regle:
                self.assertIn(f'"{k}"', lu, (key, k))

    def test_regle_d_un_modele_plus_courte_que_garde(self):
        """Le déploiement hors prod part avec deploy.repos et les workflows des dépôts, sans les réglages de la mise en prod."""
        self.assertNotIn("deploy", configs(partage.partage(export())[0])[0])
        regle = partage.regle_de("deploy")
        out, origines = partage.partage(export(), regle)
        c = configs(out)[0]
        self.assertEqual(sorted(c), ["deploy", "github"])
        self.assertEqual(c["deploy"], {"repos": {"dunder-mifflin/site": {"envs": {"stg": {"envchoice": "stg"}}}}})  # pas l'autre organisation
        # github.deploys : seulement les dépôts déployables hors prod (dunder-mifflin/api n'est pas dans deploy.repos)
        self.assertEqual(c["github"], {"repo": "dunder-mifflin/site", "staging_workflow": "staging.yaml", "prod_workflow": "prod.yaml",
                                       "deploys": []})
        self.assertEqual(partage.fuites(out, origines, regle), [])
        self.assertIn("clé de config hors de GARDE : deploy", partage.fuites(out, origines))  # relu avec une autre règle : refusé

    def test_bouton_de_fiche_sans_les_reglages_de_la_mise_en_prod(self):
        for key in ("env", "estimate"):
            c = configs(partage.partage(export(), partage.regle_de(key))[0])[0]
            self.assertEqual(c, {"rhythm": {"timezone": "Europe/Paris"}, "kronn": {"api": "http://127.0.0.1:3140/api"}})
        c = configs(partage.partage(export(), partage.regle_de("fastly_purge"))[0])[0]
        self.assertEqual(c, {"fastly": CFG["fastly"]})
        self.assertEqual(partage.regle_de("mep"), partage.GARDE)

    def test_failles_de_securite_sans_les_autres_reglages(self):
        cfg = {**CFG, "cve": {"repo": "dunder-mifflin/site", "labels": ["CVE"]}}
        c = configs(partage.partage(export(cfg), partage.regle_de("cve"))[0])[0]
        self.assertEqual(c, {"cve": cfg["cve"], "github": {"repo": "dunder-mifflin/site"}, "rhythm": {"timezone": "Europe/Paris"},
                             "jira": {"site": "https://exemple.atlassian.test", "project": "DM", "points_fields": ["customfield_1"]}})


class AllegementTest(unittest.TestCase):
    CODE = ('import json, sys\n_CFG = r"""{}"""\nCFG = json.loads(_CFG)\nACTIVE = ("Running", "Pending")\nINUTILE = {"a": 1}\n'
            "TZ = CFG.get('tz') or 'UTC'\n\n\ndef get(path):\n    return path, ACTIVE\n\n\ndef refresh(which):\n    return get(which)\n\n\n"
            "def open_duck(topic):\n    return topic\n\n\nclass Inutile:\n    pass\n\n\ndef par_nom():\n    return 1\n\n\n"
            "def main(a):\n    print(refresh(a), globals()['par_nom']())\n\n\nif __name__ == '__main__':\n    main(sys.argv[1])\n")

    def test_ne_garde_que_ce_que_le_script_appelle(self):
        out = partage.allege(self.CODE)
        for garde in ("def get(", "def refresh(", "def main(", "ACTIVE = ", "TZ = ", "_CFG = ", "import json, sys"):
            self.assertIn(garde, out, garde)
        for retire in ("def open_duck(", "class Inutile", "INUTILE"):
            self.assertNotIn(retire, out, retire)
        self.assertIn("def par_nom(", out)  # cherché par son nom en chaîne : gardé
        self.assertLess(len(out), len(self.CODE))

    def test_le_vrai_socle_reste_executable(self):
        """Un script rendu comme par le rendu (socle recopié), qui n'appelle que CFG : il tourne, sans les relevés du Bureau."""
        lib = Path(ROOT, "workflows", "_lib.py").read_text(encoding="utf-8").replace("__BUREAU_CONFIG__", json.dumps({"kronn": {"api": "http://x/api"}}))
        code = lib + "\n\nprint(sorted(CFG))\n"
        out = partage.allege(code)
        self.assertLess(len(out), len(code) // 2)
        self.assertNotIn("def open_duck(", out)
        import subprocess
        r = subprocess.run([sys.executable, "-c", out], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "['kronn']"), r.stderr)

    def test_script_sans_socle_se_relit_en_entier(self):
        """deploy.py rendu puis partagé : la config, ses fonctions, rien du socle ni du repli sur un fichier du poste."""
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import templates
        for path, attendus in (("workflows/deploy.py", {"fail", "targets", "is_prod", "gh", "main"}),
                               ("workflows/fastly_purge.py", {"fail", "services", "url_comme_cle", "target", "main"})):
            code = templates.script_code(path, json.loads(Path(ROOT, "tests", "fixtures", "bureau.config.json").read_text(encoding="utf-8")))
            export_ = {"kind": "kronn.workflow", "workflow": {"steps": [{"name": "x", "exec_command": "python3", "exec_args": ["-c", code]}]}}
            out = partage.partage(export_, partage.regle_de(Path(path).stem))[0]["workflow"]["steps"][0]["exec_args"][1]
            import ast
            mod = ast.parse(out)
            self.assertEqual({n.name for n in mod.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}, attendus, path)
            self.assertIn("CFG = json.loads(_CFG)\n", out)
            self.assertEqual(out.count("import json"), 1, path)  # celui du script, pas celui du module recopié en plus
            for absent in ("_fichier", "BUREAU_CONFIG", "import os", "def refresh", "ZoneInfo", "urllib.request", "GIT_CONFIG"):
                self.assertNotIn(absent, out, (path, absent))

    def test_import_en_double_retire(self):
        out = partage.allege("import json, re\nimport json\nfrom os import path\nfrom os import path\nprint(json, re, path)\n")
        self.assertEqual(out, "import json, re\nfrom os import path\nprint(json, re, path)\n")

    def test_import_inutile_retire_et_import_utile_garde(self):
        out = partage.allege("from __future__ import annotations\nimport json\nimport os as _os\nfrom urllib.parse import urlsplit\nprint(json.dumps(1))\n")
        self.assertEqual(out, "from __future__ import annotations\nimport json\nprint(json.dumps(1))\n")

    def test_arret_d_une_etape_retiree_passe_a_celle_d_avant(self):
        """cve : refresh, retirée, arrêtait le run (« OK » : Stop) avant l'étape rien, réservée au matin sans faille."""
        stop = [{"contains": "OK", "action": {"type": "Stop"}}]
        src = {"kind": "kronn.workflow", "workflow": {"steps": [{"name": "fin", "on_result": []}, {"name": "refresh", "on_result": stop}, {"name": "rien"}]}}
        out, _ = partage.partage(src, sans={"refresh"})
        self.assertEqual([(s["name"], s.get("on_result")) for s in out["workflow"]["steps"]], [("fin", stop), ("rien", None)])

    def test_programme_d_une_etape_retiree_sort_de_la_liste_autorisee(self):
        src = {"kind": "kronn.workflow", "workflow": {"exec_allowlist": ["bash", "gh", "python3"], "steps": [
            {"name": "relabel", "exec_command": "bash", "exec_args": ["-c", "gh pr edit"]},
            {"name": "refresh", "exec_command": "python3", "exec_args": ["-c", script(), "live"]}]}}
        out, _ = partage.partage(copy.deepcopy(src), sans={"refresh"})
        self.assertEqual(out["workflow"]["exec_allowlist"], ["bash", "gh"])  # gh : lancé par le script bash, gardé
        src["workflow"]["steps"].append({"name": "autre", "exec_command": "python3", "exec_args": ["-c", "print(1)"]})
        self.assertEqual(partage.partage(copy.deepcopy(src), sans={"refresh"})[0]["workflow"]["exec_allowlist"], ["bash", "gh", "python3"])

    def test_script_illisible_inchange(self):
        self.assertEqual(partage.allege("def (:\n"), "def (:\n")

    def test_etape_de_relance_retiree_du_workflow_seulement(self):
        src = export()
        src["workflow"]["steps"].append({"id": "r", "name": "refresh", "step_type": {"type": "Exec"}, "exec_args": ["-c", script(), "team"]})
        out, origines = partage.partage(copy.deepcopy(src), sans={"refresh"})
        self.assertEqual([s["name"] for s in out["workflow"]["steps"]], ["resolve", "gate"])
        self.assertEqual(len(origines), 3)  # sa config d'origine compte encore pour le contrôle des valeurs personnelles
        self.assertEqual(partage.fuites(out, origines), [])
        src["workflow"]["steps"][1]["description"] = "{{steps.refresh.data.stdout}}"
        with self.assertRaises(AssertionError):  # lue par une autre étape : jamais retirée en silence
            partage.partage(copy.deepcopy(src), sans={"refresh"})

    def test_un_cron_partage_arrive_desactive(self):
        src = {"kind": "kronn.workflow", "workflow": {"trigger": {"type": "Cron"}, "enabled": True, "steps": []},
               "referenced_workflows": [{"trigger": {"type": "Manual"}, "enabled": True, "steps": []}]}
        out, _ = partage.partage(src)
        self.assertEqual([out["workflow"]["enabled"], out["referenced_workflows"][0]["enabled"]], [False, True])

    def test_relances_des_modeles_partageables(self):
        self.assertEqual(partage.relances("estimate"), {"refresh"})
        self.assertEqual(partage.relances("env"), {"refresh"})
        self.assertEqual(partage.relances("deploy"), {"refresh"})
        self.assertEqual(partage.relances("mep"), set())
        self.assertEqual(partage.relances("cve"), {"refresh"})  # chez cve_repo, le modèle qu'il lance

    def test_etape_de_relance_retiree_du_workflow_embarque(self):
        """cve ne fait que lancer cve_repo, que Kronn embarque dans l'export : sa relance du Bureau part aussi."""
        stop = [{"contains": "OK", "action": {"type": "Stop"}}]
        src = {"kind": "kronn.workflow", "workflow": {"steps": [{"name": "lance_api"}]},
               "referenced_workflows": [{"steps": [{"name": "fin"}, {"name": "refresh", "on_result": stop}, {"name": "rien"}]}]}
        out, _ = partage.partage(src, sans={"refresh"})
        self.assertEqual([(s["name"], s.get("on_result")) for s in out["referenced_workflows"][0]["steps"]], [("fin", stop), ("rien", None)])


if __name__ == "__main__":
    unittest.main()
