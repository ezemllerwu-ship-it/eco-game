#!/bin/bash
# Adds a "Climate Futures" shortcut to the Pi's desktop and app menu.
#   ./install.sh            shortcut only (phones can connect while the full-screen app is open)
#   ./install.sh --service  also keep the server running in the background, so phones can connect any time
set -e
APP="$(cd "$(dirname "$0")" && pwd)"
chmod +x "$APP/start_kiosk.sh" "$APP/server.py"

if ! command -v chromium >/dev/null && ! command -v chromium-browser >/dev/null; then
  echo "The full-screen app needs Chromium, which isn't installed. Installing it now (asks for your password)..."
  sudo apt-get install -y chromium
fi

mkdir -p "$HOME/.local/share/applications" "$HOME/Desktop"
cat > "$HOME/.local/share/applications/climate-futures.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Climate Futures
Comment=US Warming Futures, full screen
Exec=$APP/start_kiosk.sh
Icon=weather-few-clouds
Terminal=false
Categories=Education;Science;
EOF
cp "$HOME/.local/share/applications/climate-futures.desktop" "$HOME/Desktop/climate-futures.desktop"
chmod +x "$HOME/Desktop/climate-futures.desktop"
gio set "$HOME/Desktop/climate-futures.desktop" metadata::trusted true 2>/dev/null || true
echo "Added the Climate Futures shortcut to the desktop and the app menu."

if [ "$1" = "--service" ]; then
  mkdir -p "$HOME/.config/systemd/user"
  cat > "$HOME/.config/systemd/user/climate-futures.service" <<EOF
[Unit]
Description=US Warming Futures server (port 8080)
After=network-online.target

[Service]
ExecStart=/usr/bin/python3 $APP/server.py
Restart=on-failure

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now climate-futures.service
  echo "The server now starts whenever you log in. Stop it with: systemctl --user disable --now climate-futures"
fi
