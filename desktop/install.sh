#!/bin/sh
set -eu
export DEBIAN_FRONTEND=noninteractive
sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources
aptget() { apt-get -o Acquire::Retries=3 "$@"; }
aptget update
aptget install -y --no-install-recommends ca-certificates curl gnupg
mkdir -p /etc/apt/keyrings
for pkg in claude-desktop claude-code; do
  key="https://downloads.claude.ai/keys/claude-code.asc"
  if [ "$pkg" = claude-desktop ]; then key="https://downloads.claude.ai/claude-desktop/key.asc"; fi
  dest="/etc/apt/keyrings/$pkg.asc"
  curl -fsSL --retry 3 "$key" -o "$dest"
  test "$(gpg --show-keys --with-colons "$dest" | awk -F: '/^fpr:/{ print $10; exit }')" = 31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE
  echo "deb [arch=arm64 signed-by=$dest] https://downloads.claude.ai/$pkg/apt/stable stable main" > "/etc/apt/sources.list.d/$pkg.list"
done
aptget update
aptget install -y --no-install-recommends \
  xfce4-panel xfce4-session xfwm4 xfdesktop4 xfce4-terminal xfce4-settings thunar mousepad \
  dbus-x11 xauth x11-utils x11-xserver-utils xdg-utils xdg-user-dirs xdotool scrot \
  tigervnc-standalone-server tigervnc-tools novnc websockify python3-numpy \
  firefox-esr firefox-esr-l10n-zh-cn fonts-wqy-zenhei fonts-liberation locales \
  gnome-keyring libpam-gnome-keyring libasound2t64 libayatana-appindicator3-1 libgbm1 \
  libsecret-1-0 libnss3 libxss1 libgtk-3-0t64 libnotify4 libxtst6 libatspi2.0-0t64 \
  git bubblewrap socat openssh-client claude-desktop claude-code
aptget clean
find /var/lib/apt/lists -mindepth 1 -delete
localedef -i zh_CN -f UTF-8 zh_CN.UTF-8
useradd --uid 1000 -m -s /bin/bash lab
install -d -m 1777 /tmp/.X11-unix /tmp/.ICE-unix
install -d -m 0700 -o lab -g lab /run/desktop
dbus-uuidgen --ensure
