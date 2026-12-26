"""La vidéo de présentation, filmée dans la démo guidée -> dist/video.mp4 (1920 × 1080, moins d'une minute).

    .venv/bin/python tools/video.py                        # filme et monte (Chrome, ffmpeg, Pillow)
    .venv/bin/python tools/video.py --out essai.mp4
    .venv/bin/python tools/video.py --musique              # avec la musique
    .venv/bin/python tools/video.py --voix Thomas          # avec la musique et les textes lus par une voix du Mac (say -v '?')
    .venv/bin/python tools/video.py --musique --film dist/video.mp4 --out sonore.mp4   # sonorise un film déjà monté

Chrome joue la visite en double définition, sans sa bulle et au ralenti (RALENTI) : il ne rend que 5 images par seconde. La caméra, le curseur et les textes s'ajoutent au montage, à la vitesse normale. Tout se règle dans PLANS.
"""
import argparse, array, base64, bisect, io, json, math, os, random, re, subprocess, sys, tempfile, time, wave
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import demo  # noqa: E402
from shots import chrome  # noqa: E402

OUT = os.path.join(ROOT, "dist", "video.mp4")
W, H, FIN_W, FIN_H, IPS = 1280, 720, 1920, 1080, 30
RALENTI = 3
CARTON = 5  # secondes du carton final
TOUT = (640, 360, 1280)
# un plan par étape de la visite : durée, caméra [(seconde, (centre x, centre y, largeur vue))], textes [(seconde, texte)]
PLANS = [
    (6.5, [(1, TOUT), (6, (720, 300, 700))], [(0.4, "Et si tu voyais travailler tes agents IA ?")]),
    (5.5, [(0.5, TOUT), (3, (420, 340, 840))], [(0.3, "Tout part d'un ticket.")]),
    (8.5, [(0.8, (340, 390, 680)), (2.6, (930, 310, 700))], [(0.3, "L'agent propose un plan."), (4.6, "Tu décides.")]),
    (8, [(3.2, (340, 390, 680)), (5, (930, 380, 700))], [(0.3, "Ils codent, se testent, recommencent.")]),
    (8, [(3, (340, 390, 680)), (4.8, (930, 350, 700))], [(0.3, "Chaque contrôle est visible.")]),
    (5, [(0.4, TOUT), (2.4, (860, 340, 840))], [(0.3, "Testé, relu : prêt à partir.")]),
    (5.5, [(0.8, TOUT), (2.6, (930, 330, 700))], [(0.3, "Rien ne part en prod sans toi.")]),
    (6, [(0.8, TOUT), (4, (930, 200, 700))], [(0.3, "C'est en prod.")]),
]
CSS = """@font-face{font-family:PS;src:url(data:font/woff2;base64,%s)}*{box-sizing:border-box;margin:0}body{background:transparent;color:#f3efe0;font:36px/1.4 system-ui,sans-serif}
.x{width:1920px;height:190px;display:flex;align-items:center;justify-content:center}.x b{font:34px/1.3 PS;color:#ffd166;background:#151826;border:6px solid #000;box-shadow:inset 0 0 0 4px #33406e,8px 8px 0 #000a;padding:32px 40px 26px}
#fin{position:relative;width:1920px;height:1080px;background:#000c;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:44px;text-align:center}
#fin b{font:84px/1.2 PS;color:#ffd166}#fin p{font-size:46px}#fin i{font:32px/1 PS;background:#57cc6b;color:#0b1a10;padding:34px 38px 30px;border:7px solid #000;box-shadow:inset 0 7px 0 #fff5,inset 0 -8px 0 #0004,10px 10px 0 #000}"""
# l'horloge de la page, RALENTI fois plus lente (les animations CSS : Animation.setPlaybackRate)
HORLOGE = """(()=>{const K=%d,D=Date,p=performance,n=p.now.bind(p),d0=D.now(),now=()=>n()/K,si=setInterval,st=setTimeout,ra=requestAnimationFrame;
p.now=now;window.Date=class extends D{constructor(...a){a.length?super(...a):super(d0+now())}static now(){return Math.round(d0+now())}};
window.setTimeout=(f,t=0,...a)=>st(f,t*K,...a);window.setInterval=(f,t=0,...a)=>si(f,t*K,...a);window.requestAnimationFrame=f=>ra(()=>f(now()));})()""" % RALENTI
CURSEUR = ["X..........", "XX.........", "XoX........", "XooX.......", "XoooX......", "XooooX.....", "XoooooX....", "XooooooX...", "XoooooooX..", "XooooXXXXX.",
           "XooXooX....", "XoX.XooX...", "XX..XooX...", "X....XooX..", ".....XooX..", "......XX..."]


def doux(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def camera(cles, t):
    """Le cadre (x, y, largeur, hauteur) à la seconde t, sans sortir de la page."""
    a = b = cles[0]
    for k in cles:
        a, b = (k, k) if t >= k[0] else (a, k)
        if t < k[0]:
            break
    p = doux((t - a[0]) / (b[0] - a[0])) if b[0] > a[0] else 0
    cx, cy, w = (u + (v - u) * p for u, v in zip(a[1], b[1]))
    h = w * H / W
    return min(max(cx - w / 2, 0), W - w), min(max(cy - h / 2, 0), H - h), w, h


def filmer(dossier, port=9456):
    """Joue la visite : [{images: [(seconde, fichier)], clic: (seconde, x, y) ou None}], puis les textes et le carton en PNG."""
    from PIL import Image
    plans, textes = [], {}
    with chrome(port) as call:
        def ev(x):
            return call("Runtime.evaluate", returnByValue=True, awaitPromise=True, expression=x)["result"].get("value")

        def souris(t, x, y):
            call("Input.dispatchMouseEvent", type=t, x=x, y=y, button="none" if t == "mouseMoved" else "left", clickCount=0 if t == "mouseMoved" else 1)

        call("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=2, mobile=False)
        call("Page.addScriptToEvaluateOnNewDocument", source=HORLOGE)
        call("Page.navigate", url="file://" + demo.OUT + "?etape=1")
        call("Animation.enable")
        call("Animation.setPlaybackRate", playbackRate=1 / RALENTI)
        for i, (duree, _, _) in enumerate(PLANS):
            fin = time.time() + 20 * RALENTI
            while not ev(f"typeof VISITE!=='undefined'&&VISITE.i==={i}&&!document.body.classList.contains('vz-att')"):
                if time.time() > fin:
                    sys.exit(f"vidéo : étape {i + 1} jamais montrée")
                time.sleep(0.05)
            if i == 0:
                ev("document.head.insertAdjacentHTML('beforeend','<style>#vz,#vz-sp{opacity:0!important}</style>')")
                time.sleep(1.5 * RALENTI)
            cible = None if demo.CLICS[i] == demo.CONTINUER else demo.CLICS[i]
            images, clic, survol, debut = [], None, False, time.time()
            while (t := (time.time() - debut) / RALENTI) < duree:
                f = os.path.join(dossier, f"{i}-{len(images):04}.jpg")
                Path(f).write_bytes(base64.b64decode(call("Page.captureScreenshot", format="jpeg", quality=93, optimizeForSpeed=True)["data"]))
                images.append((t, f))
                if cible and not clic and t > duree - 0.9:
                    x, y = json.loads(ev(f"(()=>{{const r=document.querySelector({json.dumps(cible)}).getBoundingClientRect();return JSON.stringify([r.left+r.width/2,r.top+r.height/2])}})()"))
                    if not survol:
                        souris("mouseMoved", x, y)
                        survol = True
                    elif t > duree - 0.5:
                        clic = (t, x, y)
            if cible:
                clic = clic or (duree - 0.4, x, y)
                souris("mousePressed", x, y)
                souris("mouseReleased", x, y)
            elif i + 1 < len(PLANS):
                ev("VISITE.next()")
            plans.append({"images": images, "clic": clic})
        police = base64.b64encode(Path(ROOT, "page", "fonts", "PressStart2P-latin.woff2").read_bytes()).decode()
        tous = [x for p in PLANS for _, x in p[2]]
        page = Path(dossier, "textes.html")
        page.write_text(f'<!doctype html><meta charset="utf-8"><style>{CSS % police}</style>' + "".join(f'<div class="x" id="t{n}"><b>{x}</b></div>' for n, x in enumerate(tous))
                        + '<div id="fin"><b>LE BUREAU</b><p>Tes agents IA travaillent.<br>Tu vois tout. Tu décides.</p><i>▶ Essaie la démo</i>'
                        + f'<p>{demo.SITE.split("//")[1]}demo</p></div>')
        call("Emulation.setDeviceMetricsOverride", width=FIN_W, height=FIN_H, deviceScaleFactor=1, mobile=False)
        call("Emulation.setDefaultBackgroundColorOverride", color={"r": 0, "g": 0, "b": 0, "a": 0})
        call("Page.navigate", url=f"file://{page}")
        time.sleep(0.5)
        ev("document.fonts.load('18px PS').then(()=>document.fonts.ready).then(()=>1)")
        for q in [f"t{n}" for n in range(len(tous))] + ["fin"]:
            y, h = ev(f"(()=>{{const r=document.getElementById('{q}').getBoundingClientRect();return [r.top+scrollY,r.height]}})()")
            png = call("Page.captureScreenshot", format="png", captureBeyondViewport=True, clip={"x": 0, "y": y, "width": FIN_W, "height": h, "scale": 1})["data"]
            textes["fin" if q == "fin" else tous[int(q[1:])]] = Image.open(io.BytesIO(base64.b64decode(png))).convert("RGBA")
    return plans, textes


def pose(image, calque, xy, p=1.0):
    if p < 1:
        calque = calque.copy()
        calque.putalpha(calque.getchannel("A").point(lambda v: int(v * p)))
    image.paste(calque, xy, calque)


def monter(plans, textes, out):
    from PIL import Image
    cur = Image.new("RGBA", (11, 16))
    cur.putdata([{"X": (0, 0, 0, 255), "o": (255, 255, 255, 255)}.get(c, (0, 0, 0, 0)) for r in CURSEUR for c in r])
    cur = cur.resize((44, 64), Image.NEAREST)

    def vue(n, t, x0, y0):
        duree, cles, dits = PLANS[n]
        p = plans[n]
        f = p["images"][max(0, bisect.bisect_right([i[0] for i in p["images"]], t) - 1)][1]
        x, y, w, h = camera(cles, t)
        im = Image.open(f).convert("RGB").resize((FIN_W, FIN_H), Image.LANCZOS, box=(x * 2, y * 2, (x + w) * 2, (y + h) * 2))
        for k, (s, texte) in enumerate(dits):
            e = dits[k + 1][0] if k + 1 < len(dits) else duree + 1
            a = min(doux((t - s) / 0.35), doux((e - t) / 0.25))
            if a > 0:
                pose(im, textes[texte], (0, FIN_H - 200 + int(24 * (1 - doux((t - s) / 0.35)))), a)
        if p["clic"]:
            tc, cx, cy = p["clic"]
            k = doux((t - tc + 1.3) / 1.1)
            u, v = x0 + (cx - x0) * k, y0 + (cy - y0) * k
            c = cur.resize((37, 54), Image.NEAREST) if tc - 0.05 <= t < tc + 0.15 else cur  # le clic
            if t > tc - 1.9:
                im.paste(c, (int((u - x) * FIN_W / w), int((v - y) * FIN_H / h)), c)
        return im.tobytes()

    def carton(t):
        im = Image.open(plans[-1]["images"][-1][1]).convert("RGB").resize((FIN_W, FIN_H), Image.LANCZOS)
        pose(im, textes["fin"], (0, 0), doux(t / 0.5))
        return im.tobytes()

    taches = []
    for n, (duree, cles, _) in enumerate(PLANS):
        x, y, w, h = camera(cles, duree)
        taches += [(vue, n, k / IPS, x + w * 0.5, y + h * 0.75) for k in range(int(duree * IPS))]
    taches += [(carton, k / IPS) for k in range(CARTON * IPS)]
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{FIN_W}x{FIN_H}", "-r", str(IPS), "-i", "-",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    n = max(2, (os.cpu_count() or 4) // 2)
    with ThreadPoolExecutor(n) as pool:
        file = deque()  # peu d'images d'avance : une image brute pèse 6 Mo
        for t in taches:
            file.append(pool.submit(*t))
            if len(file) >= 2 * n:
                ff.stdin.write(file.popleft().result())
        for f in file:
            ff.stdin.write(f.result())
    ff.stdin.close()
    if ff.wait():
        sys.exit("vidéo : ffmpeg a échoué")
    return len(taches) / IPS


def musique(fichier, duree, clics, hz=22050):
    """Une boucle 8 bits composée ici (do, sol, la mineur, fa) : basse, arpège, mélodie et charleston, plus un bip par clic."""
    son = array.array("f", bytes(4 * int(duree * hz)))
    temps = 60 / 108

    def note(debut, long, midi, vol, forme):
        f, n0 = 440 * 2 ** ((midi - 69) / 12), int(debut * hz)
        for k in range(min(int(long * hz), len(son) - n0)):
            ph = k * f / hz % 1
            onde = 4 * abs(ph - 0.5) - 1 if forme == "tri" else (1 if ph < forme else -1)
            son[n0 + k] += vol * onde * min(1, k / 80) * (1 - k / (long * hz)) ** 0.7

    accords = [(48, 0, 4, 7), (43, -5, -1, 2), (45, -3, 0, 4), (41, -7, -3, 0)]
    air = [76, None, 79, 76, 74, None, 71, 74, 72, None, 76, 72, 69, None, 72, 74]
    hasard = random.Random(7)
    for m in range(math.ceil(duree / (4 * temps))):
        basse, *tierces = accords[m % 4]
        t0 = m * 4 * temps
        for b in range(4):
            note(t0 + b * temps, temps * 0.9, basse if b % 2 == 0 else basse + 12, 0.30, "tri")
            if m >= 2 and t0 + (b + 0.5) * temps < duree - 0.1:
                n0 = int((t0 + (b + 0.5) * temps) * hz)
                for k in range(min(700, len(son) - n0)):
                    son[n0 + k] += hasard.uniform(-0.07, 0.07) * (1 - k / 700)
            if m >= 4 and (n := air[(m % 4) * 4 + b]):
                note(t0 + b * temps, temps * 0.8, n, 0.07, 0.5)
        for d in range(8):
            note(t0 + d * temps / 2, temps * 0.45, 72 + tierces[(0, 1, 2, 1)[d % 4]], 0.06, 0.25)
    for t in clics:
        note(t, 0.07, 84, 0.2, 0.5)
        note(t + 0.07, 0.12, 91, 0.2, 0.5)
    fin = int(1.5 * hz)
    pcm = array.array("h", (int(32767 * max(-1, min(1, v * min(1, (len(son) - k) / fin)))) for k, v in enumerate(son)))
    with wave.open(fichier, "wb") as w:
        w.setparams((1, 2, hz, 0, "NONE", ""))
        w.writeframes(pcm.tobytes())


def dit(texte):
    """Ce que la voix prononce : « prod » se lirait « pro »."""
    return re.sub(r"\bprod\b", "production", texte.replace("IA", "I.A."))


def sonoriser(film, out, voix=None):
    """La musique, et avec une voix chaque texte lu quand il apparaît : la musique baisse alors dessous."""
    dits, clics, t = [], [], 0
    for n, (duree, _, textes) in enumerate(PLANS):
        dits += [(t + s + 0.15, x) for s, x in textes]
        t += duree
        if demo.CLICS[n] != demo.CONTINUER:
            clics.append(t - 0.45)
    dits.append((t + 0.5, "Le Bureau. Essaie la démo."))
    total = t + CARTON
    with tempfile.TemporaryDirectory() as d:
        musique(os.path.join(d, "m.wav"), total, clics)
        entrees, filtres = [], []
        for n, (s, x) in enumerate(dits if voix else []):
            f = os.path.join(d, f"{n}.aiff")
            subprocess.run(["say", "-v", voix, "-o", f, dit(x)], check=True)
            long = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True, check=True).stdout)
            suite = dits[n + 1][0] if n + 1 < len(dits) else total
            if s + long > suite:
                sys.exit(f"vidéo : « {x} » dure {long:.1f} s, trop long avant le texte suivant")
            entrees += ["-i", f]
            filtres.append(f"[{n + 2}:a]aresample=44100,adelay={int(s * 1000)}:all=1[v{n}]")
        if voix:
            filtres.append("".join(f"[v{n}]" for n in range(len(dits))) + f"amix={len(dits)}:normalize=0,apad=whole_dur={total},asplit[v][cle]")
            filtres.append("[1:a]aresample=44100,volume=0.5[m];[m][cle]sidechaincompress=threshold=0.02:ratio=6:attack=40:release=500[b]")
            filtres.append("[v]volume=1.6[w];[w][b]amix=2:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000[a]")
        else:
            filtres.append("[1:a]loudnorm=I=-20:TP=-2,aresample=48000[a]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", film, "-i", os.path.join(d, "m.wav"), *entrees, "-filter_complex", ";".join(filtres),
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", str(total), "-movflags", "+faststart", out], check=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--musique", action="store_true", help="ajoute la musique")
    ap.add_argument("--voix", help="une voix de say (macOS) : ajoute la musique et la lecture des textes")
    ap.add_argument("--film", help="avec --musique ou --voix : un film déjà monté, à sonoriser sans le refaire")
    a = ap.parse_args(argv)
    son = a.musique or a.voix
    if a.film:
        if not son or os.path.realpath(a.film) == os.path.realpath(a.out):
            ap.error("--film demande --musique ou --voix, et un --out différent")
        sonoriser(a.film, a.out, a.voix)
        print(f"{a.out} : {os.path.getsize(a.out) / 1e6:.1f} Mo")
        return
    os.makedirs(os.path.dirname(demo.OUT), exist_ok=True)
    Path(demo.OUT).write_text(demo.build())
    with tempfile.TemporaryDirectory() as d:
        plans, textes = filmer(d)
        muet = os.path.join(d, "muet.mp4") if son else a.out
        s = monter(plans, textes, muet)
        if son:
            sonoriser(muet, a.out, a.voix)
        n = sum(len(p["images"]) for p in plans)
    print(f"{a.out} : {s:.0f} s, {n} images filmées, {os.path.getsize(a.out) / 1e6:.1f} Mo")


if __name__ == "__main__":
    main()
