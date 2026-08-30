import json
from pathlib import Path
import pandas as pd

# Project ke main folders
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
def load_tickets():
    """Load breakdown tickets from JSON."""
    file_path = DATA_DIR / "tickets.json"

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)
def load_fleet():
    """Load fleet master data."""
    file_path = DATA_DIR / "fleet_master.csv"
    return pd.read_csv(file_path)
def load_drivers():
    """Load driver roster."""
    file_path = DATA_DIR / "drivers_roster.csv"
    return pd.read_csv(file_path)
def load_maintenance():
    """Load maintenance records."""
    file_path = DATA_DIR / "maintenance_log.xlsx"
    return pd.read_excel(file_path)
def load_trips():
    """Load historical trip data."""
    file_path = DATA_DIR / "meridian_trips.csv"
    return pd.read_csv(file_path)
def load_dispatcher_interview():
    """Load dispatcher tribal knowledge."""
    file_path = DATA_DIR / "dispatcher_interview.txt"

    with open(file_path, "r", encoding="utf-8") as file:
        return file.read()
def load_all_data():
    """Load the complete Meridian data bundle."""

    return {
        "tickets": load_tickets(),
        "fleet": load_fleet(),
        "drivers": load_drivers(),
        "maintenance": load_maintenance(),
        "trips": load_trips(),
        "dispatcher_interview": load_dispatcher_interview(),
    }

if __name__ == "__main__":
    data = load_all_data()

    print("\n=== MERIDIAN DATA INGESTION ===")

    print(f"Tickets       : {len(data['tickets'])}")
    print(f"Fleet records : {len(data['fleet'])}")
    print(f"Drivers       : {len(data['drivers'])}")
    print(f"Maintenance   : {len(data['maintenance'])}")
    print(f"Trips         : {len(data['trips'])}")
    print(f"Interview     : {len(data['dispatcher_interview'])} characters")
    print("\nData ingestion successful.")