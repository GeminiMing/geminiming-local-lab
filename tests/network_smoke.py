"""Test fail-closed behavior in a new, disposable Compose project, never the user's desk.

Needs the desktop-2 image, a free local viewer port, and HTTPS to example.com.
Only the random test project's gateway will be killed.
"""
import secrets
import socket
import subprocess
import sys
import tempfile
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import control  # noqa: E402
from control import DC, ENV, run  # noqa: E402
from verify import host, request, verify  # noqa: E402


def main():
    if not __debug__ or not run("docker", "context", "inspect", "--format",
                                "{{.Endpoints.docker.Host}}", capture=True).startswith("unix://"):
        raise RuntimeError("Requires local Docker and Python assertions")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", int(host.split(":")[1])))
    project = "lab-check-" + secrets.token_hex(6)
    trial = DC.copy()
    trial[trial.index("-p") + 1] = project
    ENV.setdefault("GML_SUBNET", "10.86.51.0/28")
    ENV.setdefault("GML_VIEW_SUBNET", "10.86.51.16/28")
    up = [*trial, "up", "-d", "--pull", "never", "--no-build", "--wait", "--wait-timeout", "55"]
    guest = [*trial, "exec", "-T", "gui"]

    def https_ok():
        code = subprocess.run([*guest, "curl", "-q", "-sS", "-f", "-o", "/dev/null",
                               "-w", "%{response_code}", "--max-time", "12", "https://example.com/"],
                              capture_output=True, env=ENV, timeout=20)
        if code.returncode not in (0, 5, 6, 7, 28, 35, 52, 55, 56):
            raise RuntimeError(f"Unexpected curl result: {code.returncode}, {code.stderr[:100]}")
        return code.returncode == 0 and code.stdout == b"200"

    try:
        run(*up)
        verify(trial)
        assert https_ok(), "public HTTPS baseline failed, cannot assess outage"
        print("OK: public HTTPS on the configured route")
        run(*trial, "kill", "-s", "SIGKILL", "gate")
        assert not run(*trial, "ps", "-q", "gate", capture=True)
        assert not https_ok(), "unexpected connectivity during outage"
        run(*guest, "/usr/bin/python3", "-IB", "-c", """
import errno, socket
from pathlib import Path
# Linux may also expose dormant tunnel devices. Only loopback may be up (IFF_UP).
active = [name for _, name in socket.if_nameindex()
          if int(Path("/sys/class/net", name, "flags").read_text(), 16) & 1]
assert active == ["lo"], active
assert not Path("/proc/net/route").read_text().splitlines()[1:]
assert all(row.split()[-1] == "lo" for row in Path("/proc/net/ipv6_route").read_text().splitlines())
for family, host in ((socket.AF_INET, "192.0.2.1"), (socket.AF_INET, "192.168.1.1"),
                     (socket.AF_INET6, "2001:db8::1")):
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(1)
            sock.connect((host, 443))
    except OSError as exc:
        assert exc.errno in (errno.ENETUNREACH, errno.EAFNOSUPPORT, errno.EHOSTUNREACH), exc
    else:
        raise AssertionError("desktop acquired a direct route")
""")
        assert request("/")[0] == 200
        print("OK: forced gateway failure, no direct IPv4, IPv6 or LAN route, viewer still available")
        run(*up, "gate")
        assert https_ok(), "HTTPS did not recover"
        verify(trial)
        print("OK: recovery with no desktop restart")
        original = run(*trial, "ps", "-q", "gui", capture=True)
        with (
            tempfile.TemporaryDirectory() as state,
            patch.object(control, "PRIVATE", Path(state)),
            patch.object(control, "OFFLINE", Path(state) / "offline"),
            patch.object(control, "DC", trial),
            patch.object(control, "UP", up),
        ):
            with patch.object(sys, "argv", ["control.py", "offline"]):
                control.main()
            assert control.OFFLINE.exists() and not https_ok()
            run(*guest, "sh", "-ec", "echo offline > /home/lab/check.txt")
            with patch.object(sys, "argv", ["control.py", "start"]), patch.object(control, "launch_claude"):
                control.main()
            assert not run(*trial, "ps", "-q", "gate", capture=True)
            assert request("/")[0] == 200
            with patch.object(sys, "argv", ["control.py", "online"]):
                control.main()
            assert not control.OFFLINE.exists() and https_ok()
        assert run(*guest, "cat", "/home/lab/check.txt", capture=True) == "offline"
        assert original == run(*trial, "ps", "-q", "gui", capture=True)
        print("OK: offline flag persists across open, file saved offline, explicit restore")
    finally:
        run(*trial, "down", "--volumes", "--timeout", "5")


if __name__ == "__main__":
    main()
