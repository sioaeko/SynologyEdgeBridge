#!/usr/bin/env python3
"""A Synology-friendly, wire-compatible SmartThings Edge Bridge.

This implementation follows the documented API of Todd Austin's EdgeBridge
project while adding bounded concurrency, safer forwarding, atomic state, and
a read-only status dashboard.  It intentionally uses only Python's standard
library so the Synology package does not need pip or internet access at install
time.

Original protocol/project reference:
https://github.com/toddaustin07/edgebridge (Apache-2.0)
Pinned reference commit: dc46d197ffdfa590d7691420a6b67e9cd4a4a6ae
"""

from __future__ import print_function

import argparse
import configparser
import datetime as dt
import hashlib
import http.client
import http.server
import ipaddress
import json
import logging
import logging.handlers
import mimetypes
import os
import pathlib
import queue
import re
import signal
import socket
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib
from collections import deque


VERSION = "1.1.0"
UPSTREAM_VERSION = "1.2318101200"
UPSTREAM_COMMIT = "dc46d197ffdfa590d7691420a6b67e9cd4a4a6ae"
SERVER_HEADER = "SynologyEdgeBridge/{}".format(VERSION)
DEFAULT_PORT = 8088
REQUEST_DEADLINE_SECONDS = 20
MAX_PORT = 65535
REGISTRATION_FILENAME = ".registrations"
AEB_ALLOWED_HOSTS_DEFAULT = "*.lgthinq.com,lgthinq.com"
PRIVATE_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
)
DNS_SLOTS = threading.BoundedSemaphore(4)
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "proxy-connection",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "user-agent",
    "accept-encoding",
}
CROSS_ORIGIN_SAFE_HEADERS = {
    "accept",
    "accept-encoding",
    "accept-language",
    "cache-control",
    "content-type",
    "if-match",
    "if-modified-since",
    "if-none-match",
    "if-unmodified-since",
    "range",
    "user-agent",
}
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/assets/app.css": ("app.css", "text/css; charset=utf-8"),
    "/assets/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/assets/theme.js": ("theme.js", "application/javascript; charset=utf-8"),
    "/assets/icon.png": ("icon.png", "image/png"),
}


def utc_now():
    return dt.datetime.now(dt.timezone.utc)


def isoformat(value=None):
    value = value or utc_now()
    return value.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def as_bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on", "enabled"}


def bounded_int(value, default, minimum, maximum):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(minimum, min(parsed, maximum))


def mask_ip(value):
    """Return an operationally useful but non-sensitive address label."""
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return "unknown"
    if address.version == 4:
        parts = str(address).split(".")
        return "{}.{}.{}.•••".format(parts[0], parts[1], parts[2])
    exploded = address.exploded.split(":")
    return "{}:{}:{}:••••".format(exploded[0], exploded[1], exploded[2])


def redact_error(message):
    text = str(message)
    text = re.sub(r"(?i)(authorization|token|key|secret)=([^&\s]+)", r"\1=••••", text)
    text = re.sub(
        r"(?i)(smartthings_bearer_token|password|secret|signature|sig)\s*[:=]\s*([^&\s]+)",
        r"\1=••••",
        text,
    )
    text = re.sub(r"(?i)bearer\s+[a-z0-9._~+/=-]+", "Bearer ••••", text)
    return text[:240]


def decode_response_body(data, content_encoding, limit):
    """Decode common upstream encodings while enforcing the decompressed limit."""
    encoding = (content_encoding or "identity").strip().lower()
    if encoding in {"", "identity"}:
        return data
    if encoding == "gzip":
        wbits_values = (16 + zlib.MAX_WBITS,)
    elif encoding == "deflate":
        wbits_values = (zlib.MAX_WBITS, -zlib.MAX_WBITS)
    else:
        raise RequestProblem(502, "unsupported upstream Content-Encoding")

    last_error = None
    for wbits in wbits_values:
        try:
            decoder = zlib.decompressobj(wbits)
            decoded = decoder.decompress(data, limit + 1)
            if len(decoded) > limit or decoder.unconsumed_tail:
                raise RequestProblem(502, "forward response is too large after decompression")
            decoded += decoder.flush(limit + 1 - len(decoded))
            if len(decoded) > limit:
                raise RequestProblem(502, "forward response is too large after decompression")
            return decoded
        except zlib.error as exc:
            last_error = exc
    raise RequestProblem(502, "upstream response compression is invalid") from last_error


def discover_lan_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("1.1.1.1", 53))
        return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


def resolve_addresses(hostname, port, timeout):
    """Resolve DNS with a bounded number of daemon workers and a deadline."""
    if not DNS_SLOTS.acquire(False):
        raise RequestProblem(503, "DNS resolver is busy")
    result = queue.Queue(maxsize=1)

    def worker():
        try:
            result.put((True, socket.getaddrinfo(hostname, port)))
        except Exception as exc:
            result.put((False, exc))
        finally:
            DNS_SLOTS.release()

    thread = threading.Thread(target=worker, name="edgebridge-dns", daemon=True)
    thread.start()
    try:
        succeeded, value = result.get(timeout=timeout)
    except queue.Empty:
        raise RequestProblem(504, "target DNS lookup timed out")
    if not succeeded:
        raise RequestProblem(502, "target DNS lookup failed")
    return value


def parse_address(value, require_port=False):
    """Parse an IP or IP:port value. Hostnames are deliberately rejected."""
    if not value:
        raise ValueError("address is required")
    value = value.strip()
    host = value
    port = None

    if value.startswith("["):
        closing = value.find("]")
        if closing < 0:
            raise ValueError("invalid bracketed address")
        host = value[1:closing]
        suffix = value[closing + 1 :]
        if suffix:
            if not suffix.startswith(":"):
                raise ValueError("invalid address suffix")
            port = suffix[1:]
    elif value.count(":") == 1:
        candidate_host, candidate_port = value.rsplit(":", 1)
        if candidate_port:
            host, port = candidate_host, candidate_port
    elif value.count(":") > 1:
        host = value

    address = ipaddress.ip_address(host)
    if port is not None:
        if not str(port).isdigit():
            raise ValueError("port must be numeric")
        port = int(port)
        if not 1 <= port <= MAX_PORT:
            raise ValueError("port is out of range")
    if require_port and port is None:
        raise ValueError("port is required")
    return str(address), port


def format_address(address):
    host, port = address
    if port is None:
        return host
    if ":" in host:
        return "[{}]:{}".format(host, port)
    return "{}:{}".format(host, port)


class BridgeConfig(object):
    """Validated runtime configuration loaded from edgebridge.cfg."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        parser = configparser.ConfigParser()
        if self.path.exists() and not parser.read(str(self.path), encoding="utf-8"):
            raise ValueError("unable to read configuration")
        section = parser["config"] if parser.has_section("config") else {}

        self.bind_host = str(section.get("Server_IP", "")).strip() or "0.0.0.0"
        self.port = bounded_int(section.get("Server_Port"), DEFAULT_PORT, 1, MAX_PORT)
        self.forward_timeout = bounded_int(section.get("forwarding_timeout"), 5, 1, 15)
        self.hub_timeout = bounded_int(section.get("hub_timeout"), 5, 1, 15)
        self.max_request_body = bounded_int(
            section.get("Max_Request_Body_Bytes"), 1024 * 1024, 1024, 16 * 1024 * 1024
        )
        self.max_response_body = bounded_int(
            section.get("Max_Response_Body_Bytes"), 4 * 1024 * 1024, 1024, 32 * 1024 * 1024
        )
        self.dashboard_enabled = as_bool(section.get("Dashboard_Enabled"), True)
        self.allow_private_targets = as_bool(section.get("Allow_Private_Forward_Targets"), False)
        self.console_output = as_bool(section.get("console_output"), False)
        self.log_level = str(section.get("Log_Level", "info")).strip().upper()
        self.allowed_client_text = str(section.get("Allowed_Client_Networks", "private")).strip()
        self.allowed_clients = self._parse_networks(self.allowed_client_text, default="private")
        self.hub_client_text = str(section.get("Hub_Client_Networks", "loopback")).strip()
        self.hub_clients = self._parse_networks(self.hub_client_text, default="loopback")
        self.aeb_enabled = as_bool(section.get("AEB_Enabled"), True)
        self.aeb_client_text = str(section.get("AEB_Client_Networks", "private")).strip()
        self.aeb_clients = self._parse_networks(self.aeb_client_text, default="private")
        self.aeb_allowed_host_text = str(
            section.get("AEB_Allowed_Hosts", AEB_ALLOWED_HOSTS_DEFAULT)
        ).strip()
        self.aeb_allowed_hosts = self._parse_host_patterns(self.aeb_allowed_host_text)
        self.token_client_text = str(
            section.get("Token_Client_Networks", self.hub_client_text)
        ).strip()
        self.token_clients = self._parse_networks(self.token_client_text, default="loopback")
        self.max_registrations = bounded_int(section.get("Max_Registrations"), 512, 1, 4096)
        self.max_registrations_per_device = bounded_int(
            section.get("Max_Registrations_Per_Device"), 16, 1, 128
        )
        self.smartthings_token = str(section.get("SmartThings_Bearer_Token", "")).strip()
        if self.smartthings_token.lower().startswith("bearer "):
            self.smartthings_token = self.smartthings_token[7:].strip()

        try:
            bind_address = ipaddress.ip_address(self.bind_host)
        except ValueError:
            raise ValueError("Server_IP must be an IPv4 address or left blank")
        if bind_address.version != 4:
            raise ValueError("IPv6 bind addresses are not supported by this package")

    @staticmethod
    def _parse_networks(value, default="private"):
        selected = (value or default).lower()
        if selected == "private":
            return PRIVATE_NETWORKS
        if selected == "loopback":
            return (
                ipaddress.ip_network("127.0.0.0/8"),
                ipaddress.ip_network("::1/128"),
            )
        networks = []
        for item in value.split(","):
            item = item.strip()
            if item:
                networks.append(ipaddress.ip_network(item, strict=False))
        if not networks:
            raise ValueError("Allowed_Client_Networks cannot be empty")
        return tuple(networks)

    def client_allowed(self, host):
        return self._address_in_networks(host, self.allowed_clients)

    def aeb_client_allowed(self, host):
        return self.aeb_enabled and self._address_in_networks(host, self.aeb_clients)

    @staticmethod
    def _parse_host_patterns(value):
        patterns = []
        for item in str(value or "").split(","):
            pattern = item.strip().rstrip(".").lower()
            suffix = pattern[2:] if pattern.startswith("*.") else pattern
            if (
                not suffix
                or "*" in suffix
                or not re.match(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$", suffix)
            ):
                raise ValueError("AEB_Allowed_Hosts contains an invalid hostname pattern")
            patterns.append(pattern)
        if not patterns:
            raise ValueError("AEB_Allowed_Hosts cannot be empty")
        return tuple(dict.fromkeys(patterns))

    def aeb_host_allowed(self, host):
        if not self.aeb_enabled or not host:
            return False
        normalised = host.rstrip(".").lower()
        for pattern in self.aeb_allowed_hosts:
            if pattern.startswith("*."):
                if normalised.endswith("." + pattern[2:]):
                    return True
            elif normalised == pattern:
                return True
        return False

    def aeb_target_allowed(self, target):
        try:
            parsed = urllib.parse.urlsplit(target)
            hostname = parsed.hostname
        except ValueError:
            return False
        return parsed.scheme.lower() == "https" and self.aeb_host_allowed(hostname)

    def token_client_allowed(self, host):
        return self._address_in_networks(host, self.token_clients)

    def hub_client_allowed(self, host):
        return self._address_in_networks(host, self.hub_clients)

    @staticmethod
    def _address_in_networks(host, networks):
        try:
            address = ipaddress.ip_address(host.split("%", 1)[0])
        except ValueError:
            return False
        if address.version == 6 and address.ipv4_mapped:
            address = address.ipv4_mapped
        return any(address in network for network in networks if network.version == address.version)


class RegistrationStore(object):
    """Thread-safe, atomic JSONL persistence compatible with upstream files."""

    def __init__(self, state_dir, logger, event_callback):
        self.state_dir = pathlib.Path(state_dir)
        self.path = self.state_dir / REGISTRATION_FILENAME
        self.logger = logger
        self.event_callback = event_callback
        self.lock = threading.RLock()
        self.records = []
        self.failures = {}
        self.healthy = True
        self.last_saved_at = None
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._load()

    @staticmethod
    def _normalise_record(record):
        devaddr = parse_address(format_address(tuple(record["devaddr"])), require_port=False)
        hubaddr = parse_address(format_address(tuple(record["hubaddr"])), require_port=True)
        edgeid = str(uuid.UUID(str(record["edgeid"]))).lower()
        return {"devaddr": devaddr, "hubaddr": hubaddr, "edgeid": edgeid}

    def _load(self):
        if not self.path.exists():
            return
        loaded = []
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                for line_number, line in enumerate(handle, 1):
                    if not line.strip():
                        continue
                    try:
                        record = self._normalise_record(json.loads(line))
                    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
                        raise ValueError("invalid registration line {}: {}".format(line_number, exc))
                    key = (record["devaddr"], record["edgeid"])
                    loaded = [item for item in loaded if (item["devaddr"], item["edgeid"]) != key]
                    loaded.append(record)
            self.records = loaded
        except (OSError, ValueError) as exc:
            self.healthy = False
            stamp = utc_now().strftime("%Y%m%dT%H%M%SZ")
            quarantine = self.path.with_name("{}.corrupt-{}".format(self.path.name, stamp))
            try:
                os.replace(str(self.path), str(quarantine))
            except OSError:
                pass
            self.logger.error("Registration state was quarantined: %s", redact_error(exc))
            self.event_callback("error", "state", "등록 정보 파일이 손상되어 격리했습니다.", code="state.quarantined")

    def _save_locked(self):
        temporary = self.path.with_suffix(".tmp")
        try:
            with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                for record in self.records:
                    serialisable = {
                        "devaddr": list(record["devaddr"]),
                        "edgeid": record["edgeid"],
                        "hubaddr": list(record["hubaddr"]),
                    }
                    handle.write(json.dumps(serialisable, separators=(",", ":")) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(str(temporary), str(self.path))
            self.healthy = True
            self.last_saved_at = isoformat()
        except OSError:
            self.healthy = False
            try:
                temporary.unlink()
            except OSError:
                pass
            raise

    def register(
        self,
        devaddr,
        hubaddr,
        edgeid,
        max_records=None,
        max_records_per_device=None,
    ):
        key = (devaddr, edgeid)
        with self.lock:
            existing = any((item["devaddr"], item["edgeid"]) == key for item in self.records)
            if not existing and max_records is not None and len(self.records) >= max_records:
                raise OverflowError("registration limit reached")
            device_count = sum(1 for item in self.records if item["devaddr"] == devaddr)
            if (
                not existing
                and max_records_per_device is not None
                and device_count >= max_records_per_device
            ):
                raise OverflowError("device registration limit reached")
            old_records = list(self.records)
            self.records = [item for item in self.records if (item["devaddr"], item["edgeid"]) != key]
            self.records.append({"devaddr": devaddr, "hubaddr": hubaddr, "edgeid": edgeid})
            try:
                self._save_locked()
            except OSError:
                self.records = old_records
                raise
            self.failures.pop(key, None)

    def unregister(self, devaddr, edgeid):
        key = (devaddr, edgeid)
        with self.lock:
            old_records = list(self.records)
            self.records = [item for item in self.records if (item["devaddr"], item["edgeid"]) != key]
            if len(old_records) == len(self.records):
                return False
            try:
                self._save_locked()
            except OSError:
                self.records = old_records
                raise
            self.failures.pop(key, None)
            return True

    def matching(self, client_address):
        host, port = client_address[0], client_address[1]
        with self.lock:
            return [
                dict(item)
                for item in self.records
                if item["devaddr"][0] == host
                and (item["devaddr"][1] is None or item["devaddr"][1] == port)
            ]

    def mark_delivery(self, record, success):
        key = (record["devaddr"], record["edgeid"])
        with self.lock:
            if success:
                self.failures.pop(key, None)
                return False
            count = self.failures.get(key, 0) + 1
            self.failures[key] = count
            if count < 3:
                return False
            old_records = list(self.records)
            self.records = [item for item in self.records if (item["devaddr"], item["edgeid"]) != key]
            try:
                self._save_locked()
            except OSError:
                self.records = old_records
                return False
            self.failures.pop(key, None)
            return True

    def snapshot(self):
        with self.lock:
            return [dict(item) for item in self.records]


class BridgeState(object):
    def __init__(self, config, state_dir, logger):
        self.config = config
        self.state_dir = pathlib.Path(state_dir)
        self.logger = logger
        self.started_at = utc_now()
        self.lock = threading.RLock()
        self.events = deque(maxlen=30)
        self.metrics = {
            "ping": 0,
            "aeb_ping": 0,
            "aeb_forwarded": 0,
            "aeb_failed": 0,
            "aeb_blocked": 0,
            "forwarded": 0,
            "forward_failed": 0,
            "device_messages": 0,
            "hub_deliveries": 0,
            "hub_failed": 0,
            "registrations_changed": 0,
            "rejected": 0,
            "active_forwarding": 0,
        }
        self.last_activity_at = None
        self.last_error_at = None
        self.registration_store = RegistrationStore(state_dir, logger, self.add_event)
        self.add_event("success", "service", "브리지 서비스를 시작했습니다.", code="service.started")

    def add_event(self, level, event_type, message, code=None, params=None):
        # code/params identify the event language-independently so the
        # dashboard can translate it; message stays Korean for logs and as a
        # fallback for clients that do not know the code.
        item = {
            "at": isoformat(),
            "level": level,
            "type": event_type,
            "message": redact_error(message),
        }
        if code:
            item["code"] = code
            if params:
                item["params"] = params
        with self.lock:
            self.events.appendleft(item)
            self.last_activity_at = item["at"]
            if level == "error":
                self.last_error_at = item["at"]
        log_method = getattr(self.logger, "warning" if level == "warning" else level, self.logger.info)
        log_method("[%s] %s", event_type, item["message"])

    def increment(self, name, amount=1):
        with self.lock:
            self.metrics[name] = self.metrics.get(name, 0) + amount
            self.last_activity_at = isoformat()

    def aeb_ping(self):
        with self.lock:
            metrics = dict(self.metrics)
        return {
            "ok": True,
            "battery": 100,
            "variant": "AndroidEdgeBridge",
            "bridgeDevice": "AndroidEdgeBridge",
            "bridgeVersion": VERSION,
            "serverStartTime": int(self.started_at.timestamp() * 1000),
            "serverStartTimeIso": isoformat(self.started_at),
            "advertised": {
                "serviceType": "_edgebridge._tcp.local.",
                "ip": discover_lan_ip(),
                "port": self.config.port,
            },
            "supportedAiOptions": [],
            "stOauthConnected": False,
            "stTokenConfigured": bool(self.config.smartthings_token),
            "stTokenValid": False,
            "accessTokenExpiresAt": None,
            "accessTokenMinutesLeft": None,
            "mqtt": {"total": 0, "connected": 0, "sessions": []},
            "blocked": {
                "hosts": metrics.get("aeb_blocked", 0),
                "attempts": metrics.get("aeb_blocked", 0),
            },
            "compatibility": "manual-address",
            "aebEnabled": self.config.aeb_enabled,
        }

    def status(self, request_host):
        records = self.registration_store.snapshot()
        with self.lock:
            metrics = dict(self.metrics)
            events = list(self.events)[:12]
            last_activity = self.last_activity_at
            last_error = self.last_error_at
        lan_ip = discover_lan_ip()
        public_host = request_host.split(":", 1)[0].strip("[]") if request_host else lan_ip
        if public_host in {"0.0.0.0", "::", "localhost", "127.0.0.1"}:
            public_host = lan_ip
        return {
            "schemaVersion": 1,
            "service": {
                "status": "online" if self.registration_store.healthy else "degraded",
                "ready": True,
                "version": VERSION,
                "upstreamVersion": UPSTREAM_VERSION,
                "upstreamCommit": UPSTREAM_COMMIT[:12],
                "startedAt": isoformat(self.started_at),
                "uptimeSeconds": max(0, int((utc_now() - self.started_at).total_seconds())),
                "hostname": socket.gethostname(),
                "pythonVersion": "{}.{}.{}".format(*sys.version_info[:3]),
            },
            "listen": {
                "bindAddress": self.config.bind_host,
                "lanAddress": lan_ip,
                "port": self.config.port,
                "browserUrl": "http://{}:{}".format(public_host, self.config.port),
            },
            "metrics": metrics,
            "registrations": [
                {
                    "deviceAddress": mask_ip(record["devaddr"][0]),
                    "devicePort": record["devaddr"][1],
                    "hubAddress": mask_ip(record["hubaddr"][0]),
                    "hubPort": record["hubaddr"][1],
                    "edgeId": "{}…".format(record["edgeid"][:8]),
                }
                for record in records
            ],
            "storage": {
                "healthy": self.registration_store.healthy,
                "lastSavedAt": self.registration_store.last_saved_at,
            },
            "configuration": {
                "smartThingsTokenConfigured": bool(self.config.smartthings_token),
                "forwardingTimeoutSeconds": self.config.forward_timeout,
                "hubTimeoutSeconds": self.config.hub_timeout,
                "allowedClientNetworks": self.config.allowed_client_text,
                "hubClientNetworks": self.config.hub_client_text,
                "aebEnabled": self.config.aeb_enabled,
                "aebClientNetworks": self.config.aeb_client_text,
                "aebAllowedHosts": self.config.aeb_allowed_host_text,
                "aebDiscovery": "manual-address",
                "tokenClientNetworks": self.config.token_client_text,
                "privateForwardTargetsAllowed": self.config.allow_private_targets,
                "dashboardEnabled": self.config.dashboard_enabled,
            },
            "events": events,
            "lastActivityAt": last_activity,
            "lastErrorAt": last_error,
            "refreshedAt": isoformat(),
        }


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Return redirects to the caller instead of following an unvalidated URL."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        del req, fp, code, msg, headers, newurl
        return None


class PinnedHTTPConnection(http.client.HTTPConnection):
    """HTTP connection whose DNS result is fixed after policy validation."""

    def __init__(self, host, port, pinned_ip, timeout):
        self.pinned_ip = pinned_ip
        super(PinnedHTTPConnection, self).__init__(host, port=port, timeout=timeout)

    def connect(self):
        self.sock = socket.create_connection(
            (self.pinned_ip, self.port), self.timeout, self.source_address
        )
        if self._tunnel_host:
            self._tunnel()


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection pinned to a vetted IP while preserving SNI checks."""

    def __init__(self, host, port, pinned_ip, timeout):
        self.pinned_ip = pinned_ip
        super(PinnedHTTPSConnection, self).__init__(
            host, port=port, timeout=timeout, context=ssl.create_default_context()
        )

    def connect(self):
        self.sock = socket.create_connection(
            (self.pinned_ip, self.port), self.timeout, self.source_address
        )
        if self._tunnel_host:
            self._tunnel()
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


class BridgeHTTPServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 32

    def __init__(self, address, handler_class, state, static_dir):
        self.state = state
        self.static_dir = pathlib.Path(static_dir)
        self.worker_slots = threading.BoundedSemaphore(32)
        self.outbound_opener = urllib.request.build_opener(SafeRedirectHandler())
        super(BridgeHTTPServer, self).__init__(address, handler_class)

    def process_request(self, request, client_address):
        if not self.worker_slots.acquire(False):
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            request.close()
            self.state.increment("rejected")
            return
        try:
            super(BridgeHTTPServer, self).process_request(request, client_address)
        except Exception:
            self.worker_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super(BridgeHTTPServer, self).process_request_thread(request, client_address)
        finally:
            self.worker_slots.release()


class BridgeHandler(http.server.BaseHTTPRequestHandler):
    # Closing each connection prevents unread payloads from being interpreted as
    # another request. EdgeBridge messages are tiny and do not need keep-alive.
    protocol_version = "HTTP/1.0"
    server_version = SERVER_HEADER
    sys_version = ""

    def setup(self):
        super(BridgeHandler, self).setup()
        self.connection.settimeout(5)
        self.deadline_at = time.monotonic() + REQUEST_DEADLINE_SECONDS
        self.deadline_timer = threading.Timer(REQUEST_DEADLINE_SECONDS, self._expire_connection)
        self.deadline_timer.daemon = True
        self.deadline_timer.start()

    def finish(self):
        timer = getattr(self, "deadline_timer", None)
        if timer is not None:
            timer.cancel()
        super(BridgeHandler, self).finish()

    def _expire_connection(self):
        try:
            self.connection.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def _remaining_budget(self):
        remaining = self.deadline_at - time.monotonic()
        if remaining <= 0:
            raise RequestProblem(504, "request deadline exceeded")
        return remaining

    def _run_deadlined(self, operation):
        """Run outbound I/O without allowing slow-drip peers past the request deadline."""
        result = queue.Queue(maxsize=1)
        holder = {}

        def worker():
            try:
                result.put((True, operation(holder)))
            except Exception as exc:
                result.put((False, exc))

        thread = threading.Thread(target=worker, name="edgebridge-outbound", daemon=True)
        thread.start()
        try:
            succeeded, value = result.get(timeout=self._remaining_budget())
        except queue.Empty:
            connection = holder.get("connection")
            if connection is not None:
                connection.close()
            raise RequestProblem(504, "outbound request deadline exceeded")
        if not succeeded:
            raise value
        return value

    def do_HEAD(self):
        self._run_dispatch(send_body=False)

    def do_GET(self):
        self._run_dispatch()

    def do_POST(self):
        self._run_dispatch()

    def do_PUT(self):
        self._run_dispatch()

    def do_DELETE(self):
        self._run_dispatch()

    def do_PATCH(self):
        self._run_dispatch()

    def log_message(self, _format, *_args):
        return

    @property
    def state(self):
        return self.server.state

    @property
    def config(self):
        return self.state.config

    def _run_dispatch(self, send_body=True):
        try:
            self._dispatch(send_body=send_body)
        except RequestProblem as problem:
            self._send_error(problem.status, problem.message)
        except socket.timeout:
            self._send_error(408, "request timed out")
        except Exception:
            self.state.logger.exception("Unhandled request error")
            self._send_error(500, "internal bridge error")

    def _dispatch(self, send_body=True):
        transfer_encoding = self.headers.get("Transfer-Encoding")
        if transfer_encoding and transfer_encoding.lower() != "identity":
            self._send_error(501, "chunked request bodies are not supported")
            return
        if not self.config.client_allowed(self.client_address[0]):
            self.state.increment("rejected")
            self._send_error(403, "client network is not allowed")
            return

        split = urllib.parse.urlsplit(self.path)
        path = split.path
        if path in STATIC_FILES:
            if self.command not in {"GET", "HEAD"}:
                self._send_error(405, "method not allowed", allow="GET, HEAD")
                return
            self._serve_static(path, send_body=send_body)
            return

        if path == "/api/admin/status":
            if not self.config.dashboard_enabled:
                self._send_error(404, "dashboard is disabled")
                return
            if self.command != "GET":
                self._send_error(405, "method not allowed", allow="GET")
                return
            self._send_json(200, self.state.status(self.headers.get("Host", "")))
            return

        if path == "/api/ping":
            if self.command not in {"GET", "POST"}:
                self._send_error(405, "method not allowed", allow="GET, POST")
                return
            if self.command == "POST":
                self._read_body()
            self.state.increment("ping")
            if self.config.aeb_client_allowed(self.client_address[0]):
                self.state.increment("aeb_ping")
            self._send_json(200, self.state.aeb_ping())
            return

        if path.lower() == "/api/register":
            if not self.config.hub_client_allowed(self.client_address[0]):
                self.state.increment("rejected")
                self._send_error(403, "registration client is not an allowed Hub")
                return
            if self.command not in {"POST", "DELETE"}:
                self._send_error(405, "method not allowed", allow="POST, DELETE")
                return
            self._read_body()
            self._handle_register(split.query)
            return

        if path.lower() == "/api/forward":
            self._aeb_restricted_forward = False
            generic_allowed = self.config.hub_client_allowed(self.client_address[0])
            aeb_client = self.config.aeb_client_allowed(self.client_address[0])
            if aeb_client:
                try:
                    aeb_target = self._extract_forward_url()
                except RequestProblem:
                    if not generic_allowed:
                        # Let the normal parser return the precise 4xx without
                        # performing DNS or outbound network I/O.
                        self._aeb_restricted_forward = True
                else:
                    if self.config.aeb_target_allowed(aeb_target):
                        # LG requests always use AEB response semantics, even
                        # when the Station is also in the generic Hub allowlist.
                        self._aeb_restricted_forward = True
                    elif not generic_allowed:
                        self.state.increment("rejected")
                        self.state.increment("forward_failed")
                        self.state.increment("aeb_blocked")
                        self.state.add_event(
                            "warning",
                            "aeb",
                            "허용되지 않은 ThinQ/AEB 외부 전달 요청을 차단했습니다.",
                            code="aeb.blocked",
                        )
                        self._send_error(403, "AEB forwarding is limited to allowed HTTPS hosts")
                        return
            if not generic_allowed and not self._aeb_restricted_forward:
                self.state.increment("rejected")
                self.state.increment("forward_failed")
                self._send_error(403, "forward client is not allowed")
                return
            if self.command not in {"GET", "POST", "PUT", "DELETE"}:
                self._send_error(405, "method not allowed", allow="GET, POST, PUT, DELETE")
                return
            self._handle_forward()
            return

        matches = self.state.registration_store.matching(self.client_address)
        if matches:
            self._handle_device_message(matches)
            return
        self._send_error(404, "unregistered address or endpoint")

    def _read_body(self):
        content_lengths = self.headers.get_all("Content-Length", [])
        if len(content_lengths) > 1:
            raise RequestProblem(400, "multiple Content-Length headers are not allowed")
        raw_length = content_lengths[0] if content_lengths else "0"
        try:
            length = int(raw_length)
        except ValueError:
            raise RequestProblem(400, "invalid Content-Length")
        if length < 0:
            raise RequestProblem(400, "invalid Content-Length")
        if length > self.config.max_request_body:
            raise RequestProblem(413, "request body is too large")
        if not length:
            return b""
        try:
            body = self.rfile.read(length)
        except socket.timeout:
            raise RequestProblem(408, "request body timed out")
        if len(body) != length:
            raise RequestProblem(400, "request body ended early")
        return body

    def _handle_register(self, query):
        try:
            pairs = urllib.parse.parse_qsl(query, keep_blank_values=True, strict_parsing=True)
        except ValueError:
            self._send_error(400, "invalid registration query")
            return
        values = {}
        for key, value in pairs:
            lowered = key.lower()
            if lowered not in {"devaddr", "hubaddr", "edgeid"} or lowered in values:
                self._send_error(400, "invalid or duplicate registration argument")
                return
            values[lowered] = value
        if set(values) != {"devaddr", "hubaddr", "edgeid"}:
            self._send_error(400, "devaddr, hubaddr, and edgeid are required")
            return
        try:
            devaddr = parse_address(values["devaddr"], require_port=False)
            hubaddr = parse_address(values["hubaddr"], require_port=True)
            raw_edgeid = values["edgeid"].strip().lower()
            edgeid = str(uuid.UUID(raw_edgeid)).lower()
            if raw_edgeid != edgeid:
                raise ValueError("edgeid must use canonical UUID syntax")
        except (ValueError, ipaddress.AddressValueError):
            self._send_error(400, "invalid registration value")
            return

        peer_ip = self.client_address[0].split("%", 1)[0]
        try:
            peer_address = ipaddress.ip_address(peer_ip)
            if peer_address.version == 6 and peer_address.ipv4_mapped:
                peer_address = peer_address.ipv4_mapped
        except ValueError:
            self._send_error(403, "registration peer address could not be verified")
            return
        if str(peer_address) != hubaddr[0]:
            self.state.increment("rejected")
            self._send_error(403, "hubaddr must match the registering hub address")
            return

        try:
            if self.command == "POST":
                self.state.registration_store.register(
                    devaddr,
                    hubaddr,
                    edgeid,
                    max_records=self.config.max_registrations,
                    max_records_per_device=self.config.max_registrations_per_device,
                )
                self.state.add_event(
                    "success",
                    "registration",
                    "Edge 장치 등록을 추가하거나 갱신했습니다.",
                    code="registration.saved",
                )
                status = 200
            else:
                removed = self.state.registration_store.unregister(devaddr, edgeid)
                if not removed:
                    self._send_error(404, "registration not found")
                    return
                self.state.add_event("warning", "registration", "Edge 장치 등록을 삭제했습니다.", code="registration.deleted")
                status = 200
        except OverflowError:
            self.state.add_event("warning", "registration", "최대 등록 수에 도달했습니다.", code="registration.limit")
            self._send_error(429, "registration limit reached")
            return
        except OSError:
            self.state.add_event("error", "storage", "등록 정보를 저장하지 못했습니다.", code="storage.save_failed")
            self._send_error(507, "registration state could not be saved")
            return
        self.state.increment("registrations_changed")
        self._send(status, b"")

    def _extract_forward_url(self):
        marker = "url="
        query_index = self.path.find("?")
        if query_index < 0:
            raise RequestProblem(400, "url is required")
        query = self.path[query_index + 1 :]
        if not query.lower().startswith(marker):
            raise RequestProblem(400, "url must be the first and only bridge argument")
        target = query[len(marker) :]
        # Preserve percent escapes inside an already-formed URL. Decode once
        # only when the entire URL was encoded as a query value.
        if target.lower().startswith(("http://", "https://")):
            # Some clients encode an already-escaped target as the outer query
            # value, turning %20 into %2520. Peel only that wrapper layer.
            target = re.sub(r"(?i)%25(?=[0-9a-f]{2})", "%", target)
        else:
            target = urllib.parse.unquote(target)
        if not target:
            raise RequestProblem(400, "url is required")
        if len(target) > 8192:
            raise RequestProblem(414, "forward URL is too long")
        return target

    def _validate_target(self, target, timeout=None):
        try:
            parsed = urllib.parse.urlsplit(target)
            target_port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
        except ValueError:
            raise RequestProblem(400, "forward URL is invalid")
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise RequestProblem(400, "only http and https targets are supported")
        if parsed.username or parsed.password:
            raise RequestProblem(400, "URL user information is not allowed")
        hostname = parsed.hostname.rstrip(".").lower()
        if hostname == "api.smartthings.com" and parsed.scheme.lower() != "https":
            raise RequestProblem(400, "SmartThings API requires HTTPS")
        addresses = [
            item[4][0].split("%", 1)[0]
            for item in resolve_addresses(
                hostname,
                target_port,
                min(self.config.forward_timeout, timeout or self.config.forward_timeout),
            )
        ]
        unique_addresses = list(dict.fromkeys(addresses))
        if not unique_addresses:
            raise RequestProblem(502, "target DNS lookup returned no addresses")
        if not self.config.allow_private_targets:
            for item in unique_addresses:
                if not ipaddress.ip_address(item).is_global:
                    raise RequestProblem(403, "private forwarding targets are blocked")
        return parsed, hostname, unique_addresses[0], target_port

    def _outbound_headers(self, hostname, body, client_host=None):
        headers = {}
        blocked_headers = set(HOP_BY_HOP_HEADERS)
        for connection_header in self.headers.get_all("Connection", []):
            blocked_headers.update(
                token.strip().lower() for token in connection_header.split(",") if token.strip()
            )
        for connection_header in self.headers.get_all("Proxy-Connection", []):
            blocked_headers.update(
                token.strip().lower() for token in connection_header.split(",") if token.strip()
            )
        for key, value in self.headers.items():
            if key.lower() not in blocked_headers:
                headers[key] = value
        if client_host is None:
            client_host = getattr(self, "client_address", ("127.0.0.1", 0))[0]
        if hostname == "api.smartthings.com" and not any(key.lower() == "authorization" for key in headers):
            if self.config.smartthings_token and self.config.token_client_allowed(client_host):
                headers["Authorization"] = "Bearer {}".format(self.config.smartthings_token)
        headers["Accept"] = headers.get("Accept", "*/*")
        headers["Accept-Encoding"] = "identity"
        headers["User-Agent"] = "SmartThings Edge Hub"
        if body:
            headers["Content-Length"] = str(len(body))
        return headers

    @staticmethod
    def _remove_headers(headers, names):
        lowered = {name.lower() for name in names}
        for key in list(headers):
            if key.lower() in lowered:
                headers.pop(key, None)

    def _perform_forward_hop(
        self,
        parsed,
        hostname,
        pinned_ip,
        target_port,
        method,
        body,
        headers,
        timeout,
        connection_holder=None,
    ):
        hop_headers = dict(headers)
        self._remove_headers(hop_headers, {"Host", "Content-Length"})
        default_port = 443 if parsed.scheme.lower() == "https" else 80
        host_header = "[{}]".format(hostname) if ":" in hostname else hostname
        if target_port != default_port:
            host_header = "{}:{}".format(host_header, target_port)
        hop_headers["Host"] = host_header
        if body or method in {"POST", "PUT", "PATCH"}:
            hop_headers["Content-Length"] = str(len(body))
        request_path = urllib.parse.urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
        connection_class = PinnedHTTPSConnection if parsed.scheme.lower() == "https" else PinnedHTTPConnection
        connection = connection_class(
            hostname, target_port, pinned_ip, timeout=timeout
        )
        if connection_holder is not None:
            connection_holder["connection"] = connection
        try:
            connection.request(
                method,
                request_path,
                body=body if body else (b"" if method in {"POST", "PUT", "PATCH"} else None),
                headers=hop_headers,
            )
            response = connection.getresponse()
            raw_response_body = response.read(self.config.max_response_body + 1)
            if len(raw_response_body) > self.config.max_response_body:
                raise RequestProblem(502, "forward response is too large")
            response_body = decode_response_body(
                raw_response_body,
                response.getheader("Content-Encoding"),
                self.config.max_response_body,
            )
            return (
                response.status,
                response_body,
                self._safe_response_headers(response.headers),
                response.getheader("Location"),
            )
        finally:
            connection.close()

    def _handle_forward(self):
        aeb_request = bool(getattr(self, "_aeb_restricted_forward", False))
        try:
            body = self._read_body()
            target = self._extract_forward_url()
        except RequestProblem as problem:
            self.state.increment("forward_failed")
            if aeb_request:
                self.state.increment("aeb_failed")
            self._send_error(problem.status, problem.message)
            return

        method = self.command
        current_body = body
        current_target = target
        headers = None
        previous_origin = None
        self.state.increment("active_forwarding", 1)
        try:
            for redirect_count in range(4):
                remaining = self._remaining_budget()
                if aeb_request and not self.config.aeb_target_allowed(current_target):
                    self.state.increment("aeb_blocked")
                    raise RequestProblem(403, "AEB redirect target is not an allowed HTTPS host")
                parsed, hostname, pinned_ip, target_port = self._validate_target(
                    current_target, timeout=remaining
                )
                origin = (parsed.scheme.lower(), hostname, target_port)
                if headers is None:
                    headers = self._outbound_headers(hostname, current_body)
                elif origin != previous_origin:
                    if current_body or method not in {"GET", "HEAD"}:
                        raise RequestProblem(502, "unsafe cross-origin redirect was blocked")
                    for key in list(headers):
                        if key.lower() not in CROSS_ORIGIN_SAFE_HEADERS:
                            headers.pop(key, None)

                hop_timeout = min(self.config.forward_timeout, self._remaining_budget())
                status, response_body, response_headers, location = self._run_deadlined(
                    lambda holder: self._perform_forward_hop(
                        parsed,
                        hostname,
                        pinned_ip,
                        target_port,
                        method,
                        current_body,
                        headers,
                        hop_timeout,
                        connection_holder=holder,
                    )
                )
                if status not in {301, 302, 303, 307, 308} or not location:
                    break
                if redirect_count == 3:
                    raise RequestProblem(508, "too many forward redirects")

                next_target = urllib.parse.urljoin(current_target, location)
                if status in {302, 303} and method != "HEAD":
                    method = "GET"
                    current_body = b""
                    self._remove_headers(headers, {"Content-Length", "Content-Type", "Transfer-Encoding"})
                elif status == 301 and method == "POST":
                    method = "GET"
                    current_body = b""
                    self._remove_headers(headers, {"Content-Length", "Content-Type", "Transfer-Encoding"})
                previous_origin = origin
                current_target = next_target
        except (socket.timeout, TimeoutError, ssl.SSLError, http.client.HTTPException, OSError) as exc:
            self.state.increment("forward_failed")
            if aeb_request:
                self.state.increment("aeb_failed")
            self.state.add_event("error", "forward", "외부 요청 전달에 실패했습니다.", code="forward.failed")
            self._send_error(502, "forward request failed: {}".format(redact_error(exc)))
            return
        except RequestProblem as problem:
            self.state.increment("forward_failed")
            if aeb_request:
                self.state.increment("aeb_failed")
            self._send_error(problem.status, problem.message)
            return
        finally:
            self.state.increment("active_forwarding", -1)

        if status != 200 and not aeb_request:
            response_body = b""
        successful = 200 <= status < 300 if aeb_request else status == 200
        if successful:
            self.state.increment("forwarded")
            if aeb_request:
                self.state.increment("aeb_forwarded")
                self.state.add_event(
                    "success",
                    "aeb",
                    "LG ThinQ API에 {} 요청을 전달했습니다.".format(method),
                    code="aeb.forwarded",
                    params={"method": method},
                )
            else:
                self.state.add_event(
                    "success",
                    "forward",
                    "외부 대상에 {} 요청을 전달했습니다.".format(method),
                    code="forward.sent",
                    params={"method": method},
                )
        else:
            self.state.increment("forward_failed")
            if aeb_request:
                self.state.increment("aeb_failed")
            self.state.add_event("warning", "forward", "외부 대상 응답 상태는 {}입니다.".format(status), code="forward.status", params={"status": status})
        self._send(status, response_body, response_headers)

    @staticmethod
    def _safe_response_headers(headers):
        result = {}
        content_type = headers.get("Content-Type")
        if content_type:
            result["Content-Type"] = content_type
        return result

    def _perform_hub_delivery(
        self, record, target_path, body, headers, timeout, connection_holder=None
    ):
        connection = PinnedHTTPConnection(
            record["hubaddr"][0],
            record["hubaddr"][1],
            record["hubaddr"][0],
            timeout=timeout,
        )
        if connection_holder is not None:
            connection_holder["connection"] = connection
        try:
            connection.request("POST", target_path, body=body, headers=headers)
            return connection.getresponse().status
        finally:
            connection.close()

    def _handle_device_message(self, matches):
        try:
            body = self._read_body()
        except RequestProblem as problem:
            self._send_error(problem.status, problem.message)
            return
        self.state.increment("device_messages")
        content_type = self.headers.get("Content-Type")
        delivered = 0
        deadline_exceeded = False
        for record in matches:
            try:
                hub_timeout = min(self.config.hub_timeout, self._remaining_budget())
            except RequestProblem:
                deadline_exceeded = True
                break
            hub = format_address(record["hubaddr"])
            device = format_address(record["devaddr"])
            target_path = "/{}/{}{}".format(device, self.command, self.path)
            headers = {"Host": hub, "User-Agent": "Synology Edge Bridge"}
            if content_type:
                headers["Content-Type"] = content_type
            success = False
            transport_failed = False
            try:
                status = self._run_deadlined(
                    lambda holder: self._perform_hub_delivery(
                        record,
                        target_path,
                        body,
                        headers,
                        hub_timeout,
                        connection_holder=holder,
                    )
                )
                success = status == 200
            except RequestProblem:
                deadline_exceeded = True
                success = False
                transport_failed = True
            except (socket.timeout, TimeoutError, OSError, http.client.HTTPException):
                success = False
                transport_failed = True
            if success:
                delivered += 1
                self.state.increment("hub_deliveries")
                self.state.registration_store.mark_delivery(record, True)
            else:
                self.state.increment("hub_failed")
                # Any HTTP response proves the hub endpoint is reachable. Only
                # transport failures count toward stale-registration scrubbing.
                scrubbed = self.state.registration_store.mark_delivery(record, not transport_failed)
                if scrubbed:
                    self.state.add_event(
                        "warning",
                        "registration",
                        "연속 전달 실패로 오래된 등록을 정리했습니다.",
                        code="registration.scrubbed",
                    )
            if deadline_exceeded:
                break
        if deadline_exceeded:
            self.state.add_event("warning", "device", "요청 제한 시간 안에 일부 Hub 전달을 마치지 못했습니다.", code="device.hub_timeout")
        elif delivered:
            self.state.add_event("success", "device", "등록된 LAN 장치 메시지를 처리했습니다.", code="device.processed")
        else:
            self.state.add_event("warning", "device", "LAN 장치 메시지를 Hub에 전달하지 못했습니다.", code="device.failed")
        self._send(200, b"")

    def _serve_static(self, path, send_body=True):
        if not self.config.dashboard_enabled:
            self._send_error(404, "dashboard is disabled")
            return
        filename, content_type = STATIC_FILES[path]
        file_path = self.server.static_dir / filename
        try:
            data = file_path.read_bytes()
        except OSError:
            self._send_error(404, "dashboard asset not found")
            return
        headers = {
            "Content-Type": content_type,
            "Cache-Control": "no-cache" if filename == "index.html" else "public, max-age=3600",
        }
        self._send(200, data if send_body else b"", headers, content_length=len(data))

    def _send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(
            status,
            data,
            {
                "Content-Type": "application/json; charset=utf-8",
                "Cache-Control": "no-store",
            },
        )

    def _send_error(self, status, message, allow=None):
        payload = {"status": status, "error": message}
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers = {"Content-Type": "application/json; charset=utf-8"}
        if allow:
            headers["Allow"] = allow
        self._send(status, data, headers)

    def _send(self, status, body, headers=None, content_length=None):
        headers = headers or {}
        try:
            self.send_response(status)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Connection", "close")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'",
            )
            for key, value in headers.items():
                self.send_header(key, value)
            self.send_header("Content-Length", str(len(body) if content_length is None else content_length))
            self.end_headers()
            if self.command != "HEAD" and body:
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return


class RequestProblem(Exception):
    def __init__(self, status, message):
        super(RequestProblem, self).__init__(message)
        self.status = status
        self.message = message


def configure_logging(log_file=None, console=False, level="INFO"):
    logger = logging.getLogger("synology-edgebridge")
    logger.handlers = []
    logger.setLevel(getattr(logging, level, logging.INFO))
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S%z")
    if log_file:
        pathlib.Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            log_file, maxBytes=2 * 1024 * 1024, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    if console or not log_file:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    return logger


def write_pid_file(path):
    if not path:
        return
    pid_path = pathlib.Path(path)
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(str(os.getpid()) + "\n", encoding="ascii")


def remove_pid_file(path):
    if not path:
        return
    try:
        pathlib.Path(path).unlink()
    except OSError:
        pass


def create_server(config, state_dir, static_dir, logger):
    state = BridgeState(config, state_dir, logger)
    return BridgeHTTPServer((config.bind_host, config.port), BridgeHandler, state, static_dir)


def parse_args(argv=None):
    base_dir = pathlib.Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="SmartThings Edge Bridge for Synology DSM")
    parser.add_argument("--config", default=str(base_dir / "edgebridge.cfg"))
    parser.add_argument("--state-dir", default=str(base_dir / "state"))
    parser.add_argument("--static-dir", default=str(base_dir / "static"))
    parser.add_argument("--log-file", default="")
    parser.add_argument("--pid-file", default="")
    parser.add_argument("--check-config", action="store_true")
    parser.add_argument("--version", action="store_true")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.version:
        print(VERSION)
        return 0
    try:
        config = BridgeConfig(args.config)
    except (OSError, ValueError, configparser.Error) as exc:
        print("Configuration error: {}".format(redact_error(exc)), file=sys.stderr)
        return 2
    if args.check_config:
        print("Configuration OK: {}:{}".format(config.bind_host, config.port))
        return 0

    logger = configure_logging(args.log_file or None, config.console_output, config.log_level)
    try:
        server = create_server(config, args.state_dir, args.static_dir, logger)
    except OSError as exc:
        logger.error("Unable to listen on %s:%s: %s", config.bind_host, config.port, redact_error(exc))
        return 1

    write_pid_file(args.pid_file)
    stopping = threading.Event()

    def request_shutdown(_signum, _frame):
        if not stopping.is_set():
            stopping.set()
            threading.Thread(target=server.shutdown, name="edgebridge-shutdown", daemon=True).start()

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)
    logger.info("SmartThings Edge Bridge %s listening on %s:%s", VERSION, config.bind_host, config.port)
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
        remove_pid_file(args.pid_file)
        logger.info("SmartThings Edge Bridge stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
