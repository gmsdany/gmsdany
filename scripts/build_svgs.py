"""
build_svgs.py — gera todos os SVGs animados do README (pasta assets/).

    python scripts/build_svgs.py

Tudo aqui é SVG puro com animações CSS (sem JavaScript, sem fontes
externas), porque é o que o GitHub consegue renderizar dentro de <img>.

Truques usados:
  * "digitação": um clipPath que anda para a direita em steps(),
    revelando o texto letra a letra, com um cursor rosa acompanhando;
  * textLength em todo texto monoespaçado, para que qualquer fonte do
    sistema (Consolas, Menlo, DejaVu...) ocupe exatamente a mesma largura;
  * animações em loop sincronizadas por animation-delay + mesma duração.
"""
from __future__ import annotations

import html
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

# ───────────────────────────── paleta ─────────────────────────────
BG = "#0A0710"
PANEL = "#100A16"
PANEL2 = "#160F1E"
BORDER = "#2E1F38"
PINK = "#FF2E88"
PINK2 = "#FF7AB6"
BLUSH = "#FFC2DD"
LILAC = "#B48CFF"
MINT = "#7DFFC4"
GOLD = "#FFD38A"
TEXT = "#F3E8EF"
DIM = "#8A7590"
DIMMER = "#4E3F58"
TERM_BG = "#0C0812"

FONT = ("'JetBrains Mono','Fira Code','Cascadia Code','SF Mono',Menlo,Consolas,"
        "'DejaVu Sans Mono','Liberation Mono',monospace")
CW = 0.6  # largura de um caractere, em em


def esc(s: str) -> str:
    return html.escape(s, quote=False)


class SVG:
    """Acumula elementos e keyframes; cuida dos ids únicos."""

    def __init__(self, w: int, h: int, title: str):
        self.w, self.h, self.title = w, h, title
        self.defs: list[str] = []
        self.css: list[str] = []
        self.body: list[str] = []
        self.n = 0

    def uid(self, prefix: str = "k") -> str:
        self.n += 1
        return f"{prefix}{self.n}"

    def add(self, s: str) -> None:
        self.body.append(s)

    # ── texto monoespaçado (segmentos coloridos) ──
    def text(self, x, y, segs, fs, *, weight=400, anchor="start", cls="", style="",
             extra="") -> str:
        if isinstance(segs, str):
            segs = [(segs, TEXT)]
        n = sum(len(t) for t, _ in segs)
        spans = "".join(f'<tspan fill="{c}">{esc(t)}</tspan>' for t, c in segs)
        c = f' class="{cls}"' if cls else ""
        st = f' style="{style}"' if style else ""
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{fs}" font-weight="{weight}" '
                f'text-anchor="{anchor}" textLength="{n * CW * fs:.1f}" lengthAdjust="spacing" '
                f'xml:space="preserve"{c}{st}{extra}>{spans}</text>')

    # ── linha digitada uma única vez (fica congelada no final) ──
    def typed(self, x, y, segs, fs, start, *, cps=34.0, keep_cursor=False,
              weight=400) -> float:
        if isinstance(segs, str):
            segs = [(segs, TEXT)]
        n = sum(len(t) for t, _ in segs)
        cw = CW * fs
        w = n * cw
        dur = max(0.12, n / cps)
        clip, k = self.uid("c"), self.uid("ty")
        top, hgt = y - fs * 0.98, fs * 1.32
        # máscara que anda para a direita em steps(): revela uma letra por vez,
        # sem nenhum retângulo visível por cima (funciona sobre gradientes/brilho)
        self.defs.append(f'<clipPath id="{clip}"><rect x="{x - w - 2:.1f}" y="{top - 2:.1f}" '
                         f'width="{w + 2:.1f}" height="{hgt + 4:.1f}" style="animation:{k} {dur:.2f}s steps({n},end) '
                         f'{start:.2f}s forwards"/></clipPath>')
        self.css.append(f"@keyframes {k}{{to{{transform:translateX({w:.1f}px)}}}}")
        end = start + dur + 0.05
        self.add(f'<g clip-path="url(#{clip})">' + self.text(x, y, segs, fs, weight=weight) + "</g>")
        # cursor que acompanha a digitação
        self.add(f'<rect x="{x:.1f}" y="{top + 1:.1f}" width="{cw:.1f}" height="{hgt - 2:.1f}" fill="{PINK}" '
                 f'style="opacity:0;animation:{k} {dur:.2f}s steps({n},end) {start:.2f}s forwards,'
                 f'on .01s linear {start:.2f}s forwards,off .01s linear {end:.2f}s forwards"/>')
        if keep_cursor:  # cursor final piscando para sempre
            self.add(f'<rect x="{x + w:.1f}" y="{top + 1:.1f}" width="{cw:.1f}" height="{hgt - 2:.1f}" fill="{PINK}" '
                     f'style="opacity:0;animation:blink 1s steps(1) {end:.2f}s infinite"/>')
        return start + dur

    def render(self, extra_css: str = "", bg_rect: bool = False) -> str:
        base_css = f"""
text{{font-family:{FONT};}}
@keyframes on{{to{{opacity:1}}}}
@keyframes off{{to{{opacity:0}}}}
@keyframes blink{{0%,49%{{opacity:1}}50%,100%{{opacity:0}}}}
.hide{{opacity:0}}
"""
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{esc(self.title)}">',
               f"<title>{esc(self.title)}</title>",
               "<defs>", *self.defs, "</defs>",
               "<style>", base_css, extra_css, *self.css, "</style>"]
        if bg_rect:
            out.append(f'<rect width="{self.w}" height="{self.h}" fill="{BG}"/>')
        out += self.body
        out.append("</svg>")
        return "\n".join(out)


def appear(t: float, dur: float = 0.01) -> str:
    """estilo: invisível até t, depois aparece."""
    return f"opacity:0;animation:on {dur}s linear {t:.2f}s forwards"


def window(s: SVG, x, y, w, h, title: str, *, glow=True) -> None:
    """moldura de terminal: fundo, barra de título, três 'luzes'."""
    gid = s.uid("wg")
    s.defs.append(f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">'
                  f'<stop offset="0" stop-color="{PINK}" stop-opacity=".9"/>'
                  f'<stop offset=".45" stop-color="{BORDER}"/>'
                  f'<stop offset="1" stop-color="{LILAC}" stop-opacity=".7"/></linearGradient>')
    s.add(f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="14" fill="{PANEL}" '
          f'stroke="url(#{gid})" stroke-width="1.2"/>')
    s.add(f'<path d="M{x + 14} {y + .5}H{x + w - 14}a13.5 13.5 0 0 1 13.5 13.5V{y + 34}H{x + .5}'
          f'V{y + 14}a13.5 13.5 0 0 1 13.5-13.5z" fill="{PANEL2}"/>')
    s.add(f'<line x1="{x + 1}" y1="{y + 34.5}" x2="{x + w - 1}" y2="{y + 34.5}" stroke="{BORDER}"/>')
    for i, c in enumerate((PINK, LILAC, DIMMER)):
        s.add(f'<circle cx="{x + 22 + i * 18}" cy="{y + 17.5}" r="5.5" fill="{c}"/>')
    s.add(s.text(x + w / 2, y + 22, [(title, DIM)], 12, anchor="middle"))


def scanlines(s: SVG, x, y, w, h) -> None:
    pid = s.uid("sl")
    s.defs.append(f'<pattern id="{pid}" width="4" height="4" patternUnits="userSpaceOnUse">'
                  f'<rect width="4" height="1" fill="#fff" opacity=".025"/></pattern>')
    s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#{pid})" pointer-events="none"/>')


def write(name: str, svg: str) -> None:
    path = ASSETS / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8")
    print(f"  {path.relative_to(ROOT)}  {len(svg) / 1024:.1f} KB")


# ════════════════════════════ 1. BOOT (hero) ════════════════════════════
def build_boot() -> None:
    W, H = 900, 430
    s = SVG(W, H, "DANY/OS inicializando — Danielly Gomes, dev fullstack em formação")
    window(s, 0, 0, W, H, "dany@os — tty1 — boot ♡")
    s.defs.append(f'<radialGradient id="glow" cx=".5" cy=".5" r=".5">'
                  f'<stop offset="0" stop-color="{PINK}" stop-opacity=".28"/>'
                  f'<stop offset="1" stop-color="{PINK}" stop-opacity="0"/></radialGradient>')
    s.defs.append('<filter id="neon" x="-20%" y="-50%" width="140%" height="200%">'
                  '<feGaussianBlur in="SourceAlpha" stdDeviation="7" result="b"/>'
                  f'<feFlood flood-color="{PINK}" flood-opacity=".85"/><feComposite in2="b" operator="in" result="g"/>'
                  '<feMerge><feMergeNode in="g"/><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')

    # ── fase 1: log de boot ──
    s.add('<g style="animation:off .35s ease-in 6.1s forwards">')
    fs, x0, y = 13, 26, 66
    t = s.typed(x0, y, [("guest@github", PINK2), (":~$ ", DIM), ("boot dany.os --user=gmsdany", TEXT)],
                fs, 0.35)
    cols = 104
    rows = [
        ("0.0012", "mounting /home/dany", "OK", MINT),
        ("0.0420", "loading kernel module curiosidade.ko", "OK", MINT),
        ("0.0871", "starting java.runtime + spring-boot", "OK", MINT),
        ("0.1203", "starting web.ui (typescript · angular · react)", "OK", MINT),
        ("0.1597", "linking doctum-caratinga/ciencia-da-computacao", "OK", MINT),
        ("0.1988", "attaching cwi-software/estagio-fullstack", "OK", MINT),
        ("0.2310", "injecting girlhood.css", "OK", PINK),
        ("0.2711", "compiling future.exe", "WIP", GOLD),
    ]
    t += 0.35
    for i, (ts, label, st, col) in enumerate(rows):
        y += 25
        head = f"[ {ts} ] "
        tail = f"[ {st:^3} ]"
        dots = " " + "." * (cols - len(head) - len(label) - len(tail) - 2) + " "
        segs = [(head, DIMMER), (label, TEXT), (dots, DIMMER), ("[ ", DIM), (f"{st:^3}", col), (" ]", DIM)]
        s.add(f'<g style="{appear(t + i * 0.3)}">{s.text(x0, y, segs, fs)}</g>')
    t += len(rows) * 0.3 + 0.2
    y += 38
    label = "loading DANY/OS  "
    bar_n = 50
    s.add(f'<g style="{appear(t)}">' + s.text(x0, y, [(label, LILAC)], fs) + "</g>")
    bx = x0 + len(label) * CW * fs
    s.add(f'<g style="{appear(t)}">' + s.text(bx, y, [("░" * bar_n, DIMMER)], fs) + "</g>")
    s.add(f'<g style="{appear(t)}">')
    s.typed(bx, y, [("█" * bar_n, PINK)], fs, t + 0.05, cps=bar_n / 1.15)
    s.add("</g>")
    s.add(f'<g style="{appear(t + 1.25)}">' + s.text(bx + (bar_n + 2) * CW * fs, y, [("100%", PINK2)], fs) + "</g>")
    s.add("</g>")

    # ── fase 2: título ──
    T0 = 6.45
    s.add(f'<ellipse cx="450" cy="215" rx="380" ry="130" fill="url(#glow)" style="{appear(T0, 1.2)}"/>')
    s.add(f'<g style="{appear(T0)}">')
    s.typed(450 - 23 * CW * 13 / 2, 132, [("// hello, world. eu sou", DIM)], 13, T0 + 0.1)
    big = "DANIELLY GOMES"
    bfs = 62
    ty = 214
    # camadas do glitch
    s.add(f'<g class="g1">{s.text(450, ty, [(big, LILAC)], bfs, weight=800, anchor="middle")}</g>')
    s.add(f'<g class="g2">{s.text(450, ty, [(big, PINK)], bfs, weight=800, anchor="middle")}</g>')
    s.add(f'<g filter="url(#neon)" class="g0">{s.text(450, ty, [(big, TEXT)], bfs, weight=800, anchor="middle")}</g>')
    # fatia que "escorrega" de vez em quando
    s.defs.append(f'<clipPath id="slice"><rect x="0" y="{ty - 32}" width="900" height="11"/></clipPath>')
    s.add(f'<g clip-path="url(#slice)"><g class="g3">{s.text(450, ty, [(big, PINK2)], bfs, weight=800, anchor="middle")}</g></g>')
    s.add("</g>")
    s.add(f'<g style="{appear(T0 + 0.8)}">')
    sub = [("dev fullstack em formação", TEXT), ("  ·  ", PINK), ("ciência da computação", TEXT),
           ("  ·  ", PINK), ("CWI Software", TEXT)]
    n = sum(len(a) for a, _ in sub)
    t2 = s.typed(450 - n * CW * 14 / 2, 262, sub, 14, T0 + 0.9, cps=55)
    call = [("> mas pode me chamar de ", DIM), ("dany", PINK)]
    n = sum(len(a) for a, _ in call)
    s.typed(450 - (n + 1) * CW * 16 / 2, 312, call, 16, t2 + 0.35, cps=22, keep_cursor=True, weight=700)
    s.add("</g>")

    # brilhos ✦ (o toque girlhood, discreto)
    for i, (sx, sy, sz) in enumerate([(120, 120, 18), (790, 150, 14), (160, 300, 11), (755, 300, 20), (690, 108, 9)]):
        s.add(f'<text x="{sx}" y="{sy}" font-size="{sz}" fill="{PINK2 if i % 2 else LILAC}" '
              f'style="opacity:0;animation:twinkle 2.6s ease-in-out {T0 + 0.6 + i * 0.45:.2f}s infinite">✦</text>')

    # rodapé de status
    s.add(f'<g style="{appear(T0 + 0.4, .6)}">')
    s.add(f'<line x1="26" y1="370" x2="874" y2="370" stroke="{BORDER}"/>')
    s.add(s.text(26, 396, [("● ", MINT), ("online", DIM), ("   ⌁ ", PINK), ("Tarumirim, MG · Brasil", DIM)], 12))
    s.add(s.text(874, 396, [("java ", DIM), ("· ", PINK), ("spring ", DIM), ("· ", PINK), ("ts ", DIM), ("· ", PINK),
                            ("angular ", DIM), ("· ", PINK), ("react ", DIM), ("· ", PINK), ("sql", DIM)], 12, anchor="end"))
    s.add("</g>")
    scanlines(s, 1, 35, W - 2, H - 36)
    css = """
@keyframes twinkle{0%,100%{opacity:0;transform:scale(.6)}50%{opacity:1;transform:scale(1)}}
text{transform-box:fill-box;transform-origin:center}
.g1{opacity:.75;animation:gl1 3.8s steps(1) 7s infinite}
.g2{opacity:.8;animation:gl2 3.8s steps(1) 7s infinite}
.g3{opacity:0;animation:gl3 3.8s steps(1) 7s infinite}
.g0{animation:gl0 3.8s steps(1) 7s infinite}
@keyframes gl0{0%,88%,100%{transform:none}90%{transform:translate(2px,0)}94%{transform:translate(-1px,0)}}
@keyframes gl1{0%,88%,100%{transform:translate(-3px,0)}89%{transform:translate(-7px,2px)}92%{transform:translate(5px,-1px)}95%{transform:translate(-4px,1px)}}
@keyframes gl2{0%,88%,100%{transform:translate(3px,0)}89%{transform:translate(6px,-2px)}92%{transform:translate(-5px,1px)}95%{transform:translate(3px,0)}}
@keyframes gl3{0%,88%,100%{opacity:0;transform:none}89%{opacity:1;transform:translate(14px,0)}91%{opacity:1;transform:translate(-10px,0)}93%{opacity:0}}
"""
    write("boot.svg", s.render(css))


# ════════════════════════════ 2. NEOFETCH ════════════════════════════
def build_neofetch() -> None:
    art = (ASSETS / "portrait.txt").read_text(encoding="utf-8").rstrip("\n").split("\n")
    pfs, plh = 6.9, 8.0
    W = 900
    H = int(78 + len(art) * plh + 34)
    s = SVG(W, H, "neofetch: retrato ASCII da Dany e informações do sistema")
    window(s, 0, 0, W, H, "dany@os: ~ — neofetch")
    s.typed(26, 62, [("dany@os", PINK2), (":~$ ", DIM), ("neofetch --ascii=self --decode", TEXT)], 13, 0.3)

    s.defs.append(f'<linearGradient id="pg" gradientUnits="userSpaceOnUse" x1="0" y1="80" x2="0" y2="{H - 30}">'
                  f'<stop offset="0" stop-color="{BLUSH}"/><stop offset=".45" stop-color="{PINK2}"/>'
                  f'<stop offset=".8" stop-color="{PINK}"/><stop offset="1" stop-color="{LILAC}"/></linearGradient>')
    rnd = random.Random(7)
    glyphs = "01010110<>/{}[]#*"
    x0, y0, t0 = 26, 86, 1.0
    s.add('<g class="portrait">')
    for i, row in enumerate(art):
        if not row.strip():
            continue
        y = y0 + i * plh
        t = t0 + i * 0.028
        scr = "".join(c if c == " " else rnd.choice(glyphs) for c in row)
        s.add(f'<g style="opacity:0;animation:on .01s {t:.2f}s forwards,off .01s {t + 0.32:.2f}s forwards">'
              + s.text(x0, y, [(scr, LILAC)], pfs) + "</g>")
        band = " class=\"gb\"" if 27 <= i <= 30 else ""
        s.add(f'<g{band}><g style="{appear(t + 0.32)}">'
              + s.text(x0, y, [(row, "url(#pg)")], pfs) + "</g></g>")
    s.add("</g>")
    # scanline que varre o retrato para sempre
    ph = len(art) * plh
    s.defs.append(f'<linearGradient id="scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{PINK}" stop-opacity="0"/>'
                  f'<stop offset=".9" stop-color="{PINK}" stop-opacity=".22"/><stop offset="1" stop-color="{BLUSH}" stop-opacity=".7"/></linearGradient>')
    s.add(f'<rect x="{x0 - 6}" y="{y0 - 40}" width="{len(max(art, key=len)) * CW * pfs + 12:.0f}" height="34" fill="url(#scan)" '
          f'style="opacity:0;animation:scan 5.5s linear 3.2s infinite"/>')

    # ── informações ──
    ix, iy, fs, lh = 478, 134, 13, 27
    info_t = 2.0
    head = [("dany", PINK), ("@", DIM), ("cwi-software", LILAC)]
    lines = [
        ("nome", [("Danielly Gomes", TEXT), (" (Dany)", PINK2)]),
        ("os", [("DanyOS 2026 · build em formação", TEXT)]),
        ("uni", [("Ciência da Computação @ Doctum Caratinga", TEXT)]),
        ("work", [("Dev Fullstack (estágio) @ CWI Software", TEXT)]),
        ("trilha", [("Crescer Level 2 · CWI", TEXT)]),
        ("backend", [("Java · Spring Boot · SQL", TEXT)]),
        ("web", [("TypeScript · JavaScript · Angular · React", TEXT)]),
        ("também", [("Python · HTML · CSS · Git", TEXT)]),
        ("foco", [("backend + APIs REST", TEXT)]),
        ("próximo", [("DevOps → Segurança", TEXT)]),
        ("local", [("Tarumirim, MG · Brasil", TEXT)]),
        ("shell", [("curiosidade --aprender --construir", GOLD)]),
    ]
    s.add(f'<g style="{appear(info_t)}">' + s.text(ix, iy, head, 16, weight=700) + "</g>")
    s.add(f'<g style="{appear(info_t + .08)}">' + s.text(ix, iy + 14, [("─" * 20, DIMMER)], 13) + "</g>")
    for i, (k, v) in enumerate(lines):
        y = iy + 42 + i * lh
        segs = [(f"{k:<9}", PINK2)] + v
        s.add(f'<g style="{appear(info_t + 0.2 + i * 0.11)}">' + s.text(ix, y, segs, fs) + "</g>")
    # blocos de cor
    by = iy + 42 + len(lines) * lh + 4
    palette = [BG, "#2A1533", "#5B1D4A", "#A3195F", PINK, PINK2, BLUSH, LILAC]
    for i, c in enumerate(palette):
        s.add(f'<rect x="{ix + i * 34}" y="{by}" width="30" height="16" rx="3" fill="{c}" stroke="{BORDER}" '
              f'style="{appear(info_t + 1.7 + i * 0.07)}"/>')
    scanlines(s, 1, 35, W - 2, H - 36)
    css = f"""
@keyframes scan{{0%{{opacity:0;transform:translateY(0)}}4%{{opacity:1}}70%{{opacity:1;transform:translateY({ph + 34:.0f}px)}}71%,100%{{opacity:0;transform:translateY({ph + 34:.0f}px)}}}}
.gb{{animation:gb 6.5s steps(1) 4s infinite}}
@keyframes gb{{0%,90%,100%{{transform:none}}91%{{transform:translateX(7px)}}93%{{transform:translateX(-5px)}}95%{{transform:translateX(3px)}}}}
"""
    write("neofetch.svg", s.render(css))


# ════════════════════════════ 3. GIT LOG (trajetória) ════════════════════════════
def build_gitlog() -> None:
    W, H = 900, 372
    s = SVG(W, H, "git log da trajetória da Dany")
    window(s, 0, 0, W, H, "~/carreira — git log --graph")
    s.typed(26, 62, [("dany@os", PINK2), (":~/carreira$ ", DIM), ("git log --graph --oneline --all", TEXT)], 13, 0.3)
    fs, lh, top = 13.5, 34, 104
    mx, bx = 52, 82  # x da main e das branches futuras
    commits = [  # (linha, hash, mensagem, cor, ref, tipo)
        (0, "· · · · ·", [("feature/seguranca", LILAC), ("   próximo foco de aprendizado", DIM)], "future"),
        (1, "· · · · ·", [("feature/devops", LILAC), ("   iniciando: integração, entrega contínua e automação", DIM)], "future"),
        (2, "a17c0de", [("(HEAD → main) ", GOLD), ("wip: ", PINK), ("aprofundando Java + Spring Boot e APIs REST", TEXT)], "head"),
        (3, "3fa9b21", [("feat: ", PINK), ("dev fullstack em estágio @ CWI Software", TEXT)], "c"),
        (4, "9c2e7d4", [("feat: ", PINK), ("Crescer Level 2 @ CWI", TEXT)], "c"),
        (5, "51b0f3e", [("feat: ", PINK), ("Ciência da Computação @ Doctum Caratinga", TEXT)], "c"),
        (6, "0000001", [("init: ", PINK), ("curiosidade", TEXT)], "c"),
    ]
    ys = [top + i * lh for i in range(len(commits))]
    yb = ys[-1]
    yh = ys[2]
    # linha main desenhando de baixo pra cima (cronológico)
    L = yb - yh
    s.add(f'<path d="M{mx} {yb}V{yh}" stroke="{PINK}" stroke-width="2.4" fill="none" '
          f'stroke-dasharray="{L}" stroke-dashoffset="{L}" style="animation:draw 2.2s ease-out 1.2s forwards"/>')
    # branches futuras saindo do HEAD
    for j, yy in enumerate((ys[1], ys[0])):
        d = f"M{mx} {yh}C{mx} {yh - 18} {bx} {yh - 14} {bx} {yh - 30}V{yy}"
        s.add(f'<path d="{d}" stroke="{LILAC}" stroke-width="1.8" fill="none" stroke-dasharray="4 5" '
              f'style="{appear(3.6 + j * 0.35, .5)}"/>')
    order = [6, 5, 4, 3, 2]
    for k, idx in enumerate(order):
        tt = 1.2 + k * 0.5
        y = ys[idx]
        _, h, msg, kind = commits[idx]
        r = 7 if kind == "head" else 5.5
        s.add(f'<circle cx="{mx}" cy="{y}" r="{r}" fill="{PANEL}" stroke="{GOLD if kind == "head" else PINK}" '
              f'stroke-width="2.4" style="{appear(tt, .2)}"/>')
        if kind == "head":
            s.add(f'<circle cx="{mx}" cy="{y}" r="7" fill="none" stroke="{GOLD}" class="pulse" style="animation-delay:{tt + .3:.2f}s"/>')
        s.add(f'<g style="{appear(tt + .05, .3)}">' + s.text(118, y + 4.5, [(h + "  ", DIMMER)] + msg, fs) + "</g>")
    for j, idx in enumerate((1, 0)):
        tt = 3.9 + j * 0.35
        y = ys[idx]
        _, h, msg, _ = commits[idx]
        s.add(f'<circle cx="{bx}" cy="{y}" r="5" fill="{PANEL}" stroke="{LILAC}" stroke-width="2" stroke-dasharray="3 2.4" '
              f'style="{appear(tt, .3)}"/>')
        s.add(f'<g style="{appear(tt + .05, .3)}">' + s.text(118, y + 4.5, [("○ ○ ○ ○  ", DIMMER)] + msg, fs) + "</g>")
    s.add(f'<g style="{appear(5)}">')
    s.typed(26, H - 24, [("dany@os", PINK2), (":~/carreira$ ", DIM), ("", TEXT)], 13, 5, keep_cursor=True)
    s.add("</g>")
    scanlines(s, 1, 35, W - 2, H - 36)
    css = """
@keyframes draw{to{stroke-dashoffset:0}}
.pulse{opacity:0;transform-box:fill-box;transform-origin:center;animation:pulse 2s ease-out infinite}
@keyframes pulse{0%{opacity:.9;transform:scale(1)}100%{opacity:0;transform:scale(2.6)}}
"""
    write("gitlog.svg", s.render(css))


# ════════════════════════════ 4. HELLO WORLD LAB ════════════════════════════
K, S_, F, P, C_, N_, T_ = PINK, BLUSH, LILAC, DIM, DIMMER, GOLD, TEXT  # papéis de sintaxe

LANGS = [
    # (arquivo, nome, cor, [linhas: [(texto, cor)]], comando)
    ("Hello.java", "Java", "#F89820", [
        [("public class ", K), ("Hello", N_), (" {", P)],
        [("    public static void ", K), ("main", F), ("(String[] args) {", P)],
        [("        System.out.", T_), ("println", F), ("(", P), ('"Hello, World!"', S_), (");", P)],
        [("    }", P)],
        [("}", P)],
    ], "javac Hello.java && java Hello"),
    ("hello.js", "JavaScript", "#F7DF1E", [
        [("console", T_), (".", P), ("log", F), ("(", P), ('"Hello, World!"', S_), (");", P)],
    ], "node hello.js"),
    ("hello.py", "Python", "#4B8BBE", [
        [("print", F), ("(", P), ('"Hello, World!"', S_), (")", P)],
    ], "python hello.py"),
    ("hello.c", "C", "#A8B9CC", [
        [("#include ", K), ("<stdio.h>", S_)],
        [("", P)],
        [("int ", K), ("main", F), ("(", P), ("void", K), (") {", P)],
        [("    printf", F), ("(", P), ('"Hello, World!\\n"', S_), (");", P)],
        [("    return ", K), ("0", N_), (";", P)],
        [("}", P)],
    ], "gcc hello.c -o hello && ./hello"),
    ("hello.ts", "TypeScript", "#3178C6", [
        [("const ", K), ("greeting", T_), (": ", P), ("string", N_), (" = ", P), ('"Hello, World!"', S_), (";", P)],
        [("console", T_), (".", P), ("log", F), ("(greeting);", P)],
    ], "npx tsx hello.ts"),
    ("hello.cpp", "C++", "#659AD2", [
        [("#include ", K), ("<iostream>", S_)],
        [("", P)],
        [("int ", K), ("main", F), ("() {", P)],
        [("    std::cout ", T_), ("<< ", P), ('"Hello, World!"', S_), (" << ", P), ("std::endl", T_), (";", P)],
        [("    return ", K), ("0", N_), (";", P)],
        [("}", P)],
    ], "g++ hello.cpp -o hello && ./hello"),
    ("hello.sql", "SQL", "#336791", [
        [("SELECT ", K), ("'Hello, World!'", S_), (" AS ", K), ("greeting", T_), (";", P)],
    ], "psql -f hello.sql"),
    ("HelloController.java", "Spring Boot", "#6DB33F", [
        [("@RestController", N_)],
        [("public class ", K), ("HelloController", N_), (" {", P)],
        [("    @GetMapping", N_), ("(", P), ('"/hello"', S_), (")", P)],
        [("    public ", K), ("String ", N_), ("hello", F), ("() {", P)],
        [("        return ", K), ('"Hello, World!"', S_), (";", P)],
        [("    }", P)],
        [("}", P)],
    ], "curl localhost:8080/hello"),
    ("hello.go", "Go", "#00ADD8", [
        [("package ", K), ("main", T_)],
        [("", P)],
        [("import ", K), ('"fmt"', S_)],
        [("", P)],
        [("func ", K), ("main", F), ("() {", P)],
        [("    fmt.", T_), ("Println", F), ("(", P), ('"Hello, World!"', S_), (")", P)],
        [("}", P)],
    ], "go run hello.go"),
    ("Hello.jsx", "React", "#61DAFB", [
        [("export default function ", K), ("Hello", F), ("() {", P)],
        [("  return ", K), ("<h1>", F), ("Hello, World!", S_), ("</h1>", F), (";", P)],
        [("}", P)],
    ], "npm run dev"),
    ("Hello.cs", "C#", "#9B4F96", [
        [("Console", T_), (".", P), ("WriteLine", F), ("(", P), ('"Hello, World!"', S_), (");", P)],
    ], "dotnet run"),
    ("main.rs", "Rust", "#DEA584", [
        [("fn ", K), ("main", F), ("() {", P)],
        [("    println!", F), ("(", P), ('"Hello, World!"', S_), (");", P)],
        [("}", P)],
    ], "cargo run"),
    ("hello.component.ts", "Angular", "#DD0031", [
        [("@Component", N_), ("({", P)],
        [("  selector: ", T_), ("'app-hello'", S_), (",", P)],
        [("  template: ", T_), ("`<h1>Hello, World!</h1>`", S_)],
        [("})", P)],
        [("export class ", K), ("HelloComponent", N_), (" {}", P)],
    ], "ng serve"),
    ("hello.sh", "Bash", "#89E051", [
        [("#!/usr/bin/env bash", C_)],
        [("echo ", F), ('"Hello, World!"', S_)],
    ], "bash hello.sh"),
]


def build_hello() -> None:
    W, H = 900, 500
    s = SVG(W, H, "Hello, World! Lab — o mesmo Hello, World! executado em 14 linguagens")
    window(s, 0, 0, W, H, "~/hello-world-lab — polyglot runtime")
    n = len(LANGS)
    slot = 3.6
    T = n * slot
    css: list[str] = []
    kf_cache: dict[str, str] = {}

    def vis(start_in_slot: float, end_in_slot: float = slot - 0.05) -> str:
        """keyframes: visível de start..end dentro do slot (o delay cuida do resto)."""
        f = (end_in_slot - start_in_slot) / T * 100
        key = f"{f:.3f}"
        if key not in kf_cache:
            name = f"v{len(kf_cache)}"
            kf_cache[key] = name
            css.append(f"@keyframes {name}{{0%,{f:.3f}%{{opacity:1}}{f + 0.01:.3f}%,100%{{opacity:0}}}}")
        return kf_cache[key]

    def vstyle(i: int, a: float, b: float = slot - 0.05) -> str:
        return f"opacity:0;animation:{vis(a, b)} {T:.1f}s linear {i * slot + a:.2f}s infinite"

    def loop_typed(i, x, y, segs, fs, a, cps=60.0, cursor=True) -> float:
        """digitação que se repete a cada ciclo do laboratório."""
        nchar = sum(len(t) for t, _ in segs)
        if nchar == 0:
            return a
        cw = CW * fs
        w = nchar * cw
        dur = max(0.1, nchar / cps)
        clip, k = s.uid("c"), s.uid("lt")
        top, hgt = y - fs * 0.98, fs * 1.32
        p1 = dur / T * 100
        p2 = (dur + 0.18) / T * 100
        delay = f"{T:.1f}s linear {i * slot + a:.2f}s infinite"
        # máscara que revela o texto (mesma técnica do typed(), mas em loop)
        css.append(f"@keyframes {k}{{0%{{transform:translateX(0);animation-timing-function:steps({nchar},end)}}"
                   f"{p1:.3f}%,100%{{transform:translateX({w:.1f}px)}}}}")
        s.defs.append(f'<clipPath id="{clip}"><rect x="{x - w - 2:.1f}" y="{top - 2:.1f}" width="{w + 2:.1f}" '
                      f'height="{hgt + 4:.1f}" style="animation:{k} {delay}"/></clipPath>')
        s.add(f'<g clip-path="url(#{clip})">' + s.text(x, y, segs, fs) + "</g>")
        if cursor:  # cursor acompanha a digitação e some ao fim da linha
            ck = s.uid("lc")
            css.append(f"@keyframes {ck}{{0%{{transform:translateX(0);opacity:1;animation-timing-function:steps({nchar},end)}}"
                       f"{p1:.3f}%{{transform:translateX({w:.1f}px);opacity:1;animation-timing-function:steps(1,end)}}"
                       f"{p2:.3f}%,100%{{transform:translateX({w:.1f}px);opacity:0}}}}")
            s.add(f'<rect x="{x:.1f}" y="{top + 1:.1f}" width="{cw:.1f}" height="{hgt - 2:.1f}" fill="{PINK}" '
                  f'style="opacity:0;animation:{ck} {delay}"/>')
        return a + dur

    # ── sidebar ──
    sx, sw = 1, 214
    s.add(f'<rect x="{sx}" y="35" width="{sw}" height="{H - 36}" fill="{PANEL2}" opacity=".55"/>')
    s.add(f'<line x1="{sx + sw}" y1="35" x2="{sx + sw}" y2="{H - 1}" stroke="{BORDER}"/>')
    s.add(s.text(20, 62, [("EXPLORER", DIM), ("  lab/", PINK2)], 11, weight=700))
    for i, (fname, lname, col, _, _) in enumerate(LANGS):
        y = 90 + i * 28
        s.add(f'<rect x="8" y="{y - 17}" width="{sw - 14}" height="25" rx="6" fill="{PINK}" fill-opacity=".14" '
              f'stroke="{PINK}" stroke-opacity=".55" style="{vstyle(i, 0)}"/>')
        s.add(f'<circle cx="24" cy="{y - 4.5}" r="4" fill="{col}"/>')
        shown = fname if len(fname) <= 20 else fname[:19] + "…"
        s.add(s.text(36, y, [(shown, TEXT)], 12))
    # ── área principal ──
    ex = sw + 22
    s.add(f'<rect x="{sw + 1}" y="35" width="{W - sw - 2}" height="32" fill="{PANEL2}" opacity=".4"/>')
    s.add(f'<line x1="{sw + 1}" y1="67.5" x2="{W - 1}" y2="67.5" stroke="{BORDER}"/>')
    # dots de progresso (canto direito)
    for i in range(n):
        cx = W - 26 - (n - 1 - i) * 13
        s.add(f'<circle cx="{cx}" cy="51" r="3.6" fill="{DIMMER}"/>')
        s.add(f'<circle cx="{cx}" cy="51" r="3.6" fill="{PINK}" style="{vstyle(i, 0)}"/>')
    term_y = 318
    s.add(f'<line x1="{sw + 1}" y1="{term_y}" x2="{W - 1}" y2="{term_y}" stroke="{BORDER}"/>')
    s.add(f'<rect x="{sw + 1}" y="{term_y + .5}" width="{W - sw - 2}" height="{H - term_y - 1.5}" fill="{TERM_BG}"/>')
    s.add(s.text(ex, term_y + 24, [("TERMINAL", DIM), ("   ·   ", DIMMER), ("output", DIMMER)], 11, weight=700))
    s.defs.append('<filter id="hg" x="-10%" y="-60%" width="120%" height="220%"><feGaussianBlur stdDeviation="5" result="b"/>'
                  '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')

    for i, (fname, lname, col, code, cmd) in enumerate(LANGS):
        s.add(f'<g style="{vstyle(i, 0)}">')
        # aba do arquivo
        tw = (len(fname) + 4) * CW * 12.5 + 16
        s.add(f'<rect x="{sw + 1}" y="35" width="{tw:.0f}" height="33" fill="{PANEL}"/>')
        s.add(f'<rect x="{sw + 1}" y="35" width="{tw:.0f}" height="2" fill="{col}"/>')
        s.add(f'<circle cx="{ex}" cy="51" r="4" fill="{col}"/>')
        s.add(s.text(ex + 12, 55.5, [(fname, TEXT), ("  ×", DIM)], 12.5))
        s.add(s.text(W - 26 - n * 13 - 8, 55.5, [(f"{lname} ", col), (f"{i + 1:02d}/{n}", DIM)], 12, anchor="end"))
        # código
        fs, lh, cy = 14, 25, 102
        a = 0.25
        for j, line in enumerate(code):
            y = cy + j * lh
            s.add(s.text(ex, y, [(f"{j + 1:>2}", DIMMER)], fs))
            a = loop_typed(i, ex + 34, y, line, fs, a, cps=70) + 0.03
        # terminal
        a += 0.15
        ty = term_y + 56
        a = loop_typed(i, ex, ty, [("dany@lab", PINK2), (":~$ ", DIM), (cmd, TEXT)], 13, a, cps=55) + 0.25
        s.add(f'<g style="{vstyle(i, a)}">')
        s.add(f'<g filter="url(#hg)">{s.text(ex, ty + 50, [("Hello, World!", PINK)], 26, weight=800)}</g>')
        s.add(s.text(ex + 13 * CW * 26 + 18, ty + 46, [("✓ exit 0", MINT), (f"  ·  {lname.lower()}", DIM)], 12.5))
        s.add("</g>")
        s.add("</g>")
    s.add(s.text(W - 22, H - 18, [("mesma frase · ", DIMMER), (f"{n} sintaxes", PINK2), (" · zero bugs (hoje)", DIMMER)], 11.5,
                 anchor="end"))
    scanlines(s, 1, 35, W - 2, H - 36)
    write("hello-world-lab.svg", s.render("\n".join(css)))


# ════════════════════════════ 5. PROJETOS ════════════════════════════
# Linhas discretas no mesmo estilo dos cabeçalhos de seção: fundo transparente,
# nome em rosa, descrição em uma linha e só uma seta de link. Cada linha é um
# SVG separado para poder ser clicável no README.
PROJECTS = [
    ("01-bot-transporte-escolar", "Bot de Caronas",
     "bot de WhatsApp em Python que organiza o transporte escolar e a comunicação com o motorista"),
    ("02-mia", "MIA — Da Imagem ao Cuidado",
     "sistema web de pacientes e exames de mamografia, com integração de inteligência artificial"),
    ("03-dany-pdi", "PDI — Plano de Desenvolvimento Individual",
     "meu espaço pessoal para acompanhar trajetória, metas, estudos e projetos"),
]


def build_projects() -> None:
    mid = "#9C7FA8"  # legível no tema claro e no escuro do GitHub
    for i, (fname, title, desc) in enumerate(PROJECTS):
        W, H = 900, 74
        s = SVG(W, H, f"{title}: {desc}")
        s.add(s.text(2, 30, [("▸", PINK)], 16, weight=800))
        s.add(s.text(24, 30, [(title, PINK)], 16.5, weight=700))
        s.add(s.text(W - 4, 30, [("↗", mid)], 16, anchor="end"))
        s.add(s.text(24, 54, [(desc, mid)], 13))
        if i < len(PROJECTS) - 1:
            s.add(f'<line x1="24" y1="{H - 1.5}" x2="{W}" y2="{H - 1.5}" stroke="{mid}" stroke-opacity=".3" stroke-dasharray="2 5"/>')
        write(f"projects/{fname}.svg", s.render())


# ════════════════════════════ 6. CABEÇALHOS DE SEÇÃO ════════════════════════════
SECTIONS = [
    ("01", "whoami", "quem está do outro lado do terminal"),
    ("02", "cat sobre.md", "um pouco de contexto"),
    ("03", "git log", "a trajetória até aqui"),
    ("04", "hello --all", "o laboratório de linguagens"),
    ("05", "ls ~/stack", "o que estou usando e estudando"),
    ("06", "ps aux | grep dany", "processos (projetos) em execução"),
    ("07", "ping dany", "vamos conversar"),
]


def build_headers() -> None:
    for i, (num, cmd, sub) in enumerate(SECTIONS):
        W, H = 900, 54
        s = SVG(W, H, f"0x{num} · {cmd} — {sub}")
        mid = "#9C7FA8"  # legível no tema claro e no escuro do GitHub
        x = 2
        s.add(s.text(x, 33, [(f"0x{num}", PINK)], 15, weight=800))
        x += 5 * CW * 15 + 12
        s.add(s.text(x, 33, [("> ", mid), (cmd, PINK2)], 17, weight=700))
        x += (len(cmd) + 2) * CW * 17 + 6
        s.add(f'<rect x="{x:.1f}" y="19" width="{CW * 17:.1f}" height="18" fill="{PINK}" class="cur" style="animation-delay:{i * .17:.2f}s"/>')
        sx = x + CW * 17 + 16
        s.add(s.text(W - 2, 32, [(f"// {sub}", mid)], 12, anchor="end"))
        ex = W - 2 - (len(sub) + 3) * CW * 12 - 14
        s.add(f'<line x1="{sx:.1f}" y1="27.5" x2="{ex:.1f}" y2="27.5" stroke="{mid}" stroke-opacity=".45" stroke-dasharray="2 5"/>')
        s.add(f'<rect x="0" y="{H - 3}" width="{W}" height="1" fill="{mid}" opacity=".25"/>')
        s.add(f'<rect x="0" y="{H - 3}" width="120" height="1.5" fill="{PINK}" class="sweep"/>')
        css = f"""
.cur{{animation:blink 1.1s steps(1) infinite}}
.sweep{{animation:sweep 6s ease-in-out {i * .4:.1f}s infinite}}
@keyframes sweep{{0%{{transform:translateX(-120px)}}60%,100%{{transform:translateX({W}px)}}}}
"""
        write(f"sections/{num}.svg", s.render(css))


# ════════════════════════════ 7. CONTATOS ════════════════════════════
# Cards simples: ícone num quadrado arredondado, nome em serifa, @ em mono
# e uma seta de link. Um SVG por rede para que cada card seja clicável.
GITHUB_PATH = ("M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 "
               "0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7"
               "c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 "
               "3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 "
               "1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 "
               "1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 "
               "1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896"
               "-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12")


def _icon(kind: str, cx: float, cy: float, col: str) -> str:
    if kind == "github":
        return (f'<path d="{GITHUB_PATH}" fill="{col}" '
                f'transform="translate({cx - 12} {cy - 12})"/>')
    if kind == "linkedin":
        return (f'<text x="{cx}" y="{cy + 7}" font-size="21" font-weight="800" text-anchor="middle" '
                f'fill="{col}" style="font-family:Arial,Helvetica,sans-serif">in</text>')
    if kind == "instagram":
        return (f'<rect x="{cx - 11}" y="{cy - 11}" width="22" height="22" rx="6.5" fill="none" stroke="{col}" stroke-width="2.2"/>'
                f'<circle cx="{cx}" cy="{cy}" r="5" fill="none" stroke="{col}" stroke-width="2.2"/>'
                f'<circle cx="{cx + 6}" cy="{cy - 6}" r="1.4" fill="{col}"/>')
    # email
    return (f'<rect x="{cx - 12}" y="{cy - 8.5}" width="24" height="17" rx="3" fill="none" stroke="{col}" stroke-width="2.2"/>'
            f'<path d="M{cx - 11} {cy - 7}l11 8.5 11-8.5" fill="none" stroke="{col}" stroke-width="2.2" stroke-linejoin="round"/>')


CONTACTS = [
    ("github", "GitHub", "@gmsdany", BLUSH),
    ("linkedin", "LinkedIn", "in/danielly-gomes", LILAC),
    ("instagram", "Instagram", "@gmsdany", PINK),
    ("email", "Email", "daniellycrgomes@gmail.com", PINK2),
]


def build_contacts() -> None:
    for kind, name, handle, col in CONTACTS:
        W, H = 440, 88
        s = SVG(W, H, f"{name}: {handle}")
        s.add(f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="14" fill="{PANEL}" stroke="{BORDER}"/>')
        s.add(f'<rect x="20" y="18" width="52" height="52" rx="13" fill="{col}" fill-opacity=".12" '
              f'stroke="{col}" stroke-opacity=".25"/>')
        s.add(_icon(kind, 46, 44, col))
        s.add(f'<text x="92" y="41" font-size="20" font-weight="700" fill="{TEXT}" '
              f'style="font-family:Georgia,&quot;Times New Roman&quot;,serif">{esc(name)}</text>')
        s.add(s.text(92, 63, [(handle, DIM)], 12.5))
        s.add(s.text(W - 24, 50, [("↗", col)], 16, anchor="end"))
        write(f"contacts/{kind}.svg", s.render())


if __name__ == "__main__":
    print("gerando SVGs:")
    build_boot()
    build_neofetch()
    build_gitlog()
    build_hello()
    build_projects()
    build_headers()
    build_contacts()
