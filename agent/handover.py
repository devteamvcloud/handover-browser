#!/usr/bin/env python3
"""Drive the handover browser over Chrome DevTools.

The browser you drive is the same one rendered on the human's screen, so what they watch is
exactly what this does. That is the entire point: no second, invisible browser, and no
surprises about what the agent did.

    export HANDOVER_CDP=http://192.0.2.10:9222
    ./handover.py health
    ./handover.py open https://example.com
    ./handover.py text              # visible text of the active page
    ./handover.py links
    ./handover.py click 'a.signin'
    ./handover.py fill '#email' me@example.com
    ./handover.py key Enter
    ./handover.py eval 'document.title'
    ./handover.py tabs
    ./handover.py shot /tmp/shot.png

Never type a password, one-time code or card number with this. Fill the harmless fields, stop at
the credential field, and tell the human what is waiting on their screen. That rule is what the
project is named after.

Requires: pip install playwright   (no browser download needed — it attaches over CDP)
"""
import os
import sys
import time

CDP = os.environ.get("HANDOVER_CDP", "http://127.0.0.1:9222")
# Optional negative check: the human's own door, which the agent must NOT be able to open.
HUMAN_DOOR = os.environ.get("HANDOVER_HUMAN_DOOR", "")


def health():
    import urllib.request

    def get(url, timeout=5):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return r.status, r.read(2000)
        except Exception as e:  # noqa: BLE001
            return None, str(e).encode()

    ok_all = True
    st, body = get(f"{CDP}/json/version")
    ok = st == 200
    ok_all &= ok
    print(f"{'OK  ' if ok else 'FAIL'} agent door {CDP}: {body[:120].decode(errors='replace')}")

    if HUMAN_DOOR:
        ok = False
        try:
            with urllib.request.urlopen(HUMAN_DOOR, timeout=5) as r:
                ok = r.status != 200      # any answer is a failure; it should be refused/401
        except Exception:
            ok = True                     # refused or unauthenticated is what we want
        ok_all &= ok
        print(f"{'OK  ' if ok else 'FAIL'} human door {HUMAN_DOOR} not open to the agent: "
              f"{'by design' if ok else 'FIREWALL HAS DRIFTED — it must admit one address only'}")
    return ok_all


def attach():
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    try:
        browser = pw.chromium.connect_over_cdp(CDP)
    except Exception:
        pw.stop()
        raise SystemExit(
            f"cannot reach the handover browser over CDP at {CDP}.\n"
            "  inside the guest:  handover-status\n"
            "  and check the firewall admits this host on 9222"
        )
    ctx = browser.contexts[0] if browser.contexts else browser.new_context()
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    return pw, browser, ctx, page


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "health":
        return 0 if health() else 1

    pw, browser, ctx, page = attach()
    try:
        if cmd == "open":
            page.goto(args[0], wait_until="domcontentloaded", timeout=60000)
            print(page.url)
        elif cmd == "text":
            el = page.query_selector(args[0]) if args else None
            print((el.inner_text() if el else page.inner_text("body"))[:6000])
        elif cmd == "links":
            for a in page.query_selector_all("a"):
                t = (a.inner_text() or "").strip().replace("\n", " ")[:80]
                h = a.get_attribute("href") or ""
                if t and h:
                    print(f"{t} -> {h}")
        elif cmd == "click":
            page.click(args[0], timeout=20000)
            page.wait_for_timeout(800)
            print("clicked, now at", page.url)
        elif cmd == "fill":
            page.fill(args[0], args[1], timeout=20000)
            print("filled (non-secret input only)")
        elif cmd == "key":
            page.keyboard.press(args[0])
            page.wait_for_timeout(500)
            print("pressed", args[0])
        elif cmd == "eval":
            print(repr(page.evaluate(args[0])))
        elif cmd == "tabs":
            for i, p in enumerate(ctx.pages):
                print(f"[{i}] {p.url}  |  {p.title()}")
        elif cmd == "url":
            print(page.url, "|", page.title())
        elif cmd == "shot":
            dest = args[0] if args else f"shot-{time.strftime('%Y%m%d-%H%M%S')}.png"
            page.screenshot(path=dest)
            print(dest)
        else:
            print(f"unknown command: {cmd}")
            return 2
    finally:
        browser.close()
        pw.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
