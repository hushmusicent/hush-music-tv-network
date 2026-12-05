#!/usr/bin/env python3
"""Add an AdSense display banner under the Live TV video player.

Patches (idempotent, run from the repo root /app):
  1. frontend/src/pages/LiveTV.jsx
     - Adds an AdBanner component + ADSENSE_CLIENT / ADSENSE_SLOT config
       (placeholders until the real AdSense IDs are filled in).
     - Renders <AdBanner /> directly under the player, above Up Next,
       hidden in fullscreen. Renders nothing while the IDs are placeholders.
  2. frontend/public/index.html
     - Adds the AdSense loader script before </head>.
  3. frontend/public/ads.txt
     - Creates it with the Google seller line using the AdSense
       publisher ID (pub-1942508571886757). NOTE: this is NOT the
       AdMob pub ID (pub-1342550857186673) — AdSense issued its own.

Prints one status line per section plus ADSENSE_BANNER_OK at the end.
After this runs: Deploy in Emergent, then tick "I've placed the code"
and Verify in AdSense. The banner slot ID is still a placeholder —
fill it in (patch-livetv-adsense-ids.py) once the Display ad unit is
created in AdSense, then Deploy again.
"""
import os
import sys

LIVETV = "frontend/src/pages/LiveTV.jsx"
INDEX = "frontend/public/index.html"
ADSTXT = "frontend/public/ads.txt"

ADSENSE_LINE = "google.com, pub-1942508571886757, DIRECT, f08c47fec0942fa0"

COMPONENT_ANCHOR = "const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;"
COMPONENT_BLOCK = """
// ---- AdSense banner (under the Live TV player) ----
// Publisher ID is real (from AdSense verification). The SLOT is still a
// placeholder — fill it in from Ads > Ad units once the Display ad unit
// is created. Until the slot is real the banner renders nothing.
const ADSENSE_CLIENT = 'ca-pub-1942508571886757';
const ADSENSE_SLOT = 'XXXXXXXXXX';
const ADSENSE_CONFIGURED =
  !ADSENSE_CLIENT.includes('XXX') && !ADSENSE_SLOT.includes('XXX');

function AdBanner() {
  useEffect(() => {
    if (!ADSENSE_CONFIGURED) return;
    try {
      (window.adsbygoogle = window.adsbygoogle || []).push({});
    } catch (_) {}
  }, []);
  if (!ADSENSE_CONFIGURED) return null;
  return (
    <div
      className="bg-[#0a0a0f] border-t border-white/10 px-2 py-2 flex justify-center"
      data-testid="adsense-banner"
    >
      <ins
        className="adsbygoogle"
        style={{ display: 'block', width: '100%', maxWidth: 970 }}
        data-ad-client={ADSENSE_CLIENT}
        data-ad-slot={ADSENSE_SLOT}
        data-ad-format="auto"
        data-full-width-responsive="true"
      />
    </div>
  );
}
"""

SLOT_ANCHOR = "        {/* Up Next Section - Responsive */}"
SLOT_BLOCK = """        {/* AdSense banner - under the player, hidden in fullscreen */}
        {!isFullscreen && <AdBanner />}

"""

SCRIPT_ANCHOR = "  </head>"
SCRIPT_BLOCK = """    <!-- Google AdSense verification code -->
    <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-1942508571886757" crossorigin="anonymous"></script>
"""


def patch_file(path, anchor, block, present_needle, present_marker, added_marker, miss_marker, before=False):
    if not os.path.exists(path):
        print("MISSING_FILE:" + path)
        return False
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if present_needle in text:
        print(present_marker)
        return True
    if anchor not in text:
        print(miss_marker)
        return False
    if before:
        text = text.replace(anchor, block + anchor, 1)
    else:
        text = text.replace(anchor, anchor + block, 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(added_marker)
    return True


def main():
    # 1. LiveTV.jsx — AdBanner component
    patch_file(
        LIVETV,
        COMPONENT_ANCHOR,
        COMPONENT_BLOCK,
        "function AdBanner()",
        "ADSENSE_COMPONENT_PRESENT",
        "ADSENSE_COMPONENT_ADDED",
        "ADSENSE_COMPONENT_ANCHOR_MISS",
    )
    # 2. LiveTV.jsx — slot under the player (inserted before Up Next)
    patch_file(
        LIVETV,
        SLOT_ANCHOR,
        SLOT_BLOCK,
        "{!isFullscreen && <AdBanner />}",
        "ADSENSE_SLOT_PRESENT",
        "ADSENSE_SLOT_ADDED",
        "ADSENSE_SLOT_ANCHOR_MISS",
        before=True,
    )
    # 3. index.html — loader script (inserted before </head>)
    patch_file(
        INDEX,
        SCRIPT_ANCHOR,
        SCRIPT_BLOCK,
        "adsbygoogle.js",
        "ADSENSE_SCRIPT_PRESENT",
        "ADSENSE_SCRIPT_ADDED",
        "ADSENSE_SCRIPT_ANCHOR_MISS",
        before=True,
    )
    # 4. ads.txt — seller line
    if os.path.exists(ADSTXT):
        with open(ADSTXT, "r", encoding="utf-8") as f:
            existing = f.read()
        if ADSENSE_LINE in existing:
            print("ADSTXT_PRESENT")
        else:
            with open(ADSTXT, "a", encoding="utf-8") as f:
                if existing and not existing.endswith("\n"):
                    f.write("\n")
                f.write(ADSENSE_LINE + "\n")
            print("ADSTXT_ADDED")
    else:
        with open(ADSTXT, "w", encoding="utf-8") as f:
            f.write(ADSENSE_LINE + "\n")
        print("ADSTXT_ADDED")
    print("ADSENSE_BANNER_OK")


if __name__ == "__main__":
    main()
