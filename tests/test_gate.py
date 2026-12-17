"""Offline checks. DNS and Internet sockets are mocked, Unix sockets are real."""
import asyncio
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from desktop import gate


def request(host, port=443):
    return f"CONNECT {host}:{port} HTTP/1.1\r\n\r\n".encode()


class GatePolicy(unittest.IsolatedAsyncioTestCase):
    def test_exact_authority(self):
        for host in ("Claude.ai", "api.anthropic.com", "github.com", "login.live.com",
                     "ipip.la", "example.com"):
            self.assertEqual(gate.destination(request(host)), host.lower())
        for host in ("localhost", "host.docker.internal", "github.com.example.net",
                     "evilgithub.com", "localhost@github.com", "github.com@localhost",
                     "github.com.", "a..github.com", "-x.github.com", "foo.login.live.com",
                     "198.18.1.2", "127.0.0.1", "[::1]", "0x7f000001", "2130706433"):
            with self.subTest(host=host):
                self.assertIsNone(gate.destination(request(host)))
        self.assertIsNone(gate.destination(request("github.com", 80)))
        self.assertIsNone(gate.destination(b"GET https://github.com HTTP/1.1\r\n\r\n"))

    async def test_pinned_dns_modes(self):
        public = "93.184.216.34"
        synthetic = "198.18.0.43"
        cases = [
            ("0", [public, "1.1.1.1"], True),
            ("1", [synthetic], True),
            ("0", [synthetic], False),
            ("1", [public], False),
            ("yes", [public], False),
        ]
        for mode in ("0", "1"):
            cases.extend((mode, answers, False) for answers in ([], [public, synthetic]))
            for blocked in ("0.0.0.0", "127.0.0.1", "10.0.0.1", "172.24.1.1",
                            "192.168.1.5", "169.254.169.254", "100.64.0.1",
                            "198.19.0.1", "224.0.0.1", "255.255.255.255"):
                cases.append((mode, [public if mode == "0" else synthetic, blocked], False))
        for mode, ips, ok in cases:
            rows = [(None, None, None, None, (ip, 443)) for ip in ips]
            with (self.subTest(mode=mode, ips=ips),
                  patch.object(gate, "DNS_MODE", mode),
                  patch.object(asyncio.get_running_loop(), "getaddrinfo", return_value=rows) as dns,
                  patch.object(asyncio, "open_connection", return_value="ok") as dial):
                self.assertEqual(await gate.connect("example.com"), "ok" if ok else None)
                dns.assert_awaited_once_with("example.com.", 443, family=socket.AF_INET,
                                             type=socket.SOCK_STREAM)
                if ok:
                    self.assertEqual(dial.await_args.args, (ips[0], 443))
                    dial.assert_awaited_once()
                else:
                    dial.assert_not_called()


class GateSocket(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "gate.sock"
        with socket.socket(socket.AF_UNIX) as stale:
            stale.bind(str(path))
        path.chmod(0o700)
        self.enterContext(patch.object(gate, "SOCKET", str(path)))
        self.addCleanup(os.umask, os.umask(0o077))
        task = asyncio.create_task(gate.serve())
        self.addAsyncCleanup(self.stop, task)
        async with asyncio.timeout(3):
            while not task.done() and path.stat().st_mode & 0o777 != 0o600:
                await asyncio.sleep(0.01)
            if task.done():
                await task
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    async def stop(self, task):
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    async def roundtrip(self, data):
        reader, writer = await asyncio.open_unix_connection(gate.SOCKET)
        try:
            writer.write(data)
            writer.write_eof()
            return await asyncio.wait_for(reader.read(), 2)
        finally:
            writer.close()
            await writer.wait_closed()

    async def test_health_and_denials_never_resolve(self):
        with patch.object(gate, "connect", new_callable=AsyncMock) as dial:
            await asyncio.to_thread(gate.health)
            self.assertEqual(await self.roundtrip(request("host.docker.internal")), gate.DENIED)
            self.assertEqual(await self.roundtrip(b"x" * (gate.LIMIT + 10)), gate.DENIED)
            dial.assert_not_called()

    async def test_network_error(self):
        with patch.object(gate, "connect", side_effect=OSError("test")):
            self.assertEqual(await self.roundtrip(request("example.com")), gate.FAILED)

    async def test_both_directions_no_forwarded_headers(self):
        endpoint, peer = socket.socketpair()
        with peer:
            conn = await asyncio.open_connection(sock=endpoint)
            peer.sendall(b"response")
            peer.shutdown(socket.SHUT_WR)
            with patch.object(gate, "connect", return_value=conn):
                answer = await self.roundtrip(request("example.com") + b"hello")
            self.assertEqual(answer, gate.ACCEPTED + b"response")
            peer.settimeout(1)
            self.assertEqual(peer.recv(128), b"hello")
