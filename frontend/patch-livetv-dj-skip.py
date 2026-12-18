#!/usr/bin/env python3
"""Fix: DJ channel skips to another video right after turning the TV on.

Two causes, both in frontend/src/pages/LiveTV.jsx:

1. Midnight-rollover yank. When the TV wakes with the page restored from
   sleep, the loaded scheduleDate is yesterday's, so the 30s rollover
   watcher reloads channels and reselects the channel. Live Dj is a
   playlist (non-scheduled) channel, so reselecting reshuffles and jumps
   to a different video mid-play. Fix: on a rollover reload of a playlist
   channel, refresh the data but keep the current video playing.
   Scheduled channels still resync to the current slot by design.

2. Cold-start timer yank. The 10s errorTimeout fires tryProxyFallback
   unconditionally if onReady was slow; on a cold TV the video can start
   playing first, then the fallback swaps to the proxy player or skips.
   Fix: tryProxyFallback returns immediately if the player is already
   playing (state 1) or buffering (state 3).

Idempotent. Prints one line per edit, then DJ_SKIP_FIX_OK.
Run from the project root:  python3 frontend/patch-livetv-dj-skip.py
"""
import os
import sys

TARGET = os.path.join("frontend", "src", "pages", "LiveTV.jsx")

EDITS = [
    {
        "name": "currentVideoRef declaration",
        "old": "  const seekTimeRef = useRef(0);",
        "new": "  const seekTimeRef = useRef(0);\n  const currentVideoRef = useRef(null);",
        "already": "const currentVideoRef = useRef(null);",
    },
    {
        "name": "currentVideoRef sync effect",
        "old": "  useEffect(() => { seekTimeRef.current = seekTime; }, [seekTime]);",
        "new": (
            "  useEffect(() => { seekTimeRef.current = seekTime; }, [seekTime]);\n"
            "  useEffect(() => { currentVideoRef.current = currentVideo; }, [currentVideo]);"
        ),
        "already": "currentVideoRef.current = currentVideo",
    },
    {
        "name": "rollover keep-playing (playlist channels)",
        "old": (
            "        const target = preserved || (wantedId ? channelList.find((c) => c.id === wantedId) : null);\n"
            "        selectChannel(target || channelList[0], playlistMap, scheduleMap, Date.now());"
        ),
        "new": (
            "        const target = preserved || (wantedId ? channelList.find((c) => c.id === wantedId) : null);\n"
            "        // Midnight-rollover reload on a playlist (non-scheduled) channel:\n"
            "        // refresh the data but do NOT reselect. Reselecting reshuffles and\n"
            "        // yanks the viewer to a different video mid-play — the \"turn the\n"
            "        // TV on, DJ channel skips\" bug (page restored from sleep with\n"
            "        // yesterday's date, rollover fires ~30s after wake). The current\n"
            "        // video keeps playing; next/skip use the fresh playlist.\n"
            "        // Scheduled channels still resync to the current slot by design.\n"
            "        if (preserveChannelId && target && !target.use_schedule && currentVideoRef.current) {\n"
            "          setCurrentChannel(target);\n"
            "          const freshPlaylist = playlistMap[target.id] || [];\n"
            "          const freshIndex = freshPlaylist.findIndex((v) => v.video_id === currentVideoRef.current.video_id);\n"
            "          if (freshIndex >= 0) setCurrentVideoIndex(freshIndex);\n"
            "          console.log(`[ROLLOVER] Keeping current video on ${target.name}`);\n"
            "        } else {\n"
            "          selectChannel(target || channelList[0], playlistMap, scheduleMap, Date.now());\n"
            "        }"
        ),
        "already": "[ROLLOVER] Keeping current video",
        "requires": ["currentVideoRef declaration", "currentVideoRef sync effect"],
    },
    {
        "name": "proxy fallback playing guard",
        "old": (
            "    const tryProxyFallback = async () => {\n"
            "      // Don't try proxy for live streams"
        ),
        "new": (
            "    const tryProxyFallback = async () => {\n"
            "      // Never swap/skip away from a video that is already playing or\n"
            "      // buffering. A slow cold-start timer (the 10s errorTimeout) can\n"
            "      // fire after playback has begun, which yanked the first channel\n"
            "      // to another video seconds after turning the TV on.\n"
            "      try {\n"
            "        const st = youtubePlayerRef.current?.getPlayerState?.();\n"
            "        if (st === 1 || st === 3) return;\n"
            "      } catch (_) {}\n"
            "      // Don't try proxy for live streams"
        ),
        "already": "Never swap/skip away",
    },
]


def main():
    if not os.path.exists(TARGET):
        print(f"MISSING_FILE:{TARGET}")
        print("DJ_SKIP_FIX_FAILED")
        return 1

    with open(TARGET, "r", encoding="utf-8") as f:
        text = f.read()

    status = {}
    for edit in EDITS:
        name = edit["name"]
        if edit["already"] in text:
            status[name] = "ALREADY"
            print(f"[skip] {name}: already present")
            continue
        blocked_by = [r for r in edit.get("requires", [])
                      if status.get(r) not in ("APPLIED", "ALREADY")]
        if blocked_by:
            status[name] = "BLOCKED"
            print(f"[blocked] {name}: needs {', '.join(blocked_by)} first")
            continue
        count = text.count(edit["old"])
        if count == 0:
            status[name] = "MISSING"
            print(f"[missing] {name}: anchor not found")
            continue
        if count > 1:
            status[name] = "AMBIGUOUS"
            print(f"[ambiguous] {name}: anchor found {count}x, not applying")
            continue
        text = text.replace(edit["old"], edit["new"], 1)
        status[name] = "APPLIED"
        print(f"[ok] {name}")

    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(text)

    applied = sum(1 for s in status.values() if s == "APPLIED")
    print(f"Done: {applied} edit(s) applied.")
    print("DJ_SKIP_FIX_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
