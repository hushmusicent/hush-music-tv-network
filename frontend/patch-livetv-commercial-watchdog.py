#!/usr/bin/env python3
"""Commercials must never sit broken.

MP4 commercial errors used to "hold" forever. YouTube/Vimeo
commercials had no timeout if the player never started (common on
TV browsers). Now: MP4 errors advance, autoplay falls back to muted
so the break runs, and a watchdog moves on if a commercial does not
end within its duration + 15s (capped 20-120s).

Run from the project root, then Deploy. Idempotent.
Marker: COMMERCIAL_WATCHDOG_OK
"""
import os
import sys

TARGET = os.path.join("frontend", "src", "pages", "LiveTV.jsx")
EDITS = [("                    onEnded={handleCommercialEnded}\n                    onError={(e) => { console.error('Commercial playback error, holding:', cc?.url, e.target?.error); }}", "                    onEnded={handleCommercialEnded}\n                    onError={(e) => { console.error('Commercial playback error, moving on:', cc?.url, e.target?.error); handleCommercialEnded(); }}"), ('                    preload="metadata"\n                    onLoadedData={(e) => { try { e.target.volume = 0.6; } catch (_) {} }}', '                    preload="auto"\n                    onLoadedData={(e) => {\n                      try { e.target.volume = 0.6; } catch (_) {}\n                      const p = e.target.play();\n                      if (p && p.catch) p.catch(() => {\n                        // Autoplay with sound blocked (TV browsers): play muted\n                        // so the break still runs and ends on time.\n                        try { e.target.muted = true; e.target.play().catch(() => {}); } catch (_) {}\n                      });\n                    }}'), ('  // Check if current channel is using synchronized schedule mode (via use_schedule flag)', '  // Commercial watchdog: if a commercial never starts or never ends\n  // (flaky TV browser, dead embed, stalled MP4), move on instead of\n  // sitting broken. Cap = commercial duration + 15s grace, 20-120s.\n  useEffect(() => {\n    if (!isCommercialBreak) return;\n    const cc = commercialBreakVideos[currentCommercialIndex];\n    const capSec = Math.min(Math.max((cc?.duration || 30) + 15, 20), 120);\n    const watchdog = setTimeout(() => {\n      console.log(`Commercial watchdog: no end after ${capSec}s, moving on`);\n      handleCommercialEnded();\n    }, capSec * 1000);\n    return () => clearTimeout(watchdog);\n    // eslint-disable-next-line react-hooks/exhaustive-deps\n  }, [isCommercialBreak, currentCommercialIndex, commercialBreakVideos]);\n\n  // Check if current channel is using synchronized schedule mode (via use_schedule flag)')]


def main():
    if not os.path.exists(TARGET):
        print(f"MISSING_FILE:{TARGET}")
        print("COMMERCIAL_WATCHDOG_FAILED")
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        text = f.read()
    if "Commercial watchdog" in text:
        print("[skip] commercial watchdog already present")
        print("COMMERCIAL_WATCHDOG_OK")
        return 0
    for i, (old, new) in enumerate(EDITS, 1):
        count = text.count(old)
        if count != 1:
            print(f"[missing] edit {i} anchor found {count}x, not applying anything")
            print("COMMERCIAL_WATCHDOG_FAILED")
            return 1
    for i, (old, new) in enumerate(EDITS, 1):
        text = text.replace(old, new)
        print(f"[ok] edit {i} applied")
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(text)
    print("COMMERCIAL_WATCHDOG_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
