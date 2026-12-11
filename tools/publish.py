"""Publie dans Kronn (API locale) : la page et/ou les scripts des workflows du Bureau.

  python3 tools/publish.py page        # assemble la page (sans démo) et la pousse dans la page Le Bureau (et les pages à part : « Chaîne · bilan », « Support · bilan », « Rédaction · bilan »)
  python3 tools/publish.py workflows   # pousse les skills du Bureau (skills/*.md), puis le rendu des modèles (workflows/templates) : étapes, scripts, crons, QP
  python3 tools/publish.py all         # les workflows d'abord, puis la page (un nouveau bouton a alors son id)
  … --sans-ci                          # publie même si les tests de main sont rouges ou pas finis (#39, tools/ci_main.py)

Pour une mise à jour du dépôt, tools/upgrade.py crée d'abord ce qui manque (datasets, pages à part, workflows), puis publie.
"""
import json, os, subprocess, sys, urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = os.environ.get("BUREAU_CONFIG") or os.path.join(ROOT, "bureau.config.json")  # BUREAU_CONFIG : tests
CFG = json.loads(Path(CFG_PATH).read_text())
API = CFG["kronn"]["api"].rstrip("/")
PAGE_ID = CFG["page_id"]
sys.path.insert(0, os.path.join(ROOT, "tools"))
import templates  # noqa: E402  (modèles des workflows : workflows/templates/*.json)


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, headers={"content-type": "application/json"},
                                 data=json.dumps(body).encode() if body is not None else None)
    return json.load(urllib.request.urlopen(req, timeout=60))


def page():
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import assemble, plan
    err, _ = plan.validate(*plan.load(os.path.join(ROOT, assemble.layout_path(CFG))))
    if err:  # un plan cassé ferait disparaître des personnages ou bloquerait des chemins : on ne publie pas
        sys.exit(f"plan invalide ({len(err)} erreur(s)) : python3 tools/plan.py check")
    try:  # sans les instantanés de démo : une page vide attend ses propres données ; trop lourde, Kronn la refuserait
        html = assemble.publishable(CFG)  # la config passée (BUREAU_CONFIG), celle du plan vérifié juste avant
    except assemble.PageTooBig as e:
        sys.exit(f"page non publiée : {e}")
    print("page", call("PUT", f"/pages/{PAGE_ID}/html", {"html": html}).get("success"), f"({len(html.encode())} octets)")
    for key, (title, _, fichier) in templates.SIDE_PAGES.items():  # pages à part (créées par install.py : chaîne, Support, rédaction)
        pid = templates.side_page_id(CFG, key)
        if pid:
            html = Path(os.path.join(ROOT, "page", fichier)).read_text(encoding="utf-8")
            print(f"page « {title} »", call("PUT", f"/pages/{pid}/html", {"html": html}).get("success"))


def poche_heads():
    """tools/poche_tetes.py avec le Python du venv du dépôt (Pillow, websocket-client) et Chrome : les têtes rangées dans
    son cache, lues par le rendu du cron poche. Sans venv ni Chrome, ou en échec : les têtes d'avant (ou celles du dépôt)."""
    py = os.path.join(ROOT, ".venv", "bin", "python")
    if not os.path.exists(py):
        return
    try:
        r = subprocess.run([py, os.path.join(ROOT, "tools", "poche_tetes.py"), "--config", CFG_PATH], capture_output=True, text=True, timeout=180)
        print((r.stdout.strip() or r.stderr.strip()[-300:]) or "têtes : rien")
    except (OSError, subprocess.SubprocessError) as e:
        print(f"têtes du Bureau de poche : {e}")


def workflows():
    """Pousse dans Kronn le rendu de chaque modèle (workflows/templates) avec bureau.config.json.
    Les modèles sont la source : étapes, scripts (config injectée), déclencheur et programmes autorisés.
    Les ids des étapes existantes sont gardés (retrouvés par leur nom).
    En deux temps : d'abord les workflows du Bureau absents de la config (créés, leur id rangé), puis le rendu de tous,
    pour que chaque script connaisse les ids de tous les workflows du Bureau (BUREAU_IDS de _lib.py : un workflow créé
    après le rendu d'un cron passerait sinon pour un agent, « Intérimaire 1 »)."""
    # skills du Bureau d'abord : le rendu des workflows nomme leurs ids (skills.<clé>), rangés dans la config s'ils sont créés
    if (CFG.get("poche") or {}).get("topic"):  # Bureau de poche : les têtes des agents telles que la page les dessine
        poche_heads()
    templates.sync_skills(lambda m, p, b=None: call(m, p, b).get("data"), CFG)
    Path(CFG_PATH).write_text(json.dumps(CFG, ensure_ascii=False, indent=1))
    tpls = templates.load_templates()
    for key, tpl in tpls.items():
        kind, where, _ = templates.TEMPLATES[key]
        # modèles incarnés par des agents (models, #78) : jamais créés ici (un cron de revue en double posterait deux fois
        # sur chaque PR) ; l'installateur les propose, ou ton propre workflow reçoit le modèle (son id dans models.<clé>)
        if not templates.config_id(CFG, where) and kind == "workflow" and not templates.skipped(key, CFG) and where[0] != "models":
            # workflow du Bureau ajouté depuis l'installation (ex. commenter un ticket) : créé, son id rangé dans la config
            ident = call("POST", "/workflows", templates.render(tpl, CFG))["data"]["id"]
            CFG.setdefault(where[0], {})[where[1]] = ident
            Path(CFG_PATH).write_text(json.dumps(CFG, ensure_ascii=False, indent=1))
            print(f"{key} ({ident[:8]}) créé")
    absent = []
    for key, tpl in tpls.items():
        kind, where, _ = templates.TEMPLATES[key]
        ident = templates.config_id(CFG, where)
        if not ident and where[0] == "models":
            absent.append(key)
            continue
        if not ident and templates.skipped(key, CFG):  # connexion ou réglage absent : ni créé ni attendu
            continue
        if not ident:
            print(key, ": pas installé (aucun id dans la config) : lance python3 tools/upgrade.py, qui l'ajoute sans doublon")
            continue
        if where[0] == "models" and templates.skipped(key, CFG):
            print(f"{key} ({ident[:8]}) : connexion manquante (github.config_id ou Jira), non publié")
            continue
        if ident in (CFG.get("own") or []):
            print(f"{key} ({ident[:8]}) : gardé tel quel (branché à l'installation), non publié")
            continue
        body = templates.render(tpl, CFG)
        orphans = [st["name"] for st in body.get("steps") or [] if (st.get("step_type") or {}).get("type") == "SubWorkflow" and not st.get("sub_workflow_id")]
        if orphans:  # un poste pas encore créé (ex. les postes Support après le découpage) : le parent garderait une étape vide
            print(f"{key} ({ident[:8]}) : postes pas encore installés ({', '.join(orphans)}), non publié ; lance python3 tools/upgrade.py")
            continue
        if kind == "workflow":
            live = call("GET", f"/workflows/{ident}")["data"]
            ids = {st["name"]: st["id"] for st in live["steps"]}
            for st in body["steps"]:
                if st["name"] in ids:
                    st["id"] = ids[st["name"]]
            ok = call("PUT", f"/workflows/{ident}", body).get("success")
        else:
            ok = call("PUT", f"/quick-prompts/{ident}", body).get("success")
        print(f"{key} ({ident[:8]})", ok)
    if absent:
        print("modèles d'agents non installés (facultatifs) : " + ", ".join(absent) + " ; python3 tools/install.py les propose")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    import ci_main
    if not ci_main.check(argv):  # tests de main rouges ou pas finis : rien de publié sans --sans-ci
        return 1
    what = next((a for a in argv if not a.startswith("--")), "all")
    # les workflows avant la page : un bouton dont le workflow vient d'être créé a son id dans la page assemblée ensuite
    if what in ("workflows", "all"):
        workflows()
    if what in ("page", "all"):
        page()


if __name__ == "__main__":
    sys.exit(main())
