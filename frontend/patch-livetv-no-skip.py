#!/usr/bin/env python3
"""Stop skipping videos that fail to play, except permanently dead ones.

New rule: a video is skipped ONLY if it is erased/private (YouTube
error 100, or an uploaded file that returns 404) or age-restricted /
embed-blocked (YouTube 101/150 after both hosts + proxy fail).
Slow starts, buffering, network and decode errors now retry the
SAME video up to 3 times and then stay on it instead of jumping.

Run from the project root, then Deploy. Idempotent.
Marker: NO_SKIP_OK
"""
import os
import sys

TARGET = os.path.join("frontend", "src", "pages", "LiveTV.jsx")
EDITS = [('    let retryAttempt = 0; // Track retry attempts for embed', '    let retryAttempt = 0; // Track retry attempts for embed\n    let transientRetry = 0; // Retries for non-permanent failures (never skip)'), ('            } else {\n              skipToNextVideoRef.current();\n            }', "            } else if (event.data === 100) {\n              // 100 = video erased or private: the only instant skip.\n              skipToNextVideoRef.current();\n            } else if (transientRetry < 3) {\n              // Transient error (network/decode): retry the SAME video.\n              transientRetry += 1;\n              console.log(`Transient YouTube error ${event.data}, retrying same video (${transientRetry}/3)`);\n              if (youtubePlayerRef.current) {\n                try { youtubePlayerRef.current.destroy(); } catch (e) {}\n                youtubePlayerRef.current = null;\n              }\n              createPlayer('https://www.youtube-nocookie.com');\n            } else {\n              console.log('Transient error persists, staying on video (no skip)');\n            }"), ("        errorTimeout = setTimeout(() => {\n          console.log('Video timeout - trying proxy fallback');\n          tryProxyFallback();\n        }, 10000);", "        errorTimeout = setTimeout(() => {\n          // Slow start is NOT a reason to skip. Only erased/private\n          // (error 100) or age-restricted/embed-blocked (101/150 via\n          // proxy) may skip. Retry the same video instead.\n          let state = null;\n          try { state = youtubePlayerRef.current?.getPlayerState(); } catch (e) {}\n          if (state === 1 || state === 3) return; // playing or buffering\n          if (transientRetry < 3) {\n            transientRetry += 1;\n            console.log(`Slow start, retrying same video (${transientRetry}/3)`);\n            if (youtubePlayerRef.current) {\n              try { youtubePlayerRef.current.destroy(); } catch (e) {}\n              youtubePlayerRef.current = null;\n            }\n            createPlayer('https://www.youtube-nocookie.com');\n          } else {\n            console.log('Still not started, staying on video (no skip)');\n          }\n        }, 10000);"), ("              playbackCheckTimeout = setTimeout(() => {\n                try {\n                  const state = youtubePlayerRef.current?.getPlayerState();\n                  if (state === -1 || state === 5) {\n                    console.log('Video not playing after 12s, trying proxy...');\n                    tryProxyFallback();\n                  }\n                } catch (e) {}\n              }, 12000);", "              playbackCheckTimeout = setTimeout(() => {\n                try {\n                  const state = youtubePlayerRef.current?.getPlayerState();\n                  if ((state === -1 || state === 5) && transientRetry < 3) {\n                    transientRetry += 1;\n                    console.log(`Not playing after 12s, retrying same video (${transientRetry}/3)`);\n                    if (youtubePlayerRef.current) {\n                      try { youtubePlayerRef.current.destroy(); } catch (e) {}\n                      youtubePlayerRef.current = null;\n                    }\n                    createPlayer('https://www.youtube-nocookie.com');\n                  }\n                } catch (e) {}\n              }, 12000);"), ("                onError={(e) => {\n                  console.error('Video error:', e.target.error, 'src:', e.target.src);\n                  skipToNextVideo();\n                }}", "                onError={async (e) => {\n                  const el = e.target;\n                  console.error('Video error:', el.error, 'src:', el.src);\n                  // Only skip if the file is actually gone (erased).\n                  try {\n                    const head = await fetch(el.src.split('#')[0], { method: 'HEAD' });\n                    if (head.status === 404) {\n                      console.log('Uploaded file gone, skipping');\n                      skipToNextVideo();\n                      return;\n                    }\n                  } catch (err) { /* network hiccup: retry below */ }\n                  const tries = parseInt(el.dataset.retryCount || '0', 10);\n                  if (tries < 3) {\n                    el.dataset.retryCount = String(tries + 1);\n                    console.log(`Retrying same uploaded video (${tries + 1}/3)`);\n                    setTimeout(() => { try { el.load(); el.play().catch(() => {}); } catch (err) {} }, 1500);\n                  } else {\n                    console.log('Uploaded video still failing, staying (no skip)');\n                  }\n                }}"), ('      return;\n    }\n\n    let cancelled = false;\n    let handle;\n    setVimeoLoading(true);', '      return;\n    }\n\n    let cancelled = false;\n    let handle;\n    let vimeoRetry = 0;\n    setVimeoLoading(true);'), ("        player.on('error', (err) => {\n          console.error('Vimeo error:', err);\n          if (!cancelled) {\n            setVimeoLoading(false);\n            skipToNextVideoRef.current?.();\n          }\n        });", "        player.on('error', (err) => {\n          console.error('Vimeo error:', err);\n          if (cancelled) return;\n          if (vimeoRetry < 2) {\n            vimeoRetry += 1;\n            console.log(`Retrying same Vimeo video (${vimeoRetry}/2)`);\n            setTimeout(() => { if (!cancelled) attach(); }, 1500);\n          } else {\n            setVimeoLoading(false);\n            skipToNextVideoRef.current?.();\n          }\n        });")]


def main():
    if not os.path.exists(TARGET):
        print(f"MISSING_FILE:{TARGET}")
        print("NO_SKIP_FAILED")
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        text = f.read()
    if "transientRetry" in text:
        print("[skip] no-skip fix already present")
        print("NO_SKIP_OK")
        return 0
    for i, (old, new) in enumerate(EDITS, 1):
        count = text.count(old)
        if count != 1:
            print(f"[missing] edit {i} anchor found {count}x, not applying anything")
            print("NO_SKIP_FAILED")
            return 1
    for i, (old, new) in enumerate(EDITS, 1):
        text = text.replace(old, new)
        print(f"[ok] edit {i} applied")
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(text)
    print("NO_SKIP_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
