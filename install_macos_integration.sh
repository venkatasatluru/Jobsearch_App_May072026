#!/bin/zsh
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
DESKTOP_DIR="$HOME/Desktop"
LAUNCH_AGENTS_DIR="$HOME/Library/LaunchAgents"
LOG_DIR="$HOME/Library/Logs/jobsearch_app"
OUTPUT_DIR="$HOME/Documents/JobSearchAppExports"

mkdir -p "$LAUNCH_AGENTS_DIR" "$LOG_DIR" "$OUTPUT_DIR"

cat > "$DESKTOP_DIR/Job App.command" <<EOF
#!/bin/zsh
cd "$PROJECT_DIR"
python3 "$PROJECT_DIR/job_app.py"
EOF

cat > "$DESKTOP_DIR/Set Apify Token.command" <<EOF
#!/bin/zsh
cd "$PROJECT_DIR"
python3 "$PROJECT_DIR/set_apify_token.py"
echo ""
echo "Press Enter to close..."
read
EOF

chmod +x "$DESKTOP_DIR/Job App.command" "$DESKTOP_DIR/Set Apify Token.command"

cat > "$LAUNCH_AGENTS_DIR/com.atluru.jobsearch-app.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.atluru.jobsearch-app</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/zsh</string>
        <string>$PROJECT_DIR/run_scheduled_fetch.sh</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>StartCalendarInterval</key>
    <array>
        <dict>
            <key>Hour</key>
            <integer>9</integer>
            <key>Minute</key>
            <integer>0</integer>
        </dict>
        <dict>
            <key>Hour</key>
            <integer>13</integer>
            <key>Minute</key>
            <integer>0</integer>
        </dict>
        <dict>
            <key>Hour</key>
            <integer>17</integer>
            <key>Minute</key>
            <integer>0</integer>
        </dict>
    </array>
    <key>StandardOutPath</key>
    <string>$LOG_DIR/launchd.out.log</string>
    <key>StandardErrorPath</key>
    <string>$LOG_DIR/launchd.err.log</string>
    <key>WorkingDirectory</key>
    <string>$PROJECT_DIR</string>
</dict>
</plist>
EOF

launchctl bootstrap "gui/$(id -u)" "$LAUNCH_AGENTS_DIR/com.atluru.jobsearch-app.plist" 2>/dev/null || true
launchctl kickstart -k "gui/$(id -u)/com.atluru.jobsearch-app" 2>/dev/null || true

echo "Installed desktop launchers and scheduled job."
echo "Desktop launcher: $DESKTOP_DIR/Job App.command"
echo "Token helper: $DESKTOP_DIR/Set Apify Token.command"
echo "LaunchAgent: $LAUNCH_AGENTS_DIR/com.atluru.jobsearch-app.plist"
