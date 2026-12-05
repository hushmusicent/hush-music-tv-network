#!/usr/bin/env python3
"""Fix the AdSense publisher ID on the TV site.

The banner patch went out with a misread publisher ID
(1942508571886757). The real ID from AdSense is 1342550857186673
(same as the AdMob account). This script swaps the wrong ID for the
right one in the three places the banner patch wrote it:
  1. frontend/src/pages/LiveTV.jsx (ADSENSE_CLIENT)
  2. frontend/public/index.html (AdSense loader script)
  3. frontend/public/ads.txt (seller line)

Idempotent: files already carrying the right ID print _ALREADY_OK.
Run from the repo root /app, then Deploy.
Prints ADSENSE_ID_FIX_OK at the end.
"""
import os

WRONG_ID = "1942508571886757"
RIGHT_ID = "1342550857186673"

TARGETS = [
    ("frontend/src/pages/LiveTV.jsx", "LIVETV"),
    ("frontend/public/index.html", "INDEX"),
    ("frontend/public/ads.txt", "ADSTXT"),
]


def fix_file(path, tag):
    if not os.path.exists(path):
        print("MISSING_FILE:" + path)
        return
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if WRONG_ID in text:
        text = text.replace(WRONG_ID, RIGHT_ID)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(tag + "_ID_FIXED")
    elif RIGHT_ID in text:
        print(tag + "_ID_ALREADY_OK")
    else:
        print(tag + "_ID_NOT_FOUND")


def main():
    for path, tag in TARGETS:
        fix_file(path, tag)
    print("ADSENSE_ID_FIX_OK")


if __name__ == "__main__":
    main()
