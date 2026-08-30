from pathlib import Path
import json


# =========================================================
# PATHS
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

AUDIT_DIR = BASE_DIR / "audit"
AUDIT_FILE = AUDIT_DIR / "audit.jsonl"


# =========================================================
# DIRECTORY
# =========================================================

def ensure_audit_directory():
    AUDIT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


# =========================================================
# READ AUDIT
# =========================================================

def read_audit():

    ensure_audit_directory()

    if not AUDIT_FILE.exists():
        return []

    records = []

    with open(
        AUDIT_FILE,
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


# =========================================================
# WRITE AUDIT
# =========================================================

def append_audit(record):
    """
    Append an audit record only if the same event does
    not already exist.

    This prevents duplicate audit events during reruns.
    """

    ensure_audit_directory()

    existing = read_audit()

    event_key = (
        record.get("ticket_id"),
        record.get("step"),
        record.get("status"),
    )

    for old_record in existing:

        old_key = (
            old_record.get("ticket_id"),
            old_record.get("step"),
            old_record.get("status"),
        )

        if old_key == event_key:
            return False

    with open(
        AUDIT_FILE,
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

    return True


# =========================================================
# AUDIT SEARCH
# =========================================================

def get_ticket_audit(ticket_id):

    records = read_audit()

    return [
        record
        for record in records
        if record.get(
            "ticket_id"
        ) == ticket_id
    ]


# =========================================================
# AUDIT SUMMARY
# =========================================================

def get_audit_summary():

    records = read_audit()

    summary = {
        "total_events": len(records),
        "tickets": set(),
        "steps": {},
        "statuses": {},
    }

    for record in records:

        ticket_id = record.get(
            "ticket_id"
        )

        if ticket_id:
            summary[
                "tickets"
            ].add(ticket_id)

        step = record.get(
            "step",
            "UNKNOWN"
        )

        status = record.get(
            "status",
            "UNKNOWN"
        )

        summary[
            "steps"
        ][step] = (
            summary[
                "steps"
            ].get(step, 0) + 1
        )

        summary[
            "statuses"
        ][status] = (
            summary[
                "statuses"
            ].get(status, 0) + 1
        )

    summary["tickets"] = len(
        summary["tickets"]
    )

    return summary


# =========================================================
# DISPLAY TICKET AUDIT
# =========================================================

def display_ticket_audit(ticket_id):

    records = get_ticket_audit(
        ticket_id
    )

    print()
    print("=" * 72)
    print(
        f"AUDIT TRACE — {ticket_id}"
    )
    print("=" * 72)

    if not records:

        print(
            "\nNo audit records found."
        )

        return

    for index, record in enumerate(
        records,
        start=1
    ):

        print()
        print(
            f"[{index}] "
            f"{record.get('step')}"
        )

        print(
            f"    Status : "
            f"{record.get('status')}"
        )

        if record.get("details"):

            print(
                f"    Details: "
                f"{json.dumps(record.get('details'), default=str)}"
            )

    print()
    print("=" * 72)


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    print()
    print("=" * 72)
    print("             MERIDIAN AUDIT SYSTEM")
    print("=" * 72)

    summary = get_audit_summary()

    print()
    print(
        "Total audit events:",
        summary["total_events"]
    )

    print(
        "Tickets tracked:",
        summary["tickets"]
    )

    print()
    print("Steps:")

    for step, count in summary[
        "steps"
    ].items():

        print(
            f"  {step}: {count}"
        )

    print()
    print("Statuses:")

    for status, count in summary[
        "statuses"
    ].items():

        print(
            f"  {status}: {count}"
        )

    print()
    ticket_id = input(
        "Enter Ticket ID for audit trace "
        "(or press Enter to exit): "
    ).strip()

    if ticket_id:

        display_ticket_audit(
            ticket_id
        )