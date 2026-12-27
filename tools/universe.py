"""Dibuja las contribuciones públicas como un mapa estelar.   python tools/universe.py <usuario>

Solo biblioteca estándar. Si GitHub no responde o cambia el formato, falla sin tocar los SVG anteriores.
También se detiene si el calendario incluye actividad de repositorios privados.
"""
import json, os, re, sys, urllib.request
from datetime import date, timedelta
from pathlib import Path
from pixel import PALETTE

FONT = json.loads((Path(__file__).resolve().parent / "nunito.json").read_text(encoding="utf-8"))
BIG, SMALL = 9.8, 5                              # tamaños de letra, en unidades del dibujo

def text_width(s, size):
    g = FONT["glyphs"]; return sum(g.get(ch, g[" "])[0] for ch in s) * size / FONT["em"]

OUT = Path(__file__).resolve().parent.parent / "assets"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
STAR = {  # nivel de GitHub (0-4) -> píxeles (dx, dy, color)
    0: [(0,0,"dusk")],
    1: [(0,0,"lilac"),(1,0,"violet"),(-1,0,"violet"),(0,1,"violet"),(0,-1,"violet")],
    2: [(0,0,"white"),(1,0,"lilac"),(-1,0,"lilac"),(0,1,"lilac"),(0,-1,"lilac")],
    3: [(0,0,"white")] + [(s*i*a, s*i*b, "cyan") for s in (1,-1) for i in (1,2) for a, b in ((1,0),(0,1))],
    4: [(0,0,"white")] + [(s*i*a, s*i*b, "white" if i == 1 else "cyan") for s in (1,-1) for i in (1,2) for a, b in ((1,0),(0,1))]
       + [(a, b, "cyan") for a in (1,-1) for b in (1,-1)],
}

def get(url, **extra):
    head = {"User-Agent": "profile-readme", **extra}
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        head["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=30) as r:
        return r.read().decode()

def contributions(user):
    html = get(f"https://github.com/users/{user}/contributions")
    days = {date.fromisoformat(d): int(l) for d, l in re.findall(r'data-date="([\d-]+)"[^>]*?data-level="(\d)"', html)}
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", html)
    if len(days) < 300 or not total: raise SystemExit("GitHub cambió el formato del calendario; no se modifica nada.")
    return dict(sorted(days.items())), int(total[1].replace(",", ""))

def assert_public_only(user, days):
    """Se detiene si el calendario suma actividad privada (opción "Private contributions" del perfil)."""
    for y, m in sorted({(d.year, d.month) for d, lvl in days.items() if lvl}):
        end = date(y + m // 12, m % 12 + 1, 1) - timedelta(1)
        page = get(f"https://github.com/{user}?action=show&controller=profiles&tab=contributions&user_id={user}"
                   f"&from={y}-{m:02}-01&to={end}", **{"X-Requested-With": "XMLHttpRequest", "Accept": "text/html"})
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))
        if "Contribution activity" not in text: raise SystemExit("No se pudo comprobar la privacidad; no se modifica nada.")
        if re.search(r"contributions? in private repositor", text, re.I):
            raise SystemExit("El calendario incluye contribuciones privadas; no se modifica nada.")

def languages(user):
    """Bytes por lenguaje en repositorios públicos propios. En Flutter solo cuenta Dart: el resto es plantilla."""
    sums = {}
    for repo in json.loads(get(f"https://api.github.com/users/{user}/repos?per_page=100&type=owner")):
        if repo["fork"] or repo["private"] or repo["name"].lower() == user.lower(): continue
        langs = json.loads(get(repo["languages_url"]))
        if "Dart" in langs: langs = {"Dart": langs["Dart"]}
        for k, v in langs.items(): sums[k] = sums.get(k, 0) + v
    total = sum(sums.values()) or 1
    return [(k, v / total) for k, v in sorted(sums.items(), key=lambda i: -i[1])[:5]]

def longest_streak(days):
    best = run = 0
    for lvl in days.values():
        run = run + 1 if lvl else 0; best = max(best, run)
    return best

def line(p, q):
    n = max(abs(q[0]-p[0]), abs(q[1]-p[1]), 1)
    return [(round(p[0]+(q[0]-p[0])*i/n), round(p[1]+(q[1]-p[1])*i/n)) for i in range(n + 1)]

class Canvas:
    def __init__(self, w, h): self.w, self.h, self.px, self.live, self.words, self.used = w, h, {}, [], [], {}
    def dot(self, x, y, c): self.px[(x, y)] = c
    def text(self, s, x, y, c, size=BIG, center=False):
        """Texto como trazos (se ve igual en todas partes); y es la línea base."""
        if center: x -= text_width(s, size) / 2
        k, out = size / FONT["em"], []
        for ch in s:
            w, d = FONT["glyphs"].get(ch, FONT["glyphs"][" "])
            if d: self.used[ch] = d; out.append(f'<use href="#g{ord(ch)}" transform="translate({x:.2f} {y:.2f}) scale({k:.5f} {-k:.5f})"/>')
            x += w * k
        self.words.append(f'<g fill="{PALETTE[c]}">{"".join(out)}</g>'); return x
    @staticmethod
    def paths(px):
        rows, out = {}, []
        for (x, y), c in px.items(): rows.setdefault((c, y), []).append(x)
        by = {}
        for (c, y), xs in sorted(rows.items()):
            xs.sort(); s = p = xs[0]
            for x in xs[1:] + [None]:
                if x is not None and x == p + 1: p = x; continue
                by.setdefault(c, []).append(f"M{s} {y}h{p-s+1}v1h-{p-s+1}z"); s = p = x
        return "".join(f'<path fill="{PALETTE[c]}" d="{"".join(d)}"/>' for c, d in by.items())
    def svg(self, title):
        live = "".join(f'<g class="s" style="animation-delay:-{i*.7%5:.1f}s">{self.paths(p)}</g>' for i, p in enumerate(self.live))
        defs = "".join(f'<path id="g{ord(ch)}" d="{d}"/>' for ch, d in sorted(self.used.items()))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w*4}" height="{self.h*4}" '
                f'shape-rendering="crispEdges" role="img" aria-label="{title}"><title>{title}</title>'
                "<style>.s{animation:t 5s steps(4) infinite}@keyframes t{0%,70%,to{opacity:1}85%{opacity:.35}}"
                "@media(prefers-reduced-motion:reduce){.s{animation:none}}</style>" f"<defs>{defs}</defs>"
                f'<rect width="100%" height="100%" fill="#0D1117"/>{self.paths(self.px)}{live}<g shape-rendering="geometricPrecision">{"".join(self.words)}</g></svg>\n')

def draw(days, total, langs, weeks, w):
    small = w < 200; dates = list(days); last = dates[-1]
    first_sunday = dates[0] - timedelta((dates[0].weekday() + 1) % 7)
    last_col = (last - first_sunday).days // 7; skip = max(0, last_col + 1 - weeks)
    step = 5; x0 = (w - (weeks - 1) * step) // 2
    stats = [(str(total), "contributions", "contribuciones"), (str(sum(1 for v in days.values() if v)), "active days", "días activos"),
             (str(longest_streak(days)), "day best streak", "días de mejor racha")]
    gy = 62 if small else 42
    h = gy + 7 * step + (20 + 12 * len(langs) + 2 if small else 40)
    c = Canvas(w, h)
    # Cifras
    for i, (n, en, es) in enumerate(stats):
        if small:
            y = 14 + i * 13; c.text(n, 10, y, "cyan"); c.text(en, 28, y, "white")
        else:
            cx = w * (2 * i + 1) / 6; x = cx - text_width(f"{n} {en}", BIG) / 2
            c.text(en, c.text(n + " ", x, 15, "cyan"), 15, "white"); c.text(es, cx, 23, "muted", SMALL, True)
    # Meses
    prev, end = None, -9
    for col in range(skip, last_col + 1):
        d = first_sunday + timedelta(7 * col + 6); x = x0 + (col - skip) * step
        if d.month != prev and x > end and x < w - 18:
            if prev is not None or d.day <= 14: c.text(MONTHS[d.month-1], x - 1, gy - 5, "muted", SMALL); end = x + 11
        prev = d.month
    # Constelaciones: une días activos separados por una semana o menos
    pos = lambda d: (x0 + ((d - first_sunday).days // 7 - skip) * step, gy + ((d.weekday() + 1) % 7) * step)
    shown = [d for d in dates if (d - first_sunday).days // 7 >= skip]
    active = [d for d in shown if days[d]]
    for d in shown:
        if not days[d]: c.dot(*pos(d), "dusk")
    for a, b in zip(active, active[1:]):
        if (b - a).days <= 7:
            for p in line(pos(a), pos(b)): c.dot(*p, "deep")
    for d in active:
        x, y = pos(d); star = {(x+dx, y+dy): k for dx, dy, k in STAR[days[d]]}
        for p in star: c.px.pop(p, None)
        c.live.append(star) if days[d] >= 2 else c.px.update(star)
    # Lenguajes
    ly = gy + 7 * step + 5; tint = ["cyan", "lilac", "violet", "deep", "white"]
    c.text("Languages in public repos / Lenguajes en repos públicos", w / 2, ly, "muted", 4.6 if small else SMALL, True)
    if small:
        for i, (n, v) in enumerate(langs):
            y = ly + 14 + i * 12; c.text(n, 10, y, "white")
            for x in range(68, 68 + max(1, round(46 * v))):
                for r in range(3): c.dot(x, y - 5 + r, tint[i])
            c.text(f"{v*100:.0f}%", 140 - text_width(f"{v*100:.0f}%", BIG), y, "white")
    else:
        x, span = 12, w - 24
        for i, (n, v) in enumerate(langs):
            stop = min(x + max(2, round(span * v)), w - 12) if i < len(langs) - 1 else w - 12
            for xx in range(x, stop - 1):
                for r in range(4): c.dot(xx, ly + 5 + r, tint[i])
            x = stop
        labels = [f"{n} {v*100:.0f}%" for n, v in langs]
        rows, gap = [[]], 10                    # tantas filas centradas como hagan falta, sin encoger la letra
        for i, t in enumerate(labels):
            used = sum(text_width(labels[k], BIG) + 5 + gap for k in rows[-1])
            if rows[-1] and used + text_width(t, BIG) + 5 > w - 24: rows.append([])
            rows[-1].append(i)
        for r, row in enumerate(rows):
            y = ly + 22 + r * 13
            x = (w - sum(text_width(labels[i], BIG) + 5 for i in row) - gap * (len(row) - 1)) / 2
            for i in row:
                for dy in range(3):
                    for dx in range(3): c.dot(round(x) + dx, y - 5 + dy, tint[i])
                x = c.text(labels[i], round(x) + 5, y, "white") + gap
        c.h = ly + 22 + (len(rows) - 1) * 13 + 7
    return c

if __name__ == "__main__":
    user = sys.argv[1]
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", user): raise SystemExit("Usuario no válido")
    days, total = contributions(user); assert_public_only(user, days); langs = languages(user)
    title = f"{total} contributions in the last year; public repo languages: " + ", ".join(f"{n} {v*100:.0f}%" for n, v in langs)
    svgs = {"universe-map.svg": draw(days, total, langs, 53, 288).svg(title), "universe-map-mobile.svg": draw(days, total, langs, 27, 150).svg(title)}
    for name, svg in svgs.items():
        (OUT / name).write_text(svg, encoding="utf-8", newline="\n"); print(name, len(svg) // 1024, "KB")
    print(title)
