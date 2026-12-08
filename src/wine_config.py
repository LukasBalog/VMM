"""Konfigurácia projektu VMM – červené víno (cesty, premenné, paleta, semienka).

Jediný zdroj pravdy pre:
  * cesty k dátam a výstupom,
  * metadata premenných (slovenský popis, jednotky, transformácie),
  * definíciu kvalitatívnych skupín,
  * vizuálny jazyk (overená paleta – viď src/palette_check.py),
  * semienka a technické parametre reprodukovateľnosti.

Zmena tohto súboru mení celú analýzu – preto je tu, nie rozsypaná po skriptoch.
"""

from __future__ import annotations

from pathlib import Path

# --- cesty -------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
DATA_ORIGINAL = ROOT / "data" / "original" / "red_wine_quality_Final.csv"
DATA_PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = RESULTS / "figures"
TABLES = RESULTS / "tables"
TESTS = RESULTS / "statistical_tests"
PRESENTATIONS = ROOT / "presentations"

for _d in (DATA_PROCESSED, FIGURES, TABLES, TESTS):
    _d.mkdir(parents=True, exist_ok=True)

# --- reprodukovateľnosť ------------------------------------------------------

SEED = 42
N_IMPUTATIONS = 10          # počet MICE imputácií (primárna = prvá)
N_BOOT = 2000               # bootstrap resample pre intervaly spoľahlivosti
N_PERM = 5000               # permutačný test (MANOVA, asociácie)
MD5_ORIGINAL = None         # skutočný hash zistí s01_audit a zapíše ho do auditu

# --- premenné ----------------------------------------------------------------

TARGET = "quality"
FEAT = [
    "fixedAcidity", "volatileAcidity", "citricAcid", "residualSugar", "chlorides",
    "freeSulfurDioxide", "totalSulfurDioxide", "density", "pH", "sulphates", "alcohol",
]
# log1p transformácia premenných so šikmosťou |skew| > 1 (rozhodnutie A5 z auditu)
LOG1P = ["residualSugar", "chlorides", "sulphates", "totalSulfurDioxide",
         "freeSulfurDioxide", "fixedAcidity"]
# promenné, kde je log1p nefyzikálny / zbytočný: density, pH, volatileAcidity,
# citricAcid, alcohol (skew <= 1)

LABELS_SK = {
    "fixedAcidity": "Netekavé kyseliny",
    "volatileAcidity": "Prchavé kyseliny",
    "citricAcid": "Kyselina citrónová",
    "residualSugar": "Zvyškový cukor",
    "chlorides": "Chloridy",
    "freeSulfurDioxide": "Voľný SO₂",
    "totalSulfurDioxide": "Celkový SO₂",
    "density": "Hustota",
    "pH": "pH",
    "sulphates": "Sírany",
    "alcohol": "Alkohol",
    "quality": "Kvalita (panel)",
}
UNITS_SK = {
    "fixedAcidity": "g/L (vinné)",
    "volatileAcidity": "g/L (octové)",
    "citricAcid": "g/L",
    "residualSugar": "g/L",
    "chlorides": "g/L (NaCl)",
    "freeSulfurDioxide": "mg/L",
    "totalSulfurDioxide": "mg/L",
    "density": "g/cm³",
    "pH": "–",
    "sulphates": "g/L (K₂SO₄)",
    "alcohol": "% obj.",
    "quality": "3–8 (pozorované)",
}
# Krátke popisky pre osi grafov (bez jednotky – tie idú do samostatnej osi/popisky)
LABELS_SHORT = {c: LABELS_SK[c] for c in FEAT}

# Krátke jednotky do grafov (plné znenie ostáva v UNITS_SK / tabuľkách)
UNITS_SHORT = {
    "fixedAcidity": "g/L", "volatileAcidity": "g/L", "citricAcid": "g/L",
    "residualSugar": "g/L", "chlorides": "g/L", "freeSulfurDioxide": "mg/L",
    "totalSulfurDioxide": "mg/L", "density": "g/cm³", "pH": "–",
    "sulphates": "g/L", "alcohol": "% obj.", "quality": "stupeň 3–8",
}

# --- kvalitatívne skupiny ----------------------------------------------------

# Primárne 4-stupňové členenie (zdôvodnenie dátami – viď s03_quality_groups.py).
QUALITY_GROUPS_4 = {
    "Nízka (3–4)": [3, 4],
    "Stredne nízka (5)": [5],
    "Stredne vysoká (6)": [6],
    "Vysoká (7–8)": [7, 8],
}
# Alternatívy porovnávané v analýze vhodnosti prahov
QUALITY_PARTITIONS = {
    "G4 3-4|5|6|7-8 (navrhované)": {
        "Nízka (3–4)": [3, 4], "Stredne nízka (5)": [5],
        "Stredne vysoká (6)": [6], "Vysoká (7–8)": [7, 8]},
    "G3 3-4|5-6|7-8 (pôvodný návrh)": {
        "Nízka (3–4)": [3, 4], "Stredná (5–6)": [5, 6], "Vysoká (7–8)": [7, 8]},
    "G3 3|4-6|7-8": {
        "Nízka (3)": [3], "Stredná (4–6)": [4, 5, 6], "Vysoká (7–8)": [7, 8]},
    "G2 3-5|6-8 (diametrálne)": {
        "Pod priemeru (3–5)": [3, 4, 5], "Nad priemeru (6–8)": [6, 7, 8]},
    "G5 3|4|5|6|7-8": {
        "3": [3], "4": [4], "5": [5], "6": [6], "7–8": [7, 8]},
    "G6 3|4|5|6|7|8 (stupne)": {
        "3": [3], "4": [4], "5": [5], "6": [6], "7": [7], "8": [8]},
}
GROUP_ORDER_4 = list(QUALITY_GROUPS_4)          # poradie pre legendu osi


def assign_group(quality, partition=None):
    """Priradí skóre kvality do skupiny (predvolene 4-stupňové členenie).

    Jedna funkcia pre celý projekt – aby sa skupiny nikde nedefinovali
    druhýkrát a nedali sa rozísť medzi analýzou a prezentáciou.
    """
    part = partition or QUALITY_GROUPS_4
    rev = {s: g for g, sc in part.items() for s in sc}
    return quality.map(rev)

# --- vizuálny jazyk ----------------------------------------------------------
# Paleta bola overená skriptom src/palette_check.py (OKLab, Machado 2009 CVD
# simulácia, WCAG kontrast). Kategórická paleta PASS pre všetky dvojice
# (najhorší CVD ΔE 13,0; normálne videnie ΔE 18,9; kontrast 3,0–12,5:1).
# -- kategorické (identita: zhluky, metódy, alternatívy) ----------------------
CAT = ["#8C2437", "#B8842B", "#0A8A74", "#4C4394"]   # burgundská, zlatá, teal, indigo
CAT_NAMES = ["burgundská", "zlatá", "teal", "indigo"]
# -- ordinálna rampa (poradie: kvalita) – jeden odtieň, monotónna L -----------
ORD4 = ["#D694A2", "#C4737F", "#9C2F4A", "#5E1024"]  # nízka -> vysoká
ORD3 = ["#D694A2", "#9C2F4A", "#5E1024"]
# -- sekvenčná (veľkosť) a diverzujúca (polarita: korelácia) ------------------
SEQ = ["#f7e3e6", "#e8bcc5", "#d694a2", "#c4737f", "#9c2f4a", "#6e1428", "#4a0d1c"]
DIV_LOW = ["#0A8A74", "#4fa897", "#a8cfc7"]          # záporná strana (teal)
DIV_MID = "#efe7e2"                                    # neutrálny prostriedok
DIV_HIGH = ["#c4737f", "#9c2f4a", "#5e1024"]          # kladná strana (burgundská)

SURFACE = "#faf7f2"      # krémový podklad grafov aj slajdov
PAGE = "#f4efe8"
INK = "#1d1416"
INK2 = "#5b4a4d"
MUTED = "#8a7a7c"
GRID = "#e5ddd4"
AXIS = "#c9bcb6"
GOLD = "#B8842B"
BURGUNDY = "#8C2437"
DARK_SURFACE = "#1c1214"

# --- štítky výstupov ---------------------------------------------------------

CLUSTER_LABELS = {2: None, 3: None, 4: None}   # doplní s05 po označení zhlukov
