from pathlib import Path
import sys
import json
from datetime import datetime


# =========================================================
# IMPORT PATH
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

sys.path.append(
    str(Path(__file__).resolve().parent)
)


# =========================================================
# PROJECT MODULES
# =========================================================

from ingestion import load_all_data
from normalization import normalize_ticket

from context import (
    build_context_indexes,
    build_ticket_context,
)

from rules import evaluate_ticket

from vehicle_selector import (
    select_replacement
)


# =========================================================
# PATHS
# =========================================================

OUTPUT_DIR = BASE_DIR / "outputs"
AUDIT_DIR = BASE_DIR / "audit"


WORK_ORDERS_FILE = (
    OUTPUT_DIR / "work_orders.jsonl"
)

PENDING_FILE = (
    OUTPUT_DIR / "comms_pending.jsonl"
)

QUARANTINE_FILE = (
    OUTPUT_DIR / "quarantine.jsonl"
)

SENT_FILE = (
    OUTPUT_DIR / "comms_sent.jsonl"
)

AUDIT_FILE = (
    AUDIT_DIR / "audit.jsonl"
)

# ---------------------------------------------------------
# NEW:
# Persistent ticket state
# ---------------------------------------------------------

STATE_FILE = (
    OUTPUT_DIR / "ticket_state.jsonl"
)


# =========================================================
# DIRECTORY SETUP
# =========================================================

def setup_directories():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    AUDIT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


# =========================================================
# JSONL HELPERS
# =========================================================

def read_jsonl(path):

    if not path.exists():
        return []

    records = []

    try:

        with open(
            path,
            "r",
            encoding="utf-8"
        ) as file:

            for line in file:

                line = line.strip()

                if not line:
                    continue

                try:

                    records.append(
                        json.loads(line)
                    )

                except json.JSONDecodeError:

                    # Ignore malformed line instead
                    # of crashing the whole pipeline.
                    continue

    except OSError:

        return []

    return records


def append_jsonl(
    path,
    record
):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        path,
        "a",
        encoding="utf-8"
    ) as file:

        file.write(
            json.dumps(
                record,
                ensure_ascii=False,
                default=str
            )
            + "\n"
        )


def write_jsonl(
    path,
    records
):

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        path,
        "w",
        encoding="utf-8"
    ) as file:

        for record in records:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                    default=str
                )
                + "\n"
            )


# =========================================================
# SAFE TICKET ID
# =========================================================

def get_ticket_id(record):

    if not isinstance(
        record,
        dict
    ):
        return ""

    return str(
        record.get(
            "ticket_id",
            ""
        )
    ).strip()


# =========================================================
# AUDIT
# =========================================================

def audit(
    ticket_id,
    step,
    status,
    details=None
):

    """
    Deterministic audit event.

    Same:

        ticket_id
        + step
        + status
        + details

    will not be written twice.

    This makes full pipeline re-runs
    audit-safe.
    """

    record = {

        "ticket_id":
            ticket_id,

        "step":
            step,

        "status":
            status,

        "details":
            details or {},
    }


    existing_records = read_jsonl(
        AUDIT_FILE
    )


    event_key = (

        str(
            ticket_id or ""
        ),

        str(
            step or ""
        ),

        str(
            status or ""
        ),

        json.dumps(
            details or {},
            sort_keys=True,
            default=str
        ),
    )


    for old_record in existing_records:

        old_key = (

            str(
                old_record.get(
                    "ticket_id",
                    ""
                )
            ),

            str(
                old_record.get(
                    "step",
                    ""
                )
            ),

            str(
                old_record.get(
                    "status",
                    ""
                )
            ),

            json.dumps(
                old_record.get(
                    "details",
                    {}
                ),
                sort_keys=True,
                default=str
            ),
        )


        if old_key == event_key:

            return False


    append_jsonl(
        AUDIT_FILE,
        record
    )

    return True


# =========================================================
# EXISTING OUTPUT STATE
# =========================================================

def get_existing_ids(path):

    records = read_jsonl(
        path
    )

    result = set()


    for record in records:

        ticket_id = get_ticket_id(
            record
        )

        if ticket_id:

            result.add(
                ticket_id
            )


    return result


def get_existing_work_orders():

    return get_existing_ids(
        WORK_ORDERS_FILE
    )


def get_existing_pending():

    return get_existing_ids(
        PENDING_FILE
    )


def get_existing_sent():

    return get_existing_ids(
        SENT_FILE
    )


def get_existing_quarantine():

    return get_existing_ids(
        QUARANTINE_FILE
    )


# =========================================================
# PERSISTENT TICKET STATE
# =========================================================

def get_ticket_states():

    """
    Returns the latest known state for every ticket.

    Example:

        {
            "TKT-001": "PROCESSED",
            "TKT-002": "REJECTED",
            "TKT-003": "QUARANTINED"
        }
    """

    states = {}


    records = read_jsonl(
        STATE_FILE
    )


    for record in records:

        ticket_id = get_ticket_id(
            record
        )

        status = str(
            record.get(
                "status",
                ""
            )
        ).strip()


        if ticket_id and status:

            states[
                ticket_id
            ] = status


    return states


def save_ticket_state(
    ticket_id,
    status,
    details=None
):

    """
    Persist terminal/operational state.

    Existing state is never overwritten.
    """

    ticket_id = str(
        ticket_id or ""
    ).strip()


    if not ticket_id:

        return False


    states = get_ticket_states()


    if ticket_id in states:

        return False


    append_jsonl(

        STATE_FILE,

        {

            "ticket_id":
                ticket_id,

            "status":
                status,

            "details":
                details or {},

            "updated_at":
                datetime.utcnow().isoformat(),
        }
    )


    return True


# =========================================================
# BACKFILL OLD OUTPUTS
# =========================================================

def backfill_existing_state():

    """
    Migrates old output files into the new
    persistent ticket_state.jsonl.

    This is important because the project already
    contains work orders/quarantine/sent messages
    created before ticket_state.jsonl existed.
    """

    states = get_ticket_states()


    existing_work_orders = (
        get_existing_work_orders()
    )

    existing_quarantine = (
        get_existing_quarantine()
    )

    existing_sent = (
        get_existing_sent()
    )

    existing_pending = (
        get_existing_pending()
    )


    # -----------------------------------------------------
    # Existing work orders
    # -----------------------------------------------------

    for ticket_id in existing_work_orders:

        if ticket_id not in states:

            append_jsonl(

                STATE_FILE,

                {

                    "ticket_id":
                        ticket_id,

                    "status":
                        "PROCESSED",

                    "details":
                        {
                            "source":
                                "existing_work_order"
                        },

                    "updated_at":
                        datetime.utcnow().isoformat(),
                }
            )


            states[
                ticket_id
            ] = "PROCESSED"


    # -----------------------------------------------------
    # Existing quarantine
    # -----------------------------------------------------

    for ticket_id in existing_quarantine:

        if ticket_id not in states:

            append_jsonl(

                STATE_FILE,

                {

                    "ticket_id":
                        ticket_id,

                    "status":
                        "QUARANTINED",

                    "details":
                        {
                            "source":
                                "existing_quarantine"
                        },

                    "updated_at":
                        datetime.utcnow().isoformat(),
                }
            )


            states[
                ticket_id
            ] = "QUARANTINED"


    # -----------------------------------------------------
    # Existing sent communications
    # -----------------------------------------------------

    for ticket_id in existing_sent:

        if ticket_id not in states:

            append_jsonl(

                STATE_FILE,

                {

                    "ticket_id":
                        ticket_id,

                    "status":
                        "PROCESSED",

                    "details":
                        {
                            "source":
                                "existing_sent_communication"
                        },

                    "updated_at":
                        datetime.utcnow().isoformat(),
                }
            )


            states[
                ticket_id
            ] = "PROCESSED"


    # -----------------------------------------------------
    # Existing pending approvals
    # -----------------------------------------------------

    for ticket_id in existing_pending:

        if ticket_id not in states:

            append_jsonl(

                STATE_FILE,

                {

                    "ticket_id":
                        ticket_id,

                    "status":
                        "PENDING_APPROVAL",

                    "details":
                        {
                            "source":
                                "existing_pending_communication"
                        },

                    "updated_at":
                        datetime.utcnow().isoformat(),
                }
            )


            states[
                ticket_id
            ] = "PENDING_APPROVAL"


    return states


# =========================================================
# VALIDATION
# =========================================================

REQUIRED_FIELDS = [

    "ticket_id",

    "created_at",

    "vehicle",

    "origin_hub",

    "destination",

    "issue",

    "severity",

    "client",
]


def validate_ticket(ticket):

    errors = []


    if not isinstance(
        ticket,
        dict
    ):

        return {

            "valid":
                False,

            "errors":
                [
                    "Ticket must be an object."
                ],
        }


    # -----------------------------------------------------
    # Required fields
    # -----------------------------------------------------

    for field in REQUIRED_FIELDS:

        value = ticket.get(
            field
        )


        if value is None:

            errors.append(
                f"Missing field: {field}"
            )


        elif str(
            value
        ).strip() == "":

            errors.append(
                f"Empty field: {field}"
            )


    # -----------------------------------------------------
    # Date
    # -----------------------------------------------------

    try:

        datetime.fromisoformat(

            str(
                ticket.get(
                    "created_at"
                )
            )
        )

    except (
        ValueError,
        TypeError
    ):

        errors.append(
            "Invalid created_at"
        )


    # -----------------------------------------------------
    # Vehicle
    # -----------------------------------------------------

    vehicle = str(

        ticket.get(
            "vehicle",
            ""
        )
    )


    if "?" in vehicle:

        errors.append(
            "Invalid vehicle registration"
        )


    # -----------------------------------------------------
    # Distance
    # -----------------------------------------------------

    distance = ticket.get(
        "km_from_origin_hub"
    )


    if distance is None:

        errors.append(
            "Missing km_from_origin_hub"
        )

    else:

        try:

            value = float(
                distance
            )


            if value < 0:

                errors.append(
                    "Invalid km_from_origin_hub"
                )


        except (
            ValueError,
            TypeError
        ):

            errors.append(
                "Invalid km_from_origin_hub"
            )


    return {

        "valid":
            len(errors) == 0,

        "errors":
            errors,
    }


# =========================================================
# DEDUPLICATION
# =========================================================

def deduplicate_tickets(
    tickets
):

    unique = []

    duplicates = []

    seen = set()


    for ticket in tickets:

        if not isinstance(
            ticket,
            dict
        ):
            continue


        ticket_id = get_ticket_id(
            ticket
        )


        if not ticket_id:

            continue


        if ticket_id in seen:

            duplicates.append(
                ticket_id
            )

            continue


        seen.add(
            ticket_id
        )

        unique.append(
            ticket
        )


    return (
        unique,
        duplicates
    )


# =========================================================
# WORK ORDER
# =========================================================

def create_work_order(
    ticket,
    rule_result,
    selection_result
):

    selected = selection_result.get(
        "selected_vehicle"
    )


    if not selected:

        return None


    ticket_id = get_ticket_id(
        ticket
    )


    # -----------------------------------------------------
    # Decision evidence
    # -----------------------------------------------------

    decision_evidence = {

        "decision":
            selection_result.get(
                "decision"
            ),

        "hub_reason":
            selection_result.get(
                "hub_reason"
            ),

        "eligible_count":
            selection_result.get(
                "eligible_count",
                0
            ),

        "rejected_count":
            selection_result.get(
                "rejected_count",
                0
            ),

        "selected_vehicle":
            selected,

        "rejected_vehicles":
            selection_result.get(
                "rejected_vehicles",
                []
            ),

        "eligible_vehicles":
            selection_result.get(
                "eligible_vehicles",
                []
            ),
    }


    return {

        "work_order_id":
            f"WO-{ticket_id}",

        "ticket_id":
            ticket_id,

        "created_at":
            datetime.utcnow().isoformat(),

        "breakdown": {

            "vehicle":
                ticket.get(
                    "vehicle"
                ),

            "driver_id":
                ticket.get(
                    "driver_id"
                ),

            "origin_hub":
                ticket.get(
                    "origin_hub"
                ),

            "destination":
                ticket.get(
                    "destination"
                ),

            "issue":
                ticket.get(
                    "issue"
                ),

            "severity":
                ticket.get(
                    "severity"
                ),

            "client":
                ticket.get(
                    "client"
                ),
        },

        "replacement":
            selected,

        "rule_decision":
            rule_result,

        "selection_decision": {

            "decision":
                selection_result.get(
                    "decision"
                ),

            "hub_reason":
                selection_result.get(
                    "hub_reason"
                ),

            "eligible_count":
                selection_result.get(
                    "eligible_count",
                    0
                ),

            "rejected_count":
                selection_result.get(
                    "rejected_count",
                    0
                ),
        },

        "decision_evidence":
            decision_evidence,

        "status":
            "PENDING_APPROVAL",
    }


# =========================================================
# COMMUNICATION
# =========================================================

def create_communication(
    ticket,
    selected_vehicle,
    work_order_id
):

    return {

        "work_order_id":
            work_order_id,

        "ticket_id":
            get_ticket_id(
                ticket
            ),

        "client":
            ticket.get(
                "client"
            ),

        "destination":
            ticket.get(
                "destination"
            ),

        "message": (

            f"Dear "
            f"{ticket.get('client')}, "

            f"the replacement vehicle "

            f"{selected_vehicle.get('vehicle')} "

            f"has been allocated for breakdown "

            f"ticket "

            f"{get_ticket_id(ticket)} "

            f"and is being coordinated for "

            f"{ticket.get('destination')}."
        ),

        "approval_status":
            "PENDING",

        "sent":
            False,
    }


# =========================================================
# PROCESS ONE TICKET
# =========================================================

def process_ticket(
    ticket,
    data,
    indexes
):

    if not isinstance(
        ticket,
        dict
    ):

        return {

            "status":
                "QUARANTINED",

            "ticket_id":
                None,

            "errors":
                [
                    "Ticket is not a valid object."
                ],
        }


    ticket_id = get_ticket_id(
        ticket
    )


    # -----------------------------------------------------
    # Normalize
    # -----------------------------------------------------

    try:

        ticket = normalize_ticket(
            ticket
        )

    except Exception as exc:

        audit(

            ticket_id,

            "NORMALIZATION",

            "FAILED",

            {
                "error":
                    str(exc)
            }
        )


        return {

            "status":
                "QUARANTINED",

            "ticket_id":
                ticket_id,

            "errors":
                [
                    "Ticket normalization failed."
                ],
        }


    # -----------------------------------------------------
    # Validate
    # -----------------------------------------------------

    validation = validate_ticket(
        ticket
    )


    if not validation[
        "valid"
    ]:

        audit(

            ticket_id,

            "VALIDATION",

            "FAILED",

            {
                "errors":
                    validation[
                        "errors"
                    ]
            }
        )


        return {

            "status":
                "QUARANTINED",

            "ticket_id":
                ticket_id,

            "errors":
                validation[
                    "errors"
                ],
        }


    audit(

        ticket_id,

        "VALIDATION",

        "PASSED"
    )


    # -----------------------------------------------------
    # Context
    # -----------------------------------------------------

    try:

        context = build_ticket_context(
            ticket,
            indexes
        )

    except Exception as exc:

        audit(

            ticket_id,

            "CONTEXT",

            "FAILED",

            {
                "error":
                    str(exc)
            }
        )


        return {

            "status":
                "QUARANTINED",

            "ticket_id":
                ticket_id,

            "reason":
                "Context resolution failed.",
        }


    audit(

        ticket_id,

        "CONTEXT",

        "ENRICHED"
    )


    # -----------------------------------------------------
    # Vehicle existence
    # -----------------------------------------------------

    if context.get(
        "vehicle"
    ) is None:

        audit(

            ticket_id,

            "CONTEXT",

            "FAILED",

            {
                "reason":
                    "Vehicle not found"
            }
        )


        return {

            "status":
                "QUARANTINED",

            "ticket_id":
                ticket_id,

            "reason":
                "Vehicle not found",
        }


    # -----------------------------------------------------
    # Rule engine
    # -----------------------------------------------------

    try:

        rule_result = evaluate_ticket(

            ticket,

            context
        )

    except Exception as exc:

        audit(

            ticket_id,

            "RULE_ENGINE",

            "FAILED",

            {
                "error":
                    str(exc)
            }
        )


        return {

            "status":
                "QUARANTINED",

            "ticket_id":
                ticket_id,

            "reason":
                "Rule evaluation failed.",
        }


    audit(

        ticket_id,

        "RULE_ENGINE",

        rule_result.get(
            "final_decision"
        ),

        rule_result
    )


    # -----------------------------------------------------
    # Rule rejection
    # -----------------------------------------------------

    if (

        rule_result.get(
            "final_decision"
        )

        ==

        "REJECT"
    ):

        return {

            "status":
                "REJECTED",

            "ticket_id":
                ticket_id,

            "rule_result":
                rule_result,
        }


    # -----------------------------------------------------
    # Vehicle selection
    # -----------------------------------------------------

    try:

        selection = select_replacement(

            ticket,

            data,

            indexes
        )

    except Exception as exc:

        audit(

            ticket_id,

            "VEHICLE_SELECTION",

            "FAILED",

            {
                "error":
                    str(exc)
            }
        )


        return {

            "status":
                "QUARANTINED",

            "ticket_id":
                ticket_id,

            "reason":
                "Vehicle selection failed.",
        }


    audit(

        ticket_id,

        "VEHICLE_SELECTION",

        selection.get(
            "decision"
        ),

        {

            "selected_vehicle":
                selection.get(
                    "selected_vehicle"
                ),

            "hub_reason":
                selection.get(
                    "hub_reason"
                ),

            "eligible_count":
                selection.get(
                    "eligible_count",
                    0
                ),

            "rejected_count":
                selection.get(
                    "rejected_count",
                    0
                ),
        }
    )


    # -----------------------------------------------------
    # No replacement
    # -----------------------------------------------------

    if (

        selection.get(
            "decision"
        )

        !=

        "VEHICLE_SELECTED"
    ):

        return {

            "status":
                "NO_REPLACEMENT",

            "ticket_id":
                ticket_id,

            "selection":
                selection,
        }


    # -----------------------------------------------------
    # Work order
    # -----------------------------------------------------

    work_order = create_work_order(

        ticket,

        rule_result,

        selection
    )


    if not work_order:

        return {

            "status":
                "NO_REPLACEMENT",

            "ticket_id":
                ticket_id,

            "selection":
                selection,
        }


    # -----------------------------------------------------
    # Communication
    # -----------------------------------------------------

    communication = create_communication(

        ticket,

        selection[
            "selected_vehicle"
        ],

        work_order[
            "work_order_id"
        ]
    )


    return {

        "status":
            "PROCESSED",

        "ticket_id":
            ticket_id,

        "work_order":
            work_order,

        "communication":
            communication,
    }


# =========================================================
# MAIN PIPELINE
# =========================================================

def run_pipeline():

    setup_directories()


    print()
    print("=" * 60)
    print(
        "        MERIDIAN BREAKDOWN AUTOMATION"
    )
    print("=" * 60)


    # =====================================================
    # 1. LOAD DATA
    # =====================================================

    print()
    print(
        "[1] Loading data..."
    )


    try:

        data = load_all_data()

    except Exception as exc:

        print(
            "ERROR: Data loading failed."
        )

        print(
            str(exc)
        )

        return


    if not isinstance(
        data,
        dict
    ):

        print(
            "ERROR: Invalid data structure."
        )

        return


    tickets = data.get(
        "tickets",
        []
    )


    if not isinstance(
        tickets,
        list
    ):

        tickets = []


    print(
        f"Input tickets: {len(tickets)}"
    )


    # =====================================================
    # 2. CONTEXT
    # =====================================================

    print()
    print(
        "[2] Building context indexes..."
    )


    try:

        indexes = build_context_indexes(
            data
        )

    except Exception as exc:

        print(
            "ERROR: Context index creation failed."
        )

        print(
            str(exc)
        )

        return


    # =====================================================
    # 3. DEDUPLICATION
    # =====================================================

    print()
    print(
        "[3] Deduplicating..."
    )


    unique_tickets, duplicates = (
        deduplicate_tickets(
            tickets
        )
    )


    print(
        f"Unique tickets: "
        f"{len(unique_tickets)}"
    )


    print(
        f"Duplicates: "
        f"{len(duplicates)}"
    )


    # =====================================================
    # 4. EXISTING STATE
    # =====================================================

    print()
    print(
        "[4] Loading persistent state..."
    )


    existing_work_orders = (
        get_existing_work_orders()
    )


    existing_pending = (
        get_existing_pending()
    )


    existing_sent = (
        get_existing_sent()
    )


    existing_quarantine = (
        get_existing_quarantine()
    )


    # -----------------------------------------------------
    # Backfill old outputs into ticket_state.jsonl
    # -----------------------------------------------------

    ticket_states = (
        backfill_existing_state()
    )


    print(
        f"Known ticket states: "
        f"{len(ticket_states)}"
    )


    # =====================================================
    # 5. COUNTERS
    # =====================================================

    quarantine = []

    processed_count = 0

    skipped_count = 0

    quarantined_count = 0

    rejected_count = 0

    no_replacement_count = 0


    # =====================================================
    # 6. PROCESS
    # =====================================================

    print()
    print(
        "[5] Processing tickets..."
    )


    for ticket in unique_tickets:

        ticket_id = get_ticket_id(
            ticket
        )


        if not ticket_id:

            continue


        # =================================================
        # EXACTLY-ONCE CHECK
        # =================================================

        already_processed = (

            ticket_id
            in existing_work_orders

            or

            ticket_id
            in existing_pending

            or

            ticket_id
            in existing_sent

            or

            ticket_id
            in existing_quarantine

            or

            ticket_id
            in ticket_states
        )


        if already_processed:

            print(

                f"  SKIP {ticket_id} "
                f"(already processed)"
            )


            audit(

                ticket_id,

                "IDEMPOTENCY",

                "SKIPPED"
            )


            skipped_count += 1

            continue


        # =================================================
        # PROCESS
        # =================================================

        try:

            result = process_ticket(

                ticket,

                data,

                indexes
            )

        except Exception as exc:

            # Last-resort protection:
            # one bad ticket must not crash
            # the complete unattended pipeline.

            print(

                f"  HOLD {ticket_id} "
                f"(unexpected processing error)"
            )


            audit(

                ticket_id,

                "PIPELINE",

                "FAILED",

                {
                    "error":
                        str(exc)
                }
            )


            result = {

                "status":
                    "QUARANTINED",

                "ticket_id":
                    ticket_id,

                "reason":
                    "Unexpected processing error.",
            }


        status = result.get(
            "status"
        )


        # =================================================
        # PROCESSED
        # =================================================

        if status == "PROCESSED":

            work_order = result[
                "work_order"
            ]


            communication = result[
                "communication"
            ]


            # -------------------------------------------------
            # Work order exactly once
            # -------------------------------------------------

            if (

                ticket_id

                not in

                existing_work_orders
            ):

                append_jsonl(

                    WORK_ORDERS_FILE,

                    work_order
                )


                existing_work_orders.add(
                    ticket_id
                )


            # -------------------------------------------------
            # Communication exactly once
            # -------------------------------------------------

            if (

                ticket_id

                not in

                existing_pending

                and

                ticket_id

                not in

                existing_sent
            ):

                append_jsonl(

                    PENDING_FILE,

                    communication
                )


                existing_pending.add(
                    ticket_id
                )


            # -------------------------------------------------
            # Persistent state
            # -------------------------------------------------

            if ticket_id not in ticket_states:

                save_ticket_state(

                    ticket_id,

                    "PROCESSED",

                    {

                        "work_order_id":
                            work_order[
                                "work_order_id"
                            ]
                    }
                )


                ticket_states[
                    ticket_id
                ] = "PROCESSED"


            processed_count += 1


            # -------------------------------------------------
            # Audit
            # -------------------------------------------------

            audit(

                ticket_id,

                "WORK_ORDER",

                "CREATED",

                {

                    "work_order_id":
                        work_order[
                            "work_order_id"
                        ]
                }
            )


            audit(

                ticket_id,

                "COMMUNICATION",

                "PENDING_APPROVAL"
            )


            print(

                f"  OK   {ticket_id}"
            )


        # =================================================
        # QUARANTINED
        # =================================================

        elif status == "QUARANTINED":

            quarantine.append(
                result
            )


            quarantined_count += 1


            print(

                f"  HOLD {ticket_id}"
            )


        # =================================================
        # REJECTED
        # =================================================

        elif status == "REJECTED":

            rejected_count += 1


            if ticket_id not in ticket_states:

                save_ticket_state(

                    ticket_id,

                    "REJECTED",

                    {

                        "rule_result":
                            result.get(
                                "rule_result"
                            )
                    }
                )


                ticket_states[
                    ticket_id
                ] = "REJECTED"


            audit(

                ticket_id,

                "DECISION",

                "REJECTED"
            )


            print(

                f"  REJECT {ticket_id}"
            )


        # =================================================
        # NO REPLACEMENT
        # =================================================

        elif status == "NO_REPLACEMENT":

            no_replacement_count += 1


            if ticket_id not in ticket_states:

                save_ticket_state(

                    ticket_id,

                    "NO_REPLACEMENT",

                    {

                        "selection":
                            result.get(
                                "selection"
                            )
                    }
                )


                ticket_states[
                    ticket_id
                ] = "NO_REPLACEMENT"


            audit(

                ticket_id,

                "VEHICLE_SELECTION",

                "NO_REPLACEMENT"
            )


            print(

                f"  NO VEHICLE {ticket_id}"
            )


    # =====================================================
    # 7. WRITE QUARANTINE
    # =====================================================

    if quarantine:

        existing_quarantine_records = (
            read_jsonl(
                QUARANTINE_FILE
            )
        )


        existing_quarantine_ids = {

            get_ticket_id(
                item
            )

            for item
            in existing_quarantine_records

            if get_ticket_id(
                item
            )
        }


        for item in quarantine:

            item_id = get_ticket_id(
                item
            )


            if not item_id:

                continue


            # -------------------------------------------------
            # Save quarantine record exactly once
            # -------------------------------------------------

            if (
                item_id
                not in
                existing_quarantine_ids
            ):

                existing_quarantine_records.append(
                    item
                )

                existing_quarantine_ids.add(
                    item_id
                )


            # -------------------------------------------------
            # Save persistent state
            # -------------------------------------------------

            if item_id not in ticket_states:

                save_ticket_state(

                    item_id,

                    "QUARANTINED",

                    {

                        "errors":
                            item.get(
                                "errors",
                                []
                            ),

                        "reason":
                            item.get(
                                "reason"
                            )
                    }
                )


                ticket_states[
                    item_id
                ] = "QUARANTINED"


        write_jsonl(

            QUARANTINE_FILE,

            existing_quarantine_records
        )


    # =====================================================
    # 8. DUPLICATE AUDIT
    # =====================================================

    for duplicate_id in duplicates:

        audit(

            duplicate_id,

            "DEDUPLICATION",

            "DUPLICATE_SKIPPED"
        )


    # =====================================================
    # 9. SUMMARY
    # =====================================================

    print()
    print("=" * 60)
    print(
        "              PIPELINE COMPLETE"
    )
    print("=" * 60)


    print()


    print(
        f"Input tickets       : "
        f"{len(tickets)}"
    )


    print(
        f"Unique tickets      : "
        f"{len(unique_tickets)}"
    )


    print(
        f"Duplicates          : "
        f"{len(duplicates)}"
    )


    print(
        f"New work orders     : "
        f"{processed_count}"
    )


    print(
        f"Skipped existing    : "
        f"{skipped_count}"
    )


    print(
        f"Quarantined         : "
        f"{quarantined_count}"
    )


    print(
        f"Rule rejected       : "
        f"{rejected_count}"
    )


    print(
        f"No replacement      : "
        f"{no_replacement_count}"
    )


    print()


    print(
        "Persistent state:"
    )


    print(
        f"  {STATE_FILE}"
    )


    print()


    print(
        "Output files:"
    )


    print(
        f"  {WORK_ORDERS_FILE}"
    )


    print(
        f"  {PENDING_FILE}"
    )


    print(
        f"  {QUARANTINE_FILE}"
    )


    print(
        f"  {AUDIT_FILE}"
    )


    print()


    print(
        "Pipeline finished successfully."
    )


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    run_pipeline()