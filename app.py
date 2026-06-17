from __future__ import annotations

import mimetypes
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import caller
import mock_server
from stub_core import HOST, PORT, STATIC_DIR, ensure_data_files, json_response


def safe_print(message: str) -> None:
    try:
        print(message)
    except Exception:
        pass


class StubHandler(BaseHTTPRequestHandler):
    server_version = "CodeTestStub/0.1"

    def do_GET(self) -> None:
        self.dispatch()

    def do_POST(self) -> None:
        self.dispatch()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.end_headers()

    def log_message(self, format: str, *args) -> None:
        try:
            print(f"[{self.log_date_time_string()}] {self.address_string()} {format % args}")
        except Exception:
            pass

    def dispatch(self) -> None:
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path == "/" or path == "/index.html":
                self.serve_static("index.html")
            elif path.startswith("/static/"):
                self.serve_static(path.removeprefix("/static/"))
            elif path.startswith("/api/"):
                self.handle_api(path)
            elif path.startswith("/mock"):
                mock_server.handle_mock_request(self)
            else:
                json_response(self, {"error": "Not found"}, status=404)
        except Exception as exc:
            try:
                traceback.print_exc()
            except Exception:
                pass
            json_response(self, {"error": str(exc)}, status=500)

    def serve_static(self, relative: str) -> None:
        requested = (STATIC_DIR / relative).resolve()
        if not str(requested).startswith(str(STATIC_DIR.resolve())) or not requested.is_file():
            json_response(self, {"error": "Static file not found"}, status=404)
            return
        body = requested.read_bytes()
        content_type = mimetypes.guess_type(str(requested))[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_api(self, path: str) -> None:
        route = (self.command, path)
        if caller.handle_api(self, route):
            return
        if mock_server.handle_api(self, route):
            return
        json_response(self, {"error": "Unknown API route"}, status=404)


def main() -> None:
    ensure_data_files()
    server = ThreadingHTTPServer((HOST, PORT), StubHandler)
    safe_print(f"Code Test Stub running at http://{HOST}:{PORT}")
    safe_print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        safe_print("\nStopping server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
