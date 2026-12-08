"""Nástroj na kontrolu grafikov (nie súčasť analýzy).

Zloží vybrané PNG grafy do jedného contact sheetu, aby sa dal vizuálna
kvalita (prekrývanie popiskov, orezanie, čitateľnosť) skontrolovať naraz.
Použitie:
    python src/contact_sheet.py "results/figures/m0*.png" out.png
Výstup je DOČASNÝ kontrolný súbor – je v .gitignore (contact_*.png).
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image


def sheet(patterns: list[str], out: Path, width: int = 1150, cols: int = 2) -> Path:
    files: list[Path] = []
    for pat in patterns:
        files += sorted(Path(".").glob(pat))
    files = [f for f in files if f.is_file()]
    if not files:
        raise SystemExit(f"žiadne súbory pre {patterns}")
    tiles = []
    for f in files:
        im = Image.open(f).convert("RGB")
        w, h = im.size
        tiles.append(im.resize((width, int(h * width / w)), Image.LANCZOS))
    rows = (len(tiles) + cols - 1) // cols
    pad = 18
    row_h = [max(t.height for t in tiles[r * cols:(r + 1) * cols]) for r in range(rows)]
    canvas = Image.new("RGB", (cols * (width + pad) + pad,
                               sum(row_h) + (rows + 1) * pad), (245, 240, 232))
    y = pad
    for r in range(rows):
        for c in range(cols):
            i = r * cols + c
            if i < len(tiles):
                canvas.paste(tiles[i], (pad + c * (width + pad), y))
        y += row_h[r] + pad
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    print(f"{out}  {canvas.size[0]}×{canvas.size[1]} px, {len(files)} grafov")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        raise SystemExit(__doc__)
    sheet(a[:-1], Path(a[-1]))
