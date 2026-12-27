import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from uptime import HOST, make_server


class Service(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.paths.append(self.path)
        self.server.received.set()
        if not self.server.release.wait(5):
            return
        self.send_response(self.server.status)
        if self.server.status == 302:
            self.send_header("Location", "/elsewhere")
        self.end_headers()


class UptimeTest(unittest.TestCase):
    def start(self, server):
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def setUp(self):
        self.target = self.start(ThreadingHTTPServer((HOST, 0), Service))
        self.target.paths = []
        self.target.status = 200
        self.target.received = threading.Event()
        self.target.release = threading.Event()
        self.target.release.set()
        self.addCleanup(self.target.release.set)
        self.api = self.start(make_server(0, self.target.server_port, timeout=0.25))

    def get(self, path="/check"):
        conn = HTTPConnection(HOST, self.api.server_port, timeout=2)
        try:
            conn.request("GET", path)
            with conn.getresponse() as response:
                self.assertEqual(response.getheader("Content-Type"), "application/json")
                return response.status, json.load(response)
        finally:
            conn.close()

    def test_health_does_not_contact_target(self):
        self.target.status = 500
        self.assertEqual(self.get("/healthz"), (200, {"ok": True}))
        self.assertEqual(self.target.paths, [])
        self.assertEqual(self.get(), (503, {"up": False, "status": 500}))
        self.assertEqual(self.get("/healthz"), (200, {"ok": True}))
        self.assertEqual(self.target.paths, ["/"])

    def test_health_while_check_is_pending(self):
        self.target.release.clear()
        self.api.timeout_seconds = 5
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.get)
            try:
                self.assertTrue(self.target.received.wait(1))
                self.assertEqual(self.get("/healthz"), (200, {"ok": True}))
                self.assertFalse(pending.done())
            finally:
                self.target.release.set()
            self.assertEqual(pending.result(), (200, {"up": True, "status": 200}))

    def test_health_after_timeout(self):
        self.target.release.clear()
        self.assertEqual(self.get(), (503, {"up": False, "error": "timeout"}))
        self.assertEqual(self.get("/healthz"), (200, {"ok": True}))
        self.assertEqual(self.target.paths, ["/"])

    def test_success(self):
        self.target.status = 204
        self.assertEqual(self.get(), (200, {"up": True, "status": 204}))
        self.assertEqual(self.target.paths, ["/"])

    def test_service_error(self):
        self.target.status = 500
        self.assertEqual(self.get(), (503, {"up": False, "status": 500}))

    def test_redirect_is_not_followed(self):
        self.target.status = 302
        self.assertEqual(self.get(), (503, {"up": False, "status": 302}))
        self.assertEqual(self.target.paths, ["/"])

    def test_timeout_and_recovery(self):
        self.target.release.clear()
        self.assertEqual(self.get(), (503, {"up": False, "error": "timeout"}))
        self.target.release.set()
        self.assertEqual(self.get(), (200, {"up": True, "status": 200}))

    def test_rejects_target_override(self):
        for path in ("/check?url=http://127.0.0.1:1234", "/check/other", "/healthz?port=1234"):
            self.assertEqual(self.get(path)[0], 404)
        self.assertEqual(self.target.paths, [])

    def test_invalid_configuration(self):
        for port, timeout in [(0, 1), (65536, 1), (80, 0), (80, float("nan"))]:
            with self.assertRaises(ValueError):
                make_server(0, port, timeout)
