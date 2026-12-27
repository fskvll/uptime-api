import argparse
import json
import socket
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"


def check(port, timeout):
    conn = HTTPConnection(HOST, port, timeout=timeout)
    try:
        conn.request("GET", "/")
        with conn.getresponse() as response:
            return {"up": 200 <= response.status < 300, "status": response.status}
    except (socket.timeout, TimeoutError):
        return {"up": False, "error": "timeout"}
    except (OSError, HTTPException):
        return {"up": False, "error": "unavailable"}
    finally:
        conn.close()


class Handler(BaseHTTPRequestHandler):
    def log_request(self, code="-", size="-"):
        self.log_message("%s %s", self.command, code)

    def do_GET(self):
        if self.path == "/healthz":
            self.reply(200, {"ok": True})
            return
        if self.path != "/check":
            self.reply(404, {"error": "not found"})
            return

        result = check(self.server.target_port, self.server.timeout_seconds)
        self.reply(200 if result["up"] else 503, result)

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def make_server(port, target_port, timeout=2.0, *, bind=HOST):
    if not 1 <= target_port <= 65535 or not 0 <= port <= 65535:
        raise ValueError("Invalid port")
    if not 0 < timeout <= 60:
        raise ValueError("Timeout must be positive and at most 60 seconds")
    server = ThreadingHTTPServer((bind, port), Handler)
    if server.server_port == target_port:
        server.server_close()
        raise ValueError("The API cannot check itself")
    server.target_port = target_port
    server.timeout_seconds = timeout
    return server


def main():
    parser = argparse.ArgumentParser(description="Check a local HTTP service")
    parser.add_argument("--bind", choices=(HOST, "0.0.0.0"), default=HOST)
    parser.add_argument("--target-port", type=int, required=True)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--timeout", type=float, default=2, help="socket timeout in seconds")
    args = parser.parse_args()
    try:
        server = make_server(args.port, args.target_port, args.timeout, bind=args.bind)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    with server:
        print(f"Listening on http://{args.bind}:{server.server_port}/check", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
