"""Project directories used by the PJM data preparation and validation scripts."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA = PROJECT_ROOT / "data" / "raw"
INPUTS = PROJECT_ROOT / "data" / "inputs"
TABLES = PROJECT_ROOT / "results" / "tables"
FIGURES = PROJECT_ROOT / "results" / "figures"


def fleet_path(year):
    return INPUTS / f"fleet_{year}.csv"


def year_tables(year):
    return TABLES if year == 2025 else TABLES / str(year)
