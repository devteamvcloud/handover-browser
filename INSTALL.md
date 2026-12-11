# Install

Tested on Debian 13 (trixie) in a Proxmox LXC. A VM works the same way and removes the container
wrinkles; if you have the choice and no strong preference, use a VM.

## 0. The guest

- 2–4 vCPU, **4 GB RAM**, 24 GB disk. Chrome plus an X server is not lean.
- Unprivileged LXC needs `nesting=1`, otherwise Chrome's sandbox complains.
- A static address. It goes into the TLS certificate and into your firewall.
- No GPU needed; the desktop is rendered in software.

## 1. Install

```sh
git clone https://github.com/devteamvcloud/handover-browser
cd handover-browser
HOST_ADDR=<the address you will browse to> DOOR_USER=<your login> sudo -E ./install/deploy.sh '<password>'
```

Omit the password argument and one is generated into `/root/door-pass.txt`.

What it does, in order: base packages; KasmVNC 1.5.2 from the upstream release; Chrome stable; the
`browser` user; KasmVNC config with the clipboard enabled both ways; a self-signed certificate with
`HOST_ADDR` in the SAN; the door login; the launcher, reset and status helpers; three systemd units;
Chrome's enterprise policy; then it starts everything and prints `handover-status`.

Two files are worth reading before you run it, because they encode the hard-won parts:
`install/kasmvnc.yaml` and `install/units/handover-cdp.service`.

## 2. Firewall it

Do this before you browse to it. `install/firewall.example` shows the shape for Proxmox's per-guest
file (`/etc/pve/firewall/<ctid>.fw`); the same order translates to nftables or ufw.

Two Proxmox details that catch people out:

- For a **container** the flag belongs on the interface, not the guest: `pct set <id> --net0
  name=eth0,bridge=vmbr0,ip=...,firewall=1`. `pct set <id> --firewall 1` is not a valid option and
  fails with "unable to parse option", while the rules file sits there doing nothing.
- The datacenter firewall must be enabled for guest rule sets to apply at all: `enable: 1` in
  `/etc/pve/firewall/cluster.fw`. Check it with `pve-firewall status`, then `pve-firewall restart`.

Verify from a host you did **not** name: the connection must be refused or time out.

Non-negotiables:

1. `policy_in` and `policy_out` both `DROP`.
2. One source address per door. Never a subnet.
3. Your LAN dropped **before** the outbound catch-all — first match wins.

If you put it behind a reverse proxy or a VPN instead, that is fine, but then the proxy is the only
thing that may reach `8443`, and `9222` still needs its own single-source rule.

## 3. First use, from your own machine

1. `https://<HOST_ADDR>:8443` — accept the self-signed certificate warning (or give it a real
   certificate and skip the warning forever).
2. Log in with `DOOR_USER` and the password.
3. **Click into the remote screen.** Chrome asks whether the site may see your clipboard. Allow it.
   Until you do, cut and paste silently does nothing in either direction.
4. Sign into your password manager once. The profile is persistent, so it survives reboots.
5. Use a Chromium-family browser for this tab: Chrome, Chromium, Edge or Brave. Firefox gets the
   clipboard panel instead of seamless sync — that is a client limitation, not something the server
   can fix.

## 4. Point the agent at it

```sh
pip install playwright
export HANDOVER_CDP=http://<HOST_ADDR>:9222
./agent/handover.py health
./agent/handover.py open https://example.com
./agent/handover.py text
./agent/handover.py shot /tmp/shot.png
```

No browser download is needed: Playwright attaches to the browser that is already there. That is the
point — the agent drives the browser the human is watching, not a second invisible one.

Give your agent the operating rule from `docs/DESIGN.md`, not just the port number. The software
cannot stop an agent typing a password; the instruction can.

## 5. Verify you actually have it

```sh
# inside the guest — expect three running units and two listeners
handover-status

# from the agent host — agent door up, human door refused
HANDOVER_CDP=http://<HOST_ADDR>:9222 HANDOVER_HUMAN_DOOR=https://<HOST_ADDR>:8443 \
  ./agent/handover.py health

# from a host that is NOT allowed — expect a timeout, not a 401
```

That last check matters. A `401` from a host you did not name means the firewall is not gating the
door; it is only the login page standing in the way. `connection refused` or a timeout is correct.

## 6. Daily use

```sh
handover-status              # the one-screen truth
handover-reset               # end a sensitive session: cookies and logins die, bookmarks stay
HANDOVER_RESET_FULL=1 handover-reset    # everything, bookmarks included
systemctl restart handover-browser      # the browser, without disturbing the screen
systemctl restart handover-kasmvnc      # the desktop under it
```
