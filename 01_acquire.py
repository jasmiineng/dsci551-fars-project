"""
step 1: acquire the fars data

this script uses two methods:

2010 through 2020:
    try to download json from the nhtsa api

2021 through 2024:
    download the official annual csv zip files

if the api does not work for a year:
    automatically use the annual csv zip instead

all final files are saved in the same format:

data/raw_csv/<year>/accident.csv
data/raw_csv/<year>/vehicle.csv
data/raw_csv/<year>/person.csv

commands:

python3 01_acquire.py --pilot
    tests the api with california 2020

python3 01_acquire.py
    collects 2010 through 2024

python3 01_acquire.py --years 2018 2024
    collects a custom range
"""

import argparse
import json
import time
import zipfile

import pandas as pd
import requests

# curl_cffi makes an api request look like chrome
try:
    from curl_cffi import requests as browser_requests

    curl_cffi_is_installed = True

except ImportError:
    curl_cffi_is_installed = False

from config import ROOT, STATE_CODES


# the three fars tables used by the project
datasets = ["accident", "vehicle", "person"]

# years that the bulk api officially supports
first_api_year = 2010
last_api_year = 2020

# all years used in the project
all_project_years = list(range(2010, 2025))

# correct nhtsa api address
api_url = (
    "https://crashviewer.nhtsa.dot.gov/"
    "crashviewer/crashapi/FARSData/GetFARSData"
)

# address for the annual zip files
zip_url_template = (
    "https://static.nhtsa.gov/nhtsa/downloads/"
    "FARS/{year}/National/FARS{year}NationalCSV.zip"
)

# folders used by the script
raw_api_folder = ROOT / "data" / "raw_api"
raw_zip_folder = ROOT / "data" / "raw_zip"
raw_csv_folder = ROOT / "data" / "raw_csv"
pilot_folder = ROOT / "data" / "pilot_api"


def choose_years():
    """decide which years the user wants."""

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--pilot",
        action="store_true",
        help="test the api with california 2020"
    )

    parser.add_argument(
        "--years",
        nargs=2,
        type=int,
        metavar=("START_YEAR", "END_YEAR"),
        help="choose a custom year range"
    )

    user_options = parser.parse_args()

    # the pilot is handled separately
    if user_options.pilot:
        return "pilot"

    # use a custom range if the user entered --years
    if user_options.years:
        start_year = user_options.years[0]
        end_year = user_options.years[1]

        if start_year < 2010 or end_year > 2024:
            raise ValueError(
                "choose years between 2010 and 2024"
            )

        return list(range(start_year, end_year + 1))

    # normally use every project year
    return all_project_years


def final_year_is_done(year):
    """check whether all three final csv files exist."""

    year_folder = raw_csv_folder / str(year)

    for dataset_name in datasets:
        csv_path = year_folder / f"{dataset_name}.csv"

        if not csv_path.exists():
            return False

    return True


def api_json_path(dataset_name, year, state_code):
    """create the location for one raw api response."""

    return (
        raw_api_folder
        / dataset_name
        / str(year)
        / f"{state_code:02d}.json"
    )


def existing_json_is_valid(json_path):
    """check whether a saved api response is valid."""

    if not json_path.exists():
        return False

    try:
        with open(json_path, "r") as json_file:
            saved_data = json.load(json_file)

        return isinstance(saved_data.get("Results"), list)

    except Exception:
        return False


def download_api_json(
    api_session,
    dataset_name,
    year,
    state_code
):
    """download one dataset for one state and year."""

    json_path = api_json_path(
        dataset_name,
        year,
        state_code
    )

    # reuse a valid response that was already downloaded
    if existing_json_is_valid(json_path):
        with open(json_path, "r") as json_file:
            return json.load(json_file)

    api_parameters = {
        "dataset": dataset_name,
        "FromYear": year,
        "ToYear": year,
        "State": state_code,
        "format": "json"
    }

    # try the request three times
    for attempt_number in range(1, 4):

        try:
            response = api_session.get(
                api_url,
                params=api_parameters,
                timeout=120
            )

            response.raise_for_status()

            downloaded_json = response.json()

            if not isinstance(
                downloaded_json.get("Results"),
                list
            ):
                raise ValueError(
                    "the response does not contain a Results list"
                )

            # create the output folder
            json_path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            # save the original response without changing it
            with open(json_path, "w") as json_file:
                json.dump(
                    downloaded_json,
                    json_file,
                    indent=2
                )

            return downloaded_json

        except Exception as error:
            print(
                f"attempt {attempt_number} failed: {error}"
            )

            if attempt_number < 3:
                time.sleep(5)
            else:
                raise


def get_rows_from_json(downloaded_json):
    """take the rows out of the api Results section."""

    rows = []

    api_results = downloaded_json.get("Results", [])

    for result_part in api_results:

        # sometimes one part contains a list of rows
        if isinstance(result_part, list):
            rows.extend(result_part)

        # sometimes one part is one row
        elif isinstance(result_part, dict):
            rows.append(result_part)

    return rows


def build_one_year_from_api(year):
    """use the api to build three nationwide csv files."""

    print(f"\n{year}: trying the api")

    if not curl_cffi_is_installed:
        raise RuntimeError(
            "curl_cffi is not installed"
        )

    # make a browser-like api session
    api_session = browser_requests.Session(
        impersonate="chrome"
    )

    # hold the nationwide rows for each dataset
    all_rows = {
        "accident": [],
        "vehicle": [],
        "person": []
    }

    # request accident, vehicle, and person data
    for dataset_name in datasets:

        print(f"{year}: collecting {dataset_name}")

        # request every state separately
        for state_code in STATE_CODES:

            print(
                f"{year}: {dataset_name}, "
                f"state {state_code}"
            )

            downloaded_json = download_api_json(
                api_session,
                dataset_name,
                year,
                state_code
            )

            downloaded_rows = get_rows_from_json(
                downloaded_json
            )

            all_rows[dataset_name].extend(
                downloaded_rows
            )

            # pause so requests are not sent too quickly
            time.sleep(0.5)

    # only create the final csv files after every request works
    year_folder = raw_csv_folder / str(year)
    year_folder.mkdir(parents=True, exist_ok=True)

    for dataset_name in datasets:

        dataset_rows = all_rows[dataset_name]

        if len(dataset_rows) == 0:
            raise ValueError(
                f"the api returned no {dataset_name} rows"
            )

        output_csv = (
            year_folder
            / f"{dataset_name}.csv"
        )

        dataset_table = pd.DataFrame(dataset_rows)
        dataset_table.to_csv(
            output_csv,
            index=False
        )

        print(
            f"{year}: saved {len(dataset_table):,} "
            f"{dataset_name} rows"
        )

    # record where this year's data came from
    source_file = year_folder / "source.txt"
    source_file.write_text(
        "source: nhtsa crash api\n"
    )


def download_annual_zip(year):
    """download one nationwide annual zip file."""

    raw_zip_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    zip_url = zip_url_template.format(year=year)

    zip_path = (
        raw_zip_folder
        / f"FARS{year}NationalCSV.zip"
    )

    # reuse a valid zip that already exists
    if zip_path.exists() and zipfile.is_zipfile(zip_path):
        print(f"{year}: zip already downloaded")
        return zip_path

    print(f"{year}: downloading annual csv zip")

    response = requests.get(
        zip_url,
        timeout=300
    )

    response.raise_for_status()

    zip_path.write_bytes(response.content)

    if not zipfile.is_zipfile(zip_path):
        zip_path.unlink()
        raise ValueError(
            f"{year}: downloaded file is not a valid zip"
        )

    return zip_path


def extract_annual_csv_files(zip_path, year):
    """extract accident, vehicle, and person csv files."""

    year_folder = raw_csv_folder / str(year)

    # use a temporary folder until all files are found
    temporary_folder = (
        raw_csv_folder
        / f"{year}_temporary"
    )

    temporary_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    with zipfile.ZipFile(zip_path, "r") as opened_zip:

        files_inside_zip = opened_zip.namelist()

        for dataset_name in datasets:

            wanted_file = f"{dataset_name}.csv"
            found_file = None

            # find the csv even if it is inside another folder
            for file_inside_zip in files_inside_zip:

                simple_file_name = (
                    file_inside_zip
                    .split("/")[-1]
                    .lower()
                )

                if simple_file_name == wanted_file:
                    found_file = file_inside_zip
                    break

            if found_file is None:
                raise ValueError(
                    f"{wanted_file} was not found "
                    f"inside {zip_path.name}"
                )

            file_data = opened_zip.read(found_file)

            output_path = (
                temporary_folder
                / wanted_file
            )

            output_path.write_bytes(file_data)

    # create the final year folder
    year_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    # move the completed files into the final folder
    for dataset_name in datasets:

        temporary_file = (
            temporary_folder
            / f"{dataset_name}.csv"
        )

        final_file = (
            year_folder
            / f"{dataset_name}.csv"
        )

        temporary_file.replace(final_file)

        print(f"{year}: saved {dataset_name}.csv")

    # remove the now-empty temporary folder
    temporary_folder.rmdir()

    # record where this year's data came from
    source_file = year_folder / "source.txt"
    source_file.write_text(
        "source: nhtsa annual csv download\n"
    )


def use_annual_csv_download(year):
    """download and extract one annual csv zip."""

    zip_path = download_annual_zip(year)

    extract_annual_csv_files(
        zip_path,
        year
    )


def run_api_pilot():
    """test the api using california 2020."""

    print("testing the api with california 2020")

    if not curl_cffi_is_installed:
        raise RuntimeError(
            "install curl_cffi first:\n"
            "python3 -m pip install curl_cffi"
        )

    api_session = browser_requests.Session(
        impersonate="chrome"
    )

    pilot_year = 2020
    california_code = 6

    pilot_year_folder = (
        pilot_folder
        / str(pilot_year)
    )

    pilot_year_folder.mkdir(
        parents=True,
        exist_ok=True
    )

    for dataset_name in datasets:

        print(f"downloading pilot {dataset_name}")

        downloaded_json = download_api_json(
            api_session,
            dataset_name,
            pilot_year,
            california_code
        )

        downloaded_rows = get_rows_from_json(
            downloaded_json
        )

        pilot_csv_path = (
            pilot_year_folder
            / f"{dataset_name}.csv"
        )

        pd.DataFrame(downloaded_rows).to_csv(
            pilot_csv_path,
            index=False
        )

        print(
            f"saved {len(downloaded_rows):,} rows"
        )

    print(
        "\napi pilot finished\n"
        "pilot files are in data/pilot_api/2020/"
    )


def main():
    """run the complete acquisition process."""

    selected_years = choose_years()

    # run only the pilot if --pilot was entered
    if selected_years == "pilot":
        run_api_pilot()
        return

    failed_years = []

    for year in selected_years:

        # skip years that are already complete
        if final_year_is_done(year):
            print(f"{year}: already finished, skipping")
            continue

        try:
            # try the api for supported years
            if first_api_year <= year <= last_api_year:

                try:
                    build_one_year_from_api(year)

                except Exception as api_error:
                    print(
                        f"\n{year}: api did not work"
                    )
                    print(f"reason: {api_error}")
                    print(
                        f"{year}: using annual csv instead"
                    )

                    use_annual_csv_download(year)

            # use annual csv files for newer years
            else:
                print(
                    f"\n{year}: not supported by bulk api"
                )
                print(
                    f"{year}: using annual csv download"
                )

                use_annual_csv_download(year)

            print(f"{year}: finished\n")

        except Exception as error:
            print(f"{year}: failed")
            print(f"reason: {error}\n")

            failed_years.append(year)

    if failed_years:
        print(f"failed years: {failed_years}")
        print("run the script again to retry them")
    else:
        print("all selected years are finished")


# start the program
main()
