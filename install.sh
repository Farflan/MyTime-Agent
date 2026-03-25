#!/usr/bin/env bash
set -euo pipefail

AGENT_DIR="$HOME/target-agent"
SYSTEMD_DIR="$HOME/.config/systemd/user"
BIN="$HOME/.local/bin/target"

echo "🎯 Installing Target Schedule Agent…"

# 1. Create bin wrapper
mkdir -p "$HOME/.local/bin"
cat > "$BIN" <<EOF
#!/usr/bin/env bash
source "$AGENT_DIR/venv/bin/activate"
python "$AGENT_DIR/target.py" "\$@"
EOF
chmod +x "$BIN"
echo "✓ Created $BIN"

# 2. Install systemd user units
mkdir -p "$SYSTEMD_DIR"
cp "$AGENT_DIR"/target-*.service "$AGENT_DIR"/target-*.timer "$SYSTEMD_DIR/"
systemctl --user daemon-reload

systemctl --user enable --now target-notify.timer
systemctl --user enable --now target-sync.timer
echo "✓ Systemd timers enabled (notify every 10 min, sync daily at 8 AM)"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo " Run: target setup   ← enter your credentials"
echo " Then: target sync   ← fetch your schedule"
echo " Then: target schedule"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "Make sure ~/.local/bin is in your PATH:"
echo "  echo 'export PATH=\$HOME/.local/bin:\$PATH' >> ~/.bashrc && source ~/.bashrc"
