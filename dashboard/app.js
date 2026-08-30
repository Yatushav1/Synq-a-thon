const API = "/api/dashboard";

let dashboardData = null;


/* =====================================================
   HELPERS
===================================================== */

function $(id) {
    return document.getElementById(id);
}


function escapeHTML(value) {

    if (value === null || value === undefined) {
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

    return (
        item?.ticket_id ||
        item?.ticketId ||
        item?.id ||
        "UNKNOWN"
    );
}


function getVehicle(item) {

    return (
        item?.vehicle_reg ||
        item?.vehicle ||
        item?.replacement_vehicle ||
        item?.replacement?.vehicle ||
        "Not assigned"
    );
}


/* =====================================================
   LOAD EVERYTHING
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

        renderStats();
        renderBreakdowns();
        renderApprovals();
        renderQuarantine();
        renderAudit();

        $("lastUpdated").textContent =
            "Updated " +
            new Date().toLocaleTimeString();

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

    $("inputTickets").textContent =
        stats.input_tickets ?? 0;

    $("totalTickets").textContent =
        stats.tickets ?? 0;

    $("workOrders").textContent =
        stats.work_orders ?? 0;

    $("pendingApprovals").textContent =
        stats.pending_approvals ?? 0;

    $("duplicates").textContent =
        stats.duplicates ?? 0;

    $("quarantineCount").textContent =
        stats.quarantine ?? 0;

    $("ruleRejected").textContent =
        stats.rule_rejected ?? 0;

    $("auditEvents").textContent =
        stats.audit_events ?? 0;
}

/* =====================================================
   BREAKDOWNS
===================================================== */

function renderBreakdowns() {

    const container =
        $("breakdownList");

    const orders =
        dashboardData?.work_orders || [];

    $("breakdownCount").textContent =
        orders.length;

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
                            "application/json"
                    },

                    body: JSON.stringify({
                        ticket_id:
                            ticketId
                    })
                }
            );

        const result =
            await response.json();

        if (!response.ok || !result.success) {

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

        console.error(error);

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
                            "application/json"
                    },

                    body: JSON.stringify({
                        ticket_id:
                            ticketId
                    })
                }
            );

        const result =
            await response.json();

        if (!response.ok || !result.success) {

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
            `✓ ${ticketId} rejected.`
        );

        await loadDashboard();

    }
    catch (error) {

        console.error(error);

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

    const order =
        orders.find(
            item =>
                getTicketId(item)
                === String(ticketId)
        );

    if (!order) {

        $("selectedTicketLabel").textContent =
            ticketId;

        $("decisionDetails").innerHTML = `
            <div class="decision-empty">
                <div class="decision-icon">
                    !
                </div>

                <h4>
                    Decision data unavailable
                </h4>

                <p>
                    No work-order evidence was found
                    for this ticket.
                </p>
            </div>
        `;

        return;
    }

    $("selectedTicketLabel").textContent =
        ticketId;


    const vehicle =
        getVehicle(order);

    const replacement =
        order.replacement || {};

    const homeHub =
        replacement.home_hub ||
        order.home_hub ||
        "Unknown";

    const year =
        replacement.year ||
        order.year ||
        "—";


    $("decisionDetails").innerHTML = `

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

                    Ticket:
                    ${escapeHTML(ticketId)}

                </div>

            </div>


            <div class="rules-list">

                <div class="rule-row">
                    <span class="rule-check">✓</span>
                    Vehicle availability checked
                </div>

                <div class="rule-row">
                    <span class="rule-check">✓</span>
                    Route eligibility checked
                </div>

                <div class="rule-row">
                    <span class="rule-check">✓</span>
                    Seasonal restriction checked
                </div>

                <div class="rule-row">
                    <span class="rule-check">✓</span>
                    Maintenance status checked
                </div>

                <div class="rule-row">
                    <span class="rule-check">✓</span>
                    Active-trip conflict checked
                </div>

                <div class="rule-row">
                    <span class="rule-check">✓</span>
                    Client requirements checked
                </div>

            </div>

        </div>
    `;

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

function renderAudit() {

    const container =
        $("auditList");

    const events =
        dashboardData?.audit || [];

    if (!events.length) {

        container.innerHTML = `
            <div class="empty-state">
                No audit events available.
            </div>
        `;

        return;
    }

    container.innerHTML =
        events
            .slice()
            .reverse()
            .slice(0, 20)
            .map(
                event => {

                    const step =
                        event.step ||
                        "SYSTEM";

                    const status =
                        event.status ||
                        "";

                    const ticket =
                        event.ticket_id ||
                        "";

                    return `
                        <div class="audit-event">

                            <div class="audit-dot"></div>

                            <div>

                                <div class="audit-step">
                                    ${escapeHTML(step)}
                                </div>

                                <div class="audit-status">
                                    ${escapeHTML(status)}
                                </div>

                                <div class="audit-ticket">
                                    ${escapeHTML(ticket)}
                                </div>

                            </div>

                        </div>
                    `;
                }
            )
            .join("");
}


/* =====================================================
   GLOBAL ERROR
===================================================== */

function showGlobalError(message) {

    console.error(
        "Dashboard:",
        message
    );

    $("breakdownList").innerHTML = `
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

document.addEventListener(
    "DOMContentLoaded",
    loadDashboard
);