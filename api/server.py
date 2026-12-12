"""Control API for PR previews. Standard library only.

Endpoints:
  GET    /                 -> the UI page
  GET    /previews         -> list previews (reads namespaces from kubectl)
  POST   /previews         -> create a preview, body: {"pr": 42}
  DELETE /previews/<pr>    -> delete a preview

Creating and deleting call scripts/preview.sh so the logic lives in one place.
Run locally with:  python3 api/server.py   (then open http://localhost:8000)
"""
import json
import os
import re
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "preview.sh"
UI_FILE = Path(__file__).resolve().parent / "index.html"
DOMAIN = os.environ.get("PREVIEW_DOMAIN", "localtest.me")
PORT = int(os.environ.get("PORT", "8000"))
PR_PATTERN = re.compile(r"^[0-9]{1,6}$")


def run(args, timeout=240):
    """Run a command and return (exit_code, combined output)."""
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    return result.returncode, (result.stdout + result.stderr).strip()


def list_previews():
    code, out = run([
        "kubectl", "get", "namespaces", "-l", "preview=true",
        "-o", "jsonpath={.items[*].metadata.name}",
    ])
    if code != 0:
        raise RuntimeError(out)
    names = sorted(out.split(), key=lambda n: int(n.removeprefix("pr-") or 0))
    return [{"pr": n.removeprefix("pr-"), "url": f"http://{n}.{DOMAIN}/"} for n in names]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self._send_bytes(200, "text/html; charset=utf-8", UI_FILE.read_bytes())
        elif self.path == "/previews":
            try:
                self._send_json(200, {"previews": list_previews()})
            except RuntimeError as err:
                self._send_json(500, {"error": f"could not list previews: {err}"})
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/previews":
            return self._send_json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._send_json(400, {"error": "body must be JSON"})

        pr = str(body.get("pr", "")).strip()
        if not PR_PATTERN.match(pr):
            return self._send_json(400, {"error": "pr must be a number"})

        code, out = run([str(SCRIPT), "create", pr])
        if code != 0:
            return self._send_json(500, {"error": "create failed", "output": out})
        self._send_json(201, {"pr": pr, "url": f"http://pr-{pr}.{DOMAIN}/"})

    def do_DELETE(self):
        prefix = "/previews/"
        if not self.path.startswith(prefix):
            return self._send_json(404, {"error": "not found"})
        pr = self.path[len(prefix):]
        if not PR_PATTERN.match(pr):
            return self._send_json(400, {"error": "pr must be a number"})

        code, out = run([str(SCRIPT), "delete", pr])
        if code != 0:
            return self._send_json(500, {"error": "delete failed", "output": out})
        self._send_json(200, {"deleted": pr, "output": out})

    def _send_json(self, status, payload):
        self._send_bytes(status, "application/json", json.dumps(payload).encode())

    def _send_bytes(self, status, content_type, data):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print(f"{self.command} {self.path} -> {fmt % args}", flush=True)


if __name__ == "__main__":
    print(f"Preview API on http://localhost:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
