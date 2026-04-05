"""
VMware to OpenShift Virtualization - AI Migration Assistant
Powered by Claude API with tool use for intelligent migration orchestration.

This assistant can:
- Discover VMs from VMware vCenter
- Plan and execute migrations
- Check migration status in real-time
- Query the dashboard for statistics
- Create ServiceNow change requests
- Troubleshoot migration issues
- Generate migration reports
- Rollback failed migrations
"""

import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime

import anthropic

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
MODEL = "claude-opus-4-6"
MAX_TOKENS = 16000
DASHBOARD_DB = os.environ.get("DASHBOARD_DB", "../dashboard/migration.db")
ANSIBLE_DIR = os.environ.get("ANSIBLE_DIR", "../ansible")
INVENTORY = os.path.join(ANSIBLE_DIR, "inventory/hosts.yml")

SYSTEM_PROMPT = """\
You are the VM Migration Assistant — an AI-powered operator that helps teams \
migrate virtual machines from VMware vSphere to Red Hat OpenShift Virtualization.

You have access to the following tools:
- **get_migration_stats**: Get overall migration dashboard statistics
- **list_vms**: List all VMs with their migration status
- **get_vm_details**: Get detailed info for a specific VM
- **run_discovery**: Trigger VMware VM discovery via Ansible
- **migrate_vm**: Start migration of a specific VM
- **batch_migrate**: Start batch migration of multiple VMs
- **validate_vm**: Run post-migration validation on a VM
- **rollback_migration**: Rollback a failed migration
- **get_recent_events**: Get recent migration activity events
- **run_ansible_playbook**: Run any migration playbook with parameters
- **check_openshift_vms**: Check running VMs on OpenShift Virtualization
- **generate_report**: Generate a migration status report

Guidelines:
- Always check current status before recommending actions.
- Warn before destructive operations (rollback, batch migrate).
- Provide clear summaries with numbers and percentages.
- If a migration fails, suggest troubleshooting steps before rollback.
- Use tables and structured output for readability.
"""

# ---------------------------------------------------------------------------
# Tool Definitions
# ---------------------------------------------------------------------------
TOOLS = [
    {
        "name": "get_migration_stats",
        "description": "Get overall migration statistics from the dashboard — total VMs, migrated, in-progress, failed, pending, validated counts.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "list_vms",
        "description": "List all VMs tracked in the migration dashboard. Optionally filter by migration status.",
        "input_schema": {
            "type": "object",
            "properties": {
                "status_filter": {
                    "type": "string",
                    "description": "Filter by migration status: pending, migrating, completed, failed, rolled_back, or 'all' for everything.",
                    "enum": ["all", "pending", "starting", "preparing", "migrating", "completed", "failed", "rolled_back"],
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of VMs to return. Default 50.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "get_vm_details",
        "description": "Get detailed information about a specific VM including source/destination details, migration status, SNOW tickets, and validation results.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vm_name": {
                    "type": "string",
                    "description": "Name of the VM to look up.",
                },
            },
            "required": ["vm_name"],
        },
    },
    {
        "name": "run_discovery",
        "description": "Trigger VM discovery from VMware vCenter. Scans vCenter and populates the dashboard with VM inventory.",
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "migrate_vm",
        "description": "Start migration of a single VM from VMware to OpenShift Virtualization. Creates a SNOW change request, executes the migration, validates, and sets up monitoring.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vm_name": {
                    "type": "string",
                    "description": "Name of the VM to migrate.",
                },
                "target_namespace": {
                    "type": "string",
                    "description": "Target OpenShift namespace. Default: migrated-vms.",
                },
                "storage_class": {
                    "type": "string",
                    "description": "Storage class to use. Default: ocs-storagecluster-ceph-rbd.",
                },
            },
            "required": ["vm_name"],
        },
    },
    {
        "name": "batch_migrate",
        "description": "Start batch migration of multiple VMs. Processes VMs in configurable batch sizes with throttling between batches.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vm_names": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of VM names to migrate.",
                },
                "batch_size": {
                    "type": "integer",
                    "description": "Number of VMs to process per batch. Default: 5.",
                },
            },
            "required": ["vm_names"],
        },
    },
    {
        "name": "validate_vm",
        "description": "Run post-migration validation on a migrated VM — checks VM existence, running state, CPU, memory, storage PVCs, network, and guest agent.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vm_name": {
                    "type": "string",
                    "description": "Name of the VM to validate.",
                },
            },
            "required": ["vm_name"],
        },
    },
    {
        "name": "rollback_migration",
        "description": "Rollback a failed migration — deletes OCP-V resources and restores the VMware snapshot. Use with caution.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vm_name": {
                    "type": "string",
                    "description": "Name of the VM to rollback.",
                },
                "migration_id": {
                    "type": "string",
                    "description": "Migration ID to rollback.",
                },
            },
            "required": ["vm_name", "migration_id"],
        },
    },
    {
        "name": "get_recent_events",
        "description": "Get recent migration activity events from the dashboard — shows what happened recently across all migrations.",
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Number of recent events to return. Default: 20.",
                },
                "vm_name": {
                    "type": "string",
                    "description": "Filter events for a specific VM (optional).",
                },
            },
            "required": [],
        },
    },
    {
        "name": "run_ansible_playbook",
        "description": "Run an Ansible playbook with custom extra variables. For advanced operations not covered by other tools.",
        "input_schema": {
            "type": "object",
            "properties": {
                "playbook": {
                    "type": "string",
                    "description": "Playbook filename (e.g., '01_discover_vms.yml', '05_setup_monitoring.yml').",
                    "enum": [
                        "01_discover_vms.yml",
                        "02_migrate_vm.yml",
                        "03_batch_migrate.yml",
                        "04_validate_all.yml",
                        "05_setup_monitoring.yml",
                        "06_rollback_vm.yml",
                    ],
                },
                "extra_vars": {
                    "type": "object",
                    "description": "Extra variables to pass to the playbook as key-value pairs.",
                },
            },
            "required": ["playbook"],
        },
    },
    {
        "name": "check_openshift_vms",
        "description": "Check the current state of VirtualMachines running on OpenShift Virtualization via oc/kubectl.",
        "input_schema": {
            "type": "object",
            "properties": {
                "namespace": {
                    "type": "string",
                    "description": "OpenShift namespace to check. Default: migrated-vms.",
                },
            },
            "required": [],
        },
    },
    {
        "name": "generate_report",
        "description": "Generate a comprehensive migration status report with statistics, per-VM status, and timeline.",
        "input_schema": {
            "type": "object",
            "properties": {
                "format": {
                    "type": "string",
                    "description": "Report format: 'text' for console, 'json' for structured data.",
                    "enum": ["text", "json"],
                },
            },
            "required": [],
        },
    },
]


# ---------------------------------------------------------------------------
# Tool Implementations
# ---------------------------------------------------------------------------
def _get_db():
    """Get a connection to the dashboard database."""
    db_path = os.path.abspath(DASHBOARD_DB)
    if not os.path.exists(db_path):
        return None
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def tool_get_migration_stats(**kwargs):
    db = _get_db()
    if not db:
        return {"error": "Dashboard database not found. Run the dashboard first or run discovery."}
    try:
        stats = {
            "total": db.execute("SELECT COUNT(*) FROM vms").fetchone()[0],
            "migrated": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='completed'").fetchone()[0],
            "in_progress": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status IN ('starting','preparing','migrating')").fetchone()[0],
            "failed": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='failed'").fetchone()[0],
            "pending": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='pending'").fetchone()[0],
            "rolled_back": db.execute("SELECT COUNT(*) FROM vms WHERE migration_status='rolled_back'").fetchone()[0],
            "validated": db.execute("SELECT COUNT(*) FROM vms WHERE validation_status='passed'").fetchone()[0],
        }
        if stats["total"] > 0:
            stats["migration_progress_pct"] = round(stats["migrated"] / stats["total"] * 100, 1)
        else:
            stats["migration_progress_pct"] = 0.0
        return stats
    finally:
        db.close()


def tool_list_vms(status_filter="all", limit=50, **kwargs):
    db = _get_db()
    if not db:
        return {"error": "Dashboard database not found."}
    try:
        if status_filter and status_filter != "all":
            rows = db.execute(
                "SELECT name, guest_os, cpu_count, memory_mb, total_disk_gb, ip_address, "
                "migration_status, validation_status, snow_cr_number, dest_namespace, updated_at "
                "FROM vms WHERE migration_status=? ORDER BY updated_at DESC LIMIT ?",
                (status_filter, limit),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT name, guest_os, cpu_count, memory_mb, total_disk_gb, ip_address, "
                "migration_status, validation_status, snow_cr_number, dest_namespace, updated_at "
                "FROM vms ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return {"vms": [dict(r) for r in rows], "count": len(rows)}
    finally:
        db.close()


def tool_get_vm_details(vm_name, **kwargs):
    db = _get_db()
    if not db:
        return {"error": "Dashboard database not found."}
    try:
        row = db.execute("SELECT * FROM vms WHERE name=?", (vm_name,)).fetchone()
        if not row:
            return {"error": f"VM '{vm_name}' not found in dashboard."}
        events = db.execute(
            "SELECT event_type, status, message, timestamp FROM migration_events "
            "WHERE vm_name=? ORDER BY timestamp DESC LIMIT 10",
            (vm_name,),
        ).fetchall()
        return {"vm": dict(row), "recent_events": [dict(e) for e in events]}
    finally:
        db.close()


def tool_run_discovery(**kwargs):
    return _run_playbook("01_discover_vms.yml")


def tool_migrate_vm(vm_name, target_namespace="migrated-vms", storage_class="ocs-storagecluster-ceph-rbd", **kwargs):
    extra_vars = {
        "vm_name": vm_name,
        "vm_namespace": target_namespace,
        "storage_class": storage_class,
    }
    return _run_playbook("02_migrate_vm.yml", extra_vars)


def tool_batch_migrate(vm_names, batch_size=5, **kwargs):
    extra_vars = {
        "vm_list": vm_names,
        "batch_size": batch_size,
    }
    return _run_playbook("03_batch_migrate.yml", extra_vars)


def tool_validate_vm(vm_name, **kwargs):
    extra_vars = {"vm_name": vm_name}
    return _run_playbook("04_validate_all.yml", extra_vars)


def tool_rollback_migration(vm_name, migration_id, **kwargs):
    extra_vars = {"vm_name": vm_name, "migration_id": migration_id}
    return _run_playbook("06_rollback_vm.yml", extra_vars)


def tool_get_recent_events(limit=20, vm_name=None, **kwargs):
    db = _get_db()
    if not db:
        return {"error": "Dashboard database not found."}
    try:
        if vm_name:
            rows = db.execute(
                "SELECT vm_name, event_type, status, message, timestamp "
                "FROM migration_events WHERE vm_name=? ORDER BY timestamp DESC LIMIT ?",
                (vm_name, limit),
            ).fetchall()
        else:
            rows = db.execute(
                "SELECT vm_name, event_type, status, message, timestamp "
                "FROM migration_events ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return {"events": [dict(r) for r in rows], "count": len(rows)}
    finally:
        db.close()


def tool_run_ansible_playbook(playbook, extra_vars=None, **kwargs):
    return _run_playbook(playbook, extra_vars)


def tool_check_openshift_vms(namespace="migrated-vms", **kwargs):
    try:
        result = subprocess.run(
            ["oc", "get", "vm,vmi", "-n", namespace, "-o", "wide"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            return {"output": result.stdout, "namespace": namespace}
        return {"error": result.stderr, "hint": "Ensure oc CLI is configured and logged in."}
    except FileNotFoundError:
        return {"error": "oc CLI not found. Install OpenShift CLI or configure KUBECONFIG."}
    except subprocess.TimeoutExpired:
        return {"error": "Command timed out. Check cluster connectivity."}


def tool_generate_report(format="text", **kwargs):
    db = _get_db()
    if not db:
        return {"error": "Dashboard database not found."}
    try:
        stats = tool_get_migration_stats()
        vms = db.execute(
            "SELECT name, guest_os, cpu_count, memory_mb, total_disk_gb, "
            "migration_status, validation_status, snow_cr_number, "
            "migration_start_time, migration_end_time FROM vms ORDER BY name"
        ).fetchall()

        if format == "json":
            return {
                "report_date": datetime.now().isoformat(),
                "summary": stats,
                "vms": [dict(v) for v in vms],
            }

        lines = [
            "=" * 60,
            "  VM Migration Report",
            f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "=" * 60,
            "",
            f"  Total VMs:       {stats.get('total', 0)}",
            f"  Migrated:        {stats.get('migrated', 0)} ({stats.get('migration_progress_pct', 0)}%)",
            f"  In Progress:     {stats.get('in_progress', 0)}",
            f"  Pending:         {stats.get('pending', 0)}",
            f"  Failed:          {stats.get('failed', 0)}",
            f"  Rolled Back:     {stats.get('rolled_back', 0)}",
            f"  Validated:       {stats.get('validated', 0)}",
            "",
            "-" * 60,
            f"  {'VM Name':<25} {'Status':<15} {'Validation':<12} {'SNOW CR':<15}",
            "-" * 60,
        ]
        for v in vms:
            v = dict(v)
            lines.append(
                f"  {v['name']:<25} {v['migration_status']:<15} "
                f"{(v.get('validation_status') or '-'):<12} {(v.get('snow_cr_number') or '-'):<15}"
            )
        lines.append("=" * 60)
        return {"report": "\n".join(lines)}
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _run_playbook(playbook, extra_vars=None):
    """Execute an Ansible playbook and return the result."""
    playbook_path = os.path.join(os.path.abspath(ANSIBLE_DIR), "playbooks", playbook)
    if not os.path.exists(playbook_path):
        return {"error": f"Playbook not found: {playbook_path}"}

    cmd = [
        "ansible-playbook", playbook_path,
        "-i", os.path.abspath(INVENTORY),
    ]
    if extra_vars:
        cmd.extend(["-e", json.dumps(extra_vars)])

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=600,
            cwd=os.path.abspath(ANSIBLE_DIR),
        )
        return {
            "playbook": playbook,
            "return_code": result.returncode,
            "stdout_tail": result.stdout[-2000:] if result.stdout else "",
            "stderr_tail": result.stderr[-1000:] if result.stderr else "",
            "success": result.returncode == 0,
        }
    except subprocess.TimeoutExpired:
        return {"error": f"Playbook {playbook} timed out (10m limit)."}
    except FileNotFoundError:
        return {"error": "ansible-playbook not found. Install Ansible."}


TOOL_DISPATCH = {
    "get_migration_stats": tool_get_migration_stats,
    "list_vms": tool_list_vms,
    "get_vm_details": tool_get_vm_details,
    "run_discovery": tool_run_discovery,
    "migrate_vm": tool_migrate_vm,
    "batch_migrate": tool_batch_migrate,
    "validate_vm": tool_validate_vm,
    "rollback_migration": tool_rollback_migration,
    "get_recent_events": tool_get_recent_events,
    "run_ansible_playbook": tool_run_ansible_playbook,
    "check_openshift_vms": tool_check_openshift_vms,
    "generate_report": tool_generate_report,
}


def execute_tool(name: str, tool_input: dict) -> str:
    """Execute a tool by name and return the result as a JSON string."""
    func = TOOL_DISPATCH.get(name)
    if not func:
        return json.dumps({"error": f"Unknown tool: {name}"})
    try:
        result = func(**tool_input)
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        return json.dumps({"error": str(e)})


# ---------------------------------------------------------------------------
# Agentic Loop
# ---------------------------------------------------------------------------
def run_assistant():
    """Run the interactive AI migration assistant."""
    client = anthropic.Anthropic()
    messages = []

    print("=" * 60)
    print("  VM Migration AI Assistant")
    print("  VMware → OpenShift Virtualization")
    print("  Powered by Claude")
    print("=" * 60)
    print()
    print("  I can help you discover, migrate, validate, and monitor")
    print("  your VMs. Ask me anything about your migration project.")
    print()
    print("  Examples:")
    print("    - 'Show me the migration status'")
    print("    - 'List all pending VMs'")
    print("    - 'Migrate web-server-01 to OpenShift'")
    print("    - 'What VMs have failed?'")
    print("    - 'Generate a migration report'")
    print("    - 'Validate all migrated VMs'")
    print()
    print("  Type 'exit' or 'quit' to end the session.")
    print("-" * 60)
    print()

    while True:
        try:
            user_input = input("\033[94mYou:\033[0m ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("exit", "quit", "bye"):
            print("\nGoodbye! Happy migrating!")
            break

        messages.append({"role": "user", "content": user_input})

        # Agentic loop — keep going until Claude stops calling tools
        while True:
            response = client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                thinking={"type": "adaptive"},
                tools=TOOLS,
                messages=messages,
            )

            # Process response content
            assistant_text_parts = []
            tool_use_blocks = []

            for block in response.content:
                if block.type == "thinking":
                    pass  # Internal reasoning — not shown to user
                elif block.type == "text":
                    assistant_text_parts.append(block.text)
                elif block.type == "tool_use":
                    tool_use_blocks.append(block)

            # Show any text output
            if assistant_text_parts:
                full_text = "\n".join(assistant_text_parts)
                print(f"\n\033[92mAssistant:\033[0m {full_text}\n")

            # Append assistant response to history
            messages.append({"role": "assistant", "content": response.content})

            # If no tool calls, we're done with this turn
            if response.stop_reason != "tool_use":
                break

            # Execute tools and feed results back
            tool_results = []
            for tool_block in tool_use_blocks:
                print(f"  \033[93m⚙ Running tool: {tool_block.name}...\033[0m")
                result = execute_tool(tool_block.name, tool_block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_block.id,
                    "content": result,
                })

            messages.append({"role": "user", "content": tool_results})
            # Loop continues — Claude will process tool results


# ---------------------------------------------------------------------------
# Flask API endpoint for dashboard integration
# ---------------------------------------------------------------------------
def create_api_app():
    """Create a Flask app that exposes the assistant as an API."""
    from flask import Flask, jsonify, request as flask_request

    app = Flask(__name__)
    client = anthropic.Anthropic()

    # Per-session conversation storage (in production, use Redis or similar)
    sessions = {}

    @app.route("/api/v1/assistant/chat", methods=["POST"])
    def chat():
        data = flask_request.get_json()
        user_message = data.get("message", "")
        session_id = data.get("session_id", "default")

        if session_id not in sessions:
            sessions[session_id] = []

        messages = sessions[session_id]
        messages.append({"role": "user", "content": user_message})

        # Agentic loop
        all_text = []
        tools_used = []
        max_iterations = 10

        for _ in range(max_iterations):
            response = client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                thinking={"type": "adaptive"},
                tools=TOOLS,
                messages=messages,
            )

            for block in response.content:
                if block.type == "text":
                    all_text.append(block.text)
                elif block.type == "tool_use":
                    tools_used.append(block.name)

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason != "tool_use":
                break

            tool_results = []
            tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
            for tool_block in tool_use_blocks:
                result = execute_tool(tool_block.name, tool_block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_block.id,
                    "content": result,
                })
            messages.append({"role": "user", "content": tool_results})

        sessions[session_id] = messages

        return jsonify({
            "response": "\n".join(all_text),
            "tools_used": tools_used,
            "session_id": session_id,
        })

    @app.route("/api/v1/assistant/sessions/<session_id>", methods=["DELETE"])
    def clear_session(session_id):
        sessions.pop(session_id, None)
        return jsonify({"status": "cleared"})

    return app


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--api":
        app = create_api_app()
        port = int(os.environ.get("ASSISTANT_PORT", 5001))
        print(f"Starting AI Assistant API on port {port}...")
        app.run(host="0.0.0.0", port=port, debug=True)
    else:
        run_assistant()
