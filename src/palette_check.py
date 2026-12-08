"""Validačka palety (dostupnosť grafov) - python port šesť-check pravidla.

Implementuje merateľné časti pravidla pre kategórické palety:
  * OKLCH svetlosný pás (L) a chroma prah (C)
  * kontrast voči podkladu (WCAG pomer, znamienko >= 3:1 pre znaky)
  * separácia farieb pre poruchy farebného videnia
    (protanopia, deuteranopia; Machado-Oliveira-Fernandes 2009,
    intenzita 1.0, 1° variant) + kontrola pre normálne videnie
  * ordinálny ramp check (monotónna L, susedné dL, kontrast svetlého konca)

Spustenie:
    python src/palette_check.py "#8C2437,#C08A2E,..." [--surface "#faf7f2"]
                                   [--pairs all] [--ordinal]

Dôvod, prečo je toto súčasťou repozitára: farba nie je otázka vkusu,
jeComputable. Paleta použitá vo všetkých grafoch je týmto skriptom overená.
"""

from __future__ import annotations

import argparse
import itertools
import math
import sys

# --- farebné konverzie -------------------------------------------------------

def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c: float) -> float:
    c = min(max(c, 0.0), 1.0)
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore


def rgb_to_linear(rgb):
    return tuple(srgb_to_linear(c) for c in rgb)


# Hunt-Pointer-Estévez-ish LMS (priestor, v ktorom Machado 2009 definuje matice)
LMS_FROM_LINEAR = [
    (0.31399022, 0.63951294, 0.04649755),
    (0.15537241, 0.75462830, 0.09016834),
    (0.01775239, 0.09352588, 0.89014830),
]
LINEAR_FROM_LMS = [
    (5.47221206, -4.6419601, 0.16963708),
    (-1.1252419, 2.29317094, -0.1678952),
    (0.02980165, -0.19318073, 1.16364789),
]
# Machado, Oliveira & Fernandes (2009), intenzita 1.0, 1°
CVD_MATRIX = {
    "protanopia": [
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ],
    "deuteranopia": [
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672591, 0.047323),
        (-0.011820, 0.042940, 0.968881),
    ],
}


def mat3(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def simulate(hexcolor: str, kind: str) -> tuple[float, float, float]:
    lin = rgb_to_linear(hex_to_rgb(hexcolor))
    lms = mat3(LMS_FROM_LINEAR, lin)
    lms = mat3(CVD_MATRIX[kind], lms)
    lin = [min(max(c, 0.0), 1.0) for c in mat3(LINEAR_FROM_LMS, lms)]
    return tuple(linear_to_srgb(c) for c in lin)  # type: ignore


def oklab(hexcolor: str, sim: str | None = None):
    """OKLab farby; ak `sim`, najprv aplikuj simuláciu poruchy videnia."""
    rgb = simulate(hexcolor, sim) if sim else hex_to_rgb(hexcolor)
    r, g, b = rgb_to_linear(rgb)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    )


def oklch(hexcolor: str) -> tuple[float, float, float]:
    L, a, b = oklab(hexcolor)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def delta_e(h1: str, h2: str, sim: str | None = None) -> float:
    """Vzdialenosť v OKLab × 100 (rovnaká metrika ako pravidlo)."""
    a, b = oklab(h1, sim), oklab(h2, sim)
    return 100 * math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def rel_lum(hexcolor: str) -> float:
    r, g, b = rgb_to_linear(hex_to_rgb(hexcolor))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# --- checky ------------------------------------------------------------------

LIGHT_BAND = (0.43, 0.77)
DARK_BAND = (0.48, 0.67)
CHROMA_FLOOR = 0.10
CVD_TARGET, CVD_FLOOR, NV_FLOOR = 8.0, 6.0, 15.0


def check_categorical(pal, surface, mode, pairs):
    band = LIGHT_BAND if mode == "light" else DARK_BAND
    lines, fails, warns = [], 0, 0

    for c in pal:
        L, C, _ = oklch(c)
        ok_l = band[0] <= L <= band[1]
        ok_c = C >= CHROMA_FLOOR
        if not ok_l:
            fails += 1
        if not ok_c:
            warns += 1
        lines.append(
            f"  {c}  L={L:.3f} {'OK ' if ok_l else 'FAIL(pás)'}"
            f"  C={C:.3f} {'OK' if ok_c else 'WARN(chroma<0.10)'}"
        )
    print("1) svetlosný pás + chroma")
    print("\n".join(lines))

    combos = (
        list(itertools.combinations(range(len(pal)), 2))
        if pairs == "all"
        else list(zip(range(len(pal) - 1), range(1, len(pal))))
    )
    print(f"\n2) separácia ({'all pairs' if pairs == 'all' else 'susedné dvojice'})")
    worst = {"protanopia": (9e9, None), "deuteranopia": (9e9, None), "normal": (9e9, None)}
    for i, j in combos:
        for kind, key in (("protanopia", "protanopia"), ("deuteranopia", "deuteranopia"), (None, "normal")):
            d = delta_e(pal[i], pal[j], kind)
            if d < worst[key][0]:
                worst[key] = (d, (pal[i], pal[j]))
        dp = min(delta_e(pal[i], pal[j], k) for k in CVD_MATRIX)
        dn = delta_e(pal[i], pal[j])
        tag = "OK" if dp >= CVD_TARGET else ("WARN" if dp >= CVD_FLOOR else "FAIL")
        tagn = "OK" if dn >= NV_FLOOR else "FAIL"
        if tag == "FAIL" or tagn == "FAIL":
            fails += 1
        elif tag == "WARN":
            warns += 1
        print(f"  {pal[i]} vs {pal[j]}: CVD dE={dp:5.2f} {tag:4s} | normal dE={dn:5.2f} {tagn}")
    for key, lbl in (("protanopia", "protanopia"), ("deuteranopia", "deuteranopia"), ("normal", "normálne videnie")):
        d, pair = worst[key]
        print(f"  najhoršia dvojica {lbl}: dE={d:.2f} {pair}")

    print(f"\n3) kontrast vs podklad {surface}")
    for c in pal:
        cr = contrast(c, surface)
        ok = cr >= 3.0
        if not ok:
            warns += 1
        print(f"  {c}: {cr:4.2f}:1 {'OK' if ok else 'WARN(<3:1 -> potrebné priame popisky/tabuľka)'}")

    print(f"\nVERDIKT: {'FAIL' if fails else 'PASS'} (failov={fails}, varovaní={warns})")
    if warns:
        print("Varovanie: sub-3:1 kontrast a CVD pás 6-8 vyžadujú sekundárne kódovanie"
              " (priamy popisek / medzera / textúra / tabuľka).")
    return fails


def check_ordinal(ramp, surface):
    print("Ordinálna rampa (monotónna L, susedné dL >= 0.06, svetlý koniec >= 2:1)")
    Ls = [oklch(c)[0] for c in ramp]
    fails = 0
    diffs = [abs(Ls[i + 1] - Ls[i]) for i in range(len(Ls) - 1)]
    mono = all(d > 0 for d in diffs) and len(set(Ls)) == len(Ls)
    if not mono:
        fails += 1
    hs = [oklch(c)[2] for c in ramp]
    hue_spread = max(hs) - min(hs)
    # „svetlý koniec“ = krok najbližšie k podkladu = najnižší kontrast
    light_end = min(ramp, key=lambda c: contrast(c, surface))
    cl = contrast(light_end, surface)
    if cl < 2.0:
        fails += 1
    for c, L, h in zip(ramp, Ls, hs):
        print(f"  {c}  L={L:.3f}  H={h:6.1f}")
    print(f"  monotónna L: {'OK' if mono else 'FAIL'} | min dL={min(diffs):.3f}"
          f" {'OK' if min(diffs) >= 0.06 else 'WARN(<0.06)'}")
    print(f"  rozsah odtieňa {hue_spread:.1f}° {'(jeden odtieň OK)' if hue_spread < 40 else 'VIAC odtieňov!'}")
    print(f"  kontrast svetlejšieho konca {light_end}: {cl:.2f}:1 {'OK' if cl >= 2 else 'FAIL(<2:1)'}")
    print(f"VERDIKT: {'FAIL' if fails else 'PASS'}")
    return fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("palette")
    ap.add_argument("--surface", default="#faf7f2")
    ap.add_argument("--mode", default="light", choices=["light", "dark"])
    ap.add_argument("--pairs", default="adjacent", choices=["adjacent", "all"])
    ap.add_argument("--ordinal", action="store_true")
    a = ap.parse_args()
    pal = [c.strip() for c in a.palette.split(",") if c.strip()]
    if a.ordinal:
        sys.exit(1 if check_ordinal(pal, a.surface) else 0)
    sys.exit(1 if check_categorical(pal, a.surface, a.mode, a.pairs) else 0)


if __name__ == "__main__":
    main()
