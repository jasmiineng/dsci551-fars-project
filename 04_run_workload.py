"""
step 4: run the sql query workload

the actual sql queries are stored in queries.py.

this script does the following:

1. reads every query from queries.py
2. runs each query against the fars mysql database
3. measures how long each query takes
4. prints the question and first 10 result rows
5. saves every full result as a csv file
6. creates workload.sql for use in mysql workbench

run with:

python3 04_run_workload.py
"""

import time

import pandas as pd
from sqlalchemy import text

from config import RESULTS_DIR, ROOT, get_engine
from queries import WORKLOAD, as_literal_sql


def create_results_folder():
    """create the folder where query results will be saved."""

    workload_results_folder = (
        RESULTS_DIR / "workload"
    )

    workload_results_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    return workload_results_folder


def create_workbench_sql_file():
    """
    create one sql file containing every workload query.

    this makes it easy to open and demonstrate the queries
    directly inside mysql workbench.
    """

    workload_sql_path = ROOT / "workload.sql"

    with open(
        workload_sql_path,
        "w",
        encoding="utf-8"
    ) as workload_sql_file:

        workload_sql_file.write(
            "-- dsci 551 fars project query workload\n"
        )

        workload_sql_file.write(
            "-- this file was created by "
            "04_run_workload.py\n\n"
        )

        workload_sql_file.write(
            "USE fars;\n\n"
        )

        # write every query from queries.py
        for query_information in WORKLOAD:

            query_id = query_information["id"]
            real_world_question = (
                query_information["question"]
            )
            database_operations = (
                query_information["operations"]
            )

            # turn parameters into normal example values
            workbench_sql = as_literal_sql(
                query_information
            )

            workload_sql_file.write(
                f"-- {query_id}: "
                f"{real_world_question}\n"
            )

            workload_sql_file.write(
                f"-- operations: "
                f"{database_operations}\n"
            )

            workload_sql_file.write(
                workbench_sql
            )

            workload_sql_file.write(
                ";\n\n"
            )

    print(
        f"created mysql workbench file: "
        f"{workload_sql_path}\n"
    )


def run_one_query(
    mysql_connection,
    query_information,
    workload_results_folder
):
    """run one query, print it, and save its results."""

    # get the information stored in queries.py
    query_id = query_information["id"]

    real_world_question = (
        query_information["question"]
    )

    sql_code = query_information["sql"]

    query_parameters = query_information["params"]

    database_operations = (
        query_information["operations"]
    )

    print("=" * 80)

    print(
        f"{query_id} - {real_world_question}"
    )

    print(
        f"operations: {database_operations}"
    )

    print(
        f"parameters: {query_parameters}"
    )

    # start the timer immediately before the query
    start_time = time.perf_counter()

    # send the query to mysql and receive the results
    query_results = pd.read_sql(
        text(sql_code),
        mysql_connection,
        params=query_parameters
    )

    # stop the timer immediately after mysql finishes
    end_time = time.perf_counter()

    # convert seconds into milliseconds
    query_time_in_milliseconds = (
        end_time - start_time
    ) * 1000

    # create the result file location
    result_csv_path = (
        workload_results_folder
        / f"{query_id}.csv"
    )

    # save the complete result
    query_results.to_csv(
        result_csv_path,
        index=False
    )

    print(
        f"result rows: {len(query_results):,}"
    )

    print(
        f"query time: "
        f"{query_time_in_milliseconds:.0f} ms"
    )

    print(
        f"saved result: {result_csv_path}"
    )

    print("\nfirst 10 result rows:")

    # print a message if the query returned nothing
    if query_results.empty:
        print("no rows were returned")

    else:
        print(
            query_results.head(10).to_string(
                index=False
            )
        )

    print()


def main():
    """run every query in the workload."""

    # make pandas print tables more clearly
    pd.set_option(
        "display.width",
        140
    )

    pd.set_option(
        "display.max_columns",
        None
    )

    # create the output folder
    workload_results_folder = (
        create_results_folder()
    )

    # create workload.sql for mysql workbench
    create_workbench_sql_file()

    # create a connection to the fars database
    print("connecting to the fars mysql database")

    mysql_engine = get_engine()

    number_of_successful_queries = 0
    failed_queries = []

    with mysql_engine.connect() as mysql_connection:

        # go through every query stored in WORKLOAD
        for query_information in WORKLOAD:

            query_id = query_information["id"]

            try:
                run_one_query(
                    mysql_connection,
                    query_information,
                    workload_results_folder
                )

                number_of_successful_queries += 1

            except Exception as error:
                print("=" * 80)

                print(
                    f"{query_id} failed"
                )

                print(
                    f"error: {error}\n"
                )

                failed_queries.append(query_id)

    # print the final summary
    print("=" * 80)

    print("workload summary")

    print(
        f"successful queries: "
        f"{number_of_successful_queries}"
    )

    print(
        f"failed queries: "
        f"{len(failed_queries)}"
    )

    if failed_queries:
        print(
            "query ids that failed: "
            f"{failed_queries}"
        )

    else:
        print(
            "all workload queries finished successfully"
        )


# start the program
main()
