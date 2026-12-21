#!/usr/bin/env python3
"""Fix Dashboard not scrolling to the bottom on phones.

Layout's <main> used h-screen (100vh). On mobile browsers 100vh is
taller than the visible screen (it includes the area under the
address bar), so the bottom of every page sat off-screen and could
not be scrolled to. Switch to 100dvh, which matches the visible
screen. Marker: SCROLL_FIX_OK
"""
import os
import sys

TARGET = os.path.join("frontend", "src", "components", "Layout.jsx")
OLD = 'className="pt-20 h-screen overflow-y-auto"'
NEW = 'className="pt-20 h-[100dvh] overflow-y-auto"'


def main():
    if not os.path.exists(TARGET):
        print(f"MISSING_FILE:{TARGET}")
        print("SCROLL_FIX_FAILED")
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        text = f.read()
    if NEW in text:
        print("[skip] scroll fix already present")
        print("SCROLL_FIX_OK")
        return 0
    if text.count(OLD) != 1:
        print(f"[missing] anchor found {text.count(OLD)}x, not applying")
        print("SCROLL_FIX_FAILED")
        return 1
    text = text.replace(OLD, NEW)
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(text)
    print("[ok] main now uses 100dvh, page scrolls to the bottom on phones")
    print("SCROLL_FIX_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
