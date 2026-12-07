"""The live suite's own safety: a failing DSO test must not print DSO_API_KEY.

e2e-live posts the tail of the live tests' output in a public issue, where GitHub's
secret masking does not reach. So the live DSO test is run here against a local
server that fails or echoes the key back, and its output is searched for the key.
"""
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
MARKER = "live-suite-marker-not-printed"


def serve(mode):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if mode == "error":
                status, body = 500, b"Internal Server Error"
            else:  # echo: a 200 with the id, and the key it was sent
                status, body = 200, f'"DSO_14_2026-01-01_1" {self.headers.get("x-api-key")}'.encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.mark.parametrize("mode", ["error", "echo", "unreachable"])
def test_a_failing_dso_test_does_not_print_the_key(mode):
    server = serve(mode)
    port = server.server_address[1]
    if mode == "unreachable":
        server.shutdown()
        server.server_close()
    env = {**os.environ, "LIVE_BASE_URL": f"http://127.0.0.1:{port}", "DSO_API_KEY": MARKER}
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", "-rfEs",
             "--confcutdir=serve_api/test/live",
             "serve_api/test/live/test_acceptance.py::test_a_dso_rule_set"],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
    finally:
        if mode != "unreachable":
            server.shutdown()
            server.server_close()
    output = result.stdout + result.stderr
    assert result.returncode == 1, output[-2000:]
    assert MARKER not in output
