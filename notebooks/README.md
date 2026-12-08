# Prečo tu nie sú zápisníky (notebooks)

Adresár je zámerne bez `.ipynb` súborov. Rozhodnutie je súčasťou metodiky, nie
opomenutie:

1. **Použiteľné výsledky musia byť spustiteľné jedným príkazom.** Analýza je
   rozdelená do skriptov `src/s01_audit.py` … `src/s07_validation.py`, ktoré
   tvoria jednu linku (`python src/run_all.py`). V zápisníku je najľahšie
   nechať bunku spustenú v zlom poradí alebo s medzipamäťou z predchádzajúceho
   pokusu – aj preto sú čísla iba v arteaktoch a ich zhodu overuje skript.
   (O opakoch, ktoré takáto voľná práca spôsobila, pojednáva
   `reports/LIMITATIONS.md`, body L17 a L18.)
2. **Každé číslo má jeden zdroj.** Skripty píšu výsledky do
   `results/statistical_tests/*.json` a `results/tables/*.csv`; dokumenty aj
   prezentácie čítajú iba z nich. Duplikovaný výpočet v zápisníku by vytvoril
   druhý, nekontrolovaný zdroj čísel.
3. **Deterministickosť je testovaná, nie sľúbená.** `src/s07_validation.py`
   kontroluje, že uložené zhluky vzniknú iba z chemických znakov
   (`reprodukcia_zhlukov`, ARI = 1,00) a že každé číslo v prezentáciách
   existuje vo výsledkoch. Takáto kontrola sa dá robiť len nad skriptami.

## Kde bol exploratórny výskum

Prieskum dát pred definitívnym návrhom analýzy prebehol mimo tento repozitár
v staršom adresári `../project_analysis/` (`eda.ipynb`, `metrics.json`,
`figures/`). Je to **stará, neprepočítavaná verzia** – slúži len ako dôkaz, že
pôvodné dáta boli pozmenené (ich SHA-256 `c99cf4d2…` je v `data/original/DATA_SOURCE.md`).

Dôvody, prečo staré zápisníky neprebrat:

- počítali s 3-stupňovým delením kvality (3–4 / 5–6 / 7–8); finálna analýza
  používa 4-stupňové delenie zdôvodnené permutačnými testmi hraníc;
- `metrics.json` obsahuje položku `baseline_R2 = 0,4056`, čo bola v skutočnosti
  skóre modelu Random Forest, nie referencia – nová verzia má referenciu
  správne (`referencia_konstanta_R2 = −0,0012`, `results/statistical_tests/marketing.json`);
- staré počty testov (`mcar_tests_n = 38`) nezodpovedajú súčasnému auditu
  (`mcar_tests_n = 23`, `results/statistical_tests/audit.json`).

## Ak chcete exploráciu robiť v zápisníku

Vytvorte si vlastný `.ipynb` v tomto adresári a **nepísajte doň žiadne čísla,
ktoré idú do obhajoby** – namiesto toho importujte hotové výsledky:

```python
import json, sys
sys.path.insert(0, "../src")
import wine_config as vz

Q = json.load(open(vz.TESTS / "quality_groups.json", encoding="utf-8"))
print(Q["supported_boundaries"])          # hranice, ktoré dáta skutočne podporujú
```

Zápisníky, ktoré by niečo prepisovali do `results/` alebo `data/`, sa nesmú
dostať do verzie – linka na to je nastavená iba v skriptoch.
