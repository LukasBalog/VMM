# Interpretácia zhlukov ako vínnych štýlov (kritériá EÚ)

**Účel dokumentu:** overiť na dátach, či chemické zloženie vzoriek dovoľuje hovoriť o vínnych štýloch podľa práva EÚ, a preložiť zhluky (z fázy s05) do jazyka štýlu – s tým, čo sa tvrdiť dá a čo nie.
**Zdroj čísel:** `results/statistical_tests/wine_style.json`, `results/tables/wine_style_criteria_check.csv`, `results/tables/wine_style_eu_sensitivity.csv`, `results/tables/wine_style_interpretation.csv` (a `_k3`, `_k4`), `results/tables/wine_style_per_wine.csv`, `results/tables/cluster_style_inputs.csv`; pravidlá implementuje `src/s06_wine_style.py`.

## 1 Právny rámec, ktorý overujeme (nie predpokladáme)

Zdroj: [Nariadenie Komisie (EÚ) 2019/33, príloha VII časť D](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32019R0033) (ekvivalent staršieho nariadenia (ES) 607/2009) – výrazy týkajúce sa obsahu cukru pri tichých vínach. `src/s06_wine_style.py → eu_kategoria()` implementuje pravidlá v poradí od najšpecifiknejšieho:

| kategória | pravidlo (S = zvyškový cukor, A = celkové kyseliny ako kyselina vinná, D = A − S) |
|---|---|
| suché (dry) | S < 4 g/L **alebo** (S < 9 g/L a A ≥ 2 g/L a D ≤ 2 g/L) |
| polosuché (medium dry) | S < 12 g/L **alebo** (S < 18 g/L a A ≥ 2 g/L a D ≤ 10 g/L) |
| polosladké (medium sweet) | S < 45 g/L **alebo** (S < 54 g/L a D ≤ 18 g/L) |
| sladké (sweet) | S ≥ 45 g/L (resp. ≥ 54 g/L pri D ≤ 18 g/L) |

## 2 Čo kritériá vyžadujú vs. čo dáta obsahujú

Prepis `results/tables/wine_style_criteria_check.csv` (5 riadkov, znenie stĺpcov `dôsledok` je z artefaktu):

| požadovaná veličina | v dátach | prítomné | rozsah | dôsledok |
|---|---|---|---|---|
| zvyškový cukor (g/L, invertový cukor) | residualSugar (g/L) | áno | 0,90 – 15,50 g/L | najvyššia hodnota je 3× nižšia ako prah polosladkého vína (45 g/L) – kategórie sladkých a polosladkých vín sa v nich nedajú skúmať |
| celkové kyseliny (g/L, ako kyselina vinná) | fixedAcidity (vinné) + volatileAcidity (octové) | čiastočne (aproximácia) | 8,58 g/L medián | jabločné a mliečne kyseliny sa nemerajú ⇒ celkové kyseliny podhodnotené, podmienka „rozdiel ≤ 2 g/L“ je prísna |
| glycerol a extrakt (plnosť, vnímaná sladkosť) | – | nie | – | vnímanú sladkosť nemožno odvodiť iba z cukru |
| senzorické hodnotenie sladkosti, typ/odroda vína | – | nie | – | oficiálne označenie štýlu nemožno potvrdiť inak než chemickým odhadom – preto prívlastok „profil“ |
| farebný typ vína (biele × červené) | súbor obsahuje iba červené vína | len červené | – | interpretácia bielych vín nie je možná – chýbajú údaje |

Prevod prchavých kyselín na vinný ekvivalent: `celkove_kyseliny = fixedAcidity + 1,249 × volatileAcidity`, kde 1,249 = 75,05 / 60,05 je pomer ekvivalentných hmotností kyseliny vinné a octovej (src/s06_wine_style.py → PREVOD_KYSELIN). Druhou odvodenou veličinou je `rozdiel_kyseliny_cukor = celkove_kyseliny − residualSugar`.

## 3 Skutočný rozsah cukru a jeho dôsledok (faktický, nie štatistický záver)

Zvyškový cukor má rozsah 0,90–15,50 g/L, kvantily p50 = 2,2; p75 = 2,6; p90 = 3,7; p95 = 5,5; p99 = 9,19; p100 = 15,5 g/L a **100,0 % vzoriek je pod prahom 45 g/L** (wine_style.json → cukor_rozsah, cukor_kvartily, pod_prahom_45g_l_pct). Z toho priamo vyplýva, že sladké a polosladké víno sa v týchto dátach skúmať nedá – nejde o štatistický záver, ale o vlastnosť súboru (graf `w01_eu_sugar_acidity_map.png`).

Rozdelenie podľa pravidiel (prepocítané z results/tables/wine_style_per_wine.csv, 1 599 riadkov):

| pásmo | počet vín |
|---|---|
| S < 4 g/L (suché základné pravidlo) | 1 455 |
| 4 ≤ S < 9 g/L (pásmo výnimky pre suché) | 126 |
| 9 ≤ S < 12 g/L | 5 |
| 12 ≤ S < 18 g/L (pásmo výnimky pre polosuché) | 13 |
| S ≥ 18 g/L | 0 |

Výsledná klasifikácia: **suché 1 496 (93,56 %), polosuché 103 (6,44 %)**, polosladké 0 a sladké 0 (wine_style.json → eu_rozdelenie, eu_rozdelenie_pct). Dôvod, prečo 103 vín nespadá medzi suché, hoci má cukor pod 12 g/L: výnimka pre suché vína (A ≥ 2 g/L a D ≤ 2 g/L) je pre väčšinu súboru **nesplnená** – kyseliny výrazne prevyšujú cukor (medián A je 8,581 g/L a medián rozdielu A − S je 6,387 g/L; celú výnimkovú podmienku splňuje 30 vín), takže vína s cukrom nad 4 g/L padnú do polosuchých (prepocítané z `wine_style_per_wine.csv`). Interpretácia: dataset tvorí súbor suchých vín s nízkym obsahom cukru, v ktorom kyseliny prevyšujú cukor.

## 4 Citlivosť na prevodný faktor kyselín

Keďže celkové kyseliny sú aproximáciou, opakujeme klasifikáciu s faktorom 1,0 (priame sčítanie g/L bez prevodu octových na vinný ekvivalent):

| verzia | suché (dry) | polosuché (medium dry) |
|---|---|---|
| prevod 1,249 (primárna) | 1 496 | 103 |
| prevod 1,0 | 1 501 | 98 |

Zmena je 5 vín (0,3 % súboru) (wine_style.json → citlivost_prevod_kyselin; results/tables/wine_style_eu_sensitivity.csv). Záver o pásme suché/polosuché je na voľbe faktoru nezávislý; mení sa len hraničné prideľovanie vín s cukrom tesne nad 4 g/L.

## 5 Interpretácia zhlukov (k = 2, primárne riešenie)

Prepis `results/tables/wine_style_interpretation.csv`:

| zhluk | chemický profil | distribúcia kvality | možný vínny štýl |
|---|---|---|---|
| 1 (n = 951) | viac: pH, prchavé kyseliny \| menej: kyselina citrónová, netekavé kyseliny, sírany | Nízka 5 % · Str. nízka 50 % · Str. vysoká 38 % · Vysoká 6 % (medián 5,0) | suchý profil (ľahké) |
| 2 (n = 648) | viac: kyselina citrónová, netekavé kyseliny, sírany \| menej: pH, prchavé kyseliny, voľný SO₂ | Nízka 2 % · Str. nízka 31 % · Str. vysoká 42 % · Vysoká 24 % (medián 6,0) | suchý profil (stredne telové) |

Podkladové čísla (tá istá tabuľka, stĺpce s hodnotami):

| zhluk | n | cukor medián | cukor max | celkové kyseliny medián | alkohol medián | hustota medián | podiel suché | podiel polosuché | podiel sladší | status tvrdenia |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 951 | 2,1 g/L | 13,4 g/L | 8,02 g/L | 10,0 % obj. | 0,996 | 96,2 % | 3,8 % | 0,0 % | odvodené od chemických kritérií EÚ – nie oficiálne označenie (chýba glycerol, extrakt a senzorika) |
| 2 | 648 | 2,3 g/L | 15,5 g/L | 10,07 g/L | 10,5 % obj. | 0,997 | 89,7 % | 10,3 % | 0,0 % | odvodené od chemických kritérií EÚ – nie oficiálne označenie (chýba glycerol, extrakt a senzorika) |

Kľúčové čítanie: **osou rozdielu medzi zhlukmi nie je cukor, ale profil kyselín (kyselina citrónová, netekavé kyseliny, pH, prchavé kyseliny) a telo vína (alkohol).** Rozdiel mediánov cukru je 0,2 g/L; štatisticky je síce preukázateľný (Kruskal–Wallis H = 33,909, p = 5,8 × 10⁻⁹, ε² = 0,0206 – results/statistical_tests/wine_style.json → cukr_kruskal_zhluky; results/tables/cluster_chemistry_tests.csv), vecne je zanedbateľný. S hodnotením kvality cukor nekoreluje: ρ = 0,0382, p = 0,127 (wine_style.json → cukr_spearman_kvalita). Graf `w02_style_cards.png`.

## 6 Citlivosť interpretácie na počet zhlukov

### k = 3 (`results/tables/wine_style_interpretation_k3.csv`)

| zhluk | chemický profil | distribúcia kvality | možný vínny štýl |
|---|---|---|---|
| 1 (n = 582) | alkohol 10,4 % obj. · prchavé kyseliny 0,60 g/L · sírany 0,59 g/L | Nízka 6 % · Str. nízka 41 % · Str. vysoká 43 % · Vysoká 10 % (medián 6,0) | suchý profil (stredne telové) |
| 2 (n = 539) | alkohol 9,7 % obj. · prchavé kyseliny 0,55 g/L · sírany 0,60 g/L | Nízka 3 % · Str. nízka 58 % · Str. vysoká 33 % · Vysoká 5 % (medián 5,0) | suchý profil (ľahké) |
| 3 (n = 478) | alkohol 10,8 % obj. · prchavé kyseliny 0,38 g/L · sírany 0,71 g/L | Nízka 2 % · Str. nízka 27 % · Str. vysoká 44 % · Vysoká 27 % (medián 6,0) | suchý profil (stredne telové) |

Spolu s tým: cukor medián 2,0 / 2,3 / 2,2 g/L, maximum 7,8 / 15,5 / 15,5 g/L, podiel suchých 97,3 / 92,8 / 90,0 % (wine_style.json → interpretacia_k_senzitivita.k_3).

### k = 4 (`results/tables/wine_style_interpretation_k4.csv`)

| zhluk | chemický profil | distribúcia kvality | možný vínny štýl |
|---|---|---|---|
| 1 (n = 550) | alkohol 9,7 % obj. · prchavé kyseliny 0,54 g/L · sírany 0,61 g/L | Nízka 2 % · Str. nízka 57 % · Str. vysoká 34 % · Vysoká 7 % (medián 5,0) | suchý profil (ľahké) |
| 2 (n = 424) | alkohol 10,8 % obj. · prchavé kyseliny 0,38 g/L · sírany 0,69 g/L | Nízka 2 % · Str. nízka 25 % · Str. vysoká 44 % · Vysoká 28 % (medián 6,0) | suchý profil (stredne telové) |
| 3 (n = 37) | alkohol 9,4 % obj. · prchavé kyseliny 0,49 g/L · sírany 1,26 g/L | Nízka 5 % · Str. nízka 51 % · Str. vysoká 38 % · Vysoká 5 % (medián 5,0) | suchý profil (ľahké) |
| 4 (n = 588) | alkohol 10,4 % obj. · prchavé kyseliny 0,61 g/L · sírany 0,59 g/L | Nízka 7 % · Str. nízka 41 % · Str. vysoká 42 % · Vysoká 10 % (medián 6,0) | suchý profil (stredne telové) |

Pri k = 4 vzniká malá skupina 37 vzoriek s extrémnymi síranmi (medián 1,26 g/L), čo je skôr chemická výnimka než štýl – ďalší dôvod, prečo primárne pracujeme s k = 2 a alternatívy uvádzame len ako citlivosť (stability zhlukovania: results/statistical_tests/clustering.json → stabilita_bootstrap, citlivosti; results/tables/cluster_k_sensitivity.csv).

## 7 Prečo nemožno tvrdiť „oficiálne suché / polosuché / sladké víno“

Tri nezávislé dôvody, ktoré platia aj po splnení početných kritérií. **Prvý:** celkové kyseliny podľa definície prílohy VII časti D nie sú v dátach merané – aproximujeme ich súčtom netekavých kyselín a prchavých kyselín prepočítaných na vinný ekvivalent, pričom jabločné a mliečne kyseliny sa v datasete vôbec nevyskytujú, teda odhadované celkové kyseliny sú **podhodnotené** a podmienka „rozdiel ≤ 2 g/L“ je tak aplikovaná prísnejšie, než by bola pri správnom meraní (wine_style.json → kontrola_kriterii, riadok „celkové kyseliny“). **Druhý:** zvyškový cukor je v dátach jediný meraný údaj bez sprievodnej informácie o metóde stanovenia; legislatíva uvažuje cukor vyjadrený ako invertový cukor, takže zhoda jednotky nie je dokladovaná (ten istý riadok tabuľky: „zvyškový cukor (g/L, invertový cukor)“). **Tretí, najdôležitejší:** vnímanú sladkosť a plnosť tvoria aj glycerol a extrakt a tie dataset neobsahuje, chýba aj akékoľvek senzorické hodnotenie sladkosti – preto aj víno, ktoré početne spĺňa kritériá suchého, označujeme iba ako **„suchý profil“** (dry-like), nie ako „oficiálne suché víno“ (status_tvrdenia v oboch interpretáciách: „odvodené od chemických kritérií EÚ – nie oficiálne označenie (chýba glycerol, extrakt a senzorika)“).

K tomu obmedzenie farebného typu: **dataset obsahuje výhradne červené vína** (data/original/DATA_SOURCE.md, kap. 1 a 6; wine_style.json → dostupne_vina, kontrola_kriterii). Akákoľvek veta o „suchom bielom víne“ by bola voľná, nie odvodená z dát; prahy a pravidlá v tejto správe sa vzťahujú na červené vína a na tiché vína všeobecne. Záver fázy v znení artefaktu: „Všetky vína v dátach padajú do pásma suché/polosuché; prah polosladkého vína (45 g/L) nedosahuje ani jedno víno, takže sladkosť v týchto dátach nie je predmetom skúmania.“ a „Oficiálne označenie štýlu nie je tvrdením projektu: chýbajú glycerol, extrakt a senzorické hodnotenie sladkosti, ktoré sú pri vnímaní sladkosti rozhodujúce.“ (wine_style.json → zavery).
