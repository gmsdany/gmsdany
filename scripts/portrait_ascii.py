"""
portrait_ascii.py — transforma uma foto em retrato ASCII.

Uso:
    python scripts/portrait_ascii.py <foto.jpg> [saida.txt]

A foto NÃO precisa (nem deve) ser commitada: só o .txt gerado é usado
pelo build dos SVGs (scripts/build_svgs.py).

Pipeline:
  1. recorta a região do rosto/cabelo;
  2. separa a pessoa do fundo (parede neutra / cortina) por cor e
     luminância, mantendo o maior componente conectado;
  3. aumenta contraste local e mapeia luminância -> caracteres.
"""
import sys
from collections import deque

import numpy as np
from PIL import Image, ImageFilter, ImageOps

COLS = 104
CHAR_ASPECT = 0.5          # altura/largura de um caractere monoespaçado ≈ 2:1
CROP = (395, 0, 975, 690)  # x0, y0, x1, y1 (foto 1280x720)

# do mais "vazio" ao mais "cheio" — o fundo fica escuro no SVG,
# então pele clara = caracteres densos, sombras = caracteres leves
GAMMA = 1.7
UNSHARP = (3, 100)
RAMP = " .'`,:;-~=+*ricxoaqd#%&@"


# contorno aproximado de cabelo + ombros (coordenadas da foto original),
# usado para descartar a cortina e o brilho da janela
OUTLINE = [(562, 0), (725, 0), (815, 100), (868, 250), (895, 400), (905, 520),
           (975, 565), (975, 690), (405, 690), (415, 560), (440, 420), (460, 260),
           (478, 150), (522, 48)]


def outline_mask(cols: int, rows: int) -> np.ndarray:
    from PIL import ImageDraw
    x0, y0, x1, y1 = CROP
    sx, sy = cols / (x1 - x0), rows / (y1 - y0)
    m = Image.new("L", (cols, rows), 0)
    ImageDraw.Draw(m).polygon([((x - x0) * sx, (y - y0) * sy) for x, y in OUTLINE], fill=255)
    return np.array(m) > 0


def person_mask(rgb: np.ndarray) -> np.ndarray:
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    warm = r - b
    skin = (warm > 62) & (lum > 70)
    dark = lum < 92                      # cabelo, blusa preta
    return skin | dark


def largest_component(mask: np.ndarray) -> np.ndarray:
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    best = []
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not seen[y, x]:
                comp, q = [], deque([(y, x)])
                seen[y, x] = True
                while q:
                    cy, cx = q.popleft()
                    comp.append((cy, cx))
                    for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                            seen[ny, nx] = True
                            q.append((ny, nx))
                if len(comp) > len(best):
                    best = comp
    out = np.zeros_like(mask, dtype=bool)
    for y, x in best:
        out[y, x] = True
    # fecha buracos pequenos: tudo que não é alcançável a partir da borda vira pessoa
    outside = np.zeros_like(out)
    q = deque()
    for y in range(h):
        for x in (0, w - 1):
            if not out[y, x]:
                outside[y, x] = True
                q.append((y, x))
    for x in range(w):
        for y in (0, h - 1):
            if not out[y, x] and not outside[y, x]:
                outside[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
            if 0 <= ny < h and 0 <= nx < w and not out[ny, nx] and not outside[ny, nx]:
                outside[ny, nx] = True
                q.append((ny, nx))
    return ~outside


def main(src: str, dst: str | None) -> None:
    img = Image.open(src).convert("RGB").crop(CROP)
    w, h = img.size
    rows = int(h / w * COLS * CHAR_ASPECT)

    small = img.resize((COLS, rows), Image.LANCZOS)
    color = person_mask(np.array(small.filter(ImageFilter.MedianFilter(3))))
    mask = largest_component(color & outline_mask(COLS, rows))

    gray = ImageOps.grayscale(img)
    gray = gray.filter(ImageFilter.UnsharpMask(radius=UNSHARP[0], percent=UNSHARP[1], threshold=1))
    lum = np.array(gray.resize((COLS, rows), Image.LANCZOS)).astype(float)
    lo, hi = np.percentile(lum[mask], [3, 99])
    lum = np.clip((lum - lo) / (hi - lo), 0, 1) ** GAMMA

    lines = []
    for y in range(rows):
        row = []
        for x in range(COLS):
            if not mask[y, x]:
                row.append(" ")
                continue
            v = lum[y, x]
            idx = 1 + int(v * (len(RAMP) - 2) + 0.5)
            row.append(RAMP[min(idx, len(RAMP) - 1)])
        lines.append("".join(row).rstrip())
    text = "\n".join(lines).rstrip("\n") + "\n"
    if dst:
        with open(dst, "w", encoding="utf-8") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
