"""El búho blanco, pieza a pieza. Rejilla nativa: 1 carácter = 1 píxel. Requiere numpy y Pillow."""
import numpy as np
from PIL import Image
from pixel import PALETTE

NAMES = ["clear"] + list(PALETTE)
C = {n: i for i, n in enumerate(NAMES)}
KEY = {".": 0, "#": C["white"], "g": C["feather"], "e": C["eye"]}
W, H, CX, GY = 48, 44, 24, 39            # lienzo, eje de simetría y fila de las patas

def art(rows, key=KEY):
    return np.array([[key[c] for c in r] for r in rows], np.uint8)

HEAD = art([
    "..#..................#..",
    "..##................##..",
    ".#####..########..#####.",
    ".#g##################g#.",
    "..gg################gg..",
    "..g##################g..",
    "..####################..",
    ".######################.",
    ".######################.",
    "########################",
    "########################",
    "########################",
    "########################",
    "########################",
    "########################",
    ".######################."])
TORSO = art([
    "########################",
    "########################",
    "########################",
    ".######################.",
    ".#####g##g####g##g#####.",
    ".######g###gg###g######.",
    ".######################.",
    ".######################.",
    ".########g####g########.",
    ".######################.",
    "..####################..",
    "...##################...",
    "....################....",
    ".....#ggg######ggg#.....",
])
FEET = art(["gggg....gggg", "g..g....g..g"])
# Ala derecha: (fila respecto a los hombros, columna respecto al eje, dibujo). La izquierda es su reflejo.
WINGS = {
    "rest": (1, 9, ["####...", "#####..", "g#####.", "g#####.", "#######", ".g#####", ".g#####", "...#.#."]),
    "tuck": (2, 9, ["####..", "#####.", "g####.", "g#####", ".g####", ".g####", "...#.#"]),
    # Aleteo: la misma ala, con el mismo largo, girando desde el hombro
    "half": (1, 9, ["####.....", "######...", "#######..", "g#######.", "g########", ".g######.", "...####.."]),
    "wide": (1, 9, ["#######...", "#########.", "##########", "g########.", ".g######..", "...###...."]),
    "up":   (-3, 9, [".......##.", ".....#####", "....######", "..#######.", "#########.", "########..", "#######...", "######....", "g###......"]),
    # Teclear: el codo hacia fuera y la punta escondida tras la pantalla
    "type": (1, 9, ["####...", "#####..", "g#####.", "g######", "#######", "#######", "######.", "#####.."]),
}

def put(dst, src, x, y):
    """Copia src sobre dst con transparencia, recortando en los bordes."""
    h, w = src.shape; x0, y0 = max(x, 0), max(y, 0); x1, y1 = min(x + w, dst.shape[1]), min(y + h, dst.shape[0])
    if x1 <= x0 or y1 <= y0: return
    s = src[y0-y:y1-y, x0-x:x1-x]; d = dst[y0:y1, x0:x1]; d[s > 0] = s[s > 0]

def head(eyes="open", face=0):
    a = np.zeros((22, 24), np.uint8); put(a, HEAD, 0, 3)
    def dot(x, y, c):
        if 0 <= x + face < 24: a[y + 3, x + face] = C[c]
    for s in (0, 1):
        ex = 17 if s else 6
        if eyes == "open": pts = [(0,10),(0,11),(0,12)]
        elif eyes == "half": pts = [(0,11),(0,12)]
        elif eyes == "happy": pts = [(-2,12),(-1,11),(0,11),(1,11),(2,12)]
        else: pts = [(-2,11),(-1,12),(0,12),(1,12),(2,11)]
        for dx, y in pts: dot(ex + dx, y, "eye")
    for x, y in [(11,12),(12,12),(11,13),(12,13),(12,14)]: dot(x, y, "beak")
    return a

def wing(kind, side):
    dy, dx, rows = WINGS[kind]; w = art(rows)
    return (w, CX + dx, dy) if side > 0 else (w[:, ::-1], CX - dx - w.shape[1], dy)

def owl(eyes="open", face=0, lean=0, wings=("rest", "rest"), lift=(0, 0), breath=0, sit=0, hop=0):
    """La cabeza es una pieza rígida: respira (breath) y se asoma (lean) moviéndose entera, nunca se deforma."""
    a = np.zeros((H, W), np.uint8); top = GY - 31 - hop + sit * 2
    if not sit: put(a, FEET, CX - 6, top + 30)
    b = TORSO.copy()
    put(a, b, CX - 12, top + 16)
    if sit:
        a[top+28, CX-8:CX+8] = C["white"]; a[top+29, CX-7:CX-3] = C["feather"]; a[top+29, CX+3:CX+7] = C["feather"]
        a[top+29, CX-3:CX+3] = C["white"]
    for s, kind, up in zip((-1, 1), wings, lift):
        w, x, dy = wing(kind, s); put(a, w, x, top + 16 + dy - up)
    put(a, head(eyes, face), CX - 12 + lean, top - 3 + breath)
    return a

def palette():
    pal = [255, 0, 255]
    for v in PALETTE.values(): pal += [int(v[i:i+2], 16) for i in (1, 3, 5)]
    return pal

def to_image(a, scale=1):
    im = Image.fromarray(np.kron(a, np.ones((scale, scale), np.uint8))); im.putpalette(palette()); return im
