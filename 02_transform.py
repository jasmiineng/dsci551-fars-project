"""
step 2: clean and transform the fars data

this script reads the raw files created by 01_acquire.py.

it does the following:

1. combines every year from 2010 through 2024
2. keeps only the columns needed for the project
3. converts number columns into numbers
4. removes duplicate records
5. replaces fake unknown numbers with missing values
6. creates crash_id, vehicle_id, and person_id
7. connects vehicles and people to their crashes
8. creates lookup tables that translate codes into names
9. saves clean csv files for 03_load.py

run with:

python3 02_transform.py
"""

import numpy as np
import pandas as pd

from config import CLEAN_DIR, ROOT, STATE_CODES


# this folder contains the files created by 01_acquire.py
raw_csv_folder = ROOT / "data" / "raw_csv"


# these are the raw columns we want to keep
#
# left side = original fars column
# right side = simpler name used by our database
columns_needed = {
    "accident": {
        "STATE": "state_code",
        "ST_CASE": "st_case",
        "COUNTY": "county_code",
        "MONTH": "month",
        "DAY": "day",
        "DAY_WEEK": "day_of_week",
        "HOUR": "crash_hour",
        "MINUTE": "crash_minute",
        "LATITUDE": "latitude",
        "LONGITUD": "longitude",
        "WEATHER": "weather_code",
        "LGT_COND": "light_code",
        "VE_TOTAL": "num_vehicles",
        "PERSONS": "num_persons",
        "FATALS": "fatality_count"
    },

    "vehicle": {
        "ST_CASE": "st_case",
        "VEH_NO": "vehicle_no",
        "MAKE": "make_code",
        "MODEL": "model_code",
        "MOD_YEAR": "model_year",
        "BODY_TYP": "body_type_code",
        "SPEEDREL": "speed_related_code",
        "HIT_RUN": "hit_and_run_code",
        "NUMOCCS": "num_occupants",
        "DEATHS": "deaths"
    },

    "person": {
        "ST_CASE": "st_case",
        "VEH_NO": "vehicle_no",
        "PER_NO": "person_no",
        "PER_TYP": "person_type_code",
        "AGE": "age",
        "SEX": "sex_code",
        "INJ_SEV": "injury_severity_code",
        "REST_USE": "restraint_use_code",
        "SEAT_POS": "seating_position"
    }
}


# these columns translate number codes into readable names
name_columns = {
    "accident": {
        "STATENAME": "state_name",
        "COUNTYNAME": "county_name",
        "WEATHERNAME": "weather_name",
        "LGT_CONDNAME": "light_name"
    },

    "vehicle": {
        "MAKENAME": "make_name",
        "MAK_MODNAME": "model_name",
        "BODY_TYPNAME": "body_type_name"
    },

    "person": {
        "PER_TYPNAME": "person_type_name",
        "INJ_SEVNAME": "injury_severity_name",
        "REST_USENAME": "restraint_use_name"
    }
}


def read_one_csv(csv_path):
    """read one csv file and handle older text encoding."""

    try:
        table = pd.read_csv(
            csv_path,
            encoding="utf-8-sig",
            low_memory=False
        )

    except UnicodeDecodeError:
        table = pd.read_csv(
            csv_path,
            encoding="latin-1",
            low_memory=False
        )

    return table


def clean_column_names(table):
    """make all raw column names consistent."""

    cleaned_names = []

    for column_name in table.columns:

        cleaned_name = str(column_name)

        # remove hidden characters that sometimes appear
        cleaned_name = cleaned_name.replace("\ufeff", "")
        cleaned_name = cleaned_name.replace("ï»¿", "")

        # remove extra spaces and use uppercase
        cleaned_name = cleaned_name.strip().upper()

        cleaned_names.append(cleaned_name)

    table.columns = cleaned_names

    return table


def prepare_one_year(table, dataset_name, year):
    """keep and rename the columns needed for one year."""

    table = clean_column_names(table)

    # add any missing required columns
    #
    # some fars columns did not exist in every year
    for raw_column_name in columns_needed[dataset_name]:

        if raw_column_name not in table.columns:
            table[raw_column_name] = np.nan

    # combine the regular columns and name columns
    all_possible_columns = {}

    all_possible_columns.update(
        columns_needed[dataset_name]
    )

    all_possible_columns.update(
        name_columns[dataset_name]
    )

    # only keep columns that actually exist
    columns_that_exist = []

    for raw_column_name in all_possible_columns:

        if raw_column_name in table.columns:
            columns_that_exist.append(raw_column_name)

    table = table[columns_that_exist]

    # replace raw names with simpler database names
    table = table.rename(
        columns=all_possible_columns
    )

    # the folder name tells us the year
    table["crash_year"] = year

    return table


def read_all_years(dataset_name):
    """read and combine one dataset for every available year."""

    all_year_tables = []
    number_of_files = 0

    # example pattern: data/raw_csv/2020/accident.csv
    csv_paths = sorted(
        raw_csv_folder.glob(
            f"*/{dataset_name}.csv"
        )
    )

    if len(csv_paths) == 0:
        raise SystemExit(
            "no raw csv files were found. "
            "run 01_acquire.py first"
        )

    for csv_path in csv_paths:

        # the parent folder is the year
        year = int(csv_path.parent.name)

        print(f"  reading {dataset_name} {year}")

        year_table = read_one_csv(csv_path)

        year_table = prepare_one_year(
            year_table,
            dataset_name,
            year
        )

        # accident has a direct state column
        if dataset_name == "accident":

            state_numbers = pd.to_numeric(
                year_table["state_code"],
                errors="coerce"
            )

            year_table = year_table[
                state_numbers.isin(STATE_CODES)
            ]

        # vehicle and person use the state portion of st_case
        else:

            case_numbers = pd.to_numeric(
                year_table["st_case"],
                errors="coerce"
            )

            state_numbers = case_numbers // 10000

            year_table = year_table[
                state_numbers.isin(STATE_CODES)
            ]

        all_year_tables.append(year_table)
        number_of_files += 1

    combined_table = pd.concat(
        all_year_tables,
        ignore_index=True
    )

    print(
        f"  {dataset_name}: "
        f"{number_of_files} files, "
        f"{len(combined_table):,} raw rows"
    )

    return combined_table


def change_to_numbers(table, dataset_name):
    """convert every required value column into numbers."""

    renamed_columns = columns_needed[dataset_name].values()

    for column_name in renamed_columns:

        table[column_name] = pd.to_numeric(
            table[column_name],
            errors="coerce"
        )

    return table


def remove_fake_numbers(
    column,
    fake_numbers=None,
    smallest_allowed=None,
    largest_allowed=None
):
    """
    replace impossible or special unknown numbers with missing values.

    fars sometimes uses numbers such as 999 to mean unknown.
    those numbers should not be included in averages.
    """

    if fake_numbers is None:
        fake_numbers = []

    cleaned_column = pd.to_numeric(
        column,
        errors="coerce"
    )

    # replace listed fake numbers with missing values
    cleaned_column = cleaned_column.where(
        ~cleaned_column.isin(fake_numbers)
    )

    # remove numbers that are too small
    if smallest_allowed is not None:
        cleaned_column = cleaned_column.where(
            cleaned_column >= smallest_allowed
        )

    # remove numbers that are too large
    if largest_allowed is not None:
        cleaned_column = cleaned_column.where(
            cleaned_column <= largest_allowed
        )

    return cleaned_column


def make_lookup_table(
    source_table,
    code_columns,
    name_column,
    backup_name
):
    """
    create a table that translates codes into readable names.

    example:
    weather code 1 -> clear
    weather code 2 -> rain
    """

    columns_to_copy = list(code_columns)
    columns_to_copy.append("crash_year")

    if name_column in source_table.columns:
        columns_to_copy.append(name_column)

    lookup_table = source_table[columns_to_copy].copy()

    # remove rows without a code
    lookup_table = lookup_table.dropna(
        subset=list(code_columns)
    )

    # sort by year so we can keep the newest name
    lookup_table = lookup_table.sort_values(
        "crash_year"
    )

    # keep the most recent name for each code
    lookup_table = lookup_table.drop_duplicates(
        subset=list(code_columns),
        keep="last"
    )

    lookup_table = lookup_table.drop(
        columns="crash_year"
    )

    # create the name column if it did not exist
    if name_column not in lookup_table.columns:
        lookup_table[name_column] = np.nan

    # add a simple backup label when a name is missing
    last_code_column = code_columns[-1]

    missing_name_rows = lookup_table[
        name_column
    ].isna()

    lookup_table.loc[
        missing_name_rows,
        name_column
    ] = (
        backup_name
        + " "
        + lookup_table.loc[
            missing_name_rows,
            last_code_column
        ].astype("Int64").astype(str)
    )

    # clean the name text
    lookup_table[name_column] = (
        lookup_table[name_column]
        .astype(str)
        .str.strip()
        .str[:100]
    )

    lookup_table = lookup_table.sort_values(
        list(code_columns)
    )

    lookup_table = lookup_table.reset_index(
        drop=True
    )

    return lookup_table


def save_clean_csv(table, output_name):
    """save one cleaned table for the loading script."""

    table_to_save = table.copy()

    # change whole-number float columns into nullable integers
    for column_name in table_to_save.columns:

        column_type = table_to_save[column_name].dtype

        if (
            column_type.kind == "f"
            and column_name not in ["latitude", "longitude"]
        ):
            table_to_save[column_name] = (
                table_to_save[column_name]
                .astype("Int64")
            )

    output_path = CLEAN_DIR / f"{output_name}.csv"

    table_to_save.to_csv(
        output_path,
        index=False
    )

    print(
        f"  {output_name}: "
        f"{len(table_to_save):,} rows"
    )


def main():
    """run the complete cleaning process."""

    CLEAN_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # ---------------------------------------------------------
    # read accident, vehicle, and person data
    # ---------------------------------------------------------

    print("reading raw data")

    crash_table = read_all_years("accident")
    vehicle_table = read_all_years("vehicle")
    person_table = read_all_years("person")

    # ---------------------------------------------------------
    # convert required columns into numbers
    # ---------------------------------------------------------

    crash_table = change_to_numbers(
        crash_table,
        "accident"
    )

    vehicle_table = change_to_numbers(
        vehicle_table,
        "vehicle"
    )

    person_table = change_to_numbers(
        person_table,
        "person"
    )

    # ---------------------------------------------------------
    # remove duplicate records
    # ---------------------------------------------------------

    crashes_before = len(crash_table)
    vehicles_before = len(vehicle_table)
    people_before = len(person_table)

    crash_table = crash_table.drop_duplicates(
        subset=["crash_year", "st_case"]
    )

    vehicle_table = vehicle_table.drop_duplicates(
        subset=[
            "crash_year",
            "st_case",
            "vehicle_no"
        ]
    )

    person_table = person_table.drop_duplicates(
        subset=[
            "crash_year",
            "st_case",
            "vehicle_no",
            "person_no"
        ]
    )

    crash_duplicates_removed = (
        crashes_before - len(crash_table)
    )

    vehicle_duplicates_removed = (
        vehicles_before - len(vehicle_table)
    )

    person_duplicates_removed = (
        people_before - len(person_table)
    )

    print("\nduplicates removed")

    print(
        f"  crash: {crash_duplicates_removed:,}"
    )

    print(
        f"  vehicle: {vehicle_duplicates_removed:,}"
    )

    print(
        f"  person: {person_duplicates_removed:,}"
    )

    # ---------------------------------------------------------
    # create the code-to-name lookup tables
    # ---------------------------------------------------------

    print("\ncreating lookup tables")

    state_lookup = make_lookup_table(
        crash_table,
        ["state_code"],
        "state_name",
        "state"
    )

    county_lookup = make_lookup_table(
        crash_table,
        ["state_code", "county_code"],
        "county_name",
        "county"
    )

    weather_lookup = make_lookup_table(
        crash_table,
        ["weather_code"],
        "weather_name",
        "weather code"
    )

    light_lookup = make_lookup_table(
        crash_table,
        ["light_code"],
        "light_name",
        "light code"
    )

    make_lookup = make_lookup_table(
        vehicle_table,
        ["make_code"],
        "make_name",
        "make"
    )

    model_lookup = make_lookup_table(
        vehicle_table,
        ["make_code", "model_code"],
        "model_name",
        "model"
    )

    body_type_lookup = make_lookup_table(
        vehicle_table,
        ["body_type_code"],
        "body_type_name",
        "body type"
    )

    person_type_lookup = make_lookup_table(
        person_table,
        ["person_type_code"],
        "person_type_name",
        "person type"
    )

    injury_lookup = make_lookup_table(
        person_table,
        ["injury_severity_code"],
        "injury_severity_name",
        "injury code"
    )

    restraint_lookup = make_lookup_table(
        person_table,
        ["restraint_use_code"],
        "restraint_use_name",
        "restraint code"
    )

    # ---------------------------------------------------------
    # clean the crash table
    # ---------------------------------------------------------

    print("\ncleaning crash table")

    crash_table["crash_date"] = pd.to_datetime(
        {
            "year": crash_table["crash_year"],
            "month": crash_table["month"],
            "day": crash_table["day"]
        },
        errors="coerce"
    ).dt.date

    crash_table["crash_hour"] = remove_fake_numbers(
        crash_table["crash_hour"],
        smallest_allowed=0,
        largest_allowed=23
    )

    crash_table["crash_minute"] = remove_fake_numbers(
        crash_table["crash_minute"],
        smallest_allowed=0,
        largest_allowed=59
    )

    crash_table["day_of_week"] = remove_fake_numbers(
        crash_table["day_of_week"],
        smallest_allowed=1,
        largest_allowed=7
    )

    crash_table["latitude"] = remove_fake_numbers(
        crash_table["latitude"],
        fake_numbers=[
            77.7777,
            88.8888,
            99.9999
        ],
        smallest_allowed=-90,
        largest_allowed=90
    )

    crash_table["longitude"] = remove_fake_numbers(
        crash_table["longitude"],
        smallest_allowed=-180,
        largest_allowed=180
    )

    invalid_dates = (
        crash_table["crash_date"].isna().sum()
    )

    crash_table = crash_table.dropna(
        subset=["crash_date"]
    )

    print(
        f"  invalid dates removed: {invalid_dates:,}"
    )

    # sort crashes before assigning ids
    crash_table = crash_table.sort_values(
        ["crash_year", "st_case"]
    )

    crash_table = crash_table.reset_index(
        drop=True
    )

    # assign one unique id to each crash
    crash_table["crash_id"] = np.arange(
        1,
        len(crash_table) + 1
    )

    # ---------------------------------------------------------
    # clean the vehicle table
    # ---------------------------------------------------------

    print("\ncleaning vehicle table")

    # connect each vehicle to its crash
    vehicle_table = vehicle_table.merge(
        crash_table[
            ["crash_year", "st_case", "crash_id"]
        ],
        on=["crash_year", "st_case"],
        how="left"
    )

    vehicles_without_crash = (
        vehicle_table["crash_id"].isna().sum()
    )

    vehicle_table = vehicle_table.dropna(
        subset=["crash_id"]
    )

    vehicle_table["model_year"] = remove_fake_numbers(
        vehicle_table["model_year"],
        fake_numbers=[9998, 9999],
        smallest_allowed=1900,
        largest_allowed=2026
    )

    # speed code 0 means no
    # speed codes 1 through 5 mean yes
    # all other values become missing
    vehicle_table["is_speeding"] = np.select(
        [
            vehicle_table["speed_related_code"] == 0,
            vehicle_table[
                "speed_related_code"
            ].between(1, 5)
        ],
        [0, 1],
        default=np.nan
    )

    # hit-and-run code 0 means no
    # hit-and-run code 1 means yes
    # all other values become missing
    vehicle_table["is_hit_and_run"] = np.select(
        [
            vehicle_table["hit_and_run_code"] == 0,
            vehicle_table["hit_and_run_code"] == 1
        ],
        [0, 1],
        default=np.nan
    )

    vehicle_table = vehicle_table.sort_values(
        ["crash_id", "vehicle_no"]
    )

    vehicle_table = vehicle_table.reset_index(
        drop=True
    )

    # assign one unique id to each vehicle
    vehicle_table["vehicle_id"] = np.arange(
        1,
        len(vehicle_table) + 1
    )

    # ---------------------------------------------------------
    # clean the person table
    # ---------------------------------------------------------

    print("\ncleaning person table")

    # connect each person to their crash
    person_table = person_table.merge(
        crash_table[
            ["crash_year", "st_case", "crash_id"]
        ],
        on=["crash_year", "st_case"],
        how="left"
    )

    people_without_crash = (
        person_table["crash_id"].isna().sum()
    )

    person_table = person_table.dropna(
        subset=["crash_id"]
    )

    # connect each person to their vehicle
    person_table = person_table.merge(
        vehicle_table[
            ["crash_id", "vehicle_no", "vehicle_id"]
        ],
        on=["crash_id", "vehicle_no"],
        how="left"
    )

    # vehicle number 0 represents a pedestrian or cyclist
    # these people correctly have no vehicle_id
    occupants_without_vehicle = (
        (
            person_table["vehicle_no"] > 0
        )
        & person_table["vehicle_id"].isna()
    ).sum()

    person_table["age"] = remove_fake_numbers(
        person_table["age"],
        fake_numbers=[998, 999],
        smallest_allowed=0,
        largest_allowed=120
    )

    # fars sex code 1 = male and 2 = female
    # unknown codes become missing
    person_table["sex"] = person_table[
        "sex_code"
    ].map({
        1: "M",
        2: "F"
    })

    person_table = person_table.sort_values(
        ["crash_id", "vehicle_no", "person_no"]
    )

    person_table = person_table.reset_index(
        drop=True
    )

    # assign one unique id to each person
    person_table["person_id"] = np.arange(
        1,
        len(person_table) + 1
    )

    # ---------------------------------------------------------
    # validate the table relationships
    # ---------------------------------------------------------

    print("\nrelationship checks")

    print(
        "  vehicles without a crash (dropped): "
        f"{vehicles_without_crash:,}"
    )

    print(
        "  persons without a crash (dropped): "
        f"{people_without_crash:,}"
    )

    print(
        "  occupants without a matching vehicle: "
        f"{occupants_without_vehicle:,}"
    )

    non_occupants = (
        person_table["vehicle_no"] == 0
    ).sum()

    print(
        "  pedestrians/cyclists without a vehicle "
        f"(expected): {non_occupants:,}"
    )

    # stop if a foreign-key relationship is broken
    assert vehicle_table["crash_id"].isin(
        crash_table["crash_id"]
    ).all()

    assert person_table["crash_id"].isin(
        crash_table["crash_id"]
    ).all()

    assert person_table[
        "vehicle_id"
    ].dropna().isin(
        vehicle_table["vehicle_id"]
    ).all()

    # ---------------------------------------------------------
    # choose the final database columns
    # ---------------------------------------------------------

    final_crash_columns = [
        "crash_id",
        "st_case",
        "crash_year",
        "state_code",
        "county_code",
        "crash_date",
        "crash_hour",
        "crash_minute",
        "day_of_week",
        "latitude",
        "longitude",
        "weather_code",
        "light_code",
        "num_vehicles",
        "num_persons",
        "fatality_count"
    ]

    final_vehicle_columns = [
        "vehicle_id",
        "crash_id",
        "vehicle_no",
        "make_code",
        "model_code",
        "model_year",
        "body_type_code",
        "is_speeding",
        "is_hit_and_run",
        "num_occupants",
        "deaths"
    ]

    final_person_columns = [
        "person_id",
        "crash_id",
        "vehicle_id",
        "vehicle_no",
        "person_no",
        "person_type_code",
        "age",
        "sex",
        "injury_severity_code",
        "restraint_use_code",
        "seating_position"
    ]

    # ---------------------------------------------------------
    # save every cleaned table
    # ---------------------------------------------------------

    print(f"\nsaving clean csv files to {CLEAN_DIR}")

    save_clean_csv(state_lookup, "state")
    save_clean_csv(county_lookup, "county")
    save_clean_csv(weather_lookup, "weather")
    save_clean_csv(light_lookup, "light_condition")
    save_clean_csv(make_lookup, "make")
    save_clean_csv(model_lookup, "make_model")
    save_clean_csv(body_type_lookup, "body_type")
    save_clean_csv(person_type_lookup, "person_type")
    save_clean_csv(injury_lookup, "injury_severity")
    save_clean_csv(restraint_lookup, "restraint_use")

    save_clean_csv(
        crash_table[final_crash_columns],
        "crash"
    )

    save_clean_csv(
        vehicle_table[final_vehicle_columns],
        "vehicle"
    )

    save_clean_csv(
        person_table[final_person_columns],
        "person"
    )

    print("\ntransformation finished successfully")


# start the program
main()
