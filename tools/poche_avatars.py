"""Têtes des personnages pour le Bureau de poche (poche/avatars/<clé>.png) et icônes de l'appli : chaque recette de
sprites/cast.json composée comme le fait sprites/build_sprites.py (calques LPC du cache du dépôt), première image de
la marche de face, tête et épaules.

  .venv/bin/python tools/poche_avatars.py          # refait poche/avatars/ et les icônes
  .venv/bin/python tools/poche_avatars.py --check  # code 1 si un fichier manque ou diffère (tests/test_poche.py)

Les agents dont la clé n'a pas de recette prennent « p_<clé> » s'il existe, sinon l'appli montre leurs initiales.
"""
import base64, io, json, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "poche", "avatars")
sys.path.insert(0, os.path.join(ROOT, "sprites"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import poche_icone  # noqa: E402


def heads():
    import build_sprites  # noqa: E402  (Pillow et le cache LPC du dépôt)
    out = {}
    with open(os.path.join(ROOT, "sprites", "cast.json"), encoding="utf-8") as f:
        cast = json.load(f)
    for key, spec in cast.items():
        sheet = Image.open(io.BytesIO(build_sprites.build(spec))).convert("RGBA")
        out[key] = sheet.crop((16, 128 + 7, 48, 128 + 39)).resize((64, 64), Image.NEAREST)  # rangée 2 : marche de face
    with open(os.path.join(ROOT, "sprites", "common.json"), encoding="utf-8") as f:
        common = json.load(f)  # planches communes fournies (facteur, marchand de sable, Palpatine…) : même découpe
    for key, src in common.items():
        if key.endswith("_cast") or not str(src).startswith("data:image/png;base64,"):
            continue
        sheet = Image.open(io.BytesIO(base64.b64decode(src.split(",", 1)[1]))).convert("RGBA")
        if sheet.size == (576, 384):  # planche de marche 9 × 6 (les autres poses, Balrog ou Nazgûl en vol, n'ont pas de face)
            out[key] = sheet.crop((16, 128 + 7, 48, 128 + 39)).resize((64, 64), Image.NEAREST)
    return out


def png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def files():
    h = heads()
    out = {os.path.join(OUT, f"{k}.png"): png(v) for k, v in h.items()}
    import build_sprites  # noqa: E402
    with open(os.path.join(ROOT, "sprites", "cast.json"), encoding="utf-8") as f:
        demo = build_sprites.build(json.load(f)["p_michael"])
    icon = Image.open(io.BytesIO(poche_icone.icon(None, demo))).convert("RGBA")
    for size in (192, 512):  # icône par défaut (avant le premier état du Mac) : « LE BUREAU », le boss de la démo, « PIXEL »
        out[os.path.join(ROOT, "poche", f"icon-{size}.png")] = png(icon.resize((size, size), Image.NEAREST))
    return out


if __name__ == "__main__":
    want = files()
    if "--check" in sys.argv:
        def same(p, b):
            with open(p, "rb") as f:
                return f.read() == b
        bad = [p for p, b in want.items() if not os.path.exists(p) or not same(p, b)]
        print("\n".join(os.path.relpath(p, ROOT) for p in bad) or "ok")
        sys.exit(1 if bad else 0)
    os.makedirs(OUT, exist_ok=True)
    for p, b in want.items():
        with open(p, "wb") as f:
            f.write(b)
    print(f"{len(want)} fichiers dans poche/")
