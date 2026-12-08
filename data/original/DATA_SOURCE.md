# Pôvod, licencia a obmedzenia dát

## 1. Súbor, s ktorým pracujeme

| položka | hodnota |
|---|---|
| súbor | `data/original/red_wine_quality_Final.csv` |
| rozmery | 1 599 riadkov × 12 stĺpcov (11 chemických znakov + `quality`) |
| SHA-256 | `c99cf4d2598094a42d6d0808958c4f3ae7c4cffa2801d43bedbe08296f48ce8b` |
| identicalita | kópia v repozitári je **byte-identická** so zadaným súborom v nadriadenej zložke (overené `sha256sum`) |
| farba vína | **iba červené vína** (súbor neobsahuje biely vzorky) |

Pôvodný súbor sme **nikdy neupravovali** – všetky transformácie vznikajú do
`data/processed/`. Pomer hashovaní je teda kontrola, že sa vstup za celý
projekt nezmenil.

## 2. Predpokladaný pôvod dát

Stĺpcová štruktúra, jednotky aj rozsahy hodnôt zodpovedajú verejne dostupnému
datasetu **Wine Quality – Red** (UCI Machine Learning Repository),
pôvodne publikovanému v práci:

> P. Cortez, A. Cerqueira, F. Batista, *Wine quality and wine variety
> characterization by physico-chemical analysis and neural networks*,
> Neurocomputing 72 (2009) 164–174.

Táto identifikácia **nie je len predpoklad** – predchádzajúca analýza
(`../project_analysis/dataset_analysis.md`, kap. 3.7) robila riadkové
porovnanie s referenčnou verziou stiahnutou mimo projektu a zistila:

1. poradie riadkov a hodnoty `quality` sú identické,
2. nedoplnené hodnoty (okrem `pH`) sa zhodujú s referenciou,
3. všetkých 199 buniek `pH = −1` zodpovedá v referencii platným hodnotám
   pH (2,74–3,78),
4. všetkých 552 buniek `NaN` zodpovedá v referencii konkrétnym číslam,
5. referenčný súbor má 240 duplicitných riadkov; v našej kópii ich vieme
   detegovať len 122, lebo chýbajúce bunky rozbíjajú zhodu.

Záver: ide o **kurzovú modifikáciu** verejného datasetu, v ktorej boli
umelo vytvorené chybajúce hodnoty a sentinel `−1`. Projekt preto pracuje s
týmito chýbajúcimi hodnotami ako so skutočnou chybajúcou informáciou
(nemôžeme ich doplniť z referencie – bolo by to účelové).

## 3. Premenné

| stĺpec | význam | jednotka |
|---|---|---|
| `fixedAcidity` | netekavé kyseliny | g/L (ako kyselina vinná) |
| `volatileAcidity` | prchavé kyseliny | g/L (ako kyselina octová) |
| `citricAcid` | kyselina citrónová | g/L |
| `residualSugar` | zvyškový cukor | g/L |
| `chlorides` | chloridy | g/L (NaCl) |
| `freeSulfurDioxide` | voľný SO₂ | mg/L |
| `totalSulfurDioxide` | celkový SO₂ | mg/L |
| `density` | hustota | g/cm³ |
| `pH` | pH | – |
| `sulphates` | sírany | g/L (K₂SO₄) |
| `alcohol` | alkohol | % obj. |
| `quality` | senzorické skóre hodnotiaceho panelu | 3–8 (pozorované) |

**Kľúčové obmedzenie pre interpretáciu:** `quality` je známkou *panelu
expertov* (median 6 hodnotiteľov, škála 0–10 v pôvodnom datasete, v týchto
dátach pozorované 3–8). Nie je to cena, tržba, ani nákupné rozhodnutie
zákazníka. Dataset neobsahuje odrodu, ročník, oblast, cenu ani predaj.

## 4. Známe dátaové chyby (zistené audítom `src/s01_audit.py`)

| nález | hodnota |
|---|---|
| chýbajúce bunky `NaN` | 552 |
| sentinel `pH = −1` (nezmyselná hodnota) | 199 |
| spolu postihnutých buniek | 751 z 17 589 = **4,27 %** |
| postihnutých riadkov | 532 = **33,27 %** |
| úplne kompletných riadkov | 1 067 |
| vzorov chýbania | 12 |
| duplicity (identické chemické profily) | 237 riadkov v 115 skupinách, 122 navyše (14,82 %) |
| logické porušenie pravidiel (napr. celkový SO₂ < voľný SO₂) | 0 |
| MCAR test (23 testov, BH korekcia) | 1 signifikantný na 0,05, 0 po korekcii → konzistentné s MCAR |

Podrobnosti: `results/tables/audit_*.csv`, `results/statistical_tests/audit.json`.

## 5. Licencia a použitie

Lokálny súbor **nie je dodaný so žiadnym licenčným textom** (žiadny
`LICENSE`, `README` ani hlavička v CSV). Ide o kurzom zadanú kópiu verejne
dostupných dát. Pre školské/obhajobové použitie v rámci predmetu to
považujeme za v poriadku a kaynakujeme pôvodný dataset a citovanú prácu vyššie.

Ak by projekt prešiel do verejného alebo komerčného použitia, je potrebné
overiť aktuálne podmienky UCI Machine Learning Repository a podmienky
zcenenia vyžadované autorom datasetu. Repozitár preto držíme **súkromný**.

## 6. Čo v dátach chýba a ovplyvňuje to závery

* žiadna cena, predaj ani prieskum zákazníkov → marketingové odporúčania sú
  hypotézy, nie merané efekty,
* žiadna odroda/ročník/pôvod → časť kvality nedokážeme vysvetliť (model
  dosahuje R² ≈ 0,4),
* žiadny glycerol, extrakt, senzorické hodnotenie sladkosti → štýl vína
  môžeme len odhadnúť z chemických kritérií EÚ, nie oficiálne určiť,
* žiadne biele vína → fáza 5 sa týka výhradne červených vín.
