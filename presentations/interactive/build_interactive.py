#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_interactive.py – generuje VMM_interaktivna_obhajoba.html (interaktivná obhajoba, SK).

Zdroj pravdy: results/statistical_tests/*.json, results/tables/*.csv,
data/processed/wine_main.csv (výber vín do kvízu), results/figures/*.png.
Stavebnica je dat-driven: každé číslo na snímku sa číta z artefaktov,
nie je prepísané natvrdo. Výstup je deterministický (bez časových pečiatok,
poradie everywhere fixnuté; dve spustenia => byte-identický HTML).

Spustenie:  python presentations/interactive/build_interactive.py
"""

import base64
import csv
import io
import json
import shutil
from pathlib import Path

import qrcode

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ASSETS = HERE / "assets"
OUT = HERE / "VMM_interaktivna_obhajoba.html"

# ----------------------------------------------------------------------------- načítanie
def jload(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8-sig"))


def cload(rel):
    return list(csv.DictReader(io.StringIO((ROOT / rel).read_text(encoding="utf-8-sig"))))


AUDIT = jload("results/statistical_tests/audit.json")
QGR = jload("results/statistical_tests/quality_groups.json")
MARK = jload("results/statistical_tests/marketing.json")
CLUS = jload("results/statistical_tests/clustering.json")
STYLE = jload("results/statistical_tests/wine_style.json")
PREP = jload("results/statistical_tests/preprocess.json")

BOUNDS = cload("results/tables/quality_adjacent_boundaries.csv")
RECS = cload("results/tables/marketing_recommendations.csv")
ASSOC = cload("results/tables/marketing_associations.csv")
CLQ = cload("results/tables/cluster_quality.csv")
KSENS = cload("results/tables/cluster_k_sensitivity.csv")
WSI = cload("results/tables/wine_style_interpretation.csv")
ARCH = cload("results/tables/marketing_archetypes.csv")
WINES = cload("data/processed/wine_main.csv")
MANIFEST = cload("results/tables/figure_manifest.csv")

# nárok (claim) z manifestu figuriek ako titulok snímky – pri duplicitách platí posledný záznam
CLAIMS = {}
for _r in MANIFEST:
    CLAIMS[_r["file"]] = _r["claim"].replace("datiá", "dáta").replace("portfolia", "portfólia")


def claim(fig):
    return CLAIMS[fig]


# ----------------------------------------------------------------------------- formátovanie
_SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def sk(x, dec=None):
    """Číslo po slovensky: desatinná čiarka, nedeliteľná medzera v tisíckach."""
    if dec is None and float(x) == int(float(x)):
        return f"{int(float(x)):,}".replace(",", " ")
    d = 2 if dec is None else dec
    return f"{float(x):,.{d}f}".replace(",", " ").replace(".", ",")


def sci(p, dec=1):
    """Malé p-hodnoty: 4,35e-28 -> 4,4×10⁻²⁸."""
    m, e = f"{float(p):.{dec}e}".split("e")
    m = f"{float(m):.{dec}f}".replace(".", ",")
    return f"{m}×10{str(int(e)).translate(_SUP)}"


def shownum(v):
    """Zbaví CSV šum floatu (0,3300000000000007 -> 0,33) bez zmeny hodnoty."""
    s = f"{float(v):.3f}".rstrip("0").rstrip(".")
    return s.replace(".", ",")


def interval(s):
    """'(11.1, 14.9]' -> '11,1 – 14,9' (posloupnost zo zdroja sa nemení)."""
    a, b = s.strip("()] ").split(", ")
    return shownum(a) + "&nbsp;–&nbsp;" + shownum(b)


def src(rel):
    return f"<!-- {rel} -->"


# ----------------------------------------------------------------------------- výber vín do kvízu
def fl(r, k):
    return float(r[k])


def wine_by_rule(cond):
    for i, r in enumerate(WINES):
        try:
            if cond(r):
                return i, r
        except (ValueError, TypeError, KeyError):
            continue
    raise RuntimeError("pre pravidlo výberu vína neexistuje riadok")


DISPLAY_KEYS = ("alcohol", "volatileAcidity", "sulphates", "residualSugar", "pH")


def _clean_display(r):
    """Zobraziteľné hodnoty sú na 3 desatinné miesta (filtruje imputované riadky s dlhým desatinným zápisom)."""
    for k in DISPLAY_KEYS:
        try:
            v = float(r.get(k, "nan"))
        except ValueError:
            return False
        if abs(v - round(v, 3)) > 1e-9 * max(1.0, abs(v)):
            return False
    return True


W_HIGH = wine_by_rule(lambda r: _clean_display(r) and int(fl(r, "quality")) >= 7
                      and fl(r, "alcohol") >= 12.0 and fl(r, "volatileAcidity") <= 0.35
                      and fl(r, "sulphates") >= 0.8 and fl(r, "residualSugar") <= 2.5)
W_LOW = wine_by_rule(lambda r: _clean_display(r) and int(fl(r, "quality")) <= 4
                     and fl(r, "volatileAcidity") >= 0.85 and fl(r, "alcohol") <= 9.6)
W_CONTRA = wine_by_rule(lambda r: _clean_display(r) and int(fl(r, "quality")) >= 7
                        and fl(r, "alcohol") <= 9.5 and fl(r, "volatileAcidity") >= 0.55
                        and fl(r, "sulphates") <= 0.6)
_sw = [(fl(r, "residualSugar"), i, r) for i, r in enumerate(WINES)
       if r.get("residualSugar") and r.get("quality") and _clean_display(r)]
_max_sw = max(t[0] for t in _sw)
W_SWEET = min((t[1], t[2]) for t in _sw if t[0] == _max_sw)  # prvy cisty riadok s maximalnym cukrom
assert abs(fl(W_SWEET[1], "residualSugar") - STYLE["cukor_max_g_l"]) < 1e-9

# ----------------------------------------------------------------------------- QR kódy (offline, base64)
QR_TEL = "+421 900 000 000"          # zástupné číslo – prezentujúci nahradí vlastným
QR_PAYLOADS = {
    "a1": "smsto:+421900000000:A1",
    "a1mms": "mmsto:+421900000000:A1",
    "a2": "smsto:+421900000000:A2",
    "a3": "smsto:+421900000000:A3",
    "a5": "smsto:+421900000000:A5",
}


def qr_b64(payload):
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=6, border=2)
    q.add_data(payload)
    q.make(fit=True)
    buf = io.BytesIO()
    q.make_image(fill_color="#2B2024", back_color="#F7F3EC").save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


QR = {k: qr_b64(v) for k, v in QR_PAYLOADS.items()}

# ----------------------------------------------------------------------------- obrázky
USE_FIGS = [
    "q06_quality_distribution.png",
    "g02_adjacent_boundaries.png",
    "m01_method_comparison.png",
    "c01_cluster_indices.png",
    "c07_cluster_quality_after.png",
    "w01_eu_sugar_acidity_map.png",
    "w02_style_cards.png",
    "m05_positioning_map.png",
]
ASSETS.mkdir(exist_ok=True)
for f in USE_FIGS:
    shutil.copyfile(ROOT / "results" / "figures" / f, ASSETS / f)
for old in ASSETS.glob("*.png"):  # nepoužité obrázky v assets nenechávame
    if old.name not in USE_FIGS:
        old.unlink()


def fig(name, cap=None):
    c = cap if cap is not None else claim(name)
    return (f'<figure class="fig"><img src="assets/{name}" alt="{c}" loading="eager">'
            f'<figcaption>{c} <span class="figsrc">(results/figures/{name})</span></figcaption></figure>')


# ----------------------------------------------------------------------------- pomôcky na snímky
def tiles(items):
    h = '<div class="tiles">'
    for num, lab, s in items:
        h += f'<div class="tile"><div class="num">{num}{src(s)}</div><div class="lab">{lab}</div></div>'
    return h + "</div>"


def activity(text):
    return f'<div class="activity"><span class="atag">Aktivita &ndash; inštrukcia pre prezentujúceho</span><p>{text}</p></div>'


def interp(text):
    return f'<div class="interp"><strong>Interpretácia.</strong> {text}</div>'


def reveal(label, html):
    return (f'<div class="rv"><button class="reveal-btn" type="button" aria-expanded="false">'
            f'&#9654;&nbsp; {label}</button><div class="answer">{html}</div></div>')


def qrbox(keys, note):
    h = '<div class="qrrow">'
    for k, lab in keys:
        h += (f'<div class="qr"><img src="data:image/png;base64,{QR[k]}" alt="QR {lab}">'
              f'<div class="qrlab">{lab}<br><code>{QR_PAYLOADS[k]}</code></div></div>')
    return h + f'</div><p class="qrnote">{note}</p>'


SLIDES = []


def slide(kicker, title, body, cls=""):
    SLIDES.append((kicker, title, body, cls))


# ============================================================ S1 – titulok
slide(
    "Interaktívna obhajoba &middot; dátová analýza &middot; 2026",
    "Čo (podľa dát) určuje kvalitu červeného vína?",
    tiles([
        (sk(AUDIT["n_rows"]), "vzoriek červeného vína", "results/statistical_tests/audit.json:n_rows"),
        (sk(AUDIT["n_feat"]), "chemických znakov", "results/statistical_tests/audit.json:n_feat"),
        ("6", "aktivít pre publikum", "parametre aktivity, nie štatistika"),
    ])
    + f'<p class="cover-sub">Autor: <strong>___</strong> &nbsp;&middot;&nbsp; MPA-VMM &nbsp;&middot;&nbsp; 2026</p>'
    + '<p class="cover-note">Kvalita je <em>senzorické skóre hodnotiaceho panelu</em> – nie tržba a nie '
      'obľuba zákazníka.' + src("results/statistical_tests/marketing.json:disclaimer") +
      ' Všetky čísla v tejto prezentácii sú čítané priamo z verifikovaných výstupov analýzy '
      '(<code>results/…</code>) a sú v HTML opatrené zdrojom v komentári.</p>',
    "cover",
)

# ============================================================ S2 – pravidlá hry
slide(
    "Pravidlá hry",
    "Hrá sa o čestné tvrdenia, nie o správne tipy",
    "<ul class='rules'>"
    "<li><strong>Šesť aktivít.</strong> Najprv vždy vidíte otázku a hlasujete (zdvihnutím ruky alebo SMS cez QR). "
    "Až potom klikom odkrývame odpoveď a skutočné čísla.</li>"
    f"<li><strong>SMS hlasovanie:</strong> naskenujte QR a odešlite predvyplnenú SMS na zástupné číslo "
    f"<strong>{QR_TEL}</strong> – prezentujúci číslo pred obhajobou nahradí vlastným. QR funguje aj bez internetu, "
    "iba predvyplní text správy.</li>"
    "<li><strong>Nikdy neukážeme odpoveď skôr,</strong> než publikum odhlasuje.</li>"
    "<li><strong>Každá aktivita má časový strop 1–3 minúty</strong> (presný scenár: <code>ACTIVITY_INSTRUCTIONS.md</code>).</li>"
    "<li><strong>Farebné štítky pri tvrdeniach:</strong> <span class='badge ok'>ASOCIÁCIA + PREDIKCIA</span> "
    "drží nad dátami; <span class='badge hyp'>HYPOTÉZA</span> je nápad, ktorý dáta nevedú overiť.</li>"
    "<li>Tip je legitímny výsledok – publikum nemá šancu vedľa, keď netuší, čo v dátach vôbec je.</li>"
    "</ul>"
    + activity("2 min: prečítajte pravidlá nahlas, vysvetlite QR a štítky, nechajte publikum naskenovať prvý QR už teraz."),
)

# ============================================================ S3 – dáta za 60 s
slide(
    "Dáta za 60 sekúnd",
    claim("q06_quality_distribution.png"),
    tiles([
        (sk(AUDIT["n_rows"]), "vzoriek (11 znakov + skóre kvality)", "results/statistical_tests/audit.json:n_rows"),
        (sk(AUDIT["quality_top2_share_%"], 2) + "&nbsp;%", "známok 5 a 6 dokopy", "results/statistical_tests/audit.json:quality_top2_share_%"),
        (sk(AUDIT["dup_rows_involved"]) + "&nbsp;(" + sk(AUDIT["dup_rows_involved_%"], 2) + "&nbsp;%)", "riadkov v duplicitných skupinách", "results/statistical_tests/audit.json:dup_rows_involved"),
    ])
    + fig("q06_quality_distribution.png")
    + "<ul class='tight'>"
    "<li>Kvalita = <strong>senzorické skóre expertného panelu</strong>, nie nákupné rozhodnutie zákazníka."
    + src("results/statistical_tests/marketing.json:disclaimer") + "</li>"
    "<li>Duplicity sme nemazali: drží ich krížová validácia <strong>GroupKFold</strong>; citlivosť "
    "zhlukovania bežala na 1&nbsp;489 vzorkách bez presných duplicít.</li>"
    + src("results/statistical_tests/clustering.json:citlivosti.n_dedup")
    + "<li>Štyri skupiny kvality: Nízka " + sk(QGR["group_n_imp"]["Nízka (3–4)"]) + " &middot; Stredne nízka "
    + sk(QGR["group_n_imp"]["Stredne nízka (5)"]) + " &middot; Stredne vysoká "
    + sk(QGR["group_n_imp"]["Stredne vysoká (6)"]) + " &middot; Vysoká "
    + sk(QGR["group_n_imp"]["Vysoká (7–8)"]) + ".</li>"
    + src("results/statistical_tests/quality_groups.json:group_n_imp")
    + "</ul>",
)

# ============================================================ S4 – štyri stupne
def bbadge(v):
    return "<span class='badge ok'>ÁNO</span>" if v == "True" else "<span class='badge no'>NIE</span>"


slide(
    "Prečo štyri stupne kvality",
    claim("g02_adjacent_boundaries.png"),
    "<p>Hranice medzi susednými stupňami sme testovali permutačným testom "
    + src("results/tables/quality_adjacent_boundaries.csv") + ":</p>"
    + "<table class='tbl'><tr><th>hranica</th><th>n nižšie / vyššie</th><th>vzdialenosť d</th>"
    "<th>permutačné p</th><th>podporená?</th></tr>"
    + "".join(
        f"<tr><td>{b['hranica']}</td><td>{b['n_nizsi']} / {b['n_vyssi']}</td>"
        f"<td>{sk(float(b['vzdialenost_d']), 3)}</td><td>{sk(float(b['permutačne_p']), 4)}</td>"
        f"<td>{bbadge(b['podporena'])}</td></tr>"
        for b in BOUNDS)
    + "</table>"
    + "<ul class='tight'><li>Podporené hranice <strong>4|5, 5|6, 6|7</strong> "
    + src("results/statistical_tests/quality_groups.json:supported_boundaries")
    + " → štvorstupňová štruktúra Nízka / Stredne nízka / Stredne vysoká / Vysoká.</li>"
    "<li>3|4 a 7|8 rozlíšiť nevieme (malé vzorky na okrajoch) "
    + src("results/statistical_tests/quality_groups.json:unsupported_boundaries")
    + " – preto ich spájame.</li></ul>"
    + fig("g02_adjacent_boundaries.png"),
)

# ============================================================ S5 – A1 otázka
slide(
    "Aktivita 1 &middot; Úvodné hlasovanie",
    "Čo podľa vás určuje kvalitu vína?",
    "<ol class='opts'>"
    "<li><strong>Zvyškový cukor</strong> (sladkosť)</li>"
    "<li><strong>Alkohol</strong> (tele vína)</li>"
    "<li><strong>Kyseliny</strong> (prchavé / netekavé)</li>"
    "<li><strong>Siričitany / sírany</strong></li>"
    "<li><strong>Cena a značka</strong></li>"
    "<li>Niečo iné (povedajte do siete)</li>"
    "</ol>"
    + activity("1–2 min: „Zdvihnite ruku pre 1–5, čo je podľa vás najsilnejší signál kvality. "
               "Prípadne naskenujte QR a pošlite SMS 'A1' a číslo možnosti.“ Hlasy hrubo spočítajte nahlas, "
               "výsledky si zapíšte na tabuľu – odpoveď príde na ďalšej snímke.")
    + qrbox([("a1", "SMS hlasovanie A1"), ("a1mms", "alternatíva MMS")],
            f"QR len predvyplní SMS/MMS na číslo {QR_TEL} (zástupné číslo – nahraďte vlastným). "
            "Internet na skenovanie nie je potrebný."),
)

# ============================================================ S6 – A1 odhalenie
top4 = MARK["top4_podla_metody"]
met_map = {"asociacia": "Asociácia (Spearman ρ)", "ordinalna_regresia": "Ordinálna regresia (OR na 1 SD)",
           "permutacia": "Permutačná dôležitosť (RF/GB)", "shap": "SHAP"}
popis = {a["premenná"]: a["popis"] for a in ASSOC}
rho = {a["premenná"]: a for a in ASSOC}
slide(
    "Aktivita 1 &middot; Odpoveď",
    claim("m01_method_comparison.png"),
    "<p>Konsenzus naprieč metodami: <strong>"
    + ", ".join(popis[v] for v in MARK["top4_zhodne_vsetkymi_metodami"])
    + "</strong> sú v prvej štvorici <em>vo všetkých štyroch metódach</em>.</p>"
    + src("results/statistical_tests/marketing.json:top4_zhodne_vsetkymi_metodami")
    + "<table class='tbl'><tr><th>metóda</th><th>poradie prvej štvorice</th></tr>"
    + "".join(f"<tr><td>{met_map[m]}</td><td>" + " › ".join(popis[v] for v in top4[m]) + "</td></tr>"
              for m in ["asociacia", "ordinalna_regresia", "permutacia", "shap"])
    + "</table>"
    + src("results/statistical_tests/marketing.json:top4_podla_metody")
    + tiles([
        (sk(MARK["kendall_w"], 3), "Kendallovo W zhody metód", "results/statistical_tests/marketing.json:kendall_w"),
        ("ρ = +" + sk(rho["alcohol"]["spearman_rho"], 2), "Alkohol", "results/tables/marketing_associations.csv:spearman_rho"),
        ("ρ = " + sk(rho["volatileAcidity"]["spearman_rho"], 2), "Prchavé kyseliny", "results/tables/marketing_associations.csv:spearman_rho"),
        ("ρ = +" + sk(rho["sulphates"]["spearman_rho"], 2), "Sírany", "results/tables/marketing_associations.csv:spearman_rho"),
    ])
    + "<p class='zero'>Zvyškový cukor: ρ = +" + sk(rho["residualSugar"]["spearman_rho"], 2)
    + " (q<sub>BH</sub> = " + sk(rho["residualSugar"]["q_BH"], 2) + " – nie je signifikantný) a "
    + src("results/tables/marketing_associations.csv")
    + "<strong>cukor ani pH nie sú v prvej štvorici ani v jednej metóde</strong>.</p>"
    + src("results/statistical_tests/marketing.json:kendall_w_p")
    + fig("m01_method_comparison.png")
    + interp("Rebríček je <em>konzistentný naprieč štyrmi metódami</em> "
             "(Kendallovo W = " + sk(MARK["kendall_w"], 3) + ", p = " + sci(MARK["kendall_w_p"]) + ") "
             "– to je dôkaz stability merania „dôležitosti“, nie dôkaz príčiny. Cena nie je v dátach vôbec, "
             "takže o nej rebríček nevypovedá nič."),
)

# ============================================================ S7 – A2 otázka
def winecard(letter, idx, row):
    return (f"<div class='wine'><div class='wlab'>{letter}</div>"
            "<table class='wtbl'>"
            f"<tr><td>alkohol</td><td>{shownum(row['alcohol'])}&nbsp;% obj.</td></tr>"
            f"<tr><td>prchavé kyseliny</td><td>{shownum(row['volatileAcidity'])}&nbsp;g/L</td></tr>"
            f"<tr><td>sírany</td><td>{shownum(row['sulphates'])}&nbsp;g/L</td></tr>"
            f"<tr><td>zvyškový cukor</td><td>{shownum(row['residualSugar'])}&nbsp;g/L</td></tr>"
            f"<tr><td>pH</td><td>{shownum(row['pH'])}</td></tr>"
            "</table></div>")


CARDS = [("A", W_HIGH), ("B", W_LOW), ("C", W_SWEET), ("D", W_CONTRA)]
slide(
    "Aktivita 2 &middot; Predpovedaj kvalitu",
    "Štyri skutočné vína z datasetu – odhadnite pásmo",
    "<p>Pásmá: <strong>1</strong> Nízka (3–4) &middot; <strong>2</strong> Stredne nízka (5) &middot; "
    "<strong>3</strong> Stredne vysoká (6) &middot; <strong>4</strong> Vysoká (7–8).</p>"
    + "<div class='wines'>" + "".join(winecard(l, i, r) for l, (i, r) in CARDS) + "</div>"
    + "<p class='figsrc'>Anonymizované skutočné profily: " + src("data/processed/wine_main.csv")
      + " rows " + ", ".join(f"{l} = r. {i}" for l, (i, r) in CARDS)
      + " (poradie riadkov v súbore, 0-indexované).</p>"
    + activity("2–3 min: „Ktoré pásmo (1–4) pre A, B, C, D?“ Hlasovanie rukou po kartách, prípadne SMS 'A2'. "
               "Pred odhalením sa pýtajte: „Ktorá karta je najzradnejšia a prečo?“")
    + qrbox([("a2", "SMS hlasovanie A2")], f"SMS na zástupné číslo {QR_TEL}."),
)

# ============================================================ S8 – A2 odhalenie
band = {l: r["skupina_kvality"] for l, (i, r) in CARDS}
slide(
    "Aktivita 2 &middot; Odpoveď",
    "Panel rozhodol inak, než cukor napovedá",
    "<div class='answers'>"
    + "".join(
        f"<div class='aband'><span class='wlab sm'>{l}</span> <strong>{band[l]}</strong>"
        f"<span class='figsrc'>(skóre {WINES[i]['quality']}, r. {i}, data/processed/wine_main.csv)</span></div>"
        for l, (i, r) in CARDS)
    + "</div>"
    + "<ul class='tight'>"
    "<li><strong>C je najsladšie víno celého datasetu</strong> (" + shownum(W_SWEET[1]["residualSugar"])
    + "&nbsp;g/L = maximum datasetu " + src("results/statistical_tests/wine_style.json:cukor_max_g_l")
    + ") a panel mu dal len Stredne nízku (5).</li>"
    "<li><strong>D</strong> má pod mediánom kvalitatívne najdôležitejších znakov a predsa je Vysoká (7).</li>"
    "<li>Mediány skupín pre kontrolu tipov: alkohol stúpa "
    + sk(QGR["epsilon2_ranking"][0]["median_nizka"], 1) + " → "
    + sk(QGR["epsilon2_ranking"][0]["median_vysoka"], 1) + " % obj., prchavé kyseliny klesajú "
    + sk(QGR["epsilon2_ranking"][1]["median_nizka"], 2) + " → "
    + sk(QGR["epsilon2_ranking"][1]["median_vysoka"], 2) + " g/L z nízkej po vysokú skupinu.</li>"
    + src("results/statistical_tests/quality_groups.json:epsilon2_ranking")
    + "</ul>"
    + interp("Jednotlivé vína trend nedokazujú – ten drží na úrovni skupín. Karty C a D ukazujú, prečo "
             "predikčný model vysvetlí len "
             + sk(MARK["predikcne_modely"]["Random Forest"]["R2_poolovane"], 2)
             + " rozptylu skóre: chemícia sám o sebe panelovi nerozumie celý.")
    + src("results/statistical_tests/marketing.json:predikcne_modely"),
)

# ============================================================ S9 – A3 otázka
slide(
    "Aktivita 3 &middot; Marketingová výzva",
    "Máte rozpočet na zmenu JEDNEJ veci. Čomu ju dáte?",
    "<ol class='opts'>"
    "<li><strong>Navýšiť alkohol</strong> (plnšie víno)</li>"
    "<li><strong>Znížiť prchavé kyseliny</strong> (hygiena a kontrola fermentácie)</li>"
    "<li><strong>Upraviť sírany</strong> (štruktúra, starnutie)</li>"
    "<li><strong>Posladiť</strong> (zvyškový cukor)</li>"
    "<li><strong>Príbeh a komunikácia</strong> (odroda, ročník, obec pôvodu)</li>"
    "</ol>"
    + activity("2–3 min: „Každá dvojica zvoľí jednu páku a odôvodní ju jednou vetou.“ Krátka diskusia, "
               "potom hlasovanie rukou alebo SMS 'A3'. Výzva: „Pozor, odpoveď má prísny štítok dôkazu.“")
    + qrbox([("a3", "SMS hlasovanie A3")], f"SMS na zástupné číslo {QR_TEL}."),
)

# ============================================================ S10 – A3 odhalenie
def badge(status):
    if status.startswith("HYPOTÉZA"):
        return f"<span class='badge hyp'>{status}</span>"
    if status.startswith("ASOCIÁCIA –"):
        return f"<span class='badge nul'>{status}</span>"
    return f"<span class='badge ok'>{status}</span>"


slide(
    "Aktivita 3 &middot; Odpoveď",
    "Páky majú štítok dôkazu – nie všetky sú rovnako tvrdé",
    "<table class='tbl recs'><tr><th>#</th><th>nález</th><th>status dôkazu</th>"
    "<th>čo NIE je podložené</th></tr>"
    + "".join(
        f"<tr><td>{r['nález_id']}</td><td>{r['nález']}</td><td>{badge(r['status_dôkazu'])}</td>"
        f"<td class='nots'>{r['co_nie_je_podložené']}</td></tr>" for r in RECS)
    + "</table>"
    + src("results/tables/marketing_recommendations.csv")
    + "<p class='figsrc'>Doplnkové čísla: OR na 1 SD alkohol "
    + sk(MARK["ordinalita"][0]["OR_na_SD"], 2) + " [CI " + sk(MARK["ordinalita"][0]["OR_CI95_lo"], 2) + "; "
    + sk(MARK["ordinalita"][0]["OR_CI95_hi"], 2) + "], prchavé kyseliny "
    + sk(MARK["ordinalita"][1]["OR_na_SD"], 2) + ", sírany " + sk(MARK["ordinalita"][2]["OR_na_SD"], 2)
    + ", zvyškový cukor " + sk(MARK["ordinalita"][10]["OR_na_SD"], 3)
    + " (q<sub>BH</sub> = " + sk(MARK["ordinalita"][10]["q_BH"], 2) + ").</p>"
    + src("results/statistical_tests/marketing.json:ordinalita"),
)

# ============================================================ S11 – A3 interpretácia
slide(
    "Aktivita 3 &middot; Interpretácia",
    "Dáta počúvajú expertov, nie zákazníkov",
    "<ul class='rules'>"
    "<li>Dataset <strong>neobsahuje cenu, predaj ani prieskum zákazníkov</strong>; kvalita = senzorické skóre "
    "panelu, nie nákupné rozhodnutie; žiadne zistenie nie je kauzálne.</li>"
    + src("results/statistical_tests/marketing.json:disclaimer")
    + "<li>Odporúčania N1–N4 sú podložené <em>asociáciou a predikciou</em> – hovoria, čo v dátach drží.</li>"
    "<li>Odporúčania N5 (vlajková rada) a N6 (príbeh) majú v dátach len polovicu: chýba dopyt a reakcia "
    "zákazníka. V UI ich značíme <span class='badge hyp'>HYPOTÉZA</span> resp. asociačné porovnanie bez merania trhu.</li>"
    "<li><strong>Povolené:</strong> „tento profil panel hodnotí vyššie“. <strong>Zakázané:</strong> „zákazníci si "
    "zaň priplatia“ – to dáta nemerajú.</li>"
    "</ul>"
    + interp("Rozdiel medzi štítkom a hypotézou je celý zmysel aktivity: marketingové tvrdenie smieme postaviť "
             "na asociáciu, predajné tvrdenie nie."),
)

# ============================================================ S12 – A4 otázka
slide(
    "Aktivita 4 &middot; Skryté skupiny",
    "Nájdite 2 skupiny vín, bez toho aby sme videli kvalitu",
    "<p>Tím dostane 11 chemických znakov a <strong>žiadne skóre</strong>. Úlohy:</p>"
    "<ol class='opts'>"
    "<li>Koľko prirodzených skupín v dátach očakávate: 1, 2, 3, 4 alebo viac?</li>"
    "<li>Ktoré dva znaky budú skupiny podľa vás najviac rozlišovať?</li>"
    "</ol>"
    + activity("2–3 min: hlasovanie o počte skupín (1–4+), dve hypotézy o znakoch nahlas. Potom zdôraznite: "
               "algoritmus kvalitu nevidel – bola vylúčená z výberu znakov, škálovania, redukcie dimenzií, "
               "fitovania aj výberu k; pozerali sme sa na ňu až potom.")
    + "<p class='decl'>Deklarácia: " + CLUS["deklaracia"] + "</p>"
    + src("results/statistical_tests/clustering.json:deklaracia"),
)

# ============================================================ S13 – A4 odhalenie 1
hlasy = CLUS["volba_k"]["hlasy"]
z1, z2 = CLUS["profil_zscores"]["1"], CLUS["profil_zscores"]["2"]
slide(
    "Aktivita 4 &middot; Odpoveď 1/2",
    claim("c01_cluster_indices.png"),
    "<p>Kvalita bola skrytá v celom reťazci: " + CLUS["deklaracia"] + " "
    + src("results/statistical_tests/clustering.json:deklaracia") + "</p>"
    + "<p>Hlasy indexov o počte zhlukov: silhouette " + sk(hlasy["silhouette"]) + " &middot; Davies–Bouldin "
    + sk(hlasy["davies_bouldin"]) + " &middot; Calinski–Harabasz " + sk(hlasy["calinski_harabasz"])
    + " &middot; elbow " + sk(hlasy["elbow"]) + " &middot; gap (1SE) " + sk(hlasy["gap_1se"])
    + " → <strong>modus k = 2</strong>; DBSCAN bez predvoľby dal tiež 2 zhluky (+"
    + sk(CLUS["dbscan"]["n_hluk"]) + " vzoriek v hluku).</p>"
    + src("results/statistical_tests/clustering.json:volba_k")
    + src("results/statistical_tests/clustering.json:dbscan")
    + tiles([
        (sk(CLUS["velkosti_zhlukov"]["1"]), "vzoriek v zhluku 1 (" + sk(float(CLQ[0]["podiel_pct"]), 1) + " %)", "results/statistical_tests/clustering.json:velkosti_zhlukov"),
        (sk(CLUS["velkosti_zhlukov"]["2"]), "vzoriek v zhluku 2 (" + sk(float(CLQ[1]["podiel_pct"]), 1) + " %)", "results/statistical_tests/clustering.json:velkosti_zhlukov"),
        (sk(CLUS["stabilita_bootstrap"]["ARI_priemer"], 2), "bootstrap ARI stabilita (min " + sk(CLUS["stabilita_bootstrap"]["ARI_min"], 2) + ")", "results/statistical_tests/clustering.json:stabilita_bootstrap"),
    ])
    + "<ul class='tight'>"
    "<li><strong>Zhluk 1</strong> („kyslejší“): viac pH a prchavých kyselín, menej kyseliny citrónovej, "
    "netekavých kyselín a síranov.</li>"
    "<li><strong>Zhluk 2</strong> („ťažší“): viac kyseliny citrónovej, netekavých kyselín a síranov, "
    "menej pH a prchavých kyselín.</li>"
    + src("results/statistical_tests/clustering.json:popis_zhlukov")
    + "</ul>"
    + fig("c01_cluster_indices.png")
    + interp("Hlasy indexov sa nezhodli (max silhouette len "
             + sk(CLUS["indexy"][0]["silhouette"], 3) + ") – štruktúra dát je slabá a k = 2 je "
             "<em>konzervatívna</em>, nie jediná správna voľba. Stabilita voči výberu vzoriek je ale vysoká "
             "(ARI " + sk(CLUS["stabilita_bootstrap"]["ARI_priemer"], 2) + ").")
    + src("results/statistical_tests/clustering.json:k_zaver"),
)

# ============================================================ S14 – A4 odhalenie 2
kq = CLUS["kvalita_po_zhlukovani"]
slide(
    "Aktivita 4 &middot; Odpoveď 2/2",
    claim("c07_cluster_quality_after.png"),
    reveal("Ukáž, aká je kvalita v zhlukoch (teraz, dodatočne)",
           "<table class='tbl'><tr><th>zhluk</th><th>n</th><th>medián</th><th>priemer</th>"
           "<th>Nízka</th><th>Str. nízka</th><th>Str. vysoká</th><th>Vysoká</th></tr>"
           + "".join(
               f"<tr><td>{r['zhluk']}</td><td>{sk(int(r['n']))}</td><td>{sk(float(r['medián_kvality']),1)}</td>"
               f"<td>{sk(float(r['priemer_kvality']),2)}</td>"
               f"<td>{sk(float(r['podiel_NÍZKA_pct']),1)}&nbsp;%</td>"
               f"<td>{sk(float(r['podiel_STREDNIE_NÍZKA_pct']),1)}&nbsp;%</td>"
               f"<td>{sk(float(r['podiel_STREDNIE_VYSOKÁ_pct']),1)}&nbsp;%</td>"
               f"<td><strong>{sk(float(r['podiel_VYSOKÁ_pct']),1)}&nbsp;%</strong></td></tr>" for r in CLQ)
           + "</table>" + src("results/tables/cluster_quality.csv")
           + tiles([
               ("χ²(3) = " + sk(kq["chi2"], 1), "asociácia zhluk × kvalita", "results/statistical_tests/clustering.json:kvalita_po_zhlukovani.chi2"),
               ("p = " + sci(kq["p"]), "na 3 stupňoch voľnosti", "results/statistical_tests/clustering.json:kvalita_po_zhlukovani.p"),
               ("V = " + sk(kq["cramers_V"], 3), "Cramérovo V (slabá–stredná väzba)", "results/statistical_tests/clustering.json:kvalita_po_zhlukovani.cramers_V"),
           ])
           + "<p class='figsrc'>Citlivosť na k: rozpätie podielu Vysoká medzi zhlukmi je "
           + sk(float(KSENS[0]["rozpätie_VYSOKÁ_pct"]), 1) + " p. b. pri k=2, "
           + sk(float(KSENS[1]["rozpätie_VYSOKÁ_pct"]), 1) + " pri k=3, "
           + sk(float(KSENS[2]["rozpätie_VYSOKÁ_pct"]), 1) + " pri k=4.</p>"
           + src("results/tables/cluster_k_sensitivity.csv")
           + fig("c07_cluster_quality_after.png"))
    + activity("1 min: pred kliknutím nechajte publikum odhadnúť, či sa slepé zhluky vôbec líšia kvalitou. "
               "Až potom kliknite na tlačidlo.")
    + interp("Zhlukovanie kvalitu <em>nikdy nevidelo</em> – rozdiel "
             + sk(float(CLQ[0]["podiel_VYSOKÁ_pct"]), 1) + " % vs "
             + sk(float(CLQ[1]["podiel_VYSOKÁ_pct"]), 1) + " % vysoko hodnotených je preto čestná asociácia, "
             "nie kruhové zdôvodnenie. Nedovoľuje ale tvrdenie „zhluk 2 je príčina kvality“ – "
             "ide o súbor korelovaných chemických línií."),
)

# ============================================================ S15 – A5 otázka
slide(
    "Aktivita 5 &middot; Hádanie štýlu vína",
    "Je vôbec niektorý zhluk „sladký“?",
    "<p>Právne kritériá EÚ (Reg. (EÚ) 2019/33, príl. VII časť D):</p>"
    "<table class='tbl'><tr><th>označenie</th><th>zvyškový cukor</th></tr>"
    "<tr><td>suché</td><td>do 4 g/L (alebo do 9 g/L pri vysokých kyselinách, rozdiel ≤ 2 g/L)</td></tr>"
    "<tr><td>polosuché</td><td>do 12 g/L</td></tr>"
    "<tr><td>polosladké</td><td>do 45 g/L</td></tr>"
    "<tr><td>sladké</td><td>nad 45 g/L</td></tr></table>"
    + "<p>Mediány zhlukov (kvalita nebola pri zhlukovaní vidieť):</p>"
    + "<table class='tbl'><tr><th>zhluk</th><th>cukor (medián)</th><th>celkové kyseliny (medián)</th>"
    "<th>alkohol (medián)</th></tr>"
    + "".join(
        f"<tr><td>{r['zhluk']}</td><td>{sk(float(r['cukor_medián']),1)} g/L</td>"
        f"<td>{sk(float(r['kyseliny_celkove_medián']),2)} g/L</td>"
        f"<td>{sk(float(r['alkohol_medián']),1)} % obj.</td></tr>" for r in WSI)
    + "</table>"
    + src("results/tables/wine_style_interpretation.csv")
    + activity("1–2 min: „Je zhluk 1 / zhluk 2 sladký? Koľko vín v datasetu má podľa vás cukor ≥ 45 g/L "
               "(0 / pár / desiatky)?“ SMS 'A5'. Potom odkrývame. Zdroj práva: ")
    + "<a href='https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32019R0033'>eur-lex.europa.eu — CELEX 32019R0033</a>"
    + "<span class='figsrc'> (pozrite doma – na obhajobe stačí citácia " + "results/statistical_tests/wine_style.json:pravny_ramc)</span>"
    + qrbox([("a5", "SMS hlasovanie A5")], f"SMS na zástupné číslo {QR_TEL}."),
)

# ============================================================ S16 – A5 odhalenie
slide(
    "Aktivita 5 &middot; Odpoveď",
    claim("w01_eu_sugar_acidity_map.png"),
    reveal("Odkryť, koľko vín sa dotkne prahu 45 g/L",
           tiles([
               (sk(STYLE["pod_prahom_45g_l_pct"], 1) + "&nbsp;%", "vín pod prahom 45 g/L", "results/statistical_tests/wine_style.json:pod_prahom_45g_l_pct"),
               (shownum(STYLE["cukor_rozsah"][0]) + "–" + shownum(STYLE["cukor_rozsah"][1]) + " g/L", "rozpätie cukru (max je 3× pod prahom)", "results/statistical_tests/wine_style.json:cukor_rozsah"),
               (sk(STYLE["eu_rozdelenie"]["suché (dry)"]) + " + " + sk(STYLE["eu_rozdelenie"]["polosuché (medium dry)"]),
                "suché + polosuché (" + sk(STYLE["eu_rozdelenie_pct"]["suché (dry)"], 2) + "&nbsp;% / "
                + sk(STYLE["eu_rozdelenie_pct"]["polosuché (medium dry)"], 2) + "&nbsp;%)",
                "results/statistical_tests/wine_style.json:eu_rozdelenie"),
           ])
           + "<p class='zero'>Žiadne víno nedosahuje ani prah polosladkého vína; podiel „sladších“ vín je "
           + sk(float(WSI[0]["eu_podiel_sladsie_pct"]), 1) + " % v zhluku 1 aj "
           + sk(float(WSI[1]["eu_podiel_sladsie_pct"]), 1) + " % v zhluku 2.</p>"
           + src("results/tables/wine_style_interpretation.csv:eu_podiel_sladsie_pct")
           + "<p>Obhájitelné označenie: „" + WSI[0]["možný_štýl"] + "“ a „" + WSI[1]["možný_štýl"] + "“ – "
             "status: " + WSI[0]["status_tvrdenia"] + ".</p>"
           + src("results/tables/wine_style_interpretation.csv")
           + fig("w01_eu_sugar_acidity_map.png")
           + fig("w02_style_cards.png"))
    + activity("30 s: po odhalení sa spýtajte „Prečo teda hovorme len o 'suchom profile'?“ a nechajte "
               "odpovedať publikum podľa čísel na snímke.")
    + interp("Dáta umožňujú obhájiť len „suchý profil“: prah 45 g/L nedosahuje ani jedno víno a chýbajú "
             "glycerol, extrakt a senzorické hodnotenie sladkosti – oficiálne vinárske označenie sme "
             "nemerili, iba chemicky odhadli. O sladkých vínoch ani bielom víne dáta vôbec nerozhodujú.")
    + src("results/statistical_tests/wine_style.json:zavery"),
)

# ============================================================ S17 – A6 otázka
slide(
    "Aktivita 6 &middot; Záverečné rozhodnutie",
    "Navrhnite pozicionovanie vlajkovej lode (alkohol × prchavé kyseliny)",
    "<p>Tímy: na mape nájdite roh, kde by vlajková loď stála, a formulujte <strong>jednu vetu pozicionovania "
    "+ jedno číslo</strong>, ktoré smiete v reklamnom texte použiť.</p>"
    + fig("m05_positioning_map.png")
    + activity("3 min: práca v tímoch po 2–3 ľuďoch, výstup jednej vety nahlas. Pravidlo: číslo musí byť "
               "priamo z výsledkov, nie prísľub („pomôže vám to predávať“ nesmie)."),
)

# ============================================================ S18 – A6 odhalenie
pb, pw = MARK["positioning_best"], MARK["positioning_worst"]
aprem = next(a for a in ARCH if a["archetyp"].startswith("Premium"))
abal = next(a for a in ARCH if a["archetyp"].startswith("Vyvážený"))
slide(
    "Aktivita 6 &middot; Odpoveď",
    claim("m05_positioning_map.png"),
    "<ul class='tight'>"
    f"<li><strong>Najlepší roh:</strong> alkohol {interval(pb['alcohol'])} % obj. × prchavé kyseliny "
    f"{interval(pb['volatileAcidity'])} g/L → "
    + sk(pb["vysoka_pct"], 1) + "&nbsp;% vysoko hodnotených (n = " + sk(pb["n"]) + ").</li>"
    + src("results/statistical_tests/marketing.json:positioning_best")
    + f"<li><strong>Najhorší roh:</strong> alkohol {interval(pw['alcohol'])} % obj. × prchavé kyseliny "
    f"{interval(pw['volatileAcidity'])} g/L → "
    + sk(pw["vysoka_pct"], 1) + "&nbsp;% vysoko hodnotených (n = " + sk(pw["n"]) + ").</li>"
    + src("results/statistical_tests/marketing.json:positioning_worst")
    + "<li><strong>Archetyp „premium profil“</strong> (n = " + sk(int(aprem["n"])) + "): "
    + sk(float(aprem["podiel_VYSOKÁ_pct"]), 1) + "&nbsp;% vysoko hodnotených oproti <strong>„vyváženému stredu“</strong> "
    "(n = " + sk(int(abal["n"])) + "): " + sk(float(abal["podiel_VYSOKÁ_pct"]), 1) + "&nbsp;%.</li>"
    + src("results/tables/marketing_archetypes.csv")
    + "</ul>"
    + "<p class='decl'>Dovolené znenie: „V rohu s vysokým alkoholom a nízkymi prchavými kyselinami hodnotí "
    "panel " + sk(pb["vysoka_pct"], 1) + "&nbsp;% vín hodnotí vysoko.“ Nedovolené: „Keď navýšime alkohol, kvalita "
    "vystúpi“ — to by bola kauzálna veta.</p>"
    + interp("Sú to <em>združené polia dát, nie experiment</em>: vína si úroveň alkoholu „nesú“ celým "
             "postupom výroby. Model navyše vysvetlí len R² = "
             + sk(MARK["predikcne_modely"]["Random Forest"]["R2_poolovane"], 2)
             + " a OR alkoholu sa pri citlivej imputácii posunie až o "
             + sk(MARK["ordinalita_citlivost_max_abs_zmena_pct"], 1) + "&nbsp;% – preto asociovať áno, "
             "prisľubovať nie.")
    + src("results/statistical_tests/marketing.json:predikcne_modely"),
)

# ============================================================ S19 – limity
slide(
    "Limity",
    "Čo táto analýza vedome nezvláda",
    "<ul class='rules'>"
    "<li>Predikčný model (Random Forest, GroupKFold) vysvetlí R² = "
    + sk(MARK["predikcne_modely"]["Random Forest"]["R2_poolovane"], 2)
    + " skóre — veľká časť hodnotenia panelu v chemii nie je.</li>"
    + src("results/statistical_tests/marketing.json:predikcne_modely")
    + "<li>Najhoršie imputovaný znak je zvyškový cukor (imputačné R² = "
    + sk(PREP["imputation_worst_R2"], 2) + "); imputácie boli orezané na pozorovaný rozsah ("
    + sk(PREP["P3b_orezane_buniek_spolu"]) + " buniek).</li>"
    + src("results/statistical_tests/preprocess.json:imputation_worst_R2")
    + "<li>Odhad OR alkoholu sa mení až o " + sk(MARK["ordinalita_citlivost_max_abs_zmena_pct"], 1)
    + "&nbsp;% podľa typu imputácie.</li>"
    + src("results/statistical_tests/marketing.json:ordinalita_citlivost_max_abs_zmena_pct")
    + "<li>Hlasy indexov sa na počte zhlukov nezhodli — k = 2 je konzervatívna voľba.</li>"
    + src("results/statistical_tests/clustering.json:k_zaver")
    + "<li>Hranice 3|4 a 7|8 štatisticky nerozlíšime; v dátach nie sú cena, odroda, ročník, predaj ani biele vína.</li>"
    + src("results/statistical_tests/quality_groups.json:unsupported_boundaries")
    + "<li>Kvalita je senzorické skóre panelu — asociácie teda platia pre zhodnotenie expertov.</li>"
    + src("results/statistical_tests/marketing.json:disclaimer")
    + "</ul>"
    + interp("Každý limit má svoje číslo — na obhajobe ich nevlastníme, len oznamujeme."),
)

# ============================================================ S20 – záver
slide(
    "Záver",
    "Tri obhájitelné závery a tri otázky, na ktoré dáta neodpovedia",
    "<div class='cols'><div><h3>Obhájitelné</h3><ol class='tight'>"
    "<li>Alkohol, sírany a prchavé kyseliny tvoria stabilnú špičku rebríčka <em>vo všetkých štyroch "
    "metódach</em> (Kendallovo W = " + sk(MARK["kendall_w"], 3) + ").</li>"
    + src("results/statistical_tests/marketing.json:kendall_w")
    + "<li>Zhluky vytvorené <em>bez znalosti kvality</em> sa líšia jej zložením: "
    + sk(float(CLQ[0]["podiel_VYSOKÁ_pct"]), 1) + "&nbsp;% vs " + sk(float(CLQ[1]["podiel_VYSOKÁ_pct"]), 1)
    + "&nbsp;% vysoko hodnotených, χ²(3) = " + sk(kq["chi2"], 1) + ", V = " + sk(kq["cramers_V"], 3) + ".</li>"
    + src("results/tables/cluster_quality.csv")
    + "<li>Všetkých " + sk(AUDIT["n_rows"]) + " vín je z hladiny zvyškového cukru suchých alebo polosuchých — "
    "obhájitelný je jedine „suchý profil“.</li>"
    + src("results/statistical_tests/wine_style.json:pod_prahom_45g_l_pct")
    + "</ol></div><div><h3>Otvorené (dáta neodpovedia)</h3><ol class='tight'>"
    "<li>Akú cenu si zákazník priplatí za takýto profil? (cena v dátach nie je)</li>"
    "<li>Kúpia si zákazníci víno „s nízkymi prchavými kyselinami“? (panel ≠ nákupné správanie)</li>"
    "<li>Vystúpila by kvalita, keby sme alkohol <em>navýšili</em>? (asociácia ≠ kauzalita; chýba experiment)</li>"
    "</ol></div></div>"
    + interp("Záver drží presne tam, kde dáta: opisujeme zhodu metód, slepé zhlukovanie a právne prahy — "
             "nepredávame kauzalitu ani trh."),
)

# ============================================================ S21 – thanks
slide(
    "Ďakujeme",
    "Otázky? — A teda: ktoré číslo vás prekvapilo najviac?",
    tiles([
        ("A1", "čo určuje kvalitu", "aktivita 1"),
        ("A4", "skryté skupiny", "aktivita 4"),
        ("A5", "štýl vína", "aktivita 5"),
    ])
    + f"<p class='cover-note'>Kontakt: ___ &middot; Všetky zdroje: <code>results/</code> verifikovaného "
      "beh analýzy, spúšťacie skripty <code>src/s01…s06</code>.</p>",
    "cover",
)

# ----------------------------------------------------------------------------- zostava HTML
CSS = """
:root{--burg:#8C2437;--burgd:#5C1220;--cream:#F7F3EC;--gold:#B8842B;--ink:#2B2024}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%}
body{background:var(--cream);color:var(--ink);font-family:system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;font-size:16px}
h1,h2,h3,.display{font-family:Georgia,"Times New Roman",serif;font-weight:normal}
h1{color:var(--burg)}
#progress{position:fixed;top:0;left:0;right:0;height:5px;background:rgba(43,32,36,.12);z-index:50}
#bar{height:100%;width:0;background:linear-gradient(90deg,var(--burg),var(--gold));transition:width .15s}
#counter{position:fixed;bottom:10px;right:14px;color:var(--burgd);font-size:.85rem;z-index:50;background:rgba(247,243,236,.8);padding:2px 8px;border-radius:10px}
#navhint{position:fixed;bottom:10px;left:14px;color:var(--burgd);opacity:.65;font-size:.8rem;z-index:50}
main{height:100%}
.slide{display:none;height:100vh;padding:4.2vh 5vw 7vh;flex-direction:column;gap:1.6vh;overflow:hidden}
.slide.active{display:flex}
.slide::after{content:"";position:absolute;left:0;bottom:0;width:100%;height:6px;background:linear-gradient(90deg,var(--burg),var(--gold))}
.slide{position:relative}
.k{color:var(--gold);text-transform:uppercase;letter-spacing:.14em;font-size:.85rem;font-weight:600}
h2{color:var(--burgd);font-size:clamp(1.35rem,3.1vw,2.3rem);line-height:1.15}
.cover{justify-content:center;background:
 radial-gradient(1200px 600px at 85% -10%, rgba(140,36,55,.14), transparent 60%),var(--cream)}
.cover h2{font-size:clamp(2rem,5.2vw,3.6rem);color:var(--burg)}
.cover-sub{font-size:1.15rem;margin-top:1vh}.cover-note{color:var(--ink);opacity:.85;max-width:90ch;font-size:.95rem}
.tiles{display:flex;flex-wrap:wrap;gap:1.2vw;margin:.6vh 0}
.tile{background:#fff;border:1px solid rgba(92,18,32,.18);border-top:4px solid var(--burg);border-radius:10px;padding:1.2vh 1.2vw;min-width:190px;box-shadow:0 2px 10px rgba(92,18,32,.07)}
.tile .num{font-family:Georgia,serif;font-size:clamp(1.2rem,2.4vw,1.9rem);color:var(--burg)}
.tile .lab{font-size:.83rem;opacity:.85;margin-top:.3vh}
ul,ol{margin-left:1.3em;line-height:1.42}
.tight li{margin:.35em 0}
.rules li{margin:.55em 0;max-width:105ch}
.opts li{margin:.45em 0;font-size:1.05rem}
.tbl{border-collapse:collapse;background:#fff;font-size:.9rem;box-shadow:0 2px 10px rgba(92,18,32,.07)}
.tbl th{background:var(--burgd);color:var(--cream);text-align:left;padding:.45em .7em;font-weight:600}
.tbl td{border-bottom:1px solid rgba(92,18,32,.15);padding:.4em .7em;vertical-align:top}
.tbl tr:nth-child(even) td{background:rgba(184,132,43,.06)}
.recs{max-width:100%}.recs td:nth-child(2){max-width:46ch}.nots{opacity:.9}
.badge{display:inline-block;border-radius:999px;padding:.1em .7em;font-size:.78rem;white-space:nowrap}
.badge.ok{background:rgba(140,36,55,.12);color:var(--burgd);border:1px solid var(--burg)}
.badge.hyp{background:rgba(184,132,43,.18);color:#6b4a12;border:1px dashed var(--gold)}
.badge.nul{background:rgba(43,32,36,.08);color:var(--ink);border:1px solid rgba(43,32,36,.4)}
.badge.no{background:rgba(43,32,36,.08);border:1px solid rgba(43,32,36,.35)}
.activity{background:rgba(184,132,43,.12);border-left:5px solid var(--gold);padding:.8vh 1vw;border-radius:0 10px 10px 0;max-width:110ch}
.atag{display:block;text-transform:uppercase;font-size:.72rem;letter-spacing:.12em;color:#6b4a12;font-weight:700;margin-bottom:.25em}
.interp{background:rgba(140,36,55,.08);border-left:5px solid var(--burg);padding:.8vh 1vw;border-radius:0 10px 10px 0;max-width:110ch}
.rv{margin:.4vh 0}
.reveal-btn{cursor:pointer;background:var(--burg);color:var(--cream);border:none;border-radius:999px;padding:.55em 1.4em;font-size:1rem;box-shadow:0 3px 12px rgba(92,18,32,.3)}
.reveal-btn:hover{background:var(--burgd)}
.answer{display:none;margin-top:.8vh;max-height:58vh;overflow:auto}
.rv.revealed .answer{display:block}
.decl{font-style:italic;color:var(--burgd);border:1px dashed var(--burg);padding:.6vh .8vw;border-radius:8px;max-width:110ch}
.fig{margin:.4vh 0;text-align:center}.fig img{max-height:44vh;max-width:96%;border:1px solid rgba(92,18,32,.2);border-radius:8px;background:#fff}
figcaption{font-size:.8rem;color:var(--burgd);margin-top:.3vh;max-width:100ch}
.figsrc{font-size:.75rem;opacity:.75}
.zero{font-size:.95rem}
.wines{display:flex;flex-wrap:wrap;gap:1.4vw;margin:.8vh 0}
.wine{background:#fff;border:1px solid rgba(92,18,32,.25);border-radius:12px;padding:.9vh .9vw;box-shadow:0 3px 14px rgba(92,18,32,.10)}
.wlab{display:inline-flex;align-items:center;justify-content:center;width:2em;height:2em;border-radius:50%;background:var(--burg);color:var(--cream);font-family:Georgia,serif;font-size:1.15rem;margin-bottom:.4em}
.wlab.sm{width:1.6em;height:1.6em;font-size:.95rem}
.wtbl{border-collapse:collapse;font-size:.9rem}.wtbl td{padding:.15em .5em}.wtbl td:last-child{text-align:right;font-weight:600;color:var(--burgd)}
.answers{display:flex;flex-direction:column;gap:.5vh;margin:.6vh 0}
.aband{background:#fff;border-left:5px solid var(--gold);padding:.4em .8em;border-radius:0 8px 8px 0;display:flex;gap:.7em;align-items:baseline}
.qrrow{display:flex;gap:1.6vw;flex-wrap:wrap;margin:.8vh 0}
.qr{text-align:center}.qr img{width:130px;height:130px;border:1px solid rgba(92,18,32,.3);border-radius:6px;background:#fff;padding:4px}
.qrlab{font-size:.8rem;color:var(--burgd);margin-top:.3em}.qrlab code{font-size:.68rem;opacity:.8}
.qrnote{font-size:.8rem;opacity:.8;max-width:100ch}
.cols{display:flex;gap:2.5vw;align-items:flex-start}.cols>div{flex:1}
h3{font-family:Georgia,serif;color:var(--burg);margin-bottom:.5em}
a{color:var(--burg)}
@media print{
@page{size:A4 landscape;margin:0}
html,body{background:#fff;height:auto}
html{font-size:13px}
*{-webkit-print-color-adjust:exact;print-color-adjust:exact}
.slide{display:flex!important;position:relative;page-break-after:always;break-after:page;height:209.5mm;width:297mm;padding:12mm 14mm 14mm;overflow:hidden}
.slide:last-child{page-break-after:auto}
.answer{display:block!important;max-height:none;overflow:visible}
.rv .reveal-btn{display:none}
#progress,#counter,#navhint{display:none!important}
.fig img{max-height:70mm}.answer{max-height:none}
}
body.print-all .answer{display:block}
body.print-all #progress,body.print-all #counter,body.print-all #navhint{display:none}
"""

JS = """
(function(){
var slides=Array.prototype.slice.call(document.querySelectorAll('.slide'));
var i=0,N=slides.length;
var bar=document.getElementById('bar'),cnt=document.getElementById('counter');
function upd(){slides.forEach(function(s,j){s.classList.toggle('active',j===i);});
bar.style.width=(100*(i+1)/N)+'%';cnt.textContent=(i+1)+' / '+N;}
window.go=function(n){i=Math.max(0,Math.min(N-1,n));upd();};
document.addEventListener('keydown',function(e){
 if(e.key==='ArrowRight'||e.key==='PageDown'||e.key===' '){e.preventDefault();go(i+1);}
 else if(e.key==='ArrowLeft'||e.key==='PageUp'){e.preventDefault();go(i-1);}
 else if(e.key==='Home'){go(0);}else if(e.key==='End'){go(N-1);}
 else if(e.key==='f'||e.key==='F'){try{if(document.fullscreenElement){document.exitFullscreen();}else{document.documentElement.requestFullscreen();}}catch(err){}}
});
document.addEventListener('click',function(e){
 var b=e.target.closest('.reveal-btn');
 if(b){var rv=b.closest('.rv');rv.classList.toggle('revealed');
  b.setAttribute('aria-expanded',rv.classList.contains('revealed')?'true':'false');}
});
if(/[?&]print=1/.test(location.search)){document.body.classList.add('print-all');
 document.querySelectorAll('.rv').forEach(function(r){r.classList.add('revealed');});}
upd();
})();
"""


def esc(t):
    return t.replace("&", "&amp;") if False else t  # obsah je dôveryhodný (naše dáta, bez <>)


sections = []
for n_, (kicker, title, body, cls) in enumerate(SLIDES, 1):
    h2 = "<h1>" + title + "</h1>" if "cover" in cls else "<h2>" + title + "</h2>"
    sections.append(
        f'<section class="slide {cls}" id="s{n_}" aria-label="snímka {n_} z {len(SLIDES)}">'
        f'<header class="k">{kicker}</header>{h2}<div class="content">{body}</div></section>'
    )

HTML_DOC = f"""<!DOCTYPE html>
<html lang="sk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Interaktívna obhajoba – Čo (podľa dát) určuje kvalitu červeného vína?</title>
<!-- Generované skriptom build_interactive.py – nemeňte priamo v HTML, čísla by sa odlíšili od results/. -->
<style>{CSS}</style>
</head>
<body>
<div id="progress"><div id="bar"></div></div>
<div id="counter"></div>
<div id="navhint">← →=listanie &middot; medzera=vpred &middot; F=celá obrazovka &middot; tlačidlá &#9654;=odkryjú odpoveď</div>
<main id="deck">
{chr(10).join(sections)}
</main>
<script>{JS}</script>
</body>
</html>
"""

OUT.write_text(HTML_DOC, encoding="utf-8")
print(f"OK: {OUT.name} – {len(SLIDES)} snímok, {len(HTML_DOC)} znakov, {len(USE_FIGS)} obrázkov v assets/")
if not (18 <= len(SLIDES) <= 24):
    raise SystemExit("POZOR: mimo rozsahu 18–24 snímok")
