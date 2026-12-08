# Štatistická správa – analýza kvality červeného vína (VMM)

**Účel dokumentu:** kompletný štatistický účet projektu v poradí, v akom beží pipeline (s01 → s06), so všetkými testami, ich hypotézami, hladinami, veľkosťami efektu a zdrojovým artefaktom.
**Zdroj čísel:** `results/statistical_tests/*.json`, `results/tables/*.csv`, `data/processed/*`, parametre zo `src/wine_config.py` a `src/s01…s06*.py`. Nič nie je odhadované; ak hodnota v artefaktoch nie je, je to v texte povedané.

## 0 Konvencie, ktoré platia pre celú správu

| položka | hodnota | zdroj |
|---|---|---|
| semienko | 42 (MICE `random_state = 42 + i`) | `src/wine_config.py → SEED`; `src/s02_preprocess.py → mice()` |
| bootstrap resamplingov (intervaly spoľahlivosti) | 2 000 | `wine_config.py → N_BOOT`; `audit.json → n_boot`; `quality_groups.json → n_boot` |
| permutácie (globálna konštanta) | 5 000 | `wine_config.py → N_PERM`; `quality_groups.json → n_perm` |
| permutácie – test susedných hraníc | 2 000 (najmenšie možné p = 1/2001 = 0,0005) | `src/s03_quality_groups.py → adjacent_scores(n_perm=2000)`; `quality_adjacent_boundaries.csv → permutačne_p` |
| permutácie – MANOVA (hlavná 4 skupiny) | 1 000 (p = 0,000999) | `src/s03_quality_groups.py → manova_main(n_perm=1000)`; `quality_groups.json → manova.permutačný_test` |
| permutácie – MANOVA po členeniach | 300 (p = 0,00332) | `src/s03_quality_groups.py → manova_for_partitions(n_perm=300)`; `quality_partition_manova.csv` |
| MICE imputácií m | 10 (primárna = prvá) | `wine_config.py → N_IMPUTATIONS`; `preprocess.json → m_imputations` |
| korekcia mnohonásobného porovnávať | Benjamini–Hochberg (BH), `q_BH` | `statsmodels.stats.multitest.multipletests` v s03, s04 |
| prahy veľkosti efektu pre ε² | malý ≥ 0,01, stredný ≥ 0,06, veľký ≥ 0,14 | `src/s03_quality_groups.py` (osy grafu g05); `quality_groups.json → n_large_effect` (3 znaky s ε² ≥ 0,14) |
| hladina | α = 0,05, rozhodujeme po BH korekcii ak je uvedené `q_BH` | konzistentné naprieč fázami |

Čísla sú v texte zaokrúhlené (hladiny na 2–3 platné číslice, štatistiky na 2–4 desatinné miesta); nezaokrúhlené tvary sú v citovaných artefektoch.

## 1 Dáta a duplicity (s01_audit)

Vstupom je `data/original/red_wine_quality_Final.csv` s 1 599 riadkami, 11 chemickými znakmi a cieľom `quality`, teda 17 589 chemických buniek (`results/statistical_tests/audit.json → n_rows, n_feat, n_cells`). Cieľová premenná je ordinálna a silne nevyvážená: známkujúce počty 3: 10, 4: 53, 5: 681, 6: 638, 7: 199, 8: 18; priemer 5,636, medián 6,0, smerodajná odchýlka 0,8076; najčastejší stupeň tvorí 42,59 % a stupne 5 a 6 spolu 82,49 % vzoriek (audit.json → quality_counts, quality_mean, quality_median, quality_sd, quality_modal_share_%, quality_top2_share_%). Pôvodné stupne 0–10 sa v dátach nevyskytujú (audit.json → quality_missing_levels: 0, 1, 2, 9, 10). ilustračne `results/figures/q06_quality_distribution.png`.

Rozsahy a šikmosť (results/tables/audit_describe.csv): zvyškový cukor 0,9–15,5 g/L so šikmosťou 4,529, chloridy 0,012–0,611 g/L so šikmosťou 5,768, sírany 0,33–2,0 g/L (2,437), celkový SO₂ 6–289 mg/L (1,515), voľný SO₂ 1–72 mg/L (1,251), netekavé kyseliny 4,6–15,9 g/L (1,002). Práve týchto 6 znakov s |skew| > 1 tvorí zoznam `LOG1P` (`wine_config.py`); graf `q05_distributions.png`.

Logické kontroly fyzikálnej koherentnosti (voľný SO₂ > celkový SO₂, pH mimo ⟨2,5; 4,5⟩ po odstránení sentinelu, hustota mimo ⟨0,98; 1,06⟩, alkohol mimo ⟨5; 18⟩ %, záporné hodnoty, kvalita mimo 0–10 aj mimo pozorovaných 3–8, cukor > 20 g/L) mali **0 porušení** (results/tables/audit_logic_checks.csv; audit.json → logic_violations). Kontrola presnosti zápisu ukázala 6 záznamov alkoholu podozrivo dlhých (audit.json → precision_anomalies, alcohol.n_podozrivo_dlhy_zapis).

Odľahlé hodnoty sme nepovažovali za chyby merania. IQR pravidlo ich ukazuje najviac pri zvyškovom cukre (153 vzoriek mimo 1,5×IQR, 9,73 %) a chloridoch (109, 6,93 %) (results/tables/audit_outliers.csv); Mahalanobisova vzdialenosť na 1 067 úplných riadkoch prekročila kritickú hodnotu 31,26 (99,9 % kvantil) v 44 prípadoch, maximum 82,79 (audit.json → mahalanobis_n, mahalanobis_out_n, mahalanobis_max, mahalanobis_crit0999). Interpretácia: ide o extrémne, no fyzikálne možné vína (rozsahy sedlia v regulačných limitoch), preto zostávajú v dátach a ich vplyv sa merá citlivosťou (winsorizácia v s05, neparametrické testy v s03/s04).

**Duplicity.** 108 skupín po 2 a 7 skupín po 3 identických chemických profiloch, teda 237 riadkov zasiahnutých, 122 nadbytočných, 14,82 % vzorky; po deduplikácii by zostalo 1 477 riadkov (audit.json → dup_group_sizes, dup_rows_involved, dup_extra_rows, dup_rows_involved_%, rows_deduplicated; results/tables/audit_duplicates.csv). Zmes kvality v duplicitných skupinách sa od zmesi celej vzorky líši najviac o 5,5 percentuálneho bodu (audit.json → dup_quality_max_abs_diff = 0,0551), teda duplicity nenafukujú iba N, ale nemenia ani rozdelenie cieľa. Rozhodnutie: duplicity sme **nemazali** – idú o reálne opakované analýzy a všetky modelované úlohy používajú `GroupKFold` cez `dup_group_id`, aby sa rovnaká vzorka nevyskytla naraz vo výcviku aj v teste (`src/s02_preprocess.py → P5`, `src/s04_marketing.py → fold_permutation`). Detekcia je navyše spodným odhadom: chýbajúca bunka rozbije zhodu (audit.json → dup_note; graf `q04_duplicates.png`).

## 2 Mechanizmus chýbania a imputácia (s02_preprocess)

### 2.1 Čo chýba a prečo
Chýbajúcich buniek je 552 tokenových `NaN` plus 199 sentinelov `pH = −1`, spolu 751 = 4,27 % z 17 589; zasiahnutých je 532 riadkov = 33,27 %; úplne kompletných riadkov je 1 067 (audit.json → missing_cells_nan_token, sentinel_ph_n, missing_cells_after_sentinel, missing_share_%, rows_with_missing, rows_complete). Sentinel sme vyhodnotili ako kód chýbajúcej hodnoty, nie ako meranie: jeho zaradením by mediánové pH kleslo z 3,3134 na 2,7766 a smerodajná odchýlka stúpla z 0,1546 na 1,4316 (audit.json → ph_raw_mean, ph_clean_mean, ph_raw_sd, ph_clean_sd; graf `q03_ph_sentinel.png`); po vyčistení sú všetky pH v logickom rozsahu (audit_logic_checks.csv).

Zastúpenie podľa znaku je nerovnomerné a blokové (results/tables/audit_missing.csv): hustota 334 buniek (20,89 %), pH 199 (12,45 %), netekavé kyseliny 56 (3,50 %), sedem znakov zhodne po 27 (1,69 %) a **kyselina citrónová a voľný SO₂ vôbec nechýbajú (0 buniek)**. Chýbanie tvorí 12 vzorov (audit.json → n_missing_patterns), z toho 264 riadkov tvorí čistý blok „chýba len hustota“ (16,51 %), 151 riadkov „chýba len pH“ (9,44 %) a 21 riadkov blok siedmich znakov naraz (results/tables/audit_missing_patterns.csv; graf `q02_missing_patterns.png`).

Mechanizmus sme testovali 23 testmi (Mann–Whitney medzi riadkami s a bez chyby pre 11 znakov + kvalitu; chí-kvadrát chýbanie × kvartil kvality). Na hladine 0,05 bol signifikantný jediný test (chloridy, p = 0,0416) a po BH korekcii nezostal signifikantný žiadny (q_BH = 0,957); záver auditu: „vzory chýbania sú konzistentné s MCAR, čo však MCAR nedokazuje“ (results/tables/audit_mcar_tests.csv; audit.json → mcar_tests_n, mcar_tests_sig_at_005, mcar_tests_sig_q05, mcar_conclusion).

### 2.2 Model imputácie
Rozhodnutia a ich dôvody (dokumentované v docstringu `src/s02_preprocess.py`):

* **P2 transformácia `log1p`** pred imputáciou aj pred modelmi pre 6 znakov s |skew| > 1, po imputácii spätný `expm1` (preprocess.json → log1p_vars). Bez transformácie by imputačný model predpokladal normálnosť na silno zošikmených znakoch.
* **P3 MICE:** `IterativeImputer(estimator=BayesianRidge(), max_iter=20, sample_posterior=True, initial_strategy="median", random_state=42+i)`, m = 10 imputácií, primárna je prvá (zapisuje sa do `data/processed/wine_main.csv`; zásobník všetkých 10 je v `data/processed/imputations_chem.npz`).
* **P4 imputácia iba z chémie (bez `quality`).** Dôvod: zhlukovanie vo fáze s05 musí byť neřízené; keby kvalita vstúpila do imputačného modelu, vstúpila by nepriamo do zhlukov. Citlivosť s kvalitou sa počíta osobitne (m = 1, semienko 141) iba pre supervízované modely → `data/processed/wine_imputed_with_quality.csv`.
* **P3b orez imputovaných buniek na pozorovaný rozsah znaku.** MICE vzorkuje z normálneho rozdelenia na `log1p` škále a po `expm1` je ťah silne pravostranne zošikmený; bez orezu by imputácia produkovala fyzikálne nemožné hodnoty. Namerané maximá pred orezom: zvyškový cukor 2 548 277,1 g/L (pozorované maximum 15,5), alkohol 56,47 % obj. (pozorovaných 14,9), netekavé kyseliny 459,14 g/L (15,9), sírany 177,14 g/L (2,0), celkový SO₂ 2 307,52 mg/L (289) (results/tables/preprocess_imputation_clip.csv; preprocess.json → P3b_max_pred_orezom). Orezaných bolo **1 587 imputovaných buniek z 10 imputácií**, najviac pri netekavých kyselinách (388), ďalej alkohol 228, zvyškový cukor 217, sírany 217, hustota 200, chloridy 103, celkový SO₂ 95, prchavé kyseliny 94, pH 45; kyselina citrónová a voľný SO₂ 0 (preprocess.json → P3b_orezane_buniek_spolu, P3b_orezane_podla_znaku; preprocess_imputation_clip.csv → orezanych_buniek_z_m10). Orez sa vzťahoval výhradne na imputované bunky, pozorované hodnoty sa nemenili (`clip_to_observed()`).
* **P5/P6** duplicity ponechané so stĺpcom `dup_group_id`; škálovanie sa robí až vnútri jednotlivých analýz na danej imputácii.

### 2.3 Kvalita imputácie a jej dôsledok
Ako dobre je ktorý znak predpovedateľný z ostatných (BayesianRidge, 5-násobná KV na kompletných riadkoch; results/tables/preprocess_imputation_r2.csv): najhoršie zvyškový cukor R² = 0,092, sírany 0,216, chloridy 0,251, prchavé kyseliny 0,417, voľný SO₂ 0,641, celkový SO₂ 0,671, kyselina citrónová 0,674, alkohol 0,686, pH 0,707, hustota 0,853, netekavé kyseliny 0,875 (preprocess.json → imputation_worst_var = residualSugar, imputation_worst_R2 = 0,092). Priamy dôsledok: imputované hodnoty slabšie predpovedateľných znakov sú takmer „dosadeným priemerom“ a ich vzťah ku kvalite je preto konzervatívne podhodnotený (viac v `reports/LIMITATIONS.md`).

Rozhodnutie o imputácii mení presnosť, nie závery: Spearmanova korelácia so znakmi kvality sa medzi 10 imputáciami líši najviac o 0,0343 (priemer 0,0170) (preprocess.json → rho_spread_across_imputations_max, rho_spread_mean; results/tables/preprocess_imputation_spread.csv) a maximálny rozdiel ρ medzi stratégie „kompletné riadky / mediánová imputácia / MICE #1“ je 0,0282 (preprocess.json → sensitivity_max_abs_rho_diff; results/tables/preprocess_sensitivity.csv; graf `r01_imputation_sensitivity.png`). Porovnaním v tabuľke citlivosti drží poradí aj znamienka: alkohol ρ = 0,4763 (kompletné riadky) / 0,4746 (medián) / 0,4625 (MICE #1), prchavé kyseliny −0,394 / −0,374 / −0,3658, zvyškový cukor 0,0541 / 0,0313 / 0,0382.

## 3 Členenie kvality: pre práve 4 skupiny (s03, časť A)

### 3.1 Sú susedné stupne vôbec merateľné?
Každú hranicu medzi susednými stupňami (3|4, 4|5, 5|6, 6|7, 7|8) sme testovali tromi pohľadmi: multivariačná vzdialenosť ťažísk v štandardizovanom 11-rozmernom priestore s permutačným p-hodnoten (2 000 permutácií, teda bez predpokladu normálnosti a férové aj pri n = 10), Cliffso delta a Mann–Whitney p-hodnoty pre 4 kľúčové znaky s BH korekciou (src/s03_quality_groups.py → adjacent_scores; results/tables/quality_adjacent_boundaries.csv).

| hranica | n nižší / vyšší | d (multivariačné) | permutačné p | krit. d (95 %) | q_BH (top 4 znaky) | podporená |
|---|---|---|---|---|---|---|
| 3 vs 4 | 10 / 53 | 1,319 | 0,3083 | 1,774 | 0,4318 | nie |
| 4 vs 5 | 53 / 681 | 1,354 | 0,0005 | 0,683 | 0,0010 | **áno** |
| 5 vs 6 | 681 / 638 | 1,132 | 0,0005 | 0,259 | 2,8 × 10⁻⁴² | **áno** |
| 6 vs 7 | 638 / 199 | 1,329 | 0,0005 | 0,390 | 2,4 × 10⁻²¹ | **áno** |
| 7 vs 8 | 199 / 18 | 0,770 | 0,4628 | 1,208 | 0,0958 | nie |

Podporované hranice sú teda 4|5, 5|6 a 6|7; nepodporované 3|4 a 7|8 (quality_groups.json → supported_boundaries, unsupported_boundaries). Pozor na čítanie stĺpca d: samotná vzdialenosť ťažísk je pri 3 vs 4 väčšia ako pri 5 vs 6, ale pri n = 10 vs 53 je permutačné rozloženie nulovej hypotézy veľmi široké (kritická hodnota 1,774) – preto hranica nepodporovaná. Hranica 5|6 je pritom tá, ktorú pôvodné 3-skupinové členenie (3-4 / 5-6 / 7-8) maskovalo vnútri jednej skupiny. Ilustrácia: graf `g02_adjacent_boundaries.png`.

Pre hranicu 5 vs 6 sme robili aj podrobné univariačné porovnanie (Cliffso delta + Mann–Whitney + BH, quality_groups.json → split_5_vs_6): alkohol δ = +0,4397 (p = 7,0 × 10⁻⁴³), sírany +0,3041 (2,4 × 10⁻²¹), prchavé kyseliny −0,2784 (4,0 × 10⁻¹⁸), celkový SO₂ −0,2247 (2,4 × 10⁻¹²), chloridy −0,1714 (9,1 × 10⁻⁸), hustota −0,1594 (7,8 × 10⁻⁶), kyselina citrónová +0,0866 (0,0064) – spolu **7 z 11 znakov signifikantných po BH korekcii** (split_5_vs_6_significant = 7); netekavé kyseliny (δ = 0,0318, p = 0,326), zvyškový cukor (−0,0164, p = 0,609), voľný SO₂ (−0,0559, p = 0,079) a pH (0,0564, p = 0,098) signifikantné nie sú.

### 3.2 Porovnanie 6 kandidátskych členení
Každé členenie sme hodnotili v rovnakom štandardizovanom 11-rozmernom priestore (MICE #1, n = 1 599): multivariačná η², η² na jeden rez hranicou, silueta, Calinski–Harabasz, veľkosť najmenšej skupiny a súlad s permutačne podloženými hranicami (results/tables/quality_partition_comparison.csv; quality_groups.json → partition_comparison; graf `g01_partition_choice.png`).

| členenie | k | min. skupina n | silueta | Calinski–Harabasz | multivariačná η² | η² na hranicu | chybajúce podporené hranice | zbytočné hranice | čistý súlad |
|---|---|---|---|---|---|---|---|---|---|
| **G4 3-4 ∣ 5 ∣ 6 ∣ 7-8 (navrhované)** | **4** | **63** | **0,0004** | **30,9** | **0,0550** | **0,01832** | **0** | **0** | **áno** |
| G3 3-4∣5-6∣7-8 (pôvodný návrh) | 3 | 63 | 0,0371 | 30,7 | 0,0370 | 0,0185 | 1 | 0 | nie |
| G3 3∣4-6∣7-8 | 3 | 10 | 0,0566 | 27,7 | 0,0335 | 0,01676 | 2 | 1 | nie |
| G2 3-5∣6-8 (diametrálne) | 2 | 744 | 0,0452 | 58,9 | 0,0356 | 0,03559 | 2 | 0 | nie |
| G5 3∣4∣5∣6∣7-8 | 5 | 10 | −0,0021 | 23,6 | 0,0560 | 0,0140 | 0 | 1 | nie |
| G6 3∣4∣5∣6∣7∣8 (stupne) | 6 | 10 | −0,0078 | 19,3 | 0,0570 | 0,0114 | 0 | 2 | nie |

**Dokumentovaná pasca:** multivariačná η² rastie s každým ďalším rezom, takže sama o sebe vybrať nedokáže – najvyššiu η² má G6 (0,0570) práve preto, že má najviac skupín, a G4 je na druhom mieste (0,0550). Rozhodujú preto tri kritériá súčasne (η² na jeden rez, veľkosť najmenšej skupiny a súlad s permutačne podloženými hranicami); G4 je **jediné členenie s čistým súladom** – nakreslí presne tri podporené hranice, nevynechá žiadnu a nepridá žiadnu navyše (src/s03_quality_groups.py → partition_scores, komentár k „pasci“). Referencia KMeans v tom istom priestore dáva siluetu 0,1996 (k = 2), 0,1826 (k = 3), 0,1958 (k = 4), 0,1785 (k = 5) (quality_groups.json → kmeans_reference_silhouette) – teda ani optimálne nesúvisiace rozdelenie nie je výrazné, čo je v súlade s nízkou siluetou samotných skupín kvality.

### 3.3 Multivariačné testy členenia
MANOVA 4 skupín na 11 znakoch (MICE #1, n = 1 599): Wilks' λ = 0,6373, F(33; 4 670,4) = 23,38, p = 2,14 × 10⁻¹²⁹; Pillaiho stopa 0,3889 (p = 2,28 × 10⁻¹¹⁸), Hotelling–Lawley 0,5283 (p = 6,74 × 10⁻¹³⁸), Royov najväčší koreň 0,4397 (p = 2,69 × 10⁻¹¹⁷). Permutačný test bez predpokladu normality (1 000 permutácií) dáva p = 0,000999 pri kritickom λ₀,₀₅ = 0,9707, teda pozorovaná λ je hlboko v chvoste (quality_groups.json → manova; results/tables/quality_partition_manova.csv). Porovnanie členení permutačným testom (300 permutácií) je pre všetky členenia signifikantné (p_perm = 0,00332), líšia sa však Wilks' λ: G4 0,6373, G5 0,6262, G6 0,6181, G3 (pôvodný) 0,7477, G2 0,7658, G3 3|4-6|7-8 0,7706 – čo je tentistý argument, že rozdielnosť skupín rastie s počtom rezov, a preto o voľbe rozhoduje súlad s hranicami a nie p-hodnota.

## 4 Porovnanie 4 skupín (s03, časť B)

Primárne výsledky sú počítané na **pozorovaných hodnotách** (bez imputácie), pretože imputácia by umelo zuzila intervaly spoľahlivosti; MICE slúži ako citlivosť (quality_groups.json → primary_data, multivariate_data). Veľkosti skupín (pozorované): Nízka (3–4) 63, Stredne nízka (5) 681, Stredne vysoká (6) 638, Vysoká (7–8) 217 (audit.json/quality_groups.json → group_n_obs).

### 4.1 Deskriptíva s bootstrap intervalmi mediánov
Príklad kľúčových znakov (results/tables/quality_group_descriptives.csv, 2 000 bootstrapov):

| znak (jednotka) | Nízka (3–4) medián [95 % IS] | Stredne nízka (5) | Stredne vysoká (6) | Vysoká (7–8) |
|---|---|---|---|---|
| Alkohol (% obj.) | 10,0 [9,8; 10,5], n = 61 | 9,7 [9,6; 9,7], n = 667 | 10,5 [10,4; 10,7], n = 631 | 11,6 [11,3; 11,7], n = 213 |
| Prchavé kyseliny (g/L) | 0,68 [0,61; 0,785], n = 61 | 0,58 [0,57; 0,60], n = 667 | 0,50 [0,48; 0,51], n = 631 | 0,37 [0,35; 0,39], n = 213 |
| Sírany (g/L) | 0,56 [0,54; 0,57], n = 61 | 0,58 [0,57; 0,59], n = 667 | 0,64 [0,63; 0,65], n = 631 | 0,74 [0,72; 0,76], n = 213 |
| Kyselina citrónová (g/L) | 0,08 [0,04; 0,19], n = 63 | 0,23 [0,21; 0,24], n = 681 | 0,26 [0,24; 0,29], n = 638 | 0,40 [0,38; 0,43], n = 217 |
| Zvyškový cukor (g/L) | 2,1 [2,0; 2,2], n = 61 | 2,2 [2,1; 2,2], n = 667 | 2,2 [2,1; 2,2], n = 631 | 2,3 [2,2; 2,4], n = 213 |

Graficky: `g03_group_boxplots.png` (rozdelenia), `g04_violin_alcohol_volatile.png` (alkohol +1,6 % obj. a prchavé kyseliny na 54 % ich pôvodnej hodnoty medzi nízkou a vysokou skupinou), `g06_group_profile_heatmap.png` (profil skupín).

### 4.2 Testy rozdielov skupín (results/tables/quality_group_tests.csv)

| znak | n | H (Kruskal–Wallis) | p_KW | q_KW_BH | ε²_KW | F Welch | p_Welch | η²_Welch | p_Levene |
|---|---|---|---|---|---|---|---|---|---|
| Alkohol | 1 572 | 408,12 | 3,9 × 10⁻⁸⁸ | 4,2 × 10⁻⁸⁷ | **0,2584** | 192,43 | 4,3 × 10⁻⁶⁴ | 0,7023 | 3,0 × 10⁻²⁴ |
| Prchavé kyseliny | 1 572 | 234,08 | 1,8 × 10⁻⁵⁰ | 1,0 × 10⁻⁴⁹ | **0,1474** | 87,13 | 2,4 × 10⁻³⁸ | 0,5172 | 1,2 × 10⁻⁷ |
| Sírany | 1 572 | 224,82 | 1,8 × 10⁻⁴⁸ | 6,7 × 10⁻⁴⁸ | **0,1415** | 41,52 | 9,2 × 10⁻²² | 0,3351 | 0,970 |
| Celkový SO₂ | 1 572 | 105,99 | 8,0 × 10⁻²³ | 2,2 × 10⁻²² | 0,0657 | 36,49 | 1,3 × 10⁻¹⁹ | 0,3042 | 4,8 × 10⁻²¹ |
| Kyselina citrónová | 1 599 | 93,51 | 3,9 × 10⁻²⁰ | 8,5 × 10⁻²⁰ | 0,0567 | 31,00 | 4,1 × 10⁻¹⁷ | 0,2677 | 0,0087 |
| Hustota | 1 265 | 55,06 | 6,7 × 10⁻¹² | 1,0 × 10⁻¹¹ | 0,0413 | 16,37 | 1,8 × 10⁻⁹ | 0,2126 | 3,5 × 10⁻⁷ |
| Chloridy | 1 572 | 65,87 | 3,3 × 10⁻¹⁴ | 6,0 × 10⁻¹⁴ | 0,0401 | 11,92 | 2,6 × 10⁻⁷ | 0,1257 | 0,070 |
| Netekavé kyseliny | 1 543 | 31,41 | 7,0 × 10⁻⁷ | 9,6 × 10⁻⁷ | 0,0185 | 8,81 | 1,5 × 10⁻⁵ | 0,1003 | 1,0 × 10⁻⁵ |
| Voľný SO₂ | 1 599 | 30,40 | 1,1 × 10⁻⁶ | 1,4 × 10⁻⁶ | 0,0172 | 8,46 | 2,2 × 10⁻⁵ | 0,0881 | 0,053 |
| pH | 1 400 | 23,88 | 2,6 × 10⁻⁵ | 2,9 × 10⁻⁵ | 0,0150 | 7,53 | 7,9 × 10⁻⁵ | 0,0891 | 0,943 |
| Zvyškový cukor | 1 572 | 6,18 | 0,1030 | 0,1030 | 0,0020 | 1,61 | 0,1873 | 0,0193 | 0,189 |

Desať z 11 znakov je signifikantných po BH korekcii a tri presahujú prah veľkého efektu ε² ≥ 0,14 (quality_groups.json → n_significant_q05 = 10, n_large_effect = 3). Graf `g05_effect_sizes.png`. Neparametrický Kruskal–Wallis je primárny test práve preto, že Leveneho test zamietá rovnakosť rozptylov pre alkohol (p = 3,0 × 10⁻²⁴), celkový SO₂ (4,8 × 10⁻²¹), hustotu (3,5 × 10⁻⁷), netekavé kyseliny (1,0 × 10⁻⁵) a kyselinu citrónovú (0,0087) – z toho dôvodu je aj triedená ANOVA počítaná ako **Welchova** (robustná voči nerovnakým rozptylom), nie klasická. Vzorec sa potvrdzuje aj v imputačnej citlivosti: ε² počítané na jednotlivých MICE imputáciách sa líše málo (stĺpce epsilon2_MICE_min/max, napr. alkohol 0,2319–0,2507, zvyškový cukor 0,0006–0,0025).

**Dunnov post-hoc s BH korekciou** (results/tables/quality_group_dunn_posthoc.csv): testovaných bolo 66 dvojíc (11 znakov × 6 dvojíc skupín), signifikantných po BH korekcii je **49** (quality_groups.json → dunn_pairs_tested, dunn_pairs_significant). Nesignifikantné dvojice potvrdzujú nulový nález cukru: všetkých 6 dvojíc skupín pre zvyškový cukor je nesignifikantných (q_BH 0,0973–0,8285), ďalej napr. Celkový SO₂ Nízka vs Vysoká (q_BH = 0,9663) a Hustota Nízka vs Stredne vysoká (0,6768) (quality_groups.json → dunn_nonsig_pairs). Skupina Nízka (3–4) má zjavne najmenšiu silu dôkazu – je daná už iba 63 vzorkami.

Kontrola vzájomnej závislosti znakov: najsilšie dvojice Spearmanov korelačných koeficientov sú voľný SO₂ × celkový SO₂ (ρ = 0,789), netekavé kyseliny × pH (ρ = −0,714) a netekavé kyseliny × kyselina citrónová (ρ = 0,666) (quality_groups.json → top_feature_pairs; graf `g07_correlation_matrix.png`). PCA tej istej matice vysvetľuje prvým rozmerom 25,42 % a prvými dvoma 42,62 % rozptylu; v prvých dvoch rozmeroch sa štyri skupiny takmer prekrývajú (pca_var1, pca_var12; grafy `g09_pca_biplot_groups.png`, `g08_alcohol_vs_volatile.png`) – kvalita teda nie je hlavným rozmerom dát, čo je v súlade s výsledkom zhlukovania.

## 5 Vzťahy znakov ku kvalite v troch vrstvách dôkazu (s04_marketing)

Štatistická podstata je opísaná detailnejšie v `reports/MARKETING_ANALYSIS.md`; tu uvádzame testy a ich parametre.

### 5.1 Asociácia (Spearman + bootstrap IS + BH)
Pre každý znak na jeho pozorovaných hodnotách (n podľa množstva chýb, napr. alkohol 1 572, hustota 1 265, pH 1 400): alkohol ρ = +0,4796 [0,4385; 0,5193], p = 3,4 × 10⁻⁹¹, q_BH = 3,7 × 10⁻⁹⁰; prchavé kyseliny −0,3785 [−0,4238; −0,3336]; sírany +0,3750 [0,3325; 0,4192]; kyselina citrónová +0,2135; celkový SO₂ −0,1958; chloridy −0,1906; hustota −0,1821; netekavé kyseliny +0,1179; voľný SO₂ −0,0569 (q_BH = 0,0280); pH −0,0453 (p = 0,0899, q_BH = 0,0989) a **zvyškový cukor +0,0317 [−0,019; 0,0809], p = 0,210** (results/statistical_tests/marketing.json → asociacia; results/tables/marketing_associations.csv).

### 5.2 Adjustovaná asociácia (ordinálny logit, MICE pooling)
`OrderedModel` (logit, bfgs) na 11 štandardizovaných znakoch na každej zo 10 imputácií; pooling podľa Rubinových pravidiel: T = B + (1 + 1/m)·W, SE = √diag(T), stupeň voľnosti (m − 1)·(1 + B/((1 + 1/m)W))² (Barnard–Rubin tvar), t-test a BH korecia (src/s04_marketing.py → ordinal_mice). Výsledky na 1 SD (results/tables/marketing_ordinal_model.csv): alkohol β = 0,8886 (SE 0,0951), OR 2,43 [2,02; 2,93], p = 2,1 × 10⁻¹⁴; prchavé kyseliny β = −0,5915, OR 0,553 [0,478; 0,641], p = 1,4 × 10⁻¹⁴; sírany OR 1,437 [1,239; 1,666], p = 6,9 × 10⁻⁶; celkový SO₂ OR 0,738 [0,589; 0,926], p = 0,0144; chloridy OR 0,808 [0,674; 0,968], p = 0,029; žiaden zo zvyšných 6 znakov nie je signifikantný (najbližšie pH p = 0,155, netekavé kyseliny p = 0,251, voľný SO₂ p = 0,229, kyselina citrónová p = 0,494, hustota p = 0,931, zvyškový cukor OR 1,007, p = 0,944). Spread koeficientov medzi imputáciami (beta_r10_spread) je najväčší pri celkovom SO₂ 0,294 a hustote 0,231 – práve tam je adjustovaný odhad najmenej istý.

Citlivosť na imputačný model (chémia vs chémia + cieľ) ukázala maximálnu relatívnu zmenu OR 44,8 % pri alkohole (2,432 → 1,342) a 29,3 % pri chloridoch; ostatné znaky menej ako 26 % (marketing.json → ordinalita_citlivost_max_abs_zmena_pct; results/tables/marketing_ordinal_sensitivity.csv). Toto je dôvod, prečo primárna imputácia neobsahuje cieľ: s cieľom v imputačnom modeli sa vzťah posilňuje umelo.

**Kontrola proporcionality odds** (src/s04_marketing.py → po_check): dve samostatné logitové regrese na kumulatívnych rezoch „kvalita ≥ 5“ a „kvalita ≥ 7“ ( obe n = 1 599) a test nezhody medzi smernicami (results/tables/marketing_proportional_odds_check.csv, marketing_proportional_odds_disagreement.csv). Pre kľúčové znaky je predpoklad udržateľný: alkohol p_nezhody = 0,127, sírany 0,432, chloridy 0,246. Nezhodu na hladine 0,05 vykazujú netekavé kyseliny (p = 0,0055), zvyškový cukor (0,0053), celkový SO₂ (0,0130), pH (0,0166) a prchavé kyseliny (0,0420) – pre tieto znaky je jediný spoločný koeficient ordinálneho modelu zjednodušením a treba ho čítať ako priemer dvoch rezov (graf `m03_proportional_odds_check.png`).

### 5.3 Predikčná dôležitosť a modely
Permutačná dôležitosť sa počíta výhradne na testovacích foldoch `GroupKFold(5)` združených cez `dup_group_id`, 25 opakovaní (src/s04_marketing.py → fold_permutation): alkohol 0,2825 (SD 0,0344; Gradient Boosting 0,2397), sírany 0,1495 (0,1369), prchavé kyseliny 0,1064 (0,1081), celkový SO₂ 0,0386 (0,0730), zvyšný pod 0,02 (results/tables/marketing_permutation_importance.csv). SHAP (TreeExplainer na GradientBoostingRegressor, 250 stromov, pozadie 300 vzoriek, základ 5,6815): alkohol 0,2373 (smer ρ = +0,939), sírany 0,1683 (+0,903), prchavé kyseliny 0,1161 (−0,933), celkový SO₂ 0,0817 (−0,695) (results/tables/marketing_shap.csv; marketing.json → shap, shap_meta; grafy `m04_shap_importance.png`, `m01_method_comparison.png`).

Modely (results/statistical_tests/marketing.json → predikcne_modely): Random Forest (400 stromov, min_samples_leaf 3) R² po folds 0,4046 (SD 0,0921), poolované R² 0,4076, MAE 0,4694; Gradient Boosting (300 stromov, max_depth 3) R² 0,3695 (SD 0,0999), poolované 0,3730, MAE 0,4897. Referencia je počítaná cez `DummyRegressor(strategy="mean")` v tom istom `GroupKFold`: R² = −0,0012 a MAE = 0,6836, zníženie MAE o 31,3 % (RF) a 28,4 % (GB). Rebríčky štyroch pohľadov (asociácia, ordinálna regresia, permutácia, SHAP) sú štatisticky zhodné: Kendallovo W = 0,853, p = 5,7 × 10⁻⁶ (marketing.json → kendall_w, kendall_w_p).

## 6 Zhlukovanie bez znalosti kvality (s05_clustering)

### 6.1 Prečo môžeme tvrdiť, že kvalita do zhlukovania nevstúpila
Izolácia nie je len tvrdenie, je vynútená: (i) `FORBIDDEN = {"quality", "skupina_kvality", "kvalita", "kvalita_skupina", "cukor_typ"}` a funkcia `assert_no_quality()` sa volá pred výberom znakov, pred škálovaním/redukciou dimenzií, pred fitovaním aj pri výbere k (src/s05_clustering.py → FORBIDDEN, volania na riadkoch 99, 108, 651); (ii) vstupná matica je `data/processed/wine_main.csv`, teda imputácia počítaná **izolovane z chémie** (rozhodnutie P4 v s02), takže ani imputované hodnoty nenesú informáciu o cieľi; (iii) všetky indexy pre voľbu k sa počítajú z matice bez cieľa; (iv) deklarácia je zaznamenaná vo výsledkoch (clustering.json → deklaracia). Kvalita sa pozerá až po fixnutí labelov, výhradne na interpretáciu (clustering.json → kvalita_po_zhlukovani; `quality_after()`). Statická kontrola zdrojáku má robiť fáza s07 – tá zatiaľ neexistuje (viac `reports/LIMITATIONS.md`).

Príprava: 11 chemických znakov, n = 1 599, `log1p` pre 6 znakov, `StandardScaler`, euklidovská metrika; duplicity ponechané (zhlukovanie nie je predikcia, takže k úniku cieľa nedochádza) (src/s05_clustering.py → Z1–Z6; clustering.json → znaky, transformacia, vzdialenost).

### 6.2 Voľba počtu zhlukov a korekcia cez gap štatistiku
Metódy: KMeans, Wardova hierarchická aglomerácia, GMM (tied), DBSCAN. DBSCAN: eps = 92. percentil k-vzdialeností = 3,1661, min_samples = 15 → 2 zhluky a 41 bodov hluku, silueta mimo hluku 0,4824 (clustering.json → dbscan). Indexy pre k = 2…8: silueta, Davies–Bouldin, Calinski–Harabasz, elbow a gap štatistika (B = 20 referenčných datasetov). Pre k = 2: KMeans silueta 0,1940, DB 1,9874, CH 335,9; Ward 0,1316; GMM (tied) 0,1903 (results/tables/cluster_indices.csv).

Hlasy indexov **nie sú jednoznačné**: silhouette 2, Davies–Bouldin 8, Calinski–Harabasz 2, elbow 5, gap 1-SE 1; modus hlasov je 2, ale držia ho iba 2 z 5 indexov (clustering.json → volba_k, k_zaver; graf `c01_cluster_indices.png`).

Kľúčová korekcia, ktorú sme oproti predchádzajúcej analýze doplnili: **pravidlo 1 SE pri gap štatistike ukazuje na k = 1.** Prechod od 1. k 2. zhluku pridá ku gapu len 0,0028 pri smerodajnej odchýlke referenčného log W 0,0079 – to je hladina šumu; prírastky od k = 3 ďalej SE už presahujú (6 z 7 krokov) (clustering.json → gap.k_podla_1se = 1, gap.prirastok[0] = 0,0028, gap.sk[0] = 0,0079, gap.prirastok_nad_se). Zároveň platí, že gap nie je v týchto dátach rozhodujúci: referenčné rovnomerné dáta sú v 11-rozmernej krabici, ktorú nafukujú odľahlé hodnoty (clustering.json → gap_pozn). Najsilnejší pozitívny dôkaz pre akekolvek delenie je silueta 0,194, čo je slabá štruktúra, a plochý Wardov dendrogram nasvedčuje skôr kontinuu (graf `c03_dendrogram_ward.png`). Zhlukovanie sme preto nechali na konzervatívnej voľbe k = 2 (KMeans) a meníme ju v citlivosti na k = 3 a k = 4 (clustering.json → k_vybrane, metoda_vybrana; results/tables/cluster_k_sensitivity.csv; graf `c09_cluster_k_sensitivity.png`).

### 6.3 Stabilita riešenia
Bootstrap 100×: ARI priemer 0,9304 (SD 0,0462, minimum 0,8209, 2,5. percentil 0,8553); ARI medzi 10 MICE imputáciami: priemer 0,8122 (min 0,7305, max 0,8622); deduplikovaná matica ARI = 1,0 (n_dedup = 1 489); winsorizácia 1 %/99 % ARI = 0,9875. Zhoda s inými metódami je však mierna: Ward ARI 0,3017, GMM (tied) 0,6486 a GMM (full) 0,0506 (clustering.json → stabilita_bootstrap, stabilita_imputacie, citlivosti; graf `c08_cluster_stability.png`). Čítanie: rozdelenie je odolné voči výberu vzoriek, imputácii aj odľahlým hodnotám, ale **nie je odolné voči voľbe modelu** – „dva zhluky“ teda opisujú hlavnú os dátovej hustoty, nie objektívne entity.

### 6.4 Chemický profil zhlukov a kvalita až potom
Veľkosti: zhluk 1 = 951 (59,5 %), zhluk 2 = 648 (40,5 %) (clustering.json → velkosti_zhlukov). Mediány a Z-skóre (results/tables/cluster_medians.csv, cluster_zscores.csv): zhluk 1 má pH 3,38 (Z = +0,437), prchavé kyseliny 0,60 g/L (+0,426), voľný SO₂ 15 mg/L (+0,128) a naopak kyselinu citrónovú 0,12 g/L (−0,631), netekavé kyseliny 7,3 g/L (−0,517), sírany 0,58 g/L (−0,345), alkohol 10,0 % obj. (−0,136); zhluk 2 je presne obrátene (pH 3,21, prchavé kyseliny 0,39, kyselina citrónová 0,45, netekavé kyseliny 9,55, sírany 0,71, alkohol 10,5). Kruskal–Wallis medzi zhlukmi (results/tables/cluster_chemistry_tests.csv): kyselina citrónová H = 937,40, ε² = 0,5864, p = 7,3 × 10⁻²⁰⁶; netekavé kyseliny H = 706,03, ε² = 0,4415; prchavé kyseliny H = 498,48, ε² = 0,3115; pH H = 482,54, ε² = 0,3015; sírany ε² = 0,1860; naproti tomu chloridy ε² = 0,0123 a zvyškový cukor ε² = 0,0206 (grafy `c05_cluster_heatmap.png`, `c06_cluster_radar.png`, `c04_cluster_pca.png` – PCA 25,93 % / 43,98 %).

Kvalita po zhlukovaní: χ²(3) = 130,44, p = 4,4 × 10⁻²⁸, Cramér's V = 0,2856; Kruskal–Wallis H = 111,04, p = 5,8 × 10⁻²⁶; Mann–Whitney U = 219 683, p = 5,8 × 10⁻²⁶ (Bonferroni rovnaké), pravdepodobnosť prevahy −0,287 (záporné znamienko = zhluk 1 má nižšie skóre). Podiely skupín: zhluk 1 = Nízka 5,2 % / Stredne nízka 50,2 % / Stredne vysoká 38,3 % / Vysoká 6,4 % (medián 5,0, priemer 5,457); zhluk 2 = 2,2 / 31,5 / 42,3 / **24,1** % (medián 6,0, priemer 5,898) (clustering.json → kvalita_po_zhlukovani; results/tables/cluster_quality.csv, cluster_quality_crosstab.csv, cluster_quality_pairwise.csv; graf `c07_cluster_quality_after.png`).

Citlivosť na k (results/tables/cluster_k_sensitivity.csv): k = 2 silueta 0,194 / bootstrap ARI 0,9267 (min 0,8525) / V = 0,2856 / rozpätie podielu VYSOKÁ 17,7 p. b.; k = 3 silueta 0,148 / ARI 0,8732 (min 0,6253) / V = 0,2381 / rozpätie 22,0 p. b.; k = 4 silueta 0,1618 / ARI 0,8382 (min 0,4548) / V = 0,1913 / rozpätie 22,9 p. b. S rastúcim k teda stabilita aj väzba na kvalitu klesajú, hoci rozpätie podielu vysokej kvality mierne rastie – závery o „dvoch štýloch“ preto prezentujeme spolu s týmito dvoma alternatívami (interpretácie v `reports/WINE_STYLE_INTERPRETATION.md`).

## 7 Vínny štýl (s06) – štatistická časť
Podrobný výklad je v `reports/WINE_STYLE_INTERPRETATION.md`; sem patrí: kontrola 5 požadovaných veličín kritérií prílohy VII časti D nariadenia (EÚ) 2019/33 (results/tables/wine_style_criteria_check.csv), faktický rozsah zvyškového cukru 0,90–15,50 g/L, kvantily 2,2 (p50), 3,7 (p90), 5,5 (p95), 9,19 (p99), 15,5 (p100) a 100 % vzoriek pod prahom 45 g/L (results/statistical_tests/wine_style.json → cukor_rozsah, cukor_kvartily, pod_prahom_45g_l_pct). Právna klasifikácia každého vína: 1 496 suchých (93,56 %) a 103 polosuchých (6,44 %); pri prevodnom faktore kyselín 1,0 (namiesto 1,249) je to 1 501 / 98, teda 5 vín mení kategóriu (wine_style.json → eu_rozdelenie, citlivost_prevod_kyselin; results/tables/wine_style_eu_sensitivity.csv; results/tables/wine_style_per_wine.csv). Medzi zhlukmi sa cukor líši štatisticky, ale nie vecne: Kruskal–Wallis H = 33,909, p = 5,8 × 10⁻⁹, ε² = 0,0206, mediány 2,1 vs 2,3 g/L (wine_style.json → cukr_kruskal_zhluky; clustering.json → chemia_testy). So vzorkovou kvalitou nekoreluje: ρ = 0,0382, p = 0,127 (wine_style.json → cukr_spearman_kvalita). Grafy `w01_eu_sugar_acidity_map.png`, `w02_style_cards.png`.

## 8 Súhrnná tabuľka testov

| # | Test | Hypotéza (H0) | Štatistika | p | Veľkosť efektu | Interpretácia | Zdrojový artefakt |
|---|---|---|---|---|---|---|---|
| 1 | Mann–Whitney, 13 znakov + kvalita: riadok s chýbajúcou hodnotou vs. bez | rozdelenia sú zhodné | napr. U(chloridy) = 286 536,5 | chloridy 0,0416; ostatných 12 ≥ 0,203 | – | 1 z 13 na α = 0,05, nič po BH → konzistentné s MCAR | results/tables/audit_mcar_tests.csv |
| 2 | Chí-kvadrát: chýbanie × kvartil kvality (df = 2) | nezávislosť | napr. χ²(density) = 3,459 | density 0,177; rozsah 0,177–1,0 | – | žiadne zamietnutie po BH | results/tables/audit_mcar_tests.csv |
| 3 | Logické kontroly pravidiel (8 pravidiel) | dáta sú fyzikálne koherentné | počet porušení | – | – | 0 porušení | results/tables/audit_logic_checks.csv |
| 4 | Mahalanobis (99,9 % kvantil) na kompletných riadkoch | vzorka bez multivariačných odľahlých hodnôt | D² max = 82,79; krit. = 31,26 | – | 44 z 1 067 mimo | extrémy ponechané, riešené citlivosťou | results/statistical_tests/audit.json |
| 5 | Kontrola duplicít (presná zhoda chemických profilov) | žiadne duplicity | 237 riadkov / 115 skupín | – | 122 navyše (14,82 %) | GroupKFold cez dup_group_id | results/tables/audit_duplicates.csv; audit.json |
| 6 | Kvalita imputácie: BayesianRidge + 5-KV pre každý znak | znak nie je predpovedateľný z ostatných | R²(KV5) = 0,092…0,875 | – | – | najhoršie zvyškový cukor (0,092) | results/tables/preprocess_imputation_r2.csv |
| 7 | Permutačný test hranice susedných stupňov (2 000 permutácií) | hranica nie je chemicky merateľná | d = 1,319 / 1,354 / 1,132 / 1,329 / 0,770 | 0,308 / 0,0005 / 0,0005 / 0,0005 / 0,463 | d (štandardizované) | podporené 4\|5, 5\|6, 6\|7 | results/tables/quality_adjacent_boundaries.csv |
| 8 | Mann–Whitney + Cliffso delta na hranici 5 vs 6 (11 znakov, BH) | skupiny 5 a 6 sa nelíšia | napr. alkohol δ = +0,4397 | alkohol 7,0 × 10⁻⁴³; 7 znakov q < 0,05 | δ 0,032–0,440 | hranica 5\|6 je reálna | results/statistical_tests/quality_groups.json → split_5_vs_6 |
| 9 | Porovnanie 6 členení (silhouette, CH, η², η²/hranica, súlad s hranicami) | žiadne členenie nie je lepšie | G4: η² = 0,0550, η²/hranica = 0,01832, silueta = 0,0004 | – | η² | jediné s čistým súladom → G4 | results/tables/quality_partition_comparison.csv |
| 10 | MANOVA (Wilks, Pillai, Hotelling–Lawley, Roy), 4 skupiny × 11 znakov | ťažiskové vektory skupín sú zhodné | Wilks λ = 0,6373, F(33; 4 670,4) = 23,38 | 2,1 × 10⁻¹²⁹; permutačné p = 0,000999 (1 000) | – | multivariačný rozdiel preukázaný | results/statistical_tests/quality_groups.json → manova |
| 11 | Kruskal–Wallis + ε² (11 znakov, BH) | rozdelenia znaku sú v 4 skupinách zhodné | H = 6,18…408,12 | 10 znakov q < 0,05; zvyškový cukor p = 0,103 | ε² 0,002–0,2584 | 3 znaky veľký efekt | results/tables/quality_group_tests.csv |
| 12 | Welchova ANOVA (11 znakov) | skupinové priemery sú zhodné (robustné na nerovnaké rozptyly) | F = 1,61…192,43 | alkohol 4,3 × 10⁻⁶⁴; cukor 0,187 | η² 0,019–0,702 | zhodné závery s KW | results/tables/quality_group_tests.csv |
| 13 | Levene (11 znakov) | rozptyly sú homogénne | – | alkohol 3,0 × 10⁻²⁴; sírany 0,970 | – | 5 znakov s heteroskedasticitou → Welch | results/tables/quality_group_tests.csv |
| 14 | Dunnov post-hoc + BH (66 dvojíc) | dvojice skupín sa nelíšia | 49 z 66 q < 0,05 | napr. alkohol Nízka–Stredne nízka q = 0,0035 | – | 17 dvojíc bez rozdielu, všetkých 6 pre cukor | results/tables/quality_group_dunn_posthoc.csv |
| 15 | Bootstrap IS mediánov (2 000 resamplingov) | – | medián [95 % IS] | – | – | napr. alkohol Vysoká 11,6 [11,3; 11,7] | results/tables/quality_group_descriptives.csv |
| 16 | Spearman + bootstrap IS (2 000) + BH, 11 znakov | nezávislosť na kvalite | ρ = 0,0317…0,4796 | alkohol 3,4 × 10⁻⁹¹; pH 0,090; cukor 0,210 | ρ | 9 znakov q < 0,05 | results/statistical_tests/marketing.json → asociacia |
| 17 | Ordinálny logit + MICE pooling (Rubin, Barnard–Rubin df), 11 znakov | β = 0 pri ostatných znakoch | t = −7,91…9,35 | alkohol 2,1 × 10⁻¹⁴; cukor 0,944 | OR na 1 SD 0,553–2,432 | alkohol najstrongnejší adjustovaný signál | results/tables/marketing_ordinal_model.csv |
| 18 | Kontrola proporcionality odds (2 kumulatívne rezy + test nezhody) | β je spoločné pre všetky rezy | z_nezhody (napr. alkohol −1,52) | alkohol 0,127; fixedAcidity 0,0055; cukor 0,0053 | – | pre 5 z 11 znakov je spoločná smernica zjednodušením | results/tables/marketing_proportional_odds_disagreement.csv |
| 19 | Permutačná dôležitosť na GroupKFold(5) × 25 opakovaní | znak nezvyšuje chybu modelu | RF: alkohol 0,2825 (SD 0,0344) | – | – | poradí zodpovedá asociácii | results/tables/marketing_permutation_importance.csv |
| 20 | SHAP (TreeExplainer) | znak neprispieva k predikcii | mean \|SHAP\| alkohol 0,2373 | – | – | model operuje tromi znakmi | results/tables/marketing_shap.csv |
| 21 | Referenčný konštantný model (DummyRegressor, GroupKFold) | model nie je lepší ako priemer | R² RF = 0,4076 vs −0,0012; MAE 0,4694 vs 0,6836 | – | −31,3 % MAE | model má predikčný nadbytok | results/statistical_tests/marketing.json → predikcne_modely |
| 22 | Kendallovo W (zhoda 4 rebríčkov dôležitosti) | poradie metód je nezávislé | W = 0,853 | 5,7 × 10⁻⁶ | W silná zhoda | rebríček je metód-nezávislý | results/statistical_tests/marketing.json → kendall_w |
| 23 | Indexy zhlukovania (silhouette, DB, CH, elbow, gap 1-SE), k = 2…8, 3–4 metódy | – | silueta(KMeans, k = 2) = 0,1940 | – | slabá štruktúra | hlasy nesúhlasia (2, 8, 2, 5, 1) → k = 2 konzervatívne | results/tables/cluster_indices.csv; clustering.json → volba_k |
| 24 | Gap štatistika s pravidlom 1 SE (B = 20) | – | prírastok 1→2 = 0,0028; SE = 0,0079 | – | – | 1-SE volí k = 1 → štruktúra je slabá | results/statistical_tests/clustering.json → gap |
| 25 | Bootstrap stabilita zhlukov (100×), ARI medzi imputáciami, dedup, winsor, alternatívne metódy | rozdelenie je nestabilné | ARI: 0,9304; 0,8122; 1,0; 0,9875; Ward 0,3017; GMM tied 0,6486; GMM full 0,0506 | – | ARI | odolné voči vzorke, nie voči modelu | results/statistical_tests/clustering.json → stabilita_*, citlivosti |
| 26 | Kruskal–Wallis chemie medzi zhlukmi (11 znakov) | zhluky sa nelíšia | H = 20,56…937,40 | všetky p < 10⁻⁵ | ε² 0,0123–0,5864 | chemická identita zhlukov je jasná | results/tables/cluster_chemistry_tests.csv |
| 27 | Chí-kvadrát kvalita × zhluk (až po zhlukovaní) | distribúcia kvality je v zhlukoch zhodná | χ²(3) = 130,44; Cramér's V | 4,4 × 10⁻²⁸ | V = 0,2856 | Vysoká 6,4 % → 24,1 % | results/statistical_tests/clustering.json → kvalita_po_zhlukovani |
| 28 | Mann–Whitney kvalita medzi zhlukmi | zhluky majú rovnaké skóre | U = 219 683 | 5,8 × 10⁻²⁶ (Bonferroni) | pravdepodobnosť prevahy −0,287 | zhluk 2 má vyššie hodnotenie | results/tables/cluster_quality_pairwise.csv |
| 29 | Kruskal–Wallis cukru medzi zhlukmi (k = 2) | zhluky majú rovnaký cukor | H = 33,909 | 5,8 × 10⁻⁹ | ε² = 0,0206 | štatisticky áno, vecne zanedbateľné (2,1 vs 2,3 g/L) | results/statistical_tests/wine_style.json → cukr_kruskal_zhluky |
| 30 | Spearman cukor × kvalita | cukor nesúvisí s kvalitou | ρ = 0,0382 | 0,127 | ρ | nulový nález | results/statistical_tests/wine_style.json → cukr_spearman_kvalita |

## 9 Poznámky k vnútornej konzistencii (čestné)

1. **Deklarovaný počet testov mechanizmu chýbania.** `audit.json → mcar_tests_n = 23`, ale tabuľka `audit_mcar_tests.csv` obsahuje 24 riadkov (13 Mann–Whitney + 11 chí-kvadrát, z toho 2 majú df = 0 a nie sú testom). Číslo 23 citujeme zo JSON, počty v tabuľke sú iné; rozdiel nijako nemení záver, lebo ani jeden test nie je po BH korekcii signifikantný.
2. **Opis v predchádzajúcej dokumentácii nie je záväzný:** `data/original/DATA_SOURCE.md` kap. 4 uvádza „38 testov“ z predošlého projektu (rovnako `../project_analysis/metrics.json → summary.mcar_testy`), aktuálny audit ich má 23.
3. **Popisky grafu k zhlukom:** `results/tables/figure_manifest.csv` má pre `c01_cluster_indices.png` v starších riadkoch tvrdenie „indexy sa zhodnú na troch až štyroch zhlukoch“, v novších „indexy sa na počte zhlukov nezhodujú (hlasy 1 – 8)“. Platí druhá verzia (clustering.json → volba_k); manifest obsahuje obe generácie riadkov.
4. **Počet deduplikovaných riadkov nie je jedno číslo:** audit dáva 1 477 (audit.json → rows_deduplicated, dedup na pozorovaných hodnotách), citlivosť zhlukovania pracuje s 1 489 (clustering.json → citlivosti.n_dedup, dedup na imputovanej matici). Obe čísla sú v správe citované so svojím zdrojom.
5. **Rozhodnutie P3b zmenilo čísla multivariačných analýz.** Aktuálna multivariačná η² členenia G4 je 0,0550 (results/tables/quality_partition_comparison.csv). Hodnota 0,0304, ktorá platila pred zavedením orezu, sa v žiadnom artefakte na disku nenachádza – v `reports/LIMITATIONS.md` ju preto uvádzame ako nedokladovanú hodnotu z vývoja projektu, nie ako výsledok.
6. **Marketingové grafy m05 a m06 boli v predchádzajúcej verzii nekorektné.** m06 (marginálna krivka alkoholu) ukladala `marginal_alcohol_pp = 0,0`, lebo referenčný bod vstúpil do modelov učiacich sa na standardizovanej matici v surových jednotkách; m05 (mapa portfólia) bol prázdny kvôli preindexovaniu reťazcových popiskov oproti kategoriám `Interval`. Obe chyby sú opravené v `src/s04_marketing.py` (kontrolný `assert` pri `marginal_kontrola`) a všetky čísla v tejto správe a v `reports/MARKETING_ANALYSIS.md` pochádzajú z opraveného behu (2026-12-08, log `out_s04_rerun.log`, ukončený riadkom „S04 hotový“). Rozsah, jednotky a kontrolu popisuje `reports/MARKETING_ANALYSIS.md`, kap. 5; rozbor chýb je v `reports/LIMITATIONS.md`, L18. Tabuľkové výstupy poradí a odhadov sa opravou nezmenili – mení sa len interpretácia marginálnej krivky (ide o modelovú pravdepodobnosť v percentách).
