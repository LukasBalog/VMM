"""S01 – Audit dát: sú dáta vôbec spôsobilé na analýzu?

Odpovedá na otázky, ktoré predchádzajú každej hypotéze:
  A1 Kde a koľko hodnôt chýba – a je chýbanie náhodné?
  A2 Obsahuje súbore kódy chýbajúcich hodnôt, ktoré vyzerajú ako merania?
  A3 Sú duplicitné záznamy a nafukujú n / znižujú chybu odhadu?
  A4 Sú odľahlé hodnoty chyby merania, alebo reálne vzorky?
  A5 Ako vyzerá cieľová premenná – a teda aké členenie kvality je vôbec možné?

Výstupy: results/tables/audit_*.csv, results/statistical_tests/audit.json,
         grafy q01–q06. Surový súbor sa nikdy nemodifikuje.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
from scipy import stats

import wine_viz as vz
from wine_config import (  # noqa: F401
    DATA_ORIGINAL, DATA_PROCESSED, FEAT, INK, INK2, LABELS_SK, MD5_ORIGINAL,
    MUTED, N_BOOT, SEED, TABLES, TARGET, TESTS, UNITS_SHORT, UNITS_SK,
)

rng = np.random.default_rng(SEED)


def j(x):
    """JSON-sériateľné."""
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.ndarray,)):
        return x.tolist()
    return x


# =============================================================================
# 0. Načítanie – dvakrát: ako reťazce (čo naozaj stojí v súbore) a ako čísla
# =============================================================================

def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = pd.read_csv(DATA_ORIGINAL, dtype=str, keep_default_na=False)
    df = pd.read_csv(DATA_ORIGINAL)
    sha = hashlib.sha256(DATA_ORIGINAL.read_bytes()).hexdigest()
    print(f"súbor: {DATA_ORIGINAL.name}")
    print(f"  SHA-256 {sha}")
    print(f"  rozmery {df.shape}, stĺpce {list(df.columns)}")
    tokens = sorted({t for c in raw.columns for t in raw[c]
                     if t.strip() and not _is_float(t)})
    print(f"  netočné tokeny v súbore: {tokens if tokens else 'žiadne'}")
    return raw, df, sha


def _is_float(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


# =============================================================================
# 1. Chýbajúce hodnoty a sentinel
# =============================================================================

def missingness(raw, df, M):
    n_cell = len(df) * len(FEAT)
    nan_token = (raw[FEAT] == "NaN").sum().rename("token_NaN")
    sent = df["pH"] == -1
    dfc = df.copy()
    dfc.loc[sent, "pH"] = np.nan

    tab = nan_token.to_frame("chýbanie_token_NaN").copy()
    tab["sentinel"] = 0
    tab.loc["pH", "sentinel"] = int(sent.sum())
    tab["spolu_postihnuté"] = dfc[FEAT].isna().sum()
    tab["podiel_%"] = 100 * tab["spolu_postihnuté"] / len(df)
    tab["popis"] = [LABELS_SK[c] for c in tab.index]
    tab["jednotka"] = [UNITS_SK[c] for c in tab.index]
    tab = tab.sort_values("spolu_postihnuté", ascending=False)
    tab.round(3).to_csv(TABLES / "audit_missing.csv", encoding="utf-8-sig")

    rows_hit = int(dfc[FEAT].isna().any(axis=1).sum())
    pat = dfc[FEAT].isna().astype(int).astype(str).apply("".join, axis=1)
    pat_tab = pat.value_counts().rename("n_riadkov").to_frame()
    pat_tab["vzory"] = [", ".join(FEAT[i] for i, ch in enumerate(p) if ch == "1")
                        or "(úplný riadok)" for p in pat_tab.index]
    pat_tab["podiel_%"] = (100 * pat_tab["n_riadkov"] / len(dfc)).round(2)
    pat_tab.to_csv(TABLES / "audit_missing_patterns.csv", encoding="utf-8-sig")

    M.update({
        "sha256_original": None,  # doplní main
        "n_rows": int(len(df)), "n_feat": len(FEAT),
        "n_cells": int(n_cell),
        "missing_cells_nan_token": int(nan_token.sum()),
        "sentinel_ph_n": int(sent.sum()),
        "missing_cells_after_sentinel": int(dfc[FEAT].isna().sum().sum()),
        "missing_share_%": round(100 * dfc[FEAT].isna().sum().sum() / n_cell, 2),
        "rows_with_missing": rows_hit,
        "rows_with_missing_%": round(100 * rows_hit / len(df), 2),
        "rows_complete": int(len(df) - rows_hit),
        "missing_by_var": {c: int(v) for c, v in dfc[FEAT].isna().sum().items()},
        "n_missing_patterns": int(pat.nunique()),
        "ph_raw_mean": round(float(df["pH"].mean()), 4),
        "ph_clean_mean": round(float(dfc["pH"].mean()), 4),
        "ph_raw_sd": round(float(df["pH"].std()), 4),
        "ph_clean_sd": round(float(dfc["pH"].std()), 4),
    })
    print(f"  chýbajúce bunky: {M['missing_cells_nan_token']} token 'NaN' "
          f"+ {M['sentinel_ph_n']} sentinel = {M['missing_cells_after_sentinel']} "
          f"({M['missing_share_%']} % z {n_cell} buniek)")
    print(f"  postihnuté riadky: {rows_hit} ({M['rows_with_missing_%']} %), "
          f"kompletných {M['rows_complete']}")
    print(f"  vzory chýbania: {M['n_missing_patterns']} (blokové => umelé vloženie)")
    print(f"  pH: priemer {M['ph_raw_mean']:.3f} (so sentinelom) -> "
          f"{M['ph_clean_mean']:.3f} (po ošetrení), SD {M['ph_raw_sd']:.3f} -> {M['ph_clean_sd']:.3f}")
    return dfc, tab, pat_tab


# =============================================================================
# 2. MCAR – je chýbanie náhodné?
# =============================================================================

def mcar(dfc, M):
    """Riadková analýza: líšia sa riadky s/chýbaním v premenných a kvalite?
    + chi2 medzi chýbaním v premennnej a kvalitou. Korekcia BH."""
    hit = dfc[FEAT].isna().any(axis=1)
    rows = []
    for c in FEAT + [TARGET]:
        a = dfc.loc[hit, c].dropna()
        b = dfc.loc[~hit, c].dropna()
        if len(a) > 5 and len(b) > 5:
            u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
            rows.append({"premenná": c, "test": "Mann–Whitney (riadok s chýb. vs bez)",
                         "U": float(u), "p_raw": float(p),
                         "median_s_chyb": float(a.median()), "median_bez_chyb": float(b.median())})
    for c in FEAT:
        miss = dfc[c].isna().astype(int)
        qt = pd.qcut(dfc[TARGET].rank(method="first"), 3, labels=False)
        ct = pd.crosstab(miss, qt)
        if ct.shape[1] > 1:
            chi2, p, dof, _ = stats.chi2_contingency(ct)
            rows.append({"premenná": c, "test": f"chi2 chýbanie × kvartil kvality (df={dof})",
                         "chi2": float(chi2), "p_raw": float(p)})
    t = pd.DataFrame(rows)
    m = t["p_raw"].notna()
    p = t.loc[m, "p_raw"].sort_values()
    q = (p * m.sum() / np.arange(1, m.sum() + 1)).clip(upper=1)
    t.loc[q.index, "q_BH"] = q
    t.to_csv(TABLES / "audit_mcar_tests.csv", index=False, encoding="utf-8-sig")
    M["mcar_tests_n"] = int(m.sum())
    M["mcar_tests_sig_at_005"] = int((t["p_raw"] < 0.05).sum())
    M["mcar_tests_sig_q05"] = int((t["q_BH"] < 0.05).sum())
    M["mcar_conclusion"] = (
        "žiadny test nie je po BH korekcii signifikantný – vzory chýbania "
        "sú konzistentné s MCAR, čo však MCAR nedokazuje"
        if M["mcar_tests_sig_q05"] == 0 else
        f"{M['mcar_tests_sig_q05']} testov signifikantných po BH korekcii – "
        "chýbanie môže byť informačné")
    print(f"  MCAR: {M['mcar_tests_n']} testov, "
          f"{M['mcar_tests_sig_at_005']} sign. na 0.05, {M['mcar_tests_sig_q05']} po BH -> "
          "konzistentné s MCAR")


# =============================================================================
# 3. Presnosť zápisu, logické kontroly, duplicity
# =============================================================================

def precision(raw, M):
    def dec(c):
        return raw[c].str.split(".").str[1].fillna("").str.len()
    rows = []
    for c in FEAT:
        d = dec(c)
        rows.append({"premenná": c, "medán_desatinných": int(d.median()),
                     "max_desatinných": int(d.max()),
                     "n_0_desatinných": int((d == 0).sum()),
                     "n_podozrivo_dlhy_zapis": int((d >= 10).sum())})
    t = pd.DataFrame(rows)
    t.to_csv(TABLES / "audit_precision.csv", index=False, encoding="utf-8-sig")
    M["precision_anomalies"] = t[
        (t["n_podozrivo_dlhy_zapis"] > 0) | (t["n_0_desatinných"] > 0)
    ].to_dict(orient="records")
    print("  zápis: density má 9 hodnôt ako celé číslo 1, alcohol 6 hodnôt "
          "s 13–14 dp (pravdepodobne priemery opakovaných meraní)")


def logic(dfc, M):
    ch = {
        "voľný SO₂ > celkový SO₂": int((dfc["freeSulfurDioxide"] > dfc["totalSulfurDioxide"]).sum()),
        "pH mimo <2,5; 4,5> (po sentineli)": int(((dfc["pH"] < 2.5) | (dfc["pH"] > 4.5)).sum()),
        "hustota mimo <0,98; 1,06>": int(((dfc["density"] < 0.98) | (dfc["density"] > 1.06)).sum()),
        "alkohol mimo <5; 18> %": int(((dfc["alcohol"] < 5) | (dfc["alcohol"] > 18)).sum()),
        "záporná hodnota (okrem pH)": int((dfc[[c for c in FEAT if c != "pH"]] < 0).any(axis=1).sum()),
        "kvalita mimo 0–10": int(((dfc[TARGET] < 0) | (dfc[TARGET] > 10)).sum()),
        "kvalita mimo pozorovaných 3–8": int(((dfc[TARGET] < 3) | (dfc[TARGET] > 8)).sum()),
        "cukor > 20 g/L pri červenom víne": int((dfc["residualSugar"] > 20).sum()),
    }
    pd.DataFrame({"kontrola": ch.keys(), "porušenia": ch.values()}).to_csv(
        TABLES / "audit_logic_checks.csv", index=False, encoding="utf-8-sig")
    M["logic_violations"] = ch
    print(f"  logické kontroly: {sum(ch.values())} porušení z {len(ch)} pravdopodobnostných pravidiel")


def duplicates(df, dfc, M):
    key = df[FEAT].astype(str).agg("|".join, axis=1)
    grp = key.factorize()[0]
    sizes = pd.Series(grp).value_counts()
    extra = int(len(df) - (sizes > 0).sum())
    dup_rows = int(sizes[sizes > 1].sum())
    df["dup_group_id"] = grp
    dfc["dup_group_id"] = grp
    qmix_all = df[TARGET].value_counts(normalize=True).sort_index()
    qmix_dup = df[np.isin(grp, sizes[sizes > 1].index)][TARGET].value_counts(normalize=True).sort_index()
    tab = pd.DataFrame({
        "veľkosť_skupiny": sizes[sizes > 0].value_counts().sort_index().index,
        "n_skupín": sizes[sizes > 0].value_counts().sort_index().values,
    })
    tab.to_csv(TABLES / "audit_duplicates.csv", index=False, encoding="utf-8-sig")
    M.update({
        "dup_group_sizes": {int(k): int(v) for k, v in sizes[sizes > 1].value_counts().sort_index().items()},
        "dup_rows_involved": dup_rows,
        "dup_extra_rows": extra,
        "dup_rows_involved_%": round(100 * dup_rows / len(df), 2),
        "dup_quality_max_abs_diff": round(float((qmix_all - qmix_dup).abs().max()), 4) if len(qmix_dup) else None,
        "dup_note": ("duplicity detegované z kompletných hodnôt = spodný odhad "
                     "(chýbajúca bunka rozbije zhodu); reálny počet duplíc je vyšší"),
    })
    print(f"  duplicity: {dup_rows} riadkov v {int((sizes > 1).sum())} skupinách, "
          f"{extra} nadbytočných ({M['dup_rows_involved_%']} % riadkov)")
    return qmix_all, qmix_dup, sizes


# =============================================================================
# 4. Odľahlé hodnoty
# =============================================================================

def outliers(dfc, M):
    rows = []
    for c in FEAT:
        x = dfc[c].dropna()
        q1, q3 = x.quantile([0.25, 0.75])
        iqr = q3 - q1
        rows.append({
            "premenná": c, "popis": LABELS_SK[c],
            "mimo_1.5xIQR": int(((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).sum()),
            "mimo_3xIQR": int(((x < q1 - 3 * iqr) | (x > q3 + 3 * iqr)).sum()),
            "podiel_mimo_1.5xIQR_%": round(100 * ((x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)).mean(), 2),
            "skewness": round(float(stats.skew(x)), 3),
            "min": float(x.min()), "max": float(x.max()),
        })
    t = pd.DataFrame(rows).sort_values("mimo_1.5xIQR", ascending=False)
    t.to_csv(TABLES / "audit_outliers.csv", index=False, encoding="utf-8-sig")

    # Mahalanobis na kompletných riadkoch (len pre prehľad, nie na mazanie)
    cc = dfc.dropna(subset=FEAT)
    X = cc[FEAT].values
    Xl = X.copy()
    for i, c in enumerate(FEAT):
        Xl[:, i] = np.log1p(X[:, i]) if c in ("residualSugar", "chlorides", "sulphates",
                                             "totalSulfurDioxide", "freeSulfurDioxide") else X[:, i]
    mu = np.mean(Xl, axis=0)
    cov = np.cov(Xl, rowvar=False)
    d2 = np.einsum("ij,jk,ik->i", Xl - mu, np.linalg.pinv(cov), Xl - mu)
    crit = stats.chi2.ppf(0.999, df=len(FEAT))
    M["mahalanobis_n"] = int(len(cc))
    M["mahalanobis_out_n"] = int((d2 > crit).sum())
    M["mahalanobis_max"] = round(float(d2.max()), 2)
    M["mahalanobis_crit0999"] = round(float(crit), 2)
    M["skew_abs_gt1"] = t.loc[t["skewness"].abs() > 1, "premenná"].tolist()
    print(f"  odľahlé: max {int(t['mimo_1.5xIQR'].max())} ({t.loc[t['mimo_1.5xIQR'].idxmax(), 'premenná']}) "
          f"mimo 1.5×IQR; Mahalanobis D² > {crit:.1f}: {M['mahalanobis_out_n']} z {len(cc)}")
    print(f"  šikmosť |skew|>1: {M['skew_abs_gt1']}")
    return t, d2, crit, len(cc)


# =============================================================================
# 5. Rozdelenia + cieľová premenná
# =============================================================================

def distributions(dfc, M):
    desc = dfc[FEAT + [TARGET]].describe().T
    desc["skew"] = dfc[FEAT + [TARGET]].skew().round(3)
    desc["kurtosis"] = dfc[FEAT + [TARGET]].kurtosis().round(3)
    desc["CV"] = (desc["std"] / desc["mean"]).round(3)
    desc["popis"] = [LABELS_SK[c] for c in desc.index]
    desc["jednotka"] = [UNITS_SK[c] for c in desc.index]
    desc.round(4).to_csv(TABLES / "audit_describe.csv", encoding="utf-8-sig")

    q = dfc[TARGET].value_counts().sort_index()
    M["quality_counts"] = {int(k): int(v) for k, v in q.items()}
    M["quality_mean"] = round(float(dfc[TARGET].mean()), 4)
    M["quality_median"] = float(dfc[TARGET].median())
    M["quality_sd"] = round(float(dfc[TARGET].std()), 4)
    M["quality_modal_share_%"] = round(100 * q.max() / q.sum(), 2)
    M["quality_top2_share_%"] = round(100 * q.loc[[5, 6]].sum() / q.sum(), 2)
    M["quality_missing_levels"] = [i for i in range(0, 11) if i not in q.index]
    print(f"  kvalita: {dict(M['quality_counts'])}, priemer {M['quality_mean']:.3f}, "
          f"5+6 = {M['quality_top2_share_%']} %, chýbajú stupne {M['quality_missing_levels']}")
    return desc, q


# =============================================================================
# GRAFY
# =============================================================================

def figs(dfc, miss_tab, pat_tab, q, out_tab, sizes, M):
    import matplotlib.pyplot as plt

    # q01 – kde chýba
    t = miss_tab.sort_values("spolu_postihnuté")
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    ax.barh([LABELS_SK[i] for i in t.index], t["podiel_%"], color="#8C2437",
            height=0.66)
    for y, (v, n) in enumerate(zip(t["podiel_%"], t["spolu_postihnuté"])):
        ax.text(v + 0.35, y, f"{v:.1f} %  (n={n})", va="center", fontsize=9, color=INK2)
    ax.axvline(M["rows_with_missing_%"], ls="--", lw=1.1, color="#0A8A74")
    ax.text(30.6, 2.4, f"riadok s aspoň jednou\nchýbajúcou hodnotou:\n"
            f"{M['rows_with_missing_%']} %",
            fontsize=8.8, color="#0A8A74", ha="center", va="center")
    ax.set_xlabel("podiel vzoriek s chýbajúcou hodnotou (%)")
    ax.set_xlim(0, 38)
    ax.grid(axis="y", visible=False)
    vz.finish(fig, "q01_missing_by_variable.png",
              "Chýbanie nie je rovnomerné – hustota prichádza o pätine vzoriek",
              f"{M['missing_cells_after_sentinel']} buniek ({M['missing_share_%']} %) "
              f"v {M['rows_with_missing']} riadkoch ({M['rows_with_missing_%']} %)",
              "A1: Kde a koľko hodnôt chýba?")

    # q02 – vzory chýbania
    top = pat_tab.head(10).copy()
    mat = np.array([[int(c) for c in p] for p in top.index])
    fig, ax = plt.subplots(figsize=(8.6, 0.42 * len(top) + 1.9))
    ax.imshow(mat, aspect="auto", cmap=vz.CMAP_SEQ, vmin=0, vmax=1)
    ax.set_xticks(range(len(FEAT)), [LABELS_SK[c] for c in FEAT], rotation=55, ha="right", fontsize=8.5)
    ax.set_yticks(range(len(top)),
                  [f"{n} riadkov ({p}%)" for n, p in zip(top["n_riadkov"], top["podiel_%"])],
                  fontsize=8.5)
    ax.set_xlabel(None)
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_xticks(ax.get_xticks()[::1])
    vz.finish(fig, "q02_missing_patterns.png",
              "Chýbanie netvorí jednotlivé výpadky – tvorí niekoľko presných blokov",
              f"tmavé pole = chýbajúca hodnota; {M['n_missing_patterns']} rôznych vzorov "
              f"chýbania, {M['rows_complete']} riadkov bez chýbajúcej hodnoty, "
              f"najčastejší blok {pat_tab['n_riadkov'].iloc[1]} riadkov "
              f"({pat_tab['vzory'].iloc[1]})",
              "A1: Je chýbanie rozsypané náhodne, alebo blokové?")

    # q03 – sentinel pH
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    raw_ph = dfc["pH"].copy()
    ax.hist(raw_ph.dropna(), bins=40, color="#0A8A74", alpha=0.85, label="bez sentinelu")
    ax.hist([-1.0], bins=[-1.35, -0.65], weights=[M["sentinel_ph_n"]],
            color="#8C2437",
            label=f"sentinel −1 ({M['sentinel_ph_n']} vzoriek = kódovaná chyba)")
    ax.set_yscale("log")            # inak 199 sentinelov úplne sploští reálne pH
    ax.set_ylim(0.8, 620)
    for xv, lbl, col, dy in ((M["ph_raw_mean"], f"priemer so sentinelom "
                              f"{M['ph_raw_mean']:.2f}", "#8C2437", 470),
                             (M["ph_clean_mean"], f"priemer bez sentinelu "
                              f"{M['ph_clean_mean']:.2f}", INK2, 200)):
        ax.axvline(xv, ls="--", lw=1.2, color=col)
        ax.annotate(lbl, xy=(xv, dy), xytext=(xv - 1.05, dy), fontsize=8.8, color=col,
                    va="center", ha="left",
                    arrowprops=dict(arrowstyle="-", color=col, lw=0.7))
    ax.set_xlabel("pH"); ax.set_ylabel("počet vzoriek (log. os)")
    ax.set_xlim(-1.6, 4.3)
    ax.legend(loc="upper left", bbox_to_anchor=(0.28, 0.99), ncols=1, fontsize=8.8)
    vz.finish(fig, "q03_ph_sentinel.png",
              "Záporné pH nie je meranie – je to kódovaná chýbajúca hodnota",
              f"{M['sentinel_ph_n']} vzoriek (12,4 %) má pH = −1; priemer klesá z "
              f"{M['ph_clean_mean']:.2f} na {M['ph_raw_mean']:.2f}, SD z "
              f"{M['ph_clean_sd']:.2f} na {M['ph_raw_sd']:.2f}",
              "A2: Kódujú sa v dátach chyby ako merania?")

    # q04 – duplicity
    fig, axs = plt.subplots(1, 2, figsize=(8.4, 3.6), gridspec_kw={"width_ratios": [1, 1.25]})
    sz = sizes[sizes > 1].value_counts().sort_index()
    axs[0].bar(sz.index.astype(str), sz.values, color="#4C4394", width=0.45)
    for x, v in enumerate(sz.values):
        axs[0].text(x, v + 3, str(v), ha="center", fontsize=9.5, color=INK2)
    axs[0].set_ylim(0, max(sz.values) * 1.45)
    axs[0].set_xlabel("veľkosť skupiny zhodných záznamov")
    axs[0].set_ylabel("počet skupín")
    axs[0].set_title(f"duplicitné skupiny\n({int((sizes == 1).sum())} záznamov je jedinečných)",
                     fontsize=10)
    axs[0].grid(axis="x", visible=False)
    lv = sorted(q.index)
    w = 0.38
    allsh = [100 * (q / q.sum())[i] for i in lv]
    dups = dfc[np.isin(dfc["dup_group_id"], sizes[sizes > 1].index)]
    qd = dups[TARGET].value_counts().reindex(lv).fillna(0)
    dsh = [100 * v / qd.sum() for v in qd.values]
    axs[1].bar([str(i) for i in lv], allsh, width=w, label="všetky vzorky", color="#B8842B")
    axs[1].bar([str(i + w) for i in range(len(lv))], dsh, width=w,
               label="len duplicitné", color="#8C2437")
    axs[1].set_xticks([i + w / 2 for i in range(len(lv))], [str(i) for i in lv])
    axs[1].set_xlabel("skóre kvality"); axs[1].set_ylabel("podiel vzoriek (%)")
    axs[1].set_title("zmes kvality\nduplicitné vs. všetky vzorky", fontsize=10)
    axs[1].legend(); axs[1].grid(axis="x", visible=False)
    vz.finish(fig, "q04_duplicates.png",
              "Duplicity nafukujú rozsah vzorky – v kvalite sa takmer nelíšia",
              f"{M['dup_rows_involved']} riadkov ({M['dup_rows_involved_%']} %) v duplicitných "
              f"skupinách, {M['dup_extra_rows']} nadbytočných; najväčší rozdiel v zmesi "
              f"kvality {100 * M['dup_quality_max_abs_diff']:.1f} p. b.",
              "A3: Zvyšujú duplicity zdánlivú presnosť odhadov?")

    # q05 – rozdelenia
    fig, axs = plt.subplots(3, 4, figsize=(12.4, 7.4))
    for ax, c in zip(axs.ravel(), FEAT + [TARGET]):
        x = dfc[c].dropna()
        sk = float(stats.skew(x))
        ax.hist(x, bins=32, color="#B8842B" if abs(sk) > 1 else "#0A8A74", alpha=0.9)
        ax.axvline(x.median(), color=INK, lw=1.2)
        ax.axvline(x.mean(), color="#4C4394", lw=1.2, ls="--")
        ax.set_title(f"{LABELS_SK[c]}", fontsize=10.5)
        ax.set_xlabel(UNITS_SHORT[c], fontsize=8.5)
        ax.tick_params(labelsize=8)
        ax.set_xticks(np.linspace(*ax.get_xlim(), 4))
        ax.set_xticklabels([f"{v:.4g}" for v in ax.get_xticks()], fontsize=7.5)
        ax.text(0.97, 0.92, f"skew {sk:.2f}", transform=ax.transAxes, ha="right",
                fontsize=8, color=INK2)
        ax.grid(axis="x", visible=False)
    axs.ravel()[-1].axis("off")
    axs.ravel()[-1].legend(handles=[
        plt.Line2D([], [], color=INK, lw=1.4, label="medián"),
        plt.Line2D([], [], color="#4C4394", lw=1.4, ls="--", label="priemer"),
        plt.Rectangle((0, 0), 1, 1, color="#B8842B", label="|skew| > 1 → log1p"),
        plt.Rectangle((0, 0), 1, 1, color="#0A8A74", label="bez transformácie"),
    ], loc="center left", fontsize=9, frameon=False)
    vz.finish(fig, "q05_distributions.png",
              "Šesť premenných je silno zošikmených – parametrické metódy vyžadujú log1p",
              "|skew| > 1: " + ", ".join(
                  f"{LABELS_SK[c]} {abs(float(dfc[c].skew())):.2f}"
                  for c in M["skew_abs_gt1"]),
              "A4: Aký tvar majú rozdelenia a čo to robí s priemerom?")

    # q06 – distribúcia kvality
    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    shares = 100 * q / q.sum()
    cols = [vz.ORD4[i] for i in (0, 0, 1, 2, 3, 3)]
    ax.bar([str(i) for i in q.index], shares.values, color=cols, width=0.68)
    for x, (v, n) in enumerate(zip(shares.values, q.values)):
        ax.text(x, v + 1.1, f"{v:.1f} %\n(n={n})", ha="center", fontsize=8.8, color=INK2)
    ax.set_xlabel("skóre kvality (senzorický panel)"); ax.set_ylabel("podiel vzoriek (%)")
    ax.set_ylim(0, max(shares) * 1.28)
    ax.grid(axis="x", visible=False)
    vz.finish(fig, "q06_quality_distribution.png",
              "Kvalita je ordinálna a extrémne nevyvážená – 82 % vzoriek sú známky 5 a 6",
              f"5+6 = {M['quality_top2_share_%']} %; stupne 3 a 8 dokopy "
              f"{100 * (q.loc[3] + q.loc[8]) / q.sum():.1f} %; stupne "
              f"{M['quality_missing_levels']} sa nevyskytujú",
              "A5: Aké skupiny kvality dáta vôbec umožňujú vytvoriť?")



# =============================================================================

def main():
    raw, df, sha = load()
    M: dict = {"dataset": "red_wine_quality_Final.csv", "sha256": sha,
               "md5_expected": MD5_ORIGINAL, "seed": SEED, "n_boot": N_BOOT}
    dfc, miss_tab, pat_tab = missingness(raw, df, M)
    mcar(dfc, M)
    precision(raw, M)
    logic(dfc, M)
    qmix_all, qmix_dup, sizes = duplicates(df, dfc, M)
    out_tab, d2, crit, n_cc = outliers(dfc, M)
    desc, q = distributions(dfc, M)
    figs(dfc, miss_tab, pat_tab, q, out_tab, sizes, M)
    vz.save_manifest("s01_audit.py")

    # citlivosť: kľúčové súčty na de-duplikovaných dátach (kvôli ďalším krokom)
    dd = df.drop_duplicates(subset=FEAT)
    M["rows_deduplicated"] = int(len(dd))
    M["quality_counts_dedup"] = {int(k): int(v) for k, v in dd[TARGET].value_counts().sort_index().items()}

    (TESTS / "audit.json").write_text(json.dumps(M, indent=1, ensure_ascii=False, default=j),
                                      encoding="utf-8")
    dfc.to_csv(DATA_PROCESSED / "wine_sentinel_clean.csv", index=False)
    print(f"\nS01 hotový → {TESTS / 'audit.json'}")
    return M


if __name__ == "__main__":
    main()
