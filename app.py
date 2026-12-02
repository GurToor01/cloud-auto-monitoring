"""
app.py
Main Flask application for CloudWatch Guard (UCS531 Cloud Computing Project).
Provides a web dashboard and REST API to monitor AWS EC2 CPU usage and
automatically shut down idle instances.
"""

import json
import os
import threading
import time
from datetime import datetime

from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from aws_helper import get_instances, start_ec2_instance, stop_ec2_instance

# Load settings from .env file
load_dotenv()

app = Flask(__name__)

# Environment configuration
USE_AWS = os.getenv("USE_AWS", "false").lower() == "true"
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
LOG_FILE = "activity_log.json"

# Default auto-shutdown policy (updated live via the dashboard)
policy = {
    "cpu_threshold": 5.0,   # Stop running instances below this average CPU %
    "idle_minutes": 15,     # CloudWatch lookback window (in minutes)
    "auto_enabled": False,  # Enable/disable background auto-shutdown loop
    "check_interval": 60,   # How often (in seconds) background monitor checks
}


# ---------------------------------------------------------------------------
# Activity Log Helpers
# ---------------------------------------------------------------------------

def load_logs():
    """Read recent activity log entries from local JSON file."""
    if not os.path.exists(LOG_FILE):
        return []
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []


def add_log(message):
    """Prepend a timestamped event message to the activity log."""
    logs = load_logs()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logs.insert(0, {"time": timestamp, "message": message})

    # Keep only the 30 most recent entries
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(logs[:30], f, indent=2)


# ---------------------------------------------------------------------------
# Auto-Shutdown Evaluation Logic
# ---------------------------------------------------------------------------

def run_idle_check(trigger_source="Auto-Scheduler"):
    """
    Inspect all running EC2 instances.
    Stop any unprotected instance whose average CPU is below the threshold.
    """
    stopped_ids = []
    instances = get_instances(USE_AWS, AWS_REGION, policy["idle_minutes"])

    for inst in instances:
        # Skip stopped, protected, or newly launched instances without metrics
        if inst["state"] != "running":
            continue
        if inst["protected"]:
            continue
        if inst["cpu"] is None:
            continue

        if inst["cpu"] < policy["cpu_threshold"]:
            stop_ec2_instance(USE_AWS, AWS_REGION, inst["id"])
            stopped_ids.append(inst["id"])
            add_log(
                f"[{trigger_source}] Stopped {inst['name']} ({inst['id']}) — "
                f"Avg CPU {inst['cpu']}% was below {policy['cpu_threshold']}%."
            )

    if not stopped_ids and trigger_source == "Manual Check":
        add_log(
            "[Manual Check] Completed: no idle unprotected instances found."
        )

    return stopped_ids


def background_monitor_loop():
    """Daemon thread that periodically checks for idle instances."""
    while True:
        time.sleep(policy["check_interval"])
        if policy["auto_enabled"]:
            try:
                run_idle_check(trigger_source="Auto-Scheduler")
            except Exception as err:
                add_log(f"[Error] Background check failed: {str(err)}")


# ---------------------------------------------------------------------------
# Web & API Routes
# ---------------------------------------------------------------------------

@app.route("/")
def dashboard():
    """Render the main HTML dashboard."""
    return render_template("index.html", use_aws=USE_AWS, region=AWS_REGION)


@app.route("/api/status", methods=["GET"])
def api_status():
    """Return current instances, active policy, and activity logs as JSON."""
    try:
        instances = get_instances(USE_AWS, AWS_REGION, policy["idle_minutes"])
        return jsonify({
            "instances": instances,
            "settings": policy,
            "logs": load_logs(),
            "mode": "AWS Live" if USE_AWS else "Demo Mode",
        })
    except (ClientError, BotoCoreError) as err:
        return jsonify({"error": str(err)}), 500


@app.route("/api/settings", methods=["POST"])
def api_update_settings():
    """Update CPU threshold, lookback window, and auto-shutdown toggle."""
    data = request.get_json(silent=True) or {}

    try:
        cpu_threshold = float(data.get("cpu_threshold", policy["cpu_threshold"]))
        idle_minutes = int(data.get("idle_minutes", policy["idle_minutes"]))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric values provided."}), 400

    # Keep values within sensible bounds
    policy["cpu_threshold"] = max(1.0, min(95.0, cpu_threshold))
    policy["idle_minutes"] = max(5, min(180, idle_minutes))
    policy["auto_enabled"] = bool(data.get("auto_enabled", False))

    status_label = "ENABLED" if policy["auto_enabled"] else "DISABLED"
    add_log(
        f"[Policy] Auto-shutdown {status_label} "
        f"(Threshold: {policy['cpu_threshold']}%, Window: {policy['idle_minutes']} min)."
    )
    return jsonify({"message": "Policy saved.", "settings": policy})


@app.route("/api/instance/<instance_id>/<action>", methods=["POST"])
def api_instance_action(instance_id, action):
    """Manually start or stop a specific EC2 instance."""
    try:
        if action == "stop":
            stop_ec2_instance(USE_AWS, AWS_REGION, instance_id)
            add_log(f"[Manual] Sent STOP command to {instance_id}.")
        elif action == "start":
            start_ec2_instance(USE_AWS, AWS_REGION, instance_id)
            add_log(f"[Manual] Sent START command to {instance_id}.")
        else:
            return jsonify({"error": "Action must be 'start' or 'stop'."}), 400

        return jsonify({"message": f"Instance {action} command sent."})
    except (ClientError, BotoCoreError) as err:
        return jsonify({"error": str(err)}), 500


@app.route("/api/check-now", methods=["POST"])
def api_check_now():
    """Immediately run an idle-instance sweep (useful during live demos)."""
    try:
        stopped = run_idle_check(trigger_source="Manual Check")
        return jsonify({"stopped": stopped})
    except (ClientError, BotoCoreError) as err:
        return jsonify({"error": str(err)}), 500


if __name__ == "__main__":
    # Launch background monitoring thread
    monitor_thread = threading.Thread(
        target=background_monitor_loop, daemon=True
    )
    monitor_thread.start()

    mode_text = "AWS Live" if USE_AWS else "Local Demo"
    add_log(f"CloudWatch Guard started in {mode_text} mode (Region: {AWS_REGION}).")

    # Bind to 0.0.0.0 so the dashboard is accessible on EC2 public IP
    app.run(host="127.0.0.1", port=5000, debug=False)
