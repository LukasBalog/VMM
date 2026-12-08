"""S04 – Čo súvisí s kvalitou a čo z toho rozumne plynie pre marketing?

Tri vrstvy dôkazu, ktoré sa nesmú zamieňať (základ metodologickej čestnosti):
  1. ASOCIACIA              – Spearman ρ s bootstrap CI, Kruskal–Wallis ε²
                              (súvislosť v dátach, bez kontroly ostatných znakov)
  2. ADJUSTOVANÁ ASOCIACIA  – ordinálna logistická regresia, OR na 1 SD,
                              MICE pooled (Rubinove pravidlá)
  3. PREDIKČNÁ DÔLEŽITOSŤ   – permutačná dôležitosť na udržaných foldoch
                              (GroupKFold cez duplicity) + SHAP

Kauzálne tvrdenie v tomto projekte PODLOŽENÉ NIE JE: dataset neobsahuje odrodu,
ročník, vinárske postupy, cenu ani nákupné správanie zákazníkov. „Kvalita“ je
senzorické skóre hodnotiaceho panelu – nie tržba a nie obľuba zákazníka.
Každé marketingové odporúčanie preto nesie status dôkazu a kolónku
„čo nie je podložené“.

Výstupy: results/tables/marketing_*.csv,
         results/statistical_tests/marketing.json, grafy m01–m06.
"""

from __future__ import annotations

import json
import warnings

import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.preprocessing import StandardScaler
from statsmodels.miscmodels.ordinal_model import OrderedModel
from statsmodels.stats.multitest import multipletests

import wine_viz as vz
from wine_config import (
    DATA_PROCESSED, FEAT, GROUP_ORDER_4, INK, INK2, LABELS_SK, LOG1P, MUTED,
    N_BOOT, SEED, TABLES, TARGET, TESTS,
)

warnings.filterwarnings("ignore")
HIGH_LABEL = GROUP_ORDER_4[-1]      # "Vysoká (7–8)"
LOW_LABEL = GROUP_ORDER_4[0]        # "Nízka (3–4)"
FEAT_DF = pd.DataFrame({"premenná": FEAT, "popis": [LABELS_SK[c] for c in FEAT]})


def j(x):
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    return x


def kendalls_w(ranks: np.ndarray):
    """Kendallova koeficient zhody W pre m poradcov (metód) hodnotiacich n objektov
    (znakov). Ranks = m stĺpcov s poradiami. Verzia s korekciou na zhody
    (rovnaké poradie viacerých znakov v jednej metóde); p z χ² s n-1 stupňami.
    (scipy.stats.kendallw nie je v tejto verii scipy dostupné.)"""
    m, n = ranks.shape[1], ranks.shape[0]        # m radcov (metód), n objektov (znakov)
    R = ranks.sum(axis=1)                        # súčet poradí objektu cez všetky metódy
    S = float(((R - R.mean()) ** 2).sum())
    T = 0.0
    for j_ in range(m):                          # korekcia na zhody v rámci poradcov
        _, cnt = np.unique(ranks[:, j_], return_counts=True)
        T += float(((cnt ** 3) - cnt).sum() / 12.0)
    # S_max = m²(n³−n)/12 (perfektná zhoda), upravený o zhody
    denom = m ** 2 * (n ** 3 - n) / 12.0 - m * T
    W = S / denom if denom > 0 else np.nan
    assert 0.0 <= W <= 1.0, f"Kendallovo W mimo rozsah [0,1]: {W}"
    chi2 = m * (n - 1) * W
    p = float(stats.chi2.sf(chi2, n - 1))
    return float(W), p


# =============================================================================
# 1. ASOCIÁCIA  (na pozorovaných hodnotách – konzervatívne, bez imputácie)
# =============================================================================

def associations(obs: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    rows = []
    for c in FEAT:
        d = obs[[c, TARGET]].dropna()
        v, q = d[c].to_numpy(), d[TARGET].to_numpy()
        rho, p = stats.spearmanr(v, q)
        bs, n = [], len(v)
        for _ in range(N_BOOT):
            i = rng.integers(0, n, n)
            bs.append(stats.spearmanr(v[i], q[i])[0])
        lo, hi = np.percentile(bs, [2.5, 97.5])
        rows.append({"premenná": c, "popis": LABELS_SK[c], "n": int(n),
                     "spearman_rho": round(float(rho), 4),
                     "CI95_lo": round(float(lo), 4), "CI95_hi": round(float(hi), 4),
                     "p": float(p)})
    t = pd.DataFrame(rows)
    t["q_BH"] = multipletests(t["p"], method="fdr_bh")[1]
    t["abs_rho"] = t["spearman_rho"].abs()
    return t.sort_values("abs_rho", ascending=False).drop(columns="abs_rho")


# =============================================================================
# 2. ORDINÁLNA LOGISTICKÁ REGRESIA – MICE pooled (Rubinove pravidlá)
# =============================================================================

def ordinal_mice(stack: np.ndarray, quality: np.ndarray, zcols: list[str]):
    """Ordinálny logit na každej z m imputácií + Rubin pooling.

    Modeluje P(kvalita ≥ k) ako funkciu štandardizovaných znakov; koeficient je
    spoločný pre všetky rezy – čo testuje funkcia po_check().
    """
    coefs, covs, models = [], [], []
    for i in range(stack.shape[0]):
        Z = pd.DataFrame(StandardScaler().fit_transform(stack[i]), columns=FEAT)
        r = OrderedModel(quality, Z[zcols], distr="logit").fit(method="bfgs", disp=False)
        k = len(zcols)
        coefs.append(r.params[:k].to_numpy())
        covs.append(r.cov_params().to_numpy()[:k, :k])
        models.append(r)
    coefs = np.array(coefs)
    covs = np.array(covs)
    m = len(coefs)
    Qbar = coefs.mean(0)
    B = covs.mean(0)                                  # vnútroimputačná kovariancia
    W = np.cov(coefs, rowvar=False, ddof=1) if m > 1 else np.zeros_like(B)
    T = B + (1 + 1 / m) * W                           # Rubin
    se = np.sqrt(np.diag(T))
    dfree = (m - 1) * (1 + np.diag(B) / np.maximum((1 + 1 / m) * np.diag(W), 1e-12)) ** 2
    tt = Qbar / se
    p = 2 * stats.t.sf(np.abs(tt), np.clip(dfree, 1, 1e6))
    out = pd.DataFrame({"premenná": zcols, "popis": [LABELS_SK[c] for c in zcols],
                        "beta_na_SD": Qbar, "SE": se, "OR_na_SD": np.exp(Qbar),
                        "OR_CI95_lo": np.exp(Qbar - 1.96 * se),
                        "OR_CI95_hi": np.exp(Qbar + 1.96 * se),
                        "t": tt, "p": p,
                        "beta_r10_spread": [round(float(coefs[:, k].max() - coefs[:, k].min()), 3)
                                            for k in range(len(zcols))]})
    out["q_BH"] = multipletests(out["p"], method="fdr_bh")[1]
    out["m_imputacii"] = m
    return (out.sort_values("OR_na_SD", key=lambda s: (s - 1).abs(), ascending=False),
            models)


def po_check(imp: pd.DataFrame, zcols: list[str]) -> pd.DataFrame:
    """Kontrola proporcionality odds: samostatné logity pre kumulatívne rezy.

    Ak sú koeficienty pri oboch rezoch takmer rovnaké (prekrývajúce sa CI),
    ordinálny model s jedným koeficientom na znak je obhájiteľný.
    """
    rows = []
    Z = pd.DataFrame(StandardScaler().fit_transform(imp[FEAT].to_numpy()), columns=FEAT)
    for hi in (5, 7):
        y = (imp[TARGET] >= hi).astype(int).to_numpy()
        if y.sum() < 30 or (1 - y).sum() < 30:
            continue
        r = sm.GLM(y, sm.add_constant(Z[zcols]), family=sm.families.Binomial()).fit()
        for c in zcols:
            rows.append({"rez": f"kvalita ≥ {hi}", "n": int(len(y)), "premenná": c,
                         "popis": LABELS_SK[c], "beta": float(r.params[c]),
                         "SE": float(r.bse[c]), "p": float(r.pvalues[c])})
    t = pd.DataFrame(rows)
    cuts = sorted(t["rez"].unique())
    piv = t.pivot_table(index="premenná", columns="rez", values=["beta", "SE"])
    dis = []
    for c in piv.index:
        b1, b2 = piv.loc[c, ("beta", cuts[0])], piv.loc[c, ("beta", cuts[-1])]
        s1, s2 = piv.loc[c, ("SE", cuts[0])], piv.loc[c, ("SE", cuts[-1])]
        z = (b1 - b2) / np.sqrt(s1 ** 2 + s2 ** 2)
        dis.append({"premenná": c, "popis": LABELS_SK[c], "beta_rez1": float(b1),
                    "beta_rez2": float(b2), "beta_rozdiel": float(b1 - b2),
                    "z_nezhody": float(z), "p_nezhody": float(2 * stats.norm.sf(abs(z)))})
    t.attrs["disagreement"] = pd.DataFrame(dis)
    return t


# =============================================================================
# 3. PREDIKČNÁ DÔLEŽITOSŤ – permutácia na UDRŽANÝCH foldoch, SHAP
# =============================================================================

def fold_permutation(model, X, y, groups, n_repeats=25, seed=SEED):
    """Permutačná dôležitosť počítaná výhradne na testovacích foldoch
    GroupKFold(dup_group_id) – žiadny riadok zdieľaného vzorku nesmie byť
    súčasne vo výcviku a v teste (inak by bola dôležitosť nafúknutá)."""
    gkf = GroupKFold(n_splits=5)
    rng = np.random.default_rng(seed)
    p = X.shape[1]
    fold_base, fold_drops = [], []
    for tr, te in gkf.split(X, y, groups):
        mdl = clone(model).fit(X[tr], y[tr])
        r0 = r2_score(y[te], mdl.predict(X[te]))
        fold_base.append(r0)
        row = np.zeros(p)
        for k in range(p):
            ds = []
            for _ in range(n_repeats):
                Xp = X[te].copy()
                Xp[:, k] = rng.permutation(Xp[:, k])
                ds.append(r0 - r2_score(y[te], mdl.predict(Xp)))
            row[k] = np.mean(ds)
        fold_drops.append(row)
    D = np.array(fold_drops)                              # (folds x features)
    mean, sd = D.mean(0), D.std(0, ddof=1)
    tbl = pd.DataFrame({"feature_index": np.arange(p), "drop_mean": mean,
                        "drop_sd_medzi_foldmi": sd,
                        "drop_CI95_lo": mean - 1.96 * sd / np.sqrt(D.shape[0]),
                        "drop_CI95_hi": mean + 1.96 * sd / np.sqrt(D.shape[0])})
    meta = {"R2_mean_fold": round(float(np.mean(fold_base)), 4),
            "R2_sd_fold": round(float(np.std(fold_base, ddof=1)), 4),
            "n_foldov": int(D.shape[0]), "n_opakovani": n_repeats}
    return tbl, meta


def predictive(imp: pd.DataFrame):
    X = imp[FEAT].to_numpy()
    y = imp[TARGET].to_numpy()
    groups = imp["dup_group_id"].to_numpy()
    models = {
        "Random Forest": RandomForestRegressor(n_estimators=400, min_samples_leaf=3,
                                               max_features=0.7, random_state=SEED, n_jobs=-1),
        "Gradient Boosting": GradientBoostingRegressor(n_estimators=300, max_depth=3,
                                                       learning_rate=0.06, random_state=SEED),
    }
    gkf = GroupKFold(n_splits=5)
    # férová referenca: konštantný model učený z výcvikových foldov (nie priemer
    # z celých dát – to by R² umelo nafúkol)
    base = cross_val_predict(DummyRegressor(strategy="mean"), X, y, cv=gkf, groups=groups)
    ref = {"R2": round(float(r2_score(y, base)), 4),
           "MAE": round(float(mean_absolute_error(y, base)), 4)}
    info, tabs = {}, {}
    for name, mdl in models.items():
        pi, meta = fold_permutation(mdl, X, y, groups)
        pred = cross_val_predict(mdl, X, y, cv=gkf, groups=groups, n_jobs=-1)
        info[name] = {**meta,
                      "R2_poolovane": round(float(r2_score(y, pred)), 4),
                      "MAE_poolovane": round(float(mean_absolute_error(y, pred)), 4),
                      "referenca_konstanta_R2": ref["R2"], "referenca_konstanta_MAE": ref["MAE"],
                      "znizenie_MAE_voci_referencii_pct": round(
                          100 * (1 - mean_absolute_error(y, pred) / ref["MAE"]), 1)}
        tabs[name] = pi
    tbl = (FEAT_DF.assign(perm_imp_RF=tabs["Random Forest"]["drop_mean"].to_numpy(),
                          perm_imp_RF_sd=tabs["Random Forest"]["drop_sd_medzi_foldmi"].to_numpy(),
                          perm_imp_GB=tabs["Gradient Boosting"]["drop_mean"].to_numpy())
           .sort_values("perm_imp_RF", ascending=False).reset_index(drop=True))
    return tbl, {"models": info,
                 "poznámka": ("dôležitosť = pokles R² po permutácii znaku na udržaných "
                              "foldoch GroupKFold(5) združených cez dup_group_id")}


def shap_table(imp: pd.DataFrame):
    import shap
    X = imp[FEAT].to_numpy()
    model = GradientBoostingRegressor(n_estimators=250, max_depth=3,
                                      learning_rate=0.06, random_state=SEED)
    # Vysvetľujeme skóre kvality (spojité), nie binárnu triedu – TreeExplainer
    # je tak presný a výsledok je priamo porovnateľný s permutačnou dôležitosťou.
    model.fit(X, imp[TARGET].to_numpy())
    bg = shap.sample(pd.DataFrame(X, columns=FEAT), 300, random_state=SEED)
    expl = shap.TreeExplainer(model, data=bg)
    sv = expl.shap_values(pd.DataFrame(X, columns=FEAT))
    if isinstance(sv, list):
        sv = sv[0]
    mean_abs = np.abs(sv).mean(0)
    dirs = [float(stats.spearmanr(X[:, k], sv[:, k])[0]) for k in range(len(FEAT))]
    t = FEAT_DF.assign(mean_abs_shap=mean_abs, smer_spearman=dirs)
    meta = {"model": "GradientBoostingRegressor, cieľ = skóre kvality",
            "n_pozadia": 300,
            # base value = stredná hodnota predpovede na pozadí (E[f(x)])
            "base_hodnota": round(float(np.mean(model.predict(bg.to_numpy()))), 4),
            "podiel_variacie_top2": round(float(np.var(sv[:, :2].sum(1)) / np.var(sv.sum(1))), 3)}
    return t.sort_values("mean_abs_shap", ascending=False).reset_index(drop=True), meta


# =============================================================================
# 4. MARKETING – archetypy profilov a odporúčania viazané na nález
# =============================================================================

def archetypes(imp: pd.DataFrame) -> pd.DataFrame:
    """Archetypy z dvoch rozhodujúcich znakov (tercíe) – žiadne umelé prahy."""
    d = imp
    a_hi = d["alcohol"] >= d["alcohol"].quantile(2 / 3)
    a_lo = d["alcohol"] <= d["alcohol"].quantile(1 / 3)
    v_lo = d["volatileAcidity"] <= d["volatileAcidity"].quantile(1 / 3)
    v_hi = d["volatileAcidity"] >= d["volatileAcidity"].quantile(2 / 3)
    a_md = d["alcohol"].between(*d["alcohol"].quantile([1 / 3, 2 / 3]))
    v_md = d["volatileAcidity"].between(*d["volatileAcidity"].quantile([1 / 3, 2 / 3]))
    mask = {
        "Premium profil (veľa alkoholu, málo prchavých kyselín)": a_hi & v_lo,
        "Rizikový profil (málo alkoholu, veľa prchavých kyselín)": a_lo & v_hi,
        "Vyvážený stred (priemerné oba znaky)": a_md & v_md,
    }
    rows = []
    for name, m in mask.items():
        s = d[m]
        rows.append({
            "archetyp": name, "n": int(len(s)), "podiel_pct": round(100 * len(s) / len(d), 1),
            "priemerná_kvalita": round(float(s[TARGET].mean()), 3),
            "podiel_VYSOKÁ_pct": round(100 * float((s["skupina_kvality"] == HIGH_LABEL).mean()), 1),
            "podiel_NÍZKA_pct": round(100 * float((s["skupina_kvality"] == LOW_LABEL).mean()), 1),
            "alkohol_medián": round(float(s["alcohol"].median()), 2),
            "prchavé_kyseliny_medián": round(float(s["volatileAcidity"].median()), 2),
            "sírany_medián": round(float(s["sulphates"].median()), 2),
            "cukor_medián": round(float(s["residualSugar"].median()), 2),
        })
    return pd.DataFrame(rows)


def recommendations(ranked: pd.DataFrame, arch: pd.DataFrame, M: dict) -> pd.DataFrame:
    r = ranked.set_index("premenná")
    a = arch.set_index("archetyp")
    prem, mid = a.index[0], a.index[2]

    def g(c, col):
        return float(r.loc[c, col])

    return pd.DataFrame([
        {"nález_id": "N1",
         "nález": f"Alkohol je najsilnejší asociovaný znak: ρ = {g('alcohol','spearman_rho'):+.2f}, "
                  f"OR na 1 SD = {g('alcohol','OR_na_SD'):.2f}, ε² = {g('alcohol','epsilon2'):.2f}, "
                  "a zároveň najdôležitejší predikčný znak",
         "marketing_odporúčanie":
             "Alkohol komunikovať ako popis štýlu a tela vína („plné, zreulé víno“), nie ako "
             "nálepka „kvalita“; vo vlajkovej rade cieľovať na hornú tretinu distribúcie.",
         "status_dôkazu": "ASOCIÁCIA + PREDIKCIA",
         "co_nie_je_podložené": "cena, ktorú je zákazník ochotný zaplatiť – v dátach nie je cena"},
        {"nález_id": "N2",
         "nález": f"Prchavé kyseliny majú najsilnejší záporný vzťah: ρ = "
                  f"{g('volatileAcidity','spearman_rho'):+.2f}, OR = {g('volatileAcidity','OR_na_SD'):.2f}; "
                  "medián klesá z 0,68 na 0,37 g/L medzi nízkou a vysokou skupinou",
         "marketing_odporúčanie":
             "Postaviť kvalitatívny príbeh na „čistote“ vína: kontrola fermentácie a hygieny "
             "je merateľná, dá sa preložiť do receptúry aj do komunikácie (octové tóny = vada).",
         "status_dôkazu": "ASOCIÁCIA + PREDIKCIA",
         "co_nie_je_podložené": "že ide o jediný dôvod nespokojnosti zákazníkov (bez prieskumu)"},
        {"nález_id": "N3",
         "nález": f"Sírany sú tretí najsilnejší signál (ρ = {g('sulphates','spearman_rho'):+.2f}, "
                  f"OR = {g('sulphates','OR_na_SD'):.2f}), pre zákazníka však negatívne konotované",
         "marketing_odporúčanie":
             "Nevypichovať navonok (pojem „siričitany“ je negatívny), používať vnútorne ako "
             "kontrolný parameter receptúry; navonok hovoriť o štruktúre a starnutí vína.",
         "status_dôkazu": "ASOCIÁCIA (vnútorné použitie)",
         "co_nie_je_podložené": "reakcia zákazníka na slovo „siričitany“ – nemerané"},
        {"nález_id": "N4",
         "nález": "Zvyškový cukor s kvalitou nesúvisí ani v jednej metóde "
                  f"(ρ = {g('residualSugar','spearman_rho'):+.2f}, ε² = {g('residualSugar','epsilon2'):.3f}, "
                  "v Dunnovom post-hoc žiadna dvojica skupín)",
         "marketing_odporúčanie":
             "Neviesť kampaň „suché = kvalitné“. Cukor je os preferencie, nie os kvality – "
             "segmentovať podľa chuti a v nej nesúťažiť argumentom kvality.",
         "status_dôkazu": "ASOCIÁCIA – silný nulový nález",
         "co_nie_je_podložené": "obľuba sladších vín v konkrétnom segmente (nezisťovalo sa)"},
        {"nález_id": "N5",
         "nález": f"Archetyp „premium profil“ (n = {int(a.loc[prem,'n'])}) má "
                  f"{a.loc[prem,'podiel_VYSOKÁ_pct']:.1f} % vysoko hodnotených vzoriek oproti "
                  f"{a.loc[mid,'podiel_VYSOKÁ_pct']:.1f} % vo vyváženom strede "
                  f"(n = {int(a.loc[mid,'n'])})",
         "marketing_odporúčanie":
             "Portfólo členiť, nie zjednocovať: vlajková rada podľa cieľového profilu, "
             "doplnková rada ponechaná – ide o zloženie portfólia, nie o zmenu vína.",
         "status_dôkazu": "ASOCIÁCIA (skupinové porovnanie)",
         "co_nie_je_podložené": "dopyt po vlajkovej rade – bez dát o predaji"},
        {"nález_id": "N6",
         "nález": "Model s 11 chemickými znakmi vysvetľuje len R² = "
                  f"{M['rf_r2']:.2f} (GroupKFold) – veľká časť skóre panelu v chemii nie je",
         "marketing_odporúčanie":
             "Príbeh, odroda, ročník a obec pôvodu nie sú kozmetika – sú to premenné, ktoré "
             "v dátach chýbajú a model ich nenahradí. Komunikácia ich má pomenovať.",
         "status_dôkazu": "HYPOTÉZA odvodená z limitácie modelu",
         "co_nie_je_podložené": "že príbeh zvyšuje predajnú hodnotu – absentuje v dátach"},
    ])


# =============================================================================
# GRAFY m01 – m06
# =============================================================================

def fig_methods(assoc, ordt, permt, shapt, M):
    import matplotlib.pyplot as plt
    order = assoc.sort_values("spearman_rho", key=lambda s: s.abs())["premenná"].tolist()
    a, o, p, s = (assoc.set_index("premenná"), ordt.set_index("premenná"),
                  permt.set_index("premenná"), shapt.set_index("premenná"))
    scale = a["spearman_rho"].abs().max()
    series = {
        "|Spearman ρ| – asociácia": a["spearman_rho"].abs(),
        "|ln OR na 1 SD| – ordinálna regresia": (np.abs(np.log(o["OR_na_SD"]))
                                                / np.abs(np.log(o["OR_na_SD"])).max() * scale),
        "pokles R² po permutácii – Random Forest": p["perm_imp_RF"] / p["perm_imp_RF"].max() * scale,
        "priemerná |SHAP| – gradient boosting": s["mean_abs_shap"] / s["mean_abs_shap"].max() * scale,
    }
    fig, ax = plt.subplots(figsize=(9.6, 6.2))
    y = np.arange(len(order))
    for k, (nm, v) in enumerate(series.items()):
        ax.plot(v.reindex(order).fillna(0), y + (k - 1.5) * 0.18, ls="none",
                marker=["o", "s", "D", "^"][k], ms=7 - 0.4 * k,
                color=vz.CAT[k], label=nm)
    ax.set_yticks(y, [LABELS_SK[c] for c in order], fontsize=9.5)
    ax.set_xlabel("každá metóda škálovaná na vlastné maximum – porovnáva sa PORADIE, nie hodnota")
    ax.axvline(0, color=vz.AXIS, lw=1)
    ax.legend(loc="lower right", fontsize=8.8)
    ax.grid(axis="y", visible=False)
    tops = [assoc.sort_values("spearman_rho", key=lambda x: x.abs(),
                             ascending=False)["premenná"].tolist()[:4],
            ordt["premenná"].tolist()[:4], permt["premenná"].tolist()[:4],
            shapt["premenná"].tolist()[:4]]
    common = sorted(set(tops[0]) & set(tops[1]) & set(tops[2]) & set(tops[3]))
    M["top4_zhodne_vsetkymi_metodami"] = common
    M["top4_podla_metody"] = {n: tops[i] for i, n in enumerate(
        ["asociacia", "ordinalna_regresia", "permutacia", "shap"])}
    vz.finish(fig, "m01_method_comparison.png",
              "Rebríček dôležitosti je naprieč metódami takmer rovnaký",
              f"zhoda prvej štvorice vo všetkých {len(series)} metódach "
              f"({len(common)} znaky spoločné): "
              + (", ".join(LABELS_SK[c] for c in common) if common else "len parciálna")
              + "; zvyškový cukor a pH nie sú v prvej štvorici ani v jednej metóde",
              "Fáza 3: čo znamená „dôležitý znak“ – asociácia, alebo predikcia?")


def fig_ordinal(ordt: pd.DataFrame):
    import matplotlib.pyplot as plt
    d = ordt.sort_values("OR_na_SD", key=lambda s: (s - 1).abs(), ascending=False)
    fig, ax = plt.subplots(figsize=(9.2, 5.8))
    y = np.arange(len(d))[::-1]

    def v(col):
        return d.loc[d["premenná"] == col, ["OR_na_SD", "OR_CI95_lo", "OR_CI95_hi", "q_BH"]].iloc[0]

    ax.errorbar(d["OR_na_SD"], y,
                xerr=[d["OR_na_SD"] - d["OR_CI95_lo"], d["OR_CI95_hi"] - d["OR_na_SD"]],
                fmt="none", ecolor=INK2, elinewidth=1.1, capsize=3)
    ax.scatter(d["OR_na_SD"], y, s=54,
               c=["#8C2437" if q < 0.05 else "#B8842B" for q in d["q_BH"]], zorder=4)
    ax.axvline(1.0, ls="--", color=MUTED, lw=1)
    for yi, (_, r) in zip(y, d.iterrows()):
        ax.text(r["OR_CI95_hi"] * 1.02, yi,
                f"{r['OR_na_SD']:.2f}  [{r['OR_CI95_lo']:.2f}; {r['OR_CI95_hi']:.2f}]"
                + ("" if r["q_BH"] < 0.05 else "   n. s."),
                va="center", fontsize=8.4, color=INK2)
    ax.set_yticks(y, d["popis"], fontsize=9.5)
    ax.set_xscale("log")
    ax.set_xticks([0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3])
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda val, _: f"{val:.2f}"))
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set_xlim(0.56, 2.7)
    ax.set_xlabel("šancový pomer (OR) na zvýšenie znaku o 1 smerodajnú odchýlku "
                  "(logaritmická os; MICE pooled, m = 10, n = 1 599)")
    ax.grid(axis="y", visible=False)
    ax.text(0.999, -0.255, "tmavé = q < 0,05 po BH korekcii · OR > 1: rastúca hodnota "
            "zvyšuje šancu na vyšší stupeň kvality",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.4, color=INK2)
    al, va, su, cu = v("alcohol"), v("volatileAcidity"), v("sulphates"), v("residualSugar")
    vz.finish(fig, "m02_ordinal_odds.png",
              "Aj po kontrole všetkých ostatných znakov vedú alkohol, prchavé kyseliny a sírany",
              f"OR na 1 SD: alkohol {al['OR_na_SD']:.2f} [{al['OR_CI95_lo']:.2f}; "
              f"{al['OR_CI95_hi']:.2f}], prchavé kyseliny {va['OR_na_SD']:.2f}, sírany "
              f"{su['OR_na_SD']:.2f}, zvyškový cukor {cu['OR_na_SD']:.2f} "
              f"(q = {cu['q_BH']:.2f} – nie je signifikantný)",
              "Fáza 3: čo platí aj po zohľadnení ostatných znakov?")


def fig_po(po: pd.DataFrame, dis: pd.DataFrame):
    import matplotlib.pyplot as plt
    keep = ["alcohol", "volatileAcidity", "sulphates", "citricAcid", "residualSugar"]
    top = po[po["premenná"].isin(keep)].copy()
    order = [c for c in keep if c in set(top["premenná"])]
    cuts = sorted(top["rez"].unique())
    fig, ax = plt.subplots(figsize=(8.8, 4.7))
    x = np.arange(len(order))
    for i, cut in enumerate(cuts):
        s = top[top["rez"] == cut].set_index("premenná")
        ax.errorbar(x + (i - (len(cuts) - 1) / 2) * 0.18, [s.loc[c, "beta"] for c in order],
                    yerr=[1.96 * s.loc[c, "SE"] for c in order], fmt=["o", "s"][i % 2],
                    ms=6.5, capsize=3, lw=1.1, color=vz.CAT[i % 4], label=f"rez {cut}")
    ax.set_xticks(x, [LABELS_SK[c] for c in order], fontsize=9)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_ylabel("logitný koeficient na 1 SD (± 95 % CI)")
    ax.legend(fontsize=8.8, loc="lower left",
              title="samostatné logity pre kumulatívne rezy", title_fontsize=8.8)
    ax.grid(axis="x", visible=False)
    worst = dis.loc[dis["beta_rozdiel"].abs().idxmax()]
    ax.text(0.985, 0.95, "spoločná os y → prienik CI znamená zhodu s predpokladom\n"
            f"najväčšia nezhoda: {worst['popis']} (p = {worst['p_nezhody']:.2f})",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.4, color=INK2)
    _alk = dis.loc[dis["premenná"] == "alcohol"].iloc[0]
    vz.finish(fig, "m03_proportional_odds_check.png",
              "Predpoklad proporcionality drží pri alkohole, pri iných znakoch nie",
              f"{len(cuts)} samostatné logitové modely (kvalita ≥ 5 a ≥ 7); alkohol "
              f"|nezhoda| {abs(_alk['beta_rozdiel']):.3f} (p = {_alk['p_nezhody']:.3f}), "
              f"najväčšia {dis['beta_rozdiel'].abs().max():.3f} ({worst['popis']}, "
              f"p = {worst['p_nezhody']:.3f}); na hl. 0,05 zamietnutá rovnosť u "
              f"{int((dis['p_nezhody'] < 0.05).sum())} z {len(dis)} znakov",
              "Metóda: drží ordinálny model predpoklad proporcionality odds?")


def fig_shap(shapt: pd.DataFrame):
    import matplotlib.pyplot as plt
    d = shapt.head(8).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9.0, 4.8))
    y = np.arange(len(d))
    ax.barh(y, d["mean_abs_shap"], color=["#8C2437" if s > 0 else "#0A8A74"
                                          for s in d["smer_spearman"]], height=0.6)
    for yi, (_, r) in zip(y, d.iterrows()):
        ax.text(r["mean_abs_shap"] + d["mean_abs_shap"].max() * 0.02, yi,
                f"{r['mean_abs_shap']:.3f}   "
                + ("↑ rastie s hodnotou znaku" if r["smer_spearman"] > 0
                   else "↓ klesá s hodnotou znaku"),
                va="center", fontsize=8.6, color=INK2)
    ax.set_yticks(y, d["popis"], fontsize=9.5)
    ax.set_xlabel("priemerná |SHAP| hodnota – veľkosť vplyvu na predpovedané skóre")
    ax.set_xlim(0, d["mean_abs_shap"].max() * 1.8)
    ax.grid(axis="y", visible=False)
    ax.text(0.985, 0.09, "bordová = znak dvíha predpovedanú kvalitu,\n"
            "zelená = znižuje (TreeExplainer, gradient boosting)",
            transform=ax.transAxes, ha="right", fontsize=8.4, color=INK2)
    vz.finish(fig, "m04_shap_importance.png",
              "Predikčný model operuje takmer výhradne alkoholom a prchavými kyselinami",
              "priemerná |SHAP|: " + ", ".join(f"{r['popis']} {r['mean_abs_shap']:.3f}"
                                              for _, r in shapt.head(4).iterrows()),
              "Fáza 3: ktorými znakmi skutočne pracuje predikčný model?")


def fig_positioning(imp: pd.DataFrame, M: dict):
    import matplotlib.pyplot as plt
    d = imp.copy()
    d["pa"] = pd.qcut(d["alcohol"], 4, duplicates="drop")
    d["pv"] = pd.qcut(d["volatileAcidity"], 4, duplicates="drop")
    labs_a = [str(c) for c in d["pa"].cat.categories]
    labs_v = [str(c) for c in d["pv"].cat.categories]
    g = (d.groupby(["pv", "pa"], observed=True)
           .agg(n=("quality", "size"),
                vysoka=("skupina_kvality", lambda s: 100 * (s == HIGH_LABEL).mean()),
                priemer=("quality", "mean")).reset_index())
    # reindexovať musíme podľa Interval objektov, nie ich reťazcov – inak
    # `.reindex()` nenažiadi ani jeden bunkový pár a mapa zostane prázdna
    # (zistené pri renderovaní: mapa bola celá „–“, hoci tabuľka pod ňou súhrny mala)
    cats_v = list(d["pv"].cat.categories)
    cats_a = list(d["pa"].cat.categories)
    grid = g.pivot(index="pv", columns="pa", values="vysoka").reindex(index=cats_v,
                                                                      columns=cats_a)
    ng = g.pivot(index="pv", columns="pa", values="n").reindex(index=cats_v, columns=cats_a)
    assert np.isfinite(grid.to_numpy(dtype=float)).all(), "mapa portfólia má prázdne bunky"

    def pasmo(iv, unit, nd=2):
        # slovenská desatinná čiarka len v číslach – inak by sa bodku v jednotke
        # "% obj." nahradilo čiarkou ("11,1–14,9 % obj,,")
        return f"{iv.left:.{nd}f}–{iv.right:.{nd}f}".replace(".", ",") + f" {unit}"

    fig, ax = plt.subplots(figsize=(9.6, 5.6))
    cmap = vz.CMAP_SEQ.copy()
    cmap.set_bad("#e9e2db")
    vmax = float(np.nanmax(grid.to_numpy(dtype=float)))
    im = ax.imshow(grid.to_numpy(dtype=float), cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    ax.set_xticks(range(len(cats_a)),
                  [f"alkohol\n{pasmo(iv, '% obj.', 1)}" for iv in cats_a], fontsize=8.6)
    ax.set_yticks(range(len(cats_v)),
                  [f"prchavé kyseliny\n{pasmo(iv, 'g/L')}" for iv in cats_v], fontsize=8.6)
    M["rounding"] = ("hranice kvartilov sú na figure zaokrúhlené na 1 (alkohol, % obj.) "
                     "a 2 (prchavé kyseliny, g/L) desatinné miesta; JSON "
                     "positioning_best/worst uchováva presné bin edges")
    for i in range(grid.shape[0]):
        for k in range(grid.shape[1]):
            v, n = grid.values[i, k], ng.values[i, k]
            if not np.isfinite(v):
                ax.text(k, i, "–", ha="center", va="center", color=MUTED)
                continue
            ax.text(k, i, f"{v:.0f} %\nn = {int(n)}", ha="center", va="center",
                    fontsize=9.6, color="white" if v > 0.55 * vmax else INK,
                    fontweight="bold")
    ax.set_xlabel("obsah alkoholu (% obj.) – kvartily")
    ax.set_ylabel("prchavé kyseliny (g/L) – kvartily")
    fig.colorbar(im, ax=ax, shrink=0.86, label=f"podiel vzoriek v skupine {HIGH_LABEL} (%)")
    best = g.loc[g["vysoka"].idxmax()]
    worst = g.loc[g["vysoka"].idxmin()]

    def poloha(r):
        return {"alcohol": str(r["pa"]), "volatileAcidity": str(r["pv"]),
                "popis": (f"alkohol {pasmo(r['pa'], '% obj.', 1)}, prchavé kyseliny "
                          f"{pasmo(r['pv'], 'g/L')}"),
                "n": int(r["n"]), "vysoka_pct": round(float(r["vysoka"]), 1)}
    M["positioning_best"] = poloha(best)
    M["positioning_worst"] = poloha(worst)
    vz.finish(fig, "m05_positioning_map.png",
              "Mapa portfólia: rohu vysokého alkoholu a nízkych prchavých kyselín "
              "dominuje vysoké hodnotenie",
              f"najlepšia bunka: {poloha(best)['popis']} → {best['vysoka']:.0f} % vzoriek "
              f"vo skupine {HIGH_LABEL} (n = {int(best['n'])}); najhoršia bunka: "
              f"{poloha(worst)['popis']} → {worst['vysoka']:.0f} % "
              f"(n = {int(worst['n'])}); farba je škálovaná po maximum "
              f"({vmax:.0f} %), prázdna bunka by bola sivá",
              "Fáza 3: ktoré profily oplatí držať v portfóliu?")


def fig_marginal(stack: np.ndarray, models: list, M: dict):
    """Modelový efekt alkoholu na P(kvalita v skupine 7–8) – komunikovateľné číslo.

    Pozor na jednotky: ordinálne modely sa v ordinal_mice() učia na STANDARDIZOVANEJ
    matici (StandardScaler per imputácia). Aj referenčný bod preto musí byť
    standardizovaný – inak by 10 znakov vstúpilo do modelu v surových jednotkách
    (hustota 0,996 namiesto z-skóre ~0), model by bol mimo trénovanej oblasti
    a krivka by boli nezmysly. Overené kontrolou: P(7–8) na mediáne musí sedieť
    k empirickému podielu skupiny 7–8 v dátach.
    """
    import matplotlib.pyplot as plt
    k = list(FEAT).index("alcohol")
    Pj = []
    for i, r in enumerate(models):
        X0 = stack[i]
        sc = StandardScaler().fit(X0)
        Z0 = sc.transform(X0)
        base = np.median(Z0, axis=0)                  # medián už v z-škále
        grid = np.linspace(np.quantile(X0[:, k], 0.02), np.quantile(X0[:, k], 0.98), 60)
        p = []
        for a in grid:
            x = base.copy()
            x[k] = (a - sc.mean_[k]) / sc.scale_[k]   # alkohol tiež v z-škále
            pr = r.predict(pd.DataFrame([x], columns=FEAT))   # (1, 6) stupne 3…8
            p.append(float(pr.to_numpy()[0, -2:].sum()))      # P(7) + P(8)
        Pj.append(p)
    Pj = np.array(Pj)                                  # (m, 60) – jedna krivka/imputácia
    grid = np.linspace(np.quantile(stack[0][:, k], 0.02),
                       np.quantile(stack[0][:, k], 0.98), 60)
    P = Pj.mean(0) * 100                               # pool cez imputácie, v %
    P_sd = Pj.std(0, ddof=1) * 100
    lo_a, hi_a = grid[6], grid[-7]
    lo_p, hi_p = np.interp(lo_a, grid, P), np.interp(hi_a, grid, P)
    fig, ax = plt.subplots(figsize=(8.6, 4.7))
    ax.fill_between(grid, P - P_sd, P + P_sd, color="#8C2437", alpha=0.15, lw=0,
                    label="± 1 SD medzi 10 imputáciami")
    ax.plot(grid, P, color="#8C2437", lw=2.4, label="pool 10 imputácií")
    ax.scatter([lo_a, hi_a], [lo_p, hi_p], c="#8C2437", s=34, zorder=5)
    ax.annotate(f"+ {hi_p - lo_p:.1f} b. b.\nza + {hi_a - lo_a:.1f} % obj.",
                xy=(hi_a, hi_p), xytext=(lo_a, min(hi_p + 3.5, max(P) * 1.02)), fontsize=9.8,
                color="#8C2437",
                arrowprops=dict(arrowstyle="->", color="#8C2437", lw=1.2))
    ax.set_xlabel("obsah alkoholu (% obj.) – ostatných 10 znakov držené na mediáne")
    ax.set_ylabel(f"modelová P(kvalita v skupine {HIGH_LABEL}) v %")
    ax.set_ylim(0, max(P) * 1.18)
    ax.grid(alpha=0.55)
    ax.legend(fontsize=8.6, loc="upper left")
    M["marginal_alcohol_pp"] = round(float(hi_p - lo_p), 2)
    M["marginal_alcohol_rozsah"] = [round(float(lo_a), 2), round(float(hi_a), 2)]
    M["marginal_alcohol_pravdepodobnost"] = [round(float(lo_p), 2), round(float(hi_p), 2)]
    M["marginal_jednotka"] = ("percentá (0–100), nie pravdepodobnosť 0–1; "
                              "b. b. = percentuálne body")
    M["marginal_metoda"] = (f"ordinálny logit fitnutý samostatne pre {len(models)} MICE "
                            "imputácií, krivka je priemer; ostatných 10 znakov = medián "
                            "standardizovanej matice; bod = 2. a 98. percentil alkoholu")
    M["marginal_kontrola"] = {
        "P_na_mediane_alkoholu_pct": round(float(np.interp(np.median(stack[0][:, k]),
                                                           grid, P)), 2),
        "empiricky_podiel_VYSOKA_pct": None,          # doplní main() z dát
        "poznamka": "krivka je modelová, nie podiel vzoriek – medián ostatných znakov "
                    "nie je priemer populácie, preto sa hodnotia len zmeny pozdĺž osi x"}
    vz.finish(fig, "m06_marginal_alcohol.png",
              "Každé ďalšie percento alkoholu posúva šancu na „vysoko hodnotené víno“ nahor",
              f"modelová pravdepodobnosť kvality 7–8 rastie z {lo_p:.1f} % pri {lo_a:.1f} % obj. "
              f"na {hi_p:.1f} % pri {hi_a:.1f} % obj. (ordinálny model, ostatné znaky na mediáne, "
              f"pool {len(models)} imputácií)",
              "Fáza 3: aké číslo môžeme v marketingu použiť bez preháňania?")


# =============================================================================

def main():
    obs = pd.read_csv(DATA_PROCESSED / "wine_sentinel_clean.csv")
    imp = pd.read_csv(DATA_PROCESSED / "wine_main.csv")
    stack = np.load(DATA_PROCESSED / "imputations_chem.npz")["X"]
    qg = json.loads((TESTS / "quality_groups.json").read_text(encoding="utf-8"))
    eps2 = {r["premenná"]: r["epsilon2"] for r in qg["epsilon2_ranking"]}
    M = {"n_pozorovani": int(len(obs)), "n_imputovane": int(len(imp)),
         "disclaimer": ("dataset neobsahuje cenu, predaj ani prieskum zákazníkov; "
                        "kvalita = senzorické skóre panelu, nie nákupné rozhodnutie; "
                        "žiadne zistenie nie je kauzálne"),
         "log1p_promenne": LOG1P}

    print("== 1. Asociácia (pozorované hodnoty) ==")
    assoc = associations(obs)
    assoc.to_csv(TABLES / "marketing_associations.csv", index=False, encoding="utf-8-sig")
    print(assoc[["popis", "spearman_rho", "CI95_lo", "CI95_hi", "q_BH"]].to_string(index=False))

    print("\n== 2. Ordinálna logistická regresia (MICE pooled) ==")
    ordt, models = ordinal_mice(stack, imp[TARGET].to_numpy(), FEAT)
    ordt.to_csv(TABLES / "marketing_ordinal_model.csv", index=False, encoding="utf-8-sig")
    print(ordt[["popis", "OR_na_SD", "OR_CI95_lo", "OR_CI95_hi", "q_BH",
                "beta_r10_spread"]].to_string(index=False))
    po = po_check(imp, FEAT)
    dis = po.attrs["disagreement"]
    po.to_csv(TABLES / "marketing_proportional_odds_check.csv", index=False, encoding="utf-8-sig")
    dis.to_csv(TABLES / "marketing_proportional_odds_disagreement.csv", index=False,
               encoding="utf-8-sig")

    # citlivosť: imputácia S kvalitou (môže koeficienty mierne posunúť)
    impq = pd.read_csv(DATA_PROCESSED / "wine_imputed_with_quality.csv")
    Zq = pd.DataFrame(StandardScaler().fit_transform(impq[FEAT].to_numpy()), columns=FEAT)
    rq = OrderedModel(impq[TARGET].to_numpy(), Zq[FEAT], distr="logit").fit(disp=False)
    k = len(FEAT)
    sens = FEAT_DF.assign(
        OR_chemicka_imputacia=ordt.set_index("premenná").loc[FEAT, "OR_na_SD"].to_numpy(),
        OR_imputacia_s_kvalitou=np.exp(rq.params[:k].to_numpy()))
    sens["rel_zmena_pct"] = (100 * (sens["OR_imputacia_s_kvalitou"]
                                    / sens["OR_chemicka_imputacia"] - 1)).round(1)
    sens.to_csv(TABLES / "marketing_ordinal_sensitivity.csv", index=False, encoding="utf-8-sig")
    M["ordinalita_citlivost_max_abs_zmena_pct"] = float(sens["rel_zmena_pct"].abs().max())

    print("\n== 3. Predikčná dôležitosť (GroupKFold cez duplicity) ==")
    permt, pred_out = predictive(imp)
    permt.to_csv(TABLES / "marketing_permutation_importance.csv", index=False, encoding="utf-8-sig")
    print(pd.DataFrame(pred_out["models"]).to_string())
    shapt, shap_meta = shap_table(imp)
    shapt.to_csv(TABLES / "marketing_shap.csv", index=False, encoding="utf-8-sig")
    print(shapt.head(5).to_string(index=False))

    # ---- konsolidované poradie naprieč všetkými piatimi pohľadmi -------------
    ranked = (assoc[["premenná", "popis", "spearman_rho", "CI95_lo", "CI95_hi"]]
              .merge(ordt[["premenná", "OR_na_SD", "OR_CI95_lo", "OR_CI95_hi", "q_BH"]],
                     on="premenná")
              .merge(permt[["premenná", "perm_imp_RF", "perm_imp_RF_sd"]], on="premenná")
              .merge(shapt[["premenná", "mean_abs_shap", "smer_spearman"]], on="premenná"))
    ranked["epsilon2"] = ranked["premenná"].map(eps2)
    keys = {"assoc": ranked["spearman_rho"].abs(),
            "ord": (ranked["OR_na_SD"] - 1).abs(),
            "perm": ranked["perm_imp_RF"],
            "shap": ranked["mean_abs_shap"],
            "kw": ranked["epsilon2"]}
    for src, key in keys.items():
        ranked[f"poradie_{src}"] = key.rank(ascending=False, method="min").astype(int)
    ranked["median_poradie"] = ranked[[f"poradie_{s}" for s in keys]].median(axis=1)
    ranked = ranked.sort_values("median_poradie", kind="stable")
    ranked.to_csv(TABLES / "marketing_feature_ranking.csv", index=False, encoding="utf-8-sig")
    print("\nkonsolidované poradie (1 = najsilnejší):")
    print(ranked[["popis", "median_poradie", "poradie_assoc", "poradie_ord",
                  "poradie_perm", "poradie_shap", "poradie_kw"]].to_string(index=False))
    w, pw = kendalls_w(ranked[[f"poradie_{s}" for s in keys]].to_numpy())
    M["kendall_w"] = round(float(w), 3)
    M["kendall_w_p"] = float(pw)
    print(f"Kendallova W zhoda 5 metód: W = {w:.3f} (p = {pw:.4g})")

    print("\n== 4. Archetypy a odporúčania ==")
    arch = archetypes(imp)
    arch.to_csv(TABLES / "marketing_archetypes.csv", index=False, encoding="utf-8-sig")
    print(arch.to_string(index=False))
    M["rf_r2"] = pred_out["models"]["Random Forest"]["R2_poolovane"]
    M["gb_r2"] = pred_out["models"]["Gradient Boosting"]["R2_poolovane"]
    M["rf_mae"] = pred_out["models"]["Random Forest"]["MAE_poolovane"]
    recs = recommendations(ranked, arch, M)
    recs.to_csv(TABLES / "marketing_recommendations.csv", index=False, encoding="utf-8-sig")
    for _, r in recs.iterrows():
        print(f"  {r['nález_id']} [{r['status_dôkazu']}] {r['marketing_odporúčanie'][:68]}…")

    M.update({
        "asociacia": assoc.to_dict(orient="records"),
        "ordinalita": ordt.to_dict(orient="records"),
        "ordinalita_citlivost": sens.to_dict(orient="records"),
        "proporcionalita_odds": po.to_dict(orient="records"),
        "proporcionalita_nezhoda": dis.to_dict(orient="records"),
        "permutacna_dolezitost": permt.to_dict(orient="records"),
        "shap": shapt.to_dict(orient="records"),
        "predikcne_modely": pred_out["models"],
        "archetypy": arch.to_dict(orient="records"),
        "odporucania": recs.to_dict(orient="records"),
        "shap_meta": shap_meta,
        "skupina_vysoka": HIGH_LABEL,
        "epsilon2": eps2,
    })

    fig_methods(assoc, ordt, permt, shapt, M)
    fig_ordinal(ordt)
    fig_po(po, dis)
    fig_shap(shapt)
    fig_positioning(imp, M)
    fig_marginal(stack, models, M)
    # kontrola rozumnosti: modelová P na mediáne alkoholu musí byť v ráme
    # empirického podielu skupiny 7–8. Pôvodná verzia krivky bola o tri rády
    # nižšie, lebo referenčný bod nebol standardizovaný – tento assert takú
    # chybu nepustí späť.
    emp = round(100 * float((imp["skupina_kvality"] == HIGH_LABEL).mean()), 2)
    M["marginal_kontrola"]["empiricky_podiel_VYSOKA_pct"] = emp
    p_med = M["marginal_kontrola"]["P_na_mediane_alkoholu_pct"]
    assert 0.05 * emp <= p_med <= 10 * emp, (
        f"modelová P(7–8) = {p_med} % je mimo rádovo očakávaný rámec "
        f"({0.05 * emp:.2f} – {10 * emp:.1f} % pri empirickom {emp} %) – "
        "skontroluj jednotky/vstupy modelu")
    vz.save_manifest("s04_marketing.py")

    (TESTS / "marketing.json").write_text(
        json.dumps(M, indent=1, ensure_ascii=False, default=j), encoding="utf-8")
    print(f"\nS04 hotový → {TESTS / 'marketing.json'}")
    return M


if __name__ == "__main__":
    main()
