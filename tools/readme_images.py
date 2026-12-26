"""Les images pixel du README (GitHub retire tout style) : bandeau, boutons, cartes, et l'aperçu des liens partagés (partage.png) -> guide/img/readme/*.png.

    .venv/bin/python tools/readme_images.py              # les refait toutes (Chrome)
    .venv/bin/python tools/readme_images.py --out DOSSIER

Les scènes sont de vrais morceaux du plan, pris dans la démo guidée ; fond transparent, pour les thèmes clair et sombre.
"""
import argparse, base64, os, sys, tempfile, time
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import demo  # noqa: E402
from shots import chrome  # noqa: E402

OUT = os.path.join(ROOT, "guide", "img", "readme")
SCENES = {"rdc": 1, "plan": 3}  # l'étape de la visite où prendre le plan
BOUTONS = {"demo": ("vert", "▶ Essayer la démo"), "installer": ("jaune", "Installer"), "guide": ("nuit", "Le guide")}
# scène, x, y et largeur du morceau (px du plan), titre, texte
CARTES = {"vois": ("rdc", 520, 420, 325, "Vois", "Qui fait quoi, collègues et agents, en un coup d'œil."),
          "decide": ("plan", 4, 281, 325, "Décide", "Du plan, de la PR et de la mise en prod, avant qu'ils partent."),
          "mesure": ("plan", 292, 33, 232, "Mesure", "Le coût réel de chaque ticket et de chaque PR.")}
CSS = """@font-face{font-family:PS;src:url(data:font/woff2;base64,%s)}*{box-sizing:border-box;margin:0}
body{background:transparent;font:18px/1.35 system-ui,sans-serif;color:#f3efe0}.e{width:max-content;margin-bottom:20px;padding:0 6px 6px 0}
.b{font:18px/1 PS;padding:20px 22px 18px;border:4px solid #000;box-shadow:inset 0 4px 0 #fff5,inset 0 -5px 0 #0004,6px 6px 0 #000}
.vert{background:#57cc6b;color:#0b1a10}.jaune{background:#ffd166;color:#1a1405}.nuit{background:#252a48}
.sc{image-rendering:pixelated;background-repeat:no-repeat}
#bandeau{padding:0}.hero{position:relative;width:1000px;height:340px;border:5px solid #000}
.t{position:absolute;left:26px;top:82px;width:430px;background:#151826;border:5px solid #000;box-shadow:inset 0 0 0 3px #33406e,7px 7px 0 #000a;padding:26px 28px}
.t b{font:34px/1.2 PS;color:#ffd166}.t p{margin-top:14px;font-size:21px}
.c{width:320px;height:264px;border:5px solid #000;background:#1b1f36;box-shadow:6px 6px 0 #000}.c i{display:block;height:146px;border-bottom:5px solid #000}
.c b{display:block;font:19px/1 PS;color:#ffd166;padding:18px 16px 10px}.c p{padding:0 14px 0 16px}
#partage,.p{width:640px;height:320px}.p{position:relative}.p .t{left:36px;top:48px;width:372px;padding:22px 24px}.p .t b{font-size:30px}.p .t p{font-size:19px;margin-top:12px}
.p .b{position:absolute;left:36px;top:222px;font-size:16px;padding:16px 18px 14px}"""


def html(plans):
    def sc(nom, x, y, w, large):
        url, pw, ph = plans[nom]
        k = large / w
        return f"background-image:url({url});background-size:{pw * k}px {ph * k}px;background-position:{-x * k}px {-y * k}px"
    police = base64.b64encode(Path(ROOT, "page", "fonts", "PressStart2P-latin.woff2").read_bytes()).decode()
    out = [f'<div class="e" id="bandeau"><div class="hero sc" style="{sc("rdc", 150, 175, 1040, 990)}"><div class="t"><b>LE BUREAU</b>'
           "<p>Tes agents IA travaillent.<br>Tu vois tout. Tu décides.</p></div></div></div>"]
    out += [f'<div class="e" id="{i}"><div class="b {c}">{t}</div></div>' for i, (c, t) in BOUTONS.items()]
    out += [f'<div class="e" id="{i}"><div class="c"><i class="sc" style="{sc(s, x, y, w, 310)}"></i><b>{b}</b><p>{t}</p></div></div>'
            for i, (s, x, y, w, b, t) in CARTES.items()]
    out.append(f'<div id="partage"><div class="p sc" style="{sc("rdc", 190, 190, 760, 640)}"><div class="t"><b>LE BUREAU</b>'
               '<p>Tes agents IA travaillent.<br>Tu vois tout. Tu décides.</p></div><div class="b vert">▶ Essayer la démo</div></div></div>')
    return f'<!doctype html><meta charset="utf-8"><style>{CSS % police}</style>{"".join(out)}'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    for d in (a.out, os.path.dirname(demo.OUT)):
        os.makedirs(d, exist_ok=True)
    Path(demo.OUT).write_text(demo.build())
    with chrome(9456) as call, tempfile.TemporaryDirectory() as d:
        ev = lambda x: call("Runtime.evaluate", returnByValue=True, awaitPromise=True, expression=x)["result"].get("value")  # noqa: E731
        call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=2, mobile=False)
        plans = {}
        for nom, etape in SCENES.items():
            call("Page.navigate", url="about:blank")
            call("Page.navigate", url=f"file://{demo.OUT}?etape={etape}")
            fin = time.time() + 15
            while not ev(f"typeof VISITE!=='undefined'&&VISITE.i==={etape - 1}&&!document.body.classList.contains('vz-att')"):
                if time.time() > fin:
                    sys.exit(f"étape {etape} jamais montrée")
                time.sleep(0.1)
            time.sleep(1.5)  # chacun à sa place
            plans[nom] = ev("[cv.toDataURL('image/png'),cv.width,cv.height]")
        page = Path(d, "images.html")
        page.write_text(html(plans))
        call("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
        call("Page.navigate", url=f"file://{page}")
        time.sleep(0.5)
        ev("document.fonts.load('18px PS').then(()=>document.fonts.ready).then(()=>1)")
        for i in ("bandeau", *BOUTONS, *CARTES, "partage"):
            x, y, w, h = ev(f"(()=>{{const r=document.getElementById('{i}').getBoundingClientRect();return [r.left+scrollX,r.top+scrollY,r.width,r.height]}})()")
            png = call("Page.captureScreenshot", format="png", captureBeyondViewport=True, clip={"x": x, "y": y, "width": w, "height": h, "scale": 1})["data"]
            f = Path(a.out, f"{i}.png")
            f.write_bytes(base64.b64decode(png))
            print(f"{f.name} : {w:.0f} × {h:.0f}, {f.stat().st_size // 1000} Ko")


if __name__ == "__main__":
    main()
