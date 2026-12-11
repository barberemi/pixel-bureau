"""Icône de l'écran d'accueil du Bureau de poche, en Python pur (sans Pillow : tools/templates.py l'appelle à chaque
publication du cron poche, avec le python3 du système).

64 × 64 sur le fond de nuit de l'appli : l'enseigne de l'équipe en haut (réglage enseigne, « LE BUREAU » par défaut),
le boss en buste au milieu (sa planche fournie, image de face, détouré de blanc), « PIXEL » en bas. L'appli l'agrandit
sans lissage (poche/app.js, setIcon) et la pose comme icône avant « Ajouter à l'écran d'accueil ».

  icon(enseigne, planche)  -> octets PNG (planche : PNG d'une planche de sprite 64 px, ou None : sans personnage)
"""
import base64, struct, unicodedata, zlib

SIZE = 64
NIGHT = (21, 24, 38, 255)   # --night de poche/index.html
INK = (243, 239, 224, 255)
GOLD = (255, 209, 102, 255)
BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)
BUST = 38  # lignes du personnage gardées sous le haut de sa tête : le buste, qui laisse respirer « PIXEL »

# police 3 × 5 de l'enseigne (majuscules sans accent, chiffres, quelques signes)
SMALL = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110",
    "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101",
    "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111",
    "M": "101111111101101", "N": "101111111111101", "O": "111101101101111", "P": "111101111100100",
    "Q": "010101101110011", "R": "110101110101101", "S": "111100111001111", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101",
    "Y": "101101010010010", "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111",
    "2": "110001010100111", "3": "110001010001110", "4": "101101111001001", "5": "111100110001110",
    "6": "011100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001110",
    "-": "000000111000000", ".": "000000000000010", "'": "010010000000000", "&": "010101010101011",
    "!": "010010010000010", "+": "000010111010000", " ": "00" * 5,
}
# police 5 × 7 de « PIXEL »
BIG = {
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
}


def _small(c):
    bits = SMALL[c]
    w = len(bits) // 5
    return [bits[i * w:(i + 1) * w] for i in range(5)]


def label(text):
    """L'enseigne telle qu'elle tient en haut de l'icône : majuscules sans accent, signes connus, 56 px au plus (les
    coins arrondis de l'écran d'accueil mordent les bords)."""
    t = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().upper()
    t = " ".join("".join(c for c in t if c in SMALL).split())
    while " " in t and _width(t, _small) > SIZE - 8:  # mot entier d'abord, puis lettre à lettre
        t = t.rsplit(" ", 1)[0]
    while t and _width(t, _small) > SIZE - 8:
        t = t[:-1]
    return t or "LE BUREAU"


def _width(word, glyph):
    return sum(len(glyph(c)[0]) + 1 for c in word) - 1


# --- PNG ---------------------------------------------------------------------------------------------------------


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def decode(data, box=None):
    """PNG 8 bits (ou palette 1 à 8 bits), sans entrelacement -> (largeur, hauteur, lignes de pixels RGBA). box
    (x0, y0, x1, y1) : seulement ce rectangle (les filtres se lisent quand même jusqu'à y1)."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "pas un PNG"
    pos, idat, plte, trns = 8, b"", None, b""
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            plte = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat += body
    assert not inter, "PNG entrelacé"
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    assert depth == 8 or ctype == 3, "profondeur non gérée"
    bits = depth * channels
    stride, bpp = (w * bits + 7) // 8, max(1, bits // 8)
    x0, y0, x1, y1 = box or (0, 0, w, h)
    raw, rows, prev = zlib.decompress(idat), [], bytearray(stride)
    for y in range(min(h, y1)):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b, c = prev[i], prev[i - bpp] if i >= bpp else 0
            line[i] = (line[i] + (0, a, b, (a + b) // 2, _paeth(a, b, c))[f]) & 255
        prev = line
        if y < y0:
            continue
        if ctype == 3:
            idx = [(line[(x * depth) // 8] >> (8 - depth - (x * depth) % 8)) & ((1 << depth) - 1) for x in range(x0, min(w, x1))]
            rows.append([tuple(plte[3 * i:3 * i + 3]) + ((trns[i] if i < len(trns) else 255),) for i in idx])
        else:
            px = [tuple(line[x * channels:(x + 1) * channels]) for x in range(x0, min(w, x1))]
            conv = {0: lambda p: (p[0],) * 3 + (255,), 2: lambda p: p + (255,), 4: lambda p: (p[0],) * 3 + (p[1],), 6: lambda p: p}[ctype]
            rows.append([conv(p) for p in px])
    return w, h, rows


def encode(rows):
    """Lignes de pixels RGBA -> PNG à palette (une icône a peu de couleurs : le message ntfy reste petit)."""
    colors = sorted({p for r in rows for p in r})
    assert len(colors) <= 256
    index = {c: i for i, c in enumerate(colors)}
    raw = b"".join(b"\x00" + bytes(index[p] for p in r) for r in rows)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    alpha = bytes(c[3] for c in colors).rstrip(b"\xff")
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 3, 0, 0, 0))
            + chunk(b"PLTE", b"".join(bytes(c[:3]) for c in colors)) + (chunk(b"tRNS", alpha) if alpha else b"")
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# --- composition -------------------------------------------------------------------------------------------------


def bust(sheet):
    """Le personnage de face (planche de sprite : rangée 2, image 0, cases de 64 px), coupé à son contour puis à BUST
    lignes, détouré d'un pixel blanc ; None s'il n'y a rien à montrer."""
    w, h, cell = decode(sheet, (0, 128, 64, 192))
    if w < 64 or h < 192:
        return None
    on = [(x, y) for y in range(64) for x in range(64) if cell[y][x][3] > 40]
    if not on:
        return None
    x0, y0 = min(x for x, _ in on), min(y for _, y in on)
    x1, y1 = max(x for x, _ in on), min(max(y for _, y in on), y0 + BUST - 1)
    fw, fh = x1 - x0 + 3, y1 - y0 + 3
    out = [[None] * fw for _ in range(fh)]
    for x, y in on:
        if y > y1:
            continue
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                out[y - y0 + 1 + dy][x - x0 + 1 + dx] = out[y - y0 + 1 + dy][x - x0 + 1 + dx] or WHITE
    for x, y in on:
        if y <= y1:
            out[y - y0 + 1][x - x0 + 1] = cell[y][x]
    return out


def _blend(dst, src):
    a = src[3] / 255
    return tuple(round(src[i] * a + dst[i] * (1 - a)) for i in range(3)) + (255,)


def _text(px, word, glyph, cy, color):
    h = len(glyph(word[0]))
    y0, x0 = cy - h // 2, (SIZE - _width(word, glyph)) // 2
    for dx, dy, col in ((1, 1, BLACK), (0, 0, color)):
        x = x0
        for c in word:
            g = glyph(c)
            for yy, row in enumerate(g):
                for xx, b in enumerate(row):
                    if b == "1" and 0 <= x + xx + dx < SIZE and 0 <= y0 + yy + dy < SIZE:
                        px[y0 + yy + dy][x + xx + dx] = col
            x += len(g[0]) + 1


def icon(enseigne, sheet=None):
    """Les octets PNG de l'icône (64 × 64). Sans planche lisible : l'enseigne et « PIXEL » seuls, séparés d'un trait."""
    px = [[NIGHT] * SIZE for _ in range(SIZE)]
    word = label(enseigne)
    try:
        fig = bust(sheet) if sheet else None
    except (AssertionError, KeyError, zlib.error, struct.error, IndexError, ValueError):
        fig = None
    if fig:
        _text(px, word, _small, 6, INK)
        fw = len(fig[0])
        ox, oy = (SIZE - fw) // 2, 12
        for y, r in enumerate(fig):
            for x, p in enumerate(r):
                if p and 0 <= ox + x < SIZE and 0 <= oy + y < 51:
                    px[oy + y][ox + x] = _blend(px[oy + y][ox + x], p)
        _text(px, "PIXEL", lambda c: BIG[c], 57, GOLD)
    else:
        _text(px, word, _small, 20, INK)
        for x in range(14, 50):
            px[31][x] = GOLD
        _text(px, "PIXEL", lambda c: BIG[c], 43, GOLD)
    return encode(px)


def data_png(src):
    """Octets d'une planche donnée en data:image/png;base64 (sprites.json), None sinon."""
    if isinstance(src, str) and src.startswith("data:image/png;base64,"):
        try:
            return base64.b64decode(src.split(",", 1)[1])
        except ValueError:
            return None
    return None
