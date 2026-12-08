# Register obmedzení (LIMITATIONS)

**Účel dokumentu:** Úplný a poctivý register toho, čo táto analýza nemôže tvrdiť, prečo to vadí, čo sme s tým urobili a aké riziko zostáva.
**Zdroj čísel:** `results/statistical_tests/*.json`, `results/tables/*.csv`, `data/original/DATA_SOURCE.md`, `reports/PROJECT_AUDIT.md`, `src/*.py`; pôvodná (mimorepozitárna) analýza v `../project_analysis/`.

## Registr – index

| # | obmedzenie | závažnosť | kde je ošetrené |
|---|---|---|---|
| L1 | Kvalita panelu expertov ≠ nákupné správanie zákazníkov | kritická | s04 (status dôkazu), táto správa |
| L2 | Neznámy pôvod vzoriek: ročník ani oblasť nie sú identifikované | vysoká | DATA_SOURCE.md, L2 nižšie |
| L3 | Iba červené vína | vysoká pre platnosť záverov | s06, WINE_STYLE_INTERPRETATION.md |
| L4 | Chýbajú senzorické údaje rozhodujúce pre sladkosť (glycerol, extrakt, hodnotenie sladkosti) | vysoká | s06, WINE_STYLE_INTERPRETATION.md §7 |
| L5 | Zvyškový cukor bez dokladu metódy (invertový cukor) | stredná | WINE_STYLE_INTERPRETATION.md §7 |
| L6 | Celkové kyseliny sú aproximácia | stredná | s06 (citlivosť 1,249 vs 1,0) |
| L7 | Prchavé kyseliny: možné nadhodnotenie podľa metódy stanovenia | stredná | L7 nižšie |
| L8 | Nerovnomerné chýbanie a orez P3b zasahujú znaky rôzne | vysoká | s02, `preprocess_imputation_clip.csv` |
| L9 | Duplicity (14,82 % vzorky) | stredná | GroupKFold, dedup citlivosť |
| L10 | Ordinálnosť škály kvality je predpoklad, nie meranie | stredná | kontrola proporcionality odds |
| L11 | Prierezové dáta ⇒ žiadna kauzalita | kritická | s04 (vrstvy dôkazu) |
| L12 | Slabá unsupervizovaná štruktúra (gap 1-SE ukazuje na k = 1) | vysoká | s05, citlivosť na k |
| L13 | Nestabilita GMM (full) a čiastočná nestabilita metód | stredná | `clustering.json → citlivosti` |
| L14 | Interpretácia závisí od voľby k | stredná | `cluster_k_sensitivity.csv` |
| L15 | Zhoda SHAP a permutačnej dôležitosti neznamená kauzalitu | vysoká | MARKETING_ANALYSIS.md §1 |
| L16 | Pravidlá poolingu pri m = 10 imputáciách nie sú aplikované všade | stredná | L16 nižšie |
| L17 | Iné čísla ako v predchádzajúcom projekte (P3b, referenčný model) | vysoká (dôveryhodnosť) | PROJECT_AUDIT.md, L17 nižšie |
| L18 | Drobné nekonzistencie v artefaktoch (23 vs 24 testov, manifest, chýbajúca fáza s07, žiadne logy) | nízka až stredná | L18 nižšie |

---

## L1 Kvalita hodnotiaceho panelu nie je zákaznícke správanie
**Čo:** cieľová premenná `quality` je známkou senzorického panelu (v pôvodnom datasete medián 6 hodnotiteľov, škála 0–10, tu pozorované 3–8; `data/original/DATA_SOURCE.md`, kap. 3). Dataset neobsahuje cenu, tržby, dopyt ani prieskum zákazníkov.
**Prečo to vadí:** takmer každá marketingová otázka („čo zákazníci chcú“, „za čo si priplatia“) sa ticho prekladá na „čo sa páči panelu expertov“, a to nie je to isté – panel hodnotí typickosť a vady, zákazník kupuje značku, príbeh a cenu.
**Čo sme urobili:** každé odporúčanie má stĺpec `status_dôkazu` a `co_nie_je_podložené` (`results/tables/marketing_recommendations.csv`); kauzálne a behaviorálne tvrdenia sú v `reports/MARKETING_ANALYSIS.md` §6 explicitne vedené ako hypotézy; disclaimer je aj vo výsledkovom JSON (`marketing.json → disclaimer`).
**Zvyšné riziko:** pretrváva, kým nepridáme dáta o predaji alebo prieskum. Prejavuje sa najmä pri odporúčaniach N1, N5 a N6, kde je opora výhradne asociačná.

## L2 Pôvod vzoriek: ročník ani oblasť nie sú známe
**Čo:** dataset neobsahuje odrodu, ročník, vinárstvo ani obec pôvodu; pôvod sme identifikovali iba ako kurzovo upravenú kópiu verejného datasetu Wine Quality – Red (UCI), porovnaním riadkov s referenciou (`data/original/DATA_SOURCE.md`, kap. 2).
**Prečo to vadí:** bez odrody a ročníka nevieme, či rozdiel medzi „nízkou“ a „vysokou“ skupinou nie je len rozdiel dvoch ročníkov alebo dvoch vinárskych filozofií. Účinky znakov sú potom zmesou technológie a pôvodu.
**Čo sme urobili:** obmedzenie je napísané v dátových metadátach aj v odporúčaní N6 (chýbajúce premenné komunikujeme, neinpretujeme ich); multivariačné modely implicitne pracujú s 11 znakmi a nič nepripisujeme „pôvodu“.
**Zvyšné riziko:** skreslenie (confounding) ostáva nenulové a nedá sa s týmito dátami odstrániť; model vysvetľuje R² = 0,4076 (`marketing.json → predikcne_modely`), zvyšok je mimo merania.

## L3 Iba červené vína
**Čo:** súbor obsahuje výhradne červené vína (`data/original/DATA_SOURCE.md`, kap. 1; `wine_style.json → dostupne_vina`).
**Prečo to vadí:** prahy a vzťahy platné pre červené vína sa nedajú prenášať na biele (iné kyselinové profily, iné štýlové oczakávania); akákoľvek generalizácia „na víno“ je neoprávnená.
**Čo sme urobili:** všetky záverečné vety sú formulované pre červené vína; v interpretácii vínnych štýlov je toto obmedzenie samostatným riadkom kontrolnej tabuľky (`wine_style_criteria_check.csv`) a odsekom v `reports/WINE_STYLE_INTERPRETATION.md` §7.
**Zvyšné riziko:** žiadne, ak sa formulácie neprenášajú mimo červené vína – naopak, riziko vzniká pri prezentácii, preto je opakovane zdôrazňujeme.

## L4 Chýbajú údaje rozhodujúce pre vnímanú sladkosť
**Čo:** v dátach nie je glycerol, extrakt ani senzorické hodnotenie sladkosti (`wine_style.json → kontrola_kriterii`, riadky 3 a 4).
**Prečo to vadí:** vnímaná sladkosť nie je funkciou cukru – glycerol a extrakt pridávajú plnosť a sladký dojem, kyseliny ho potláčajú. Bez nich nemožno kategoricky hovoriť o štýle.
**Čo sme urobili:** terminológia je obmedzená na „suchý profil“ (nikdy nie „oficiálne suché víno“); status tvrdenia je priamo v každom riadku interpretácie (`wine_style_interpretation.csv → status_tvrdenia`).
**Zvyšné riziko:** štýlové prívlastky („ľahké“, „stredne telové“) zostávajú chemickou inferenciou; bez senzorického panelu ich nemožno považovať za popísanú vlastnosť vína.

## L5 Zvyškový cukor bez dokladu o metóde (invertový cukor)
**Čo:** legislatíva pracuje s cukrom vyjadreným ako invertový cukor; súbor obsahuje stĺpec `residualSugar` v g/L bez akejkoľvek metadáty o metóde stanovenia (`wine_style_criteria_check.csv`, riadok 1).
**Prečo to vadí:** pri iných metódach stanovenia (enzymatické stanovenie glukózy a fruktózy, refraktometrický odhad) môže byť hodnota posunutá, a práve na hraniciach 4, 9, 12 a 18 g/L rozhoduje o kategórii.
**Čo sme urobili:** hranicové vína sme ukázali samostatne (126 vín v pásme 4–9 g/L, 5 vín 9–12 g/L, 13 vín 12–18 g/L – prepocítané z `results/tables/wine_style_per_wine.csv`) a robíme citlivosť na konštantu kyselín; žiadne víno nie je blízko prahu 45 g/L, kde by bola klasifikácia kritická.
**Zvyšné riziko:** najviac 144 vín (sčítanie pásiem 4–18 g/L) môže zmeniť kategóriu pri inak meranom cukre; na celkové znenie záveru („všetky vína sú suché alebo polosuché“) to však vplyv nemá.

## L6 Celkové kyseliny sú aproximácia
**Čo:** celkové kyseliny podľa právnej definície sa priamo nemerajú; aproximujeme `fixedAcidity + 1,249 × volatileAcidity` (pomer ekvivalentných hmotností 75,05/60,05; `src/s06_wine_style.py → PREVOD_KYSELIN`) a jabločné ani mliečne kyseliny v dátach nie sú.
**Prečo to vadí:** aproximácia je **podhodnotená**, teda podmienka výnimky „rozdiel kyselín a cukru ≤ 2 g/L“ sa uplatňuje prísnejšie, než by bola pri správnom meraní – niektoré vína môžu byť právne suché, hoci naša klasifikácia ich radí medzi polosuché.
**Čo sme urobili:** klasifikáciu počítame dvakrát, s faktorom 1,249 a 1,0; rozdiel je 5 vín z 1 599 (1 496/103 vs 1 501/98) (`wine_style.json → citlivost_prevod_kyselin`, `results/tables/wine_style_eu_sensitivity.csv`).
**Zvyšné riziko:** smerovo presne identifikované (podhodnotenie), veľkosť neznáma; preto je výsledok prezentovaný ako „profil“, nie ako právne označenie.

## L7 Prchavé kyseliny: možné nadhodnotenie podľa metódy stanovenia
**Čo:** `volatileAcidity` je v g/L „ako kyselina octová“, ale dataset nikde nedokladá, akou metódou bola stanovená. Ak išlo o rapidné stanovenie vinárskym činidlom na prchavé kyseliny (volatile acidity reagent), hodnota zahŕňa aj iné prchavé kyseliny (mravčie, propiónové) a môže byť oproti titračnému stanoveniu nadhodnotená.
**Prečo to vadí:** prchavé kyseliny sú druhý najsilnejší znak (ρ = −0,3785, OR na 1 SD 0,553; `marketing.json → asociacia, ordinalita`) a zároveň druhý najdôležitejší v SHAP – systematická chyba tohto znaku by sa premietla do odporúčania N2.
**Čo sme urobili:** obmedzenie evidujeme; neopravujeme ho (neexistuje preto koeficient), overili sme aspoň, že rozsah 0,12–1,58 g/L je fyzikálne bežný (`results/tables/audit_describe.csv`) a logické kontroly nenašli žiadne porušenie (`audit_logic_checks.csv`).
**Zvyšné riziko:** ak bola použitá rapid metóda, sklon pre prchavé kyseliny môže byť silnejší, než je realita titračných hodnôt; smer (záporný vzťah ku kvalite) tým nie je ohrozený.

## L8 Chýbajúce hodnoty a orez P3b dopadajú na znaky veľmi nerovnomerne
**Čo:** chýbanie nie je rovnomerné – najviac postihnutá je **hustota (334 buniek, 20,89 %)**, potom **pH (199 buniek, 12,45 %)**, netekavé kyseliny (56; 3,50 %), sedem znakov zhodne po 27 buniek (1,69 %) a **kyselina citrónová a voľný SO₂ vôbec nechýbajú (0 buniek)** (`results/tables/audit_missing.csv`). Orezu P3b naopak najviac podľahli **netekavé kyseliny (388 buniek), alkohol (228), zvyškový cukor (217), sírany (217) a hustota (200)**; spolu 1 587 imputovaných buniek z 10 imputácií (`preprocess.json → P3b_orezane_podla_znaku`, `results/tables/preprocess_imputation_clip.csv`).
**Prečo to vadí:** (a) odľahlý znak s 21 % chýb je imputovaný z ostatných znakov a jeho vzťahy sú riedené – hustota má byť podľa R² 0,853 dobre predpovedateľná, ale jej väzba na kvalitu sa mení medzi stratégie (ρ −0,1744 kompletné riadky vs −0,1774 MICE #1; `preprocess_sensitivity.csv`); (b) orez na pozorovaný rozsah **mierne znižuje variabilitu** imputovaných hodnôt, teda krotí šum aj šírku intervalov. Poznámka k zadaniu: predpoklad, že „najviac imputovaný je voľný SO₂“, sa s artefaktmi nezhoduje – voľný SO₂ nemá ani jednu chýbajúcu bunkku (`audit_missing.csv`) a ani jednu orezanú (`preprocess_imputation_clip.csv`); najviac chýb má hustota a najviac orezu netekavé kyseliny.
**Ďalší dôsledok:** najslabšie predpovedateľný je zvyškový cukor (R² KV5 = 0,092; `preprocess_imputation_r2.csv`) – a to je presne znak nášho nulového nálezu, čo je konzervatívne, ale nie neutrálne: imputované hodnoty sa správajú ako „priemer“ a nulový nález posilňujú.
**Čo sme urobili:** primárne univariačné testy skupín bežia na pozorovaných hodnotách (`quality_groups.json → primary_data`), MICE je citlivosť; priehlad spreadu ρ medzi imputáciami je v `preprocess_imputation_spread.csv` (max 0,0343, priemer 0,0170); citlivosť stratégie imputácie je v `preprocess_sensitivity.csv` (max |Δρ| = 0,0282).
**Zvyšné riziko:** pre znak s nízkou predpovedateľnosťou (cukor) hrozí, že jeho nulový nález je z časti dôsledok imputácie a nie reality; to isté platí pre orez – nevieme odhadnúť, aká časť variability sa orezom stratila, lebo nepoznáme skutočné hodnoty.

## L9 Duplicity
**Čo:** 237 riadkov v 115 duplicitných skupinách, 122 nadbytočných (14,82 %); detekcia je spodným odhadom, pretože chýbajúca bunka rozbije zhodu (`audit.json → dup_extra_rows, dup_note`).
**Prečo to vadí:** duplicated rows znižujú efektívnu veľkosť vzorky, zužujú intervaly spoľahlivosti a pri krížovej validácii umožňujú, aby sa tá istá vzorka objavila vo výcviku aj v teste (nafúknutá dôležitosť znakov).
**Čo sme urobili:** duplicity sme nemazali (sú to reálne opakované analýzy), zaviedli sme `dup_group_id` a všetky modelované úlohy bežia na `GroupKFold(5)`; predikčná dôležitosť sa počíta výhradne na testovacích foldoch (`src/s04_marketing.py → fold_permutation`); stabilita zhlukovania bola overená na dedup matici (ARI = 1,0 pri n_dedup = 1 489; `clustering.json → citlivosti`).
**Zvyšné riziko:** univariačné testy a bootstrap IS počítané na plných 1 599 riadkoch duplicity stále zahŕňajú, ich intervaly sú preto mierne optimistické; skutočný počet duplicit môže byť vyšší ako 122.

## L10 Ordinálnosť a „rovnomerné kroky“ škály kvality
**Čo:** známky 3–8 berieme ako ordinálne (poradie dá zmysel, vzdialenosti nie sú známe). Ordinálny logit navyše predpokladá spoločnú smernicu pre všetky kumulatívne rezy.
**Prečo to vadí:** ak panel rozlišuje 6→7 inak ako 5→6, jeden koeficient je priemer dvoch rôznych efektov; ak by bola škála bližšie k spojitej, iné metódy by boli efektívnejšie.
**Čo sme urobili:** (a) testujeme hranice medzi susednými stupňami permutačne a členenie staviame len na podporených hraniciach (`quality_adjacent_boundaries.csv`); (b) robíme kontrolu proporcionality odds na rezoch ≥ 5 a ≥ 7 (`marketing_proportional_odds_check.csv`, `_disagreement.csv`); (c) paralelne počítame neparametrické Kruskal–Wallis a predikčné modely so spojitým cieľom, takže výsledok nie je viazaný na jeden model.
**Zvyšné riziko:** pre 5 z 11 znakov test nezhody na hladine 0,05 zamietol spoločnú smernicu (netekavé kyseliny p = 0,0055, zvyškový cukor 0,0053, celkový SO₂ 0,0130, pH 0,0166, prchavé kyseliny 0,0420), teda ich OR treba čítať ako spriemerovanie. Kľúčová trojica (alkohol p = 0,127, sírany 0,432) predpoklad drží.

## L11 Prierezové dáta bez manipulácie ⇒ kauzalita nie je podložená
**Čo:** ide o jeden prierez vzorkami, bez experimentu, bez časového sledu, bez inštrumentov.
**Prečo to vadí:** bez zásahu a bez kontroly neznámych premenných nemožno z „kto má viac alkoholu, má lepšie skóre“ robiť „vyšší alkohol zlepšuje kvalitu“.
**Čo sme urobili:** kauzálna vrstva je v `reports/MARKETING_ANALYSIS.md` §1 explicitne označená ako nezistená; odporúčania neobsahujú status „kauzálne“ ani v jednom riadku (`marketing_recommendations.csv → status_dôkazu`: asociácia, predikcia, skupinové porovnanie, hypotéza).
**Zvyšné riziko:** riziko je v interpretácii poslucháčom, nie v analýze – preto je formulácia zopakovaná v abstrakte README, v správach aj v dátových metadátach.

## L12 Slabá unsupervizovaná štruktúra
**Čo:** najsilnejší indexový dôkaz pre akékoľvek delenie je silueta 0,194 (KMeans, k = 2) a **pravidlo 1 SE pri gap štatistike volí k = 1**: prechod od 1. k 2. zhluku pridá ku gapu len 0,0028 pri SE 0,0079 (`clustering.json → gap, k_zaver`). Hlasy piatich indexov sú 2 / 8 / 2 / 5 / 1, teda konsenzus držia iba 2 z 5 indexov (`clustering.json → volba_k`).
**Prečo to vadí:** dva „štýly“ môžu byť rezom spojitým kontinuu, nie dvojitým rozdelením; prezentácia zhlukov ako dvoch kategórií by bola nadinterpretácia.
**Čo sme urobili:** k = 2 prezentujeme ako konzervatívnu voľbu s transparentným hlasovaním indexov, pridávame citlivosť k = 3 a k = 4, graf plochého Wardovho dendrogramu (`c03_dendrogram_ward.png`) a vety formulujeme ako „chemické zhluky“, nie „skupiny vín“.
**Zvyšné riziko:** ak sú v dátach skôr ostrovy iné (napr. podľa odrody, ktorá nemáme), naša interpretácia ich nezachytí; naopak riziko vymyslených kategórií klesá práve kvôli citlivostiam.

## L13 Nestabilita niektorých modelov zhlukovania
**Čo:** zhoda primárneho riešenia (KMeans, k = 2) s alternatívami je nerovnomerná: Ward ARI = 0,3017, GMM (tied) 0,6486, **GMM (full) 0,0506** (`clustering.json → citlivosti.ARI_alternativne_metody`).
**Prečo to vadí:** GMM (full) hľadá eliptické hustoty s plnými kovarianciami a jeho takmer nulová zhoda ukazuje, že „dva zhluky“ nie sú modelovo-nezávislý fakt – sú čiastočne dané voľbou metríky a modelu.
**Čo sme urobili:** GMM (full) sme nezaradili do primárneho riešenia, uvádzame ho len v citlivosti; naopak sme doplnili bootstrap (100×, ARI 0,9304, min 0,8209) a ARI medzi 10 MICE imputáciami (0,8122), ktoré držia.
**Zvyšné riziko:** závery o zhlukoch sú podmienené euklidovskou metrikou na log1p + štandardizovaných dátach; iná metrika (napr. korelačná) by mohla dať inú os.

## L14 Rozlíšenie interpretácie závisí od voľby k
**Čo:** pri k = 2 je rozpätie podielu vysoko hodnotených vzoriek 17,7 p. b. (6,4 → 24,1 %), pri k = 3 je to 22,0 p. b. (5,2 → 27,2 %) a pri k = 4 22,9 p. b. (5,4 → 28,3 %); zároveň stabilita klesá (bootstrap ARI 0,9267 → 0,8732 → 0,8382, minimum 0,8525 → 0,6253 → 0,4548) a väzba na kvalitu tiež (Cramér's V 0,2856 → 0,2381 → 0,1913) (`results/tables/cluster_k_sensitivity.csv`).
**Prečo to vadí:** „čím viac zhlukov, tým pútavejší príbeh“ je presne ten druh lákadla, ktorému táto práca nesmie podľahnúť.
**Čo sme urobili:** primárne je k = 2; interpretácie pre k = 3 a k = 4 sú publikované vedľa (`wine_style_interpretation_k3.csv`, `_k4.csv`) a v interpretácii k = 4 explicitne označujeme 37-vzorkovú skupinu s extrémnymi síranmi za chemickú výnimku, nie štýl.
**Zvyšné riziko:** pri klesajúcej stabilite rastie šanca, že malé zhluky sú náhodné; preto pri k = 4 žiadny záver na nich nestavíme.

## L15 Zhoda metód dôležitosti neznamená kauzalitu
**Čo:** štyri pohľady (Spearman, ordinálny model, permutačná dôležitosť, SHAP) dávajú takmer rovnaké poradie, Kendallovo W = 0,853, p = 5,7 × 10⁻⁶ (`marketing.json → kendall_w`).
**Prečo to vadí:** ľahký omyl je čítať zhodu metód ako „to platí v skutočnosti“. Je to len dôkaz, že výsledok nie je artefaktom jednej metódy – všetky štyri čítajú tie isté pozorované dáta, teda zdieľajú tie isté skreslenia (odroda, ročník, technológia).
**Čo sme urobili:** v správach je predikčná dôležitosť oddelená od asociácie a obe od kauzálnej vrstvy; vety o dôležitosti vždy hovoria o modeli, nie o svete.
**Zvyšné riziko:** pretrváva spoločné skreslenie všetkých metód; eliminovať ho možno len externými dátami alebo experimentom.

## L16 Pravidlá poolingu pri m = 10 imputáciách nie sú všade
**Čo:** riadny Rubinov pooling (T = B + (1 + 1/m)·W, Barnard–Rubin df) sa používa pri ordinálnej regresii (`marketing.json → ordinalita`, `m_imputacii = 10`) a v zhlukovaní sa imputácie používajú ako test stability (ARI medzi imputáciami 0,8122). Väčšina ostatných analýz – Kruskal–Wallis, Dunn, Spearman, MANOVA, deskriptíva – beží na pozorovaných hodnotách alebo na prvej imputácii (`quality_groups.json → primary_data, multivariate_data`).
**Prečo to vadí:** tam, kde sa pracuje s jednou imputáciou, nie je nejistota imputácie v intervaloch združená; intervaly môžu byť užšie, než by mali byť.
**Čo sme urobili:** primárne univariačné testy sú na pozorovaných hodnotách (úplné riadky pre daný znak), nejistota imputácie je vecne popísaná v tabuľke spreadu (rozpätie ρ medzi imputáciami 0,0–0,034; `preprocess_imputation_spread.csv`) a v citlivosti stratégií; pri regresii je pooling aplikovaný riadne.
**Zvyšné riziko:** formálne správne riešenie (pooled Kruskal–Wallis, Rubin pre MANOVA) tu nie je implementované; rozdiel pravdepodobne nemení závery (všetky kľúčové efekty sú viacnásobne nad hladinou), ale je to metodický dlh.

## L17 Prečo sa naša čísla líšia od predchádzajúcej analýzy (poctivosť)
Toto je časť, ktorú treba povedať prvá, nie posledná.

1. **Defekt imputácie (rozhodnutie P3b).** Naša MICE cesta produkovala po `expm1` fyzikálne nemožné hodnoty – zvyškový cukor 2 548 277,1 g/L, alkohol 56,5 % obj., netekavé kyseliny 459,1 g/L (`preprocess.json → P3b_max_pred_orezom`; nález popísaný aj v `reports/PROJECT_AUDIT.md`, kap. 3, riadok 6). Zavedením orezu na pozorovaný rozsah sa multivariačná η² členenia G4 zmenila z hodnoty **0,0304 na 0,0550** pri zachovaní kvalitatívnych záverov. **Aktuálna hodnota 0,0550 je doložená** (`results/tables/quality_partition_comparison.csv`, `quality_groups.json → partition_comparison`); **hodnota 0,0304 sa v žiadnom artefakte na disku nenachádza** – pochádza z medzivývoja projektu a v tomto zozname ju uvádzame ako nedoloženú, nie ako výsledok. Kde ju treba doložiť, treba ju dopočítať spustením `s03` bez orezu.
2. **Chyba referenčného modelu v starom projekte.** V `../project_analysis/metrics.json` je v sekcii `summary` uvedené `baseline_R2 = 0,4056` a `baseline_macroF1 = 0,4486`; obe čísla sú v skutočnosti **skóre Random Forest modelu** (v tej istej tabuľke `baseline_reg` má RF R² = 0,4056 a `baseline_clf` RF macroF1 = 0,4486), kým skutočná referencia je R² = 0,0 (MAE 0,6836) resp. macroF1 = 0,3013. Dôsledok: v najčítanejšom mieste (zhrnutie) bola referencia nadhodnotená o 0,41 R². **Poznámka k ceste:** adresáre `../project_analysis_v1/` a `../project_analysis_v2/` na disku neexistujú – existuje `../project_analysis/` a `../project_analysis_backup_20261108/`; citačne teda pracujeme s `../project_analysis/metrics.json`.
3. **Opravená referencia v tomto projekte.** Referencie počítame explicitne a v jedinom tvare: `DummyRegressor(strategy="mean")` v tom istom `GroupKFold`; výsledok je R² = −0,0012 a MAE = 0,6836 (`results/statistical_tests/marketing.json → predikcne_modely → referenca_konstanta_R2 / referenca_konstanta_MAE`), zníženie MAE modelmi je 31,3 % (RF) a 28,4 % (GB).
4. **Iné početné posuny sú dôsledkom iných rozhodnutí, nie chýb:** transformácia log1p pred imputáciou, MICE namiesto mediánovej imputácie, 4-stupňové členenie namiesto 3-skupinového predpokladu, konsenzus 5 indexov namiesto maximalizácie jediného indexu (staré `metrics.json → silhouette_max = 0,207 (k=2)`), 5-násobná KV pri hodnotení kvality imputácie. Všetky sú uvedené v `reports/PROJECT_AUDIT.md`, kap. 3 a 4.

## L18 Drobné nekonzistencie a stav repozitára
* **23 vs 24 testov mechanizmu chýbania:** `audit.json → mcar_tests_n = 23`, `audit_mcar_tests.csv` má 24 riadkov (2 chí-kvadrát testy majú df = 0 a nie sú testom). Záver to nemení (nič nie je signifikantné po BH).
* **`results/tables/figure_manifest.csv` obsahuje duplicitné riadky** z opakovaných spustení a pri grafe `c01_cluster_indices.png` aj dve generácie tvrdení (staršie „zhodnú sa na troch až štyroch zhlukoch“, novšie „nezhodujú sa (hlasy 1 – 8)“). Platí novšie.
* **Chýbajúca fáza s07:** `src/run_all.py → FAZY` obsahuje `s07_validation`, ale `src/s07_validation.py` neexistuje – celé spustenie preto dnes končí na tejto fáze hlásením chýbajúceho modulu a statická kontrola izolácie kvality v `s05` zatiaľ neexistuje (v s05 je len runtime guard `assert_no_quality()`).
* **Časové záznamy nie sú súčasťou výstupov:** per-fázové časy sa len tlačia na výstup a `*.log` je v `.gitignore`, teda nijaký meraný čas nie je vo verzovanom artefakte. Jediné dočasné meranie k dispozícii (neverzovaný log `out_s04_rerun.log`, spustenie samotnej fázy s04) je **132,4 s**; ostatné fázy nemajú žiadny záznam, preto ich časy v `README.md` uvádzame len ako rádový odhad.
* **Chýbajúce výstupy prezentácií:** adresár `presentations/` neexistuje, hoci `src/build_presentation_formal.py` do neho mieri; `notebooks/` v repozitári tiež nie sú (pôvodný `eda.ipynb` zostal v `../project_analysis/`).
* **Adresár nie je git working copy** (žiadna `.git`), `.gitignore` je pripravené; repozitár je podľa `data/original/DATA_SOURCE.md`, kap. 5, zámerne súkromný.
* **Opravená chyba grafu m06 (marginálna krivka) a m05 (mapa portfólia).** Predchádzajúca verzia uvádzala `marginal_alcohol_pp = 0,0` a `marginal_alcohol_pravdepodobnost = [0,0; 0,0]`, čo bolo v rozpore so silným ordinálnym efektom alkoholu. Príčina bola jednotková: ordinálne modely sa učia na standardizovanej matici, ale referenčný bod vstúpil do predpovede v surových jednotkách (hustota 0,996 namiesto z-škóre ~0), model bol mimo trénovanej oblasti a krivka bola o tri rády nižšia (`src/s04_marketing.py`, komentár pri `fig_marginal()` a kontrolný `assert` po nej). Po oprave je modelová pravdepodobnosť skóre 7 – 8 3,99 % pri 9,42 % obj. a 35,78 % pri 12,69 % obj., +31,78 p. b. (`marketing.json → marginal_alcohol_*`); ide o **modelovú pravdepodobnosť v percentách**, nie o podiel vzoriek – na mediáne alkoholu dáva model 7,18 % oproti skutočnému 13,57 %, lebo medián ostatných znakov nie je priemer populácie (`marketing.json → marginal_kontrola`). Súbežne bol chybný aj graf `m05_positioning_map.png` (prázdna mriežka kvôli preindexovaniu reťazcových popiskov oproti kategoriám `Interval`); po oprave sú hodnoty nezmenené oproti tabuľkovým výstupom, pribudli len slovenské popisky `popis` a údaj `rounding`. Zvyšné riziko: jednotková chyba mohla ovplyvniť aj staršie, už prepísané znenia správ – všetky marginálne údaje v týchto správach pochádzajú z behu dňa 2026-12-08 (log `out_s04_rerun.log`, ukončený riadkom „S04 hotový“).

## Čo by bolo potrebné urobiť ďalej (nie je súčasťou výsledkov)
1. Pripojiť aspoň minimálne kontextové premenné (odroda, ročník, vinárstvo, cena) – bez nich ostáva L1, L2 a L15 otvorené.
2. Validovať externou vzorkou (iný ročník/oblasť), pretože R² = 0,4076 je vnútorný výkon.
3. Senzorické dáta o sladkosti, glycerol a extrakt, aby bolo možné štýl oficiálne označiť (L4, L5).
4. Riadny multiple-imputation pooling pre neparametrické testy (L16) a implementácia fázy s07 vrátane statickej kontroly izolácie kvality (L18).
