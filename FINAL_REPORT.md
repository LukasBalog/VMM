# FINÁLNÁ SPRÁVA PROJEKTU – VMM: víno, kvalita, marketing

**Projekt:** analýza kvality červených vín (1 599 vzoriek, 11 chemických znakov)
**Autor zadania:** VMM / MPA (zadanie `VMM_Projekty2026.pdf`)
**Stav k 8. 12. 2026:** analýza dokončená, validovaná (`reports/VALIDATION.md`),
pripravená na obhajobu; repozitár súkromný.
**Kľúčové pravidlo celej práce:** žiadne číslo v tomto dokumente nie je
odhadnuté – každé buď pochádza zo súboru v `results/`, alebo je explicitne
označené ako nepodložené.

Rozsah prací: fázy 1 – 8 zadania (audit → dáta → skupiny kvality → marketing →
zhlukovanie → vínny štýl → dve prezentácie → validácia).

---

## 1. Čo vo projekte predtým bolo

Detailný rozbor východiskového stavu je samostatný dokument
`reports/PROJECT_AUDIT.md`; tu je jadro.

| oblasť | východiskový stav |
|---|---|
| dáta | `red_wine_quality_Final.csv`, 1 599 × 12, červené vína, nikde neuložené v repozitári |
| kód | `../project_analysis/eda.ipynb` (55 buniek), žiadne skripty, žiadne `run_all`, žiadne `requirements.txt` |
| texty | `dataset_analysis.md`, `documentation_analysis.md`, `executive_summary.md`, `risks_and_questions.md`, `project_roadmap.md` |
| výsledky | `metrics.json` (konsolidované čísla) a 19 obrázkov EDA |
| štruktúra | žiadne `data/`, `src/`, `results/`, `reports/`, `presentations/`; **žiadny Git repozitár** |

Čo bolo naopak správne a prevzali sme to: odhalenie a čistenie sentinelu
`pH = −1` (199 buniek), počítanie duplicít namiesto ich mazania,
neparametrická cesta ku skupinám kvality a explicitné priznanie, že kauzalita
z týchto dát nevyplynuteľná.

Dve chyby vo východiskovom stave mali priamy dopad na čísla:

1. `metrics.json → summary.baseline_R2 = 0,4056` bola v skutočnosti **skóre
   modelu** Random Forest, nie referencia. Správna referencia konštantného
   modelu v rovnakej krížovej validácii je **R² = −0,0012**
   (`marketing.json → predikcne_modely.Random Forest.referenca_konstanta_R2`);
   v zhrnutí teda bolo číslo nadhodnotené o 0,41 R².
2. `IterativeImputer` bol v starom kóde iba importnutý, nie volaný –
   multivariačné analýzy bežali na 1 067 (prípadne 957) riadkoch z 1 599,
   teda zahodili až tretinu vzorky, a neistota imputácie sa nikde nešírila.

---

## 2. Čo sa zlepšilo

**Inžinierska časť (bez nej sa nedá výsledky obhájiť):**

- adresárová štruktúra `data/{original,processed}`, `src/`, `results/{figures,
  tables,statistical_tests}`, `reports/`, `presentations/{formal,interactive}`,
  `notebooks/` (vrátane zdôvodnenia, prečo sú zápisníky mimo linky);
- `src/run_all.py` – celá analýza jedným príkazom, fázy s01 … s07 v pevnom
  poradí, semienko 42 centralizované v `src/wine_config.py`;
- `requirements.txt` s pinom verzií, `.gitignore` (render, logá, tajné kľúče),
  `data/original/DATA_SOURCE.md` s pôvodom a hashom dát;
- **originál dát nedotknutý** – kópia v `data/original/` je byte-identická,
  SHA-256 `c99cf4d2598094a4…6f48ce8b` (overuje `s07_validation.py`);
- `results/tables/figure_manifest.csv` – 33 záznamov, jeden na figúru (zápis je
  idempotentný, opakovaný beh nezvyšuje počet), každá figura má tvrdenie,
  výskumnú otázku a čísla, ktoré nesie; každá PNG má tlačovú PDF podobu.

**Metodická časť:**

- **rozhodnutie P3b** – imputované bunky sa orezávajú na pozorovaný rozsah.
  Bez neho MICE po `expm1` produkovalo fyzikálne nemožné hodnoty
  (cukor 2 548 277 g/L, alkohol 56 % obj.); orezaných bolo **1 587 buniek**
  (`preprocess.json → P3b_orezane_buniek_spolu`, detail
  `preprocess_imputation_clip.csv`);
- MICE s m = 10 imputáciami na log1p škále, imputácia **iba z chémie**
  (bez cieľa) + samostatná citlivosť s cieľom (max. zmena ρ 0,0282);
- prahy kvality sú výsledok testovania, nie predpoklad (6 kandidátskych
  členení, permutačné testy susedných stupňov);
- zhlukovanie s programovo vynútenou izoláciou kvality (pozri bod 6);
- konzistentná vizuálna identita overená výpočtom (`src/palette_check.py`:
  OKLab, simulácia protanopie/deuteranopie, WCAG kontrast), nie pocitom.

---

## 3. Aké nové analýzy pribudli

| # | analýza | kde |
|---|---|---|
| 1 | permutačný test susedných stupňov kvality (multivariate d′, 2 000 permutácií) + porovnanie 6 členení podľa η² na hranicu a čistoty súladu | `s03`, `quality_partition_comparison.csv`, graf g01 |
| 2 | MANOVA (Wilks/Pillai/Hotelling) s permutačným testom | `quality_groups.json → manova`, `quality_partition_manova.csv` |
| 3 | Dunnov post-hoc s BH korekciou (66 dvojíc, 49 signifikantných) + Cliffsovo δ s bootstrap IS | `quality_group_dunn_posthoc.csv`, graf g05 |
| 4 | ordinálny logit (cumulative logit) s Rubin poolingom cez 10 imputácií a Barnard–Rubin stupňami voľnosti; kontrola proporcionality odds dvoma kumulatívnymi logitmi | `marketing_ordinal_model.csv`, `marketing_proportional_odds_*.csv`, grafy m02, m03 |
| 5 | predikčná dôležitosť počítaná **na udržaných foldoch** (GroupKFold cez `dup_group_id`) + SHAP (TreeExplainer); konsenzus 4 pohľadov cez Kendallov W | `marketing_permutation_importance.csv`, `marketing_shap.csv`, `marketing_feature_ranking.csv`, graf m01 |
| 6 | modelová marginálna krivka P(kvalita 7–8) ako funkcia alkoholu pri fixných ostatných znakoch | graf m06, `marketing.json → marginal_*` |
| 7 | mapa portfólia (kvartily alkohol × prchavé kyseliny → podiel vysoko hodnotených) + 3 archetypy | graf m05, `marketing_archetypes.csv` |
| 8 | zhlukovanie 5 indexmi (elbow, silhouette, Davies–Bouldin, Calinski–Harabasz, gap 1-SE), 3 metódami a 5 citlivosťami; stabilita bootstrapom aj medzi imputáciami | `cluster_indices.csv`, `clustering.json`, grafy c01, c08 |
| 9 | citlivosť záverov na voľbu k (k = 2, 3, 4) vrátane interpretácie štýlu pre každé k | `cluster_k_sensitivity.csv`, `wine_style_interpretation_k3/_k4.csv` |
| 10 | aplikácia právnych kritérií EÚ na víne štýly priamo na dáta + citlivosť na prevod oktalových kyselín | `wine_style_criteria_check.csv`, `wine_style_eu_sensitivity.csv`, grafy w01, w02 |
| 11 | validácia celého projektu (15 kontrol) | `s07_validation.py`, `reports/VALIDATION.md` |

Zároveň pribudli dve prezentácie (bod 11) a päť reportov v `reports/`.

---

## 4. Hlavné zistenia

1. **Dáta sú analyzovateľné, ale nie úplné a nie náhodne neúplné.**
   751 postihnutých buniek (4,27 %) z 17 589 v 532 riadkoch (33,27 %),
   z toho 552 tokenových `NaN` a 199 sentinelov `pH = −1`. Z 23 testov
   mechanizmu chýbania je 1 signifikantný na 0,05 a žiadny po BH korekcii –
   vzory sú s MCAR konzistentné, čo MCAR **nedokazuje**. Logické kontroly
   pravidiel: 0 porušení.
2. **4-stupňové členenie kvality je jediné, ktoré dáta podporujú bez
   rozporu.** Podporené hranice (permutačný test, 2 000 permutácií,
   kritická hodnota 0,05): **4|5, 5|6, 6|7**; nepodporené **3|4**
   (p = 0,308) a **7|8** (p = 0,463). Veľkosti skupín po imputácii:
   63 / 681 / 638 / 217.
   Členenie G4 má multivariačné η² = 0,0550 a **najvyššie η² na jednu
   hranicu (0,0183)** spolu s nulou chybných hraníc (`čistý_súlad = True`);
   členenie s 6 hranicami má síce η² 0,0570, ale dve hranice sú nepodložené
   – presne tu je past, ktorej sa vyhýbame: **vyššie η² nie je lepší návrh**,
   ak pribudnú hranice, ktoré dáta nepodporujú.
   Skupiny sú si prierezovo podobené – silhouette podľa kvality je 0,0004,
   teda ide o **poradie na škále, nie ostro oddelené triedy**.
3. **Najostrejšia hranica je 5|6**, teda presne tá, ktorú pôvodné 3-stupňové
   členenie schovávalo: Cliffsovo δ pre alkohol 0,44 (p = 7,0·10⁻⁴³),
   prchavé kyseliny −0,28, sírany 0,30.
4. **Rozdiel medzi skupinami je multivariačný, nie jednorozmerný.**
   MANOVA: Wilks λ = 0,6373, F(33; 4 670,4) = 23,38, p = 2,1·10⁻¹²⁹;
   permutačný test potvrzuje. Univariačne je najsilnejší alkohol
   (ε² = 0,2584, mediány 10,0 → 11,6) a prchavé kyseliny (ε² = 0,1474,
   0,68 → 0,37).
5. **Cukor nie je osou kvality.** ρ = 0,03 (q = 0,21), ε² = 0,0025; v dátach
   nie je ani jedno víno s cukrom nad 20 g/L. To je najdôležitejšie
   marketingové zistenie, lebo najčastejší intuitívny predpoklad
   („sladšie = lepšie“) v týchto dátach neplatí.
6. **Kauzálny záver nie je možný.** Dáta sú prierezové, bez odrody, ročníka,
   technológie a bez ceny/predaja; kvalita je hodnotenie panelu, nie
   nákupné správanie. Všetky marketingové tvrdenia sú preto označené
   statusom dôkazu (pozri bod 8).

---

## 5. Najdôležitejšie znaky (konsenzus viacerých pohľadov)

Poradie je konsenzom štyroch nezávislých pohľadov; Kendallová W = **0,853**
(p = 5,7·10⁻⁶) – metódy sa zhodujú výrazne.

| poradie | znak | asociácia (ρ) | adjustovaný OR na 1 SD [95 % IS] | permutačná dôležitosť (RF) |
|---|---|---|---|---|
| 1 | alkohol | +0,48 | 2,43 [2,02; 2,93] | 0,283 |
| 2 | sírany | +0,38 | 1,44 [1,22; 1,70] | 0,149 |
| 3 | prchavé kyseliny | −0,38 | 0,55 [0,48; 0,64] | 0,106 |
| 4 | celkový SO₂ | −0,20 | 0,74 [0,59; 0,93] | – |
| – | kyselina citrónová | +0,21 | 0,94 [0,79; 1,12], po BH korekcii nevýznamné | – |
| – | **zvyškový cukor** | +0,03 | 1,007 [0,84; 1,21], q = 0,94 – **žiadny signál** | – |

- Prvá štvorica nie je vo všetkých metódach totožná: pri asociácii je
  štvrtým znakom kyselina citrónová, v predikčných metódach celkový SO₂ –
  a kyselina citrónová v ordinálnom modeli po BH korekcii význam stratí
  (OR 0,94, q = 0,60). **Konzervatívne jadro sú teda alkohol, sírany a
  prchavé kyseliny** (`marketing.json → top4_zhodne_vsetkymi_metodami`).
- Predikčná schopnosť modelu je stredná: RF R² = 0,4076 (poolované skóre,
  priemer po foldoch 0,4046, SD 0,0921), Gradient Boosting 0,3730;
  referencia konštantného modelu −0,0012; MAE 0,4694 oproti 0,6836
  (−31,3 %). Inak povedané: **kvalitu vieme odhadnúť lepšie ako náhoda,
  ale z chemizmu ju nevysvetlíme celú** – a ani to po dátach nemôžeme tvrdť.
- Kontrola proporcionality odds: pre alkohol je rozdiel medzi rezmi
  nepodstatný (p nezhody = 0,127), ordinálny model je preto použitý
  vedome a nie automaticky.
- Citlivosť na imputáciu: najväčšia zmena OR je pri alkohole 2,43 → 1,34
  (−44,8 %) pri imputácii **s cieľom** – ďalší dôvod, prečo primárna
  imputácia cieľ neobsahuje.

Plné znenie: `reports/MARKETING_ANALYSIS.md`, `marketing_feature_ranking.csv`.

---

## 6. Výsledky zhlukovania (nezhlukované – kvalita nebola vstup)

**Deklarácia, ktorú skript opakovanne kontroluje:** kvalita
(`quality`, `skupina_kvality`) nevstúpila do výberu znakov, škálovania,
redukcie dimenzií, fitovania ani výberu k. Overené trojak:
`assert_no_quality()` pred každou fázou, **runtime dôkaz** (KMeans na matici
11 chemických znakov reprodukuje uložené labely so zhodou 100 %, ARI = 1,0000)
a **statická AST kontrola** 17 funkcií na ceste k modelu
(`s07_validation.py → kvalita_mimo_zhlukovania, reprodukcia_zhlukov,
staticka_kontrola_s05`). Vstupom bol súbor `imputations_chem.npz`
(10 × 1 599 × 11) bez stĺpca s kvalitou.

**Výsledok:** primárne **k = 2** (K-Means, euklidovská vzdialenosť
v standardizovanom log1p priestore), zhluky 951 (59,5 %) a 648 (40,5 %)
vzoriek. Profil: zhluk 2 = viac alkoholu, menej prchavých kyselín,
viac citrónových kyselín a síranov – „štruktúrejšie víno“.

**Metodicky dôležité priznanie: štruktúra je slabá.**
Najvyššia silhouette = **0,194** (pri k = 2); pravidlo 1 SE pri gap statistic
ukazuje na **k = 1**, pretože prechod 1 → 2 pridá ku gapu len 0,003 pri
SE 0,008, teda v hladine šumu. Hlasy indexov sú rozdelené
(silhouette 2, Davies–Bouldin 8, Calinski–Harabasz 2, elbow 5, gap 1-SE 1).
DBSAN s `eps` = 92. percentil k-vzdialeností dáva 2 zhluky a 41 bodov
ako šum. Interpretáciu teda predkladáme ako **konzervatívnu voľbu s uvedením
citlivosti**, nie ako tvrdenie, že v dátach sú dva typy vín.

Stabilita: bootstrap ARI 0,930 (SD 0,046, minimum 0,821), ARI medzi
10 imputáciami 0,812 (min. 0,731), po deduplikácii 1,000, po winsorizácii
0,988. Naproti tomu alternatívne metódy sa od K-Means líšia:
Ward ARI 0,302, GMM (tied) 0,649, GMM (full) 0,051. **Riešenie je stabilné
voči dátam, nie voči voľbe metódy** – to je poctivý záver.

Kvalita bola pripojená až po fitovaní: podiel vysoko hodnotených vín stúpa
z **6,4 %** (zhluk 1) na **24,1 %** (zhluk 2); χ²(3) = 130,4,
p = 4,4·10⁻²⁸, Cramérovo V = 0,286; Kruskal–Wallis H = 111,0.
Pre k = 3 a k = 4 je rozpätie podielu VYSOKÁ ešte väčšie
(22,0 p. b. pri k = 3, 22,9 p. b. pri k = 4) a silhouette naopak klesá
(0,148, resp. 0,162) – citliví sme teda na voľbu k, nie na konkrétnu
implementáciu.

Poznámka k číslu deduplikácie: `citlivosti.n_dedup = 1 489` je deduplikácia
podľa 11 chemických znakov **po imputácii** (imputačný šum oddelí
122 pôvodne identických riadkov len zčasti – 110 duplicít), kým
`preprocess.json → n_deduplicated = 1 477` je deduplikácia pred imputáciou.
Záver ARI = 1,000 platí pre obe definície.

---

## 7. Interpretácia ako vínnych štýlov

**Právny rámec:** nariadenie Komisie (EÚ) 2019/33, príloha VII časť D
(CELEX 32019R0033) – prahy zvyškového cukru 4 / 9 / 12 / 45 g/L pre
suché, polosuché, polosladké a sladké víno. Overenie priamo na dátach:

- rozsah cukru v dátach **0,90 – 15,50 g/L**, medián 2,2 g/L;
- **100 % vín je pod prahom polosladkého vína (45 g/L)**, ani jedno víno
  nesplňuje kritérium „sladké“ ani „polosladké“;
- podľa EÚ kritérií je 1 496 vín (93,56 %) suchých a 103 (6,44 %) polosuchých;
- citlivosť na prevod oktalových kyselín (1,249 vs 1,0): 1 496/103 vs 1 501/98
  – záver je na prevode nezávislý.

| zhluk | chemický profil | distribúcia kvality | možný vínny štýl |
|---|---|---|---|
| 1 (n = 951) | alkohol 10,0 % obj., prchavé kyseliny 0,60 g/L, netekavé kyseliny 7,30 g/L, kyselina citrónová 0,12 g/L, sírany 0,58 g/L, cukor 2,1 g/L, pH 3,38 | 5,2 % Nízka / 50,2 % Stredne nízka / 38,3 % Stredne vysoká / 6,4 % Vysoká; medián kvality 5 | **suchý profil**, ľahšie telo, vyššia prchavosť |
| 2 (n = 648) | alkohol 10,5 % obj., prchavé kyseliny 0,39 g/L, netekavé kyseliny 9,55 g/L, kyselina citrónová 0,45 g/L, sírany 0,71 g/L, cukor 2,3 g/L, pH 3,21 | 2,2 % / 31,5 % / 42,3 % / 24,1 %; medián kvality 6 | **suchý profil**, o niečo plnšie telo, výraznejšia kyselinová štruktúra |

**Čo vedome netvrdíme:** že niektorý zhluk je „oficiálne suché víno“.
Projekt používa označenie **„suchý profil“**, pretože (i) v dátach chýbajú
veličiny rozhodujúce pre vnímanú sladkosť (glycerol, extrakt, senzorické
hodnotenie sladkosti, celkové kyseliny sú len aproximácia), (ii) v dátach
sú iba červené vína – interpretácia „suché biele víno“ by bola voľná, a
(iii) EÚ kritériá viažú označenie na jednotlivé víno, nie na zhluk.
Cukor sa medzi zhlukmi takmer nelíši (mediány 2,1 vs 2,3 g/L; rozdiel je
štatisticky preukázateľný, H = 33,9, p = 5,8·10⁻⁹, ale vecne zanedbateľný)
a s kvalitou nekoreluje (ρ = 0,038, p = 0,127).

Detail: `reports/WINE_STYLE_INTERPRETATION.md`, `wine_style_criteria_check.csv`.

---

## 8. Marketingové odporúčania

Tri vrstvy dôkazu sú v celom projekte oddelené – **asociácia**,
**predikčná dôležitosť**, **kauzalita**. Kauzalita nie je podložená nijaké
tvrdenie (prierezové dáta, žiadna manipulácia), a preto je každá
rekomendácia v tabuľke `marketing_recommendations.csv` so stĺpcami
`status_dôkazu` a `co_nie_je_podložené`.

| ID | nález (skrátene) | odporúčanie | status dôkazu |
|---|---|---|---|
| N1 | Alkohol je najsilnejšie asociovaný aj predikovaný znak | komunikovať ho ako popis štýlu a tela vína, nie ako nálepku „kvalita“ | asociácia + predikcia |
| N2 | Prchavé kyseliny sú najsilnejší záporný signál | prevziať kontrolu vo výrobe a komunikovať čistotu profilu | asociácia + predikcia |
| N3 | Sírany sú stabilne tretí znak | riešiť ich ako technickú stabilitu, nie ako predajný argument | asociácia + predikcia |
| N4 | Cukor nekoreluje s kvalitou a je v portfóliu takmer konštantný | **ne viesť kampaň „suché = kvalitné“**; segmentovať podľa chuového štýlu a v rámci neho nesúťažiť argumentom kvality | asociácia (zistenie „nie je signál“) |
| N5 | Panel expertov ≠ zákazníci | testovať preferencie zákazníkov samostatne (A/B, prieskum, predaj) | hypotéza |
| N6 | Chýba cena, predaj, oblasť, ročník | neživť tvrdenia o cenovej citlivosti ani o pôvode | obmedzenie dát |

**Konkrétne opatrenia, ktoré dátami podložiť idú (zoradené podľa dôležitosti):**

1. **Radovi vín s alkoholom nad 11,1 % obj. a prchavými kyselinami pod
   0,39 g/L veriť.** V tejto bunke portfólia je **46,9 %** vín vysoko
   hodnotených (n = 160); v bunke s alkoholom 10,2–11,1 % obj. a prchavými
   kyselinami 0,64–1,58 g/L je to **0 %** (n = 67).
2. **Komunikovať telo a štruktúru, nie sladkosť.** Modelová pravdepodobnosť
   vysoko hodnoteného vína rastie z **4,0 %** pri 9,4 % obj. na
   **35,8 %** pri 12,7 % obj. alkoholu, teda **+31,8 percentuálneho bodu**
   (ordinálny model, ostatných 10 znakov na mediáne, priemer z 10 imputácií).
   Toto je jediné číslo použiteľné v komunikácii – a vždy s prívlastkom
   „podľa modelu“.
3. **Segmentovať podľa arómy/kyselin, nie podľa cukru** – cukor je
   v portfóliu takmer konštantný (medián 2,2 g/L), takže na ňom nedá
   postaviť ani pozíciu, ani cenový argument.
4. **Nestaviť kampaň na skóre kvality.** Kvalita je priemer hodnotenia
   panelu na ordinálnej škále 3 – 8 a model ju z chemizmu odhaduje s R² 0,41,
   teda väčšina rozptylu zostáva nevysvetlená. Výrok o víne, že patrí
   k najkvalitnejším, bez vlastného senzorického panelu neobháji.

Executive summary a kompletné znenie: `reports/MARKETING_ANALYSIS.md`.

---

## 9. Obmedzenia

Plný register s 18 položkami a ich dôsledkami je `reports/LIMITATIONS.md`
(L1 – L18). Najdôležitejšie:

| # | obmedzenie | dôsledok pre obhajobu |
|---|---|---|
| L1 | Kvalita je hodnotenie panelu expertov, nie nákupné správanie | žiadne tvrdenie o dopyte; marketingové body sú hypotézy (N5) |
| L2 | Neznámy pôvod, odroda, ročník, technológia | kauzálne vysvetlenie nie je dostupné vôbec |
| L3 | Iba červené vína | štýlová interpretácia bieleho vína by bola voľná |
| L4 | Chýba glycerol, extrakt, senzorika sladkosti | „suchý profil“ namiesto oficiálneho označenia |
| L8 | Nerovnomerné chýbanie + orez P3b (1 587 buniek) | znaky sú orezané rôzne (fixedAcidity 388, cukor 217); citlivosť je priložená |
| L11 | Prierezové dáta bez manipulácie | maximálny možný status je asociácia + predikcia |
| L12 | Slabá unsupervizovaná štruktúra (gap 1-SE → k = 1) | zhluky sú pomôcka na popis, nie objav kategórií |
| L13 | GMM (full) ARI 0,05 | riešenie závisí od metódy – uvádzame to |
| L16 | Rubin pooling nie je všade | viaceré analýzy bežia na prvej imputácii, rozptyl medzi imputáciami je ale publikovaný (max. 0,0343 pre ρ) |
| L17 | Iné čísla ako v predchádzajúcom projekte (P3b, referencia) | všetky rozdiely sú vysvetlené a dajú sa reprodukovať |

K tomu tri veci, ktoré sme **vedome nespravili**: nedopĺňali sme chýbajúce
údaje z referenčného UCI súboru, nemazali duplicity z primárnej vzorky
(namiesto toho GroupKFold) a nepridávali biele vína, cenu ani predaj.

---

## 10. Repozitár

- **URL (súkromný repozitár):** https://github.com/LukasBalog/VMM
- **Viditeľnosť:** PRIVATE – repozitár sa nikdy nezverejňuje.
- Vzdialený repozitár (`origin`) je nastavený na túto URL; história je
  lineárna a žiadna existujúca vzdialená história sa neprepisovala –
  repozitár `LukasBalog/VMM` pred týmto projektom neexistoval
  (overené API dotazom pred vytvorením).
- Autor commitov je vlastník účtu (git identita z globálnej konfigurácie);
  **v repozitári nie sú žiadne prihlasovacie údaje, tokeny ani osobné údaje**
  – `.gitignore` blokuje `.env`, `*.key`, `*.pem`, `credentials*`, `token*`.
- Do verzie patria všetky zdrojáky, dokumenty, prezentácie (PPTX aj PDF),
  tabuľky a grafy. Vyrenderované snímky (`**/_render/`), kontrolné
  contact-sheety (`contact_*.png`) a logá (`*.log`) zámerne v repozitári nie sú.
- Žiadny do verzie zaradený súbor nemá viac ako 4 MB (pôvodný CSV má 84 kB);
  dohromady 172 verzionovaných súborov, ~20 MB, lineárna história
  tematických commitov (analytická linka, opravy validácie, jej report).
- `data/original/*` sú v `.gitattributes` označené ako `binary`, pretože
  originál má riadky ukončené CRLF. Bez toho by git normalizoval koncovky
  a po clone by sa SHA-256 originálu nezhodoval – kontrola „originál
  nedotknutý“ by zlyhala na každom inom počítači. Overené naklonovaním
  repozitára: hash clone = hash na disku = hash v `audit.json`
  (`c99cf4d2598094a4…`).

---

## 11. Kde sú prezentácie

| prezentácia | editovateľný zdroj | PDF | sprievodné texty |
|---|---|---|---|
| **A – formálna (obhajobová), 24 snímok** | `presentations/formal/VMM_obhajoba_formalna.pptx` | `presentations/formal/VMM_obhajoba_formalna.pdf` | `presentations/formal/DEFENSE_SCRIPT.md` (rozpis po snímkach), `presentation_facts.json` (135 čísel s pôvodom) |
| **B – interaktívna (21 snímok, 6 aktivít), offline** | `presentations/interactive/VMM_interaktivna_obhajoba.html` (zdroj: `build_interactive.py`) | `presentations/interactive/VMM_interaktivna_obhajoba.pdf` | `presentations/interactive/ACTIVITY_INSTRUCTIONS.md` (inštrukcie aktivít, čas, fallback) |

Obe prezentácie sú v slovenčine, v rovnakej vizuálnej identite
(burgundská / zlatá / krémová, Georgia + system sans) a **čítajú čísla
z tých istých artefaktov** – `s07_validation.py` overuje, že každé
štatistické číslo na snímkach (102 tokenov v PPTX, 159 v HTML) sa vyskytuje
vo výsledkoch pri rovnakom zaokrúhlení. Interaktívna verzia je plne offline
(žiadne CDN, obrázky lokálne, hlasovanie formou `sms:`/`mmsto:` URI
s dokumentovaným placeholderom čísla, ktoré si prednášajúci nahradí).

Export PDF: `powershell -ExecutionPolicy Bypass -File src/export_formal_pdf.ps1`
(formálna, PowerPoint COM) a
`powershell -ExecutionPolicy Bypass -File presentations/interactive/export_pdf.ps1`
(interaktívna, headless Edge s print CSS, ktorý otvorí aj skryté odpovede).

---

## 12. Ako projekt reprodukovať

```bash
# 1) prostredie (Python 3.10, Windows/Linux)
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2) celá analýza od surových dát po validáciu (s01 … s07)
python src/run_all.py                 # prípadne len niektoré fázy:
python src/run_all.py s03 s05         # alebo od fázy ďalej: python src/run_all.py --from s05

# 3) prezentácie
python src/build_presentation_formal.py
python presentations/interactive/build_interactive.py
powershell -ExecutionPolicy Bypass -File src/export_formal_pdf.ps1 -Mode all
powershell -ExecutionPolicy Bypass -File presentations/interactive/export_pdf.ps1

# 4) kontrola súladu (výstup: reports/VALIDATION.md)
python src/s07_validation.py
```

Poradie fází je pevné (každá číta výstupy predchádzajúcej). Všetky náhodné
dejy sú fixované semienkom 42 (`src/wine_config.py → SEED`), takže
opätovné spustenie reprodukuje rovnaké čísla; `imputations_chem.npz`
a `cluster_labels.npy` sú preto v repozitári (uľahčujú kontrolu, nie sú
nutné – znova ich vygeneruje `s02`, resp. `s05`).

**Stav validácie pri odovzdaní** (generované skriptom, nie prepísané ručne):
`reports/VALIDATION.md` – **15/15 kontrol OK**, žiadne zlyhanie ani varovanie.
Posledná kontrola (`stav_git`) číta viditeľnosť repozitára priamo z GitHub API
práve pre tento prípad: namerala `PRIVATE`; keby bol repozitár niekedy
zverejnený, kontrola spadne na varovanie (skript viditeľnosť nikdy nemení, len
ju meria). Overenie zostáva aj na človeku: `gh repo view --json visibility`.

---

## Zoznam výstupov projektu

| zložka | obsah |
|---|---|
| `data/original/` | originál CSV (nedotknutý) + `DATA_SOURCE.md` (pôvod, licenčné poznámky, hash) |
| `data/processed/` | 9 intermediárnych súborov (sentinel-clean, complete-case, dedup, MICE stack, analytická matica, labely zhlukov) |
| `src/` | 14 súborov (13 Python skriptov + 1 PowerShell): `wine_config.py`, `wine_viz.py`, `s01_audit.py` … `s07_validation.py`, `run_all.py`, `build_presentation_formal.py`, `contact_sheet.py`, `palette_check.py`, `export_formal_pdf.ps1` |
| `results/tables/` | 45 CSV vrátane `figure_manifest.csv` |
| `results/figures/` | 33 grafov (PNG + PDF) |
| `results/statistical_tests/` | 7 JSON súborov s výsledkami (audit, preprocess, quality_groups, marketing, clustering, wine_style, validation) |
| `reports/` | `PROJECT_AUDIT.md`, `STATISTICAL_REPORT.md`, `MARKETING_ANALYSIS.md`, `WINE_STYLE_INTERPRETATION.md`, `LIMITATIONS.md`, `VALIDATION.md` |
| `presentations/` | formálna a interaktívna prezentácia so sprievodnými textami |
| `notebooks/` | `README.md` so zdôvodnením, prečo analytická linka neobsahuje zápisníky |
