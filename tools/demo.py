"""La démo publique guidée : la vraie page, une équipe fictive et la visite de DM-7305 en huit étapes -> dist/demo.html.

    python3 tools/demo.py                    # assemble dist/demo.html (ne publie rien)
    .venv/bin/python tools/demo.py --chrome  # + la visite jouée au clic dans Chrome headless, sur trois tailles d'écran

Tout vit dans demo/ : config.json (installation inventée), equipe/ (pack d'équipe), textes.json (exemples de page/src
renommés), visite.js et visite.css. Rien de demo/ n'entre dans la page d'une installation (tests/test_demo.py).
"""
import argparse, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import assemble  # noqa: E402

DEMO = os.path.join(ROOT, "demo")
OUT = os.path.join(ROOT, "dist", "demo.html")
TICKET = "DM-7305"
# planches des personnages de films, absents de la démo : ni invités, ni Balrog (scenes.balrog), ni tour de l'Œil
SPRITES_OFF = {"ackbar", "balrog_poses", "mage", "nazgul_vol", "palpatine", "palpatine_cast", "yoda"}


def lit(*parts):
    return Path(os.path.join(DEMO, *parts)).read_text()


def config():
    return json.loads(lit("config.json"))


def textes(t):
    """Les textes d'exemple de la page, renommés d'après demo/textes.json (mots entiers, le plus long d'abord)."""
    m = {k: v for k, v in json.loads(lit("textes.json")).items() if k != "_doc"}
    rx = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(m, key=len, reverse=True))) + r")(?!\w)")
    return rx.sub(lambda x: m[x.group(1)], t)


def equipe():
    """L'instantané d'équipe de la démo, allégé : DM-7305 à faire, le reste du sprint en toile de fond, rien qui
    déclenche une autre scène (retours de revue, réouvertures, mises en prod du jour)."""
    t = json.loads(textes(Path(assemble.p("data", "team_snapshot.json")).read_text()))
    for p in t["people"]:
        cats, keep = set(), []
        for x in p["tickets"]:
            if x["cat"] not in cats and len(keep) < 2:
                cats.add(x["cat"])
                keep.append(x)
        p["tickets"], keys = keep, {x["key"] for x in keep}
        p["prs"] = [x for x in p.get("prs", []) if x.get("review") != "changes" and set(x.get("keys") or []) & keys][:1]
    salome = next(p for p in t["people"] if p["name"] == "Salomé Ricard")
    salome["tickets"] = [{"key": TICKET, "summary": "[Pied de page] Lien « Gérer mon consentement »", "status": "À faire", "cat": "todo",
                          "points": 3.0, "type": "Story", "prio": "High", "rank": 0, "updated": "2026-10-01T09:30:00.000+0200"}] \
        + [x for x in salome["tickets"] if x["cat"] == "done"][:1]
    for k in ("events", "new_tickets", "other_prs", "merged_today", "unassigned", "meps"):
        t[k] = []
    return t


def bureau():
    """L'instantané des runs, sans panne : un workflow qui a échoué dans la journée n'y est pas."""
    o = json.loads(textes(Path(assemble.p("data", "office_snapshot.json")).read_text()))
    ko = {r["wf"] for r in o["runs"] if r["status"] not in ("Success", "Running")}
    o["runs"] = [r for r in o["runs"] if r["status"] == "Success" and r["wf"] not in ko]
    o["discussions"] = []
    return o


def recettes(cfg):
    """Les recettes d'avatars, sans celles des personnages de la démo des tests (p_*, g_* et le casting par défaut)."""
    mine = json.loads(lit("equipe", "cast.json"))
    fixture = assemble.demo_config()
    old = {x["key"] for k in ("people", "guests", "agents") for x in fixture[k]} \
        | {a["key"] for a in json.loads(Path(assemble.p("team", "agents.json")).read_text())["agents"]}
    return {k: v for k, v in assemble.recipes(cfg).items() if k in mine or k not in old}


SITE = "https://barberemi.github.io/pixel-bureau/"
TITRE, RESUME = "Le Bureau : la démo", "Tes agents IA travaillent. Tu vois tout. Tu décides. Une équipe fictive, un ticket, huit étapes jusqu'à la prod."


def partage(html):
    """Ce que montre un lien partagé (Slack, Teams, réseaux) : titre, résumé et image, dans le <head>."""
    tags = [f'<meta name="description" content="{RESUME}">', '<meta name="twitter:card" content="summary_large_image">']
    tags += [f'<meta property="og:{k}" content="{v}">' for k, v in (
        ("type", "website"), ("locale", "fr_FR"), ("title", TITRE), ("description", RESUME), ("url", SITE + "demo/"), ("image", SITE + "partage.png"),
        ("image:width", 1280), ("image:height", 640), ("image:alt", "Le Bureau en pixel art : le bureau du boss et les agents à leur poste"))]
    tete, reste = html.split("</title>", 1)
    return f"{tete[:tete.rindex('<title>')]}<title>{TITRE}</title>\n" + "\n".join(tags) + reste


def build():
    cfg = config()
    plan = json.loads(Path(assemble.p(assemble.layout_path(cfg))).read_text())
    plan["objects"].pop("oeil", None)  # ni tour de l'Œil ni messager
    tight = assemble.tight
    return partage(assemble.build(demo=True, cfg=cfg, visite={
        "css": lit("visite.css"), "js": lit("visite.js"), "textes": textes,
        "vals": {"__TEAM__": assemble.to_second(tight(equipe())), "__SNAP__": assemble.to_second(tight(bureau())),
                 "__CAST__": tight(recettes(cfg)), "__LAYOUT__": tight(plan),
                 "__SPRITES__": tight({k: v for k, v in assemble.sprites(cfg).items() if k not in SPRITES_OFF})}}))


# ---------- la visite jouée dans Chrome ----------
SCREENS = {"bureau": (1440, 900), "petit": (1280, 680), "tel": (390, 844)}
VALIDER, CONTINUER = "[data-visite=valider]", "[data-vz=next]"
CLICS = [CONTINUER, f'[data-hkt="{TICKET}"]', VALIDER, CONTINUER, VALIDER, '[data-kronn-action="bureau-mep"]', VALIDER, CONTINUER]
ETAT = """(()=>{const v=document.getElementById('vz'),c=document.getElementById('vz-sp');if(!v||!c||VISITE.i<0)return JSON.stringify({i:VISITE.i,fini:!v&&!c});
 const s=V_STEPS[VISITE.i],b=vBoite(v),r=vCible(s);if(!r||document.body.classList.contains('vz-att'))return JSON.stringify({i:VISITE.i,att:true});
 // la cible se voit : au centre et près des quatre coins, rien d'autre n'est posé dessus
 const e=vEl(s)||document.getElementById('cv'),q=s.clic?vBoite(e):r,pts=[[.5,.5],[.1,.1],[.9,.1],[.1,.9],[.9,.9]].map(([x,y])=>document.elementFromPoint(q.left+q.width*x,q.top+q.height*y)),dessus=pts.filter(p=>!e.contains(p)).map(p=>p?p.id||p.className||p.tagName:'dehors');
 return JSON.stringify({i:VISITE.i,dessus,jargon:(document.body.innerText.match(/gate_\\w+/g)||[]),texte:v.querySelector('p').textContent,titre:v.querySelector('h2').textContent,cache:Math.round(vSur(b,r)/(r.width*r.height)*100),
  evite:!vTel()&&vEvite(s).some(e=>vSur(b,e)>0),loin:!vTel()&&Math.max(r.left-b.left-b.width,b.left-r.left-r.width,r.top-b.top-b.height,b.top-r.top-r.height)>400,dehors:b.left<0||b.top<0||b.left+b.width>innerWidth||b.top+b.height>innerHeight});})()"""
# les images de la 1re seconde après un changement d'étape : la bulle change une fois, d'un coup, et le voile reste
BOUGE = """new Promise(ok=>{const L=[],t0=performance.now(),f=()=>{const v=document.getElementById('vz'),c=document.getElementById('vz-sp');
 L.push(v&&c&&getComputedStyle(c).display!=='none'?[VISITE.i,v.style.left,v.style.top,v.querySelector('h2')?.textContent].join('|').replace(/^\\d+\\|/,''):'-');
 if(performance.now()-t0<1000)requestAnimationFrame(f);else ok(JSON.stringify(L.filter((x,i)=>x!==L[i-1])));};f();})"""


def promenade(nom, ev, clic1, ok, shot):
    """La page rendue au visiteur : l'heure avance, chaque étage, la galerie des scènes et les fenêtres s'ouvrent au clic."""
    def attend(x, s=8):
        fin = time.time() + s
        while not (v := ev(x)) and time.time() < fin:
            time.sleep(0.04)
        return v

    erreurs = lambda: json.loads(ev("JSON.stringify(__e.splice(0))"))  # noqa: E731
    # le médaillon passe devant tout ; son × fermerait aussi le panneau ouvert (hudOutside) : on le ferme sans clic
    loupe = lambda: ev("LOUPE.cur&&loupeHide()")  # noqa: E731

    def clic(q, s=8):
        """Le clic attend que sa cible soit dégagée : la loupe s'ouvre quand elle veut, l'hyperespace couvre tout un instant."""
        fin = time.time() + s
        while not (fait := clic1(q)) and time.time() < fin:
            loupe()
            time.sleep(0.05)
        return fait

    def suite(*pas):
        """Un enchaînement (clic, effet attendu…), repris du début si la loupe a pris un clic : elle ferme aussi le panneau."""
        for _ in range(3):
            if all(clic(x[1:], 3) if x[0] == ">" else attend(x, 4) for x in pas):
                return True
            ev("LOUPE.cur&&loupeHide();HUD.panel&&hudClose();HUD.menu&&hudMenuSet(false)")
        return False

    t0 = ev("T")
    ok(ev("mode") == "play" and attend(f"T>{t0}"), "promenade : l'heure repart")
    ok(ev(LIBRE), "« Revoir la visite » est là, posé sur aucun autre bouton")
    shot("promenade")
    vus = 0
    for f in ev("floorsOn()"):
        loupe()
        ok(suite(">[data-open=etages]", "HUD.panel==='etages'", f'>[data-hef="{f}"]', f"FLOOR==={f}&&!HUD.panel"), f"étage {f} : on y monte par la carte")
        attend("!PX.trans")
        n = ev("galleryScenes().length")
        for i in range(n if nom == "bureau" else 1):  # toutes les scènes sur un écran, la première de chaque étage sur les autres
            joue = suite(">[data-open=menu]", ">[data-menu=scenes]", f'>[data-scp="{i}"]', "!!SCENE_DEMO")
            s = ev("SCENE_DEMO&&SCENE_DEMO.n")
            ev("HYPER&&hyperEnd()")
            time.sleep(0.25)
            # une scène courte peut finir d'elle-même avant le clic ; un clic reçu et sans effet est un vrai défaut
            rendu = "!SCENE_DEMO&&(mode==='play'||LOUPE.resume)"
            fini = (clic("#demoban button") or ev("!SCENE_DEMO")) and attend(rendu)
            etat = "" if fini else ev(BLOQUE)
            loupe()
            err = erreurs()
            vus += bool(joue and fini and not err)
            if not (joue and fini and not err):
                ok(False, f"étage {f}, scène {i + 1} « {s} » : jouée {bool(joue)}, refermée {bool(fini)}, erreurs {err[:2]} {etat}")
    ok(vus, f"galerie : {vus} scènes jouées puis refermées")
    ok(suite(">[data-open=etages]", '>[data-hef="0"]', "FLOOR===0"), "retour au RDC")
    for k in ("fil", "kanban", "equipe", "temps", "live", "recherche", "recap"):
        q = {"live": "[data-act=live]", "recherche": "#hb-top [data-act=search]"}.get(k, f"[data-open={k}]")
        la = "HQ.open" if k == "recherche" else f"HUD.panel==='{k}'"
        vu = suite(">[data-open=menu]", ">[data-menu=recap]", la) if k == "recap" else suite(">" + q, la)
        ev("hqClose()") if k == "recherche" else clic(q if k == "temps" else "#immb-panel .immb-x")  # « temps » n'a pas de ×
        ok(vu and attend(f"!({la})"), f"fenêtre « {k} » : s'ouvre et se ferme")
    for k in ("options", "aide"):
        ok(suite(">[data-open=menu]", f">[data-menu={k}]", f"!!document.querySelector('.hb-{'opts' if k == 'options' else 'aide'}')")
           and clic("[data-menu=reprendre]") and attend("!HUD.menu"), f"menu : « {k} »")
    ok(suite(">[data-open=kanban]", ">[data-hkt]", "!!document.querySelector('.bp-modal')") and clic(".bp-modal .bp-x")
       and attend("!document.querySelector('.bp-modal')"), "la fiche d'un ticket s'ouvre depuis le Kanban et se ferme")
    ev("HUD.panel&&hudClose()")
    qui = ev("chars.filter(c=>c.person||c.present&&!c.guest).map(c=>c.key)")
    ko = [c for c in qui if not ev(f"(()=>{{hudFiche({json.dumps(c)});return document.getElementById('side').innerText.length>40}})()")]
    ok(qui and not ko, f"{len(qui)} fiches de l'équipe {ko or ''}")
    ev("hudFiche(null)")
    err = erreurs()
    ok(not err, f"promenade : aucune erreur JavaScript {err[:3]}")
    # une scène en cours et un panneau ouvert : la visite repart quand même de zéro
    ev("demoStart(galleryScenes()[0]);immB.open('temps')")
    if nom == "tel":  # le panneau couvre le bouton
        ev("hudClose()")
    ok(clic("#vz-re"), "« Revoir la visite » se clique")


# pourquoi une scène ne se referme pas : l'heure, la loupe, et ce qui est posé sur son ×
BLOQUE = """(()=>{const b=document.querySelector('#demoban button'),r=b&&b.getBoundingClientRect(),d=r&&document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
 return JSON.stringify({mode,scene:SCENE_DEMO&&SCENE_DEMO.n,loupe:!!LOUPE.cur,reprise:LOUPE.resume,panneau:HUD.panel,menu:HUD.menu,hyper:!!HYPER,croix:r&&[r.left,r.top,r.width],dessus:d&&d.outerHTML.slice(0,160)});})()"""


# le bouton se voit en entier et n'en couvre aucun autre
LIBRE = """(()=>{const b=document.getElementById('vz-re');if(!b)return false;const r=vBoite(b);
 return b.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))&&r.left>=0&&r.top>=0&&r.left+r.width<=innerWidth&&r.top+r.height<=innerHeight
  &&![...document.querySelectorAll('.hb,.hb-w')].some(e=>e.offsetWidth&&getComputedStyle(e).visibility!=='hidden'&&vSur(vBoite(e),r)>0);})()"""


def parcours(nom, port, page=OUT, shots_dir=None):
    """La visite au clic, sur une taille d'écran : [(ok, message)]."""
    import base64
    from shots import chrome
    out, (w, h) = [], SCREENS[nom]
    ok = lambda c, m: out.append((bool(c), f"{nom} : {m}"))  # noqa: E731
    with chrome(port) as call:
        def ev(x, wait=False):
            r = call("Runtime.evaluate", returnByValue=True, awaitPromise=wait, expression=x)
            if "exceptionDetails" in r:
                raise RuntimeError(json.dumps(r["exceptionDetails"])[:400])
            return r["result"].get("value")

        def etat(i):
            for _ in range(80):
                e = json.loads(ev("typeof VISITE==='undefined'?'{}':" + ETAT))
                if e.get("i") == i and not e.get("att"):
                    return e
                time.sleep(0.05)
            return {**e, "attendu": i}

        def clic(q):
            r = ev(f"(()=>{{const e=document.querySelector({json.dumps(q)});if(!e)return null;if(VISITE.i<0)e.scrollIntoView({{block:'nearest'}});const r=e.getBoundingClientRect(),"
                   "x=r.left+r.width/2,y=r.top+r.height/2;return [x,y,e.contains(document.elementFromPoint(x,y))]})()")
            if not r or not r[2]:
                return False
            ev(f"__clic={{q:{json.dumps(q)},recu:false}}")
            for t in ("mousePressed", "mouseReleased"):
                call("Input.dispatchMouseEvent", type=t, x=r[0], y=r[1], button="left", clickCount=1)
            return ev("__clic.recu")  # quelque chose a pu se poser sur la cible, ou la redessiner, depuis la mesure

        def touche(k):
            for t in ("rawKeyDown", "keyUp"):
                call("Input.dispatchKeyEvent", type=t, key=k, code=k, windowsVirtualKeyCode={"Enter": 13, "Escape": 27, "ArrowLeft": 37}[k])

        def shot(n):
            if shots_dir:
                time.sleep(0.6)
                Path(shots_dir, f"{nom}-{n}.png").write_bytes(base64.b64decode(call("Page.captureScreenshot", format="png")["data"]))

        call("Page.enable")
        call("Page.addScriptToEvaluateOnNewDocument", source="window.__clic=null;addEventListener('click',e=>{if(__clic&&e.target.closest&&e.target.closest(__clic.q))__clic.recu=true},true);"
             "window.__e=[];addEventListener('error',e=>__e.push(e.message));"
             "addEventListener('unhandledrejection',e=>__e.push(String(e.reason)));const _c=console.error;console.error=(...a)=>{__e.push(a.join(' '));_c(...a)}")
        call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=nom == "tel")
        call("Page.navigate", url="file://" + os.path.abspath(page))
        for i, q in enumerate(CLICS):
            e = etat(i)
            ok(e.get("i") == i and "titre" in e, f"étape {i + 1} montrée ({e.get('titre') or e})")
            if "titre" not in e:  # la suite n'aurait pas de sens
                ok(False, f"arrêt : erreurs JavaScript {json.loads(ev('JSON.stringify(__e)'))[:3]}")
                return out
            ok(e.get("cache") == 0 and not e.get("evite") and not e.get("loin") and not e.get("dehors"), f"étape {i + 1} : bulle dans l'écran, à côté de sa cible {e}")
            ok(not e["dessus"], f"étape {i + 1} : la cible est visible {e['dessus'] or ''}")
            ok(not e["jargon"], f"étape {i + 1} : aucun nom interne à l'écran {e['jargon'] or ''}")
            if i == 3:
                ok(("droite" in e["texte"]) == (nom != "tel"), "étape 4 : « À droite » seulement quand le tiroir est à droite")
            shot(i + 1)
            if i == 1:  # une autre carte, le fond : rien ne s'ouvre
                autre = ev(f"""(()=>{{const e=[...document.querySelectorAll('[data-hkt]:not([data-hkt="{TICKET}"])')].find(e=>{{const r=e.getBoundingClientRect();
                  return e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2));}});if(e)e.dataset.autre=1;return !!e;}})()""")
                ok(autre and clic("[data-autre]") and etat(1).get("i") == 1 and not ev("!!document.querySelector('.kbv.side')"), "un clic sur une autre carte ne fait rien")
            if i == 5:
                ok(clic("[data-vz=prev]") and etat(4).get("i") == 4 and clic(VALIDER) and etat(5).get("i") == 5, "retour, puis de nouveau en avant")
            ok(clic(q), f"étape {i + 1} : « {q} » se clique")
            if i < 7:
                vus = [x for x in json.loads(ev(BOUGE, True))]
                ok("-" not in vus and len(vus) <= 2, f"étape {i + 1} vers {i + 2} : un seul changement, voile toujours là ({len(vus)}) {vus if len(vus) > 2 else ''}")
        ok(etat(-1).get("fini"), "« Me promener » rend la page")
        promenade(nom, ev, clic, ok, shot)
        e = etat(0)
        ok(e.get("i") == 0 and "titre" in e and ev("mode==='pause'&&!SCENE_DEMO&&!HUD.panel&&!document.getElementById('vz-re')"), f"la visite repart de l'étape 1, heure arrêtée {'' if 'titre' in e else e} {ev(BLOQUE)}")
        touche("Enter")
        ok(etat(1).get("i") == 1, "Entrée avance")
        touche("Enter")
        ok(etat(2).get("i") == 2, "Entrée confirme la cible jaune")
        touche("ArrowLeft")
        ok(etat(1).get("i") == 1, "← revient")
        touche("Escape")
        ok(etat(-1).get("fini") and ev("mode==='play'&&!!document.getElementById('vz-re')"), "Échap quitte : l'heure repart, « Revoir la visite » revient")
        err = json.loads(ev("JSON.stringify(__e)"))
        ok(not err, f"aucune erreur JavaScript {err[:3]}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chrome", action="store_true", help="jouer la visite dans Chrome headless")
    ap.add_argument("--captures", metavar="DOSSIER", help="avec --chrome : une image par étape et par écran")
    a = ap.parse_args(argv)
    html = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    Path(OUT).write_text(html)
    print("dist/demo.html", len(html.encode()), "octets, rien n'est publié")
    if not a.chrome:
        return 0
    if a.captures:
        os.makedirs(a.captures, exist_ok=True)
    with ThreadPoolExecutor(3) as ex:
        res = [r for rs in ex.map(lambda x: parcours(x[1], 9461 + x[0], shots_dir=a.captures), enumerate(SCREENS)) for r in rs]
    for c, m in res:
        print("ok  " if c else "ÉCHEC", m)
    return 0 if all(c for c, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
