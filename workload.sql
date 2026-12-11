-- dsci 551 fars project query workload
-- this file was created by 04_run_workload.py

USE fars;

-- Q1: Which counties in a selected state had the most fatal crashes during a selected period?
-- operations: filtering, crash-county join, GROUP BY, ORDER BY, LIMIT
SELECT
                co.county_name,
                COUNT(*) AS crashes,
                CAST(SUM(c.fatality_count) AS UNSIGNED) AS deaths
            FROM crash c
            JOIN county co
              ON co.state_code = c.state_code
             AND co.county_code = c.county_code
            WHERE c.state_code = 6
              AND c.crash_year BETWEEN 2020 AND 2024
            GROUP BY co.county_name
            ORDER BY crashes DESC
            LIMIT 10;

-- Q2: How have fatal crashes and deaths changed over time in a selected state?
-- operations: filtering, GROUP BY year, ORDER BY year
SELECT
                c.crash_year,
                COUNT(*) AS crashes,
                CAST(SUM(c.fatality_count) AS UNSIGNED) AS deaths
            FROM crash c
            WHERE c.state_code = 6
            GROUP BY c.crash_year
            ORDER BY c.crash_year;

-- Q3: On which days of the week and at which hours do fatal crashes happen most often?
-- operations: filtering, GROUP BY day and hour, ORDER BY, LIMIT
SELECT
                ELT(
                    c.day_of_week,
                    'Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'
                ) AS day_name,
                c.crash_hour,
                COUNT(*) AS crashes
            FROM crash c
            WHERE c.crash_year BETWEEN 2020 AND 2024
              AND c.crash_hour IS NOT NULL
              AND c.day_of_week IS NOT NULL
            GROUP BY c.day_of_week, c.crash_hour
            ORDER BY crashes DESC
            LIMIT 15;

-- Q4: Which weather and lighting combinations are most common in fatal crashes?
-- operations: three-table join, filtering, GROUP BY, window total, ORDER BY
SELECT
                w.weather_name,
                l.light_name,
                COUNT(*) AS crashes,
                ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_crashes
            FROM crash c
            JOIN weather w ON w.weather_code = c.weather_code
            JOIN light_condition l ON l.light_code = c.light_code
            WHERE c.crash_year BETWEEN 2020 AND 2024
            GROUP BY w.weather_name, l.light_name
            ORDER BY crashes DESC
            LIMIT 15;

-- Q5: Which vehicle makes and models appear most often in fatal-crash records?
-- operations: four-table join, filtering, GROUP BY, ORDER BY, LIMIT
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
            WHERE c.crash_year BETWEEN 2020 AND 2024
            GROUP BY m.make_name, mm.model_name
            ORDER BY vehicles DESC
            LIMIT 15;

-- Q5b: Which vehicle body types appear most often, and how often is speeding involved for each?
-- operations: vehicle-body type join, GROUP BY, conditional aggregation
SELECT
                b.body_type_name,
                COUNT(*) AS vehicles,
                ROUND(100 * AVG(v.is_speeding), 1) AS pct_speeding
            FROM vehicle v
            JOIN body_type b
              ON b.body_type_code = v.body_type_code
            GROUP BY b.body_type_name
            ORDER BY vehicles DESC
            LIMIT 15;

-- Q6: Among vehicle occupants who were killed, how does restraint use vary by age group?
-- operations: three-table join, filtering, CASE age groups, GROUP BY, ORDER BY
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
              AND c.crash_year BETWEEN 2020 AND 2024
            GROUP BY age_group, r.restraint_use_name
            ORDER BY age_group, people_killed DESC;

-- Q7: What are the most recent fatal crashes in a selected state, including their location and death toll?
-- operations: filtering, crash-county join, ORDER BY date, LIMIT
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
            WHERE c.state_code = 6
            ORDER BY c.crash_date DESC, c.crash_id DESC
            LIMIT 20;

-- Q8: In which states is speeding involved in the largest share of vehicles in fatal crashes?
-- operations: three-table join, filtering, GROUP BY, HAVING, ORDER BY
SELECT
                s.state_name,
                COUNT(*) AS vehicles,
                CAST(SUM(v.is_speeding) AS UNSIGNED) AS speeding_vehicles,
                ROUND(100 * AVG(v.is_speeding), 1) AS pct_speeding
            FROM vehicle v
            JOIN crash c ON c.crash_id = v.crash_id
            JOIN state s ON s.state_code = c.state_code
            WHERE c.crash_year BETWEEN 2020 AND 2024
            GROUP BY s.state_name
            HAVING COUNT(*) >= 500
            ORDER BY pct_speeding DESC
            LIMIT 15;

-- Q9: How many pedestrians were killed in each lighting condition, and how did that change over time?
-- operations: three-table join, filtering, GROUP BY year and lighting, ORDER BY
SELECT
                c.crash_year,
                l.light_name,
                COUNT(*) AS pedestrians_killed
            FROM person p
            JOIN crash c ON c.crash_id = p.crash_id
            JOIN light_condition l ON l.light_code = c.light_code
            WHERE p.person_type_code = 5
              AND p.injury_severity_code = 4
              AND c.crash_year BETWEEN 2015 AND 2024
            GROUP BY c.crash_year, l.light_name
            ORDER BY c.crash_year, pedestrians_killed DESC;

