{\rtf1\ansi\ansicpg1252\cocoartf2908
\cocoatextscaling0\cocoaplatform0{\fonttbl\f0\fswiss\fcharset0 Helvetica;}
{\colortbl;\red255\green255\blue255;}
{\*\expandedcolortbl;;}
\margl1440\margr1440\vieww11000\viewh12460\viewkind0
\pard\tx720\tx1440\tx2160\tx2880\tx3600\tx4320\tx5040\tx5760\tx6480\tx7200\tx7920\tx8640\pardirnatural\partightenfactor0

\f0\fs24 \cf0 # DSCI 551 Project: FARS Fatal Crash Database\
\
**Team:** Alexis Meints and Jasmine Ng  \
**Course:** DSCI 551  \
**Project approach:** MySQL database with deeper physical-design and query-processing analysis. We are not using a NoSQL component.\
\
## Project overview\
\
This project uses data from the National Highway Traffic Safety Administration\'92s Fatality Analysis Reporting System, or FARS. FARS contains information about fatal motor-vehicle crashes in the United States.\
\
We built a MySQL database containing three main entities:\
\
- **Crash:** when and where a crash occurred, weather and lighting conditions, and the number of fatalities\
- **Vehicle:** vehicles involved in each crash, including make, model, body type, speeding, and hit-and-run information\
- **Person:** drivers, passengers, pedestrians, cyclists, and other people involved in each crash\
\
The final database covers **2010 through 2024**. It supports queries about crash locations, yearly trends, time of day, weather, lighting, vehicles, speeding, restraint use, and pedestrian deaths.\
\
The main goal is not simply to summarize crash data. The project demonstrates database design, multi-table SQL queries, indexing, query plans, sorting, joins, aggregation, and physical-design decisions.\
\
## Data-acquisition approach\
\
Our proposal originally planned to use the NHTSA Crash API for the entire dataset. During implementation, we found that the bulk API officially supports data only through 2020 and can occasionally time out on individual requests.\
\
We therefore created a hybrid acquisition process:\
\
- **2010\'962020:** attempt to collect each state\'92s Accident, Vehicle, and Person data through the bulk API\
- **API failure:** automatically use that year\'92s official nationwide CSV download\
- **2021\'962024:** use NHTSA\'92s official annual CSV downloads because these years are not supported by the bulk endpoint\
\
In our completed acquisition:\
\
- 2010\'962017 and 2019\'962020 came through the API\
- 2018 used the annual CSV fallback after an API request failed\
- 2021\'962024 came from the annual CSV downloads\
\
Each year contains the same three required files:\
\
```text\
accident.csv\
vehicle.csv\
person.csv\
```\
\
The script records the method used for each year in:\
\
```text\
data/raw_csv/<year>/source.txt\
```\
\
## Project pipeline\
\
```text\
NHTSA FARS data\
        |\
        v\
01_acquire_csv.py\
API where supported, annual CSV otherwise\
        |\
        v\
data/raw_csv/<year>/\
Accident, Vehicle, and Person files\
        |\
        v\
02_transform.py\
Clean, combine, validate, and create lookup tables\
        |\
        v\
data/clean/\
Clean CSV files for every database table\
        |\
        v\
schema.sql + 03_load.py\
Create and populate the MySQL database\
        |\
        v\
queries.py + 04_run_workload.py\
Run and save the application query workload\
        |\
        v\
05_experiments.py\
Compare indexes, query plans, and execution performance\
        |\
        v\
app.py\
Streamlit interface used for the project demonstration\
```\
\
## Project files\
\
```text\
Project/\
\uc0\u9500 \u9472 \u9472  01_acquire_csv.py\
\uc0\u9500 \u9472 \u9472  02_transform.py\
\uc0\u9500 \u9472 \u9472  03_load.py\
\uc0\u9500 \u9472 \u9472  04_run_workload.py\
\uc0\u9500 \u9472 \u9472  05_experiments.py\
\uc0\u9500 \u9472 \u9472  app.py\
\uc0\u9500 \u9472 \u9472  config.py\
\uc0\u9500 \u9472 \u9472  queries.py\
\uc0\u9500 \u9472 \u9472  schema.sql\
\uc0\u9500 \u9472 \u9472  requirements.txt\
\uc0\u9500 \u9472 \u9472  README.md\
\uc0\u9500 \u9472 \u9472  data/\
\uc0\u9474    \u9500 \u9472 \u9472  raw_api/\
\uc0\u9474    \u9500 \u9472 \u9472  raw_zip/\
\uc0\u9474    \u9500 \u9472 \u9472  raw_csv/\
\uc0\u9474    \u9500 \u9472 \u9472  pilot_api/\
\uc0\u9474    \u9492 \u9472 \u9472  clean/\
\uc0\u9492 \u9472 \u9472  results/\
    \uc0\u9500 \u9472 \u9472  workload/\
    \uc0\u9492 \u9472 \u9472  experiments/\
```\
\
## Requirements\
\
The project requires:\
\
- Python 3.10 or newer\
- MySQL Server 8.0.18 or newer\
- MySQL Workbench\
- Approximately 3\'966 GB of available storage\
- An internet connection for data acquisition\
\
MySQL 8.0.18 or newer is required because the experiments use `EXPLAIN ANALYZE`.\
\
Check the installed MySQL version in Workbench:\
\
```sql\
SELECT VERSION();\
```\
\
## Initial setup\
\
### 1. Open Terminal in the project folder\
\
Example:\
\
```bash\
cd "/Users/jasmineng/Desktop/DSCI 551/Project"\
```\
\
### 2. Create and activate a Python environment\
\
```bash\
python3 -m venv .venv\
source .venv/bin/activate\
```\
\
### 3. Install the required packages\
\
```bash\
python3 -m pip install -r requirements.txt\
```\
\
If needed, the main packages can be installed directly:\
\
```bash\
python3 -m pip install requests curl_cffi pandas sqlalchemy pymysql cryptography streamlit\
```\
\
### 4. Create the project MySQL user\
\
Connect to MySQL as `root` in MySQL Workbench and run:\
\
```sql\
CREATE USER IF NOT EXISTS 'fars'@'localhost'\
IDENTIFIED BY 'fars551';\
\
GRANT ALL PRIVILEGES ON fars.* TO 'fars'@'localhost';\
\
GRANT RELOAD, PROCESS ON *.* TO 'fars'@'localhost';\
\
FLUSH PRIVILEGES;\
```\
\
The matching settings are stored in `config.py`:\
\
```python\
mysql_username = "fars"\
mysql_password = "fars551"\
mysql_database_name = "fars"\
```\
\
## Running the project\
\
Run the files in numerical order.\
\
### Step 1: Acquire the raw data\
\
Test the API with California 2020:\
\
```bash\
python3 01_acquire_csv.py --pilot\
```\
\
Run the complete 2010\'962024 acquisition:\
\
```bash\
python3 01_acquire_csv.py\
```\
\
The full acquisition is resumable. Existing completed years and valid API responses are reused.\
\
### Step 2: Clean and transform the data\
\
```bash\
python3 02_transform.py\
```\
\
This step:\
\
- Combines all available years\
- Keeps the fields needed by the database\
- Standardizes column names and data types\
- Removes duplicate records\
- Converts invalid numeric placeholders into missing values\
- Creates lookup tables\
- Assigns `crash_id`, `vehicle_id`, and `person_id`\
- Validates relationships among the tables\
\
Before continuing, confirm that the output ends with:\
\
```text\
transformation finished successfully\
```\
\
Also check the relationship results:\
\
```text\
vehicles without a crash (dropped): 0\
persons without a crash (dropped): 0\
```\
\
### Step 3: Build the MySQL database\
\
```bash\
python3 03_load.py\
```\
\
This runs `schema.sql`, creates the database tables, and loads the clean CSV files.\
\
The script loads parent tables before child tables so MySQL can enforce all foreign-key relationships.\
\
**Warning:** `schema.sql` drops and recreates the `fars` database. Running this step replaces the existing database.\
\
### Step 4: Run the query workload\
\
```bash\
python3 04_run_workload.py\
```\
\
This:\
\
- Runs every query stored in `queries.py`\
- Prints the first 10 rows\
- Measures the query\'92s round-trip time\
- Saves complete results under `results/workload/`\
- Creates `workload.sql` for MySQL Workbench\
\
### Step 5: Run the physical-design experiments\
\
Run one experiment first:\
\
```bash\
python3 05_experiments.py E1\
```\
\
Run all experiments:\
\
```bash\
python3 05_experiments.py\
```\
\
The complete experiment run may take 10\'9620 minutes because MySQL repeatedly builds indexes and executes `EXPLAIN ANALYZE`.\
\
Results are saved under:\
\
```text\
results/experiments/experiment_results.csv\
results/experiments/experiment_results_full.json\
results/experiments/report.md\
```\
\
The script removes its temporary `experiment_` indexes when it finishes.\
\
### Step 6: Start the Streamlit app\
\
```bash\
python3 -m streamlit run app.py\
```\
\
Open the app at:\
\
```text\
http://localhost:8501\
```\
\
Keep the Terminal window open while the app is running. Press `Control + C` to stop it.\
\
## Database design\
\
The database contains three main tables:\
\
```text\
Crash\
\uc0\u9500 \u9472 \u9472  can have many Vehicles\
\uc0\u9492 \u9472 \u9472  can have many People\
\
Vehicle\
\uc0\u9492 \u9472 \u9472  can have many People\
```\
\
People such as pedestrians and cyclists are connected to a crash but not a vehicle. For this reason, `person.vehicle_id` is allowed to be `NULL`.\
\
The database also includes lookup tables for:\
\
- State\
- County\
- Weather\
- Lighting condition\
- Vehicle make\
- Vehicle make and model\
- Body type\
- Person type\
- Injury severity\
- Restraint use\
\
These lookup tables avoid storing the same descriptive text in hundreds of thousands of rows.\
\
## Important design decisions\
\
| Decision | Reason |\
|---|---|\
| Hybrid API and CSV acquisition | The bulk API supports only 2010\'962020 and may time out. Annual CSV files provide the complete newer data. |\
| Raw API JSON and annual ZIP files are preserved | The acquisition and cleaning process can be repeated without changing the original source files. |\
| Separate Crash, Vehicle, and Person tables | One crash can involve multiple vehicles and people, so the data naturally forms one-to-many relationships. |\
| Surrogate integer IDs | Short integer primary keys make relationships and secondary indexes smaller and easier to manage. |\
| Natural keys remain unique | FARS identifiers such as year, case number, vehicle number, and person number are still enforced. |\
| Lookup tables | Coded values and their descriptions are stored once, which keeps the schema normalized. |\
| Invalid measurement codes become `NULL` | Values such as age `999` should not be included in averages or treated as real ages. |\
| Unknown category codes are retained | \'93Unknown\'94 weather or restraint use is still a meaningful recorded category. |\
| `person.vehicle_id` can be `NULL` | Pedestrians and cyclists are involved in a crash but are not occupants of a vehicle. |\
| Foreign-key indexes | InnoDB requires appropriate indexes to enforce foreign-key relationships. |\
\
## Query workload\
\
The database answers the following questions:\
\
- **Q1:** Which counties had the most fatal crashes?\
- **Q2:** How have fatal crashes and deaths changed over time?\
- **Q3:** On which days and hours do fatal crashes happen most often?\
- **Q4:** Which weather and lighting conditions are most common?\
- **Q5:** Which vehicle makes and models appear most frequently?\
- **Q5b:** Which vehicle body types appear most frequently, and how often is speeding involved?\
- **Q6:** How does restraint use vary among occupants who were killed?\
- **Q7:** What are the most recent fatal crashes in a selected state?\
- **Q8:** Which states have the highest percentage of speeding involvement?\
- **Q9:** How do pedestrian deaths vary by lighting condition and year?\
\
These queries use filtering, multi-table joins, `GROUP BY`, aggregation, sorting, window functions, and limits.\
\
## Physical-design experiments\
\
The project uses five experiments to compare alternative database designs.\
\
| Experiment | Main concept | Designs compared |\
|---|---|---|\
| E1 | Filtering and selectivity | No helpful index, `(state_code, crash_year)`, and a covering index |\
| E2 | `ORDER BY` and `LIMIT` | Table scan with filesort versus `(state_code, crash_date)` |\
| E3 | Sorting and memory | 32 KB buffer, 16 MB buffer, and `(injury_severity_code, age)` |\
| E4 | Multi-table joins | Baseline indexes, crash filtering index, and a covering person index |\
| E5 | `GROUP BY` aggregation | No make index, existing make-model index, and make-only index |\
\
For every design, the script records:\
\
- Access path\
- Index selected by MySQL\
- Estimated rows\
- Actual execution time\
- Rows read by the storage engine\
- Filesort usage\
- Temporary-table usage\
- Join algorithm\
- Full `EXPLAIN ANALYZE` plan\
\
Queries are run once before timing to warm the MySQL buffer pool. Each measured result is the median of five `EXPLAIN ANALYZE` executions.\
\
The optimizer does not always select the plan predicted by theory. Our conclusions should therefore be based on the actual plans and measurements generated on our computers.\
\
## Streamlit demo\
\
The app contains four pages:\
\
### Overview\
\
Shows:\
\
- Database row counts\
- Year range\
- Table and index sizes\
- Current indexes\
- One example crash with its related vehicles and people\
\
### SQL queries\
\
Allows the user to:\
\
- Select a project question\
- Change state and year filters\
- Run the SQL\
- View the results\
- View a chart when applicable\
- View `EXPLAIN` and `EXPLAIN ANALYZE`\
\
### Index test\
\
Provides a live before-and-after index demonstration:\
\
1. Run a query without a temporary demo index.\
2. Create a `demo_` index.\
3. Run the same query again.\
4. Compare the plans and execution times.\
5. Remove the temporary index.\
\
### Experiment results\
\
Displays the results generated by `05_experiments.py`, including execution time, rows read, access paths, sorting, temporary tables, and join methods.\
\
## Suggested demo order\
\
| Demo section | What to show | Presenter |\
|---|---|---|\
| Data acquisition | Run the API pilot, show annual source files, and explain the hybrid approach | Alexis |\
| Transformation | Explain cleaning, keys, missing values, and relationship checks | Alexis |\
| Database | Use the Overview page to show tables, sizes, relationships, and sample records | Jasmine |\
| Query workload | Run Q1, Q5, and Q6 with different filters | Jasmine |\
| Physical design | Use the Index test page for a before-and-after comparison | Alexis |\
| Query processing | Show E3 sorting results and E4 join results | Both |\
| Questions | Both team members should understand the complete pipeline | Both |\
\
## Troubleshooting\
\
### Python command not found\
\
Use:\
\
```bash\
python3\
```\
\
instead of:\
\
```bash\
python\
```\
\
### Missing Python package\
\
Reinstall the requirements:\
\
```bash\
python3 -m pip install -r requirements.txt\
```\
\
### MySQL connection fails\
\
Confirm that MySQL Server is running and that the username and password in `config.py` match the project user.\
\
### Access denied for `fars@localhost`\
\
Run the MySQL user-creation commands again while connected as `root`.\
\
### Acquisition stops\
\
Run the command again:\
\
```bash\
python3 01_acquire_csv.py\
```\
\
Completed API responses and years will be reused.\
\
### Streamlit command not found\
\
Use:\
\
```bash\
python3 -m streamlit run app.py\
```\
\
### Port 8501 is already being used\
\
Use a different port:\
\
```bash\
python3 -m streamlit run app.py --server.port 8502\
```\
\
### Experiment script stops\
\
Experimental indexes normally begin with `experiment_`. The script attempts to remove them automatically after a failure. They can also be inspected in MySQL Workbench using:\
\
```sql\
SELECT\
    table_name,\
    index_name\
FROM information_schema.statistics\
WHERE table_schema = 'fars'\
  AND index_name LIKE 'experiment\\\\_%';\
```}