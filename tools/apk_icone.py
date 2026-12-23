"""Icône adaptative de l'appli Android du Bureau de poche (maquette A, « coucher de soleil », 2026-12-23), sans Pillow.

Android découpe lui-même le rond (ou le carré arrondi) : le dessin remplit toute la toile, 72 pixels dont 48 visibles, donc
ni carré ni blanc autour. Trois calques : le fond (ciel, soleil, bureaux allumés), le boss de face cerné de nuit, et sa
silhouette pour les icônes à thème.

  layers(planche) -> {"icone_fond", "icone_boss", "icone_mono"} : octets PNG (planche : comme poche_icone.icon, ou None)
"""
import random, struct, zlib

from poche_icone import NIGHT, decode, encode

GRID, SCALE = 72, 6  # 432 px : 108 dp en xxxhdpi
TOP = 16  # haut du personnage
CLEAR = (0, 0, 0, 0)
SKY = ((0, "5b3a8c"), (18, "8f4796"), (25, "c9568a"), (32, "ef7b6d"), (39, "ff9f5a"), (46, "ffc46b"))
TOWERS = ((8, 9, 36), (17, 7, 29), (24, 5, 40), (45, 6, 37), (51, 8, 27), (59, 8, 38))  # x, largeur, toit


def _rgb(h):
    return tuple(bytes.fromhex(h)) + (255,)


def _background():
    px = [[_rgb([c for y0, c in SKY if y >= y0][-1])] * GRID for y in range(GRID)]
    for y in range(GRID):
        for x in range(GRID):
            if (x - 36) ** 2 + (y - 34) ** 2 <= 15.4 ** 2:
                px[y][x] = _rgb("ffe08a")
    rnd = random.Random(4)  # toujours les mêmes fenêtres
    for x, w, top in TOWERS:
        for y in range(top, GRID):
            px[y][x:x + w] = [_rgb("2b2350")] * w
        for y in range(top + 2, 60, 4):
            for xx in range(x + 1, x + w - 2, 3):
                if rnd.random() < .6:
                    for dy in (0, 1):
                        px[y + dy][xx:xx + 2] = [_rgb("ffd166")] * 2
    return px


def _figure(sheet):
    """Le personnage de face (rangée 2, image 0), cerné d'un pixel de nuit, centré sur la toile ; vide sans planche."""
    out = [[CLEAR] * GRID for _ in range(GRID)]
    try:
        w, h, cell = decode(sheet, (0, 128, 64, 192)) if sheet else (0, 0, [])
    except (AssertionError, KeyError, zlib.error, struct.error, IndexError, ValueError):
        return out
    on = [(x, y) for y in range(len(cell)) for x in range(len(cell[y])) if cell[y][x][3] > 110] if w >= 64 and h >= 192 else []
    if not on:
        return out
    x0, x1, y0 = min(x for x, _ in on), max(x for x, _ in on), min(y for _, y in on)
    dx, dy = (GRID - (x1 - x0)) // 2 - x0, TOP + 1 - y0
    for ink in (True, False):
        for x, y in on:
            for ox, oy in ((0, 1), (0, -1), (1, 0), (-1, 0)) if ink else ((0, 0),):
                if 0 <= y + dy + oy < GRID and 0 <= x + dx + ox < GRID:
                    out[y + dy + oy][x + dx + ox] = NIGHT if ink else cell[y][x][:3] + (255,)
    return out


def _mono(fig):
    """Les traits sombres seulement : Android les teinte aux couleurs du fond d'écran."""
    return [[(0, 0, 0, 255) if p[3] and (p[0] * 3 + p[1] * 6 + p[2]) / 10 < 95 else CLEAR for p in r] for r in fig]


def _png(px):
    return encode([[p for p in r for _ in range(SCALE)] for r in px for _ in range(SCALE)])


def layers(sheet=None):
    fig = _figure(sheet)
    return {"icone_fond": _png(_background()), "icone_boss": _png(fig), "icone_mono": _png(_mono(fig))}
