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
| **Ansible Playbooks** | Discovery, migration, validation, rollback |
| **AAP Workflows** | Orchestrated multi-step migration workflows |
| **Migration Dashboard** | Real-time web UI for migration tracking |
| **ServiceNow Integration** | Automated change requests, incident management |
| **Monitoring** | Prometheus metrics + Grafana dashboards for migrated VMs |

## Prerequisites

- Red Hat OpenShift Container Platform 4.12+ with OpenShift Virtualization operator
- VMware vCenter 7.0+ with admin access
- Ansible Automation Platform 2.4+
- ServiceNow instance (for ITSM integration)
- Python 3.9+ with required libraries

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
├── dashboard/                  # Web-based migration dashboard
│   ├── static/                 # CSS, JS, images
│   ├── templates/              # HTML templates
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
