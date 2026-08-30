from pathlib import Path
import json


# =========================================================
# PATHS
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "outputs"

WORK_ORDERS_FILE = OUTPUT_DIR / "work_orders.jsonl"
PENDING_FILE = OUTPUT_DIR / "comms_pending.jsonl"
SENT_FILE = OUTPUT_DIR / "comms_sent.jsonl"


# =========================================================
# DIRECTORY
# =========================================================

def ensure_output_directory():
    """
    Make sure outputs directory exists.
    """

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


# =========================================================
# JSONL READER
# =========================================================

def read_jsonl(path):
    """
    Read a JSONL file safely.

    Returns an empty list if the file does not exist.
    """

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
                # Ignore malformed old records
                # instead of crashing the pipeline.
                continue

    return records


# =========================================================
# TICKET IDS
# =========================================================

def get_processed_ticket_ids():
    """
    Return ticket IDs for which a work order already exists.
    """

    records = read_jsonl(
        WORK_ORDERS_FILE
    )

    return {
        record.get("ticket_id")
        for record in records
        if record.get("ticket_id")
    }


def get_pending_ticket_ids():
    """
    Return ticket IDs whose communication is pending approval.
    """

    records = read_jsonl(
        PENDING_FILE
    )

    return {
        record.get("ticket_id")
        for record in records
        if record.get("ticket_id")
    }


def get_sent_ticket_ids():
    """
    Return ticket IDs whose communication has already been sent.
    """

    records = read_jsonl(
        SENT_FILE
    )

    return {
        record.get("ticket_id")
        for record in records
        if record.get("ticket_id")
    }


# =========================================================
# EXACTLY-ONCE CHECK
# =========================================================

def is_ticket_already_processed(ticket_id):
    """
    Check whether a ticket already has a work order.
    """

    if not ticket_id:
        return False

    processed_ids = get_processed_ticket_ids()

    return ticket_id in processed_ids


# =========================================================
# COMMUNICATION CHECK
# =========================================================

def is_communication_already_pending(ticket_id):
    """
    Check whether communication is already awaiting approval.
    """

    if not ticket_id:
        return False

    return ticket_id in get_pending_ticket_ids()


def is_communication_already_sent(ticket_id):
    """
    Check whether communication has already been sent.
    """

    if not ticket_id:
        return False

    return ticket_id in get_sent_ticket_ids()


# =========================================================
# COMPLETE IDEMPOTENCY STATUS
# =========================================================

def get_ticket_status(ticket_id):
    """
    Return the current processing state of a ticket.
    """

    if not ticket_id:

        return {
            "ticket_id": None,
            "processed": False,
            "communication_pending": False,
            "communication_sent": False,
            "state": "INVALID_TICKET_ID",
        }

    processed = (
        is_ticket_already_processed(
            ticket_id
        )
    )

    pending = (
        is_communication_already_pending(
            ticket_id
        )
    )

    sent = (
        is_communication_already_sent(
            ticket_id
        )
    )

    if sent:

        state = "COMMUNICATION_SENT"

    elif pending:

        state = "PENDING_APPROVAL"

    elif processed:

        state = "WORK_ORDER_CREATED"

    else:

        state = "NOT_PROCESSED"

    return {
        "ticket_id": ticket_id,
        "processed": processed,
        "communication_pending": pending,
        "communication_sent": sent,
        "state": state,
    }


# =========================================================
# TEST
# =========================================================

if __name__ == "__main__":

    ensure_output_directory()

    print()
    print("========================================")
    print("MERIDIAN IDEMPOTENCY CHECK")
    print("========================================")

    print(
        "\nExisting work orders:",
        len(
            read_jsonl(
                WORK_ORDERS_FILE
            )
        )
    )

    print(
        "Pending communications:",
        len(
            read_jsonl(
                PENDING_FILE
            )
        )
    )

    print(
        "Sent communications:",
        len(
            read_jsonl(
                SENT_FILE
            )
        )
    )

    # Test ticket
    test_ticket_id = "TKT-0017"

    status = get_ticket_status(
        test_ticket_id
    )

    print()
    print("----------------------------------------")
    print("TEST")
    print("----------------------------------------")

    print(
        "Ticket:",
        test_ticket_id
    )

    print(
        "State:",
        status["state"]
    )

    print(
        "Processed:",
        status["processed"]
    )

    print(
        "Pending:",
        status["communication_pending"]
    )

    print(
        "Sent:",
        status["communication_sent"]
    )

    print()
    print("Idempotency check complete.")