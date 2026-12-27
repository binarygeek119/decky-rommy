#!/usr/bin/env python3
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("ROMM_SITE_PORT", "8765"))
HOST = os.environ.get("ROMM_SITE_HOST", "127.0.0.1")


def _find_config_file():
    candidates = []
    # Decky settings env (when launched by plugin)
    settings_dir = os.environ.get("DECKY_PLUGIN_SETTINGS_DIR")
    if settings_dir:
        candidates.append(os.path.join(settings_dir, "romm.json"))
    homes = []
    for h in (os.path.expanduser("~"), "/home/deck"):
        if h and h not in homes:
            homes.append(h)
    for home in homes:
        for name in ("decky-rommy", "decky-romm"):
            candidates.append(os.path.join(home, "homebrew", "settings", name, "romm.json"))
        candidates.append(os.path.join(home, ".config", "decky-rommy", "romm.json"))
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0] if candidates else None


def load_config():
    url = ""
    name = "RomM"
    path = _find_config_file()
    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                url = (data.get("url") or data.get("romm_url") or "").strip()
                name = (data.get("name") or data.get("title") or name).strip() or "RomM"
            elif isinstance(data, str):
                url = data.strip()
        except Exception:
            pass
    # Environment variables override config file values.
    url = (os.environ.get("ROMM_URL") or "").strip() or url
    name = (os.environ.get("ROMM_NAME") or "").strip() or name
    return {"url": url, "name": name}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=HERE, **kwargs)

    def _send_json(self, obj, status=200):
        payload = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/config":
            self._send_json(load_config())
            return
        if parsed.path.startswith("/assets/"):
            # serve plugin assets (e.g. /assets/site/logo.png)
            rel = parsed.path.lstrip("/")
            base = os.path.join(os.path.dirname(HERE), "assets")
            target = os.path.normpath(os.path.join(os.path.dirname(HERE), rel))
            if not target.startswith(os.path.normpath(base) + os.sep) and target != os.path.normpath(base):
                self.send_error(403)
                return
            if os.path.exists(target) and os.path.isfile(target):
                lower = target.lower()
                if lower.endswith((".jpg", ".jpeg")):
                    ctype = "image/jpeg"
                elif lower.endswith(".png"):
                    ctype = "image/png"
                elif lower.endswith(".svg"):
                    ctype = "image/svg+xml"
                elif lower.endswith(".webp"):
                    ctype = "image/webp"
                else:
                    ctype = "application/octet-stream"
                with open(target, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404)
            return
        if parsed.path in ("/", ""):
            self.path = "/romm.html"
        return super().do_GET()

    def log_message(self, fmt, *args):
        # keep logs quiet
        pass


def main():
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as e:
        if e.errno == 98:  # address already in use
            print(f"RomM site port {PORT} already in use, exiting.")
            return
        raise
    print(f"RomM site running at http://{HOST}:{PORT}/romm.html")
    server.serve_forever()


if __name__ == "__main__":
    main()
