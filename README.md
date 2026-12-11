# DSCI 551 Project: FARS Fatal Crash Database

**Team:** Alexis Meints and Jasmine Ng  
**Course:** DSCI 551 — Foundations of Data Management  
**Database:** MySQL  
**Application:** Streamlit

## About the project

This project builds a relational database from the National Highway Traffic Safety Administration’s Fatality Analysis Reporting System (FARS). FARS contains records about fatal motor-vehicle crashes in the United States.

The database covers **2010 through 2024** and contains three main types of records:

- **Crash:** where and when a fatal crash occurred, its weather and lighting conditions, and its fatality count
- **Vehicle:** the vehicles involved in each crash, including make, model, body type, and speeding information
- **Person:** drivers, passengers, pedestrians, cyclists, and other people involved in each crash

The project also includes a query workload, physical-design experiments, and a small Streamlit application. The experiments study how indexes, selectivity, sorting, joins, grouping, and `LIMIT` affect MySQL execution plans and performance.

## Data acquisition

The final acquisition pipeline uses two official NHTSA sources:

| Years | Source used |
|---|---|
| 2010–2017 | NHTSA Crash API |
| 2018 | NHTSA annual CSV fallback |
| 2019–2020 | NHTSA Crash API |
| 2021–2024 | NHTSA annual CSV downloads |

`01_acquire.py` is the main acquisition script. For years through 2020, it attempts to retrieve Accident, Vehicle, and Person data from the Crash API. If the API response is unavailable or incomplete, the script automatically uses that year’s official annual CSV download. Years after 2020 use the annual downloads.

The script saves the final files in a consistent layout:

```text
data/raw_csv/<year>/accident.csv
data/raw_csv/<year>/vehicle.csv
data/raw_csv/<year>/person.csv
data/raw_csv/<year>/source.txt
```

`source.txt` records whether the year came from the Crash API or the annual CSV download.

`01_acquire_csv.py` is also included as an annual-download-only alternative. It is not the main script used to create the mixed-source dataset described above.

## Pipeline

```text
NHTSA Crash API and annual FARS downloads
                    |
                    v
              01_acquire.py
                    |
                    v
          data/raw_csv/<year>/
                    |
                    v
              02_transform.py
                    |
                    v
              data/clean/
                    |
                    v
          schema.sql + 03_load.py
                    |
                    v
       queries.py + 04_run_workload.py
                    |
                    v
             05_experiments.py
                    |
                    v
                  app.py
```

## Main files

```text
Project/
├── 01_acquire.py          # Main hybrid API/annual-CSV acquisition pipeline
├── 01_acquire_csv.py      # Annual-download-only alternative
├── 02_transform.py        # Cleans, combines, and validates the source files
├── 03_load.py             # Creates and loads the MySQL database
├── 04_run_workload.py     # Runs Q1–Q9 and saves the results
├── 05_experiments.py      # Runs the physical-design experiments
├── app.py                 # Streamlit demonstration application
├── config.py              # Paths, years, and database settings
├── queries.py             # Shared parameterized SQL workload
├── schema.sql             # MySQL schema, keys, constraints, and indexes
├── workload.sql           # Workload queries for MySQL Workbench
├── requirements.txt       # Python packages
├── README.md
├── data/
│   ├── raw_csv/
│   ├── raw_zip/
│   ├── pilot_api/
│   └── clean/
└── results/
    ├── workload/
    └── experiments/
```

The large `data/` directory is excluded from GitHub. It can be recreated by running the acquisition and transformation scripts.

## Requirements

- Python 3.10 or newer
- MySQL Server 8.0.18 or newer
- MySQL Workbench, recommended
- An internet connection for acquisition
- Several gigabytes of available storage for the complete dataset

MySQL 8.0.18 or newer is required because the experiments use `EXPLAIN ANALYZE`.

You can check the MySQL version in Workbench with:

```sql
SELECT VERSION();
```

## Setup

### 1. Open the project folder

Example:

```bash
cd "/Users/yourname/path/to/Project"
```

### 2. Create a Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install the Python packages

```bash
python3 -m pip install -r requirements.txt
```

### 4. Create the MySQL project user

Connect to MySQL as an administrator in MySQL Workbench and run:

```sql
CREATE USER IF NOT EXISTS 'fars'@'localhost'
IDENTIFIED BY 'fars551';

GRANT ALL PRIVILEGES ON fars.* TO 'fars'@'localhost';
GRANT RELOAD, PROCESS ON *.* TO 'fars'@'localhost';

FLUSH PRIVILEGES;
```

The default connection values are stored in `config.py`. They can be overridden with environment variables:

```bash
export FARS_DB_HOST='localhost'
export FARS_DB_PORT='3306'
export FARS_DB_USER='fars'
export FARS_DB_PASSWORD='fars551'
export FARS_DB_NAME='fars'
```

If your local MySQL password is different, change only `FARS_DB_PASSWORD`.

## Run the complete project

Run the scripts in numerical order.

### Step 1: Acquire the data

Test the API using California 2020:

```bash
python3 01_acquire.py --pilot
```

Acquire the full 2010–2024 dataset:

```bash
python3 01_acquire.py
```

Acquire a custom year range:

```bash
python3 01_acquire.py --years 2018 2024
```

The acquisition is resumable. Completed files are reused, and each year’s `source.txt` records the source that was used.

To use only the official annual downloads instead of the hybrid process, run the optional alternative:

```bash
python3 01_acquire_csv.py
```

Do not run both acquisition scripts unless you intentionally want to replace or compare the raw files.

### Step 2: Transform the data

```bash
python3 02_transform.py
```

This step:

- combines the available years;
- standardizes columns and data types;
- converts invalid numeric placeholders to missing values;
- retains meaningful coded categories such as Unknown;
- removes duplicate natural keys;
- creates lookup tables;
- assigns `crash_id`, `vehicle_id`, and `person_id`;
- validates crash, vehicle, and person relationships; and
- writes the clean CSV files used by MySQL.

Before continuing, confirm that the script reports a successful transformation and no unresolved crash relationships.

### Step 3: Create and load MySQL

```bash
python3 03_load.py
```

This script runs `schema.sql`, creates the tables, and loads the clean CSV files. Lookup and parent tables are loaded before child tables so foreign-key constraints remain enabled.

> **Warning:** The load process recreates the `fars` database. Running it replaces the existing database.

### Step 4: Run the query workload

```bash
python3 04_run_workload.py
```

This script:

- runs every query defined in `queries.py`;
- prints sample results and timing information;
- saves full results under `results/workload/`; and
- writes `workload.sql` for MySQL Workbench.

### Step 5: Run the experiments

Run one experiment:

```bash
python3 05_experiments.py E1
```

Run all experiments:

```bash
python3 05_experiments.py
```

Results are saved in:

```text
results/experiments/experiment_results.csv
results/experiments/experiment_results_full.json
results/experiments/report.md
```

The experiment runner creates temporary indexes, collects repeated measurements and execution plans, and removes its temporary indexes when it finishes.

### Step 6: Start the app

```bash
python3 -m streamlit run app.py
```

Open the URL printed in Terminal, normally:

```text
http://localhost:8501
```

Keep Terminal open while Streamlit is running. Press `Control + C` to stop it.

If the database is already loaded, you do not need to rerun acquisition, transformation, or loading before reopening the app.

## Database design

The core relationships are:

```text
Crash 1 ── N Vehicle
Crash 1 ── N Person
Vehicle 1 ── N Person
```

`person.vehicle_id` is nullable because pedestrians, cyclists, and other non-occupants belong to a crash but are not associated with a vehicle.

Lookup tables store the labels for state, county, weather, lighting, vehicle make and model, body type, person type, injury severity, and restraint use.

Important design choices include:

- integer surrogate primary keys for compact relationships and secondary indexes;
- unique natural keys to preserve FARS identities;
- foreign keys and `CHECK` constraints for integrity;
- normalized lookup tables for coded categories;
- `NULL` for invalid or unknown numeric measurements; and
- retained Unknown categories when the category itself remains meaningful.

## Query workload

The workload contains ten parameterized queries:

- **Q1:** Counties with the most fatal crashes
- **Q2:** Fatal crashes and deaths over time
- **Q3:** Days and hours with the most fatal crashes
- **Q4:** Weather and lighting combinations
- **Q5:** Vehicle makes and models
- **Q5b:** Body types and speeding involvement
- **Q6:** Restraint use among killed occupants
- **Q7:** Most recent fatal crashes in a state
- **Q8:** Speeding involvement by state
- **Q9:** Pedestrian deaths by lighting and year

The queries demonstrate filtering, joins, grouping, aggregation, conditional aggregation, sorting, window functions, `HAVING`, and `LIMIT`.

## Physical-design experiments

| Experiment | Focus | Main alternatives |
|---|---|---|
| E1 | Selection, grouping, and selectivity | No helpful index; state/year index; covering index |
| E2 | `ORDER BY` and `LIMIT` | Table scan and filesort; state/date index |
| E3 | Internal and external sorting | 32 KB buffer; 16 MB buffer; injury/age index |
| E4 | Join processing | Baseline; crash filtering index; covering person index |
| E5 | `GROUP BY` | No make index; existing make/model index; make-only index |

Each reported result uses a warm-up run followed by five measured `EXPLAIN ANALYZE` executions. The experiment report records the median time, selected access path, indexes, estimated and actual rows, sorting behavior, temporary-table behavior, join strategy, and full plan.

## Streamlit application

The application retrieves its results from MySQL and includes four main areas:

- **Project and database:** database size, tables, indexes, acquisition details, and one related crash/vehicle/person example
- **Query workload:** filters, representative SQL queries, results, charts, `EXPLAIN`, and `EXPLAIN ANALYZE`
- **Live index comparison:** a controlled before-and-after index experiment with cleanup
- **Experiment results:** saved E1–E5 measurements and interpretations

The app is intentionally simple because the main focus of the project is database design and query processing rather than frontend development.

## Troubleshooting

### MySQL connection fails

Confirm that MySQL Server is running and that the values in `config.py` or the `FARS_DB_*` environment variables match your local MySQL account.

### A Python package is missing

```bash
python3 -m pip install -r requirements.txt
```

### Acquisition stops before finishing

Run the main acquisition command again:

```bash
python3 01_acquire.py
```

The script reuses completed years and falls back to annual downloads when necessary.

### Port 8501 is already in use

```bash
python3 -m streamlit run app.py --server.port 8502
```

Then open:

```text
http://localhost:8502
```

### Streamlit was suspended with Control + Z

Check background jobs:

```bash
jobs
```

Stop the suspended job using the number shown by `jobs`:

```bash
kill %1
```

Restart Streamlit and use `Control + C` when you want to stop it.

### Inspect leftover experiment indexes

```sql
SELECT
    table_name,
    index_name
FROM information_schema.statistics
WHERE table_schema = 'fars'
  AND index_name LIKE 'experiment\\_%';
```

## Repository note

The repository includes the project code, schema, query definitions, saved workload results, and experiment outputs. Large raw and clean data files are excluded because they can be reproduced from official NHTSA sources using `01_acquire.py` and the remaining pipeline scripts.