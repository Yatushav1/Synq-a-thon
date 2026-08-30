from pathlib import Path
import json
from datetime import datetime


# =========================================================
# PATHS
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

OUTPUT_DIR = BASE_DIR / "outputs"

PENDING_FILE = OUTPUT_DIR / "comms_pending.jsonl"
SENT_FILE = OUTPUT_DIR / "comms_sent.jsonl"


# =========================================================
# FILE HELPERS
# =========================================================

def ensure_output_directory():
    """Create outputs directory if it does not exist."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


def read_jsonl(path):
    """Read JSONL file safely."""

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


def write_jsonl(path, records):
    """Rewrite a JSONL file."""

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


def append_jsonl(path, record):
    """Append one record to a JSONL file."""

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


# =========================================================
# GET PENDING COMMUNICATIONS
# =========================================================

def get_pending_communications():
    """Return all communications waiting for approval."""

    ensure_output_directory()

    return read_jsonl(
        PENDING_FILE
    )


# =========================================================
# GET SENT COMMUNICATIONS
# =========================================================

def get_sent_communications():
    """Return all already-sent communications."""

    ensure_output_directory()

    return read_jsonl(
        SENT_FILE
    )


# =========================================================
# EXACTLY-ONCE SENT CHECK
# =========================================================

def already_sent(ticket_id):
    """
    Check whether a communication for this ticket
    has already been sent.
    """

    if not ticket_id:
        return False

    sent_records = (
        get_sent_communications()
    )

    for record in sent_records:

        if record.get(
            "ticket_id"
        ) == ticket_id:

            return True

    return False


# =========================================================
# FIND PENDING TICKET
# =========================================================

def find_pending_ticket(ticket_id):
    """Find a pending communication by ticket ID."""

    pending_records = (
        get_pending_communications()
    )

    for record in pending_records:

        if str(
            record.get("ticket_id", "")
        ).strip().upper() == str(
            ticket_id
        ).strip().upper():

            return record

    return None


# =========================================================
# APPROVE COMMUNICATION
# =========================================================

def approve_communication(ticket_id):

    pending_records = (
        get_pending_communications()
    )

    target = None

    for record in pending_records:

        current_id = str(
            record.get(
                "ticket_id",
                ""
            )
        ).strip().upper()

        if current_id == str(
            ticket_id
        ).strip().upper():

            target = record
            break

    if target is None:

        return {
            "success": False,
            "reason": (
                "Communication not found "
                "in pending queue."
            ),
        }

    # -----------------------------------------------------
    # EXACTLY-ONCE PROTECTION
    # -----------------------------------------------------

    if already_sent(ticket_id):

        return {
            "success": False,
            "reason": (
                "Communication already sent."
            ),
        }

    # -----------------------------------------------------
    # Create sent record
    # -----------------------------------------------------

    sent_record = dict(target)

    sent_record[
        "approval_status"
    ] = "APPROVED"

    sent_record[
        "sent"
    ] = True

    sent_record[
        "sent_at"
    ] = datetime.utcnow().isoformat()

    # -----------------------------------------------------
    # Append to sent file
    # -----------------------------------------------------

    ensure_output_directory()

    append_jsonl(
        SENT_FILE,
        sent_record
    )

    # -----------------------------------------------------
    # Remove from pending
    # -----------------------------------------------------

    remaining = [
        record
        for record in pending_records
        if str(
            record.get(
                "ticket_id",
                ""
            )
        ).strip().upper()
        != str(
            ticket_id
        ).strip().upper()
    ]

    write_jsonl(
        PENDING_FILE,
        remaining
    )

    return {
        "success": True,

        "ticket_id": ticket_id,

        "status": "SENT",

        "sent_record": sent_record,
    }


# =========================================================
# REJECT COMMUNICATION
# =========================================================

def reject_communication(ticket_id):

    pending_records = (
        get_pending_communications()
    )

    target = None

    for record in pending_records:

        current_id = str(
            record.get(
                "ticket_id",
                ""
            )
        ).strip().upper()

        if current_id == str(
            ticket_id
        ).strip().upper():

            target = record
            break

    if target is None:

        return {
            "success": False,
            "reason": (
                "Communication not found "
                "in pending queue."
            ),
        }

    remaining = [
        record
        for record in pending_records
        if str(
            record.get(
                "ticket_id",
                ""
            )
        ).strip().upper()
        != str(
            ticket_id
        ).strip().upper()
    ]

    write_jsonl(
        PENDING_FILE,
        remaining
    )

    return {
        "success": True,

        "ticket_id": ticket_id,

        "status": "REJECTED",
    }


# =========================================================
# DISPLAY ONE COMMUNICATION
# =========================================================

def display_communication(
    record,
    number
):
    """Pretty-print one pending communication."""

    ticket_id = record.get(
        "ticket_id",
        "UNKNOWN"
    )

    client = record.get(
        "client",
        "UNKNOWN"
    )

    destination = record.get(
        "destination",
        "UNKNOWN"
    )

    work_order_id = record.get(
        "work_order_id",
        "UNKNOWN"
    )

    message = record.get(
        "message",
        ""
    )

    print()
    print("=" * 72)

    print(
        f"[{number}]  Ticket: {ticket_id}"
    )

    print(
        f"     Work Order : {work_order_id}"
    )

    print(
        f"     Client     : {client}"
    )

    print(
        f"     Destination: {destination}"
    )

    print(
        f"     Status     : PENDING APPROVAL"
    )

    print("-" * 72)

    print("     Message:")

    print(
        f"     {message}"
    )

    print("=" * 72)


# =========================================================
# DISPLAY ALL PENDING
# =========================================================

def display_pending():

    pending = (
        get_pending_communications()
    )

    if not pending:

        print()
        print(
            "No communications pending approval."
        )

        return pending

    print()
    print("=" * 72)
    print("             MERIDIAN APPROVAL QUEUE")
    print("=" * 72)

    print(
        f"\nTotal pending communications: "
        f"{len(pending)}"
    )

    print(
        "\nReview each communication below:"
    )

    for index, record in enumerate(
        pending,
        start=1
    ):

        display_communication(
            record,
            index
        )

    return pending


# =========================================================
# APPROVAL MENU
# =========================================================

def approval_console():

    ensure_output_directory()

    print()
    print("=" * 72)
    print("              MERIDIAN HUMAN APPROVAL")
    print("=" * 72)

    pending = display_pending()

    if not pending:
        return

    print()
    print("-" * 72)
    print("OPTIONS")
    print("-" * 72)

    print(
        "1. Approve a communication"
    )

    print(
        "2. Reject a communication"
    )

    print(
        "3. Exit"
    )

    print("-" * 72)

    choice = input(
        "\nChoose option (1/2/3): "
    ).strip()

    # =====================================================
    # APPROVE
    # =====================================================

    if choice == "1":

        identifier = input(
            "\nEnter Ticket ID or queue number: "
        ).strip()

        # ---------------------------------------------
        # Convert queue number to ticket ID
        # ---------------------------------------------

        ticket_id = None

        if identifier.isdigit():

            index = int(
                identifier
            )

            if (
                index >= 1
                and index <= len(pending)
            ):

                ticket_id = pending[
                    index - 1
                ].get(
                    "ticket_id"
                )

            else:

                print(
                    "\nInvalid queue number."
                )

                return

        else:

            ticket_id = identifier

        # ---------------------------------------------
        # Find selected record
        # ---------------------------------------------

        selected = find_pending_ticket(
            ticket_id
        )

        if selected is None:

            print()
            print(
                "Ticket not found in pending queue."
            )

            return

        # ---------------------------------------------
        # Show confirmation
        # ---------------------------------------------

        print()
        print("-" * 72)
        print("SELECTED COMMUNICATION")
        print("-" * 72)

        print(
            "Ticket:",
            selected.get(
                "ticket_id"
            )
        )

        print(
            "Client:",
            selected.get(
                "client"
            )
        )

        print(
            "Message:",
            selected.get(
                "message"
            )
        )

        confirmation = input(
            "\nApprove this communication? (yes/no): "
        ).strip().lower()

        if confirmation not in {
            "yes",
            "y",
        }:

            print(
                "\nApproval cancelled."
            )

            return

        # ---------------------------------------------
        # Approve
        # ---------------------------------------------

        result = approve_communication(
            ticket_id
        )

        print()

        if result["success"]:

            print(
                "✓ Communication APPROVED and SENT."
            )

            print(
                f"✓ Ticket: {ticket_id}"
            )

            print(
                "✓ Removed from pending queue."
            )

            print(
                "✓ Added to comms_sent.jsonl."
            )

        else:

            print(
                "✗ Approval failed:"
            )

            print(
                result["reason"]
            )

    # =====================================================
    # REJECT
    # =====================================================

    elif choice == "2":

        identifier = input(
            "\nEnter Ticket ID or queue number: "
        ).strip()

        ticket_id = None

        if identifier.isdigit():

            index = int(
                identifier
            )

            if (
                index >= 1
                and index <= len(pending)
            ):

                ticket_id = pending[
                    index - 1
                ].get(
                    "ticket_id"
                )

            else:

                print(
                    "\nInvalid queue number."
                )

                return

        else:

            ticket_id = identifier

        selected = find_pending_ticket(
            ticket_id
        )

        if selected is None:

            print()
            print(
                "Ticket not found in pending queue."
            )

            return

        print()
        print(
            f"Ticket selected: {ticket_id}"
        )

        confirmation = input(
            "Reject this communication? (yes/no): "
        ).strip().lower()

        if confirmation not in {
            "yes",
            "y",
        }:

            print(
                "\nRejection cancelled."
            )

            return

        result = reject_communication(
            ticket_id
        )

        print()

        if result["success"]:

            print(
                "✓ Communication REJECTED."
            )

            print(
                "✓ Removed from pending queue."
            )

        else:

            print(
                "✗ Rejection failed:"
            )

            print(
                result["reason"]
            )

    # =====================================================
    # EXIT
    # =====================================================

    elif choice == "3":

        print(
            "\nExiting approval console."
        )

    else:

        print(
            "\nInvalid option."
        )


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    approval_console()