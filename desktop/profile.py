"""Generate the GUI-only seccomp profile from the pinned Docker 29.2.1 baseline."""
import hashlib
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = "https://raw.githubusercontent.com/moby/profiles/seccomp/v0.1.0/seccomp/default.json"
SHA256 = "01536f1d1df938ae611eba20d6349e0de7a99b6ecdee1549427a0b01b8301e28"


def generate():
    cache = ROOT.parent / ".runtime" / "gui" / "default.json"
    body = cache.read_bytes() if cache.exists() else urllib.request.urlopen(SOURCE, timeout=20).read()
    if hashlib.sha256(body).hexdigest() != SHA256:
        raise ValueError("Moby profile checksum mismatch")
    profile = json.loads(body)
    # Chromium's sandbox creates nested user, PID and network namespaces.
    for flags in (0x10000000, 0x20000000, 0x30000000, 0x70000000):
        profile["syscalls"].append({
            "names": ["clone"], "action": "SCMP_ACT_ALLOW",
            "args": [{"index": 0, "value": 0x7e020000, "valueTwo": flags, "op": "SCMP_CMP_MASKED_EQ"}],
        })
    profile["syscalls"].append({
        "names": ["unshare"], "action": "SCMP_ACT_ALLOW",
        "args": [{"index": 0, "value": 0x10000000, "op": "SCMP_CMP_EQ"}],
    })
    # Permit chroot in a nested user namespace only when the kernel grants it.
    profile["syscalls"].append({"names": ["chroot"], "action": "SCMP_ACT_ALLOW"})
    (ROOT / "seccomp.json").write_text(json.dumps(profile, indent=2) + "\n")


if __name__ == "__main__":
    generate()
