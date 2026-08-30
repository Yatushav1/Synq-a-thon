const API = "/api/dashboard";
const API_TOKEN =
    "MERIDIAN_LOCAL_DEMO_TOKEN";

let dashboardData = null;


/* =====================================================
   HELPERS
===================================================== */

function $(id) {
    return document.getElementById(id);
}


function escapeHTML(value) {

    if (
        value === null ||
        value === undefined
    ) {
        return "";
    }

    return String(value)
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}


function getTicketId(item) {

    if (!item) {
        return "UNKNOWN";
    }

    return String(
        item.ticket_id ||
        item.ticketId ||
        item.id ||
        "UNKNOWN"
    );
}


function getVehicle(item) {

    if (!item) {
        return "Not assigned";
    }

    return (
        item.vehicle_reg ||
        item.vehicle ||
        item.replacement_vehicle ||
        item.replacement?.vehicle ||
        item.replacement?.registration_number ||
        "Not assigned"
    );
}


/* =====================================================
   LOAD DASHBOARD
===================================================== */

async function loadDashboard() {

    try {

        const response = await fetch(
            `${API}?t=${Date.now()}`,
            {
                cache: "no-store"
            }
        );

        if (!response.ok) {

            throw new Error(
                `API returned ${response.status}`
            );
        }

        dashboardData =
            await response.json();

        console.log(
            "Dashboard data:",
            dashboardData
        );

        renderStats();
        renderBreakdowns();
        renderApprovals();
        renderQuarantine();
        renderAudit();

        const updated =
            $("lastUpdated");

        if (updated) {

            updated.textContent =
                "Updated " +
                new Date().toLocaleTimeString();
        }

    }
    catch (error) {

        console.error(
            "Dashboard error:",
            error
        );

        showGlobalError(
            error.message
        );
    }
}


/* =====================================================
   STATS
===================================================== */

function renderStats() {

    const stats =
        dashboardData?.stats || {};

    if ($("inputTickets")) {
        $("inputTickets").textContent =
            stats.input_tickets ?? 0;
    }

    if ($("totalTickets")) {
        $("totalTickets").textContent =
            stats.tickets ?? 0;
    }

    if ($("workOrders")) {
        $("workOrders").textContent =
            stats.work_orders ?? 0;
    }

    if ($("pendingApprovals")) {
        $("pendingApprovals").textContent =
            stats.pending_approvals ?? 0;
    }

    if ($("duplicates")) {
        $("duplicates").textContent =
            stats.duplicates ?? 0;
    }

    if ($("quarantineCount")) {
        $("quarantineCount").textContent =
            stats.quarantine ?? 0;
    }

    if ($("ruleRejected")) {
        $("ruleRejected").textContent =
            stats.rule_rejected ?? 0;
    }

    if ($("auditEvents")) {
        $("auditEvents").textContent =
            stats.audit_events ?? 0;
    }
}


/* =====================================================
   BREAKDOWNS
===================================================== */

function renderBreakdowns() {

    const container =
        $("breakdownList");

    if (!container) {
        return;
    }

    const orders =
        dashboardData?.work_orders || [];

    if ($("breakdownCount")) {

        $("breakdownCount").textContent =
            orders.length;
    }

    if (!orders.length) {

        container.innerHTML = `
            <div class="empty-state">
                No breakdown operations found.
            </div>
        `;

        return;
    }

    container.innerHTML =
        orders
            .slice()
            .reverse()
            .map(
                (order, index) =>
                    breakdownCard(
                        order,
                        index
                    )
            )
            .join("");
}


function breakdownCard(
    order,
    index
) {

    const ticket =
        getTicketId(order);

    const breakdown =
        order.breakdown || {};

    const origin =
        breakdown.origin_hub ||
        order.origin_hub ||
        order.origin ||
        "Unknown";

    const destination =
        breakdown.destination ||
        order.destination ||
        "Unknown";

    const severity =
        String(
            breakdown.severity ||
            order.severity ||
            "HIGH"
        ).toLowerCase();

    const vehicle =
        getVehicle(order);

    const status =
        order.status ||
        "PENDING_APPROVAL";

    return `
        <div
            class="breakdown-item"
            onclick="showDecision('${escapeHTML(ticket)}')"
        >

            <div class="breakdown-top">

                <span class="ticket-id">
                    ${escapeHTML(ticket)}
                </span>

                <span
                    class="severity ${escapeHTML(severity)}"
                >
                    ${escapeHTML(
                        severity.toUpperCase()
                    )}
                </span>

            </div>


            <div class="route">

                ${escapeHTML(origin)}
                →

                ${escapeHTML(destination)}

            </div>


            <div class="breakdown-bottom">

                <div class="replacement">

                    Replacement vehicle

                    <strong>
                        ${escapeHTML(vehicle)}
                    </strong>

                </div>

                <span class="status-pill">

                    ${escapeHTML(
                        String(status).toUpperCase()
                    )}

                </span>

            </div>

        </div>
    `;
}


/* =====================================================
   APPROVALS
===================================================== */

function renderApprovals() {

    const container =
        $("approvalList");

    if (!container) {
        return;
    }

    const approvals =
        dashboardData?.pending_approvals || [];

    if (!approvals.length) {

        container.innerHTML = `
            <div class="empty-state">
                ✓ All communications processed.
            </div>
        `;

        return;
    }

    container.innerHTML =
        approvals
            .map(
                item =>
                    approvalCard(item)
            )
            .join("");
}


function approvalCard(item) {

    const ticket =
        getTicketId(item);

    const client =
        item.client ||
        item.recipient ||
        "Client";

    const vehicle =
        getVehicle(item);

    const message =
        item.body ||
        item.message ||
        "Replacement vehicle has been allocated.";

    return `
        <div
            class="approval-item"
            data-ticket="${escapeHTML(ticket)}"
        >

            <div class="approval-ticket">
                ${escapeHTML(ticket)}
            </div>

            <div class="approval-client">
                ${escapeHTML(client)}
            </div>

            <div class="approval-client">
                Replacement:
                ${escapeHTML(vehicle)}
            </div>

            <div class="approval-client">
                ${escapeHTML(message)}
            </div>

            <div class="approval-actions">

                <button
                    class="approve-btn"
                    onclick="approveTicket('${escapeHTML(ticket)}')"
                >
                    APPROVE
                </button>

                <button
                    class="reject-btn"
                    onclick="rejectTicket('${escapeHTML(ticket)}')"
                >
                    REJECT
                </button>

            </div>

        </div>
    `;
}


/* =====================================================
   APPROVE
===================================================== */

async function approveTicket(ticketId) {

    if (
        !confirm(
            `Approve communication for ${ticketId}?`
        )
    ) {
        return;
    }

    try {

        const response =
            await fetch(
                "/api/approve",
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json",

                        "Authorization":
                            `Bearer ${API_TOKEN}`
                    },

                    body: JSON.stringify({
                        ticket_id:
                            ticketId
                    })
                }
            );

        const result =
            await response.json();

        if (
            !response.ok ||
            !result.success
        ) {

            alert(
                "Approval failed:\n\n" +
                (
                    result.message ||
                    "Unknown error"
                )
            );

            return;
        }

        alert(
            `✓ ${ticketId} approved successfully.`
        );

        await loadDashboard();

        showDecision(ticketId);

    }
    catch (error) {

        console.error(
            "Approval error:",
            error
        );

        alert(
            "Could not connect to approval API."
        );
    }
}

/* =====================================================
   REJECT
===================================================== */

async function rejectTicket(ticketId) {

    if (
        !confirm(
            `Reject communication for ${ticketId}?`
        )
    ) {
        return;
    }

    try {

        const response =
            await fetch(
                "/api/reject",
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json",

                        "Authorization":
                            `Bearer ${API_TOKEN}`
                    },

                    body: JSON.stringify({
                        ticket_id:
                            ticketId
                    })
                }
            );

        const result =
            await response.json();

        if (
            !response.ok ||
            !result.success
        ) {

            alert(
                "Rejection failed:\n\n" +
                (
                    result.message ||
                    "Unknown error"
                )
            );

            return;
        }

        alert(
            `✓ ${ticketId} rejected successfully.`
        );

        await loadDashboard();

    }
    catch (error) {

        console.error(
            "Rejection error:",
            error
        );

        alert(
            "Could not connect to rejection API."
        );
    }
}

/* =====================================================
   DECISION INTELLIGENCE
===================================================== */

function showDecision(ticketId) {

    const orders =
        dashboardData?.work_orders || [];

    const normalizedTicket =
        String(ticketId);

    const order =
        orders.find(
            item =>
                getTicketId(item)
                === normalizedTicket
        );

    const ticketLabel =
        $("selectedTicketLabel");

    const details =
        $("decisionDetails");

    if (ticketLabel) {

        ticketLabel.textContent =
            normalizedTicket;
    }

    if (!details) {
        return;
    }

    /* -------------------------------------------------
       NO DATA
    ------------------------------------------------- */

    if (!order) {

        details.innerHTML = `
            <div class="decision-empty">

                <div class="decision-icon">
                    !
                </div>

                <h4>
                    Decision data unavailable
                </h4>

                <p>
                    No work-order evidence was found
                    for ${escapeHTML(normalizedTicket)}.
                </p>

            </div>
        `;

        return;
    }


    /* -------------------------------------------------
       WORK ORDER DATA
    ------------------------------------------------- */

    const replacement =
        order.replacement || {};

    const selection =
        order.selection_decision || {};

    const evidence =
        order.decision_evidence || {};


    /* -------------------------------------------------
       SELECTED VEHICLE
    ------------------------------------------------- */

    const selected =
        evidence.selected_vehicle ||
        replacement ||
        {};

    const vehicle =
        selected.vehicle ||
        selected.registration_number ||
        selected.vehicle_id ||
        getVehicle(order) ||
        "Not assigned";

    const homeHub =
        selected.home_hub ||
        "Unknown";

    const year =
        selected.year ||
        "—";

    const bsStage =
        selected.bs_stage ||
        "—";

    const heater =
        selected.engine_heater ||
        "—";


    /* -------------------------------------------------
       DECISION
    ------------------------------------------------- */

    const decision =
        evidence.decision ||
        selection.decision ||
        "UNKNOWN";


    /* -------------------------------------------------
       COUNTS
    ------------------------------------------------- */

    const eligibleVehicles =
        Array.isArray(
            evidence.eligible_vehicles
        )
            ? evidence.eligible_vehicles
            : [];

    const rejectedVehicles =
        Array.isArray(
            evidence.rejected_vehicles
        )
            ? evidence.rejected_vehicles
            : [];

    const eligibleCount =
        evidence.eligible_count ??
        eligibleVehicles.length;

    const rejectedCount =
        evidence.rejected_count ??
        rejectedVehicles.length;


    /* -------------------------------------------------
       ACTUAL EVIDENCE
    ------------------------------------------------- */

    const hubReason =
        evidence.hub_reason ||
        selection.hub_reason ||
        "Hub preference not recorded.";

    const routeReason =
        selected.route_reason ||
        "Route restrictions passed.";

    const maintenanceReason =
        selected.maintenance_reason ||
        "Maintenance eligibility passed.";

    const clientReason =
        selected.client_reason ||
        "Client requirements passed.";

    const temporaryReason =
        selected.temporary_repair_reason ||
        "No temporary-repair restriction found.";


    /* -------------------------------------------------
       REJECTED CANDIDATES
    ------------------------------------------------- */

    let rejectedHTML = "";

    if (!rejectedVehicles.length) {

        rejectedHTML = `
            <div class="no-rejections">
                No rejected candidates recorded.
            </div>
        `;

    } else {

        rejectedHTML =
            rejectedVehicles
                .slice(0, 10)
                .map(item => {

                    const rejectedVehicle =
                        item?.vehicle ||
                        "Unknown vehicle";

                    const reason =
                        item?.reason ||
                        "Eligibility rule failed.";

                    return `
                        <div class="candidate-row">

                            <div class="candidate-name">
                                ${escapeHTML(
                                    rejectedVehicle
                                )}
                            </div>

                            <div class="candidate-reason">
                                ✕
                                ${escapeHTML(
                                    reason
                                )}
                            </div>

                        </div>
                    `;

                })
                .join("");
    }


    /* -------------------------------------------------
       ELIGIBLE CANDIDATES
    ------------------------------------------------- */

    let eligibleHTML = "";

    if (!eligibleVehicles.length) {

        eligibleHTML = `
            <div class="no-rejections">
                No eligible candidates recorded.
            </div>
        `;

    } else {

        eligibleHTML =
            eligibleVehicles
                .slice(0, 8)
                .map(item => {

                    const candidate =
                        item?.vehicle ||
                        item?.vehicle_id ||
                        "Unknown";

                    const candidateHub =
                        item?.home_hub ||
                        "Unknown";

                    const match =
                        item?.home_hub_match;

                    return `
                        <div class="candidate-row">

                            <div class="candidate-name">

                                ${escapeHTML(
                                    candidate
                                )}

                            </div>

                            <div class="candidate-reason">

                                ${match
                                    ? "✓ Preferred hub"
                                    : "✓ Eligible"}

                                ·

                                ${escapeHTML(
                                    candidateHub
                                )}

                            </div>

                        </div>
                    `;

                })
                .join("");
    }


    /* =================================================
       FINAL RENDER
    ================================================= */

    details.innerHTML = `

        <!-- =========================================
             SELECTED VEHICLE + RULES
        ========================================== -->

        <div class="decision-content">


            <div class="decision-vehicle">

                <div class="decision-vehicle-label">
                    SELECTED REPLACEMENT
                </div>

                <div class="decision-vehicle-name">
                    ${escapeHTML(vehicle)}
                </div>

                <div class="decision-vehicle-meta">

                    Home hub:
                    ${escapeHTML(homeHub)}

                    <br>

                    Vehicle year:
                    ${escapeHTML(year)}

                    <br>

                    BS stage:
                    ${escapeHTML(bsStage)}

                    <br>

                    Engine heater:
                    ${escapeHTML(heater)}

                    <br>

                    Ticket:
                    ${escapeHTML(normalizedTicket)}

                </div>

                <div class="decision-final">

                    ${escapeHTML(
                        String(decision)
                    )}

                </div>

            </div>


            <div class="rules-list">

                <div class="decision-section-title">
                    WHY THIS VEHICLE
                </div>


                <div class="rule-row">

                    <span class="rule-check">
                        ✓
                    </span>

                    <span>
                        ${escapeHTML(
                            routeReason
                        )}
                    </span>

                </div>


                <div class="rule-row">

                    <span class="rule-check">
                        ✓
                    </span>

                    <span>
                        ${escapeHTML(
                            maintenanceReason
                        )}
                    </span>

                </div>


                <div class="rule-row">

                    <span class="rule-check">
                        ✓
                    </span>

                    <span>
                        ${escapeHTML(
                            clientReason
                        )}
                    </span>

                </div>


                <div class="rule-row">

                    <span class="rule-check">
                        ✓
                    </span>

                    <span>
                        ${escapeHTML(
                            temporaryReason
                        )}
                    </span>

                </div>


                <div class="rule-row">

                    <span class="rule-check">
                        ✓
                    </span>

                    <span>
                        ${escapeHTML(
                            hubReason
                        )}
                    </span>

                </div>

            </div>

        </div>


        <!-- =========================================
             CANDIDATE ANALYSIS
        ========================================== -->

        <div class="evidence-summary">

            <div class="evidence-header">
                CANDIDATE ANALYSIS
            </div>

            <div class="evidence-stats">

                <div class="evidence-stat">

                    <strong>
                        ${escapeHTML(
                            eligibleCount
                        )}
                    </strong>

                    <span>
                        Eligible
                    </span>

                </div>


                <div class="evidence-stat">

                    <strong>
                        ${escapeHTML(
                            rejectedCount
                        )}
                    </strong>

                    <span>
                        Rejected
                    </span>

                </div>


                <div class="evidence-stat">

                    <strong>
                        ${escapeHTML(
                            String(decision)
                        )}
                    </strong>

                    <span>
                        Final decision
                    </span>

                </div>

            </div>

        </div>


        <!-- =========================================
             ELIGIBLE CANDIDATES
        ========================================== -->

        <div class="rejected-section">

            <div class="evidence-header">
                ELIGIBLE CANDIDATES
            </div>

            <div class="candidate-list">

                ${eligibleHTML}

            </div>

        </div>


        <!-- =========================================
             REJECTED ALTERNATIVES
        ========================================== -->

        <div class="rejected-section">

            <div class="evidence-header">
                REJECTED ALTERNATIVES
            </div>

            <div class="candidate-list">

                ${rejectedHTML}

            </div>

        </div>

    `;


    /* -------------------------------------------------
       SCROLL TO DECISION
    ------------------------------------------------- */

    document
        .getElementById("overview")
        ?.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });
}


/* =====================================================
   QUARANTINE
===================================================== */

function renderQuarantine() {

    const container =
        $("quarantineList");

    if (!container) {
        return;
    }

    const records =
        dashboardData?.quarantine || [];

    if (!records.length) {

        container.innerHTML = `
            <div class="empty-state">
                ✓ No quarantined tickets.
            </div>
        `;

        return;
    }

    container.innerHTML =
        records
            .map(
                item => {

                    const ticket =
                        getTicketId(item);

                    const reason =
                        item.reason ||
                        item.error ||
                        (
                            Array.isArray(
                                item.errors
                            )
                                ? item.errors.join(
                                    ", "
                                )
                                : "Validation failed"
                        );

                    return `
                        <div
                            class="quarantine-item"
                        >

                            <div class="quarantine-id">
                                ${escapeHTML(ticket)}
                            </div>

                            <div class="quarantine-reason">
                                ${escapeHTML(reason)}
                            </div>

                        </div>
                    `;
                }
            )
            .join("");
}


/* =====================================================
   AUDIT
===================================================== */

/* =====================================================
   AUDIT TRAIL
===================================================== */

function renderAudit(ticketFilter = null) {

    const container =
        $("auditList");

    if (!container) {
        return;
    }

    const allEvents =
        dashboardData?.audit || [];

    if (!allEvents.length) {

        container.innerHTML = `
            <div class="empty-state">
                No audit events available.
            </div>
        `;

        return;
    }


    /* -------------------------------------------------
       FILTER BY TICKET
    ------------------------------------------------- */

    let events = allEvents;

    if (ticketFilter) {

        events =
            allEvents.filter(
                event =>
                    String(
                        event.ticket_id || ""
                    ) === String(ticketFilter)
            );
    }


    /* -------------------------------------------------
       EMPTY FILTER RESULT
    ------------------------------------------------- */

    if (!events.length) {

        container.innerHTML = `
            <div class="empty-state">

                No audit events found for
                <strong>
                    ${escapeHTML(ticketFilter)}
                </strong>

            </div>
        `;

        return;
    }


    /* -------------------------------------------------
       ORDER CHRONOLOGICALLY
    ------------------------------------------------- */

    events =
        events
            .slice()
            .reverse();


    /* -------------------------------------------------
       HEADER
    ------------------------------------------------- */

    const filterHTML = ticketFilter
        ? `
            <div class="audit-filter">

                <span>
                    Showing:
                    <strong>
                        ${escapeHTML(ticketFilter)}
                    </strong>
                </span>

                <button
                    class="audit-clear-btn"
                    onclick="clearAuditFilter()"
                >
                    SHOW ALL
                </button>

            </div>
        `
        : `
            <div class="audit-filter">

                <span>
                    Showing latest
                    <strong>
                        ${events.length}
                    </strong>
                    events
                </span>

            </div>
        `;


    /* -------------------------------------------------
       EVENTS
    ------------------------------------------------- */

    const eventsHTML =
        events
            .map(
                (event, index) => {

                    const step =
                        event.step ||
                        "SYSTEM";

                    const status =
                        event.status ||
                        "UNKNOWN";

                    const ticket =
                        event.ticket_id ||
                        "";

                    const timestamp =
                        event.timestamp ||
                        event.created_at ||
                        event.time ||
                        "";

                    const message =
                        event.message ||
                        event.reason ||
                        event.details ||
                        "";


                    const statusClass =
                        getAuditStatusClass(
                            status
                        );


                    return `
                        <div
                            class="audit-event"
                            onclick="
                                showDecision(
                                    '${escapeHTML(ticket)}'
                                )
                            "
                        >

                            <div class="audit-dot"></div>

                            <div class="audit-event-content">

                                <div class="audit-event-top">

                                    <div class="audit-step">
                                        ${escapeHTML(step)}
                                    </div>

                                    <div
                                        class="
                                            audit-status
                                            ${statusClass}
                                        "
                                    >
                                        ${escapeHTML(status)}
                                    </div>

                                </div>


                                ${
                                    ticket
                                        ? `
                                            <div class="audit-ticket">
                                                ${escapeHTML(ticket)}
                                            </div>
                                        `
                                        : ""
                                }


                                ${
                                    message
                                        ? `
                                            <div class="audit-message">
                                                ${escapeHTML(message)}
                                            </div>
                                        `
                                        : ""
                                }


                                ${
                                    timestamp
                                        ? `
                                            <div class="audit-time">
                                                ${escapeHTML(
                                                    formatAuditTime(
                                                        timestamp
                                                    )
                                                )}
                                            </div>
                                        `
                                        : ""
                                }

                            </div>

                        </div>
                    `;
                }
            )
            .join("");


    container.innerHTML =
        filterHTML +
        eventsHTML;
}


/* =====================================================
   AUDIT STATUS
===================================================== */

function getAuditStatusClass(status) {

    const value =
        String(status)
            .toUpperCase();

    if (
        value.includes("PASS") ||
        value.includes("APPROVED") ||
        value.includes("CREATED") ||
        value.includes("ENRICHED")
    ) {
        return "status-success";
    }

    if (
        value.includes("PENDING") ||
        value.includes("SKIPPED")
    ) {
        return "status-warning";
    }

    if (
        value.includes("REJECT") ||
        value.includes("FAIL") ||
        value.includes("QUARANTINE")
    ) {
        return "status-danger";
    }

    return "status-muted";
}


/* =====================================================
   AUDIT TIME
===================================================== */

function formatAuditTime(value) {

    if (!value) {
        return "";
    }

    try {

        const date =
            new Date(value);

        if (
            Number.isNaN(
                date.getTime()
            )
        ) {
            return String(value);
        }

        return date.toLocaleString();

    }
    catch {
        return String(value);
    }
}


/* =====================================================
   CLEAR AUDIT FILTER
===================================================== */

function clearAuditFilter() {

    renderAudit();

}


/* =====================================================
   GLOBAL ERROR
===================================================== */

function showGlobalError(message) {

    console.error(
        "Dashboard:",
        message
    );

    const container =
        $("breakdownList");

    if (!container) {
        return;
    }

    container.innerHTML = `
        <div class="error-state">

            Dashboard API connection failed.

            <br><br>

            ${escapeHTML(message)}

            <br><br>

            Click Refresh to retry.

        </div>
    `;
}


/* =====================================================
   NAVIGATION
===================================================== */

document
    .querySelectorAll(".nav-item")
    .forEach(
        item => {

            item.addEventListener(
                "click",
                () => {

                    document
                        .querySelectorAll(
                            ".nav-item"
                        )
                        .forEach(
                            nav =>
                                nav.classList.remove(
                                    "active"
                                )
                        );

                    item.classList.add(
                        "active"
                    );
                }
            );
        }
    );


/* =====================================================
   KEYBOARD SHORTCUT
   R = Refresh
===================================================== */

document.addEventListener(
    "keydown",
    event => {

        if (
            event.key.toLowerCase()
            === "r"
            &&
            ![
                "INPUT",
                "TEXTAREA"
            ].includes(
                document.activeElement.tagName
            )
        ) {

            loadDashboard();
        }
    }
);


/* =====================================================
   AUTO REFRESH
===================================================== */

setInterval(
    loadDashboard,
    30000
);


/* =====================================================
   START
===================================================== */
/* =====================================================
   NEW TICKET MODAL
===================================================== */

function openNewTicketModal() {

    const modal =
        document.getElementById(
            "newTicketModal"
        );

    if (modal) {
        modal.style.display = "flex";
    }

    const error =
        document.getElementById(
            "newTicketError"
        );

    if (error) {
        error.textContent = "";
    }
}


function closeNewTicketModal() {

    const modal =
        document.getElementById(
            "newTicketModal"
        );

    if (modal) {
        modal.style.display = "none";
    }
}


/* =====================================================
   CREATE NEW TICKET
===================================================== */

async function submitNewTicket(event) {

    event.preventDefault();

    const errorBox =
        document.getElementById(
            "newTicketError"
        );

    if (errorBox) {
        errorBox.textContent = "";
    }


    const ticket = {

        ticket_id:
            document.getElementById(
                "newTicketId"
            ).value.trim(),

        vehicle:
            document.getElementById(
                "newVehicle"
            ).value.trim(),

        driver_id:
            document.getElementById(
                "newDriverId"
            ).value.trim(),

        origin_hub:
            document.getElementById(
                "newOriginHub"
            ).value.trim(),

        destination:
            document.getElementById(
                "newDestination"
            ).value.trim(),

        client:
            document.getElementById(
                "newClient"
            ).value.trim(),

        severity:
            document.getElementById(
                "newSeverity"
            ).value,

        distance_from_hub_km:
            Number(
                document.getElementById(
                    "newDistance"
                ).value
            ),

        issue:
            document.getElementById(
                "newIssue"
            ).value.trim()
    };


    /* =================================================
       CLIENT-SIDE VALIDATION
    ================================================= */

    if (
        !ticket.ticket_id ||
        !ticket.vehicle ||
        !ticket.driver_id ||
        !ticket.origin_hub ||
        !ticket.destination ||
        !ticket.client ||
        !ticket.issue
    ) {

        if (errorBox) {
            errorBox.textContent =
                "Please fill all required fields.";
        }

        return;
    }


    if (
        !/^TKT-[A-Za-z0-9_-]+$/
            .test(ticket.ticket_id)
    ) {

        if (errorBox) {
            errorBox.textContent =
                "Ticket ID must start with TKT-.";
        }

        return;
    }


    if (
        !Number.isFinite(
            ticket.distance_from_hub_km
        ) ||
        ticket.distance_from_hub_km < 0
    ) {

        if (errorBox) {
            errorBox.textContent =
                "Distance must be a valid positive number.";
        }

        return;
    }


    /* =================================================
       SUBMIT
    ================================================= */

    const submitButton =
        document.querySelector(
            ".modal-submit"
        );

    if (submitButton) {

        submitButton.disabled =
            true;

        submitButton.textContent =
            "CREATING...";
    }


    try {

        const response =
            await fetch(
                "/api/tickets",
                {
                    method: "POST",

                    headers: {

                        "Content-Type":
                            "application/json",

                        "Authorization":
                            `Bearer ${API_TOKEN}`
                    },

                    body:
                        JSON.stringify(ticket)
                }
            );


        const result =
            await response.json();


        if (
            !response.ok ||
            !result.success
        ) {

            throw new Error(
                result.message ||
                "Ticket creation failed."
            );
        }


        alert(
            `✓ ${ticket.ticket_id} created successfully.`
        );


        closeNewTicketModal();


        document
            .getElementById(
                "newTicketForm"
            )
            ?.reset();


        await loadDashboard();


        showDecision(
            ticket.ticket_id
        );

    }
    catch (error) {

        console.error(
            "New ticket error:",
            error
        );

        if (errorBox) {

            errorBox.textContent =
                error.message ||
                "Could not create ticket.";
        }

    }
    finally {

        if (submitButton) {

            submitButton.disabled =
                false;

            submitButton.textContent =
                "CREATE TICKET";
        }
    }
}


/* =====================================================
   CLOSE MODAL ON BACKDROP CLICK
===================================================== */

document.addEventListener(
    "click",
    event => {

        const modal =
            document.getElementById(
                "newTicketModal"
            );

        if (
            modal &&
            event.target === modal
        ) {

            closeNewTicketModal();
        }
    }
);
document.addEventListener(
    
    "DOMContentLoaded",
    loadDashboard
);
function openNewTicketModal() {
    const modal = document.getElementById("newTicketModal");

    if (!modal) {
        console.error("newTicketModal not found");
        return;
    }

    modal.style.display = "flex";
}


function closeNewTicketModal() {
    const modal = document.getElementById("newTicketModal");

    if (modal) {
        modal.style.display = "none";
    }
}
/* =====================================================
   NEW BREAKDOWN MODAL
===================================================== */

window.openNewTicketModal = function () {

    console.log("Opening New Breakdown modal...");

    const modal =
        document.getElementById(
            "newTicketModal"
        );

    if (!modal) {

        console.error(
            "ERROR: newTicketModal not found."
        );

        return;
    }

    modal.style.display = "flex";

    document.body.style.overflow =
        "hidden";
};


window.closeNewTicketModal = function () {

    const modal =
        document.getElementById(
            "newTicketModal"
        );

    if (!modal) {
        return;
    }

    modal.style.display = "none";

    document.body.style.overflow =
        "";
};


/* =====================================================
   CLOSE MODAL WITH ESC
===================================================== */

document.addEventListener(
    "keydown",
    function (event) {

        if (event.key === "Escape") {

            window.closeNewTicketModal();

        }

    }
);


/* =====================================================
   CLOSE WHEN CLICKING OUTSIDE
===================================================== */

document.addEventListener(
    "click",
    function (event) {

        const modal =
            document.getElementById(
                "newTicketModal"
            );

        if (
            modal &&
            event.target === modal
        ) {

            window.closeNewTicketModal();

        }

    }
);