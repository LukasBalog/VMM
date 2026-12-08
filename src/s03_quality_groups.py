"""S03 – Kvalitatívne skupiny: ako rozdeliť známky 3–8 a čím sa líšia?

Dva celky, ktoré na seba nadväzujú:

ČASŤ A – zdôvodnenie členenia (Fáza 2.1 zadania)
  A1 Susedné stupne: je hranica medzi 5 a 6 vôbec merateľná? (Mann–Whitney,
     Cliffov delta, multivariačné kritérium)
  A2 Kandidátske partitions: ktoré členenie najlepšie oddeľuje chemický
     priestor pri zachovateľnej veľkosti skupín? (silhouette, CH, eta², MANOVA)
  A3 Rozhodnutie: 4 skupiny Nízka (3-4) / Stredne nízka (5) /
     Stredne vysoká (6) / Vysoká (7-8) – alebo to, čo vyhrate.

ČASŤ B – porovnanie skupín (Fáza 2.2)
  B1 deskriptíva + 95 % intervaly spoľahlivosti mediánov (bootstrap)
  B2 Levene, Kruskal–Wallis + epsilon², Welchova ANOVA (robustná voči
     nerovnakým rozptylom), Dunn post-hoc s BH korekciou
  B3 MANOVA + permutačný test (multivariačné rozdiely naraz)
  B4 primárne na POZOROVANÝCH hodnotách (imputácia by umelo zuzila intervaly),
     citlivosť: MICE pooled cez 10 imputácií

Výstupy: results/tables/quality_*.csv, results/statistical_tests/quality_groups.json,
grafy g01–g09.
"""

from __future__ import annotations

import itertools
import json
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.cluster import KMeans
from sklearn.metrics import (calinski_harabasz_score, adjusted_rand_score,
                             silhouette_score)
from sklearn.preprocessing import StandardScaler
from statsmodels.multivariate.manova import MANOVA
from statsmodels.stats.libqsturng import psturng  # noqa: F401
from statsmodels.stats.oneway import anova_oneway
from statsmodels.stats.multitest import multipletests

import wine_viz as vz
from wine_config import (
    AXIS, DATA_PROCESSED, FEAT, GROUP_ORDER_4, INK, INK2, LABELS_SK, MUTED, N_BOOT,
    N_PERM, QUALITY_GROUPS_4, QUALITY_PARTITIONS, SEED, SURFACE, TABLES, TARGET,
    TESTS, UNITS_SHORT, assign_group,
)

warnings.filterwarnings("ignore")
rng = np.random.default_rng(SEED)


def j(x):
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    return x


# =============================================================================
# POMOCNÉ ŠTATISTICKÉ FUNKCIE
# =============================================================================

def boot_ci_median(x: np.ndarray, stat=np.median, b: int = N_BOOT, alpha=0.05):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 5:
        return (np.nan, np.nan)
    idx = rng.integers(0, len(x), size=(b, len(x)))
    vals = np.median(x[idx], axis=1) if stat is np.median else np.array(
        [stat(x[r]) for r in idx])
    lo, hi = np.nanpercentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def cliffs_delta(a, b):
    """Neparametrická velkost efektu medzi dvoma skupinami (-1..1)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if len(a) == 0 or len(b) == 0:
        return np.nan
    # spočítanie znamienok rozdielov bez SM (vectorized cez searchsorted)
    order = np.sort(b)
    lt = np.searchsorted(order, a, side="left")
    eq = np.searchsorted(order, a, side="right") - lt
    greater = len(b) - lt - eq
    s = np.sum(greater - lt)
    return float(s / (len(a) * len(b)))


def epsilon2_kw(H: float, n: int, k: int) -> float:
    """epsilon² z Kruskalovho–Wallisovho H (veľkosť efektu pre k skupín)."""
    return float((H - k + 1) / (n - k))


def manova_stats(df: pd.DataFrame, formula: str, term: str = "C(g)") -> dict:
    """Štyri multivariačné kritériá zo statsmodels MANOVA ako čistý dict."""
    r = MANOVA.from_formula(formula, data=df).mv_test()[term]["stat"]
    out = {}
    for crit in ("Wilks' lambda", "Pillai's trace", "Hotelling-Lawley trace",
                 "Roy's greatest root"):
        row = r.loc[crit]
        out[crit] = {"hodnota": float(row["Value"]), "F": float(row["F Value"]),
                     "df_ciselny": float(row["Num DF"]), "df_menovovatel": float(row["Den DF"]),
                     "p": float(row["Pr > F"])}
    return out


def dunn_posthoc(dfc: pd.DataFrame, groups: list[str], var: str, gcol: str) -> pd.DataFrame:
    """Dunnov post-hoc test z hodnot Kruskalovho–Wallisovho testu (ranks)."""
    d = dfc[[var, gcol]].dropna()
    ranks = stats.rankdata(d[var].values)
    n = len(d)
    glabels, counts, mean_ranks = [], [], []
    _, inverse, cnt = np.unique(d[gcol].values, return_inverse=True, return_counts=True)
    for i, gl in enumerate(np.unique(d[gcol].values)):
        mean_ranks.append(ranks[inverse == i].mean())
        counts.append(cnt[i])
        glabels.append(gl)
    mean_ranks = np.array(mean_ranks)
    counts = np.array(counts)
    # korekcia na viazané rangy
    _, tie_counts = np.unique(d[var].values, return_counts=True)
    ties = (tie_counts ** 3 - tie_counts).sum()
    se_base = (n * (n + 1) / 12.0 - ties / (12.0 * (n - 1)))
    rows = []
    for i, k in itertools.combinations(range(len(glabels)), 2):
        se = np.sqrt(se_base * (1 / counts[i] + 1 / counts[k]))
        z = (mean_ranks[i] - mean_ranks[k]) / se
        rows.append({"premenná": var, "skupina_A": glabels[i], "skupina_B": glabels[k],
                     "priemerny_rank_A": round(float(mean_ranks[i]), 2),
                     "priemerny_rank_B": round(float(mean_ranks[k]), 2),
                     "z": float(z), "p_raw": float(2 * stats.norm.sf(abs(z)))})
    t = pd.DataFrame(rows)
    if len(t):
        t["q_BH"] = multipletests(t["p_raw"], method="fdr_bh")[1]
        t["signifikantne_q05"] = t["q_BH"] < 0.05
    return t


# =============================================================================
# ČASŤ A – KANDIDÁTSKE ČLENENIA
# =============================================================================

BOUNDARIES = [(3, 4), (4, 5), (5, 6), (6, 7), (7, 8)]


def md_distance(Za: np.ndarray, Zb: np.ndarray) -> float:
    """Standardizovaná multivariačná vzdialenosť dvoch ťažísk (súradnicovo d').

    sčíta štvorece rozdielov mediánových posunov škálované priemernou smerodajnou
    odchýlkou – je to priama analógia Cohenovho d pre viac znakov naraz, bez
    inversionu kovariancie (tej by pri n=10 v skupine známky 3 dominoval šum).
    """
    # chýbajúce hodnoty sú v Z ako NaN -> počítame nanmean/nanvar po stĺpcoch
    with np.errstate(invalid="ignore"):
        dz = np.nanmean(Zb, 0) - np.nanmean(Za, 0)
        pooled = np.sqrt((np.nanvar(Za, ddof=1, axis=0)
                          + np.nanvar(Zb, ddof=1, axis=0)) / 2.0)
    ok = np.isfinite(dz) & np.isfinite(pooled) & (pooled > 1e-9)
    return float(np.sqrt(((dz[ok] ** 2) / pooled[ok]).sum()))


def adjacent_scores(obs: pd.DataFrame, n_perm: int = 2000) -> pd.DataFrame:
    """Je hranica medzi susednými stupňami chemicky merateľná?

    Tri pohľady: (1) multivariačná vzdialenosť ťažísk s permutačným p-hodnotou
    (žiadny predpoklad normality, férové aj pri n=10),
    (2) Cliffov delta pre 4 kľúčové znaky (veľkosť efektu, nezávislá od n),
    (3) Mann–Whitney p-hodnoty s BH korekciou.
    """
    Zdf = pd.DataFrame(StandardScaler().fit_transform(obs[FEAT]), columns=FEAT)
    rows = []
    for a, b in BOUNDARIES:
        ma, mb = (obs[TARGET] == a).values, (obs[TARGET] == b).values
        Za, Zb = Zdf[ma].to_numpy(), Zdf[mb].to_numpy()
        d_obs = md_distance(Za, Zb)
        both = np.vstack([Za, Zb])
        n_a = len(Za)
        perm = np.empty(n_perm)
        n_both = len(both)
        for i in range(n_perm):
            idx = rng.permutation(n_both)
            perm[i] = md_distance(both[idx[:n_a]], both[idx[n_a:]])
        p_perm = float((1 + (perm >= d_obs).sum()) / (1 + n_perm))

        row = {"hranica": f"{a} vs {b}", "stupne": (a, b), "n_nizsi": int(n_a),
               "n_vyssi": int(len(Zb)),
               "vzdialenost_d": round(d_obs, 3),
               "permutačne_p": p_perm,
               "permutačne_krit_05": round(float(np.percentile(perm, 95)), 3)}
        ps, support_uni = [], []
        for c in ["alcohol", "volatileAcidity", "sulphates", "citricAcid"]:
            x = obs.loc[ma, c].dropna().to_numpy()
            y = obs.loc[mb, c].dropna().to_numpy()
            u, p = stats.mannwhitneyu(x, y, alternative="two-sided")
            row[f"delta_{c}"] = round(cliffs_delta(x, y), 3)   # kladné = vyššie pri vyššom stupni
            row[f"p_{c}"] = float(p)
            ps.append(p)
        row["q_BH_top4"] = float(multipletests(ps, method="fdr_bh")[1].min())
        row["podporena"] = bool(p_perm < 0.05 or row["q_BH_top4"] < 0.05)
        rows.append(row)
    return pd.DataFrame(rows)


def partition_scores(obs: pd.DataFrame, imp: pd.DataFrame,
                     supported: set) -> tuple[pd.DataFrame, dict]:
    """Porovnanie kandidátskych členení v chemickom priestore.

    Pozor na pascu: multivariačná eta² rastie s každým ďalším rezom, takže sama
    o sebe vybrať nedokáže (G6 má eta² najvyššie práve preto, že má najviac
    skupín). Rozhodujú preto tri kritériá súčasne:
      1. eta² na jeden rez hranicou (výnosnosť rezania),
      2. veľkosť najmenšej skupiny (bez nej nie sú credible intervaly),
      3. súlad s permutačne podloženými hranicami – goodpartition nekreslí rez,
         ktorý dáta nepodporujú, a nevynechá ten, ktorý podporujú.
    """
    Zimp = pd.DataFrame(StandardScaler().fit_transform(imp[FEAT]), columns=FEAT,
                        index=imp.index)
    rows = []
    for name, part in QUALITY_PARTITIONS.items():
        g = assign_group(imp[TARGET], part)
        # ktoré susedné hranice toto členenie actually kreslí?
        grp_of = {s: gl for gl, sc in part.items() for s in sc}
        drawn = {(a, b) for a, b in BOUNDARIES if grp_of[a] != grp_of[b]}
        missing = supported - drawn
        extra = drawn - supported
        keep = g.notna()
        lab = g[keep].astype(str).values
        X = Zimp[keep].values
        sizes = pd.Series(lab).value_counts()
        sil = silhouette_score(X, lab) if len(sizes) > 1 else np.nan
        ch = calinski_harabasz_score(X, lab) if len(sizes) > 1 else np.nan
        # multivariačná eta² = podiel medziskupinového rozptylu (vsetky znaky)
        grand = X.mean(0)
        ss_tot = ((X - grand) ** 2).sum()
        ss_bet = sum(len(X[lab == l]) * ((X[lab == l].mean(0) - grand) ** 2).sum()
                     for l in np.unique(lab))
        eta2 = float(ss_bet / ss_tot)
        # univariačná shoda: podiel znakov s monotónnym usporiadanim grupovych priemerov
        rows.append({"členenie": name, "k_skupín": int(len(sizes)),
                     "min_skupina_n": int(sizes.min()),
                     "silhouette": round(float(sil), 4),
                     "Calinski_Harabasz": round(float(ch), 1),
                     "multivariacna_eta2": round(eta2, 4),
                     "eta2_na_hranicu": round(eta2 / max(len(drawn), 1), 5),
                     "nakreslené_hranice": len(drawn),
                     "chybajúce_podporené": len(missing),
                     "zbytočné_hranice": len(extra),
                     "čistý_súlad": len(missing) == 0 and len(extra) == 0,
                     "priemerná_velkost_skupiny": int(sizes.mean())})
    t = pd.DataFrame(rows)
    # referencia: k-means optimum v tom istom priestore (ako "ako dobre sa da")
    ref = {}
    for k in (2, 3, 4, 5):
        km = KMeans(k, n_init=25, random_state=SEED).fit(Zimp.values)
        ref[k] = float(silhouette_score(Zimp.values, km.labels_))
    return t, ref


def manova_for_partitions(imp: pd.DataFrame, n_perm: int = 300) -> pd.DataFrame:
    """MANOVA + permutačný test pre každé kandidátske členenie."""
    form = " + ".join(FEAT) + " ~ C(g)"
    rows = []
    for name, part in QUALITY_PARTITIONS.items():
        d = imp.copy()
        d["g"] = assign_group(d[TARGET], part)
        d = d[d["g"].notna()].reset_index(drop=True)
        if d["g"].nunique() < 2:
            continue
        lam = manova_stats(d, form)["Wilks' lambda"]["hodnota"]
        y = d["g"].to_numpy()
        perm = []
        for _ in range(n_perm):
            dd = d.assign(g=rng.permutation(y))
            perm.append(manova_stats(dd, form)["Wilks' lambda"]["hodnota"])
        perm = np.array(perm)
        rows.append({"členenie": name, "k": int(d["g"].nunique()),
                     "Wilks_lambda": round(lam, 4),
                     "F": round(manova_stats(d, form)["Wilks' lambda"]["F"], 2),
                     "p_F": manova_stats(d, form)["Wilks' lambda"]["p"],
                     "permutačne_krit_05": round(float(np.percentile(perm, 5)), 4),
                     "p_perm": float((1 + (perm <= lam).sum()) / (1 + len(perm))),
                     "n_perm": len(perm)})
    return pd.DataFrame(rows)


# =============================================================================
# ČASŤ B – POROVNANIE SKUPÍN
# =============================================================================

def describe_groups(obs: pd.DataFrame, order: list[str]) -> pd.DataFrame:
    rows = []
    for c in FEAT:
        for g in order:
            x = obs.loc[obs["skupina_kvality"] == g, c].dropna().values
            lo, hi = boot_ci_median(x)
            rows.append({"premenná": c, "popis": LABELS_SK[c], "jednotka": UNITS_SHORT[c],
                         "skupina": g, "n": int(len(x)),
                         "priemer": round(float(np.mean(x)), 4) if len(x) else np.nan,
                         "SD": round(float(np.std(x, ddof=1)), 4) if len(x) > 1 else np.nan,
                         "median": round(float(np.median(x)), 4) if len(x) else np.nan,
                         "CI95_med_lo": round(lo, 4), "CI95_med_hi": round(hi, 4),
                         "Q1": round(float(np.percentile(x, 25)), 4) if len(x) else np.nan,
                         "Q3": round(float(np.percentile(x, 75)), 4) if len(x) else np.nan})
    return pd.DataFrame(rows)


def tests_groups(obs: pd.DataFrame, order: list[str], imp_stack=None) -> pd.DataFrame:
    rows = []
    for c in FEAT:
        groups = [obs.loc[obs["skupina_kvality"] == g, c].dropna().values for g in order]
        ok = [g for g in groups if len(g) >= 5]
        if len(ok) < 2:
            continue
        H, p_kw = stats.kruskal(*ok)
        n = sum(len(g) for g in ok)
        eps2 = epsilon2_kw(float(H), n, len(ok))
        lev = stats.levene(*ok, center="median")
        w = anova_oneway(np.concatenate(ok),
                         np.repeat(np.arange(len(ok)), [len(g) for g in ok]),
                         use_var="unequal", welch_correction=True)
        # eta² z Welchovej ANOVY:  (k-1)F / ((k-1)F + df_denom)
        f_w, dfn, dfd = float(w.statistic), float(w.df_num), float(w.df_denom)
        eta2_w = (dfn * f_w) / (dfn * f_w + dfd)
        row = {"premenná": c, "popis": LABELS_SK[c], "n": int(n),
               "p_KW": float(p_kw), "H_KW": round(float(H), 2),
               "epsilon2_KW": round(float(eps2), 4),
               "F_Welch": round(f_w, 2), "p_Welch": float(w.pvalue),
               "p_Levene": float(lev.pvalue),
               "eta2_Welch": round(eta2_w, 4)}
        for g, v in zip(order, groups):
            row[f"median_{g}"] = round(float(np.median(v)), 4) if len(v) else np.nan
        # smer: medián najvyššej skupiny minus najnižšej (v jednotkách)
        row["rozdiel_vysoka_minus_nizka"] = round(
            float(np.median(groups[-1]) - np.median(groups[0])), 4)
        # citlivost: MICE pooled rozpätie epsilon2 cez imputacie
        if imp_stack is not None:
            e2 = []
            for i in range(imp_stack.shape[0]):
                Xi = imp_stack[i][:, FEAT.index(c)]
                gl = [Xi[(obs["skupina_kvality"] == g).values] for g in order]
                Hi, _ = stats.kruskal(*gl)
                e2.append((Hi - len(order) + 1) / (Xi.size - len(order)))
            row["epsilon2_MICE_min"], row["epsilon2_MICE_max"] = round(min(e2), 4), round(max(e2), 4)
        rows.append(row)
    t = pd.DataFrame(rows).sort_values("epsilon2_KW", ascending=False)
    t["q_KW_BH"] = multipletests(t["p_KW"], method="fdr_bh")[1]
    return t


def manova_main(imp: pd.DataFrame, order: list[str], n_perm: int = 1000) -> dict:
    """MANOVA 4 skupín na 11 znakoch + permutačný test (bez predpokladu normality).

    Permutuje sa skupinové označenie, takže test nevyužíva multinormálnosť ani
    homoskedasticitu – to je dôležité, lebo Leveneov test je pre časť premenných
    signifikantný (nerovnaké rozptyly medzi skupinami).
    """
    form = " + ".join(FEAT) + " ~ C(g)"
    d = imp.copy()
    d["g"] = pd.Categorical(d["skupina_kvality"], categories=order, ordered=True)
    out = manova_stats(d, form)
    obs_lam = out["Wilks' lambda"]["hodnota"]
    y = d["g"].to_numpy()
    perm = np.empty(n_perm)
    for i in range(n_perm):
        dd = d.assign(g=pd.Categorical(rng.permutation(y), categories=order, ordered=True))
        perm[i] = manova_stats(dd, form)["Wilks' lambda"]["hodnota"]
    out["permutačný_test"] = {
        "n_perm": int(n_perm),
        "p_perm": float((1 + (perm <= obs_lam).sum()) / (1 + n_perm)),
        "kritická_lambda_005": float(np.percentile(perm, 5)),
        "plocha_perm_lt_obs": float((perm <= obs_lam).mean()),
    }
    return out


# =============================================================================
# GRAFY
# =============================================================================

def fig_partitions(ptab: pd.DataFrame, adj: pd.DataFrame, ref: dict, M: dict):
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(12.6, 4.8),
                            gridspec_kw={"width_ratios": [1.45, 1.0]})
    o = ptab.sort_values("eta2_na_hranicu")
    is4 = o["členenie"].str.contains("navrhované").values
    cols = ["#8C2437" if i else "#B8842B" for i in is4]
    axs[0].barh(range(len(o)), o["eta2_na_hranicu"], color=cols, height=0.62)
    axs[0].set_yticks(range(len(o)), o["členenie"], fontsize=9)
    for i, (_, r) in enumerate(o.iterrows()):
        mark = "   ✓" if r["čistý_súlad"] else ""
        axs[0].text(r["eta2_na_hranicu"] + 0.0004, i,
                    f"{r['eta2_na_hranicu']:.4f}   k={r['k_skupín']}, "
                    f"min n={r['min_skupina_n']}{mark}",
                    va="center", fontsize=8.4, color=INK)
    axs[0].set_xlabel("eta² na jeden rez hranicou (výnosnosť členenia)")
    axs[0].set_xlim(0, o["eta2_na_hranicu"].max() * 2.6)
    axs[0].grid(axis="y", visible=False)
    axs[0].set_title("Kandidátske členenia: výnosnosť rezania\n"
                     "(tmavé = navrhované 4-stupňové, ✓ = čisté súladení s dátami)",
                     fontsize=10.5)

    x = np.arange(len(adj))
    sig = adj["podporena"].values
    axs[1].bar(x, adj["vzdialenost_d"], width=0.62,
               color=["#8C2437" if s else "#c9bcb6" for s in sig],
               hatch=[("" if s else "///") for s in sig], edgecolor="white")
    for xi, (d, p, s, dl) in enumerate(zip(adj["vzdialenost_d"], adj["permutačne_p"],
                                           sig, adj["delta_alcohol"])):
        ps = "≤0,001" if p <= 0.0015 else f"{p:.3f}"
        axs[1].text(xi, d + 0.03, f"d = {d:.2f}\npermut. p {ps}", ha="center",
                    fontsize=8.2, color="#8C2437" if s else MUTED)
        axs[1].text(xi, 0.06, f"|δ alk|\n{abs(dl):.2f}", ha="center", fontsize=7.6,
                    color="white" if s else INK2)
    axs[1].set_xticks(x, adj["hranica"])
    axs[1].set_xlabel("hranica medzi susednými stupňami")
    axs[1].set_ylabel("multivariačná vzdialenosť ťažísk d′")
    axs[1].set_ylim(0, adj["vzdialenost_d"].max() * 1.42)
    axs[1].grid(axis="x", visible=False)
    axs[1].set_title("Kde je hranica chemicky skutočná\n"
                     "(šedé šrafované = permutačne nepodložené → zlúčiť)", fontsize=10.5)

    g4 = ptab[ptab["členenie"].str.contains("navrhované")].iloc[0]
    sup = [h for h, s in zip(adj["hranica"], adj["podporena"]) if s]
    unsup = [h for h, s in zip(adj["hranica"], adj["podporena"]) if not s]
    M["supported_boundaries"] = sup
    M["unsupported_boundaries"] = unsup
    vz.finish(fig, "g01_partition_choice.png",
              "Štvorstupňové členenie je jediné, ktoré kreslí presne podložené hranice",
              f"podložené hranice: {', '.join(sup)}; nepodložené (zlúčené): "
              f"{', '.join(unsup)};  navrhované členenie: eta² na hranicu "
              f"{g4['eta2_na_hranicu']:.4f}, najmenšia skupina n = {g4['min_skupina_n']}, "
              f"chýbajúce rez {g4['chybajúce_podporené']}, zbytočné rez "
              f"{g4['zbytočné_hranice']}",
              "Fáza 2.1: sú prahy 5 a 6 optimálne, alebo len pohodlné?")


def fig_adjacent(adj: pd.DataFrame):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.0, 4.2))
    vars_ = ["alcohol", "volatileAcidity", "sulphates", "citricAcid"]
    mat = adj[[f"delta_{v}" for v in vars_]].to_numpy(dtype=float)
    im = ax.imshow(mat, cmap=vz.CMAP_DIV, vmin=-0.5, vmax=0.5, aspect="auto")
    ax.set_xticks(range(len(vars_)), [LABELS_SK[v] for v in vars_], fontsize=9)
    ax.set_yticks(range(len(adj)), adj["hranica"], fontsize=9.5)
    for i in range(mat.shape[0]):
        for k in range(mat.shape[1]):
            sig = adj["q_BH_top4"].iloc[i] < 0.05
            ax.text(k, i, f"{mat[i, k]:+.2f}" + ("*" if sig else ""),
                    ha="center", va="center", fontsize=9.5,
                    color="white" if abs(mat[i, k]) > 0.28 else INK,
                    fontweight="bold" if sig else "normal")
    ax.set_xlabel("Cliffov delta (kladné = vyššia hodnota pri vyššom stupni)")
    ax.set_yticklabels([f"{h}   ·  d = {d:.2f}  perm. p = {p:.3f}"
                        for h, d, p in zip(adj["hranica"], adj["vzdialenost_d"],
                                           adj["permutačne_p"])], fontsize=9)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Cliffov delta")
    d56 = adj.loc[adj["hranica"] == "5 vs 6"].iloc[0]
    d34 = adj.loc[adj["hranica"] == "3 vs 4"].iloc[0]
    d78 = adj.loc[adj["hranica"] == "7 vs 8"].iloc[0]
    vz.finish(fig, "g02_adjacent_boundaries.png",
              "Známku 5 a 6 dáta rozlišujú; známky 3 s 4 a 7 s 8 rozlíšiť nevieme",
              f"5↔6: multivariačné d = {d56['vzdialenost_d']:.2f} (permutačné p = "
              f"{d56['permutačne_p']:.3f}), Cliffov delta alkohol {d56['delta_alcohol']:+.2f}; "
              f"3↔4: d = {d34['vzdialenost_d']:.2f}, p = {d34['permutačne_p']:.3f} "
              f"(n = {d34['n_nizsi']} vs {d34['n_vyssi']}); 7↔8: d = {d78['vzdialenost_d']:.2f}, "
              f"p = {d78['permutačne_p']:.3f} (n = {d78['n_nizsi']} vs {d78['n_vyssi']})",
              "Fáza 2.1: dáta vôbec rozlišujú známku 5 od 6?")


def fig_boxes(obs: pd.DataFrame, order: list[str], tests: pd.DataFrame, post: pd.DataFrame):
    import matplotlib.pyplot as plt
    top = tests.head(6)["premenná"].tolist()
    fig, axs = plt.subplots(2, 3, figsize=(12.6, 7.2))
    cols = vz.ORD4
    for ax, c in zip(axs.ravel(), top):
        data = {g: obs.loc[obs["skupina_kvality"] == g, c].dropna().values for g in order}
        parts = vz.boxplot_groups(ax, {g: pd.Series(v) for g, v in data.items()}, order, cols)
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, lo + (hi - lo) * 1.42)          # hlavička pre n a spojnice
        ns = [len(data[g]) for g in order]
        vz.annotate_n(ax, ns, y=ax.get_ylim()[1])
        ax.set_ylabel(f"{LABELS_SK[c]} ({UNITS_SHORT[c]})", fontsize=9.5)
        r = tests[tests["premenná"] == c].iloc[0]
        # dvojrádkový nadpis: názov znaku a štatistiku samostatne – na tri
        # stĺpce vedľa seba je jeden dlhý riadok príliš široký (kolízia titulov)
        ax.set_title(LABELS_SK[c], fontsize=10.5, pad=17)
        ax.text(0.5, 1.008, f"ε² = {r['epsilon2_KW']:.3f}  ·  q = {r['q_KW_BH']:.1e}",
                transform=ax.transAxes, ha="center", va="bottom", fontsize=8.4, color=INK2)
        ax.tick_params(axis="x", labelsize=8.2, rotation=12)
        # BH-signifikantné dvojice: 3 úrovne nad boxmi, žiadne prekrývanie
        p = post[(post["premenná"] == c) & (post["q_BH"] < 0.05)]
        ybase = lo + (hi - lo) * 1.14
        step = (hi - lo) * 0.055
        for lvl, (_, rr) in enumerate(p.iterrows()):
            ia, ib = order.index(rr["skupina_A"]), order.index(rr["skupina_B"])
            y = ybase + (lvl % 3) * step
            ax.plot([ia + 1, ia + 1, ib + 1, ib + 1], [y, y + step * .3, y + step * .3, y],
                    lw=0.8, color=INK2)
            ax.text((ia + ib) / 2 + 1, y + step * .32, f"q={rr['q_BH']:.0e}", ha="center",
                    fontsize=6.8, color=INK2)
    for ax in axs.ravel()[len(top):]:
        ax.axis("off")
    vz.finish(fig, "g03_group_boxplots.png",
              "Skupiny sa líšia predovšetkým alkoholom, prchavými kyselinami a síranmi",
              "6 znakov s najväčším ε²; plná čiara = medián, kosoštvorec = priemer; "
              "spojnice = dvojice s q < 0,05 (Dunn + BH)",
              "Fáza 2.2: čím sa štyri skupiny chemicky líšia?")


def fig_violins(obs: pd.DataFrame, order: list[str]):
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 2, figsize=(11.4, 4.4), sharey=False)
    LIMS = {"alcohol": (7.6, 18.6), "volatileAcidity": (-0.03, 1.62)}
    for ax, c in zip(axs, ["alcohol", "volatileAcidity"]):
        ax.set_ylim(*LIMS[c])
        data = [obs.loc[obs["skupina_kvality"] == g, c].dropna().values for g in order]
        vp = ax.violinplot(data, widths=0.86, showextrema=False, bw_method=0.22)
        for pc, col in zip(vp["bodies"], vz.ORD4):
            pc.set_facecolor(col)
            pc.set_alpha(0.85)
            pc.set_edgecolor(INK2)
            pc.set_linewidth(0.7)
        bp = ax.boxplot(data, widths=0.22, patch_artist=True, positions=range(1, 5),
                        medianprops=dict(color=INK, lw=1.8), showfliers=False,
                        boxprops=dict(facecolor=SURFACE, edgecolor=INK2, lw=0.9),
                        whiskerprops=dict(color=INK2, lw=0.9), capprops=dict(color=INK2, lw=0.9))
        for i, v in enumerate(data, start=1):
            med = np.median(v)
            ax.plot(i, med, marker="_", ms=22, mew=2.2, color=INK)
            lo, hi = boot_ci_median(v)
            ax.plot([i, i], [lo, hi], color="#4C4394", lw=2.4, solid_capstyle="butt")
            ax.text(i, ax.get_ylim()[1], f"{med:.2f}\n[{lo:.2f}; {hi:.2f}]",
                    ha="center", va="top", fontsize=8.2, color="#4C4394")
        ax.set_xticks(range(1, 5), [g.replace(" (", "\n(") for g in order], fontsize=8.6)
        ax.set_ylabel(f"{LABELS_SK[c]} ({UNITS_SHORT[c]})")
        ax.grid(axis="x", visible=False)
    med = {c: [float(np.median(obs.loc[obs["skupina_kvality"] == g, c].dropna()))
               for g in order] for c in ("alcohol", "volatileAcidity")}
    vz.finish(fig, "g04_violin_alcohol_volatile.png",
              f"Od nízkej po vysokú kvalitu: alkohol +{med['alcohol'][-1] - med['alcohol'][0]:.1f} "
              f"% obj., prchavé kyseliny na {med['volatileAcidity'][-1] / med['volatileAcidity'][0]:.0%}",
              f"mediány: alkohol {med['alcohol'][0]:.1f} → {med['alcohol'][-1]:.1f} % obj., "
              f"prchavé kyseliny {med['volatileAcidity'][0]:.2f} → "
              f"{med['volatileAcidity'][-1]:.2f} g/L; fialová čiara = 95 % IS mediánu "
              f"(bootstrap {N_BOOT})",
              "Fáza 2.2: ako vyzerá celý tvar rozdelenia, nie len priemer?")


def fig_effects(tests: pd.DataFrame):
    import matplotlib.pyplot as plt
    t = tests.sort_values("epsilon2_KW")
    fig, ax = plt.subplots(figsize=(8.0, 5.4))
    cols = ["#8C2437" if q < 0.05 else "#B8842B" for q in t["q_KW_BH"]]
    ax.barh([LABELS_SK[c] for c in t["premenná"]], t["epsilon2_KW"], color=cols, height=0.62)
    for y, (v, mn, mx) in enumerate(zip(t["epsilon2_KW"], t.get("epsilon2_MICE_min"),
                                        t.get("epsilon2_MICE_max"))):
        ax.plot([mn, mx], [y, y], color=INK, lw=1.1)
        ax.text(max(v, mx) + 0.004, y, f"{v:.3f} [{mn:.3f}; {mx:.3f}]", va="center",
                fontsize=8.4, color=INK2)
    for xv, lbl in ((0.01, "malý"), (0.06, "stredný"), (0.14, "veľký")):
        ax.axvline(xv, ls=":", lw=1, color=MUTED)
        ax.text(xv, -0.9, lbl, fontsize=8, color=MUTED, ha="center")
    ax.set_xlabel("ε² z Kruskalovho–Wallisovho testu (veľkosť efektu)")
    ax.set_xlim(0, max(t["epsilon2_MICE_max"].max(), t["epsilon2_KW"].max()) * 1.34)
    ax.grid(axis="y", visible=False)
    ax.text(0.985, 0.10, "tmavé = q < 0,05 po BH korekcii\nzlaté = nie je signifikantné\n"
            "zvislá čiara = rozsah cez 10 MICE imputácií",
            transform=ax.transAxes, ha="right", fontsize=8.4, color=INK2)
    sig = tests[tests["q_KW_BH"] < 0.05]
    big = sig[sig["epsilon2_KW"] >= 0.06]
    top = ", ".join(f"{LABELS_SK[r['premenná']]} {r['epsilon2_KW']:.3f}"
                    for _, r in tests.head(4).iterrows())
    vz.finish(fig, "g05_effect_sizes.png",
              f"Veľkosť účinku prudko klesá – len {len(big)} z {len(tests)} znakov "
              f"majú ε² ≥ 0,06 (stredný efekt)",
              f"{len(sig)} z {len(tests)} znakov signifikantných po BH korekcii; "
              f"najväčšie ε²: {top}",
              "Fáza 2.2: ktoré rozdiely sú vecne významné, nie len štatisticky?")


def fig_profile(imp: pd.DataFrame, order: list[str]):
    import matplotlib.pyplot as plt
    Z = pd.DataFrame(StandardScaler().fit_transform(imp[FEAT]), columns=FEAT)
    Z["g"] = imp["skupina_kvality"].values
    med = Z.groupby("g")[FEAT].median().reindex(order)
    fig, ax = plt.subplots(figsize=(9.4, 4.2))
    im = ax.imshow(med.T.values, cmap=vz.CMAP_DIV, vmin=-1.2, vmax=1.2, aspect="auto")
    ax.set_yticks(range(len(FEAT)), [LABELS_SK[c] for c in FEAT], fontsize=9)
    ax.set_xticks(range(len(order)), [g.replace(" (", "\n(") for g in order], fontsize=9)
    for i in range(len(FEAT)):
        for k in range(len(order)):
            v = med.T.values[i, k]
            ax.text(k, i, f"{v:+.2f}", ha="center", va="center", fontsize=8.6,
                    color="white" if abs(v) > 0.75 else INK)
    ax.set_ylabel(None)
    fig.colorbar(im, ax=ax, shrink=0.85, label="mediánový z-score oproti všetkým vzorkám")
    vz.finish(fig, "g06_group_profile_heatmap.png",
              "Profil kvalitatívnych skupín: alkohol a sírany nahor, prchavé kyseliny nadol",
              "mediány z-score znakov (MICE imputovaná matica, n=1 599); "
              "kladná farba = nad priemerom datasetu",
              "Fáza 2.2: existuje jeden zajednotnýny „kvalitný chemický profil“?")


def fig_corr(obs: pd.DataFrame, M: dict):
    import matplotlib.pyplot as plt
    R = obs[FEAT].corr(method="spearman")
    P = obs[FEAT].corr(method="spearman")
    n = obs[FEAT].notna().sum()
    rho = R.values
    mask = np.triu(np.ones_like(rho, dtype=bool), 1)
    fig, ax = plt.subplots(figsize=(8.2, 6.8))
    im = ax.imshow(rho, cmap=vz.CMAP_DIV, vmin=-1, vmax=1)
    ax.set_xticks(range(len(FEAT)), [LABELS_SK[c] for c in FEAT], rotation=52, ha="right",
                  fontsize=8.6)
    ax.set_yticks(range(len(FEAT)), [LABELS_SK[c] for c in FEAT], fontsize=8.6)
    for i in range(len(FEAT)):
        for k in range(len(FEAT)):
            if i >= k:
                continue
            r = rho[i, k]
            nn = min(n.iloc[i], n.iloc[k])
            se = 1 / np.sqrt(max(nn - 3, 1))
            sig = abs(np.arctanh(r)) > 1.96 * se and i != k
            ax.text(k, i, f"{r:+.2f}" + ("*" if sig else ""), ha="center", va="center",
                    fontsize=7.8, color="white" if abs(r) > 0.62 else INK,
                    fontweight="bold" if sig else "normal")
    for i in range(len(FEAT) + 1):
        ax.axhline(i - 0.5, color=SURFACE, lw=1.4)
        ax.axvline(i - 0.5, color=SURFACE, lw=1.4)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Spearmanova rho")
    iu = np.triu_indices(len(FEAT), 1)
    pairs = sorted(zip(np.abs(rho[iu]), rho[iu], iu[0], iu[1]), reverse=True)[:3]
    top = ", ".join(f"{LABELS_SK[FEAT[a]]}×{LABELS_SK[FEAT[b]]} {v:+.2f}"
                    for _, v, a, b in pairs)
    M["top_feature_pairs"] = [
        {"a": FEAT[a], "b": FEAT[b], "rho": round(float(v), 3)} for _, v, a, b in pairs]
    vz.finish(fig, "g07_correlation_matrix.png",
              "Znaky nie sú nezávislé – kyseliny, pH a hustota zdieľajú tú istú informáciu",
              "Spearmanova rho na pozorovaných hodnotách; hviezdička = |rho| mimo 95 % CI "
              "(Fisherova transformácia); najsilnejšie pairy: " + top,
              "Fáza 2.2: aká je štruktúra vzťahov medzi znakmi?")


def fig_scatter_key(obs: pd.DataFrame, order: list[str]):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.2, 5.8))
    jx = rng.uniform(-0.012, 0.012, len(obs))
    offs = [(8, 6), (8, -14), (8, 6), (8, -14)]
    d = obs[["volatileAcidity", "alcohol"]].dropna()
    rho = stats.spearmanr(d["alcohol"], d["volatileAcidity"])[0]
    for (g, col), (dx, dy) in zip(zip(order, vz.ORD4), offs):
        m = (obs["skupina_kvality"] == g).values
        ax.scatter(obs.loc[m, "volatileAcidity"] + jx[m], obs.loc[m, "alcohol"],
                   s=16, c=col, alpha=0.55, edgecolors="none", label=g)
        cx = obs.loc[m, "volatileAcidity"].median()
        cy = obs.loc[m, "alcohol"].median()
        ax.scatter([cx], [cy], s=110, marker="X", c=col, edgecolors=INK, linewidths=1.0,
                   zorder=5)
        ax.annotate(f"{g}\nVA {cx:.2f} · alk {cy:.1f}", (cx, cy), xytext=(dx, dy),
                    textcoords="offset points", fontsize=8.0, color=INK,
                    bbox=dict(boxstyle="round,pad=0.18", fc=SURFACE, ec=AXIS, lw=0.6))
    ax.set_xlabel("Prchavé kyseliny (g/L) – pri vysokých hodnotách vada")
    ax.set_ylabel("Alkohol (% obj.)")
    ax.legend(loc="upper right", fontsize=8.8, title="skupina kvality", title_fontsize=8.8)
    ax.grid(True, alpha=0.5)
    vz.finish(fig, "g08_alcohol_vs_volatile.png",
              "Vysoko kvalitné vína tvoria roh „málo prchavých kyselín, veľa alkoholu“",
              f"X = medián skupiny; n = {len(d)} vzoriek s oboma znakmi; "
              f"ρ(alkohol, prchavé kyseliny) = {rho:.2f}",
              "Fáza 2.2: dajú sa skupiny vidieť v rohu dvoch kľúčových znakov?")


def fig_biplot(imp: pd.DataFrame, order: list[str], M: dict):
    import matplotlib.pyplot as plt
    from sklearn.decomposition import PCA
    Z = StandardScaler().fit_transform(imp[FEAT].values)
    pca = PCA(random_state=SEED).fit(Z)
    S = pca.transform(Z)
    fig, ax = plt.subplots(figsize=(8.6, 6.2))
    for g, col in zip(order, vz.ORD4):
        m = (imp["skupina_kvality"] == g).values
        ax.scatter(S[m, 0], S[m, 1], s=14, c=col, alpha=0.5, edgecolors="none", label=g)
        cx, cy = S[m, 0].mean(), S[m, 1].mean()
        ax.scatter([cx], [cy], s=150, marker="X", c=col, edgecolors=INK,
                   linewidths=1.0, zorder=6)
    L = pca.components_[:2].T
    SKALA = 3.4
    # popisky len pre znaky s podstatným pretavením v rovine PC1–PC2; krátke
    # vektory by sa zhlukli k stredu a popisky by sa neprečítateľne prekrývali
    rad = np.hypot(L[:, 0], L[:, 1]) * SKALA
    prah = max(1.30, float(np.quantile(rad, 0.5)))
    popisane = []
    for i, c in enumerate(FEAT):
        ax.annotate("", xy=(L[i, 0] * SKALA, L[i, 1] * SKALA), xytext=(0, 0),
                    arrowprops=dict(arrowstyle="->", color=INK2, lw=1.1,
                                    alpha=1.0 if rad[i] >= prah else 0.45))
        if rad[i] >= prah:
            ax.text(L[i, 0] * (SKALA + 0.45), L[i, 1] * (SKALA + 0.45), LABELS_SK[c],
                    fontsize=8.4, color=INK, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.16", fc=SURFACE, ec="none", alpha=0.75))
            popisane.append(LABELS_SK[c])
    M["pca_loadings_popisane"] = popisane
    M["pca_loadings_prah"] = round(prah, 2)
    # osové medze podľa 0,5.–99,5. percentila – inak niekoľko odľahlých vzoriek
    # roztiahne os do ±15 a mrak bodov (a teda aj skupiny) sa scvoknuce do bodu
    lo = np.percentile(S[:, :2], 0.5, axis=0) - 0.7
    hi = np.percentile(S[:, :2], 99.5, axis=0) + 0.7
    ax.set_xlim(lo[0], hi[0])
    ax.set_ylim(lo[1], hi[1])
    ax.axhline(0, color="#c3b8b0", lw=0.8)
    ax.axvline(0, color="#c3b8b0", lw=0.8)
    ax.set_xlabel(f"PC1 – {pca.explained_variance_ratio_[0] * 100:.1f} % rozptylu")
    ax.set_ylabel(f"PC2 – {pca.explained_variance_ratio_[1] * 100:.1f} % rozptylu")
    ax.legend(loc="lower left", fontsize=8.8, title="skupina kvality (X = ťažisko)",
              title_fontsize=8.8)
    ax.grid(True, alpha=0.4)
    M["pca_var1"] = round(float(pca.explained_variance_ratio_[0]), 4)
    M["pca_var12"] = round(float(pca.explained_variance_ratio_[:2].sum()), 4)
    vz.finish(fig, "g09_pca_biplot_groups.png",
              "V prvých dvoch rozmeroch sa štyri skupiny takmer prekrývajú – kvalita nie je "
              "hlavný rozmer dát",
              f"PC1 {M['pca_var1'] * 100:.1f} %, PC1+PC2 {M['pca_var12'] * 100:.1f} % "
              f"chemického rozptylu; MANOVA Wilksova lambda {M.get('manova_wilks', float('nan')):.3f}; "
              f"popísaných {len(popisane)} z 11 znakov (vektory dlhšie ako "
              f"{prah:.1f} SD, ostatné sú v rovine PC1–PC2 krátké)",
              "Fáza 2.2/3: je kvalita hlavný smer premenlivosti dát?")


# =============================================================================

def main():
    obs = pd.read_csv(DATA_PROCESSED / "wine_sentinel_clean.csv")     # primárne: pozorované
    imp = pd.read_csv(DATA_PROCESSED / "wine_main.csv")               # multivariačne: MICE #1
    stack = np.load(DATA_PROCESSED / "imputations_chem.npz")["X"]     # 10 x n x p
    for d in (obs, imp):
        d["skupina_kvality"] = assign_group(d[TARGET])
    order = GROUP_ORDER_4
    M: dict = {"primary_data": "pozorované hodnoty (bez imputácie) – univariačné testy",
               "multivariate_data": "MICE imputácia #1 (n=1599)",
               "groups": QUALITY_GROUPS_4, "group_order": order,
               "group_n_obs": {g: int((obs["skupina_kvality"] == g).sum()) for g in order},
               "group_n_imp": {g: int((imp["skupina_kvality"] == g).sum()) for g in order},
               "seed": SEED, "n_boot": N_BOOT, "n_perm": N_PERM}

    print("== A: Kandidátske členenia ==")
    adj = adjacent_scores(obs)
    adj.to_csv(TABLES / "quality_adjacent_boundaries.csv", index=False, encoding="utf-8-sig")
    print(adj[["hranica", "n_nizsi", "n_vyssi", "vzdialenost_d", "permutačne_p",
               "delta_alcohol", "delta_volatileAcidity", "podporena"]].to_string(index=False))
    supported = {st for st, s in zip(adj["stupne"], adj["podporena"]) if s}
    print("  permutačne podložené hranice:", sorted(supported))

    ptab, ref = partition_scores(obs, imp, supported)
    ptab.to_csv(TABLES / "quality_partition_comparison.csv", index=False, encoding="utf-8-sig")
    print(ptab.to_string(index=False))

    mp = manova_for_partitions(imp)
    mp.to_csv(TABLES / "quality_partition_manova.csv", index=False, encoding="utf-8-sig")
    M["partition_comparison"] = ptab.to_dict(orient="records")
    M["partition_manova"] = mp.to_dict(orient="records")
    M["kmeans_reference_silhouette"] = {str(k): round(v, 4) for k, v in ref.items()}

    print("\n== B: Porovnanie 4 skupín ==")
    desc = describe_groups(obs, order)
    desc.to_csv(TABLES / "quality_group_descriptives.csv", index=False, encoding="utf-8-sig")

    tests = tests_groups(obs, order, imp_stack=stack)
    tests.to_csv(TABLES / "quality_group_tests.csv", index=False, encoding="utf-8-sig")
    print(tests[["popis", "n", "epsilon2_KW", "q_KW_BH", "F_Welch", "p_Welch",
                 "p_Levene"]].to_string(index=False))

    post = pd.concat([dunn_posthoc(obs, order, c, "skupina_kvality")
                      for c in tests["premenná"].tolist()], ignore_index=True)
    post.to_csv(TABLES / "quality_group_dunn_posthoc.csv", index=False, encoding="utf-8-sig")
    sig = post[post["q_BH"] < 0.05]
    M["dunn_pairs_tested"] = int(len(post))
    M["dunn_pairs_significant"] = int(len(sig))
    M["dunn_nonsig_pairs"] = post.loc[post["q_BH"] >= 0.05,
                                      ["premenná", "skupina_A", "skupina_B", "q_BH"]] \
        .assign(premenná=lambda d: d["premenná"].map(LABELS_SK)) \
        .round(4).to_dict(orient="records")

    man = manova_main(imp, order)
    M["manova"] = man
    w = man["Wilks' lambda"]
    M["manova_wilks"] = w["hodnota"]
    print(f"  MANOVA (4 skupiny, 11 znakov): Wilks lambda {w['hodnota']:.4f}, "
          f"F({w['df_ciselny']:.0f},{w['df_menovovatel']:.0f}) = {w['F']:.2f}, "
          f"p = {w['p']:.3g}, permutačne p = {man['permutačný_test']['p_perm']:.4f} "
          f"(krit. lambda {man['permutačný_test']['kritická_lambda_005']:.4f})")

    # veľkosť efektu pre dvojicu 5 vs 6 – kľúčové pre zdôvodnenie členenia
    m5 = obs[obs[TARGET] == 5]
    m6 = obs[obs[TARGET] == 6]
    M["split_5_vs_6"] = {
        c: {"cliffs_delta": round(cliffs_delta(m5[c], m6[c]), 4),   # kladné = vyššie pri 6
            "p": float(stats.mannwhitneyu(m6[c].dropna(), m5[c].dropna(),
                                          alternative="two-sided")[1])}
        for c in FEAT}
    q56 = multipletests([v["p"] for v in M["split_5_vs_6"].values()], method="fdr_bh")[1]
    for c, q in zip(FEAT, q56):
        M["split_5_vs_6"][c]["q_BH"] = float(q)
    M["split_5_vs_6_significant"] = int(sum(q < 0.05 for q in q56))

    # grafy
    fig_partitions(ptab, adj, ref, M)
    fig_adjacent(adj)
    fig_boxes(obs, order, tests, post)
    fig_violins(obs, order)
    fig_effects(tests)
    fig_profile(imp, order)
    fig_corr(obs, M)
    fig_scatter_key(obs, order)
    fig_biplot(imp, order, M)
    vz.save_manifest("s03_quality_groups.py")

    M["epsilon2_ranking"] = [
        {"premenná": r["premenná"], "popis": r["popis"], "epsilon2": r["epsilon2_KW"],
         "q_BH": round(float(r["q_KW_BH"]), 6), "median_nizka": r[f"median_{order[0]}"],
         "median_vysoka": r[f"median_{order[-1]}"],
         "rozdiel": r["rozdiel_vysoka_minus_nizka"]}
        for _, r in tests.iterrows()]
    M["n_significant_q05"] = int((tests["q_KW_BH"] < 0.05).sum())
    M["n_large_effect"] = int((tests["epsilon2_KW"] >= 0.14).sum())

    (TESTS / "quality_groups.json").write_text(
        json.dumps(M, indent=1, ensure_ascii=False, default=j), encoding="utf-8")
    print(f"\nS03 hotový → {TESTS / 'quality_groups.json'}")
    return M


if __name__ == "__main__":
    main()
