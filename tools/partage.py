#!/usr/bin/env python3
"""Un workflow du Bureau prêt à partager : l'export de Kronn, sans la config de l'installation.

  python3 tools/partage.py mep <fichier.json>       # la mise en prod (et le workflow qu'elle lance, embarqué par Kronn)
  python3 tools/partage.py ai_time <fichier.json>   # estimer le temps gagné par l'IA, seul
  python3 tools/partage.py deploy <fichier.json>    # déployer la branche d'une PR hors prod ; de même env, estimate
  python3 tools/partage.py fastly_purge <fichier.json>
  python3 tools/partage.py cve <fichier.json>       # les failles de sécurité (cron) et le relevé d'un dépôt : une gate, un ticket, une PR

Kronn sait exporter un workflow avec ceux qu'il lance (GET /workflows/<id>/export), mais chaque script rendu porte
toute la config de l'installation (roster, comptes de courrier, chemins du poste, ids) : tel quel, le fichier ne se
partage pas. Ici, la config de chaque script est réduite aux réglages d'équipe que ces workflows lisent (GARDE : dépôts
et leurs déploiements, champs Jira, canal Teams des annonces, fuseau, adresse de Kronn), ou à la règle plus courte de
son modèle (REGLES : un bouton de fiche ne lit presque rien, il n'emporte pas les réglages de la mise en prod). Rien n'est à remplir après
l'import : ce qui dépend du poste n'est pas lu par ces scripts, ou vient de Kronn (connexions, projet, workflow lancé).

Deux allègements, pour qui importe sans le Bureau : une étape qui ne fait que relancer un cron du Bureau est retirée
(RELANCE), et chaque script ne garde du socle recopié (_lib.py) que ce qu'il appelle (allege).

Le fichier n'est écrit que si aucun contrôle ne trouve une fuite (adresse e-mail, chemin d'un poste, valeur personnelle
de la config d'origine, clé de config hors de GARDE). Lancé à la main, jamais par Kronn ; rien n'est publié.
"""
import ast, copy, json, os, re, sys, urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import templates  # noqa: E402

# ceux dont les scripts ne lisent que leur règle (REGLES, sinon GARDE) ; un autre modèle : relire ses scripts d'abord
PARTAGEABLES = ("mep", "ai_time", "deploy", "env", "estimate", "fastly_purge", "cve")
BLOB = re.compile(r'(_CFG = r""")(.*?)(""")', re.S)
# ce qu'un script de PARTAGEABLES lit dans la config : True = la valeur entière, un dict = ces sous-clés, une liste = pour
# chaque élément. Tout le reste part : une clé ajoutée à la config n'est jamais partagée sans être écrite ici.
_DEPLOY = {"repo": True, "label": True, "staging_workflow": True, "prod_workflow": True, "mep": True}
GARDE = {
    "github": {**_DEPLOY, "pr_repos": True, "ai_coauthor": True, "deploys": [_DEPLOY]},
    "jira": {"project": True, "points_fields": True, "review_version_field": True, "ai_feedback": True},
    "mep": {"done_transition": True, "teams": True},
    "rhythm": {"timezone": True},
    "kronn": {"api": True},
}
# la règle d'un modèle qui lit moins que GARDE : seulement ce que ses scripts lisent. deploy.py et fastly_purge.py ne
# lisent que leurs réglages (_cfg.py, sans le socle) : les dépôts déployables, leurs workflows de déploiement (le hors
# prod à lancer, la prod à refuser) et les entrées de chaque env ; les services. env et estimate n'ont qu'une étape de
# relance, retirée : _SOCLE (ce que _lib.py lit à l'import) le temps de la réduire
_SOCLE = {"rhythm": {"timezone": True}, "kronn": {"api": True}}
_HORS_PROD = {"repo": True, "staging_workflow": True, "prod_workflow": True}
REGLES = {
    "deploy": {"github": {**_HORS_PROD, "deploys": [_HORS_PROD]}, "deploy": {"repos": True}},
    "env": _SOCLE,
    "estimate": _SOCLE,
    "fastly_purge": {"fastly": {"services": True}},
    "cve": {"cve": True, "github": {"repo": True}, "rhythm": {"timezone": True},
            "jira": {"site": True, "project": True, "points_fields": True, "sprint_field": True}},
}
# la ligne de _cfg.py qui choisit entre la config injectée et un fichier du poste : dans un fichier partagé, la config
# est toujours injectée, le repli sur un fichier n'est jamais atteint
_REPLI = 'CFG = json.loads(_CFG) if not _CFG.startswith("__") else _fichier()'

# valeurs personnelles de la config d'origine, cherchées dans tout le fichier produit (chemin de clés ; * = chaque élément)
PERSONNEL = (("owner",), ("team",), ("root",), ("github", "login"), ("planning_names", "*"), ("wiki_posters", "*"),
             ("mail", "accounts", "*", "user"), ("mail", "accounts", "*", "secret"))  # pas les réglages (« list », « imap »…)
PERSONNEL_CLES = ("planning_names", "gitfut")  # ici, les clés aussi sont des personnes (identifiants du roster)
EMAIL = re.compile(r"[\w.+-]+@(?!thread\.)[\w-]+(?:\.[\w-]+)*\.[a-z]{2,}")  # « @thread.tacv2 » : l'id d'un canal Teams
POSTE = re.compile(r"(?:/Users/|/home/|[A-Za-z]:\\\\Users\\\\)[\w.-]+")


def garde(v, regle):
    """La part de v que la règle garde (None : rien)."""
    if regle is True:
        return copy.deepcopy(v)
    if isinstance(regle, list):
        out = [garde(x, regle[0]) for x in v] if isinstance(v, list) else None
        return [x for x in out if x] if out else None
    if not isinstance(v, dict):
        return None
    out = {k: garde(v[k], r) for k, r in regle.items() if k in v}
    return {k: x for k, x in out.items() if x is not None} or None


def regle_de(key):
    """Ce que le fichier du modèle `key` garde de la config : sa règle de REGLES, sinon GARDE."""
    return REGLES.get(key, GARDE)


def reduite(cfg, regle=GARDE):
    """La config d'un script, réduite à la règle ; les dépôts d'une autre organisation que le dépôt principal sont retirés
    (un projet personnel suivi par l'installation n'est pas un projet de l'équipe)."""
    c = garde(cfg, regle) or {}
    g = c.get("github") or {}
    org = str(g.get("repo") or "").split("/")[0]
    if org:
        meme = lambda r: str(r or "").split("/")[0] == org  # noqa: E731
        if "deploys" in g:
            g["deploys"] = [d for d in g["deploys"] if meme(d.get("repo"))]
        if "pr_repos" in g:
            g["pr_repos"] = [r for r in g["pr_repos"] if meme(r)]
        d = c.get("deploy") or {}
        if isinstance(d.get("repos"), dict):
            d["repos"] = {r: v for r, v in d["repos"].items() if meme(r)}
            if "deploys" in g:  # le déploiement hors prod : seulement les dépôts qu'il peut déployer
                g["deploys"] = [x for x in g["deploys"] if x.get("repo") in d["repos"]]
    return c


def feuilles(v):
    """Les chaînes d'une valeur (clés de dict comprises pour PERSONNEL_CLES : appelée sur ses clés à part)."""
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from feuilles(x)
    elif isinstance(v, list):
        for x in v:
            yield from feuilles(x)


def personnelles(cfg):
    """Les valeurs personnelles de la config d'origine (4 caractères au moins : un mot court se trouve partout)."""
    out = set()

    def lire(v, chemin):
        if not chemin:
            out.update(feuilles(v))
        elif chemin[0] == "*":
            for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []):
                lire(x, chemin[1:])
        elif isinstance(v, dict) and chemin[0] in v:
            lire(v[chemin[0]], chemin[1:])
    for chemin in PERSONNEL:
        lire(cfg, chemin)
    for k in PERSONNEL_CLES:
        out.update((cfg.get(k) or {}).keys() if isinstance(cfg.get(k), dict) else [])
    return {s for s in out if len(s.strip()) >= 4}


def _cles(v, regle, chemin=""):
    """Les clés de v que la règle ne garde pas (contrôle du fichier produit, relu depuis ses scripts)."""
    if regle is True or not isinstance(v, (dict, list)):
        return []
    if isinstance(regle, list):
        return [k for x in (v if isinstance(v, list) else []) for k in _cles(x, regle[0], chemin + "[]")]
    if not isinstance(v, dict):
        return [chemin]
    return [k for key, x in v.items() for k in ([f"{chemin}{key}"] if key not in regle else _cles(x, regle[key], f"{chemin}{key}."))]


EMBARQUES = {"cve": "cve_repo"}  # un cron qui ne fait que lancer un autre modèle, embarqué : c'est lui qui a les étapes
RELANCE = "@@script:workflows/refresh.py@@"  # dans un modèle : l'étape qui ne fait que relancer un cron du Bureau


def relances(key):
    """Les étapes du modèle `key` qui ne font que relancer un cron du Bureau (leur script est refresh.py)."""
    tpl = json.loads(Path(templates.TPL_DIR, f"{EMBARQUES.get(key, key)}.json").read_text(encoding="utf-8"))
    return {s["name"] for s in tpl["definition"]["steps"] if RELANCE in (s.get("exec_args") or [])}


def _noms(node):
    """Les noms lus dans un bout de code, et ses chaînes qui sont des identifiants (un nom cherché par son texte)."""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier():
            out.add(n.value)
    return out


def _constante(v):
    """Vrai pour une valeur sans effet à l'exécution : un littéral, ou un conteneur de littéraux."""
    if isinstance(v, ast.Constant):
        return True
    if isinstance(v, (ast.Tuple, ast.List, ast.Set)):
        return all(_constante(x) for x in v.elts)
    if isinstance(v, ast.Dict):
        return all(k is not None and _constante(k) and _constante(x) for k, x in zip(v.keys, v.values))
    return False


def allege(code):
    """Le script sans les fonctions, classes, constantes et imports de premier niveau que rien n'appelle (le socle
    recopié par le rendu pèse 20 Ko, un bouton de fiche en appelle trois fonctions). Prudent : tout le reste est gardé
    (instructions, affectations calculées), et un nom qui apparaît en chaîne compte comme appelé. Illisible : inchangé."""
    try:
        mod = ast.parse(code)
    except SyntaxError:
        return code
    retirables, vivants, deja = [], set(), set()
    for st in mod.body:
        if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            retirables.append(({st.name}, st))
        elif isinstance(st, ast.Assign) and all(isinstance(t, ast.Name) for t in st.targets) and _constante(st.value):
            retirables.append(({t.id for t in st.targets}, st))
        elif isinstance(st, (ast.Import, ast.ImportFrom)) and getattr(st, "module", "") != "__future__":
            vus = {(getattr(st, "module", None), a.name, a.asname) for a in st.names}
            # un import déjà fait plus haut (le script et le module recopié importent chacun json) : jamais gardé
            retirables.append((set() if vus <= deja else {(a.asname or a.name).split(".")[0] for a in st.names}, st))
            deja |= vus
        else:
            vivants |= _noms(st)
    garde_, change = [], True
    while change:
        change = False
        for item in retirables:
            if item not in garde_ and item[0] & vivants:
                garde_.append(item)
                vivants |= _noms(item[1])
                change = True
    lignes = code.splitlines(keepends=True)
    for noms, st in retirables:
        if (noms, st) not in garde_:
            debut = min([st.lineno] + [d.lineno for d in getattr(st, "decorator_list", [])])
            for i in range(debut - 1, st.end_lineno):
                lignes[i] = None
    out = re.sub(r"\n{4,}", "\n\n\n", "".join(x for x in lignes if x is not None))
    compile(out, "<script allégé>", "exec")
    return out


def partage(export, regle=GARDE, sans=()):
    """L'export de Kronn -> (le même, config de chaque script réduite et script allégé, étapes `sans` retirées du
    workflow ; les configs d'origine trouvées)."""
    origines = []

    def blob(m):
        cfg = json.loads(m.group(2))
        origines.append(cfg)
        nouveau = json.dumps(reduite(cfg, regle), ensure_ascii=False)
        assert '"""' not in nouveau
        return m.group(1) + nouveau + m.group(3)

    def marche(v):
        if isinstance(v, str):
            return allege(BLOB.sub(blob, v).replace(_REPLI, "CFG = json.loads(_CFG)")) if BLOB.search(v) else v
        if isinstance(v, list):
            return [marche(x) for x in v]
        if isinstance(v, dict):
            return {k: marche(x) for k, x in v.items()}
        return v
    out = marche(export)
    # le workflow, ou celui qu'il embarque quand les étapes de relance sont chez lui (EMBARQUES)
    for w in [out.get("workflow") or {}] + list(out.get("referenced_workflows") or []):
        ici = [s["name"] for s in w.get("steps") or [] if s.get("name") in sans]
        reste = [s for s in w.get("steps") or [] if s.get("name") not in ici]
        cite = json.dumps(reste, ensure_ascii=False)
        for nom in ici:  # une étape qu'une autre lit ou vise ne se retire pas sans casser le run
            assert f"steps.{nom}." not in cite and f'"step_name": "{nom}"' not in cite, f"{nom} : étape lue ou visée par une autre"
        if ici:
            lance = lambda steps: {s.get("exec_command") for s in steps if s.get("exec_command")}  # noqa: E731
            plus = lance(w.get("steps") or []) - lance(reste)  # un programme que seule une étape retirée lançait
            if isinstance(w.get("exec_allowlist"), list):
                w["exec_allowlist"] = [x for x in w["exec_allowlist"] if x not in plus]
            for avant, s in zip(w.get("steps") or [], (w.get("steps") or [])[1:]):  # son arrêt (« OK » : Stop) passe à l'étape
                if s.get("name") in ici and s.get("on_result") and avant in reste:  # d'avant, sinon le run irait plus loin
                    assert not avant.get("on_result"), f"{avant['name']} : a déjà un branchement, celui de {s['name']} serait perdu"
                    avant["on_result"] = s["on_result"]
            w["steps"] = reste
    for w in [out.get("workflow") or {}] + list(out.get("referenced_workflows") or []):
        if (w.get("trigger") or {}).get("type") == "Cron":
            w["enabled"] = False  # importé désactivé : rien ne part avant les essais de qui importe
        w["project_id"] = None  # le projet de l'installation : l'import rattache le workflow au projet choisi
    return out, origines


def fuites(out, origines, regle=GARDE):
    """Ce qui ne doit pas partir, trouvé dans le fichier produit : [] = partageable."""
    texte = json.dumps(out, ensure_ascii=False)
    bad = [f"adresse e-mail : {m}" for m in sorted(set(EMAIL.findall(texte)))]
    bad += [f"chemin d'un poste : {m}" for m in sorted(set(POSTE.findall(texte)))]
    perso = set()
    for cfg in origines:
        perso |= personnelles(cfg)
    bad += [f"valeur personnelle de la config : {s[:3]}…" for s in sorted(perso) if s in texte]

    def scripts(v):
        if isinstance(v, str):
            for m in BLOB.finditer(v):
                yield json.loads(m.group(2))
        elif isinstance(v, (list, dict)):
            for x in (v.values() if isinstance(v, dict) else v):
                yield from scripts(x)
    restes = sorted({k for cfg in scripts(out) for k in _cles(cfg, regle)})
    bad += [f"clé de config hors de GARDE : {k}" for k in restes]
    if not origines:
        bad.append("aucun script avec sa config dans l'export : rien n'a été réduit (format de Kronn changé ?)")
    return bad


def resume(out):
    """Ce que le fichier garde de la config (une fois, les scripts d'un export portent tous la même part) : à relire."""
    vu = {}

    def scripts(v):
        if isinstance(v, str):
            for m in BLOB.finditer(v):
                vu.update(json.loads(m.group(2)))
        elif isinstance(v, (list, dict)):
            for x in (v.values() if isinstance(v, dict) else v):
                scripts(x)
    scripts(out)
    return vu


def exporte(ident, cfg):
    with urllib.request.urlopen(f"{templates._api(cfg)}/workflows/{ident}/export", timeout=60) as r:
        return json.load(r)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in PARTAGEABLES:
        sys.exit(__doc__)
    key, dest = sys.argv[1], Path(sys.argv[2])
    cfg = json.loads(Path(os.environ.get("BUREAU_CONFIG") or os.path.join(templates.ROOT, "bureau.config.json")).read_text(encoding="utf-8"))
    ident = templates.config_id(cfg, templates.TEMPLATES[key][1])
    if not ident:
        sys.exit(f"{key} : pas installé (aucun id dans la config).")
    export = exporte(ident, cfg)
    if export.get("kind") != "kronn.workflow":
        sys.exit(f"Export inattendu de Kronn : {str(export)[:200]}")
    out, origines = partage(export, regle_de(key), relances(key))
    bad = fuites(out, origines, regle_de(key))
    if bad:
        sys.exit("Rien n'est écrit, le fichier ne serait pas partageable :\n- " + "\n- ".join(bad))
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    noms = [out["workflow"]["name"]] + [w["name"] for w in out.get("referenced_workflows") or []]
    print(f"{dest} : {' + '.join(noms)} ({dest.stat().st_size // 1024} Ko, {len(origines)} scripts réduits).")
    print("Config gardée dans les scripts, à relire avant de partager :")
    print(json.dumps(resume(out), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
