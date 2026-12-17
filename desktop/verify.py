"""Read-only checks plus a fresh one-use viewer ticket. Run against a running desktop."""
import base64
import json
import secrets
from http.client import HTTPConnection
from control import DC, run

host = "127.0.0.1:6081"
endpoint = "/geminiming-standalone/socket"


def request(path, headers=None):
    conn = HTTPConnection(host, timeout=6)
    try:
        conn.request("GET", path, headers=headers or {})
        response = conn.getresponse()
        return response.status, response.headers, response.read(512)
    finally:
        conn.close()


def inspect_service(dc, service):
    cid = run(*dc, "ps", "-q", service, capture=True)
    if not cid:
        raise RuntimeError(f"{service}: service not running")
    info, = json.loads(run("docker", "inspect", cid, capture=True))
    cfg = info["HostConfig"]
    assert info["Config"]["User"] == "1000:1000"
    assert cfg["ReadonlyRootfs"] and not cfg["Privileged"] and not cfg["CapAdd"]
    assert not cfg["Devices"] and cfg["CapDrop"] == ["ALL"]
    assert "no-new-privileges:true" in cfg["SecurityOpt"]
    assert not any("unconfined" in row for row in cfg["SecurityOpt"])
    assert info["State"]["Health"]["Status"] == "healthy", service
    mounts = {m["Destination"]: (m["Type"], m.get("Name"), m["RW"])
              for m in info["Mounts"] if m["Type"] != "tmpfs"}
    return cfg, mounts, set(info["NetworkSettings"]["Networks"])


def verify(dc=DC):
    if not __debug__:
        raise RuntimeError("Enable Python assertions for verification")
    if not run("docker", "context", "inspect", "--format",
               "{{.Endpoints.docker.Host}}", capture=True).startswith("unix://"):
        raise RuntimeError("Local Docker required")
    project = dc[dc.index("-p") + 1]
    gui, home, networks = inspect_service(dc, "gui")
    view, screen, view_networks = inspect_service(dc, "view")
    gate, outbound, gate_networks = inspect_service(dc, "gate")
    assert gui["NetworkMode"] == "none" and networks == {"none"}
    assert gate_networks == {project + "_default"}
    assert view_networks == {project + "_display"}
    assert not gui["PortBindings"] and not gate["PortBindings"]
    assert view["PortBindings"] == {"6081/tcp": [{"HostIp": "127.0.0.1", "HostPort": "6081"}]}
    assert home == {"/home/lab": ("volume", project + "_home", True),
                    "/run/egress": ("volume", project + "_egress", False),
                    "/run/view": ("volume", project + "_display", True)}
    assert screen == {"/run/view": ("volume", project + "_display", False)}
    assert outbound == {"/run/egress": ("volume", project + "_egress", True)}
    print("OK: isolated desktop, separate gateway, local-only viewer, restricted mounts")
    # No external requests. Denied requests must stop locally, before DNS resolution.
    run(*dc, "exec", "-T", "gui", "/usr/bin/python3", "-IB", "-c", """
import socket
from pathlib import Path
# Linux may also expose dormant tunnel devices. Only loopback may be up (IFF_UP).
active = [name for _, name in socket.if_nameindex()
          if int(Path("/sys/class/net", name, "flags").read_text(), 16) & 1]
assert active == ["lo"], active
assert not Path("/proc/net/route").read_text().splitlines()[1:]
assert all(row.split()[-1] == "lo" for row in Path("/proc/net/ipv6_route").read_text().splitlines())
for host in ("127.0.0.1", "host.docker.internal", "192.168.1.1", "169.254.169.254",
             "[::1]", "unapproved.invalid", "github.com.invalid"):
    with socket.create_connection(("127.0.0.1", 3128), timeout=3) as conn:
        conn.sendall(f"CONNECT {host}:443 HTTP/1.1\\r\\nHost: {host}:443\\r\\n\\r\\n".encode())
        assert conn.makefile("rb").readline().split()[1] == b"403", host
""")
    print("OK: loopback only, no direct LAN or public route, gateway rejects disallowed targets")
    assert request("/", {"Host": "example.invalid"})[0] == 403
    assert request("/launch/" + "x"*43)[0] == 403
    key = run(*dc, "exec", "-T", "gui", "/usr/bin/python3",
              "/opt/lab/viewer.py", "ticket", capture=True)
    status, headers, _ = request("/launch/" + key)
    assert status == 303 and headers["Location"].startswith("/vnc.html?")
    cookie = headers["Set-Cookie"].split(";")[0]
    assert request("/launch/" + key)[0] == 403
    assert request(headers["Location"])[0] == 200
    assert request("/geminiming-standalone/", {"Cookie": cookie})[0] == 303
    print("OK: Host header, one-time authorization, cookie and viewer")
    ws = {"Upgrade": "websocket", "Connection": "Upgrade",
          "Sec-WebSocket-Version": "13", "Sec-WebSocket-Protocol": "binary",
          "Sec-WebSocket-Key": base64.b64encode(secrets.token_bytes(16)).decode(),
          "Origin": "http://" + host}
    assert request(endpoint, ws)[0] == 403
    ws["Cookie"] = cookie
    assert request(endpoint, dict(ws, Origin="https://example.invalid"))[0] == 403
    assert request(endpoint, ws)[0] == 101
    print("OK: WebSocket denies unknown origin or missing cookie, allows local viewer")


if __name__ == "__main__":
    verify()
