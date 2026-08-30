from pathlib import Path
import sys
import json
from datetime import datetime

sys.path.append(
    str(Path(__file__).resolve().parent)
)

from ingestion import load_all_data
from normalization import normalize_ticket
from context import (
    build_context_indexes,
    build_ticket_context,
)
from rules import evaluate_ticket
from vehicle_selector import select_replacement


# =========================================================
# PATHS
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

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
# JSONL
# =========================================================

def read_jsonl(path):

    if not path.exists():
        return []

    records = []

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
                continue

    return records


def append_jsonl(path, record):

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


def write_jsonl(path, records):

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
# AUDIT
# =========================================================

def audit(
    ticket_id,
    step,
    status,
    details=None
):
    """
    Create a deterministic audit event.

    The same ticket + step + status + details
    will not be written again.

    This prevents audit duplication when the
    pipeline is executed repeatedly.
    """

    record = {
        "ticket_id": ticket_id,
        "step": step,
        "status": status,
        "details": details or {},
    }

    # -----------------------------------------------------
    # Read existing audit records
    # -----------------------------------------------------

    existing_records = read_jsonl(
        AUDIT_FILE
    )

    # -----------------------------------------------------
    # Build deterministic event identity
    # -----------------------------------------------------

    event_key = (
        str(ticket_id or ""),
        str(step or ""),
        str(status or ""),
        json.dumps(
            details or {},
            sort_keys=True,
            default=str
        ),
    )

    # -----------------------------------------------------
    # Check whether exact event already exists
    # -----------------------------------------------------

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

            # Already recorded
            return False

    # -----------------------------------------------------
    # Write new audit event
    # -----------------------------------------------------

    append_jsonl(
        AUDIT_FILE,
        record
    )

    return True

# =========================================================
# EXISTING STATE
# =========================================================

def get_existing_ids(path):

    records = read_jsonl(path)

    return {
        record.get("ticket_id")
        for record in records
        if record.get("ticket_id")
    }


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

    for field in REQUIRED_FIELDS:

        value = ticket.get(field)

        if value is None:

            errors.append(
                f"Missing field: {field}"
            )

        elif str(value).strip() == "":

            errors.append(
                f"Empty field: {field}"
            )

    # Date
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

    # Vehicle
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

    # Distance
    distance = ticket.get(
        "km_from_origin_hub"
    )

    if distance is None:

        errors.append(
            "Missing km_from_origin_hub"
        )

    else:

        try:

            float(distance)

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

def deduplicate_tickets(tickets):

    unique = []
    duplicates = []

    seen = set()

    for ticket in tickets:

        ticket_id = ticket.get(
            "ticket_id"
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

    return unique, duplicates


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

    ticket_id = ticket.get(
        "ticket_id"
    )

    return {

        "work_order_id":
            f"WO-{ticket_id}",

        "ticket_id":
            ticket_id,

        "created_at":
            datetime.utcnow().isoformat(),

        "breakdown": {

            "vehicle":
                ticket.get("vehicle"),

            "driver_id":
                ticket.get("driver_id"),

            "origin_hub":
                ticket.get("origin_hub"),

            "destination":
                ticket.get("destination"),

            "issue":
                ticket.get("issue"),

            "severity":
                ticket.get("severity"),

            "client":
                ticket.get("client"),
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
        },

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
            ticket.get("ticket_id"),

        "client":
            ticket.get("client"),

        "destination":
            ticket.get("destination"),

        "message": (
            f"Dear {ticket.get('client')}, "
            f"the replacement vehicle "
            f"{selected_vehicle.get('vehicle')} "
            f"has been allocated for breakdown "
            f"ticket {ticket.get('ticket_id')} "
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

    ticket_id = ticket.get(
        "ticket_id"
    )

    # -----------------------------------------------------
    # Normalize
    # -----------------------------------------------------

    ticket = normalize_ticket(
        ticket
    )

    # -----------------------------------------------------
    # Validate
    # -----------------------------------------------------

    validation = validate_ticket(
        ticket
    )

    if not validation["valid"]:

        audit(
            ticket_id,
            "VALIDATION",
            "FAILED",
            {
                "errors":
                    validation["errors"]
            }
        )

        return {
            "status":
                "QUARANTINED",

            "ticket_id":
                ticket_id,

            "errors":
                validation["errors"],
        }

    audit(
        ticket_id,
        "VALIDATION",
        "PASSED"
    )

    # -----------------------------------------------------
    # Context
    # -----------------------------------------------------

    context = build_ticket_context(
        ticket,
        indexes
    )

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
                "Vehicle not found"
        }

    # -----------------------------------------------------
    # Rules
    # -----------------------------------------------------

    rule_result = evaluate_ticket(
        ticket,
        context
    )

    audit(
        ticket_id,
        "RULE_ENGINE",
        rule_result.get(
            "final_decision"
        ),
        rule_result
    )

    if (
        rule_result.get(
            "final_decision"
        )
        == "REJECT"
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

    selection = select_replacement(
        ticket,
        data,
        indexes
    )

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
                )
        }
    )

    if (
        selection.get(
            "decision"
        )
        != "VEHICLE_SELECTED"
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
    print("        MERIDIAN BREAKDOWN AUTOMATION")
    print("=" * 60)

    # -----------------------------------------------------
    # Load
    # -----------------------------------------------------

    print()
    print("[1] Loading data...")

    data = load_all_data()

    tickets = data[
        "tickets"
    ]

    print(
        f"Input tickets: {len(tickets)}"
    )

    # -----------------------------------------------------
    # Context
    # -----------------------------------------------------

    print()
    print("[2] Building context indexes...")

    indexes = build_context_indexes(
        data
    )

    # -----------------------------------------------------
    # Deduplication
    # -----------------------------------------------------

    print()
    print("[3] Deduplicating...")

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

    # -----------------------------------------------------
    # Existing state
    # -----------------------------------------------------

    existing_work_orders = (
        get_existing_work_orders()
    )

    existing_pending = (
        get_existing_pending()
    )

    existing_sent = (
        get_existing_sent()
    )

    # -----------------------------------------------------
    # Results
    # -----------------------------------------------------

    quarantine = []

    processed_count = 0
    skipped_count = 0
    quarantined_count = 0
    rejected_count = 0
    no_replacement_count = 0

    # -----------------------------------------------------
    # Process
    # -----------------------------------------------------

    print()
    print("[4] Processing tickets...")

    for ticket in unique_tickets:

        ticket_id = ticket.get(
            "ticket_id"
        )

        # =================================================
        # EXACTLY-ONCE CHECK
        # =================================================

        if (
            ticket_id
            in existing_work_orders
            or ticket_id
            in existing_pending
            or ticket_id
            in existing_sent
        ):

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

        # -------------------------------------------------
        # Process
        # -------------------------------------------------

        result = process_ticket(
            ticket,
            data,
            indexes
        )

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

            append_jsonl(
                WORK_ORDERS_FILE,
                work_order
            )

            append_jsonl(
                PENDING_FILE,
                communication
            )

            existing_work_orders.add(
                ticket_id
            )

            existing_pending.add(
                ticket_id
            )

            processed_count += 1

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
        # QUARANTINE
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

            print(
                f"  REJECT {ticket_id}"
            )

        # =================================================
        # NO REPLACEMENT
        # =================================================

        elif status == "NO_REPLACEMENT":

            no_replacement_count += 1

            print(
                f"  NO VEHICLE {ticket_id}"
            )

    # -----------------------------------------------------
    # Write quarantine
    # -----------------------------------------------------

    if quarantine:

        existing_quarantine = (
            read_jsonl(
                QUARANTINE_FILE
            )
        )

        existing_quarantine_ids = {
            item.get("ticket_id")
            for item in existing_quarantine
        }

        for item in quarantine:

            if (
                item.get("ticket_id")
                not in existing_quarantine_ids
            ):

                existing_quarantine.append(
                    item
                )

        write_jsonl(
            QUARANTINE_FILE,
            existing_quarantine
        )

    # -----------------------------------------------------
    # Duplicate audit
    # -----------------------------------------------------

    for duplicate_id in duplicates:

        audit(
            duplicate_id,
            "DEDUPLICATION",
            "DUPLICATE_SKIPPED"
        )

    # -----------------------------------------------------
    # Summary
    # -----------------------------------------------------

    print()
    print("=" * 60)
    print("              PIPELINE COMPLETE")
    print("=" * 60)

    print()
    print(
        f"Input tickets       : {len(tickets)}"
    )

    print(
        f"Unique tickets      : {len(unique_tickets)}"
    )

    print(
        f"Duplicates          : {len(duplicates)}"
    )

    print(
        f"New work orders     : {processed_count}"
    )

    print(
        f"Skipped existing    : {skipped_count}"
    )

    print(
        f"Quarantined         : {quarantined_count}"
    )

    print(
        f"Rule rejected       : {rejected_count}"
    )

    print(
        f"No replacement      : {no_replacement_count}"
    )

    print()
    print("Output files:")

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
    print("Pipeline finished successfully.")


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    run_pipeline()