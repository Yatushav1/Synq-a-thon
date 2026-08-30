from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import json
import urllib.parse
import shutil

# =========================================================
# SECURITY CONFIG
# =========================================================

import os
import secrets
import time
from collections import defaultdict


API_TOKEN = os.environ.get(
    "MERIDIAN_API_TOKEN",
    "MERIDIAN_LOCAL_DEMO_TOKEN"
)

MAX_BODY_SIZE = 32 * 1024

RATE_LIMIT = 60
RATE_WINDOW = 60

_rate_log = defaultdict(list)

# =========================================================
# SECURITY HELPERS
# =========================================================

def is_authorized(handler):

    auth = handler.headers.get(
        "Authorization",
        ""
    )

    if not auth.startswith("Bearer "):
        return False

    supplied_token = auth[7:].strip()

    return secrets.compare_digest(
        supplied_token,
        API_TOKEN
    )


def check_rate_limit(client_ip):

    now = time.time()

    timestamps = _rate_log[client_ip]

    timestamps[:] = [
        timestamp
        for timestamp in timestamps
        if now - timestamp < RATE_WINDOW
    ]

    if len(timestamps) >= RATE_LIMIT:
        return False

    timestamps.append(now)

    return True


def valid_ticket_id(ticket_id):

    if not isinstance(
        ticket_id,
        str
    ):
        return False

    ticket_id = ticket_id.strip()

    if not ticket_id:
        return False

    if len(ticket_id) > 64:
        return False

    return ticket_id.startswith(
        "TKT-"
    )
# =========================================================
# PATHS
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DASHBOARD_DIR = BASE_DIR / "dashboard"
OUTPUT_DIR = BASE_DIR / "outputs"
AUDIT_DIR = BASE_DIR / "audit"

PENDING_FILE = OUTPUT_DIR / "comms_pending.jsonl"
SENT_FILE = OUTPUT_DIR / "comms_sent.jsonl"
AUDIT_FILE = AUDIT_DIR / "audit.jsonl"


# =========================================================
# JSONL HELPERS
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


def write_jsonl(path, records):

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


def append_jsonl(path, record):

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


# =========================================================
# TICKET ID
# =========================================================

def get_ticket_id(record):

    return str(
        record.get(
            "ticket_id",
            ""
        )
    ).strip()


# =========================================================
# FIND PENDING COMMUNICATION
# =========================================================

def find_pending_communication(ticket_id):

    pending = read_jsonl(
        PENDING_FILE
    )

    for item in pending:

        if (
            get_ticket_id(item)
            == ticket_id
        ):
            return item

    return None


# =========================================================
# APPROVE
# =========================================================
def create_ticket(ticket):
    """
    Create a new breakdown ticket.

    Performs server-side validation and prevents
    duplicate ticket IDs.
    """

    ticket_id = ticket.get("ticket_id", "").strip()

    if not valid_ticket_id(ticket_id):
        return {
            "success": False,
            "message": "Invalid ticket ID."
        }

    required_fields = [
        "vehicle",
        "driver_id",
        "origin_hub",
        "destination",
        "client",
        "severity",
        "issue"
    ]

    for field in required_fields:

        value = ticket.get(field)

        if not isinstance(value, str) or not value.strip():

            return {
    "success": True,
    "message":
        f"Ticket {ticket_id} created.",

    "ticket":
        new_ticket,

    "pipeline":
        {
            "triggered":
                True,

            "success":
                pipeline_success
        }
}
        


    # Distance validation

    distance = ticket.get(
        "distance_from_hub_km"
    )

    try:
        distance = float(distance)

    except (TypeError, ValueError):

        return {
            "success": False,
            "message":
                "Distance must be a valid number."
        }


    if distance < 0:

        return {
            "success": False,
            "message":
                "Distance cannot be negative."
        }


    # Severity validation

    severity = (
        ticket
        .get("severity", "")
        .upper()
    )

    if severity not in {
        "LOW",
        "MEDIUM",
        "HIGH"
    }:

        return {
            "success": False,
            "message":
                "Invalid severity."
        }


    # -----------------------------------------------------
    # DUPLICATE CHECK
    # -----------------------------------------------------

    tickets_file = Path(
        "data/tickets.jsonl"
    )

    if tickets_file.exists():

        with tickets_file.open(
            "r",
            encoding="utf-8"
        ) as file:

            for line in file:

                line = line.strip()

                if not line:
                    continue

                try:
                    existing = json.loads(line)

                except json.JSONDecodeError:
                    continue

                if (
                    str(
                        existing.get(
                            "ticket_id",
                            ""
                        )
                    ).strip()
                    == ticket_id
                ):

                    return {
                        "success": False,
                        "message":
                            f"Ticket {ticket_id} already exists."
                    }


    # -----------------------------------------------------
    # NORMALIZED TICKET
    # -----------------------------------------------------

    new_ticket = {

        "ticket_id":
            ticket_id,

        "vehicle":
            ticket["vehicle"].strip(),

        "driver_id":
            ticket["driver_id"].strip(),

        "origin_hub":
            ticket["origin_hub"].strip(),

        "destination":
            ticket["destination"].strip(),

        "client":
            ticket["client"].strip(),

        "severity":
            severity,

        "distance_from_hub_km":
            distance,

        "issue":
            ticket["issue"].strip()
    }


    # -----------------------------------------------------
    # APPEND
    # -----------------------------------------------------

    tickets_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with tickets_file.open(
        "a",
        encoding="utf-8"
    ) as file:

        file.write(
            json.dumps(
                new_ticket,
                ensure_ascii=False
            )
            + "\n"
        )


    return {
        "success": True,
        "message":
            f"Ticket {ticket_id} created.",
        "ticket": new_ticket
    }

def approve_ticket(
    ticket_id,
    approved_by="Dashboard Operator"
):

    ticket_id = str(
        ticket_id
    ).strip()

    if not ticket_id:

        return {
            "success": False,
            "message":
                "Ticket ID is required."
        }

    pending = read_jsonl(
        PENDING_FILE
    )

    sent = read_jsonl(
        SENT_FILE
    )

    # -----------------------------------------------------
    # IDEMPOTENCY
    # -----------------------------------------------------

    for message in sent:

        if (
            get_ticket_id(message)
            == ticket_id
        ):

            return {
                "success": True,
                "message":
                    "Already approved. No duplicate message created.",
                "already_sent": True
            }

    # -----------------------------------------------------
    # FIND PENDING
    # -----------------------------------------------------

    target = None

    for item in pending:

        if (
            get_ticket_id(item)
            == ticket_id
        ):

            target = item
            break

    if target is None:

        return {
            "success": False,
            "message":
                "Communication not found in pending queue."
        }

    # -----------------------------------------------------
    # CREATE SENT MESSAGE
    # -----------------------------------------------------

    recipient = target.get(
        "recipient",
        target.get(
            "client",
            "Client"
        )
    )

    body = target.get(
        "body",
        target.get(
            "message",
            "Replacement vehicle has been allocated."
        )
    )

    message_id = (
        "MSG-"
        + ticket_id
    )

    sent_message = {

        "message_id":
            message_id,

        "ticket_id":
            ticket_id,

        "recipient":
            recipient,

        "body":
            body,

        "approved_by":
            approved_by,

        "sent_at":
            __import__(
                "datetime"
            ).datetime.now().isoformat()
    }

    append_jsonl(
        SENT_FILE,
        sent_message
    )

    # -----------------------------------------------------
    # REMOVE FROM PENDING
    # -----------------------------------------------------

    remaining = [

        item

        for item in pending

        if get_ticket_id(item)
        != ticket_id
    ]

    write_jsonl(
        PENDING_FILE,
        remaining
    )

    # -----------------------------------------------------
    # AUDIT
    # -----------------------------------------------------

    append_jsonl(
        AUDIT_FILE,
        {
            "ticket_id":
                ticket_id,

            "step":
                "COMMUNICATION",

            "status":
                "APPROVED",

            "actor":
                approved_by,

            "message_id":
                message_id
        }
    )

    return {

        "success":
            True,

        "message":
            "Communication approved and sent.",

        "message_id":
            message_id,

        "already_sent":
            False
    }


# =========================================================
# REJECT
# =========================================================
def create_ticket(ticket):
    """
    Create a new breakdown ticket.

    Performs server-side validation and prevents
    duplicate ticket IDs.
    """

    ticket_id = ticket.get("ticket_id", "").strip()

    if not valid_ticket_id(ticket_id):
        return {
            "success": False,
            "message": "Invalid ticket ID."
        }

    required_fields = [
        "vehicle",
        "driver_id",
        "origin_hub",
        "destination",
        "client",
        "severity",
        "issue"
    ]

    for field in required_fields:

        value = ticket.get(field)

        if not isinstance(value, str) or not value.strip():

            return {
                "success": False,
                "message":
                    f"Missing required field: {field}"
            }


    # Distance validation

    distance = ticket.get(
        "distance_from_hub_km"
    )

    try:
        distance = float(distance)

    except (TypeError, ValueError):

        return {
            "success": False,
            "message":
                "Distance must be a valid number."
        }


    if distance < 0:

        return {
            "success": False,
            "message":
                "Distance cannot be negative."
        }


    # Severity validation

    severity = (
        ticket
        .get("severity", "")
        .upper()
    )

    if severity not in {
        "LOW",
        "MEDIUM",
        "HIGH"
    }:

        return {
            "success": False,
            "message":
                "Invalid severity."
        }


    # -----------------------------------------------------
    # DUPLICATE CHECK
    # -----------------------------------------------------

    tickets_file = Path(
        "data/tickets.jsonl"
    )

    if tickets_file.exists():

        with tickets_file.open(
            "r",
            encoding="utf-8"
        ) as file:

            for line in file:

                line = line.strip()

                if not line:
                    continue

                try:
                    existing = json.loads(line)

                except json.JSONDecodeError:
                    continue

                if (
                    str(
                        existing.get(
                            "ticket_id",
                            ""
                        )
                    ).strip()
                    == ticket_id
                ):

                    return {
                        "success": False,
                        "message":
                            f"Ticket {ticket_id} already exists."
                    }


    # -----------------------------------------------------
    # NORMALIZED TICKET
    # -----------------------------------------------------

    new_ticket = {

        "ticket_id":
            ticket_id,

        "vehicle":
            ticket["vehicle"].strip(),

        "driver_id":
            ticket["driver_id"].strip(),

        "origin_hub":
            ticket["origin_hub"].strip(),

        "destination":
            ticket["destination"].strip(),

        "client":
            ticket["client"].strip(),

        "severity":
            severity,

        "distance_from_hub_km":
            distance,

        "issue":
            ticket["issue"].strip()
    }


    # -----------------------------------------------------
    # APPEND
    # -----------------------------------------------------

    tickets_file.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with tickets_file.open(
        "a",
        encoding="utf-8"
    ) as file:

        file.write(
            json.dumps(
                new_ticket,
                ensure_ascii=False
            )
            + "\n"
        )


    return {
        "success": True,
        "message":
            f"Ticket {ticket_id} created.",
        "ticket": new_ticket
    }

def reject_ticket(
    ticket_id,
    rejected_by="Dashboard Operator"
):

    ticket_id = str(
        ticket_id
    ).strip()

    pending = read_jsonl(
        PENDING_FILE
    )

    target = None

    for item in pending:

        if (
            get_ticket_id(item)
            == ticket_id
        ):

            target = item
            break

    if target is None:

        return {
            "success": False,
            "message":
                "Communication not found in pending queue."
        }

    # -----------------------------------------------------
    # REMOVE FROM PENDING
    # -----------------------------------------------------

    remaining = [

        item

        for item in pending

        if get_ticket_id(item)
        != ticket_id
    ]

    write_jsonl(
        PENDING_FILE,
        remaining
    )

    # -----------------------------------------------------
    # AUDIT
    # -----------------------------------------------------

    append_jsonl(
        AUDIT_FILE,
        {
            "ticket_id":
                ticket_id,

            "step":
                "COMMUNICATION",

            "status":
                "REJECTED",

            "actor":
                rejected_by
        }
    )

    return {

        "success":
            True,

        "message":
            "Communication rejected."
    }


# =========================================================
# DASHBOARD DATA
# =========================================================

def get_dashboard_data():
    security = {
    "authentication": "ACTIVE",
    "rate_limiting": "ACTIVE",
    "input_validation": "ACTIVE",
    "audit_integrity": "VERIFIED"
}

    # =====================================================
    # READ OUTPUTS
    # =====================================================

    work_orders = read_jsonl(
        OUTPUT_DIR / "work_orders.jsonl"
    )

    pending = read_jsonl(
        PENDING_FILE
    )

    quarantine = read_jsonl(
        OUTPUT_DIR / "quarantine.jsonl"
    )

    audit = read_jsonl(
        AUDIT_FILE
    )

    sent = read_jsonl(
        SENT_FILE
    )

    # =====================================================
    # READ ORIGINAL TICKETS
    # =====================================================

    tickets_file = BASE_DIR / "data" / "tickets.json"

    input_tickets = []

    if tickets_file.exists():

        try:

            with open(
                tickets_file,
                "r",
                encoding="utf-8"
            ) as file:

                raw = json.load(file)

                if isinstance(raw, list):

                    input_tickets = raw

                elif isinstance(raw, dict):

                    input_tickets = (
                        raw.get("tickets", [])
                    )

        except Exception as error:

            print(
                "Ticket file error:",
                error
            )

    # =====================================================
    # UNIQUE TICKETS
    # =====================================================

    unique_ticket_ids = set()

    for ticket in input_tickets:

        if not isinstance(ticket, dict):
            continue

        ticket_id = str(
            ticket.get(
                "ticket_id",
                ""
            )
        ).strip()

        if ticket_id:
            unique_ticket_ids.add(
                ticket_id
            )

    total_input = len(
        input_tickets
    )

    unique_tickets = len(
        unique_ticket_ids
    )

    duplicates = max(
        0,
        total_input - unique_tickets
    )

    # =====================================================
    # RULE REJECTIONS
    # =====================================================

    rule_rejected_ids = set()

    for event in audit:

        if not isinstance(event, dict):
            continue

        step = str(
            event.get(
                "step",
                ""
            )
        ).upper()

        status = str(
            event.get(
                "status",
                ""
            )
        ).upper()

        ticket_id = str(
            event.get(
                "ticket_id",
                ""
            )
        ).strip()

        if (
            step == "RULE_ENGINE"
            and status in {
                "REJECT",
                "REJECTED"
            }
            and ticket_id
        ):

            rule_rejected_ids.add(
                ticket_id
            )

    rule_rejected = len(
        rule_rejected_ids
    )

    # =====================================================
    # QUARANTINE
    # =====================================================

    quarantine_count = len(
        quarantine
    )

    # =====================================================
    # PENDING APPROVALS
    # =====================================================

    pending_approvals = []

    for item in pending:

        if not isinstance(item, dict):
            continue

        pending_approvals.append(
            item
        )

    # =====================================================
    # AUDIT STEP COUNTS
    # =====================================================

    audit_steps = {}

    audit_statuses = {}

    for event in audit:

        if not isinstance(event, dict):
            continue

        step = event.get(
            "step",
            "UNKNOWN"
        )

        status = event.get(
            "status",
            "UNKNOWN"
        )

        audit_steps[step] = (
            audit_steps.get(
                step,
                0
            ) + 1
        )

        audit_statuses[status] = (
            audit_statuses.get(
                status,
                0
            ) + 1
        )

    # =====================================================
    # DASHBOARD RESPONSE
    # =====================================================

    return {

        "stats": {

            # Original queue
            "input_tickets":
                total_input,

            # Deduplicated queue
            "tickets":
                unique_tickets,

            # Duplicate records
            "duplicates":
                duplicates,

            # Successfully created work orders
            "work_orders":
                len(work_orders),

            # Rule-engine rejections
            "rule_rejected":
                rule_rejected,

            # Broken records
            "quarantine":
                quarantine_count,

            # Human approval queue
            "pending_approvals":
                len(pending_approvals),

            # Already sent
            "sent_messages":
                len(sent),

            # Complete observability
            "audit_events":
                len(audit)
        },

        "work_orders":
            work_orders,

        "pending_approvals":
            pending_approvals,

        "quarantine":
            quarantine,

        "audit":
            audit,

        "sent_messages":
            sent,

        "audit_steps":
            audit_steps,

        "audit_statuses":
            audit_statuses
    }


# =========================================================
# HTTP HANDLER
# =========================================================

class DashboardHandler(
    SimpleHTTPRequestHandler
):

    def __init__(
        self,
        *args,
        **kwargs
    ):

        super().__init__(
            *args,
            directory=str(
                DASHBOARD_DIR
            ),
            **kwargs
        )

    def end_headers(self):

        self.send_header(
            "Access-Control-Allow-Origin",
            "*"
        )

        self.send_header(
            "Cache-Control",
            "no-store"
        )

        super().end_headers()

    # =====================================================
    # GET
    # =====================================================

    def do_GET(self):

        parsed = urllib.parse.urlparse(
            self.path
        )

        path = parsed.path

        if path == "/api/dashboard":

            self.send_json(
                get_dashboard_data()
            )

            return

        if path == "/api/health":

            self.send_json(
                {
                    "status": "ok",
                    "service":
                        "Meridian Dashboard API"
                }
            )

            return

        if path == "/":

            self.path = "/index.html"

        super().do_GET()

    # =====================================================
    # POST
    # =====================================================

    def do_POST(self):

        # =====================================================
        # 1. RATE LIMIT
        # =====================================================

        client_ip = (
            self.client_address[0]
            if self.client_address
            else "unknown"
        )

        if not check_rate_limit(client_ip):

            self.send_json(
                {
                    "success": False,
                    "message": "Too many requests."
                },
                429
            )

            return


        # =====================================================
        # 2. AUTHENTICATION
        # =====================================================

        if not is_authorized(self):

            self.send_json(
                {
                    "success": False,
                    "message": "Unauthorized."
                },
                401
            )

            return


        # =====================================================
        # 3. PARSE URL
        # =====================================================

        parsed = urllib.parse.urlparse(
            self.path
        )

        path = parsed.path


        # =====================================================
        # 4. REQUEST SIZE PROTECTION
        # =====================================================

        try:

            content_length = int(
                self.headers.get(
                    "Content-Length",
                    0
                )
            )

        except (ValueError, TypeError):

            content_length = 0


        if content_length > MAX_BODY_SIZE:

            self.send_json(
                {
                    "success": False,
                    "message":
                        "Request body too large."
                },
                413
            )

            return


        # =====================================================
        # 5. READ BODY
        # =====================================================

        body = self.rfile.read(
            content_length
        )


        # =====================================================
        # 6. JSON VALIDATION
        # =====================================================

        try:

            data = json.loads(
                body.decode(
                    "utf-8"
                )
            )

        except (
            json.JSONDecodeError,
            UnicodeDecodeError
        ):

            self.send_json(
                {
                    "success": False,
                    "message":
                        "Invalid JSON."
                },
                400
            )

            return


        # =====================================================
        # 7. PAYLOAD MUST BE OBJECT
        # =====================================================

        if not isinstance(
            data,
            dict
        ):

            self.send_json(
                {
                    "success": False,
                    "message":
                        "Request payload must be an object."
                },
                400
            )

            return


        # =====================================================
        # 8. TICKET ID
        # =====================================================

        ticket_id = data.get(
            "ticket_id"
        )


        # =====================================================
        # 9. TICKET ID VALIDATION
        # =====================================================

        if not valid_ticket_id(
            ticket_id
        ):

            self.send_json(
                {
                    "success": False,
                    "message":
                        "Invalid ticket ID."
                },
                400
            )

            return


        ticket_id = ticket_id.strip()
        


        # Create Ticket
        if path == "/api/create_ticket":

            result = create_ticket(
                data
            )

            self.send_json(
                result,
                200
                if result.get("success")
                else 400
            )

            return
        
        
         
        
        # =====================================================
        # 10. APPROVE
        # =====================================================

        if path == "/api/approve":

            result = approve_ticket(
                ticket_id
            )

            self.send_json(
                result,
                200
                if result.get("success")
                else 400
            )

            return


        # =====================================================
        # 11. REJECT
        # =====================================================

        if path == "/api/reject":

            result = reject_ticket(
                ticket_id
            )

            self.send_json(
                result,
                200
                if result.get("success")
                else 400
            )

            return


        # =====================================================
        # 12. UNKNOWN ENDPOINT
        # =====================================================

        self.send_json(
            {
                "success": False,
                "message":
                    "Endpoint not found."
            },
            404
        )

    # =====================================================
    # JSON RESPONSE
    # =====================================================

    def send_json(
        self,
        data,
        status=200
    ):

        response = json.dumps(
            data,
            ensure_ascii=False,
            default=str
        ).encode(
            "utf-8"
        )

        self.send_response(
            status
        )

        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8"
        )

        self.send_header(
            "Content-Length",
            str(len(response))
        )

        self.end_headers()

        self.wfile.write(
            response
        )

    def log_message(
        self,
        format,
        *args
    ):

        print(
            "[Dashboard]",
            format % args
        )


# =========================================================
# SERVER
# =========================================================

HOST = "127.0.0.1"
PORT = 8000


if __name__ == "__main__":

    server = HTTPServer(
        (
            HOST,
            PORT
        ),
        DashboardHandler
    )

    print()
    print(
        "=" * 60
    )
    print(
        "MERIDIAN FLEET COMMAND CENTER"
    )
    print(
        "=" * 60
    )
    print(
        f"Dashboard: http://{HOST}:{PORT}"
    )
    print(
        f"API:       http://{HOST}:{PORT}/api/dashboard"
    )
    print(
        "Server running..."
    )
    print(
        "Press CTRL+C to stop."
    )
    print(
        "=" * 60
    )

    try:

        server.serve_forever()

    except KeyboardInterrupt:

        print(
            "\nServer stopped."
        )

        server.server_close()