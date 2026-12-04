# Data-quality report

**I5 PASS** · 93.57% (3,565,177 of 3,810,367 arrivals)

Operating days 2026-10-01 through 2026-10-28 (inclusive). Punctual means strictly less than 3 minutes late. I5 uses the preregistered interval [80%, 99%]. It counts regular, stopping train arrivals with REAL status and both planned and actual arrival times. It excludes cancellations and arrivals whose planned or actual arrival falls in the ambiguous DST hour. A cancellation has no observed delay for I5. In SRQ3 it counts as a missed connection under D-023.

Product, anomaly and DST counts cover all stop-event rows in the study period. Timestamp anomaly counts compare available timestamps, including forecasts.

Arrival-status shares cover rows with a planned arrival across all products. The list of operators below 50% REAL coverage applies the study product, additional-trip and pass-through filters.

Stop-event rows without a planned arrival: 4,027,737.

Blank arrival statuses are recovered from the matching local CSVs.

## Cumulative filters

| Filter | Before | After |
| --- | --- | --- |
| period | 67310514 | 67310514 |
| scope_products | 67310514 | 4931366 |
| exclude_additional_trips | 4931366 | 4877332 |
| exclude_pass_through | 4877332 | 4874990 |
| has_arrival | 4874990 | 4448202 |
| keep_status | 4448202 | 3811135 |
| measurable_real_arrival | 3811135 | 3810367 |

## Product counts

| PRODUKT_ID | VERKEHRSMITTEL_TEXT | Rows |
| --- | --- | --- |
|  | EC | 2 |
|  | EXT | 3 |
|  | IC | 22 |
|  | IR | 9 |
|  | R | 22 |
|  | RE | 8 |
|  | S | 31 |
|  | SN | 13 |
|  | TER | 19 |
| BUS | B | 699281 |
| BUS | BN | 1241 |
| Bus | B | 54631222 |
| Bus | BN | 162742 |
| Bus | BUS | 5747 |
| Bus | Bus | 18037 |
| Bus | CAR | 1895 |
| Bus | EV | 29825 |
| Bus | EV1 | 1056 |
| Bus | NFB | 572 |
| Metro | M | 126466 |
| Schiff | BAT | 20538 |
| Tram | B | 87 |
| Tram | T | 6632406 |
| Zahnradbahn | CC | 47904 |
| Zug |  | 15 |
| Zug | AG | 88 |
| Zug | ATZ | 6856 |
| Zug | D | 644 |
| Zug | EC | 19542 |
| Zug | EN | 272 |
| Zug | EXT | 2186 |
| Zug | FLX | 377 |
| Zug | IC | 99914 |
| Zug | ICE | 20843 |
| Zug | IR | 239071 |
| Zug | NJ | 4927 |
| Zug | PE | 36043 |
| Zug | R | 970043 |
| Zug | RB | 33966 |
| Zug | RE | 299397 |
| Zug | RJ | 992 |
| Zug | RJX | 12042 |
| Zug | S | 3065630 |
| Zug | SN | 18092 |
| Zug | TER | 88056 |
| Zug | TGV | 11613 |
| Zug | ZUG | 757 |

## Arrival status by operator and product

| Operator | Product | Status | Rows | Share |
| --- | --- | --- | --- | --- |
| AAGL | Bus | (empty) | 0 | 0.00% |
| AAGL | Bus | ESTIMATED | 0 | 0.00% |
| AAGL | Bus | FORECAST | 0 | 0.00% |
| AAGL | Bus | PROGNOSE | 34478 | 8.63% |
| AAGL | Bus | REAL | 365217 | 91.37% |
| AAGL | Bus | UNBEKANNT | 3 | 0.00% |
| AAGL | Bus | UNKNOWN | 0 | 0.00% |
| AAGR | Bus | (empty) | 0 | 0.00% |
| AAGR | Bus | ESTIMATED | 0 | 0.00% |
| AAGR | Bus | FORECAST | 0 | 0.00% |
| AAGR | Bus | GESCHAETZT | 1652 | 0.53% |
| AAGR | Bus | PROGNOSE | 6048 | 1.94% |
| AAGR | Bus | REAL | 301248 | 96.86% |
| AAGR | Bus | UNBEKANNT | 2077 | 0.67% |
| AAGR | Bus | UNKNOWN | 0 | 0.00% |
| AAGS | Bus | (empty) | 0 | 0.00% |
| AAGS | Bus | ESTIMATED | 0 | 0.00% |
| AAGS | Bus | FORECAST | 0 | 0.00% |
| AAGS | Bus | GESCHAETZT | 24 | 0.01% |
| AAGS | Bus | PROGNOSE | 16339 | 3.86% |
| AAGS | Bus | REAL | 406616 | 96.13% |
| AAGS | Bus | UNKNOWN | 0 | 0.00% |
| AAGU | Bus | (empty) | 0 | 0.00% |
| AAGU | Bus | ESTIMATED | 0 | 0.00% |
| AAGU | Bus | FORECAST | 0 | 0.00% |
| AAGU | Bus | GESCHAETZT | 1419 | 0.58% |
| AAGU | Bus | PROGNOSE | 4591 | 1.86% |
| AAGU | Bus | REAL | 240257 | 97.40% |
| AAGU | Bus | UNBEKANNT | 406 | 0.16% |
| AAGU | Bus | UNKNOWN | 0 | 0.00% |
| AB Auto | Bus | (empty) | 0 | 0.00% |
| AB Auto | Bus | ESTIMATED | 0 | 0.00% |
| AB Auto | Bus | FORECAST | 0 | 0.00% |
| AB Auto | Bus | PROGNOSE | 394 | 16.71% |
| AB Auto | Bus | REAL | 1960 | 83.12% |
| AB Auto | Bus | UNBEKANNT | 4 | 0.17% |
| AB Auto | Bus | UNKNOWN | 0 | 0.00% |
| AB-EV | Bus | (empty) | 0 | 0.00% |
| AB-EV | Bus | ESTIMATED | 0 | 0.00% |
| AB-EV | Bus | FORECAST | 0 | 0.00% |
| AB-EV | Bus | REAL | 10 | 50.00% |
| AB-EV | Bus | UNBEKANNT | 10 | 50.00% |
| AB-EV | Bus | UNKNOWN | 0 | 0.00% |
| AB-ab | Zug | (empty) | 0 | 0.00% |
| AB-ab | Zug | ESTIMATED | 0 | 0.00% |
| AB-ab | Zug | FORECAST | 0 | 0.00% |
| AB-ab | Zug | PROGNOSE | 883 | 0.66% |
| AB-ab | Zug | REAL | 130122 | 97.07% |
| AB-ab | Zug | UNBEKANNT | 3038 | 2.27% |
| AB-ab | Zug | UNKNOWN | 0 | 0.00% |
| ABF | Bus | (empty) | 0 | 0.00% |
| ABF | Bus | ESTIMATED | 0 | 0.00% |
| ABF | Bus | FORECAST | 0 | 0.00% |
| ABF | Bus | PROGNOSE | 2611 | 6.93% |
| ABF | Bus | REAL | 35077 | 93.07% |
| ABF | Bus | UNKNOWN | 0 | 0.00% |
| ABl | Bus | (empty) | 0 | 0.00% |
| ABl | Bus | ESTIMATED | 0 | 0.00% |
| ABl | Bus | FORECAST | 0 | 0.00% |
| ABl | Bus | GESCHAETZT | 1144 | 1.81% |
| ABl | Bus | PROGNOSE | 2567 | 4.07% |
| ABl | Bus | REAL | 59416 | 94.12% |
| ABl | Bus | UNKNOWN | 0 | 0.00% |
| AFA | Bus | (empty) | 0 | 0.00% |
| AFA | Bus | ESTIMATED | 0 | 0.00% |
| AFA | Bus | FORECAST | 0 | 0.00% |
| AFA | Bus | PROGNOSE | 2014 | 4.86% |
| AFA | Bus | REAL | 39462 | 95.14% |
| AFA | Bus | UNKNOWN | 0 | 0.00% |
| AMSA | Bus | (empty) | 0 | 0.00% |
| AMSA | Bus | ESTIMATED | 0 | 0.00% |
| AMSA | Bus | FORECAST | 0 | 0.00% |
| AMSA | Bus | GESCHAETZT | 6117 | 3.11% |
| AMSA | Bus | PROGNOSE | 2542 | 1.29% |
| AMSA | Bus | REAL | 187964 | 95.60% |
| AMSA | Bus | UNKNOWN | 0 | 0.00% |
| ARAG | Bus | (empty) | 0 | 0.00% |
| ARAG | Bus | ESTIMATED | 0 | 0.00% |
| ARAG | Bus | FORECAST | 0 | 0.00% |
| ARAG | Bus | GESCHAETZT | 834 | 0.44% |
| ARAG | Bus | PROGNOSE | 4433 | 2.33% |
| ARAG | Bus | REAL | 184919 | 97.07% |
| ARAG | Bus | UNBEKANNT | 311 | 0.16% |
| ARAG | Bus | UNKNOWN | 0 | 0.00% |
| ARL | Bus | (empty) | 0 | 0.00% |
| ARL | Bus | ESTIMATED | 0 | 0.00% |
| ARL | Bus | FORECAST | 0 | 0.00% |
| ARL | Bus | GESCHAETZT | 2416 | 2.05% |
| ARL | Bus | PROGNOSE | 375 | 0.32% |
| ARL | Bus | REAL | 114960 | 97.63% |
| ARL | Bus | UNKNOWN | 0 | 0.00% |
| AS | Bus | (empty) | 0 | 0.00% |
| AS | Bus | ESTIMATED | 0 | 0.00% |
| AS | Bus | FORECAST | 0 | 0.00% |
| AS | Bus | PROGNOSE | 4250 | 12.22% |
| AS | Bus | REAL | 30540 | 87.78% |
| AS | Bus | UNBEKANNT | 1 | 0.00% |
| AS | Bus | UNKNOWN | 0 | 0.00% |
| ASL | Bus | (empty) | 0 | 0.00% |
| ASL | Bus | ESTIMATED | 0 | 0.00% |
| ASL | Bus | FORECAST | 0 | 0.00% |
| ASL | Bus | PROGNOSE | 139 | 8.52% |
| ASL | Bus | REAL | 1234 | 75.61% |
| ASL | Bus | UNBEKANNT | 259 | 15.87% |
| ASL | Bus | UNKNOWN | 0 | 0.00% |
| ASM Auto | Bus | (empty) | 0 | 0.00% |
| ASM Auto | Bus | ESTIMATED | 0 | 0.00% |
| ASM Auto | Bus | FORECAST | 0 | 0.00% |
| ASM Auto | Bus | GESCHAETZT | 21903 | 8.05% |
| ASM Auto | Bus | PROGNOSE | 3097 | 1.14% |
| ASM Auto | Bus | REAL | 246971 | 90.77% |
| ASM Auto | Bus | UNBEKANNT | 109 | 0.04% |
| ASM Auto | Bus | UNKNOWN | 0 | 0.00% |
| ASM-bti | Zug | (empty) | 0 | 0.00% |
| ASM-bti | Zug | ESTIMATED | 0 | 0.00% |
| ASM-bti | Zug | FORECAST | 0 | 0.00% |
| ASM-bti | Zug | PROGNOSE | 2109 | 5.88% |
| ASM-bti | Zug | REAL | 33046 | 92.12% |
| ASM-bti | Zug | UNBEKANNT | 717 | 2.00% |
| ASM-bti | Zug | UNKNOWN | 0 | 0.00% |
| ASM-rvo | Zug | (empty) | 0 | 0.00% |
| ASM-rvo | Zug | ESTIMATED | 0 | 0.00% |
| ASM-rvo | Zug | FORECAST | 0 | 0.00% |
| ASM-rvo | Zug | PROGNOSE | 583 | 3.87% |
| ASM-rvo | Zug | REAL | 14452 | 95.94% |
| ASM-rvo | Zug | UNBEKANNT | 29 | 0.19% |
| ASM-rvo | Zug | UNKNOWN | 0 | 0.00% |
| ASM-snb | Zug | (empty) | 0 | 0.00% |
| ASM-snb | Zug | ESTIMATED | 0 | 0.00% |
| ASM-snb | Zug | FORECAST | 0 | 0.00% |
| ASM-snb | Zug | PROGNOSE | 2491 | 4.90% |
| ASM-snb | Zug | REAL | 48180 | 94.74% |
| ASM-snb | Zug | UNBEKANNT | 185 | 0.36% |
| ASM-snb | Zug | UNKNOWN | 0 | 0.00% |
| AVA-bd | Zug | (empty) | 0 | 0.00% |
| AVA-bd | Zug | ESTIMATED | 0 | 0.00% |
| AVA-bd | Zug | FORECAST | 0 | 0.00% |
| AVA-bd | Zug | PROGNOSE | 201 | 0.28% |
| AVA-bd | Zug | REAL | 72189 | 99.59% |
| AVA-bd | Zug | UNBEKANNT | 96 | 0.13% |
| AVA-bd | Zug | UNKNOWN | 0 | 0.00% |
| AVA-ltb | Tram | (empty) | 0 | 0.00% |
| AVA-ltb | Tram | ESTIMATED | 0 | 0.00% |
| AVA-ltb | Tram | FORECAST | 0 | 0.00% |
| AVA-ltb | Tram | GESCHAETZT | 49 | 0.04% |
| AVA-ltb | Tram | PROGNOSE | 1957 | 1.77% |
| AVA-ltb | Tram | REAL | 108515 | 98.03% |
| AVA-ltb | Tram | UNBEKANNT | 170 | 0.15% |
| AVA-ltb | Tram | UNKNOWN | 0 | 0.00% |
| AVA-wsb | Zug | (empty) | 0 | 0.00% |
| AVA-wsb | Zug | ESTIMATED | 0 | 0.00% |
| AVA-wsb | Zug | FORECAST | 0 | 0.00% |
| AVA-wsb | Zug | PROGNOSE | 112 | 0.09% |
| AVA-wsb | Zug | REAL | 122419 | 99.87% |
| AVA-wsb | Zug | UNBEKANNT | 45 | 0.04% |
| AVA-wsb | Zug | UNKNOWN | 0 | 0.00% |
| AVA/Autwm | Bus | (empty) | 0 | 0.00% |
| AVA/Autwm | Bus | ESTIMATED | 0 | 0.00% |
| AVA/Autwm | Bus | FORECAST | 0 | 0.00% |
| AVA/Autwm | Bus | GESCHAETZT | 776 | 1.61% |
| AVA/Autwm | Bus | PROGNOSE | 6500 | 13.47% |
| AVA/Autwm | Bus | REAL | 40845 | 84.66% |
| AVA/Autwm | Bus | UNBEKANNT | 127 | 0.26% |
| AVA/Autwm | Bus | UNKNOWN | 0 | 0.00% |
| AVA/rbz | Bus | (empty) | 0 | 0.00% |
| AVA/rbz | Bus | ESTIMATED | 0 | 0.00% |
| AVA/rbz | Bus | FORECAST | 0 | 0.00% |
| AVA/rbz | Bus | GESCHAETZT | 8265 | 3.13% |
| AVA/rbz | Bus | PROGNOSE | 7217 | 2.73% |
| AVA/rbz | Bus | REAL | 247299 | 93.71% |
| AVA/rbz | Bus | UNBEKANNT | 1113 | 0.42% |
| AVA/rbz | Bus | UNKNOWN | 0 | 0.00% |
| AVJ | Bus | (empty) | 0 | 0.00% |
| AVJ | Bus | ESTIMATED | 0 | 0.00% |
| AVJ | Bus | FORECAST | 0 | 0.00% |
| AVJ | Bus | PROGNOSE | 4496 | 26.72% |
| AVJ | Bus | REAL | 0 | 0.00% |
| AVJ | Bus | UNBEKANNT | 12333 | 73.28% |
| AVJ | Bus | UNKNOWN | 0 | 0.00% |
| AWA | Bus | (empty) | 0 | 0.00% |
| AWA | Bus | ESTIMATED | 0 | 0.00% |
| AWA | Bus | FORECAST | 0 | 0.00% |
| AWA | Bus | PROGNOSE | 2200 | 7.42% |
| AWA | Bus | REAL | 27443 | 92.58% |
| AWA | Bus | UNBEKANNT | 1 | 0.00% |
| AWA | Bus | UNKNOWN | 0 | 0.00% |
| BBA | Bus | (empty) | 0 | 0.00% |
| BBA | Bus | ESTIMATED | 0 | 0.00% |
| BBA | Bus | FORECAST | 0 | 0.00% |
| BBA | Bus | GESCHAETZT | 36554 | 8.20% |
| BBA | Bus | PROGNOSE | 6778 | 1.52% |
| BBA | Bus | REAL | 401575 | 90.12% |
| BBA | Bus | UNBEKANNT | 716 | 0.16% |
| BBA | Bus | UNKNOWN | 0 | 0.00% |
| BC-cmBC | Zug | (empty) | 0 | 0.00% |
| BC-cmBC | Zug | ESTIMATED | 0 | 0.00% |
| BC-cmBC | Zug | FORECAST | 0 | 0.00% |
| BC-cmBC | Zug | REAL | 0 | 0.00% |
| BC-cmBC | Zug | UNBEKANNT | 197 | 100.00% |
| BC-cmBC | Zug | UNKNOWN | 0 | 0.00% |
| BGU | Bus | (empty) | 0 | 0.00% |
| BGU | Bus | ESTIMATED | 0 | 0.00% |
| BGU | Bus | FORECAST | 0 | 0.00% |
| BGU | Bus | GESCHAETZT | 4103 | 1.70% |
| BGU | Bus | PROGNOSE | 5493 | 2.28% |
| BGU | Bus | REAL | 230912 | 95.73% |
| BGU | Bus | UNBEKANNT | 698 | 0.29% |
| BGU | Bus | UNKNOWN | 0 | 0.00% |
| BLAG | BUS | (empty) | 0 | 0.00% |
| BLAG | BUS | ESTIMATED | 0 | 0.00% |
| BLAG | BUS | FORECAST | 0 | 0.00% |
| BLAG | BUS | GESCHAETZT | 322703 | 87.79% |
| BLAG | BUS | PROGNOSE | 38193 | 10.39% |
| BLAG | BUS | REAL | 0 | 0.00% |
| BLAG | BUS | UNBEKANNT | 6688 | 1.82% |
| BLAG | BUS | UNKNOWN | 0 | 0.00% |
| BLM | Zug | (empty) | 0 | 0.00% |
| BLM | Zug | ESTIMATED | 0 | 0.00% |
| BLM | Zug | FORECAST | 0 | 0.00% |
| BLM | Zug | REAL | 0 | 0.00% |
| BLM | Zug | UNBEKANNT | 4500 | 100.00% |
| BLM | Zug | UNKNOWN | 0 | 0.00% |
| BLS-EV | Bus | (empty) | 0 | 0.00% |
| BLS-EV | Bus | ESTIMATED | 0 | 0.00% |
| BLS-EV | Bus | FORECAST | 0 | 0.00% |
| BLS-EV | Bus | PROGNOSE | 49 | 4.70% |
| BLS-EV | Bus | REAL | 988 | 94.82% |
| BLS-EV | Bus | UNBEKANNT | 5 | 0.48% |
| BLS-EV | Bus | UNKNOWN | 0 | 0.00% |
| BLS-bls |  | (empty) | 0 | 0.00% |
| BLS-bls |  | ESTIMATED | 0 | 0.00% |
| BLS-bls |  | FORECAST | 0 | 0.00% |
| BLS-bls |  | REAL | 0 | 0.00% |
| BLS-bls |  | UNBEKANNT | 22 | 100.00% |
| BLS-bls |  | UNKNOWN | 0 | 0.00% |
| BLS-bls | Zug | (empty) | 0 | 0.00% |
| BLS-bls | Zug | ESTIMATED | 0 | 0.00% |
| BLS-bls | Zug | FORECAST | 0 | 0.00% |
| BLS-bls | Zug | PROGNOSE | 3133 | 0.77% |
| BLS-bls | Zug | REAL | 387093 | 94.84% |
| BLS-bls | Zug | UNBEKANNT | 17948 | 4.40% |
| BLS-bls | Zug | UNKNOWN | 0 | 0.00% |
| BLT | Bus | (empty) | 0 | 0.00% |
| BLT | Bus | ESTIMATED | 0 | 0.00% |
| BLT | Bus | FORECAST | 0 | 0.00% |
| BLT | Bus | GESCHAETZT | 4876 | 0.66% |
| BLT | Bus | PROGNOSE | 15435 | 2.09% |
| BLT | Bus | REAL | 718406 | 97.18% |
| BLT | Bus | UNBEKANNT | 511 | 0.07% |
| BLT | Bus | UNKNOWN | 0 | 0.00% |
| BLT | Tram | (empty) | 0 | 0.00% |
| BLT | Tram | ESTIMATED | 0 | 0.00% |
| BLT | Tram | FORECAST | 0 | 0.00% |
| BLT | Tram | GESCHAETZT | 1062 | 0.22% |
| BLT | Tram | PROGNOSE | 12615 | 2.62% |
| BLT | Tram | REAL | 467882 | 97.12% |
| BLT | Tram | UNBEKANNT | 210 | 0.04% |
| BLT | Tram | UNKNOWN | 0 | 0.00% |
| BLWE | Bus | (empty) | 0 | 0.00% |
| BLWE | Bus | ESTIMATED | 0 | 0.00% |
| BLWE | Bus | FORECAST | 0 | 0.00% |
| BLWE | Bus | PROGNOSE | 3566 | 7.60% |
| BLWE | Bus | REAL | 43368 | 92.40% |
| BLWE | Bus | UNKNOWN | 0 | 0.00% |
| BNP | Bus | (empty) | 0 | 0.00% |
| BNP | Bus | ESTIMATED | 0 | 0.00% |
| BNP | Bus | FORECAST | 0 | 0.00% |
| BNP | Bus | GESCHAETZT | 12247 | 9.10% |
| BNP | Bus | PROGNOSE | 76893 | 57.15% |
| BNP | Bus | REAL | 45412 | 33.75% |
| BNP | Bus | UNKNOWN | 0 | 0.00% |
| BOB | Bus | (empty) | 0 | 0.00% |
| BOB | Bus | ESTIMATED | 0 | 0.00% |
| BOB | Bus | FORECAST | 0 | 0.00% |
| BOB | Bus | PROGNOSE | 18 | 75.00% |
| BOB | Bus | REAL | 0 | 0.00% |
| BOB | Bus | UNBEKANNT | 6 | 25.00% |
| BOB | Bus | UNKNOWN | 0 | 0.00% |
| BOB | Zug | (empty) | 0 | 0.00% |
| BOB | Zug | ESTIMATED | 0 | 0.00% |
| BOB | Zug | FORECAST | 0 | 0.00% |
| BOB | Zug | PROGNOSE | 332 | 1.50% |
| BOB | Zug | REAL | 21506 | 97.24% |
| BOB | Zug | UNBEKANNT | 278 | 1.26% |
| BOB | Zug | UNKNOWN | 0 | 0.00% |
| BOB Auto | Bus | (empty) | 0 | 0.00% |
| BOB Auto | Bus | ESTIMATED | 0 | 0.00% |
| BOB Auto | Bus | FORECAST | 0 | 0.00% |
| BOB Auto | Bus | PROGNOSE | 3 | 0.31% |
| BOB Auto | Bus | REAL | 953 | 99.69% |
| BOB Auto | Bus | UNKNOWN | 0 | 0.00% |
| BOB-spb | Zahnradbahn | (empty) | 0 | 0.00% |
| BOB-spb | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| BOB-spb | Zahnradbahn | FORECAST | 0 | 0.00% |
| BOB-spb | Zahnradbahn | REAL | 0 | 0.00% |
| BOB-spb | Zahnradbahn | UNBEKANNT | 1444 | 100.00% |
| BOB-spb | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| BOGG | Bus | (empty) | 0 | 0.00% |
| BOGG | Bus | ESTIMATED | 0 | 0.00% |
| BOGG | Bus | FORECAST | 0 | 0.00% |
| BOGG | Bus | GESCHAETZT | 17326 | 3.74% |
| BOGG | Bus | PROGNOSE | 7766 | 1.67% |
| BOGG | Bus | REAL | 437421 | 94.30% |
| BOGG | Bus | UNBEKANNT | 1340 | 0.29% |
| BOGG | Bus | UNKNOWN | 0 | 0.00% |
| BOS | Bus | (empty) | 0 | 0.00% |
| BOS | Bus | ESTIMATED | 0 | 0.00% |
| BOS | Bus | FORECAST | 0 | 0.00% |
| BOS | Bus | PROGNOSE | 95188 | 9.09% |
| BOS | Bus | REAL | 952207 | 90.91% |
| BOS | Bus | UNBEKANNT | 15 | 0.00% |
| BOS | Bus | UNKNOWN | 0 | 0.00% |
| BRB | Zahnradbahn | (empty) | 0 | 0.00% |
| BRB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| BRB | Zahnradbahn | FORECAST | 0 | 0.00% |
| BRB | Zahnradbahn | REAL | 0 | 0.00% |
| BRB | Zahnradbahn | UNBEKANNT | 800 | 100.00% |
| BRB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| BRER | Bus | (empty) | 0 | 0.00% |
| BRER | Bus | ESTIMATED | 0 | 0.00% |
| BRER | Bus | FORECAST | 0 | 0.00% |
| BRER | Bus | PROGNOSE | 9640 | 6.57% |
| BRER | Bus | REAL | 137002 | 93.43% |
| BRER | Bus | UNKNOWN | 0 | 0.00% |
| BS | Bus | (empty) | 0 | 0.00% |
| BS | Bus | ESTIMATED | 0 | 0.00% |
| BS | Bus | FORECAST | 0 | 0.00% |
| BS | Bus | PROGNOSE | 7479 | 10.80% |
| BS | Bus | REAL | 61783 | 89.20% |
| BS | Bus | UNKNOWN | 0 | 0.00% |
| BSU | Bus | (empty) | 0 | 0.00% |
| BSU | Bus | ESTIMATED | 0 | 0.00% |
| BSU | Bus | FORECAST | 0 | 0.00% |
| BSU | Bus | GESCHAETZT | 3942 | 1.03% |
| BSU | Bus | PROGNOSE | 6998 | 1.84% |
| BSU | Bus | REAL | 367944 | 96.59% |
| BSU | Bus | UNBEKANNT | 2067 | 0.54% |
| BSU | Bus | UNKNOWN | 0 | 0.00% |
| BVB | Bus | (empty) | 0 | 0.00% |
| BVB | Bus | ESTIMATED | 0 | 0.00% |
| BVB | Bus | FORECAST | 0 | 0.00% |
| BVB | Bus | GESCHAETZT | 5034 | 0.44% |
| BVB | Bus | PROGNOSE | 18924 | 1.65% |
| BVB | Bus | REAL | 1119520 | 97.73% |
| BVB | Bus | UNBEKANNT | 2073 | 0.18% |
| BVB | Bus | UNKNOWN | 0 | 0.00% |
| BVB | Tram | (empty) | 0 | 0.00% |
| BVB | Tram | ESTIMATED | 0 | 0.00% |
| BVB | Tram | FORECAST | 0 | 0.00% |
| BVB | Tram | GESCHAETZT | 2715 | 0.21% |
| BVB | Tram | PROGNOSE | 31566 | 2.40% |
| BVB | Tram | REAL | 1278720 | 97.32% |
| BVB | Tram | UNBEKANNT | 951 | 0.07% |
| BVB | Tram | UNKNOWN | 0 | 0.00% |
| Bamert | Bus | (empty) | 0 | 0.00% |
| Bamert | Bus | ESTIMATED | 0 | 0.00% |
| Bamert | Bus | FORECAST | 0 | 0.00% |
| Bamert | Bus | PROGNOSE | 2108 | 5.55% |
| Bamert | Bus | REAL | 35848 | 94.45% |
| Bamert | Bus | UNKNOWN | 0 | 0.00% |
| BuS/cb | Bus | (empty) | 0 | 0.00% |
| BuS/cb | Bus | ESTIMATED | 0 | 0.00% |
| BuS/cb | Bus | FORECAST | 0 | 0.00% |
| BuS/cb | Bus | GESCHAETZT | 5461 | 1.43% |
| BuS/cb | Bus | PROGNOSE | 10742 | 2.81% |
| BuS/cb | Bus | REAL | 365191 | 95.52% |
| BuS/cb | Bus | UNBEKANNT | 927 | 0.24% |
| BuS/cb | Bus | UNKNOWN | 0 | 0.00% |
| BuS/eb | Bus | (empty) | 0 | 0.00% |
| BuS/eb | Bus | ESTIMATED | 0 | 0.00% |
| BuS/eb | Bus | FORECAST | 0 | 0.00% |
| BuS/eb | Bus | GESCHAETZT | 827 | 0.49% |
| BuS/eb | Bus | PROGNOSE | 4180 | 2.50% |
| BuS/eb | Bus | REAL | 162099 | 96.90% |
| BuS/eb | Bus | UNBEKANNT | 173 | 0.10% |
| BuS/eb | Bus | UNKNOWN | 0 | 0.00% |
| CD | Zug | (empty) | 0 | 0.00% |
| CD | Zug | ESTIMATED | 0 | 0.00% |
| CD | Zug | FORECAST | 0 | 0.00% |
| CD | Zug | REAL | 0 | 0.00% |
| CD | Zug | UNBEKANNT | 12 | 100.00% |
| CD | Zug | UNKNOWN | 0 | 0.00% |
| CJ | Zug | (empty) | 0 | 0.00% |
| CJ | Zug | ESTIMATED | 0 | 0.00% |
| CJ | Zug | FORECAST | 0 | 0.00% |
| CJ | Zug | PROGNOSE | 833 | 3.32% |
| CJ | Zug | REAL | 20684 | 82.36% |
| CJ | Zug | UNBEKANNT | 3598 | 14.33% |
| CJ | Zug | UNKNOWN | 0 | 0.00% |
| CJ Auto | Bus | (empty) | 0 | 0.00% |
| CJ Auto | Bus | ESTIMATED | 0 | 0.00% |
| CJ Auto | Bus | FORECAST | 0 | 0.00% |
| CJ Auto | Bus | PROGNOSE | 1265 | 7.72% |
| CJ Auto | Bus | REAL | 15124 | 92.28% |
| CJ Auto | Bus | UNKNOWN | 0 | 0.00% |
| DB | Zug | (empty) | 0 | 0.00% |
| DB | Zug | ESTIMATED | 0 | 0.00% |
| DB | Zug | FORECAST | 0 | 0.00% |
| DB | Zug | PROGNOSE | 61775 | 90.68% |
| DB | Zug | REAL | 13 | 0.02% |
| DB | Zug | UNBEKANNT | 6338 | 9.30% |
| DB | Zug | UNKNOWN | 0 | 0.00% |
| DB Regio | Zug | (empty) | 0 | 0.00% |
| DB Regio | Zug | ESTIMATED | 0 | 0.00% |
| DB Regio | Zug | FORECAST | 0 | 0.00% |
| DB Regio | Zug | PROGNOSE | 3669 | 78.08% |
| DB Regio | Zug | REAL | 965 | 20.54% |
| DB Regio | Zug | UNBEKANNT | 65 | 1.38% |
| DB Regio | Zug | UNKNOWN | 0 | 0.00% |
| DVZO | Zug | (empty) | 0 | 0.00% |
| DVZO | Zug | ESTIMATED | 0 | 0.00% |
| DVZO | Zug | FORECAST | 0 | 0.00% |
| DVZO | Zug | PROGNOSE | 1 | 0.54% |
| DVZO | Zug | REAL | 0 | 0.00% |
| DVZO | Zug | UNBEKANNT | 183 | 99.46% |
| DVZO | Zug | UNKNOWN | 0 | 0.00% |
| ES | Zug | (empty) | 0 | 0.00% |
| ES | Zug | ESTIMATED | 0 | 0.00% |
| ES | Zug | FORECAST | 0 | 0.00% |
| ES | Zug | PROGNOSE | 11 | 8.94% |
| ES | Zug | REAL | 50 | 40.65% |
| ES | Zug | UNBEKANNT | 62 | 50.41% |
| ES | Zug | UNKNOWN | 0 | 0.00% |
| FART | Zug | (empty) | 0 | 0.00% |
| FART | Zug | ESTIMATED | 0 | 0.00% |
| FART | Zug | FORECAST | 0 | 0.00% |
| FART | Zug | PROGNOSE | 1984 | 13.36% |
| FART | Zug | REAL | 12824 | 86.39% |
| FART | Zug | UNBEKANNT | 37 | 0.25% |
| FART | Zug | UNKNOWN | 0 | 0.00% |
| FART Auto | Bus | (empty) | 0 | 0.00% |
| FART Auto | Bus | ESTIMATED | 0 | 0.00% |
| FART Auto | Bus | FORECAST | 0 | 0.00% |
| FART Auto | Bus | GESCHAETZT | 8640 | 1.81% |
| FART Auto | Bus | PROGNOSE | 6434 | 1.35% |
| FART Auto | Bus | REAL | 462227 | 96.84% |
| FART Auto | Bus | UNKNOWN | 0 | 0.00% |
| FB | Tram | (empty) | 0 | 0.00% |
| FB | Tram | ESTIMATED | 0 | 0.00% |
| FB | Tram | FORECAST | 0 | 0.00% |
| FB | Tram | GESCHAETZT | 2195 | 3.36% |
| FB | Tram | PROGNOSE | 3709 | 5.68% |
| FB | Tram | REAL | 58967 | 90.33% |
| FB | Tram | UNBEKANNT | 410 | 0.63% |
| FB | Tram | UNKNOWN | 0 | 0.00% |
| FLP | Zug | (empty) | 0 | 0.00% |
| FLP | Zug | ESTIMATED | 0 | 0.00% |
| FLP | Zug | FORECAST | 0 | 0.00% |
| FLP | Zug | PROGNOSE | 1601 | 4.46% |
| FLP | Zug | REAL | 32125 | 89.47% |
| FLP | Zug | UNBEKANNT | 2178 | 6.07% |
| FLP | Zug | UNKNOWN | 0 | 0.00% |
| FLX | Zug | (empty) | 0 | 0.00% |
| FLX | Zug | ESTIMATED | 0 | 0.00% |
| FLX | Zug | FORECAST | 0 | 0.00% |
| FLX | Zug | REAL | 0 | 0.00% |
| FLX | Zug | UNBEKANNT | 346 | 100.00% |
| FLX | Zug | UNKNOWN | 0 | 0.00% |
| FRG | Bus | (empty) | 0 | 0.00% |
| FRG | Bus | ESTIMATED | 0 | 0.00% |
| FRG | Bus | FORECAST | 0 | 0.00% |
| FRG | Bus | REAL | 245 | 97.61% |
| FRG | Bus | UNBEKANNT | 6 | 2.39% |
| FRG | Bus | UNKNOWN | 0 | 0.00% |
| GDLZ | Bus | (empty) | 0 | 0.00% |
| GDLZ | Bus | ESTIMATED | 0 | 0.00% |
| GDLZ | Bus | FORECAST | 0 | 0.00% |
| GDLZ | Bus | PROGNOSE | 25 | 5.21% |
| GDLZ | Bus | REAL | 451 | 93.96% |
| GDLZ | Bus | UNBEKANNT | 4 | 0.83% |
| GDLZ | Bus | UNKNOWN | 0 | 0.00% |
| GGB | Zahnradbahn | (empty) | 0 | 0.00% |
| GGB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| GGB | Zahnradbahn | FORECAST | 0 | 0.00% |
| GGB | Zahnradbahn | PROGNOSE | 38 | 0.51% |
| GGB | Zahnradbahn | REAL | 7226 | 97.73% |
| GGB | Zahnradbahn | UNBEKANNT | 130 | 1.76% |
| GGB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| JB | Zahnradbahn | (empty) | 0 | 0.00% |
| JB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| JB | Zahnradbahn | FORECAST | 0 | 0.00% |
| JB | Zahnradbahn | PROGNOSE | 558 | 19.03% |
| JB | Zahnradbahn | REAL | 2341 | 79.84% |
| JB | Zahnradbahn | UNBEKANNT | 33 | 1.13% |
| JB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| LEB | Zug | (empty) | 0 | 0.00% |
| LEB | Zug | ESTIMATED | 0 | 0.00% |
| LEB | Zug | FORECAST | 0 | 0.00% |
| LEB | Zug | PROGNOSE | 1489 | 2.57% |
| LEB | Zug | REAL | 34864 | 60.06% |
| LEB | Zug | UNBEKANNT | 21693 | 37.37% |
| LEB | Zug | UNKNOWN | 0 | 0.00% |
| LLB | Bus | (empty) | 0 | 0.00% |
| LLB | Bus | ESTIMATED | 0 | 0.00% |
| LLB | Bus | FORECAST | 0 | 0.00% |
| LLB | Bus | PROGNOSE | 8294 | 15.90% |
| LLB | Bus | REAL | 43875 | 84.10% |
| LLB | Bus | UNBEKANNT | 1 | 0.00% |
| LLB | Bus | UNKNOWN | 0 | 0.00% |
| MBC | Zug | (empty) | 0 | 0.00% |
| MBC | Zug | ESTIMATED | 0 | 0.00% |
| MBC | Zug | FORECAST | 0 | 0.00% |
| MBC | Zug | PROGNOSE | 2049 | 7.39% |
| MBC | Zug | REAL | 25625 | 92.44% |
| MBC | Zug | UNBEKANNT | 46 | 0.17% |
| MBC | Zug | UNKNOWN | 0 | 0.00% |
| MBC Auto | Bus | (empty) | 0 | 0.00% |
| MBC Auto | Bus | ESTIMATED | 0 | 0.00% |
| MBC Auto | Bus | FORECAST | 0 | 0.00% |
| MBC Auto | Bus | GESCHAETZT | 970 | 0.19% |
| MBC Auto | Bus | PROGNOSE | 9990 | 1.93% |
| MBC Auto | Bus | REAL | 506614 | 97.88% |
| MBC Auto | Bus | UNKNOWN | 0 | 0.00% |
| MBS | Zug | (empty) | 0 | 0.00% |
| MBS | Zug | ESTIMATED | 0 | 0.00% |
| MBS | Zug | FORECAST | 0 | 0.00% |
| MBS | Zug | REAL | 0 | 0.00% |
| MBS | Zug | UNBEKANNT | 418 | 100.00% |
| MBS | Zug | UNKNOWN | 0 | 0.00% |
| MG | Zahnradbahn | (empty) | 0 | 0.00% |
| MG | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| MG | Zahnradbahn | FORECAST | 0 | 0.00% |
| MG | Zahnradbahn | REAL | 0 | 0.00% |
| MG | Zahnradbahn | UNBEKANNT | 1122 | 100.00% |
| MG | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| MGB-EV | Bus | (empty) | 0 | 0.00% |
| MGB-EV | Bus | ESTIMATED | 0 | 0.00% |
| MGB-EV | Bus | FORECAST | 0 | 0.00% |
| MGB-EV | Bus | PROGNOSE | 29 | 2.78% |
| MGB-EV | Bus | REAL | 974 | 93.47% |
| MGB-EV | Bus | UNBEKANNT | 39 | 3.74% |
| MGB-EV | Bus | UNKNOWN | 0 | 0.00% |
| MGB-bvz | Zug | (empty) | 0 | 0.00% |
| MGB-bvz | Zug | ESTIMATED | 0 | 0.00% |
| MGB-bvz | Zug | FORECAST | 0 | 0.00% |
| MGB-bvz | Zug | PROGNOSE | 84 | 0.56% |
| MGB-bvz | Zug | REAL | 14643 | 96.92% |
| MGB-bvz | Zug | UNBEKANNT | 381 | 2.52% |
| MGB-bvz | Zug | UNKNOWN | 0 | 0.00% |
| MGB-fo | Bus | (empty) | 0 | 0.00% |
| MGB-fo | Bus | ESTIMATED | 0 | 0.00% |
| MGB-fo | Bus | FORECAST | 0 | 0.00% |
| MGB-fo | Bus | REAL | 0 | 0.00% |
| MGB-fo | Bus | UNBEKANNT | 924 | 100.00% |
| MGB-fo | Bus | UNKNOWN | 0 | 0.00% |
| MGB-fo | Zug | (empty) | 0 | 0.00% |
| MGB-fo | Zug | ESTIMATED | 0 | 0.00% |
| MGB-fo | Zug | FORECAST | 0 | 0.00% |
| MGB-fo | Zug | PROGNOSE | 84 | 0.32% |
| MGB-fo | Zug | REAL | 26062 | 99.06% |
| MGB-fo | Zug | UNBEKANNT | 163 | 0.62% |
| MGB-fo | Zug | UNKNOWN | 0 | 0.00% |
| MGB/Autofo | Bus | (empty) | 0 | 0.00% |
| MGB/Autofo | Bus | ESTIMATED | 0 | 0.00% |
| MGB/Autofo | Bus | FORECAST | 0 | 0.00% |
| MGB/Autofo | Bus | PROGNOSE | 83 | 0.65% |
| MGB/Autofo | Bus | REAL | 12711 | 99.24% |
| MGB/Autofo | Bus | UNBEKANNT | 14 | 0.11% |
| MGB/Autofo | Bus | UNKNOWN | 0 | 0.00% |
| MGsa | Schiff | (empty) | 0 | 0.00% |
| MGsa | Schiff | ESTIMATED | 0 | 0.00% |
| MGsa | Schiff | FORECAST | 0 | 0.00% |
| MGsa | Schiff | PROGNOSE | 780 | 7.60% |
| MGsa | Schiff | REAL | 9105 | 88.66% |
| MGsa | Schiff | UNBEKANNT | 384 | 3.74% |
| MGsa | Schiff | UNKNOWN | 0 | 0.00% |
| MOB | Zug | (empty) | 0 | 0.00% |
| MOB | Zug | ESTIMATED | 0 | 0.00% |
| MOB | Zug | FORECAST | 0 | 0.00% |
| MOB | Zug | PROGNOSE | 849 | 1.82% |
| MOB | Zug | REAL | 45019 | 96.50% |
| MOB | Zug | UNBEKANNT | 785 | 1.68% |
| MOB | Zug | UNKNOWN | 0 | 0.00% |
| MVR-cev | Zug | (empty) | 0 | 0.00% |
| MVR-cev | Zug | ESTIMATED | 0 | 0.00% |
| MVR-cev | Zug | FORECAST | 0 | 0.00% |
| MVR-cev | Zug | PROGNOSE | 1055 | 4.07% |
| MVR-cev | Zug | REAL | 24338 | 93.80% |
| MVR-cev | Zug | UNBEKANNT | 554 | 2.14% |
| MVR-cev | Zug | UNKNOWN | 0 | 0.00% |
| MVR-mtgn | Zug | (empty) | 0 | 0.00% |
| MVR-mtgn | Zug | ESTIMATED | 0 | 0.00% |
| MVR-mtgn | Zug | FORECAST | 0 | 0.00% |
| MVR-mtgn | Zug | PROGNOSE | 1738 | 31.45% |
| MVR-mtgn | Zug | REAL | 3582 | 64.82% |
| MVR-mtgn | Zug | UNBEKANNT | 206 | 3.73% |
| MVR-mtgn | Zug | UNKNOWN | 0 | 0.00% |
| MÁV-START | Zug | (empty) | 0 | 0.00% |
| MÁV-START | Zug | ESTIMATED | 0 | 0.00% |
| MÁV-START | Zug | FORECAST | 0 | 0.00% |
| MÁV-START | Zug | REAL | 0 | 0.00% |
| MÁV-START | Zug | UNBEKANNT | 294 | 100.00% |
| MÁV-START | Zug | UNKNOWN | 0 | 0.00% |
| NStCM | Zug | (empty) | 0 | 0.00% |
| NStCM | Zug | ESTIMATED | 0 | 0.00% |
| NStCM | Zug | FORECAST | 0 | 0.00% |
| NStCM | Zug | PROGNOSE | 556 | 2.93% |
| NStCM | Zug | REAL | 15459 | 81.34% |
| NStCM | Zug | UNBEKANNT | 2990 | 15.73% |
| NStCM | Zug | UNKNOWN | 0 | 0.00% |
| NeTS-ÖBB | Zug | (empty) | 0 | 0.00% |
| NeTS-ÖBB | Zug | ESTIMATED | 0 | 0.00% |
| NeTS-ÖBB | Zug | FORECAST | 0 | 0.00% |
| NeTS-ÖBB | Zug | PROGNOSE | 26 | 0.20% |
| NeTS-ÖBB | Zug | REAL | 1107 | 8.47% |
| NeTS-ÖBB | Zug | UNBEKANNT | 11944 | 91.34% |
| NeTS-ÖBB | Zug | UNKNOWN | 0 | 0.00% |
| OBSM | Bus | (empty) | 0 | 0.00% |
| OBSM | Bus | ESTIMATED | 0 | 0.00% |
| OBSM | Bus | FORECAST | 0 | 0.00% |
| OBSM | Bus | GESCHAETZT | 470 | 3.50% |
| OBSM | Bus | PROGNOSE | 672 | 5.01% |
| OBSM | Bus | REAL | 12251 | 91.26% |
| OBSM | Bus | UNBEKANNT | 31 | 0.23% |
| OBSM | Bus | UNKNOWN | 0 | 0.00% |
| OGS | Bus | (empty) | 0 | 0.00% |
| OGS | Bus | ESTIMATED | 0 | 0.00% |
| OGS | Bus | FORECAST | 0 | 0.00% |
| OGS | Bus | GESCHAETZT | 45 | 0.35% |
| OGS | Bus | PROGNOSE | 155 | 1.19% |
| OGS | Bus | REAL | 12769 | 98.31% |
| OGS | Bus | UNBEKANNT | 19 | 0.15% |
| OGS | Bus | UNKNOWN | 0 | 0.00% |
| PAG | Bus | (empty) | 0 | 0.00% |
| PAG | Bus | ESTIMATED | 0 | 0.00% |
| PAG | Bus | FORECAST | 0 | 0.00% |
| PAG | Bus | GESCHAETZT | 41078 | 0.33% |
| PAG | Bus | PROGNOSE | 222885 | 1.80% |
| PAG | Bus | REAL | 12061208 | 97.44% |
| PAG | Bus | UNBEKANNT | 52506 | 0.42% |
| PAG | Bus | UNKNOWN | 0 | 0.00% |
| PAG/BCS | Bus | (empty) | 0 | 0.00% |
| PAG/BCS | Bus | ESTIMATED | 0 | 0.00% |
| PAG/BCS | Bus | FORECAST | 0 | 0.00% |
| PAG/BCS | Bus | PROGNOSE | 4615 | 2.95% |
| PAG/BCS | Bus | REAL | 150689 | 96.21% |
| PAG/BCS | Bus | UNBEKANNT | 1320 | 0.84% |
| PAG/BCS | Bus | UNKNOWN | 0 | 0.00% |
| PB | Zahnradbahn | (empty) | 0 | 0.00% |
| PB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| PB | Zahnradbahn | FORECAST | 0 | 0.00% |
| PB | Zahnradbahn | REAL | 0 | 0.00% |
| PB | Zahnradbahn | UNBEKANNT | 1856 | 100.00% |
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
| RA | Zug | PROGNOSE | 4402 | 7.65% |
| RA | Zug | REAL | 52556 | 91.37% |
| RA | Zug | UNBEKANNT | 559 | 0.97% |
| RA | Zug | UNKNOWN | 0 | 0.00% |
| RA/bus | Bus | (empty) | 0 | 0.00% |
| RA/bus | Bus | ESTIMATED | 0 | 0.00% |
| RA/bus | Bus | FORECAST | 0 | 0.00% |
| RA/bus | Bus | PROGNOSE | 2820 | 9.22% |
| RA/bus | Bus | REAL | 27773 | 90.78% |
| RA/bus | Bus | UNKNOWN | 0 | 0.00% |
| RB | Zahnradbahn | (empty) | 0 | 0.00% |
| RB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| RB | Zahnradbahn | FORECAST | 0 | 0.00% |
| RB | Zahnradbahn | REAL | 0 | 0.00% |
| RB | Zahnradbahn | UNBEKANNT | 9494 | 100.00% |
| RB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| RBL | Bus | (empty) | 0 | 0.00% |
| RBL | Bus | ESTIMATED | 0 | 0.00% |
| RBL | Bus | FORECAST | 0 | 0.00% |
| RBL | Bus | GESCHAETZT | 9762 | 4.96% |
| RBL | Bus | PROGNOSE | 5864 | 2.98% |
| RBL | Bus | REAL | 180247 | 91.61% |
| RBL | Bus | UNBEKANNT | 876 | 0.45% |
| RBL | Bus | UNKNOWN | 0 | 0.00% |
| RBS | Zug | (empty) | 0 | 0.00% |
| RBS | Zug | ESTIMATED | 0 | 0.00% |
| RBS | Zug | FORECAST | 0 | 0.00% |
| RBS | Zug | PROGNOSE | 405 | 0.34% |
| RBS | Zug | REAL | 119141 | 98.98% |
| RBS | Zug | UNBEKANNT | 824 | 0.68% |
| RBS | Zug | UNKNOWN | 0 | 0.00% |
| RBS Auto | Bus | (empty) | 0 | 0.00% |
| RBS Auto | Bus | ESTIMATED | 0 | 0.00% |
| RBS Auto | Bus | FORECAST | 0 | 0.00% |
| RBS Auto | Bus | GESCHAETZT | 4183 | 1.07% |
| RBS Auto | Bus | PROGNOSE | 21015 | 5.37% |
| RBS Auto | Bus | REAL | 365553 | 93.41% |
| RBS Auto | Bus | UNBEKANNT | 587 | 0.15% |
| RBS Auto | Bus | UNKNOWN | 0 | 0.00% |
| REGO | BUS | (empty) | 0 | 0.00% |
| REGO | BUS | ESTIMATED | 0 | 0.00% |
| REGO | BUS | FORECAST | 0 | 0.00% |
| REGO | BUS | GESCHAETZT | 47265 | 87.37% |
| REGO | BUS | PROGNOSE | 4683 | 8.66% |
| REGO | BUS | REAL | 2147 | 3.97% |
| REGO | BUS | UNKNOWN | 0 | 0.00% |
| REGO | Bus | (empty) | 0 | 0.00% |
| REGO | Bus | ESTIMATED | 0 | 0.00% |
| REGO | Bus | FORECAST | 0 | 0.00% |
| REGO | Bus | GESCHAETZT | 1120 | 0.58% |
| REGO | Bus | PROGNOSE | 3352 | 1.74% |
| REGO | Bus | REAL | 187890 | 97.27% |
| REGO | Bus | UNBEKANNT | 795 | 0.41% |
| REGO | Bus | UNKNOWN | 0 | 0.00% |
| RVBW | Bus | (empty) | 0 | 0.00% |
| RVBW | Bus | ESTIMATED | 0 | 0.00% |
| RVBW | Bus | FORECAST | 0 | 0.00% |
| RVBW | Bus | PROGNOSE | 59857 | 8.36% |
| RVBW | Bus | REAL | 655865 | 91.64% |
| RVBW | Bus | UNKNOWN | 0 | 0.00% |
| RhB | Zug | (empty) | 0 | 0.00% |
| RhB | Zug | ESTIMATED | 0 | 0.00% |
| RhB | Zug | FORECAST | 0 | 0.00% |
| RhB | Zug | PROGNOSE | 650 | 0.50% |
| RhB | Zug | REAL | 126546 | 98.10% |
| RhB | Zug | UNBEKANNT | 1799 | 1.39% |
| RhB | Zug | UNKNOWN | 0 | 0.00% |
| RhB Auto | Bus | (empty) | 0 | 0.00% |
| RhB Auto | Bus | ESTIMATED | 0 | 0.00% |
| RhB Auto | Bus | FORECAST | 0 | 0.00% |
| RhB Auto | Bus | GESCHAETZT | 11 | 0.03% |
| RhB Auto | Bus | PROGNOSE | 800 | 2.11% |
| RhB Auto | Bus | REAL | 37102 | 97.79% |
| RhB Auto | Bus | UNBEKANNT | 26 | 0.07% |
| RhB Auto | Bus | UNKNOWN | 0 | 0.00% |
| SBB |  | (empty) | 0 | 0.00% |
| SBB |  | ESTIMATED | 0 | 0.00% |
| SBB |  | FORECAST | 0 | 0.00% |
| SBB |  | PROGNOSE | 2 | 2.94% |
| SBB |  | REAL | 16 | 23.53% |
| SBB |  | UNBEKANNT | 50 | 73.53% |
| SBB |  | UNKNOWN | 0 | 0.00% |
| SBB | Zug | (empty) | 0 | 0.00% |
| SBB | Zug | ESTIMATED | 0 | 0.00% |
| SBB | Zug | FORECAST | 0 | 0.00% |
| SBB | Zug | PROGNOSE | 104636 | 5.65% |
| SBB | Zug | REAL | 1619861 | 87.40% |
| SBB | Zug | UNBEKANNT | 128802 | 6.95% |
| SBB | Zug | UNKNOWN | 0 | 0.00% |
| SBB GmbH | Zug | (empty) | 0 | 0.00% |
| SBB GmbH | Zug | ESTIMATED | 0 | 0.00% |
| SBB GmbH | Zug | FORECAST | 0 | 0.00% |
| SBB GmbH | Zug | PROGNOSE | 49280 | 92.44% |
| SBB GmbH | Zug | REAL | 3160 | 5.93% |
| SBB GmbH | Zug | UNBEKANNT | 870 | 1.63% |
| SBB GmbH | Zug | UNKNOWN | 0 | 0.00% |
| SBB-EV | Bus | (empty) | 0 | 0.00% |
| SBB-EV | Bus | ESTIMATED | 0 | 0.00% |
| SBB-EV | Bus | FORECAST | 0 | 0.00% |
| SBB-EV | Bus | GESCHAETZT | 2 | 0.03% |
| SBB-EV | Bus | PROGNOSE | 213 | 2.96% |
| SBB-EV | Bus | REAL | 6918 | 96.04% |
| SBB-EV | Bus | UNBEKANNT | 70 | 0.97% |
| SBB-EV | Bus | UNKNOWN | 0 | 0.00% |
| SBF | Bus | (empty) | 0 | 0.00% |
| SBF | Bus | ESTIMATED | 0 | 0.00% |
| SBF | Bus | FORECAST | 0 | 0.00% |
| SBF | Bus | PROGNOSE | 18781 | 9.80% |
| SBF | Bus | REAL | 172866 | 90.20% |
| SBF | Bus | UNBEKANNT | 4 | 0.00% |
| SBF | Bus | UNKNOWN | 0 | 0.00% |
| SBW | Bus | (empty) | 0 | 0.00% |
| SBW | Bus | ESTIMATED | 0 | 0.00% |
| SBW | Bus | FORECAST | 0 | 0.00% |
| SBW | Bus | GESCHAETZT | 1104 | 0.10% |
| SBW | Bus | PROGNOSE | 25672 | 2.32% |
| SBW | Bus | REAL | 1077387 | 97.43% |
| SBW | Bus | UNBEKANNT | 1696 | 0.15% |
| SBW | Bus | UNKNOWN | 0 | 0.00% |
| SMC | Bus | (empty) | 0 | 0.00% |
| SMC | Bus | ESTIMATED | 0 | 0.00% |
| SMC | Bus | FORECAST | 0 | 0.00% |
| SMC | Bus | PROGNOSE | 11276 | 9.33% |
| SMC | Bus | REAL | 109553 | 90.67% |
| SMC | Bus | UNBEKANNT | 1 | 0.00% |
| SMC | Bus | UNKNOWN | 0 | 0.00% |
| SNCF | Zug | (empty) | 0 | 0.00% |
| SNCF | Zug | ESTIMATED | 0 | 0.00% |
| SNCF | Zug | FORECAST | 0 | 0.00% |
| SNCF | Zug | PROGNOSE | 22717 | 41.87% |
| SNCF | Zug | REAL | 27535 | 50.74% |
| SNCF | Zug | UNBEKANNT | 4010 | 7.39% |
| SNCF | Zug | UNKNOWN | 0 | 0.00% |
| SNL Auto | Bus | (empty) | 0 | 0.00% |
| SNL Auto | Bus | ESTIMATED | 0 | 0.00% |
| SNL Auto | Bus | FORECAST | 0 | 0.00% |
| SNL Auto | Bus | GESCHAETZT | 152 | 0.81% |
| SNL Auto | Bus | PROGNOSE | 154 | 0.83% |
| SNL Auto | Bus | REAL | 18353 | 98.36% |
| SNL Auto | Bus | UNKNOWN | 0 | 0.00% |
| SOB-sob | Zug | (empty) | 0 | 0.00% |
| SOB-sob | Zug | ESTIMATED | 0 | 0.00% |
| SOB-sob | Zug | FORECAST | 0 | 0.00% |
| SOB-sob | Zug | PROGNOSE | 551 | 0.35% |
| SOB-sob | Zug | REAL | 154111 | 97.59% |
| SOB-sob | Zug | UNBEKANNT | 3250 | 2.06% |
| SOB-sob | Zug | UNKNOWN | 0 | 0.00% |
| STI | Bus | (empty) | 0 | 0.00% |
| STI | Bus | ESTIMATED | 0 | 0.00% |
| STI | Bus | FORECAST | 0 | 0.00% |
| STI | Bus | GESCHAETZT | 2732 | 0.33% |
| STI | Bus | PROGNOSE | 8292 | 1.00% |
| STI | Bus | REAL | 815978 | 98.63% |
| STI | Bus | UNBEKANNT | 308 | 0.04% |
| STI | Bus | UNKNOWN | 0 | 0.00% |
| STI Berg | Bus | (empty) | 0 | 0.00% |
| STI Berg | Bus | ESTIMATED | 0 | 0.00% |
| STI Berg | Bus | FORECAST | 0 | 0.00% |
| STI Berg | Bus | GESCHAETZT | 34 | 0.43% |
| STI Berg | Bus | PROGNOSE | 241 | 3.01% |
| STI Berg | Bus | REAL | 7724 | 96.56% |
| STI Berg | Bus | UNKNOWN | 0 | 0.00% |
| STI-gwb | Bus | (empty) | 0 | 0.00% |
| STI-gwb | Bus | ESTIMATED | 0 | 0.00% |
| STI-gwb | Bus | FORECAST | 0 | 0.00% |
| STI-gwb | Bus | GESCHAETZT | 351 | 0.63% |
| STI-gwb | Bus | PROGNOSE | 303 | 0.54% |
| STI-gwb | Bus | REAL | 55216 | 98.80% |
| STI-gwb | Bus | UNBEKANNT | 16 | 0.03% |
| STI-gwb | Bus | UNKNOWN | 0 | 0.00% |
| SVB Auto | Bus | (empty) | 0 | 0.00% |
| SVB Auto | Bus | ESTIMATED | 0 | 0.00% |
| SVB Auto | Bus | FORECAST | 0 | 0.00% |
| SVB Auto | Bus | GESCHAETZT | 4514 | 0.31% |
| SVB Auto | Bus | PROGNOSE | 14731 | 1.00% |
| SVB Auto | Bus | REAL | 1453683 | 98.59% |
| SVB Auto | Bus | UNBEKANNT | 1510 | 0.10% |
| SVB Auto | Bus | UNKNOWN | 0 | 0.00% |
| SVB Auto | Tram | (empty) | 0 | 0.00% |
| SVB Auto | Tram | ESTIMATED | 0 | 0.00% |
| SVB Auto | Tram | FORECAST | 0 | 0.00% |
| SVB Auto | Tram | GESCHAETZT | 1620 | 0.27% |
| SVB Auto | Tram | PROGNOSE | 3466 | 0.57% |
| SVB Auto | Tram | REAL | 598312 | 99.10% |
| SVB Auto | Tram | UNBEKANNT | 378 | 0.06% |
| SVB Auto | Tram | UNKNOWN | 0 | 0.00% |
| SZU | Zug | (empty) | 0 | 0.00% |
| SZU | Zug | ESTIMATED | 0 | 0.00% |
| SZU | Zug | FORECAST | 0 | 0.00% |
| SZU | Zug | PROGNOSE | 1193 | 1.74% |
| SZU | Zug | REAL | 58639 | 85.71% |
| SZU | Zug | UNBEKANNT | 8587 | 12.55% |
| SZU | Zug | UNKNOWN | 0 | 0.00% |
| SZU Auto | Bus | (empty) | 0 | 0.00% |
| SZU Auto | Bus | ESTIMATED | 0 | 0.00% |
| SZU Auto | Bus | FORECAST | 0 | 0.00% |
| SZU Auto | Bus | GESCHAETZT | 964 | 0.20% |
| SZU Auto | Bus | PROGNOSE | 10991 | 2.28% |
| SZU Auto | Bus | REAL | 469845 | 97.46% |
| SZU Auto | Bus | UNBEKANNT | 307 | 0.06% |
| SZU Auto | Bus | UNKNOWN | 0 | 0.00% |
| THURBO |  | (empty) | 0 | 0.00% |
| THURBO |  | ESTIMATED | 0 | 0.00% |
| THURBO |  | FORECAST | 0 | 0.00% |
| THURBO |  | REAL | 0 | 0.00% |
| THURBO |  | UNBEKANNT | 15 | 100.00% |
| THURBO |  | UNKNOWN | 0 | 0.00% |
| THURBO | Zug | (empty) | 0 | 0.00% |
| THURBO | Zug | ESTIMATED | 0 | 0.00% |
| THURBO | Zug | FORECAST | 0 | 0.00% |
| THURBO | Zug | PROGNOSE | 10657 | 3.02% |
| THURBO | Zug | REAL | 338146 | 95.83% |
| THURBO | Zug | UNBEKANNT | 4057 | 1.15% |
| THURBO | Zug | UNKNOWN | 0 | 0.00% |
| TL | Bus | (empty) | 0 | 0.00% |
| TL | Bus | ESTIMATED | 0 | 0.00% |
| TL | Bus | FORECAST | 0 | 0.00% |
| TL | Bus | GESCHAETZT | 3225 | 0.11% |
| TL | Bus | PROGNOSE | 68762 | 2.35% |
| TL | Bus | REAL | 2853873 | 97.54% |
| TL | Bus | UNKNOWN | 0 | 0.00% |
| TL | Metro | (empty) | 0 | 0.00% |
| TL | Metro | ESTIMATED | 0 | 0.00% |
| TL | Metro | FORECAST | 0 | 0.00% |
| TL | Metro | PROGNOSE | 4335 | 3.68% |
| TL | Metro | REAL | 113415 | 96.32% |
| TL | Metro | UNKNOWN | 0 | 0.00% |
| TMR-EV | Bus | (empty) | 0 | 0.00% |
| TMR-EV | Bus | ESTIMATED | 0 | 0.00% |
| TMR-EV | Bus | FORECAST | 0 | 0.00% |
| TMR-EV | Bus | REAL | 0 | 0.00% |
| TMR-EV | Bus | UNBEKANNT | 3036 | 100.00% |
| TMR-EV | Bus | UNKNOWN | 0 | 0.00% |
| TMR-mc | Zug | (empty) | 0 | 0.00% |
| TMR-mc | Zug | ESTIMATED | 0 | 0.00% |
| TMR-mc | Zug | FORECAST | 0 | 0.00% |
| TMR-mc | Zug | PROGNOSE | 101 | 1.34% |
| TMR-mc | Zug | REAL | 7351 | 97.31% |
| TMR-mc | Zug | UNBEKANNT | 102 | 1.35% |
| TMR-mc | Zug | UNKNOWN | 0 | 0.00% |
| TPC | Zug | (empty) | 0 | 0.00% |
| TPC | Zug | ESTIMATED | 0 | 0.00% |
| TPC | Zug | FORECAST | 0 | 0.00% |
| TPC | Zug | PROGNOSE | 719 | 1.06% |
| TPC | Zug | REAL | 65831 | 96.94% |
| TPC | Zug | UNBEKANNT | 1362 | 2.01% |
| TPC | Zug | UNKNOWN | 0 | 0.00% |
| TPC Auto | Bus | (empty) | 0 | 0.00% |
| TPC Auto | Bus | ESTIMATED | 0 | 0.00% |
| TPC Auto | Bus | FORECAST | 0 | 0.00% |
| TPC Auto | Bus | PROGNOSE | 23193 | 6.80% |
| TPC Auto | Bus | REAL | 314627 | 92.23% |
| TPC Auto | Bus | UNBEKANNT | 3329 | 0.98% |
| TPC Auto | Bus | UNKNOWN | 0 | 0.00% |
| TPF | Zug | (empty) | 0 | 0.00% |
| TPF | Zug | ESTIMATED | 0 | 0.00% |
| TPF | Zug | FORECAST | 0 | 0.00% |
| TPF | Zug | PROGNOSE | 4335 | 6.32% |
| TPF | Zug | REAL | 62111 | 90.56% |
| TPF | Zug | UNBEKANNT | 2139 | 3.12% |
| TPF | Zug | UNKNOWN | 0 | 0.00% |
| TPF Auto | Bus | (empty) | 0 | 0.00% |
| TPF Auto | Bus | ESTIMATED | 0 | 0.00% |
| TPF Auto | Bus | FORECAST | 0 | 0.00% |
| TPF Auto | Bus | GESCHAETZT | 683 | 0.04% |
| TPF Auto | Bus | PROGNOSE | 39275 | 2.44% |
| TPF Auto | Bus | REAL | 1567712 | 97.51% |
| TPF Auto | Bus | UNBEKANNT | 91 | 0.01% |
| TPF Auto | Bus | UNKNOWN | 0 | 0.00% |
| TPG | Bus | (empty) | 0 | 0.00% |
| TPG | Bus | ESTIMATED | 0 | 0.00% |
| TPG | Bus | FORECAST | 0 | 0.00% |
| TPG | Bus | PROGNOSE | 130477 | 2.79% |
| TPG | Bus | REAL | 4526652 | 96.92% |
| TPG | Bus | UNBEKANNT | 13310 | 0.28% |
| TPG | Bus | UNKNOWN | 0 | 0.00% |
| TPG | Tram | (empty) | 0 | 0.00% |
| TPG | Tram | ESTIMATED | 0 | 0.00% |
| TPG | Tram | FORECAST | 0 | 0.00% |
| TPG | Tram | PROGNOSE | 43897 | 3.98% |
| TPG | Tram | REAL | 1049026 | 95.23% |
| TPG | Tram | UNBEKANNT | 8665 | 0.79% |
| TPG | Tram | UNKNOWN | 0 | 0.00% |
| TPL | Bus | (empty) | 0 | 0.00% |
| TPL | Bus | ESTIMATED | 0 | 0.00% |
| TPL | Bus | FORECAST | 0 | 0.00% |
| TPL | Bus | GESCHAETZT | 13070 | 1.86% |
| TPL | Bus | PROGNOSE | 16534 | 2.36% |
| TPL | Bus | REAL | 671365 | 95.78% |
| TPL | Bus | UNKNOWN | 0 | 0.00% |
| TPN | Bus | (empty) | 0 | 0.00% |
| TPN | Bus | ESTIMATED | 0 | 0.00% |
| TPN | Bus | FORECAST | 0 | 0.00% |
| TPN | Bus | GESCHAETZT | 11450 | 8.88% |
| TPN | Bus | PROGNOSE | 77219 | 59.90% |
| TPN | Bus | REAL | 40254 | 31.22% |
| TPN | Bus | UNKNOWN | 0 | 0.00% |
| TR | Zug | (empty) | 0 | 0.00% |
| TR | Zug | ESTIMATED | 0 | 0.00% |
| TR | Zug | FORECAST | 0 | 0.00% |
| TR | Zug | REAL | 6 | 100.00% |
| TR | Zug | UNKNOWN | 0 | 0.00% |
| TRAVYS | Zug | (empty) | 0 | 0.00% |
| TRAVYS | Zug | ESTIMATED | 0 | 0.00% |
| TRAVYS | Zug | FORECAST | 0 | 0.00% |
| TRAVYS | Zug | PROGNOSE | 560 | 6.70% |
| TRAVYS | Zug | REAL | 7307 | 87.37% |
| TRAVYS | Zug | UNBEKANNT | 496 | 5.93% |
| TRAVYS | Zug | UNKNOWN | 0 | 0.00% |
| TRAVYS/oc | Bus | (empty) | 0 | 0.00% |
| TRAVYS/oc | Bus | ESTIMATED | 0 | 0.00% |
| TRAVYS/oc | Bus | FORECAST | 0 | 0.00% |
| TRAVYS/oc | Bus | GESCHAETZT | 4 | 0.06% |
| TRAVYS/oc | Bus | PROGNOSE | 291 | 4.39% |
| TRAVYS/oc | Bus | REAL | 6340 | 95.55% |
| TRAVYS/oc | Bus | UNKNOWN | 0 | 0.00% |
| TRAVYSAuto | Bus | (empty) | 0 | 0.00% |
| TRAVYSAuto | Bus | ESTIMATED | 0 | 0.00% |
| TRAVYSAuto | Bus | FORECAST | 0 | 0.00% |
| TRAVYSAuto | Bus | GESCHAETZT | 352 | 0.11% |
| TRAVYSAuto | Bus | PROGNOSE | 8716 | 2.77% |
| TRAVYSAuto | Bus | REAL | 305773 | 97.12% |
| TRAVYSAuto | Bus | UNKNOWN | 0 | 0.00% |
| TRENORD | Zug | (empty) | 0 | 0.00% |
| TRENORD | Zug | ESTIMATED | 0 | 0.00% |
| TRENORD | Zug | FORECAST | 0 | 0.00% |
| TRENORD | Zug | REAL | 0 | 0.00% |
| TRENORD | Zug | UNBEKANNT | 16560 | 100.00% |
| TRENORD | Zug | UNKNOWN | 0 | 0.00% |
| TRN-cmn |  | (empty) | 0 | 0.00% |
| TRN-cmn |  | ESTIMATED | 0 | 0.00% |
| TRN-cmn |  | FORECAST | 0 | 0.00% |
| TRN-cmn |  | REAL | 5 | 100.00% |
| TRN-cmn |  | UNKNOWN | 0 | 0.00% |
| TRN-cmn | Bus | (empty) | 0 | 0.00% |
| TRN-cmn | Bus | ESTIMATED | 0 | 0.00% |
| TRN-cmn | Bus | FORECAST | 0 | 0.00% |
| TRN-cmn | Bus | GESCHAETZT | 79 | 23.65% |
| TRN-cmn | Bus | PROGNOSE | 40 | 11.98% |
| TRN-cmn | Bus | REAL | 215 | 64.37% |
| TRN-cmn | Bus | UNKNOWN | 0 | 0.00% |
| TRN-cmn | Zug | (empty) | 0 | 0.00% |
| TRN-cmn | Zug | ESTIMATED | 0 | 0.00% |
| TRN-cmn | Zug | FORECAST | 0 | 0.00% |
| TRN-cmn | Zug | PROGNOSE | 4130 | 9.58% |
| TRN-cmn | Zug | REAL | 38672 | 89.74% |
| TRN-cmn | Zug | UNBEKANNT | 290 | 0.67% |
| TRN-cmn | Zug | UNKNOWN | 0 | 0.00% |
| TRN-rvt | Zug | (empty) | 0 | 0.00% |
| TRN-rvt | Zug | ESTIMATED | 0 | 0.00% |
| TRN-rvt | Zug | FORECAST | 0 | 0.00% |
| TRN-rvt | Zug | PROGNOSE | 2433 | 14.20% |
| TRN-rvt | Zug | REAL | 14609 | 85.28% |
| TRN-rvt | Zug | UNBEKANNT | 89 | 0.52% |
| TRN-rvt | Zug | UNKNOWN | 0 | 0.00% |
| TRN-tn | Bus | (empty) | 0 | 0.00% |
| TRN-tn | Bus | ESTIMATED | 0 | 0.00% |
| TRN-tn | Bus | FORECAST | 0 | 0.00% |
| TRN-tn | Bus | GESCHAETZT | 30799 | 5.24% |
| TRN-tn | Bus | PROGNOSE | 10407 | 1.77% |
| TRN-tn | Bus | REAL | 546813 | 92.96% |
| TRN-tn | Bus | UNBEKANNT | 189 | 0.03% |
| TRN-tn | Bus | UNKNOWN | 0 | 0.00% |
| TRN/Autovr | Bus | (empty) | 0 | 0.00% |
| TRN/Autovr | Bus | ESTIMATED | 0 | 0.00% |
| TRN/Autovr | Bus | FORECAST | 0 | 0.00% |
| TRN/Autovr | Bus | GESCHAETZT | 4333 | 8.41% |
| TRN/Autovr | Bus | PROGNOSE | 890 | 1.73% |
| TRN/Autovr | Bus | REAL | 46327 | 89.86% |
| TRN/Autovr | Bus | UNBEKANNT | 2 | 0.00% |
| TRN/Autovr | Bus | UNKNOWN | 0 | 0.00% |
| TRN/Autrvt | Bus | (empty) | 0 | 0.00% |
| TRN/Autrvt | Bus | ESTIMATED | 0 | 0.00% |
| TRN/Autrvt | Bus | FORECAST | 0 | 0.00% |
| TRN/Autrvt | Bus | GESCHAETZT | 1229 | 4.74% |
| TRN/Autrvt | Bus | PROGNOSE | 1710 | 6.59% |
| TRN/Autrvt | Bus | REAL | 22989 | 88.64% |
| TRN/Autrvt | Bus | UNBEKANNT | 8 | 0.03% |
| TRN/Autrvt | Bus | UNKNOWN | 0 | 0.00% |
| TRN/tc | Bus | (empty) | 0 | 0.00% |
| TRN/tc | Bus | ESTIMATED | 0 | 0.00% |
| TRN/tc | Bus | FORECAST | 0 | 0.00% |
| TRN/tc | Bus | GESCHAETZT | 17696 | 7.71% |
| TRN/tc | Bus | PROGNOSE | 5771 | 2.51% |
| TRN/tc | Bus | REAL | 205943 | 89.75% |
| TRN/tc | Bus | UNBEKANNT | 63 | 0.03% |
| TRN/tc | Bus | UNKNOWN | 0 | 0.00% |
| TSD-asdt | Bus | (empty) | 0 | 0.00% |
| TSD-asdt | Bus | ESTIMATED | 0 | 0.00% |
| TSD-asdt | Bus | FORECAST | 0 | 0.00% |
| TSD-asdt | Bus | PROGNOSE | 3413 | 13.26% |
| TSD-asdt | Bus | REAL | 22331 | 86.74% |
| TSD-asdt | Bus | UNKNOWN | 0 | 0.00% |
| Trenitalia | Zug | (empty) | 0 | 0.00% |
| Trenitalia | Zug | ESTIMATED | 0 | 0.00% |
| Trenitalia | Zug | FORECAST | 0 | 0.00% |
| Trenitalia | Zug | REAL | 0 | 0.00% |
| Trenitalia | Zug | UNBEKANNT | 12774 | 100.00% |
| Trenitalia | Zug | UNKNOWN | 0 | 0.00% |
| VB | Bus | (empty) | 0 | 0.00% |
| VB | Bus | ESTIMATED | 0 | 0.00% |
| VB | Bus | FORECAST | 0 | 0.00% |
| VB | Bus | PROGNOSE | 26055 | 3.44% |
| VB | Bus | REAL | 731236 | 96.56% |
| VB | Bus | UNKNOWN | 0 | 0.00% |
| VBD | Bus | (empty) | 0 | 0.00% |
| VBD | Bus | ESTIMATED | 0 | 0.00% |
| VBD | Bus | FORECAST | 0 | 0.00% |
| VBD | Bus | PROGNOSE | 2474 | 2.13% |
| VBD | Bus | REAL | 113551 | 97.87% |
| VBD | Bus | UNBEKANNT | 1 | 0.00% |
| VBD | Bus | UNKNOWN | 0 | 0.00% |
| VBG | Bus | (empty) | 0 | 0.00% |
| VBG | Bus | ESTIMATED | 0 | 0.00% |
| VBG | Bus | FORECAST | 0 | 0.00% |
| VBG | Bus | GESCHAETZT | 6380 | 0.55% |
| VBG | Bus | PROGNOSE | 28108 | 2.42% |
| VBG | Bus | REAL | 1122368 | 96.74% |
| VBG | Bus | UNBEKANNT | 3369 | 0.29% |
| VBG | Bus | UNKNOWN | 0 | 0.00% |
| VBH | BUS | (empty) | 0 | 0.00% |
| VBH | BUS | ESTIMATED | 0 | 0.00% |
| VBH | BUS | FORECAST | 0 | 0.00% |
| VBH | BUS | GESCHAETZT | 14673 | 85.52% |
| VBH | BUS | PROGNOSE | 1394 | 8.12% |
| VBH | BUS | REAL | 1090 | 6.35% |
| VBH | BUS | UNKNOWN | 0 | 0.00% |
| VBH | Bus | (empty) | 0 | 0.00% |
| VBH | Bus | ESTIMATED | 0 | 0.00% |
| VBH | Bus | FORECAST | 0 | 0.00% |
| VBH | Bus | GESCHAETZT | 175 | 0.30% |
| VBH | Bus | PROGNOSE | 1399 | 2.36% |
| VBH | Bus | REAL | 57521 | 97.15% |
| VBH | Bus | UNBEKANNT | 116 | 0.20% |
| VBH | Bus | UNKNOWN | 0 | 0.00% |
| VBL | Bus | (empty) | 0 | 0.00% |
| VBL | Bus | ESTIMATED | 0 | 0.00% |
| VBL | Bus | FORECAST | 0 | 0.00% |
| VBL | Bus | GESCHAETZT | 4492 | 0.25% |
| VBL | Bus | PROGNOSE | 18461 | 1.03% |
| VBL | Bus | REAL | 1768126 | 98.66% |
| VBL | Bus | UNBEKANNT | 1022 | 0.06% |
| VBL | Bus | UNKNOWN | 0 | 0.00% |
| VBSG | BUS | (empty) | 0 | 0.00% |
| VBSG | BUS | ESTIMATED | 0 | 0.00% |
| VBSG | BUS | FORECAST | 0 | 0.00% |
| VBSG | BUS | GESCHAETZT | 210863 | 94.25% |
| VBSG | BUS | PROGNOSE | 3118 | 1.39% |
| VBSG | BUS | REAL | 9750 | 4.36% |
| VBSG | BUS | UNKNOWN | 0 | 0.00% |
| VBSG | Bus | (empty) | 0 | 0.00% |
| VBSG | Bus | ESTIMATED | 0 | 0.00% |
| VBSG | Bus | FORECAST | 0 | 0.00% |
| VBSG | Bus | GESCHAETZT | 1518 | 0.19% |
| VBSG | Bus | PROGNOSE | 18262 | 2.31% |
| VBSG | Bus | REAL | 769845 | 97.35% |
| VBSG | Bus | UNBEKANNT | 1161 | 0.15% |
| VBSG | Bus | UNKNOWN | 0 | 0.00% |
| VBSH | Bus | (empty) | 0 | 0.00% |
| VBSH | Bus | ESTIMATED | 0 | 0.00% |
| VBSH | Bus | FORECAST | 0 | 0.00% |
| VBSH | Bus | GESCHAETZT | 511 | 0.08% |
| VBSH | Bus | PROGNOSE | 3258 | 0.53% |
| VBSH | Bus | REAL | 612320 | 99.30% |
| VBSH | Bus | UNBEKANNT | 522 | 0.08% |
| VBSH | Bus | UNKNOWN | 0 | 0.00% |
| VBSH-rv | Bus | (empty) | 0 | 0.00% |
| VBSH-rv | Bus | ESTIMATED | 0 | 0.00% |
| VBSH-rv | Bus | FORECAST | 0 | 0.00% |
| VBSH-rv | Bus | GESCHAETZT | 5950 | 3.00% |
| VBSH-rv | Bus | PROGNOSE | 7898 | 3.99% |
| VBSH-rv | Bus | REAL | 175523 | 88.57% |
| VBSH-rv | Bus | UNBEKANNT | 8811 | 4.45% |
| VBSH-rv | Bus | UNKNOWN | 0 | 0.00% |
| VBZ | Bus | (empty) | 0 | 0.00% |
| VBZ | Bus | ESTIMATED | 0 | 0.00% |
| VBZ | Bus | FORECAST | 0 | 0.00% |
| VBZ | Bus | GESCHAETZT | 16323 | 0.47% |
| VBZ | Bus | PROGNOSE | 96074 | 2.74% |
| VBZ | Bus | REAL | 3390847 | 96.63% |
| VBZ | Bus | UNBEKANNT | 5769 | 0.16% |
| VBZ | Bus | UNKNOWN | 0 | 0.00% |
| VBZ    Fpl | Tram | (empty) | 0 | 0.00% |
| VBZ    Fpl | Tram | ESTIMATED | 0 | 0.00% |
| VBZ    Fpl | Tram | FORECAST | 0 | 0.00% |
| VBZ    Fpl | Tram | GESCHAETZT | 6347 | 0.24% |
| VBZ    Fpl | Tram | PROGNOSE | 125308 | 4.76% |
| VBZ    Fpl | Tram | REAL | 2496761 | 94.75% |
| VBZ    Fpl | Tram | UNBEKANNT | 6727 | 0.26% |
| VBZ    Fpl | Tram | UNKNOWN | 0 | 0.00% |
| VDBB | Zug | (empty) | 0 | 0.00% |
| VDBB | Zug | ESTIMATED | 0 | 0.00% |
| VDBB | Zug | FORECAST | 0 | 0.00% |
| VDBB | Zug | REAL | 3 | 5.56% |
| VDBB | Zug | UNBEKANNT | 51 | 94.44% |
| VDBB | Zug | UNKNOWN | 0 | 0.00% |
| VLM | Bus | (empty) | 0 | 0.00% |
| VLM | Bus | ESTIMATED | 0 | 0.00% |
| VLM | Bus | FORECAST | 0 | 0.00% |
| VLM | Bus | PROGNOSE | 60931 | 13.30% |
| VLM | Bus | REAL | 397319 | 86.70% |
| VLM | Bus | UNBEKANNT | 14 | 0.00% |
| VLM | Bus | UNKNOWN | 0 | 0.00% |
| VMCV | Bus | (empty) | 0 | 0.00% |
| VMCV | Bus | ESTIMATED | 0 | 0.00% |
| VMCV | Bus | FORECAST | 0 | 0.00% |
| VMCV | Bus | GESCHAETZT | 1563 | 0.23% |
| VMCV | Bus | PROGNOSE | 16799 | 2.45% |
| VMCV | Bus | REAL | 668018 | 97.32% |
| VMCV | Bus | UNKNOWN | 0 | 0.00% |
| VSK-bkk | Bus | (empty) | 0 | 0.00% |
| VSK-bkk | Bus | ESTIMATED | 0 | 0.00% |
| VSK-bkk | Bus | FORECAST | 0 | 0.00% |
| VSK-bkk | Bus | PROGNOSE | 4564 | 5.84% |
| VSK-bkk | Bus | REAL | 73536 | 94.16% |
| VSK-bkk | Bus | UNKNOWN | 0 | 0.00% |
| VZO | Bus | (empty) | 0 | 0.00% |
| VZO | Bus | ESTIMATED | 0 | 0.00% |
| VZO | Bus | FORECAST | 0 | 0.00% |
| VZO | Bus | GESCHAETZT | 7469 | 0.71% |
| VZO | Bus | PROGNOSE | 31100 | 2.94% |
| VZO | Bus | REAL | 1017320 | 96.23% |
| VZO | Bus | UNBEKANNT | 1246 | 0.12% |
| VZO | Bus | UNKNOWN | 0 | 0.00% |
| WAB | Zahnradbahn | (empty) | 0 | 0.00% |
| WAB | Zahnradbahn | ESTIMATED | 0 | 0.00% |
| WAB | Zahnradbahn | FORECAST | 0 | 0.00% |
| WAB | Zahnradbahn | PROGNOSE | 272 | 2.22% |
| WAB | Zahnradbahn | REAL | 11841 | 96.57% |
| WAB | Zahnradbahn | UNBEKANNT | 149 | 1.22% |
| WAB | Zahnradbahn | UNKNOWN | 0 | 0.00% |
| ZB | Zug | (empty) | 0 | 0.00% |
| ZB | Zug | ESTIMATED | 0 | 0.00% |
| ZB | Zug | FORECAST | 0 | 0.00% |
| ZB | Zug | PROGNOSE | 3410 | 4.21% |
| ZB | Zug | REAL | 70801 | 87.45% |
| ZB | Zug | UNBEKANNT | 6753 | 8.34% |
| ZB | Zug | UNKNOWN | 0 | 0.00% |
| ZB Bus Fpl | Bus | (empty) | 0 | 0.00% |
| ZB Bus Fpl | Bus | ESTIMATED | 0 | 0.00% |
| ZB Bus Fpl | Bus | FORECAST | 0 | 0.00% |
| ZB Bus Fpl | Bus | REAL | 78 | 100.00% |
| ZB Bus Fpl | Bus | UNKNOWN | 0 | 0.00% |
| ZB-EV | Bus | (empty) | 0 | 0.00% |
| ZB-EV | Bus | ESTIMATED | 0 | 0.00% |
| ZB-EV | Bus | FORECAST | 0 | 0.00% |
| ZB-EV | Bus | PROGNOSE | 205 | 2.93% |
| ZB-EV | Bus | REAL | 6608 | 94.41% |
| ZB-EV | Bus | UNBEKANNT | 186 | 2.66% |
| ZB-EV | Bus | UNKNOWN | 0 | 0.00% |
| ZSSK | Zug | (empty) | 0 | 0.00% |
| ZSSK | Zug | ESTIMATED | 0 | 0.00% |
| ZSSK | Zug | FORECAST | 0 | 0.00% |
| ZSSK | Zug | REAL | 0 | 0.00% |
| ZSSK | Zug | UNBEKANNT | 196 | 100.00% |
| ZSSK | Zug | UNKNOWN | 0 | 0.00% |
| ZVB | Bus | (empty) | 0 | 0.00% |
| ZVB | Bus | ESTIMATED | 0 | 0.00% |
| ZVB | Bus | FORECAST | 0 | 0.00% |
| ZVB | Bus | GESCHAETZT | 3232 | 0.30% |
| ZVB | Bus | PROGNOSE | 7516 | 0.70% |
| ZVB | Bus | REAL | 1066822 | 98.92% |
| ZVB | Bus | UNBEKANNT | 847 | 0.08% |
| ZVB | Bus | UNKNOWN | 0 | 0.00% |
| sbg034 | Bus | (empty) | 0 | 0.00% |
| sbg034 | Bus | ESTIMATED | 0 | 0.00% |
| sbg034 | Bus | FORECAST | 0 | 0.00% |
| sbg034 | Bus | PROGNOSE | 5868 | 35.26% |
| sbg034 | Bus | REAL | 10642 | 63.95% |
| sbg034 | Bus | UNBEKANNT | 130 | 0.78% |
| sbg034 | Bus | UNKNOWN | 0 | 0.00% |
| ÖBB | Zug | (empty) | 0 | 0.00% |
| ÖBB | Zug | ESTIMATED | 0 | 0.00% |
| ÖBB | Zug | FORECAST | 0 | 0.00% |
| ÖBB | Zug | PROGNOSE | 25467 | 35.44% |
| ÖBB | Zug | REAL | 0 | 0.00% |
| ÖBB | Zug | UNBEKANNT | 46398 | 64.56% |
| ÖBB | Zug | UNKNOWN | 0 | 0.00% |

## Operators with less than 50% REAL arrival coverage

| Operator | Rows | REAL share |
| --- | --- | --- |
| BC-cmBC | 197 | 0.00% |
| BLM | 4500 | 0.00% |
| CD | 12 | 0.00% |
| DB | 67738 | 0.02% |
| DB Regio | 4697 | 20.55% |
| DVZO | 184 | 0.00% |
| ES | 120 | 40.83% |
| FLX | 346 | 0.00% |
| MBS | 418 | 0.00% |
| MÁV-START | 294 | 0.00% |
| NeTS-ÖBB | 13077 | 8.47% |
| SBB GmbH | 53310 | 5.93% |
| TRENORD | 16560 | 0.00% |
| Trenitalia | 12774 | 0.00% |
| VDBB | 54 | 5.56% |
| ZSSK | 196 | 0.00% |
| ÖBB | 71865 | 0.00% |

## Anomalies and flagged rows

| Condition | Rows |
| --- | --- |
| departure_before_arrival | 66246 |
| departure_before_planned | 4131260 |
| arrival_over_6_hours | 2527 |
| empty_stop_name | 327199 |
| cancelled | 512597 |
| pass_through | 2962 |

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
| NStCM | 0 |
| NeTS-ÖBB | 0 |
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
