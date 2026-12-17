#!/bin/bash
set -euo pipefail
umask 077
cd "$HOME"
mkdir -p "$HOME/.config" "$HOME/.local/share" "$HOME/.cache"
# The three temp directories are private to this container and recreated on boot.
# Local endpoint for HTTPS clients. No gate socket means offline, including on restart.
socat TCP4-LISTEN:3128,bind=127.0.0.1,reuseaddr,fork,max-children=128 UNIX-CONNECT:/run/egress/gate.sock &
relay=$!
dbus-daemon --session --address="$DBUS_SESSION_BUS_ADDRESS" --fork
touch "$XAUTHORITY"
xauth -f "$XAUTHORITY" add "$DISPLAY" . "$(mcookie)"
Xtigervnc "$DISPLAY" -desktop 'GeminiMing Local Lab' -geometry 1440x900 -depth 24 \
    -nolisten tcp -auth "$XAUTHORITY" -localhost yes -rfbport -1 \
    -rfbunixpath "$XDG_RUNTIME_DIR/rfb.sock" -rfbunixmode 0600 -SecurityTypes None \
    -AcceptCutText=0 -SendCutText=0 -SendPrimary=0 -SetPrimary=0 &
xpid=$!
for _ in {1..60}; do
    if xdpyinfo >/dev/null 2>&1; then break; fi
    sleep .15
done
xdpyinfo >/dev/null
xdg-user-dirs-update
desk=$(xdg-user-dir DESKTOP)
mkdir -p "$desk"
shortcut() {
    local path="$desk/$1.desktop"
    if [[ ! -e "$path" ]]; then
        printf '[Desktop Entry]\nType=Application\nName=%s\nExec=%s\nIcon=%s\nTerminal=false\n' "$1" "$2" "$3" > "$path"
        chmod 700 "$path"
    fi
}
shortcut 'Claude' 'claude-desktop' 'claude-desktop'
shortcut 'Claude Code' 'xfce4-terminal --working-directory=/home/lab --execute claude' 'utilities-terminal'
shortcut 'Firefox' 'firefox-esr' 'firefox-esr'
shortcut '环境检测' 'firefox-esr https://ipip.la/claude.html' 'network-workgroup'
xdg-settings set default-web-browser firefox-esr.desktop || true
xfce4-session &
xfce=$!
/usr/bin/python3 /opt/lab/viewer.py &
web=$!
trap 'kill "$relay" "$web" "$xfce" "$xpid" 2>/dev/null || true; exit 0' TERM INT
for _ in {1..60}; do
    if xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 'window id'; then break; fi
    sleep .2
done
touch "$XDG_RUNTIME_DIR/ready"
wait -n "$xpid" "$xfce" "$web" "$relay"
