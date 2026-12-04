#!/usr/bin/env python3
"""US Warming Futures on the Raspberry Pi.

Serves climate_predictions.html on port 8080 (or $PORT) to the Pi's own screen and to any phone or
laptop on the same Wi-Fi, and keeps every open copy in sync: change a switch on a phone and the
Pi's screen changes too. Standard library only.

  GET  /              the simulator (with a pi-link tag so it knows to sync)
  GET  /api/state     the shared settings
  GET  /api/events    server-sent events: the shared settings every time they change
  GET  /api/info      addresses a phone can use
  POST /api/state     {"from": id, "screen": section id, "state": {...}}
  POST /api/exit      closes the full-screen browser (only from the Pi itself)
"""
import json
import os
import socket
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.normpath(os.path.join(HERE, "..", "climate_predictions.html"))
STATE_FILE = os.path.join(HERE, "shared_state.json")
PORT = int(os.environ.get("PORT", "8080"))
KIOSK_TAG = "climate-futures-kiosk"  # part of the kiosk browser's profile path, used to close it

cond = threading.Condition()
shared = {"rev": 0, "from": None, "screen": None, "state": None}
try:
    with open(STATE_FILE) as f:
        saved = json.load(f)
    if isinstance(saved.get("state"), dict):
        shared["state"] = saved["state"]
except (OSError, ValueError):
    pass


def snapshot():
    with cond:
        return dict(shared, app="climate-futures")


def lan_urls():
    ips = []
    try:
        out = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=2).stdout
        ips = [ip for ip in out.split() if ":" not in ip and not ip.startswith("127.")]
    except (OSError, subprocess.SubprocessError):
        pass
    if not ips:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.255.255.255", 1))
            ips = [s.getsockname()[0]]
            s.close()
        except OSError:
            pass
    urls = ["http://%s:%d/" % (ip, PORT) for ip in ips]
    urls.append("http://%s.local:%d/" % (socket.gethostname(), PORT))
    return urls


class Handler(BaseHTTPRequestHandler):
    server_version = "ClimateFutures/1"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            try:
                with open(PAGE, encoding="utf-8") as f:
                    html = f.read()
            except OSError:
                return self.send_json(500, {"error": "page not found: " + PAGE})
            html = html.replace("<head>", '<head>\n<meta name="pi-link" content="1">', 1)
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/state":
            self.send_json(200, snapshot())
        elif path == "/api/info":
            self.send_json(200, {"urls": lan_urls(), "port": PORT})
        elif path == "/api/events":
            self.events()
        else:
            self.send_json(404, {"error": "not found"})

    def events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        rev = None  # send the current settings straight away so a reconnecting copy catches up
        try:
            while True:
                with cond:
                    cond.wait_for(lambda: shared["rev"] != rev, timeout=15)
                    changed = shared["rev"] != rev
                    snap = dict(shared, app="climate-futures")
                    rev = shared["rev"]
                if changed:
                    self.wfile.write(("data: %s\n\n" % json.dumps(snap)).encode())
                else:
                    self.wfile.write(b": ping\n\n")  # keeps phones from dropping an idle connection
                self.wfile.flush()
        except OSError:
            pass

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(min(length, 65536)) if length else b""
        if path == "/api/state":
            try:
                msg = json.loads(raw or b"{}")
            except ValueError:
                return self.send_json(400, {"error": "bad json"})
            if not isinstance(msg, dict) or not isinstance(msg.get("state"), dict):
                return self.send_json(400, {"error": "state missing"})
            with cond:
                shared["rev"] += 1
                shared["from"] = str(msg.get("from") or "")[:40]
                screen = msg.get("screen")
                shared["screen"] = screen if isinstance(screen, str) and len(screen) < 40 else None
                shared["state"] = msg["state"]
                cond.notify_all()
                to_save = {"state": shared["state"]}
            try:
                with open(STATE_FILE + ".tmp", "w") as f:
                    json.dump(to_save, f)
                os.replace(STATE_FILE + ".tmp", STATE_FILE)
            except OSError:
                pass
            self.send_json(200, {"ok": True})
        elif path == "/api/exit":
            if self.client_address[0] not in ("127.0.0.1", "::1"):
                return self.send_json(403, {"error": "only the Pi itself can close its screen"})
            subprocess.run(["pkill", "-f", KIOSK_TAG], check=False)
            self.send_json(200, {"ok": True})
        else:
            self.send_json(404, {"error": "not found"})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    if not os.path.exists(PAGE):
        raise SystemExit("Can't find the simulator page at " + PAGE)
    srv = Server(("0.0.0.0", PORT), Handler)
    print("US Warming Futures is running. Open it from a phone or laptop on the same Wi-Fi:", flush=True)
    for u in lan_urls():
        print("  " + u, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
