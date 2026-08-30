import re
from datetime import datetime


def normalize_vehicle_number(value):
    """
    Convert vehicle registration numbers into one standard format.

    Example:
    UP-86-CM-7252 -> UP86CM7252
    up86cm7252    -> UP86CM7252
    """

    if value is None:
        return None

    value = str(value).strip().upper()

    if not value:
        return None

    # Remove spaces, hyphens and other separators
    value = re.sub(r"[^A-Z0-9]", "", value)

    return value


def normalize_client_name(value):
    """Standardize client names."""

    if value is None:
        return None

    value = str(value).strip()

    if not value:
        return None

    client_map = {
        "shakti cement": "Shakti Cement",
        "shakti": "Shakti Cement",
        "vertex retail": "Vertex Retail",
        "vertex": "Vertex Retail",
        "apex chemicals": "Apex Chemicals",
        "apex": "Apex Chemicals",
        "orion pharma": "Orion Pharma",
        "orion": "Orion Pharma",
        "internal": "Internal",
    }

    return client_map.get(value.lower(), value)


def normalize_hub_name(value):
    """Standardize hub names."""

    if value is None:
        return None

    value = str(value).strip()

    if not value:
        return None

    hub_map = {
        "gurgaon": "Gurgaon",
        "gurugram": "Gurgaon",
        "delhi": "Delhi",
        "lucknow": "Lucknow",
        "kanpur": "Kanpur",
        "ludhiana": "Ludhiana",
        "chandigarh": "Chandigarh",
        "jaipur": "Jaipur",
        "rudrapur": "Rudrapur",
        "ambala": "Ambala",
    }

    return hub_map.get(value.lower(), value.title())


def normalize_date(value):
    """Convert a date/time value into ISO format."""

    if value is None:
        return None

    try:
        parsed = datetime.fromisoformat(str(value))
        return parsed.isoformat()
    except (ValueError, TypeError):
        return None


def normalize_ticket(ticket):
    """Normalize fields inside one breakdown ticket."""

    normalized = dict(ticket)

    normalized["vehicle"] = normalize_vehicle_number(
        ticket.get("vehicle")
    )

    normalized["client"] = normalize_client_name(
        ticket.get("client")
    )

    normalized["origin_hub"] = normalize_hub_name(
        ticket.get("origin_hub")
    )

    normalized["created_at"] = normalize_date(
        ticket.get("created_at")
    )

    if ticket.get("driver_id"):
        normalized["driver_id"] = str(
            ticket["driver_id"]
        ).strip().upper()

    if ticket.get("destination"):
        normalized["destination"] = str(
            ticket["destination"]
        ).strip()

    if ticket.get("issue"):
        normalized["issue"] = str(
            ticket["issue"]
        ).strip().lower()

    if ticket.get("severity"):
        normalized["severity"] = str(
            ticket["severity"]
        ).strip().upper()

    if ticket.get("status"):
        normalized["status"] = str(
            ticket["status"]
        ).strip().upper()

    return normalized


def normalize_fleet(df):
    """Normalize fleet master."""

    df = df.copy()

    df["registration_number"] = (
        df["registration_number"]
        .apply(normalize_vehicle_number)
    )

    df["home_hub"] = (
        df["home_hub"]
        .apply(normalize_hub_name)
    )

    df["bs_stage"] = (
        df["bs_stage"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    df["status"] = (
        df["status"]
        .astype(str)
        .str.strip()
        .str.title()
    )

    return df


def normalize_drivers(df):
    """Normalize driver roster."""

    df = df.copy()

    df["driver_id"] = (
        df["driver_id"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    df["home_hub"] = (
        df["home_hub"]
        .apply(normalize_hub_name)
    )

    return df


def normalize_maintenance(df):
    """Normalize maintenance records."""

    df = df.copy()

    df["vehicle"] = (
        df["vehicle"]
        .apply(normalize_vehicle_number)
    )

    df["date"] = (
        df["date"]
        .apply(normalize_date)
    )

    return df


def normalize_trips(df):
    """Normalize historical trip data."""

    df = df.copy()

    df["vehicle_reg"] = (
        df["vehicle_reg"]
        .apply(normalize_vehicle_number)
    )

    df["driver_id"] = (
        df["driver_id"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    df["client"] = (
        df["client"]
        .apply(normalize_client_name)
    )

    return df
if __name__ == "__main__":

    test_values = [
        "UP-86-CM-7252",
        "up86cm7252",
        "UP 86 CM 7252",
        "CH-81-AQ-4130",
        "ch81aq4130"
    ]

    print("\nVehicle normalization test:")

    for value in test_values:
        print(
            f"{value:20} -> "
            f"{normalize_vehicle_number(value)}"
        )