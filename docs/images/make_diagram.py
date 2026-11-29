"""Architecture diagram for airgapped-rag-mcp: static PNG + looping GIF frames.

  python make_diagram.py OUT_DIR [--frames]
  cd OUT_DIR
  ffmpeg -y -framerate 20 -i frames/f%03d.png -vf "palettegen=max_colors=128:stats_mode=diff" pal.png
  ffmpeg -y -framerate 20 -i frames/f%03d.png -i pal.png -lavfi "paletteuse=dither=none:diff_mode=rectangle" -loop 0 architecture.gif
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

S = 2                      # supersampling factor
W, H = 1600, 860           # base canvas
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
FONT = "/usr/share/fonts/opentype/inter/Inter-{}.otf"
SYM = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

C = {
    "bg": "#FFFFFF", "ink": "#111827", "muted": "#6B7280", "line": "#CBD5E1",
    "lap": "#2563EB", "lap_bg": "#EFF6FF", "srv": "#0F766E", "srv_bg": "#F0FDFA",
    "cable": "#EA580C", "box": "#FFFFFF", "hl": "#F59E0B", "hl_bg": "#FEF3C7",
    "q": "#2563EB", "ok": "#16A34A", "pdf": "#DC2626", "no": "#B91C1C",
}


def f(weight, size):
    return ImageFont.truetype(FONT.format(weight), size * S)


def sx(v):
    return int(round(v * S))


def P(*xy):
    return [sx(v) for v in xy]


def text(d, xy, s, font, fill, anchor="la"):
    d.text(P(*xy), s, font=font, fill=fill, anchor=anchor)


def rbox(d, x0, y0, x1, y1, r, fill, outline=None, width=2):
    d.rounded_rectangle(P(x0, y0, x1, y1), radius=sx(r), fill=fill, outline=outline, width=sx(width) if outline else 0)


def arrow(d, x0, y0, x1, y1, color, width=3, head=10, dash=None):
    if dash:
        L = math.hypot(x1 - x0, y1 - y0)
        n = int(L // (dash * 2))
        for i in range(n + 1):
            a, b = i * 2 * dash / L, min((i * 2 + 1) * dash / L, 1)
            d.line(P(x0 + (x1 - x0) * a, y0 + (y1 - y0) * a, x0 + (x1 - x0) * b, y0 + (y1 - y0) * b),
                   fill=color, width=sx(width))
    else:
        d.line(P(x0, y0, x1, y1), fill=color, width=sx(width))
    ang = math.atan2(y1 - y0, x1 - x0)
    pts = [(x1, y1),
           (x1 - head * math.cos(ang - 0.45), y1 - head * math.sin(ang - 0.45)),
           (x1 - head * math.cos(ang + 0.45), y1 - head * math.sin(ang + 0.45))]
    d.polygon([(sx(a), sx(b)) for a, b in pts], fill=color)


# ---------------------------------------------------------------- layout
ROW1, ROW2 = 300, 575
STAGES = [  # (label, sub, x0, x1)
    ("inbox", "Samba share", 600, 712),
    ("watcher", "new files", 736, 848),
    ("OCR?", "scans only", 872, 974),
    ("chunk", "parent / child", 998, 1118),
    ("embed", "bge-m3 + BM25", 1142, 1286),
]
QDRANT = (1336, 230, 1530, 650)
MCP = (880, 520, 1230, 640)
LAP_A = (70, 250, 400, 350)     # R:\ drop folder
LAP_B = (70, 525, 400, 625)     # Claude client


def base(highlight=()):
    img = Image.new("RGB", (W * S, H * S), C["bg"])
    d = ImageDraw.Draw(img)

    # title
    text(d, (40, 26), "airgapped-rag-mcp", f("Bold", 34), C["ink"])
    text(d, (40, 72), "Local PDF library for Claude on a separate, offline device", f("Regular", 19), C["muted"])

    # laptop panel
    rbox(d, 40, 120, 430, 770, 22, C["lap_bg"], C["lap"], 2)
    text(d, (64, 140), "YOUR LAPTOP", f("Bold", 17), C["lap"])
    text(d, (64, 166), "normal internet (e.g. Wi-Fi)", f("Regular", 16), C["muted"])
    for (x0, y0, x1, y1), title, sub, key in ((LAP_A, "R:\\ drop folder", "copy PDFs here (Samba)", "drop"),
                                              (LAP_B, "Claude Code / Desktop", "MCP client  ·  answers with citations", "claude")):
        on = key in highlight
        rbox(d, x0, y0, x1, y1, 14, C["hl_bg"] if on else C["box"], C["hl"] if on else C["lap"], 3 if on else 2)
        text(d, (x0 + 20, y0 + 22), title, f("SemiBold", 22), C["ink"])
        text(d, (x0 + 20, y0 + 58), sub, f("Regular", 15), C["muted"])
    text(d, (64, 700), "Your documents never leave the server.", f("Medium", 15), C["lap"])
    text(d, (64, 724), "Only the results Claude reads reach the laptop.", f("Regular", 15), C["muted"])

    # cable
    cx = 495
    d.line(P(cx, 150, cx, 740), fill=C["cable"], width=sx(6))
    for y in (150, 740):
        d.ellipse(P(cx - 9, y - 9, cx + 9, y + 9), fill=C["cable"])
    for dx, line in ((-20, "direct Ethernet cable"), (20, "DHCP  ·  no gateway")):
        lab = Image.new("RGBA", (sx(220), sx(30)), (0, 0, 0, 0))
        ImageDraw.Draw(lab).text((sx(110), sx(15)), line, font=f("SemiBold", 15), fill=C["cable"], anchor="mm")
        lab = lab.rotate(90, expand=True)
        img.paste(lab, (sx(cx + dx) - lab.width // 2, sx(437) - lab.height // 2), lab)

    # server panel
    rbox(d, 560, 120, 1560, 770, 22, C["srv_bg"], C["srv"], 2)
    text(d, (584, 140), "AIR-GAPPED SERVER", f("Bold", 17), C["srv"])
    text(d, (584, 166), "mini PC / home server  ·  Debian  ·  CPU only", f("Regular", 16), C["muted"])
    # no-internet badge
    rbox(d, 1338, 136, 1540, 176, 20, "#FEE2E2", C["no"], 2)
    gx, gy = 1362, 156
    d.ellipse(P(gx - 11, gy - 11, gx + 11, gy + 11), outline=C["no"], width=sx(2))
    d.line(P(gx - 11, gy, gx + 11, gy), fill=C["no"], width=sx(2))
    d.ellipse(P(gx - 5, gy - 11, gx + 5, gy + 11), outline=C["no"], width=sx(2))
    d.line(P(gx - 13, gy + 13, gx + 13, gy - 13), fill=C["no"], width=sx(3))
    text(d, (1384, 156), "NO INTERNET", f("Bold", 15), C["no"], "lm")

    text(d, (600, 214), "1  Ingest", f("Bold", 16), C["srv"])
    text(d, (600, 490), "2  Search", f("Bold", 16), C["srv"])

    # pipeline stages
    for i, (lab_, sub, x0, x1) in enumerate(STAGES):
        on = lab_ in highlight
        rbox(d, x0, ROW1 - 46, x1, ROW1 + 46, 12, C["hl_bg"] if on else C["box"], C["hl"] if on else C["srv"], 3 if on else 2)
        text(d, ((x0 + x1) / 2, ROW1 - 10), lab_, f("SemiBold", 19), C["ink"], "mm")
        text(d, ((x0 + x1) / 2, ROW1 + 18), sub, f("Regular", 12), C["muted"], "mm")
        nxt = STAGES[i + 1][2] if i + 1 < len(STAGES) else QDRANT[0]
        arrow(d, x1 + 2, ROW1, nxt - 4, ROW1, C["srv"], 2, 8)
    text(d, (600, ROW1 + 64), "OCRmyPDF for scans  ·  sections from PDF bookmarks  ·  ~0.7 chunks/s on 4 cores",
         f("Regular", 13), C["muted"])

    # qdrant cylinder
    x0, y0, x1, y1 = QDRANT
    on = "qdrant" in highlight
    fill, out = (C["hl_bg"], C["hl"]) if on else (C["box"], C["srv"])
    d.rectangle(P(x0, y0 + 22, x1, y1 - 22), fill=fill)
    d.line(P(x0, y0 + 22, x0, y1 - 22), fill=out, width=sx(2))
    d.line(P(x1, y0 + 22, x1, y1 - 22), fill=out, width=sx(2))
    d.ellipse(P(x0, y1 - 44, x1, y1), fill=fill, outline=out, width=sx(2))
    d.rectangle(P(x0 + 1, y1 - 46, x1 - 1, y1 - 22), fill=fill)
    d.ellipse(P(x0, y0, x1, y0 + 44), fill=fill, outline=out, width=sx(2))
    cx_ = (x0 + x1) / 2
    text(d, (cx_, 330), "Qdrant", f("Bold", 24), C["ink"], "mm")
    for k, line in enumerate(["vector database", "dense + sparse", "page text", "local only"]):
        text(d, (cx_, 372 + k * 28), line, f("Regular", 14), C["muted"], "mm")

    # mcp server
    x0, y0, x1, y1 = MCP
    on = "mcp" in highlight
    rbox(d, x0, y0, x1, y1, 14, C["hl_bg"] if on else C["box"], C["hl"] if on else C["srv"], 3 if on else 2)
    text(d, (x0 + 20, y0 + 26), "MCP server", f("SemiBold", 21), C["ink"], "lm")
    text(d, (x0 + 20, y0 + 60), "search_docs  ·  get_pages  ·  list_docs", f("Regular", 15), C["muted"], "lm")
    text(d, (x0 + 20, y0 + 90), "hybrid search, fused with RRF", f("Regular", 13), C["muted"], "lm")
    arrow(d, x1 + 4, ROW2 - 10, QDRANT[0] - 4, ROW2 - 10, C["srv"], 2, 8)
    arrow(d, QDRANT[0] - 4, ROW2 + 12, x1 + 4, ROW2 + 12, C["srv"], 2, 8)

    # laptop -> server flows
    arrow(d, LAP_A[2] + 4, ROW1, STAGES[0][2] - 4, ROW1, C["lap"], 3, 11, dash=9)
    arrow(d, LAP_B[2] + 4, ROW2 - 10, MCP[0] - 4, ROW2 - 10, C["lap"], 3, 11, dash=9)
    arrow(d, MCP[0] - 4, ROW2 + 12, LAP_B[2] + 4, ROW2 + 12, C["ok"], 3, 11, dash=9)

    # footer
    text(d, (40, 806), "Free and open source: Qdrant · Ollama bge-m3 · BM25 · PyMuPDF · OCRmyPDF · MCP Python SDK",
         f("Regular", 15), C["muted"])
    return img, d


# ---------------------------------------------------------------- tokens
def token_pdf(d, x, y):
    rbox(d, x - 16, y - 21, x + 16, y + 21, 4, "#FFFFFF", C["pdf"], 2)
    d.rectangle(P(x - 16, y + 2, x + 16, y + 16), fill=C["pdf"])
    text(d, (x, y + 9), "PDF", f("Bold", 10), "#FFFFFF", "mm")
    for k in range(3):
        d.line(P(x - 10, y - 13 + k * 5, x + 10, y - 13 + k * 5), fill=C["line"], width=sx(2))


def token_circle(d, x, y, color, sym):
    d.ellipse(P(x - 17, y - 17, x + 17, y + 17), fill=color)
    d.text(P(x, y + 1), sym, font=ImageFont.truetype(SYM, 18 * S), fill="#FFFFFF", anchor="mm")


def caption(d, s):
    rbox(d, 600, 682, 1530, 742, 12, "#FFFFFF", C["line"], 2)
    text(d, (620, 712), s, f("Medium", 18), C["ink"], "lm")


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):
    return t * t * (3 - 2 * t)


def path_pos(points, t):
    segs = [(points[i], points[i + 1]) for i in range(len(points) - 1)]
    lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs]
    dist = t * sum(lens)
    for (a, b), L in zip(segs, lens):
        if dist <= L:
            u = dist / L if L else 0
            return lerp(a[0], b[0], u), lerp(a[1], b[1], u)
        dist -= L
    return points[-1]


INGEST = [(LAP_A[0] + 300, ROW1)] + [((x0 + x1) / 2, ROW1) for _, _, x0, x1 in STAGES] + [((QDRANT[0] + QDRANT[2]) / 2, ROW1)]
QUERY = [(LAP_B[0] + 300, ROW2 - 10), ((MCP[0] + MCP[2]) / 2, ROW2 - 10), ((QDRANT[0] + QDRANT[2]) / 2, ROW2 - 10)]
RESULT = [((QDRANT[0] + QDRANT[2]) / 2, ROW2 + 12), ((MCP[0] + MCP[2]) / 2, ROW2 + 12), (LAP_B[0] + 300, ROW2 + 12)]


def frame(t):
    """t in [0,1): one loop."""
    if t < 0.08:
        hl, tok, cap = {"drop"}, ("pdf", INGEST[0]), "1  Drop a PDF into R:\\ on the laptop"
    elif t < 0.50:
        u = ease((t - 0.08) / 0.42)
        x, y = path_pos(INGEST, u)
        hl = {s[0] for s in STAGES if s[2] - 20 <= x <= s[3] + 20}
        if x > QDRANT[0]:
            hl = {"qdrant"}
        tok, cap = ("pdf", (x, y)), "1  The server extracts, chunks and embeds it, offline"
    elif t < 0.56:
        hl, tok, cap = {"qdrant"}, None, "1  Indexed: stored in the local vector database"
    elif t < 0.60:
        hl, tok, cap = {"claude"}, ("q", QUERY[0]), "2  Ask Claude a question"
    elif t < 0.75:
        u = ease((t - 0.60) / 0.15)
        x, y = path_pos(QUERY, u)
        hl = {"mcp"} if x < QDRANT[0] - 20 else {"qdrant"}
        tok, cap = ("q", (x, y)), "2  Claude calls search_docs over the cable"
    elif t < 0.90:
        u = ease((t - 0.75) / 0.15)
        x, y = path_pos(RESULT, u)
        hl = {"mcp"} if x > LAP_B[2] + 40 else {"claude"}
        tok, cap = ("ok", (x, y)), "3  Best sections return, with document and page numbers"
    else:
        hl, tok, cap = {"claude"}, None, "3  Claude answers with citations, e.g. [manual, p. 90]"
    img, d = base(hl)
    caption(d, cap)
    if tok:
        kind, (x, y) = tok
        if kind == "pdf":
            token_pdf(d, x, y)
        elif kind == "q":
            token_circle(d, x, y, C["q"], "?")
        else:
            token_circle(d, x, y, C["ok"], "\u2713")
    return img


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    img, _ = base()
    img.resize((W, H), Image.LANCZOS).save(OUT / "architecture.png", optimize=True)
    if "--frames" in sys.argv:
        n = 120
        fd = OUT / "frames"
        fd.mkdir(exist_ok=True)
        for i in range(n):
            frame(i / n).resize((1200, int(H * 1200 / W)), Image.LANCZOS).save(fd / f"f{i:03d}.png")
    print("ok")
