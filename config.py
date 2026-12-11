"""Shared settings used by every FARS project script.

Normally, this is the only file that needs to know:
1. how to connect to MySQL;
2. where the project folders are; and
3. which years, states, and FARS tables are included.
"""

import os
from pathlib import Path


# ---------------------------------------------------------
# MySQL login
# ---------------------------------------------------------
# The values in os.getenv let you use an environment variable if you want.
# The value after the comma is the simple default used on a local computer.

DB_HOST = os.getenv("FARS_DB_HOST", "localhost")
DB_PORT = int(os.getenv("FARS_DB_PORT", "3306"))
DB_USER = os.getenv("FARS_DB_USER", "fars")
DB_PASSWORD = os.getenv("FARS_DB_PASSWORD", "fars551")
DB_NAME = os.getenv("FARS_DB_NAME", "fars")


# ---------------------------------------------------------
# Project folders
# ---------------------------------------------------------

# ROOT means the folder containing this config.py file.
ROOT = Path(__file__).resolve().parent

# Raw data is kept separate from cleaned data and saved results.
RAW_DIR = ROOT / "data" / "raw"
RAW_CSV_DIR = ROOT / "data" / "raw_csv"
CLEAN_DIR = ROOT / "data" / "clean"
RESULTS_DIR = ROOT / "results"


# ---------------------------------------------------------
# Data included in the project
# ---------------------------------------------------------

YEARS = list(range(2010, 2025))

# FARS numeric codes for the 50 states and Washington, DC.
STATE_CODES = [
    1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19,
    20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33,
    34, 35, 36, 37, 38, 39, 40, 41, 42, 44, 45, 46, 47, 48,
    49, 50, 51, 53, 54, 55, 56,
]

# FARS calls the crash-level table "Accident."
DATASETS = ["Accident", "Vehicle", "Person"]

API_BASE = "https://crashviewer.nhtsa.dot.gov/CrashAPI"


# ---------------------------------------------------------
# Database connection functions
# ---------------------------------------------------------

def get_engine():
    """Return a SQLAlchemy engine for pandas and the Streamlit app."""
    import sqlalchemy

    database_address = sqlalchemy.URL.create(
        "mysql+pymysql",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )

    return sqlalchemy.create_engine(
        database_address,
        pool_pre_ping=True,
    )


def get_raw_connection(database=DB_NAME, **extra_options):
    """Return a direct PyMySQL connection for loading and experiments."""
    import pymysql

    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=database,
        charset="utf8mb4",
        **extra_options,
    )

