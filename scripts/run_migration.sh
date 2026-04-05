#!/bin/bash
# =============================================================================
# VMware to OpenShift Virtualization - Migration Runner
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ANSIBLE_DIR="$PROJECT_DIR/ansible"
PLAYBOOK_DIR="$ANSIBLE_DIR/playbooks"
INVENTORY="$ANSIBLE_DIR/inventory/hosts.yml"
VAULT_PASS_FILE="${ANSIBLE_VAULT_PASSWORD_FILE:-}"

usage() {
    cat << EOF
Usage: $(basename "$0") <command> [options]

Commands:
  discover                     Discover VMs from VMware vCenter
  migrate <vm-name>            Migrate a single VM
  batch <plan-file>            Batch migrate VMs from a plan file
  validate [vm-name]           Validate migrated VM(s)
  monitor [vm-name]            Setup monitoring for migrated VM(s)
  rollback <vm-name> <mig-id>  Rollback a migration
  dashboard                    Start the migration dashboard
  status                       Show current migration status

Options:
  --vault-pass <file>          Path to vault password file
  -v, --verbose                Enable verbose output
  -h, --help                   Show this help

Examples:
  $(basename "$0") discover
  $(basename "$0") migrate my-vm-01
  $(basename "$0") batch migration_plan.yml
  $(basename "$0") rollback my-vm-01 my-vm-01-1234567890
  $(basename "$0") dashboard
EOF
    exit 0
}

ANSIBLE_ARGS=()
if [ -n "$VAULT_PASS_FILE" ]; then
    ANSIBLE_ARGS+=(--vault-password-file "$VAULT_PASS_FILE")
fi

VERBOSE=false

# Parse global options
while [[ $# -gt 0 ]]; do
    case "$1" in
        --vault-pass)
            ANSIBLE_ARGS+=(--vault-password-file "$2")
            shift 2
            ;;
        -v|--verbose)
            ANSIBLE_ARGS+=(-vvv)
            VERBOSE=true
            shift
            ;;
        -h|--help)
            usage
            ;;
        *)
            break
            ;;
    esac
done

COMMAND="${1:-help}"
shift || true

case "$COMMAND" in
    discover)
        echo ">>> Discovering VMs from VMware vCenter..."
        ansible-playbook "$PLAYBOOK_DIR/01_discover_vms.yml" \
            -i "$INVENTORY" "${ANSIBLE_ARGS[@]}"
        echo ">>> Discovery complete. Check /tmp/migration_reports/"
        ;;

    migrate)
        VM_NAME="${1:?ERROR: VM name required. Usage: $0 migrate <vm-name>}"
        echo ">>> Migrating VM: $VM_NAME"
        ansible-playbook "$PLAYBOOK_DIR/02_migrate_vm.yml" \
            -i "$INVENTORY" \
            -e "vm_name=$VM_NAME" \
            "${ANSIBLE_ARGS[@]}"
        echo ">>> Migration complete for $VM_NAME"
        ;;

    batch)
        PLAN_FILE="${1:?ERROR: Plan file required. Usage: $0 batch <plan-file>}"
        echo ">>> Starting batch migration from plan: $PLAN_FILE"
        ansible-playbook "$PLAYBOOK_DIR/03_batch_migrate.yml" \
            -i "$INVENTORY" \
            -e "@$PLAN_FILE" \
            "${ANSIBLE_ARGS[@]}"
        echo ">>> Batch migration complete"
        ;;

    validate)
        if [ -n "${1:-}" ]; then
            echo ">>> Validating VM: $1"
            ansible-playbook "$PLAYBOOK_DIR/04_validate_all.yml" \
                -i "$INVENTORY" \
                -e "vm_name=$1" \
                "${ANSIBLE_ARGS[@]}"
        else
            echo ">>> Validating all migrated VMs..."
            ansible-playbook "$PLAYBOOK_DIR/04_validate_all.yml" \
                -i "$INVENTORY" \
                "${ANSIBLE_ARGS[@]}"
        fi
        ;;

    monitor)
        if [ -n "${1:-}" ]; then
            echo ">>> Setting up monitoring for VM: $1"
            ansible-playbook "$PLAYBOOK_DIR/05_setup_monitoring.yml" \
                -i "$INVENTORY" \
                -e "vm_name=$1" \
                "${ANSIBLE_ARGS[@]}"
        else
            echo ">>> Setting up monitoring for all migrated VMs..."
            ansible-playbook "$PLAYBOOK_DIR/05_setup_monitoring.yml" \
                -i "$INVENTORY" \
                "${ANSIBLE_ARGS[@]}"
        fi
        ;;

    rollback)
        VM_NAME="${1:?ERROR: VM name required. Usage: $0 rollback <vm-name> <migration-id>}"
        MIG_ID="${2:?ERROR: Migration ID required. Usage: $0 rollback <vm-name> <migration-id>}"
        echo ">>> Rolling back migration for $VM_NAME (ID: $MIG_ID)"
        ansible-playbook "$PLAYBOOK_DIR/06_rollback_vm.yml" \
            -i "$INVENTORY" \
            -e "vm_name=$VM_NAME" \
            -e "migration_id=$MIG_ID" \
            "${ANSIBLE_ARGS[@]}"
        echo ">>> Rollback complete for $VM_NAME"
        ;;

    dashboard)
        echo ">>> Starting Migration Dashboard..."
        echo ">>> Access at http://localhost:5000"
        cd "$PROJECT_DIR/dashboard"
        python app.py
        ;;

    status)
        echo ">>> Fetching migration status..."
        curl -s http://localhost:5000/api/v1/stats 2>/dev/null | python3 -m json.tool || \
            echo "Dashboard not running. Start it with: $0 dashboard"
        ;;

    help|*)
        usage
        ;;
esac
