# Audit východiskového stavu projektu (Fáza 1)

Dátum auditu: 8. 12. 2026
Auditor: Claude (senior dátaový analytik / štatistický analytik), zadanie –
dotiahnuť projekt do stavu obhájiteľnej, reprodukovateľnej analýzy.

Cituje sa: `../project_analysis/` (pôvodná analýza),
`../project_analysis_backup_20261108/`, `../project_analysis.zip`.
**Žiadny z týchto súborov nebol upravený ani zmazaný.** Nová analýza je
celá v `VMM/` a pracuje s kópiou vstupných dát (`data/original/`,
byte-identická, SHA-256 `c99cf4d2…6f48ce8b`).

---

## 1. Čo v projekte bolo

| zložka | obsah | stav |
|---|---|---|
| `red_wine_quality_Final.csv` | 1 599 × 12, červené vína | ponechané bez zmeny |
| `project_analysis/eda.ipynb` | 55 buniek (54 700 znakov kódu), audity + EDA + modely | ponechané, prevzaté myšlienkovo |
| `dataset_analysis.md`, `documentation_analysis.md`, `executive_summary.md`, `risks_and_questions.md`, `project_roadmap.md` | opisné a hodnotiace texty | ponechané |
| `metrics.json` | konsolidované čísla | ponechané, obsahuje chyby (kap. 3) |
| `figures/` | obrázky EDA | ponechané |
| `VMM_Projekty2026.pdf` | zadanie projektu | ponechané |
| repozitár, `requirements.txt`, `.gitignore`, `README` | **chýbali** | vytvorené v tomto projekte |
| `data/processed`, `src/`, `results/{figures,tables,statistical_tests}`, `reports/`, `presentations/` | **chýbali** | vytvorené |

## 2. Čo bolo na pôvodnej analýze správne (a prevzali sme to)

1. **Technický audit dát** – Sentinel `pH = −1` (199 buniek) bol odhalený a
   vyčistený (priemer pH 2,777 → 3,313, SD 1,432 → 0,155); chýbajúce bunky
   552 + 199 = 751 (4,27 %); logické kontroly pravidiel (0 porušení);
   detekcia duplicít (`dup_group_id`).
2. **Duplicity nie boli zmazané** – pôvodná analýza ich zaznamenala
   (237 riadkov, 122 navyše) a pri modelovaní použila `GroupKFold` cez
   `dup_group_id`. To je metodicky správne a ponechali sme to.
3. **MCAR testy** (38 testov, 1 signifikantný – v súlade s MCAR).
4. **Neparametrická cesta pre skupiny** – Kruskal–Wallis + ε², Welch ANOVA,
   Levene, Dunn s BH korekciou; bootstrap IS pre Spearmana.
5. **Kvalita nebola vstupom zhlukovania** – ARI voči kvalite sa počítalo
   až po zhlukovaní, teda ako interpretácia. Toto sme prijali a sprísnili
   programovým kontrolami (kap. 4.5).
6. **Explicitné priznanie kauzálneho limitu** – `executive_summary.md`
   riadky 92 a 135 výslovne uvádzajú, že bez odrody, ročníka a technológie
   nemožno kauzálne modelovať. Nový projekt na túto líniu nadväzuje.

## 3. Kde boli problémy, ktoré sme opravili

| # | nález v pôvodnom stave | dôsledok | oprava v `VMM/` |
|---|---|---|---|
| 1 | `metrics.json.summary.baseline_R2 = 0,4056` a `baseline_macroF1 = 0,4486` sú v skutočnosti **skóre modelu** (RF), nie referenčné hodnoty; správne referencie (`R² = 0,0`, macro F1 = 0,3013) ležali o dve sekcie nižšie | referenčné hodnoty boli v zhrnutí, teda najčítanejšom mieste, nadhodnotené o 0,41 R² | všetky referencie počítame explicitne a v jedinom tvare (`s04`: konštantný model cez rovnaký `GroupKFold`) |
| 2 | chýbajúce hodnoty: iba mediánová imputácia v pipeline a inak complete-case (`n = 1 067`, resp. 957); `IterativeImputer` sa len importoval, nikto ho nevolal | 33 % riadkov bolo pri multivariačných analýzach zahodených, nejistota imputácie sa nikde nešírila | MICE, m = 10, `sample_posterior=True`, log1p škála, Rubin pooling pri regresii, ARI medzi imputáciami ako stabilita (`s02`) |
| 3 | transformácie sa neuplatnili, hoci 6 znakov má \|skew\| > 1 (vlastný výpočet v `metrics.json.skew_abs_gt1`) | KMO = 0,432, PCA a K-Means na zošikmených dátach, silhouette riadená odľahlými hodnotami | log1p pred imputáciou aj pred zhlukovaním (`s02`, `s05`), porovnanie s pôvodným postupom v citlivosti |
| 4 | počet zhlukov určený **jediným indexom** (max silhouette → k = 2, 0,207) | k = 2 je pre 4-skupinovú kvalitu nevypovedajúce; indexy navzájom nesúperi | 5 indexov (elbow, silhouette, Davies–Bouldin, Calinski–Harabasz, gap 1-SE) + 3 metódy + bootstrap ARI + ARI medzi imputáciami (`s05`) |
| 5 | skupiny kvality 3–4 / 5–6 / 7–8 boli **predpoklad**, nie výsledok; Dunn potom nemohol vidieť rozdiel 5 vs 6 | najostrejšia hranica v dátach bola skrytá v jednej skupine | 6 kandidátskych členení porovnaných podľa η² na hranicu, podporených hraníc (permutačný test susedných stupňov), čistoty súladu (`s03`) – 4-stupňové členenie je jediné s čistým súladom |
| 6 | MICE imputácia v našej ceste produkovala po `expm1` fyzikálne nemožné hodnoty (zvyškový cukor 2 548 277 g/L, alkohol 56 % obj.) – objavil až audit tohto projektu | akákoľvek multivariačná analýza na takej matici bola skreslená | rozhodnutie P3b: orez imputovaných ťahov na pozorovaný rozsah + tabuľka `preprocess_imputation_clip.csv` + assertion v `s02` |
| 7 | absentná reprodukcia (žiadny `run_all`, žiadne verzie knižníc, grafy vznikali v notebooke) | nedalo sa spustiť „od nuly“ | `src/run_all.py`, `requirements.txt` s pinom, `figure_manifest.csv`, semienko 42 centralizované v `wine_config.py` |
| 8 | chýbajúci výstup pre marketing (tabuľka nález → odporúčanie) a pre obhajobu (skript, interaktívna časť) | zadanie fázy 3, 6 nebolo splnené | fázy `s04`–`s06` + `presentations/formal` a `presentations/interactive` |

## 4. Čo je v novom projekte navyše (metód, nie objemu textu)

1. **Empirické zdôvodnenie prahov kvality** – permutačný test susedných
   stupňov (multivariate d′, 2 000 permutácií) + porovnanie 6 členení.
   Výsledok: podporené hranice 4|5, 5|6, 6|7; nepodporené 3|4 a 7|8.
2. **Rozlíšenie troch vrstiev dôkazu** – asociácia (Spearman, ε²),
   adjustovaná asociácia (ordinálny logit, OR na 1 SD, MICE pooled),
   predikčná dôležitosť (permutácia na udržaných foldoch + SHAP).
   Poradie metód sa porovnáva Kendallovým W.
3. **Kontrola predpokladu proporcionality odds** samostatnými logitmi
   pre kumulatívne rezy – ordinálny model nie je použitý naslepo.
4. **Zhlukovanie s programovo vynútenou izoláciou kvality** –
   `assert_no_quality()` pred výberom znakov, škálovaním, fitovaním
   aj výberom k; statická kontrola zdrojáku v `s07_validation.py`.
5. **Stabilita miesto jedného čísla** – bootstrap ARI (100×),
   ARI medzi 10 MICE imputáciami, dedup a winsorizácia,
   alternatívne metódy (Ward, GMM tied/full).
6. **Rebríček dôležitosti znakov konsenzom 5 pohľadov**
   (`marketing_feature_ranking.csv`) a tabuľka
   nález → odporúčanie → status dôkazu → „čo nie je podložené“.
7. **Víno ako štýl podľa práva EÚ** – kritériá prílohy VII časti D
   nariadenia (EÚ) 2019/33 sa overujú na dátach, vrátane citlivosti
   na prevod kyselín, a výsledok sa prezentuje so svojím obmedzením.
8. **Paleta overená výpočtom** (`src/palette_check.py`): OKLab,
   Machado 2009 simulácia protanopie/deuteranopie, WCAG kontrast –
   nie „vyzerá to dobre“.

## 5. Čo sme zámerne **neurobili**

* Nepoužili sme referenčný UCI súbor na doplnenie chýb (bolo by to
  účelové zlepšenie výsledkov, nie analýza).
* Nezmazali sme duplicity z primárnej vzorky – mení to N a nie je to
  potrebné pri `GroupKFold`; namiesto toho sú citlivosťou.
* Nepoužili sme kvalitu pri zhlukovaní, ani na výber znakov, ani pri
  škálovaní (žiadny „len malý“ únik).
* Nedopĺňame biele vína, cenu, predaj ani odrodu – namiesto toho sú
  explicitne v obmedzeniach.
* Neprepísali sme históriu ani súbory pôvodnej analýzy.

## 6. Kontrolný zoznam stavu

- [x] auditom overené všetky vstupné súbory, hash kópie zhodný so zadaním
- [x] adresárová štruktúra vytvorená, originály ponechané
- [x] `requirements.txt`, `.gitignore`, `data/original/DATA_SOURCE.md`
- [x] `src/run_all.py` – jeden príkaz pre celú analýzu
- [x] `s07_validation.py` – 15 kontrol: kompletnosť súborov, izolácia kvality
      (dátová + runtime + AST), proveniencia každého čísla v prezentáciách,
      zhoda tabuliek s JSON a s dátami; výstup `reports/VALIDATION.md`
- [x] `README.md`, `FINAL_REPORT.md`, `STATISTICAL_REPORT.md`,
      `MARKETING_ANALYSIS.md`, `WINE_STYLE_INTERPRETATION.md`, `LIMITATIONS.md`
- [x] prezentácie: formálna (24 snímok, PPTX + PDF + skript obhajoby) a
      interaktívna (21 snímok, HTML + PDF + inštrukcie aktivít)
- [x] súkromný repozitár na GitHube (súkromný, neverejný)
