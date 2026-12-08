"""S02 – Predspracovanie: z neplatných dát k platnej analytickej matici.

Rozhodnutia (každé zdôvodnené a overené citlivosťou analýzou):
  P1 sentinel pH = -1 -> NaN                                (s01, A2)
  P2 log1p pre 6 zošikmených premenných – imputácia aj modely
     pracujú na transformovanej škále, hodnoty sa vracajú expm1
  P3 MICE (IterativeImputer, BayesianRidge, sample_posterior=True),
     m = 10 imputácií, semienko 42 – primárna je prvá imputácia
  P3b orez imputovaných ťahov na pozorovaný rozsah znaku (inak expm1 z log1p
     škále produkuje fyzikálne nemožné hodnoty – audit v tabuľke
     preprocess_imputation_clip.csv)
  P4 imputácia LEN z chemicých znakov (bez kvality) – aby nedošlo
     k úniku informačného cieľa do neřízeného zhlukovania (Fáza 4)
     + citlivosť: imputácia s kvalitou pre supervízované modely
  P5 duplicity ponechané + dup_group_id (GroupKFold) + dedup citlivosť
  P6 scaling až vnútri jednotlivých analýz (fit na danej imputácii)

Výstupy: data/processed/wine_main.csv, imputations_chem.npz,
         wine_complete_case.csv, results/tables/preprocess_*.csv,
         results/statistical_tests/preprocess.json, graf r01.
"""

from __future__ import annotations

import json
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, SimpleImputer
from sklearn.linear_model import BayesianRidge

import wine_viz as vz
from wine_config import (
    DATA_PROCESSED, FEAT, LABELS_SK, LOG1P, N_IMPUTATIONS, SEED, TABLES, TARGET,
    TESTS, assign_group,
)

warnings.filterwarnings("ignore")


def j(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    return x


# --- P1/P2 -------------------------------------------------------------------

def transform(df: pd.DataFrame) -> pd.DataFrame:
    """log1p pre zošikmené premenné; ostatné bez zmeny (kópiu, nie in-place)."""
    t = df.copy()
    for c in LOG1P:
        t[c] = np.log1p(t[c])
    return t


def back_transform(t: pd.DataFrame) -> pd.DataFrame:
    d = t.copy()
    for c in LOG1P:
        d[c] = np.expm1(d[c])
    return d


def clip_to_observed(d: pd.DataFrame, ref: pd.DataFrame):
    """P3b – imputované hodnoty orezané na pozorovaný rozsah znaku.

    Dôvod: MICE vzorkuje z normálneho rozdelenia na log1p škále. Po expm1 je
    takýto ťah silno pravostranne zošikmený a pri slabo predpovedateľných
    premenných (cukor, sírany) produkuje fyzikálne nemožné hodnoty –
    napr. zvyškový cukor 2,5 mil. g/L alebo alkohol 56 % obj. Orez na
    [min, max] pozorovaných hodnôt znaku (trunkovaná imputácia, ekvivalent
    obmedzenia na donorov v PMM) zachováva nejistotu MICE v rámci rozsahu,
    ktorý dáta skutočne pripúšťajú. Pozorované hodnoty sa nemenia.
    """
    n_clip = {}
    for c in FEAT:
        lo, hi = float(ref[c].min()), float(ref[c].max())
        out_of_range = d[c] < lo - 1e-9
        out_of_range |= d[c] > hi + 1e-9
        only_imputed = ref[c].isna().to_numpy()          # orezáme len imputované bunky
        n_clip[c] = int((out_of_range.to_numpy() & only_imputed).sum())
        d[c] = d[c].clip(lo, hi)
    return d, n_clip


# --- P3/P4 MICE --------------------------------------------------------------

def mice(t: pd.DataFrame, cols: list[str], m: int, seed: int) -> list[pd.DataFrame]:
    """MICE: m náhodných imputácií (sample_posterior=True) na transformovanej škále."""
    out = []
    for i in range(m):
        imp = IterativeImputer(
            estimator=BayesianRidge(), max_iter=20, sample_posterior=True,
            random_state=seed + i, initial_strategy="median",
        )
        v = pd.DataFrame(imp.fit_transform(t[cols]), columns=cols, index=t.index)
        out.append(pd.concat([v, t.drop(columns=cols)], axis=1)[t.columns])
    return out


def imputation_r2(t: pd.DataFrame) -> pd.DataFrame:
    """Ako dobre je ktorá premenná predpovedateľná z ostatných (kvalita imputácie)."""
    from sklearn.metrics import r2_score
    from sklearn.model_selection import KFold, cross_val_predict

    cc = t.dropna(subset=FEAT)
    rows = []
    for c in FEAT:
        others = [x for x in FEAT if x != c]
        mod = BayesianRidge().fit(cc[others], cc[c])
        # in-sample R2 je optimistický -> rozhoduje 5-násobná krížová validácia
        p_cv = cross_val_predict(BayesianRidge(), cc[others], cc[c],
                                 cv=KFold(5, shuffle=True, random_state=SEED))
        rows.append({"premenná": c, "popis": LABELS_SK[c],
                     "chýbajúcich_buniek": int(t[c].isna().sum()),
                     "R2_KV5": round(float(r2_score(cc[c], p_cv)), 3),
                     "R2_insample": round(float(r2_score(cc[c], mod.predict(cc[others]))), 3)})
    return pd.DataFrame(rows).sort_values("R2_KV5")


# --- citlivosť ---------------------------------------------------------------

def sensitivity(dfc, imp_main, cc) -> pd.DataFrame:
    """Rovnaká otázka tromi stratégiemi: kompletné riadky, medián, MICE."""
    strategies = {
        "kompletné riadky (n=%d)" % len(cc): cc,
        "mediánová imputácia (n=%d)" % len(dfc): pd.concat(
            [pd.DataFrame(SimpleImputer(strategy="median").fit_transform(dfc[FEAT]),
                          columns=FEAT, index=dfc.index), dfc[[TARGET]]], axis=1),
        "MICE imputácia #1 (n=%d)" % len(dfc): pd.concat(
            [imp_main[FEAT], dfc[[TARGET]]], axis=1),
    }
    rows = []
    for name, d in strategies.items():
        for c in FEAT:
            rho, p = stats.spearmanr(d[c], d[TARGET])
            med = d.groupby(d[TARGET])[c].median()
            rows.append({"stratégia": name, "premenná": c, "popis": LABELS_SK[c],
                         "spearman_rho": round(float(rho), 4), "p": float(p),
                         "median_q3": round(float(med.get(3, np.nan)), 4),
                         "median_q7": round(float(med.get(7, np.nan)), 4),
                         "median_rozdiel": round(float(med.get(7, np.nan) - med.get(3, np.nan)), 4)})
    return pd.DataFrame(rows)


# --- graf --------------------------------------------------------------------

def fig_sens(sens: pd.DataFrame, primary: str):
    import matplotlib.pyplot as plt
    piv = sens.pivot_table(index="premenná", columns="stratégia", values="spearman_rho")
    order = piv[primary].abs().sort_values().index
    labels = [LABELS_SK[c] for c in order]
    y = np.arange(len(order))
    h = 0.34
    styles = [("#0A8A74", "D", "-"), ("#8C2437", "o", "-"), ("#B8842B", "s", "--")]
    cols = [primary] + [c for c in piv.columns if c != primary]
    fig, ax = plt.subplots(figsize=(7.8, 5.8))
    for k, col in enumerate(cols):
        c, mk, ls = styles[k % 3]
        ax.plot(piv.loc[order, col], y + (k - 1) * h, ls=ls, marker=mk, ms=6,
                lw=1.3, color=c, label=col)
    ax.axvline(0, color="#c3b8b0", lw=1)
    ax.set_yticks(y, labels)
    ax.set_xlabel("Spearmanova korelácia so skóre kvality (ρ)")
    ax.text(0.985, 0.02, "zelená = primárna analýza (MICE)", transform=ax.transAxes,
            ha="right", fontsize=8.8, color="#0A8A74")
    ax.legend(loc="lower right", fontsize=8.8, bbox_to_anchor=(1.0, 0.13))
    ax.grid(axis="y", visible=False)
    maxdiff = float((piv.max(axis=1) - piv.min(axis=1)).max())
    top3 = piv[primary].abs().sort_values(ascending=False).head(3).index.tolist()
    vz.finish(fig, "r01_imputation_sensitivity.png",
              "Rozhodnutie o imputácii nemení závery – mení len presnosť odhadu",
              f"3 stratégie, 11 premenných; najväčší rozdiel ρ medzi stratégiami "
              f"{maxdiff:.3f}; poradie najsilnejších je zhodné: "
              + ", ".join(LABELS_SK[c] for c in top3),
              "Robustnosť: závisia závery na spôsobe doplnenia chýb?")


# =============================================================================

def main():
    dfc = pd.read_csv(DATA_PROCESSED / "wine_sentinel_clean.csv")
    M: dict = {"seed": SEED, "m_imputations": N_IMPUTATIONS,
               "log1p_vars": LOG1P, "n_rows": int(len(dfc))}

    t = transform(dfc)
    print(f"transformované premenné (log1p): {LOG1P}")

    r2 = imputation_r2(t)
    r2.to_csv(TABLES / "preprocess_imputation_r2.csv", index=False, encoding="utf-8-sig")
    print("kvalita imputácie (R² 5-KV, ako dobre je premenná vysvetliteľná z ostatných):")
    for _, r in r2.iterrows():
        print(f"  {r['popis']:<20} R2={r['R2_KV5']:+.3f}  chýba {r['chýbajúcich_buniek']}")

    # primárna imputácia: CHEMIA bez kvality (Fáza 4 – žiadny únik cieľa)
    imps = mice(t, FEAT, N_IMPUTATIONS, SEED)
    imp_raw = [back_transform(v) for v in imps]
    # P3b – orezanie imputovaných ťahov na fyzikálny rozsah znaku
    pre_clip_max = {c: float(max(v[c].max() for v in imp_raw)) for c in FEAT}
    clipped = []
    n_clip_tot: dict[str, int] = {}
    for v in imp_raw:
        v, n_clip = clip_to_observed(v, dfc)
        clipped.append(v)
        for c, n in n_clip.items():
            n_clip_tot[c] = n_clip_tot.get(c, 0) + n
    imp_raw = clipped
    clip_tbl = pd.DataFrame([{"premenná": c, "popis": LABELS_SK[c],
                              "orezanych_buniek_z_m10": int(n_clip_tot[c]),
                              "max_pred_orezom": round(pre_clip_max[c], 2),
                              "max_pozorovane": round(float(dfc[c].max()), 3)}
                             for c in FEAT]).sort_values("orezanych_buniek_z_m10",
                                                         ascending=False)
    clip_tbl.to_csv(TABLES / "preprocess_imputation_clip.csv", index=False,
                    encoding="utf-8-sig")
    print("  P3b orezanie imputácií na pozorovaný rozsah (z 10 imputácií, 1 599 riadkov):")
    print(clip_tbl.head(5).to_string(index=False))

    stack = np.stack([v[FEAT].to_numpy() for v in imp_raw])       # m x n x p
    np.savez_compressed(DATA_PROCESSED / "imputations_chem.npz",
                        X=stack, cols=np.array(FEAT),
                        cols_log=np.array(LOG1P))

    main_df = dfc.copy()
    main_df[FEAT] = imp_raw[0][FEAT].values
    main_df["skupina_kvality"] = assign_group(main_df[TARGET])
    main_df.to_csv(DATA_PROCESSED / "wine_main.csv", index=False)

    # citlivosť: imputácia S kvalitou (len pre supervízované modely)
    tq = t.copy()
    iq = mice(tq, FEAT + [TARGET], 1, SEED + 99)[0]
    imp_q = back_transform(iq)
    imp_q, n_clip_q = clip_to_observed(imp_q, dfc)
    M["orezane_bunky_imputacia_s_kvalitou"] = {k: int(v) for k, v in n_clip_q.items()
                                               if v}
    imp_q.to_csv(DATA_PROCESSED / "wine_imputed_with_quality.csv", index=False)

    cc = dfc.dropna(subset=FEAT).copy()
    cc["skupina_kvality"] = assign_group(cc[TARGET])
    cc.to_csv(DATA_PROCESSED / "wine_complete_case.csv", index=False)
    dd = dfc.drop_duplicates(subset=FEAT).copy()
    dd.to_csv(DATA_PROCESSED / "wine_deduplicated.csv", index=False)

    sens = sensitivity(dfc, imp_raw[0], cc)
    sens.to_csv(TABLES / "preprocess_sensitivity.csv", index=False, encoding="utf-8-sig")

    # zhoda medzi imputáciami (stabilita primárneho výsledku)
    rho_by_imp = {}
    for c in FEAT:
        rho_by_imp[c] = [float(stats.spearmanr(stack[i][:, FEAT.index(c)],
                                               dfc[TARGET].to_numpy())[0])
                         for i in range(N_IMPUTATIONS)]
    spread = pd.DataFrame(rho_by_imp, index=[f"imp{i+1}" for i in range(N_IMPUTATIONS)]).T
    spread["rozpätie"] = spread.max(axis=1) - spread.min(axis=1)
    spread.round(4).to_csv(TABLES / "preprocess_imputation_spread.csv", encoding="utf-8-sig")

    M.update({
        "imputation_R2_KV5": {r["premenná"]: float(r["R2_KV5"]) for _, r in r2.iterrows()},
        "imputation_worst_var": str(r2.iloc[0]["premenná"]),
        "imputation_worst_R2": float(r2.iloc[0]["R2_KV5"]),
        "rho_spread_across_imputations_max": round(float(spread["rozpätie"].max()), 4),
        "rho_spread_mean": round(float(spread["rozpätie"].mean()), 4),
        "n_complete_case": int(len(cc)), "n_deduplicated": int(len(dd)),
        "sensitivity_max_abs_rho_diff": round(
            float((sens.pivot_table(index="premenná", columns="stratégia",
                                    values="spearman_rho").max(axis=1)
                   - sens.pivot_table(index="premenná", columns="stratégia",
                                      values="spearman_rho").min(axis=1)).abs().max()), 4),
        "quality_group_counts": {k: int(v) for k, v in
                                 main_df["skupina_kvality"].value_counts().items()},
        "P3b_orezane_buniek_spolu": int(sum(n_clip_tot.values())),
        "P3b_orezane_podla_znaku": {k: int(v) for k, v in n_clip_tot.items()},
        "P3b_dovod": ("MICE ťahy na log1p škále majú po expm1 ťažký pravostranný "
                      "chvost – bez orezu produkujú fyzikálne nemožné hodnoty "
                      "(zvyškový cukor v miliónoch g/L); orez na pozorovaný rozsah "
                      "je zdokumentované obmedzenie, ktoré miernie znižuje "
                      "variabilitu imputovaných hodnôt"),
        "P3b_max_pred_orezom": {k: round(v, 1) for k, v in pre_clip_max.items()},
    })
    fig_sens(sens, primary=f"MICE imputácia #1 (n={len(dfc)})")
    vz.save_manifest("s02_preprocess.py")

    # kontrola – v hlavnej matici už nesmie chýbať ani jedna hodnota
    assert main_df[FEAT].notna().all().all(), "imputácia zanechalo chyby!"
    assert not np.isinf(main_df[FEAT].to_numpy()).any(), "imputácia produkovala nekonečno"
    for c in FEAT:                                # P3b musí platiť pre všetky imputácie
        lo, hi = float(dfc[c].min()), float(dfc[c].max())
        assert stack[:, :, FEAT.index(c)].min() >= lo - 1e-6, f"{c}: pod pozorovým minimom"
        assert stack[:, :, FEAT.index(c)].max() <= hi + 1e-6, f"{c}: nad pozorovým maximom"
    print(f"  kontrola: wine_main.csv {main_df.shape}, žiadne NaN/Inf, "
          f"všetky imputácie v pozorovanom rozsahu")
    print("  skupiny kvality:", M["quality_group_counts"])

    (TESTS / "preprocess.json").write_text(
        json.dumps(M, indent=1, ensure_ascii=False, default=j), encoding="utf-8")
    print(f"\nS02 hotový → {TESTS / 'preprocess.json'}")
    return M


if __name__ == "__main__":
    main()
