"""Issue local desktop tickets, serve noVNC, and authenticate its WebSocket."""
import os
import re
import secrets
import sys
import time
from http.cookies import CookieError, SimpleCookie
from pathlib import Path

from websockify.websocketproxy import ProxyRequestHandler, WebSocketProxy

ROOT = Path("/run/desktop")
HOST = "127.0.0.1:6081"
BASE = "/geminiming-standalone/"
SESSION = secrets.token_urlsafe(32)
VNC = "/vnc.html?autoconnect=1&resize=scale&path=geminiming-standalone/socket"


def ticket():
    key = secrets.token_urlsafe(32)
    for path in ROOT.glob("launch-*"):
        if time.time() - path.stat().st_mtime > 60:
            path.unlink(missing_ok=True)
    (ROOT / ("launch-" + key)).touch(mode=0o600, exist_ok=False)
    print(key)


class Handler(ProxyRequestHandler):
    def log_message(self, *_):
        pass  # The single-use launch path must not be logged.

    def end_headers(self):
        if not self.headers.get("Upgrade"):
            self.send_header("Connection", "close")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def authorized(self):
        jar = SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
            value = jar["gml_standalone"].value
            return value.isascii() and secrets.compare_digest(value, SESSION)
        except (CookieError, KeyError):
            return False

    def handle_upgrade(self):
        if (self.headers.get("Host") != HOST or self.path != BASE + "socket"
                or self.headers.get("Origin") != "http://" + HOST or not self.authorized()):
            return self.send_error(403)
        super().handle_upgrade()

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.send_error(403)
        match = re.fullmatch(r"/launch/([A-Za-z0-9_-]{43})", self.path)
        if match:
            grant = ROOT / ("launch-" + match.group(1))
            try:
                issued = grant.stat().st_mtime
                grant.unlink()
            except FileNotFoundError:
                return self.send_error(403)
            if not 0 <= time.time() - issued <= 60:
                return self.send_error(403)
            self.send_response(303)
            self.send_header("Set-Cookie", f"gml_standalone={SESSION}; HttpOnly; SameSite=Strict; Path={BASE}")
            self.send_header("Location", VNC)
            self.end_headers()
        elif self.path in ("/", BASE):
            if self.path == BASE and self.authorized():
                self.send_response(303)
                self.send_header("Location", VNC)
                self.end_headers()
            else:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write("""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
                <title>GeminiMing Local Lab</title><main style="max-width:38em;margin:18vh auto;
                font:17px/1.8 system-ui;padding:24px;color:#1e3346"><b>GeminiMing Local Lab</b>
                <h1>从 Mac 打开隔离桌面</h1><p>请在项目目录双击「打开隔离桌面.command」。
                脚本会为此浏览器生成一次性入口。桌面重启后需要重新打开。</p></main></html>""".encode())
        else:
            super().do_GET()


if __name__ == "__main__":
    if sys.argv[1:] == ["ticket"]:
        ticket()
    else:
        os.umask(0o077)
        WebSocketProxy(RequestHandlerClass=Handler,
                       unix_listen="/run/view/web.sock", unix_listen_mode=0o600,
                       unix_target=str(ROOT / "rfb.sock"), file_only=True,
                       web="/usr/share/novnc").start_server()
