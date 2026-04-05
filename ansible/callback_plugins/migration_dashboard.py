"""
Ansible Callback Plugin - Migration Dashboard
Sends real-time migration events to the dashboard API.
"""

import json
import os

import requests
from ansible.plugins.callback import CallbackBase

DOCUMENTATION = """
    name: migration_dashboard
    type: notification
    short_description: Sends migration events to the dashboard API
    description:
        - Posts playbook events to the VM Migration Dashboard REST API
    requirements:
        - requests library
    options:
        dashboard_url:
            description: URL of the migration dashboard
            env:
                - name: MIGRATION_DASHBOARD_URL
            default: http://localhost:5000
        api_key:
            description: API key for dashboard authentication
            env:
                - name: MIGRATION_DASHBOARD_API_KEY
            default: ""
"""


class CallbackModule(CallbackBase):
    CALLBACK_VERSION = 2.0
    CALLBACK_TYPE = "notification"
    CALLBACK_NAME = "migration_dashboard"
    CALLBACK_NEEDS_ENABLED = True

    def __init__(self):
        super().__init__()
        self.dashboard_url = os.environ.get("MIGRATION_DASHBOARD_URL", "http://localhost:5000")
        self.api_key = os.environ.get("MIGRATION_DASHBOARD_API_KEY", "")
        self.headers = {
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
        }

    def _post_event(self, endpoint, data):
        try:
            url = f"{self.dashboard_url}/api/v1/{endpoint}"
            requests.post(url, json=data, headers=self.headers, timeout=5)
        except Exception as e:
            self._display.warning(f"Dashboard callback error: {e}")

    def v2_playbook_on_play_start(self, play):
        self._post_event("events", {
            "event_type": "play_start",
            "vm_name": "SYSTEM",
            "status": "started",
            "message": f"Play started: {play.get_name()}",
        })

    def v2_runner_on_ok(self, result):
        task_name = result._task.get_name()
        host = result._host.get_name()
        vm_name = result._result.get("ansible_facts", {}).get("vm_name", "")
        migration_id = result._result.get("ansible_facts", {}).get("migration_id", "")

        if "migration" in task_name.lower() or "migrate" in task_name.lower():
            self._post_event("migration/status", {
                "vm_name": vm_name or host,
                "migration_id": migration_id,
                "status": "in_progress",
                "message": f"Task completed: {task_name}",
            })

    def v2_runner_on_failed(self, result, ignore_errors=False):
        if ignore_errors:
            return
        task_name = result._task.get_name()
        host = result._host.get_name()
        error_msg = result._result.get("msg", "Unknown error")
        self._post_event("migration/status", {
            "vm_name": host,
            "status": "failed",
            "message": f"Task failed: {task_name} - {error_msg}",
        })

    def v2_playbook_on_stats(self, stats):
        hosts = sorted(stats.processed.keys())
        summary = {}
        for h in hosts:
            s = stats.summarize(h)
            summary[h] = s
        self._post_event("events", {
            "event_type": "playbook_complete",
            "vm_name": "SYSTEM",
            "status": "completed",
            "message": f"Playbook finished. Hosts: {len(hosts)}",
            "details": json.dumps(summary),
        })
