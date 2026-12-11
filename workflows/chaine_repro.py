"""Chaîne d'implémentation (#76), « le test rouge d'abord » et le résumé de ta gate du plan : une sous-commande par étape Exec.

Quatrième script de la chaîne (chaine.py est au bord des 128 Kio d'un argument « python3 -c ») ; le commun est dans
_chaine.py, recopié au rendu.

  repro                             # stdin rapport du poste Plan : contexte du poste 🧪 Reproduction ; pas un correctif, ou
                                    # impl.repro à false : code 5 (le poste Plan saute à son rapport)
  rouge                             # stdin sortie de l'agent : ses tests commités puis lancés sur le code de départ ; chacun
                                    # doit être rouge (repro.json : rouge, vert, non_lance, absent)
  navigateur                        # poste Code, après verif (stdin : sa sortie) : les scénarios reproduits rejoués dans
                                    # Chrome sur le code corrigé ; encore rouge : la sortie passe à ok false, le Code reprend
  compris                           # « ce que j'ai compris », la reproduction et les questions à trancher, en tête de ta gate du plan

Un correctif livré sans que le défaut ait été reproduit corrige une cause supposée (rejeux du 2026-12-01 : deux correctifs
livrés avec six contrôles « ok », notés 18 et 46 contre la vraie PR ; ce qui manquait était du comportement non couvert).
Le test est écrit avant le plan des lots, par un agent qui n'a pas encore choisi sa solution, et un script vérifie qu'il
échoue sur le code de départ. Les vérifications du Code le relancent ensuite avec les autres tests du diff.

Dans le navigateur (impl.repos.<dépôt>.navigateur : demarre, arrete, base, sonde) : un test unitaire reproduit le symptôme,
pas toujours sa cause (rejeux du 2026-12-02 : tests rouges puis verts sur un contournement, 19 et 43 sur 100). Le site est
donc servi depuis la copie de travail, l'agent écrit un scénario (une page, ce que fait le visiteur, ce qu'on doit voir) que
Chrome sans écran rejoue : rouge sur le code de départ, il est rejoué après le Code, qui reprend tant qu'il reste rouge.
"""
import hashlib, json, os, re, subprocess, sys, time
from _lib import CFG, get, read_json, send, write_json, write_text
from _chaine import *  # noqa: F401,F403  (recopié au rendu, comme _lib)
from _checks import CHECK_NEEDS, check_fill, check_lance  # noqa: F401  (recopié au rendu)
from _repro import repro_lignes, repro_md  # noqa: F401  (recopié au rendu)

MAX_TESTS = 3  # fichiers de test de reproduction lancés (les suivants : non lancés)
MAX_SCENARIOS = 4  # scénarios de navigateur joués
T0, NAV_BUDGET = time.time(), 1200  # secondes de l'étape (démarrage du site compris) après lesquelles un scénario n'est plus joué
NAVIGATEUR = r'''"""Rejoue un scénario du ticket dans Chrome sans écran (fichier écrit par le Bureau : chaine_repro.py).

  python3 navigateur.py <scenario.json> [adresse de base]

Le scénario : {"symptome", "chemin", "avant" (JavaScript lancé avant les scripts de la page, facultatif), "attente" (secondes
après le chargement, 5 par défaut), "verifie" (expression JavaScript qui rend {ok, constat})}. ok = le comportement attendu
une fois le défaut corrigé. Sortie : une ligne JSON {ok, constat, statut, erreurs_js, erreur, genre}. Code 0 : ok ; 1 : pas ok (le
défaut est là) ; 2 : le scénario n'a pas pu être joué, genre = « injoignable » (le site ou Chrome ne répond pas : à rejouer),
« page » (elle répond en erreur) ou « scenario » (il est faux).
Sans dépendance : Chrome est piloté par son tube de débogage (--remote-debugging-pipe)."""
import fcntl, json, os, select, shutil, subprocess, sys, tempfile, time


def trouve():
    c = [os.environ.get("BUREAU_CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
         "/Applications/Chromium.app/Contents/MacOS/Chromium"]
    c += [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    return next((x for x in c if x and os.path.exists(x)), None)


class Chrome:
    def __init__(self, exe):
        self.prof, self.n, self.buf, self.evts = tempfile.mkdtemp(prefix="bureau-nav-"), 0, b"", []
        a, self.w = os.pipe()
        self.r, d = os.pipe()
        a2, d2 = fcntl.fcntl(a, fcntl.F_DUPFD, 10), fcntl.fcntl(d, fcntl.F_DUPFD, 10)  # jamais 3 ni 4 : dup2 ne les écrase pas
        args = [exe, "--headless=new", "--remote-debugging-pipe", "--user-data-dir=" + self.prof, "--ignore-certificate-errors",
                "--no-first-run", "--disable-gpu", "--mute-audio", "--window-size=1280,900",
                "--use-mock-keychain", "--password-store=basic"]  # jamais le trousseau de la session (fenêtre macOS « Impossible de trouver un trousseau »)
        args += os.environ.get("BUREAU_CHROME_ARGS", "").split() + (["--no-sandbox"] if os.geteuid() == 0 or os.environ.get("CI") else [])
        self.p = subprocess.Popen(args, close_fds=False, preexec_fn=lambda: (os.dup2(a2, 3), os.dup2(d2, 4)),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for fd in (a, d, a2, d2):
            os.close(fd)

    def lit(self, fin):
        while b"\0" not in self.buf:
            reste = fin - time.time()
            if reste <= 0 or not select.select([self.r], [], [], reste)[0]:
                return None
            bloc = os.read(self.r, 65536)
            if not bloc:
                return None
            self.buf += bloc
        msg, _, self.buf = self.buf.partition(b"\0")
        return json.loads(msg.decode("utf-8", "replace"))

    def appelle(self, methode, params=None, session=None, delai=30):
        self.n += 1
        m = {"id": self.n, "method": methode, "params": params or {}}
        if session:
            m["sessionId"] = session
        os.write(self.w, json.dumps(m).encode() + b"\0")
        fin = time.time() + delai
        while True:
            r = self.lit(fin)
            if r is None:
                raise RuntimeError(f"Chrome ne répond pas à {methode} en {delai} s")
            if r.get("id") == self.n:
                if r.get("error"):
                    raise RuntimeError(f"{methode} : {r['error'].get('message')}")
                return r.get("result") or {}
            self.evts.append(r)

    def pompe(self, secondes, jusque=None):
        fin = time.time() + secondes
        while time.time() < fin:
            if jusque and any(e.get("method") == jusque for e in self.evts):
                return True
            r = self.lit(min(fin, time.time() + 0.25))
            if r:
                self.evts.append(r)
        return not jusque

    def ferme(self):
        try:
            self.p.terminate()
            self.p.wait(5)
        except Exception:
            self.p.kill()
        shutil.rmtree(self.prof, ignore_errors=True)


def joue(sc, base):
    exe = trouve()
    if not exe:
        return 2, {"genre": "injoignable", "erreur": "Chrome introuvable sur cette machine (BUREAU_CHROME donne son chemin)"}
    if not sc.get("chemin") or not sc.get("verifie"):
        return 2, {"genre": "scenario", "erreur": "le scénario demande au moins « chemin » et « verifie »"}
    chemin = str(sc["chemin"])
    url = chemin if "://" in chemin else base.rstrip("/") + "/" + chemin.lstrip("/")
    ch = Chrome(exe)
    try:
        cible = ch.appelle("Target.createTarget", {"url": "about:blank"})["targetId"]
        s = ch.appelle("Target.attachToTarget", {"targetId": cible, "flatten": True})["sessionId"]
        for m in ("Page.enable", "Runtime.enable", "Network.enable"):
            ch.appelle(m, None, s)
        if sc.get("avant"):
            ch.appelle("Page.addScriptToEvaluateOnNewDocument", {"source": str(sc["avant"])}, s)
        nav = ch.appelle("Page.navigate", {"url": url}, s, 120)
        if nav.get("errorText"):
            return 2, {"genre": "injoignable", "erreur": f"page injoignable ({url}) : {nav['errorText']}"}
        charge = ch.pompe(min(float(sc.get("charge") or 60), 120), "Page.loadEventFired")
        ch.pompe(min(max(float(sc.get("attente") or 5), 0), 30))
        docs = [e["params"]["response"].get("status") for e in ch.evts
                if e.get("method") == "Network.responseReceived" and e["params"].get("type") == "Document"]
        res = {"statut": docs[0] if docs else None, "erreurs_js": [
            str(((e["params"].get("exceptionDetails") or {}).get("exception") or {}).get("description")
                or (e["params"].get("exceptionDetails") or {}).get("text"))[:240]
            for e in ch.evts if e.get("method") == "Runtime.exceptionThrown"][:3]}
        if res["statut"] and res["statut"] >= 400:
            return 2, {**res, "genre": "page", "erreur": f"la page répond {res['statut']} ({url})"}
        if not charge:
            return 2, {**res, "genre": "injoignable", "erreur": f"la page n'a pas fini de charger ({url})"}
        r = ch.appelle("Runtime.evaluate", {"expression": str(sc["verifie"]), "returnByValue": True, "awaitPromise": True}, s, 60)
        if r.get("exceptionDetails"):
            ex = r["exceptionDetails"]
            return 2, {**res, "genre": "scenario", "erreur": "« verifie » a levé : " + str((ex.get("exception") or {}).get("description") or ex.get("text"))[:400]}
        v = (r.get("result") or {}).get("value")
        if isinstance(v, bool):
            v = {"ok": v}
        if not isinstance(v, dict) or not isinstance(v.get("ok"), bool):
            return 2, {**res, "genre": "scenario", "erreur": "« verifie » doit rendre {ok: true ou false, constat: \"…\"} ; rendu : " + json.dumps(v, ensure_ascii=False)[:300]}
        constat = v.get("constat")
        res.update(ok=v["ok"], constat=str(constat if constat is not None else json.dumps(v, ensure_ascii=False))[:600])
        return (0 if v["ok"] else 1), res
    except Exception as e:
        return 2, {"genre": "injoignable", "erreur": str(e)[:400]}
    finally:
        ch.ferme()


if __name__ == "__main__":
    ici = os.path.dirname(os.path.abspath(__file__))
    try:
        sc = json.load(open(sys.argv[1], encoding="utf-8"))
        base = sys.argv[2] if len(sys.argv) > 2 else json.load(open(os.path.join(ici, "navigateur.json"), encoding="utf-8"))["base"]
    except (IndexError, OSError, ValueError, KeyError) as e:
        print(json.dumps({"erreur": f"scénario ou adresse de base illisible : {e}"}, ensure_ascii=False))
        sys.exit(2)
    code, res = joue(sc if isinstance(sc, dict) else {}, base)
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(code)
'''
NAV = {"rouge": "✅ reproduit dans le navigateur", "vert": "❌ pas reproduit dans le navigateur (le scénario passe déjà)",
       "invalide": "❔ scénario de navigateur non joué", "non_joue": "❔ scénario non joué (le site ne répondait pas)"}
# une fonctionnalité : le scénario décrit ce qu'on verra une fois codé ; il échoue donc avant (c'est ce qu'on vérifie)
NAV_FEAT = {"rouge": "✅ scénario d'acceptation prêt (il échoue tant que ce n'est pas codé)",
            "vert": "❌ scénario qui passe déjà sans le code (il ne vérifie rien)", "invalide": "❔ scénario de navigateur non joué",
            "non_joue": "❔ scénario non joué (le site ne répondait pas)"}
BUDGET = 1500  # secondes pour lancer les tests (l'étape Exec en a 1800 dans Kronn)


def actif_repro():
    return (CFG.get("impl") or {}).get("repro") is not False


def commandes_tests():
    return [c for c in (reglages().get("checks") or {}).get("tests") or [] if (c if isinstance(c, str) else c.get("cmd"))]


# ---------- le site servi depuis la copie de travail, et Chrome ----------
def nav_conf():
    c = reglages().get("navigateur")
    return c if isinstance(c, dict) and c.get("demarre") and c.get("base") and (CFG.get("impl") or {}).get("navigateur") is not False else {}


def nav_remplit(txt):
    """Les emplacements d'une commande ou de l'adresse : la copie de travail, le dépôt principal, un port et un nom
    propres au run (trois chaînes tournent en même temps)."""
    cle = str(etat().get("run") or root())
    h = int(hashlib.sha1(cle.encode()).hexdigest(), 16)
    rep = {"worktree": root(), "main": main_dir(), "port": str(18000 + h % 1500), "nom": "bureau-nav-" + hashlib.sha1(cle.encode()).hexdigest()[:8]}
    for k, v in rep.items():
        txt = txt.replace("{" + k + "}", v)
    return txt


def nav_lance(cles, delai=900):
    """Les commandes du réglage, l'une après l'autre : (vrai, "") ou (faux, la fin de la sortie de celle qui échoue)."""
    for c in nav_conf().get(cles) or []:
        code, txt = check_lance(nav_remplit(str(c)), root(), delai)
        if code and cles == "demarre":
            return False, ANSI.sub("", txt)[-400:].strip() or f"code {code}"
    return True, ""


def nav_joue(sc):
    """Un scénario (chemin d'un fichier, ou dict) dans Chrome : (code, résultat) du lanceur navigateur.py."""
    path = sc
    if isinstance(sc, dict):
        path = dossier("navigateur_sonde.json")
        write_json(path, sc)
    exe = os.environ.get("BUREAU_NAVIGATEUR") or dossier("navigateur.py")
    code, res = 2, {"genre": "injoignable", "erreur": "temps de l'étape écoulé"}
    for _ in range(2):
        if time.time() - T0 > NAV_BUDGET:  # l'étape Exec a 1 800 s dans Kronn : le reste est noté non joué
            break  # le site sert ses pages très irrégulièrement (14 à plus de 90 s à l'essai) : un second essai s'il ne répond pas
        try:
            r = subprocess.run([sys.executable, exe, path], capture_output=True, text=True, timeout=360, cwd=root())
        except subprocess.TimeoutExpired:
            code, res = 2, {"genre": "injoignable", "erreur": "le scénario a dépassé 6 minutes"}
            continue
        lignes = [ln for ln in r.stdout.splitlines() if ln.strip().startswith("{")]
        code, res = r.returncode, (parse(lignes[-1]) if lignes else None) or {"erreur": (r.stderr or r.stdout)[-300:].strip() or f"code {r.returncode}"}
        if code != 2 or res.get("genre") != "injoignable":
            break
    return code, res


def nav_demarre():
    """Le site depuis la copie de travail : commandes « arrete » (restes d'un passage d'avant) puis « demarre », puis la
    page de sonde jusqu'à ce qu'elle réponde (à froid, la première réponse peut être une erreur). (prêt, pourquoi)."""
    write_text(dossier("navigateur.py"), NAVIGATEUR)
    write_json(dossier("navigateur.json"), {"base": nav_remplit(str(nav_conf()["base"]))})
    nav_lance("arrete", 120)
    ok, why = nav_lance("demarre")
    if not ok:
        return False, "le site n'a pas démarré : " + why
    sonde, res = {"chemin": str(nav_conf().get("sonde") or "/"), "attente": 0, "verifie": "({ok: true, constat: document.title})"}, {}
    for _ in range(int(nav_conf().get("essais") or 6)):
        code, res = nav_joue(sonde)
        if code == 0:
            return True, ""
        time.sleep(5)
    return False, "la page de sonde ne répond pas : " + str(res.get("erreur") or res)[:300]


def nav_etat(code, res):
    """vert, rouge, invalide (le scénario est faux, ou la page répond en erreur) ou non_joue (le site ou Chrome ne
    répondait pas : ni une preuve, ni un défaut)."""
    return {0: "vert", 1: "rouge"}.get(code, "non_joue" if res.get("genre") == "injoignable" else "invalide")


def nav_lignes(r):
    """Les lignes du navigateur, gardées dans repro.json (nav) : _repro.py les recopie sans les refaire (chaine.py compte
    ses octets)."""
    out_ = []
    for s in r.get("scenarios") or []:
        ap = {"vert": " · après le correctif : ✅ passe", "rouge": " · après le correctif : ❌ encore là", "invalide": " · après le correctif : ❌ ne se joue plus",
              "non_joue": " · après le correctif : ❔ non rejoué, le site ne répondait pas"}.get(s.get("apres"), "")
        out_.append(f"- {(NAV if r.get('mode') != 'fonctionnalite' else NAV_FEAT).get(s.get('etat'), '❔')} : {cellule(s.get('symptome') or '?', 200)}"
                    + (f" ({cellule(s['constat'], 240)})" if s.get("constat") else "") + ap
                    + (f" ({cellule(s['constat_apres'], 240)})" if s.get("constat_apres") and s.get("apres") != "vert" else ""))
    n = r.get("navigateur") or {}
    if n.get("etat") == "indisponible":
        out_.append("- ❔ navigateur indisponible : " + cellule(n.get("pourquoi") or "?", 300))
    if r.get("mode") == "fonctionnalite" and not out_:
        out_.append("- ⚠ aucun scénario d'acceptation rendu")
    return out_


def cmd_repro():
    plan = parse(read_stdin()) or {}
    fix = plan.get("correctif") is True
    feat = not fix and plan.get("page") is True and bool(nav_conf())  # une fonctionnalité visible dans une page : scénarios d'acceptation
    if not actif_repro() or not (fix or feat) or plan.get("concerne") is False:
        if os.path.exists(dossier("repro.json")):
            os.remove(dossier("repro.json"))  # le plan a changé d'avis (retour à la gate) : plus de reproduction à montrer
        print("pas de reproduction : " + ("coupée (impl.repro)" if not actif_repro() else "ni un correctif, ni une fonctionnalité visible dans une page avec un navigateur réglé"))
        sys.exit(5)
    e, prev = etat(), load("repro.json") or {}
    avant = prev.get("avant") or git("rev-parse", "HEAD").strip()
    nav = {}
    if nav_conf():  # le site servi depuis la copie de travail, avant l'agent : il y joue ses scénarios
        pret, why = nav_demarre()
        nav = {"etat": "pret"} if pret else {"etat": "indisponible", "pourquoi": why}
    mode = "correctif" if fix else "fonctionnalite"
    write_json(dossier("repro.json"), {"avant": avant, "mode": mode, **({"navigateur": nav} if nav else {})})  # sans « tests » : rien à montrer tant que rouge n'a pas tourné
    if feat and nav.get("etat") != "pret":  # sans navigateur, rien à écrire d'avance pour une fonctionnalité : le Code écrit ses tests
        nav_lance("arrete", 120)
        write_json(dossier("repro.json"), {"avant": avant, "mode": mode, "navigateur": nav, "tests": [], "nav": nav_lignes({"navigateur": nav})})
        print("pas de scénario d'acceptation : navigateur indisponible (" + str(nav.get("pourquoi"))[:300] + ")")
        sys.exit(5)
    quoi = ("Ce ticket est un CORRECTIF : écris les tests de reproduction (points 1 à 6 de ta mission), et les scénarios de navigateur "
            "si la section « Navigateur » dit qu'il est prêt : dans ce cas, commence par eux." if fix else
            "Ce ticket est une FONCTIONNALITÉ visible dans une page : n'écris AUCUN test unitaire d'avance (le Code écrit les siens) et ne "
            "commite rien. Écris seulement les scénarios de navigateur de ses critères d'acceptation : chacun décrit ce que le visiteur "
            "verra une fois la fonctionnalité codée, il échoue donc aujourd'hui (code 1) parce qu'elle n'existe pas. `tests` reste vide.")
    parts = [f"Ticket {e.get('ticket')}, dépôt {e.get('repo')}, branche {e.get('branch')}. Copie de travail : {root()}.\n\n{quoi}",
             perimetre(), rejoue(), non_fiable(),
             section("Ticket", open(dossier("ticket.md"), encoding="utf-8").read() if os.path.exists(dossier("ticket.md")) else "")]
    if os.path.exists(dossier("retours.md")):
        parts.append(section("Retours de l'humain (à respecter en priorité)", open(dossier("retours.md"), encoding="utf-8").read()))
    parts.append(section("Ce que le poste Plan a compris (une hypothèse tant qu'aucun test ne l'a montrée)", json.dumps(
        {k: plan.get(k) for k in ("comprehension", "symptomes", "criteres_acceptation", "fichiers", "zones_risque", "risques")},
        ensure_ascii=False, indent=1)[:12000]))
    cmds = [c if isinstance(c, str) else c.get("cmd") for c in commandes_tests()]
    parts.append(section("Commandes de test du dépôt", ("\n".join(f"- `{c}`" for c in cmds) + "\nLe Bureau relance tes fichiers de test avec "
                         "elles après toi ({worktree} = la copie de travail, {main} = le dépôt principal, {tests_php}, {tests_ts}, "
                         "{files} = tes fichiers). Un fichier qu'aucune ne prend ne sera pas lancé.") if cmds else
                         "aucune réglée (impl.repos.<dépôt>.checks.tests) : tes tests ne seront pas relancés, dis comment tu les as lancés"))
    if e.get("deps"):
        parts.append(section("Dépendances", "Déjà liées dans la copie de travail : " + ", ".join(e["deps"]) + ". Lance les tests directement, sans rien installer."))
    if nav.get("etat") == "pret":
        base = nav_remplit(str(nav_conf()["base"]))
        if feat:
            parts.append(section("Scénarios d'acceptation : ce qui les rend solides",
                                 "La page ou l'élément n'existe pas encore : n'invente pas de classe CSS ni d'identifiant que le Code devrait "
                                 "deviner. Vérifie ce que voit le visiteur : un texte, un lien et sa cible, un bouton par son libellé ou son "
                                 "rôle, une adresse, un nombre d'éléments. Le Code pourra ajuster un sélecteur de ton scénario en le disant, "
                                 "jamais ce qu'il attend. Un scénario qui passe déjà (code 0) ne vérifie rien : resserre-le."))
        parts.append(section("Navigateur : le site tourne avec le code de départ",
                             "COMMENCE PAR LÀ, avant tout test : c'est la preuve la plus forte, et la seule rejouée après le correctif dans "
                             "la vraie page. Le site répond et le lanceur est en place, le Bureau vient de les vérifier : ne les contrôle "
                             "pas (ni `ls`, dont la sortie est filtrée sur cette machine et peut revenir vide ; ni `curl`, qui échoue "
                             "toujours sur le certificat local). Écris le fichier, lance la commande, lis sa sortie.\n"
                             f"Adresse : {base}. Écris un scénario par symptôme "
                             f"visible dans une page, dans `{dossier('scenario_<nom>.json')}` :\n"
                             '`{"symptome": "…", "chemin": "/la/page", "avant": "JavaScript lancé avant les scripts de la page (facultatif)", '
                             '"attente": 5, "verifie": "expression JavaScript qui rend {ok, constat}"}`\n'
                             "- `avant` joue le visiteur : attends que l'élément existe (MutationObserver), puis clique, tape, envoie les "
                             "événements, comme lui et au moment où il le fait (pendant le chargement si le ticket le dit).\n"
                             "- `verifie` rend `ok` = true quand le comportement attendu une fois le défaut corrigé est là, et `constat` = ce "
                             "que tu observes (focus, texte, nombre d'éléments), pour qu'on comprenne sans rejouer. Observe l'effet que voit "
                             "le visiteur, pas la façon de corriger.\n"
                             f"- Lance-le : `python3 {dossier('navigateur.py')} {dossier('scenario_<nom>.json')}`. Code 1 : il échoue sur ce code "
                             "(c'est le but : défaut reproduit, ou fonctionnalité pas encore là). Code 0 : il passe déjà, il ne prouve rien. "
                             "Code 2 : le scénario ne s'est pas joué (lis `erreur`).\n"
                             f"- {MAX_SCENARIOS} scénarios au plus. Le Bureau les rejoue après toi, puis après le correctif : un scénario encore "
                             "rouge renvoie le Code au travail."))
    elif nav:
        parts.append(section("Navigateur", "Indisponible pour ce passage (" + str(nav.get("pourquoi"))[:300] + ") : pas de scénario de navigateur, tests seulement."))
    if prev.get("tests"):
        parts.append(section("Tes tests du passage précédent (déjà commités : corrige-les d'après les retours, ne repars pas de zéro)",
                             "\n".join(repro_lignes())))
    out("".join(parts))


def cmd_rouge():
    rep = parse(read_stdin()) or {}
    r = {"avant": (load("repro.json") or {}).get("avant") or depart(), "mode": (load("repro.json") or {}).get("mode") or "correctif",
         "tests": [], "resume": rep.get("resume") or "",
         "cause_observee": cellule(rep.get("cause_observee") or "", 600),
         "non_reproduits": [n for n in rep.get("non_reproduits") or [] if isinstance(n, dict) and n.get("symptome")][:8]}
    tests = [t for t in rep.get("tests") or [] if isinstance(t, dict) and t.get("fichier")]
    la = [t["fichier"] for t in tests if os.path.exists(os.path.join(root(), t["fichier"]))]
    if r["mode"] != "correctif":
        tests, la = [], []  # une fonctionnalité : pas de test écrit d'avance
    if la and git("status", "--porcelain", "--", *la).strip():  # l'agent n'a pas commité : le Bureau le fait, tests seuls
        git("add", "--", *la)
        git("commit", "--no-verify", "-s", "-m", f"test: {etat().get('ticket')} reproduit le défaut avant le correctif")
    r["hors_tests"] = [f for f in git("diff", "--name-only", f"{r['avant']}..HEAD").splitlines() if f and sorte(f) != "tests"]
    t0 = time.time()
    for i, t in enumerate(tests):
        f, item = t["fichier"], {"fichier": t["fichier"], "symptome": t.get("symptome") or "", "attendu": cellule(t.get("echec") or "", 300)}
        if f not in la:
            item["etat"] = "absent"
        elif i >= MAX_TESTS or time.time() - t0 > BUDGET:
            item["etat"] = "non_lance"
        else:
            codes, txt = [], ""
            for c in commandes_tests():
                raw = c if isinstance(c, str) else c.get("cmd") or ""
                cmd, kinds = fill(c, [f])
                need = CHECK_NEEDS.findall(raw)
                if not kinds["files"] or (need and not any(kinds[k] for k in need)):
                    continue
                code, sortie = check_lance(cmd, root(), 600)
                codes.append(code)
                txt = sortie if code else txt
            item["etat"] = "non_lance" if not codes else "rouge" if any(codes) else "vert"
            if txt:
                item["sortie"] = ANSI.sub("", txt)[-700:]
        r["tests"].append(item)
    nav = (load("repro.json") or {}).get("navigateur") or {}
    if nav:
        r["navigateur"] = nav
        for sc in [s for s in rep.get("scenarios") or [] if isinstance(s, dict) and s.get("fichier")][:MAX_SCENARIOS]:
            f = dossier(os.path.basename(str(sc["fichier"])))  # dans le dossier du ticket, jamais ailleurs
            item = {"fichier": os.path.basename(f), "symptome": sc.get("symptome") or ""}
            if nav.get("etat") != "pret" or not os.path.exists(f):
                item.update(etat="invalide", constat="fichier absent" if nav.get("etat") == "pret" else "navigateur indisponible")
            else:
                code, res = nav_joue(f)
                item.update(etat=nav_etat(code, res), constat=str(res.get("constat") or res.get("erreur") or "")[:400])
            r.setdefault("scenarios", []).append(item)
        nav_lance("arrete", 120)
        r["nav"] = nav_lignes(r)
        if nav.get("etat") == "pret" and not r.get("scenarios"):  # rejeu du 2026-12-02 : site prêt, l'agent a conclu « lanceur absent » sur un ls vide
            r["nav"].append("- ⚠ le navigateur était prêt, mais aucun scénario n'a été écrit : rien ne sera rejoué dans la page")
    write_json(dossier("repro.json"), r)
    print("\n".join(repro_lignes()).replace("{" + "{", "{ {"))


def cmd_navigateur():
    """Poste Code, après verif : les scénarios reproduits sur le code de départ, rejoués sur le code corrigé (le site est
    resservi depuis la copie de travail). La sortie de verif repart complétée : un scénario encore rouge la passe à ok
    false, et tri renvoie au Code. Rien à rejouer, navigateur non réglé ou indisponible : la sortie de verif, telle quelle."""
    brut = read_stdin()
    v, r = parse(brut), load("repro.json") or {}
    joues = [s for s in r.get("scenarios") or [] if s.get("etat") == "rouge"]
    if not isinstance(v, dict) or not joues or not nav_conf():
        sys.stdout.write(brut)
        return
    pret, why = nav_demarre()
    if not pret:
        v.setdefault("sorties", []).append({"cmd": "scénarios du ticket dans le navigateur (0 token)", "saute": "navigateur indisponible : " + why})
        r["navigateur"] = {"etat": "indisponible", "pourquoi": why}
    else:
        r["navigateur"] = {"etat": "pret"}
        for s in joues:
            code, res = nav_joue(dossier(s["fichier"]))
            s.update(apres=nav_etat(code, res), constat_apres=str(res.get("constat") or res.get("erreur") or "")[:400])
        rouges = [s for s in joues if s["apres"] in ("rouge", "invalide")]  # non_joue : le site ne répondait pas, le Code n'y peut rien
        v.setdefault("sorties", []).append({
            "cmd": "scénarios du ticket dans le navigateur (0 token)", "code": 1 if rouges else 0,
            "sortie": "\n".join(f"{ {'vert': 'vert', 'non_joue': 'NON REJOUÉ'}.get(s['apres'], 'ROUGE')} · {s['symptome']} · {s['constat_apres']} (scénario : {dossier(s['fichier'])})" for s in joues)
                      + ("\nUn scénario rouge : ce que le ticket attend ne se voit pas dans la page, ou elle ne se charge plus. Corrige le code. Tu "
                         "peux ajuster un sélecteur du scénario s'il visait un élément que tu as nommé autrement, en le disant dans `resume` ; "
                         "jamais ce qu'il attend." if rouges else "")})
        v["ok"] = bool(v.get("ok", True)) and not rouges
    nav_lance("arrete", 120)
    r["nav"] = nav_lignes(r)
    write_json(dossier("repro.json"), r)
    out(v)


def liste(items):
    return "\n".join(f"- {x}" for x in items if x) or "- (rien)"


DIT = "### 💬 Ce qu'on s'est dit"  # en tête d'un commentaire de gate après une discussion (_discussion.MARQUE)


def dit_retours():
    """Le dernier retour humain, s'il vient d'une discussion du plan : son résumé, ou ses derniers messages sans résumé."""
    path = dossier("retours.md")
    txt = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    last = re.split(r"^## Retour humain ", txt, flags=re.M)[-1]
    if DIT not in last:
        return ""
    body = last.split(DIT, 1)[1]
    m = re.search(r"Résumé :\n(.*?)(?:\n\nLes \d+ derniers messages :|\Z)", body, re.S)
    out = m.group(1).strip() if m else "\n".join(body.strip().splitlines()[-2:])
    return out if len(out) <= 1500 else out[:1500].rstrip() + " […]"


def cmd_compris():
    """« ✋ Ce que j'ai compris », en tête de ta gate du plan (une seule gate avant le code, à chaque ticket) : la
    compréhension du poste Plan, ce qui est à trancher, les chemins qu'il cite et qui n'existent pas. Changements = ta
    correction repart au poste Plan puis à l'orchestrateur, autant de tours que tu veux. Essai d'DM-6550 : le cadrage avait
    compris de travers, la chaîne a filé jusqu'au code ; la gate s'ouvre donc toujours (impl.gate_cadrage n'a plus d'effet)."""
    r = load("cadrage.json") or {}
    c = r.get("resultat") or {}
    qs = [q for q in c.get("questions") or [] if isinstance(q, dict) and q.get("question")]
    absents = (r.get("critique") or {}).get("absents") if isinstance(r.get("critique"), dict) else None
    parts = []
    dit = dit_retours()
    if dit:
        parts.append("**💬 Ce qu'on s'est dit** (ta discussion du plan, repartie avec ta décision : vérifie que c'est bien retenu)\n" + dit)
    if c.get("concerne") is False:
        parts.append(f"**🚫 Rien à faire dans {etat().get('repo')} ?** {c.get('hors_perimetre') or '(sans raison)'}\n"
                     "Rejeter : ce bureau s'arrête sans PR. Approuver : on continue quand même.")
    parts.append("**🎯 Compréhension**\n" + (c.get("comprehension") or c.get("resume") or "(absente)"))
    rep = repro_lignes()
    if rep:  # un correctif : ce que les tests écrits avant le code ont reproduit (chaine_repro.py rouge)
        cause = (load("repro.json") or {}).get("cause_observee")
        feat = (load("repro.json") or {}).get("mode") == "fonctionnalite"
        parts.append(("**🧪 Scénarios d'acceptation** (écrits avant le code, joués dans le navigateur sur le site d'aujourd'hui)\n" if feat else
                      "**🧪 Reproduction** (tests écrits avant le correctif, lancés sur le code d'aujourd'hui)\n") + "\n".join(rep)
                     + (f"\nCause observée : {cause}" if cause else ""))
    if c.get("inclus") or c.get("exclus"):
        parts.append("**📦 Inclus**\n" + liste(c.get("inclus") or []) + "\n\n**🚧 Exclus**\n" + liste(c.get("exclus") or []))
    parts.append("**✅ Critères d'acceptation**\n" + liste(c.get("criteres_acceptation") or []))
    if qs:
        bloq = [q for q in qs if q.get("bloquante")]
        parts.append(f"**❓ À trancher** ({len(bloq)} bloquante{'s' if len(bloq) > 1 else ''})\n" + "\n".join(
            f"{i}. {'(bloquante) ' if q.get('bloquante') else ''}{q.get('question')}"
            + (f"\n   Hypothèse si pas de réponse : {q['hypothese']}" if q.get("hypothese") else "") for i, q in enumerate(qs, 1)))
    if absents:
        parts.append("**⚠️ Chemins cités introuvables** (l'orchestrateur les a vus)\n" + liste(absents[:10]))
    print("\n\n".join(parts))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    simple = {"repro": cmd_repro, "rouge": cmd_rouge, "navigateur": cmd_navigateur, "compris": cmd_compris}
    if cmd in simple:
        return simple[cmd]()
    sys.exit(f"sous-commande inconnue : {cmd!r}")


if __name__ == "__main__":
    try:
        main(sys.argv)
    finally:  # même en sortie 5 ou en erreur : la reprise relit le dossier dans le cache
        try:
            sauve()
        except OSError:
            pass
