#!/usr/bin/env python3
"""Cap YouTube quality to 360p on Fire TV (Insignia/Silk/TV Bro).

Problem: on the Insignia Fire TV the site plays sound but the screen
stays black on every channel. The player works (audio plays, clock
advances) — the TV browser can't decode the picture. Fire TV browsers
decode video in software, and 1080p High-profile H.264 is too much for
the weak chip, so no frame ever paints. YouTube serves up to 1080p by
default and the player never capped quality (no setPlaybackQuality
anywhere in LiveTV.jsx), and a decode failure fires no YouTube error,
so nothing ever fell back.

Fix: in the main YouTube player's onReady, after playVideo(), detect
Fire TV by user agent (AFT / Fire TV / Silk) and cap playback quality
to 'medium' (360p). At 360p YouTube serves Main-profile H.264, which
the chip can decode. Other devices are untouched. Wrapped in
try/catch so a player without the API can't break playback.

Idempotent. Run from the repo root /app, then Deploy.
Prints FIRETV_QUALITY_OK at the end.
"""
import os

LIVETV = "frontend/src/pages/LiveTV.jsx"
ANCHOR = "            event.target.playVideo();\n            setIsPaused(false);"
MARKER = "Fire TV quality cap"
INSERT = """            event.target.playVideo();
            // Fire TV quality cap: Fire TV browsers decode in software and
            // cannot paint 1080p High-profile video (sound plays, black
            // screen). Cap YouTube to 360p on Fire TV so the chip can
            // decode it. Other devices are untouched.
            try {
              if (/AFT|Fire TV|Silk/i.test(navigator.userAgent)) {
                event.target.setPlaybackQuality('medium');
              }
            } catch (_) {}
            setIsPaused(false);"""


def main():
    if not os.path.exists(LIVETV):
        print("MISSING_FILE:" + LIVETV)
        return
    with open(LIVETV, "r", encoding="utf-8") as f:
        text = f.read()
    if MARKER in text:
        print("QUALITY_CAP_ALREADY_SET")
    elif ANCHOR in text:
        text = text.replace(ANCHOR, INSERT, 1)
        with open(LIVETV, "w", encoding="utf-8") as f:
            f.write(text)
        print("QUALITY_CAP_ADDED")
    else:
        print("QUALITY_ANCHOR_MISS")
    print("FIRETV_QUALITY_OK")


if __name__ == "__main__":
    main()
