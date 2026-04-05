#!/bin/bash
# =============================================================================
# VMware to OpenShift Virtualization - Migration Environment Setup
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

echo "============================================"
echo " VM Migration Automation - Setup"
echo "============================================"

# --- Install Ansible Collections ---
echo ""
echo "[1/5] Installing Ansible collections..."
ansible-galaxy collection install -r "$PROJECT_DIR/ansible/requirements.yml" --force

# --- Install Python dependencies ---
echo ""
echo "[2/5] Installing Python dependencies..."
pip install -r "$PROJECT_DIR/dashboard/requirements.txt"
pip install pyvmomi kubernetes requests

# --- Create report output directory ---
echo ""
echo "[3/5] Creating directories..."
mkdir -p /tmp/migration_reports

# --- Setup vault (interactive) ---
echo ""
echo "[4/5] Vault setup..."
VAULT_FILE="$PROJECT_DIR/ansible/group_vars/all/vault.yml"
if [ ! -f "$VAULT_FILE" ]; then
    echo "  Creating vault file from example..."
    cp "$VAULT_FILE.example" "$VAULT_FILE"
    echo "  IMPORTANT: Edit $VAULT_FILE with your credentials"
    echo "  Then encrypt it with: ansible-vault encrypt $VAULT_FILE"
else
    echo "  Vault file already exists: $VAULT_FILE"
fi

# --- Verify connectivity ---
echo ""
echo "[5/5] Verification..."
echo "  Ansible version: $(ansible --version | head -1)"
echo "  Python version: $(python3 --version)"
echo ""
echo "============================================"
echo " Setup complete!"
echo "============================================"
echo ""
echo "Next steps:"
echo "  1. Edit ansible/group_vars/all/main.yml with your environment details"
echo "  2. Edit ansible/group_vars/all/vault.yml with credentials"
echo "  3. Encrypt vault: ansible-vault encrypt ansible/group_vars/all/vault.yml"
echo "  4. Run discovery: ansible-playbook ansible/playbooks/01_discover_vms.yml"
echo "  5. Start dashboard: cd dashboard && python app.py"
echo ""
