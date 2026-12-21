"""HTTP server: the page's files, /api/state and a WebSocket at /ws.

Over the WebSocket the server sends the state 20 times a second, and the tablet sends
commands:  {"command": "lights", "action": "press"}. Each command gets a reply:
{"result": {"command": "lights", "ok": true}}.
"""

import base64
import hashlib
import json
import struct
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from controls import ACTIONS, COMMANDS
from texts import t

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = ("web", "panels")  # only these folders are served
# Listed explicitly, because on some Windows PCs mimetypes reports .js as text/plain.
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
}
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"  # constant from RFC 6455
TEXT, CLOSE, PING, PONG = 0x1, 0x8, 0x9, 0xA
MAX_MESSAGE = 4096


class Feed:
    """Advances the data source and shares the latest state with every tablet."""

    def __init__(self, source, hz):
        self.source = source
        self.interval = 1 / hz
        self.changed = threading.Condition()
        self.number = 0
        self.message = self._encode()

    def _encode(self):
        return json.dumps(self.source.snapshot(), ensure_ascii=False).encode()

    def run(self):
        last = time.monotonic()
        while True:
            time.sleep(self.interval)
            now = time.monotonic()
            self.source.step(min(now - last, 0.5))  # no jump after the PC wakes from sleep
            last = now
            message = self._encode()
            with self.changed:
                self.message = message
                self.number += 1
                self.changed.notify_all()

    def wait(self, seen):
        """The first state after `seen`. A slow tablet simply skips the ones in between."""
        with self.changed:
            self.changed.wait_for(lambda: self.number != seen, timeout=5)
            return self.number, self.message


def frame(opcode, payload=b""):
    size = len(payload)
    if size < 126:
        head = struct.pack("!BB", 0x80 | opcode, size)
    elif size < 65536:
        head = struct.pack("!BBH", 0x80 | opcode, 126, size)
    else:
        head = struct.pack("!BBQ", 0x80 | opcode, 127, size)
    return head + payload


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    # We ping every 5 s, so 15 s of silence means the tablet is gone.
    timeout = 15

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path == "/ws":
            self.websocket()
        elif path == "/api/state":
            self.reply(200, "application/json; charset=utf-8", self.server.feed.message)
        else:
            self.static("/web/index.html" if path == "/" else path)

    def static(self, path):
        file = (ROOT / path.lstrip("/")).resolve()
        allowed = any((ROOT / folder) in file.parents for folder in FOLDERS)
        content_type = CONTENT_TYPES.get(file.suffix)
        if not allowed or content_type is None or not file.is_file():
            self.reply(404, "text/plain; charset=utf-8", b"Not found")
            return
        self.reply(200, content_type, file.read_bytes())

    def reply(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def websocket(self):
        self.close_connection = True
        key = self.headers.get("Sec-WebSocket-Key")
        origin = self.headers.get("Origin")
        if self.headers.get("Upgrade", "").lower() != "websocket" or not key:
            self.reply(400, "text/plain; charset=utf-8", b"WebSocket only")
            return
        # Another website open on the tablet must not be able to connect.
        if origin and urlsplit(origin).netloc != self.headers.get("Host"):
            self.reply(403, "text/plain; charset=utf-8", b"Wrong origin")
            return
        accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()

        self.write_lock = threading.Lock()
        self.held = set()  # commands this tablet holds down, such as the horn
        self.open = True
        print(t("connected", address=self.client_address[0]))
        threading.Thread(target=self.push, daemon=True).start()
        try:
            self.receive()
        except OSError:
            pass
        finally:
            self.open = False
            for command in self.held:  # a tablet that drops mid-horn must not leave it on
                self.server.controls.command(command, "release")
            print(t("disconnected", address=self.client_address[0]))

    def send(self, opcode, payload=b""):
        with self.write_lock:
            self.wfile.write(frame(opcode, payload))

    def push(self):
        seen, last_ping = -1, time.monotonic()
        try:
            while self.open:
                seen, message = self.server.feed.wait(seen)
                self.send(TEXT, message)
                if time.monotonic() - last_ping > 5:
                    last_ping = time.monotonic()
                    self.send(PING)
        except (OSError, ValueError):  # ValueError: the socket is already closed
            self.open = False

    def receive(self):
        """Reads until the connection closes, and carries out the commands it receives."""
        while self.open:
            head = self.rfile.read(2)
            if len(head) < 2:
                return
            opcode, masked, size = head[0] & 0x0F, head[1] & 0x80, head[1] & 0x7F
            if size == 126:
                size = struct.unpack("!H", self.rfile.read(2))[0]
            if not masked or size > MAX_MESSAGE:  # this also catches 127
                self.send(CLOSE, struct.pack("!H", 1002))
                return
            mask, data = self.rfile.read(4), self.rfile.read(size)
            payload = bytes(byte ^ mask[i % 4] for i, byte in enumerate(data))
            if opcode == CLOSE:
                self.send(CLOSE, payload[:2])
                return
            if opcode == PING:
                self.send(PONG, payload)
            elif opcode == TEXT:
                self.run_command(payload)

    def run_command(self, payload):
        try:
            message = json.loads(payload)
            command, action = message["command"], message["action"]
        except (ValueError, TypeError, KeyError):
            return
        if command not in COMMANDS or action not in ACTIONS:
            return
        ok = self.server.controls.command(command, action)
        if action == "hold":
            self.held.add(command)
        elif action == "release":
            self.held.discard(command)
        if not ok:
            print(t("rejected", command=command))
        reply = {"result": {"command": command, "action": action, "ok": ok}}
        self.send(TEXT, json.dumps(reply).encode())

    def log_message(self, *args):
        pass  # tablet connections are printed above


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows this option lets two programs share a port without an error.
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, port, source, hz, controls):
        super().__init__(("", port), Handler)
        self.controls = controls
        self.feed = Feed(source, hz)
        threading.Thread(target=self.feed.run, daemon=True).start()

    def handle_error(self, request, client_address):
        # A tablet that disconnects abruptly is not a server error.
        if not isinstance(sys.exc_info()[1], OSError):
            super().handle_error(request, client_address)
