# Skript obhajoby – formálna prezentácia

> Automaticky vygenerované zo poznámok v `VMM_obhajoba_formalna.pptx`
> (spustiť `python src/build_presentation_formal.py`).
> Každé číslo na slajde pochádza z `results/`; súbor
> `presentation_facts.json` je kontrolný zoznam, ktorý overuje
> `src/s07_validation.py`.

## 1. Titul

Dobrý deň. Predstavím analýzu kvality červeného vína. Projekt stojí na troch rozhodnutiach, ktoré nie sú názor, ale výsledok testu. Prvé: prahy kvality som nededikoval z literatúry – každú susednú hranicu som testoval permutačným testom. Druhé: zhlukovanie vzniklo bez znalosti kvality, kvalitu som pozrel až potom. Tretie: každé marketingové odporúčanie má pri sebe číslo a zároveň vedľa seba napísané, čo to číslo nie je. Ak sa chcete na niečo pýtať metodicky, najcitlivejšie sú časti 2 a 7.

## 2. Agenda

Ktorá z týchto deviatich častí je pre obhajobu najdôležitejšia? Časť 3, lebo práve tam sa rozhoduje, či projekt používa tri alebo štyri skupiny kvality – a to sa nedalo rozhodnúť názorom, len testom. Druhá najdôležitejšia je časť 7, kde je pravidlo „kvalita nesmie vstúpiť do zhlukovania“ a kde tiež ukážem, že indexy sa na počte zhlukov nezhodujú. Začnime dátami.

## 3. Dáta

Dôležité hneď na začiatku: kvalita tu nie je množstvo predaných fliaš ani ochota zaplatiť. Je to senzorické skóre hodnotiaceho panelu, ktoré nadobúda iba šesť hodnôt 3 až 8. Až 82,5 percent vzoriek leží v dvoch prostredných stupňoch 5 a 6 – presne preto je kľúčové, či sa majú spojiť alebo nie. Hash vstupného súboru je v DATA_SOURCE.md, aby bola dáta sledovateľná.

## 4. Audit dát

Sentinel pH = −1 nie je chybné meranie, je to chýbajúca hodnota, ktorú nikto neoznačil. Bez jej odstránenia by priemer pH vyšiel 2,777 so smerodajnou odchýlkou 1,43, čo je fyzikálne nemožné – po vyčistení máme 3,313 so SD 0,155. Testy MCAR ukazujú, že chýbanie je prakticky náhodné, preto je viacnásobná imputácia správna lina a nie úplné vynechanie riadkov. Duplicity som nemažal – namiesto toho GroupKFold zabrání, aby duplicated víno uniklo do testovacej časti.

## 5. Metodika

Tri roviny nie sú kozmetické rozhodnutie. Univarivačné testy robím na pozorovaných hodnotách, aby imputácia nemohla vytvoriť efekt, ktorý v dátach nie je. Multivariačné analýzy potrebujú kompletnú maticu, tam ide MICE. Tretia rovina je nejistota: desať imputácií, Rubin pooling, Barnard–Rubin stupne voľnosti. A pravidlo pre zhlukovanie je programový kontrol, nie prehlásenie – kto spochybní, že som kvalitu nepoužil, môže spustiť s07.

## 6. Hranice kvality

Toto je metodologické jadro práce. Namiesto „použijeme tri skupiny, lebo to robia iní“ som otestoval každú susednú hranicu: multivariačná vzdialenosť ťažisk susedných stupňov a permutačný test. Tri hranice vyšli podporené, dve nie – nie preto, že by neexistovali, ale preto, že na stupňoch 3 a 8 je 10 a 18 vzoriek. Výsledkom je štvorstupňové členenie: nízka 3–4, stredne nízka 5, stredne vysoká 6, vysoká 7–8.

## 7. Porovnanie členení

Tu je pastička, do ktorej je ľahké spadnúť: G6 má najvyššie celkové η², takže keby som vyberal podľa η², zvolím šesť skupín – a s nimi aj dve nepodložené hranice. Preto delím η² počtom hraníc a počítam chýbajúce a zbytočné hranice osobitne. G4 je jediné členenie s čistým súladom. Zároveň je to jediné členenie, kde má najmenšia skupina aspoň 63 vzoriek.

## 8. Rozdiely medzi skupinami

Alkohol má ε² 0,258, čo je veľkosť účinku „stredná až veľká“; prchavé kyseliny 0,147 a sírany 0,142. Zvyškový cukor má ε² 0,002 a q = 0,103, teda nie je signifikantný ani na hladine 0,05 – a to je z marketingového hľadiska to najzaujímavejšie zistenie celej kapitoly. Levene test bol signifikantný takmer všade, preto Kruskal–Wallis a Welchova ANOVA, nie klasická ANOVA.

## 9. Tvar rozdelenia

Violinové grafy sú tu preto, aby bolo vidieť, že rozdiel nie je len posun priemeru – posúva sa celé rozdelenie, a medzitylové prekrývanie je veľké. To znamená, že zhluk ani skupina nie je etiketa pre jednotlivé víno. Medián prchavých kyselín klesá z 0,68 na 0,37 g/L, čo je 46 percentuálne zníženie; prchavé kyseliny sú pritom v enológii ukazovateľ octového defektu.

## 10. MANOVA

MANOVA potvrdzuje, že rozdiel nie je dielom jedného „vyhovujúceho“ znaku – líši sa celá jedenásťrozmerná charakteristika. Permutačný test som pridal dodatočne, lebo predpoklady MANOVA tu úplne nesedia. Biplot zároveň ukazuje, že v rovine PC1 a PC2 sa skupiny takmer prekrývajú: kvalita nie je hlavná os premenlivosti dát. Toto si pamätajte pri zhlukovaní – tam kvalita nesmie vôbec vstúpiť.

## 11. Konsenzus metód

Kľúčová veta celej prezentácie: „dôležitý znak“ nie je jedna hodnota, ale otázka po vrstve dôkazu. Osobitne uvádzam asociáciu, adjustovanú asociáciu a predikčnú dôležitosť – model totiž môže znak používať len ako zástupcu iného (proxy). Zhoda štyroch metód je Kendallovo W 0,853, čo je silná zhoda, a prvá trojica je v všetkých metódach tá istá. Zvyškový cukor a pH nie sú v prvej štvorici ani raz.

## 12. Ordinálny model

Čítanie: pri zvýšení alkoholu o jednu smerodajnú odchýlku rastá šanca na vyšší stupeň kvality 2,43-násobne, a to po kontrole ostatných desiatich znakov. Intervaly sú mierne širšie, než by bol samotný odhad – je to dôsledok MICE, ktorý do výsledku rozkladá nejistotu imputácie. To nie je slabina, to je férovosť. Preklady na zdravie ani na chuť zákazníka z tohto čísla robiť nemôžem.

## 13. Kontrola proporcionality

Ordinálny model predpokladá, že jeden koeficient platí pre všetky kumulatívne rezy. Overenie robím tak, že oba rezy odhadnem samostatne a porovnám koeficienty. Pre alkohol – teda znak, podľa ktorého sa rozhoduje – rozdiel 0,36 signifikantný nie je (p = 0,127), takže pre ňho jeden koeficient stačí. Opak je pravdou pri celkových SO₂, netekavých kyselinách, cukre a pH: tam rezy sedia inak, a preto ich koeficienty nevykladám ako jednotné pravidlo. Presne toto je poistka, ktorú skúšajúci očakávajú – nie tvrdenie, že všetko sedí.

## 14. Predikcia a SHAP

R² 0,41 je pre túto úlohu bežný dobrý výsledok. Zároveň to znamená, že 59 percent rozptylu v dátach nie je – odroda, ročník, technológia, subjektivita panelu. Toto číslo preto neslúži na chválu modelu, ale na opodstatnenie odporúčania č. 6: príbeh a kontext nie sú kozmetika, lebo chémia sama kvalitu neurčuje. Referenčná konštanta je pri R² −0,001, nie 0,41 – predchádzajúca verzia projektu mala v tomto značnú chybu, ktorú som opravil.

## 15. Odporúčania

Toto je tabuľka, ktorá spája analýzu s marketingom. Stĺpec status dôkazu nie je dekorácia: N1 až N3 majú za sebou asociáciu aj predikciu, N4 je silný nulový nález (cukor), N6 je hypotéza odvodená z obmedzenia modelu. Každé odporúčanie má v tabuľke aj stĺpec „čo nie je podložené“ – ak sa ma ktokoľvek opýta, ktoré číslo drží ktoré tvrdenie, ukážem tento riadok.

## 16. Pozicionovanie

Mapa portfólia je vlastne tabuľka podielov v kvartiloch dvoch znakov. Užitočná je preto, že ukazuje, lepšie víno nie je o jednej premennej – je to roh dvoch. A zároveň je v celej mape cukor takmer konštantný, teda nie je to os, na ktorej by sa dalo súťažiť. Tvrdenie je asociácia v dátach, nie návod, ako víno „vylepšiť“.

## 17. Modelová šanca

Toto je jediné číslo, ktoré by som v marketingovej komunikácii použil – a aj tak s podmienkou „podľa modelu“. Nie je to tvrdenie, že priliatie alkoholu zvýši kvalitu; je to opis asociacie za fixných ostatných znakov. Presne toto rozlíšenie – asociácia, predikcia, kauzalita – je vec, ktorú obhajoba očakáva najčastejšie.

## 18. Voľba k

Voľba počtu zhlukov je konsenzus piatich kritérií, nie jedno maximum – a fér je povedať aj to, že sa nezhodujú: silhouette ukazuje 2, Davies–Bouldin 8, elbow 5, gap 1. Najväčšie silhouette je len 0,194, teda štruktúra je slabá – dáta sú skôr kontinuum. Preto nevybíjam k, ktoré najkrajšie vyzerá, ale konzervatívne k = 2, a zároveň ukážem citlivosť na iné k. Kvalita vo všetkom tomto nebola – overené assert_no_quality() a statickou kontrolou zdrojáku.

## 19. Citlivosť na k

Citlivosť na voľbu k nie je niečo, čo sa v práci skrýva – je to samostatný obrázok. ARI s referenčným riešením je pri k = 2 0,93, pri k = 3 0,87, pri k = 4 0,84, teda väčšie k je menej stabilné. Vzťah ku kvalite ostáva aj pri vyšších k (Cramérovo V 0,29, 0,24, 0,19). Hlavné zistenie teda nie je artifact mojej voľby.

## 20. Profily a stabilita

Bežná námietka: zhlukovanie je subjektívne, iné semienko dá iný výsledok. Preto stabilita: sto bootstrapov, desať imputácií, štyri metódy. ARI drží okolo 0,9 – rozdelenie nie je náhoda. Zároveň je fér povedať, že GMM s plnou kovariančnou maticou dáva ARI len 0,05, teda riešenie nie je jednoznačné v zmysle „toto je jediná správna metóda“ – je robustné v zmysle „K-Means, Ward aj viazané GMM súhlasia“.

## 21. Kvalita po zhlukovaní

Pointa fázy 4: zhlukovanie bez kvality našlo skupiny, ktoré sa podľa kvality líšia – a kvalita pritom nebola vstupom. To je dôkaz, že rozdelenie je reálne, nie artifact. Zároveň Cramérovo V 0,286 hovorí, že zhluk rozhodne nie je proxy na kvalitu: aj v lepšom zhluku sú tri štvrťiny vzoriek mimo najvyššej skupiny.

## 22. Vínny štýl

Tu je najväčšie pokušenie celej práce – pomenovať zlupek „polosladký“. Nerobím to z troch dôvodov: prah 45 gramov na liter nie je v dátach dosiahnutý ani raz, celkové kyseliny mám iba aproximované a chýba glycerol, extrakt a senzorika, ktoré pri vnímanej sladkosti rozhodujú. Štýl teda popisujem slovom „profil“ s odkazom na konkrétnu právnu normu. A biele vína v dátach nie sú vôbec.

## 23. Obmedzenia

Každé obmedzenie má v súbore LIMITATIONS.md svoju položku, dôsledok a zvyškové riziko. Dve z nich som našiel až počas behu: krehkosť imputácie cukru a chybu expm1, ktorá produkovala cukor v miliónoch gramov na liter. Oprava tohto orezu zmenila multivariačné η² pre skupiny z 0,0304 na 0,0550 – kvalitatívne závery zostali, čísla nie. Priznať to je poctivý postup, nie priznanie slabosti.

## 24. Závery

Záver: štyri vety, ktoré sú zároveň odpoveďou na otázku „čo je výsledkom“. Ku každej existuje číslo a každá sa dá vystopovať k súboru v adresári results. Ak zostáva najčastejšia pochybnosť – prečo štyri a nie tri skupiny – odpoveď je na slajdoch 6 a 7: dve hranice proste podložené nie sú a štvorstupňové členenie je jediné, ktoré nemá chybajúcu ani zbytočnú hranicu. Ďakujem, príjmem otázky.
