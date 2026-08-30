from pathlib import Path
import re
import pandas as pd

from normalization import normalize_vehicle_number


# =========================================================
# PATHS
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

MAINTENANCE_FILE = (
    BASE_DIR / "data" / "maintenance_log.xlsx"
)


# =========================================================
# LOAD MAINTENANCE DATA
# =========================================================

def load_maintenance_log():
    """
    Load the maintenance workbook.

    Expected source columns from the supplied workbook:
        date
        vehicle
        odometer_km
        mechanic
        notes
    """

    if not MAINTENANCE_FILE.exists():

        raise FileNotFoundError(
            f"Maintenance file not found: "
            f"{MAINTENANCE_FILE}"
        )

    df = pd.read_excel(
        MAINTENANCE_FILE
    )

    # Normalize column names
    df.columns = [
        str(column)
        .strip()
        .lower()
        .replace(" ", "_")
        for column in df.columns
    ]

    required_columns = {
        "date",
        "vehicle",
        "odometer_km",
        "mechanic",
        "notes",
    }

    missing = (
        required_columns
        - set(df.columns)
    )

    if missing:

        raise ValueError(
            "Maintenance schema changed. "
            f"Missing columns: {sorted(missing)}"
        )

    # Parse dates safely
    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    # Normalize vehicle registrations
    df["vehicle_normalized"] = (
        df["vehicle"]
        .astype(str)
        .apply(
            normalize_vehicle_number
        )
    )

    # Normalize notes
    df["notes_normalized"] = (
        df["notes"]
        .fillna("")
        .astype(str)
        .str.lower()
        .str.strip()
    )

    return df


# =========================================================
# TEXT HELPERS
# =========================================================

def contains_any(text, phrases):

    text = str(
        text or ""
    ).lower()

    return any(
        phrase.lower() in text
        for phrase in phrases
    )


# =========================================================
# BRAKE WORK DETECTION
# =========================================================

def is_brake_work(notes):
    """
    Detect brake-related maintenance from free-text notes.

    Supports English + common Hindi-English wording.
    """

    brake_terms = [
        "brake pad",
        "brake drum",
        "brake disc",
        "brake shoe",
        "brake work",
        "brake issue",
        "brake failure",
        "brake repair",
        "brake replaced",
        "brake smoke",
        "brake job",
        "brake",
    ]

    return contains_any(
        notes,
        brake_terms
    )


# =========================================================
# TEMPORARY REPAIR DETECTION
# =========================================================

def is_temporary_repair(notes):
    """
    Detect temporary / jugaad repairs.
    """

    temporary_terms = [
        "temporary fix",
        "temporary repair",
        "permanent repair pending",
        "needs permanent repair",
        "permanent fix baaki",
        "permanent fix pending",
        "jugaad",
        "jugaad se",
        "band kiya jugaad",
    ]

    return contains_any(
        notes,
        temporary_terms
    )


# =========================================================
# PERMANENT REPAIR DETECTION
# =========================================================

def is_permanent_repair(notes):
    """
    Detect explicit evidence that the repair was completed
    rather than left as a temporary fix.
    """

    permanent_terms = [
        "replaced",
        "replace kiya",
        "naya lagwaya",
        "repaired and tested",
        "repair kiya",
        "cleaned and refitted",
        "road test ok",
        "replaced under warranty",
    ]

    return contains_any(
        notes,
        permanent_terms
    )


# =========================================================
# NEXT CHECK EXTRACTION
# =========================================================

def extract_next_check_km(notes):
    """
    Extract values such as:
        Next check 10k km
        Next check 15k km
        Next check 5k km
    """

    text = str(
        notes or ""
    ).lower()

    match = re.search(
        r"next\s+check\s+(\d+(?:\.\d+)?)\s*k\s*km",
        text
    )

    if not match:

        return None

    try:

        return float(
            match.group(1)
        ) * 1000

    except (
        ValueError,
        TypeError
    ):

        return None


# =========================================================
# TEMPORARY REPAIR AGE
# =========================================================

def temporary_repair_active(
    maintenance_date,
    reference_date
):
    """
    Dispatcher rule:
    A Guddu/jugaad temporary repair has a seven-day clock.

    We only activate this rule when the maintenance record
    itself contains evidence of a temporary repair.

    Reference date is the ticket date.
    """

    if (
        pd.isna(
            maintenance_date
        )
        or pd.isna(
            reference_date
        )
    ):

        return False

    days = (
        reference_date
        - maintenance_date
    ).days

    return (
        0 <= days <= 7
    )


# =========================================================
# GET VEHICLE HISTORY
# =========================================================

def get_vehicle_history(
    maintenance_df,
    vehicle_registration
):
    """
    Return all maintenance records for a vehicle.
    """

    normalized = normalize_vehicle_number(
        vehicle_registration
    )

    if not normalized:

        return pd.DataFrame(
            columns=maintenance_df.columns
        )

    return maintenance_df[
        maintenance_df[
            "vehicle_normalized"
        ] == normalized
    ].sort_values(
        "date"
    )


# =========================================================
# GET LATEST RECORD
# =========================================================

def get_latest_maintenance(
    maintenance_df,
    vehicle_registration
):
    """
    Return the latest maintenance record.
    """

    history = get_vehicle_history(
        maintenance_df,
        vehicle_registration
    )

    if history.empty:

        return None

    return history.iloc[-1].to_dict()


# =========================================================
# BRAKE WORK IN LAST 30 DAYS
# =========================================================

def has_recent_brake_work(
    maintenance_df,
    vehicle_registration,
    reference_date
):
    """
    Check whether brake work occurred within the
    previous 30 days of the ticket date.
    """

    history = get_vehicle_history(
        maintenance_df,
        vehicle_registration
    )

    if history.empty:

        return False

    reference = pd.to_datetime(
        reference_date,
        errors="coerce"
    )

    if pd.isna(reference):

        return False

    for _, row in history.iterrows():

        maintenance_date = row.get(
            "date"
        )

        if pd.isna(
            maintenance_date
        ):

            continue

        days = (
            reference
            - maintenance_date
        ).days

        if (
            0 <= days <= 30
            and is_brake_work(
                row.get("notes")
            )
        ):

            return True

    return False


# =========================================================
# TEMPORARY REPAIR STATUS
# =========================================================

def get_temporary_repair_status(
    maintenance_df,
    vehicle_registration,
    reference_date
):
    """
    Find the latest temporary-repair record and determine
    whether its seven-day restriction is active.
    """

    history = get_vehicle_history(
        maintenance_df,
        vehicle_registration
    )

    if history.empty:

        return {
            "temporary_repair": False,
            "active": False,
            "maintenance_date": None,
            "notes": None,
        }

    reference = pd.to_datetime(
        reference_date,
        errors="coerce"
    )

    if pd.isna(reference):

        return {
            "temporary_repair": False,
            "active": False,
            "maintenance_date": None,
            "notes": None,
        }

    # Newest temporary repair first
    for _, row in history.iloc[
        ::-1
    ].iterrows():

        notes = row.get(
            "notes",
            ""
        )

        if not is_temporary_repair(
            notes
        ):

            continue

        maintenance_date = row.get(
            "date"
        )

        active = temporary_repair_active(
            maintenance_date,
            reference
        )

        return {
            "temporary_repair": True,

            "active": active,

            "maintenance_date": (
                None
                if pd.isna(
                    maintenance_date
                )
                else maintenance_date.isoformat()
            ),

            "notes": str(
                notes
            ),
        }

    return {
        "temporary_repair": False,
        "active": False,
        "maintenance_date": None,
        "notes": None,
    }


# =========================================================
# MAINTENANCE EVIDENCE
# =========================================================

def get_maintenance_evidence(
    maintenance_df,
    vehicle_registration,
    reference_date
):
    """
    Build a structured maintenance summary for a vehicle.

    Important:
    The supplied workbook does NOT contain an explicit
    service_due_date column. Therefore this function does
    NOT invent a due date or claim that a vehicle is
    overdue by 30 days.
    """

    latest = get_latest_maintenance(
        maintenance_df,
        vehicle_registration
    )

    recent_brake = has_recent_brake_work(
        maintenance_df,
        vehicle_registration,
        reference_date
    )

    temporary = get_temporary_repair_status(
        maintenance_df,
        vehicle_registration,
        reference_date
    )

    if latest is None:

        return {
            "maintenance_found": False,

            "latest_date": None,

            "latest_odometer_km": None,

            "latest_mechanic": None,

            "latest_notes": None,

            "next_check_km": None,

            "recent_brake_work": recent_brake,

            "temporary_repair": temporary,

            "service_due_date":
                None,

            "service_overdue":
                None,

            "maintenance_evidence":
                "No maintenance record found."
        }

    latest_date = latest.get(
        "date"
    )

    if pd.isna(
        latest_date
    ):

        latest_date_value = None

    else:

        latest_date_value = (
            latest_date.isoformat()
        )

    notes = str(
        latest.get(
            "notes",
            ""
        )
    )

    next_check_km = (
        extract_next_check_km(
            notes
        )
    )

    return {
        "maintenance_found": True,

        "latest_date":
            latest_date_value,

        "latest_odometer_km":
            latest.get(
                "odometer_km"
            ),

        "latest_mechanic":
            latest.get(
                "mechanic"
            ),

        "latest_notes":
            notes,

        "next_check_km":
            next_check_km,

        "recent_brake_work":
            recent_brake,

        "temporary_repair":
            temporary,

        # -------------------------------------------------
        # No due-date column exists in supplied workbook.
        # -------------------------------------------------

        "service_due_date":
            None,

        "service_overdue":
            None,

        "maintenance_evidence":
            (
                "Maintenance history found; "
                "explicit service due date is unavailable "
                "in the supplied maintenance log."
            ),
    }


# =========================================================
# VEHICLE MAINTENANCE ELIGIBILITY
# =========================================================

def check_vehicle_maintenance_eligibility(
    maintenance_df,
    vehicle,
    ticket
):
    """
    Evaluate maintenance-specific eligibility.

    Hard rule implemented from dispatcher interview:
        Hill route + brake work within 30 days -> reject.

    Service overdue:
        We do NOT fabricate this because the supplied
        maintenance workbook has no service_due_date field.
    """

    registration = vehicle.get(
        "registration_number"
    )

    ticket_date = ticket.get(
        "created_at"
    )

    evidence = get_maintenance_evidence(
        maintenance_df,
        registration,
        ticket_date
    )

    # -----------------------------------------------------
    # Hill route brake rule
    #
    # Caller tells us whether the ticket is a hill route.
    # -----------------------------------------------------

    is_hill = bool(
        ticket.get(
            "_is_hill_route",
            False
        )
    )

    if (
        is_hill
        and evidence[
            "recent_brake_work"
        ]
    ):

        return {
            "eligible": False,

            "reason":
                "R003: Hill route vehicle had "
                "brake work within the last 30 days.",

            "evidence":
                evidence,
        }

    # -----------------------------------------------------
    # Temporary repair rule
    # -----------------------------------------------------

    temporary = evidence[
        "temporary_repair"
    ]

    if temporary.get(
        "active"
    ):

        return {
            "eligible": True,

            "reason":
                "R006: Temporary repair detected; "
                "vehicle remains restricted to its "
                "home region.",

            "home_region_restriction":
                True,

            "evidence":
                evidence,
        }

    # -----------------------------------------------------
    # No unsupported overdue decision
    # -----------------------------------------------------

    return {
        "eligible": True,

        "reason":
            "Maintenance evidence reviewed; "
            "no explicit overdue service date is "
            "available in the supplied maintenance log.",

        "home_region_restriction":
            False,

        "evidence":
            evidence,
    }


# =========================================================
# TEST
# =========================================================

if __name__ == "__main__":

    print()
    print("=" * 72)
    print("             MERIDIAN MAINTENANCE")
    print("=" * 72)

    df = load_maintenance_log()

    print()
    print(
        "Maintenance records:",
        len(df)
    )

    print(
        "Unique vehicles:",
        df[
            "vehicle_normalized"
        ].nunique()
    )

    print()

    test_vehicle = (
        "UP86CM7252"
    )

    evidence = get_maintenance_evidence(
        df,
        test_vehicle,
        "2026-08-19T04:00:00"
    )

    print(
        "Test vehicle:",
        test_vehicle
    )

    print()

    for key, value in evidence.items():

        print(
            f"{key:<25}: {value}"
        )

    print()
    print("=" * 72)
    print("Maintenance module test complete.")
    print("=" * 72)