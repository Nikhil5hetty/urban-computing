# Data-quality report

**I5 PASS** · 93.36% (11,737,921 of 12,572,673 arrivals)

Operating days 2026-09-12 through 2026-12-11 (inclusive). Punctual means strictly less than 3 minutes late. I5 uses the preregistered interval [80%, 99%]. It counts regular, stopping train arrivals with REAL status and both planned and actual arrival times. It excludes cancellations and arrivals whose planned or actual arrival falls in the ambiguous DST hour. A cancellation has no observed delay for I5. In SRQ3 it counts as a missed connection under D-023.

Product, anomaly and DST counts cover all stop-event rows in the study period. Timestamp anomaly counts compare available timestamps, including forecasts.

Arrival-status shares cover rows with a planned arrival across all products. The list of operators below 50% REAL coverage applies the study product, additional-trip and pass-through filters.

Stop-event rows without a planned arrival: 13,036,478.

Blank arrival statuses are recovered from the matching local CSVs.

## Cumulative filters

| Filter | Before | After |
| --- | --- | --- |
| period | 218757943 | 218757943 |
| scope_products | 218757943 | 16132133 |
| exclude_additional_trips | 16132133 | 15983251 |
| exclude_pass_through | 15983251 | 15976956 |
| has_arrival | 15976956 | 14584379 |
| keep_status | 14584379 | 12573441 |
| measurable_real_arrival | 12573441 | 12572673 |

## Product counts

| PRODUKT_ID | VERKEHRSMITTEL_TEXT | Rows |
| --- | --- | --- |
|  | EC | 15 |
|  | EXT | 3 |
|  | IC | 46 |
|  | IR | 54 |
|  | R | 66 |
|  | RE | 29 |
|  | S | 198 |
|  | SN | 13 |
|  | TER | 28 |
| BUS | B | 2506299 |
| BUS | BN | 4208 |
| Bus | - | 118056 |
| Bus | B | 177020666 |
| Bus | BN | 528999 |
| Bus | BUS | 5747 |
| Bus | Bus | 59011 |
| Bus | CAR | 6123 |
| Bus | EV | 84590 |
| Bus | EV1 | 2880 |
| Bus | EXB | 120 |
| Bus | NFB | 572 |
| Bus | R | 2632 |
| Metro | M | 406383 |
| Schiff | BAT | 67886 |
| Tram | B | 118 |
| Tram | T | 21678909 |
| Zahnradbahn | CC | 132159 |
| Zug |  | 43 |
| Zug | AG | 244 |
| Zug | ATZ | 23748 |
| Zug | D | 1208 |
| Zug | EC | 64950 |
| Zug | EN | 539 |
| Zug | ES | 303 |
| Zug | EXT | 3843 |
| Zug | FLX | 1626 |
| Zug | IC | 321423 |
| Zug | ICE | 71048 |
| Zug | IR | 777507 |
| Zug | NJ | 16335 |
| Zug | PE | 115076 |
| Zug | R | 3235943 |
| Zug | RB | 128806 |
| Zug | RE | 1015277 |
| Zug | RJ | 3067 |
| Zug | RJX | 37463 |
| Zug | S | 9924321 |
| Zug | SN | 55274 |
| Zug | TER | 294281 |
| Zug | TGV | 36494 |
| Zug | ZUG | 3314 |

## Arrival status by operator and product

| Operator | Product | Status | Rows | Share |
| --- | --- | --- | --- | --- |
| AAGL | Bus | (empty) | 0 | 0.00% |
| AAGL | Bus | ESTIMATED | 0 | 0.00% |
| AAGL | Bus | FORECAST | 0 | 0.00% |
| AAGL | Bus | PROGNOSE | 110659 | 8.52% |
| AAGL | Bus | REAL | 1188138 | 91.48% |
| AAGL | Bus | UNBEKANNT | 4 | 0.00% |
| AAGL | Bus | UNKNOWN | 0 | 0.00% |
| AAGR | Bus | (empty) | 0 | 0.00% |
| AAGR | Bus | ESTIMATED | 0 | 0.00% |
| AAGR | Bus | FORECAST | 0 | 0.00% |
| AAGR | Bus | GESCHAETZT | 6237 | 0.59% |
| AAGR | Bus | PROGNOSE | 25679 | 2.45% |
| AAGR | Bus | REAL | 1007803 | 96.09% |
| AAGR | Bus | UNBEKANNT | 9105 | 0.87% |
| AAGR | Bus | UNKNOWN | 0 | 0.00% |
| AAGS | Bus | (empty) | 0 | 0.00% |
| AAGS | Bus | ESTIMATED | 0 | 0.00% |
| AAGS | Bus | FORECAST | 0 | 0.00% |
| AAGS | Bus | GESCHAETZT | 34 | 0.00% |
| AAGS | Bus | PROGNOSE | 42784 | 3.06% |
| AAGS | Bus | REAL | 1357589 | 96.94% |
| AAGS | Bus | UNKNOWN | 0 | 0.00% |
| AAGU | Bus | (empty) | 0 | 0.00% |
| AAGU | Bus | ESTIMATED | 0 | 0.00% |
| AAGU | Bus | FORECAST | 0 | 0.00% |
| AAGU | Bus | GESCHAETZT | 4184 | 0.52% |
| AAGU | Bus | PROGNOSE | 14868 | 1.85% |
| AAGU | Bus | REAL | 781870 | 97.39% |
| AAGU | Bus | UNBEKANNT | 1920 | 0.24% |
| AAGU | Bus | UNKNOWN | 0 | 0.00% |
| AB Auto | Bus | (empty) | 0 | 0.00% |
| AB Auto | Bus | ESTIMATED | 0 | 0.00% |
| AB Auto | Bus | FORECAST | 0 | 0.00% |
| AB Auto | Bus | PROGNOSE | 1130 | 14.12% |
| AB Auto | Bus | REAL | 6859 | 85.74% |
| AB Auto | Bus | UNBEKANNT | 11 | 0.14% |
| AB Auto | Bus | UNKNOWN | 0 | 0.00% |
| AB-EV | Bus | (empty) | 0 | 0.00% |
| AB-EV | Bus | ESTIMATED | 0 | 0.00% |
| AB-EV | Bus | FORECAST | 0 | 0.00% |
| AB-EV | Bus | REAL | 90 | 22.50% |
| AB-EV | Bus | UNBEKANNT | 310 | 77.50% |
| AB-EV | Bus | UNKNOWN | 0 | 0.00% |
| AB-ab | Zug | (empty) | 0 | 0.00% |
| AB-ab | Zug | ESTIMATED | 0 | 0.00% |
| AB-ab | Zug | FORECAST | 0 | 0.00% |
| AB-ab | Zug | PROGNOSE | 2917 | 0.68% |
| AB-ab | Zug | REAL | 415047 | 96.73% |
| AB-ab | Zug | UNBEKANNT | 11109 | 2.59% |
| AB-ab | Zug | UNKNOWN | 0 | 0.00% |
| ABF | Bus | (empty) | 0 | 0.00% |
| ABF | Bus | ESTIMATED | 0 | 0.00% |
| ABF | Bus | FORECAST | 0 | 0.00% |
| ABF | Bus | PROGNOSE | 9504 | 7.71% |
| ABF | Bus | REAL | 113753 | 92.29% |
| ABF | Bus | UNKNOWN | 0 | 0.00% |
| ABl | Bus | (empty) | 0 | 0.00% |
| ABl | Bus | ESTIMATED | 0 | 0.00% |
| ABl | Bus | FORECAST | 0 | 0.00% |
| ABl | Bus | GESCHAETZT | 4145 | 2.00% |
| ABl | Bus | PROGNOSE | 8696 | 4.20% |
| ABl | Bus | REAL | 194326 | 93.80% |
| ABl | Bus | UNKNOWN | 0 | 0.00% |
| AFA | Bus | (empty) | 0 | 0.00% |
| AFA | Bus | ESTIMATED | 0 | 0.00% |
| AFA | Bus | FORECAST | 0 | 0.00% |
| AFA | Bus | PROGNOSE | 9778 | 4.03% |
| AFA | Bus | REAL | 232651 | 95.97% |
| AFA | Bus | UNKNOWN | 0 | 0.00% |
| AMSA | Bus | (empty) | 0 | 0.00% |
| AMSA | Bus | ESTIMATED | 0 | 0.00% |
| AMSA | Bus | FORECAST | 0 | 0.00% |
| AMSA | Bus | GESCHAETZT | 20426 | 3.29% |
| AMSA | Bus | PROGNOSE | 7813 | 1.26% |
| AMSA | Bus | REAL | 592806 | 95.45% |
| AMSA | Bus | UNKNOWN | 0 | 0.00% |
| ARAG | Bus | (empty) | 0 | 0.00% |
| ARAG | Bus | ESTIMATED | 0 | 0.00% |
| ARAG | Bus | FORECAST | 0 | 0.00% |
| ARAG | Bus | GESCHAETZT | 2391 | 0.39% |
| ARAG | Bus | PROGNOSE | 14134 | 2.28% |
| ARAG | Bus | REAL | 601099 | 97.14% |
| ARAG | Bus | UNBEKANNT | 1193 | 0.19% |
| ARAG | Bus | UNKNOWN | 0 | 0.00% |
| ARL | Bus | (empty) | 0 | 0.00% |
| ARL | Bus | ESTIMATED | 0 | 0.00% |
| ARL | Bus | FORECAST | 0 | 0.00% |
| ARL | Bus | GESCHAETZT | 9892 | 2.57% |
| ARL | Bus | PROGNOSE | 1836 | 0.48% |
| ARL | Bus | REAL | 373352 | 96.95% |
| ARL | Bus | UNKNOWN | 0 | 0.00% |
| AS | Bus | (empty) | 0 | 0.00% |
| AS | Bus | ESTIMATED | 0 | 0.00% |
| AS | Bus | FORECAST | 0 | 0.00% |
| AS | Bus | PROGNOSE | 11617 | 11.84% |
| AS | Bus | REAL | 86519 | 88.16% |
| AS | Bus | UNBEKANNT | 2 | 0.00% |
| AS | Bus | UNKNOWN | 0 | 0.00% |
| ASL | Bus | (empty) | 0 | 0.00% |
| ASL | Bus | ESTIMATED | 0 | 0.00% |
| ASL | Bus | FORECAST | 0 | 0.00% |
| ASL | Bus | PROGNOSE | 349 | 10.54% |
| ASL | Bus | REAL | 2486 | 75.11% |
| ASL | Bus | UNBEKANNT | 475 | 14.35% |
| ASL | Bus | UNKNOWN | 0 | 0.00% |
| ASM Auto | Bus | (empty) | 0 | 0.00% |
| ASM Auto | Bus | ESTIMATED | 0 | 0.00% |
| ASM Auto | Bus | FORECAST | 0 | 0.00% |
| ASM Auto | Bus | GESCHAETZT | 359850 | 40.76% |
| ASM Auto | Bus | PROGNOSE | 10192 | 1.15% |
| ASM Auto | Bus | REAL | 511659 | 57.95% |
| ASM Auto | Bus | UNBEKANNT | 1222 | 0.14% |
| ASM Auto | Bus | UNKNOWN | 0 | 0.00% |
| ASM-bti | Zug | (empty) | 0 | 0.00% |
| ASM-bti | Zug | ESTIMATED | 0 | 0.00% |
| ASM-bti | Zug | FORECAST | 0 | 0.00% |
| ASM-bti | Zug | PROGNOSE | 2656 | 2.28% |
| ASM-bti | Zug | REAL | 112875 | 96.81% |
| ASM-bti | Zug | UNBEKANNT | 1062 | 0.91% |
| ASM-bti | Zug | UNKNOWN | 0 | 0.00% |
| ASM-rvo | Zug | (empty) | 0 | 0.00% |
| ASM-rvo | Zug | ESTIMATED | 0 | 0.00% |
| ASM-rvo | Zug | FORECAST | 0 | 0.00% |
| ASM-rvo | Zug | PROGNOSE | 789 | 1.61% |
| ASM-rvo | Zug | REAL | 48013 | 98.07% |
| ASM-rvo | Zug | UNBEKANNT | 156 | 0.32% |
| ASM-rvo | Zug | UNKNOWN | 0 | 0.00% |
| ASM-snb | Zug | (empty) | 0 | 0.00% |
| ASM-snb | Zug | ESTIMATED | 0 | 0.00% |
| ASM-snb | Zug | FORECAST | 0 | 0.00% |
| ASM-snb | Zug | PROGNOSE | 3164 | 1.91% |
| ASM-snb | Zug | REAL | 161558 | 97.75% |
| ASM-snb | Zug | UNBEKANNT | 563 | 0.34% |
| ASM-snb | Zug | UNKNOWN | 0 | 0.00% |
| AVA-bd | Zug | (empty) | 0 | 0.00% |
| AVA-bd | Zug | ESTIMATED | 0 | 0.00% |
| AVA-bd | Zug | FORECAST | 0 | 0.00% |
| AVA-bd | Zug | PROGNOSE | 878 | 0.37% |
| AVA-bd | Zug | REAL | 233864 | 99.10% |
| AVA-bd | Zug | UNBEKANNT | 1248 | 0.53% |
| AVA-bd | Zug | UNKNOWN | 0 | 0.00% |
| AVA-ltb | Tram | (empty) | 0 | 0.00% |
| AVA-ltb | Tram | ESTIMATED | 0 | 0.00% |
| AVA-ltb | Tram | FORECAST | 0 | 0.00% |
| AVA-ltb | Tram | GESCHAETZT | 457 | 0.13% |
| AVA-ltb | Tram | PROGNOSE | 8191 | 2.27% |
| AVA-ltb | Tram | REAL | 351425 | 97.43% |
| AVA-ltb | Tram | UNBEKANNT | 618 | 0.17% |
| AVA-ltb | Tram | UNKNOWN | 0 | 0.00% |
| AVA-wsb | Zug | (empty) | 0 | 0.00% |
| AVA-wsb | Zug | ESTIMATED | 0 | 0.00% |
| AVA-wsb | Zug | FORECAST | 0 | 0.00% |
| AVA-wsb | Zug | PROGNOSE | 261 | 0.07% |
| AVA-wsb | Zug | REAL | 394405 | 99.85% |
| AVA-wsb | Zug | UNBEKANNT | 333 | 0.08% |
| AVA-wsb | Zug | UNKNOWN | 0 | 0.00% |
| AVA/Autwm | Bus | (empty) | 0 | 0.00% |
| AVA/Autwm | Bus | ESTIMATED | 0 | 0.00% |
| AVA/Autwm | Bus | FORECAST | 0 | 0.00% |
| AVA/Autwm | Bus | GESCHAETZT | 1864 | 1.18% |
| AVA/Autwm | Bus | PROGNOSE | 28352 | 18.02% |
| AVA/Autwm | Bus | REAL | 126776 | 80.57% |
| AVA/Autwm | Bus | UNBEKANNT | 352 | 0.22% |
| AVA/Autwm | Bus | UNKNOWN | 0 | 0.00% |
| AVA/rbz | Bus | (empty) | 0 | 0.00% |
| AVA/rbz | Bus | ESTIMATED | 0 | 0.00% |
| AVA/rbz | Bus | FORECAST | 0 | 0.00% |
| AVA/rbz | Bus | GESCHAETZT | 19534 | 2.27% |
| AVA/rbz | Bus | PROGNOSE | 25652 | 2.98% |
| AVA/rbz | Bus | REAL | 813679 | 94.49% |
| AVA/rbz | Bus | UNBEKANNT | 2305 | 0.27% |
| AVA/rbz | Bus | UNKNOWN | 0 | 0.00% |
| AVJ | Bus | (empty) | 0 | 0.00% |
| AVJ | Bus | ESTIMATED | 0 | 0.00% |
| AVJ | Bus | FORECAST | 0 | 0.00% |
| AVJ | Bus | PROGNOSE | 9004 | 16.31% |
| AVJ | Bus | REAL | 0 | 0.00% |
| AVJ | Bus | UNBEKANNT | 46186 | 83.69% |
| AVJ | Bus | UNKNOWN | 0 | 0.00% |
| AWA | Bus | (empty) | 0 | 0.00% |
| AWA | Bus | ESTIMATED | 0 | 0.00% |
| AWA | Bus | FORECAST | 0 | 0.00% |
| AWA | Bus | PROGNOSE | 7156 | 7.43% |
| AWA | Bus | REAL | 89107 | 92.57% |
| AWA | Bus | UNBEKANNT | 1 | 0.00% |
| AWA | Bus | UNKNOWN | 0 | 0.00% |
| BBA | Bus | (empty) | 0 | 0.00% |
| BBA | Bus | ESTIMATED | 0 | 0.00% |
| BBA | Bus | FORECAST | 0 | 0.00% |
| BBA | Bus | GESCHAETZT | 77518 | 5.35% |
| BBA | Bus | PROGNOSE | 23547 | 1.63% |
| BBA | Bus | REAL | 1342876 | 92.70% |
| BBA | Bus | UNBEKANNT | 4750 | 0.33% |
| BBA | Bus | UNKNOWN | 0 | 0.00% |
| BC-cmBC | Zug | (empty) | 0 | 0.00% |
| BC-cmBC | Zug | ESTIMATED | 0 | 0.00% |
| BC-cmBC | Zug | FORECAST | 0 | 0.00% |
| BC-cmBC | Zug | REAL | 0 | 0.00% |
| BC-cmBC | Zug | UNBEKANNT | 346 | 100.00% |
| BC-cmBC | Zug | UNKNOWN | 0 | 0.00% |
| BGU | Bus | (empty) | 0 | 0.00% |
| BGU | Bus | ESTIMATED | 0 | 0.00% |
| BGU | Bus | FORECAST | 0 | 0.00% |
| BGU | Bus | GESCHAETZT | 12148 | 1.53% |
| BGU | Bus | PROGNOSE | 17433 | 2.20% |
| BGU | Bus | REAL | 759277 | 95.88% |
| BGU | Bus | UNBEKANNT | 3012 | 0.38% |
| BGU | Bus | UNKNOWN | 0 | 0.00% |
| BLAG | BUS | (empty) | 0 | 0.00% |
| BLAG | BUS | ESTIMATED | 0 | 0.00% |
| BLAG | BUS | FORECAST | 0 | 0.00% |
| BLAG | BUS | GESCHAETZT | 612188 | 51.68% |
| BLAG | BUS | PROGNOSE | 305608 | 25.80% |
| BLAG | BUS | REAL | 247877 | 20.93% |
| BLAG | BUS | UNBEKANNT | 18868 | 1.59% |
| BLAG | BUS | UNKNOWN | 0 | 0.00% |
| BLM | Zug | (empty) | 0 | 0.00% |
| BLM | Zug | ESTIMATED | 0 | 0.00% |
| BLM | Zug | FORECAST | 0 | 0.00% |
| BLM | Zug | PROGNOSE | 2 | 0.01% |
| BLM | Zug | REAL | 3058 | 21.52% |
| BLM | Zug | UNBEKANNT | 11148 | 78.46% |
| BLM | Zug | UNKNOWN | 0 | 0.00% |
| BLS-EV | Bus | (empty) | 0 | 0.00% |
| BLS-EV | Bus | ESTIMATED | 0 | 0.00% |
| BLS-EV | Bus | FORECAST | 0 | 0.00% |
| BLS-EV | Bus | PROGNOSE | 51 | 4.16% |
| BLS-EV | Bus | REAL | 1167 | 95.19% |
| BLS-EV | Bus | UNBEKANNT | 8 | 0.65% |
| BLS-EV | Bus | UNKNOWN | 0 | 0.00% |
| BLS-bls |  | (empty) | 0 | 0.00% |
| BLS-bls |  | ESTIMATED | 0 | 0.00% |
| BLS-bls |  | FORECAST | 0 | 0.00% |
| BLS-bls |  | REAL | 0 | 0.00% |
| BLS-bls |  | UNBEKANNT | 51 | 100.00% |
| BLS-bls |  | UNKNOWN | 0 | 0.00% |
| BLS-bls | Zug | (empty) | 0 | 0.00% |
| BLS-bls | Zug | ESTIMATED | 0 | 0.00% |
| BLS-bls | Zug | FORECAST | 0 | 0.00% |
| BLS-bls | Zug | PROGNOSE | 10495 | 0.79% |
| BLS-bls | Zug | REAL | 1282398 | 96.20% |
| BLS-bls | Zug | UNBEKANNT | 40156 | 3.01% |
| BLS-bls | Zug | UNKNOWN | 0 | 0.00% |
| BLT | Bus | (empty) | 0 | 0.00% |
| BLT | Bus | ESTIMATED | 0 | 0.00% |
| BLT | Bus | FORECAST | 0 | 0.00% |
| BLT | Bus | GESCHAETZT | 15122 | 0.62% |
| BLT | Bus | PROGNOSE | 61746 | 2.53% |
| BLT | Bus | REAL | 2359402 | 96.73% |
| BLT | Bus | UNBEKANNT | 2990 | 0.12% |
| BLT | Bus | UNKNOWN | 0 | 0.00% |
| BLT | Tram | (empty) | 0 | 0.00% |
| BLT | Tram | ESTIMATED | 0 | 0.00% |
| BLT | Tram | FORECAST | 0 | 0.00% |
| BLT | Tram | GESCHAETZT | 3240 | 0.21% |
| BLT | Tram | PROGNOSE | 47824 | 3.04% |
| BLT | Tram | REAL | 1522753 | 96.64% |
| BLT | Tram | UNBEKANNT | 1911 | 0.12% |
| BLT | Tram | UNKNOWN | 0 | 0.00% |
| BLWE | Bus | (empty) | 0 | 0.00% |
| BLWE | Bus | ESTIMATED | 0 | 0.00% |
| BLWE | Bus | FORECAST | 0 | 0.00% |
| BLWE | Bus | PROGNOSE | 12113 | 7.86% |
| BLWE | Bus | REAL | 141988 | 92.14% |
| BLWE | Bus | UNKNOWN | 0 | 0.00% |
| BNP | Bus | (empty) | 0 | 0.00% |
| BNP | Bus | ESTIMATED | 0 | 0.00% |
| BNP | Bus | FORECAST | 0 | 0.00% |
| BNP | Bus | GESCHAETZT | 14667 | 3.50% |
| BNP | Bus | PROGNOSE | 88647 | 21.15% |
| BNP | Bus | REAL | 315889 | 75.35% |
| BNP | Bus | UNKNOWN | 0 | 0.00% |
| BOB | Bus | (empty) | 0 | 0.00% |
| BOB | Bus | ESTIMATED | 0 | 0.00% |
| BOB | Bus | FORECAST | 0 | 0.00% |
| BOB | Bus | PROGNOSE | 54 | 79.41% |
| BOB | Bus | REAL | 0 | 0.00% |
| BOB | Bus | UNBEKANNT | 14 | 20.59% |
| BOB | Bus | UNKNOWN | 0 | 0.00% |
| BOB | Zug | (empty) | 0 | 0.00% |
| BOB | Zug | ESTIMATED | 0 | 0.00% |
| BOB | Zug | FORECAST | 0 | 0.00% |
| BOB | Zug | PROGNOSE | 751 | 1.05% |
| BOB | Zug | REAL | 69939 | 98.01% |
| BOB | Zug | UNBEKANNT | 667 | 0.93% |
| BOB | Zug | UNKNOWN | 0 | 0.00% |
| BOB Auto | Bus | (empty) | 0 | 0.00% |
| BOB Auto | Bus | ESTIMATED | 0 | 0.00% |
| BOB Auto | Bus | FORECAST | 0 | 0.00% |
| BOB Auto | Bus | PROGNOSE | 21 | 0.69% |
| BOB Auto | Bus | REAL | 3016 | 99.31% |
| BOB Auto | Bus | UNKNOWN | 0 | 0.00% |
| BOB-spb | Zahnradbahn | (empty) | 0 | 0.00% |
| BOB-spb | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| BOB-spb | Zahnradbahn | FORECAST | 0 | 0.00% |
| BOB-spb | Zahnradbahn | REAL | 0 | 0.00% |
| BOB-spb | Zahnradbahn | UNBEKANNT | 2584 | 100.00% |
| BOB-spb | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| BOGG | Bus | (empty) | 0 | 0.00% |
| BOGG | Bus | ESTIMATED | 0 | 0.00% |
| BOGG | Bus | FORECAST | 0 | 0.00% |
| BOGG | Bus | GESCHAETZT | 40622 | 2.69% |
| BOGG | Bus | PROGNOSE | 28563 | 1.89% |
| BOGG | Bus | REAL | 1433151 | 95.04% |
| BOGG | Bus | UNBEKANNT | 5632 | 0.37% |
| BOGG | Bus | UNKNOWN | 0 | 0.00% |
| BOS | Bus | (empty) | 0 | 0.00% |
| BOS | Bus | ESTIMATED | 0 | 0.00% |
| BOS | Bus | FORECAST | 0 | 0.00% |
| BOS | Bus | PROGNOSE | 299468 | 9.09% |
| BOS | Bus | REAL | 2995281 | 90.91% |
| BOS | Bus | UNBEKANNT | 29 | 0.00% |
| BOS | Bus | UNKNOWN | 0 | 0.00% |
| BRB | Zahnradbahn | (empty) | 0 | 0.00% |
| BRB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| BRB | Zahnradbahn | FORECAST | 0 | 0.00% |
| BRB | Zahnradbahn | REAL | 0 | 0.00% |
| BRB | Zahnradbahn | UNBEKANNT | 1432 | 100.00% |
| BRB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| BRER | Bus | (empty) | 0 | 0.00% |
| BRER | Bus | ESTIMATED | 0 | 0.00% |
| BRER | Bus | FORECAST | 0 | 0.00% |
| BRER | Bus | PROGNOSE | 30728 | 6.45% |
| BRER | Bus | REAL | 445960 | 93.55% |
| BRER | Bus | UNBEKANNT | 1 | 0.00% |
| BRER | Bus | UNKNOWN | 0 | 0.00% |
| BS | Bus | (empty) | 0 | 0.00% |
| BS | Bus | ESTIMATED | 0 | 0.00% |
| BS | Bus | FORECAST | 0 | 0.00% |
| BS | Bus | PROGNOSE | 26601 | 12.07% |
| BS | Bus | REAL | 193773 | 87.93% |
| BS | Bus | UNKNOWN | 0 | 0.00% |
| BSU | Bus | (empty) | 0 | 0.00% |
| BSU | Bus | ESTIMATED | 0 | 0.00% |
| BSU | Bus | FORECAST | 0 | 0.00% |
| BSU | Bus | GESCHAETZT | 9573 | 0.76% |
| BSU | Bus | PROGNOSE | 21945 | 1.75% |
| BSU | Bus | REAL | 1216152 | 96.94% |
| BSU | Bus | UNBEKANNT | 6817 | 0.54% |
| BSU | Bus | UNKNOWN | 0 | 0.00% |
| BVB | Bus | (empty) | 0 | 0.00% |
| BVB | Bus | ESTIMATED | 0 | 0.00% |
| BVB | Bus | FORECAST | 0 | 0.00% |
| BVB | Bus | GESCHAETZT | 19421 | 0.52% |
| BVB | Bus | PROGNOSE | 73850 | 1.96% |
| BVB | Bus | REAL | 3668814 | 97.35% |
| BVB | Bus | UNBEKANNT | 6779 | 0.18% |
| BVB | Bus | UNKNOWN | 0 | 0.00% |
| BVB | Tram | (empty) | 0 | 0.00% |
| BVB | Tram | ESTIMATED | 0 | 0.00% |
| BVB | Tram | FORECAST | 0 | 0.00% |
| BVB | Tram | GESCHAETZT | 10626 | 0.25% |
| BVB | Tram | PROGNOSE | 107307 | 2.50% |
| BVB | Tram | REAL | 4167070 | 97.12% |
| BVB | Tram | UNBEKANNT | 5627 | 0.13% |
| BVB | Tram | UNKNOWN | 0 | 0.00% |
| Bamert | Bus | (empty) | 0 | 0.00% |
| Bamert | Bus | ESTIMATED | 0 | 0.00% |
| Bamert | Bus | FORECAST | 0 | 0.00% |
| Bamert | Bus | PROGNOSE | 9579 | 7.38% |
| Bamert | Bus | REAL | 120248 | 92.62% |
| Bamert | Bus | UNKNOWN | 0 | 0.00% |
| BuS/cb | Bus | (empty) | 0 | 0.00% |
| BuS/cb | Bus | ESTIMATED | 0 | 0.00% |
| BuS/cb | Bus | FORECAST | 0 | 0.00% |
| BuS/cb | Bus | GESCHAETZT | 19565 | 1.64% |
| BuS/cb | Bus | PROGNOSE | 37000 | 3.10% |
| BuS/cb | Bus | REAL | 1132465 | 94.85% |
| BuS/cb | Bus | UNBEKANNT | 4884 | 0.41% |
| BuS/cb | Bus | UNKNOWN | 0 | 0.00% |
| BuS/eb | Bus | (empty) | 0 | 0.00% |
| BuS/eb | Bus | ESTIMATED | 0 | 0.00% |
| BuS/eb | Bus | FORECAST | 0 | 0.00% |
| BuS/eb | Bus | GESCHAETZT | 3841 | 0.73% |
| BuS/eb | Bus | PROGNOSE | 14988 | 2.86% |
| BuS/eb | Bus | REAL | 503529 | 96.15% |
| BuS/eb | Bus | UNBEKANNT | 1306 | 0.25% |
| BuS/eb | Bus | UNKNOWN | 0 | 0.00% |
| CD | Zug | (empty) | 0 | 0.00% |
| CD | Zug | ESTIMATED | 0 | 0.00% |
| CD | Zug | FORECAST | 0 | 0.00% |
| CD | Zug | REAL | 0 | 0.00% |
| CD | Zug | UNBEKANNT | 26 | 100.00% |
| CD | Zug | UNKNOWN | 0 | 0.00% |
| CJ | Bus | (empty) | 0 | 0.00% |
| CJ | Bus | ESTIMATED | 0 | 0.00% |
| CJ | Bus | FORECAST | 0 | 0.00% |
| CJ | Bus | PROGNOSE | 27 | 1.17% |
| CJ | Bus | REAL | 2272 | 98.83% |
| CJ | Bus | UNKNOWN | 0 | 0.00% |
| CJ | Zug | (empty) | 0 | 0.00% |
| CJ | Zug | ESTIMATED | 0 | 0.00% |
| CJ | Zug | FORECAST | 0 | 0.00% |
| CJ | Zug | PROGNOSE | 3117 | 3.88% |
| CJ | Zug | REAL | 73052 | 91.04% |
| CJ | Zug | UNBEKANNT | 4071 | 5.07% |
| CJ | Zug | UNKNOWN | 0 | 0.00% |
| CJ Auto | Bus | (empty) | 0 | 0.00% |
| CJ Auto | Bus | ESTIMATED | 0 | 0.00% |
| CJ Auto | Bus | FORECAST | 0 | 0.00% |
| CJ Auto | Bus | PROGNOSE | 2464 | 4.59% |
| CJ Auto | Bus | REAL | 51266 | 95.41% |
| CJ Auto | Bus | UNKNOWN | 0 | 0.00% |
| DB | Zug | (empty) | 0 | 0.00% |
| DB | Zug | ESTIMATED | 0 | 0.00% |
| DB | Zug | FORECAST | 0 | 0.00% |
| DB | Zug | PROGNOSE | 244501 | 94.71% |
| DB | Zug | REAL | 33 | 0.01% |
| DB | Zug | UNBEKANNT | 13636 | 5.28% |
| DB | Zug | UNKNOWN | 0 | 0.00% |
| DB Regio | Zug | (empty) | 0 | 0.00% |
| DB Regio | Zug | ESTIMATED | 0 | 0.00% |
| DB Regio | Zug | FORECAST | 0 | 0.00% |
| DB Regio | Zug | PROGNOSE | 23391 | 87.12% |
| DB Regio | Zug | REAL | 3084 | 11.49% |
| DB Regio | Zug | UNBEKANNT | 373 | 1.39% |
| DB Regio | Zug | UNKNOWN | 0 | 0.00% |
| DFB | Zahnradbahn | (empty) | 0 | 0.00% |
| DFB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| DFB | Zahnradbahn | FORECAST | 0 | 0.00% |
| DFB | Zahnradbahn | REAL | 0 | 0.00% |
| DFB | Zahnradbahn | UNBEKANNT | 255 | 100.00% |
| DFB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| DVZO | Zug | (empty) | 0 | 0.00% |
| DVZO | Zug | ESTIMATED | 0 | 0.00% |
| DVZO | Zug | FORECAST | 0 | 0.00% |
| DVZO | Zug | PROGNOSE | 1 | 0.31% |
| DVZO | Zug | REAL | 0 | 0.00% |
| DVZO | Zug | UNBEKANNT | 321 | 99.69% |
| DVZO | Zug | UNKNOWN | 0 | 0.00% |
| ES | Zug | (empty) | 0 | 0.00% |
| ES | Zug | ESTIMATED | 0 | 0.00% |
| ES | Zug | FORECAST | 0 | 0.00% |
| ES | Zug | PROGNOSE | 48 | 10.46% |
| ES | Zug | REAL | 192 | 41.83% |
| ES | Zug | UNBEKANNT | 219 | 47.71% |
| ES | Zug | UNKNOWN | 0 | 0.00% |
| FART | Zug | (empty) | 0 | 0.00% |
| FART | Zug | ESTIMATED | 0 | 0.00% |
| FART | Zug | FORECAST | 0 | 0.00% |
| FART | Zug | PROGNOSE | 15753 | 32.65% |
| FART | Zug | REAL | 32413 | 67.17% |
| FART | Zug | UNBEKANNT | 86 | 0.18% |
| FART | Zug | UNKNOWN | 0 | 0.00% |
| FART Auto | Bus | (empty) | 0 | 0.00% |
| FART Auto | Bus | ESTIMATED | 0 | 0.00% |
| FART Auto | Bus | FORECAST | 0 | 0.00% |
| FART Auto | Bus | GESCHAETZT | 31671 | 2.00% |
| FART Auto | Bus | PROGNOSE | 26127 | 1.65% |
| FART Auto | Bus | REAL | 1525364 | 96.35% |
| FART Auto | Bus | UNKNOWN | 0 | 0.00% |
| FB | Tram | (empty) | 0 | 0.00% |
| FB | Tram | ESTIMATED | 0 | 0.00% |
| FB | Tram | FORECAST | 0 | 0.00% |
| FB | Tram | GESCHAETZT | 6596 | 3.17% |
| FB | Tram | PROGNOSE | 9008 | 4.33% |
| FB | Tram | REAL | 191577 | 92.08% |
| FB | Tram | UNBEKANNT | 874 | 0.42% |
| FB | Tram | UNKNOWN | 0 | 0.00% |
| FLP | Zug | (empty) | 0 | 0.00% |
| FLP | Zug | ESTIMATED | 0 | 0.00% |
| FLP | Zug | FORECAST | 0 | 0.00% |
| FLP | Zug | PROGNOSE | 5563 | 4.79% |
| FLP | Zug | REAL | 104404 | 89.95% |
| FLP | Zug | UNBEKANNT | 6105 | 5.26% |
| FLP | Zug | UNKNOWN | 0 | 0.00% |
| FLX | Zug | (empty) | 0 | 0.00% |
| FLX | Zug | ESTIMATED | 0 | 0.00% |
| FLX | Zug | FORECAST | 0 | 0.00% |
| FLX | Zug | REAL | 0 | 0.00% |
| FLX | Zug | UNBEKANNT | 1495 | 100.00% |
| FLX | Zug | UNKNOWN | 0 | 0.00% |
| FRG | Bus | (empty) | 0 | 0.00% |
| FRG | Bus | ESTIMATED | 0 | 0.00% |
| FRG | Bus | FORECAST | 0 | 0.00% |
| FRG | Bus | REAL | 497 | 98.81% |
| FRG | Bus | UNBEKANNT | 6 | 1.19% |
| FRG | Bus | UNKNOWN | 0 | 0.00% |
| GDLZ | Bus | (empty) | 0 | 0.00% |
| GDLZ | Bus | ESTIMATED | 0 | 0.00% |
| GDLZ | Bus | FORECAST | 0 | 0.00% |
| GDLZ | Bus | PROGNOSE | 83 | 9.88% |
| GDLZ | Bus | REAL | 747 | 88.93% |
| GDLZ | Bus | UNBEKANNT | 10 | 1.19% |
| GDLZ | Bus | UNKNOWN | 0 | 0.00% |
| GGB | Zahnradbahn | (empty) | 0 | 0.00% |
| GGB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| GGB | Zahnradbahn | FORECAST | 0 | 0.00% |
| GGB | Zahnradbahn | PROGNOSE | 298 | 1.60% |
| GGB | Zahnradbahn | REAL | 18026 | 96.73% |
| GGB | Zahnradbahn | UNBEKANNT | 311 | 1.67% |
| GGB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| JB | Zahnradbahn | (empty) | 0 | 0.00% |
| JB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| JB | Zahnradbahn | FORECAST | 0 | 0.00% |
| JB | Zahnradbahn | PROGNOSE | 1500 | 18.80% |
| JB | Zahnradbahn | REAL | 6343 | 79.52% |
| JB | Zahnradbahn | UNBEKANNT | 134 | 1.68% |
| JB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| LEB | Bus | (empty) | 0 | 0.00% |
| LEB | Bus | ESTIMATED | 0 | 0.00% |
| LEB | Bus | FORECAST | 0 | 0.00% |
| LEB | Bus | REAL | 62 | 100.00% |
| LEB | Bus | UNKNOWN | 0 | 0.00% |
| LEB | Zug | (empty) | 0 | 0.00% |
| LEB | Zug | ESTIMATED | 0 | 0.00% |
| LEB | Zug | FORECAST | 0 | 0.00% |
| LEB | Zug | PROGNOSE | 4345 | 2.32% |
| LEB | Zug | REAL | 144802 | 77.29% |
| LEB | Zug | UNBEKANNT | 38191 | 20.39% |
| LEB | Zug | UNKNOWN | 0 | 0.00% |
| LLB | Bus | (empty) | 0 | 0.00% |
| LLB | Bus | ESTIMATED | 0 | 0.00% |
| LLB | Bus | FORECAST | 0 | 0.00% |
| LLB | Bus | PROGNOSE | 25981 | 15.10% |
| LLB | Bus | REAL | 146106 | 84.90% |
| LLB | Bus | UNBEKANNT | 2 | 0.00% |
| LLB | Bus | UNKNOWN | 0 | 0.00% |
| MBC | Zug | (empty) | 0 | 0.00% |
| MBC | Zug | ESTIMATED | 0 | 0.00% |
| MBC | Zug | FORECAST | 0 | 0.00% |
| MBC | Zug | PROGNOSE | 3855 | 4.22% |
| MBC | Zug | REAL | 86568 | 94.68% |
| MBC | Zug | UNBEKANNT | 1007 | 1.10% |
| MBC | Zug | UNKNOWN | 0 | 0.00% |
| MBC Auto | Bus | (empty) | 0 | 0.00% |
| MBC Auto | Bus | ESTIMATED | 0 | 0.00% |
| MBC Auto | Bus | FORECAST | 0 | 0.00% |
| MBC Auto | Bus | GESCHAETZT | 2035 | 0.12% |
| MBC Auto | Bus | PROGNOSE | 26476 | 1.57% |
| MBC Auto | Bus | REAL | 1654769 | 98.31% |
| MBC Auto | Bus | UNKNOWN | 0 | 0.00% |
| MBS | Zug | (empty) | 0 | 0.00% |
| MBS | Zug | ESTIMATED | 0 | 0.00% |
| MBS | Zug | FORECAST | 0 | 0.00% |
| MBS | Zug | REAL | 0 | 0.00% |
| MBS | Zug | UNBEKANNT | 1386 | 100.00% |
| MBS | Zug | UNKNOWN | 0 | 0.00% |
| MG | Zahnradbahn | (empty) | 0 | 0.00% |
| MG | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| MG | Zahnradbahn | FORECAST | 0 | 0.00% |
| MG | Zahnradbahn | REAL | 0 | 0.00% |
| MG | Zahnradbahn | UNBEKANNT | 2256 | 100.00% |
| MG | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| MGB-EV | Bus | (empty) | 0 | 0.00% |
| MGB-EV | Bus | ESTIMATED | 0 | 0.00% |
| MGB-EV | Bus | FORECAST | 0 | 0.00% |
| MGB-EV | Bus | PROGNOSE | 73 | 2.39% |
| MGB-EV | Bus | REAL | 2896 | 94.83% |
| MGB-EV | Bus | UNBEKANNT | 85 | 2.78% |
| MGB-EV | Bus | UNKNOWN | 0 | 0.00% |
| MGB-bvz | Zug | (empty) | 0 | 0.00% |
| MGB-bvz | Zug | ESTIMATED | 0 | 0.00% |
| MGB-bvz | Zug | FORECAST | 0 | 0.00% |
| MGB-bvz | Zug | PROGNOSE | 527 | 0.86% |
| MGB-bvz | Zug | REAL | 58627 | 95.39% |
| MGB-bvz | Zug | UNBEKANNT | 2305 | 3.75% |
| MGB-bvz | Zug | UNKNOWN | 0 | 0.00% |
| MGB-fo |  | (empty) | 0 | 0.00% |
| MGB-fo |  | ESTIMATED | 0 | 0.00% |
| MGB-fo |  | FORECAST | 0 | 0.00% |
| MGB-fo |  | REAL | 2 | 100.00% |
| MGB-fo |  | UNKNOWN | 0 | 0.00% |
| MGB-fo | Bus | (empty) | 0 | 0.00% |
| MGB-fo | Bus | ESTIMATED | 0 | 0.00% |
| MGB-fo | Bus | FORECAST | 0 | 0.00% |
| MGB-fo | Bus | REAL | 0 | 0.00% |
| MGB-fo | Bus | UNBEKANNT | 2520 | 100.00% |
| MGB-fo | Bus | UNKNOWN | 0 | 0.00% |
| MGB-fo | Zug | (empty) | 0 | 0.00% |
| MGB-fo | Zug | ESTIMATED | 0 | 0.00% |
| MGB-fo | Zug | FORECAST | 0 | 0.00% |
| MGB-fo | Zug | PROGNOSE | 400 | 0.42% |
| MGB-fo | Zug | REAL | 91131 | 96.78% |
| MGB-fo | Zug | UNBEKANNT | 2630 | 2.79% |
| MGB-fo | Zug | UNKNOWN | 0 | 0.00% |
| MGB/Autofo | Bus | (empty) | 0 | 0.00% |
| MGB/Autofo | Bus | ESTIMATED | 0 | 0.00% |
| MGB/Autofo | Bus | FORECAST | 0 | 0.00% |
| MGB/Autofo | Bus | PROGNOSE | 1198 | 2.92% |
| MGB/Autofo | Bus | REAL | 39793 | 96.95% |
| MGB/Autofo | Bus | UNBEKANNT | 53 | 0.13% |
| MGB/Autofo | Bus | UNKNOWN | 0 | 0.00% |
| MGsa | Schiff | (empty) | 0 | 0.00% |
| MGsa | Schiff | ESTIMATED | 0 | 0.00% |
| MGsa | Schiff | FORECAST | 0 | 0.00% |
| MGsa | Schiff | PROGNOSE | 2321 | 6.84% |
| MGsa | Schiff | REAL | 22708 | 66.90% |
| MGsa | Schiff | UNBEKANNT | 8914 | 26.26% |
| MGsa | Schiff | UNKNOWN | 0 | 0.00% |
| MOB | Zug | (empty) | 0 | 0.00% |
| MOB | Zug | ESTIMATED | 0 | 0.00% |
| MOB | Zug | FORECAST | 0 | 0.00% |
| MOB | Zug | PROGNOSE | 3857 | 2.54% |
| MOB | Zug | REAL | 145584 | 95.72% |
| MOB | Zug | UNBEKANNT | 2649 | 1.74% |
| MOB | Zug | UNKNOWN | 0 | 0.00% |
| MVR-cev | Zug | (empty) | 0 | 0.00% |
| MVR-cev | Zug | ESTIMATED | 0 | 0.00% |
| MVR-cev | Zug | FORECAST | 0 | 0.00% |
| MVR-cev | Zug | PROGNOSE | 2946 | 3.39% |
| MVR-cev | Zug | REAL | 83114 | 95.60% |
| MVR-cev | Zug | UNBEKANNT | 875 | 1.01% |
| MVR-cev | Zug | UNKNOWN | 0 | 0.00% |
| MVR-mtgn | Zug | (empty) | 0 | 0.00% |
| MVR-mtgn | Zug | ESTIMATED | 0 | 0.00% |
| MVR-mtgn | Zug | FORECAST | 0 | 0.00% |
| MVR-mtgn | Zug | PROGNOSE | 3632 | 13.77% |
| MVR-mtgn | Zug | REAL | 22065 | 83.66% |
| MVR-mtgn | Zug | UNBEKANNT | 677 | 2.57% |
| MVR-mtgn | Zug | UNKNOWN | 0 | 0.00% |
| MÁV-START | Zug | (empty) | 0 | 0.00% |
| MÁV-START | Zug | ESTIMATED | 0 | 0.00% |
| MÁV-START | Zug | FORECAST | 0 | 0.00% |
| MÁV-START | Zug | REAL | 0 | 0.00% |
| MÁV-START | Zug | UNBEKANNT | 695 | 100.00% |
| MÁV-START | Zug | UNKNOWN | 0 | 0.00% |
| NS | Zug | (empty) | 0 | 0.00% |
| NS | Zug | ESTIMATED | 0 | 0.00% |
| NS | Zug | FORECAST | 0 | 0.00% |
| NS | Zug | PROGNOSE | 8 | 80.00% |
| NS | Zug | REAL | 0 | 0.00% |
| NS | Zug | UNBEKANNT | 2 | 20.00% |
| NS | Zug | UNKNOWN | 0 | 0.00% |
| NStCM | Zug | (empty) | 0 | 0.00% |
| NStCM | Zug | ESTIMATED | 0 | 0.00% |
| NStCM | Zug | FORECAST | 0 | 0.00% |
| NStCM | Zug | PROGNOSE | 2495 | 2.51% |
| NStCM | Zug | REAL | 93455 | 94.04% |
| NStCM | Zug | UNBEKANNT | 3432 | 3.45% |
| NStCM | Zug | UNKNOWN | 0 | 0.00% |
| NeTS-ÖBB | Zug | (empty) | 0 | 0.00% |
| NeTS-ÖBB | Zug | ESTIMATED | 0 | 0.00% |
| NeTS-ÖBB | Zug | FORECAST | 0 | 0.00% |
| NeTS-ÖBB | Zug | PROGNOSE | 117 | 0.26% |
| NeTS-ÖBB | Zug | REAL | 3746 | 8.40% |
| NeTS-ÖBB | Zug | UNBEKANNT | 40752 | 91.34% |
| NeTS-ÖBB | Zug | UNKNOWN | 0 | 0.00% |
| Neu | Zug | (empty) | 0 | 0.00% |
| Neu | Zug | ESTIMATED | 0 | 0.00% |
| Neu | Zug | FORECAST | 0 | 0.00% |
| Neu | Zug | PROGNOSE | 1 | 25.00% |
| Neu | Zug | REAL | 0 | 0.00% |
| Neu | Zug | UNBEKANNT | 3 | 75.00% |
| Neu | Zug | UNKNOWN | 0 | 0.00% |
| OBSM | Bus | (empty) | 0 | 0.00% |
| OBSM | Bus | ESTIMATED | 0 | 0.00% |
| OBSM | Bus | FORECAST | 0 | 0.00% |
| OBSM | Bus | GESCHAETZT | 1238 | 2.87% |
| OBSM | Bus | PROGNOSE | 2026 | 4.70% |
| OBSM | Bus | REAL | 39813 | 92.29% |
| OBSM | Bus | UNBEKANNT | 61 | 0.14% |
| OBSM | Bus | UNKNOWN | 0 | 0.00% |
| OGS | Bus | (empty) | 0 | 0.00% |
| OGS | Bus | ESTIMATED | 0 | 0.00% |
| OGS | Bus | FORECAST | 0 | 0.00% |
| OGS | Bus | GESCHAETZT | 56 | 0.24% |
| OGS | Bus | PROGNOSE | 454 | 1.91% |
| OGS | Bus | REAL | 23245 | 97.75% |
| OGS | Bus | UNBEKANNT | 26 | 0.11% |
| OGS | Bus | UNKNOWN | 0 | 0.00% |
| PAG | Bus | (empty) | 0 | 0.00% |
| PAG | Bus | ESTIMATED | 0 | 0.00% |
| PAG | Bus | FORECAST | 0 | 0.00% |
| PAG | Bus | GESCHAETZT | 129746 | 0.33% |
| PAG | Bus | PROGNOSE | 763162 | 1.91% |
| PAG | Bus | REAL | 38809938 | 97.34% |
| PAG | Bus | UNBEKANNT | 168365 | 0.42% |
| PAG | Bus | UNKNOWN | 0 | 0.00% |
| PAG/BCS | Bus | (empty) | 0 | 0.00% |
| PAG/BCS | Bus | ESTIMATED | 0 | 0.00% |
| PAG/BCS | Bus | FORECAST | 0 | 0.00% |
| PAG/BCS | Bus | PROGNOSE | 13803 | 2.76% |
| PAG/BCS | Bus | REAL | 481695 | 96.43% |
| PAG/BCS | Bus | UNBEKANNT | 4009 | 0.80% |
| PAG/BCS | Bus | UNKNOWN | 0 | 0.00% |
| PB | Zahnradbahn | (empty) | 0 | 0.00% |
| PB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| PB | Zahnradbahn | FORECAST | 0 | 0.00% |
| PB | Zahnradbahn | REAL | 0 | 0.00% |
| PB | Zahnradbahn | UNBEKANNT | 4940 | 100.00% |
| PB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| RA |  | (empty) | 0 | 0.00% |
| RA |  | ESTIMATED | 0 | 0.00% |
| RA |  | FORECAST | 0 | 0.00% |
| RA |  | REAL | 0 | 0.00% |
| RA |  | UNBEKANNT | 2 | 100.00% |
| RA |  | UNKNOWN | 0 | 0.00% |
| RA | Zug | (empty) | 0 | 0.00% |
| RA | Zug | ESTIMATED | 0 | 0.00% |
| RA | Zug | FORECAST | 0 | 0.00% |
| RA | Zug | PROGNOSE | 12840 | 7.00% |
| RA | Zug | REAL | 168686 | 91.94% |
| RA | Zug | UNBEKANNT | 1943 | 1.06% |
| RA | Zug | UNKNOWN | 0 | 0.00% |
| RA/bus | Bus | (empty) | 0 | 0.00% |
| RA/bus | Bus | ESTIMATED | 0 | 0.00% |
| RA/bus | Bus | FORECAST | 0 | 0.00% |
| RA/bus | Bus | PROGNOSE | 20075 | 19.82% |
| RA/bus | Bus | REAL | 81197 | 80.18% |
| RA/bus | Bus | UNKNOWN | 0 | 0.00% |
| RB | Zahnradbahn | (empty) | 0 | 0.00% |
| RB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| RB | Zahnradbahn | FORECAST | 0 | 0.00% |
| RB | Zahnradbahn | REAL | 0 | 0.00% |
| RB | Zahnradbahn | UNBEKANNT | 30718 | 100.00% |
| RB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| RBL | Bus | (empty) | 0 | 0.00% |
| RBL | Bus | ESTIMATED | 0 | 0.00% |
| RBL | Bus | FORECAST | 0 | 0.00% |
| RBL | Bus | GESCHAETZT | 21651 | 3.40% |
| RBL | Bus | PROGNOSE | 21291 | 3.34% |
| RBL | Bus | REAL | 590563 | 92.61% |
| RBL | Bus | UNBEKANNT | 4167 | 0.65% |
| RBL | Bus | UNKNOWN | 0 | 0.00% |
| RBS | Zug | (empty) | 0 | 0.00% |
| RBS | Zug | ESTIMATED | 0 | 0.00% |
| RBS | Zug | FORECAST | 0 | 0.00% |
| RBS | Zug | PROGNOSE | 1432 | 0.36% |
| RBS | Zug | REAL | 389734 | 99.07% |
| RBS | Zug | UNBEKANNT | 2219 | 0.56% |
| RBS | Zug | UNKNOWN | 0 | 0.00% |
| RBS Auto | Bus | (empty) | 0 | 0.00% |
| RBS Auto | Bus | ESTIMATED | 0 | 0.00% |
| RBS Auto | Bus | FORECAST | 0 | 0.00% |
| RBS Auto | Bus | GESCHAETZT | 11314 | 0.88% |
| RBS Auto | Bus | PROGNOSE | 44156 | 3.43% |
| RBS Auto | Bus | REAL | 1230169 | 95.58% |
| RBS Auto | Bus | UNBEKANNT | 1482 | 0.12% |
| RBS Auto | Bus | UNKNOWN | 0 | 0.00% |
| REGO | BUS | (empty) | 0 | 0.00% |
| REGO | BUS | ESTIMATED | 0 | 0.00% |
| REGO | BUS | FORECAST | 0 | 0.00% |
| REGO | BUS | GESCHAETZT | 193421 | 88.28% |
| REGO | BUS | PROGNOSE | 16802 | 7.67% |
| REGO | BUS | REAL | 8885 | 4.06% |
| REGO | BUS | UNKNOWN | 0 | 0.00% |
| REGO | Bus | (empty) | 0 | 0.00% |
| REGO | Bus | ESTIMATED | 0 | 0.00% |
| REGO | Bus | FORECAST | 0 | 0.00% |
| REGO | Bus | GESCHAETZT | 3349 | 0.57% |
| REGO | Bus | PROGNOSE | 11355 | 1.94% |
| REGO | Bus | REAL | 568942 | 97.22% |
| REGO | Bus | UNBEKANNT | 1535 | 0.26% |
| REGO | Bus | UNKNOWN | 0 | 0.00% |
| RVBW | Bus | (empty) | 0 | 0.00% |
| RVBW | Bus | ESTIMATED | 0 | 0.00% |
| RVBW | Bus | FORECAST | 0 | 0.00% |
| RVBW | Bus | PROGNOSE | 238649 | 9.76% |
| RVBW | Bus | REAL | 2206176 | 90.24% |
| RVBW | Bus | UNKNOWN | 0 | 0.00% |
| RhB |  | (empty) | 0 | 0.00% |
| RhB |  | ESTIMATED | 0 | 0.00% |
| RhB |  | FORECAST | 0 | 0.00% |
| RhB |  | REAL | 10 | 100.00% |
| RhB |  | UNKNOWN | 0 | 0.00% |
| RhB | Zug | (empty) | 0 | 0.00% |
| RhB | Zug | ESTIMATED | 0 | 0.00% |
| RhB | Zug | FORECAST | 0 | 0.00% |
| RhB | Zug | PROGNOSE | 1928 | 0.46% |
| RhB | Zug | REAL | 416817 | 98.66% |
| RhB | Zug | UNBEKANNT | 3731 | 0.88% |
| RhB | Zug | UNKNOWN | 0 | 0.00% |
| RhB Auto | Bus | (empty) | 0 | 0.00% |
| RhB Auto | Bus | ESTIMATED | 0 | 0.00% |
| RhB Auto | Bus | FORECAST | 0 | 0.00% |
| RhB Auto | Bus | GESCHAETZT | 29 | 0.02% |
| RhB Auto | Bus | PROGNOSE | 3080 | 2.63% |
| RhB Auto | Bus | REAL | 113763 | 97.23% |
| RhB Auto | Bus | UNBEKANNT | 127 | 0.11% |
| RhB Auto | Bus | UNKNOWN | 0 | 0.00% |
| SBB |  | (empty) | 0 | 0.00% |
| SBB |  | ESTIMATED | 0 | 0.00% |
| SBB |  | FORECAST | 0 | 0.00% |
| SBB |  | PROGNOSE | 11 | 3.99% |
| SBB |  | REAL | 51 | 18.48% |
| SBB |  | UNBEKANNT | 214 | 77.54% |
| SBB |  | UNKNOWN | 0 | 0.00% |
| SBB | Zug | (empty) | 0 | 0.00% |
| SBB | Zug | ESTIMATED | 0 | 0.00% |
| SBB | Zug | FORECAST | 0 | 0.00% |
| SBB | Zug | PROGNOSE | 335695 | 5.58% |
| SBB | Zug | REAL | 5270195 | 87.64% |
| SBB | Zug | UNBEKANNT | 407623 | 6.78% |
| SBB | Zug | UNKNOWN | 0 | 0.00% |
| SBB GmbH | Zug | (empty) | 0 | 0.00% |
| SBB GmbH | Zug | ESTIMATED | 0 | 0.00% |
| SBB GmbH | Zug | FORECAST | 0 | 0.00% |
| SBB GmbH | Zug | PROGNOSE | 150414 | 87.67% |
| SBB GmbH | Zug | REAL | 10246 | 5.97% |
| SBB GmbH | Zug | UNBEKANNT | 10912 | 6.36% |
| SBB GmbH | Zug | UNKNOWN | 0 | 0.00% |
| SBB-EV | Bus | (empty) | 0 | 0.00% |
| SBB-EV | Bus | ESTIMATED | 0 | 0.00% |
| SBB-EV | Bus | FORECAST | 0 | 0.00% |
| SBB-EV | Bus | GESCHAETZT | 9 | 0.06% |
| SBB-EV | Bus | PROGNOSE | 700 | 4.31% |
| SBB-EV | Bus | REAL | 15231 | 93.73% |
| SBB-EV | Bus | UNBEKANNT | 310 | 1.91% |
| SBB-EV | Bus | UNKNOWN | 0 | 0.00% |
| SBF | Bus | (empty) | 0 | 0.00% |
| SBF | Bus | ESTIMATED | 0 | 0.00% |
| SBF | Bus | FORECAST | 0 | 0.00% |
| SBF | Bus | PROGNOSE | 58191 | 9.34% |
| SBF | Bus | REAL | 564663 | 90.66% |
| SBF | Bus | UNBEKANNT | 4 | 0.00% |
| SBF | Bus | UNKNOWN | 0 | 0.00% |
| SBW | Bus | (empty) | 0 | 0.00% |
| SBW | Bus | ESTIMATED | 0 | 0.00% |
| SBW | Bus | FORECAST | 0 | 0.00% |
| SBW | Bus | GESCHAETZT | 5856 | 0.16% |
| SBW | Bus | PROGNOSE | 94298 | 2.60% |
| SBW | Bus | REAL | 3526751 | 97.12% |
| SBW | Bus | UNBEKANNT | 4473 | 0.12% |
| SBW | Bus | UNKNOWN | 0 | 0.00% |
| SMC | Bus | (empty) | 0 | 0.00% |
| SMC | Bus | ESTIMATED | 0 | 0.00% |
| SMC | Bus | FORECAST | 0 | 0.00% |
| SMC | Bus | PROGNOSE | 37263 | 9.53% |
| SMC | Bus | REAL | 353880 | 90.47% |
| SMC | Bus | UNBEKANNT | 2 | 0.00% |
| SMC | Bus | UNKNOWN | 0 | 0.00% |
| SNCF | Zug | (empty) | 0 | 0.00% |
| SNCF | Zug | ESTIMATED | 0 | 0.00% |
| SNCF | Zug | FORECAST | 0 | 0.00% |
| SNCF | Zug | PROGNOSE | 74442 | 41.14% |
| SNCF | Zug | REAL | 92471 | 51.10% |
| SNCF | Zug | UNBEKANNT | 14046 | 7.76% |
| SNCF | Zug | UNKNOWN | 0 | 0.00% |
| SNL Auto | Bus | (empty) | 0 | 0.00% |
| SNL Auto | Bus | ESTIMATED | 0 | 0.00% |
| SNL Auto | Bus | FORECAST | 0 | 0.00% |
| SNL Auto | Bus | GESCHAETZT | 806 | 1.29% |
| SNL Auto | Bus | PROGNOSE | 754 | 1.20% |
| SNL Auto | Bus | REAL | 61035 | 97.51% |
| SNL Auto | Bus | UNKNOWN | 0 | 0.00% |
| SOB-sob | Zug | (empty) | 0 | 0.00% |
| SOB-sob | Zug | ESTIMATED | 0 | 0.00% |
| SOB-sob | Zug | FORECAST | 0 | 0.00% |
| SOB-sob | Zug | PROGNOSE | 1666 | 0.32% |
| SOB-sob | Zug | REAL | 500631 | 97.61% |
| SOB-sob | Zug | UNBEKANNT | 10569 | 2.06% |
| SOB-sob | Zug | UNKNOWN | 0 | 0.00% |
| STI | Bus | (empty) | 0 | 0.00% |
| STI | Bus | ESTIMATED | 0 | 0.00% |
| STI | Bus | FORECAST | 0 | 0.00% |
| STI | Bus | GESCHAETZT | 9465 | 0.36% |
| STI | Bus | PROGNOSE | 30750 | 1.15% |
| STI | Bus | REAL | 2624001 | 98.43% |
| STI | Bus | UNBEKANNT | 1532 | 0.06% |
| STI | Bus | UNKNOWN | 0 | 0.00% |
| STI Berg | Bus | (empty) | 0 | 0.00% |
| STI Berg | Bus | ESTIMATED | 0 | 0.00% |
| STI Berg | Bus | FORECAST | 0 | 0.00% |
| STI Berg | Bus | GESCHAETZT | 80 | 0.44% |
| STI Berg | Bus | PROGNOSE | 315 | 1.74% |
| STI Berg | Bus | REAL | 17681 | 97.73% |
| STI Berg | Bus | UNBEKANNT | 16 | 0.09% |
| STI Berg | Bus | UNKNOWN | 0 | 0.00% |
| STI-gwb | Bus | (empty) | 0 | 0.00% |
| STI-gwb | Bus | ESTIMATED | 0 | 0.00% |
| STI-gwb | Bus | FORECAST | 0 | 0.00% |
| STI-gwb | Bus | GESCHAETZT | 1035 | 0.60% |
| STI-gwb | Bus | PROGNOSE | 1401 | 0.81% |
| STI-gwb | Bus | REAL | 170410 | 98.52% |
| STI-gwb | Bus | UNBEKANNT | 117 | 0.07% |
| STI-gwb | Bus | UNKNOWN | 0 | 0.00% |
| SVB Auto | Bus | (empty) | 0 | 0.00% |
| SVB Auto | Bus | ESTIMATED | 0 | 0.00% |
| SVB Auto | Bus | FORECAST | 0 | 0.00% |
| SVB Auto | Bus | GESCHAETZT | 15545 | 0.33% |
| SVB Auto | Bus | PROGNOSE | 50431 | 1.06% |
| SVB Auto | Bus | REAL | 4665452 | 98.48% |
| SVB Auto | Bus | UNBEKANNT | 6084 | 0.13% |
| SVB Auto | Bus | UNKNOWN | 0 | 0.00% |
| SVB Auto | Tram | (empty) | 0 | 0.00% |
| SVB Auto | Tram | ESTIMATED | 0 | 0.00% |
| SVB Auto | Tram | FORECAST | 0 | 0.00% |
| SVB Auto | Tram | GESCHAETZT | 4927 | 0.24% |
| SVB Auto | Tram | PROGNOSE | 11514 | 0.57% |
| SVB Auto | Tram | REAL | 2004328 | 99.11% |
| SVB Auto | Tram | UNBEKANNT | 1614 | 0.08% |
| SVB Auto | Tram | UNKNOWN | 0 | 0.00% |
| SZU | Zug | (empty) | 0 | 0.00% |
| SZU | Zug | ESTIMATED | 0 | 0.00% |
| SZU | Zug | FORECAST | 0 | 0.00% |
| SZU | Zug | PROGNOSE | 1955 | 0.95% |
| SZU | Zug | REAL | 193500 | 93.54% |
| SZU | Zug | UNBEKANNT | 11416 | 5.52% |
| SZU | Zug | UNKNOWN | 0 | 0.00% |
| SZU Auto | Bus | (empty) | 0 | 0.00% |
| SZU Auto | Bus | ESTIMATED | 0 | 0.00% |
| SZU Auto | Bus | FORECAST | 0 | 0.00% |
| SZU Auto | Bus | GESCHAETZT | 3164 | 0.20% |
| SZU Auto | Bus | PROGNOSE | 42652 | 2.72% |
| SZU Auto | Bus | REAL | 1521867 | 97.00% |
| SZU Auto | Bus | UNBEKANNT | 1264 | 0.08% |
| SZU Auto | Bus | UNKNOWN | 0 | 0.00% |
| THURBO |  | (empty) | 0 | 0.00% |
| THURBO |  | ESTIMATED | 0 | 0.00% |
| THURBO |  | FORECAST | 0 | 0.00% |
| THURBO |  | REAL | 27 | 44.26% |
| THURBO |  | UNBEKANNT | 34 | 55.74% |
| THURBO |  | UNKNOWN | 0 | 0.00% |
| THURBO | Zug | (empty) | 0 | 0.00% |
| THURBO | Zug | ESTIMATED | 0 | 0.00% |
| THURBO | Zug | FORECAST | 0 | 0.00% |
| THURBO | Zug | PROGNOSE | 34284 | 2.99% |
| THURBO | Zug | REAL | 1095372 | 95.50% |
| THURBO | Zug | UNBEKANNT | 17281 | 1.51% |
| THURBO | Zug | UNKNOWN | 0 | 0.00% |
| TL | Bus | (empty) | 0 | 0.00% |
| TL | Bus | ESTIMATED | 0 | 0.00% |
| TL | Bus | FORECAST | 0 | 0.00% |
| TL | Bus | GESCHAETZT | 11254 | 0.12% |
| TL | Bus | PROGNOSE | 262937 | 2.75% |
| TL | Bus | REAL | 9299557 | 97.14% |
| TL | Bus | UNKNOWN | 0 | 0.00% |
| TL | Metro | (empty) | 0 | 0.00% |
| TL | Metro | ESTIMATED | 0 | 0.00% |
| TL | Metro | FORECAST | 0 | 0.00% |
| TL | Metro | PROGNOSE | 16872 | 4.46% |
| TL | Metro | REAL | 361459 | 95.54% |
| TL | Metro | UNKNOWN | 0 | 0.00% |
| TMR-EV | Bus | (empty) | 0 | 0.00% |
| TMR-EV | Bus | ESTIMATED | 0 | 0.00% |
| TMR-EV | Bus | FORECAST | 0 | 0.00% |
| TMR-EV | Bus | REAL | 0 | 0.00% |
| TMR-EV | Bus | UNBEKANNT | 5264 | 100.00% |
| TMR-EV | Bus | UNKNOWN | 0 | 0.00% |
| TMR-mc | Zug | (empty) | 0 | 0.00% |
| TMR-mc | Zug | ESTIMATED | 0 | 0.00% |
| TMR-mc | Zug | FORECAST | 0 | 0.00% |
| TMR-mc | Zug | PROGNOSE | 1389 | 4.93% |
| TMR-mc | Zug | REAL | 26614 | 94.49% |
| TMR-mc | Zug | UNBEKANNT | 163 | 0.58% |
| TMR-mc | Zug | UNKNOWN | 0 | 0.00% |
| TPC | Bus | (empty) | 0 | 0.00% |
| TPC | Bus | ESTIMATED | 0 | 0.00% |
| TPC | Bus | FORECAST | 0 | 0.00% |
| TPC | Bus | REAL | 0 | 0.00% |
| TPC | Bus | UNBEKANNT | 48 | 100.00% |
| TPC | Bus | UNKNOWN | 0 | 0.00% |
| TPC | Zug | (empty) | 0 | 0.00% |
| TPC | Zug | ESTIMATED | 0 | 0.00% |
| TPC | Zug | FORECAST | 0 | 0.00% |
| TPC | Zug | PROGNOSE | 2340 | 1.03% |
| TPC | Zug | REAL | 222209 | 97.53% |
| TPC | Zug | UNBEKANNT | 3295 | 1.45% |
| TPC | Zug | UNKNOWN | 0 | 0.00% |
| TPC Auto | Bus | (empty) | 0 | 0.00% |
| TPC Auto | Bus | ESTIMATED | 0 | 0.00% |
| TPC Auto | Bus | FORECAST | 0 | 0.00% |
| TPC Auto | Bus | PROGNOSE | 75378 | 6.70% |
| TPC Auto | Bus | REAL | 1031305 | 91.62% |
| TPC Auto | Bus | UNBEKANNT | 18889 | 1.68% |
| TPC Auto | Bus | UNKNOWN | 0 | 0.00% |
| TPF | Zug | (empty) | 0 | 0.00% |
| TPF | Zug | ESTIMATED | 0 | 0.00% |
| TPF | Zug | FORECAST | 0 | 0.00% |
| TPF | Zug | PROGNOSE | 13767 | 6.19% |
| TPF | Zug | REAL | 203739 | 91.62% |
| TPF | Zug | UNBEKANNT | 4858 | 2.18% |
| TPF | Zug | UNKNOWN | 0 | 0.00% |
| TPF Auto | Bus | (empty) | 0 | 0.00% |
| TPF Auto | Bus | ESTIMATED | 0 | 0.00% |
| TPF Auto | Bus | FORECAST | 0 | 0.00% |
| TPF Auto | Bus | GESCHAETZT | 135834 | 2.53% |
| TPF Auto | Bus | PROGNOSE | 320451 | 5.97% |
| TPF Auto | Bus | REAL | 4900598 | 91.28% |
| TPF Auto | Bus | UNBEKANNT | 11692 | 0.22% |
| TPF Auto | Bus | UNKNOWN | 0 | 0.00% |
| TPG | Bus | (empty) | 0 | 0.00% |
| TPG | Bus | ESTIMATED | 0 | 0.00% |
| TPG | Bus | FORECAST | 0 | 0.00% |
| TPG | Bus | PROGNOSE | 448268 | 2.90% |
| TPG | Bus | REAL | 14945168 | 96.81% |
| TPG | Bus | UNBEKANNT | 44730 | 0.29% |
| TPG | Bus | UNKNOWN | 0 | 0.00% |
| TPG | Tram | (empty) | 0 | 0.00% |
| TPG | Tram | ESTIMATED | 0 | 0.00% |
| TPG | Tram | FORECAST | 0 | 0.00% |
| TPG | Tram | PROGNOSE | 138102 | 3.81% |
| TPG | Tram | REAL | 3461887 | 95.62% |
| TPG | Tram | UNBEKANNT | 20321 | 0.56% |
| TPG | Tram | UNKNOWN | 0 | 0.00% |
| TPL | Bus | (empty) | 0 | 0.00% |
| TPL | Bus | ESTIMATED | 0 | 0.00% |
| TPL | Bus | FORECAST | 0 | 0.00% |
| TPL | Bus | GESCHAETZT | 44870 | 1.93% |
| TPL | Bus | PROGNOSE | 45275 | 1.95% |
| TPL | Bus | REAL | 2234402 | 96.12% |
| TPL | Bus | UNKNOWN | 0 | 0.00% |
| TPN | Bus | (empty) | 0 | 0.00% |
| TPN | Bus | ESTIMATED | 0 | 0.00% |
| TPN | Bus | FORECAST | 0 | 0.00% |
| TPN | Bus | GESCHAETZT | 13987 | 3.41% |
| TPN | Bus | PROGNOSE | 95276 | 23.21% |
| TPN | Bus | REAL | 301254 | 73.38% |
| TPN | Bus | UNKNOWN | 0 | 0.00% |
| TR | Zug | (empty) | 0 | 0.00% |
| TR | Zug | ESTIMATED | 0 | 0.00% |
| TR | Zug | FORECAST | 0 | 0.00% |
| TR | Zug | REAL | 6 | 100.00% |
| TR | Zug | UNKNOWN | 0 | 0.00% |
| TRAVYS | Zug | (empty) | 0 | 0.00% |
| TRAVYS | Zug | ESTIMATED | 0 | 0.00% |
| TRAVYS | Zug | FORECAST | 0 | 0.00% |
| TRAVYS | Zug | PROGNOSE | 1569 | 5.84% |
| TRAVYS | Zug | REAL | 23259 | 86.56% |
| TRAVYS | Zug | UNBEKANNT | 2043 | 7.60% |
| TRAVYS | Zug | UNKNOWN | 0 | 0.00% |
| TRAVYS/oc | Bus | (empty) | 0 | 0.00% |
| TRAVYS/oc | Bus | ESTIMATED | 0 | 0.00% |
| TRAVYS/oc | Bus | FORECAST | 0 | 0.00% |
| TRAVYS/oc | Bus | GESCHAETZT | 13 | 0.06% |
| TRAVYS/oc | Bus | PROGNOSE | 974 | 4.53% |
| TRAVYS/oc | Bus | REAL | 20512 | 95.41% |
| TRAVYS/oc | Bus | UNKNOWN | 0 | 0.00% |
| TRAVYSAuto | Bus | (empty) | 0 | 0.00% |
| TRAVYSAuto | Bus | ESTIMATED | 0 | 0.00% |
| TRAVYSAuto | Bus | FORECAST | 0 | 0.00% |
| TRAVYSAuto | Bus | GESCHAETZT | 1235 | 0.12% |
| TRAVYSAuto | Bus | PROGNOSE | 31696 | 3.09% |
| TRAVYSAuto | Bus | REAL | 992920 | 96.79% |
| TRAVYSAuto | Bus | UNKNOWN | 0 | 0.00% |
| TRENORD | Zug | (empty) | 0 | 0.00% |
| TRENORD | Zug | ESTIMATED | 0 | 0.00% |
| TRENORD | Zug | FORECAST | 0 | 0.00% |
| TRENORD | Zug | REAL | 0 | 0.00% |
| TRENORD | Zug | UNBEKANNT | 52512 | 100.00% |
| TRENORD | Zug | UNKNOWN | 0 | 0.00% |
| TRN-cmn |  | (empty) | 0 | 0.00% |
| TRN-cmn |  | ESTIMATED | 0 | 0.00% |
| TRN-cmn |  | FORECAST | 0 | 0.00% |
| TRN-cmn |  | REAL | 5 | 100.00% |
| TRN-cmn |  | UNKNOWN | 0 | 0.00% |
| TRN-cmn | Bus | (empty) | 0 | 0.00% |
| TRN-cmn | Bus | ESTIMATED | 0 | 0.00% |
| TRN-cmn | Bus | FORECAST | 0 | 0.00% |
| TRN-cmn | Bus | GESCHAETZT | 461 | 23.76% |
| TRN-cmn | Bus | PROGNOSE | 256 | 13.20% |
| TRN-cmn | Bus | REAL | 1221 | 62.94% |
| TRN-cmn | Bus | UNBEKANNT | 2 | 0.10% |
| TRN-cmn | Bus | UNKNOWN | 0 | 0.00% |
| TRN-cmn | Zug | (empty) | 0 | 0.00% |
| TRN-cmn | Zug | ESTIMATED | 0 | 0.00% |
| TRN-cmn | Zug | FORECAST | 0 | 0.00% |
| TRN-cmn | Zug | PROGNOSE | 13540 | 9.12% |
| TRN-cmn | Zug | REAL | 134093 | 90.29% |
| TRN-cmn | Zug | UNBEKANNT | 885 | 0.60% |
| TRN-cmn | Zug | UNKNOWN | 0 | 0.00% |
| TRN-rvt | Zug | (empty) | 0 | 0.00% |
| TRN-rvt | Zug | ESTIMATED | 0 | 0.00% |
| TRN-rvt | Zug | FORECAST | 0 | 0.00% |
| TRN-rvt | Zug | PROGNOSE | 7292 | 13.08% |
| TRN-rvt | Zug | REAL | 48145 | 86.35% |
| TRN-rvt | Zug | UNBEKANNT | 320 | 0.57% |
| TRN-rvt | Zug | UNKNOWN | 0 | 0.00% |
| TRN-tn | Bus | (empty) | 0 | 0.00% |
| TRN-tn | Bus | ESTIMATED | 0 | 0.00% |
| TRN-tn | Bus | FORECAST | 0 | 0.00% |
| TRN-tn | Bus | GESCHAETZT | 103762 | 5.27% |
| TRN-tn | Bus | PROGNOSE | 30716 | 1.56% |
| TRN-tn | Bus | REAL | 1832563 | 93.11% |
| TRN-tn | Bus | UNBEKANNT | 1059 | 0.05% |
| TRN-tn | Bus | UNKNOWN | 0 | 0.00% |
| TRN/Autovr | Bus | (empty) | 0 | 0.00% |
| TRN/Autovr | Bus | ESTIMATED | 0 | 0.00% |
| TRN/Autovr | Bus | FORECAST | 0 | 0.00% |
| TRN/Autovr | Bus | GESCHAETZT | 14211 | 8.43% |
| TRN/Autovr | Bus | PROGNOSE | 2396 | 1.42% |
| TRN/Autovr | Bus | REAL | 151937 | 90.13% |
| TRN/Autovr | Bus | UNBEKANNT | 30 | 0.02% |
| TRN/Autovr | Bus | UNKNOWN | 0 | 0.00% |
| TRN/Autrvt | Bus | (empty) | 0 | 0.00% |
| TRN/Autrvt | Bus | ESTIMATED | 0 | 0.00% |
| TRN/Autrvt | Bus | FORECAST | 0 | 0.00% |
| TRN/Autrvt | Bus | GESCHAETZT | 4296 | 5.09% |
| TRN/Autrvt | Bus | PROGNOSE | 4972 | 5.90% |
| TRN/Autrvt | Bus | REAL | 74980 | 88.92% |
| TRN/Autrvt | Bus | UNBEKANNT | 74 | 0.09% |
| TRN/Autrvt | Bus | UNKNOWN | 0 | 0.00% |
| TRN/tc | Bus | (empty) | 0 | 0.00% |
| TRN/tc | Bus | ESTIMATED | 0 | 0.00% |
| TRN/tc | Bus | FORECAST | 0 | 0.00% |
| TRN/tc | Bus | GESCHAETZT | 37362 | 7.66% |
| TRN/tc | Bus | PROGNOSE | 7686 | 1.58% |
| TRN/tc | Bus | REAL | 442564 | 90.74% |
| TRN/tc | Bus | UNBEKANNT | 124 | 0.03% |
| TRN/tc | Bus | UNKNOWN | 0 | 0.00% |
| TSD-asdt | Bus | (empty) | 0 | 0.00% |
| TSD-asdt | Bus | ESTIMATED | 0 | 0.00% |
| TSD-asdt | Bus | FORECAST | 0 | 0.00% |
| TSD-asdt | Bus | PROGNOSE | 11129 | 13.32% |
| TSD-asdt | Bus | REAL | 72445 | 86.68% |
| TSD-asdt | Bus | UNKNOWN | 0 | 0.00% |
| Trenitalia | Zug | (empty) | 0 | 0.00% |
| Trenitalia | Zug | ESTIMATED | 0 | 0.00% |
| Trenitalia | Zug | FORECAST | 0 | 0.00% |
| Trenitalia | Zug | REAL | 0 | 0.00% |
| Trenitalia | Zug | UNBEKANNT | 43878 | 100.00% |
| Trenitalia | Zug | UNKNOWN | 0 | 0.00% |
| VB | Bus | (empty) | 0 | 0.00% |
| VB | Bus | ESTIMATED | 0 | 0.00% |
| VB | Bus | FORECAST | 0 | 0.00% |
| VB | Bus | GESCHAETZT | 12 | 0.00% |
| VB | Bus | PROGNOSE | 117396 | 4.75% |
| VB | Bus | REAL | 2353229 | 95.25% |
| VB | Bus | UNKNOWN | 0 | 0.00% |
| VBD | Bus | (empty) | 0 | 0.00% |
| VBD | Bus | ESTIMATED | 0 | 0.00% |
| VBD | Bus | FORECAST | 0 | 0.00% |
| VBD | Bus | PROGNOSE | 6129 | 1.64% |
| VBD | Bus | REAL | 368224 | 98.33% |
| VBD | Bus | UNBEKANNT | 107 | 0.03% |
| VBD | Bus | UNKNOWN | 0 | 0.00% |
| VBG | Bus | (empty) | 0 | 0.00% |
| VBG | Bus | ESTIMATED | 0 | 0.00% |
| VBG | Bus | FORECAST | 0 | 0.00% |
| VBG | Bus | GESCHAETZT | 25375 | 0.67% |
| VBG | Bus | PROGNOSE | 98173 | 2.60% |
| VBG | Bus | REAL | 3645326 | 96.39% |
| VBG | Bus | UNBEKANNT | 12783 | 0.34% |
| VBG | Bus | UNKNOWN | 0 | 0.00% |
| VBH | BUS | (empty) | 0 | 0.00% |
| VBH | BUS | ESTIMATED | 0 | 0.00% |
| VBH | BUS | FORECAST | 0 | 0.00% |
| VBH | BUS | GESCHAETZT | 59815 | 86.39% |
| VBH | BUS | PROGNOSE | 4983 | 7.20% |
| VBH | BUS | REAL | 4437 | 6.41% |
| VBH | BUS | UNKNOWN | 0 | 0.00% |
| VBH | Bus | (empty) | 0 | 0.00% |
| VBH | Bus | ESTIMATED | 0 | 0.00% |
| VBH | Bus | FORECAST | 0 | 0.00% |
| VBH | Bus | GESCHAETZT | 570 | 0.31% |
| VBH | Bus | PROGNOSE | 4942 | 2.71% |
| VBH | Bus | REAL | 176309 | 96.85% |
| VBH | Bus | UNBEKANNT | 228 | 0.13% |
| VBH | Bus | UNKNOWN | 0 | 0.00% |
| VBL | Bus | (empty) | 0 | 0.00% |
| VBL | Bus | ESTIMATED | 0 | 0.00% |
| VBL | Bus | FORECAST | 0 | 0.00% |
| VBL | Bus | GESCHAETZT | 15478 | 0.27% |
| VBL | Bus | PROGNOSE | 76696 | 1.33% |
| VBL | Bus | REAL | 5663749 | 98.27% |
| VBL | Bus | UNBEKANNT | 7614 | 0.13% |
| VBL | Bus | UNKNOWN | 0 | 0.00% |
| VBSG | BUS | (empty) | 0 | 0.00% |
| VBSG | BUS | ESTIMATED | 0 | 0.00% |
| VBSG | BUS | FORECAST | 0 | 0.00% |
| VBSG | BUS | GESCHAETZT | 852541 | 94.46% |
| VBSG | BUS | PROGNOSE | 10857 | 1.20% |
| VBSG | BUS | REAL | 39120 | 4.33% |
| VBSG | BUS | UNKNOWN | 0 | 0.00% |
| VBSG | Bus | (empty) | 0 | 0.00% |
| VBSG | Bus | ESTIMATED | 0 | 0.00% |
| VBSG | Bus | FORECAST | 0 | 0.00% |
| VBSG | Bus | GESCHAETZT | 4354 | 0.18% |
| VBSG | Bus | PROGNOSE | 50776 | 2.13% |
| VBSG | Bus | REAL | 2324918 | 97.48% |
| VBSG | Bus | UNBEKANNT | 4968 | 0.21% |
| VBSG | Bus | UNKNOWN | 0 | 0.00% |
| VBSH | Bus | (empty) | 0 | 0.00% |
| VBSH | Bus | ESTIMATED | 0 | 0.00% |
| VBSH | Bus | FORECAST | 0 | 0.00% |
| VBSH | Bus | GESCHAETZT | 5708 | 0.28% |
| VBSH | Bus | PROGNOSE | 20842 | 1.04% |
| VBSH | Bus | REAL | 1977678 | 98.59% |
| VBSH | Bus | UNBEKANNT | 1729 | 0.09% |
| VBSH | Bus | UNKNOWN | 0 | 0.00% |
| VBSH-rv | Bus | (empty) | 0 | 0.00% |
| VBSH-rv | Bus | ESTIMATED | 0 | 0.00% |
| VBSH-rv | Bus | FORECAST | 0 | 0.00% |
| VBSH-rv | Bus | GESCHAETZT | 18587 | 2.87% |
| VBSH-rv | Bus | PROGNOSE | 29036 | 4.49% |
| VBSH-rv | Bus | REAL | 569274 | 88.03% |
| VBSH-rv | Bus | UNBEKANNT | 29797 | 4.61% |
| VBSH-rv | Bus | UNKNOWN | 0 | 0.00% |
| VBZ | Bus | (empty) | 0 | 0.00% |
| VBZ | Bus | ESTIMATED | 0 | 0.00% |
| VBZ | Bus | FORECAST | 0 | 0.00% |
| VBZ | Bus | GESCHAETZT | 61869 | 0.54% |
| VBZ | Bus | PROGNOSE | 335555 | 2.95% |
| VBZ | Bus | REAL | 10953559 | 96.36% |
| VBZ | Bus | UNBEKANNT | 16261 | 0.14% |
| VBZ | Bus | UNKNOWN | 0 | 0.00% |
| VBZ    Fpl | Tram | (empty) | 0 | 0.00% |
| VBZ    Fpl | Tram | ESTIMATED | 0 | 0.00% |
| VBZ    Fpl | Tram | FORECAST | 0 | 0.00% |
| VBZ    Fpl | Tram | GESCHAETZT | 23584 | 0.28% |
| VBZ    Fpl | Tram | PROGNOSE | 423220 | 4.94% |
| VBZ    Fpl | Tram | REAL | 8098616 | 94.55% |
| VBZ    Fpl | Tram | UNBEKANNT | 19841 | 0.23% |
| VBZ    Fpl | Tram | UNKNOWN | 0 | 0.00% |
| VDBB | Zug | (empty) | 0 | 0.00% |
| VDBB | Zug | ESTIMATED | 0 | 0.00% |
| VDBB | Zug | FORECAST | 0 | 0.00% |
| VDBB | Zug | REAL | 3 | 2.63% |
| VDBB | Zug | UNBEKANNT | 111 | 97.37% |
| VDBB | Zug | UNKNOWN | 0 | 0.00% |
| VLM | Bus | (empty) | 0 | 0.00% |
| VLM | Bus | ESTIMATED | 0 | 0.00% |
| VLM | Bus | FORECAST | 0 | 0.00% |
| VLM | Bus | PROGNOSE | 157500 | 11.53% |
| VLM | Bus | REAL | 1208322 | 88.47% |
| VLM | Bus | UNBEKANNT | 21 | 0.00% |
| VLM | Bus | UNKNOWN | 0 | 0.00% |
| VMCV | Bus | (empty) | 0 | 0.00% |
| VMCV | Bus | ESTIMATED | 0 | 0.00% |
| VMCV | Bus | FORECAST | 0 | 0.00% |
| VMCV | Bus | GESCHAETZT | 3416 | 0.15% |
| VMCV | Bus | PROGNOSE | 50731 | 2.28% |
| VMCV | Bus | REAL | 2170512 | 97.57% |
| VMCV | Bus | UNKNOWN | 0 | 0.00% |
| VSK-bkk | Bus | (empty) | 0 | 0.00% |
| VSK-bkk | Bus | ESTIMATED | 0 | 0.00% |
| VSK-bkk | Bus | FORECAST | 0 | 0.00% |
| VSK-bkk | Bus | PROGNOSE | 27452 | 9.35% |
| VSK-bkk | Bus | REAL | 266106 | 90.65% |
| VSK-bkk | Bus | UNKNOWN | 0 | 0.00% |
| VZO | Bus | (empty) | 0 | 0.00% |
| VZO | Bus | ESTIMATED | 0 | 0.00% |
| VZO | Bus | FORECAST | 0 | 0.00% |
| VZO | Bus | GESCHAETZT | 21991 | 0.64% |
| VZO | Bus | PROGNOSE | 105685 | 3.06% |
| VZO | Bus | REAL | 3320199 | 96.18% |
| VZO | Bus | UNBEKANNT | 4199 | 0.12% |
| VZO | Bus | UNKNOWN | 0 | 0.00% |
| WAB | Zahnradbahn | (empty) | 0 | 0.00% |
| WAB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| WAB | Zahnradbahn | FORECAST | 0 | 0.00% |
| WAB | Zahnradbahn | PROGNOSE | 734 | 2.15% |
| WAB | Zahnradbahn | REAL | 32749 | 96.07% |
| WAB | Zahnradbahn | UNBEKANNT | 604 | 1.77% |
| WAB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| ZB | Zug | (empty) | 0 | 0.00% |
| ZB | Zug | ESTIMATED | 0 | 0.00% |
| ZB | Zug | FORECAST | 0 | 0.00% |
| ZB | Zug | PROGNOSE | 11828 | 4.58% |
| ZB | Zug | REAL | 232631 | 90.05% |
| ZB | Zug | UNBEKANNT | 13880 | 5.37% |
| ZB | Zug | UNKNOWN | 0 | 0.00% |
| ZB Bus Fpl | Bus | (empty) | 0 | 0.00% |
| ZB Bus Fpl | Bus | ESTIMATED | 0 | 0.00% |
| ZB Bus Fpl | Bus | FORECAST | 0 | 0.00% |
| ZB Bus Fpl | Bus | PROGNOSE | 4 | 0.45% |
| ZB Bus Fpl | Bus | REAL | 832 | 94.12% |
| ZB Bus Fpl | Bus | UNBEKANNT | 48 | 5.43% |
| ZB Bus Fpl | Bus | UNKNOWN | 0 | 0.00% |
| ZB-EV | Bus | (empty) | 0 | 0.00% |
| ZB-EV | Bus | ESTIMATED | 0 | 0.00% |
| ZB-EV | Bus | FORECAST | 0 | 0.00% |
| ZB-EV | Bus | PROGNOSE | 417 | 3.22% |
| ZB-EV | Bus | REAL | 12162 | 93.83% |
| ZB-EV | Bus | UNBEKANNT | 383 | 2.95% |
| ZB-EV | Bus | UNKNOWN | 0 | 0.00% |
| ZSSK | Zug | (empty) | 0 | 0.00% |
| ZSSK | Zug | ESTIMATED | 0 | 0.00% |
| ZSSK | Zug | FORECAST | 0 | 0.00% |
| ZSSK | Zug | REAL | 0 | 0.00% |
| ZSSK | Zug | UNBEKANNT | 464 | 100.00% |
| ZSSK | Zug | UNKNOWN | 0 | 0.00% |
| ZVB | Bus | (empty) | 0 | 0.00% |
| ZVB | Bus | ESTIMATED | 0 | 0.00% |
| ZVB | Bus | FORECAST | 0 | 0.00% |
| ZVB | Bus | GESCHAETZT | 11079 | 0.32% |
| ZVB | Bus | PROGNOSE | 35395 | 1.03% |
| ZVB | Bus | REAL | 3371916 | 98.58% |
| ZVB | Bus | UNBEKANNT | 2176 | 0.06% |
| ZVB | Bus | UNKNOWN | 0 | 0.00% |
| sbg034 | Bus | (empty) | 0 | 0.00% |
| sbg034 | Bus | ESTIMATED | 0 | 0.00% |
| sbg034 | Bus | FORECAST | 0 | 0.00% |
| sbg034 | Bus | PROGNOSE | 18610 | 34.20% |
| sbg034 | Bus | REAL | 35286 | 64.84% |
| sbg034 | Bus | UNBEKANNT | 520 | 0.96% |
| sbg034 | Bus | UNKNOWN | 0 | 0.00% |
| ÖBB | Zug | (empty) | 0 | 0.00% |
| ÖBB | Zug | ESTIMATED | 0 | 0.00% |
| ÖBB | Zug | FORECAST | 0 | 0.00% |
| ÖBB | Zug | PROGNOSE | 81618 | 35.11% |
| ÖBB | Zug | REAL | 0 | 0.00% |
| ÖBB | Zug | UNBEKANNT | 150867 | 64.89% |
| ÖBB | Zug | UNKNOWN | 0 | 0.00% |

## Operators with less than 50% REAL arrival coverage

| Operator | Rows | REAL share |
| --- | --- | --- |
| BC-cmBC | 346 | 0.00% |
| BLM | 14208 | 21.52% |
| CD | 26 | 0.00% |
| DB | 257285 | 0.01% |
| DB Regio | 26643 | 11.43% |
| DVZO | 322 | 0.00% |
| ES | 451 | 41.46% |
| FLX | 1495 | 0.00% |
| MBS | 1386 | 0.00% |
| MÁV-START | 695 | 0.00% |
| NS | 10 | 0.00% |
| NeTS-ÖBB | 44615 | 8.40% |
| Neu | 4 | 0.00% |
| SBB GmbH | 171572 | 5.97% |
| TRENORD | 52512 | 0.00% |
| Trenitalia | 43878 | 0.00% |
| VDBB | 114 | 2.63% |
| ZSSK | 464 | 0.00% |
| ÖBB | 232485 | 0.00% |

## Anomalies and flagged rows

| Condition | Rows |
| --- | --- |
| departure_before_arrival | 202148 |
| departure_before_planned | 12734788 |
| arrival_over_6_hours | 8459 |
| empty_stop_name | 1311262 |
| cancelled | 1689265 |
| pass_through | 11226 |

## Ambiguous DST hour on 2026-10-25, 02:00–02:59 local

| Operator | Rows |
| --- | --- |
| AAGL | 49 |
| AAGR | 10 |
| AAGS | 12 |
| AAGU | 64 |
| AB Auto | 62 |
| AB-EV | 0 |
| AB-ab | 48 |
| ABF | 0 |
| ABl | 0 |
| AFA | 0 |
| AMSA | 0 |
| ARAG | 117 |
| ARL | 0 |
| AS | 0 |
| ASL | 0 |
| ASM Auto | 27 |
| ASM-bti | 0 |
| ASM-rvo | 0 |
| ASM-snb | 0 |
| AVA-bd | 0 |
| AVA-ltb | 0 |
| AVA-wsb | 0 |
| AVA/Autwm | 0 |
| AVA/rbz | 38 |
| AVJ | 0 |
| AWA | 0 |
| BBA | 121 |
| BC-cmBC | 0 |
| BGU | 0 |
| BLAG | 33 |
| BLM | 0 |
| BLS-EV | 1 |
| BLS-bls | 0 |
| BLT | 622 |
| BLWE | 1 |
| BNP | 0 |
| BOB | 0 |
| BOB Auto | 0 |
| BOB-spb | 0 |
| BOGG | 91 |
| BOS | 42 |
| BRB | 0 |
| BRER | 64 |
| BS | 0 |
| BSU | 117 |
| BVB | 1209 |
| Bamert | 0 |
| BuS/cb | 103 |
| BuS/eb | 186 |
| CD | 0 |
| CJ | 0 |
| CJ Auto | 0 |
| DB | 0 |
| DB Regio | 0 |
| DFB | 0 |
| DVZO | 0 |
| ES | 0 |
| FART | 0 |
| FART Auto | 0 |
| FB | 69 |
| FLP | 4 |
| FLX | 0 |
| FRG | 0 |
| GDLZ | 0 |
| GGB | 0 |
| JB | 0 |
| LEB | 17 |
| LLB | 0 |
| MBC | 0 |
| MBC Auto | 44 |
| MBS | 0 |
| MG | 0 |
| MGB-EV | 0 |
| MGB-bvz | 4 |
| MGB-fo | 0 |
| MGB/Autofo | 0 |
| MGsa | 0 |
| MOB | 0 |
| MVR-cev | 0 |
| MVR-mtgn | 0 |
| MÁV-START | 0 |
| NS | 0 |
| NStCM | 0 |
| NeTS-ÖBB | 0 |
| Neu | 0 |
| OBSM | 0 |
| OGS | 0 |
| PAG | 3342 |
| PAG/BCS | 0 |
| PB | 0 |
| RA | 0 |
| RA/bus | 0 |
| RB | 0 |
| RBL | 85 |
| RBS | 0 |
| RBS Auto | 136 |
| REGO | 70 |
| RVBW | 114 |
| RhB | 0 |
| RhB Auto | 0 |
| SBB | 1206 |
| SBB GmbH | 4 |
| SBB-EV | 0 |
| SBF | 0 |
| SBW | 985 |
| SMC | 0 |
| SNCF | 0 |
| SNL Auto | 0 |
| SOB-sob | 0 |
| STI | 240 |
| STI Berg | 0 |
| STI-gwb | 0 |
| SVB Auto | 264 |
| SZU | 92 |
| SZU Auto | 335 |
| THURBO | 460 |
| TL | 291 |
| TMR-EV | 0 |
| TMR-mc | 0 |
| TPC | 30 |
| TPC Auto | 144 |
| TPF | 0 |
| TPF Auto | 832 |
| TPG | 3509 |
| TPL | 0 |
| TPN | 88 |
| TR | 0 |
| TRAVYS | 0 |
| TRAVYS/oc | 4 |
| TRAVYSAuto | 0 |
| TRENORD | 0 |
| TRN-cmn | 0 |
| TRN-rvt | 0 |
| TRN-tn | 0 |
| TRN/Autovr | 14 |
| TRN/Autrvt | 52 |
| TRN/tc | 0 |
| TSD-asdt | 0 |
| Trenitalia | 0 |
| VB | 62 |
| VBD | 0 |
| VBG | 347 |
| VBH | 0 |
| VBL | 587 |
| VBSG | 139 |
| VBSH | 55 |
| VBSH-rv | 21 |
| VBZ | 3202 |
| VBZ    Fpl | 0 |
| VDBB | 0 |
| VLM | 143 |
| VMCV | 177 |
| VSK-bkk | 0 |
| VZO | 443 |
| WAB | 3 |
| ZB | 0 |
| ZB Bus Fpl | 0 |
| ZB-EV | 0 |
| ZSSK | 0 |
| ZVB | 350 |
| sbg034 | 0 |
| ÖBB | 34 |

A row is counted once if any of its four timestamps falls in either fold.

- duckdb 2.0.1
- pyarrow 26.0.1
- pyyaml 6.0.4
