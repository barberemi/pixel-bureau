"""Filme la démo guidée dans Chrome headless -> guide/img/demo.gif, le GIF du README.

    .venv/bin/python tools/film.py                  # refait guide/img/demo.gif (Chrome et ffmpeg)
    .venv/bin/python tools/film.py --out essai.gif  # ailleurs

Du bureau au code, étapes 1 à 4 de la visite : un curseur dessiné ouvre le Kanban, choisit la carte, valide le plan, et les agents codent.
"""
import argparse, base64, json, os, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import demo  # noqa: E402
from shots import chrome  # noqa: E402

OUT = os.path.join(ROOT, "guide", "img", "demo.gif")
W, H, LARGE, IPS = 1200, 750, 960, 10
# (cible du clic ou None, secondes de lecture avant, secondes laissées après)
PLANS = [(demo.CONTINUER, 2, 0.3), (f'[data-hkt="{demo.TICKET}"]', 2.2, 0.3), (demo.VALIDER, 2.8, 0.3), (None, 3.6, 0)]
CURSEUR = """(()=>{const c=document.createElement('div');c.id='film-cur';c.style.cssText='position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transition:transform .7s ease-in-out;transform:translate(%dpx,%dpx)';
 c.innerHTML='<svg width="34" height="34" viewBox="0 0 17 17" shape-rendering="crispEdges"><path d="M1 1v12h2v-1h1v-1h1v2h1v2h2v-2h-1v-2h3v-2h-1v-1h-1v-1h-1v-1h-1v-1h-1v-1h-1v-1h-1v-1z" fill="#000"/><path d="M2 3v8h1v-1h1v-1h4v-1h-1v-1h-1v-1h-1v-1h-1v-1h-1v-1z" fill="#fff"/></svg>';
 document.body.append(c);})()"""


def filmer(port=9455):
    """[(secondes depuis le début, png)]"""
    images = []
    with chrome(port) as call:
        ev = lambda x: call("Runtime.evaluate", returnByValue=True, expression=x)["result"].get("value")  # noqa: E731

        def attend(x, s=10):
            fin = time.time() + s
            while not ev(x):
                if time.time() > fin:
                    sys.exit(f"film : jamais vu {x}")
                time.sleep(0.05)

        def tourne(s):
            fin = time.time() + s
            while (t := time.time()) < fin:
                images.append((t - debut, base64.b64decode(call("Page.captureScreenshot", format="png", optimizeForSpeed=True)["data"])))
                time.sleep(max(0, 1 / IPS - (time.time() - t)))

        call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=1, mobile=False)
        call("Page.navigate", url="file://" + demo.OUT + "?etape=1")
        pret = "typeof VISITE!=='undefined'&&VISITE.i===%d&&!document.body.classList.contains('vz-att')"
        attend(pret % 0)
        ev(CURSEUR % (W * 0.62, H * 0.8))
        time.sleep(1)
        debut = time.time()
        for i, (cible, avant, apres) in enumerate(PLANS):
            attend(pret % i)
            tourne(avant)
            if not cible:
                break
            x, y = json.loads(ev(f"(()=>{{const r=document.querySelector({json.dumps(cible)}).getBoundingClientRect();return JSON.stringify([r.left+r.width/2,r.top+r.height/2])}})()"))
            ev(f"document.getElementById('film-cur').style.transform='translate({x}px,{y}px)'")
            tourne(1)
            for t in ("mousePressed", "mouseReleased"):
                call("Input.dispatchMouseEvent", type=t, x=x, y=y, button="left", clickCount=1)
            tourne(apres)
    return images


def monter(images, out):
    """Le GIF, chaque image à sa vraie durée ; une palette par film, sans tramage : les aplats du pixel art restent nets."""
    with tempfile.TemporaryDirectory() as d:
        liste = []
        for i, (t, png) in enumerate(images):
            Path(d, f"{i:04}.png").write_bytes(png)
            fin = images[i + 1][0] if i + 1 < len(images) else t + 1 / IPS
            liste.append(f"file '{i:04}.png'\nduration {fin - t:.3f}")
        Path(d, "liste.txt").write_text("\n".join(liste))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", os.path.join(d, "liste.txt"), "-vf",
                        f"fps={IPS},scale={LARGE}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];"
                        "[b][p]paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", out], check=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    os.makedirs(os.path.dirname(demo.OUT), exist_ok=True)
    Path(demo.OUT).write_text(demo.build())
    images = filmer()
    monter(images, a.out)
    print(f"{a.out} : {len(images)} images, {images[-1][0]:.1f} s, {os.path.getsize(a.out) / 1e6:.1f} Mo")


if __name__ == "__main__":
    main()
