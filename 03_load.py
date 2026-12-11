"""
step 3: load the clean data into mysql

this script does the following:

1. connects to mysql
2. runs schema.sql to create the fars database and tables
3. reads every clean csv file
4. inserts the csv rows into the correct mysql table
5. loads parent tables before child tables
6. updates mysql's table statistics
7. prints the final table sizes

warning:
schema.sql drops and recreates the fars database.
running this file replaces the existing fars database.

run with:

python3 03_load.py
"""

import csv
import time

from config import CLEAN_DIR, ROOT, get_raw_connection


# tables must be loaded in this order
#
# for example:
# crash refers to state, county, weather, and light_condition
# vehicle refers to crash
# person refers to crash and vehicle
#
# therefore, the parent tables must be loaded first
tables_in_load_order = [
    "state",
    "county",
    "weather",
    "light_condition",
    "make",
    "make_model",
    "body_type",
    "person_type",
    "injury_severity",
    "restraint_use",
    "crash",
    "vehicle",
    "person"
]


# insert this many rows at one time
#
# inserting rows in groups is faster than inserting
# one row at a time and does not use too much memory
number_of_rows_per_group = 5000


def run_schema_file(mysql_cursor):
    """run every command inside schema.sql."""

    schema_path = ROOT / "schema.sql"

    print(f"reading schema from {schema_path}")

    with open(
        schema_path,
        "r",
        encoding="utf-8"
    ) as schema_file:

        schema_lines_without_comments = []

        for line in schema_file:

            # remove mysql comments that begin with --
            if "--" in line:
                line = line.split("--", 1)[0]

            schema_lines_without_comments.append(line)

    # put all the remaining lines back together
    complete_schema_text = "".join(
        schema_lines_without_comments
    )

    # schema.sql separates commands using semicolons
    sql_commands = complete_schema_text.split(";")

    for sql_command in sql_commands:

        sql_command = sql_command.strip()

        # skip empty text between semicolons
        if sql_command == "":
            continue

        mysql_cursor.execute(sql_command)


def make_insert_command(table_name, column_names):
    """create the mysql insert command for one table."""

    # example:
    # crash_id, st_case, crash_year
    column_text = ", ".join(column_names)

    # create one %s placeholder for every column
    placeholders = []

    for column_name in column_names:
        placeholders.append("%s")

    # example:
    # %s, %s, %s
    placeholder_text = ", ".join(placeholders)

    insert_command = (
        f"INSERT INTO {table_name} "
        f"({column_text}) "
        f"VALUES ({placeholder_text})"
    )

    return insert_command


def clean_one_csv_row(csv_row):
    """change empty csv cells into mysql null values."""

    cleaned_row = []

    for value in csv_row:

        # an empty csv value should become NULL in mysql
        if value == "":
            cleaned_row.append(None)

        else:
            cleaned_row.append(value)

    return tuple(cleaned_row)


def insert_group_of_rows(
    mysql_connection,
    mysql_cursor,
    insert_command,
    rows_to_insert
):
    """insert one group of rows into mysql."""

    if len(rows_to_insert) == 0:
        return

    mysql_cursor.executemany(
        insert_command,
        rows_to_insert
    )

    mysql_connection.commit()


def load_one_table(
    mysql_connection,
    mysql_cursor,
    table_name
):
    """load one clean csv file into one mysql table."""

    csv_path = CLEAN_DIR / f"{table_name}.csv"

    if not csv_path.exists():
        raise FileNotFoundError(
            f"missing clean file: {csv_path}"
        )

    print(f"loading {table_name}")

    start_time = time.time()
    total_rows_inserted = 0
    rows_waiting_to_be_inserted = []

    with open(
        csv_path,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as csv_file:

        csv_reader = csv.reader(csv_file)

        # the first csv row contains the column names
        column_names = next(csv_reader)

        insert_command = make_insert_command(
            table_name,
            column_names
        )

        # read the csv one row at a time
        for csv_row in csv_reader:

            cleaned_row = clean_one_csv_row(
                csv_row
            )

            rows_waiting_to_be_inserted.append(
                cleaned_row
            )

            # insert the group when it reaches 5,000 rows
            if (
                len(rows_waiting_to_be_inserted)
                == number_of_rows_per_group
            ):
                insert_group_of_rows(
                    mysql_connection,
                    mysql_cursor,
                    insert_command,
                    rows_waiting_to_be_inserted
                )

                total_rows_inserted += len(
                    rows_waiting_to_be_inserted
                )

                # start a new empty group
                rows_waiting_to_be_inserted = []

                # print progress every 100,000 rows
                if total_rows_inserted % 100000 == 0:
                    print(
                        f"  {table_name}: "
                        f"{total_rows_inserted:,} rows"
                    )

        # insert the final group if it has fewer than 5,000 rows
        if len(rows_waiting_to_be_inserted) > 0:

            insert_group_of_rows(
                mysql_connection,
                mysql_cursor,
                insert_command,
                rows_waiting_to_be_inserted
            )

            total_rows_inserted += len(
                rows_waiting_to_be_inserted
            )

    seconds_used = time.time() - start_time

    print(
        f"finished {table_name}: "
        f"{total_rows_inserted:,} rows "
        f"in {seconds_used:.1f} seconds\n"
    )


def update_mysql_statistics(mysql_cursor):
    """
    update mysql's information about the large tables.

    mysql uses these statistics when deciding how to run queries.
    """

    print("updating mysql table statistics")

    mysql_cursor.execute(
        "ANALYZE TABLE crash, vehicle, person"
    )

    # read the analyze results so no unread results remain
    mysql_cursor.fetchall()


def print_database_size(mysql_cursor):
    """print the row count and size estimated by mysql."""

    size_query = """
        SELECT
            table_name,
            table_rows,
            ROUND(data_length / 1024 / 1024, 1) AS data_mb,
            ROUND(index_length / 1024 / 1024, 1) AS index_mb
        FROM information_schema.tables
        WHERE table_schema = 'fars'
        ORDER BY data_length DESC
    """

    mysql_cursor.execute(size_query)

    database_size_results = mysql_cursor.fetchall()

    print("\ndatabase size")

    print(
        f"{'table':20s}"
        f"{'estimated rows':>18s}"
        f"{'data mb':>12s}"
        f"{'index mb':>12s}"
    )

    for result in database_size_results:

        table_name = result[0]
        estimated_rows = result[1]
        data_size_mb = result[2]
        index_size_mb = result[3]

        # mysql can occasionally return none for an estimate
        if estimated_rows is None:
            estimated_rows = 0

        if data_size_mb is None:
            data_size_mb = 0

        if index_size_mb is None:
            index_size_mb = 0

        print(
            f"{table_name:20s}"
            f"{estimated_rows:>18,}"
            f"{str(data_size_mb):>12s}"
            f"{str(index_size_mb):>12s}"
        )


def main():
    """create and load the complete mysql database."""

    mysql_connection = None
    mysql_cursor = None

    try:
        # connect without selecting a database yet
        #
        # the database does not exist until schema.sql creates it
        print("connecting to mysql")

        mysql_connection = get_raw_connection(
            database=None
        )

        mysql_cursor = mysql_connection.cursor()

        # create the fars database and all tables
        print("creating database and tables")

        run_schema_file(mysql_cursor)

        # select the newly created fars database
        mysql_connection.select_db("fars")

        print("database created successfully\n")

        # load every table in the correct order
        for table_name in tables_in_load_order:

            load_one_table(
                mysql_connection,
                mysql_cursor,
                table_name
            )

        # update information used by the mysql optimizer
        update_mysql_statistics(mysql_cursor)

        # show the final database size
        print_database_size(mysql_cursor)

        print("\ndatabase loading finished successfully")

    except Exception as error:
        # undo any unfinished group of rows
        if mysql_connection is not None:
            mysql_connection.rollback()

        print("\ndatabase loading failed")
        print(f"error: {error}")

        # raise the error again so python shows the full location
        raise

    finally:
        # always close the mysql cursor and connection
        if mysql_cursor is not None:
            mysql_cursor.close()

        if mysql_connection is not None:
            mysql_connection.close()


# start the program
main()
