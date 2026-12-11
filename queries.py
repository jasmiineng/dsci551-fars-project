"""Application questions and SQL used by the FARS project.

Both app.py and 04_run_workload.py import this file. Keeping the queries in
one place prevents the demo app and saved workload from using different SQL.

The :names inside the SQL are parameters. The app supplies their values safely
instead of building SQL by joining user-entered text.
"""


WORKLOAD = [
    {
        "id": "Q1",
        "title": "Counties with the most fatal crashes",
        "question": (
            "Which counties in a selected state had the most fatal crashes "
            "during a selected period?"
        ),
        "operations": "filtering, crash-county join, GROUP BY, ORDER BY, LIMIT",
        "params": {
            "state": 6,
            "year_from": 2020,
            "year_to": 2024,
            "top_n": 10,
        },
        "sql": """
            SELECT
                co.county_name,
                COUNT(*) AS crashes,
                CAST(SUM(c.fatality_count) AS UNSIGNED) AS deaths
            FROM crash c
            JOIN county co
              ON co.state_code = c.state_code
             AND co.county_code = c.county_code
            WHERE c.state_code = :state
              AND c.crash_year BETWEEN :year_from AND :year_to
            GROUP BY co.county_name
            ORDER BY crashes DESC
            LIMIT :top_n
        """,
        "chart": ("county_name", "crashes"),
    },
    {
        "id": "Q2",
        "title": "Fatal crash trend over time",
        "question": (
            "How have fatal crashes and deaths changed over time in a selected state?"
        ),
        "operations": "filtering, GROUP BY year, ORDER BY year",
        "params": {"state": 6},
        "sql": """
            SELECT
                c.crash_year,
                COUNT(*) AS crashes,
                CAST(SUM(c.fatality_count) AS UNSIGNED) AS deaths
            FROM crash c
            WHERE c.state_code = :state
            GROUP BY c.crash_year
            ORDER BY c.crash_year
        """,
        "chart": ("crash_year", "deaths"),
    },
    {
        "id": "Q3",
        "title": "Days and hours with the most crashes",
        "question": (
            "On which days of the week and at which hours do fatal crashes "
            "happen most often?"
        ),
        "operations": "filtering, GROUP BY day and hour, ORDER BY, LIMIT",
        "params": {"year_from": 2020, "year_to": 2024},
        "sql": """
            SELECT
                ELT(
                    c.day_of_week,
                    'Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'
                ) AS day_name,
                c.crash_hour,
                COUNT(*) AS crashes
            FROM crash c
            WHERE c.crash_year BETWEEN :year_from AND :year_to
              AND c.crash_hour IS NOT NULL
              AND c.day_of_week IS NOT NULL
            GROUP BY c.day_of_week, c.crash_hour
            ORDER BY crashes DESC
            LIMIT 15
        """,
        "chart": None,
    },
    {
        "id": "Q4",
        "title": "Weather and lighting conditions",
        "question": (
            "Which weather and lighting combinations are most common in fatal crashes?"
        ),
        "operations": "three-table join, filtering, GROUP BY, window total, ORDER BY",
        "params": {"year_from": 2020, "year_to": 2024},
        "sql": """
            SELECT
                w.weather_name,
                l.light_name,
                COUNT(*) AS crashes,
                ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_crashes
            FROM crash c
            JOIN weather w ON w.weather_code = c.weather_code
            JOIN light_condition l ON l.light_code = c.light_code
            WHERE c.crash_year BETWEEN :year_from AND :year_to
            GROUP BY w.weather_name, l.light_name
            ORDER BY crashes DESC
            LIMIT 15
        """,
        "chart": None,
    },
    {
        "id": "Q5",
        "title": "Vehicle makes and models",
        "question": (
            "Which vehicle makes and models appear most often in fatal-crash records?"
        ),
        "operations": "four-table join, filtering, GROUP BY, ORDER BY, LIMIT",
        "params": {
            "year_from": 2020,
            "year_to": 2024,
            "top_n": 15,
        },
        "sql": """
            SELECT
                m.make_name,
                mm.model_name,
                COUNT(*) AS vehicles
            FROM vehicle v
            JOIN crash c ON c.crash_id = v.crash_id
            JOIN make m ON m.make_code = v.make_code
            JOIN make_model mm
              ON mm.make_code = v.make_code
             AND mm.model_code = v.model_code
            WHERE c.crash_year BETWEEN :year_from AND :year_to
            GROUP BY m.make_name, mm.model_name
            ORDER BY vehicles DESC
            LIMIT :top_n
        """,
        "chart": ("model_name", "vehicles"),
    },
    {
        "id": "Q5b",
        "title": "Vehicle body types and speeding",
        "question": (
            "Which vehicle body types appear most often, and how often is "
            "speeding involved for each?"
        ),
        "operations": "vehicle-body type join, GROUP BY, conditional aggregation",
        "params": {"top_n": 15},
        "sql": """
            SELECT
                b.body_type_name,
                COUNT(*) AS vehicles,
                ROUND(100 * AVG(v.is_speeding), 1) AS pct_speeding
            FROM vehicle v
            JOIN body_type b
              ON b.body_type_code = v.body_type_code
            GROUP BY b.body_type_name
            ORDER BY vehicles DESC
            LIMIT :top_n
        """,
        "chart": ("body_type_name", "vehicles"),
    },
    {
        "id": "Q6",
        "title": "Restraint use among people killed",
        "question": (
            "Among vehicle occupants who were killed, how does restraint use "
            "vary by age group?"
        ),
        "operations": "three-table join, filtering, CASE age groups, GROUP BY, ORDER BY",
        "params": {"year_from": 2020, "year_to": 2024},
        "sql": """
            SELECT
                CASE
                    WHEN p.age < 16 THEN '0-15'
                    WHEN p.age < 25 THEN '16-24'
                    WHEN p.age < 45 THEN '25-44'
                    WHEN p.age < 65 THEN '45-64'
                    ELSE '65+'
                END AS age_group,
                r.restraint_use_name,
                COUNT(*) AS people_killed
            FROM person p
            JOIN crash c ON c.crash_id = p.crash_id
            JOIN restraint_use r
              ON r.restraint_use_code = p.restraint_use_code
            WHERE p.injury_severity_code = 4
              AND p.person_type_code IN (1, 2)
              AND p.age IS NOT NULL
              AND c.crash_year BETWEEN :year_from AND :year_to
            GROUP BY age_group, r.restraint_use_name
            ORDER BY age_group, people_killed DESC
        """,
        "chart": None,
    },
    {
        "id": "Q7",
        "title": "Most recent crashes in a state",
        "question": (
            "What are the most recent fatal crashes in a selected state, "
            "including their location and death toll?"
        ),
        "operations": "filtering, crash-county join, ORDER BY date, LIMIT",
        "params": {"state": 6, "top_n": 20},
        "sql": """
            SELECT
                c.crash_date,
                c.crash_hour,
                co.county_name,
                c.fatality_count,
                c.num_vehicles,
                c.latitude,
                c.longitude
            FROM crash c
            JOIN county co
              ON co.state_code = c.state_code
             AND co.county_code = c.county_code
            WHERE c.state_code = :state
            ORDER BY c.crash_date DESC, c.crash_id DESC
            LIMIT :top_n
        """,
        "chart": None,
    },
    {
        "id": "Q8",
        "title": "Speeding involvement by state",
        "question": (
            "In which states is speeding involved in the largest share of "
            "vehicles in fatal crashes?"
        ),
        "operations": "three-table join, filtering, GROUP BY, HAVING, ORDER BY",
        "params": {"year_from": 2020, "year_to": 2024},
        "sql": """
            SELECT
                s.state_name,
                COUNT(*) AS vehicles,
                CAST(SUM(v.is_speeding) AS UNSIGNED) AS speeding_vehicles,
                ROUND(100 * AVG(v.is_speeding), 1) AS pct_speeding
            FROM vehicle v
            JOIN crash c ON c.crash_id = v.crash_id
            JOIN state s ON s.state_code = c.state_code
            WHERE c.crash_year BETWEEN :year_from AND :year_to
            GROUP BY s.state_name
            HAVING COUNT(*) >= 500
            ORDER BY pct_speeding DESC
            LIMIT 15
        """,
        "chart": ("state_name", "pct_speeding"),
    },
    {
        "id": "Q9",
        "title": "Pedestrian deaths by lighting",
        "question": (
            "How many pedestrians were killed in each lighting condition, "
            "and how did that change over time?"
        ),
        "operations": "three-table join, filtering, GROUP BY year and lighting, ORDER BY",
        "params": {"year_from": 2015, "year_to": 2024},
        "sql": """
            SELECT
                c.crash_year,
                l.light_name,
                COUNT(*) AS pedestrians_killed
            FROM person p
            JOIN crash c ON c.crash_id = p.crash_id
            JOIN light_condition l ON l.light_code = c.light_code
            WHERE p.person_type_code = 5
              AND p.injury_severity_code = 4
              AND c.crash_year BETWEEN :year_from AND :year_to
            GROUP BY c.crash_year, l.light_name
            ORDER BY c.crash_year, pedestrians_killed DESC
        """,
        "chart": None,
    },
]


# This dictionary makes it easy to look up one query using "Q1", "Q2", etc.
BY_ID = {query["id"]: query for query in WORKLOAD}


def as_literal_sql(query):
    """Fill in default parameter values for the generated Workbench SQL file."""
    finished_sql = query["sql"]

    # Replace longer parameter names first so one name cannot partly replace another.
    parameters_longest_first = sorted(
        query["params"].items(),
        key=lambda item: -len(item[0]),
    )

    for parameter_name, parameter_value in parameters_longest_first:
        finished_sql = finished_sql.replace(
            ":" + parameter_name,
            str(parameter_value),
        )

    return finished_sql.strip()

