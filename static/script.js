// script.js — Frontend logic for CloudWatch Guard dashboard

let formInitialized = false;

async function loadDashboard() {
    try {
        const response = await fetch("/api/status");
        const data = await response.json();

        if (data.error) {
            showMessage("AWS Error: " + data.error, true);
            return;
        }

        renderSummary(data.instances, data.settings.cpu_threshold);
        renderTable(data.instances, data.settings.cpu_threshold);
        renderLogs(data.logs);

        // Populate form fields on first load so user edits aren't overwritten while typing
        if (!formInitialized) {
            document.getElementById("cpu-threshold").value = data.settings.cpu_threshold;
            document.getElementById("idle-minutes").value = data.settings.idle_minutes;
            document.getElementById("auto-enabled").checked = data.settings.auto_enabled;
            formInitialized = true;
        }

        const now = new Date().toLocaleTimeString();
        document.getElementById("last-updated").textContent = "Last updated at " + now;
    } catch (err) {
        showMessage("Unable to reach Flask backend server.", true);
    }
}

function renderSummary(instances, threshold) {
    const total = instances.length;
    const running = instances.filter(i => i.state === "running").length;
    const stopped = instances.filter(i => i.state === "stopped").length;
    const idleEligible = instances.filter(
        i => i.state === "running" && !i.protected && i.cpu !== null && i.cpu < threshold
    ).length;

    document.getElementById("total-count").textContent = total;
    document.getElementById("running-count").textContent = running;
    document.getElementById("stopped-count").textContent = stopped;
    document.getElementById("idle-count").textContent = idleEligible;
}

function renderTable(instances, threshold) {
    const tbody = document.getElementById("instance-table-body");

    if (!instances.length) {
        tbody.innerHTML = '<tr><td colspan="7" class="empty-row">No EC2 instances found in this region.</td></tr>';
        return;
    }

    tbody.innerHTML = instances.map(inst => {
        const isRunning = inst.state === "running";
        const isStopped = inst.state === "stopped";

        let stateClass = "pill-yellow";
        if (isRunning) stateClass = "pill-green";
        if (isStopped) stateClass = "pill-red";

        let cpuDisplay = "—";
        let idleTag = "";

        if (isRunning) {
            if (inst.cpu === null) {
                cpuDisplay = "Collecting...";
            } else {
                cpuDisplay = inst.cpu + "%";
                if (inst.cpu < threshold && !inst.protected) {
                    idleTag = '<span class="idle-tag">Idle</span>';
                }
            }
        }

        const protectionBadge = inst.protected
            ? '<span class="pill pill-blue">Protected</span>'
            : '<span class="text-muted">Auto-Managed</span>';

        let actionButton = '<span class="text-muted">In Progress...</span>';
        if (isRunning) {
            actionButton = `<button class="btn btn-small btn-danger" onclick="controlInstance('${inst.id}', 'stop')">Stop</button>`;
        } else if (isStopped) {
            actionButton = `<button class="btn btn-small btn-success" onclick="controlInstance('${inst.id}', 'start')">Start</button>`;
        }

        return `
            <tr>
                <td><strong>${escapeHtml(inst.name)}</strong></td>
                <td><code>${escapeHtml(inst.id)}</code></td>
                <td>${escapeHtml(inst.type)}</td>
                <td><span class="pill ${stateClass}">${escapeHtml(inst.state)}</span></td>
                <td>${cpuDisplay}${idleTag}</td>
                <td>${protectionBadge}</td>
                <td>${actionButton}</td>
            </tr>
        `;
    }).join("");
}

function renderLogs(logs) {
    const list = document.getElementById("log-list");
    if (!logs || !logs.length) {
        list.innerHTML = "<li>No actions recorded yet.</li>";
        return;
    }

    list.innerHTML = logs.map(entry =>
        `<li><span class="log-time">[${escapeHtml(entry.time)}]</span> ${escapeHtml(entry.message)}</li>`
    ).join("");
}

async function controlInstance(instanceId, action) {
    showMessage(`Sending ${action.toUpperCase()} request for ${instanceId}...`, false);
    try {
        const res = await fetch(`/api/instance/${instanceId}/${action}`, { method: "POST" });
        const data = await res.json();
        if (data.error) {
            showMessage("Action failed: " + data.error, true);
        } else {
            showMessage(data.message, false);
        }
        loadDashboard();
    } catch (err) {
        showMessage("Request failed. Check server connection.", true);
    }
}

function showMessage(text, isError) {
    const msg = document.getElementById("status-msg");
    msg.textContent = text;
    msg.style.color = isError ? "#b91c1c" : "#15803d";
}

function escapeHtml(value) {
    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

// Save Auto-Shutdown Policy
document.getElementById("settings-form").addEventListener("submit", async (event) => {
    event.preventDefault();

    const payload = {
        cpu_threshold: document.getElementById("cpu-threshold").value,
        idle_minutes: document.getElementById("idle-minutes").value,
        auto_enabled: document.getElementById("auto-enabled").checked,
    };

    try {
        const res = await fetch("/api/settings", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (data.error) {
            showMessage(data.error, true);
            return;
        }
        showMessage("Policy updated successfully.", false);
        loadDashboard();
    } catch (err) {
        showMessage("Failed to save policy.", true);
    }
});

// Trigger Immediate Idle Check
document.getElementById("check-now-btn").addEventListener("click", async () => {
    showMessage("Checking running instances against CPU threshold...", false);
    try {
        const res = await fetch("/api/check-now", { method: "POST" });
        const data = await res.json();

        if (data.error) {
            showMessage("Check failed: " + data.error, true);
        } else if (data.stopped && data.stopped.length > 0) {
            showMessage(`Auto-shutdown stopped ${data.stopped.length} idle instance(s).`, false);
        } else {
            showMessage("Idle check complete: no unprotected idle instances found.", false);
        }
        loadDashboard();
    } catch (err) {
        showMessage("Idle check request failed.", true);
    }
});

document.getElementById("refresh-btn").addEventListener("click", loadDashboard);

// Initial load + auto-refresh every 30 seconds
loadDashboard();
setInterval(loadDashboard, 30000);
