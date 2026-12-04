# US Warming Futures on the Raspberry Pi

Runs the climate simulator (`../climate_predictions.html`) on the Pi, full screen on its touch display, and
lets phones or laptops on the same Wi-Fi open it too. Every open copy stays in sync: flip a law on a phone
and the Pi's screen shows the change (and jumps to that tab).

## Install (once)

```bash
cd ~/eco-game/climate_data/predictions/pi_app
./install.sh            # adds a "Climate Futures" shortcut to the desktop and app menu
./install.sh --service  # optional: keep the server running so phones can connect any time
```

Needs Python 3 (already on the Pi) and Chromium. If Chromium is missing, `install.sh` installs it and asks
for your password once. Phones and laptops need only a web browser.

## Full screen on the Pi

Tap the **Climate Futures** shortcut (or run `./start_kiosk.sh`). The page fills the screen with one tab
at a time: Forecast, Compare, Plan, Tipping, Degrees, Regions and About. **Exit** (top
right) closes it.

Text size is worked out from the screen's size. To change it: `SCALE=1.4 ./start_kiosk.sh` (bigger number,
bigger text).

## From a phone or laptop (Wi-Fi)

While the full-screen app is open, or if you installed with `--service`, open the address shown at the top
right of the Pi's screen (also on its About tab), for example `http://192.168.68.78:8080`. `http://pitest.local:8080` also works
on most laptops and iPhones. The phone gets the normal page with a "Linked to the Pi screen" dot in
the top bar.

What syncs: region, highlighted plan, which plans are shown, chart view, year, every law switch and the
random futures (so both screens show the same numbers). Which dropdowns are open stays separate on each device.

Run just the server, without the full-screen browser: `python3 server.py`.

## Files

- `server.py`: web server and sync (Python standard library only). Port 8080, or set `PORT`.
- `start_kiosk.sh`: starts the server if needed and opens Chromium in kiosk mode.
- `install.sh`: desktop shortcut, plus the optional background service.
- `shared_state.json`: last shared settings, created on first use.
- Logs: `/tmp/climate-futures-server.log`, `/tmp/climate-futures-browser.log`.
