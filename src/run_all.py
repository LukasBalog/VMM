"""Run all – jeden príkaz, celá analýza od surových dát po výsledky.

Použitie:
    python src/run_all.py                  # všetko (s01 … s07)
    python src/run_all.py s02 s04          # len vybrané fázy (v tomto poradí)
    python src/run_all.py --from s03       # od fázy s03 ďalej

Poradie je pevné (každá fáza číta výstupy predchádzajúcej). Skript netlačí
žiadne čísla „naslepo“ – všetky výsledky vznikajú v jednotlivých fázach.
"""

from __future__ import annotations

import importlib
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

FAZY = [
    ("s01_audit", "audit dát, chýbajúce hodnoty, logické kontroly, distribúcia kvality"),
    ("s02_preprocess", "transformácie, MICE imputácia, citlivosti, analytické matice"),
    ("s03_quality_groups", "členenie kvality, testy, veľkosti účinku, MANOVA, post-hoc"),
    ("s04_marketing", "asociácie, ordinálna regresia, predikčná dôležitosť, odporúčania"),
    ("s05_clustering", "neřízené zhlukovanie (bez kvality), stabilita, profily"),
    ("s06_wine_style", "interpretácia zhlukov ako vínnych štýlov podľa kritérií EÚ"),
    ("s07_validation", "kontrola súladu výstupov, kompletnosti súborov a obmedzení"),
]


def main(argv: list[str]) -> int:
    args = list(argv[1:])
    def matches(name: str, pat: str) -> bool:
        """dovoľuje plný aj skrátený názov fázy (s02 == s02_preprocess)."""
        return name == pat or name.split("_")[0] == pat

    if "--from" in args:
        i = args.index("--from")
        idx = next(k for k, (n, _) in enumerate(FAZY) if matches(n, args[i + 1]))
        run = FAZY[idx:]
    elif args:
        run = [(n, d) for n, d in FAZY if any(matches(n, a) for a in args)]
        unknown = [a for a in args if not any(matches(n, a) for n, _ in FAZY)]
        if unknown:
            print(f"neznáme fázy: {unknown}")
            print("dostupné:", ", ".join(n for n, _ in FAZY))
            return 2
    else:
        run = FAZY

    print("=" * 78)
    print("VMM – červené víno: reprodukovateľné spustenie analýzy")
    print("fázy:", ", ".join(n for n, _ in run))
    print("=" * 78)
    t0 = time.time()
    failures = []
    for name, desc in run:
        print(f"\n### {name} – {desc}")
        t = time.time()
        try:
            mod = importlib.import_module(name)
            mod.main()
        except Exception as exc:                      # noqa: BLE001
            failures.append((name, repr(exc)))
            print(f"  !! ZLYHANIE {name}: {exc!r}")
            import traceback
            traceback.print_exc()
            break
        print(f"  [{name} hotovo za {time.time() - t:.1f} s]")
    print("\n" + "=" * 78)
    print(f"celkový čas {time.time() - t0:.1f} s; "
          f"{'všetky fázy prebehli' if not failures else 'ZLYHANIA: ' + str(failures)}")
    print("=" * 78)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
