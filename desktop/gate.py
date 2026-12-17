"""HTTPS CONNECT policy for the local desktop. No TCP listener or TLS interception."""
import asyncio
import ipaddress
import os
import re
import socket
import sys

SOCKET = "/run/egress/gate.sock"
LIMIT = 16 * 1024
MAX_CLIENTS = 96
DNS_MODE = os.environ.get("GML_SYNTHETIC_DNS", "0")
SYNTHETIC_POOL = ipaddress.IPv4Network("198.18.0.0/16")
DOMAINS = ("claude.ai", "claude.com", "anthropic.com", "github.com",
           "githubassets.com", "ipip.la")
HOSTS = {
    "example.com", "challenges.cloudflare.com",
    "avatars.githubusercontent.com", "raw.githubusercontent.com",
    "objects.githubusercontent.com", "release-assets.githubusercontent.com",
    "login.live.com", "account.live.com", "consent.live.com", "login.microsoftonline.com",
    "logincdn.msauth.net", "logincdn.msftauth.net", "aadcdn.msauth.net",
    "aadcdn.msftauth.net", "outlook.live.com", "outlook.office.com",
    "res.cdn.office.net", "res.public.onecdn.static.microsoft",
}
DENIED = b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 0\r\n\r\n"
FAILED = b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\nContent-Length: 0\r\n\r\n"
ACCEPTED = b"HTTP/1.1 200 Connection Established\r\n\r\n"


def destination(header):
    # Interpret only the CONNECT authority. Never forward headers or credentials.
    line = header.split(b"\r\n", 1)[0]
    match = re.fullmatch(rb"CONNECT ([a-zA-Z0-9.-]{1,253}):443 HTTP/1\.[01]", line)
    if not match:
        return None
    host = match[1].decode("ascii").lower()
    if any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
           for label in host.split(".")):
        return None
    if host in HOSTS or any(host == d or host.endswith("." + d) for d in DOMAINS):
        return host
    return None


async def connect(host):
    # Absolute DNS names avoid search suffixes. Validate *all* A records before
    # connecting to the exact numeric address, with no second DNS lookup.
    answers = await asyncio.get_running_loop().getaddrinfo(
        host + ".", 443, family=socket.AF_INET, type=socket.SOCK_STREAM)
    addresses = [ipaddress.IPv4Address(row[4][0]) for row in answers]
    # No fallback to public addresses when a trusted synthetic resolver is required.
    if DNS_MODE == "1":
        accepted = all(ip in SYNTHETIC_POOL for ip in addresses)
    else:
        accepted = DNS_MODE == "0" and all(
            ip.is_global and not ip.is_multicast and not ip.is_reserved
            and not str(ip).startswith(("192.0.0.", "192.88.99."))
            for ip in addresses)
    if not addresses or not accepted:
        return None
    for ip in dict.fromkeys(addresses):
        try:
            return await asyncio.wait_for(
                asyncio.open_connection(str(ip), 443, family=socket.AF_INET, limit=LIMIT), 4)
        except OSError:
            continue
    raise OSError("no reachable destination")


async def pipe(source, target):
    while data := await asyncio.wait_for(source.read(32768), 900):
        target.write(data)
        await asyncio.wait_for(target.drain(), 30)
    target.write_eof()


async def handle(reader, writer):
    remote = None
    try:
        try:
            header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 8)
            host = destination(header)
            upstream = await asyncio.wait_for(connect(host), 12) if host else None
        except (asyncio.LimitOverrunError, asyncio.IncompleteReadError, ValueError):
            upstream = None
        except OSError:
            writer.write(FAILED)
            return
        if not upstream:
            writer.write(DENIED)
            return
        source, remote = upstream
        writer.write(ACCEPTED)
        try:
            async with asyncio.TaskGroup() as group:
                group.create_task(pipe(reader, remote))
                group.create_task(pipe(source, writer))
        except* (OSError, RuntimeError):
            pass
    finally:
        writer.close()
        if remote:
            remote.close()


async def serve():
    os.umask(0o177)
    active = set()

    def accept(reader, writer):
        if len(active) >= MAX_CLIENTS:
            writer.close()
            return
        task = asyncio.create_task(handle(reader, writer))
        active.add(task)
        task.add_done_callback(active.discard)

    # asyncio removes a stale filesystem socket left by a stopped container.
    async with await asyncio.start_unix_server(accept, SOCKET, limit=LIMIT) as server:
        await server.serve_forever()


def health():
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as check:
        check.settimeout(2)
        check.connect(SOCKET)
        check.sendall(b"CONNECT blocked.invalid:443 HTTP/1.1\r\n\r\n")
        if check.makefile("rb").readline(100) != DENIED.splitlines(keepends=True)[0]:
            raise SystemExit(1)


if __name__ == "__main__":
    if DNS_MODE not in ("0", "1"):
        raise SystemExit("Invalid GML_SYNTHETIC_DNS")
    if sys.argv[1:] == ["health"]:
        health()
    elif len(sys.argv) == 1:
        asyncio.run(serve())
    else:
        raise SystemExit(2)
