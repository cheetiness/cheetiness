"""Genera las escenas del búho en assets/.   python tools/scenes.py"""
import math, random, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
from owl import C, KEY, W as OW, H as OH, GY, CX, art, owl, palette, put

OUT = Path(__file__).resolve().parent.parent / "assets"
OUT.mkdir(exist_ok=True)
BAYER = np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]) / 16
N, MS = 96, 90                                  # fotogramas y duración de cada uno

def sky(w, h, seed, stars):
    """Estrellas sueltas sobre transparente; el resplandor nocturno lo pone save_webp."""
    a = np.zeros((h, w), np.uint8); rnd = random.Random(seed)
    for _ in range(stars):
        a[rnd.randrange(h), rnd.randrange(w)] = C[rnd.choice(["deep", "deep", "slate", "lilac"])]
    return a

def smooth(v):
    v = np.clip(v, 0, 1); return v * v * (3 - 2 * v)

def save_webp(back, frames, name, scale, glow, ms=MS):
    """WebP animado con transparencia real: el fondo se disuelve en la página y el búho queda nítido.

    back: capa fija (planeta, estrellas); glow: centro y radios del resplandor, en píxeles nativos."""
    h, w = back.shape; H2, W2 = h * scale, w * scale
    y, x = np.mgrid[0:H2, 0:W2] / scale
    gx, gy, rx, ry = glow
    halo = smooth(1 - np.hypot((x - gx) / rx, (y - gy) / ry)) * .7
    ex, ey = w * .2, h * .24                    # lo que toca el margen también se apaga
    edge = smooth(np.minimum(x, w - x) / ex) * smooth(np.minimum(y, h - y) / ey)
    halo = halo * smooth(np.minimum(np.minimum(x, w - x) / 6, np.minimum(y, h - y) / 6))
    up = lambda a: np.kron(a, np.ones((scale, scale), np.uint8))
    lut = np.array(palette(), np.uint8).reshape(-1, 3); night = np.array([74, 63, 75], np.uint8)
    seq, dur = [], []
    for f in frames:
        if seq and np.array_equal(seq[-1], f): dur[-1] += ms
        else: seq.append(f); dur.append(ms)
    ims = []; ub = up(back)
    for f in seq:
        uf = up(f); front = uf != ub; solid = uf > 0
        # las estrellas del fondo se mezclan con el resplandor; planeta y mesa se apagan en el borde
        alpha = np.where(front & solid, 1.0, np.where(solid, np.maximum(edge, halo * edge), halo))
        rgb = np.where(solid[..., None], lut[uf], night)
        ims.append(Image.fromarray(np.dstack([rgb, np.round(alpha * 255).astype(np.uint8)]).astype(np.uint8), "RGBA"))
    ims[0].save(OUT / name, save_all=True, append_images=ims[1:], duration=dur, loop=0, lossless=True, method=4, quality=70, minimize_size=True)
    print(f"{name:24} {ims[0].size} {len(ims):3} fotogramas {(OUT / name).stat().st_size / 1024:6.0f} KB")
    return ims

def dot(a, x, y, c):
    x, y = int(x), int(y)
    if 0 <= y < a.shape[0] and 0 <= x < a.shape[1]: a[y, x] = C[c]

def twinkle(a, x, y, phase, c="white"):
    """Destello en cruz de la referencia: crece y se apaga."""
    p = phase % 24
    r = 2 if 4 <= p < 9 else 1 if p < 12 else 0
    dot(a, x, y, c if p < 14 else "slate")
    for i in range(1, r + 1):
        for dx, dy in ((i,0),(-i,0),(0,i),(0,-i)): dot(a, x+dx, y+dy, c)

def ring(a, x, y, c="cyan"):
    for dx, dy in ((1,0),(2,0),(0,1),(0,2),(3,1),(3,2),(1,3),(2,3)): dot(a, x+dx, y+dy, c)

def planet(a, cx, cy, r, seed=3):
    h, w = a.shape; y, x = np.mgrid[0:h, 0:w]; d = np.hypot(x + .5 - cx, y + .5 - cy); m = d <= r
    depth = (r - d) / r * 5.5 + (x - cx) / r * .5
    lvl = np.floor(depth + BAYER[y % 4, x % 4]).astype(int).clip(0, 3)
    a[m] = np.array([C["violet"], C["deep"], C["dusk"], C["midnight"]], np.uint8)[lvl][m]
    a[m & (d > r - 1.1)] = C["lilac"]
    rnd = random.Random(seed)
    for _ in range(9):                          # cráteres
        t = rnd.uniform(-2.3, -.8); q = r - rnd.uniform(4, 11); ex, ey = cx + math.cos(t) * q, cy + math.sin(t) * q
        for i in range(rnd.choice([2, 3, 5])): dot(a, ex + i, ey, "dusk"); 

def orbit_pts(cx, cy, rx, ry, rot, n):
    for i in range(n):
        t = 2 * math.pi * i / n; x, y = rx * math.cos(t), ry * math.sin(t)
        yield t, cx + x * math.cos(rot) - y * math.sin(rot), cy + x * math.sin(rot) + y * math.cos(rot)

# --- guion del búho: respira, parpadea, mira el saludo, se asoma y aletea ---
def acting(f):
    p = dict(breath=1 if f % 24 >= 13 else 0)
    if f in (10, 13, 57, 60, 61, 64): p["eyes"] = "half"
    if f in (11, 12, 58, 59, 62, 63): p["eyes"] = "closed"
    if 18 <= f < 48: p["face"] = -1 if f in (18, 47) else -2
    if 26 <= f < 42: p["lean"] = -1
    # toma impulso con las alas arriba y sube cuando las baja
    flap = {72:("half",0), 73:("wide",0), 74:("up",0), 75:("up",0), 76:("wide",1), 77:("half",2), 78:("half",2), 79:("wide",1),
            80:("up",0), 81:("up",0), 82:("wide",1), 83:("half",2), 84:("half",1)}
    if f in flap: p["wings"], p["hop"], p["breath"] = (flap[f][0],) * 2, flap[f][1], 0
    if 71 <= f < 88: p["eyes"] = "happy"
    return p

# --- hero ------------------------------------------------------------------
def hero(w, h, ox, ground, orb, spark, rings, stars, r):
    base = sky(w, h, 7, stars)
    pts = list(orbit_pts(*orb, 400)); back = base.copy()
    for t, x, y in pts:
        if int(t * 200 / math.pi) % 6 < 3: dot(back, x, y, "deep")
    planet(back, ox, ground + r, r)
    frames = []
    for f in range(N):
        a = back.copy(); t0 = 2 * math.pi * f / N
        _, mx, my = min(pts, key=lambda p: abs(p[0] - t0))
        front = math.sin(t0) > 0
        def moon():
            for dx, dy, c in ((0,0,"cyan"),(1,0,"electric"),(0,1,"electric"),(1,1,"deep"),(0,-1,"cyan"),(-1,0,"white"),(-1,-1,"cyan"),(-1,1,"cyan"),(1,-1,"electric")):
                dot(a, mx + dx, my + dy, c)
        if not front: moon()
        for i, (x, y, c) in enumerate(spark): twinkle(a, x, y, f + i * 7, c)
        for x, y in rings: ring(a, x, y + (1 if f % 48 >= 24 else 0), "lilac")
        if front: moon()
        put(a, owl(**acting(f)), ox - CX, ground - GY)
        frames.append(a)
    return back, frames

# Letras de los dibujos sueltos
K = {**KEY, "w": C["white"], "c": C["cyan"], "b": C["electric"], "v": C["violet"], "l": C["lilac"], "d": C["deep"], "o": C["void"], "s": C["slate"]}

# --- la siesta en su planeta (junto a "Sobre mí") ---------------------------
Z_BIG, Z_SMALL = art(["ccc", "..c", ".c.", "c..", "ccc"], K), art(["ll", ".l", "l.", "ll"], K)

def nap(n=60):
    back = sky(n, n, 33, 16); planet(back, 30, 46 + 40, 40, 5); frames = []
    for f in range(96):
        a = back.copy(); b = 1 if f % 24 >= 12 else 0
        # A mitad del sueño entreabre los ojos, mira a un lado y vuelve a dormirse
        eyes = "half" if f in (54, 55, 70, 71) else "open" if 56 <= f < 70 else "closed"
        if f in (62, 63): eyes = "closed"
        face = 0 if not 58 <= f < 68 else -1 if f in (58, 67) else -2
        put(a, owl(eyes=eyes, sit=1, breath=b, face=face, wings=("tuck", "tuck")), 30 - CX, 46 - GY)
        for i, (spr, x) in enumerate(((Z_SMALL, 45), (Z_BIG, 48))):
            t = (f + i * 14) % 48
            # cada Z completa su recorrido; ninguna nace si va a despertarse antes de que termine
            if t < 32 and not 20 <= f - t < 80: put(a, spr, x + t // 12, 22 - i * 4 - t // 4)
        frames.append(a)
    return back, frames

# --- el búho programando (junto a Tech Stack) ----------------------------------
LAPTOP = art(["llllllllllllllllllllll"] + ["lvvvvvvvvvvvvvvvvvvvvl"] * 4 + ["lvvvvvvvvvccvvvvvvvvvl", "lvvvvvvvvccccvvvvvvvvl", "lvvvvvvvvvccvvvvvvvvvl"]
             + ["lvvvvvvvvvvvvvvvvvvvvl"] * 3 + ["dddddddddddddddddddddd"], K)
GLYPHS = [art(["..c...c..", ".c...c.c.", "c...c...c"[:9], ".c.c...c.", "..c...c.."], K), art([".ll..ll.", ".l....l.", "l......l", ".l....l.", ".ll..ll."], K),
          art(["b..b", "....", "b..b", ".bb."], K)]

def coding(n=60):
    back = sky(n, n, 51, 18); frames = []
    back[53:] = C["deep"]; back[53] = C["lilac"]; back[54] = C["violet"]
    for f in range(64):
        a = back.copy(); typing = f < 44; b = 1 if f % 16 >= 9 else 0
        p = dict(breath=b, eyes="closed" if f in (20, 21, 50, 51) else "open", face=0 if not 46 <= f < 60 else 1 if f in (46, 59) else 2)
        for i, (g, x) in enumerate(zip(GLYPHS, (4, 48, 44))):
            t = (f + i * 21) % 64
            if t < 4 or t >= 40: g = np.where(g > 0, C["deep"], 0).astype(np.uint8)   # entra y sale atenuado
            if t < 44: put(a, g, x + round(math.sin(t / 6)), 34 - t // 2)
        beat = f // 2 % 2                       # las alas teclean por turnos
        put(a, owl(wings=("type", "type"), lift=(beat, 1 - beat) if typing else (0, 0), **p), n // 2 - CX, 53 - GY)
        put(a, LAPTOP, n // 2 - 11, 42)
        frames.append(a)
    return back, frames

def make_hero():
    # El saludo es texto del README; aquí solo va el búho sobre su planeta
    scene = hero(80, 58, 40, 46, (39, 27, 33, 10, -.2),
                 [(66, 8, "white"), (11, 40, "cyan"), (14, 12, "lilac"), (69, 34, "white")], [(56, 5)], 22, 60)
    save_webp(*scene, "hero.webp", 8, (40, 28, 42, 31))[0].save(OUT / "hero-still.png", optimize=True)

def make_nap(): save_webp(*nap(), "nap.webp", 8, (30, 30, 33, 33))
def make_coding(): save_webp(*coding(), "coding.webp", 8, (30, 32, 33, 33))

SCENES = {"hero": make_hero, "nap": make_nap, "coding": make_coding}

if __name__ == "__main__":
    # Sin argumentos genera todo; con nombres, solo esas escenas:  python tools/scenes.py hero nap
    names = sys.argv[1:] or list(SCENES)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for job in [pool.submit(SCENES[n]) for n in names]: job.result()
