# VMM – analýza kvality červeného vína (MPA, VUT)

**Účel dokumentu:** úvod do repozitára – čo projekt skúma, ako sa analýza spúšťa a kde sú výsledky.
**Zdroj čísel:** výhradne artefakty na disku (`results/statistical_tests/*.json`, `results/tables/*.csv`, `data/original/DATA_SOURCE.md`, `requirements.txt`, `src/*.py`). Každá tvrdená hodnota má v texte svoj zdroj.

## Abstrakt

Projekt analyzuje 1 599 vzoriek červeného vína s 11 chemickými znakmi a cieľom `quality` (hodnotenie panelu, pozorované známky 3–8; `results/statistical_tests/audit.json → n_rows, n_feat, quality_counts`). Analýza je plne skriptovaná (žiadny notebook) a beží v šiestich fázach: audit dát, predspracovanie s MICE imputáciou (m = 10, iba z chémie, orez na pozorovaný rozsah = rozhodnutie P3b), empirické zdôvodnenie 4-stupňového členenia kvality, marketingová analýza v troch vrstvách dôkazu, zhlukovanie nezávislé od kvality (kvalita doň nevstúpila) a interpretácia zhlukov ako vínnych štýlov podľa kritérií EÚ. Najsilnejšie znaky sú alkohol (ε² = 0,2584; ρ = +0,4796; OR na 1 SD = 2,43), prchavé kyseliny (ε² = 0,1474; ρ = −0,3785; OR = 0,55) a sírany (ε² = 0,1415); zvyškový cukor je nulový nález (ρ = +0,0317, q_BH = 0,210) (results/statistical_tests/quality_groups.json → epsilon2_ranking; results/statistical_tests/marketing.json → asociacia, ordinalita). Model s 11 znakmi dosahuje R² = 0,4076 oproti referenčnému konštantnému modelu R² = −0,0012 (results/statistical_tests/marketing.json → predikcne_modely). Zhlukovanie bez znalosti kvality volí k = 2 pri siluete 0,194; kvalita sa pozerá až potom a podiel vysoko hodnotených vzoriek rastie z 6,4 % na 24,1 % (χ²(3) = 130,44, Cramér's V = 0,2856) (results/statistical_tests/clustering.json → k_vybrane, indexy, kvalita_po_zhlukovani). Podľa prílohy VII časti D nariadenia (EÚ) 2019/33 všetky vína padajú do pásma suché / polosuché, najvyšší zvyškový cukor je 15,5 g/L (results/statistical_tests/wine_style.json → cukor_rozsah, eu_rozdelenie). Žiadne zistenie nie je kauzálne – dataset neobsahuje odrodu, ročník, cenu ani správanie zákazníkov (data/original/DATA_SOURCE.md, kap. 3 a 6).

## Adresárová mapa

```
VMM/
├─ data/original/          vstup red_wine_quality_Final.csv (nikdy sa neupravuje) + DATA_SOURCE.md
├─ data/processed/         výstupy fáz s02 a s05: wine_sentinel_clean.csv, wine_main.csv,
│                          imputations_chem.npz, wine_complete_case.csv, wine_deduplicated.csv,
│                          wine_imputed_with_quality.csv, cluster_labels{,_k3,_k4}.npy
├─ src/                    run_all.py (orchestrátor), s01…s06, wine_config.py, wine_viz.py
│                          + pomocné skripty (palette_check.py, contact_sheet.py,
│                            build_presentation_formal.py)
├─ results/figures/        grafy, vždy PNG (200 dpi, na slajdy) aj PDF (vektor, na tlač)
├─ results/tables/         tabuľky CSV + figure_manifest.csv (zoznam grafov a ich tvrdení)
├─ results/statistical_tests/  strojové výsledky JSON (audit, preprocess, quality_groups,
│                          marketing, clustering, wine_style)
└─ reports/                PROJECT_AUDIT.md, STATISTICAL_REPORT.md, MARKETING_ANALYSIS.md,
                           WINE_STYLE_INTERPRETATION.md, LIMITATIONS.md
```

Čo v repozitári **nie je** a nebolo vytvorené: `notebooks/` (žiadne notebooky tu nežijú – pôvodný `eda.ipynb` zostal mimo repozitár v `../project_analysis/eda.ipynb` a bol ponechaný bez zásahu), `presentations/` (adresár zatiaľ neexistuje; `src/build_presentation_formal.py` mieri do `presentations/formal/`, ale jeho výstupy tu nie sú) a `src/s07_validation.py` (fáza je vymenovaná v `src/run_all.py → FAZY`, ale súbor neexistuje – viď tabuľka fáz). Adresár momentálne nie je git working copy (žiadna zložka `.git`); `.gitignore` je pripravené na budúce inicializovanie.

## Reprodukovanie z čistého checkoutu

```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (cmd):
.venv\Scripts\activate.bat
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
python src/run_all.py
```

`requirements.txt` obsahuje presné verzie, na ktorých bežila finálna analýza (Python 3.10.9; numpy 2.2.6, pandas 2.3.3, scipy 1.15.3, scikit-learn 1.7.2, statsmodels 0.15.0, matplotlib 3.10.8, shap 0.49.1, joblib 1.5.3). Balíky `python-pptx`, `pillow` a `qrcode` slúžia len na export prezentácií – fázy s01–s06 ich nepotrebujú.

**Jedna fáza:** `python src/run_all.py s03` (akceptuje sa plný aj skrátený názov, `s03` = `s03_quality_groups`; možno zadať aj viac fáz: `python src/run_all.py s02 s04`).
**Od fázy ďalej:** `python src/run_all.py --from s03` spustí s03, s04, s05, s06 a s07, teda všetko od zadanej fázy po koniec zoznamu.
**Neznámy názov fázy** ukáže dostupné fázy a skončí s návratovým kódom 2.

Poradie je pevné – každá fáza číta výstupy predchádzajúcej, takže samostatné spustenie napr. `s05` predpokladá, že v `data/processed/` už ležia matice z `s02`. Orchestrátor po každej fáze tlačí `[s01_audit hotovo za X s]` a na konci celkový čas; pri zlyhaní fázy sa beh preruší a vypíše sa zásobník výnimky.

**Časovanie:** per-fázové časy nie sú zachytené žiadnym verzovaným artefaktom (súbory `*.log` sú v `.gitignore`, teda nepatria do repozitára). Jediné meranie, ktoré bolo počas prípravy správ k dispozícii, je neverzovaný log `out_s04_rerun.log`: samotná fáza `s04` trvala **132,4 s**. Pre ostatné fázy nemeriame nič, preto ich časy citovať nemôžeme. Podľa charakteru výpočtov (MICE m = 10, 2 000 permutácií hraníc, 1 000 permutácií MANOVA, 100 bootstrapov zhlukovania, 5 foldov × 25 opakovaní permutačnej dôležitosti) ide u zvyšných fáz o **rádovo jednotky minút za fázu** (nameraných 132,4 s pre fázu s04 je v súlade s týmto rádom) – ide teda o odhad z náročnosti krokov, nie o meranie.

## Prostredie, ktoré treba poznať

* **Windows + slovenčina v konzole:** pred spustením je potrebné `set PYTHONIOENCODING=utf-8` (PowerShell: `$env:PYTHONIOENCODING="utf-8"`), inak výpisy s diacritikou hodia `UnicodeEncodeError`. Samotné výstupné súbory sa zapisujú s `encoding="utf-8-sig"`, aby sa CSV správne otvorili v Exceli.
* **Grafy bez displeja:** `src/wine_viz.py` nastavuje backend `Agg`, takže sa nič nezobrazuje a neblokuje to – grafy sa len zapisujú do `results/figures/`.
* **Chýbajúca funkcia v scipy:** inštalovaná scipy 1.15.3 v tomto prostredí neobsahuje `scipy.stats.kendallw`, preto `s04_marketing.py` počíta Kendallovo W ručne s korekciou na zhody (poznámka priamo v `requirements.txt`).
* **Jediný zdroj pravdy pre parametre:** `src/wine_config.py` – `SEED = 42`, `N_IMPUTATIONS = 10`, `N_BOOT = 2000`, `N_PERM = 5000`, zoznam `LOG1P` znakov, definícia 4-stupňových skupín a 6 kandidátskych členení, paleta a cesty. Semená jednotlivých MICE imputácií sú `SEED + i` (s02).

## Fázy analýzy

| fáza | skript | čo robí | hlavné nástroje | výstupy |
|---|---|---|---|---|
| s01 | `src/s01_audit.py` | audit dát: chýbajúce bunky a sentinel `pH = −1`, logické kontroly pravidiel, duplicity (`dup_group_id`), odľahlé hodnoty, distribúcia kvality, testy mechanizmu chýbania | pandas, `scipy.stats` (Mann–Whitney, chí-kvadrát), Mahalanobisova vzdialenosť | `results/tables/audit_*.csv`, `results/statistical_tests/audit.json`, grafy `q01`–`q06` |
| s02 | `src/s02_preprocess.py` | P1 sentinel → `NaN`, P2 `log1p` pre 6 zošikmených znakov, P3 MICE (m = 10), P3b orez imputovaných buniek na pozorovaný rozsah, P4 imputácia iba z chémie (bez cieľa) + citlivosť s cieľom, P5 duplicity ponechané, P6 škálovanie až vnútri analýz | `sklearn.impute.IterativeImputer` + `BayesianRidge` (`sample_posterior=True`, `max_iter=20`, `random_state=SEED+i`), 5-násobná KV | `data/processed/*`, `results/tables/preprocess_*.csv`, `results/statistical_tests/preprocess.json`, graf `r01` |
| s03 | `src/s03_quality_groups.py` | A: permutačný test susedných hraníc a porovnanie 6 kandidátskych členení; B: porovnanie 4 skupín – Kruskal–Wallis + ε², Welchova ANOVA, Levene, Dunn s BH, Cliffso delta, bootstrap IS mediánov, MANOVA s permutačným testom | `scipy.stats`, `statsmodels.multivariate.manova.MANOVA`, `statsmodels.stats.oneway`, `multitests`, `sklearn` (silhouette, Calinski–Harabasz, KMeans ako referencia) | `results/tables/quality_*.csv`, `results/statistical_tests/quality_groups.json`, grafy `g01`–`g09` |
| s04 | `src/s04_marketing.py` | 3 vrstvy dôkazu: asociácia (Spearman + bootstrap CI + BH), adjustovaná asociácia (ordinálny logit, MICE pooling podľa Rubinových pravidiel, kontrola proporcionality odds), predikčná dôležitosť (permutácia na udržaných foldoch, SHAP, referenčný konštantný model); archetypy a odporúčania N1–N6 | `statsmodels.miscmodels.ordinal_model.OrderedModel`, `sklearn` (`GroupKFold`, `DummyRegressor`, `RandomForestRegressor`, `GradientBoostingRegressor`), `shap` (TreeExplainer) | `results/tables/marketing_*.csv`, `results/statistical_tests/marketing.json`, grafy `m01`–`m06` |
| s05 | `src/s05_clustering.py` | zhlukovanie bez kvality (guard `assert_no_quality()`), voľba k konsenzom piatich indexov, stabilita (bootstrap, medzi imputáciami, dedup, winsorizácia, alternatívne metódy), profily zhlukov a až potom porovnanie kvality | `sklearn.cluster` (KMeans, AgglomerativeClustering, DBSCAN), `sklearn.mixture.GaussianMixture`, `scipy.cluster.hierarchy`, silhouette / Davies–Bouldin / Calinski–Harabasz / elbow / gap štatistika | `results/tables/cluster_*.csv`, `results/statistical_tests/clustering.json`, `data/processed/cluster_labels*.npy`, grafy `c01`–`c09` |
| s06 | `src/s06_wine_style.py` | kontrola kritérií prílohy VII časti D nariadenia (EÚ) 2019/33 na dátach, právna klasifikácia každého vína, citlivosť na prevodný faktor kyselín, interpretácia zhlukov ako vínnych štýlov (k = 2, 3, 4) | pandas, `scipy.stats` | `results/tables/wine_style_*.csv`, `results/statistical_tests/wine_style.json`, grafy `w01`–`w02` |
| s07 | `src/s07_validation.py` | **v príprave** (fáza je vymenovaná v `src/run_all.py → FAZY`, súbor zatiaľ neexistuje; bežecký beh preto končí na tejto fáze hlásením chýbajúceho modulu) | – | – |

## Pôvod a licencia dát

Zdrojový súbor `data/original/red_wine_quality_Final.csv` má 1 599 riadkov × 12 stĺpcov a SHA-256 `c99cf4d2598094a42d6d0808958c4f3ae7c4cffa2801d43bedbe08296f48ce8b`; kópia v repozitári je byte-identická so zadaným súborom (`data/original/DATA_SOURCE.md`, kap. 1; zhodne `results/statistical_tests/audit.json → sha256`). Stĺpcová štruktúra, jednotky aj rozsahy zodpovedajú verejnému datasetu **Wine Quality – Red** (UCI Machine Learning Repository), publikovanému v práci P. Cortez, A. Cerqueira, F. Batista, *Wine quality and wine variety characterization by physico-chemical analysis and neural networks*, Neurocomputing 72 (2009) 164–174. Predchádzajúca analýza robila riadkové porovnanie s referenčnou verziou a zistila, že ide o **kurzovú modifikáciu** – umelo vytvorené chýbajúce hodnoty a sentinel `pH = −1` (`data/original/DATA_SOURCE.md`, kap. 2). Projekt preto pracuje s chýbajúcimi hodnotami ako so skutočnou chýbajúcou informáciou a referenčné hodnoty nedoplňuje (bolo by to účelové zlepšenie výsledkov). Lokálny súbor **nie je dodaný so žiadnym licenčným textom**; pre školské a obhajobové použitie ho považujeme za použiteľný s citáciou pôvodu, pri verejnom alebo komerčnom použití je potrebné overiť podmienky UCI – repozitár držíme súkromný (`data/original/DATA_SOURCE.md`, kap. 5). Dáta obsahujú **iba červené vína** a neobsahujú odrodu, ročník, oblast, cenu ani predaj (kap. 3 a 6).

## Čo zámerne nie je v gite (`.gitignore`)

Python cache a prostredia (`__pycache__/`, `*.py[cod]`, `.venv/`, `venv/`, `env/`), dočasné súbory a logy (`*.log`, `*.tmp`, `~$*`, `.ipynb_checkpoints/`, `Thumbs.db`, `.DS_Store`), **dočasné kontrolné výstupy** (`contact_*.png`, `diff_*.txt`, `out_*.txt`), veľké a cudzie formáty (`*.zip`, `*.7z`, `*.rar`, `*.xlsx`, `*.xls`, `*.ppt`, `*.pptx.bak`, `*_backup_*/`) a akékoľvek tajné údaje (`.env`, `*.key`, `*.pem`, `credentials*`, `token*`). Výsledky (grafy PNG/PDF, tabuľky CSV, štatistické JSON) sú naopak súčasťou repozitára – práve ony majú byť čitateľné bez opätovného spustenia analýzy.

## Kde čo nájdete

* **Grafy:** `results/figures/`, predpona podľa fázy (`q01`–`q06` audit, `r01` imputácia, `g01`–`g09` skupiny kvality, `m01`–`m06` marketing, `c01`–`c09` zhlukovanie, `w01`–`w02` vínny štýl), každý ako PNG + PDF. Zoznam grafov s ich tvrdeniami a číslami: `results/tables/figure_manifest.csv` (pozor, manifest obsahuje aj duplicitné riadky z opakovaných spustení – obsahovo ide o 33 grafov).
* **Tabuľky:** `results/tables/*.csv` (UTF-8 s BOM).
* **Strojové výsledky:** `results/statistical_tests/*.json` – konsolidované čísla vrátane metadát (semeno, počet bootstrapov, počet permutácií).
* **Správy:** `reports/` – `PROJECT_AUDIT.md` (stav pred a po), `STATISTICAL_REPORT.md`, `MARKETING_ANALYSIS.md`, `WINE_STYLE_INTERPRETATION.md`, `LIMITATIONS.md`.
* **Prezentácie:** zatiaľ nie sú súčasťou repozitára (adresár `presentations/` neexistuje).

## Najdôležitejšie závery (s zdrojmi)

1. **Dáta sú analyzovateľné, ale nie úplné:** 751 postihnutých buniek (4,27 %) z 17 589 v 532 riadkoch (33,27 %), z toho 552 `NaN` a 199 sentinelov `pH = −1`; logické kontroly pravidiel 0 porušení; 23 testov mechanizmu chýbania – 1 signifikantný na 0,05 a žiadny po BH korekcii, teda vzory sú konzistentné s MCAR (čo MCAR nedokazuje) (results/statistical_tests/audit.json; results/tables/audit_mcar_tests.csv; graf q01_missing_by_variable.png).
2. **Duplicity sú skutočné opakovania meraní, nemazali sme ich:** 237 riadkov v 115 skupinách, 122 nadbytočných (14,82 %), modelovanie cez `GroupKFold` cez `dup_group_id` (results/statistical_tests/audit.json → dup_*; results/tables/audit_duplicates.csv).
3. **Imputácia MICE s orezom P3b:** 10 imputácií počítaných iba z chémie, po `expm1` sa orezalo 1 587 imputovaných buniek na pozorovaný rozsah – bez orezu by vznikli fyzikálne nemožné hodnoty (zvyškový cukor 2 548 277,1 g/L, alkohol 56,5 % obj.) (results/statistical_tests/preprocess.json → P3b_orezane_buniek_spolu, P3b_max_pred_orezom; results/tables/preprocess_imputation_clip.csv).
4. **4-stupňové členenie kvality je podložené dátami, nie zvykom:** permutačne podporené hranice 4|5, 5|6, 6|7; nepodporené 3|4 (p = 0,308) a 7|8 (p = 0,463); G4 je jediné členenie s čistým súladom (results/tables/quality_adjacent_boundaries.csv; results/tables/quality_partition_comparison.csv; graf g01_partition_choice.png).
5. **Znaky s efektom: alkohol, prchavé kyseliny, sírany.** ε² = 0,2584 / 0,1474 / 0,1415, pri 10 z 11 znakov signifikantných po BH korekcii; zvyškový cukor ε² = 0,002 a p = 0,103 (results/statistical_tests/quality_groups.json → epsilon2_ranking, n_significant_q05; results/tables/quality_group_tests.csv; graf g05_effect_sizes.png).
6. **Rebríček dôležitosti je naprieč metódami zhodný:** Kendallovo W = 0,853 (p = 5,7 × 10⁻⁶); prvé tri priečky (alkohol, prchavé kyseliny, sírany) dávajú všetky štyri metódy; zvyškový cukor ani pH nie sú v prvej štvorke ani jednou metódou (results/statistical_tests/marketing.json → kendall_w, top4_podla_metody; results/tables/marketing_feature_ranking.csv; graf m01_method_comparison.png).
7. **Predikcia je slabá, ale nad referenciou:** RF R² = 0,4076 (poolované), GB R² = 0,3730, referenčný konštantný model R² = −0,0012 a MAE 0,6836; zníženie MAE o 31,3 % (results/statistical_tests/marketing.json → predikcne_modely); komunikovateľný modelový efekt alkoholu: P(kvalita 7 – 8) rastie z 3,99 % pri 9,42 % obj. na 35,78 % pri 12,69 % obj., teda +31,78 percentuálneho bodu – ide o modelovú pravdepodobnosť, nie podiel vzoriek (results/statistical_tests/marketing.json → marginal_alcohol_pravdepodobnost, marginal_alcohol_pp, marginal_kontrola; graf m06_marginal_alcohol.png).
8. **Zhlukovanie bez kvality našlo slabú štruktúru:** k = 2 konsenzom indexov, najvyššia silueta len 0,194 a pravidlo 1 SE pri gap štatistike ukazuje na k = 1 (prírastok 0,0028 pri SE 0,0079) (results/statistical_tests/clustering.json → k_vybrane, gap, volba_k).
9. **Kvalita sa na zhluky pozerala až po ich fixnutí:** χ²(3) = 130,44 (p = 4,4 × 10⁻²⁸), Cramér's V = 0,2856, podiel vysoko hodnotených 6,4 % → 24,1 % (results/statistical_tests/clustering.json → kvalita_po_zhlukovani; results/tables/cluster_quality.csv; graf c07_cluster_quality_after.png).
10. **Vínny štýl:** všetkých 1 599 vín je suchých alebo polosuchých (1 496 / 103), maximum cukru 15,5 g/L je tretinou prahu 45 g/L pre polosladké víno; oficiálne označenie však tvrdiť nemôžeme, lebo chýba glycerol, extrakt a senzorika (results/statistical_tests/wine_style.json → eu_rozdelenie, cukor_rozsah, kontrola_kriterii; https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32019R0033).
