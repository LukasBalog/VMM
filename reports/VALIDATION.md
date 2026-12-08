# Validácia projektu

Generuje ju `src/s07_validation.py`; po akejkoľvek zmene ju stačí spustiť znova: `python -u src/s07_validation.py`. Skript nič nedopĺňa odhadom – overuje iba zhodu medzi tým, čo je napísané, a tým, čo leží na disku. Strojovo čitateľná verzia je `results/statistical_tests/validation.json`.

| # | kontrola | čo overuje | stav | nameraný stav |
|--:|---|---|:--:|---|
| 1 | `original_subor` | Zostali pôvodné dáta nedotknuté a zdokumentované? | **OK** | SHA-256 c99cf4d2598094a4… (84,185 b) sedí s audit.json aj s DATA_SOURCE.md; adresár obsahuje len originál + popis zdroja |
| 2 | `inventar` | Existujú všetky deklarované výstupy? | **OK** | 32 kľúčových súborov existuje a nie sú prázdne; spolu 45 tabuliek, 33 PNG + 33 PDF figúr, 7 JSON výsledkov |
| 3 | `manifest_figur` | Je každá vygenerovaná figura zdokumentovaná a na disku? | **OK** | 33 záznamov manifestu; všetky majú PNG aj PDF na disku, každá figúra má tvrdenie, výskumnú otázku aj čísla; žiadna osamotená figura |
| 4 | `velkost_suborov` | Nebránia repozitáru veľké alebo odpadové súbory? | **OK** | najväčší súbor v projekte 3.44 MB (hranica pre push je 4 MB na súbory, ktoré idú do verzie); originál CSV {vz.DATA_ORIGINAL.stat().st_size/1e6:.2f} MB sa do repozitára nedostane, lebo ho uchováva upstream zdroj; dočasné kontrolné súbory na disku (sú v .gitignore, zmazať pred odovzdaním): 20 |
| 5 | `kvalita_mimo_zhlukovania` | Nevstúpila kvalita (alebo jej derivát) do vstupov neřízeného modelu? | **OK** | imputations_chem.npz má tvar (10, 1599, 11) a 11 chemických znakov, z toho 6 log1p; 'znaky' v clustering.json je tá istá množina; kvalita nie je ani v jednej z týchto množenín |
| 6 | `reprodukcia_zhlukov` | Dajú sa zhluky získať iba z chemických znakov (bez kvality)? | **OK** | KMeans(k=2, n_init=50, seed=42) na matici (1599, 11) bez kvality => ARI 1.0000 a presná zhoda 100.0% s uloženými labelmi; kvalita na reprodukciu riešenia netreba |
| 7 | `staticka_kontrola_s05` | Obsahuje kód zhlukovania prístup ku kvalite mimo dokumentovaného vylúčenia? | **OK** | 17 funkcií na ceste k modelu neobsahuje token quality/skupina_kvality; mená kvality sa v súbore vyskytujú len vo FORBIDDEN množine, v assert_no_quality() a vo fáze kvalita_po_zhlukovani (až po fitovaní) |
| 8 | `provenience_faktov` | Pochádza každé číslo registrované v prezentácii z výsledkov? | **OK** | 135 faktov v presentation_facts.json – všetky sa vyskytujú v JSON výsledkoch alebo v tabuľkách pri rovnakom zaokrúhlení |
| 9 | `cisla_formalna_pptx` | Je každé štatistické číslo na snímkach podložené výsledkom? | **OK** | 102 číselných tokenov na 24 snímkach, všetky nájdené vo výsledkoch (po výnimkách: roky, metodické konštanty, počty ≤ 40) |
| 10 | `cisla_interaktivny_html` | Je každé štatistické číslo v interaktívnej prezentácii podložené? | **OK** | 159 číselných tokenov, všetky reprodukovateľné z výsledkov |
| 11 | `zhoda_tabuliek` | Súhlasia CSV tabuľky s JSON výsledkami a s dátami? | **OK** | 9 nezávislých porovnaní, všetky zhodné |
| 12 | `dokumenty` | Sú dokumenty kompletné, bez placeholderov a bez zlomených znakov? | **OK** | 10 dokumentov, 144,973 znakov, žiadne placeholdery ani znaky mimo slovenčiny |
| 13 | `pocet_snimok` | Obsahujú PDF exporty rovnaký počet snímok ako editovateľné zdroje a chodí interaktívna verzia offline? | **OK** | formálna: 24 snímok v PPTX = 24 strán v PDF; interaktívna: 21 snímok v HTML = 21 strán v PDF; externé prostriedky (src=) v HTML: 0 – obrázky sú lokálne, písma sú systémové, hlasovanie je sms: URI |
| 14 | `readme_reprodukcia` | Dá sa projekt reprodukovať podľa README? | **OK** | README (16,717 znakov) menuje všetkých 13 skriptov, run_all.py volá fázy v poradí, requirements.txt pokrýva všetky knižnice |
| 15 | `stav_git` | Je repozitár inicializovaný, synchronizovaný a súkromný? | **WARN** | zatial nie je `git init` – zakladá sa po tejto validácii |

## Detaily, ktoré stoja za čítanie

### `original_subor` – OK
- **sha256**: "c99cf4d2598094a42d6d0808958c4f3ae7c4cffa2801d43bedbe08296f48ce8b"
- **bajty**: 84185

### `manifest_figur` – OK
- **záznamov**: 33

### `velkost_suborov` – OK
- **odpad**: ["contact_c.png", "contact_c1.png", "contact_c2.png", "contact_ca.png", "contact_cb.png", "contact_fix.png", "contact_g.png", "contact_m.png", "contact_p1.png", "contact_p2.png", "contact_p3.png", "contact_p4.png", "contact_w.png", "out_runall.log", "out_runall2.log", "out_runall3.log", "out_s04_final.log", "out_s04_legend.log", "out_s04_rerun.log", "out_s04_text.log"]

### `kvalita_mimo_zhlukovania` – OK
- **stĺpce**: ["fixedAcidity", "volatileAcidity", "citricAcid", "residualSugar", "chlorides", "freeSulfurDioxide", "totalSulfurDioxide", "density", "pH", "sulphates", "alcohol"]
- **tvar_matica**: [10, 1599, 11]

### `reprodukcia_zhlukov` – OK
- **ari**: 1.0
- **zhoda**: 1.0

### `staticka_kontrola_s05` – OK
- **kontrolované_funkcie**: 17
- **výnimka**: "assert_no_quality() musí mená poznať, aby ich vylúčila"

### `provenience_faktov` – OK
- **počet**: 135

### `cisla_formalna_pptx` – OK
- **tokeny**: 102

### `cisla_interaktivny_html` – OK
- **tokeny**: 159

### `zhoda_tabuliek` – OK
- **porovnania**: [{"porovnanie": "cluster_quality.csv vs clustering.json (podiel VYSOKA %)", "status": "OK", "detail": "2 hodnôt, max. odchýlka 0 (prah 0.001)"}, {"porovnanie": "cluster_quality.csv vs crosstab (všetky 4 skupiny)", "status": "OK", "detail": "8 hodnôt, max. odchýlka 0 (prah 0.001)"}, {"porovnanie": "podporené hranice CSV vs JSON", "status": "OK", "detail": "CSV ['4 vs 5', '5 vs 6', '6 vs 7'] vs JSON ['4 vs 5', '5 vs 6', '6 vs 7']"}, {"porovnanie": "marketing_recommendations.csv vs marketing.json", "status": "OK", "detail": "6 doporučení, ID aj status_dôkazu zhodné"}, {"porovnanie": "marketing_archetypes.csv vs marketing.json (n, podiel VYSOKA %)", "status": "OK", "detail": "6 hodnôt, max. odchýlka 0 (prah 0.001)"}, {"porovnanie": "wine_style_interpretation.csv vs wine_style.json", "status": "OK", "detail": "2 zhlukov interpretovaných; podiel suchých vo zhlukoch [np.float64(96.2), np.float6 ...

### `dokumenty` – OK
- **dokumenty**: {"README.md": 12509, "FINAL_REPORT.md": 19613, "notebooks/README.md": 1936, "reports/LIMITATIONS.md": 21307, "reports/MARKETING_ANALYSIS.md": 14384, "reports/PROJECT_AUDIT.md": 6968, "reports/STATISTICAL_REPORT.md": 39095, "reports/WINE_STYLE_INTERPRETATION.md": 10266, "presentations/formal/DEFENSE_SCRIPT.md": 9985, "presentations/interactive/ACTIVITY_INSTRUCTIONS.md": 8910}

### `pocet_snimok` – OK
- **formálna**: [24, 24]
- **interaktívna**: [21, 21]

### `readme_reprodukcia` – OK
- **skripty**: ["build_presentation_formal.py", "contact_sheet.py", "palette_check.py", "run_all.py", "s01_audit.py", "s02_preprocess.py", "s03_quality_groups.py", "s04_marketing.py", "s05_clustering.py", "s06_wine_style.py", "s07_validation.py", "wine_config.py", "wine_viz.py"]

## Záver

**14 / 15** kontrol prešlo. Žiadna kontrola nezlyhala. Varovania (nie sú chybou, vyžadujú rozhodnutie): stav_git.
