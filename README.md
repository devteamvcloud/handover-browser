# Handover

**A browser your AI agent can drive, on a screen you can watch — and take over when it reaches
something only you should type.**

Two doors into one Chrome. Your agent goes in over the DevTools protocol and clicks, types and reads
like a user. You go in over HTTPS and see exactly what it is doing, in real time. When it reaches a
password field, it stops and tells you; you type it yourself; the agent carries on. Cut and paste
works in both directions between your desktop and that remote browser, seamlessly, including images
and rich text.

That is the whole idea. It is not a proxy, not a scraper, and not a headless browser pretending to be
one. It is a real browser on a real desktop that two parties share, with the human always able to
take the wheel.

---

## Why this exists

Agents are good at the tedious parts of using a website: finding the right listing, filling eleven
harmless fields, reading a confirmation page. They are the wrong party to type your password, your
one-time code, or your card number — not because they are careless, but because anything an agent can
type, an agent can leak.

The usual answers are both unsatisfying. A headless browser is invisible, so you cannot see what it
did, and it usually throws away the session you are logged into. Handing your credentials to the agent
is worse. So: put a visible browser somewhere it can be driven, give the agent a door that cannot see
your screen, and teach the agent to stop at the secret.

## How it is put together

One container (or VM) runs three things:

| part | what it does |
|---|---|
| **KasmVNC** | an X server **and** an HTTPS web client, so you watch the desktop in a browser tab |
| **Google Chrome** | on a persistent profile, DevTools on loopback only |
| **socat relay** | republishes the DevTools port to the LAN, firewalled to one address |

The two doors are the design:

- **Your door** — `https://<host>:8443`, HTTPS with a login. Firewalled to *your workstation's address
  only*. The agent cannot reach it, and the agent's own health check asserts that as a failure.
- **The agent's door** — Chrome DevTools on `9222`. Firewalled to *the agent host's address only*.

Everything else is dropped, in both directions. Outbound is DNS to your resolver, NTP, then the
internet — with your own LAN dropped first, so a browser that logs into anything still cannot reach
your estate.

## The clipboard is the reason for HTTPS

This is the part people get wrong, and it is worth stating plainly: **seamless clipboard needs a
secure context.** On plain HTTP `navigator.clipboard` does not exist, so a VNC client over HTTP can
only offer a paste panel that you have to open and click in both directions. Once the client page is
served over HTTPS it can call the real Clipboard API, and copy/paste simply works.

Two consequences worth knowing before you decide it is broken:

1. **You must grant clipboard permission once.** Click into the remote screen; Chrome asks whether the
   site may see your clipboard; allow it. Until you do, both directions silently do nothing. Nine
   times in ten, that is the "clipboard does not work" report.
2. **Seamless sync is Chromium-family only** — Chrome, Chromium, Edge, Brave. Firefox gets the old
   panel. That is a client limitation, not a server one; no amount of configuration on the remote side
   changes it.

## Quick start

On a Debian 13 container or VM with about 4 GB of RAM:

```sh
git clone https://github.com/devteamvcloud/handover-browser
cd handover-browser
HOST_ADDR=192.0.2.10 DOOR_USER=me sudo -E ./install/deploy.sh
```

`HOST_ADDR` is the address you will browse to; it goes into the TLS certificate, so get it right the
first time or you will click past a warning forever. The script prints a door password (or takes one
as an argument), installs three systemd units, and finishes by printing the health of all of them.

Then, from your own machine:

1. Open `https://192.0.2.10:8443` and log in.
2. Click once into the screen and **allow the clipboard permission**.
3. Sign into your password manager once — the profile is persistent, so it survives reboots.
4. Point your agent at `http://192.0.2.10:9222` and hand it `agent/handover.py`.

Firewall it before you use it. `install/firewall.example` is the Proxmox per-guest format; the same
rule order translates to nftables or ufw. One source address per door, never a subnet.

## Is it working?

```sh
# inside the guest
handover-status                     # units, listeners, profile, and the unauthenticated door code

# from the agent host
HANDOVER_CDP=http://192.0.2.10:9222 HANDOVER_HUMAN_DOOR=https://192.0.2.10:8443 \
  ./agent/handover.py health        # agent door up, human door correctly refused

# inside the guest, after granting the clipboard permission once
HANDOVER_URL=https://192.0.2.10:8443 HANDOVER_USER=me ./agent/cliptest.py
```

The clipboard test exits 0 only when **both** directions are proven in the same run: a real Ctrl+V
carrying text from the client into the guest's X11 clipboard, and text placed on the guest's clipboard
arriving back in the client. It does not trust "clipboard synced" messages, because those are not
proof that a paste happened.

## What it is not

- **Not a sandbox for hostile sites.** It is contained from *your* network, not from itself. Treat what
  you browse in it with the same suspicion you would give your own browser.
- **Not multi-user.** One desktop, one session, one profile. Two humans would fight over the pointer.
- **Not a credential store.** It deliberately disables Chrome's password manager and card autofill, so
  the browser does not accumulate secrets of its own.
- **Not a promise that agents behave.** The rules that keep secrets out of the agent's hands are in
  `docs/DESIGN.md`; they are conventions you enforce, not features the software can enforce for you.

## Requirements

Debian 13 (tested), any modern distro with the same packages otherwise. KasmVNC 1.5.2 from the
upstream release, Google Chrome stable, openbox, socat, xclip. About 4 GB RAM and 24 GB disk for a
comfortable session. A Proxmox LXC works well with `nesting=1`; a VM is simpler still.

## Status

Running continuously in our own homelab since December 2026, driving real purchases and real logins.

The installer in this repository was verified end to end on a clean Debian 13 container on 12 December
2026 (Debian 13.6, Chrome 159.0.8154.58, KasmVNC 1.5.2), from `deploy.sh` on an empty guest to the
proofs below, with no manual repair in between:

| check | result |
|---|---|
| `handover-status` on a fresh install | three units running, listeners on 8443 and 9222 |
| human door, no credentials | `401` |
| human door, with the door login | `200` |
| agent door from the named agent host | `200`, Chrome 159 answering |
| human door from the agent host | refused — one address per door, as designed |
| guest → internet / guest → LAN | `200` / blocked |
| `agent/cliptest.py` | `legA_paste_in: True`, `legB_copy_out: True`, BOTH LEGS PROVEN |
| `agent/handover.py` drive | navigate, read text, list links, screenshot of a live page |

Published because it took several expensive afternoons to get the clipboard, the certificate and the
DevTools binding all correct, and nobody should have to pay that again.

MIT licensed. Issues and pull requests welcome; see CONTRIBUTING.md.

---

Built by [VCloud Casa Consulting](https://vcloudcasa.co).
