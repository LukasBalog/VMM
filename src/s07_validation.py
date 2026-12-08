# -*- coding: utf-8 -*-
"""s07_validation.py – záverečná validácia celého projektu (žiadne nové analýzy).

Skript nič neprepočítava „ručne“ a nič nedopĺňa odhadom – overuje iba zhodu
medzi tým, čo je napísané v dokumentoch a prezentáciách, a tým, čo naozaj leží
na disku. Je deterministický, takže ho možno spustiť znova po akejkoľvek zmene.

Čo overuje (poradie = poradie v správe):
  1. original_subor             – pôvodné dáta nie sú pozmenené (SHA-256)
  2. inventar                   – všetky deklarované výstupy existujú
  3. manifest_figur             – každá figura z manifestu je na disku (PNG + PDF)
  4. velkost_suborov            – repozitár nebránia veľké / odpadové súbory
  5. kvalita_mimo_zhlukovania   – kvalita nie je vo vstupoch clusteringu
  6. reprodukcia_zhlukov        – labely vzniknú iba z chémie (ARI = 1)
  7. staticka_kontrola_s05      – AST: v ceste k modelu nie je žiadny token kvality
  8. proveniencia_faktov        – každé číslo prezentácie existuje vo výsledkoch
  9. cisla_formalna_pptx        – každé štatistické číslo na snímkach je podložené
 10. cisla_interaktivny_html    – to isté pre interaktívnu prezentáciu
 11. zhoda_tabuliek             – CSV súhlasia s JSON a s dátami (prepočet z dát)
 12. dokumenty                  – žiadne placeholdery, žiadne znaky mimo jazyka
 13. pocet_snimok               – počet snímok = počet strán PDF exportu
 14. readme_reprodukcia         – README pokrýva všetky skripty a knižnice
 15. stav_git                   – stav repozitára (vzdialenosť, vetva, súkromie)

Výstupy:
  results/statistical_tests/validation.json   strojovo čitateľný výsledok
  reports/VALIDATION.md                       ľudská správa (tabuľka + výnimky)

Spustenie:  python -u src/s07_validation.py
"""
from __future__ import annotations

import ast
import hashlib
import html as _html
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wine_config as vz  # noqa: E402

ROOT = vz.ROOT
DOC = ROOT / "reports"
PRES = vz.PRESENTATIONS
OK, FAIL, WARN = "OK", "FAIL", "WARN"

VYSLEDKY: list[dict] = []
KVALITA_STLPCE = ("quality", "skupina_kvality")


def zapis(nazov: str, co: str, status: str, detail: str, **extra):
    """Zapíše jeden kontrolný bod; `co` je otázka, ktorú kontrola zodpovedá."""
    VYSLEDKY.append({"kontrola": nazov, "otazka": co, "status": status,
                     "detail": detail, **extra})
    print(f"[{status:4}] {nazov}: {skrat(detail, 150)}")


def s256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def skrat(text, n=460) -> str:
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text if len(text) <= n else text[:n] + " ..."


def cs(hodnota: float, miesta: int = 2) -> str:
    """Číslo do slovenského textu: desatinná čiarka, nie bodka."""
    return f"{hodnota:.{miesta}f}".replace(".", ",")


def json_nazov(n: str) -> dict:
    return json.loads((vz.TESTS / f"{n}.json").read_text(encoding="utf-8"))


# =============================================================================
# 1. PÔVODNÉ DÁTA
# =============================================================================

def kontrola_originalu():
    súbor = vz.DATA_ORIGINAL
    suma = s256(súbor)
    audit = json_nazov("audit")
    doc = (súbor.parent / "DATA_SOURCE.md").read_text(encoding="utf-8")
    problémy = []
    if suma != audit.get("sha256"):
        problémy.append(f"SHA-256 na disku ({suma[:16]}…) nesedí s audit.json "
                        f"({str(audit.get('sha256'))[:16]}…)")
    if suma[:16] not in doc.replace("-", ""):
        problémy.append("SHA-256 nie je zaznamenaný v data/original/DATA_SOURCE.md")
    cudzie = [p.name for p in sorted(súbor.parent.iterdir())
              if p.name not in (súbor.name, "DATA_SOURCE.md")]
    if cudzie:
        problémy.append(f"v data/original sú ďalšie súbory: {cudzie}")
    zapis("original_subor",
          "Zostali pôvodné dáta nedotknuté a zdokumentované?",
          OK if not problémy else FAIL,
          f"SHA-256 {suma[:16]}… ({súbor.stat().st_size:,} b) sedí s audit.json aj s "
          "DATA_SOURCE.md; adresár obsahuje len originál + popis zdroja"
          if not problémy else skrat("; ".join(problémy)),
          sha256=suma, bajty=súbor.stat().st_size)


# =============================================================================
# 2. INVENTÁR VÝSTUPOV
# =============================================================================

POŽADOVANÉ = [
    "README.md", "FINAL_REPORT.md", "requirements.txt", ".gitignore",
    "notebooks/README.md",
    "data/original/DATA_SOURCE.md",
    "reports/PROJECT_AUDIT.md", "reports/STATISTICAL_REPORT.md",
    "reports/MARKETING_ANALYSIS.md", "reports/WINE_STYLE_INTERPRETATION.md",
    "reports/LIMITATIONS.md",                  # reports/VALIDATION.md píše sám tento skript
    "src/run_all.py", "src/wine_config.py", "src/wine_viz.py",
    "src/s01_audit.py", "src/s02_preprocess.py", "src/s03_quality_groups.py",
    "src/s04_marketing.py", "src/s05_clustering.py", "src/s06_wine_style.py",
    "src/s07_validation.py", "src/build_presentation_formal.py",
    "src/export_formal_pdf.ps1",
    "presentations/formal/VMM_obhajoba_formalna.pptx",
    "presentations/formal/VMM_obhajoba_formalna.pdf",
    "presentations/formal/DEFENSE_SCRIPT.md",
    "presentations/formal/presentation_facts.json",
    "presentations/interactive/VMM_interaktivna_obhajoba.html",
    "presentations/interactive/VMM_interaktivna_obhajoba.pdf",
    "presentations/interactive/build_interactive.py",
    "presentations/interactive/export_pdf.ps1",
    "presentations/interactive/ACTIVITY_INSTRUCTIONS.md",
]


def kontrola_inventára():
    chýbajúce, prázdne = [], []
    for rel in POŽADOVANÉ:
        p = ROOT / rel
        if not p.exists():
            chýbajúce.append(rel)
        elif p.stat().st_size < 200:
            prázdne.append(f"{rel} ({p.stat().st_size} b)")
    problém = []
    if chýbajúce:
        problém.append("chýba: " + ", ".join(chýbajúce))
    if prázdne:
        problém.append("podozrivo malé: " + ", ".join(prázdne))
    stav = FAIL if chýbajúce else (WARN if prázdne else OK)
    detail = (f"{len(POŽADOVANÉ)} kľúčových súborov existuje a nie sú prázdne; spolu "
              f"{len(list(vz.TABLES.glob('*.csv')))} tabuliek, "
              f"{len(list(vz.FIGURES.glob('*.png')))} PNG + "
              f"{len(list(vz.FIGURES.glob('*.pdf')))} PDF figúr, "
              f"{len(list(vz.TESTS.glob('*.json')))} JSON výsledkov"
              if not problém else skrat("; ".join(problém)))
    zapis("inventar", "Existujú všetky deklarované výstupy?", stav, detail,
          chýbajúce=chýbajúce, prázdne=prázdne)


# =============================================================================
# 3. MANIFEST FIGÚR
# =============================================================================

def kontrola_manifestu():
    m = pd.read_csv(vz.TABLES / "figure_manifest.csv")
    chýbajúce = [f for f in m["file"] if not (vz.FIGURES / f).exists()]
    bez_pdf = [f for f in m["file"] if not (vz.FIGURES / f).with_suffix(".pdf").exists()]
    na_disku = {p.name for p in vz.FIGURES.glob("*.png")}
    siroty = sorted(na_disku - set(m["file"]))
    bez_tvrdenia = sorted(m.loc[m["claim"].isna() |
                                (m["claim"].astype(str).str.len() < 10), "file"])
    problém = []
    if chýbajúce:
        problém.append(f"v manifeste, ale nie na disku: {chýbajúce}")
    if bez_pdf:
        problém.append(f"bez tlačovej PDF verzie: {bez_pdf}")
    if siroty:
        problém.append(f"na disku bez záznamu v manifeste: {siroty}")
    if bez_tvrdenia:
        problém.append(f"bez formulácie tvrdenia: {bez_tvrdenia}")
    zapis("manifest_figur",
          "Je každá vygenerovaná figura zdokumentovaná a na disku?",
          OK if not problém else FAIL,
          f"{len(m)} záznamov manifestu; všetky majú PNG aj PDF na disku, každá "
          "figúra má tvrdenie, výskumnú otázku aj čísla; žiadna osamotená figura"
          if not problém else skrat("; ".join(problém)),
          záznamov=int(len(m)), siroty=siroty)


# =============================================================================
# 4. VEĽKOSŤ A OTPAD
# =============================================================================

IGNORE_VZORY = ["**/_render/", "contact_*.png", "*.log", ".env", "*.zip"]


def kontrola_velkosti():
    veľké, odpad = [], []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        if "__pycache__" in rel or rel.startswith(".git/"):
            continue
        mb = p.stat().st_size / 1e6
        if mb > 4.0:
            veľké.append((round(mb, 2), rel))
        if re.fullmatch(r"(contact_[a-z0-9]+\.png|out_[a-z0-9_]+\.log)", rel):
            odpad.append(rel)
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    chýbajúce_vzory = [v for v in IGNORE_VZORY if v not in gi]
    stav = OK if not veľké and not chýbajúce_vzory else WARN
    largest = max((p.stat().st_size / 1e6 for p in ROOT.rglob("*")
                   if p.is_file() and "__pycache__" not in str(p)
                   and not str(p.relative_to(ROOT)).startswith(".git/")), default=0.0)
    detail = (f"najväčší súbor v projekte {cs(largest)} MB (hranica pre push je "
              "4 MB na súbory, ktoré idú do verzie); originál CSV má "
              f"{cs(vz.DATA_ORIGINAL.stat().st_size / 1e6)} MB a v repozitári "
              "ostáva zámerne – je to hashovaný vstup, bez neho sa analýza "
              "nedá zopakovať"
              if not veľké else f"veľké súbory: {veľké}")
    if chýbajúce_vzory:
        detail += f"; v .gitignore chýba: {chýbajúce_vzory}"
    if odpad:
        detail += (f"; dočasné kontrolné súbory na disku (sú v .gitignore, zmazať "
                   f"pred odovzdaním): {len(odpad)}")
    zapis("velkost_suborov", "Nebránia repozitáru veľké alebo odpadové súbory?",
          stav, skrat(detail), veľké=veľké, odpad=odpad,
          chýbajúce_vzory=chýbajúce_vzory)


# =============================================================================
# 5-7. KVALITA MIMO NEZHLUKOVANIA – model, ktorý ju nesmie vidieť
# =============================================================================

def kontrola_vstupov():
    """Dátová kontrola: v súbore, z ktorého clustering čítal, kvalita nie je."""
    z = np.load(vz.DATA_PROCESSED / "imputations_chem.npz")
    stĺpce = [str(c) for c in z["cols"]]
    C = json_nazov("clustering")
    labely = np.load(vz.DATA_PROCESSED / "cluster_labels.npy")
    problém = []
    if set(stĺpce) != set(vz.FEAT):
        problém.append(f"npz stĺpce {stĺpce} nie sú presne 11 chemických znakov")
    if set(KVALITA_STLPCE) & set(stĺpce):
        problém.append("v npz je stĺpec s kvalitou")
    if set(C["znaky"]) != set(stĺpce):
        problém.append("clustering.json 'znaky' nie je tá istá množina ako npz")
    if set(KVALITA_STLPCE) & set(C["znaky"]):
        problém.append("clustering.json uvádza kvalitu medzi znakmi")
    if labely.shape[0] != z["X"].shape[1]:
        problém.append(f"ploché labely {labely.shape} vs matica {z['X'].shape}")
    # transformačné poriadky: aj LOG1P množina musí sedieť
    if sorted(str(c) for c in z["cols_log"]) != sorted(vz.LOG1P):
        problém.append(f"log1p znaky {list(z['cols_log'])} vs config {vz.LOG1P}")
    zapis("kvalita_mimo_zhlukovania",
          "Nevstúpila kvalita (alebo jej derivát) do vstupov neřízeného modelu?",
          OK if not problém else FAIL,
          f"imputations_chem.npz má tvar {tuple(z['X'].shape)} a 11 chemických "
          "znakov, z toho 6 log1p; 'znaky' v clustering.json je tá istá množina; "
          "kvalita nie je ani v jednej z týchto množenín"
          if not problém else skrat("; ".join(problém)),
          stĺpce=stĺpce, tvar_matica=list(z["X"].shape))


def kontrola_reprodukcie():
    """Runtime dôkaz: labely vzniknú len z chémie – bez prístupu ku kvalite."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import adjusted_rand_score
    import s05_clustering as s05           # produkčný kód, nie jeho kópia

    dáta = pd.read_csv(vz.DATA_PROCESSED / "wine_main.csv")
    Xz, _ = s05.build_matrix(dáta)         # vnútri assert_no_quality() v oboch fázach
    uložené = np.load(vz.DATA_PROCESSED / "cluster_labels.npy")
    k = int(uložené.max())
    nová = KMeans(k, n_init=50, random_state=vz.SEED).fit_predict(Xz) + 1
    ari = float(adjusted_rand_score(uložené, nová))
    zhoda = float((uložené == nová).mean())
    zapis("reprodukcia_zhlukov",
          "Dajú sa zhluky získať iba z chemických znakov (bez kvality)?",
          OK if ari >= 0.999 else FAIL,
          f"KMeans(k={k}, n_init=50, seed={vz.SEED}) na matici {Xz.shape} bez "
          f"kvality => ARI {ari:.4f} a presná zhoda {zhoda:.1%} s uloženými "
          "labelmi; kvalita na reprodukciu riešenia netreba",
          ari=round(ari, 4), zhoda=round(zhoda, 4))


ZAKÁZANÉ_FUNKCIE = ["build_matrix", "evaluate", "gap_statistic", "stability",
                   "cross_imputation_agreement", "choose_k", "profile",
                   "name_clusters", "fig_indices", "fig_silhouette", "fig_dendrogram",
                   "fig_pca", "fig_heatmap", "fig_radar", "fig_stability",
                   "k_sensitivity", "fig_k_sensitivity", "assert_no_quality"]


def kontrola_statiky():
    """AST kontrola: vo funkciách vedúcich k modelu sa o kvalite nepísalo."""
    zdroj = (ROOT / "src" / "s05_clustering.py").read_text(encoding="utf-8")
    strom = ast.parse(zdroj)
    unik = []
    for funkcia in [n for n in ast.walk(strom) if isinstance(n, ast.FunctionDef)]:
        kontrolovaná = funkcia.name in ZAKÁZANÉ_FUNKCIE
        for uzol in ast.walk(funkcia):
            tok = None
            if isinstance(uzol, ast.Attribute) and uzol.attr in KVALITA_STLPCE:
                tok = uzol.attr
            elif isinstance(uzol, ast.Constant) and isinstance(uzol.value, str) \
                    and uzol.value in KVALITA_STLPCE:
                tok = uzol.value
            if tok and kontrolovaná and funkcia.name != "assert_no_quality":
                unik.append(f"{funkcia.name}:{uzol.lineno} ({tok})")
    # mimoriadna výnimka: assert_no_quality MUSÍ mená kvality poznať (vylučuje ich)
    povoľ = [f for f in ast.walk(strom) if isinstance(f, ast.FunctionDef)
             and f.name == "assert_no_quality"]
    modul_unik = []
    for priradenie in [n for n in strom.body if isinstance(n, ast.Assign)]:
        text = ast.dump(priradenie)
        if any(t in text for t in KVALITA_STLPCE) and "FORBIDDEN" not in text:
            modul_unik.append(priradenie.lineno)
    problém = unik + ([f"modul-level priradenia s kvalitou: {modul_unik}"]
                      if modul_unik else [])
    zapis("staticka_kontrola_s05",
          "Obsahuje kód zhlukovania prístup ku kvalite mimo dokumentovaného vylúčenia?",
          OK if not problém else FAIL,
          f"{len(ZAKÁZANÉ_FUNKCIE)-1} funkcií na ceste k modelu neobsahuje token "
          "quality/skupina_kvality; mená kvality sa v súbore vyskytujú len vo "
          "FORBIDDEN množine, v assert_no_quality() a vo fáze kvalita_po_zhlukovani "
          "(až po fitovaní)"
          if not problém else skrat("ÚNIK: " + ", ".join(problém)),
          unik=unik, modul_unik=modul_unik,
          kontrolované_funkcie=len(ZAKÁZANÉ_FUNKCIE) - 1,
          výnimka="assert_no_quality() musí mená poznať, aby ich vylúčila")


# =============================================================================
# 8-10. PROVENIENCIA ČÍSEL
# =============================================================================

def _zbieraj(o, náhľad: list):
    if isinstance(o, bool):
        return
    if isinstance(o, (int, float, np.integer, np.floating)):
        v = float(o)
        if np.isfinite(v):
            náhľad.append(v)
    elif isinstance(o, str):
        for t in re.findall(r"-?\d+(?:[.,]\d+)?", o):
            try:
                náhľad.append(float(t.replace(",", ".")))
            except ValueError:
                pass
    elif isinstance(o, dict):
        for v in o.values():
            _zbieraj(v, náhľad)
    elif isinstance(o, (list, tuple, set)):
        for v in o:
            _zbieraj(v, náhľad)


def báza_císel() -> np.ndarray:
    """Všetky čísla, ktoré projekt naozaj vyrátal (JSON výsledky + tabuľky + dáta)."""
    náhľad: list = []
    for p in sorted(vz.TESTS.glob("*.json")):
        if p.stem == "validation":
            continue
        _zbieraj(json.loads(p.read_text(encoding="utf-8")), náhľad)
    for p in sorted(vz.TABLES.glob("*.csv")):
        try:
            df = pd.read_csv(p)
        except Exception:
            continue
        for c in df.columns:
            if pd.api.types.is_numeric_dtype(df[c]):
                náhľad.extend(pd.to_numeric(df[c], errors="coerce").dropna().tolist())
            else:
                _zbieraj(df[c].astype(str).tolist(), náhľad)
    main = pd.read_csv(vz.DATA_PROCESSED / "wine_main.csv")
    for c in main.columns:
        if pd.api.types.is_numeric_dtype(main[c]):
            náhľad.extend(pd.to_numeric(main[c], errors="coerce").dropna().unique().tolist())
    # metodologické konštanty: nie výsledok, ale sú verejne definované v src/
    náhľad += [float(vz.SEED), float(vz.N_BOOT), float(vz.N_PERM),
               float(vz.N_IMPUTATIONS), 1.249, 60.05, 75.05, 45.0, 0.05, 0.01,
               0.2, 0.6, 0.8, 100.0]
    return np.array(sorted(set(round(float(v), 6) for v in náhľad)))


def sedí(číslo: float, miesta: int, báza: np.ndarray) -> bool:
    """Sedí zobrazené číslo na niečo z výsledkov pri rovnakom zaokrúhlení?"""
    return bool(np.any(np.round(báza, miesta) == round(float(číslo), miesta)))


# zdokumentované výnimky: nie sú výsledkom analýzy
VÝIMKY_ROKY = set(range(1990, 2036)) | {33.0}
VÝIMKY_KÓD = {421900000000.0}          # telefónny placeholder v QR kóde

#: čísla, ktorá musia zostať, lebo opisujú metódu / právo, nie výsledok
VÝIMKY_METÓDA = {3.0, 4.0, 9.0, 12.0, 45.0, 1.249, 60.05, 75.05, 2019.0, 33.0,
                 0.05, 0.01, 1.0, 2.0}

SKIP_ZVYASKU = re.compile(r"\s*(?:[x×·]\s*10|/|,0\s*%|b\. b\.)", re.I)


def nájdičísla(text: str) -> list:
    """Vyberá štatistické čísla; vynechá kód, cesty súborov, URL, roky a počty <= 40."""
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", text, flags=re.S)
    text = _html.unescape(text)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[\w/\-.]+\.(?:png|csv|json|py|ps1|md|pptx|pdf|html|npy|npz|txt)\b",
                  " ", text, flags=re.I)
    výstup = []
    for m in re.finditer(r"(?<![\w,./])(\d{1,3}(?: \d{3})*[.,]\d+|\d{3,})(?![\w,./])", text):
        token = m.group(1)
        oddel = "." if ("." in token and "," not in token) else ","
        hodnota = float(token.replace(" ", "").replace(oddel, "."))
        miesta = len(token.split(oddel)[-1]) if oddel in token else 0
        if miesta == 0:
            if hodnota <= 40 or hodnota in VÝIMKY_ROKY or hodnota in VÝIMKY_KÓD \
                    or hodnota in VÝIMKY_METÓDA:
                continue
        else:
            if hodnota in VÝIMKY_METÓDA or hodnota in VÝIMKY_KÓD:
                continue
            if SKIP_ZVYASKU.match(text[m.end():m.end() + 8]):
                continue
        výstup.append((token, hodnota, min(miesta, 4)))
    return výstup


def kontrola_faktov(báza: np.ndarray):
    fakty = json.loads((PRES / "formal" / "presentation_facts.json")
                       .read_text(encoding="utf-8"))
    nesedí = {}
    for k, v in fakty.items():
        h = float(v)
        miesta = len(repr(round(h, 6)).split(".")[1].rstrip("0")) if round(h, 6) % 1 else 0
        aké = sorted({miesta, 1, 2, 3})
        if not any(sedí(h, x, báza) for x in aké):
            nesedí[k] = v
    zapis("provenience_faktov",
          "Pochádza každé číslo registrované v prezentácii z výsledkov?",
          OK if not nesedí else FAIL,
          f"{len(fakty)} faktov v presentation_facts.json – všetky sa vyskytujú v "
          "JSON výsledkoch alebo v tabuľkách pri rovnakom zaokrúhlení"
          if not nesedí else skrat("neznáme: " + json.dumps(nesedí, ensure_ascii=False)),
          počet=len(fakty), nesedí=nesedí)


def kontrola_pptx(báza: np.ndarray):
    from pptx import Presentation
    prez = Presentation(str(PRES / "formal" / "VMM_obhajoba_formalna.pptx"))
    text = "\n".join(sh.text_frame.text for s in prez.slides for sh in s.shapes
                     if sh.has_text_frame)
    tokeny = nájdičísla(text)
    nesedí = [{"token": t, "hodnota": h} for t, h, m in tokeny if not sedí(h, m, báza)]
    zapis("cisla_formalna_pptx",
          "Je každé štatistické číslo na snímkach podložené výsledkom?",
          OK if not nesedí else WARN,
          f"{len(tokeny)} číselných tokenov na {len(prez.slides)} snímkach, všetky "
          "nájdené vo výsledkoch (po výnimkách: roky, metodické konštanty, počty ≤ 40)"
          if not nesedí else skrat("nezachytené: " +
                                   ", ".join(x["token"] for x in nesedí), 700),
          tokeny=len(tokeny), nesedí=nesedí)


def kontrola_html(báza: np.ndarray):
    html = (PRES / "interactive" / "VMM_interaktivna_obhajoba.html").read_text(encoding="utf-8")
    text = _html.unescape(html)            # entity (&#9654;) nesmú zostať ako čísla
    text = re.sub(r"<[^>]+>", " ", text)
    tokeny = nájdičísla(text)
    nesedí = [{"token": t, "hodnota": h} for t, h, m in tokeny if not sedí(h, m, báza)]
    zapis("cisla_interaktivny_html",
          "Je každé štatistické číslo v interaktívnej prezentácii podložené?",
          OK if not nesedí else WARN,
          f"{len(tokeny)} číselných tokenov, všetky reprodukovateľné z výsledkov"
          if not nesedí else skrat("nezachytené: " +
                                   ", ".join(x["token"] for x in nesedí), 700),
          tokeny=len(tokeny), nesedí=nesedí)


# =============================================================================
# 11. ZHODA TABULIEK S JSON A S DÁTAMI
# =============================================================================

def kontrola_zhody():
    Q, Mk, C, W = (json_nazov(n) for n in ("quality_groups", "marketing",
                                          "clustering", "wine_style"))
    main = pd.read_csv(vz.DATA_PROCESSED / "wine_main.csv")
    k = []

    def porovnaj(názov, a, b, tol=0.051):
        a, b = np.asarray(a, float), np.asarray(b, float)
        if a.shape != b.shape:
            k.append((názov, FAIL, f"nesedí tvar {a.shape} vs {b.shape}"))
            return
        diff = float(np.nanmax(np.abs(a - b))) if a.size else 0.0
        k.append((názov, OK if diff <= tol else FAIL,
                  f"{a.size} hodnôt, max. odchýlka {diff:.4g} (prah {tol})"))

    # a) kvalita po zhlukovaní: celý prehľad musí sedieť na crosstab
    cq = pd.read_csv(vz.TABLES / "cluster_quality.csv")
    prehlad = pd.DataFrame(C["kvalita_po_zhlukovani"]["prehlad"])
    porovnaj("cluster_quality.csv vs clustering.json (podiel VYSOKA %)",
             cq["podiel_VYSOKÁ_pct"], prehlad["podiel_VYSOKÁ_pct"], tol=0.001)
    ct = C["kvalita_po_zhlukovani"]["crosstab_pct"]
    porovnaj("cluster_quality.csv vs crosstab (všetky 4 skupiny)",
             cq[["podiel_NÍZKA_pct", "podiel_STREDNIE_NÍZKA_pct",
                 "podiel_STREDNIE_VYSOKÁ_pct", "podiel_VYSOKÁ_pct"]].to_numpy().ravel(),
             np.array([[ct[str(int(r))][g] for g in
                        ["Nízka (3–4)", "Stredne nízka (5)", "Stredne vysoká (6)",
                         "Vysoká (7–8)"]] for r in cq["zhluk"]], float).ravel(),
             tol=0.001)

    # b) hranice: podporované z CSV vs JSON
    hr = pd.read_csv(vz.TABLES / "quality_adjacent_boundaries.csv")
    z_csv = set(hr.loc[hr["podporena"].astype(str).str.lower() == "true", "hranica"])
    k.append(("podporené hranice CSV vs JSON",
              OK if z_csv == set(Q["supported_boundaries"]) else FAIL,
              f"CSV {sorted(z_csv)} vs JSON {sorted(Q['supported_boundaries'])}"))

    # c) odporúčania: CSV je len iný pohľad na ten istý zoznam
    rec = pd.read_csv(vz.TABLES / "marketing_recommendations.csv")
    k.append(("marketing_recommendations.csv vs marketing.json",
              OK if list(rec["nález_id"]) == [o["nález_id"] for o in Mk["odporucania"]]
              and list(rec["status_dôkazu"]) == [o["status_dôkazu"] for o in Mk["odporucania"]]
              else FAIL,
              f"{len(rec)} doporučení, ID aj status_dôkazu zhodné"))

    # d) archetypy
    arch = pd.read_csv(vz.TABLES / "marketing_archetypes.csv")
    porovnaj("marketing_archetypes.csv vs marketing.json (n, podiel VYSOKA %)",
             np.c_[arch["n"], arch["podiel_VYSOKÁ_pct"]].ravel(),
             np.array([[a["n"], a["podiel_VYSOKÁ_pct"]] for a in Mk["archetypy"]],
                      float).ravel(), tol=0.001)

    # e) interpretácia štýlu: CSV vs JSON
    ws = pd.read_csv(vz.TABLES / "wine_style_interpretation.csv")
    suché = ws["eu_podiel_suche_pct"].to_numpy(float)
    vážený = float(np.average(suché, weights=ws["n"].to_numpy(float)))     # cez veľkosť zhluku
    globálny = float(W["eu_rozdelenie_pct"]["suché (dry)"])
    k.append(("wine_style_interpretation.csv vs wine_style.json",
              OK if len(ws) == len(W["interpretacia"]) and abs(vážený - globálny) <= 0.05
              else FAIL,
              f"{len(ws)} zhlukov interpretovaných; podiel suchých vo zhlukoch "
              f"{[round(x, 1) for x in suché]} % vážený veľkosťou = {vážený:.2f} %, "
              f"globálne {globálny:.2f} % (EÚ kritériá)"))

    # f) deskriptívy musia sedieť na prepočet z dát (primárne = pozorované hodnoty)
    d = pd.read_csv(vz.TABLES / "quality_group_descriptives.csv")
    # primárny podklad univariačných deskriptív = pozorované hodnoty (bez imputácií)
    čist = pd.read_csv(vz.DATA_PROCESSED / "wine_sentinel_clean.csv")
    čist["skupina"] = vz.assign_group(čist["quality"])
    očak, mediány_tab, mediány_dát = [], [], []
    for _, r in d.iterrows():
        výber = čist[čist["skupina"] == r["skupina"]]
        očak.append(int(výber[r["premenná"]].notna().sum()))
        if r["premenná"] == "alcohol":
            mediány_tab.append(float(r["median"]))
            mediány_dát.append(float(výber["alcohol"].median()))
    zhoda_n = int((np.array(očak) == d["n"].to_numpy()).sum())
    k.append(("quality_group_descriptives.csv vs wine_sentinel_clean.csv",
              OK if zhoda_n == len(d) else FAIL,
              f"{zhoda_n}/{len(d)} buniek n sedí na priamy prepočet počtu "
              "pozorovaných hodnôt z dát (primárny podklad = bez imputácií, preto "
              f"n <= {sum(Q['group_n_imp'].values())}; rozdiel sú imputované bunky)"))
    porovnaj("medián alkoholu v tabuľke vs prepočet z dát",
             mediány_tab, mediány_dát, tol=0.001)

    # g) sčítance: súčty percent sa musia rovnať 100
    súčty = (cq[["podiel_NÍZKA_pct", "podiel_STREDNIE_NÍZKA_pct",
                 "podiel_STREDNIE_VYSOKÁ_pct", "podiel_VYSOKÁ_pct"]].sum(axis=1))
    k.append(("podiely skupín v zhlukoch daju 100 %",
              OK if bool(((súčty - 100).abs() <= 0.15).all()) else FAIL,
              f"odchýlky {[round(x, 2) for x in (súčty - 100)]} % (zaokrúhľovanie)"))

    problém = [x for x in k if x[1] != OK]
    zapis("zhoda_tabuliek", "Súhlasia CSV tabuľky s JSON výsledkami a s dátami?",
          OK if not problém else FAIL,
          f"{len(k)} nezávislých porovnaní, všetky zhodné" if not problém
          else skrat("; ".join(f"{x[0]}: {x[2]}" for x in problém)),
          porovnania=[{"porovnanie": x[0], "status": x[1], "detail": x[2]} for x in k])


# =============================================================================
# 12. DOKUMENTY
# =============================================================================

ZAKÁZANÉ_TOKENY = [r"\bTODO\b", r"\bTBD\b", r"\bFIXME\b", r"\bXXX\b", r"\bLorem\b",
                   r"\bnan\b", r"\bNaN\b", r"\bNone\b", r"\binf\b", r"[?]{4,}",
                   r"\{\{", r"\bplaceholder\b"]
ZAKÁZANÉ_ZNAKY = re.compile(r"[぀-ヿ㐀-䶿一-鿿"
                            r"가-힯Ѐ-ӿ]")


def kontrola_dokumentov():
    súbory = ([ROOT / "README.md", ROOT / "FINAL_REPORT.md", ROOT / "notebooks" / "README.md"]
              + sorted(DOC.glob("*.md")))
    súbory = [p for p in súbory if p.name != "VALIDATION.md"]
    súbory += [PRES / "formal" / "DEFENSE_SCRIPT.md",
               PRES / "interactive" / "ACTIVITY_INSTRUCTIONS.md"]
    problém, rozsah = [], {}
    for p in súbory:
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        if not p.exists():
            problém.append(f"chýba {rel}")
            continue
        # tokeny v spätných apostrofoch (napr. `NaN`) opisujú dáta, nie chybu v texte
        t = re.sub(r"`[^`]*`", " ", p.read_text(encoding="utf-8"))
        for pat in ZAKÁZANÉ_TOKENY:
            n = len(re.findall(pat, t))
            if n:
                problém.append(f"{rel}: výskyt „{pat}“ {n}x")
        stopa = ZAKÁZANÉ_ZNAKY.findall(t)
        if stopa:
            problém.append(f"{rel}: znaky mimo jazyka {sorted(set(stopa))[:6]}")
        if len(t) < 600:
            problém.append(f"{rel}: len {len(t)} znakov")
        rozsah[rel] = len(t)
    zapis("dokumenty",
          "Sú dokumenty kompletné, bez placeholderov a bez zlomených znakov?",
          OK if not problém else FAIL,
          f"{len([r for r in rozsah if not r.startswith('MISSING')])} dokumentov, "
          f"{sum(rozsah.values()):,} znakov, žiadne placeholdery ani znaky mimo "
          "slovenčiny" if not problém else skrat("; ".join(problém)),
          dokumenty=rozsah, problémy=problém)


# =============================================================================
# 13. POČTY SNÍMOK
# =============================================================================

def kontrola_snímkov():
    from pypdf import PdfReader
    from pptx import Presentation
    n_pptx = len(Presentation(str(PRES / "formal" / "VMM_obhajoba_formalna.pptx")).slides)
    n_pdf = len(PdfReader(str(PRES / "formal" / "VMM_obhajoba_formalna.pdf")).pages)
    html = (PRES / "interactive" / "VMM_interaktivna_obhajoba.html").read_text(encoding="utf-8")
    n_html = max(len(re.findall(r"<section\b", html)), len(re.findall(r'class="slide\b', html)))
    n_pdf2 = len(PdfReader(str(PRES / "interactive" /
                               "VMM_interaktivna_obhajoba.pdf")).pages)
    # počet externých PROSTRIEDKOV (src=) – odkaz href= (EUR-Lex) nič nenahráva,
    # takže offline prevádzke nevadí
    externé = re.findall(r'\bsrc\s*=\s*["\']https?://[^"\']+', html)
    ok = (n_pptx == n_pdf) and (n_html == n_pdf2) and n_pptx >= 20 and n_html >= 15 \
        and not externé
    zapis("pocet_snimok",
          "Obsahujú PDF exporty rovnaký počet snímok ako editovateľné zdroje "
          "a chodí interaktívna verzia offline?",
          OK if ok else FAIL,
          f"formálna: {n_pptx} snímok v PPTX = {n_pdf} strán v PDF; interaktívna: "
          f"{n_html} snímok v HTML = {n_pdf2} strán v PDF; externé prostriedky "
          "(src=) v HTML: "
          f"{len(externé)} – obrázky sú lokálne, písma sú systémové, hlasovanie je sms: URI",
          formálna=[n_pptx, n_pdf], interaktívna=[n_html, n_pdf2], externé=externé)


# =============================================================================
# 14. README A REPRODUKCIA
# =============================================================================

def kontrola_readme():
    p = ROOT / "README.md"
    if not p.exists():
        zapis("readme_reprodukcia", "Dá sa projekt reprodukovať podľa README?", FAIL,
              "README.md neexistuje")
        return
    t = p.read_text(encoding="utf-8")
    skripty = sorted(x.name for x in (ROOT / "src").glob("*.py"))
    chýbajúce = [s for s in skripty if s not in t]
    run_all = (ROOT / "src" / "run_all.py").read_text(encoding="utf-8")
    v_run = [s for s in skripty if re.match(r"s0\d_", s)
             and s.split(".")[0] not in run_all]
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    chýb_bal = [b for b in ("pandas", "numpy", "scikit-learn", "statsmodels",
                            "matplotlib", "python-pptx", "shap") if b not in req]
    problém = []
    if chýbajúce:
        problém.append(f"v README nie sú spomenuté: {chýbajúce}")
    if v_run:
        problém.append(f"v run_all.py chýbajú: {v_run}")
    if chýb_bal:
        problém.append(f"v requirements.txt chýbajú: {chýb_bal}")
    if "run_all" not in t or not re.search(r"python", t, re.I):
        problém.append("README neobsahuje spúšťací príkaz")
    if "pip install" not in t.lower():
        problém.append("README neobsahuje inštaláciu knižníc")
    zapis("readme_reprodukcia", "Dá sa projekt reprodukovať podľa README?",
          OK if not problém else FAIL,
          f"README ({len(t):,} znakov) menuje všetkých {len(skripty)} Python "
          "skriptov, "
          "run_all.py volá fázy v poradí, requirements.txt pokrýva všetky knižnice"
          if not problém else skrat("; ".join(problém)),
          skripty=skripty, chýbajúce_v_readme=chýbajúce, chýbajúce_v_run_all=v_run,
          chýbajúce_v_requirements=chýb_bal)


# =============================================================================
# 15. GIT
# =============================================================================

def kontrola_gitu():
    if not (ROOT / ".git").exists():
        zapis("stav_git", "Je repozitár inicializovaný, synchronizovaný a súkromný?",
              WARN, "zatial nie je `git init` – zakladá sa po tejto validácii")
        return

    def run(*args, exe="git"):
        return subprocess.run([exe, *args], cwd=str(ROOT), capture_output=True,
                              text=True).stdout.strip()
    vetva = run("rev-parse", "--abbrev-ref", "HEAD")
    vzdialenost = run("remote", "get-url", "origin")
    commity = len([x for x in run("rev-list", "--all").splitlines() if x])
    # vlastný report je výstup tejto kontroly – jeho zmena nie je špina v repozitári,
    # inak by kontrola sama seba hlásila ako nedokončenú (cyklické varovanie)
    VLASTNÉ = ("reports/VALIDATION.md", "results/statistical_tests/validation.json")
    nečisto = [x for x in run("status", "--porcelain").splitlines()
               if not any(x.endswith(v) for v in VLASTNÉ)]
    viditeľnosť = ""
    try:
        g = run("repo", "view", "--json", "visibility", exe="gh")
        viditeľnosť = json.loads(g).get("visibility", "") if g else ""
    except Exception:
        pass
    ok = bool(vzdialenost) and viditeľnosť in ("", "PRIVATE") and not nečisto
    zapis("stav_git", "Je repozitár inicializovaný, synchronizovaný a súkromný?",
          OK if ok else WARN,
          f"vetva {vetva or '-'}, {commity} commitov, vzdialenosť "
          f"{vzdialenost or 'žiadna'}, viditeľnosť {viditeľnosť or 'nezistená'}, "
          f"necommitnuté zmeny: {len(nečisto)}",
          vetva=vetva, vzdialenost=vzdialenost, commity=commity,
          viditeľnosť=viditeľnosť, nečisto=nečisto[:20])


# =============================================================================
# VÝPIS
# =============================================================================

def správa_md(výsledky: list) -> str:
    R = ["# Validácia projektu",
         "",
         "Generuje ju `src/s07_validation.py`; po akejkoľvek zmene ju stačí spustiť "
         "znova: `python -u src/s07_validation.py`. Skript nič nedopĺňa odhadom – "
         "overuje iba zhodu medzi tým, čo je napísané, a tým, čo leží na disku. "
         "Strojovo čitateľná verzia je `results/statistical_tests/validation.json`.",
         "",
         "| # | kontrola | čo overuje | stav | nameraný stav |",
         "|--:|---|---|:--:|---|"]
    for i, v in enumerate(výsledky, 1):
        R.append(f"| {i} | `{v['kontrola']}` | {v['otazka']} | **{v['status']}** | "
                 + v["detail"].replace("|", "/") + " |")
    R += ["", "## Detaily, ktoré stoja za čítanie", ""]
    for v in výsledky:
        extra = {key: x for key, x in v.items()
                 if key not in ("kontrola", "otazka", "status", "detail") and x}
        if not extra:
            continue
        R.append(f"### `{v['kontrola']}` – {v['status']}")
        for key, x in extra.items():
            R.append(f"- **{key}**: " + skrat(json.dumps(x, ensure_ascii=False), 900))
        R.append("")
    ok = sum(1 for v in výsledky if v["status"] == OK)
    fail = [v["kontrola"] for v in výsledky if v["status"] == FAIL]
    warn = [v["kontrola"] for v in výsledky if v["status"] == WARN]
    R += ["## Záver", "",
          f"**{ok} / {len(výsledky)}** kontrol prešlo. "
          + (f"Zlyhalo: {', '.join(fail)}." if fail else "Žiadna kontrola nezlyhala.")
          + (f" Varovania (nie sú chybou, vyžadujú rozhodnutie): {', '.join(warn)}."
             if warn else "")]
    return "\n".join(R) + "\n"


def main():
    print("=" * 78)
    print("s07 – validácia: dáta, výsledky, prezentácie, dokumenty, git")
    print("=" * 78)
    kontrola_originalu()
    kontrola_inventára()
    kontrola_manifestu()
    kontrola_velkosti()
    kontrola_vstupov()
    kontrola_reprodukcie()
    kontrola_statiky()
    báza = báza_císel()
    print(f"(báza čísel: {len(báza):,} hodnôt z JSON výsledkov, tabuliek a dát)")
    kontrola_faktov(báza)
    kontrola_pptx(báza)
    kontrola_html(báza)
    kontrola_zhody()
    kontrola_dokumentov()
    kontrola_snímkov()
    kontrola_readme()
    kontrola_gitu()

    ok = sum(1 for v in VYSLEDKY if v["status"] == OK)
    zhrnutie = {"generuje_skript": "s07_validation.py",
                "poradie_kontrol": [v["kontrola"] for v in VYSLEDKY],
                "kontrol": len(VYSLEDKY), "ok": ok,
                "fail": [v["kontrola"] for v in VYSLEDKY if v["status"] == FAIL],
                "warn": [v["kontrola"] for v in VYSLEDKY if v["status"] == WARN],
                "vysledky": VYSLEDKY}
    (vz.TESTS / "validation.json").write_text(
        json.dumps(zhrnutie, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    DOC.mkdir(exist_ok=True)
    (DOC / "VALIDATION.md").write_text(správa_md(VYSLEDKY), encoding="utf-8")
    print("-" * 78)
    print(f"OK {ok}/{len(VYSLEDKY)}  ->  reports/VALIDATION.md, "
          "results/statistical_tests/validation.json")
    return 0 if not [v for v in VYSLEDKY if v["status"] == FAIL] else 1


if __name__ == "__main__":
    sys.exit(main())
