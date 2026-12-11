"""
step 5: run physical-design experiments

this script compares how mysql runs queries under different
database designs.

the five experiments are:

E1: filtering with no index, a composite index, and a covering index
E2: sorting with and without an index that provides the correct order
E3: sorting with different memory sizes and an ordering index
E4: joining crash, person, and restraint tables
E5: grouping vehicles by make with different indexes

for every design, the script:

1. creates the experimental index if needed
2. runs explain
3. runs explain format=tree
4. warms up the query once
5. runs explain analyze five times
6. records the median execution time
7. records how many rows mysql read
8. removes the experimental index
9. saves all results and query plans

commands:

python3 05_experiments.py
    runs every experiment

python3 05_experiments.py E1
    runs only experiment E1

python3 05_experiments.py E1 E4
    runs only E1 and E4
"""

import re
import statistics
import sys
import time

import pandas as pd

from config import RESULTS_DIR, get_raw_connection


# run each measured query this many times
number_of_timing_runs = 5

# fars state codes
california_state_code = 6
dc_state_code = 11

first_project_year = 2010
last_project_year = 2024


# this pattern finds the real time inside explain analyze
actual_time_pattern = re.compile(
    r"actual time=([\d.]+)\.\.([\d.]+) "
    r"rows=([\d.e+]+) loops=(\d+)"
)


def remove_experiment_indexes(mysql_cursor):
    """
    remove indexes created by this experiment script.

    only indexes beginning with experiment_ are removed.
    normal database indexes are left alone.
    """

    find_indexes_query = """
        SELECT DISTINCT
            table_name,
            index_name
        FROM information_schema.statistics
        WHERE table_schema = DATABASE()
          AND index_name LIKE 'experiment\\_%'
    """

    mysql_cursor.execute(find_indexes_query)

    experimental_indexes = mysql_cursor.fetchall()

    for table_name, index_name in experimental_indexes:

        print(
            f"  removing index "
            f"{index_name} from {table_name}"
        )

        mysql_cursor.execute(
            f"DROP INDEX {index_name} "
            f"ON {table_name}"
        )


def create_experiment_indexes(
    mysql_cursor,
    index_commands
):
    """create all indexes needed for one design."""

    start_time = time.time()

    for index_command in index_commands:

        print(f"  creating: {index_command}")

        mysql_cursor.execute(index_command)

    seconds_used = time.time() - start_time

    return seconds_used


def update_optimizer_information(mysql_cursor):
    """
    update mysql's statistics after indexes change.

    mysql uses these statistics to choose a query plan.
    """

    mysql_cursor.execute(
        "ANALYZE TABLE crash, vehicle, person"
    )

    mysql_cursor.fetchall()


def get_table_row_count(
    mysql_cursor,
    table_name
):
    """count the total rows in one table."""

    mysql_cursor.execute(
        f"SELECT COUNT(*) FROM {table_name}"
    )

    return mysql_cursor.fetchone()[0]


def get_matching_row_count(
    mysql_cursor,
    count_query
):
    """count how many rows match one condition."""

    mysql_cursor.execute(count_query)

    return mysql_cursor.fetchone()[0]


def get_regular_explain(mysql_cursor, sql_query):
    """
    run the normal explain command.

    this returns:
    - table access order
    - access type
    - selected index
    - estimated rows
    - extra operations
    """

    mysql_cursor.execute(
        "EXPLAIN FORMAT=TRADITIONAL " + sql_query
    )

    column_names = []

    for description in mysql_cursor.description:
        column_names.append(
            description[0].lower()
        )

    explain_rows = []

    for result_row in mysql_cursor.fetchall():

        row_information = dict(
            zip(column_names, result_row)
        )

        explain_rows.append(row_information)

    access_parts = []
    estimated_row_parts = []
    extra_parts = []

    for row_information in explain_rows:

        table_name = row_information.get("table")
        access_type = row_information.get("type")
        index_name = row_information.get("key")

        if index_name is None:
            index_name = "no index"

        access_parts.append(
            f"{table_name}:"
            f"{access_type}"
            f"({index_name})"
        )

        estimated_row_parts.append(
            str(row_information.get("rows"))
        )

        extra_information = row_information.get(
            "extra"
        )

        if extra_information:
            extra_parts.append(
                f"{table_name}: "
                f"{extra_information}"
            )

    access_path = " -> ".join(access_parts)
    estimated_rows = " / ".join(
        estimated_row_parts
    )
    extra_information = " | ".join(extra_parts)

    return (
        access_path,
        estimated_rows,
        extra_information
    )


def get_tree_explain(mysql_cursor, sql_query):
    """get mysql's tree-shaped query plan."""

    mysql_cursor.execute(
        "EXPLAIN FORMAT=TREE " + sql_query
    )

    result = mysql_cursor.fetchone()

    return result[0]


def run_explain_analyze(
    mysql_cursor,
    sql_query
):
    """
    execute explain analyze.

    explain analyze actually runs the query and reports
    the real time and real row counts.
    """

    mysql_cursor.execute(
        "EXPLAIN ANALYZE " + sql_query
    )

    explain_analyze_text = (
        mysql_cursor.fetchone()[0]
    )

    time_match = actual_time_pattern.search(
        explain_analyze_text
    )

    if time_match:
        query_time_ms = float(
            time_match.group(2)
        )

    else:
        query_time_ms = float("nan")

    return query_time_ms, explain_analyze_text


def get_rows_read(mysql_cursor, sql_query):
    """
    count how many storage-engine rows mysql reads.

    mysql stores these counts in Handler_read status values.
    """

    mysql_cursor.execute("FLUSH STATUS")

    mysql_cursor.execute(sql_query)
    mysql_cursor.fetchall()

    mysql_cursor.execute(
        "SHOW SESSION STATUS "
        "LIKE 'Handler_read%'"
    )

    status_results = mysql_cursor.fetchall()

    total_rows_read = 0

    for status_name, status_value in status_results:

        # Handler_read_first only records the start of a scan
        if status_name != "Handler_read_first":
            total_rows_read += int(status_value)

    return total_rows_read


def get_sort_merge_passes(
    mysql_cursor,
    sql_query
):
    """
    count how many merge passes mysql needed for sorting.

    zero usually means the sort stayed in memory.
    a positive number means mysql needed more sorting work.
    """

    mysql_cursor.execute("FLUSH STATUS")

    mysql_cursor.execute(sql_query)
    mysql_cursor.fetchall()

    mysql_cursor.execute(
        "SHOW SESSION STATUS "
        "LIKE 'Sort_merge_passes'"
    )

    result = mysql_cursor.fetchone()

    if result is None:
        return 0

    return int(result[1])


def identify_plan_features(
    tree_plan,
    extra_information
):
    """look for important operations in the query plan."""

    all_plan_text = (
        tree_plan + " " + extra_information
    ).lower()

    uses_filesort = (
        "using filesort" in all_plan_text
        or "sort:" in all_plan_text
        or "sort row ids" in all_plan_text
    )

    uses_temporary_table = (
        "using temporary" in all_plan_text
        or "temporary table" in all_plan_text
    )

    uses_covering_index = (
        "covering index" in all_plan_text
        or "using index" in all_plan_text
    )

    uses_backward_scan = (
        "backward" in all_plan_text
    )

    if "hash join" in all_plan_text:
        join_method = "hash join"

    elif "nested loop" in all_plan_text:
        join_method = "nested loop"

    else:
        join_method = ""

    return {
        "filesort": uses_filesort,
        "temp_table": uses_temporary_table,
        "covering": uses_covering_index,
        "backward_scan": uses_backward_scan,
        "join_algorithm": join_method
    }


def run_one_design(
    mysql_connection,
    experiment_id,
    design_name,
    condition_name,
    sql_query,
    count_query,
    base_table,
    index_commands=None,
    session_commands=None,
    collect_sort_information=False
):
    """
    test one physical design under one query condition.

    example:
    E1 + composite index + california all years
    """

    if index_commands is None:
        index_commands = []

    if session_commands is None:
        session_commands = []

    mysql_cursor = mysql_connection.cursor()

    # remove indexes created by the previous design
    remove_experiment_indexes(mysql_cursor)

    # create the indexes for this design
    index_build_seconds = (
        create_experiment_indexes(
            mysql_cursor,
            index_commands
        )
    )

    # apply settings such as sort_buffer_size
    for session_command in session_commands:

        print(f"  setting: {session_command}")

        mysql_cursor.execute(session_command)

    # give the optimizer updated index statistics
    update_optimizer_information(mysql_cursor)

    # count the complete base table
    total_table_rows = get_table_row_count(
        mysql_cursor,
        base_table
    )

    # count rows matching this condition
    matching_rows = get_matching_row_count(
        mysql_cursor,
        count_query
    )

    if total_table_rows == 0:
        selectivity = 0

    else:
        selectivity = (
            matching_rows / total_table_rows
        )

    # get mysql's estimated plan
    (
        access_path,
        estimated_rows,
        extra_information
    ) = get_regular_explain(
        mysql_cursor,
        sql_query
    )

    # get the detailed tree plan
    tree_plan = get_tree_explain(
        mysql_cursor,
        sql_query
    )

    # run once before timing
    #
    # this helps place needed data in mysql's buffer pool
    mysql_cursor.execute(sql_query)
    mysql_cursor.fetchall()

    measured_times = []
    final_explain_analyze = ""

    # measure the query several times
    for run_number in range(
        number_of_timing_runs
    ):

        (
            measured_time,
            explain_analyze_text
        ) = run_explain_analyze(
            mysql_cursor,
            sql_query
        )

        measured_times.append(
            measured_time
        )

        final_explain_analyze = (
            explain_analyze_text
        )

    median_time = statistics.median(
        measured_times
    )

    minimum_time = min(measured_times)
    maximum_time = max(measured_times)

    rows_read = get_rows_read(
        mysql_cursor,
        sql_query
    )

    plan_features = identify_plan_features(
        tree_plan,
        extra_information
    )

    # these columns are included for every experiment
    sort_merge_passes = None
    initial_runs_spilled = None
    peak_sort_memory = None

    if collect_sort_information:

        sort_merge_passes = (
            get_sort_merge_passes(
                mysql_cursor,
                sql_query
            )
        )

    result = {
        "experiment": experiment_id,
        "variant": design_name,
        "condition": condition_name,
        "matching_rows": matching_rows,
        "selectivity": round(selectivity, 5),
        "access_path": access_path,
        "estimated_rows": estimated_rows,
        "extra": extra_information,
        "filesort": plan_features["filesort"],
        "temp_table": plan_features["temp_table"],
        "covering": plan_features["covering"],
        "backward_scan": plan_features[
            "backward_scan"
        ],
        "join_algorithm": plan_features[
            "join_algorithm"
        ],
        "median_ms": round(median_time, 2),
        "min_ms": round(minimum_time, 2),
        "max_ms": round(maximum_time, 2),
        "rows_read": rows_read,
        "index_build_s": round(
            index_build_seconds,
            2
        ),
        "sort_merge_passes": sort_merge_passes,
        "initial_runs_spilled": initial_runs_spilled,
        "peak_sort_memory": peak_sort_memory,
        "sql": sql_query,
        "explain_tree": tree_plan,
        "explain_analyze": final_explain_analyze
    }

    print(
        f"  {design_name}\n"
        f"    condition: {condition_name}\n"
        f"    median time: {median_time:.2f} ms\n"
        f"    rows read: {rows_read:,}\n"
        f"    access: {access_path}\n"
    )

    mysql_cursor.close()

    return result


def run_experiment_1(mysql_connection):
    """
    E1: compare filtering indexes.

    question:
    which counties had the most fatal crashes?
    """

    print(
        "\n=== E1: filtering and composite indexes"
    )

    experiment_results = []

    conditions = [
        {
            "name": "small state, one year",
            "state": dc_state_code,
            "first_year": 2022,
            "last_year": 2022
        },
        {
            "name": "large state, all years",
            "state": california_state_code,
            "first_year": first_project_year,
            "last_year": last_project_year
        }
    ]

    designs = [
        {
            "name": "no helpful index",
            "indexes": [],
            "hint": (
                "IGNORE INDEX "
                "(idx_crash_county, "
                "uk_crash_natural)"
            )
        },
        {
            "name": "state and year index",
            "indexes": [
                "CREATE INDEX "
                "experiment_crash_state_year "
                "ON crash(state_code, crash_year)"
            ],
            "hint": (
                "IGNORE INDEX "
                "(idx_crash_county, "
                "uk_crash_natural)"
            )
        },
        {
            "name": "covering index",
            "indexes": [
                "CREATE INDEX "
                "experiment_crash_covering "
                "ON crash("
                "state_code, crash_year, "
                "county_code, fatality_count)"
            ],
            "hint": (
                "IGNORE INDEX "
                "(idx_crash_county, "
                "uk_crash_natural)"
            )
        }
    ]

    for design in designs:

        for condition in conditions:

            sql_query = f"""
                SELECT
                    county_code,
                    COUNT(*) AS crashes,
                    SUM(fatality_count) AS deaths
                FROM crash
                {design["hint"]}
                WHERE state_code = {condition["state"]}
                  AND crash_year BETWEEN
                      {condition["first_year"]}
                      AND {condition["last_year"]}
                GROUP BY county_code
                ORDER BY crashes DESC
                LIMIT 10
            """

            count_query = f"""
                SELECT COUNT(*)
                FROM crash
                WHERE state_code = {condition["state"]}
                  AND crash_year BETWEEN
                      {condition["first_year"]}
                      AND {condition["last_year"]}
            """

            result = run_one_design(
                mysql_connection=mysql_connection,
                experiment_id="E1",
                design_name=design["name"],
                condition_name=condition["name"],
                sql_query=sql_query,
                count_query=count_query,
                base_table="crash",
                index_commands=design["indexes"]
            )

            experiment_results.append(result)

    return experiment_results


def run_experiment_2(mysql_connection):
    """
    E2: compare sorting with and without index order.

    question:
    what are the most recent california crashes?
    """

    print(
        "\n=== E2: order by and index ordering"
    )

    experiment_results = []

    conditions = [
        {
            "name": "california limit 20",
            "limit": 20
        },
        {
            "name": "california limit 20000",
            "limit": 20000
        }
    ]

    designs = [
        {
            "name": "table scan and filesort",
            "indexes": [],
            "hint": (
                "IGNORE INDEX "
                "(idx_crash_county, "
                "uk_crash_natural)"
            )
        },
        {
            "name": "state and date index",
            "indexes": [
                "CREATE INDEX "
                "experiment_crash_state_date "
                "ON crash("
                "state_code, crash_date)"
            ],
            "hint": (
                "IGNORE INDEX "
                "(idx_crash_county, "
                "uk_crash_natural)"
            )
        }
    ]

    for design in designs:

        for condition in conditions:

            sql_query = f"""
                SELECT
                    crash_id,
                    crash_date,
                    county_code,
                    fatality_count
                FROM crash
                {design["hint"]}
                WHERE state_code =
                    {california_state_code}
                ORDER BY
                    crash_date DESC,
                    crash_id DESC
                LIMIT {condition["limit"]}
            """

            count_query = f"""
                SELECT COUNT(*)
                FROM crash
                WHERE state_code =
                    {california_state_code}
            """

            result = run_one_design(
                mysql_connection=mysql_connection,
                experiment_id="E2",
                design_name=design["name"],
                condition_name=condition["name"],
                sql_query=sql_query,
                count_query=count_query,
                base_table="crash",
                index_commands=design["indexes"]
            )

            experiment_results.append(result)

    return experiment_results


def run_experiment_3(mysql_connection):
    """
    E3: compare sorting memory and an ordering index.

    question:
    list people killed, oldest first.
    """

    print(
        "\n=== E3: sorting and sort buffer size"
    )

    experiment_results = []

    sql_query_without_index = """
        SELECT
            person_id,
            crash_id,
            age,
            sex,
            restraint_use_code
        FROM person
        IGNORE INDEX (idx_person_injury)
        WHERE injury_severity_code = 4
        ORDER BY age DESC, person_id DESC
    """

    count_query = """
        SELECT COUNT(*)
        FROM person
        WHERE injury_severity_code = 4
    """

    designs = [
        {
            "name": "32 KB sort buffer",
            "indexes": [],
            "settings": [
                "SET SESSION "
                "sort_buffer_size = 32768"
            ],
            "sql": sql_query_without_index
        },
        {
            "name": "16 MB sort buffer",
            "indexes": [],
            "settings": [
                "SET SESSION "
                "sort_buffer_size = 16777216"
            ],
            "sql": sql_query_without_index
        },
        {
            "name": "injury and age index",
            "indexes": [
                "CREATE INDEX "
                "experiment_person_injury_age "
                "ON person("
                "injury_severity_code, age)"
            ],
            "settings": [
                "SET SESSION "
                "sort_buffer_size = 262144"
            ],
            "sql": """
                SELECT
                    person_id,
                    crash_id,
                    age,
                    sex,
                    restraint_use_code
                FROM person
                WHERE injury_severity_code = 4
                ORDER BY age DESC, person_id DESC
            """
        }
    ]

    for design in designs:

        result = run_one_design(
            mysql_connection=mysql_connection,
            experiment_id="E3",
            design_name=design["name"],
            condition_name="all people killed",
            sql_query=design["sql"],
            count_query=count_query,
            base_table="person",
            index_commands=design["indexes"],
            session_commands=design["settings"],
            collect_sort_information=True
        )

        experiment_results.append(result)

    # restore the normal session setting
    mysql_cursor = mysql_connection.cursor()

    mysql_cursor.execute(
        "SET SESSION sort_buffer_size = DEFAULT"
    )

    mysql_cursor.close()

    return experiment_results


def run_experiment_4(mysql_connection):
    """
    E4: compare indexes used for a three-table join.

    question:
    how does restraint use vary among people killed?
    """

    print(
        "\n=== E4: joins and index access"
    )

    experiment_results = []

    conditions = [
        {
            "name": "dc during 2022",
            "where": (
                f"c.state_code = "
                f"{dc_state_code} "
                "AND c.crash_year = 2022"
            )
        },
        {
            "name": "all states and years",
            "where": (
                f"c.crash_year BETWEEN "
                f"{first_project_year} "
                f"AND {last_project_year}"
            )
        }
    ]

    designs = [
        {
            "name": "baseline indexes",
            "indexes": []
        },
        {
            "name": "crash state and year index",
            "indexes": [
                "CREATE INDEX "
                "experiment_crash_state_year "
                "ON crash(state_code, crash_year)"
            ]
        },
        {
            "name": "crash and covering person indexes",
            "indexes": [
                "CREATE INDEX "
                "experiment_crash_state_year "
                "ON crash(state_code, crash_year)",

                "CREATE INDEX "
                "experiment_person_covering "
                "ON person("
                "injury_severity_code, "
                "crash_id, restraint_use_code)"
            ]
        }
    ]

    for design in designs:

        for condition in conditions:

            sql_query = f"""
                SELECT
                    r.restraint_use_name,
                    COUNT(*) AS people_killed
                FROM crash AS c
                JOIN person AS p
                    ON p.crash_id = c.crash_id
                JOIN restraint_use AS r
                    ON r.restraint_use_code =
                       p.restraint_use_code
                WHERE {condition["where"]}
                  AND p.injury_severity_code = 4
                GROUP BY r.restraint_use_name
                ORDER BY people_killed DESC
            """

            count_query = f"""
                SELECT COUNT(*)
                FROM crash AS c
                WHERE {condition["where"]}
            """

            result = run_one_design(
                mysql_connection=mysql_connection,
                experiment_id="E4",
                design_name=design["name"],
                condition_name=condition["name"],
                sql_query=sql_query,
                count_query=count_query,
                base_table="crash",
                index_commands=design["indexes"]
            )

            experiment_results.append(result)

    return experiment_results


def run_experiment_5(mysql_connection):
    """
    E5: compare group by with different indexes.

    question:
    which vehicle makes appear most frequently?
    """

    print(
        "\n=== E5: group by and aggregation"
    )

    experiment_results = []

    count_query = """
        SELECT COUNT(*)
        FROM vehicle
    """

    designs = [
        {
            "name": "no usable make index",
            "indexes": [],
            "hint": (
                "IGNORE INDEX "
                "(idx_vehicle_make_model)"
            )
        },
        {
            "name": "baseline make-model index",
            "indexes": [],
            "hint": ""
        },
        {
            "name": "single-column make index",
            "indexes": [
                "CREATE INDEX "
                "experiment_vehicle_make "
                "ON vehicle(make_code)"
            ],
            "hint": ""
        }
    ]

    for design in designs:

        sql_query = f"""
            SELECT
                make_code,
                COUNT(*) AS vehicles
            FROM vehicle
            {design["hint"]}
            GROUP BY make_code
            ORDER BY vehicles DESC
            LIMIT 15
        """

        result = run_one_design(
            mysql_connection=mysql_connection,
            experiment_id="E5",
            design_name=design["name"],
            condition_name="all vehicles",
            sql_query=sql_query,
            count_query=count_query,
            base_table="vehicle",
            index_commands=design["indexes"]
        )

        experiment_results.append(result)

    return experiment_results


def make_markdown_table(
    results_table,
    columns_to_show
):
    """turn experiment results into a markdown table."""

    markdown_lines = []

    markdown_lines.append(
        "| " + " | ".join(columns_to_show) + " |"
    )

    markdown_lines.append(
        "|" + "---|" * len(columns_to_show)
    )

    for row_number, result_row in (
        results_table.iterrows()
    ):

        row_values = []

        for column_name in columns_to_show:

            value = str(
                result_row[column_name]
            )

            # vertical bars would break a markdown table
            value = value.replace("|", "/")

            row_values.append(value)

        markdown_lines.append(
            "| " + " | ".join(row_values) + " |"
        )

    return "\n".join(markdown_lines)


def save_experiment_results(
    all_experiment_results,
    mysql_version
):
    """save the csv, json, and markdown report."""

    experiment_results_folder = (
        RESULTS_DIR / "experiments"
    )

    experiment_results_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    results_table = pd.DataFrame(
        all_experiment_results
    )

    # save a simple csv without the very long plans
    columns_for_csv = []

    for column_name in results_table.columns:

        if column_name not in [
            "explain_tree",
            "explain_analyze"
        ]:
            columns_for_csv.append(column_name)

    results_table[columns_for_csv].to_csv(
        experiment_results_folder
        / "experiment_results.csv",
        index=False
    )

    # save a complete json containing full plans
    results_table.to_json(
        experiment_results_folder
        / "experiment_results_full.json",
        orient="records",
        indent=2
    )

    report_lines = []

    report_lines.append(
        "# Physical-design experiment results\n"
    )

    report_lines.append(
        f"MySQL version: `{mysql_version}`\n"
    )

    report_lines.append(
        "Each time is the median of "
        f"{number_of_timing_runs} "
        "EXPLAIN ANALYZE executions after "
        "one warm-up execution.\n"
    )

    experiment_explanations = {
        "E1": (
            "Compares a table scan, a composite "
            "filtering index, and a covering index."
        ),
        "E2": (
            "Compares filesort with an index that "
            "already stores rows in the needed order."
        ),
        "E3": (
            "Compares small and large sort buffers "
            "with an index-provided order."
        ),
        "E4": (
            "Compares indexes used during a "
            "three-table join."
        ),
        "E5": (
            "Compares aggregation with and without "
            "an ordered make index."
        )
    }

    for experiment_id in [
        "E1",
        "E2",
        "E3",
        "E4",
        "E5"
    ]:

        one_experiment = results_table[
            results_table["experiment"]
            == experiment_id
        ]

        if one_experiment.empty:
            continue

        report_lines.append(
            f"\n## {experiment_id}\n"
        )

        report_lines.append(
            experiment_explanations[
                experiment_id
            ]
            + "\n"
        )

        columns_to_show = [
            "variant",
            "condition",
            "access_path",
            "median_ms",
            "rows_read",
            "filesort",
            "temp_table",
            "join_algorithm"
        ]

        report_lines.append(
            make_markdown_table(
                one_experiment,
                columns_to_show
            )
        )

        report_lines.append(
            "\n### Full EXPLAIN ANALYZE plans\n"
        )

        for row_number, result_row in (
            one_experiment.iterrows()
        ):

            report_lines.append(
                f"\n#### {result_row['variant']} — "
                f"{result_row['condition']}\n"
            )

            report_lines.append("```text")

            report_lines.append(
                result_row["explain_analyze"]
            )

            report_lines.append("```\n")

    report_path = (
        experiment_results_folder
        / "report.md"
    )

    report_path.write_text(
        "\n".join(report_lines),
        encoding="utf-8"
    )

    print(
        "\nsaved experiment files:"
    )

    print(
        experiment_results_folder
        / "experiment_results.csv"
    )

    print(
        experiment_results_folder
        / "experiment_results_full.json"
    )

    print(report_path)


def main():
    """run the selected experiments."""

    experiment_results_folder = (
        RESULTS_DIR / "experiments"
    )

    experiment_results_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    # read optional experiment names from terminal
    requested_experiments = []

    for terminal_argument in sys.argv[1:]:
        requested_experiments.append(
            terminal_argument.upper()
        )

    mysql_connection = get_raw_connection(
        autocommit=True
    )

    mysql_cursor = mysql_connection.cursor()

    # get the mysql version
    mysql_cursor.execute("SELECT VERSION()")

    mysql_version = mysql_cursor.fetchone()[0]

    print(f"MySQL version: {mysql_version}")

    # explain analyze requires mysql 8.0.18 or newer
    version_numbers = re.findall(
        r"\d+",
        mysql_version
    )

    first_three_version_numbers = tuple(
        int(number)
        for number in version_numbers[:3]
    )

    if first_three_version_numbers < (8, 0, 18):

        mysql_connection.close()

        raise SystemExit(
            "EXPLAIN ANALYZE requires "
            "MySQL 8.0.18 or newer"
        )

    mysql_cursor.close()

    all_experiment_results = []

    experiments_to_run = {
        "E1": run_experiment_1,
        "E2": run_experiment_2,
        "E3": run_experiment_3,
        "E4": run_experiment_4,
        "E5": run_experiment_5
    }

    try:
        for experiment_id, experiment_function in (
            experiments_to_run.items()
        ):

            # skip experiments not requested by the user
            if (
                requested_experiments
                and experiment_id
                not in requested_experiments
            ):
                continue

            experiment_results = experiment_function(
                mysql_connection
            )

            all_experiment_results.extend(
                experiment_results
            )

        # remove the final experimental indexes
        cleanup_cursor = (
            mysql_connection.cursor()
        )

        remove_experiment_indexes(
            cleanup_cursor
        )

        cleanup_cursor.execute(
            "SET SESSION "
            "sort_buffer_size = DEFAULT"
        )

        cleanup_cursor.close()

        save_experiment_results(
            all_experiment_results,
            mysql_version
        )

        print(
            "\nall selected experiments "
            "finished successfully"
        )

    except Exception as error:
        # try to remove experimental indexes after a failure
        print(
            "\nexperiment failed"
        )

        print(f"error: {error}")

        cleanup_cursor = (
            mysql_connection.cursor()
        )

        remove_experiment_indexes(
            cleanup_cursor
        )

        cleanup_cursor.close()

        raise

    finally:
        mysql_connection.close()


# start the program
main()
