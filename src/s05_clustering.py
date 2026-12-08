"""S05 – Neřízené zhlukovanie: existujú v dátach „skupiny vín“ bez znalosti kvality?

ABSOLÚTNY ZÁKAZ FÁZY 4: skóre kvality (quality) ani skupina kvality nesmie vstúpiť
do (a) výberu znakov, (b) škálovania, (c) redukcie rozmerov, (d) fitovania modelu,
(e) výberu počtu zhlukov. Kvalita sa pozerá AŽ POTOM, čo sú zhluky fixnuté –
výhradne na interpretáciu.

Vynútené programovo:
  * assert_no_quality() – kontrola znakov pred každou fázou
  * dáta = wine_main.csv, t. j. MICE imputácia počítaná IZ z chémie
    (kvalita v imputačnom modeli nebola – pozri s02, rozhodnutie P4)
  * všetky indexy pre výber k počítané z matice bez cieľa
  * s07_validacia.py navyše staticky kontrola, že sa „quality“ v tomto súbore
    nepoužíva na fit, scale ani výber k

Rozhodnutia o príprave dát (každé zdôvodnené):
  Z1 matica = 11 chemických znakov, n = 1 599 (žiadne derivované premenné)
  Z2 log1p pre zošikmené znaky (rovnaká transformácia ako pri imputácii)
  Z3 StandardScaler – bez škálovania by zhlukovanie riadili jednotky (mg/L vs. % obj.)
  Z4 duplicity PONECHANÉ (rovnaké chemické profily v dátach reálne sú a zhlukovanie
     nie je predikcia, takže nedochádza k uniknutiu informačného cieľa);
     citlivosť: dedup verzia
  Z5 citlivosť na odľahlé hodnoty: winsorizácia 1 %/99 %
  Z6 k vybrané konsenzom piatich indexov, nie jedným indexom

Výstupy: results/tables/cluster_*.csv, results/statistical_tests/clustering.json,
         grafy c01–c08, data/processed/cluster_labels.npy.
"""

from __future__ import annotations

import json
import warnings
from collections import Counter

import numpy as np
import pandas as pd
from scipy import stats
from scipy.cluster.hierarchy import cophenet, dendrogram, linkage
from scipy.spatial.distance import pdist, squareform
from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score,
                             davies_bouldin_score, silhouette_samples,
                             silhouette_score)
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

import wine_viz as vz
from wine_config import (
    DATA_PROCESSED, FEAT, GROUP_ORDER_4, INK, INK2, LABELS_SK, LOG1P, MUTED,
    SEED, SURFACE, TABLES, TARGET, TESTS, UNITS_SHORT,
)

warnings.filterwarnings("ignore")
K_RANGE = list(range(2, 9))          # 2..8 zhlukov
N_GAP = 20                            # referencia pre gap štatistiku
N_BOOT_STAB = 100                     # bootstrap stabilita zhlukov


def j(x):
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    return x


# =============================================================================
# OCHRANA PROTI ÚNIKU KVALITY
# =============================================================================

FORBIDDEN = {"quality", "skupina_kvality", "kvalita", "kvalita_skupina", "cukor_typ"}


def assert_no_quality(X, phase: str) -> bool:
    """Kontrola, že v matici pre neřízenú fázu nie je žiadny derivát kvality.

    Argumentom je buď DataFrame (kontrola stĺpcov) alebo np.ndarray
    (kontrola, že počet stĺpcov sedí presne na FEAT – t. j. nič sa nepridalo).
    """
    if hasattr(X, "columns"):
        bad = set(X.columns) & FORBIDDEN
        if bad:
            raise AssertionError(f"ÚNIK KVALITY vo fáze „{phase}“: stĺpce {sorted(bad)}")
    elif isinstance(X, np.ndarray) and X.ndim == 2 and X.shape[1] != len(FEAT):
        raise AssertionError(f"matica vo fáze „{phase}“ má {X.shape[1]} stĺpcov, "
                             f"očakávaných {len(FEAT)}")
    return True


# =============================================================================
# PRÍPRAVA DÁT
# =============================================================================

def build_matrix(df: pd.DataFrame, winsor=False):
    """Chemické znaky -> (voliteľná winsorizácia) -> log1p -> standardizácia."""
    d = df[FEAT].copy()
    assert_no_quality(d, "výber znakov")
    if winsor:
        for c in FEAT:
            lo, hi = d[c].quantile([0.01, 0.99])
            d[c] = d[c].clip(lo, hi)
    t = d.copy()
    for c in LOG1P:
        t[c] = np.log1p(t[c])
    X = StandardScaler().fit_transform(t.to_numpy())
    assert_no_quality(X, "škálovanie / matica pre fitovanie")
    return X, d


def sse(X, lab):
    """Within-cluster suma štvorcov (elbow kritérium)."""
    cent = np.array([X[lab == c].mean(0) for c in np.unique(lab)])
    return float(((X - cent[lab]) ** 2).sum())


def gap_statistic(X, kmax=max(K_RANGE), B=N_GAP, seed=SEED):
    """Gap štatistika (Tibshirani et al.): log(W_k) skutočných dát mínus
    priemerné log(W_k) na referenčných dátach z rovnomerného rozdelenia
    v obale dát. Rozhoduje pravidlo 1 SE."""
    rng = np.random.default_rng(seed)
    lo, hi = X.min(0), X.max(0)
    ref = np.empty((B, kmax))
    for b in range(B):
        Xref = rng.uniform(lo, hi, size=X.shape)
        for k in range(1, kmax + 1):
            ref[b, k - 1] = KMeans(k, n_init=10, random_state=seed).fit(Xref).inertia_
    real = np.array([KMeans(k, n_init=10, random_state=seed).fit(X).inertia_
                     for k in range(1, kmax + 1)])
    # Tibshirani: gap = E_b[log W_ref] – log W (priemer LOGaritmov, nie logaritmus
    # priemeru) a SE je rozptyl log W_ref, nie rozptyl W_ref (inak by SE bolo v
    # ránu stoviek a pravidlo 1 SE by nerozhodovalo nič).
    logref = np.log(ref)
    gap = logref.mean(0) - np.log(real)
    sk = logref.std(0, ddof=1) * np.sqrt(1 + 1 / B)
    ok = gap[:-1] >= gap[1:] - sk[1:]
    kstar = int(np.argmax(ok) + 1) if ok.any() else kmax
    return {"k": list(range(1, kmax + 1)), "gap": gap.tolist(), "sk": sk.tolist(),
            "k_podla_1se": kstar, "log_W": np.log(real).tolist(),
            # prírastok gapu pri prechode z k na k+1 a či presiahne 1 SE
            "prirastok": np.diff(gap).round(4).tolist(),
            "prirastok_nad_se": [bool(d > s) for d, s in zip(np.diff(gap), sk[1:])]}


# =============================================================================
# VÝBER METÓDY A k  (VŠETKO BEZ KVALITY)
# =============================================================================

def evaluate(X):
    """Indexy pre K-Means, Ward a GMM; DBSCAN bez predvoľby k. Kvalita nikde."""
    rows = []
    for k in K_RANGE:
        km = KMeans(k, n_init=25, random_state=SEED).fit(X)
        ag = AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(X)
        gm = GaussianMixture(k, covariance_type="tied", n_init=5,
                             random_state=SEED).fit_predict(X)
        for name, lab in [("K-Means", km.labels_), ("Ward", ag), ("GMM (tied)", gm)]:
            rows.append({"metóda": name, "k": k,
                         "silhouette": float(silhouette_score(X, lab)),
                         "davies_bouldin": float(davies_bouldin_score(X, lab)),
                         "calinski_harabasz": float(calinski_harabasz_score(X, lab)),
                         "inertia": sse(X, lab)})
    idx = pd.DataFrame(rows)
    # DBSCAN – k nevoliame, vyplynie; eps z k-distancie (k = 2·dim), 92. percentil
    d = squareform(pdist(X))
    kdist = np.sort(d, axis=1)[:, 2 * X.shape[1]]
    eps = float(np.percentile(kdist, 92))
    db = DBSCAN(eps=eps, min_samples=15).fit(X)
    labs = db.labels_
    n_db = int(len(set(labs) - {-1}))
    nebuk = labs != -1
    dbscan_info = {"eps_92_percentil_k_distancie": round(eps, 4), "min_samples": 15,
                   "n_zhlukov": n_db, "n_hluk": int((~nebuk).sum()),
                   "silhouette_mimo_hluku": (round(float(silhouette_score(X[nebuk], labs[nebuk])), 4)
                                             if n_db > 1 else None)}
    return idx, dbscan_info


def stability(X, labels, n_boot=N_BOOT_STAB, seed=SEED):
    """Bootstrap stabilita: ARI zhlukovania na náhodnej 80 % podmnožine
    oproti referenčnému označeniu na tej istej podmnožine."""
    rng = np.random.default_rng(seed)
    k = int(labels.max())
    aris = []
    for _ in range(n_boot):
        idx = rng.choice(len(X), size=int(0.8 * len(X)), replace=False)
        sub = KMeans(k, n_init=10, random_state=int(rng.integers(1e6))).fit(X[idx])
        aris.append(adjusted_rand_score(labels[idx], sub.labels_))
    return {"n_bootstrap": n_boot, "ARI_priemer": round(float(np.mean(aris)), 4),
            "ARI_SD": round(float(np.std(aris, ddof=1)), 4),
            "ARI_min": round(float(np.min(aris)), 4),
            "ARI_2_5_percentil": round(float(np.percentile(aris, 2.5)), 4)}


def cross_imputation_agreement(stack: np.ndarray, k: int, seed=SEED):
    """Rovnaký postup na všetkých 10 MICE imputáciách – držia zhluky aj pri
    inej realization imputovaní? (opäť bez kvality)."""
    labs0, aris = None, []
    for i in range(stack.shape[0]):
        t = pd.DataFrame(stack[i], columns=FEAT)
        for c in LOG1P:
            t[c] = np.log1p(t[c])
        Xi = StandardScaler().fit_transform(t.to_numpy())
        lab = KMeans(k, n_init=25, random_state=seed).fit_predict(Xi)
        if i == 0:
            labs0 = lab
        else:
            aris.append(adjusted_rand_score(labs0, lab))
    return {"ARI_medzi_imputaciami_priemer": round(float(np.mean(aris)), 4),
            "ARI_min": round(float(np.min(aris)), 4),
            "ARI_max": round(float(np.max(aris)), 4), "m": len(aris) + 1}


def choose_k(idx: pd.DataFrame, gap: dict, method="K-Means"):
    """Konsenzus indexov: silhouette max, DB min, CH max, elbow (lom krivky), gap 1-SE."""
    d = idx[idx["metóda"] == method].set_index("k")
    ks = d.index.to_numpy()
    w = np.log(d["inertia"].to_numpy())
    d2 = np.diff(w, 2)                      # druhá diferenci -> vrchol lomu
    elbow = int(ks[1:-1][np.argmax(np.abs(d2))]) if len(d2) else int(ks[0])
    votes = {"silhouette": int(d["silhouette"].idxmax()),
             "davies_bouldin": int(d["davies_bouldin"].idxmin()),
             "calinski_harabasz": int(d["calinski_harabasz"].idxmax()),
             "elbow": elbow, "gap_1se": int(gap["k_podla_1se"])}
    mode, n_mode = Counter(votes.values()).most_common(1)[0]
    return {"hlasy": votes, "konsenzus_modus": int(mode), "pocet_hlasov_modu": int(n_mode),
            "priemer_hlasov": round(float(np.mean(list(votes.values()))), 2)}


# =============================================================================
# INTERPRETÁCIA (až tu smie prísť kvalita)
# =============================================================================

def profile(Xz, lab, raw: pd.DataFrame):
    """Profil zhlukov: mediány surových hodnôt + priemerné z-skóre (smer od celku)."""
    med = raw.groupby(lab)[FEAT].median()
    z = pd.DataFrame(Xz, columns=FEAT).groupby(lab).mean()
    n = pd.Series(lab).value_counts().sort_index()
    out = med.copy()
    out.insert(0, "n", n)
    out.insert(1, "podiel_pct", (100 * n / len(lab)).round(1))
    for c in FEAT:
        out[f"z_{c}"] = z[c].round(2)
    return med, z, out.reset_index().rename(columns={"index": "zhluk"})


def name_clusters(z: pd.DataFrame) -> dict:
    """Popisný názov zhluku z troch najsilnejších kladných a záporných odchýlok."""
    names = {}
    for c in z.index:
        s = z.loc[c].sort_values()
        plus = [LABELS_SK[x].lower() for x, v in s.tail(3)[::-1].items() if v > 0.15]
        minus = [LABELS_SK[x].lower() for x, v in s.head(3).items() if v < -0.15]
        parts = []
        if plus:
            parts.append("viac: " + ", ".join(plus))
        if minus:
            parts.append("menej: " + ", ".join(minus))
        names[c] = " | ".join(parts) if parts else "bez výraznej odchýlky od priemeru"
    return names


def quality_after(raw_full: pd.DataFrame, lab, k: int):
    """Kvalita PRIDANÁ AŽ PO zhlukovaní: distribúcia, χ², Cramérovo V, Kruskal–Wallis."""
    d = raw_full.copy()
    d["zhluk"] = lab
    tab = pd.crosstab(d["zhluk"], d["skupina_kvality"]).reindex(
        columns=GROUP_ORDER_4, fill_value=0)
    chi2, p, dof, _ = stats.chi2_contingency(tab.to_numpy())
    n = int(tab.to_numpy().sum())
    cramers = float(np.sqrt(chi2 / (n * (min(tab.shape) - 1))))
    kw = stats.kruskal(*[d.loc[d["zhluk"] == c, TARGET].to_numpy() for c in range(1, k + 1)])
    rows = []
    for c in range(1, k + 1):
        s = d[d["zhluk"] == c]
        rows.append({
            "zhluk": c, "n": int(len(s)), "podiel_pct": round(100 * len(s) / len(d), 1),
            "medián_kvality": round(float(s[TARGET].median()), 2),
            "priemer_kvality": round(float(s[TARGET].mean()), 3),
            "podiel_NÍZKA_pct": round(100 * float((s["skupina_kvality"] == GROUP_ORDER_4[0]).mean()), 1),
            "podiel_STREDNIE_NÍZKA_pct": round(100 * float((s["skupina_kvality"] == GROUP_ORDER_4[1]).mean()), 1),
            "podiel_STREDNIE_VYSOKÁ_pct": round(100 * float((s["skupina_kvality"] == GROUP_ORDER_4[2]).mean()), 1),
            "podiel_VYSOKÁ_pct": round(100 * float((s["skupina_kvality"] == GROUP_ORDER_4[3]).mean()), 1)})
    qt = pd.DataFrame(rows)
    pw = []
    for a in range(1, k + 1):
        for b in range(a + 1, k + 1):
            da = d.loc[d["zhluk"] == a, TARGET]
            db_ = d.loc[d["zhluk"] == b, TARGET]
            u = stats.mannwhitneyu(da, db_)
            pw.append({"zhluk_A": a, "zhluk_B": b, "U": float(u.statistic),
                       "p": float(u.pvalue),
                       "p_Bonferroni": min(1.0, float(u.pvalue) * k * (k - 1) / 2),
                       "pravdepodobnost_prevahy": round(float(2 * u.statistic / (len(da) * len(db_)) - 1), 3)})
    return (tab, qt, pd.DataFrame(pw),
            {"chi2": float(chi2), "p": float(p), "dof": int(dof),
             "cramers_V": round(cramers, 4), "kruskal_H": float(kw.statistic),
             "kruskal_p": float(kw.pvalue)})


# =============================================================================
# GRAFY c01 – c08
# =============================================================================

def fig_indices(idx: pd.DataFrame, gap: dict, chosen: dict, dbscan_info: dict):
    import matplotlib.pyplot as plt
    mets = list(idx["metóda"].unique())
    fig, axs = plt.subplots(1, 4, figsize=(13.4, 4.0))
    for i, met in enumerate(mets):
        d = idx[idx["metóda"] == met]
        ls = "-" if met == "K-Means" else "--"
        col = vz.CAT[i % 4]
        axs[0].plot(d["k"], d["silhouette"], ls, marker="o", color=col, label=met)
        axs[1].plot(d["k"], d["davies_bouldin"], ls, marker="o", color=col, label=met)
        axs[2].plot(d["k"], np.log10(d["calinski_harabasz"]), ls, marker="o", color=col, label=met)
    axs[3].plot(gap["k"], gap["gap"], "-o", color=vz.CAT[0], label="gap")
    axs[3].fill_between(gap["k"], np.array(gap["gap"]) - np.array(gap["sk"]),
                        np.array(gap["gap"]) + np.array(gap["sk"]),
                        color=vz.CAT[0], alpha=0.18, label="± 1 SE")
    axs[3].axvline(chosen["konsenzus_modus"], ls=":", color=INK2, lw=1.4)
    tituly = [("Silhouette", "vyššie = lepšie"), ("Davies–Bouldin", "nižšie = lepšie"),
              ("Calinski–Harabasz", "vyššie = lepšie (log. os)"),
              ("Gap štatistika", "vyššie = lepšie; pás = ± 1 SE")]
    for ax, (ttl, poz) in zip(axs, tituly):
        ax.set_title(ttl, fontsize=10, pad=15)     # smer čítame pod titulkom, aby sa
        ax.text(0.5, 1.005, poz, transform=ax.transAxes,     # panely neprekrývali
                ha="center", va="bottom", fontsize=8.0, color=INK2)
        ax.set_xlabel("počet zhlukov k")
        ax.set_xticks(gap["k"] if "Gap" in ttl else K_RANGE)
        ax.grid(alpha=0.5)
    axs[0].legend(fontsize=8.2)
    axs[3].legend(fontsize=8.2)
    votes = ", ".join(f"{kk} = {vv}" for kk, vv in chosen["hlasy"].items())
    rozsah = f"{min(chosen['hlasy'].values())} – {max(chosen['hlasy'].values())}"
    vz.finish(fig, "c01_cluster_indices.png",
              f"Indexy sa na počte zhlukov nezhodujú (hlasy {rozsah}) – "
              "skonzervatívna voľba sú dva zhluky",
              f"kvalitu žiadny index nevidel; hlasovanie indexov (K-Means): {votes} → "
              f"modus k = {chosen['konsenzus_modus']} ({chosen['pocet_hlasov_modu']}× z "
              f"{len(chosen['hlasy'])} hlasov); DBSCAN bez predvoľby zvolil "
              f"{dbscan_info['n_zhlukov']} zhlukov + {dbscan_info['n_hluk']} vzoriek v hluku",
              "Fáza 4.2: koľko prirodzených skupín vína v dátach je?")


def fig_silhouette(Xz, lab, k):
    import matplotlib.pyplot as plt
    s = silhouette_samples(Xz, lab)
    sc = silhouette_score(Xz, lab)
    fig, ax = plt.subplots(figsize=(8.2, 4.8))
    y = 0
    for c in sorted(np.unique(lab)):
        v = np.sort(s[lab == c])
        ax.barh(np.arange(y, y + len(v)) + 0.5, v, color=vz.CAT[(c - 1) % 4], height=1.0)
        ax.text(-0.97, y + len(v) / 2, f"zlupek {c}  (n = {len(v)})", va="center", ha="left",
                fontsize=8.6, color=INK)
        y += len(v) + 10
    ax.axvline(sc, ls="--", color=INK2, lw=1.2)
    ax.text(sc + 0.015, 8, f"priemer {sc:.2f}", fontsize=8.8, color=INK2)
    ax.set_xlim(-1, 1)
    ax.set_yticks([])
    ax.set_xlabel("silhouette koeficient jednotlivých vzoriek")
    ax.grid(axis="x", alpha=0.5)
    vz.finish(fig, "c02_silhouette_profile.png",
              "Príslušnosť k zhluku je slabá – hranice sú husté, nie ostré",
              f"priemerné silhouette = {sc:.3f} pri k = {k}; záporné hodnoty má "
              f"{int((s < 0).sum())} vzoriek ({100 * (s < 0).mean():.1f} %), "
              "ktoré sedia lepšie v inom zhluku",
              "Metóda: ako súdržné sú zhluky vnútorne?")


def fig_dendrogram(Xz, lab, k):
    import matplotlib.pyplot as plt
    Z = linkage(Xz, "ward")
    coph_r, _ = cophenet(Z, pdist(Xz))
    fig, ax = plt.subplots(figsize=(9.6, 4.2))
    dendrogram(Z, ax=ax, truncate_mode="level", p=4, no_labels=True,
               color_threshold=0, above_threshold_color=INK2)
    rez = float(np.quantile(Z[:, 2], 1 - 1.0 / k))
    ax.axhline(rez, ls="--", color=vz.CAT[0], lw=1.5)
    ax.text(ax.get_xlim()[1] * 0.97, rez * 1.03, f"rez pre k = {k}", fontsize=8.6,
            color=vz.CAT[0], va="bottom", ha="right")   # ha=right, aby popis nevyšiel z grafu
    ax.set_ylabel("vzdialenosť spájania (Ward)")
    ax.set_xlabel("vzorky (zrútené po 4 úrovniach stromu)")
    ax.grid(axis="y", alpha=0.5)
    vz.finish(fig, "c03_dendrogram_ward.png",
              "Hierarchická štruktúra je plochá – zhluky sú skôr kontinuum než ostrovy",
              f"kofenetická korelácia stromu so vzdialenosťami {coph_r:.3f}; "
              f"rez pre k = {k} vytvára {int(len(np.unique(lab)))} zhlukov",
              "Metóda: dá sa rozdeliť kontinuum viničov na stromom oddelené vetvy?")


def fig_pca(Xz, lab, k, names):
    import matplotlib.pyplot as plt
    pca = PCA(2, random_state=SEED).fit(Xz)
    S = pca.transform(Xz)
    fig, ax = plt.subplots(figsize=(9.0, 6.2))
    for c in sorted(np.unique(lab)):
        m = lab == c
        ax.scatter(S[m, 0], S[m, 1], s=16, c=vz.CAT[(c - 1) % 4], alpha=0.55,
                   edgecolors="none", label=f"zlupek {c} · {int(m.sum())} vín")
        ax.scatter([S[m, 0].mean()], [S[m, 1].mean()], s=180, marker="X",
                   c=vz.CAT[(c - 1) % 4], edgecolors=INK, linewidths=1.0, zorder=6)
    ax.set_xlabel(f"PC1 – {pca.explained_variance_ratio_[0] * 100:.1f} % rozptylu")
    ax.set_ylabel(f"PC2 – {pca.explained_variance_ratio_[1] * 100:.1f} % rozptylu")
    ax.legend(fontsize=8.4, loc="upper right", title="zhluky (len chémia, bez kvality)",
              title_fontsize=8.6)
    ax.grid(alpha=0.45)
    var12 = float(pca.explained_variance_ratio_[:2].sum())
    vz.finish(fig, "c04_cluster_pca.png",
              "Zhluky sú v hlavnej rovine dát pretavené, ale prekrývajú sa",
              f"PC1+PC2 = {100 * var12:.1f} % chemického rozptylu pri k = {k}; vstupovalo "
              "11 chemických znakov, žiadny neobsahoval informáciu o kvalite; "
              "chemickú identitu zhlukov (čo majú viac/menej) ukazuje mapa c05",
              "Fáza 4.3: kde zhluky ležia v rozmeroch chemie?")
    return {"pca_var1": round(float(pca.explained_variance_ratio_[0]), 4),
            "pca_var12": round(var12, 4)}


def fig_heatmap(z: pd.DataFrame, names: dict):
    import matplotlib.pyplot as plt
    Zm = z[FEAT].to_numpy()
    vmax = float(np.abs(Zm).max())
    fig, ax = plt.subplots(figsize=(11.0, max(3.0, 1.1 + 0.85 * Zm.shape[0])))
    im = ax.imshow(Zm, cmap=vz.CMAP_DIV, vmin=-vmax, vmax=vmax, aspect="auto")
    # dva zhluky = nízka postava, preto popisky os x nesmú mať dva riadky –
    # inak sa zliepajú; jednotky dáme do popisku osi
    ax.set_xticks(range(len(FEAT)), [LABELS_SK[c] for c in FEAT], fontsize=8.4,
                  rotation=38, ha="right", rotation_mode="anchor")
    ax.set_xlabel("chemický znak · jednotky: alkohol % obj., kyseliny/chloridy/sírany g/L, "
                  "SO₂ mg/L, hustota g/cm³, pH bez jednotky")
    ax.set_yticks(range(Zm.shape[0]),
                  [f"zlupek {i + 1}: {names[i + 1][:52]}" for i in range(Zm.shape[0])],
                  fontsize=8.6)
    for i in range(Zm.shape[0]):
        for k in range(Zm.shape[1]):
            ax.text(k, i, f"{Zm[i, k]:+.2f}", ha="center", va="center", fontsize=8.2,
                    color="white" if abs(Zm[i, k]) > 0.62 * vmax else INK)
    ax.set_xticks(np.arange(-0.5, len(FEAT), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, Zm.shape[0], 1), minor=True)
    ax.grid(which="minor", color=SURFACE, lw=2)
    ax.tick_params(which="both", length=0)
    cb = fig.colorbar(im, ax=ax, shrink=0.8, pad=0.02)
    cb.set_label("priemerné z-skóre oproti všetkým vínam", fontsize=8.6)
    top = "; ".join(f"zlupek {i + 1}: " + ", ".join(
        f"{LABELS_SK[c]} {z.loc[i + 1, c]:+.2f}"
        for c in z.loc[i + 1].abs().sort_values(ascending=False).head(2).index)
        for i in range(Zm.shape[0]))
    vz.finish(fig, "c05_cluster_heatmap.png",
              "Každý zhluk má čitateľnú chemickú identitu – najvýraznejšie sú alkohol "
              "a prchavé kyseliny",
              "farba = priemerné z-skóre znaku v zhluku (kladné = viac než priemer dát); " + top,
              "Fáza 4.3: čím sa zhluky chemicky líšia?")


def fig_radar(z: pd.DataFrame):
    import matplotlib.pyplot as plt
    order = ["alcohol", "volatileAcidity", "sulphates", "citricAcid", "fixedAcidity",
             "residualSugar", "density", "pH", "chlorides", "totalSulfurDioxide"]
    ang = np.linspace(0, 2 * np.pi, len(order), endpoint=False).tolist()
    ang += ang[:1]
    fig, ax = plt.subplots(figsize=(7.6, 7.2), subplot_kw=dict(polar=True))
    for i, c in enumerate(z.index):
        v = np.clip(z.loc[c, order].to_numpy(), -2, 2)
        v = (v + 2) / 4.0                       # spoločná škála pre všetky zhluky
        vv = np.concatenate([v, [v[0]]])
        ax.plot(ang, vv, color=vz.CAT[i % 4], lw=2.0, label=f"zlupek {c}")
        ax.fill(ang, vv, color=vz.CAT[i % 4], alpha=0.10)
    ax.set_xticks(ang[:-1])
    ax.set_xticklabels([LABELS_SK[c] for c in order], fontsize=8.6)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["−2", "−1", "0", "+1", "+2"], fontsize=7.8, color=INK2)
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=0.5)
    ax.legend(fontsize=8.6, loc="upper right", bbox_to_anchor=(1.26, 1.10),
              title="z-skóre (orezané na ±2)", title_fontsize=8.4)
    vz.finish(fig, "c06_cluster_radar.png",
              "Radary ukazujú dva protikladné profily: plnšie s nižším pH "
              "a ľahšie s vyššími prchavými kyselinami",
              "10 osí v jednotnej škále z-skóre (nie normalizované po zhluku, inak by "
              "radar klamal); absolútne mediány sú v cluster_medians.csv a v mape c05",
              "Fáza 4.3: ako vyzerá profil zhluku naraz vo všetkých znakoch?")


def fig_quality_after(qt: pd.DataFrame, tab: pd.DataFrame, stat: dict):
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker
    k = len(qt)
    fig, axs = plt.subplots(1, 2, figsize=(11.8, 4.5),
                            gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.34})
    bottom = np.zeros(k)
    rowsum = tab.sum(axis=1).to_numpy()
    for i, g in enumerate(GROUP_ORDER_4):
        v = 100 * tab[g].to_numpy() / rowsum
        axs[0].bar(qt["zhluk"], v, bottom=bottom, color=vz.ORD4[i], edgecolor=SURFACE,
                   linewidth=1.6, label=g)
        for x, (vv, bb) in enumerate(zip(v, bottom)):
            if vv >= 8:          # tenké pásy sa nedajú čitateľne popísať – sú v tabuľke
                axs[0].text(x + 1, bb + vv / 2, f"{vv:.0f} %", ha="center", va="center",
                            fontsize=8.6, color="white" if i >= 2 else INK)
        bottom += v
    axs[0].set_xticks(qt["zhluk"], [f"zlupek {c}" for c in qt["zhluk"]], fontsize=9)
    axs[0].set_ylabel("podiel vzoriek v skupine kvality (%)")
    axs[0].set_ylim(0, 100)
    axs[0].legend(fontsize=8.4, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.16))
    axs[0].grid(axis="y", alpha=0.5)

    axs[1].scatter(qt["priemer_kvality"], qt["podiel_VYSOKÁ_pct"], s=qt["n"] / 6.0 + 40,
                   c=[vz.CAT[(c - 1) % 4] for c in qt["zhluk"]],
                   edgecolors=INK, linewidths=0.8, zorder=4)
    for _, r in qt.iterrows():
        axs[1].annotate(f"zlupek {int(r['zhluk'])}  n = {int(r['n'])}",
                        (r["priemer_kvality"], r["podiel_VYSOKÁ_pct"]),
                        textcoords="offset points", xytext=(10, -4), fontsize=8.4, color=INK2)
    axs[1].set_xlabel("priemerné skóre kvality v zhluku")
    axs[1].set_ylabel("podiel vysoko hodnotených vzoriek (%)")
    axs[1].yaxis.set_major_locator(mticker.MaxNLocator(5))   # inak sa popisky osi zliepu
    axs[1].grid(alpha=0.5)
    axs[1].set_xlim(qt["priemer_kvality"].min() - 0.25, qt["priemer_kvality"].max() + 0.45)
    rng = float(qt["priemer_kvality"].max() - qt["priemer_kvality"].min())
    hi = qt.loc[qt["podiel_VYSOKÁ_pct"].idxmax()]
    lo = qt.loc[qt["podiel_VYSOKÁ_pct"].idxmin()]
    vz.finish(fig, "c07_cluster_quality_after.png",
              "Zhluky vytvorené bez znalosti kvality sa neskôr ukážu ako rôzne kvalitné",
              f"χ²({stat['dof']}) = {stat['chi2']:.1f}, p = {stat['p']:.1e}, "
              f"Cramérovo V = {stat['cramers_V']:.3f}; najlepší zlupek {int(hi['zhluk'])} má "
              f"{hi['podiel_VYSOKÁ_pct']:.1f} % vysoko hodnotených, najhorší "
              f"{int(lo['zhluk'])} len {lo['podiel_VYSOKÁ_pct']:.1f} %; rozdiel priemerneho "
              f"skóre {rng:.2f} bodu; popisy sú len pri pásoch ≥ 8 %, presné podiely má "
              "tabuľka cluster_quality.csv",
              "Fáza 4.4: čo o kvalite prezradia zhluky, až keď sa na ňu pozeráme potom?")


def k_sensitivity(Xz, raw_full, ks=(2, 3, 4), primary=2, n_boot=60, seed=SEED):
    """Čo keby sme volili iné k? Citlivosť, ktorá sa v projektu neskrýva.

    Vráti tabuľku index/stabilita/vzťah ke kvalite pre každé k a navyše
    označí, ktoré k sme vybrali primárne.
    """
    rows = []
    for k in ks:
        lab = KMeans(k, n_init=50, random_state=seed).fit_predict(Xz) + 1
        st = stability(Xz, lab, n_boot=n_boot, seed=seed)
        _, qt, _, q = quality_after(raw_full, lab, k)
        rows.append({"k": int(k),
                     "silhouette": round(float(silhouette_score(Xz, lab)), 4),
                     "davies_bouldin": round(float(davies_bouldin_score(Xz, lab)), 4),
                     "ARI_bootstrap": st["ARI_priemer"], "ARI_min": st["ARI_min"],
                     "cramers_V_kvalita": q["cramers_V"],
                     "p_chi2": q["p"],
                     "min_podiel_VYSOKÁ_pct": float(qt["podiel_VYSOKÁ_pct"].min()),
                     "max_podiel_VYSOKÁ_pct": float(qt["podiel_VYSOKÁ_pct"].max()),
                     "rozpätie_VYSOKÁ_pct": round(float(qt["podiel_VYSOKÁ_pct"].max()
                                                        - qt["podiel_VYSOKÁ_pct"].min()), 1),
                     "primárne": bool(k == primary)})
    return pd.DataFrame(rows)


def fig_k_sensitivity(sens_k: pd.DataFrame):
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, 3, figsize=(12.4, 3.9))
    axs[0].plot(sens_k["k"], sens_k["ARI_bootstrap"], "-o", color=vz.CAT[0], label="ARI bootstrap")
    axs[0].plot(sens_k["k"], sens_k["ARI_min"], "--s", color=vz.CAT[1], label="ARI minimum")
    axs[0].axhline(0.75, ls=":", color=MUTED, lw=1.2)
    axs[0].set_ylabel("ARI (zhoda s referenčným riešením)")
    axs[0].set_title("stabilita riešenia podľa k", fontsize=10)
    axs[1].plot(sens_k["k"], sens_k["cramers_V_kvalita"], "-o", color=vz.CAT[3])
    axs[1].set_ylabel("Cramérovo V (zhluk × kvalita)")
    axs[1].set_title("vzťah ku kvalite (po zhlukovaní)", fontsize=10)
    w = 0.36
    xs = np.arange(len(sens_k))
    axs[2].bar(xs - w / 2, sens_k["min_podiel_VYSOKÁ_pct"], w, color=vz.ORD4[0],
               label="najhorší zlupek")
    axs[2].bar(xs + w / 2, sens_k["max_podiel_VYSOKÁ_pct"], w, color=vz.ORD4[-1],
               label="najlepší zlupek")
    axs[2].set_xticks(xs, sens_k["k"])
    axs[2].set_ylabel("podiel vysoko hodnotených (%)")
    axs[2].set_title("rozpätie kvality medzi zhlukmi", fontsize=10)
    axs[2].legend(fontsize=8.4)
    for ax in axs:
        ax.set_xlabel("počet zhlukov k")
        ax.grid(alpha=0.5)
    axs[0].legend(fontsize=8.4)
    for ax in (axs[0], axs[1]):
        ax.set_xticks(sens_k["k"])
    best_stab = sens_k.loc[sens_k["ARI_bootstrap"].idxmax(), "k"]
    k_pri = int(sens_k.loc[sens_k["primárne"], "k"].iloc[0])
    for ax in axs:
        ax.axvline(k_pri, ls=":", color=vz.CAT[0], lw=1.3)
    vz.finish(fig, "c09_cluster_k_sensitivity.png",
              f"Voľba k = {k_pri} je najstabilnejšia; väčšie k pridávajú len málo",
              "ARI najstabilnejšie pri k = "
              f"{int(best_stab)} (primárne k = {k_pri}, ARI "
              f"{sens_k.loc[sens_k.primárne, 'ARI_bootstrap'].iloc[0]:.2f}); "
              "rozpätie podielu vysoko hodnotených: "
              + ", ".join(f"k = {int(r['k'])} → {r['rozpätie_VYSOKÁ_pct']:.1f} b. b."
                          for _, r in sens_k.iterrows())
              + f"; Cramérovo V {sens_k['cramers_V_kvalita'].min():.2f}–"
                f"{sens_k['cramers_V_kvalita'].max():.2f}",
              "Metóda: ako citlivé je zhlukovanie na voľbu počtu zhlukov?")


def fig_stability(ari_boot: dict, ari_imp: dict, sens: dict):
    import matplotlib.pyplot as plt
    items = [("bootstrap\n(podmnožiny vzoriek)", ari_boot["ARI_priemer"], ari_boot["ARI_min"]),
             ("10 MICE\nimputácií", ari_imp["ARI_medzi_imputaciami_priemer"], ari_imp["ARI_min"]),
             ("bez duplicít\n(dedup)", sens["ARI_dedup"], None),
             ("winsorizované\n1 % / 99 %", sens["ARI_winsor"], None)]
    alt = sens["ARI_alternativne_metody"]
    items += [(f"metóda\n{k}", v, None) for k, v in alt.items()]
    fig, ax = plt.subplots(figsize=(8.8, 0.7 + 0.52 * len(items)))
    y = np.arange(len(items))[::-1]
    for yi, (nm, v, mn) in zip(y, items):
        if v is None or not np.isfinite(v):
            continue
        ax.scatter([v], [yi], s=72, color=vz.CAT[0], zorder=4)
        if mn is not None and np.isfinite(mn):
            ax.plot([mn, v], [yi, yi], color=INK2, lw=1.1, zorder=3)
            ax.text(mn - 0.02, yi, f"min {mn:.2f}", ha="right", va="center", fontsize=8.0,
                    color=INK2)
        if v >= 0.95:      # pri ARI ≈ 1 by popiska prerazila značku – ide vľavo
            ax.text(v - 0.03, yi, f"{v:.2f}", va="center", ha="right", fontsize=8.8, color=INK)
        else:
            ax.text(v + 0.03, yi, f"{v:.2f}", va="center", fontsize=8.8, color=INK)
    ax.set_yticks(y, [i[0] for i in items], fontsize=9)
    ax.set_xlim(0, 1.06)
    ax.set_xlabel("ARI – zhoda zhlukovania s referenčným riešením (1 = identické)")
    ax.axvline(0.75, ls=":", color=MUTED, lw=1.2)
    ax.text(0.76, -0.5, "orientačná hranica stabilné / krehké (0,75)", fontsize=8.0,
            color=MUTED, va="bottom")            # dole, kde nie sú žiadne značky
    ax.grid(axis="x", alpha=0.5)
    ax.set_ylim(-0.95, len(items) - 0.4)
    vz.finish(fig, "c08_cluster_stability.png",
              "Rozdelenie odoláva výberu vzoriek aj imputácii, voľbe metódy už nie",
              f"bootstrap ARI {ari_boot['ARI_priemer']:.2f} (SD {ari_boot['ARI_SD']:.2f}, "
              f"min {ari_boot['ARI_min']:.2f}); medzi 10 MICE imputáciami "
              f"{ari_imp['ARI_medzi_imputaciami_priemer']:.2f}; dedup "
              f"{sens['ARI_dedup']:.2f}; winsorizácia {sens['ARI_winsor']:.2f}; "
              + "; ".join(f"{k} {v:.2f}" for k, v in alt.items()),
              "Metóda: držia zhluky, alebo sú artifakt náhody?")


# =============================================================================

def main():
    imp = pd.read_csv(DATA_PROCESSED / "wine_main.csv")
    assert {"quality", "skupina_kvality"} <= set(imp.columns)   # kontrola, že dáta sedia
    raw_full = imp.copy()

    Xz, raw = build_matrix(imp)
    assert_no_quality(np.asarray(Xz), "fitovanie modelu")
    M = {"n": int(Xz.shape[0]), "znaky": FEAT, "k_rozsah": K_RANGE,
         "deklaracia": "11 chemických znakov; quality/skupina_kvality nevstúpili do "
                       "výberu znakov, škálovania, redukcie dimenzií, fitovania ani "
                       "výberu k – overené assert_no_quality() a statickou kontrolou v s07",
         "transformacia": f"log1p pre {LOG1P}, potom StandardScaler",
         "vzdialenost": "euklidovská v štandardizovanom (log1p) priestore"}

    print("== 1. Indexy a voľba k (bez kvality) ==")
    idx, dbscan_info = evaluate(Xz)
    idx.to_csv(TABLES / "cluster_indices.csv", index=False, encoding="utf-8-sig")
    gap = gap_statistic(Xz)
    chosen = choose_k(idx, gap)
    print(idx.pivot_table(index="k", columns="metóda", values="silhouette").round(3).to_string())
    print("gap 1-SE k =", gap["k_podla_1se"], " | voľba k:", chosen)
    k = chosen["konsenzus_modus"]

    # --- primárne riešenie: K-Means na konsenznom k ---------------------------
    lab = KMeans(k, n_init=50, random_state=SEED).fit_predict(Xz) + 1
    med, z, prof = profile(Xz, lab, raw)
    names = name_clusters(z)
    med.round(3).to_csv(TABLES / "cluster_medians.csv", encoding="utf-8-sig")
    z.round(3).to_csv(TABLES / "cluster_zscores.csv", encoding="utf-8-sig")
    prof.to_csv(TABLES / "cluster_profile.csv", index=False, encoding="utf-8-sig")
    print("\nprofil zhlukov (mediány):")
    print(med[["alcohol", "volatileAcidity", "sulphates", "citricAcid", "residualSugar",
               "density", "totalSulfurDioxide"]].round(2).to_string())

    # --- stabilita a citlivosti (stále bez kvality) ---------------------------
    ari_boot = stability(Xz, lab)
    ari_imp = cross_imputation_agreement(
        np.load(DATA_PROCESSED / "imputations_chem.npz")["X"], k)
    sens = {}
    first = ~imp.duplicated(subset=FEAT, keep="first")
    Xd, _ = build_matrix(imp[first])
    labd = KMeans(k, n_init=25, random_state=SEED).fit_predict(Xd) + 1
    sens["ARI_dedup"] = round(float(adjusted_rand_score(lab[first.to_numpy()], labd)), 4)
    sens["n_dedup"] = int(first.sum())
    Xw, _ = build_matrix(imp, winsor=True)
    labw = KMeans(k, n_init=25, random_state=SEED).fit_predict(Xw) + 1
    sens["ARI_winsor"] = round(float(adjusted_rand_score(lab, labw)), 4)
    sens["ARI_alternativne_metody"] = {
        nm: round(float(adjusted_rand_score(lab, f + 1)), 4) for nm, f in [
            ("Ward", AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(Xz)),
            ("GMM tied", GaussianMixture(k, covariance_type="tied", n_init=5,
                                         random_state=SEED).fit_predict(Xz)),
            ("GMM full", GaussianMixture(k, covariance_type="full", n_init=5,
                                         random_state=SEED).fit_predict(Xz))]}
    print("\nstabilita:", ari_boot)
    print("imputácie:", ari_imp)
    print("citlivosti:", sens)

    # --- AŽ TERAZ smie prísť kvalita -----------------------------------------
    tab, qt, pw, qstat = quality_after(raw_full, lab, k)
    tab.to_csv(TABLES / "cluster_quality_crosstab.csv", encoding="utf-8-sig")
    qt.to_csv(TABLES / "cluster_quality.csv", index=False, encoding="utf-8-sig")
    pw.to_csv(TABLES / "cluster_quality_pairwise.csv", index=False, encoding="utf-8-sig")
    print("\n== 2. Kvalita PO zhlukovaní ==")
    print(qt.to_string(index=False))
    print("testy:", {kk: (round(v, 4) if isinstance(v, float) else v)
                     for kk, v in qstat.items()})

    chem = []
    for c in FEAT:
        groups = [raw.loc[lab == i, c].to_numpy() for i in range(1, k + 1)]
        kw = stats.kruskal(*groups)
        H, Nc = float(kw.statistic), len(lab)
        chem.append({"premenná": c, "popis": LABELS_SK[c], "H": H,
                     "epsilon2": round((H - k + 1) / (Nc - k), 4),
                     "p": float(kw.pvalue), "jednotka": UNITS_SHORT[c],
                     "medzizhlukove_rozpetie": round(float(med[c].max() - med[c].min()), 3)})
    chemt = pd.DataFrame(chem).sort_values("epsilon2", ascending=False)
    chemt.to_csv(TABLES / "cluster_chemistry_tests.csv", index=False, encoding="utf-8-sig")

    # citlivosť na voľbe k (aby "k = 2" nebola tajomná autorita, ale výsledok)
    sens_k = k_sensitivity(Xz, raw_full, ks=tuple(sorted({2, 3, 4, k})), primary=k)
    sens_k.to_csv(TABLES / "cluster_k_sensitivity.csv", index=False, encoding="utf-8-sig")
    print("\ncitlivosť na voľbe k:")
    print(sens_k.to_string(index=False))
    for kk in (3, 4):
        np.save(DATA_PROCESSED / f"cluster_labels_k{kk}.npy",
                KMeans(kk, n_init=50, random_state=SEED).fit_predict(Xz) + 1)

    # podklad pre S06 (štýl vína)
    style_cols = ["residualSugar", "fixedAcidity", "volatileAcidity", "totalSulfurDioxide",
                  "density", "alcohol", "pH", "citricAcid", "chlorides", "sulphates"]
    style = med[style_cols].round(3).copy()
    style.insert(0, "n", pd.Series(lab).value_counts().sort_index())
    style["cukor_minus_kyselinovy_rozdiel"] = (style["residualSugar"]
                                               - style["fixedAcidity"]).round(2)
    style["cukor_max"] = raw.groupby(lab)["residualSugar"].max().round(2)
    style["cukor_min"] = raw.groupby(lab)["residualSugar"].min().round(2)
    style.to_csv(TABLES / "cluster_style_inputs.csv", encoding="utf-8-sig")

    pca_info = fig_pca(Xz, lab, k, names)

    M.update({"dbscan": dbscan_info,
              "gap": {kk: gap[kk] for kk in ("k", "gap", "sk", "k_podla_1se", "log_W",
                                             "prirastok", "prirastok_nad_se")},
              "gap_citanie": (f"prechod od 1. k 2. zhluku pridá ku gapu len "
                              f"{gap['prirastok'][0]:.3f} pri SE {gap['sk'][1]:.3f} – "
                              "je to v hladine šumu, a preto pravidlo 1 SE volí "
                              f"k = {gap['k_podla_1se']}; prírastky od k = 3 ďalej SE "
                              f"presahujú ({sum(gap['prirastok_nad_se'])} z "
                              f"{len(gap['prirastok_nad_se'])} krokov), čo spolu s plochým "
                              "dendrogramom nasvedčuje skôr kontinuu než ostrým ostrovom"),
              "gap_pozn": ("gap = E_b[log W_ref] – log W, SE zo smerodajnej odchýlky "
                           f"log W_ref (B = {N_GAP}); referenčné dáta sú rovnomerné v krabici "
                           "obalujúcej dáta, ktorú v 11 rozmeroch nafukujú outlieri – "
                           "preto je gap v týchto dátach málo rozhodujúci a nepoužívame ho "
                           "ako jediný dôvod pre voľbu k"),
              "indexy": idx.to_dict(orient="records"), "volba_k": chosen,
              "k_vybrane": int(k), "metoda_vybrana": "K-Means",
              "popis_zhlukov": {str(c): names[c] for c in names},
              "velkosti_zhlukov": {str(c): int((lab == c).sum()) for c in sorted(set(lab))},
              **pca_info,
              "kvalita_po_zhlukovani": {"crosstab_pct": {str(i): {
                  g: round(100 * float(tab.loc[i, g] / tab.loc[i].sum()), 1)
                  for g in GROUP_ORDER_4} for i in tab.index},
                  "prehlad": qt.to_dict(orient="records"),
                  "dvojice": pw.to_dict(orient="records"), **qstat},
              "chemia_testy": chemt.to_dict(orient="records"),
              "profil_medians": med.round(3).to_dict(orient="index"),
              "profil_zscores": z.round(3).to_dict(orient="index"),
              "stabilita_bootstrap": ari_boot, "stabilita_imputacie": ari_imp,
              "citlivosti": sens, "k_senzitivita": sens_k.to_dict(orient="records"),
              "k_hlasy_silne": bool(chosen["pocet_hlasov_modu"] >= 3),
              "k_zaver": ("hlasy indexov nie sú jednoznačné ("
                          + ", ".join(f"{kk} = {vv}" for kk, vv in chosen["hlasy"].items())
                          + f"; najväčšie silhouette = "
                            f"{sens_k['silhouette'].max():.3f}, teda štruktúra dát je slabá); "
                            f"primárne k = {chosen['konsenzus_modus']} berieme ako "
                            "konzervatívnu voľbu a uvádzame citlivosť na iné k")})

    fig_indices(idx, gap, chosen, dbscan_info)
    fig_silhouette(Xz, lab, k)
    fig_dendrogram(Xz, lab, k)
    fig_heatmap(z, names)
    fig_radar(z)
    fig_quality_after(qt, tab, qstat)
    fig_stability(ari_boot, ari_imp, sens)
    fig_k_sensitivity(sens_k)
    vz.save_manifest("s05_clustering.py")

    np.save(DATA_PROCESSED / "cluster_labels.npy", lab)
    (TESTS / "clustering.json").write_text(
        json.dumps(M, indent=1, ensure_ascii=False, default=j), encoding="utf-8")
    print(f"\nS05 hotový → {TESTS / 'clustering.json'}  (k = {k})")
    return M


if __name__ == "__main__":
    main()
