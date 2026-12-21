#!/usr/bin/env python3
"""Live streams that freeze restart themselves.

Live YouTube channels had no stall recovery: play, freeze, sit
frozen. Now a watchdog checks every 5s; buffering (or playing with
a stuck clock) for 15s straight restarts the player. User pause
never triggers it.

Run from the project root, then Deploy. Idempotent.
Marker: LIVE_WATCHDOG_OK
"""
import os
import sys

TARGET = os.path.join("frontend", "src", "pages", "LiveTV.jsx")
EDITS = [('    let errorTimeout = null;', '    let errorTimeout = null;\n    let liveWatchdog = null;\n    let liveStallSince = 0;\n    let liveLastTime = -1;'), ('        }, 10000);\n      }\n      });  // close whenYTReady().then', "        }, 10000);\n      } else {\n        // Live stall watchdog: a frozen live stream restarts itself\n        // instead of sitting frozen. Buffering (or playing with the\n        // clock not moving) for 15s straight triggers a restart.\n        // A user pause never triggers it.\n        if (liveWatchdog) clearInterval(liveWatchdog);\n        liveWatchdog = setInterval(() => {\n          try {\n            const p = youtubePlayerRef.current;\n            if (!p || !p.getPlayerState) return;\n            const state = p.getPlayerState();\n            const t = p.getCurrentTime ? p.getCurrentTime() : -1;\n            const stalled = state === 3 || (state === 1 && t === liveLastTime);\n            liveLastTime = t;\n            if (!stalled) { liveStallSince = 0; return; }\n            if (!liveStallSince) { liveStallSince = Date.now(); return; }\n            if (Date.now() - liveStallSince > 15000) {\n              console.log('Live stream frozen 15s, restarting player');\n              liveStallSince = 0;\n              try { p.destroy(); } catch (e) {}\n              youtubePlayerRef.current = null;\n              createPlayer('https://www.youtube.com');\n            }\n          } catch (e) {}\n        }, 5000);\n      }\n      });  // close whenYTReady().then"), ('      if (errorTimeout) clearTimeout(errorTimeout);', '      if (errorTimeout) clearTimeout(errorTimeout);\n      if (liveWatchdog) clearInterval(liveWatchdog);')]


def main():
    if not os.path.exists(TARGET):
        print(f"MISSING_FILE:{TARGET}")
        print("LIVE_WATCHDOG_FAILED")
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        text = f.read()
    if "liveWatchdog" in text:
        print("[skip] live watchdog already present")
        print("LIVE_WATCHDOG_OK")
        return 0
    for i, (old, new) in enumerate(EDITS, 1):
        count = text.count(old)
        if count != 1:
            print(f"[missing] edit {i} anchor found {count}x, not applying anything")
            print("LIVE_WATCHDOG_FAILED")
            return 1
    for i, (old, new) in enumerate(EDITS, 1):
        text = text.replace(old, new)
        print(f"[ok] edit {i} applied")
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(text)
    print("LIVE_WATCHDOG_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
