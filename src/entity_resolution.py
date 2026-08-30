from pathlib import Path
import sys

# Allow importing our project modules
sys.path.append(str(Path(__file__).resolve().parent))

from ingestion import load_all_data
from normalization import (
    normalize_vehicle_number,
    normalize_client_name
)


def build_vehicle_index(fleet_df):
    """
    Create a canonical vehicle index.

    Example:

    UP-86-CM-7252
    up86cm7252
    UP 86 CM 7252

    all point to the same canonical vehicle.
    """

    vehicle_index = {}

    for _, row in fleet_df.iterrows():

        registration = normalize_vehicle_number(
            row["registration_number"]
        )

        if not registration:
            continue

        vehicle_index[registration] = {
            "vehicle_id": row["vehicle_id"],
            "registration_number": registration,
            "model": row["model"],
            "year": int(row["year"]),
            "bs_stage": row["bs_stage"],
            "engine_heater": row["engine_heater"],
            "home_hub": row["home_hub"],
            "capacity_tonnes": row["capacity_tonnes"],
            "status": row["status"]
        }

    return vehicle_index


def resolve_vehicle(vehicle_number, vehicle_index):
    """
    Resolve any vehicle registration to the
    canonical fleet record.
    """

    normalized = normalize_vehicle_number(vehicle_number)

    if not normalized:
        return None

    return vehicle_index.get(normalized)


def build_driver_index(drivers_df):
    """Create driver_id -> driver record index."""

    driver_index = {}

    for _, row in drivers_df.iterrows():

        driver_id = str(
            row["driver_id"]
        ).strip().upper()

        driver_index[driver_id] = {
            "driver_id": driver_id,
            "name": "[REDACTED]",
            "phone": "[PHONE_REDACTED]",
            "dl_number": "[LICENSE_REDACTED]",
            "aadhaar": "[AADHAAR_REDACTED]",
            "joining_date": row["joining_date"],
            "home_hub": row["home_hub"]
        }

    return driver_index


def resolve_driver(driver_id, driver_index):
    """Resolve driver using canonical driver ID."""

    if not driver_id:
        return None

    driver_id = str(driver_id).strip().upper()

    return driver_index.get(driver_id)


def build_client_index(*dataframes):
    """
    Collect all client names from the supplied datasets
    and map variants to canonical names.
    """

    clients = {}

    for df in dataframes:

        if "client" not in df.columns:
            continue

        for value in df["client"].dropna():

            canonical = normalize_client_name(value)

            if canonical:
                clients[str(value).strip().lower()] = canonical

    return clients


def resolve_client(client_name, client_index):
    """Resolve client name to canonical client."""

    if not client_name:
        return None

    key = str(client_name).strip().lower()

    return client_index.get(key)


def create_entity_indexes(data):

    vehicle_index = build_vehicle_index(
        data["fleet"]
    )

    driver_index = build_driver_index(
        data["drivers"]
    )

    client_index = build_client_index(
        data["trips"]
    )

    return {
        "vehicles": vehicle_index,
        "drivers": driver_index,
        "clients": client_index
    }


def test_resolution():

    data = load_all_data()

    indexes = create_entity_indexes(data)

    print("\n=== ENTITY RESOLUTION TEST ===")

    # Vehicle test
    vehicle_tests = [
        "UP-86-CM-7252",
        "up86cm7252",
        "UP 86 CM 7252",
        "CH-81-AQ-4130",
        "ch81aq4130"
    ]

    print("\nVehicle resolution:")

    for value in vehicle_tests:

        result = resolve_vehicle(
            value,
            indexes["vehicles"]
        )

        if result:
            print(
                f"{value:20} -> "
                f"{result['vehicle_id']} | "
                f"{result['registration_number']}"
            )
        else:
            print(
                f"{value:20} -> NOT FOUND"
            )

    # Driver test
    print("\nDriver resolution:")

    driver = resolve_driver(
        "drv-034",
        indexes["drivers"]
    )

    print(driver)

    # Client test
    print("\nClient resolution:")

    client = resolve_client(
        "shakti cement",
        indexes["clients"]
    )

    print(
        f"shakti cement -> {client}"
    )

    print("\nEntity resolution successful.")


if __name__ == "__main__":
    test_resolution()