from pathlib import Path
import sys


# =========================================================
# PROJECT PATH
# =========================================================

sys.path.append(
    str(Path(__file__).resolve().parent)
)


# =========================================================
# IMPORTS
# =========================================================

from ingestion import load_all_data

from normalization import (
    normalize_vehicle_number
)

from context import (
    build_context_indexes
)

from rules import (
    is_delhi_ncr_route,
    is_hill_route,
    get_month,
)

from maintenance import (
    load_maintenance_log,
    check_vehicle_maintenance_eligibility,
)


# =========================================================
# HELPER: DATAFRAME / LIST → RECORDS
# =========================================================

def dataframe_to_records(data):
    """
    Convert fleet data into a list of dictionaries.

    Supports:
        - pandas DataFrame
        - list of dictionaries
        - tuple of dictionaries

    This prevents the classic:
        'str' object has no attribute 'get'
    error caused by directly iterating over a DataFrame.
    """

    if data is None:
        return []

    # Pandas DataFrame
    if hasattr(data, "iterrows"):

        return [
            row.to_dict()
            for _, row in data.iterrows()
        ]

    # Already a list
    if isinstance(data, list):

        records = []

        for item in data:

            if isinstance(item, dict):
                records.append(item)

        return records

    # Tuple
    if isinstance(data, tuple):

        records = []

        for item in data:

            if isinstance(item, dict):
                records.append(item)

        return records

    raise TypeError(
        "Unsupported fleet data type: "
        f"{type(data).__name__}"
    )


# =========================================================
# SAFE INTEGER
# =========================================================

def safe_int(value):

    try:
        return int(value)

    except (
        ValueError,
        TypeError
    ):
        return 0


# =========================================================
# 1. VEHICLE AVAILABILITY
# =========================================================

def vehicle_is_available(vehicle):

    status = str(
        vehicle.get(
            "status",
            ""
        )
    ).strip().lower()

    return status in {
        "active",
        "available",
    }


# =========================================================
# 2. ROUTE RULES
# =========================================================

def vehicle_meets_route_rules(
    vehicle,
    ticket
):
    """
    Seasonal route restrictions.
    """

    destination = ticket.get(
        "destination"
    )

    origin = ticket.get(
        "origin_hub"
    )

    created_at = ticket.get(
        "created_at"
    )

    month = get_month(
        created_at
    )

    # -----------------------------------------------------
    # Delhi / NCR winter
    # -----------------------------------------------------

    if (
        month in [
            10,
            11,
            12,
            1,
            2,
        ]
        and is_delhi_ncr_route(
            destination
        )
    ):

        bs_stage = str(
            vehicle.get(
                "bs_stage",
                ""
            )
        ).strip().upper()

        if bs_stage != "BS6":

            return (
                False,
                "R001: Delhi/NCR winter requires BS6"
            )

    # -----------------------------------------------------
    # Hill route winter
    # -----------------------------------------------------

    if (
        month in [
            11,
            12,
            1,
            2,
        ]
        and is_hill_route(
            origin,
            destination
        )
    ):

        heater = str(
            vehicle.get(
                "engine_heater",
                ""
            )
        ).strip().lower()

        if heater not in {
            "yes",
            "true",
            "1",
        }:

            return (
                False,
                "R002: Hill route requires engine heater"
            )

    return (
        True,
        "Route restrictions passed"
    )


# =========================================================
# 3. CLIENT RULES
# =========================================================

def vehicle_matches_client(
    vehicle,
    ticket
):
    """
    Client-specific requirements.
    """

    client = str(
        ticket.get(
            "client",
            ""
        )
    ).strip().lower()

    # -----------------------------------------------------
    # Orion Pharma
    # -----------------------------------------------------

    if client == "orion pharma":

        year = safe_int(
            vehicle.get(
                "year",
                0
            )
        )

        if year < 2020:

            return (
                False,
                "R010: Orion requires vehicle year >= 2020"
            )

    return (
        True,
        "Client requirements passed"
    )


# =========================================================
# 4. TEMPORARY REPAIR / GUDDU
# =========================================================

def vehicle_home_region_allowed(
    vehicle,
    ticket
):
    """
    Handle temporary-repair restriction.

    This preserves the existing ticket-based rule while
    maintenance.py separately checks actual vehicle history.
    """

    resolution_note = str(
        ticket.get(
            "resolution_note",
            ""
        )
    ).lower()

    temporary_repair = (
        "guddu" in resolution_note
        or "jugaad" in resolution_note
        or "temporary repair" in resolution_note
        or "temporary fix" in resolution_note
        or "permanent repair pending" in resolution_note
    )

    if not temporary_repair:

        return (
            True,
            "No temporary-repair restriction found"
        )

    home_hub = str(
        vehicle.get(
            "home_hub",
            ""
        )
    ).strip().lower()

    destination = str(
        ticket.get(
            "destination",
            ""
        )
    ).strip().lower()

    # If no home hub is known, do not silently allow it.
    if not home_hub:

        return (
            False,
            "R006: Temporary-repair vehicle has no known home hub"
        )

    # Same region
    if (
        destination
        and home_hub == destination
    ):

        return (
            True,
            "R006: Temporary-repair vehicle remains in home region"
        )

    return (
        False,
        "R006: Temporary-repair vehicle restricted to home region"
    )


# =========================================================
# 5. ACTIVE TRIP CHECK
# =========================================================

def vehicle_already_assigned(
    vehicle,
    trips_df
):
    """
    Check whether vehicle is already assigned.

    Handles:
        DataFrame
        None
        list of dictionaries
    """

    vehicle_reg = normalize_vehicle_number(
        vehicle.get(
            "registration_number"
        )
    )

    if not vehicle_reg:

        return False

    if trips_df is None:

        return False

    # -----------------------------------------------------
    # DataFrame
    # -----------------------------------------------------

    if hasattr(
        trips_df,
        "iterrows"
    ):

        rows = (
            trips_df.iterrows()
        )

    # -----------------------------------------------------
    # List / tuple
    # -----------------------------------------------------

    elif isinstance(
        trips_df,
        (list, tuple)
    ):

        rows = (
            (None, trip)
            for trip in trips_df
            if isinstance(
                trip,
                dict
            )
        )

    else:

        return False

    # -----------------------------------------------------
    # Check
    # -----------------------------------------------------

    for _, trip in rows:

        trip_vehicle = normalize_vehicle_number(
            trip.get(
                "vehicle_reg"
            )
        )

        if trip_vehicle != vehicle_reg:

            continue

        status = str(
            trip.get(
                "status",
                ""
            )
        ).strip().lower()

        if status in {
            "active",
            "in_progress",
            "ongoing",
            "dispatched",
        }:

            return True

    return False


# =========================================================
# 6. BUILD VEHICLE RECORD
# =========================================================

def build_vehicle_record(
    vehicle,
    maintenance_result,
    route_reason,
    client_reason,
    temporary_reason,
    home_hub_match
):

    registration = normalize_vehicle_number(
        vehicle.get(
            "registration_number"
        )
    )

    return {

        "vehicle":
            registration,

        "vehicle_id":
            vehicle.get(
                "vehicle_id"
            ),

        "home_hub":
            vehicle.get(
                "home_hub"
            ),

        "year":
            vehicle.get(
                "year"
            ),

        "bs_stage":
            vehicle.get(
                "bs_stage"
            ),

        "engine_heater":
            vehicle.get(
                "engine_heater"
            ),

        "capacity_tonnes":
            vehicle.get(
                "capacity_tonnes"
            ),

        "home_hub_match":
            home_hub_match,

        "route_reason":
            route_reason,

        "client_reason":
            client_reason,

        "temporary_repair_reason":
            temporary_reason,

        "maintenance_reason":
            maintenance_result.get(
                "reason"
            ),

        "maintenance":
            maintenance_result.get(
                "evidence",
                {}
            ),
    }


# =========================================================
# 7. SELECT REPLACEMENT
# =========================================================

def select_replacement(
    ticket,
    data,
    indexes
):
    """
    Select the best genuinely eligible replacement.

    Checks:

        1. Vehicle availability
        2. Broken vehicle exclusion
        3. Hub preference
        4. Seasonal route rules
        5. Maintenance rules
        6. Client requirements
        7. Temporary repair restriction
        8. Active trip assignment

    Returns a deterministic result.
    """

    # =====================================================
    # FLEET
    # =====================================================

    fleet_data = data.get(
        "fleet"
    )

    if fleet_data is None:

        raise ValueError(
            "Fleet data is missing."
        )

    # -----------------------------------------------------
    # CRITICAL FIX:
    # Convert DataFrame to dictionaries first.
    # -----------------------------------------------------

    fleet_records = dataframe_to_records(
        fleet_data
    )

    # =====================================================
    # TRIPS
    # =====================================================

    trips_df = data.get(
        "meridian_trips"
    )

    if trips_df is None:

        trips_df = data.get(
            "trips"
        )

    # =====================================================
    # MAINTENANCE
    # =====================================================

    maintenance_df = load_maintenance_log()

    # =====================================================
    # TICKET INFO
    # =====================================================

    origin_hub = ticket.get(
        "origin_hub"
    )

    destination = ticket.get(
        "destination"
    )

    client = str(
        ticket.get(
            "client",
            ""
        )
    ).strip().lower()

    # =====================================================
    # HILL ROUTE
    # =====================================================

    ticket["_is_hill_route"] = is_hill_route(
        origin_hub,
        destination
    )

    # =====================================================
    # DISTANCE / HUB RULE
    # =====================================================

    try:

        km = float(
            ticket.get(
                "km_from_origin_hub"
            )
        )

    except (
        ValueError,
        TypeError
    ):

        km = None

    if (
        km is not None
        and km <= 50
    ):

        preferred_hub = str(
            origin_hub or ""
        ).strip().lower()

        hub_reason = (
            "R004: Breakdown is within 50 km; "
            "origin hub preferred."
        )

    else:

        preferred_hub = None

        hub_reason = (
            "R004: Breakdown is beyond 50 km; "
            "eligible fleet may be considered."
        )

    # =====================================================
    # BROKEN VEHICLE
    # =====================================================

    broken_vehicle = normalize_vehicle_number(
        ticket.get(
            "vehicle"
        )
    )

    # =====================================================
    # COLLECTIONS
    # =====================================================

    eligible = []

    rejected = []

    # =====================================================
    # EVALUATE FLEET
    # =====================================================

    for vehicle in fleet_records:

        # -------------------------------------------------
        # Safety guard
        # -------------------------------------------------

        if not isinstance(
            vehicle,
            dict
        ):

            rejected.append({
                "vehicle": None,
                "reason":
                    "Invalid vehicle record"
            })

            continue

        # -------------------------------------------------
        # Registration
        # -------------------------------------------------

        registration = normalize_vehicle_number(
            vehicle.get(
                "registration_number"
            )
        )

        if not registration:

            rejected.append({
                "vehicle": None,
                "reason":
                    "Missing vehicle registration"
            })

            continue

        # =================================================
        # 1. BROKEN VEHICLE
        # =================================================

        if (
            broken_vehicle
            and registration
            == broken_vehicle
        ):

            rejected.append({
                "vehicle":
                    registration,

                "reason":
                    "Cannot select the broken vehicle"
            })

            continue

        # =================================================
        # 2. AVAILABILITY
        # =================================================

        if not vehicle_is_available(
            vehicle
        ):

            rejected.append({
                "vehicle":
                    registration,

                "reason":
                    "Vehicle is not available"
            })

            continue

        # =================================================
        # 3. ROUTE
        # =================================================

        route_ok, route_reason = (
            vehicle_meets_route_rules(
                vehicle,
                ticket
            )
        )

        if not route_ok:

            rejected.append({
                "vehicle":
                    registration,

                "reason":
                    route_reason
            })

            continue

        # =================================================
        # 4. MAINTENANCE
        # =================================================

        maintenance_result = (
            check_vehicle_maintenance_eligibility(
                maintenance_df,
                vehicle,
                ticket
            )
        )

        if not maintenance_result.get(
            "eligible",
            False
        ):

            rejected.append({
                "vehicle":
                    registration,

                "reason":
                    maintenance_result.get(
                        "reason",
                        "Maintenance restriction"
                    ),

                "maintenance":
                    maintenance_result.get(
                        "evidence",
                        {}
                    ),
            })

            continue

        # =================================================
        # 5. CLIENT
        # =================================================

        client_ok, client_reason = (
            vehicle_matches_client(
                vehicle,
                ticket
            )
        )

        if not client_ok:

            rejected.append({
                "vehicle":
                    registration,

                "reason":
                    client_reason
            })

            continue

        # =================================================
        # 6. TEMPORARY REPAIR
        # =================================================

        temporary_ok, temporary_reason = (
            vehicle_home_region_allowed(
                vehicle,
                ticket
            )
        )

        if not temporary_ok:

            rejected.append({
                "vehicle":
                    registration,

                "reason":
                    temporary_reason
            })

            continue

        # =================================================
        # 7. ACTIVE TRIP
        # =================================================

        if vehicle_already_assigned(
            vehicle,
            trips_df
        ):

            rejected.append({
                "vehicle":
                    registration,

                "reason":
                    "Vehicle is already assigned to an active trip"
            })

            continue

        # =================================================
        # ELIGIBLE
        # =================================================

        vehicle_home_hub = str(
            vehicle.get(
                "home_hub",
                ""
            )
        ).strip().lower()

        home_hub_match = (
            preferred_hub is not None
            and vehicle_home_hub
            == preferred_hub
        )

        record = build_vehicle_record(
            vehicle,
            maintenance_result,
            route_reason,
            client_reason,
            temporary_reason,
            home_hub_match
        )

        eligible.append(
            record
        )

    # =====================================================
    # NO ELIGIBLE VEHICLE
    # =====================================================

    if not eligible:

        return {

            "selected_vehicle":
                None,

            "hub_reason":
                hub_reason,

            "eligible_count":
                0,

            "eligible_vehicles":
                [],

            "rejected_count":
                len(rejected),

            "rejected_vehicles":
                rejected,

            "decision":
                "NO_ELIGIBLE_VEHICLE",
        }

    # =====================================================
    # DETERMINISTIC RANKING
    # =====================================================

    # Priority:
    #
    # 1. Same hub
    # 2. Newer vehicle
    # 3. Vehicle ID
    #
    # This means repeated runs produce the same result.

    eligible.sort(
        key=lambda item: (
            not item.get(
                "home_hub_match",
                False
            ),

            -safe_int(
                item.get(
                    "year"
                )
            ),

            str(
                item.get(
                    "vehicle_id"
                )
                or ""
            ),

            str(
                item.get(
                    "vehicle"
                )
                or ""
            ),
        )
    )

    # =====================================================
    # SELECT
    # =====================================================

    selected = eligible[0]

    # =====================================================
    # RESULT
    # =====================================================

    return {

        "selected_vehicle":
            selected,

        "hub_reason":
            hub_reason,

        "eligible_count":
            len(eligible),

        "eligible_vehicles":
            eligible,

        "rejected_count":
            len(rejected),

        "rejected_vehicles":
            rejected,

        "decision":
            "VEHICLE_SELECTED",
    }


# =========================================================
# TEST
# =========================================================

if __name__ == "__main__":

    print()
    print("=" * 72)
    print("                 MERIDIAN VEHICLE SELECTOR")
    print("=" * 72)

    # -----------------------------------------------------
    # Load data
    # -----------------------------------------------------

    print()
    print("Loading data...")

    data = load_all_data()

    fleet_data = data.get(
        "fleet"
    )

    if fleet_data is None:

        print(
            "ERROR: Fleet data not found."
        )

        raise SystemExit(1)

    fleet_records = dataframe_to_records(
        fleet_data
    )

    print(
        "Fleet vehicles:",
        len(fleet_records)
    )

    print(
        "Tickets:",
        len(
            data.get(
                "tickets",
                []
            )
        )
    )

    # -----------------------------------------------------
    # Maintenance
    # -----------------------------------------------------

    try:

        maintenance_df = (
            load_maintenance_log()
        )

        print(
            "Maintenance records:",
            len(maintenance_df)
        )

    except Exception as error:

        print()
        print(
            "Maintenance load failed:"
        )

        print(
            error
        )

        raise SystemExit(1)

    # -----------------------------------------------------
    # Context
    # -----------------------------------------------------

    print()
    print(
        "Building context indexes..."
    )

    indexes = build_context_indexes(
        data
    )

    # -----------------------------------------------------
    # First ticket
    # -----------------------------------------------------

    tickets = data.get(
        "tickets",
        []
    )

    if not tickets:

        print(
            "\nNo tickets available."
        )

        raise SystemExit(0)

    ticket = tickets[0]

    print()
    print("-" * 72)

    print(
        "Ticket:",
        ticket.get(
            "ticket_id"
        )
    )

    print(
        "Vehicle:",
        ticket.get(
            "vehicle"
        )
    )

    print(
        "Client:",
        ticket.get(
            "client"
        )
    )

    print(
        "Origin:",
        ticket.get(
            "origin_hub"
        )
    )

    print(
        "Destination:",
        ticket.get(
            "destination"
        )
    )

    print(
        "Distance:",
        ticket.get(
            "km_from_origin_hub"
        )
    )

    print("-" * 72)

    # -----------------------------------------------------
    # Select replacement
    # -----------------------------------------------------

    result = select_replacement(
        ticket,
        data,
        indexes
    )

    # -----------------------------------------------------
    # Result
    # -----------------------------------------------------

    print()
    print("RESULT")
    print("-" * 72)

    print(
        "Decision:",
        result.get(
            "decision"
        )
    )

    print(
        "Hub rule:",
        result.get(
            "hub_reason"
        )
    )

    print(
        "Eligible vehicles:",
        result.get(
            "eligible_count"
        )
    )

    print(
        "Rejected vehicles:",
        result.get(
            "rejected_count"
        )
    )

    # -----------------------------------------------------
    # Selected vehicle
    # -----------------------------------------------------

    print()
    print("SELECTED VEHICLE")
    print("-" * 72)

    selected = result.get(
        "selected_vehicle"
    )

    if selected:

        for key, value in selected.items():

            print(
                f"{key}: {value}"
            )

    else:

        print(
            "No eligible replacement vehicle."
        )

    # -----------------------------------------------------
    # Rejected vehicles
    # -----------------------------------------------------

    print()
    print("REJECTED VEHICLES")
    print("-" * 72)

    for item in result.get(
        "rejected_vehicles",
        []
    ):

        print(
            f"{item.get('vehicle')}: "
            f"{item.get('reason')}"
        )

    print()
    print("=" * 72)
    print(
        "Vehicle selector test complete."
    )
    print("=" * 72)