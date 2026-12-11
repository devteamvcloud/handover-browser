#!/bin/bash
# handover-browser — install script. Run INSIDE the container or VM that will host the browser.
#
#   HOST_ADDR=192.0.2.10 DOOR_USER=me ./deploy.sh 'your-door-password'
#   HOST_ADDR=192.0.2.10 DOOR_USER=me ./deploy.sh            # generates one into /root/door-pass.txt
#
# HOST_ADDR is the address the *human* will browse to. It goes into the TLS certificate, so it must
# be right on the first run: a certificate with the wrong name is a warning every single time.
#
# Everything it writes is idempotent — re-running replaces the config and restarts the units.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

# Resolve the directory holding this script, whatever the caller's cwd is. A public installer that
# only works when run from the repo root is a support ticket waiting to happen.
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
[ -f "$SCRIPT_DIR/kasmvnc.yaml" ] || { echo "FATAL: $SCRIPT_DIR/kasmvnc.yaml missing — is install/ intact?" >&2; exit 1; }

HOST_ADDR="${HOST_ADDR:?set HOST_ADDR to the address humans will browse to, e.g. 192.0.2.10}"
DOOR_USER="${DOOR_USER:-me}"
DOOR_PASSWORD="${1:-}"

GENERATED=0
if [ -z "$DOOR_PASSWORD" ]; then
  DOOR_PASSWORD="$(openssl rand -hex 12)"
  GENERATED=1
fi
printf '%s\n' "$DOOR_PASSWORD" > /root/door-pass.txt
chmod 600 /root/door-pass.txt

echo "=== 1/9 base packages"
apt-get update -qq
apt-get install -y -qq --no-install-recommends openbox xclip xsel dbus-x11 xauth \
  fonts-liberation fonts-noto-color-emoji fontconfig ca-certificates curl openssl \
  socat procps iproute2 >/dev/null

echo "=== 2/9 KasmVNC"
cd /tmp
curl -fsSL -o kasmvnc.deb \
  https://github.com/kasmtech/KasmVNC/releases/download/v1.5.2/kasmvncserver_debian_trixie_1.5.2_amd64.deb
apt-get install -y -qq ./kasmvnc.deb >/dev/null
echo "kasmvnc: $(dpkg -l kasmvncserver | awk '/^ii/{print $3}')"

echo "=== 3/9 Chrome"
curl -fsSL -o chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
apt-get install -y -qq ./chrome.deb >/dev/null
echo "chrome: $(google-chrome --version)"
rm -f /tmp/kasmvnc.deb /tmp/chrome.deb

echo "=== 4/9 user and directories"
id browser >/dev/null 2>&1 || useradd -m -s /bin/bash browser
usermod -aG ssl-cert browser
install -d -o browser -g browser -m 700 /home/browser/.vnc /var/lib/handover/profile
install -d -o root -g root -m 755 /etc/opt/chrome/policies/managed
touch /home/browser/.vnc/.de-was-selected

echo "=== 5/9 KasmVNC config (clipboard both ways)"
install -m 644 "$SCRIPT_DIR/kasmvnc.yaml" /etc/kasmvnc/kasmvnc.yaml
# The password file path above must match server.advanced.kasm_password_file in that YAML, or the
# server starts with no user and floods the journal asking for one on a tty that does not exist.
install -m 755 "$SCRIPT_DIR/xstartup" /home/browser/.vnc/xstartup
chown -R browser:browser /home/browser

echo "=== 6/9 self-signed certificate for $HOST_ADDR"
openssl req -x509 -nodes -newkey rsa:2048 -days 3650 -sha256 \
  -keyout /etc/kasmvnc/handover-key.pem -out /etc/kasmvnc/handover-cert.pem \
  -subj "/CN=handover.$HOST_ADDR" \
  -addext "subjectAltName=IP:$HOST_ADDR,DNS:handover" 2>/dev/null
chown root:ssl-cert /etc/kasmvnc/handover-key.pem /etc/kasmvnc/handover-cert.pem
chmod 640 /etc/kasmvnc/handover-key.pem
chmod 644 /etc/kasmvnc/handover-cert.pem

echo "=== 7/9 door login"
# Three separate traps live in these five lines; all three were found by installing on a clean
# container and watching it fail.
#   1. The user file must be $HOME/.kasmpasswd for the browser user. vncserver defaults to that path
#      and neither server.advanced.kasm_password_file nor -KasmPasswordFile is honoured, so a file
#      anywhere else is simply ignored and the server asks a question on a tty that does not exist.
#   2. The file must EXIST before vncpasswd runs. If it does not, vncpasswd creates it and writes a
#      hashless "user:w" entry, exiting 0 as though it had worked. VNC then refuses to start.
#   3. Verify afterwards rather than trusting the exit code.
KASM_USER_FILE=/home/browser/.kasmpasswd
install -o browser -g browser -m 600 /dev/null "$KASM_USER_FILE"
printf '%s\n%s\n' "$DOOR_PASSWORD" "$DOOR_PASSWORD" \
  | /usr/bin/vncpasswd -u "$DOOR_USER" -w "$KASM_USER_FILE"
chown browser:browser "$KASM_USER_FILE"
chmod 600 "$KASM_USER_FILE"
if ! awk -F: -v u="$DOOR_USER" '$1==u && length($2)>10 {found=1} END{exit !found}' "$KASM_USER_FILE"; then
  echo "FATAL: no password hash was written for '$DOOR_USER' in $KASM_USER_FILE." >&2
  echo "       The server would start, refuse the login, and ask a question on a missing tty." >&2
  exit 1
fi
printf 'HANDOVER_DOOR_USER=%s\n' "$DOOR_USER" > /etc/handover-door.conf

echo "=== 8/9 helpers, units, Chrome policy"
install -m 755 "$SCRIPT_DIR/bin/handover-chrome"  /usr/local/bin/handover-chrome
install -m 755 "$SCRIPT_DIR/bin/handover-reset"   /usr/local/bin/handover-reset
install -m 755 "$SCRIPT_DIR/bin/handover-status"  /usr/local/bin/handover-status
install -m 644 "$SCRIPT_DIR/units/handover-kasmvnc.service" /etc/systemd/system/
install -m 644 "$SCRIPT_DIR/units/handover-browser.service"  /etc/systemd/system/
install -m 644 "$SCRIPT_DIR/units/handover-cdp.service"      /etc/systemd/system/
install -m 644 "$SCRIPT_DIR/chrome-policy.json" \
  /etc/opt/chrome/policies/managed/handover.json

systemctl daemon-reload
systemctl enable handover-kasmvnc handover-browser handover-cdp >/dev/null 2>&1
systemctl start handover-kasmvnc
sleep 6
systemctl start handover-cdp handover-browser
sleep 8

echo "=== 9/9 state"
/usr/local/bin/handover-status
echo
echo "door:  https://$HOST_ADDR:8443  user: $DOOR_USER"
if [ "$GENERATED" = 1 ]; then
  echo "password: generated, see /root/door-pass.txt"
fi
echo
echo "NEXT: open the door from your workstation, allow the clipboard permission when Chrome asks,"
echo "      and sign into your password manager once. Nothing else is required."
