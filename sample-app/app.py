"""A tiny sample app used as the thing each PR preview deploys.

Standard library only, so there is nothing to install.
Routes:
  /        -> a page showing the version (from the PREVIEW_NAME env var)
  /health  -> health check used by Kubernetes probes
"""
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = int(os.environ.get("PORT", "8080"))
PREVIEW_NAME = os.environ.get("PREVIEW_NAME", "local")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self._send(200, "text/plain", "ok")
        elif self.path == "/":
            body = f"<h1>PR preview: {PREVIEW_NAME}</h1><p>It works.</p>"
            self._send(200, "text/html", body)
        else:
            self._send(404, "text/plain", "not found")

    def _send(self, status, content_type, body):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    print(f"listening on {PORT}, preview={PREVIEW_NAME}", flush=True)
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
