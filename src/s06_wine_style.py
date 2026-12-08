"""S06 – Môže byť zhluk „suché / polosuché / sladké“ víno? (Fáza 5)

Právny rámec, ktorý OVERUJEME (nie predpokladáme):
  Nariadenie Komisie (EÚ) 2019/33, príloha VII, časť D – výrazy týkajúce sa
  obsahu cukru (tiché vína):
    suché (dry)           : cukor < 4 g/L
                            ALBO < 9 g/L, ak celkové kyseliny (ako kyselina vinná)
                            sú ≥ 2 g/L a ich rozdiel od cukru nepresahuje 2 g/L
    polosuché (medium dry): cukor < 12 g/L
                            ALBO < 18 g/L za rovnakej podmienky s rozdielom ≤ 10 g/L
    polosladké (medium sweet): cukor < 45 g/L (resp. < 54 g/L pri rozdiele ≤ 18 g/L)
    sladké (sweet)        : cukor ≥ 45 g/L (resp. ≥ 54 g/L pri rozdiele ≤ 18 g/L)
  Zdroj: EUR-Lex, CELEX 32019R0033 (príloha VII časť D; ekvivalent staršieho
  nariadenia (ES) 607/2009).

Čo dáta skutočne umožňujú – podstata fázy:
  * dataset obsahuje IBA ČERVENÉ vína => interpretácia bielych vín nie je možná
  * zvyškový cukor: rozsah 0,9 – 15,5 g/L => žiadne víno v dátach sa nedostane
    ku kategórii polosladké/sladké (prah 45 g/L); ide o faktický, nie štatistický
    zaver
  * celkové kyseliny sa priamo nemerajú; aproximujeme ich súčtom netekavých
    (ako kyselina vinná) a prchavých kyselín, pričom kyselinu octovú prevádzame
    na vinný ekvivalent (1 g/L = 1,249 g/L vinného ekvivalentu z ekvivalentných
    hmotností 75,05 vs 60,05 g/eq). Nemerané jabločné a mliečne kyseliny =>
    celkové kyseliny sú podhodnotené a podmienka „rozdiel ≤ 2 g/L“ je prísna.
    Citlivosť: vyhodnocujeme s prevodným faktorom 1,249 aj 1,0.
  * chýba glycerol, extrakt aj senzorické hodnotenie sladkosti => ani pri splnení
    právnych kritérií netvrdíme „oficiálne suché víno“; používame „suchý profil“
    (dry-like profile).

Výstupy: results/tables/wine_style_*.csv,
         results/statistical_tests/wine_style.json, grafy w01–w02.
"""

from __future__ import annotations

import json
import textwrap
import warnings

import numpy as np
import pandas as pd
from scipy import stats

import wine_viz as vz
from wine_config import (
    DATA_PROCESSED, GROUP_ORDER_4, INK, INK2, MUTED, TABLES, TARGET, TESTS,
)

warnings.filterwarnings("ignore")

EU_ZDROJ = ("Nariadenie Komisie (EÚ) 2019/33, príloha VII časť D "
            "(CELEX 32019R0033); ekvivalent: nariadenie (ES) 607/2009")
PREVOD_KYSELIN = 75.05 / 60.05          # g/L kyseliny octovej -> vinný ekvivalent
KAT_SUCHE = "suché (dry)"
KAT_POLOSUCHE = "polosuché (medium dry)"
KAT_POLOSLADKE = "polosladké (medium sweet)"
KAT_SLADKE = "sladké (sweet)"


def j(x):
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    return x


def pridaj_promenne(d: pd.DataFrame, faktor: float = PREVOD_KYSELIN) -> pd.DataFrame:
    """Odvodené veličiny, ktoré kritériá EÚ vyžadujú (len z meraných znakov)."""
    x = d.copy()
    x["celkove_kyseliny"] = x["fixedAcidity"] + faktor * x["volatileAcidity"]
    x["rozdiel_kyseliny_cukor"] = x["celkove_kyseliny"] - x["residualSugar"]
    return x


def eu_kategoria(cukor: pd.Series, kyseliny: pd.Series, diff: pd.Series) -> pd.Series:
    """Právny výraz pre každé víno – postupnosť pravidiel od najšpecifiknejšieho.

    Podmienky 2 a 4 sú „výnimky s kyselinami“: povolia vyšší cukor, ak víno
    obsahuje dostatok kyselín (> Rozdiel kyselín a cukru je malý).
    """
    S, A, D = cukor.to_numpy(), kyseliny.to_numpy(), diff.to_numpy()
    vysla = np.select(
        [S < 4,
         (S < 9) & (A >= 2) & (D <= 2),
         S < 12,
         (S < 18) & (A >= 2) & (D <= 10),
         S < 45,
         (S < 54) & (D <= 18)],
        [KAT_SUCHE, KAT_SUCHE, KAT_POLOSUCHE, KAT_POLOSUCHE, KAT_POLOSLADKE, KAT_POLOSLADKE],
        default=KAT_SLADKE)
    return pd.Series(vysla, index=cukor.index)


def kontrola_kriterii(d: pd.DataFrame) -> pd.DataFrame:
    """Čo kritériá vyžadujú, čo v dátach je a čo z toho teda dôsleduje."""
    return pd.DataFrame([
        {"pozadovaná_velicina": "zvyškový cukor (g/L, invertový cukor)",
         "v_dátach": "residualSugar (g/L)", "prítomné": "áno",
         "rozsah": f"{d['residualSugar'].min():.2f} – {d['residualSugar'].max():.2f} g/L",
         "dôsledok": "najvyššia hodnota je 3× nižšia ako prah polosladkého vína "
                     "(45 g/L) – kategórie sladkých a polosladkých vín sa v nich nedajú skúmať"},
        {"pozadovaná_velicina": "celkové kyseliny (g/L, ako kyselina vinná)",
         "v_dátach": "fixedAcidity (vinné) + volatileAcidity (octové)",
         "prítomné": "čiastočne (aproximácia)",
         "rozsah": f"{(d['fixedAcidity'] + PREVOD_KYSELIN * d['volatileAcidity']).median():.2f} g/L medián",
         "dôsledok": "jabločné a mliečne kyseliny sa nemerajú => celkové kyseliny "
                     "podhodnotené, podmienka „rozdiel ≤ 2 g/L“ je prísna"},
        {"pozadovaná_velicina": "glycerol a extrakt (plnosť, vnímaná sladkosť)",
         "v_dátach": None, "prítomné": "nie", "rozsah": None,
         "dôsledok": "vnímanú sladkosť nemožno odvodiť iba z cukru"},
        {"pozadovaná_velicina": "senzorické hodnotenie sladkosti, typ/odroda vína",
         "v_dátach": None, "prítomné": "nie", "rozsah": None,
         "dôsledok": "oficiálne označenie štýlu nemožno potvrdiť inak než chemickým "
                     "odhadom – preto prívlastok „profil“"},
        {"pozadovaná_velicina": "farebný typ vína (biele × červené)",
         "v_dátach": "súbor obsahuje iba červené vína", "prítomné": "len červené",
         "rozsah": None,
         "dôsledok": "interpretácia bielych vín nie je možná – chýbajú údaje"},
    ])


STYLE_COLS = ["residualSugar", "fixedAcidity", "volatileAcidity", "celkove_kyseliny",
              "alcohol", "density", "pH", "citricAcid", "chlorides", "sulphates"]


def popisy_zhlukov(data: pd.DataFrame, labels) -> dict:
    """Krátky popis zhluku z mediánov – pre alternatívne voľby k, ktoré nemajú
    popis v clustering.json (ten má len primárne riešenie)."""
    x = data.copy()
    x["zhluk"] = labels
    med = x.groupby("zhluk")[["alcohol", "volatileAcidity", "sulphates",
                              "residualSugar"]].median()
    return {int(c): (f"alkohol {med.loc[c, 'alcohol']:.1f} % obj. · prchavé kyseliny "
                     f"{med.loc[c, 'volatileAcidity']:.2f} g/L · sírany "
                     f"{med.loc[c, 'sulphates']:.2f} g/L") for c in med.index}


def interpret_clusters(data: pd.DataFrame, labels, popisy: dict):
    """Interpretačná tabela (Cluster | profil | kvalita | možný štýl).

    Kvalitu počítame z rovnakých dát, ale až tu – fáza 5 je interpretačná.
    """
    x = data.copy()
    x["zhluk"] = labels
    med = x.groupby("zhluk")[STYLE_COLS].median().round(3)
    popisy = {int(kk): vv for kk, vv in popisy.items()}   # clustering.json má kľúče ako reťazce
    rad = []
    for c in sorted(med.index):
        s = x[x["zhluk"] == c]
        kg = s["eu_kategoria"].value_counts(normalize=True)
        qm = 100 * s["skupina_kvality"].value_counts(normalize=True)
        med_c = float(s["residualSugar"].median())
        # slovné spojenie o tele vína vychádza z ALKOHOLU a hustoty, nie z cukru
        tel = ("plné/ťažké" if s["alcohol"].median() >= 11.5 else
               "stredne telové" if s["alcohol"].median() >= 10.4 else "ľahké")
        rad.append({
            "zhluk": int(c),
            "n": int(len(s)),
            "chemicky_profil": popisy.get(int(c), ""),
            "cukor_medián": round(med_c, 2),
            "cukor_max": round(float(s["residualSugar"].max()), 2),
            "kyseliny_celkove_medián": round(float(med.loc[c, "celkove_kyseliny"]), 2),
            "alkohol_medián": round(float(med.loc[c, "alcohol"]), 2),
            "hustota_medián": round(float(med.loc[c, "density"]), 4),
            "eu_podiel_suche_pct": round(100 * float(kg.get(KAT_SUCHE, 0)), 1),
            "eu_podiel_polosuche_pct": round(100 * float(kg.get(KAT_POLOSUCHE, 0)), 1),
            "eu_podiel_sladsie_pct": round(100 * float(kg.get(KAT_POLOSLADKE, 0)
                                                        + kg.get(KAT_SLADKE, 0)), 1),
            "kvalita_distribucia": (
                f"Nízka {qm.get(GROUP_ORDER_4[0], 0):.0f} % · "
                f"Str. nízka {qm.get(GROUP_ORDER_4[1], 0):.0f} % · "
                f"Str. vysoká {qm.get(GROUP_ORDER_4[2], 0):.0f} % · "
                f"Vysoká {qm.get(GROUP_ORDER_4[3], 0):.0f} % "
                f"(medián {s[TARGET].median():.1f})"),
            "možný_štýl": f"suchý profil ({tel})" if med_c < 9 else "polosuchý profil",
            "status_tvrdenia": "odvodené od chemických kritérií EÚ – nie oficiálne "
                               "označenie (chýba glycerol, extrakt a senzorika)",
        })
    return pd.DataFrame(rad), med


def main():
    imp = pd.read_csv(DATA_PROCESSED / "wine_main.csv")
    lab = np.load(DATA_PROCESSED / "cluster_labels.npy")
    clu = json.loads((TESTS / "clustering.json").read_text(encoding="utf-8"))
    k = int(clu["k_vybrane"])
    d = imp.copy()
    d["zhluk"] = lab

    # 1) kontrola, či dáta vôbec obsahujú to, čo kritériá vyžadujú -------------
    kriteria = kontrola_kriterii(d)
    kriteria.to_csv(TABLES / "wine_style_criteria_check.csv", index=False,
                    encoding="utf-8-sig")

    # 2) právna klasifikácia každého vína + citlivosť na prevod kyselín --------
    vysledky, primarna = {}, None
    for faktor, scenar in [(PREVOD_KYSELIN, "prevod_1_249_primarny"), (1.0, "prevod_1_0")]:
        x = pridaj_promenne(d, faktor=faktor)
        x["eu_kategoria"] = eu_kategoria(x["residualSugar"], x["celkove_kyseliny"],
                                        x["rozdiel_kyseliny_cukor"])
        vysledky[scenar] = {kk: int(vv) for kk, vv in x["eu_kategoria"].value_counts().items()}
        if faktor == PREVOD_KYSELIN:
            primarna = x
    citl = pd.DataFrame(vysledky).T.fillna(0).astype(int)
    citl.to_csv(TABLES / "wine_style_eu_sensitivity.csv", encoding="utf-8-sig")
    print("== Rozdelenie podľa kritérií EÚ ==")
    print(citl.to_string())

    primarna[["zhluk", "residualSugar", "fixedAcidity", "volatileAcidity",
              "celkove_kyseliny", "rozdiel_kyseliny_cukor", "alcohol", "density",
              "eu_kategoria", "skupina_kvality"]].round(3).to_csv(
        TABLES / "wine_style_per_wine.csv", index=False, encoding="utf-8-sig")

    # 3) interpretačná tabela zhlukov -----------------------------------------
    interpret, med = interpret_clusters(primarna, lab, clu["popis_zhlukov"])
    interpret.to_csv(TABLES / "wine_style_interpretation.csv", index=False,
                     encoding="utf-8-sig")
    print("\n== Interpretácia zhlukov ako vínnych štýlov ==")
    print(interpret[["zhluk", "n", "cukor_medián", "cukor_max", "kyseliny_celkove_medián",
                     "alkohol_medián", "eu_podiel_suche_pct", "možný_štýl"]].to_string(index=False))

    # 3b) rovnaká interpretácia pre alternatívne k (k = 2 nie je autorita) -----
    interpret_k = {}
    for kk in (3, 4):
        f_k = DATA_PROCESSED / f"cluster_labels_k{kk}.npy"
        if not f_k.exists():
            continue
        lab_k = np.load(f_k)
        it_k, _ = interpret_clusters(primarna, lab_k, popisy_zhlukov(primarna, lab_k))
        it_k.to_csv(TABLES / f"wine_style_interpretation_k{kk}.csv", index=False,
                    encoding="utf-8-sig")
        interpret_k[f"k_{kk}"] = it_k.to_dict(orient="records")
        print(f"\n-- alternatíva k = {kk} --")
        print(it_k[["zhluk", "n", "cukor_medián", "alkohol_medián",
                    "možný_štýl"]].to_string(index=False))

    # 4) zhrnutie pre správy a prezentáciu ------------------------------------
    kw = stats.kruskal(*[primarna.loc[primarna["zhluk"] == c, "residualSugar"].to_numpy()
                        for c in sorted(med.index)])
    rho = stats.spearmanr(primarna["residualSugar"], primarna[TARGET])
    M = {
        "pravny_ramc": EU_ZDROJ,
        "dostupne_vina": "len červené vína – biele vína v dátach nie sú, ich "
                         "interpretácia by bola voľná",
        "n": int(len(primarna)),
        "cukor_rozsah": [round(float(primarna["residualSugar"].min()), 2),
                         round(float(primarna["residualSugar"].max()), 2)],
        "cukor_kvartily": {f"p{q}": round(float(primarna["residualSugar"].quantile(q / 100)), 2)
                           for q in (50, 75, 90, 95, 99, 100)},
        "pod_prahom_45g_l_pct": round(100 * float((primarna["residualSugar"] < 45).mean()), 2),
        "eu_rozdelenie": {kk: int(vv) for kk, vv in
                          primarna["eu_kategoria"].value_counts().items()},
        "eu_rozdelenie_pct": {kk: round(100 * float(vv / len(primarna)), 2) for kk, vv in
                              primarna["eu_kategoria"].value_counts().items()},
        "citlivost_prevod_kyselin": vysledky,
        "cukr_kruskal_zhluky": {"H": round(float(kw.statistic), 3), "p": float(kw.pvalue)},
        "cukr_spearman_kvalita": {"rho": round(float(rho[0]), 4), "p": float(rho[1])},
        "zavery": [
            "Všetky vína v dátach padajú do pásma suché/polosuché; prah polosladkého "
            "vína (45 g/L) nedosahuje ani jedno víno, takže sladkosť v týchto dátach "
            "nie je predmetom skúmania.",
            "Medzi zhlukmi sa cukor takmer nelíši (Kruskal–Wallis p = "
            f"{kw.pvalue:.3f}) – osou rozdielnosti je alkohol, prchavé kyseliny a sírany.",
            "Oficiálne označenie štýlu nie je tvrdením projektu: chýbajú glycerol, "
            "extrakt a senzorické hodnotenie sladkosti, ktoré sú pri vnímaní sladkosti "
            "rozhodujúce.",
            "Biele vína v dátach nie sú – akákoľvek interpretácia „suché biele víno“ "
            "by bola voľná, nie odvodená z dát.",
        ],
        "interpretacia": interpret.to_dict(orient="records"),
        "interpretacia_k_senzitivita": interpret_k,
        "kontrola_kriterii": kriteria.to_dict(orient="records"),
    }

    fig_eu_map(primarna, med, M)
    fig_style_cards(interpret, med)
    vz.save_manifest("s06_wine_style.py")
    (TESTS / "wine_style.json").write_text(
        json.dumps(M, indent=1, ensure_ascii=False, default=j), encoding="utf-8")
    print(f"\nS06 hotový → {TESTS / 'wine_style.json'}")
    return M


# =============================================================================
# GRAFY w01 – w02
# =============================================================================

def fig_eu_map(d: pd.DataFrame, med: pd.DataFrame, M: dict):
    """Cukor vs. celkové kyseliny s hranicami podľa prílohy VII časti D EÚ."""
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9.4, 6.4))
    ax.scatter(d["residualSugar"], d["celkove_kyseliny"], s=13, c="#c9a7ad",
               alpha=0.5, edgecolors="none", label=f"vína (n = {len(d)})")
    for x, ls, lw in [(4, "-", 1.5), (9, "--", 1.0), (12, "-", 1.5), (18, "--", 1.0)]:
        ax.axvline(x, color=vz.CAT[0] if x in (4, 9) else vz.CAT[2], ls=ls, lw=lw)
    xx = np.linspace(0, 20, 50)
    ax.plot(xx, xx + 2, color=vz.CAT[0], lw=1.0, ls=":")
    ax.plot(xx, xx + 10, color=vz.CAT[2], lw=1.0, ls=":")
    for c in sorted(med.index):
        ax.scatter([med.loc[c, "residualSugar"]], [med.loc[c, "celkove_kyseliny"]],
                   s=200, marker="X", c=vz.CAT[(c - 1) % 4], edgecolors=INK,
                   linewidths=1.1, zorder=6)
        ax.annotate(f"zlupek {c}", (med.loc[c, "residualSugar"], med.loc[c, "celkove_kyseliny"]),
                    textcoords="offset points", xytext=(11, 7), fontsize=9.2, color=INK)
    ax.set_xlim(0, 20)
    ax.set_ylim(2, 14)
    ax.set_xlabel("zvyškový cukor (g/L)")
    ax.set_ylabel("celkové kyseliny – aproximácia (g/L, ako kyselina vinná)")
    ax.legend(loc="lower left", fontsize=8.8)     # vľavo dole: dáta tam nezasahujú
    for x, txt in [(4, "suché: < 4 g/L"), (9, "alebo < 9 g/L pri rozdiele ≤ 2"),
                   (12, "polosuché: < 12 g/L"), (18, "alebo < 18 g/L pri rozdiele ≤ 10")]:
        ax.text(x + 0.18, 13.6 if "alebo" not in txt else 12.5, txt, fontsize=7.8,
                color=vz.CAT[0] if x in (4, 9) else vz.CAT[2], va="top")
    ax.text(0.985, 0.045,
            f"prah polosladkého vína je 45 g/L – os x končí na 20 g/L, "
            f"lebo maximum dát je {d['residualSugar'].max():.1f} g/L\n"
            f"spodná časť je prázdna: najnižšie aproximované celkové kyseliny sú "
            f"{float(d['celkove_kyseliny'].min()):.1f} g/L",
            transform=ax.transAxes, ha="right", fontsize=8.4, color=INK2)
    ax.grid(alpha=0.4)
    M["cukor_max_g_l"] = round(float(d["residualSugar"].max()), 2)
    vz.finish(fig, "w01_eu_sugar_acidity_map.png",
              "Všetky vína ležia v pásme „suché / polosuché“ – o sladkých vínoch "
              "dáta rozhodovať nemôžu",
              f"cukor {d['residualSugar'].min():.1f} – {d['residualSugar'].max():.1f} g/L "
              f"(maximum je tretinové oproti prahu 45 g/L pre polosladké víno); "
              f"{100 * float((d['residualSugar'] < 4).mean()):.0f} % vín má cukor < 4 g/L "
              f"a {100 * float((d['residualSugar'] < 12).mean()):.0f} % < 12 g/L",
              "Fáza 5: ktorá kategória sladkosti je v týchto dátach vôbec prístupná?")


def fig_style_cards(interpret: pd.DataFrame, med: pd.DataFrame):
    """„Karta“ zhluku: cukor s prahmi EÚ + alkohol a hustota ako nositelia tela vína."""
    import matplotlib.pyplot as plt
    ks = sorted(med.index)
    k = len(ks)
    fig, axs = plt.subplots(k, 3, figsize=(11.6, 1.35 * k + 1.4),
                            gridspec_kw={"width_ratios": [1.0, 1.0, 1.5], "wspace": 0.34})
    if k == 1:
        axs = np.atleast_2d(axs)
    for i, c in enumerate(ks):
        r = interpret[interpret["zhluk"] == c].iloc[0]
        col = vz.CAT[(c - 1) % 4]
        ax = axs[i, 0]
        ax.barh([0], [r["cukor_medián"]], color=col, height=0.5)
        for x in (4, 9, 12, 18):
            ax.axvline(x, color=MUTED, lw=0.9, ls="--")
            ax.text(x, 0.44, f"{x}", fontsize=7.0, color=INK2, ha="center")
        ax.set_xlim(0, 19)
        ax.set_ylim(-0.6, 0.6)
        ax.set_yticks([])
        ax.text(r["cukor_medián"] + 0.4, 0, f"{r['cukor_medián']:.1f} g/L", va="center",
                fontsize=8.6, color=INK)
        ax.grid(axis="y", visible=False)
        if i == 0:
            ax.set_title("cukor (g/L)\nčiarkovane = prahy EÚ", fontsize=9.4)

        ax = axs[i, 1]
        ax.barh([0], [r["alkohol_medián"] - 8], left=8, color=col, height=0.5)
        ax.set_xlim(8, 15.5)
        ax.set_ylim(-0.6, 0.6)
        ax.set_yticks([])
        ax.text(r["alkohol_medián"] + 0.15, 0, f"{r['alkohol_medián']:.1f} % obj.",
                va="center", fontsize=8.6, color=INK)
        ax.grid(axis="y", visible=False)
        if i == 0:
            ax.set_title("alkohol (% obj.)\nnositeľ tela vína", fontsize=9.4)

        ax = axs[i, 2]
        ax.axis("off")
        ax.text(0.0, 0.74, f"zlupek {c} · {r['možný_štýl']}", fontsize=9.8,
                fontweight="bold", color=INK, va="center")
        # profil sa láme na riadky, nie je orezaný na pevný počet znakov
        profil = textwrap.fill(str(r["chemicky_profil"]), width=62)
        ax.text(0.0, 0.22, f"kvalita: {textwrap.fill(str(r['kvalita_distribucia']), 62)}\n"
                f"profil: {profil}", fontsize=7.8, color=INK2, va="center")
        if i == 0:
            ax.set_title("profil, kvalita a možný štýl", fontsize=9.6)
    for ax in axs[-1, :2]:
        ax.set_xlabel("")
    vz.finish(fig, "w02_style_cards.png",
              "Žiadny zhluk nie je sladký: líšia sa telom (alkohol) a kyselosťou, nie cukrom",
              "mediány cukru: " + ", ".join(f"zlupek {int(r['zhluk'])} {r['cukor_medián']:.1f} g/L"
                                            for _, r in interpret.iterrows())
              + "; prahy EÚ: suché < 4 g/L (alebo < 9 s kyselinami), polosuché < 12 g/L",
              "Fáza 5: čím teda zhluky chutia odlíšené, ak nie sladkosťou?")


if __name__ == "__main__":
    main()
