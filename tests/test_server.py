"""Integration tests for the Synology Edge Bridge HTTP server."""

from __future__ import annotations

import email.message
import gzip
import http.client
import http.server
import json
import logging
import pathlib
import queue
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.parse
import urllib.request
import uuid
from unittest import mock


PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from edgebridge import server as bridge  # noqa: E402


TEST_TOKEN = "test-token-that-must-never-appear-in-status"


def make_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.handlers = [logging.NullHandler()]
    logger.propagate = False
    logger.setLevel(logging.CRITICAL)
    return logger


class RecordingHandler(http.server.BaseHTTPRequestHandler):
    """Record an inbound request and return a deterministic response."""

    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self._record()

    def do_POST(self):
        self._record()

    def do_PUT(self):
        self._record()

    def do_DELETE(self):
        self._record()

    def _record(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else b""
        record = {
            "method": self.command,
            "path": self.path,
            "body": body,
            "headers": dict(self.headers.items()),
        }
        self.server.requests.put(record)
        response = json.dumps(
            {
                "method": self.command,
                "path": self.path,
                "body": body.decode("utf-8", "replace"),
            },
            separators=(",", ":"),
        ).encode("utf-8")
        if getattr(self.server, "response_encoding", None) == "gzip":
            response = gzip.compress(response)
        self.send_response(getattr(self.server, "response_status", 200))
        self.send_header("Content-Type", "application/json")
        if getattr(self.server, "response_encoding", None):
            self.send_header("Content-Encoding", self.server.response_encoding)
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(response)
        self.close_connection = True

    def log_message(self, _format, *_args):
        return


class RedirectHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        self._redirect()

    def do_POST(self):
        self._redirect()

    def do_PUT(self):
        self._redirect()

    def _redirect(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length:
            self.rfile.read(length)
        self.send_response(self.server.redirect_status)
        self.send_header("Location", self.server.location)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def log_message(self, _format, *_args):
        return


class RunningRecorder:
    def __init__(self, response_status=200, response_encoding=None):
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RecordingHandler)
        self.server.daemon_threads = True
        self.server.requests = queue.Queue()
        self.server.response_status = response_status
        self.server.response_encoding = response_encoding
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.01},
            name="test-upstream-server",
            daemon=True,
        )

    @property
    def port(self):
        return self.server.server_address[1]

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def next_request(self, timeout=2):
        return self.server.requests.get(timeout=timeout)


class RunningRedirector:
    def __init__(self, location, status=302):
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
        self.server.daemon_threads = True
        self.server.location = location
        self.server.redirect_status = status
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    @property
    def port(self):
        return self.server.server_address[1]

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)


class RunningBridge:
    """Run a real BridgeHTTPServer on an OS-assigned loopback port."""

    def __init__(
        self,
        root,
        token=TEST_TOKEN,
        max_request_body=1024,
        hub_client_networks="127.0.0.0/8",
        aeb_client_networks=None,
        aeb_allowed_hosts=None,
    ):
        self.root = pathlib.Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.state_dir = self.root / "state"
        self.static_dir = self.root / "static"
        self.static_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.root / "edgebridge.cfg"
        config_lines = [
                    "[config]",
                    "Server_IP = 127.0.0.1",
                    "Server_Port = 8088",
                    "Allowed_Client_Networks = 127.0.0.0/8",
                    "Hub_Client_Networks = {}".format(hub_client_networks),
                    "Allow_Private_Forward_Targets = yes",
                    "Dashboard_Enabled = yes",
                    "SmartThings_Bearer_Token = {}".format(token),
                    "Max_Request_Body_Bytes = {}".format(max_request_body),
                    "forwarding_timeout = 2",
                    "hub_timeout = 2",
                    "console_output = no",
        ]
        if aeb_client_networks is not None:
            config_lines.append("AEB_Client_Networks = {}".format(aeb_client_networks))
        if aeb_allowed_hosts is not None:
            config_lines.append("AEB_Allowed_Hosts = {}".format(aeb_allowed_hosts))
        config_lines.append("")
        self.config_path.write_text(
            "\n".join(config_lines),
            encoding="utf-8",
        )
        self.config = bridge.BridgeConfig(self.config_path)
        self.config.port = 0
        self.server = bridge.create_server(
            self.config,
            self.state_dir,
            self.static_dir,
            make_logger("edgebridge-test-{}".format(id(self))),
        )
        self.config.port = self.server.server_address[1]
        self.server.outbound_opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), bridge.SafeRedirectHandler()
        )
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.01},
            name="test-edgebridge-server",
            daemon=True,
        )

    @property
    def port(self):
        return self.server.server_address[1]

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()


class BridgeServerTests(unittest.TestCase):
    def test_outbound_deadline_closes_active_connection(self):
        handler = object.__new__(bridge.BridgeHandler)
        handler.deadline_at = time.monotonic() + 0.05
        released = threading.Event()
        closed = []

        def slow_operation(holder):
            holder["connection"] = types.SimpleNamespace(close=lambda: closed.append(True))
            released.wait(1)

        started = time.monotonic()
        try:
            with self.assertRaises(bridge.RequestProblem) as raised:
                handler._run_deadlined(slow_operation)
        finally:
            released.set()

        self.assertEqual(504, raised.exception.status)
        self.assertTrue(closed)
        self.assertLess(time.monotonic() - started, 0.5)

    def test_ping_accepts_get_and_post_with_aeb_status_json(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(temp_dir) as server:
            for method in ("GET", "POST"):
                with self.subTest(method=method):
                    status, headers, body = server.request(method, "/api/ping")
                    self.assertEqual(200, status)
                    self.assertIn("application/json", headers.get("Content-Type", ""))
                    payload = json.loads(body)
                    self.assertEqual(100, payload["battery"])
                    self.assertTrue(payload["ok"])
                    self.assertEqual("AndroidEdgeBridge", payload["variant"])
                    self.assertEqual("AndroidEdgeBridge", payload["bridgeDevice"])
                    self.assertEqual(bridge.VERSION, payload["bridgeVersion"])
                    self.assertIsInstance(payload["serverStartTime"], int)
                    self.assertEqual("manual-address", payload["compatibility"])
                    self.assertEqual([], payload["mqtt"]["sessions"])

    def test_status_reports_token_presence_without_exposing_secret(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(temp_dir) as server:
            status, headers, body = server.request("GET", "/api/admin/status")

            self.assertEqual(200, status)
            self.assertIn("application/json", headers.get("Content-Type", ""))
            self.assertEqual("no-store", headers.get("Cache-Control"))
            self.assertNotIn(TEST_TOKEN.encode("utf-8"), body)
            payload = json.loads(body)
            self.assertTrue(payload["configuration"]["smartThingsTokenConfigured"])
            self.assertNotIn("smartThingsToken", payload["configuration"])

    def test_aeb_defaults_allow_private_clients_only_for_exact_lg_hosts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            running = RunningBridge(temp_dir)
            try:
                config = running.config
                self.assertTrue(config.aeb_enabled)
                self.assertTrue(config.aeb_client_allowed("192.168.1.55"))
                self.assertTrue(config.aeb_host_allowed("api-kic.lgthinq.com"))
                self.assertTrue(config.aeb_host_allowed("lgthinq.com"))
                self.assertFalse(config.aeb_host_allowed("evil-lgthinq.com"))
                self.assertFalse(config.aeb_host_allowed("api-kic.lgthinq.com.evil.test"))
                self.assertTrue(config.aeb_target_allowed("https://api-kic.lgthinq.com/devices"))
                self.assertFalse(config.aeb_target_allowed("http://api-kic.lgthinq.com/devices"))
            finally:
                running.server.server_close()

    def test_aeb_forward_works_without_generic_hub_allowlist_and_preserves_error_body(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder(response_status=401) as lg_api:
            with mock.patch.object(bridge, "PinnedHTTPSConnection", bridge.PinnedHTTPConnection):
                with RunningBridge(
                    temp_dir,
                    hub_client_networks="192.0.2.0/24",
                    aeb_client_networks="127.0.0.0/8",
                    aeb_allowed_hosts="127.0.0.1",
                ) as server:
                    target = "https://127.0.0.1:{}/devices".format(lg_api.port)
                    path = "/api/forward?url=" + urllib.parse.quote(target, safe=":/")
                    status, headers, body = server.request(
                        "GET", path, headers={"Authorization": "Bearer lg-thinq-token"}
                    )

                    self.assertEqual(401, status)
                    self.assertIn("application/json", headers.get("Content-Type", ""))
                    self.assertTrue(body)
                    recorded = lg_api.next_request()
                    self.assertEqual("Bearer lg-thinq-token", recorded["headers"].get("Authorization"))
                    self.assertEqual(1, server.server.state.metrics["aeb_failed"])
                    self.assertEqual(0, server.server.state.metrics["aeb_blocked"])

    def test_lg_target_uses_aeb_semantics_when_hub_and_aeb_networks_overlap(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder(response_status=401) as lg_api:
            with mock.patch.object(bridge, "PinnedHTTPSConnection", bridge.PinnedHTTPConnection):
                with RunningBridge(
                    temp_dir,
                    hub_client_networks="127.0.0.0/8",
                    aeb_client_networks="127.0.0.0/8",
                    aeb_allowed_hosts="127.0.0.1",
                ) as server:
                    target = "https://127.0.0.1:{}/devices".format(lg_api.port)
                    path = "/api/forward?url=" + urllib.parse.quote(target, safe=":/")
                    status, _headers, body = server.request("GET", path)

                    self.assertEqual(401, status)
                    self.assertTrue(body, "AEB must preserve LG error bodies even for generic Hub clients")
                    self.assertEqual(1, server.server.state.metrics["aeb_failed"])

    def test_aeb_forward_decompresses_gzip_even_when_upstream_ignores_identity(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder(
            response_encoding="gzip"
        ) as lg_api:
            with mock.patch.object(bridge, "PinnedHTTPSConnection", bridge.PinnedHTTPConnection):
                with RunningBridge(
                    temp_dir,
                    hub_client_networks="192.0.2.0/24",
                    aeb_client_networks="127.0.0.0/8",
                    aeb_allowed_hosts="127.0.0.1",
                ) as server:
                    target = "https://127.0.0.1:{}/devices".format(lg_api.port)
                    path = "/api/forward?url=" + urllib.parse.quote(target, safe=":/")
                    status, headers, body = server.request("GET", path)

                    self.assertEqual(200, status)
                    self.assertNotIn("Content-Encoding", headers)
                    self.assertEqual("GET", json.loads(body)["method"])
                    self.assertEqual(1, server.server.state.metrics["aeb_forwarded"])

    def test_aeb_delete_forward_succeeds_without_station_ip_configuration(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder() as lg_api:
            with mock.patch.object(bridge, "PinnedHTTPSConnection", bridge.PinnedHTTPConnection):
                with RunningBridge(
                    temp_dir,
                    hub_client_networks="192.0.2.0/24",
                    aeb_client_networks="127.0.0.0/8",
                    aeb_allowed_hosts="127.0.0.1",
                ) as server:
                    target = "https://127.0.0.1:{}/devices/demo".format(lg_api.port)
                    path = "/api/forward?url=" + urllib.parse.quote(target, safe=":/")
                    status, _headers, body = server.request("DELETE", path)

                    self.assertEqual(200, status)
                    self.assertTrue(body)
                    self.assertEqual("DELETE", lg_api.next_request()["method"])
                    self.assertEqual(1, server.server.state.metrics["aeb_forwarded"])
                    self.assertEqual(1, server.server.state.metrics["forwarded"])

    def test_aeb_forward_blocks_http_and_host_suffix_confusion_before_dns(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(
            temp_dir, hub_client_networks="192.0.2.0/24"
        ) as server:
            targets = (
                "http://api-kic.lgthinq.com/devices",
                "https://evil-lgthinq.com/devices",
                "https://api-kic.lgthinq.com.evil.test/devices",
            )
            for target in targets:
                with self.subTest(target=target):
                    path = "/api/forward?url=" + urllib.parse.quote(target, safe=":/")
                    status, _headers, body = server.request("GET", path)
                    self.assertEqual(403, status)
                    self.assertIn("allowed HTTPS hosts", json.loads(body)["error"])
            self.assertEqual(3, server.server.state.metrics["aeb_blocked"])

    def test_aeb_redirect_cannot_escape_allowed_host_set(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with RunningRedirector("https://example.com/not-allowed") as redirector:
                with mock.patch.object(bridge, "PinnedHTTPSConnection", bridge.PinnedHTTPConnection):
                    with RunningBridge(
                        temp_dir,
                        hub_client_networks="192.0.2.0/24",
                        aeb_client_networks="127.0.0.0/8",
                        aeb_allowed_hosts="127.0.0.1",
                    ) as server:
                        start = "https://127.0.0.1:{}/start".format(redirector.port)
                        path = "/api/forward?url=" + urllib.parse.quote(start, safe=":/")
                        status, _headers, body = server.request("GET", path)
                        self.assertEqual(403, status)
                        self.assertIn("redirect target", json.loads(body)["error"])
                        self.assertEqual(1, server.server.state.metrics["aeb_blocked"])

    def test_register_persists_across_restart_and_delete_persists(self):
        edge_id = str(uuid.uuid4())
        query = urllib.parse.urlencode(
            {
                "devaddr": "127.0.0.2",
                "hubaddr": "127.0.0.1:34567",
                "edgeid": edge_id,
            }
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with RunningBridge(temp_dir) as server:
                status, _headers, body = server.request("POST", "/api/register?" + query)
                self.assertEqual(200, status)
                self.assertEqual(b"", body)

                state_file = pathlib.Path(temp_dir) / "state" / bridge.REGISTRATION_FILENAME
                persisted = [json.loads(line) for line in state_file.read_text(encoding="utf-8").splitlines()]
                self.assertEqual(1, len(persisted))
                self.assertEqual(["127.0.0.2", None], persisted[0]["devaddr"])
                self.assertEqual(["127.0.0.1", 34567], persisted[0]["hubaddr"])
                self.assertEqual(edge_id, persisted[0]["edgeid"])

            with RunningBridge(temp_dir) as restarted:
                status, _headers, body = restarted.request("GET", "/api/admin/status")
                self.assertEqual(200, status)
                payload = json.loads(body)
                self.assertEqual(1, len(payload["registrations"]))
                self.assertNotIn("127.0.0.2", body.decode("utf-8"))
                self.assertNotIn(edge_id, body.decode("utf-8"))

                status, _headers, body = restarted.request("DELETE", "/api/register?" + query)
                self.assertEqual(200, status)
                self.assertEqual(b"", body)
                self.assertEqual([], restarted.server.state.registration_store.snapshot())

            state_file = pathlib.Path(temp_dir) / "state" / bridge.REGISTRATION_FILENAME
            self.assertEqual("", state_file.read_text(encoding="utf-8"))

            with RunningBridge(temp_dir) as restarted_again:
                self.assertEqual([], restarted_again.server.state.registration_store.snapshot())

    def test_invalid_register_requests_return_400(self):
        valid_id = str(uuid.uuid4())
        invalid_queries = [
            "devaddr=127.0.0.2&hubaddr=127.0.0.1%3A1234",
            "devaddr=not-an-ip&hubaddr=127.0.0.1%3A1234&edgeid=" + valid_id,
            "devaddr=127.0.0.2&hubaddr=127.0.0.1&edgeid=" + valid_id,
            "devaddr=127.0.0.2&hubaddr=127.0.0.1%3A1234&edgeid=not-a-uuid",
            "devaddr=127.0.0.2&devaddr=127.0.0.3&hubaddr=127.0.0.1%3A1234&edgeid="
            + valid_id,
            "devaddr=127.0.0.2&hubaddr=127.0.0.1%3A1234&edgeid=" + valid_id + "&extra=x",
        ]

        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(temp_dir) as server:
            for query in invalid_queries:
                with self.subTest(query=query):
                    status, _headers, body = server.request("POST", "/api/register?" + query)
                    self.assertEqual(400, status)
                    self.assertEqual(400, json.loads(body)["status"])
            self.assertEqual([], server.server.state.registration_store.snapshot())

    def test_forward_get_post_put_delete_preserve_target_query_and_body(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder() as upstream, RunningBridge(
            temp_dir
        ) as server:
            target = (
                "http://127.0.0.1:{}/capture?first=one&second=two%20words"
                "&encoded=%26%3D&empty="
            ).format(upstream.port)
            encoded_target = urllib.parse.quote(target, safe=":/?&=")
            path = "/api/forward?url=" + encoded_target

            for method in ("GET", "POST", "PUT", "DELETE"):
                with self.subTest(method=method):
                    request_body = (
                        None if method in {"GET", "DELETE"} else (method + "-payload").encode("ascii")
                    )
                    status, headers, response_body = server.request(
                        method,
                        path,
                        body=request_body,
                        headers={"Content-Type": "text/plain"} if request_body else None,
                    )
                    self.assertEqual(200, status)
                    self.assertIn("application/json", headers.get("Content-Type", ""))

                    recorded = upstream.next_request()
                    self.assertEqual(method, recorded["method"])
                    self.assertEqual(
                        "/capture?first=one&second=two%20words&encoded=%26%3D&empty=",
                        recorded["path"],
                    )
                    self.assertEqual(request_body or b"", recorded["body"])
                    self.assertEqual("identity", recorded["headers"].get("Accept-Encoding"))

                    echoed = json.loads(response_body)
                    self.assertEqual(method, echoed["method"])
                    self.assertEqual(recorded["path"], echoed["path"])

    def test_smartthings_token_is_added_only_for_exact_host(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            running = RunningBridge(temp_dir)
            try:
                handler = object.__new__(bridge.BridgeHandler)
                handler.server = types.SimpleNamespace(
                    state=types.SimpleNamespace(config=running.config)
                )
                handler.headers = email.message.Message()

                exact = handler._outbound_headers("api.smartthings.com", b"")
                lookalike = handler._outbound_headers("api.smartthings.com.evil.invalid", b"")
                prefixed = handler._outbound_headers("notapi.smartthings.com", b"")

                self.assertEqual("Bearer " + TEST_TOKEN, exact.get("Authorization"))
                self.assertNotIn("Authorization", lookalike)
                self.assertNotIn("Authorization", prefixed)
            finally:
                running.server.server_close()

    def test_smartthings_token_is_not_added_for_untrusted_lan_client(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            running = RunningBridge(temp_dir)
            try:
                handler = object.__new__(bridge.BridgeHandler)
                handler.server = types.SimpleNamespace(
                    state=types.SimpleNamespace(config=running.config)
                )
                handler.headers = email.message.Message()

                headers = handler._outbound_headers(
                    "api.smartthings.com", b"", client_host="192.168.1.55"
                )
                self.assertNotIn("Authorization", headers)
            finally:
                running.server.server_close()

    def test_connection_nominated_hop_headers_are_not_forwarded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            running = RunningBridge(temp_dir)
            try:
                handler = object.__new__(bridge.BridgeHandler)
                handler.server = types.SimpleNamespace(
                    state=types.SimpleNamespace(config=running.config)
                )
                handler.headers = email.message.Message()
                handler.headers["Connection"] = "keep-alive, X-Internal-Hop"
                handler.headers["Proxy-Connection"] = "X-Proxy-Hop"
                handler.headers["X-Internal-Hop"] = "must-not-forward"
                handler.headers["X-Proxy-Hop"] = "must-not-forward"
                handler.headers["X-End-To-End"] = "keep"

                headers = handler._outbound_headers("example.com", b"")
                self.assertNotIn("X-Internal-Hop", headers)
                self.assertNotIn("X-Proxy-Hop", headers)
                self.assertEqual("keep", headers.get("X-End-To-End"))
            finally:
                running.server.server_close()

    def test_register_rejects_hub_address_that_does_not_match_peer(self):
        query = urllib.parse.urlencode(
            {
                "devaddr": "127.0.0.2",
                "hubaddr": "127.0.0.2:34567",
                "edgeid": str(uuid.uuid4()),
            }
        )
        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(temp_dir) as server:
            status, _headers, body = server.request("POST", "/api/register?" + query)
            self.assertEqual(403, status)
            self.assertIn("must match", json.loads(body)["error"])
            self.assertEqual([], server.server.state.registration_store.snapshot())

    def test_invalid_forward_port_returns_400_without_dropping_connection(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(temp_dir) as server:
            path = "/api/forward?url=" + urllib.parse.quote(
                "http://example.com:99999/path", safe=":/"
            )
            status, _headers, body = server.request("GET", path)
            self.assertEqual(400, status)
            self.assertEqual("forward URL is invalid", json.loads(body)["error"])

    def test_redirect_handler_never_follows_unvalidated_location(self):
        handler = bridge.SafeRedirectHandler()
        request = urllib.request.Request("https://example.com/start")
        self.assertIsNone(
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                email.message.Message(),
                "http://127.0.0.1/private",
            )
        )

    def test_forward_follows_validated_redirect_and_strips_cross_origin_authorization(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder() as destination:
            final_url = "http://127.0.0.1:{}/final".format(destination.port)
            with RunningRedirector(final_url) as redirector, RunningBridge(temp_dir) as server:
                start_url = "http://127.0.0.1:{}/start".format(redirector.port)
                path = "/api/forward?url=" + urllib.parse.quote(start_url, safe=":/")
                status, _headers, _body = server.request(
                    "GET",
                    path,
                    headers={
                        "Authorization": "Bearer caller-secret",
                        "X-API-Key": "caller-api-key",
                    },
                )
                self.assertEqual(200, status)
                recorded = destination.next_request()
                self.assertEqual("/final", recorded["path"])
                self.assertNotIn("Authorization", recorded["headers"])
                self.assertNotIn("X-API-Key", recorded["headers"])

    def test_forward_blocks_cross_origin_redirect_with_body(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder() as destination:
            final_url = "http://127.0.0.1:{}/must-not-receive".format(destination.port)
            with RunningRedirector(final_url, status=307) as redirector, RunningBridge(
                temp_dir
            ) as server:
                start_url = "http://127.0.0.1:{}/start".format(redirector.port)
                path = "/api/forward?url=" + urllib.parse.quote(start_url, safe=":/")
                status, _headers, body = server.request(
                    "POST",
                    path,
                    body=b"sensitive-body",
                    headers={"Content-Type": "text/plain", "X-API-Key": "caller-api-key"},
                )

                self.assertEqual(502, status)
                self.assertIn("unsafe cross-origin redirect", json.loads(body)["error"])
                with self.assertRaises(queue.Empty):
                    destination.next_request(timeout=0.2)

    def test_registered_device_message_is_forwarded_to_hub(self):
        edge_id = str(uuid.uuid4())
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder() as hub, RunningBridge(
            temp_dir
        ) as server:
            register_query = urllib.parse.urlencode(
                {
                    "devaddr": "127.0.0.1",
                    "hubaddr": "127.0.0.1:{}".format(hub.port),
                    "edgeid": edge_id,
                }
            )
            status, _headers, _body = server.request("POST", "/api/register?" + register_query)
            self.assertEqual(200, status)

            status, _headers, body = server.request(
                "POST",
                "/sensor/motion?value=active",
                body=b'{"motion":"active"}',
                headers={"Content-Type": "application/json"},
            )
            self.assertEqual(200, status)
            self.assertEqual(b"", body)

            recorded = hub.next_request()
            self.assertEqual("POST", recorded["method"])
            self.assertEqual(
                "/127.0.0.1/POST/sensor/motion?value=active",
                recorded["path"],
            )
            self.assertEqual(b'{"motion":"active"}', recorded["body"])
            self.assertEqual("application/json", recorded["headers"].get("Content-Type"))
            self.assertEqual(1, server.server.state.metrics["hub_deliveries"])

    def test_hub_http_errors_do_not_scrub_reachable_registration(self):
        edge_id = str(uuid.uuid4())
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder(response_status=500) as hub, RunningBridge(
            temp_dir
        ) as server:
            query = urllib.parse.urlencode(
                {
                    "devaddr": "127.0.0.1",
                    "hubaddr": "127.0.0.1:{}".format(hub.port),
                    "edgeid": edge_id,
                }
            )
            self.assertEqual(200, server.request("POST", "/api/register?" + query)[0])
            for _ in range(3):
                self.assertEqual(200, server.request("POST", "/sensor/test")[0])
                hub.next_request()
            self.assertEqual(1, len(server.server.state.registration_store.snapshot()))

    def test_chunked_request_body_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(temp_dir) as server:
            status, _headers, body = server.request(
                "POST",
                "/api/ping",
                body=b"4\r\ntest\r\n0\r\n\r\n",
                headers={"Transfer-Encoding": "chunked"},
            )
            self.assertEqual(501, status)
            self.assertIn("chunked", json.loads(body)["error"])

    def test_request_body_limit_rejects_before_forwarding(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningRecorder() as upstream, RunningBridge(
            temp_dir, max_request_body=1024
        ) as server:
            target = "http://127.0.0.1:{}/too-large".format(upstream.port)
            path = "/api/forward?url=" + urllib.parse.quote(target, safe=":/")
            status, _headers, body = server.request("POST", path, body=b"x" * 1025)

            self.assertEqual(413, status)
            self.assertEqual("request body is too large", json.loads(body)["error"])
            with self.assertRaises(queue.Empty):
                upstream.next_request(timeout=0.2)

    def test_unknown_endpoint_returns_404(self):
        with tempfile.TemporaryDirectory() as temp_dir, RunningBridge(temp_dir) as server:
            status, _headers, body = server.request("GET", "/api/does-not-exist")

            self.assertEqual(404, status)
            payload = json.loads(body)
            self.assertEqual(404, payload["status"])
            self.assertEqual("unregistered address or endpoint", payload["error"])


if __name__ == "__main__":
    unittest.main()
