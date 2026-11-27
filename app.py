import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


def response_for(path):
    if path == "/":
        return 200, {"message": "Hello from the DevOps lab!"}
    if path == "/healthz":
        return 200, {"status": "ok"}
    return 404, {"error": "not found"}


class RequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, body = response_for(self.path)
        payload = json.dumps(body).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), RequestHandler)
    print(f"Listening on port {port}")
    server.serve_forever()
