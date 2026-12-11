"""Simple Streamlit demo for the DSCI 551 FARS database project.

This app reads live data from MySQL. It does not use hard-coded query results.

Run it from the project folder with:
    python3 -m streamlit run app.py
"""

import statistics
import time
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import text

from config import RESULTS_DIR, ROOT, get_engine
from queries import BY_ID, WORKLOAD


# ---------------------------------------------------------
# Basic page setup
# ---------------------------------------------------------

st.set_page_config(
    page_title="FARS Crash Database",
    page_icon="🚗",
    layout="wide",
)


# A little styling, but nothing fancy. The database work is the focus.
st.markdown(
    """
    <style>
        .block-container {max-width: 1250px; padding-top: 2rem;}
        h1, h2, h3 {letter-spacing: -0.02em;}
        [data-testid="stMetric"] {
            background: #f5f6f7;
            border: 1px solid #dedede;
            border-radius: 6px;
            padding: 12px;
        }
        .small-note {color: #5f6368; font-size: 0.92rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# Database helper functions
# ---------------------------------------------------------

@st.cache_resource
def database_engine():
    """Create one reusable connection engine."""
    return get_engine()


def read_from_database(sql, parameters=None):
    """Run a SELECT query and return the answer as a pandas table."""
    if parameters is None:
        parameters = {}

    with database_engine().connect() as connection:
        return pd.read_sql(text(sql), connection, params=parameters)


def run_database_command(sql):
    """Run a database command such as CREATE INDEX or DROP INDEX."""
    with database_engine().begin() as connection:
        connection.execute(text(sql))


def get_regular_explain(sql, parameters=None):
    """Get MySQL's estimated query plan as a table."""
    return read_from_database(
        "EXPLAIN FORMAT=TRADITIONAL " + sql,
        parameters,
    )


def get_explain_analyze(sql, parameters=None):
    """Run EXPLAIN ANALYZE and return MySQL's actual plan text."""
    if parameters is None:
        parameters = {}

    with database_engine().connect() as connection:
        result = connection.execute(
            text("EXPLAIN ANALYZE " + sql),
            parameters,
        )
        return result.scalar()


def run_query_three_times(sql, parameters=None):
    """Run a query three times and return its median app-level time."""
    if parameters is None:
        parameters = {}

    times_in_ms = []
    final_answer = None

    for _ in range(3):
        start_time = time.perf_counter()
        final_answer = read_from_database(sql, parameters)
        end_time = time.perf_counter()
        times_in_ms.append((end_time - start_time) * 1000)

    return final_answer, statistics.median(times_in_ms), times_in_ms


def remove_demo_index():
    """Remove the temporary index if it exists."""
    existing_indexes = read_from_database(
        """
        SELECT index_name
        FROM information_schema.statistics
        WHERE table_schema = DATABASE()
          AND table_name = 'crash'
          AND index_name = 'demo_crash_state_date_id'
        LIMIT 1
        """
    )

    if not existing_indexes.empty:
        run_database_command(
            "DROP INDEX demo_crash_state_date_id ON crash"
        )


def explain_summary(explain_table):
    """Pull a few easy-to-read facts from a regular EXPLAIN table."""
    access_types = ""
    selected_indexes = ""
    estimated_rows = 0
    extra_notes = ""

    if "type" in explain_table.columns:
        access_types = ", ".join(
            explain_table["type"].dropna().astype(str).unique()
        )

    if "key" in explain_table.columns:
        keys = explain_table["key"].dropna().astype(str).unique()
        selected_indexes = ", ".join(keys) if len(keys) else "None"

    if "rows" in explain_table.columns:
        estimated_rows = int(
            pd.to_numeric(explain_table["rows"], errors="coerce")
            .fillna(0)
            .sum()
        )

    if "Extra" in explain_table.columns:
        extra_notes = " | ".join(
            explain_table["Extra"].dropna().astype(str)
        )

    return {
        "Access type": access_types or "Not shown",
        "Selected index": selected_indexes or "None",
        "Estimated rows": estimated_rows,
        "Plan notes": extra_notes or "None",
    }


@st.cache_data(ttl=60)
def database_summary():
    """Get the main database counts directly from MySQL."""
    return read_from_database(
        """
        SELECT
            (SELECT COUNT(*) FROM crash) AS crashes,
            (SELECT COUNT(*) FROM vehicle) AS vehicles,
            (SELECT COUNT(*) FROM person) AS people,
            (SELECT MIN(crash_year) FROM crash) AS first_year,
            (SELECT MAX(crash_year) FROM crash) AS last_year
        """
    )


@st.cache_data(ttl=60)
def state_list():
    """Get the state choices from MySQL."""
    return read_from_database(
        "SELECT state_code, state_name FROM state ORDER BY state_name"
    )


# ---------------------------------------------------------
# Shared heading and navigation
# ---------------------------------------------------------

st.title("U.S. Fatal Crash Database")
st.caption("NHTSA FARS data, 2010–2024 · Alexis Meints and Jasmine Ng")

page = st.sidebar.radio(
    "Pages",
    [
        "Project and database",
        "Query workload",
        "Live index comparison",
        "Experiment results",
        "Demo reference",
    ],
)

st.sidebar.divider()
st.sidebar.caption(
    "All crash, vehicle, person, query, and plan results shown in this app "
    "come from the MySQL database."
)


# =========================================================
# PAGE 1: PROJECT AND DATABASE
# =========================================================

if page == "Project and database":
    st.header("Project and database")
    st.write(
        "This project turns NHTSA Fatality Analysis Reporting System data "
        "into a relational MySQL database for studying fatal crashes in the United States."
    )

    with st.expander("How the data gets into MySQL", expanded=True):
        st.write(
            "1. **Acquire:** `01_acquire.py` collects FARS data from the Crash API "
            "when it is supported and uses NHTSA's official annual CSV downloads "
            "for unsupported or failed years."
        )
        st.write(
            "2. **Transform:** `02_transform.py` cleans values, standardizes data "
            "types, removes invalid relationships, and creates one clean CSV per table."
        )
        st.write(
            "3. **Load:** `03_load.py` creates the schema and loads the clean tables "
            "into MySQL in parent-before-child order."
        )
        st.write(
            "4. **Analyze:** the workload and experiment scripts run SQL queries, "
            "compare physical designs, and save measured results."
        )

        source_rows = []
        source_folder = Path(ROOT) / "data" / "raw_csv"

        for year in range(2010, 2025):
            source_file = source_folder / str(year) / "source.txt"
            if source_file.exists():
                source_name = source_file.read_text().strip()
                source_name = source_name.replace("source:", "").strip()
                source_rows.append({"Year": year, "Acquisition source": source_name})

        if source_rows:
            st.write("**Actual source used for each year**")
            st.dataframe(
                pd.DataFrame(source_rows),
                hide_index=True,
                use_container_width=True,
            )

    try:
        summary = database_summary().iloc[0]

        metric_1, metric_2, metric_3, metric_4 = st.columns(4)
        metric_1.metric("Fatal crashes", f"{int(summary['crashes']):,}")
        metric_2.metric("Vehicles", f"{int(summary['vehicles']):,}")
        metric_3.metric("People", f"{int(summary['people']):,}")
        metric_4.metric(
            "Years",
            f"{int(summary['first_year'])}–{int(summary['last_year'])}",
        )

        st.subheader("Important relationships")
        relationship_table = pd.DataFrame(
            [
                {
                    "Parent": "crash",
                    "Child": "vehicle",
                    "Relationship": "One crash can have many vehicles",
                    "Connection": "vehicle.crash_id → crash.crash_id",
                },
                {
                    "Parent": "crash",
                    "Child": "person",
                    "Relationship": "One crash can have many people",
                    "Connection": "person.crash_id → crash.crash_id",
                },
                {
                    "Parent": "vehicle",
                    "Child": "person",
                    "Relationship": "One vehicle can have many occupants",
                    "Connection": "person.vehicle_id → vehicle.vehicle_id",
                },
            ]
        )
        st.dataframe(relationship_table, hide_index=True, use_container_width=True)
        st.caption(
            "person.vehicle_id is nullable because pedestrians and other non-occupants "
            "are connected to a crash but not to a vehicle."
        )

        st.subheader("One example crash")
        example_ids = read_from_database(
            """
            SELECT crash_id
            FROM crash
            WHERE num_vehicles >= 2
            ORDER BY crash_id
            LIMIT 1
            """
        )

        if example_ids.empty:
            st.info("No example crash was found.")
        else:
            default_crash_id = int(example_ids.iloc[0]["crash_id"])
            selected_crash_id = int(
                st.number_input(
                    "Crash ID",
                    min_value=1,
                    value=default_crash_id,
                    step=1,
                )
            )

            crash_answer = read_from_database(
                """
                SELECT
                    c.crash_id,
                    c.crash_date,
                    c.crash_hour,
                    s.state_name,
                    co.county_name,
                    w.weather_name,
                    l.light_name,
                    c.num_vehicles,
                    c.fatality_count
                FROM crash c
                JOIN state s ON s.state_code = c.state_code
                JOIN county co
                  ON co.state_code = c.state_code
                 AND co.county_code = c.county_code
                LEFT JOIN weather w ON w.weather_code = c.weather_code
                LEFT JOIN light_condition l ON l.light_code = c.light_code
                WHERE c.crash_id = :crash_id
                """,
                {"crash_id": selected_crash_id},
            )

            if crash_answer.empty:
                st.warning("That crash ID was not found.")
            else:
                st.dataframe(crash_answer, hide_index=True, use_container_width=True)

                vehicle_answer = read_from_database(
                    """
                    SELECT
                        v.vehicle_no,
                        m.make_name,
                        mm.model_name,
                        v.model_year,
                        b.body_type_name,
                        v.is_speeding,
                        v.is_hit_and_run
                    FROM vehicle v
                    LEFT JOIN make m ON m.make_code = v.make_code
                    LEFT JOIN make_model mm
                      ON mm.make_code = v.make_code
                     AND mm.model_code = v.model_code
                    LEFT JOIN body_type b
                      ON b.body_type_code = v.body_type_code
                    WHERE v.crash_id = :crash_id
                    ORDER BY v.vehicle_no
                    """,
                    {"crash_id": selected_crash_id},
                )

                person_answer = read_from_database(
                    """
                    SELECT
                        p.vehicle_no,
                        p.person_no,
                        pt.person_type_name,
                        p.age,
                        p.sex,
                        i.injury_severity_name,
                        r.restraint_use_name
                    FROM person p
                    LEFT JOIN person_type pt
                      ON pt.person_type_code = p.person_type_code
                    LEFT JOIN injury_severity i
                      ON i.injury_severity_code = p.injury_severity_code
                    LEFT JOIN restraint_use r
                      ON r.restraint_use_code = p.restraint_use_code
                    WHERE p.crash_id = :crash_id
                    ORDER BY p.vehicle_no, p.person_no
                    """,
                    {"crash_id": selected_crash_id},
                )

                left, right = st.columns(2)
                left.write(f"**Vehicles ({len(vehicle_answer):,})**")
                left.dataframe(
                    vehicle_answer,
                    hide_index=True,
                    use_container_width=True,
                )
                right.write(f"**People ({len(person_answer):,})**")
                right.dataframe(
                    person_answer,
                    hide_index=True,
                    use_container_width=True,
                )

        st.subheader("Database size")
        size_table = read_from_database(
            """
            SELECT
                table_name,
                table_rows AS estimated_rows,
                ROUND(data_length / 1024 / 1024, 1) AS data_mb,
                ROUND(index_length / 1024 / 1024, 1) AS index_mb,
                ROUND((data_length + index_length) / 1024 / 1024, 1) AS total_mb
            FROM information_schema.tables
            WHERE table_schema = DATABASE()
            ORDER BY data_length + index_length DESC
            """
        )

        total_database_mb = pd.to_numeric(
            size_table["total_mb"], errors="coerce"
        ).fillna(0).sum()
        st.write(f"Approximate total database size: **{total_database_mb:,.1f} MB**")
        st.dataframe(size_table, hide_index=True, use_container_width=True)

        with st.expander("Inspect table columns and indexes"):
            selected_table = st.selectbox(
                "Table",
                ["crash", "vehicle", "person"],
            )

            column_table = read_from_database(
                """
                SELECT
                    column_name,
                    column_type,
                    is_nullable,
                    column_key
                FROM information_schema.columns
                WHERE table_schema = DATABASE()
                  AND table_name = :table_name
                ORDER BY ordinal_position
                """,
                {"table_name": selected_table},
            )

            index_table = read_from_database(
                """
                SELECT
                    index_name,
                    GROUP_CONCAT(column_name ORDER BY seq_in_index) AS columns_used,
                    CASE WHEN non_unique = 0 THEN 'Yes' ELSE 'No' END AS unique_index
                FROM information_schema.statistics
                WHERE table_schema = DATABASE()
                  AND table_name = :table_name
                GROUP BY index_name, non_unique
                ORDER BY index_name
                """,
                {"table_name": selected_table},
            )

            columns_side, indexes_side = st.columns(2)
            columns_side.write("**Columns**")
            columns_side.dataframe(
                column_table,
                hide_index=True,
                use_container_width=True,
            )
            indexes_side.write("**Indexes**")
            indexes_side.dataframe(
                index_table,
                hide_index=True,
                use_container_width=True,
            )

    except Exception as error:
        st.error("The app could not read the MySQL database.")
        st.code(str(error))
        st.write("Check that MySQL is running and that `config.py` has the correct login.")


# =========================================================
# PAGE 2: QUERY WORKLOAD
# =========================================================

elif page == "Query workload":
    st.header("Query workload")
    st.write(
        "Choose an application question, change its filters, and run it against MySQL."
    )

    query_labels = {
        f"{query['id']} — {query['title']}": query["id"]
        for query in WORKLOAD
    }

    selected_label = st.selectbox("Question", list(query_labels.keys()))
    selected_query_id = query_labels[selected_label]
    selected_query = BY_ID[selected_query_id]

    st.info(selected_query["question"])
    st.caption("Database operations: " + selected_query["operations"])

    query_parameters = dict(selected_query["params"])

    with st.form("query_form"):
        if "state" in query_parameters:
            states = state_list()
            state_names = states["state_name"].tolist()

            default_state_index = 0
            matching_default = states.index[
                states["state_code"] == query_parameters["state"]
            ].tolist()
            if matching_default:
                default_state_index = matching_default[0]

            chosen_state_name = st.selectbox(
                "State",
                state_names,
                index=default_state_index,
            )
            chosen_state_row = states[
                states["state_name"] == chosen_state_name
            ].iloc[0]
            query_parameters["state"] = int(chosen_state_row["state_code"])

        if "year_from" in query_parameters:
            summary = database_summary().iloc[0]
            minimum_year = int(summary["first_year"])
            maximum_year = int(summary["last_year"])

            default_start = max(minimum_year, int(query_parameters["year_from"]))
            default_end = min(maximum_year, int(query_parameters["year_to"]))

            selected_years = st.slider(
                "Years",
                minimum_year,
                maximum_year,
                (default_start, default_end),
            )
            query_parameters["year_from"] = selected_years[0]
            query_parameters["year_to"] = selected_years[1]

        if "top_n" in query_parameters:
            query_parameters["top_n"] = int(
                st.number_input(
                    "Rows to return",
                    min_value=1,
                    max_value=1000,
                    value=int(query_parameters["top_n"]),
                )
            )

        show_query_plan = st.checkbox("Also show EXPLAIN and EXPLAIN ANALYZE")
        run_selected_query = st.form_submit_button(
            "Run query",
            type="primary",
        )

    with st.expander("SQL used for this question"):
        st.code(selected_query["sql"].strip(), language="sql")

    if run_selected_query:
        try:
            start_time = time.perf_counter()
            query_answer = read_from_database(
                selected_query["sql"],
                query_parameters,
            )
            query_time_ms = (time.perf_counter() - start_time) * 1000

            st.session_state["workload_answer"] = {
                "query_id": selected_query_id,
                "parameters": query_parameters,
                "answer": query_answer,
                "time_ms": query_time_ms,
                "show_plan": show_query_plan,
            }
        except Exception as error:
            st.error("The query could not be completed.")
            st.code(str(error))

    saved_answer = st.session_state.get("workload_answer")

    if saved_answer and saved_answer["query_id"] == selected_query_id:
        answer = saved_answer["answer"]

        result_1, result_2 = st.columns(2)
        result_1.metric("Rows returned", f"{len(answer):,}")
        result_2.metric("Application time", f"{saved_answer['time_ms']:.1f} ms")
        st.caption(
            "Application time includes MySQL execution, data transfer, and pandas conversion."
        )

        chart_columns = selected_query.get("chart")
        if chart_columns and not answer.empty:
            x_column, y_column = chart_columns
            if x_column in answer.columns and y_column in answer.columns:
                st.subheader("Summary chart")
                st.bar_chart(answer.set_index(x_column)[[y_column]])

        st.subheader("Query result")
        st.dataframe(answer, hide_index=True, use_container_width=True)

        if saved_answer["show_plan"]:
            try:
                st.subheader("MySQL execution plan")
                regular_plan = get_regular_explain(
                    selected_query["sql"],
                    saved_answer["parameters"],
                )
                actual_plan = get_explain_analyze(
                    selected_query["sql"],
                    saved_answer["parameters"],
                )
                st.write(
                    "`EXPLAIN` shows the optimizer's estimates. "
                    "`EXPLAIN ANALYZE` runs the query and reports actual rows, loops, and timing."
                )
                st.dataframe(regular_plan, hide_index=True, use_container_width=True)
                st.code(actual_plan, language="text")
            except Exception as error:
                st.warning("The result worked, but the plan could not be displayed.")
                st.code(str(error))


# =========================================================
# PAGE 3: LIVE INDEX COMPARISON
# =========================================================

elif page == "Live index comparison":
    st.header("Live physical-design experiment")
    st.write(
        "This test runs the same query under two physical designs: the normal "
        "database design and the normal design plus one temporary composite index."
    )

    st.info(
        "Application question: What are the most recent fatal crashes in a selected state?"
    )

    states = state_list()
    state_names = states["state_name"].tolist()
    california_rows = states.index[states["state_code"] == 6].tolist()
    default_state_index = california_rows[0] if california_rows else 0

    experiment_state_name = st.selectbox(
        "State used in the experiment",
        state_names,
        index=default_state_index,
    )
    experiment_state_code = int(
        states[states["state_name"] == experiment_state_name]
        .iloc[0]["state_code"]
    )
    experiment_limit = int(
        st.selectbox("Number of rows returned", [20, 200, 2000], index=0)
    )

    experiment_sql = """
        SELECT
            c.crash_id,
            c.crash_date,
            c.crash_hour,
            co.county_name,
            c.fatality_count
        FROM crash c
        JOIN county co
          ON co.state_code = c.state_code
         AND co.county_code = c.county_code
        WHERE c.state_code = :state
        ORDER BY c.crash_date DESC, c.crash_id DESC
        LIMIT :top_n
    """
    experiment_parameters = {
        "state": experiment_state_code,
        "top_n": experiment_limit,
    }

    index_command = """
        CREATE INDEX demo_crash_state_date_id
        ON crash(state_code, crash_date, crash_id)
    """

    with st.expander("SQL and physical design being tested"):
        st.write("**Query**")
        st.code(experiment_sql.strip(), language="sql")
        st.write("**Temporary index**")
        st.code(index_command.strip(), language="sql")
        st.write(
            "The first index column supports the state filter. The next two "
            "columns match the requested ordering. MySQL can scan the B+ tree backward "
            "for descending output."
        )

    if st.button("Run comparison", type="primary"):
        baseline_answer = None
        indexed_answer = None
        baseline_explain = None
        indexed_explain = None
        baseline_analyze = None
        indexed_analyze = None

        try:
            with st.spinner("Running the baseline and indexed conditions..."):
                # Make sure an old demo run cannot affect the baseline condition.
                remove_demo_index()
                run_database_command("ANALYZE TABLE crash")

                baseline_explain = get_regular_explain(
                    experiment_sql,
                    experiment_parameters,
                )
                baseline_analyze = get_explain_analyze(
                    experiment_sql,
                    experiment_parameters,
                )
                baseline_answer, baseline_median, baseline_runs = run_query_three_times(
                    experiment_sql,
                    experiment_parameters,
                )

                # Add one alternative physical design.
                run_database_command(index_command)
                run_database_command("ANALYZE TABLE crash")

                indexed_explain = get_regular_explain(
                    experiment_sql,
                    experiment_parameters,
                )
                indexed_analyze = get_explain_analyze(
                    experiment_sql,
                    experiment_parameters,
                )
                indexed_answer, indexed_median, indexed_runs = run_query_three_times(
                    experiment_sql,
                    experiment_parameters,
                )

            st.session_state["index_experiment"] = {
                "state_name": experiment_state_name,
                "limit": experiment_limit,
                "baseline_answer": baseline_answer,
                "indexed_answer": indexed_answer,
                "baseline_median": baseline_median,
                "indexed_median": indexed_median,
                "baseline_runs": baseline_runs,
                "indexed_runs": indexed_runs,
                "baseline_explain": baseline_explain,
                "indexed_explain": indexed_explain,
                "baseline_analyze": baseline_analyze,
                "indexed_analyze": indexed_analyze,
            }

        except Exception as error:
            st.error("The physical-design experiment could not be completed.")
            st.code(str(error))

        finally:
            # Always return the database to its original design.
            try:
                remove_demo_index()
                run_database_command("ANALYZE TABLE crash")
            except Exception as cleanup_error:
                st.error(
                    "The experiment ended, but the temporary index could not be removed."
                )
                st.code(str(cleanup_error))

    experiment = st.session_state.get("index_experiment")

    if experiment:
        st.success(
            "Comparison finished. The temporary index was removed and the database "
            "was returned to its baseline design."
        )

        baseline_summary = explain_summary(experiment["baseline_explain"])
        indexed_summary = explain_summary(experiment["indexed_explain"])

        comparison = pd.DataFrame(
            [
                {
                    "Measurement": "Access type",
                    "Baseline design": baseline_summary["Access type"],
                    "With composite index": indexed_summary["Access type"],
                },
                {
                    "Measurement": "Selected index",
                    "Baseline design": baseline_summary["Selected index"],
                    "With composite index": indexed_summary["Selected index"],
                },
                {
                    "Measurement": "Estimated rows across plan steps",
                    "Baseline design": baseline_summary["Estimated rows"],
                    "With composite index": indexed_summary["Estimated rows"],
                },
                {
                    "Measurement": "Plan notes",
                    "Baseline design": baseline_summary["Plan notes"],
                    "With composite index": indexed_summary["Plan notes"],
                },
                {
                    "Measurement": "Median application time (3 runs)",
                    "Baseline design": f"{experiment['baseline_median']:.2f} ms",
                    "With composite index": f"{experiment['indexed_median']:.2f} ms",
                },
            ]
        )

        st.subheader("Comparison")
        st.dataframe(comparison, hide_index=True, use_container_width=True)
        st.caption(
            "The estimated-row value is the sum of the estimates shown across plan steps, "
            "not an exact count of physical reads. Use EXPLAIN ANALYZE for actual behavior."
        )

        timing_table = pd.DataFrame(
            {
                "Run": [1, 2, 3],
                "Baseline design": experiment["baseline_runs"],
                "With composite index": experiment["indexed_runs"],
            }
        ).set_index("Run")
        st.write("**Application time for each run, in milliseconds**")
        st.line_chart(timing_table)
        st.caption(
            "These times include MySQL execution, result transfer, and pandas conversion. "
            "Small differences may be caused by caching and normal timing noise."
        )

        baseline_side, indexed_side = st.columns(2)
        with baseline_side:
            st.subheader("Baseline design")
            st.dataframe(
                experiment["baseline_explain"],
                hide_index=True,
                use_container_width=True,
            )
            with st.expander("Baseline EXPLAIN ANALYZE"):
                st.code(experiment["baseline_analyze"], language="text")

        with indexed_side:
            st.subheader("With composite index")
            st.dataframe(
                experiment["indexed_explain"],
                hide_index=True,
                use_container_width=True,
            )
            with st.expander("Indexed EXPLAIN ANALYZE"):
                st.code(experiment["indexed_analyze"], language="text")

        st.subheader("How to interpret the result")
        st.write(
            "Check whether MySQL selected `demo_crash_state_date_id`, whether the access "
            "type changed, whether `Using filesort` disappeared, and how the actual rows "
            "and timing changed. An available index is not automatically faster: the "
            "optimizer can reject it when the filter is not selective enough or when "
            "retrieving many rows through the index would cost more than another plan."
        )

        with st.expander("Rows returned by the test query"):
            st.dataframe(
                experiment["indexed_answer"],
                hide_index=True,
                use_container_width=True,
            )


# =========================================================
# PAGE 4: SAVED EXPERIMENT RESULTS
# =========================================================

elif page == "Experiment results":
    st.header("Saved experiment results")
    st.write(
        "This page reads measurements created by `05_experiments.py`. "
        "It does not invent or hard-code benchmark results."
    )

    experiment_folder = Path(RESULTS_DIR) / "experiments"
    preferred_file = experiment_folder / "experiment_results.csv"

    if preferred_file.exists():
        available_files = [preferred_file]
    elif experiment_folder.exists():
        available_files = sorted(experiment_folder.glob("*.csv"))
    else:
        available_files = []

    if not available_files:
        st.info(
            "No saved experiment CSV was found. Run `python3 05_experiments.py` first."
        )
    else:
        selected_file = st.selectbox(
            "Result file",
            available_files,
            format_func=lambda path: path.name,
        )
        experiment_table = pd.read_csv(selected_file)

        filtered_table = experiment_table.copy()

        if "experiment" in filtered_table.columns:
            experiment_choices = ["All"] + sorted(
                filtered_table["experiment"].dropna().astype(str).unique().tolist()
            )
            selected_experiment = st.selectbox(
                "Experiment",
                experiment_choices,
            )
            if selected_experiment != "All":
                filtered_table = filtered_table[
                    filtered_table["experiment"].astype(str) == selected_experiment
                ]

        st.write(f"**Rows shown: {len(filtered_table):,}**")
        st.dataframe(filtered_table, hide_index=True, use_container_width=True)

        numeric_columns = filtered_table.select_dtypes(include="number").columns.tolist()
        text_columns = filtered_table.select_dtypes(exclude="number").columns.tolist()

        if numeric_columns and text_columns and not filtered_table.empty:
            st.subheader("Quick comparison chart")
            chart_left, chart_right = st.columns(2)
            chart_label = chart_left.selectbox("Labels", text_columns)
            chart_value = chart_right.selectbox("Measurement", numeric_columns)

            chart_data = filtered_table[[chart_label, chart_value]].dropna()
            if not chart_data.empty:
                st.bar_chart(chart_data.set_index(chart_label))

        report_file = experiment_folder / "report.md"
        if report_file.exists():
            with st.expander("Full experiment report"):
                st.markdown(report_file.read_text())


# =========================================================
# PAGE 5: DEMO REFERENCE
# =========================================================

elif page == "Demo reference":
    st.header("Demo reference")
    st.write(
        "Short answers to the design and implementation questions that are most "
        "important for this project."
    )

    reference_rows = [
        (
            "Why use both API and CSV data?",
            "The Crash API was used where it worked consistently. Official NHTSA "
            "annual FARS CSV files were used for unsupported or failed years. Both "
            "sources were standardized into the same three core tables before loading.",
        ),
        (
            "Why use MySQL?",
            "The data has clear crash, vehicle, and person relationships. MySQL supports "
            "primary keys, foreign keys, joins, aggregation, indexes, and execution-plan analysis.",
        ),
        (
            "Why is person.vehicle_id nullable?",
            "Drivers and passengers belong to vehicles, but pedestrians and other "
            "non-occupants belong to a crash without belonging to a vehicle.",
        ),
        (
            "Why is there no CRUD page?",
            "FARS is an official historical government dataset. The intended operation "
            "is analysis, not editing official crash records, so inserts and updates are not meaningful.",
        ),
        (
            "Why is there no NoSQL component?",
            "For a two-person team, the guidelines allow either NoSQL or deeper MySQL "
            "analysis. This project compares multiple index designs, plans, and workload conditions.",
        ),
        (
            "What is the difference between EXPLAIN and EXPLAIN ANALYZE?",
            "EXPLAIN shows the optimizer's estimated plan. EXPLAIN ANALYZE runs the "
            "query and reports actual timing, rows, and loops.",
        ),
        (
            "Why might MySQL ignore an index?",
            "If a condition returns a large share of a table, scanning may cost less "
            "than using an index and repeatedly fetching rows from the table.",
        ),
        (
            "Why does composite-index order matter?",
            "A B+ tree is ordered from its first column onward. An index usually helps "
            "most when its leading columns match the query's filters and ordering.",
        ),
    ]

    for question, answer in reference_rows:
        with st.expander(question):
            st.write(answer)

    st.subheader("Reproduce the project")
    st.code(
        """python3 01_acquire.py --pilot
python3 01_acquire.py
python3 02_transform.py
python3 03_load.py
python3 04_run_workload.py
python3 05_experiments.py
python3 -m streamlit run app.py""",
        language="bash",
    )

    st.subheader("Suggested live demo order")
    st.write(
        "1. Show the data pipeline, live counts, relationships, and one example crash."
    )
    st.write("2. Run two or three representative workload queries with different filters.")
    st.write("3. Run the live baseline-versus-index comparison and inspect both plans.")
    st.write("4. Open the saved results to show the broader set of physical-design tests.")
    st.write("5. Explain one unexpected or especially important optimizer decision.")

