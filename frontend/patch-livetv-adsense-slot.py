#!/usr/bin/env python3
"""Fill in the AdSense ad slot ID for the Live TV banner.

The banner patch installed the slot as a placeholder ('XXXXXXXXXX').
The 'Live TV Banner' display ad unit created in AdSense has slot
8609511857. This script swaps the placeholder for the real slot ID
in frontend/src/pages/LiveTV.jsx so the banner starts serving
(once Google approves the site — until then the slot stays blank).

Idempotent. Run from the repo root /app, then Deploy.
Prints ADSENSE_SLOT_OK at the end.
"""
import os

LIVETV = "frontend/src/pages/LiveTV.jsx"
PLACEHOLDER = "const ADSENSE_SLOT = 'XXXXXXXXXX';"
REAL_SLOT = "const ADSENSE_SLOT = '8609511857';"


def main():
    if not os.path.exists(LIVETV):
        print("MISSING_FILE:" + LIVETV)
        return
    with open(LIVETV, "r", encoding="utf-8") as f:
        text = f.read()
    if REAL_SLOT in text:
        print("SLOT_ALREADY_SET")
    elif PLACEHOLDER in text:
        text = text.replace(PLACEHOLDER, REAL_SLOT, 1)
        with open(LIVETV, "w", encoding="utf-8") as f:
            f.write(text)
        print("SLOT_SET")
    else:
        print("SLOT_ANCHOR_MISS")
    print("ADSENSE_SLOT_OK")


if __name__ == "__main__":
    main()
