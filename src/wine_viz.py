"""Vizuálny jazyk projektu (spoločný pre všetky grafy aj slajdy).

Pravidlá:
  * jeden odtieň pre ordinálne údaje (kvalita), pevné sloty pre kategórie,
  * priame popisky namiesto preplácania legendy,
  * mriežka a osi potlačené, dátový prvok zvýraznený,
  * každý graf má titulok = tvrdenie a podtitul = číslo/otázku,
  * export PNG (200 dpi, pre slajdy) aj PDF (vektor, pre tlač).
"""

from __future__ import annotations

import textwrap

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from wine_config import (  # noqa: E402
    AXIS, CAT, DIV_HIGH, DIV_LOW, DIV_MID, FIGURES, GRID, INK, INK2, MUTED,
    ORD4, SEQ, SURFACE,
)

plt.rcParams.update({
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "axes.edgecolor": AXIS,
    "axes.labelcolor": INK,
    "text.color": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "axes.labelsize": 10.5,
    "axes.titlesize": 12.5,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 1.0,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "font.family": "DejaVu Sans",   # obsahuje slovenčinu aj U+2082 (SO₂)
    "font.size": 10,
    "legend.frameon": False,
    "legend.fontsize": 9.5,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
    "axes.prop_cycle": plt.cycler(color=CAT),
})

CMAP_DIV = LinearSegmentedColormap.from_list(
    "wine_div", list(reversed(DIV_LOW)) + [DIV_MID] + DIV_HIGH, N=256)
CMAP_SEQ = LinearSegmentedColormap.from_list("wine_seq", SEQ, N=256)

MANIFEST: list[dict] = []


def group_colors(n: int) -> list[str]:
    """Farby pre skupiny kvality (rampa) alebo pre kategórie (sloty)."""
    if n <= 4:
        return ORD4[:n] if n == 4 else [ORD4[i] for i in np.linspace(0, 3, n).round().astype(int)]
    return [CAT[i % len(CAT)] for i in range(n)]


def _zalam(text: str, sirka_in: float, fontsize: float) -> str:
    """Zláme text na šírku grafu, aby `bbox_inches="tight"` nerozťahoval plátno.

    Šírka znaku sa odhaduje z veľkosti písma (DejaVu Sans, ~0,55-násobok);
    radšej láme o niečo skôr, než by text presiahol hranu obrázka.
    """
    if not text:
        return ""
    znak_in = 0.55 * fontsize / 72.0
    stlpcov = max(20, int((sirka_in - 0.3) / znak_in))
    return textwrap.fill(str(text), width=stlpcov)


def finish(fig, fname: str, claim: str, numbers: str = "", question: str = ""):
    """Dokončí a uloží graf: titulok-tvrdenie + číselný podtitul, PNG + PDF.

    Rozostup titulku/podtitulku sa počíta v inch, nie v zlomkoch výšky grafu,
    inak sa pri vysokých grafoch zrážajú (zistené pri renderovaní).
    """
    w, h = fig.get_size_inches()
    gap_title = 0.36 / h          # medzira pod tvrdením
    # Texty sa lámu na šírku postavy: bez toho `bbox_inches="tight"` roztiahne
    # plátno podľa jedného dlhého riadku a graf sa potom na snímke javí
    # neúmerne malý (zistené pri m05 – plátno 2,95:1 pri postave 1,71:1).
    claim_t = _zalam(claim, w, 13.5)
    numbers_t = _zalam(numbers, w, 9.5) if numbers else ""
    fig.text(0.01, 1.0 + gap_title, claim_t, fontsize=13.5, fontweight="bold",
             ha="left", va="bottom")
    if numbers_t:
        fig.text(0.01, 1.005, numbers_t, fontsize=9.5, color=INK2, ha="left", va="bottom")
    fig.savefig(FIGURES / fname, dpi=200, bbox_inches="tight", pad_inches=0.28)
    fig.savefig(FIGURES / fname.replace(".png", ".pdf"), bbox_inches="tight", pad_inches=0.28)
    # kontrola, že uložené plátno sa neodchýlilo od rozmeru grafu (vid vyššie)
    from PIL import Image
    iw, ih = Image.open(FIGURES / fname).size
    pomer_platna = iw / ih
    pomer_grafu = (w + 0.6) / (h + 0.9)       # + titulok/podtitulok a odsadenie
    if pomer_platna > 1.45 * pomer_grafu:
        raise RuntimeError(
            f"{fname}: uložené plátno má pomer {pomer_platna:.2f}:1, graf má "
            f"{pomer_grafu:.2f}:1 – text zrejme nelezie na šírku, takže sa "
            "plátno roztiahlo a graf bude na snímke neúmerne malý"
            )
    MANIFEST.append({"file": fname, "claim": claim, "numbers": numbers,
                     "question": question})
    plt.close(fig)
    print(f"  uložený {fname}")


def save_manifest(script: str):
    """Zapíše grafy tohto skriptu do manifestu – idempotentne.

    Opätovné spustenie skriptu musí vytvoriť ten istý manifest, nie kopiu
    záznamov (zistené: po ďalšom behu malo 143 záznamov 188). Riešenie:
    radsej vyhadzuje rows tohto skriptu a zapisuje ich znova, ostatné
    skripty necháva na mieste.
    """
    from wine_config import TABLES
    import csv
    path = TABLES / "figure_manifest.csv"
    fieldnames = ["script", "file", "claim", "numbers", "question"]
    stars = []
    if path.exists():
        with open(path, newline="", encoding="utf-8") as fh:
            stars = [r for r in csv.DictReader(fh) if r.get("script") != script]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(stars + [{"script": script, **r} for r in MANIFEST])
    MANIFEST.clear()


def direct_labels(ax, values, positions, fmt="{:.2f}", dx=0.01, color=INK, fs=9):
    """Priame popisky hodnôt (sekundárny kanál pre nízky kontrast farieb)."""
    for v, p in zip(values, positions):
        ax.text(p + dx, v, fmt.format(v), va="center", ha="left",
                fontsize=fs, color=color)


def boxplot_groups(ax, data, order, colors, widths=0.62):
    """Boxplot skupín: tenké hrany, priemer ako diamant, median zvýraznený."""
    parts = ax.boxplot(
        [data[g].dropna().values for g in order],
        tick_labels=[g for g in order], widths=widths, patch_artist=True,
        showfliers=True, medianprops=dict(color=INK, lw=1.8),
        flierprops=dict(marker="o", ms=3, mfc=MUTED, mec="none", alpha=0.6),
        whiskerprops=dict(color=INK2, lw=1.0), capprops=dict(color=INK2, lw=1.0),
        boxprops=dict(lw=1.0, edgecolor=INK2),
    )
    for patch, c in zip(parts["boxes"], colors):
        patch.set_facecolor(c)
        patch.set_alpha(0.92)
    for i, g in enumerate(order, start=1):
        vals = data[g].dropna().values
        if len(vals):
            ax.plot(i, vals.mean(), marker="D", ms=5.5, color=SURFACE,
                    mec=INK, mew=1.2, zorder=5, linestyle="none")
    return parts


def annotate_n(ax, ns, y=None):
    """Počet pozorovaní pod každú skupinu (transparentnosť pri nerovnakých n)."""
    ymax = y if y is not None else ax.get_ylim()[1]
    for i, (x, n) in enumerate(zip(range(1, len(ns) + 1), ns), start=1):
        ax.text(x, ymax, f"n={n}", ha="center", va="bottom", fontsize=8.5, color=MUTED)


def heat_cmap(vmin: float, vmax: float, diverging: bool = True):
    if diverging:
        m = max(abs(vmin), abs(vmax))
        return CMAP_DIV, dict(vmin=-m, vmax=m)
    return CMAP_SEQ, dict(vmin=vmin, vmax=vmax)
