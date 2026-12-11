# Design notes

## Two doors, one browser

The security model is not "the agent is trusted". It is "the agent cannot see the screen, and the
human can always regain control".

| door | client | firewalled to | purpose |
|---|---|---|---|
| `8443` HTTPS | your browser | your workstation's address | watch, and type what only you should type |
| `9222` CDP | the agent | the agent host's address | click, type, read, screenshot |

The agent's door is deliberately *not* authenticated beyond the firewall, because CDP has no
authentication to offer. The outer lock is the firewall line, and it must name one address. If you
need the agent somewhere else, add a line for that address — never widen to a subnet.

The human's door has a login as well as a firewall line. Keep both. This is a browser with your
sessions in it.

## Why the screen must never open to the agent

A tempting shortcut is to let the agent screenshot the KasmVNC page instead of using CDP. Resist it.
It gives the agent a view of your desktop and your password manager's unlocked extension, it makes
every action a coordinate guess, and it collapses the distinction the project exists to preserve.
`agent/handover.py health` asserts this: if the agent host can fetch the human door and get a `200`,
it reports a failure, because the firewall has drifted.

## Why a persistent profile

A profile on tmpfs dies at reboot, and with it every login, and the password-manager extension's
session. That makes the browser useless for the job — you would re-authenticate constantly, typing
secrets into a browser an agent is driving. So the profile lives on disk and survives reboots, and
wiping it is a deliberate act:

```sh
handover-reset                 # sessions, cookies, cache die; bookmarks kept
HANDOVER_RESET_FULL=1 handover-reset   # bookmarks too
```

Bookmarks survive by default because they are not a security object and losing them hurts more than
keeping them. Reset is what you run when a task is finished with a sensitive session.

## Why the browser is its own unit

Chrome runs under `handover-browser.service`, separate from the desktop under
`handover-kasmvnc.service`. That way the browser can be restarted — after a reset, or when it wedges —
without taking away the screen the human is looking at. The window manager does not start Chrome; the
unit does.

## The human's part of the protocol

Software cannot stop an agent from typing a password; only the agent's instructions can. The rule that
makes this work is short, and it belongs in the agent's own prompt:

> Drive to the credential yourself. Fill the harmless fields. Stop at the secret one, describe the
> state of the form to the human — which page, what is filled, what is waiting — and wait. Do not poll
> while they type. When they say it is done, verify from the site's own authenticated page, never from
> a success message.

Once the human has typed the secret, the agent touches nothing until the session ends.

## Contained outbound, and the order that matters

Outbound is DNS to your resolver, NTP, then the internet — with your LAN dropped *before* the
catch-all accept. Firewall rules are first-match, so a catch-all accept above the LAN drops silently
permits everything. This is the single most common way this design is accidentally undone.

## Things that look like improvements and are not

- **Automatic profile wipe on a timer.** It sounds tidier and it destroys the logins that make the
  browser worth having. Wipe deliberately.
- **Patching the VNC client to synthesise paste.** Ours was a fork of a fork and never behaved
  reliably; HTTPS with a real Clipboard API removed the need entirely.
- **Running the agent headless "for speed".** Then nobody can see what it did, and the handover has
  nowhere to happen.
