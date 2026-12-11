"""Têtes des agents pour le Bureau de poche, telles que les dessine la page : la page de l'installation est chargée dans
Chrome sans écran, chaque agent y est dessiné de face dans une petite toile (planche fournie ou recette, retouches
d'avatar, tenue de son métier, casque de chantier, chapeau du thème), puis découpé tête et épaules (32 px).

  .venv/bin/python tools/poche_tetes.py            # écrit ~/.cache/pixel-bureau/poche-tetes.json, {clé: PNG en base64}
  .venv/bin/python tools/poche_tetes.py --check    # affiche les clés obtenues, sans rien écrire

Lancé par tools/upgrade.py avant la publication, si le Bureau de poche est réglé ; tools/templates.py met ce fichier
dans la config du cron poche (poche_heads), qui envoie chaque tête à l'appli avec le catalogue. Sans Chrome ni
websocket-client, ou en cas d'échec, l'appli garde les têtes du dépôt (poche/avatars, recettes communes).
"""
import base64, json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble, poche_icone  # noqa: E402

CACHE = os.path.join(os.path.expanduser("~"), ".cache", "pixel-bureau", "poche-tetes.json")
PORT = 9341
# dans la page : chaque agent de la config, de face au repos, dessiné par drawChar0 (sa planche, sans halo ni hologramme)
# puis sa tenue (mtKit) ou son casque de chantier (drawGear), comme drawChar ; ctx est remplacé le temps du dessin
JS = r"""(async()=>{
  const wait=ms=>new Promise(r=>setTimeout(r,ms)), keys=(CFG.agents||[]).map(a=>a.key);
  // et les personnages des gates sans agent (_poche.GUESTS) : le facteur, le marchand de sable, le boss (« g:… »)
  const guests=()=>[['g:facteur',byKey.g_facteur||{key:'g:facteur',sprite:'facteur'}],['g:marchand',byKey.g_marchand||{key:'g:marchand',sprite:'marchand'}],
    ['g:boss',byKey[OWNER]]].filter(([,c])=>c&&SPR[c.sprite]!==undefined||c&&RECIPES[c.sprite]);
  const list=()=>keys.map(k=>byKey[k]).filter(Boolean);
  for(let i=0;i<80&&!(list().length&&[...list(),...guests().map(x=>x[1])].every(c=>ready(spriteOf(c))));i++)await wait(250);
  const out={}, old=ctx, oldSel=sel;
  for(const [k,c] of [...list().map(c=>[c.key,c]),...guests()]){
    const cv=document.createElement('canvas');cv.width=cv.height=64;const g=cv.getContext('2d');g.imageSmoothingEnabled=false;
    const save={pos:c.pos,dir:c.dir,pose:c.pose,moving:c.moving,_st:c._st,tile:c.tile};
    Object.assign(c,{pos:{x:32,y:60},dir:'down',pose:'stand',moving:false,_st:{st:'idle'},tile:null});
    ctx=g;sel=null;
    try{
      const img=spriteOf(c);
      if(ready(img))g.drawImage(img,0,128,64,64,c.sprite==='boss_sax'?-5:0,0,64,64);
      const m=METIERS[c.metier];
      if(m)mtKit(c,m);
      else if(typeof drawGear==='function'){const gr=c.gear!==undefined?c.gear:typeof atIsLauncher==='function'&&atIsLauncher(c)?'chantier':null;if(gr)drawGear(c,gr);}
      out[k]=cv.toDataURL('image/png').split(',')[1];
    }catch(e){out[k]=null;}
    finally{ctx=old;sel=oldSel;Object.assign(c,save);}
  }
  return JSON.stringify(out);
})()"""


def chrome_heads(html, wait=4.0):
    """{clé: base64 de la case 64 px de face} depuis la page dans Chrome sans écran ; {} si Chrome manque ou échoue."""
    try:
        import websocket
    except ImportError:
        return {}
    import smoke
    if not smoke.free_port(PORT):
        return {}
    tmp = tempfile.mkdtemp(prefix="bureau-tetes-")
    page = os.path.join(tmp, "office.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(html)
    try:
        proc = subprocess.Popen([smoke.CHROME, *smoke.CHROME_ARGS, "--headless=new", "--mute-audio", "--disable-gpu", "--no-first-run",
                                 "--no-default-browser-check", f"--remote-debugging-port={PORT}", f"--user-data-dir={tmp}/profil",
                                 "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return {}
    try:
        tab = smoke.wait_tab(PORT)
        if not tab:
            return {}
        ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
        n = [0]

        def call(method, **params):
            n[0] += 1
            ws.send(json.dumps({"id": n[0], "method": method, "params": params}))
            while True:
                m = json.loads(ws.recv())
                if m.get("id") == n[0]:
                    return m.get("result", m.get("error")) or {}
        call("Runtime.enable")
        call("Page.navigate", url="file://" + page)
        time.sleep(wait)
        r = call("Runtime.evaluate", expression=JS, returnByValue=True, awaitPromise=True)
        value = (r.get("result") or {}).get("value")
        return {k: v for k, v in json.loads(value).items() if v} if value else {}
    except (OSError, ValueError, KeyError):
        return {}
    finally:
        proc.terminate()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()
        subprocess.run(["rm", "-rf", tmp], check=False)


def heads(cfg=None):
    """Les têtes (36 × 36 : coiffe, tête et épaules) de chaque agent de l'installation, en base64."""
    from PIL import Image
    import io
    html = assemble.build(demo=True, cfg=cfg)  # démo : la page démarre sans Kronn ; les agents sont ceux de la config
    out = {}
    for k, b in chrome_heads(html).items():
        cell = Image.open(io.BytesIO(base64.b64decode(b))).convert("RGBA")
        head = cell.crop((14, 4, 50, 40))  # tête, coiffe et épaules
        px = list(head.getdata())
        try:  # PNG à palette (poche_icone.encode) : deux fois plus petit, le catalogue tient en moins de messages
            png = poche_icone.encode([px[y * 36:(y + 1) * 36] for y in range(36)])
        except AssertionError:  # plus de 256 couleurs
            buf = io.BytesIO()
            head.save(buf, "PNG", optimize=True)
            png = buf.getvalue()
        out[k] = base64.b64encode(png).decode()
    return out


def refresh(cfg=None):
    """Recalcule les têtes et les écrit dans CACHE (rien n'est écrit si aucune n'a été obtenue) ; le nombre de têtes."""
    h = heads(cfg)
    if h:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(h, f)
    return len(h)


def cached():
    """Les têtes écrites par refresh, {} sans fichier lisible."""
    try:
        with open(CACHE, encoding="utf-8") as f:
            d = json.load(f)
        return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


if __name__ == "__main__":
    args = sys.argv[1:]
    conf = None
    if "--config" in args:
        with open(args[args.index("--config") + 1], encoding="utf-8") as f:
            conf = json.load(f)
    if "--check" in args:
        print(sorted(heads(conf)))
    else:
        print(f"têtes du Bureau de poche : {refresh(conf)} dans {CACHE}")
