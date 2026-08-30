from datetime import datetime


# =========================================================
# MERIDIAN DISPATCH RULE CATALOG
# =========================================================

RULES = {
    "R001": {
        "name": "Delhi NCR winter BS6 restriction",
        "description": (
            "October to February, Delhi/NCR routes require BS6 vehicles."
        ),
        "source": "dispatcher_interview.txt:L14",
    },

    "R002": {
        "name": "Winter hill route engine heater",
        "description": (
            "November to February, hill routes require an engine heater."
        ),
        "source": "dispatcher_interview.txt:L18",
    },

    "R003": {
        "name": "Recent brake work blocks hill route",
        "description": (
            "A vehicle with brake work in the previous 30 days "
            "must not be sent to hill routes."
        ),
        "source": "dispatcher_interview.txt:L18",
    },

    "R004": {
        "name": "Origin hub replacement within 50 km",
        "description": (
            "Breakdowns within 50 km of origin are handled by "
            "the origin hub."
        ),
        "source": "dispatcher_interview.txt:L36",
    },

    "R005": {
        "name": "Overdue service grounds vehicle",
        "description": (
            "A vehicle more than 30 days past its service due date "
            "must not move."
        ),
        "source": "dispatcher_interview.txt:L38",
    },

    "R006": {
        "name": "Guddu temporary repair restriction",
        "description": (
            "A temporary Guddu repair requires permanent repair "
            "within 7 days and the vehicle remains in its home region."
        ),
        "source": "dispatcher_interview.txt:L42",
    },

    "R007": {
        "name": "Shakti operational SLA",
        "description": (
            "Shakti should be planned around a 36-hour operational expectation."
        ),
        "source": "dispatcher_interview.txt:L22",
    },

    "R008": {
        "name": "Vertex Ludhiana gate cutoff",
        "description": (
            "Vertex Ludhiana warehouse stops accepting after 18:00. "
            "Late arrival should be planned as next-morning delivery."
        ),
        "source": "dispatcher_interview.txt:L24",
    },

    "R009": {
        "name": "Apex vehicle rotation",
        "description": (
            "A vehicle with an issue on an Apex run should not be "
            "used on the immediately following Apex dispatch."
        ),
        "source": "dispatcher_interview.txt:L26",
    },

    "R010": {
        "name": "Orion newest vehicle",
        "description": (
            "Orion loads require the newest available vehicle, "
            "2020 or later."
        ),
        "source": "dispatcher_interview.txt:L28",
    },

    "R011": {
        "name": "Monsoon eastern-route padding",
        "description": (
            "July to September, routes east of Lucknow receive "
            "at least 20% additional travel time."
        ),
        "source": "dispatcher_interview.txt:L32",
    },

    "R012": {
        "name": "New driver night restriction",
        "description": (
            "Drivers with less than six months tenure do not drive "
            "solo at night."
        ),
        "source": "dispatcher_interview.txt:L46",
    },
}


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def get_month(date_value):
    """Return month number from a datetime/string."""

    if isinstance(date_value, datetime):
        return date_value.month

    try:
        return datetime.fromisoformat(
            str(date_value)
        ).month
    except (ValueError, TypeError):
        return None


def is_delhi_ncr_route(destination):
    """Check whether destination touches Delhi/NCR."""

    if not destination:
        return False

    destination = str(destination).lower()

    ncr_locations = [
        "delhi",
        "gurgaon",
        "gurugram",
        "faridabad",
        "noida",
    ]

    return any(
        location in destination
        for location in ncr_locations
    )


def is_hill_route(origin, destination):
    """Identify Rudrapur/Nainital-side hill routes."""

    origin = str(origin or "").lower()
    destination = str(destination or "").lower()

    hill_terms = [
        "rudrapur",
        "nainital",
    ]

    return any(
        term in origin or term in destination
        for term in hill_terms
    )


def is_east_of_lucknow(destination):
    """
    Conservative text-based check.

    We only classify locations explicitly known from the
    available route context. Unknown locations remain False.
    """

    if not destination:
        return False

    destination = str(destination).lower()

    eastern_locations = [
        "kanpur",
        "varanasi",
        "patna",
        "muzaffarpur",
        "bihar",
        "kolkata",
    ]

    return any(
        location in destination
        for location in eastern_locations
    )


# =========================================================
# INDIVIDUAL RULE EVALUATORS
# =========================================================

def check_delhi_winter(vehicle, destination, month):

    if month is None:
        return None

    if not is_delhi_ncr_route(destination):
        return None

    if month not in [10, 11, 12, 1, 2]:
        return None

    bs_stage = str(
        vehicle.get("bs_stage", "")
    ).upper()

    if bs_stage != "BS6":
        return {
            "rule_id": "R001",
            "passed": False,
            "decision": "REJECT",
            "reason": "Delhi/NCR winter route requires BS6.",
        }

    return {
        "rule_id": "R001",
        "passed": True,
        "decision": "ALLOW",
        "reason": "Vehicle is BS6 for Delhi/NCR winter route.",
    }


def check_hill_route(vehicle, origin, destination, month):

    if month is None:
        return None

    if not is_hill_route(origin, destination):
        return None

    # November to February
    if month not in [11, 12, 1, 2]:
        return None

    results = []

    heater = str(
        vehicle.get("engine_heater", "")
    ).lower()

    if heater not in ["yes", "true", "1"]:
        results.append({
            "rule_id": "R002",
            "passed": False,
            "decision": "REJECT",
            "reason": "Hill route requires engine heater in winter.",
        })

    return results


def check_vehicle_basic(vehicle):

    if not vehicle:
        return [{
            "rule_id": "R005",
            "passed": False,
            "decision": "REJECT",
            "reason": "Vehicle record not found.",
        }]

    status = str(
        vehicle.get("status", "")
    ).lower()

    if status not in ["active", "available"]:
        return [{
            "rule_id": "R005",
            "passed": False,
            "decision": "REJECT",
            "reason": "Vehicle is not active/available.",
        }]

    return []


def check_origin_hub(km_from_origin):

    if km_from_origin is None:
        return None

    try:
        km = float(km_from_origin)
    except (ValueError, TypeError):
        return None

    if km <= 50:
        return {
            "rule_id": "R004",
            "passed": True,
            "decision": "ORIGIN_HUB",
            "reason": (
                f"Breakdown is {km:g} km from origin; "
                "origin hub must provide replacement."
            ),
        }

    return {
        "rule_id": "R004",
        "passed": True,
        "decision": "NEAREST_ELIGIBLE_HUB",
        "reason": (
            f"Breakdown is {km:g} km from origin; "
            "nearest eligible hub may be considered."
        ),
    }


def check_client_rules(ticket, vehicle):

    client = str(
        ticket.get("client", "")
    ).lower()

    results = []

    if client == "shakti cement":
        results.append({
            "rule_id": "R007",
            "passed": True,
            "decision": "36H_OPERATIONAL_TARGET",
            "reason": (
                "Shakti should be planned around the 36-hour "
                "operational expectation."
            ),
        })

    if client == "orion pharma":

        try:
            year = int(vehicle.get("year", 0))
        except (ValueError, TypeError):
            year = 0

        if year < 2020:
            results.append({
                "rule_id": "R010",
                "passed": False,
                "decision": "REJECT",
                "reason": (
                    "Orion requires a vehicle from 2020 or later."
                ),
            })
        else:
            results.append({
                "rule_id": "R010",
                "passed": True,
                "decision": "ALLOW",
                "reason": (
                    "Vehicle meets Orion's 2020+ requirement."
                ),
            })

    return results


# =========================================================
# MAIN RULE ENGINE
# =========================================================

def evaluate_ticket(ticket, context):

    vehicle = context.get("vehicle") or {}

    results = []

    month = get_month(
        ticket.get("created_at")
    )

    # Basic vehicle checks
    results.extend(
        check_vehicle_basic(vehicle)
    )

    # Delhi/NCR winter
    result = check_delhi_winter(
        vehicle,
        ticket.get("destination"),
        month,
    )

    if result:
        results.append(result)

    # Hill route
    hill_results = check_hill_route(
        vehicle,
        ticket.get("origin_hub"),
        ticket.get("destination"),
        month,
    )

    if hill_results:
        if isinstance(hill_results, list):
            results.extend(hill_results)
        else:
            results.append(hill_results)

    # Origin hub rule
    result = check_origin_hub(
        ticket.get("km_from_origin_hub")
    )

    if result:
        results.append(result)

    # Client-specific rules
    results.extend(
        check_client_rules(
            ticket,
            vehicle
        )
    )

    # Final decision
    rejected = any(
        r["passed"] is False
        for r in results
    )

    final_decision = (
        "REJECT"
        if rejected
        else "ELIGIBLE_FOR_NEXT_STAGE"
    )

    return {
        "ticket_id": ticket.get("ticket_id"),
        "final_decision": final_decision,
        "rules": results,
    }


# =========================================================
# TEST
# =========================================================

if __name__ == "__main__":

    sample_ticket = {
        "ticket_id": "TEST-001",
        "created_at": "2026-02-21T04:00:00",
        "vehicle": "HR16SP9238",
        "origin_hub": "Gurgaon",
        "km_from_origin_hub": 47,
        "destination": "Delhi",
        "client": "Shakti Cement",
    }

    sample_context = {
        "vehicle": {
            "bs_stage": "BS6",
            "engine_heater": "Yes",
            "year": 2023,
            "status": "Active",
        }
    }

    result = evaluate_ticket(
        sample_ticket,
        sample_context
    )

    print("\n=== RULE ENGINE TEST ===")
    print(result)