#!/usr/bin/env python3
"""Prove that the clipboard moves in both directions, and prove it properly.

Run this INSIDE the guest. It launches a second, isolated Chrome that plays the human's part:
it loads the KasmVNC client page and does what a person does — writes text to its own clipboard
and presses Ctrl+V, a trusted key event through Chrome's own input pipeline rather than a
synthetic DOM event. Then it reads its clipboard back the other way.

    Leg A (human side -> guest): text in the client's clipboard -> Ctrl+V on the KasmVNC page
                                 -> websocket -> X11 CLIPBOARD in the guest (read back with xclip)
    Leg B (guest -> human side): text on X11 CLIPBOARD -> KasmVNC pushes it -> the page's
                                 clipboard holds it again

Exit 0 only when both legs are proven in the same run.

    HANDOVER_URL=https://192.0.2.10:8443 HANDOVER_USER=me ./cliptest.py [password]

The password defaults to the first line of /root/door-pass.txt.

Two false negatives that cost us an hour and are not faults:
  * a leftover xclip process still owning the selection — write with `xclip -loops 1`;
  * picking the wrong canvas: the framebuffer is the one wider than 800 px, while #noVNC_canvas
    selects a hidden multi-monitor widget.
"""
import base64
import os
import subprocess
import sys
import time

URL = os.environ.get("HANDOVER_URL", "https://127.0.0.1:8443") + "/?autoconnect=1&resize=remote"
USER = os.environ.get("HANDOVER_USER", "me")
MARK_A = "PASTE-IN-%d" % int(time.time())
MARK_B = "COPY-OUT-%d" % int(time.time())
ENV = {"DISPLAY": os.environ.get("DISPLAY", ":1"),
       "XAUTHORITY": os.environ.get("XAUTHORITY", "/home/browser/.Xauthority")}


def xclip_read():
    r = subprocess.run(["xclip", "-o", "-selection", "clipboard"], capture_output=True, text=True,
                       env={**ENV, "PATH": "/usr/bin:/bin"}, timeout=10)
    return r.stdout.strip()


def xclip_write(text):
    # -loops 1: without it the process keeps owning the selection and the next read sees stale text.
    subprocess.run(["xclip", "-selection", "clipboard", "-loops", "1", "-quiet"],
                   input=text, text=True, env={**ENV, "PATH": "/usr/bin:/bin"}, timeout=10)


def main():
    from playwright.sync_api import sync_playwright

    password = sys.argv[1] if len(sys.argv) > 1 else open("/root/door-pass.txt").read().strip()
    auth = base64.b64encode(f"{USER}:{password}".encode()).decode()
    results = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True,
                                    args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
        ctx = browser.new_context(ignore_https_errors=True,
                                  permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        page.set_extra_http_headers({"Authorization": "Basic " + auth})
        page.goto(URL, wait_until="load", timeout=45000)
        page.wait_for_function(
            "() => Array.from(document.querySelectorAll('canvas')).some(c => c.width > 800)",
            timeout=30000)
        page.wait_for_timeout(8000)
        results["page"] = page.title()
        results["secure_context"] = page.evaluate("() => window.isSecureContext")

        # ---- leg A: human side -> guest
        page.evaluate("(t) => navigator.clipboard.writeText(t)", MARK_A)
        results["own_clipboard_before"] = page.evaluate("() => navigator.clipboard.readText()")
        box = page.evaluate("""() => {
            const c = Array.from(document.querySelectorAll('canvas')).find(c => c.width > 800);
            const r = c.getBoundingClientRect();
            return {x: r.x + r.width / 2, y: r.y + r.height / 2};
        }""")
        page.mouse.click(box["x"], box["y"])     # the click is what triggers the client's clipboard read
        page.wait_for_timeout(500)
        page.keyboard.press("Control+v")
        page.wait_for_timeout(3000)
        got = xclip_read()
        results["x_clipboard"] = got
        results["legA_paste_in"] = MARK_A in got

        # ---- leg B: guest -> human side
        xclip_write(MARK_B)
        page.wait_for_timeout(4000)
        results["browser_clipboard"] = page.evaluate("() => navigator.clipboard.readText()")
        results["legB_copy_out"] = MARK_B in str(results["browser_clipboard"])
        ctx.close()
        browser.close()

    for k, v in results.items():
        print(f"{k}: {v}")
    ok = results.get("legA_paste_in") and results.get("legB_copy_out")
    print("RESULT:", "BOTH LEGS PROVEN" if ok else "INCOMPLETE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
