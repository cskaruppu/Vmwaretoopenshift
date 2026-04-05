# VMware to OpenShift Virtualization - Automated VM Migration

Automated VM migration from VMware vSphere to Red Hat OpenShift Virtualization using Ansible Automation Platform (AAP), with integrated ITSM (ServiceNow), monitoring (Prometheus/Grafana), and a custom migration dashboard.

## Architecture Overview

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────────┐
│  VMware vCenter  │────▶│  Ansible Automation   │────▶│ OpenShift Virtulztn │
│  (Source)         │     │  Platform (AAP)       │     │ (Destination)       │
└─────────────────┘     └──────────┬───────────┘     └─────────────────────┘
                                   │
                    ┌──────────────┼──────────────┐
                    ▼              ▼              ▼
             ┌───────────┐ ┌───────────┐ ┌───────────────┐
             │ ServiceNow│ │ Dashboard │ │  Prometheus/  │
             │  (ITSM)   │ │  (Web UI) │ │   Grafana     │
             └───────────┘ └───────────┘ └───────────────┘
```

## Components

| Component | Description |
|-----------|-------------|
| **AI Migration Assistant** | Claude-powered chatbot for natural language migration control |
| **Ansible Playbooks** | Discovery, migration, validation, rollback |
| **AAP Workflows** | Orchestrated multi-step migration workflows |
| **Migration Dashboard** | Real-time web UI with embedded AI chat panel |
| **ServiceNow Integration** | Automated change requests, incident management |
| **Monitoring** | Prometheus metrics + Grafana dashboards for migrated VMs |

## Prerequisites

- Red Hat OpenShift Container Platform 4.12+ with OpenShift Virtualization operator
- VMware vCenter 7.0+ with admin access
- Ansible Automation Platform 2.4+
- ServiceNow instance (for ITSM integration)
- Python 3.9+ with required libraries
- Anthropic API key (for AI Migration Assistant)

### Required Ansible Collections

```bash
ansible-galaxy collection install community.vmware
ansible-galaxy collection install kubernetes.core
ansible-galaxy collection install kubevirt.core
ansible-galaxy collection install servicenow.itsm
ansible-galaxy collection install community.general
```

## Quick Start

### 1. Configure Inventory and Credentials

```bash
# Copy and edit the inventory
cp ansible/inventory/hosts.yml.example ansible/inventory/hosts.yml

# Configure vault for secrets
ansible-vault create ansible/group_vars/all/vault.yml
```

### 2. Run VM Discovery

```bash
ansible-playbook ansible/playbooks/01_discover_vms.yml -i ansible/inventory/hosts.yml
```

### 3. Execute Migration

```bash
# Single VM migration
ansible-playbook ansible/playbooks/02_migrate_vm.yml \
  -i ansible/inventory/hosts.yml \
  -e "vm_name=my-vm-01"

# Batch migration
ansible-playbook ansible/playbooks/03_batch_migrate.yml \
  -i ansible/inventory/hosts.yml \
  -e "@migration_plan.yml"
```

### 4. Launch Dashboard

```bash
cd dashboard
pip install -r requirements.txt
python app.py
# Access at http://localhost:5000
```

### 5. Launch AI Migration Assistant

```bash
# Terminal mode (interactive CLI chat)
export ANTHROPIC_API_KEY="your-api-key"
./scripts/run_assistant.sh --cli

# API mode (for dashboard integration)
export ANTHROPIC_API_KEY="your-api-key"
./scripts/run_assistant.sh --api
# Then open the dashboard and click the AI chat button (bottom-right)
```

The AI Assistant understands natural language and can:
- "Show me the migration status" - queries dashboard stats
- "List all failed VMs" - filters and displays failed migrations
- "Migrate web-server-01 to OpenShift" - triggers a full migration workflow
- "Generate a migration report" - creates a comprehensive status report
- "Rollback the migration for db-server-02" - initiates safe rollback

## Project Structure

```
├── ansible/
│   ├── inventory/              # Inventory files
│   ├── group_vars/             # Variable files and vault
│   ├── roles/
│   │   ├── vmware_discovery/   # Discover VMs from vCenter
│   │   ├── vm_migration/       # Core migration logic (MTV/CDI)
│   │   ├── migration_validation/ # Post-migration validation
│   │   ├── servicenow_integration/ # ITSM automation
│   │   └── monitoring_setup/   # Prometheus/Grafana setup
│   ├── playbooks/              # Executable playbooks
│   ├── workflows/              # AAP workflow definitions
│   └── callback_plugins/       # Custom callback for dashboard
├── assistant/                  # AI Migration Assistant (Claude-powered)
│   ├── migration_assistant.py  # Tool-use agent with 12 migration tools
│   └── requirements.txt        # anthropic SDK + dependencies
├── dashboard/                  # Web-based migration dashboard
│   ├── static/                 # CSS, JS, images
│   ├── templates/              # HTML templates (with embedded AI chat)
│   └── api/                    # REST API backend
├── monitoring/
│   ├── prometheus/             # Prometheus configs
│   └── grafana/                # Grafana dashboards
├── diagrams/                   # Architecture diagrams
├── scripts/                    # Helper scripts
└── docs/                       # Documentation
```

## AAP Workflow

The migration is orchestrated through AAP workflow templates:

1. **Pre-Migration** - Discovery, validation, SNOW change request
2. **Migration** - Export VM, convert disk, import to OCP-V
3. **Post-Migration** - Validation, monitoring setup, SNOW update
4. **Rollback** - Automated rollback on failure

## Dashboard Features

- Real-time migration status per VM
- Source (VMware) vs Destination (OCP-V) comparison
- Migration progress bars and statistics
- ServiceNow ticket tracking
- Alerting and notifications

## License

Apache License 2.0
