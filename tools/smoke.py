"""Contrôle de fumée de la page assemblée (ne publie rien).

    python3 tools/smoke.py                       # installation de démonstration -> dist/office.html + contrôles statiques
    python3 tools/smoke.py --chrome              # + chargement dans Chrome headless : aucune exception JS
    python3 tools/smoke.py --chrome --shot dist/map.png --js "setMode('pause');T=DAY0+11*3600e3;needTeleport=true;"
    python3 tools/smoke.py --html dist/autre.html --chrome   # contrôler un fichier déjà assemblé
    python3 tools/smoke.py --team ~/Sites/bureau-monequipe --chrome   # la démo avec un autre pack d'équipe (sa CI)

Contrôles : taille de la page publiée (sans démo) < 24 Mio (garde-fou de Kronn) (et, en local, celle de ta config : bureau.config.json), chaque <script> (hors kronn-action) se parse (node, new Function),
les 21 blocs kronn-action du squelette sont présents à l'identique (ids de workflows remplacés), leur JSON est valide,
plus aucun marqueur __X__ ni /*__STYLES__*/ /*__SCRIPTS__*/ ne traîne.
--chrome : la page seule, puis la même page dans le cadre de Kronn (iframe sandbox="allow-scripts", sa CSP) : démarrage,
aucune erreur, rien de bloqué par la CSP, ajout d'une todo par ＋ et par Entrée.
--chrome demande websocket-client (`.venv/bin/pip install websocket-client`) ; Chrome est lancé muet
(--mute-audio), sur un profil jetable, puis arrêté.
"""
import argparse, base64, json, os, re, shutil, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble  # noqa: E402

LIMIT = assemble.KRONN_LIMIT
WARN = assemble.KRONN_WARN  # seuil d'alerte, en part de LIMIT
# Chrome : BUREAU_CHROME, sinon le premier trouvé (macOS, puis Linux, comme workflows/pages_snapshot.py) ;
# BUREAU_CHROME_ARGS = options en plus (CI Linux : --no-sandbox)
CHROMES = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           "/Applications/Chromium.app/Contents/MacOS/Chromium", "google-chrome", "chromium", "chromium-browser")
CHROME = os.environ.get("BUREAU_CHROME") or next((shutil.which(c) or c for c in CHROMES if os.path.isfile(c) or shutil.which(c)), CHROMES[0])
CHROME_ARGS = os.environ.get("BUREAU_CHROME_ARGS", "").split()
ACTION_RE = re.compile(r'<script type="application/kronn-action" data-action-id="[^"]+">.*?</script>', re.S)
SCRIPT_RE = re.compile(r"<script([^>]*)>(.*?)</script>", re.S)
fails = []
# la Live Page telle que Kronn la sert : iframe sandbox="allow-scripts" (sans allow-forms ni allow-same-origin), CSP en
# <meta> juste après <head> (Kronn frontend/src/lib/live-page-sandbox.ts, LIVE_PAGE_CSP et buildSandboxDocument)
KRONN_CSP = ("default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; "
             "font-src data:; media-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
# sonde posée avant la page : erreurs, rejets de promesse, console.error, violations de la CSP (réseau, formulaire,
# image externe…) ; puis, la page démarrée, un parcours qui écrit (ajout d'une todo par « ＋ » et par Entrée : le bug du
# <form> bloqué, #110), puis le digicode des Combles (localStorage refusé dans le cadre) ; le tout renvoyé au parent par postMessage (le cadre sandboxé est d'une autre origine)
SANDBOX_PROBE = """<script>(()=>{const out={errors:[],csp:[]};const P=m=>out.errors.push(String(m).slice(0,300));
addEventListener('error',e=>P(e.message||e.type));addEventListener('unhandledrejection',e=>P('rejet : '+(e.reason&&e.reason.message||e.reason)));
document.addEventListener('securitypolicyviolation',e=>out.csp.push(e.violatedDirective+' '+(e.blockedURI||'')));
const ce=console.error;console.error=(...a)=>{P('console.error '+a.join(' '));ce.apply(console,a);};
addEventListener('load',()=>setTimeout(()=>{try{
 out.chars=typeof chars!=='undefined'?chars.length:-1;
 if(typeof openTodos==='function'&&typeof todoRect==='function'&&todoRect()){
  ACTIONS.todo=true;openTodos();const r=document.querySelector('.td-add');
  if(r){const i=r.querySelector('input');i.value='Essai sandbox ＋';r.querySelector('button').click();
   const j=document.querySelector('.td-add input');j.value='Essai sandbox Entrée';j.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
   out.todos=TD_PEND.filter(o=>o.op==='add').map(o=>o.title);}
  closeDialog();}
 if(typeof digiPress==='function'&&digiRect()){digiOpen();for(const k of 'UUDDLRLRBA')digiPress(k);DIGI.ok=0;digiClose();
  setFloor(CB_FLOOR);out.combles=FLOOR;comblesForget();}
 if(typeof UNI!=='undefined'){ // chaque univers posé, tous les étages dessinés, puis retiré : le fond du RDC revient au pixel près
  setFloor(0);const fond=()=>g.canvas.toDataURL(),avant=(UNI.set(''),buildBg(),fond());out.univers={};
  for(const id in UNI.liste){UNI.set(id);const pose=fond();heShotAll();for(const f of floorsOn()){setFloor(f);HE_DRAW[f](performance.now());}
   setFloor(0);UNI.set('');out.univers[id]=pose!==avant&&fond()===avant;}}
}catch(e){P('parcours : '+e.message);}
parent.postMessage(JSON.stringify(out),'*');},%d));})()</script>"""


def sandbox_doc(html, wait_ms):
    """Le document que Kronn charge dans son iframe : CSP et sonde juste après <head>, comme buildSandboxDocument."""
    import html as _h
    m = re.search(r"<head(?:\s[^>]*)?>", html, re.I)
    inj = f'<meta http-equiv="Content-Security-Policy" content="{KRONN_CSP}">' + SANDBOX_PROBE % wait_ms
    doc = html[:m.end()] + inj + html[m.end():] if m else inj + html
    return ('<script>window.R=null;addEventListener("message",e=>{window.R=e.data;});</script>'
            '<iframe sandbox="allow-scripts" style="width:1400px;height:1000px;border:0" srcdoc="' + _h.escape(doc, quote=True) + '"></iframe>')


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


def weights(w):
    """Poids de chaque bloc de la page (KT-28), du plus lourd au plus léger, en Ko."""
    print("     poids :", " · ".join(f"{k} {v / 1000:.0f} Ko" for k, v in sorted(w.items(), key=lambda x: -x[1]) if v))


def static_checks(html, cfg=None, published=None):
    """published : taille de la page telle que publiée (sans démo) quand html est l'aperçu avec la démo ; la limite de Kronn
    ne vaut que pour la page publiée (docs/decisions.md)."""
    size = published if published is not None else len(html.encode())
    check(size < LIMIT, f"taille {'publiée ' if published is not None else ''}{size} octets < {LIMIT}")
    if size >= LIMIT * WARN:  # KT-28 : prévenu avant d'être bloqué (Kronn refuse la page au-delà de LIMIT)
        print(f"ALERTE taille : {size * 100 // LIMIT} % de la limite Kronn, alléger la page (docs/tech-debt, KT-28)")
    # blocs kronn-action attendus : ceux du squelette, ids de workflows remplacés comme à l'assemblage
    tpl = Path(os.path.join(ROOT, "page", "office_template.html")).read_text()
    c = assemble.config() if cfg is None else cfg
    acts = assemble.action_ids(c)  # comme build() dans assemble.py
    expected, total = [], 0
    for b in ACTION_RE.findall(tpl):
        total += 1
        key, mark = assemble.ACTIONS[re.search(r'data-action-id="([^"]+)"', b).group(1)]
        if acts.get(key):  # bouton sans workflow configuré : bloc retiré à l'assemblage
            expected.append(assemble.action_block(b, c))
    found = ACTION_RE.findall(html)
    check(total == 31, f"{total} blocs kronn-action dans le squelette (attendu 31)")
    check(found == expected, f"blocs kronn-action attendus présents à l'identique ({len(expected)} configurés)")
    for b in found:
        body = b.split(">", 1)[1].rsplit("</script>", 1)[0]
        try:
            json.loads(body)
            check(True, "JSON kronn-action " + re.search(r'data-action-id="([^"]+)"', b).group(1))
        except ValueError as e:
            check(False, f"JSON kronn-action invalide : {e}")
    left = sorted(set(re.findall(r"__(?:SPRITES|LAYERS|CAST|MUSIC|SNAP|TEAM|ROSTER|CONFIG|OWNER|DEMO|ACTIONS|AVATAR_WF|GATE_WF|RELAUNCH_WF|ASK_QP)__|/\*__(?:STYLES|SCRIPTS)__\*/", html)))
    check(not left, "aucun marqueur restant" + (f" : {left}" if left else ""))
    scripts = [(a, s) for a, s in SCRIPT_RE.findall(html) if "kronn-action" not in a]
    check(len(scripts) == 1, f"{len(scripts)} <script> exécutable(s) (attendu 1)")
    for i, (_, js) in enumerate(scripts):
        r = subprocess.run(["node", "-e", "new Function(require('fs').readFileSync(0,'utf8'))"],
                           input=js, capture_output=True, text=True)
        check(r.returncode == 0, f"<script> #{i + 1} se parse ({len(js)} caractères)" + (f" : {r.stderr.strip()[-400:]}" if r.returncode else ""))


def free_port(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


TAB_WAIT = 30  # s : sur un runner de CI chargé, Chrome met parfois plus de 10 s à exposer son onglet


def wait_tab(port, wait=TAB_WAIT):
    """Premier onglet « page » de Chrome (protocole DevTools), ou None s'il n'apparaît pas à temps."""
    end = time.time() + wait
    while time.time() < end:
        try:
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2))
            tab = next((t for t in tabs if t.get("type") == "page" and t.get("webSocketDebuggerUrl")), None)
            if tab:
                return tab
        except (OSError, ValueError):
            pass
        time.sleep(0.2)
    return None


# lisibilité (audit UX 2.3) : le minimum de tests/lisibilite.test.js (12 px, au RDC comme aux étages) suppose cette échelle du
# plan à 1440 × 900, panneau ouvert ; un plan qui rétrécit le rendrait faux. Les étages font 40 cases de large comme le RDC
SCALE_JS = ("(async()=>{const o={},w=ms=>new Promise(r=>setTimeout(r,ms));for(const f of [0,-1,1,2,3]){setFloor(f);if(FLOOR!==f)continue;"
            "await w(300);const c=document.getElementById('cv');o[f]=c.getBoundingClientRect().width/c.width;}setFloor(0);return JSON.stringify(o);})()")


def lisi_checks(call, width, height):
    L = json.loads(Path(ROOT, "tests", "fixtures", "lisibilite.json").read_text())
    (fw, fh), ref = L["fenetre"], L["echelle"]
    call("Emulation.setDeviceMetricsOverride", width=fw, height=fh, deviceScaleFactor=1, mobile=False)
    time.sleep(0.5)
    r = call("Runtime.evaluate", returnByValue=True, awaitPromise=True, expression=SCALE_JS)
    got = json.loads((r.get("result") or {}).get("value") or "{}")
    for f, k in got.items():
        check(k >= ref - 0.001, f"plan {'du RDC' if f == '0' else 'de l’étage ' + f} à {fw} × {fh} : ×{k:.3f} (au moins ×{ref})")
    check("0" in got, "échelles du plan mesurées")
    call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)


def chrome_checks(path, port, user_dir, js, shot, wait, width, height):
    try:
        import websocket
    except ImportError:
        check(False, "websocket-client manquant (pip install websocket-client) : contrôle Chrome impossible")
        return
    if not free_port(port):
        check(False, f"port {port} déjà occupé : choisir --port")
        return
    own_dir = user_dir is None
    user_dir = user_dir or tempfile.mkdtemp(prefix="bureau-smoke-")
    os.makedirs(user_dir, exist_ok=True)
    proc = subprocess.Popen([CHROME, *CHROME_ARGS, "--headless=new", "--mute-audio", "--disable-gpu", "--no-first-run",
                             "--no-default-browser-check", f"--remote-debugging-port={port}",
                             f"--user-data-dir={user_dir}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        tab = wait_tab(port)
        if not tab:
            check(False, f"Chrome n'a pas ouvert d'onglet en {TAB_WAIT} s ({CHROME})")
            return
        ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
        n, events = [0], []

        def call(method, **params):
            n[0] += 1
            ws.send(json.dumps({"id": n[0], "method": method, "params": params}))
            while True:
                m = json.loads(ws.recv())
                if "method" in m:
                    events.append(m)
                if m.get("id") == n[0]:
                    return m.get("result", m.get("error"))

        call("Runtime.enable")
        call("Log.enable")
        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
        call("Page.navigate", url="file://" + os.path.abspath(path))
        time.sleep(wait)
        r = call("Runtime.evaluate", returnByValue=True,
                 expression="JSON.stringify({chars:chars.length,data:!!DATA,mode,T})")
        info = (r.get("result") or {}).get("value")
        check(bool(info) and json.loads(info)["chars"] > 0, f"page démarrée : {info}")
        if js:
            r = call("Runtime.evaluate", expression=js, returnByValue=True, awaitPromise=True)
            check("exceptionDetails" not in r, "JS de test exécuté" + (f" : {json.dumps(r)[:300]}" if "exceptionDetails" in r else ""))
            time.sleep(1.5)
        if shot:
            data = call("Page.captureScreenshot", format="png", captureBeyondViewport=True)["data"]
            os.makedirs(os.path.dirname(os.path.abspath(shot)), exist_ok=True)
            Path(shot).write_bytes(base64.b64decode(data))
            print("     capture :", shot)
        lisi_checks(call, width, height)
        call("Runtime.evaluate", expression="0")  # vide la file d'événements
        exc = [e["params"]["exceptionDetails"] for e in events if e.get("method") == "Runtime.exceptionThrown"]
        errs = [e["params"] for e in events if e.get("method") == "Runtime.consoleAPICalled" and e["params"]["type"] == "error"]
        for x in exc:
            print("     EXC", json.dumps(x)[:500])
        for x in errs:
            print("     console.error", [a.get("value", a.get("description")) for a in x["args"]][:3])
        check(not exc, f"aucune exception JS ({len(exc)})")
        check(not errs, f"aucun console.error ({len(errs)})")
        # la même page dans le cadre de Kronn : sandbox allow-scripts et sa CSP (formulaires, réseau, images externes)
        host = os.path.join(os.path.dirname(os.path.abspath(path)), "sandbox-" + os.path.basename(path))
        Path(host).write_text(sandbox_doc(Path(path).read_text(), int(wait * 1000)))
        call("Page.navigate", url="file://" + host)
        got = None
        for _ in range(int(wait * 4) + 60):
            time.sleep(0.25)
            got = (call("Runtime.evaluate", expression="window.R", returnByValue=True).get("result") or {}).get("value")
            if got:
                break
        res = json.loads(got) if got else None
        check(bool(res) and res.get("chars", 0) > 0, "sandbox Kronn : page démarrée" + (f" ({res.get('chars')} personnages)" if res else " : pas de réponse du cadre"))
        if res:
            for x in res["errors"]:
                print("     sandbox", x)
            check(not res["errors"], f"sandbox Kronn : aucune erreur JS ({len(res['errors'])})")
            check(not res["csp"], "sandbox Kronn : rien de bloqué par la CSP" + (f" : {res['csp'][:5]}" if res["csp"] else ""))
            if "univers" in res:  # 88-univers.js : poser puis retirer un univers, sans recharger la page
                check(res["univers"] and all(res["univers"].values()), f"sandbox Kronn : univers posé puis retiré, le Bureau intact ({res['univers']})")
            if "todos" in res:
                check(len(res["todos"]) == 2, f"sandbox Kronn : Mes todos, ajout par ＋ et par Entrée ({res['todos']})")
            if "combles" in res:  # sans localStorage dans le cadre : le bon code ouvre quand même l'étage secret (68-combles.js)
                check(res["combles"] == 4, f"sandbox Kronn : le digicode ouvre les Combles (étage {res['combles']})")
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        if own_dir:
            shutil.rmtree(user_dir, ignore_errors=True)


# installation neuve : pas de profil d'équipe, la personne qui installe est gardée dans sa config locale
NEW_TEAM = {"owner": "p_pam", "people": [{"key": "p_pam", "name": "Pam", "role": "Développeur", "person": "Pam Beesly"}]}


def team_config(team):
    """Démo avec une autre équipe (--team) : un id de teams/ ou le chemin d'un pack (relatif au dossier courant), sans
    l'équipe de démo de la config ; boss = première personne de l'équipe, thème = celui de ses réglages."""
    cfg = {**assemble.demo_config(), "people": [],
           "team": os.path.abspath(os.path.expanduser(team)) if assemble.is_pack(team) else team}
    if not assemble.team_dir(cfg):
        raise ValueError(f"équipe introuvable : {team}")
    cfg["owner"] = next((p["key"] for p in assemble.roster(cfg)), None)
    cfg["ui"] = assemble.defaults(cfg).get("ui") or {}
    return cfg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--html", help="fichier déjà assemblé à contrôler (sinon : assemble dist/office.html)")
    ap.add_argument("--chrome", action="store_true", help="charger la page dans Chrome headless")
    ap.add_argument("--port", type=int, default=9334, help="port de débogage Chrome (défaut 9334)")
    ap.add_argument("--user-data-dir", help="profil Chrome (défaut : dossier temporaire supprimé à la fin)")
    ap.add_argument("--js", default="", help="JS exécuté dans la page avant la capture")
    ap.add_argument("--shot", help="capture PNG")
    ap.add_argument("--wait", type=float, default=3.0, help="secondes d'attente après le chargement")
    ap.add_argument("--size", default="1400x1400", help="fenêtre LxH")
    ap.add_argument("--empty", action="store_true", help="page d'une installation neuve : équipe neuve (la seule personne qui "
                    "installe), plan type, sans démo ni boutons")
    ap.add_argument("--team", help="la démo avec cette équipe : id de teams/ ou chemin d'un pack d'équipe")
    a = ap.parse_args()
    if a.html:
        path = a.html
        html = Path(path).read_text()
    cfg = NEW_TEAM if a.empty else team_config(a.team) if a.team else assemble.demo_config()
    if not a.html:
        html = assemble.build(demo=not a.empty, cfg=cfg)
        path = os.path.join(ROOT, "dist", "office_empty.html" if a.empty else "office_team.html" if a.team else "office.html")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Path(path).write_text(html)
        print("     assemblé :", path)
        weights(assemble.weights(cfg, demo=not a.empty))
    # la limite vaut pour la page publiée (sans démo) : l'aperçu avec la démo d'un pack peut la dépasser
    static_checks(html, cfg, None if a.html or a.empty else len(assemble.build(demo=False, cfg=cfg).encode()))
    real = os.path.join(ROOT, "bureau.config.json")
    if not (a.html or a.empty or a.team) and os.path.exists(real):  # en local : la page que publish.py enverrait vraiment
        size = len(assemble.build(demo=False).encode())
        check(size < LIMIT, f"taille publiée avec ta config ({os.path.relpath(real, ROOT)}) : {size} octets, "
                            f"{size * 100 // LIMIT} % de la limite ({LIMIT - size} de marge)")
    if a.chrome or a.shot:
        w, h = (int(x) for x in a.size.split("x"))
        chrome_checks(path, a.port, a.user_data_dir, a.js, a.shot, a.wait, w, h)
    print("SMOKE", "KO : " + "; ".join(fails) if fails else "OK")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
