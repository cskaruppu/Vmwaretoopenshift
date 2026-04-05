"""
VMware to OpenShift Virtualization - Migration Dashboard
Flask-based web application for tracking VM migration status
"""

import json
import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, g, jsonify, render_template, request

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("DASHBOARD_SECRET_KEY", "change-me-in-production")
app.config["DATABASE"] = os.environ.get("DASHBOARD_DB", "migration.db")
API_KEY = os.environ.get("DASHBOARD_API_KEY", "change-me-in-production")


# --- Database helpers ---
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS vms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            uuid TEXT,
            guest_os TEXT,
            cpu_count INTEGER DEFAULT 0,
            memory_mb INTEGER DEFAULT 0,
            total_disk_gb REAL DEFAULT 0,
            ip_address TEXT,
            esxi_hostname TEXT,
            folder TEXT,
            migration_eligible INTEGER DEFAULT 1,
            ineligible_reason TEXT,
            migration_status TEXT DEFAULT 'pending',
            migration_id TEXT,
            snow_cr_number TEXT,
            snow_inc_number TEXT,
            source_vcenter TEXT,
            dest_cluster TEXT,
            dest_namespace TEXT,
            dest_ip_address TEXT,
            migration_start_time TEXT,
            migration_end_time TEXT,
            validation_status TEXT,
            monitoring_enabled INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS migration_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vm_name TEXT NOT NULL,
            migration_id TEXT,
            event_type TEXT NOT NULL,
            status TEXT NOT NULL,
            message TEXT,
            details TEXT,
            timestamp TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS batch_migrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id TEXT UNIQUE,
            total_vms INTEGER DEFAULT 0,
            migrated INTEGER DEFAULT 0,
            failed INTEGER DEFAULT 0,
            in_progress INTEGER DEFAULT 0,
            pending INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending',
            started_at TEXT,
            completed_at TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)
    db.commit()


def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-API-Key", "")
        if key != API_KEY:
            return jsonify({"error": "Invalid API key"}), 401
        return f(*args, **kwargs)
    return decorated


# --- Web Routes ---
@app.route("/")
def index():
    db = get_db()
    stats = {
        "total": db.execute("SELECT COUNT(*) FROM vms").fetchone()[0],
        "migrated": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='completed'").fetchone()[0],
        "in_progress": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status IN ('starting','preparing','migrating')").fetchone()[0],
        "failed": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='failed'").fetchone()[0],
        "pending": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='pending'").fetchone()[0],
        "rolled_back": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='rolled_back'").fetchone()[0],
        "validated": db.execute("SELECT COUNT(*) FROM vms WHERE validation_status='passed'").fetchone()[0],
    }
    vms = db.execute("SELECT * FROM vms ORDER BY updated_at DESC").fetchall()
    recent_events = db.execute(
        "SELECT * FROM migration_events ORDER BY timestamp DESC LIMIT 50"
    ).fetchall()
    return render_template("dashboard.html", stats=stats, vms=vms, events=recent_events)


# --- API Routes ---
@app.route("/api/v1/discovery", methods=["POST"])
@require_api_key
def api_discovery():
    data = request.get_json()
    db = get_db()
    for vm in data.get("vms", []):
        db.execute("""
            INSERT INTO vms (name, uuid, guest_os, cpu_count, memory_mb, total_disk_gb,
                           ip_address, esxi_hostname, folder, migration_eligible, ineligible_reason,
                           migration_status, source_vcenter)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            ON CONFLICT(name) DO UPDATE SET
                uuid=excluded.uuid, guest_os=excluded.guest_os,
                cpu_count=excluded.cpu_count, memory_mb=excluded.memory_mb,
                total_disk_gb=excluded.total_disk_gb, ip_address=excluded.ip_address,
                esxi_hostname=excluded.esxi_hostname, folder=excluded.folder,
                migration_eligible=excluded.migration_eligible,
                ineligible_reason=excluded.ineligible_reason,
                source_vcenter=excluded.source_vcenter,
                updated_at=datetime('now')
        """, (
            vm["name"], vm.get("uuid"), vm.get("guest_os"),
            vm.get("cpu_count", 0), vm.get("memory_mb", 0),
            vm.get("total_disk_gb", 0), vm.get("ip_address"),
            vm.get("esxi_hostname"), vm.get("folder"),
            1 if vm.get("migration_eligible", True) else 0,
            vm.get("ineligible_reason"),
            data.get("vcenter", "")
        ))
    db.commit()
    db.execute("""
        INSERT INTO migration_events (vm_name, event_type, status, message)
        VALUES ('SYSTEM', 'discovery', 'completed', ?)
    """, (f"Discovered {data.get('total_vms_discovered', 0)} VMs",))
    db.commit()
    return jsonify({"status": "ok", "vms_imported": len(data.get("vms", []))})


@app.route("/api/v1/migration/status", methods=["POST"])
@require_api_key
def api_migration_status():
    data = request.get_json()
    db = get_db()
    vm_name = data.get("vm_name", "")
    status = data.get("status", "")
    migration_id = data.get("migration_id", "")

    update_fields = {"migration_status": status, "migration_id": migration_id}
    if status == "starting":
        update_fields["migration_start_time"] = data.get("timestamp")
        update_fields["dest_cluster"] = data.get("destination", {}).get("cluster", "")
        update_fields["dest_namespace"] = data.get("destination", {}).get("namespace", "")
    elif status == "completed":
        update_fields["migration_end_time"] = data.get("timestamp")

    set_clause = ", ".join(f"{k}=?" for k in update_fields)
    values = list(update_fields.values()) + [vm_name]
    db.execute(f"UPDATE vms SET {set_clause}, updated_at=datetime('now') WHERE name=?", values)

    db.execute("""
        INSERT INTO migration_events (vm_name, migration_id, event_type, status, message, timestamp)
        VALUES (?, ?, 'migration', ?, ?, ?)
    """, (vm_name, migration_id, status, data.get("message", ""), data.get("timestamp")))
    db.commit()
    return jsonify({"status": "ok"})


@app.route("/api/v1/migration/validation", methods=["POST"])
@require_api_key
def api_migration_validation():
    data = request.get_json()
    db = get_db()
    db.execute("""
        UPDATE vms SET validation_status=?, dest_ip_address=?, monitoring_enabled=0,
                       updated_at=datetime('now')
        WHERE name=?
    """, (data.get("status", ""), ",".join(data.get("ip_addresses", [])), data.get("vm_name", "")))
    db.execute("""
        INSERT INTO migration_events (vm_name, event_type, status, message, details)
        VALUES (?, 'validation', ?, 'Post-migration validation', ?)
    """, (data.get("vm_name", ""), data.get("status", ""), json.dumps(data)))
    db.commit()
    return jsonify({"status": "ok"})


@app.route("/api/v1/migration/snow", methods=["POST"])
@require_api_key
def api_migration_snow():
    data = request.get_json()
    db = get_db()
    vm_name = data.get("vm_name", "")
    if data.get("action") == "change_request_created":
        db.execute("UPDATE vms SET snow_cr_number=?, updated_at=datetime('now') WHERE name=?",
                   (data.get("snow_cr_number"), vm_name))
    db.execute("""
        INSERT INTO migration_events (vm_name, migration_id, event_type, status, message)
        VALUES (?, ?, 'servicenow', ?, ?)
    """, (vm_name, data.get("migration_id"), data.get("action"),
          f"SNOW CR: {data.get('snow_cr_number', 'N/A')}"))
    db.commit()
    return jsonify({"status": "ok"})


@app.route("/api/v1/migration/batch", methods=["POST"])
@require_api_key
def api_batch_migration():
    data = request.get_json()
    db = get_db()
    action = data.get("action", "")
    if action == "batch_started":
        batch_id = f"batch-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        db.execute("""
            INSERT INTO batch_migrations (batch_id, total_vms, pending, status, started_at)
            VALUES (?, ?, ?, 'in_progress', ?)
        """, (batch_id, data.get("total_vms", 0), data.get("total_vms", 0), data.get("timestamp")))
    elif action == "batch_completed":
        db.execute("""
            UPDATE batch_migrations SET migrated=?, failed=?, status='completed',
                                       completed_at=? WHERE status='in_progress'
        """, (data.get("migrated", 0), data.get("failed", 0), data.get("timestamp")))
    db.commit()
    return jsonify({"status": "ok"})


@app.route("/api/v1/stats", methods=["GET"])
def api_stats():
    db = get_db()
    stats = {
        "total": db.execute("SELECT COUNT(*) FROM vms").fetchone()[0],
        "migrated": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='completed'").fetchone()[0],
        "in_progress": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status IN ('starting','preparing','migrating')").fetchone()[0],
        "failed": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='failed'").fetchone()[0],
        "pending": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='pending'").fetchone()[0],
        "rolled_back": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='rolled_back'").fetchone()[0],
        "validated": db.execute("SELECT COUNT(*) FROM vms WHERE validation_status='passed'").fetchone()[0],
    }
    return jsonify(stats)


@app.route("/api/v1/vms", methods=["GET"])
def api_vms():
    db = get_db()
    vms = db.execute("SELECT * FROM vms ORDER BY updated_at DESC").fetchall()
    return jsonify([dict(vm) for vm in vms])


@app.route("/api/v1/events", methods=["GET"])
def api_events():
    db = get_db()
    limit = request.args.get("limit", 100, type=int)
    events = db.execute(
        "SELECT * FROM migration_events ORDER BY timestamp DESC LIMIT ?", (limit,)
    ).fetchall()
    return jsonify([dict(e) for e in events])


# --- AI Assistant Proxy ---
@app.route("/api/v1/assistant/chat", methods=["POST"])
def api_assistant_chat():
    """Proxy chat requests to the AI assistant API running on port 5001,
    or return a helpful message if the assistant isn't running."""
    import requests as req
    data = request.get_json()
    assistant_url = os.environ.get("ASSISTANT_URL", "http://localhost:5001")
    try:
        resp = req.post(
            f"{assistant_url}/api/v1/assistant/chat",
            json=data,
            timeout=120,
        )
        return jsonify(resp.json()), resp.status_code
    except req.ConnectionError:
        return jsonify({
            "response": "The AI Assistant is not running. Start it with:\n\n"
                        "  export ANTHROPIC_API_KEY='your-key'\n"
                        "  ./scripts/run_assistant.sh --api\n\n"
                        "Then try again.",
            "tools_used": [],
            "session_id": data.get("session_id", ""),
        })
    except req.Timeout:
        return jsonify({
            "response": "The AI Assistant took too long to respond. Try a simpler question.",
            "tools_used": [],
            "session_id": data.get("session_id", ""),
        })


# --- Initialize ---
with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
