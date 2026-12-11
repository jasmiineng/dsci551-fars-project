"""
this file downloads the fars data from nhtsa.

it downloads three files for each year:

1. accident.csv = information about each crash
2. vehicle.csv = information about each vehicle
3. person.csv = information about each person

commands:

python3 01_acquire_csv.py --pilot
    downloads only 2022 for testing

python3 01_acquire_csv.py
    downloads all years from config.py

python3 01_acquire_csv.py --years 2018 2024
    downloads 2018 through 2024
"""

import sys
import zipfile

import requests

from config import ROOT, YEARS


# this is where nhtsa stores the fars zip files
url_start = "https://static.nhtsa.gov/nhtsa/downloads/FARS"

# these are the folders where we will save the data
zip_folder = ROOT / "data" / "raw_zip"
csv_folder = ROOT / "data" / "raw_csv"

# these are the three files we need from each zip file
needed_files = ["accident.csv", "vehicle.csv", "person.csv"]


def choose_years():
    """choose which years to download."""

    # if the user types --pilot, only use 2022
    if "--pilot" in sys.argv:
        return [2022]

    # if the user types --years, use their start and end years
    if "--years" in sys.argv:
        spot = sys.argv.index("--years")

        start_year = int(sys.argv[spot + 1])
        end_year = int(sys.argv[spot + 2])

        return range(start_year, end_year + 1)

    # otherwise, use all years listed in config.py
    return YEARS


def already_done(year):
    """check if all three csv files already exist."""

    year_folder = csv_folder / str(year)

    for file_name in needed_files:
        file_path = year_folder / file_name

        # if one file is missing, the year is not finished
        if not file_path.exists():
            return False

    return True


def download_year(year):
    """download one zip file from nhtsa."""

    # create the folder if it does not already exist
    zip_folder.mkdir(parents=True, exist_ok=True)

    # create the url for this year
    url = (
        f"{url_start}/{year}/National/"
        f"FARS{year}NationalCSV.zip"
    )

    # choose where the zip file will be saved
    zip_path = zip_folder / f"FARS{year}NationalCSV.zip"

    # do not download the zip again if it already exists
    if zip_path.exists():
        print(f"{year}: zip already downloaded")
        return zip_path

    print(f"{year}: downloading zip file")

    # request the file from the nhtsa website
    response = requests.get(url, timeout=300)

    # stop and show an error if the request failed
    response.raise_for_status()

    # save the downloaded zip file
    zip_path.write_bytes(response.content)

    print(f"{year}: zip downloaded")

    return zip_path


def extract_year(zip_path, year):
    """take the three csv files out of one zip file."""

    # create a separate output folder for this year
    year_folder = csv_folder / str(year)
    year_folder.mkdir(parents=True, exist_ok=True)

    # open the zip file
    with zipfile.ZipFile(zip_path, "r") as opened_zip:

        # go through the three files we need
        for needed_file in needed_files:

            found_file = None

            # look through every file inside the zip
            for file_inside_zip in opened_zip.namelist():

                # get only the filename, without its folders
                simple_name = file_inside_zip.split("/")[-1].lower()

                # check if this is the file we need
                if simple_name == needed_file:
                    found_file = file_inside_zip
                    break

            # stop if the file was not found
            if found_file is None:
                raise ValueError(
                    f"{needed_file} was not found for {year}"
                )

            # read the csv from the zip
            file_data = opened_zip.read(found_file)

            # save the csv in the correct year folder
            output_path = year_folder / needed_file
            output_path.write_bytes(file_data)

            print(f"{year}: saved {needed_file}")


def main():
    """download and extract every selected year."""

    years = choose_years()
    failed_years = []

    # repeat the process for every year
    for year in years:

        try:
            # skip this year if all three csv files already exist
            if already_done(year):
                print(f"{year}: already finished, skipping")
                continue

            # download the zip file
            zip_path = download_year(year)

            # take the three csv files out of the zip
            extract_year(zip_path, year)

            print(f"{year}: finished\n")

        except Exception as error:
            # save the year if something went wrong
            print(f"{year}: failed")
            print(f"error: {error}\n")

            failed_years.append(year)

    # print the final result
    if failed_years:
        print(f"these years failed: {failed_years}")
        print("run the script again to retry them")
    else:
        print("done! all selected years were downloaded")


# start the program
main()
