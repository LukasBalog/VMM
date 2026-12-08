# Marketingová analýza – čo z chemických dát naozaj vyplýva

**Účel dokumentu:** rozlíšiť tri vrstvy dôkazu (asociácia / predikčná dôležitosť / kauzalita), usporiadať znaky podľa sily vzťahu ku kvalite a previesť zistenia na odporúčania N1–N6 s priradeným statusom dôkazu.
**Zdroj čísel:** `results/statistical_tests/marketing.json`, `results/tables/marketing_*.csv`; skupinové efekty z `results/statistical_tests/quality_groups.json`. Tabuľka odporúčaní je prepisom `results/tables/marketing_recommendations.csv` vrátane stĺpcov `status_dôkazu` a `co_nie_je_podložené` (bez zmeny znenia).

## Executive summary (čitateľné samostatne)

Kvalitu červeného vína v týchto dátach držíme v troch číslach: alkohol, prchavé kyseliny a sírany. Alkohol je najsilnejší znak – vyššia hodnota o jednu smerodajnú odchýlku zvyšuje šancu na lepšie hodnotenie panelu 2,43-násobne (95 % IS 2,02–2,93) a sám vysvetľuje časť rozdielov medzi skupinami kvality (ε² = 0,2584). Prchavé kyseliny pôsobia opačne (OR na 1 SD = 0,553): vína s octovým profilom panel trestá, medián klesá z 0,68 na 0,37 g/L od nízkej po vysokú kvalitu. Sírany pomáhajú (OR = 1,44), navonok ich však nekomunikujeme. Zvyškový cukor s kvalitou nesúvisí vôbec (ρ = +0,03, p = 0,21) – kampaň „suché = kvalitné“ nie je podložená. Rebríček dôležitosti je naprieč štyrmi metódami takmer rovnaký (Kendallovo W = 0,853), nie je to artefakt jedného modelu. Realistické očakávanie: 11 chemických znakov vysvetlí R² = 0,41 skóre panelu (referenčný konštantný model R² = −0,0012), zvyšok tvoria veci, ktoré v dátach nie sú – odroda, ročník, príbeh a cena. Komunikovateľné číslo: modelová pravdepodobnosť hodnotenia 7 – 8 rastie s alkoholom z 4,0 % na 35,8 % (9,42 → 12,69 % obj.), čo je +31,8 percentuálneho bodu. Žiadne zistenie nie je kauzálne: dataset neobsahuje zákaznícke správanie. (results/statistical_tests/marketing.json)

## 1 Tri vrstvy dôkazu – a prečo sa nesmú zamieňať

| vrstva | čo meria | metóda | čo smie tvrdiť | zdroj |
|---|---|---|---|---|
| **A. Štatistická asociácia** | súvislosť v dátach bez kontroly ostatných znakov | Spearman ρ s bootstrap IS (2 000 resamplingov), BH korecia; ε² z Kruskal–Wallis | „kto má viac alkoholu, má aj vyššie skóre“ | marketing.json → asociacia; quality_groups.json → epsilon2_ranking |
| **B. Adjustovaná asociácia** | súvislosť po kontrole všetkých ostatných znakov | ordinálny logit (OrderedModel) na 10 MICE imputáciách, pooling podľa Rubinových pravidiel, OR na 1 SD, Barnard–Rubin df | „aj pri rovnakej hodnote zvyšných znakov“ | marketing.json → ordinalita; marketing_ordinal_model.csv |
| **C. Predikčná dôležitosť** | koľko ujmy spôsobí, keď znak modelu „rozhádžeme“ | permutačná dôležitosť na testovacích foldoch GroupKFold(5) cez duplicity, 25 opakovaní; SHAP (TreeExplainer) | „model sa o tento znak opiera“ | marketing.json → permutacna_dolezitost, shap |
| **D. Kauzalita** | – | – | **NEBOLA ZISTENENÁ.** Dataset neobsahuje odrodu, ročník, technologické postupy, cenu ani nákupné správanie; `quality` je známkou panelu expertov, nie tržba (data/original/DATA_SOURCE.md, kap. 3 a 6; marketing.json → disclaimer) | – |

Zámiena vrstiev je najčastejšia chyba v tomto type analýzy. Príklad: alkohol má najsilnejšiu asociáciu (ρ = +0,4796), najsilnejšiu adjustovanú asociáciu (OR 2,43) aj najsilnejšiu predikčnú dôležitosť (0,2825) – a stále nemôžeme povedať, že „vyšší alkohol spôsobuje vyššiu kvalitu“, pretože alcohol je silne viazaný na štýl, odrodu a technologický zámer, ktoré nemeráme.

## 2 Usporiadanie znakov podľa sily vzťahu ku kvalite

Úplné poradie z konsenzu piatich pohľadov (results/tables/marketing_feature_ranking.csv; graf `m01_method_comparison.png`):

| poradie | znak | Spearman ρ [95 % IS] | OR na 1 SD [95 % IS] | permutačná dôležitosť RF (SD) | priemerná \|SHAP\| | ε² | medián poradia |
|---|---|---|---|---|---|---|---|
| 1 | Alkohol | +0,4796 [0,4385; 0,5193] | 2,43 [2,02; 2,93] | 0,2825 (0,0344) | 0,2373 | 0,2584 | 1,0 |
| 2 | Prchavé kyseliny | −0,3785 [−0,4238; −0,3336] | 0,553 [0,478; 0,641] | 0,1064 (0,0187) | 0,1161 | 0,1474 | 2,0 |
| 3 | Sírany | +0,3750 [0,3325; 0,4192] | 1,437 [1,239; 1,666] | 0,1495 (0,0218) | 0,1683 | 0,1415 | 3,0 |
| 4 | Celkový SO₂ | −0,1958 [−0,2434; −0,1434] | 0,738 [0,589; 0,926] | 0,0386 (0,0064) | 0,0817 | 0,0657 | 4,0 |
| 5 | Kyselina citrónová | +0,2135 [0,1662; 0,2629] | 0,940 [0,787; 1,123] | 0,0164 (0,0126) | 0,0392 | 0,0567 | 5,0 |
| 6 | Chloridy | −0,1906 [−0,2380; −0,1410] | 0,808 [0,674; 0,968] | 0,0160 (0,0119) | 0,0401 | 0,0401 | 6,0 |
| 7 | Hustota | −0,1821 [−0,2369; −0,1267] | 1,010 [0,810; 1,259] | 0,0091 (0,0073) | 0,0420 | 0,0413 | 7,0 |
| 8 | Netekavé kyseliny | +0,1179 [0,0666; 0,1665] | 1,118 [0,926; 1,349] | 0,0076 (0,0077) | 0,0474 | 0,0185 | 8,0 |
| 9 | pH | −0,0453 [−0,0950; 0,0084] | 0,894 [0,767; 1,042] | 0,0107 (0,0039) | 0,0469 | 0,0150 | 8,0 |
| 10 | Voľný SO₂ | −0,0569 [−0,1076; −0,0074] | 1,113 [0,937; 1,322] | 0,0123 (0,0072) | 0,0267 | 0,0172 | 9,0 |
| 11 | Zvyškový cukor | +0,0317 [−0,0190; 0,0809] | 1,007 [0,838; 1,209] | 0,0074 (0,0095) | 0,0285 | 0,0020 | 11,0 |

Poznámky k tabuľke:
* Poradie 8 – 9 je vo vzájomnom vymenení podľa toho, ktorá metóda sa použije; medián poradia je z piatich rebríčkov (asociácia, ordinálna regresia, permutácia, SHAP, Kruskal–Wallis).
* **Zvyškový cukor ani pH nie sú v prvej štvorke ani jednou metódou** – prvé tri priečky (alkohol, prchavé kyseliny, sírany) dávajú všetky štyri metódy zhodne; štvrté miesto obsadzuje celkový SO₂ (v troch metódach) alebo kyselina citrónová (marketing.json → top4_podla_metody, top4_zhodne_vsetkymi_metodami).
* Zhoda rebríčkov nie je náhodná: Kendallovo W = 0,853, p = 5,7 × 10⁻⁶ (marketing.json → kendall_w, kendall_w_p).
* Signifikancia po BH korekcii: u 9 z 11 znakov je asociácia preukázaná; pH (q_BH = 0,099) a zvyškový cukor (q_BH = 0,210) nie sú (marketing.json → asociacia).

## 3 Predikcia: ako ďaleko sa dostaneme s chemiou

| model | R² po folds (SD) | R² poolované | MAE poolované | referencia (konštantný model) | zníženie MAE |
|---|---|---|---|---|---|
| Random Forest (400 stromov) | 0,4046 (0,0921) | 0,4076 | 0,4694 | R² = −0,0012, MAE = 0,6836 | 31,3 % |
| Gradient Boosting (300 stromov) | 0,3695 (0,0999) | 0,3730 | 0,4897 | R² = −0,0012, MAE = 0,6836 | 28,4 % |

Oboje pri 5-foldovom `GroupKFold` združenom cez duplicity (25 opakovaní); referencia je `DummyRegressor(strategy="mean")` v tom istom rozdelení (results/statistical_tests/marketing.json → predikcne_modely). Základná hodnota SHAP (E[f(x)] na pozadí 300 vzoriek) je 5,6815; rozptyl súčtu príspevkov dvoch najsilnejších znakov tvorí 10,6 % rozptylu súčtu všetkých SHAP príspevkov (marketing.json → shap_meta, kľúč podiel_variacie_top2 = 0,106) – príspevky si navzájom časťou odporujú, a preto tento údaj nepoužívame ako mieru dôležitosti; o poradí rozhodujú hodnoty permutačnej dôležitosti a |SHAP|. Predikcia je teda nadbytok nad priemerom, nie nástroj na individualizované hodnotenie vína: zvyšných približne 59 % rozptylu skóre panelu (1 − R²) chémia nevysvetľuje.

## 4 Nález → odporúčanie (prepis `results/tables/marketing_recommendations.csv`)

| nález_id | nález | marketing_odporúčanie | status_dôkazu | co_nie_je_podložené |
|---|---|---|---|---|
| N1 | Alkohol je najsilnejší asociovaný znak: ρ = +0.48, OR na 1 SD = 2.43, ε² = 0.26, a zároveň najdôležitejší predikčný znak | Alkohol komunikovať ako popis štýlu a tela vína („plné, zreulé víno“), nie ako nálepka „kvalita“; vo vlajkovej rade cieľovať na hornú tretinu distribúcie. | ASOCIÁCIA + PREDIKCIA | cena, ktorú je zákazník ochotný zaplatiť – v dátach nie je cena |
| N2 | Prchavé kyseliny majú najsilnejší záporný vzťah: ρ = -0.38, OR = 0.55; medián klesá z 0,68 na 0,37 g/L medzi nízkou a vysokou skupinou | Postaviť kvalitatívny príbeh na „čistote“ vína: kontrola fermentácie a hygieny je merateľná, dá sa preložiť do receptúry aj do komunikácie (octové tóny = vada). | ASOCIÁCIA + PREDIKCIA | že ide o jediný dôvod nespokojnosti zákazníkov (bez prieskumu) |
| N3 | Sírany sú tretí najsilnejší signál (ρ = +0.38, OR = 1.44), pre zákazníka však negatívne konotované | Nevypichovať navonok (pojem „siričitany“ je negatívny), používať vnútorne ako kontrolný parameter receptúry; navonok hovoriť o štruktúre a starnutí vína. | ASOCIÁCIA (vnútorné použitie) | reakcia zákazníka na slovo „siričitany“ – nemerané |
| N4 | Zvyškový cukor s kvalitou nesúvisí ani v jednej metóde (ρ = +0.03, ε² = 0.002, v Dunnovom post-hoc žiadna dvojica skupín) | Neviesť kampaň „suché = kvalitné“. Cukor je os preferencie, nie os kvality – segmentovať podľa chuti a v nej nesúťažiť argumentom kvality. | ASOCIÁCIA – silný nulový nález | obľuba sladších vín v konkrétnom segmente (nezisťovalo sa) |
| N5 | Archetyp „premium profil“ (n = 271) má 43.5 % vysoko hodnotených vzoriek oproti 6.1 % vo vyváženom strede (n = 230) | Portfólo členiť, nie zjednocovať: vlajková rada podľa cieľového profilu, doplnková rada ponechaná – ide o zloženie portfólia, nie o zmenu vína. | ASOCIÁCIA (skupinové porovnanie) | dopyt po vlajkovej rade – bez dát o predaji |
| N6 | Model s 11 chemickými znakmi vysvetľuje len R² = 0.41 (GroupKFold) – veľká časť skóre panelu v chemii nie je | Príbeh, odroda, ročník a obec pôvodu nie sú kozmetika – sú to premenné, ktoré v dátach chýbajú a model ich nenahradí. Komunikácia ich má pomenovať. | HYPOTÉZA odvodená z limitácie modelu | že príbeh zvyšuje predajnú hodnotu – absentuje v dátach |

## 5 Archetypy profilov a mapa portfólia

Archetypy sú definované terciami dvoch rozhodujúcich znakov, bez umelých prahov (src/s04_marketing.py → archetypes; results/tables/marketing_archetypes.csv):

| archetyp | n | podiel | priemerná kvalita | podiel VYSOKÁ | podiel NÍZKA | alkohol (medián) | prchavé kyseliny | sírany |
|---|---|---|---|---|---|---|---|---|
| Premium profil (veľa alkoholu, málo prchavých kyselín) | 271 | 16,9 % | 6,362 | 43,5 % | 1,1 % | 11,7 % obj. | 0,34 g/L | 0,72 g/L |
| Vyvážený stred (priemerné oba znaky) | 230 | 14,4 % | 5,561 | 6,1 % | 1,7 % | 10,2 % obj. | 0,53 g/L | 0,60 g/L |
| Rizikový profil (málo alkoholu, veľa prchavých kyselín) | 227 | 14,2 % | 5,141 | 0,9 % | 6,2 % | 9,4 % obj. | 0,67 g/L | 0,55 g/L |

Mapa portfólia (mrieža 4 × 4 z kvartilov alcohol × volatileAcidity, results/statistical_tests/marketing.json → positioning_best, positioning_worst; graf `m05_positioning_map.png`): najlepší roh je alkohol (11,1; 14,9] × prchavé kyseliny (0,119; 0,39] g/L so 46,9 % vysoko hodnotených vzoriek (n = 160); najhorší roh alkohol (10,2; 11,1] × prchavé kyseliny (0,64; 1,58] s 0,0 % vysoko hodnotených (n = 67). Artefakt uvádza oba rohy aj po slovensky – v reťazci `popis` je doslova „alkohol 11,1–14,9 % obj,, prchavé kyseliny 0,12–0,39 g/L“ (duplicovaná čiarka je preklep v artefakte, [sic]); hranice kvartilov sú na figúre zaokrúhlené na 1, resp. 2 desatinné miesta, kým JSON uchováva presné hranice (marketing.json → rounding).

**Marginálna krivka alkoholu** (graf `m06_marginal_alcohol.png`) je **modelová pravdepodobnosť vyjadrená v percentách**, nie podiel vzoriek. Ordinálny logit je fitovaný samostatne pre 10 MICE imputácií, krivka je ich priemer, ostatných 10 znakov je držaných na mediáne standardizovanej matice a oba body osi x ležia vnútri intervalu 2.–98. percentilu alkoholu (marketing.json → marginal_metoda, marginal_jednotka). Modelová pravdepodobnosť skóre 7 – 8 rastie z **3,99 %** pri 9,42 % obj. na **35,78 %** pri 12,69 % obj., teda o **31,78 percentuálneho bodu** (marketing.json → marginal_alcohol_pravdepodobnost, marginal_alcohol_rozsah, marginal_alcohol_pp).

Kontrola, ktorá bráni prečítať krivku ako podiel súboru: na mediáne alkoholu dáva model 7,18 %, kým skutočný podiel vzoriek so skóre 7 – 8 je 13,57 % (marketing.json → marginal_kontrola). Ide o očakávaný rozdiel, nie o spor – medián ostatných znakov nie je priemer populácie, preto hodnota v jednom bode nereprezentuje súbor a interpretujú sa iba zmeny pozdĺž osi x (marginal_kontrola → poznamka). Predchádzajúca verzia projektu pritom túto krivku mala nekorektnú: referenčný bod vstúpil do modelov, ktoré sa učili na standardizovanej matici, v surových jednotkách, takže krivka bola o tri rády nižšia a javila sa ako nulová; v `src/s04_marketing.py` je preto kontrolný assert, ktorý takú chybu nepustí späť (komentár a `assert` pri kontrole `marginal_kontrola → empiricky_podiel_VYSOKA_pct`). Podkladom odporúčania N1 ostáva ordinálny model a permutačná dôležitosť; krivka slúži na komunikáciu smeru a rádu efektu, nie na tvrdenie o podiele vín na trhu.

## 6 Nedokázané behaviorálne tvrdenia – explicitne ako hypotézy

Nasledujúce tvrdenia **nemajú v dátach oporu** a v projektovej komunikácii sa smú objavovať len ako hypotézy na overovanie (prieskumom, dátami o predaji alebo A/B testom):

1. **Hypotéza:** zákazníci sú ochotní zaplatiť viac za vína s vyšším alkoholom a nižšími prchavými kyselinami. *Dôvod, prečo nie je podložená:* v dátach nie je cena ani tržba; `quality` je známka panelu expertov (data/original/DATA_SOURCE.md, kap. 3).
2. **Hypotéza:** vysoké hodnotenie panelu sa prenáša na opakovací nákup a odporúčania. *Dôvod:* neexistuje žiadne longitudinálne ani transakčné meranie.
3. **Hypotéza:** segment zákazníkov uprednostňuje suchší profil. *Dôvod:* zvyškový cukor je v dátach nulový vo vzťahu ku kvalite (ρ = +0,0317, p = 0,210) a preferencie sa vôbec nezisťovali (marketing_recommendations.csv, N4).
4. **Hypotéza:** slovo „siričitany“ na etikete znižuje nákupnú ochotu. *Dôvod:* reakcia na textáciu sa nemerala; isté je len to, že sírany majú kladný vzťah ku skóre panelu (OR 1,437) (marketing.json → ordinalita).
5. **Hypotéza:** príbeh o odrode, ročníku a obci pôvodu zvyšuje predajnú hodnotu. *Dôvod:* tieto premenné v dátach absentujú; ide o odvodenie z limitácie modelu R² = 0,41 (N6, marketing.json → predikcne_modely).
6. **Hypotéza:** zhlukovanie odhalilo „dva vínne štýly, ktoré zodpovedajú dvom segmentom dopytu“. *Dôvod:* zhluky sú chemické a ich štruktúra je slabá (najvyššia silueta 0,194, gap 1-SE ukazuje na k = 1) (results/statistical_tests/clustering.json → indexy, gap); o segmentoch dopytu nič nevieme.
7. **Hypotéza:** zníženie prchavých kyselín v receptúre zvýši hodnotenie panelu. *Dôvod:* bez experimentu alebo inštrumentu ide o asociáciu, nie o zásahový efekt; prchavé kyseliny sú navyše viazané na zvyšné znaky a na štýl.

## 7 Záver, ktorý je potrebné opakovať

Najsilnejší signál v dátach je alkohol, prchavé kyseliny a sírany; zvyškový cukor je preukázateľne irelevantný pre skóre panelu; chémia vysvetlí asi dve pätiny rozptylu hodnotenia; a žiadne zistenie neprešlo do kauzálnej vrstvy. Marketingová hodnota týchto výsledkov je v tom, že hovoria, **čo sa o víne dá rozumno tvrdiť s oporou v dátach** (štýl, telo, čistota), a **čo nie** (cena, preferencie, dopyt) – a to práve v stĺpcoch `status_dôkazu` a `co_nie_je_podložené` tabuľky odporúčaní.
