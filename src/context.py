from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parent))

from ingestion import load_all_data
from normalization import (
    normalize_vehicle_number,
    normalize_client_name,
    normalize_hub_name,
)


def build_context_indexes(data):
    """Build fast lookup indexes for the context layer."""

    fleet = data["fleet"].copy()
    drivers = data["drivers"].copy()
    maintenance = data["maintenance"].copy()
    trips = data["trips"].copy()

    # -------------------------
    # VEHICLES
    # -------------------------
    vehicle_index = {}

    for _, row in fleet.iterrows():
        vehicle = normalize_vehicle_number(
            row["registration_number"]
        )

        if vehicle:
            vehicle_index[vehicle] = row.to_dict()

    # -------------------------
    # DRIVERS
    # -------------------------
    driver_index = {}

    for _, row in drivers.iterrows():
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
            "home_hub": normalize_hub_name(
                row["home_hub"]
            ),
        }

    # -------------------------
    # MAINTENANCE
    # -------------------------
    maintenance_index = {}

    for _, row in maintenance.iterrows():

        vehicle = normalize_vehicle_number(
            row["vehicle"]
        )

        if not vehicle:
            continue

        maintenance_index.setdefault(
            vehicle, []
        ).append({
            "date": str(row["date"]),
            "odometer_km": row["odometer_km"],
            "notes": str(row["notes"]),
        })

    # -------------------------
    # TRIPS
    # -------------------------
    trip_index = {}

    for _, row in trips.iterrows():

        vehicle = normalize_vehicle_number(
            row["vehicle_reg"]
        )

        if not vehicle:
            continue

        trip_index.setdefault(
            vehicle, []
        ).append({
            "trip_id": row["trip_id"],
            "route_type": row["route_type"],
            "origin": row["origin_name"],
            "destination": row["dest_name"],
            "dispatch_time": str(row["dispatch_time"]),
            "delivery_time": str(row["delivery_time"]),
            "actual_time_min": row["actual_time_min"],
            "driver_id": row["driver_id"],
            "client": normalize_client_name(
                row["client"]
            ),
            "status": row["status"],
        })

    return {
        "vehicles": vehicle_index,
        "drivers": driver_index,
        "maintenance": maintenance_index,
        "trips": trip_index,
    }


def get_vehicle_context(vehicle, indexes):

    vehicle_key = normalize_vehicle_number(vehicle)

    return indexes["vehicles"].get(
        vehicle_key
    )


def get_driver_context(driver_id, indexes):

    if not driver_id:
        return None

    driver_id = str(
        driver_id
    ).strip().upper()

    return indexes["drivers"].get(
        driver_id
    )


def get_maintenance_context(vehicle, indexes):

    vehicle_key = normalize_vehicle_number(vehicle)

    records = indexes["maintenance"].get(
        vehicle_key, []
    )

    # Most recent records first
    return sorted(
        records,
        key=lambda x: x["date"],
        reverse=True
    )


def get_trip_context(vehicle, indexes):

    vehicle_key = normalize_vehicle_number(vehicle)

    return indexes["trips"].get(
        vehicle_key, []
    )


def build_ticket_context(ticket, indexes):

    vehicle = get_vehicle_context(
        ticket.get("vehicle"),
        indexes
    )

    driver = get_driver_context(
        ticket.get("driver_id"),
        indexes
    )

    maintenance = get_maintenance_context(
        ticket.get("vehicle"),
        indexes
    )

    trips = get_trip_context(
        ticket.get("vehicle"),
        indexes
    )

    client = normalize_client_name(
        ticket.get("client")
    )

    return {
        "ticket": ticket,

        "vehicle": vehicle,

        "driver": driver,

        "client": {
            "name": client
        },

        "maintenance_history": maintenance,

        "trip_history": trips,

        "data_quality": {
            "vehicle_found": vehicle is not None,
            "driver_found": driver is not None,
            "maintenance_found": len(maintenance) > 0,
            "trip_history_found": len(trips) > 0,
        }
    }


def test_context():

    data = load_all_data()

    indexes = build_context_indexes(data)

    ticket = data["tickets"][0]

    context = build_ticket_context(
        ticket,
        indexes
    )

    print("\n==============================")
    print("MERIDIAN CONTEXT TEST")
    print("==============================")

    print("\nTicket:")
    print(
        context["ticket"]["ticket_id"]
    )

    print("\nVehicle:")
    print(context["vehicle"])

    print("\nDriver:")
    print(context["driver"])

    print("\nClient:")
    print(context["client"])

    print("\nMaintenance records:")
    print(
        len(context["maintenance_history"])
    )

    print("\nHistorical trips:")
    print(
        len(context["trip_history"])
    )

    print("\nData quality:")
    print(context["data_quality"])

    print("\nContext layer successful.")


if __name__ == "__main__":
    test_context()