"""Serve the contract-first app over HTTP. Transport only; the app lives in app.py and after.py.

Run it:  python3 -m apis.contract_first_openapi.python.serve 8000
         then open http://127.0.0.1:8000/docs  (Swagger UI reading /openapi.json)
"""

import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .after import build_app
from .app import App, Problem, Request, Response

MAX_BODY = 1_000_000  # bytes; nothing in the contract needs more, so nothing gets more


class Handler(BaseHTTPRequestHandler):
    app: App  # set per server by make_server

    def do_GET(self) -> None:
        self._handle()

    def do_HEAD(self) -> None:
        self._handle()

    def do_POST(self) -> None:
        self._handle()

    def do_PUT(self) -> None:
        self._handle()

    def do_PATCH(self) -> None:
        self._handle()

    def do_DELETE(self) -> None:
        self._handle()

    def do_OPTIONS(self) -> None:
        self._handle()

    def _handle(self) -> None:
        try:
            response = self.app.handle(self._request())
        except Problem as problem:  # bad framing, caught before the app ever sees the request
            response = problem.response()
        self._send(response, body_allowed=self.command != "HEAD")

    def _request(self) -> Request:
        """Read the body only when its length is declared, sane and bounded."""
        if "Transfer-Encoding" in self.headers:
            raise Problem(411, "send a Content-Length; chunked bodies are not supported")
        declared = self.headers.get("Content-Length", "0")
        if not re.fullmatch(r"[0-9]{1,12}", declared):
            raise Problem(400, "Content-Length must be a non-negative integer")
        length = int(declared)
        if length > MAX_BODY:
            raise Problem(413, f"body larger than {MAX_BODY} bytes")
        headers = {name.lower(): value for name, value in self.headers.items()}
        return Request(self.command, self.path, headers, self.rfile.read(length))

    def _send(self, response: Response, *, body_allowed: bool) -> None:
        body = response.body
        payload = (body if isinstance(body, str) else json.dumps(body, indent=2)).encode()
        self.send_response(response.status)
        self.send_header("Content-Type", response.media_type)
        for name, value in response.headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if body_allowed:
            self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        if self.app.log_requests:
            super().log_message(format, *args)


def make_server(app: App, port: int = 0) -> ThreadingHTTPServer:
    """Bind on loopback. Port 0 picks a free port; read it back from server.server_port."""
    bound = type("BoundHandler", (Handler,), {"app": app})
    return ThreadingHTTPServer(("127.0.0.1", port), bound)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    port = int(args[0]) if args else 8000
    app = build_app()
    app.log_requests = True
    server = make_server(app, port)
    example = (
        '{"customer_email":"ada@example.com",'
        '"lines":[{"sku":"MUG-01","quantity":2,"unit_price_cents":1250}]}'
    )
    print(f"Shop Orders API on http://127.0.0.1:{server.server_port}")
    print("  docs:      /docs        (Swagger UI, loaded from a CDN, so it needs internet)")
    print("  contract:  /openapi.json")
    print(
        f"  try:       curl -s -X POST localhost:{server.server_port}/orders "
        f"-H 'content-type: application/json' -d '{example}'"
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
