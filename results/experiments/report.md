# Physical-design experiment results

MySQL version: `26.7.0`

Each time is the median of 5 EXPLAIN ANALYZE executions after one warm-up execution.


## E1

Compares a table scan, a composite filtering index, and a covering index.

| variant | condition | access_path | median_ms | rows_read | filesort | temp_table | join_algorithm |
|---|---|---|---|---|---|---|---|
| no helpful index | small state, one year | crash:ALL(no index) | 71.6 | 509919 | True | True |  |
| no helpful index | large state, all years | crash:ALL(no index) | 77.9 | 560161 | True | True |  |
| state and year index | small state, one year | crash:ref(experiment_crash_state_year) | 0.02 | 59 | True | True |  |
| state and year index | large state, all years | crash:range(experiment_crash_state_year) | 38.1 | 100486 | True | True |  |
| covering index | small state, one year | crash:ref(experiment_crash_covering) | 0.01 | 29 | True | True |  |
| covering index | large state, all years | crash:range(experiment_crash_covering) | 14.0 | 100486 | True | True |  |

### Full EXPLAIN ANALYZE plans


#### no helpful index — small state, one year

```text
-> Limit: 10 row(s)  (actual time=70.6..70.6 rows=1 loops=1)
    -> Sort: crashes DESC, limit input to 10 row(s) per chunk  (actual time=70.6..70.6 rows=1 loops=1)
        -> Table scan on <temporary>  (actual time=70.6..70.6 rows=1 loops=1)
            -> Aggregate using temporary table  (actual time=70.6..70.6 rows=1 loops=1)
                -> Filter: ((crash.crash_year = 2022) and (crash.state_code = 11))  (cost=51258 rows=740) (actual time=55.9..70.6 rows=28 loops=1)
                    -> Table scan on crash  (cost=51258 rows=507686) (actual time=0.319..60.6 rows=509887 loops=1)

```


#### no helpful index — large state, all years

```text
-> Limit: 10 row(s)  (actual time=80.4..80.4 rows=10 loops=1)
    -> Sort: crashes DESC, limit input to 10 row(s) per chunk  (actual time=80.4..80.4 rows=10 loops=1)
        -> Table scan on <temporary>  (actual time=80.4..80.4 rows=58 loops=1)
            -> Aggregate using temporary table  (actual time=80.4..80.4 rows=58 loops=1)
                -> Filter: ((crash.state_code = 6) and (crash.crash_year between 2010 and 2024))  (cost=51324 rows=1153) (actual time=0.445..73.8 rows=50213 loops=1)
                    -> Table scan on crash  (cost=51324 rows=508349) (actual time=0.336..62.6 rows=509887 loops=1)

```


#### state and year index — small state, one year

```text
-> Limit: 10 row(s)  (actual time=0.0226..0.0226 rows=1 loops=1)
    -> Sort: crashes DESC, limit input to 10 row(s) per chunk  (actual time=0.0225..0.0226 rows=1 loops=1)
        -> Table scan on <temporary>  (actual time=0.0218..0.0218 rows=1 loops=1)
            -> Aggregate using temporary table  (actual time=0.0216..0.0216 rows=1 loops=1)
                -> Index lookup on crash using experiment_crash_state_year (state_code = 11, crash_year = 2022)  (cost=9.8 rows=28) (actual time=0.0161..0.0171 rows=28 loops=1)

```


#### state and year index — large state, all years

```text
-> Limit: 10 row(s)  (actual time=38.1..38.1 rows=10 loops=1)
    -> Sort: crashes DESC, limit input to 10 row(s) per chunk  (actual time=38.1..38.1 rows=10 loops=1)
        -> Table scan on <temporary>  (actual time=38.1..38.1 rows=58 loops=1)
            -> Aggregate using temporary table  (actual time=38.1..38.1 rows=58 loops=1)
                -> Index range scan on crash using experiment_crash_state_year over (state_code = 6 AND 2010 <= crash_year <= 2024), with index condition: ((crash.state_code = 6) and (crash.crash_year between 2010 and 2024))  (cost=42791 rows=95090) (actual time=1.98..31.6 rows=50213 loops=1)

```


#### covering index — small state, one year

```text
-> Limit: 10 row(s)  (actual time=0.0065..0.00654 rows=1 loops=1)
    -> Sort: crashes DESC, limit input to 10 row(s) per chunk  (actual time=0.00637..0.00637 rows=1 loops=1)
        -> Stream results  (cost=10 rows=28) (actual time=0.00588..0.00592 rows=1 loops=1)
            -> Group aggregate: count(0), sum(crash.fatality_count)  (cost=10 rows=28) (actual time=0.00571..0.00571 rows=1 loops=1)
                -> Covering index lookup on crash using experiment_crash_covering (state_code = 11, crash_year = 2022)  (cost=3.57 rows=28) (actual time=0.00363..0.00459 rows=28 loops=1)

```


#### covering index — large state, all years

```text
-> Limit: 10 row(s)  (actual time=14.1..14.1 rows=10 loops=1)
    -> Sort: crashes DESC, limit input to 10 row(s) per chunk  (actual time=14.1..14.1 rows=10 loops=1)
        -> Table scan on <temporary>  (actual time=14.1..14.1 rows=58 loops=1)
            -> Aggregate using temporary table  (actual time=14.1..14.1 rows=58 loops=1)
                -> Filter: ((crash.state_code = 6) and (crash.crash_year between 2010 and 2024))  (cost=19613 rows=97646) (actual time=0.272..7.77 rows=50213 loops=1)
                    -> Covering index range scan on crash using experiment_crash_covering over (state_code = 6 AND 2010 <= crash_year <= 2024)  (cost=19613 rows=97646) (actual time=0.271..5.55 rows=50213 loops=1)

```


## E2

Compares filesort with an index that already stores rows in the needed order.

| variant | condition | access_path | median_ms | rows_read | filesort | temp_table | join_algorithm |
|---|---|---|---|---|---|---|---|
| table scan and filesort | california limit 20 | crash:ALL(no index) | 74.6 | 509889 | True | False |  |
| table scan and filesort | california limit 20000 | crash:ALL(no index) | 82.0 | 509889 | True | False |  |
| state and date index | california limit 20 | crash:ref(experiment_crash_state_date) | 2.09 | 20 | False | False |  |
| state and date index | california limit 20000 | crash:ref(experiment_crash_state_date) | 14.0 | 20000 | False | False |  |

### Full EXPLAIN ANALYZE plans


#### table scan and filesort — california limit 20

```text
-> Limit: 20 row(s)  (cost=51314 rows=20) (actual time=74.6..74.6 rows=20 loops=1)
    -> Sort: crash.crash_date DESC, crash.crash_id DESC, limit input to 20 row(s) per chunk  (cost=51314 rows=508254) (actual time=74.6..74.6 rows=20 loops=1)
        -> Filter: (crash.state_code = 6)  (cost=51314 rows=508254) (actual time=0.39..71 rows=50213 loops=1)
            -> Table scan on crash  (cost=51314 rows=508254) (actual time=0.297..61.3 rows=509887 loops=1)

```


#### table scan and filesort — california limit 20000

```text
-> Limit: 20000 row(s)  (cost=51324 rows=20000) (actual time=82.1..83.2 rows=20000 loops=1)
    -> Sort: crash.crash_date DESC, crash.crash_id DESC, limit input to 20000 row(s) per chunk  (cost=51324 rows=508349) (actual time=82.1..82.6 rows=20000 loops=1)
        -> Filter: (crash.state_code = 6)  (cost=51324 rows=508349) (actual time=0.401..72.2 rows=50213 loops=1)
            -> Table scan on crash  (cost=51324 rows=508349) (actual time=0.308..62.5 rows=509887 loops=1)

```


#### state and date index — california limit 20

```text
-> Limit: 20 row(s)  (cost=11802 rows=20) (actual time=2.08..2.08 rows=20 loops=1)
    -> Index lookup on crash using experiment_crash_state_date (state_code = 6) (reverse)  (cost=11802 rows=103352) (actual time=2.08..2.08 rows=20 loops=1)

```


#### state and date index — california limit 20000

```text
-> Limit: 20000 row(s)  (cost=11802 rows=20000) (actual time=2.13..14 rows=20000 loops=1)
    -> Index lookup on crash using experiment_crash_state_date (state_code = 6) (reverse)  (cost=11802 rows=103352) (actual time=2.13..13.4 rows=20000 loops=1)

```


## E3

Compares small and large sort buffers with an index-provided order.

| variant | condition | access_path | median_ms | rows_read | filesort | temp_table | join_algorithm |
|---|---|---|---|---|---|---|---|
| 32 KB sort buffer | all people killed | person:ALL(no index) | 334.0 | 1255015 | True | False |  |
| 16 MB sort buffer | all people killed | person:ALL(no index) | 327.0 | 1255015 | True | False |  |
| injury and age index | all people killed | person:ref(experiment_person_injury_age) | 465.0 | 554088 | False | False |  |

### Full EXPLAIN ANALYZE plans


#### 32 KB sort buffer — all people killed

```text
-> Sort: person.age DESC, person.person_id DESC  (cost=126110 rows=1.25e+6) (actual time=313..332 rows=554087 loops=1)
    -> Filter: (person.injury_severity_code = 4)  (cost=126110 rows=1.25e+6) (actual time=0.559..196 rows=554087 loops=1)
        -> Table scan on person  (cost=126110 rows=1.25e+6) (actual time=0.559..166 rows=1.26e+6 loops=1)

```


#### 16 MB sort buffer — all people killed

```text
-> Sort: person.age DESC, person.person_id DESC  (cost=126077 rows=1.25e+6) (actual time=351..370 rows=554087 loops=1)
    -> Filter: (person.injury_severity_code = 4)  (cost=126077 rows=1.25e+6) (actual time=0.575..199 rows=554087 loops=1)
        -> Table scan on person  (cost=126077 rows=1.25e+6) (actual time=0.575..168 rows=1.26e+6 loops=1)

```


#### injury and age index — all people killed

```text
-> Index lookup on person using experiment_person_injury_age (injury_severity_code = 4) (reverse)  (cost=65142 rows=626180) (actual time=4.85..465 rows=554087 loops=1)

```


## E4

Compares indexes used during a three-table join.

| variant | condition | access_path | median_ms | rows_read | filesort | temp_table | join_algorithm |
|---|---|---|---|---|---|---|---|
| baseline indexes | dc during 2022 | c:ref(idx_crash_county) -> p:ref(uk_person_natural) -> r:eq_ref(PRIMARY) | 0.35 | 587 | True | True | nested loop |
| baseline indexes | all states and years | c:range(uk_crash_natural) -> p:ref(uk_person_natural) -> r:eq_ref(PRIMARY) | 1573.0 | 3204551 | True | True | nested loop |
| crash state and year index | dc during 2022 | c:ref(experiment_crash_state_year) -> p:ref(uk_person_natural) -> r:eq_ref(PRIMARY) | 0.1 | 197 | True | True | nested loop |
| crash state and year index | all states and years | c:range(uk_crash_natural) -> p:ref(uk_person_natural) -> r:eq_ref(PRIMARY) | 1572.0 | 3204551 | True | True | nested loop |
| crash and covering person indexes | dc during 2022 | c:ref(experiment_crash_state_year) -> p:ref(experiment_person_covering) -> r:eq_ref(PRIMARY) | 0.05 | 147 | True | True | nested loop |
| crash and covering person indexes | all states and years | c:range(uk_crash_natural) -> p:ref(experiment_person_covering) -> r:eq_ref(PRIMARY) | 846.0 | 2503006 | True | True | nested loop |

### Full EXPLAIN ANALYZE plans


#### baseline indexes — dc during 2022

```text
-> Sort: people_killed DESC  (actual time=0.354..0.354 rows=5 loops=1)
    -> Table scan on <temporary>  (actual time=0.353..0.353 rows=5 loops=1)
        -> Aggregate using temporary table  (actual time=0.353..0.353 rows=5 loops=1)
            -> Nested loop inner join  (cost=430 rows=72.6) (actual time=0.196..0.345 rows=32 loops=1)
                -> Nested loop inner join  (cost=405 rows=72.6) (actual time=0.196..0.334 rows=32 loops=1)
                    -> Filter: (c.crash_year = 2022)  (cost=354 rows=61.4) (actual time=0.193..0.255 rows=28 loops=1)
                        -> Index lookup on c using idx_crash_county (state_code = 11)  (cost=354 rows=418) (actual time=0.177..0.247 rows=418 loops=1)
                    -> Filter: ((p.injury_severity_code = 4) and (p.restraint_use_code is not null))  (cost=0.594 rows=1.18) (actual time=0.00226..0.00274 rows=1.14 loops=28)
                        -> Index lookup on p using uk_person_natural (crash_id = c.crash_id)  (cost=0.594 rows=2.37) (actual time=0.00212..0.00257 rows=2.93 loops=28)
                -> Single-row index lookup on r using PRIMARY (restraint_use_code = p.restraint_use_code)  (cost=0.251 rows=1) (actual time=260e-6..276e-6 rows=1 loops=32)

```


#### baseline indexes — all states and years

```text
-> Sort: people_killed DESC  (actual time=1570..1570 rows=21 loops=1)
    -> Table scan on <temporary>  (actual time=1570..1570 rows=21 loops=1)
        -> Aggregate using temporary table  (actual time=1570..1570 rows=21 loops=1)
            -> Nested loop inner join  (cost=375709 rows=309285) (actual time=0.502..1456 rows=554087 loops=1)
                -> Nested loop inner join  (cost=267460 rows=309285) (actual time=0.501..1264 rows=554087 loops=1)
                    -> Filter: (c.crash_year between 2010 and 2024)  (cost=50960 rows=254411) (actual time=0.496..62.2 rows=509887 loops=1)
                        -> Covering index range scan on c using uk_crash_natural over (2010 <= crash_year <= 2024)  (cost=50960 rows=254411) (actual time=0.495..43.8 rows=509887 loops=1)
                    -> Filter: ((p.injury_severity_code = 4) and (p.restraint_use_code is not null))  (cost=0.608 rows=1.22) (actual time=0.00194..0.00228 rows=1.09 loops=509887)
                        -> Index lookup on p using uk_person_natural (crash_id = c.crash_id)  (cost=0.608 rows=2.43) (actual time=0.00181..0.00213 rows=2.46 loops=509887)
                -> Single-row index lookup on r using PRIMARY (restraint_use_code = p.restraint_use_code)  (cost=0.25 rows=1) (actual time=255e-6..271e-6 rows=1 loops=554087)

```


#### crash state and year index — dc during 2022

```text
-> Sort: people_killed DESC  (actual time=0.102..0.102 rows=5 loops=1)
    -> Table scan on <temporary>  (actual time=0.101..0.101 rows=5 loops=1)
        -> Aggregate using temporary table  (actual time=0.101..0.101 rows=5 loops=1)
            -> Nested loop inner join  (cost=41.7 rows=34.7) (actual time=0.00696..0.0927 rows=32 loops=1)
                -> Nested loop inner join  (cost=29.6 rows=34.7) (actual time=0.00625..0.0812 rows=32 loops=1)
                    -> Covering index lookup on c using experiment_crash_state_year (state_code = 11, crash_year = 2022)  (cost=3.62 rows=28) (actual time=0.00333..0.00433 rows=28 loops=1)
                    -> Filter: ((p.injury_severity_code = 4) and (p.restraint_use_code is not null))  (cost=0.684 rows=1.24) (actual time=0.00219..0.00267 rows=1.14 loops=28)
                        -> Index lookup on p using uk_person_natural (crash_id = c.crash_id)  (cost=0.684 rows=2.48) (actual time=0.00206..0.00251 rows=2.93 loops=28)
                -> Single-row index lookup on r using PRIMARY (restraint_use_code = p.restraint_use_code)  (cost=0.253 rows=1) (actual time=266e-6..280e-6 rows=1 loops=32)

```


#### crash state and year index — all states and years

```text
-> Sort: people_killed DESC  (actual time=1594..1594 rows=21 loops=1)
    -> Table scan on <temporary>  (actual time=1594..1594 rows=21 loops=1)
        -> Aggregate using temporary table  (actual time=1594..1594 rows=21 loops=1)
            -> Nested loop inner join  (cost=380059 rows=313428) (actual time=0.525..1478 rows=554087 loops=1)
                -> Nested loop inner join  (cost=270359 rows=313428) (actual time=0.523..1283 rows=554087 loops=1)
                    -> Filter: (c.crash_year between 2010 and 2024)  (cost=50960 rows=254411) (actual time=0.518..63 rows=509887 loops=1)
                        -> Covering index range scan on c using uk_crash_natural over (2010 <= crash_year <= 2024)  (cost=50960 rows=254411) (actual time=0.517..44.9 rows=509887 loops=1)
                    -> Filter: ((p.injury_severity_code = 4) and (p.restraint_use_code is not null))  (cost=0.616 rows=1.23) (actual time=0.00196..0.00231 rows=1.09 loops=509887)
                        -> Index lookup on p using uk_person_natural (crash_id = c.crash_id)  (cost=0.616 rows=2.46) (actual time=0.00183..0.00216 rows=2.46 loops=509887)
                -> Single-row index lookup on r using PRIMARY (restraint_use_code = p.restraint_use_code)  (cost=0.25 rows=1) (actual time=260e-6..276e-6 rows=1 loops=554087)

```


#### crash and covering person indexes — dc during 2022

```text
-> Sort: people_killed DESC  (actual time=0.0518..0.0519 rows=5 loops=1)
    -> Table scan on <temporary>  (actual time=0.0508..0.051 rows=5 loops=1)
        -> Aggregate using temporary table  (actual time=0.0506..0.0506 rows=5 loops=1)
            -> Nested loop inner join  (cost=45.6 rows=35.8) (actual time=0.00529..0.0428 rows=32 loops=1)
                -> Nested loop inner join  (cost=33 rows=35.8) (actual time=0.00458..0.032 rows=32 loops=1)
                    -> Covering index lookup on c using experiment_crash_state_year (state_code = 11, crash_year = 2022)  (cost=3.62 rows=28) (actual time=0.00333..0.00437 rows=28 loops=1)
                    -> Filter: (p.restraint_use_code is not null)  (cost=0.927 rows=1.28) (actual time=731e-6..914e-6 rows=1.14 loops=28)
                        -> Covering index lookup on p using experiment_person_covering (injury_severity_code = 4, crash_id = c.crash_id)  (cost=0.927 rows=1.28) (actual time=665e-6..814e-6 rows=1.14 loops=28)
                -> Single-row index lookup on r using PRIMARY (restraint_use_code = p.restraint_use_code)  (cost=0.253 rows=1) (actual time=254e-6..266e-6 rows=1 loops=32)

```


#### crash and covering person indexes — all states and years

```text
-> Sort: people_killed DESC  (actual time=843..843 rows=21 loops=1)
    -> Table scan on <temporary>  (actual time=843..843 rows=21 loops=1)
        -> Aggregate using temporary table  (actual time=843..843 rows=21 loops=1)
            -> Nested loop inner join  (cost=356567 rows=324841) (actual time=0.499..735 rows=554087 loops=1)
                -> Nested loop inner join  (cost=242872 rows=324841) (actual time=0.498..549 rows=554087 loops=1)
                    -> Filter: (c.crash_year between 2010 and 2024)  (cost=50865 rows=253938) (actual time=0.495..60.7 rows=509887 loops=1)
                        -> Covering index range scan on c using uk_crash_natural over (2010 <= crash_year <= 2024)  (cost=50865 rows=253938) (actual time=0.495..43.9 rows=509887 loops=1)
                    -> Filter: (p.restraint_use_code is not null)  (cost=0.628 rows=1.28) (actual time=711e-6..880e-6 rows=1.09 loops=509887)
                        -> Covering index lookup on p using experiment_person_covering (injury_severity_code = 4, crash_id = c.crash_id)  (cost=0.628 rows=1.28) (actual time=650e-6..786e-6 rows=1.09 loops=509887)
                -> Single-row index lookup on r using PRIMARY (restraint_use_code = p.restraint_use_code)  (cost=0.25 rows=1) (actual time=244e-6..260e-6 rows=1 loops=554087)

```


## E5

Compares aggregation with and without an ordered make index.

| variant | condition | access_path | median_ms | rows_read | filesort | temp_table | join_algorithm |
|---|---|---|---|---|---|---|---|
| no usable make index | all vehicles | vehicle:ALL(no index) | 135.0 | 1551801 | True | True |  |
| baseline make-model index | all vehicles | vehicle:index(idx_vehicle_make_model) | 69.4 | 775860 | True | True |  |
| single-column make index | all vehicles | vehicle:index(experiment_vehicle_make) | 67.4 | 775860 | True | True |  |

### Full EXPLAIN ANALYZE plans


#### no usable make index — all vehicles

```text
-> Limit: 15 row(s)  (actual time=135..135 rows=15 loops=1)
    -> Sort: vehicles DESC, limit input to 15 row(s) per chunk  (actual time=135..135 rows=15 loops=1)
        -> Table scan on <temporary>  (actual time=135..135 rows=80 loops=1)
            -> Aggregate using temporary table  (actual time=135..135 rows=80 loops=1)
                -> Table scan on vehicle  (cost=77970 rows=774487) (actual time=0.628..71.6 rows=775859 loops=1)

```


#### baseline make-model index — all vehicles

```text
-> Limit: 15 row(s)  (actual time=68.8..68.8 rows=15 loops=1)
    -> Sort: vehicles DESC, limit input to 15 row(s) per chunk  (actual time=68.8..68.8 rows=15 loops=1)
        -> Stream results  (cost=257342 rows=81) (actual time=0.419..68.8 rows=80 loops=1)
            -> Group aggregate: count(0)  (cost=257342 rows=81) (actual time=0.419..68.8 rows=80 loops=1)
                -> Covering index scan on vehicle using idx_vehicle_make_model  (cost=78960 rows=774177) (actual time=0.417..54.9 rows=775859 loops=1)

```


#### single-column make index — all vehicles

```text
-> Limit: 15 row(s)  (actual time=67.3..67.3 rows=15 loops=1)
    -> Sort: vehicles DESC, limit input to 15 row(s) per chunk  (actual time=67.3..67.3 rows=15 loops=1)
        -> Stream results  (cost=256922 rows=72) (actual time=0.396..67.3 rows=80 loops=1)
            -> Group aggregate: count(0)  (cost=256922 rows=72) (actual time=0.396..67.3 rows=80 loops=1)
                -> Covering index scan on vehicle using experiment_vehicle_make  (cost=78468 rows=774487) (actual time=0.395..53.4 rows=775859 loops=1)

```
