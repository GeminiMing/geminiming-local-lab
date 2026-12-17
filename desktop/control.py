"""Local macOS controls for the isolated desktop."""
import argparse
import os
import re
import secrets
import subprocess as sp
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ALLOWED_ENV = ("HOME", "USER", "PATH", "LANG", "TMPDIR", "GML_SUBNET",
               "GML_VIEW_SUBNET", "GML_SYNTHETIC_DNS")
ENV = {key: os.environ[key] for key in ALLOWED_ENV if key in os.environ}
ENV["COMPOSE_DISABLE_ENV_FILE"] = "1"
DC = ["docker", "compose", "-p", "geminiming-standalone", "-f", str(ROOT / "compose.yaml")]


PRIVATE = Path.home() / "Library" / "Application Support" / "GeminiMing" / "standalone"
OFFLINE = PRIVATE / "offline"
UP = [*DC, "up", "--no-build", "--pull", "never", "-d", "--wait", "--wait-timeout", "55"]


def run(*cmd, capture=False):
    result = sp.run(cmd, cwd=ROOT, env=ENV, check=True, text=True,
                    stdout=sp.PIPE if capture else None)
    return result.stdout.strip() if capture else None


def desktop_app(*args, log=None):
    """Use the desktop's optional input method for apps started outside XFCE."""
    command = """
        if [ -n "$1" ]; then exec >"$1" 2>&1; fi
        shift
        launcher="$HOME/.local/share/gmlab-ime/launch"
        if [ -x "$launcher" ]; then exec "$launcher" "$@"; fi
        exec "$@"
    """
    run(*DC, "exec", "-T", "-d", "gui", "/bin/sh", "-c",
        command, "desktop-app", log or "", *args)


def launch_claude():
    # Keep the new desktop's unlock key out of its persistent volume and process arguments.
    private = PRIVATE
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = private / "login.key"
    if not path.exists():
        with os.fdopen(os.open(path, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600), "wb") as f:
            f.write(secrets.token_hex(32).encode())
    if not path.is_file() or path.is_symlink() or path.stat().st_mode & 0o077:
        raise SystemExit("请检查隔离桌面密钥文件权限。")
    key = path.read_bytes()
    if not re.fullmatch(b"[a-f0-9]{64}", key):
        raise SystemExit("隔离桌面密钥格式错误。")
    guest = [*DC, "exec", "-T", "gui"]
    prepare = """
        set -eu
        exec 9>"$XDG_RUNTIME_DIR/keyring.lock"
        flock -w 8 9
        if [ ! -e "$XDG_RUNTIME_DIR/keyring-ready" ]; then
            gnome-keyring-daemon --login --components=secrets 9>&- >/dev/null
            gnome-keyring-daemon --start --components=secrets 9>&- >/dev/null
            dbus-send --session --print-reply --dest=org.freedesktop.secrets \
                /org/freedesktop/secrets/collection/login org.freedesktop.DBus.Properties.Get \
                string:org.freedesktop.Secret.Collection string:Locked | grep -q 'boolean false'
            touch "$XDG_RUNTIME_DIR/keyring-ready"
        fi
    """
    sp.run([*guest, "/bin/sh", "-c", prepare], cwd=ROOT, env=ENV,
           input=key, timeout=18, check=True)
    if sp.call([*guest, "pgrep", "-x", "claude-desktop"], cwd=ROOT,
               env=ENV, stdout=sp.DEVNULL) == 1:
        desktop_app("claude-desktop", log="/run/desktop/claude.log")


def main():
    parser = argparse.ArgumentParser(description="GeminiMing Local Lab · 隔离桌面")
    parser.add_argument("action", nargs="?", default="open",
                        choices=["open", "check", "start", "status", "stop", "build", "offline", "online"])
    action = parser.parse_args().action
    if not run("docker", "context", "inspect", "--format",
               "{{.Endpoints.docker.Host}}", capture=True).startswith("unix://"):
        raise SystemExit("只支持本机 Docker Desktop。")
    if action == "stop":
        run(*DC, "stop")
        return
    if action == "status":
        run(*DC, "ps", "-a")
        print("已设置手动断网。" if OFFLINE.exists() else "未设置手动断网。请以 gate 服务状态为准。")
        return
    if action == "offline":
        PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
        OFFLINE.touch(mode=0o600)
        run(*DC, "stop", "-t", "2", "gate")
        cid = run(*DC, "ps", "-q", "gui", capture=True)
        if cid and run("docker", "inspect", "--format", "{{.HostConfig.NetworkMode}}",
                       cid, capture=True) != "none":
            raise SystemExit("当前桌面仍有直接网络，未确认断网。保存工作后请先升级并重新打开桌面。")
        print("桌面网关已停止。手动恢复前，重新打开桌面也会保持离线。")
        return
    if action == "online":
        run(*UP, "gate")
        OFFLINE.unlink(missing_ok=True)
        print("出口网关已启动。实际可用性仍取决于当前网络。")
        return
    if action == "build":
        run("docker", "build", "--pull=false", "-f", "Dockerfile.deps",
            "-t", "geminiming-standalone:gui-deps-1", ".")
        run("docker", "build", "--pull=false", "-t", "geminiming-standalone:desktop-2", ".")
        return
    if OFFLINE.exists():
        if action == "check":
            raise SystemExit("桌面处于手动断网状态。请先恢复网关。")
        run(*DC, "stop", "-t", "2", "gate")
        run(*UP, "gui", "view")
    else:
        run(*UP, "gate", "gui", "view")
    launch_claude()
    if action == "start":
        return
    if action == "check":
        desktop_app("firefox-esr", "https://ipip.la/claude.html")
    key = run(*DC, "exec", "-T", "gui", "/usr/bin/python3", "/opt/lab/viewer.py",
              "ticket", capture=True)
    if not re.fullmatch("[A-Za-z0-9_-]{43}", key):
        raise SystemExit("桌面未返回有效的临时入口。")
    if sp.call(["/usr/bin/open", "http://127.0.0.1:6081/launch/" + key], env=ENV):
        raise SystemExit("浏览器启动失败，请重新打开。")
    print("隔离桌面已在本机浏览器打开。使用「停止隔离桌面.command」可释放内存。")


if __name__ == "__main__":
    try:
        main()
    except sp.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
