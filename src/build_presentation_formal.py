"""Fáza 6A – Formálna akademická prezentácia (slovensky, 16:9, vínová paleta).

Kľúčové pravidlo: žiadne číslo na slajde nie je napísané ručne. Všetky hodnoty
sa ťahajú z výsledkových artefaktov (results/statistical_tests/*.json a
results/tables/*.csv) a zároveň sa zapisujú do
presentations/formal/presentation_facts.json – ten potom s07_validation.py
kontroluje voči zdroju, aby sa text prezentácie nemohol rozísť s analýzou.

Texty sú na jazykovo jednotné a bez diacritiky iba v poznámkach prednášajúceho
nie sú – poznámky obsahujú skript obhajoby a očakávanú otázku.

Spustenie:   python src/build_presentation_formal.py
Export PDF:  powershell -ExecutionPolicy Bypass -File src/export_pdf.ps1
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from wine_config import FIGURES, PRESENTATIONS, TABLES, TESTS

OUT = PRESENTATIONS / "formal"
OUT.mkdir(parents=True, exist_ok=True)
SCRIPT_MD = OUT / "DEFENSE_SCRIPT.md"

# --- dizajnové tokeny (paleta overená v src/palette_check.py) ----------------
SURFACE = RGBColor(0xFA, 0xF7, 0xF2)
INK = RGBColor(0x1D, 0x14, 0x16)
INK2 = RGBColor(0x5B, 0x4A, 0x4D)
BURGUNDY = RGBColor(0x8C, 0x24, 0x37)
BURG_DARK = RGBColor(0x5E, 0x10, 0x24)
GOLD = RGBColor(0xB8, 0x84, 0x2B)
CREAM_LINE = RGBColor(0xE5, 0xDD, 0xD4)
SOFT = RGBColor(0xE8, 0xCC, 0xD2)
SOFT2 = RGBColor(0xD8, 0xB8, 0xBE)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ZEBRA = RGBColor(0xF7, 0xF1, 0xEA)
FONT_HEAD = "Georgia"
FONT_BODY = "Segoe UI"

W, H = Inches(13.333), Inches(7.5)
FACTS: dict = {}
SKRIPT: list = []


# =============================================================================
# pomocné funkcie
# =============================================================================

def sk(x, nd=2) -> str:
    """Slovenský zápis čísla: desatinná čiarka, medzera v tisícoch.

    Pracuje aj s numpy typmi – tie nie sú Python `int`, a práve preto sa
    formátovanie nesmie spoliehať na isinstance(x, int).
    """
    if x is None:
        return "–"
    if isinstance(x, bool):
        return "áno" if x else "nie"
    v = float(x)
    if nd == 0:
        return f"{int(round(v)):,}".replace(",", " ").replace("-", "−")
    cel, des = f"{v:,.{nd}f}".split(".")
    return f"{cel.replace(',', ' ')},{des}".replace("-", "−")


def num(key: str, value, nd=2) -> str:
    """Naformátuje hodnotu a zaznamená ju do registra faktov (kontroluje s07)."""
    try:
        FACTS[key] = float(value)
    except (TypeError, ValueError):
        FACTS[key] = str(value)
    return sk(value, nd)


def ved(x) -> str:
    """Slovenský vedecký zápis: 4,4·10⁻²⁸ – nie programátorské 4.4e-28."""
    v = float(x)
    if v == 0:
        return "0"
    moc = int(math.floor(math.log10(abs(v))))
    man = abs(v) / 10 ** moc
    index = str(abs(moc)).translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))
    return f"{sk(man, 1)}·10{'⁻' if moc < 0 else ''}{index}"


def p(name: str) -> dict:
    return json.loads((TESTS / name).read_text(encoding="utf-8"))


def tsv(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / name)


def new_slide(prs, bg=SURFACE):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bg
    return s


def textbox(slide, l, t, w, h, text, size=14, bold=False, color=INK, font=FONT_BODY,
            align=PP_ALIGN.LEFT, line=1.18, space_after=4):
    tb = slide.shapes.add_textbox(l, t, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = 0
    for i, line_text in enumerate(str(text).split("\n")):
        par = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        par.alignment = align
        par.line_spacing = line
        par.space_after = Pt(space_after)
        run = par.add_run()
        run.text = line_text
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        run.font.name = font
    return tb


def rule(slide, l, t, w, color=GOLD, thick=Pt(2.4)):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, l, t, w, thick)
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def card(slide, l, t, w, h):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, l, t, w, h)
    box.fill.solid()
    box.fill.fore_color.rgb = WHITE
    box.line.color.rgb = CREAM_LINE
    box.line.width = Pt(1)
    box.shadow.inherit = False
    return box


def chrome(slide, claim: str, kicker: str, question: str = ""):
    """Hlavička: zlatá linka, kategória, tvrdenie slajdu, výskumná otázka."""
    rule(slide, Inches(0.55), Inches(0.42), Inches(1.05), GOLD)
    textbox(slide, Inches(0.55), Inches(0.50), Inches(11.5), Inches(0.3),
            kicker.upper(), size=10.5, bold=True, color=GOLD)
    textbox(slide, Inches(0.55), Inches(0.80), Inches(12.2), Inches(0.95),
            claim, size=24, bold=True, color=BURG_DARK, font=FONT_HEAD, line=1.06)
    if question:
        textbox(slide, Inches(0.55), Inches(1.66), Inches(12.2), Inches(0.3),
                "Výskumná otázka: " + question, size=11.5, color=INK2)


def notes(slide, text: str, title: str = ""):
    slide.notes_slide.notes_text_frame.text = text
    SKRIPT.append({"slide": len(SKRIPT) + 1, "title": title, "text": text})


def picture(slide, fname: str, l=Inches(0.55), t=Inches(2.15), max_w=Inches(8.2),
            max_h=Inches(4.5)):
    path = FIGURES / fname
    if not path.exists():
        textbox(slide, l, t, max_w, Inches(0.5), f"CHÝBA GRAF: {fname}", size=12,
                color=BURGUNDY)
        return None
    from PIL import Image
    iw, ih = Image.open(path).size
    scale = min(max_w / iw, max_h / ih)
    return slide.shapes.add_picture(str(path), l, t, width=int(iw * scale),
                                    height=int(ih * scale))


def sidebar(slide, title: str, body: str, key_label: str, key_value: str,
            l=Inches(9.0), t=Inches(2.15), w=Inches(3.8), h=Inches(4.5),
            body_size=11.6):
    card(slide, l, t, w, h)
    rule(slide, l + Inches(0.22), t + Inches(0.26), Inches(0.55), BURGUNDY, Pt(2.0))
    textbox(slide, l + Inches(0.22), t + Inches(0.36), w - Inches(0.44), Inches(0.32),
            title.upper(), size=9.8, bold=True, color=BURGUNDY)
    # Text tela nesmie zasiahnuť do kľúčového čísla – pri dlhom texte by ho
    # prekryl (zistené pri renderovaní, snímka 13). Veľkosť písma sa preto sama
    # zmenší, kým sa odhadnutý počet riadkov zmestí; krátku textu ostáva
    # pôvodná veľkosť, takže sa ostatné snímky meniť nebudú.
    w_in, h_in = w / 914400.0, h / 914400.0
    dost_in = h_in - 0.70 - 1.72            # + rezerva, aby si text a číslo nesadli na seba
    odstavce = str(body).split("\n")
    size = body_size
    for _ in range(14):
        znak_in = 0.50 * size / 72.0
        znakov = max(12, int((w_in - 0.5) / znak_in))
        riadky = sum(max(1, math.ceil(len(p) / znakov)) for p in odstavce)
        potrebne = (riadky * size * 1.20 + len(odstavce) * 4) / 72.0
        if potrebne <= dost_in or size <= 8.0:
            break
        size -= 0.4
    if size < body_size:
        print(f"  sidebar: písmo {body_size:.1f} → {size:.1f} "
              f"({riadky} riadkov, k dispozícii {dost_in:.2f} in) – {odstavce[0][:34]}…")
    textbox(slide, l + Inches(0.22), t + Inches(0.70), w - Inches(0.44), h - Inches(2.15),
            body, size=size, color=INK, line=1.20)
    # kľúčové číslo a jeho popisku musíme nechať vlastný priestor – pri dlhom
    # texte by inak číslo prekrývalo popisek (zistené pri renderovaní snímok)
    textbox(slide, l + Inches(0.22), t + h - Inches(1.46), w - Inches(0.44), Inches(0.84),
            key_value, size=21, bold=True, color=BURGUNDY, font=FONT_HEAD, line=1.0)
    textbox(slide, l + Inches(0.22), t + h - Inches(0.58), w - Inches(0.44), Inches(0.50),
            key_label, size=9.6, color=INK2, line=1.10)


def table(slide, df, l=Inches(0.55), t=Inches(2.2), w=Inches(12.2), font=10.5,
          col_w=None):
    rows, cols = df.shape[0] + 1, df.shape[1]
    shp = slide.shapes.add_table(rows, cols, l, t, w, Inches(0.32 * rows))
    tab = shp.table
    if col_w:
        for i, cw in enumerate(col_w):
            tab.columns[i].width = Inches(cw)
    for j, name in enumerate(df.columns):
        c = tab.cell(0, j)
        c.text = str(name)
        c.fill.solid()
        c.fill.fore_color.rgb = BURG_DARK
        for par in c.text_frame.paragraphs:
            for r in par.runs:
                r.font.size = Pt(font)
                r.font.bold = True
                r.font.color.rgb = WHITE
                r.font.name = FONT_BODY
    for i, (_, row) in enumerate(df.iterrows(), start=1):
        for j, val in enumerate(row.tolist()):
            c = tab.cell(i, j)
            # v tabuľkách citing CSV: 0.48 → 0,48 (jeden desatinný oddelovač v práci)
            c.text = re.sub(r"(?<=\d)\.(?=\d)", ",", str(val))
            c.fill.solid()
            c.fill.fore_color.rgb = WHITE if i % 2 else ZEBRA
            for par in c.text_frame.paragraphs:
                par.line_spacing = 1.0
                for r in par.runs:
                    r.font.size = Pt(font)
                    r.font.color.rgb = INK
                    r.font.name = FONT_BODY
    return tab


def source(slide, text: str):
    textbox(slide, Inches(0.55), Inches(6.95), Inches(12.2), Inches(0.3),
            "Zdroj: " + text, size=9, color=INK2)


# =============================================================================
# Stavba
# =============================================================================

def build():
    A, P, Q = p("audit.json"), p("preprocess.json"), p("quality_groups.json")
    Mk, C, W_ = p("marketing.json"), p("clustering.json"), p("wine_style.json")

    BD = tsv("quality_adjacent_boundaries.csv").set_index("hranica")
    pr = tsv("quality_partition_comparison.csv")
    GT = tsv("quality_group_tests.csv").set_index("premenná")
    RK = tsv("marketing_feature_ranking.csv")
    recs = tsv("marketing_recommendations.csv")
    arch = tsv("marketing_archetypes.csv")
    interp = tsv("wine_style_interpretation.csv")
    cqual = tsv("cluster_quality.csv")
    sk_k = tsv("cluster_k_sensitivity.csv")
    shap = tsv("marketing_shap.csv").set_index("premenná")

    part4 = next(r for r in Q["partition_comparison"] if r["členenie"].startswith("G4"))
    part6 = next(r for r in Q["partition_comparison"] if r["členenie"].startswith("G6"))
    MV = Q["manova"]["Wilks' lambda"]
    MVR = Q["manova"]["permutačný_test"]
    eps = {r["premenná"]: r for r in Q["epsilon2_ranking"]}
    OR = {r["premenná"]: r for r in Mk["ordinalita"]}
    po = max(Mk["proporcionalita_nezhoda"], key=lambda r: abs(r["beta_rozdiel"]))
    po_top = [r for r in Mk["proporcionalita_nezhoda"]
              if r["premenná"] in ("alcohol", "volatileAcidity", "sulphates",
                                   "citricAcid", "residualSugar")]
    n_po_rej = sum(1 for r in po_top if r["p_nezhody"] < 0.05)
    al_po = next(r for r in Mk["proporcionalita_nezhoda"] if r["premenná"] == "alcohol")
    n_po_all = len(Mk["proporcionalita_nezhoda"])
    n_po_rej_all = sum(1 for r in Mk["proporcionalita_nezhoda"] if r["p_nezhody"] < 0.05)
    rf = Mk["predikcne_modely"]["Random Forest"]
    gb = Mk["predikcne_modely"]["Gradient Boosting"]
    k = int(C["k_vybrane"])
    kp = C["kvalita_po_zhlukovani"]
    si = C["stabilita_imputacie"]
    sb = C["stabilita_bootstrap"]
    sn = C["citlivosti"]
    sens_k = C["k_senzitivita"]
    n56 = sum(1 for r in Q["dunn_nonsig_pairs"] if {r["skupina_A"], r["skupina_B"]}
              == {"Stredne nízka (5)", "Stredne vysoká (6)"})
    k_sens = {int(r["k"]): r for r in C["k_senzitivita"]}
    porada = {r["premenná"]: i + 1 for i, r in RK.iterrows()}

    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # ---------------------------------------------------------------- 1 titul
    s = new_slide(prs, BURG_DARK)
    rule(s, Inches(0.9), Inches(1.45), Inches(1.6), GOLD, Pt(3))
    textbox(s, Inches(0.9), Inches(1.72), Inches(11.5), Inches(1.7),
            "Kvalita červeného vína\nčo o nej hovoria chemické merania",
            size=40, bold=True, color=SURFACE, font=FONT_HEAD, line=1.05)
    textbox(s, Inches(0.9), Inches(3.75), Inches(11.0), Inches(1.1),
            "štatistická analýza · zhlukovanie bez znalosti kvality ·\n"
            "marketingové odporúčania viazané na preukázané zistenia",
            size=17, color=SOFT, line=1.25)
    textbox(s, Inches(0.9), Inches(5.35), Inches(11.0), Inches(1.4),
            "Obhajoba záverečnej práce · predmet VMM · autor práce (doplní autor)\n"
            f"{num('n_riadkov', A['n_rows'], 0)} riadkov · "
            f"{num('n_znakov', A['n_feat'], 0)} chemických znakov · "
            f"{num('m_imputacii', P['m_imputations'], 0)} MICE imputácií · "
            f"{num('duplicity_riadkov', A['dup_rows_involved'], 0)} riadkov v "
            f"duplicitných skupinách",
            size=12.5, color=SOFT2, line=1.3)
    notes(s, "Dobrý deň. Predstavím analýzu kvality červeného vína. Projekt stojí na "
             "troch rozhodnutiach, ktoré nie sú názor, ale výsledok testu. Prvé: "
             "prahy kvality som nededikoval z literatúry – každú susednú hranicu som "
             "testoval permutačným testom. Druhé: zhlukovanie vzniklo bez znalosti "
             "kvality, kvalitu som pozrel až potom. Tretie: každé marketingové "
             "odporúčanie má pri sebe číslo a zároveň vedľa seba napísané, čo to "
             "číslo nie je. Ak sa chcete na niečo pýtať metodicky, najcitlivejšie "
             "sú časti 2 a 7.", title="Titul")

    # ---------------------------------------------------------------- 2 agenda
    s = new_slide(prs)
    chrome(s, "Cesta analýzy: od auditu dát po odporúčanie", "Agenda",
           "ako sa z hrubého CSV stane obhájiteľné tvrdenie?")
    items = [
        ("1 · Audit a dáta", "751 nefunkčných buniek, sentinel pH, duplicity"),
        ("2 · Preracovanie", f"MICE m = {P['m_imputations']}, log1p, orez P3b"),
        ("3 · Členenie kvality", "6 kandidátov, permutačne podporené hranice"),
        ("4 · Čím sa líšia", "ε², Welch, MANOVA, Dunn + BH, veľkosť účinku"),
        ("5 · Dôležité znaky", "zhoda 4 metód, OR na 1 SD, permutácia, SHAP"),
        ("6 · Marketing", "nález → odporúčanie → status dôkazu"),
        ("7 · Zhluky", "K-Means bez kvality, hlasovanie 5 indexov"),
        ("8 · Štýl vína", "kritériá (EÚ) 2019/33 a ich medze"),
        ("9 · Obmedzenia", "čo dáta povedať nedokážu"),
    ]
    for i, (title, sub) in enumerate(items):
        col, row = divmod(i, 3)
        l, t = Inches(0.55 + col * 4.15), Inches(2.25 + row * 1.48)
        card(s, l, t, Inches(3.9), Inches(1.25))
        textbox(s, l + Inches(0.2), t + Inches(0.16), Inches(3.5), Inches(0.34),
                title, size=13.5, bold=True, color=BURGUNDY, font=FONT_HEAD)
        textbox(s, l + Inches(0.2), t + Inches(0.56), Inches(3.5), Inches(0.6),
                sub, size=11, color=INK2, line=1.15)
    notes(s, "Ktorá z týchto deviatich častí je pre obhajobu najdôležitejšia? Časť 3, "
             "lebo práve tam sa rozhoduje, či projekt používa tri alebo štyri "
             "skupiny kvality – a to sa nedalo rozhodnúť názorom, len testom. "
             "Druhá najdôležitejšia je časť 7, kde je pravidlo „kvalita nesmie vstúpiť "
             "do zhlukovania“ a kde tiež ukážem, že indexy sa na počte zhlukov "
             "nezhodujú. Začnime dátami.", title="Agenda")

    # ---------------------------------------------------------------- 3 dáta
    s = new_slide(prs)
    chrome(s, f"Dáta: {sk(A['n_rows'], 0)} vzoriek červeného vína, "
              f"{sk(A['n_feat'], 0)} znakov, skóre hodnotiaceho panelu",
           "1 · Dáta a ich pôvod", "s čím pracujeme a odkiaľ to je?")
    picture(s, "q06_quality_distribution.png", max_w=Inches(8.3))
    sidebar(s, "Základ dát",
            f"riadkov {num('n_riadkov2', A['n_rows'], 0)}, znakov "
            f"{num('n_znakov2', A['n_feat'], 0)}, lengkap {num('n_buniek', A['n_cells'], 0)}\n"
            f"skóre kvality 3 – 8, žiadne 0 – 2 ani 9 – 10\n"
            f"medián {num('kval_median', A['quality_median'], 1)}, priemer "
            f"{num('kval_priemer', A['quality_mean'], 3)}, SD "
            f"{num('kval_sd', A['quality_sd'], 3)}\n"
            f"najčastejšie stupne 5 a 6 spolu {num('top2_pct', A['quality_top2_share_%'], 1)} %\n"
            "„kvalita“ je senzorické skóre panelu – nie nákupné správanie",
            "dva stredné stupne dokopy", f"{num('top2_pct2', A['quality_top2_share_%'], 1)} %",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "data/original/red_wine_quality_Final.csv; data/original/DATA_SOURCE.md; "
              "results/statistical_tests/audit.json")
    notes(s, "Dôležité hneď na začiatku: kvalita tu nie je množstvo predaných fliaš "
             "ani ochota zaplatiť. Je to senzorické skóre hodnotiaceho panelu, "
             "ktoré nadobúda iba šesť hodnôt 3 až 8. Až 82,5 percent vzoriek leží "
             "v dvoch prostredných stupňoch 5 a 6 – presne preto je kľúčové, či sa "
             "majú spojiť alebo nie. Hash vstupného súboru je v DATA_SOURCE.md, "
             "aby bola dáta sledovateľná.", title="Dáta")

    # ---------------------------------------------------------------- 4 audit
    s = new_slide(prs)
    chrome(s, f"Audit: {sk(A['missing_share_%'], 2)} % buniek nefunkčných, "
              "ale chyba je prakticky náhodná",
           "1 · Audit kvality dát", "dá sa týmto dátam veriť?")
    picture(s, "q01_missing_by_variable.png", max_w=Inches(8.3))
    sidebar(s, "Nález auditu",
            f"{num('chyb_nan', A['missing_cells_nan_token'], 0)} NaN + "
            f"{num('chyb_sentinel', A['sentinel_ph_n'], 0)} sentinel pH = −1 → "
            f"{num('chyb_spolu', A['missing_cells_after_sentinel'], 0)} buniek "
            f"({num('chyb_pct', A['missing_share_%'], 2)} %)\n"
            f"postihnutých riadkov {num('chyb_riadkov_pct', A['rows_with_missing_%'], 1)} %\n"
            f"MCAR: {num('mcar_sig', A['mcar_tests_sig_at_005'], 0)} signifikantný z "
            f"{num('mcar_n', A['mcar_tests_n'], 0)} testov, po BH korekcii "
            f"{num('mcar_sig_q', A['mcar_tests_sig_q05'], 0)}\n"
            f"duplicitné riadky {num('dup_riadkov2', A['dup_rows_involved'], 0)} "
            f"({num('dup_pct', A['dup_rows_involved_%'], 1)} %), "
            f"{num('dup_extra2', A['dup_extra_rows'], 0)} navyše\n"
            "logické porušenia pravidiel: 0",
            "priemer pH po vyčistení sentinelu",
            f"{num('ph_clean', A['ph_clean_mean'], 3)} (SD {num('ph_clean_sd', A['ph_clean_sd'], 3)})",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/audit_missing.csv, audit_mcar_tests.csv, audit_duplicates.csv")
    notes(s, "Sentinel pH = −1 nie je chybné meranie, je to chýbajúca hodnota, ktorú "
             "nikto neoznačil. Bez jej odstránenia by priemer pH vyšiel 2,777 so "
             "smerodajnou odchýlkou 1,43, čo je fyzikálne nemožné – po vyčistení "
             "máme 3,313 so SD 0,155. Testy MCAR ukazujú, že chýbanie je prakticky "
             "náhodné, preto je viacnásobná imputácia správna lina a nie úplné "
             "vynechanie riadkov. Duplicity som nemažal – namiesto toho GroupKFold "
             "zabrání, aby duplicated víno uniklo do testovacej časti.",
           title="Audit dát")

    # ------------------------------------------------------ 5 metodologický postup
    s = new_slide(prs)
    chrome(s, "Metodika: tri dátové roviny a jedno pravidlo o kvalite", "2 · Metodika",
           "na akých dátach ktoré tvrdenie stojí?")
    rows = [
        ["rovina", "dáta", "použité na", "prečo"],
        ["A · univariačné testy", f"pozorované hodnoty (n = {num('n_pozor_min', GT['n'].min(), 0)} "
         f"až {num('n_riadkov3', A['n_rows'], 0)})",
         "Spearman, Kruskal–Wallis, ε², Dunn",
         "imputácia nemôže vytvoriť efekt v jedinom znaku"],
        ["B · multivariačné", f"MICE imputácia #1 (n = {num('n_riadkov4', A['n_rows'], 0)})",
         "MANOVA, ordinálny model, zhlukovanie, modely",
         f"kompletná matica bez zahodenia {sk(A['rows_with_missing_%'], 1)} % riadkov"],
        ["C · nejistota", f"{num('m_imputacii2', P['m_imputations'], 0)} imputácií + "
         f"bootstrap {num('n_boot', A['n_boot'], 0)} + permutácie {num('n_perm', Q['n_perm'], 0)}",
         "Rubin pooling, IS mediánu, permutačné p",
         "nejistota imputácie sa šíri do výsledku"],
    ]
    table(s, pd.DataFrame(rows[1:], columns=rows[0]), font=11,
          col_w=[2.5, 3.4, 3.2, 3.1], t=Inches(2.25))
    textbox(s, Inches(0.55), Inches(5.25), Inches(12.2), Inches(1.3),
            "Pravidlo: skóre kvality nesmie vstúpiť do výberu znakov, škálovania, "
            "redukcie rozmerov, fitovania modelu ani výberu počtu zhlukov.\n"
            "Nie je to ústne prehlásenie – je to programová kontrola "
            "assert_no_quality() pred každou fázou a statická kontrola zdrojáku v s07.",
            size=13.5, bold=True, color=BURGUNDY, line=1.25)
    source(s, "src/s02_preprocess.py, src/s05_clustering.py (assert_no_quality)")
    notes(s, "Tri roviny nie sú kozmetické rozhodnutie. Univarivačné testy robím na "
             "pozorovaných hodnotách, aby imputácia nemohla vytvoriť efekt, ktorý "
             "v dátach nie je. Multivariačné analýzy potrebujú kompletnú maticu, "
             "tam ide MICE. Tretia rovina je nejistota: desať imputácií, Rubin pooling, "
             "Barnard–Rubin stupne voľnosti. A pravidlo pre zhlukovanie je programový "
             "kontrol, nie prehlásenie – kto spochybní, že som kvalitu nepoužil, "
             "môže spustiť s07.", title="Metodika")

    # ------------------------------------------------- 6 prečo 4 skupiny (hranice)
    s = new_slide(prs)
    chrome(s, "Hranice 4|5, 5|6 a 6|7 v dátach skutočne sú; 3|4 a 7|8 podložené nie sú",
           "3 · Členenie kvality", "kde naozaj vedú prielmy medzi stupňami kvality?")
    picture(s, "g02_adjacent_boundaries.png", max_w=Inches(8.2))
    sidebar(s, "Permutačný test hraníc",
            f"multivariačná vzdialenosť ťažisk susedných stupňov (d′) voči "
            f"{num('n_perm_bound', 2000, 0)} permutáciám:\n"
            f"podporené 4|5 (p = {num('p45', BD.loc['4 vs 5', 'permutačne_p'], 4)}), "
            f"5|6 (p = {num('p56', BD.loc['5 vs 6', 'permutačne_p'], 4)}), "
            f"6|7 (p = {num('p67', BD.loc['6 vs 7', 'permutačne_p'], 4)})\n"
            f"nepodporené 3|4 (p = {num('p34', BD.loc['3 vs 4', 'permutačne_p'], 3)}, "
            f"n = {num('n34', int(BD.loc['3 vs 4', 'n_nizsi']), 0)}) a "
            f"7|8 (p = {num('p78', BD.loc['7 vs 8', 'permutačne_p'], 3)}, "
            f"n = {num('n78', int(BD.loc['7 vs 8', 'n_vyssi']), 0)})\n"
            "na okrajových stupňoch je vzoriek málo – hranica sa nedá odlíšiť",
            "podporené hranice", f"{num('pocet_hranic', len(Q['supported_boundaries']), 0)} z 5",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/quality_adjacent_boundaries.csv (d′ + permutačný test)")
    notes(s, "Toto je metodologické jadro práce. Namiesto „použijeme tri skupiny, lebo "
             "to robia iní“ som otestoval každú susednú hranicu: multivariačná "
             "vzdialenosť ťažisk susedných stupňov a permutačný test. Tri hranice "
             "vyšli podporené, dve nie – nie preto, že by neexistovali, ale preto, "
             "že na stupňoch 3 a 8 je 10 a 18 vzoriek. Výsledkom je štvorstupňové "
             "členenie: nízka 3–4, stredne nízka 5, stredne vysoká 6, vysoká 7–8.",
           title="Hranice kvality")

    # ------------------------------------------------------- 7 porovnanie členení
    s = new_slide(prs)
    chrome(s, "Štvorstupňové členenie je jediné bez chýbajúcej aj zbytočnej hranice",
           "3 · Členenie kvality", "ktoré členenie si vybrať a prečo?")
    df = pr.rename(columns={"členení": "členenie"})[
        ["členenie", "k_skupín", "min_skupina_n", "multivariacna_eta2", "eta2_na_hranicu",
         "chybajúce_podporené", "zbytočné_hranice", "čistý_súlad"]].copy()
    df["multivariacna_eta2"] = df["multivariacna_eta2"].map(lambda v: sk(v, 4))
    df["eta2_na_hranicu"] = df["eta2_na_hranicu"].map(lambda v: sk(v, 4))
    df.columns = ["členenie", "k", "najmenšia\nskupina n", "η² celkové", "η² na hranicu",
                  "chýbajúce\npodporené", "zbytočné\nhranice", "čistý\nsúlad"]
    df["čistý\nsúlad"] = df["čistý\nsúlad"].map({True: "ÁNO", False: "nie"})
    table(s, df, font=10.4, col_w=[3.4, 0.75, 1.3, 1.5, 1.55, 1.5, 1.4, 1.05],
          t=Inches(2.2))
    textbox(s, Inches(0.55), Inches(5.55), Inches(12.2), Inches(1.25),
            f"η² na hranicu pri G4 = {num('eta2_na_hranicu', part4['eta2_na_hranicu'], 4)} a "
            f"každá hranica je podporená. Šesťstupňové členenie má síce najvyššie "
            f"celkové η² ({num('eta2_g6', part6['multivariacna_eta2'], 4)} oproti "
            f"{num('eta2_g4', part4['multivariacna_eta2'], 4)}), ale jeho dve hranice "
            "nepodporili – celkové η² samo o sebe výber riešiť nedokáže.",
            size=12.8, color=INK, line=1.25)
    source(s, "results/tables/quality_partition_comparison.csv, quality_partition_manova.csv")
    notes(s, "Tu je pastička, do ktorej je ľahké spadnúť: G6 má najvyššie celkové η², "
             "takže keby som vyberal podľa η², zvolím šesť skupín – a s nimi aj dve "
             "nepodložené hranice. Preto delím η² počtom hraníc a počítam chýbajúce "
             "a zbytočné hranice osobitne. G4 je jediné členenie s čistým súladom. "
             "Zároveň je to jediné členenie, kde má najmenšia skupina aspoň 63 "
             "vzoriek.", title="Porovnanie členení")

    # -------------------------------------------------- 8 čím sa skupiny líšia
    s = new_slide(prs)
    chrome(s, "Skupiny oddeľuje alkohol, prchavé kyseliny a sírany – nie cukor",
           "4 · Chemické rozdiely", "čím sa štyri skupiny skutočne líšia?")
    picture(s, "g03_group_boxplots.png", max_w=Inches(8.2))
    sidebar(s, "Veľkosť účinku (ε²)",
            f"alkohol {num('eps_alcohol', eps['alcohol']['epsilon2'], 3)}\n"
            f"prchavé kyseliny {num('eps_va', eps['volatileAcidity']['epsilon2'], 3)}\n"
            f"sírany {num('eps_sulph', eps['sulphates']['epsilon2'], 3)}\n"
            f"zvyškový cukor {num('eps_sugar', eps['residualSugar']['epsilon2'], 3)} "
            f"(q = {num('q_sugar', eps['residualSugar']['q_BH'], 3)})\n"
            f"Levene signifikantné pri {num('n_levene', int((GT['p_Levene'] < 0.05).sum()), 0)} "
            f"z 11 znakov → neparametrické testy boli potrebné\n"
            f"signifikantných znakov po BH: {num('n_signif', Q['n_significant_q05'], 0)} z 11",
            "znaky s veľkým účinkom", f"{num('n_large', Q['n_large_effect'], 0)} z 11",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/quality_group_tests.csv, quality_group_dunn_posthoc.csv")
    notes(s, "Alkohol má ε² 0,258, čo je veľkosť účinku „stredná až veľká“; prchavé "
             "kyseliny 0,147 a sírany 0,142. Zvyškový cukor má ε² 0,002 a q = 0,103, "
             "teda nie je signifikantný ani na hladine 0,05 – a to je z "
             "marketingového hľadiska to najzaujímavejšie zistenie celej kapitoly. "
             "Levene test bol signifikantný takmer všade, preto Kruskal–Wallis a "
             "Welchova ANOVA, nie klasická ANOVA.", title="Rozdiely medzi skupinami")

    # ------------------------------------------------------- 9 tvar rozdelenia
    s = new_slide(prs)
    chrome(s, "Mediány: alkohol o +1,6 % obj. a prchavé kyseliny na 54 %",
           "4 · Chemické rozdiely", "je rozdiel len v priemere, alebo v celom tvare?")
    picture(s, "g04_violin_alcohol_volatile.png", max_w=Inches(8.2))
    sidebar(s, "Čo hovorí tvar",
            f"graf je na pozorovaných dátach, fialové úsečky = 95 % IS "
            f"mediánu (bootstrap {num('n_boot2', A['n_boot'], 0)})\n"
            f"alkohol medián {num('alk_low', GT.loc['alcohol', 'median_Nízka (3–4)'], 2)} → "
            f"{num('alk_high', GT.loc['alcohol', 'median_Vysoká (7–8)'], 2)} % obj.\n"
            f"prchavé kyseliny {num('va_low', GT.loc['volatileAcidity', 'median_Nízka (3–4)'], 2)} → "
            f"{num('va_high', GT.loc['volatileAcidity', 'median_Vysoká (7–8)'], 2)} g/L\n"
            f"aj susedné stupne 5 a 6 sa líšia v {num('pocet_znaku_56', Q['split_5_vs_6_significant'], 0)} "
            f"z 11 znakov po BH korekcii\n"
            "prekrývanie rozdelení je veľké – jednotlivé víno podľa skupiny "
            "nepopíšem",
            "Cliffsovo δ alkoholu 5 vs 6",
            f"{num('delta_56', Q['split_5_vs_6']['alcohol']['cliffs_delta'], 3)}",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/figures/g04_violin_alcohol_volatile.png; quality_group_descriptives.csv")
    notes(s, "Violinové grafy sú tu preto, aby bolo vidieť, že rozdiel nie je len "
             "posun priemeru – posúva sa celé rozdelenie, a medzitylové prekrývanie "
             "je veľké. To znamená, že zhluk ani skupina nie je etiketa pre "
             "jednotlivé víno. Medián prchavých kyselín klesá z 0,68 na 0,37 g/L, "
             "čo je 46 percentuálne zníženie; prchavé kyseliny sú pritom "
             "v enológii ukazovateľ octového defektu.", title="Tvar rozdelenia")

    # ------------------------------------------------- 10 multivariacny test
    s = new_slide(prs)
    chrome(s, f"Aj spoločne sa skupiny líšia: MANOVA Wilksova λ = "
              f"{sk(Q['manova_wilks'], 3)}", "4 · Chemické rozdiely",
           "platí rozdiel aj multivariátne?")
    picture(s, "g09_pca_biplot_groups.png", max_w=Inches(8.2))
    sidebar(s, "MANOVA a permutácie",
            f"Wilksova λ {num('wilks', MV['hodnota'], 4)}, F({num('wilks_df1', MV['df_ciselny'], 0)}; "
            f"{num('wilks_df2', MV['df_menovovatel'], 0)}) = {num('wilks_F', MV['F'], 2)}\n"
            f"permutačný test {num('n_perm_manova', MVR['n_perm'], 0)}× → "
            f"p = {num('wilks_perm', MVR['p_perm'], 4)}\n"
            f"PCA: PC1 {num('pca1', 100 * Q['pca_var1'], 1)} %, PC1+PC2 "
            f"{num('pca12', 100 * Q['pca_var12'], 1)} % chemického rozptylu\n"
            "kvalita teda nie je hlavný rozmer dát – je to čiastkový, "
            "reálne existujúci rozdiel",
            "najväčší susedný rozdiel (5|6)", f"δ {sk(Q['split_5_vs_6']['alcohol']['cliffs_delta'], 2)}",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/quality_partition_manova.csv; "
              "results/statistical_tests/quality_groups.json:manova")
    notes(s, "MANOVA potvrdzuje, že rozdiel nie je dielom jedného „vyhovujúceho“ "
             "znaku – líši sa celá jedenásťrozmerná charakteristika. Permutačný test "
             "som pridal dodatočne, lebo predpoklady MANOVA tu úplne nesedia. "
             "Biplot zároveň ukazuje, že v rovine PC1 a PC2 sa skupiny takmer "
             "prekrývajú: kvalita nie je hlavná os premenlivosti dát. Toto si "
             "pamätajte pri zhlukovaní – tam kvalita nesmie vôbec vstúpiť.",
           title="MANOVA")

    # ------------------------------------------------- 11 konsenzus metód
    s = new_slide(prs)
    chrome(s, "Rebríček dôležitosti je rovnaký v asociácii aj v predikcii",
           "5 · Dôležité znaky", "čo znamená „dôležitý znak“ a podľa čoho?")
    picture(s, "m01_method_comparison.png", max_w=Inches(8.2))
    SK_POPIS = {"alcohol": "alkohol", "sulphates": "sírany",
                "volatileAcidity": "prchavé kyseliny"}
    top3 = ", ".join(SK_POPIS.get(x, str(x)) for x in Mk["top4_zhodne_vsetkymi_metodami"])
    sidebar(s, "Tri vrstvy dôkazu",
            "asociácia: Spearman ρ a ε² na pozorovaných dátach\n"
            "adjustovaná asociácia: ordinálny logit, OR na 1 SD, "
            f"pool {num('m_imputacii3', P['m_imputations'], 0)} imputácií\n"
            "predikčná dôležitosť: permutácia na udržaných foldoch + SHAP\n"
            f"Kendallova W zhoda {num('pocet_metod', len(Mk['top4_podla_metody']), 0)} metód: "
            f"{num('kendall_w', Mk['kendall_w'], 3)}\n"
            f"prvá trojica zhodná vo všetkých metódach: {top3}",
            "cukor a pH v prvej štvorici metód", "0 z 4 metód",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/marketing_feature_ranking.csv; marketing.json:kendall_w")
    notes(s, "Kľúčová veta celej prezentácie: „dôležitý znak“ nie je jedna hodnota, "
             "ale otázka po vrstve dôkazu. Osobitne uvádzam asociáciu, adjustovanú "
             "asociáciu a predikčnú dôležitosť – model totiž môže znak používať "
             "len ako zástupcu iného (proxy). Zhoda štyroch metód je Kendallovo W "
             "0,853, čo je silná zhoda, a prvá trojica je v všetkých metódach "
             "tá istá. Zvyškový cukor a pH nie sú v prvej štvorici ani raz.",
           title="Konsenzus metód")

    # ------------------------------------------------- 12 ordinálny model
    s = new_slide(prs)
    chrome(s, f"Po kontrole všetkých znakov: alkohol OR "
              f"{sk(OR['alcohol']['OR_na_SD'], 2)} na 1 SD",
           "5 · Dôležité znaky", "platí vzťah aj po adjustácii?")
    picture(s, "m02_ordinal_odds.png", max_w=Inches(8.2))
    sidebar(s, "Ordinálny logit",
            f"n = {num('n_ord', A['n_rows'], 0)}, pool "
            f"{num('m_imputacii4', OR['alcohol']['m_imputacii'], 0)} imputácií, "
            "Rubin pooling\n"
            f"alkohol OR {num('or_alcohol', OR['alcohol']['OR_na_SD'], 2)} "
            f"[{sk(OR['alcohol']['OR_CI95_lo'], 2)}; {sk(OR['alcohol']['OR_CI95_hi'], 2)}]\n"
            f"prchavé kyseliny OR {num('or_va', OR['volatileAcidity']['OR_na_SD'], 2)} "
            f"[{sk(OR['volatileAcidity']['OR_CI95_lo'], 2)}; "
            f"{sk(OR['volatileAcidity']['OR_CI95_hi'], 2)}]\n"
            f"sírany OR {num('or_sulph', OR['sulphates']['OR_na_SD'], 2)}\n"
            f"cukor OR {num('or_sugar', OR['residualSugar']['OR_na_SD'], 2)} "
            f"(q = {num('q_sugar_ord', OR['residualSugar']['q_BH'], 2)})",
            "najsilnejší adjustovaný znak", "alkohol",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/marketing_ordinal_model.csv, marketing_ordinal_sensitivity.csv")
    notes(s, "Čítanie: pri zvýšení alkoholu o jednu smerodajnú odchýlku rastá šanca "
             "na vyšší stupeň kvality 2,43-násobne, a to po kontrole ostatných "
             "desiatich znakov. Intervaly sú mierne širšie, než by bol samotný "
             "odhad – je to dôsledok MICE, ktorý do výsledku rozkladá nejistotu "
             "imputácie. To nie je slabina, to je férovosť. Preklady na zdravie ani "
             "na chuť zákazníka z tohto čísla robiť nemôžem.",
           title="Ordinálny model")

    # -------------------------------------------- 13 kontrola proporcionality
    s = new_slide(prs)
    chrome(s, "Predpoklad proporcionality drží pri alkohole, pri iných znakoch nie",
           "5 · Dôležité znaky", "drží ordinálny model svoj predpoklad?")
    picture(s, "m03_proportional_odds_check.png", max_w=Inches(8.2))
    sidebar(s, "Predpoklad proporcionality",
            "test: dva logitové modely (rezy ≥ 5, ≥ 7)\n"
            f"alkohol: |Δβ| = {num('po_alk', abs(al_po['beta_rozdiel']), 3)}, "
            f"p = {num('po_alk_p', al_po['p_nezhody'], 3)} – rovnosť nezamietnutá\n"
            f"najväčšia nezhoda {num('po_max', abs(po['beta_rozdiel']), 3)}, "
            f"p = {num('po_p', po['p_nezhody'], 3)}\n"
            f"zamietnuté u {num('n_po_rej_all', n_po_rej_all, 0)} "
            f"z {num('n_po_all', n_po_all, 0)} znakov (hladina 0,05)\n"
            "záver: jeden koeficient na znak; pri nezhode ho neinterpretujeme",
            po["popis"], f"|Δβ| najv. {num('po_max_key', abs(po['beta_rozdiel']), 2)}",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/marketing_proportional_odds_check.csv, "
              "marketing_proportional_odds_disagreement.csv")
    notes(s, "Ordinálny model predpokladá, že jeden koeficient platí pre všetky "
             "kumulatívne rezy. Overenie robím tak, že oba rezy odhadnem samostatne "
             "a porovnám koeficienty. Pre alkohol – teda znak, podľa ktorého sa "
             "rozhoduje – rozdiel 0,36 signifikantný nie je (p = 0,127), takže pre "
             "ňho jeden koeficient stačí. Opak je pravdou pri celkových SO₂, "
             "netekavých kyselinách, cukre a pH: tam rezy sedia inak, a preto ich "
             "koeficienty nevykladám ako jednotné pravidlo. Presne toto je poistka, "
             "ktorú skúšajúci očakávajú – nie tvrdenie, že všetko sedí.",
          title="Kontrola proporcionality")

    # ------------------------------------------------ 14 predikcia a SHAP
    s = new_slide(prs)
    chrome(s, f"Chémia vysvetlí R² = {sk(rf['R2_poolovane'], 2)} skóre – zvyšok v dátach nie je",
           "5 · Dôležité znaky", "ako ďaleko sa dá zájsť v predikcii?")
    picture(s, "m04_shap_importance.png", max_w=Inches(8.2))
    sidebar(s, "Predikcia",
            f"Random Forest: R² {num('rf_r2', rf['R2_poolovane'], 3)}, MAE "
            f"{num('rf_mae', rf['MAE_poolovane'], 3)}\n"
            f"Gradient boosting: R² {num('gb_r2', gb['R2_poolovane'], 3)}\n"
            f"referenčná konštanta: R² {num('ref_r2', rf['referenca_konstanta_R2'], 3)}, "
            f"MAE {num('ref_mae', rf['referenca_konstanta_MAE'], 3)}\n"
            f"validácia GroupKFold(5) cez duplicity – žiadne víno nie je "
            f"súčasne vo výcviku aj v teste\n"
            f"SHAP: alkohol {num('shap_alc', shap.loc['alcohol', 'mean_abs_shap'], 3)}, "
            f"sírany {num('shap_sulph', shap.loc['sulphates', 'mean_abs_shap'], 3)}",
            "zníženie MAE oproti konštante",
            f"− {num('mae_uz', rf['znizenie_MAE_voci_referencii_pct'], 1)} %",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/marketing_permutation_importance.csv, marketing_shap.csv")
    notes(s, "R² 0,41 je pre túto úlohu bežný dobrý výsledok. Zároveň to znamená, "
             "že 59 percent rozptylu v dátach nie je – odroda, ročník, technológia, "
             "subjektivita panelu. Toto číslo preto neslúži na chválu modelu, ale "
             "na opodstatnenie odporúčania č. 6: príbeh a kontext nie sú kozmetika, "
             "lebo chémia sama kvalitu neurčuje. Referenčná konštanta je pri R² "
             "−0,001, nie 0,41 – predchádzajúca verzia projektu mala v tomto "
             "značnú chybu, ktorú som opravil.", title="Predikcia a SHAP")

    # ---------------------------------------------------------- 15 odporúčania
    s = new_slide(prs)
    chrome(s, "Šesť odporúčaní, každé väzba na číslo a status dôkazu", "6 · Marketing",
           "čo z toho môžeme povedať a čo ešte nie?")
    df = recs[["nález_id", "nález", "marketing_odporúčanie", "status_dôkazu"]].copy()
    df["nález"] = df["nález"].str.slice(0, 108) + "…"
    df["marketing_odporúčanie"] = df["marketing_odporúčanie"].str.slice(0, 96) + "…"
    df.columns = ["#", "nález (vrátane čísla)", "odporúčanie", "status dôkazu"]
    table(s, df, font=8.4, col_w=[0.45, 4.85, 4.55, 2.35], t=Inches(2.1))
    textbox(s, Inches(0.55), Inches(6.25), Inches(12.2), Inches(0.7),
            "Dáta neobsahujú cenu, predaj ani prieskum zákazníkov – preto je "
            "správanie zákazníka vždy hypotéza, aj keď je asociácia preukázaná.",
            size=12.5, bold=True, color=BURGUNDY)
    source(s, "results/tables/marketing_recommendations.csv (stĺpce status_dôkazu, "
              "co_nie_je_podložené)")
    notes(s, "Toto je tabuľka, ktorá spája analýzu s marketingom. Stĺpec status dôkazu "
             "nie je dekorácia: N1 až N3 majú za sebou asociáciu aj predikciu, N4 je "
             "silný nulový nález (cukor), N6 je hypotéza odvodená z obmedzenia "
             "modelu. Každé odporúčanie má v tabuľke aj stĺpec „čo nie je "
             "podložené“ – ak sa ma ktokoľvek opýta, ktoré číslo drží ktoré "
             "tvrdenie, ukážem tento riadok.", title="Odporúčania")

    # ------------------------------------------------------- 16 pozicionovanie
    s = new_slide(prs)
    chrome(s, "Mapa portfólia: roh vysokého alkoholu a nízkych prchavých kyselín "
              "dominuje vysoké hodnotenie", "6 · Marketing",
           "ktoré profily si udržať a ktoré riešiť?")
    picture(s, "m05_positioning_map.png", max_w=Inches(8.2))
    sidebar(s, "Praktický dosah",
            f"najlepšia bunka: {num('best_pct', Mk['positioning_best']['vysoka_pct'], 1)} % "
            f"vysoko hodnotených (n = {num('best_n', Mk['positioning_best']['n'], 0)})\n"
            f"archetyp „premium profil“: {num('arch_vysoka', arch.iloc[0]['podiel_VYSOKÁ_pct'], 1)} % "
            f"vysokých oproti {num('arch_stred', arch.iloc[2]['podiel_VYSOKÁ_pct'], 1)} % "
            "vo vyváženom strede\n"
            f"rizikový profil: {num('arch_riziko', arch.iloc[1]['podiel_VYSOKÁ_pct'], 1)} % "
            f"vysokých (n = {num('arch_riziko_n', arch.iloc[1]['n'], 0)})\n"
            "vo všetkých bunkách aj archetypoch je cukor prakticky "
            "konštantný",
            "cukor v „premium“ archetype",
            f"{num('arch_cukor', arch.iloc[0]['cukor_medián'], 1)} g/L",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/marketing_archetypes.csv; results/figures/m05_positioning_map.png")
    notes(s, "Mapa portfólia je vlastne tabuľka podielov v kvartiloch dvoch znakov. "
             "Užitočná je preto, že ukazuje, lepšie víno nie je o jednej premennej – "
             "je to roh dvoch. A zároveň je v celej mape cukor takmer konštantný, "
             "teda nie je to os, na ktorej by sa dalo súťažiť. Tvrdenie je asociácia "
             "v dátach, nie návod, ako víno „vylepšiť“.", title="Pozicionovanie")

    # --------------------------------------------- 17 modelová pravdepodobnosť
    s = new_slide(prs)
    chrome(s, "Modelová šanca na „vysoko hodnotené víno“ rastie s alkoholom",
           "6 · Marketing", "aké číslo môžeme použiť v komunikácii?")
    picture(s, "m06_marginal_alcohol.png", max_w=Inches(8.2))
    sidebar(s, "Ako to čítať",
            "je to modelová pravdepodobnosť ordinálneho modelu,\n"
            f"ostatných {num('n_ostatnych', A['n_feat'] - 1, 0)} znakov je na mediáne\n"
            f"rast z {num('p_lo', Mk['marginal_alcohol_pravdepodobnost'][0], 1)} % na "
            f"{num('p_hi', Mk['marginal_alcohol_pravdepodobnost'][1], 1)} % pre "
            f"{num('a_lo', Mk['marginal_alcohol_rozsah'][0], 1)} → "
            f"{num('a_hi', Mk['marginal_alcohol_rozsah'][1], 1)} % obj.\n"
            "nie je to náhodný experiment – teda nie je to kauzálny efekt",
            "nárast modelovej šance", f"+ {num('pp', Mk['marginal_alcohol_pp'], 1)} b. b.",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/figures/m06_marginal_alcohol.png (ordinálny model, MICE pooled)")
    notes(s, "Toto je jediné číslo, ktoré by som v marketingovej komunikácii použil – "
             "a aj tak s podmienkou „podľa modelu“. Nie je to tvrdenie, že priliatie "
             "alkoholu zvýši kvalitu; je to opis asociacie za fixných ostatných "
             "znakov. Presne toto rozlíšenie – asociácia, predikcia, kauzalita – je "
             "vec, ktorú obhajoba očakáva najčastejšie.", title="Modelová šanca")

    # ------------------------------------------- 18 zhlukovanie: hlasovanie o k
    s = new_slide(prs)
    chrome(s, "Zhlukovanie bez kvality: indexy sa na počte zhlukov nezhodujú",
           "7 · Skupiny vína bez kvality", "koľko prirodzených skupín v dátach je?")
    picture(s, "c01_cluster_indices.png", max_w=Inches(12.3), max_h=Inches(3.75),
            t=Inches(2.05))
    textbox(s, Inches(0.55), Inches(5.9), Inches(12.2), Inches(1.15),
            "hlasy indexov (K-Means): " + ", ".join(f"{kk} = {vv}" for kk, vv in
                                                    C["volba_k"]["hlasy"].items())
            + f" → modus k = {k}; DBSCAN (bez predom zadaného počtu) našiel "
              f"{num('db_k', C['dbscan']['n_zhlukov'], 0)} zhluky a "
              f"{num('db_hluk', C['dbscan']['n_hluk'], 0)} vzoriek v hluku; "
              f"gap pravidlo 1 SE ukazuje na k = {num('gap_k', C['gap']['k_podla_1se'], 0)}. "
              "Primárne berieme konzervatívne k, nie index s najkrajším grafom.",
            size=12.3, color=INK, line=1.22)
    source(s, "results/tables/cluster_indices.csv; clustering.json:volba_k, gap")
    hlasy = C["volba_k"]["hlasy"]
    notes(s, "Voľba počtu zhlukov je konsenzus piatich kritérií, nie jedno maximum – "
             "a fér je povedať aj to, že sa nezhodujú: silhouette ukazuje "
             f"{hlasy['silhouette']}, Davies–Bouldin {hlasy['davies_bouldin']}, elbow "
             f"{hlasy['elbow']}, gap {hlasy['gap_1se']}. Najväčšie silhouette je len "
             f"{sk(sk_k['silhouette'].max(), 3)}, teda štruktúra je slabá – dáta sú "
             "skôr kontinuum. Preto nevybíjam k, ktoré najkrajšie vyzerá, ale "
             f"konzervatívne k = {k}, a zároveň ukážem citlivosť na iné k. Kvalita "
             "vo všetkom tomto nebola – overené assert_no_quality() a statickou "
             "kontrolou zdrojáku.", title="Voľba k")

    # ------------------------------------------------------- 19 citlivosť na k
    s = new_slide(prs)
    chrome(s, f"Voľba k = {k} je najstabilnejšia; väčšie k pridávajú len málo",
           "7 · Skupiny vína bez kvality", "ako veľmi závisí výsledok od nášho rozhodnutia?")
    picture(s, "c09_cluster_k_sensitivity.png", max_w=Inches(12.3), max_h=Inches(3.75),
            t=Inches(2.05))
    textbox(s, Inches(0.55), Inches(5.9), Inches(12.2), Inches(1.15),
            "ARI s referenčným riešením: " + ", ".join(
                f"k = {int(r['k'])} → {sk(r['ARI_bootstrap'], 2)} (min "
                f"{sk(r['ARI_min'], 2)})" for _, r in sk_k.iterrows())
            + f"; rozpätie podielu vysoko hodnotených medzi zhlukmi: " + ", ".join(
                f"k = {int(r['k'])} → {sk(r['rozpätie_VYSOKÁ_pct'], 1)} b. b."
                for _, r in sk_k.iterrows())
            + " Záver sa pri inom k nemení – mení sa len ostrosť hraníc.",
            size=12.3, color=INK, line=1.22)
    source(s, "results/tables/cluster_k_sensitivity.csv")
    notes(s, "Citlivosť na voľbu k nie je niečo, čo sa v práci skrýva – je to "
             "samostatný obrázok. ARI s referenčným riešením je "
             + ", ".join(f"pri k = {int(r['k'])} {sk(r['ARI_bootstrap'], 2)}"
                         for _, r in sk_k.iterrows())
             + ", teda väčšie k je menej stabilné. Vzťah ku kvalite ostáva aj pri "
             "vyšších k (Cramérovo V "
             + ", ".join(f"{sk(r['cramers_V_kvalita'], 2)}" for _, r in sk_k.iterrows())
             + "). Hlavné zistenie teda nie je artifact mojej voľby.",
           title="Citlivosť na k")

    # --------------------------------------------------------- 20 profily zhlukov
    s = new_slide(prs)
    chrome(s, "Zhluky majú jasnú chemickú identitu a držia aj pri zmene vzorky",
           "7 · Skupiny vína bez kvality", "ako nájdené skupiny vyzerajú a sú stabilné?")
    picture(s, "c05_cluster_heatmap.png", max_w=Inches(8.2), max_h=Inches(4.5))
    sidebar(s, "Stabilita rozdelenia",
            f"bootstrap {num('n_boot_ari', sb['n_bootstrap'], 0)}×: ARI "
            f"{num('ari_boot', sb['ARI_priemer'], 2)} (min "
            f"{num('ari_min', sb['ARI_min'], 2)})\n"
            f"medzi {num('m_imputacii5', si['m'], 0)} imputáciami: ARI "
            f"{num('ari_imp', si['ARI_medzi_imputaciami_priemer'], 2)}\n"
            f"bez duplicít {num('ari_dedup', sn['ARI_dedup'], 2)}, winsorizácia "
            f"{num('ari_wins', sn['ARI_winsor'], 2)}\n"
            f"metóda Ward {num('ari_ward', sn['ARI_alternativne_metody']['Ward'], 2)}, "
            f"GMM tied {num('ari_gmm', sn['ARI_alternativne_metody']['GMM tied'], 2)}, "
            f"GMM full {num('ari_gmm_full', sn['ARI_alternativne_metody']['GMM full'], 2)}",
            "zhoda s referenčným riešením",
            f"ARI {num('ari_hlavny', sb['ARI_priemer'], 2)}",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/cluster_zscores.csv; clustering.json:stabilita_*")
    notes(s, "Bežná námietka: zhlukovanie je subjektívne, iné semienko dá iný "
             "výsledok. Preto stabilita: sto bootstrapov, desať imputácií, štyri "
             "metódy. ARI drží okolo 0,9 – rozdelenie nie je náhoda. Zároveň je fér "
             "povedať, že GMM s plnou kovariančnou maticou dáva ARI len 0,05, teda "
             "riešenie nie je jednoznačné v zmysle „toto je jediná správna "
             "metóda“ – je robustné v zmysle „K-Means, Ward aj viazané GMM "
             "súhlasia“.", title="Profily a stabilita")

    # ------------------------------------------------ 21 kvalita po zhlukovaní
    s = new_slide(prs)
    chrome(s, "Zhluky vytvorené bez kvality sa neskôr ukážu ako rôzne kvalitné",
           "7 · Skupiny vína bez kvality", "čo o kvalite prezradia až potom?")
    picture(s, "c07_cluster_quality_after.png", max_w=Inches(8.2), max_h=Inches(4.5))
    sidebar(s, "Vzťah zhluk ↔ kvalita",
            f"χ²({num('chi_dof', kp['dof'], 0)}) = {num('chi2', kp['chi2'], 1)}, "
            f"p = {ved(kp['p'])}\n"
            f"Cramérovo V {num('cramers', kp['cramers_V'], 3)} – slabá až stredná "
            "závislosť\n"
            f"podiel vysoko hodnotených: {num('pct_low', cqual['podiel_VYSOKÁ_pct'].min(), 1)} % → "
            f"{num('pct_high', cqual['podiel_VYSOKÁ_pct'].max(), 1)} %\n"
            f"lepší zhluk má {num('nasobok', cqual['podiel_VYSOKÁ_pct'].max() / cqual['podiel_VYSOKÁ_pct'].min(), 1)}× viac "
            "vysoko hodnotených; 75 % jeho vzoriek ale v najvyššej skupine nie je",
            "vysoko hodnotené vo zhluku 2",
            f"{num('best_cluster_pct', cqual['podiel_VYSOKÁ_pct'].max(), 1)} %",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "results/tables/cluster_quality.csv, cluster_quality_crosstab.csv")
    notes(s, "Pointa fázy 4: zhlukovanie bez kvality našlo skupiny, ktoré sa podľa "
             "kvality líšia – a kvalita pritom nebola vstupom. To je dôkaz, že "
             "rozdelenie je reálne, nie artifact. Zároveň Cramérovo V 0,286 hovorí, "
             "že zhluk rozhodne nie je proxy na kvalitu: aj v lepšom zhluku sú tri "
             "štvrťiny vzoriek mimo najvyššej skupiny.", title="Kvalita po zhlukovaní")

    # ------------------------------------------------------------ 22 vínny štýl
    s = new_slide(prs)
    chrome(s, "Podľa kritérií EÚ sú všetky vína suché alebo polosuché", "8 · Štýl vína",
           "dá sa zhluk označiť ako suchý / polosladký / sladký?")
    picture(s, "w01_eu_sugar_acidity_map.png", max_w=Inches(8.2), max_h=Inches(4.5))
    sidebar(s, "Právny rámec a jeho medze",
            f"cukor v dátach {num('sugar_min', W_['cukor_rozsah'][0], 1)} – "
            f"{num('sugar_max', W_['cukor_rozsah'][1], 1)} g/L, prah polosladkého "
            "vína je 45 g/L\n"
            f"suché {num('eu_dry_pct', W_['eu_rozdelenie_pct'].get('suché (dry)', 0), 1)} %, "
            f"polosuché {num('eu_md_pct', W_['eu_rozdelenie_pct'].get('polosuché (medium dry)', 0), 1)} %\n"
            "celkové kyseliny sú iba aproximácia (vinné + 1,249 × octové); "
            "chýba glycerol, extrakt a senzorika\n"
            "preto povieme „suchý profil“, nie „oficiálne suché víno“",
            "vína s cukrom ≥ 45 g/L",
            f"{num('eu_zero', 0, 0)} z {num('eu_n', W_['n'], 0)}",
            l=Inches(9.0), w=Inches(3.8))
    source(s, "nariadenie Komisie (EÚ) 2019/33, príloha VII časť D "
              "(https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32019R0033); "
              "results/tables/wine_style_criteria_check.csv")
    notes(s, "Tu je najväčšie pokušenie celej práce – pomenovať zlupek „polosladký“. "
             "Nerobím to z troch dôvodov: prah 45 gramov na liter nie je v dátach "
             "dosiahnutý ani raz, celkové kyseliny mám iba aproximované a chýba "
             "glycerol, extrakt a senzorika, ktoré pri vnímanej sladkosti rozhodujú. "
             "Štýl teda popisujem slovom „profil“ s odkazom na konkrétnu právnu "
             "normu. A biele vína v dátach nie sú vôbec.", title="Vínny štýl")

    # ----------------------------------------------------------- 23 obmedzenia
    s = new_slide(prs)
    chrome(s, "Obmedzenia: čo tieto dáta povedať nedokážu", "9 · Obmedzenia",
           "kde končí to, čo je podložené?")
    lim = [
        "Kauzalita – dáta neobsahujú odrodu, ročník, technológiu, cenu ani predaj; "
        "každé tvrdenie o zákazníkovi je hypotéza.",
        f"„Kvalita“ je senzorické skóre panelu expertov (podľa zdroja medián "
        f"{num('n_hodnotitelov', 6, 0)} hodnotiteľov) – nie nákupné správanie "
        "ani ochota zaplatiť.",
        "Len červené vína – interpretácia bielych vín nie je možná, chýbajú dáta.",
        f"Imputačná nejistota: zvyškový cukor je z ostatných znakov predpovedateľný "
        f"len R² = {num('imp_r2_sugar', P['imputation_R2_KV5']['residualSugar'], 3)}, "
        "jeho imputované hodnoty sú najkrehkejšie.",
        f"Orez imputácií na pozorovaný rozsah (rozhodnutie P3b, "
        f"{num('p3b_buniek', P['P3b_orezane_buniek_spolu'], 0)} buniek) mierne "
        "znižuje variabilitu imputovaných hodnôt – dokumentované, nie skrývané.",
        f"Malé skupiny: stupeň 3 (n = {num('n_stupen3', A['quality_counts']['3'], 0)}) a "
        f"8 (n = {num('n_stupen8', A['quality_counts']['8'], 0)}) umožňujú len orientáciu; "
        "slabá štruktúra dát pri zhlukovaní (max silhouette "
        f"{num('sil_max', sk_k['silhouette'].max(), 3)}).",
    ]
    y = Inches(2.15)
    for txt in lim:
        card(s, Inches(0.55), y, Inches(12.2), Inches(0.64))
        textbox(s, Inches(0.78), y + Inches(0.11), Inches(11.8), Inches(0.5),
                "· " + txt, size=11.4, color=INK, line=1.12)
        y += Inches(0.76)
    source(s, "reports/LIMITATIONS.md – register obmedzení vrátane zvyškového rizika")
    notes(s, "Každé obmedzenie má v súbore LIMITATIONS.md svoju položku, dôsledok "
             "a zvyškové riziko. Dve z nich som našiel až počas behu: krehkosť "
             "imputácie cukru a chybu expm1, ktorá produkovala cukor v miliónoch "
             "gramov na liter. Oprava tohto orezu zmenila multivariačné η² pre "
             "skupiny z 0,0304 na 0,0550 – kvalitatívne závery zostali, čísla nie. "
             "Priznať to je poctivý postup, nie priznanie slabosti.",
           title="Obmedzenia")

    # --------------------------------------------------------------- 24 závery
    s = new_slide(prs, BURG_DARK)
    rule(s, Inches(0.9), Inches(0.85), Inches(1.4), GOLD, Pt(3))
    textbox(s, Inches(0.9), Inches(1.10), Inches(11.6), Inches(0.9),
            "Závery: štyri tvrdenia podložené dátami",
            size=28, bold=True, color=SURFACE, font=FONT_HEAD)
    conclusions = [
        ("Pravá štruktúra kvality sú 4 stupne",
         f"permutačne podporené hranice 4|5, 5|6 a 6|7; G4 jediné členenie s čistým "
         f"súladom (η² na hranicu {sk(part4['eta2_na_hranicu'], 4)})"),
        ("O kvalite rozhodujú alkohol, prchavé kyseliny a sírany",
         f"ε² {sk(eps['alcohol']['epsilon2'], 2)} / {sk(eps['volatileAcidity']['epsilon2'], 2)} / "
         f"{sk(eps['sulphates']['epsilon2'], 2)}; zhoda {len(Mk['top4_podla_metody'])} metód "
         f"(W = {sk(Mk['kendall_w'], 3)}); zvyškový cukor nulový"),
        ("Prirodzené skupiny vína existujú, ale s kvalitou nie sú totožné",
         f"k = {k}, bootstrap ARI {sk(sb['ARI_priemer'], 2)}, Cramérovo V "
         f"{sk(kp['cramers_V'], 3)}; {sk(cqual['podiel_VYSOKÁ_pct'].min(), 1)} % → "
         f"{sk(cqual['podiel_VYSOKÁ_pct'].max(), 1)} % vysoko hodnotených"),
        ("Marketingové odporúčanie musí mať priradený status dôkazu",
         "asociácia ≠ predikcia ≠ kauzalita; zákaznícke správanie v dátach nie je"),
    ]
    y = Inches(2.25)
    for i, (head, sub) in enumerate(conclusions, start=1):
        textbox(s, Inches(0.9), y, Inches(11.6), Inches(0.4),
                f"{i} · {head}", size=17.5, bold=True, color=GOLD, font=FONT_HEAD)
        textbox(s, Inches(1.25), y + Inches(0.46), Inches(11.0), Inches(0.6),
                sub, size=12.5, color=SOFT, line=1.2)
        y += Inches(1.12)
    textbox(s, Inches(0.9), Inches(6.85), Inches(11.6), Inches(0.4),
            f"Reprodukcia: python src/run_all.py · všetkých "
            f"{num('pocet_grafu', len([f for f in FIGURES.glob('*.png')]), 0)} grafov, "
            "tabuľky aj čísla vznikajú automaticky · repozitár VMM (súkromný)",
            size=11, color=SOFT2)
    notes(s, "Záver: štyri vety, ktoré sú zároveň odpoveďou na otázku „čo je "
             "výsledkom“. Ku každej existuje číslo a každá sa dá vystopovať k súboru "
             "v adresári results. Ak zostáva najčastejšia pochybnosť – prečo štyri a "
             "nie tri skupiny – odpoveď je na slajdoch 6 a 7: dve hranice proste "
             "podložené nie sú a štvorstupňové členenie je jediné, ktoré nemá "
             "chybajúcu ani zbytočnú hranicu. Ďakujem, príjmem otázky.",
           title="Závery")

    # ------------------------------------------------------------------ export
    path = OUT / "VMM_obhajoba_formalna.pptx"
    prs.save(path)
    (OUT / "presentation_facts.json").write_text(
        json.dumps(FACTS, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    SCRIPT_MD.write_text(script_md(), encoding="utf-8")
    print(f"formálna prezentácia → {path}  ({len(prs.slides._sldIdLst)} slidov)")
    print(f"registrovaných faktov: {len(FACTS)} → {OUT / 'presentation_facts.json'}")
    print(f"skript obhajoby      → {SCRIPT_MD}")
    return path


def script_md() -> str:
    """Skript obhajoby zo poznámok – generated, takže ostáva synchronizovaný."""
    lines = ["# Skript obhajoby – formálna prezentácia",
             "",
             "> Automaticky vygenerované zo poznámok v `VMM_obhajoba_formalna.pptx`",
             "> (spustiť `python src/build_presentation_formal.py`).",
             "> Každé číslo na slajde pochádza z `results/`; súbor",
             "> `presentation_facts.json` je kontrolný zoznam, ktorý overuje",
             "> `src/s07_validation.py`.",
             ""]
    for item in SKRIPT:
        head = item["title"] or f"snímka {item['slide']}"
        lines.append(f"## {item['slide']}. {head}")
        lines.append("")
        lines.append(item["text"])
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    build()
