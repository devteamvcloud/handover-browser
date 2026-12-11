# How the clipboard actually moves

Measured on a live guest, December 2026. Worth reading before you conclude it is broken.

## The mechanism

The KasmVNC client never handles a DOM `paste` event. It calls the async Clipboard API:

- **Your side → guest.** On `mousedown` into the framebuffer the client runs `navigator.clipboard.read()`
  and sends the bytes to the server, which takes ownership of the X11 `CLIPBOARD` selection. Your
  Ctrl+V then reaches the remote application as an ordinary key event.
- **Guest → your side.** The server's clipboard change is pushed over the websocket and the client
  writes it with `navigator.clipboard.write()`. Your local Ctrl+V then works as usual.

## What this requires, and what breaks it

| requirement | why | how it fails |
|---|---|---|
| **HTTPS** (`require_ssl: true`) | `navigator.clipboard` exists only in a secure context | over plain HTTP the API is `undefined` and nothing happens |
| **Clipboard permission granted once** | Chrome gates clipboard reads per site | silent no-op in both directions until allowed |
| **A click into the remote screen** | the read is triggered by focus/mousedown, not by your keystroke | copying then pasting without clicking the screen does nothing |
| **Chromium-family client browser** | seamless sync is a Chromium capability | Firefox and its forks get the clipboard panel instead |
| **`client_to_server` and `server_to_client` both enabled** | KasmVNC's own DLP settings | one-way traffic only |

All four KasmVNC settings live in `install/kasmvnc.yaml` under `data_loss_prevention.clipboard`, and
the client's checkboxes are visible in its settings panel if you want to see the current state.

## Proving it

`agent/cliptest.py` runs inside the guest and uses a second, isolated Chrome as the human's browser.
It writes a marker to that Chrome's clipboard, clicks the framebuffer, presses a real `Control+v`, and
reads the guest's X11 clipboard back with `xclip`. Then it reverses the flow. Green means
`legA_paste_in: True` **and** `legB_copy_out: True` in the same run.

Two false negatives that cost an hour each and are not faults:

- A stale `xclip` process still owning the selection. Write with `xclip -loops 1`, or kill it.
- Picking the wrong canvas. The framebuffer canvas is the one wider than 800 px; `#noVNC_canvas`
  selects a hidden multi-monitor widget and clicking it does nothing useful.

## What "clipboard synced" is not

A client that reports a sync is reporting that *bytes moved*, not that anything was pasted. Our
earlier noVNC fork pushed clipboard data on Ctrl+V and found the guest pasting the *previous*
contents, because the key event had already been forwarded. Any test that trusts the sync message
rather than reading the receiving side is measuring the wrong thing.
