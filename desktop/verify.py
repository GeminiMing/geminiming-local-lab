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


def verify():
    if not run("docker", "context", "inspect", "--format",
               "{{.Endpoints.docker.Host}}", capture=True).startswith("unix://"):
        raise RuntimeError("Local Docker required")
    cid = run(*DC, "ps", "-q", "gui", capture=True)
    info, = json.loads(run("docker", "inspect", cid, capture=True))
    cfg = info["HostConfig"]
    assert info["Config"]["User"] == "1000:1000"
    assert cfg["ReadonlyRootfs"] and not cfg["Privileged"] and not cfg["CapAdd"]
    assert not cfg["Devices"] and cfg["CapDrop"] == ["ALL"]
    assert "no-new-privileges:true" in cfg["SecurityOpt"]
    assert not any("unconfined" in row for row in cfg["SecurityOpt"])
    assert cfg["PortBindings"] == {"6081/tcp": [{"HostIp": "127.0.0.1", "HostPort": "6081"}]}
    assert [(m["Type"], m["Destination"]) for m in info["Mounts"]
            if m["Type"] != "tmpfs"] == [("volume", "/home/lab")]
    assert cfg["NetworkMode"] == "geminiming-standalone_default"
    print("OK: user, capabilities, rootfs, storage, network and port bindings")
    assert request("/", {"Host": "example.invalid"})[0] == 403
    assert request("/launch/" + "x"*43)[0] == 403
    key = run(*DC, "exec", "-T", "gui", "/usr/bin/python3",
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
