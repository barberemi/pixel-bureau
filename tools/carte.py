"""Les terres de la carte du kiosque (page/src/87-kiosque-carte.js), en masques de bits, depuis Natural Earth (domaine public).

  python3 tools/carte.py <land-110m.json> <land-50m.json>

Les deux fichiers sont les TopoJSON « land » du paquet world-atlas (Natural Earth), par exemple
https://cdn.jsdelivr.net/npm/world-atlas@2.0.2/land-110m.json et land-50m.json. Sortie : le monde en 240 x 120 (1,5° par
pixel, depuis land-110m) et l'Europe en 432 x 224 (8 pixels par degré, de 12° O à 42° E et de 33° N à 61° N, depuis
land-50m), chaque masque en hexadécimal (4 pixels par chiffre, ligne par ligne, du nord au sud et d'ouest en est).
Lancé à la main, une fois : la page ne télécharge rien.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "page", "src", "87-kiosque-carte.js")
MONDE = (240, 120, -180.0, 90.0, 1.5)  # largeur, hauteur, longitude ouest, latitude nord, degrés par pixel
EUROPE = (432, 224, -12.0, 61.0, 1 / 8)


def anneaux(path):
    """Les anneaux (listes de (lon, lat)) de l'objet land d'un TopoJSON quantifié."""
    d = json.load(open(path, encoding="utf-8"))
    (sx, sy), (tx, ty) = d["transform"]["scale"], d["transform"]["translate"]
    arcs = []
    for a in d["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in a:
            x, y = x + dx, y + dy
            pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def anneau(idx):
        out = []
        for i in idx:
            p = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += p if not out else p[1:]
        return out
    out = []
    for g in d["objects"]["land"]["geometries"]:
        for poly in (g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]):
            out += [anneau(r) for r in poly]
    return out


def masque(rings, w, h, lon0, lat0, pas):
    """Pair-impair (point dans le polygone) au centre de chaque pixel ; boîtes englobantes pour aller vite."""
    boites = [(r, min(p[0] for p in r), max(p[0] for p in r), min(p[1] for p in r), max(p[1] for p in r)) for r in rings]
    bits = []
    for j in range(h):
        lat = lat0 - (j + .5) * pas
        ligne = [b for b in boites if b[3] <= lat <= b[4]]
        for i in range(w):
            lon = lon0 + (i + .5) * pas
            dedans = False
            for r, x0, x1, _, _ in ligne:
                if lon < x0 or lon > x1:
                    continue
                k = len(r) - 1
                for n in range(len(r)):
                    (xi, yi), (xj, yj) = r[n], r[k]
                    if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                        dedans = not dedans
                    k = n
            bits.append("1" if dedans else "0")
    s = "".join(bits)
    return "".join("%x" % int(s[i:i + 4], 2) for i in range(0, len(s), 4))


def main(p110, p50):
    monde, europe = masque(anneaux(p110), *MONDE), masque(anneaux(p50), *EUROPE)
    js = ("// ---------- le kiosque : les terres de sa carte (tools/carte.py, Natural Earth, domaine public) ----------\n"
          "// Masques de bits en hexadécimal (4 pixels par chiffre, du nord au sud, d'ouest en est) : le monde en 240 x 120\n"
          "// (1,5° par pixel), l'Europe en 432 x 224 (8 pixels par degré, de 12° O à 42° E, de 33° N à 61° N). Fichier généré.\n"
          f"const KQ_MONDE='{monde}';\n"
          f"const KQ_EUROPE='{europe}';\n")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(js)
    print(f"{OUT} : {len(js) // 1024} Ko")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
