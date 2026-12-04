#!/bin/bash
# Opens US Warming Futures full screen on the Raspberry Pi's display.
# Starts the server too if it isn't already running (phones can connect while this is open).
# Set SCALE=1.5 (for example) to make everything bigger or smaller; by default it is worked out from the screen.
cd "$(dirname "$0")" || exit 1
PORT=${PORT:-8080}
URL="http://127.0.0.1:$PORT"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
export WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}

started=""
if ! curl -fs -o /dev/null "$URL/api/state"; then
  PORT=$PORT python3 server.py >/tmp/climate-futures-server.log 2>&1 &
  started=$!
  for _ in $(seq 1 50); do curl -fs -o /dev/null "$URL/api/state" && break; sleep 0.1; done
fi

if [ -z "$SCALE" ]; then
  # About 165 page pixels per inch of screen, so text reads like a phone's. Uses the size the display reports.
  SCALE=$(wlr-randr 2>/dev/null | python3 -c '
import re, sys
txt = sys.stdin.read()
for block in re.split(r"\n(?=\S)", txt):
    if "Enabled: yes" not in block:
        continue
    mode = re.search(r"(\d+)x(\d+) px[^\n]*current", block)
    size = re.search(r"Physical size: (\d+)x(\d+) mm", block)
    if mode and size and int(size.group(1)) > 0:
        ppi = int(mode.group(1)) / (int(size.group(1)) / 25.4)
        print("%.2f" % max(1.0, min(2.5, ppi / 165)))
        break
')
  SCALE=${SCALE:-1.5}
fi

BROWSER=$(command -v chromium || command -v chromium-browser)
if [ -z "$BROWSER" ]; then
  echo "Chromium isn't installed. Run: sudo apt install chromium" >&2
  [ -n "$started" ] && kill "$started"
  exit 1
fi

"$BROWSER" --kiosk --app="$URL/?kiosk" \
  --user-data-dir="$HOME/.cache/climate-futures-kiosk" \
  --ozone-platform=wayland --force-device-scale-factor="$SCALE" \
  --no-first-run --noerrdialogs --disable-infobars --disable-pinch --password-store=basic \
  --overscroll-history-navigation=0 --disable-features=Translate,TouchpadOverscrollHistoryNavigation \
  >>/tmp/climate-futures-browser.log 2>&1

# the browser closed (Exit button): stop the server only if this script started it
[ -n "$started" ] && kill "$started" 2>/dev/null
exit 0
