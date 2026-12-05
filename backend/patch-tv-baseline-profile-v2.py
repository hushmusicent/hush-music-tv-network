#!/usr/bin/env python3
"""Baseline H.264 profile fix v2 for Hush Music TV Network backend.

Problem: on the Insignia Fire TV the site plays sound but the screen
stays black on every channel. The TV browser decodes video in
software and cannot paint High-profile H.264, so no frame ever
paints. Two causes in backend/server.py (current main, after the
Dec 5 push from Emergent):
  1. convert_to_mp4() remuxes ANY H.264/HEVC file untouched ('-c copy')
     with no profile check, so High-profile uploads pass through.
  2. The re-encode branch EXPLICITLY forces '-profile:v high'.
  The other re-encode commands (R2 paths, fix_cfr_library.py) set no
  profile, so x264 auto-selects High for 1080p.

Fix (v2, anchored to the pushed code):
  1. The upload probe also fetches the stream profile.
  2. The profile is parsed next to the codec.
  3. The remux fast-path only fires for H.264 Baseline /
     Constrained Baseline / Main. High-profile and HEVC fall through
     to the re-encode branch.
  4. The convert_to_mp4 re-encode replaces 'high' with 'baseline'
     (+ yuv420p). The R2 re-encodes and the library re-encode get
     baseline + yuv420p added.
Only NEW uploads get Baseline encoding -- re-upload any videos that
show black afterwards.

Idempotent: safe to run twice (each edit checks for its own marker
first). Writes nothing unless every edit applies.
Run from the repo root /app, then Deploy.
Prints BASELINE_PROFILE_V2_OK at the end.
"""
import sys

SERVER = "backend/server.py"
LIB = "backend/fix_cfr_library.py"


def fail(label, count, expect):
    print(f"[FAIL] {label}: anchor found {count}x (expected {expect}). Aborting.")
    sys.exit(1)


def edit_once(text, old, new, label, already):
    if already in text:
        print(f"[skip] {label}: already applied")
        return text, False
    count = text.count(old)
    if count != 1:
        fail(label, count, 1)
    print(f"[ok] {label}")
    return text.replace(old, new, 1), True


def edit_all(text, old, new, label, expect, already):
    # NOTE: new starts with old, so count(old) stays == expect even after
    # the edit is applied. Only count(new) tells whether it is done.
    if text.count(new) == expect:
        print(f"[skip] {label}: already applied")
        return text, False
    count = text.count(old)
    if count != expect or text.count(new) != 0:
        fail(label, count, expect)
    print(f"[ok] {label}: {count} occurrence(s)")
    return text.replace(old, new), True


def main():
    try:
        with open(SERVER) as f:
            srv = f.read()
    except FileNotFoundError:
        print("MISSING_FILE:" + SERVER)
        return
    try:
        with open(LIB) as f:
            lib = f.read()
    except FileNotFoundError:
        print("MISSING_FILE:" + LIB)
        return

    applied = 0

    # 1. Upload probe also fetches the stream profile.
    srv, did = edit_once(
        srv,
        "'-show_entries', 'stream=codec_name', '-of', 'csv=p=0', input_path],",
        "'-show_entries', 'stream=codec_name,profile', '-of', 'csv=p=0', input_path],",
        "ffprobe fetches profile (upload path)",
        "stream=codec_name,profile",
    )
    applied += did

    # 2. Parse the profile next to the codec.
    srv, did = edit_once(
        srv,
        "            video_codec = probe.stdout.strip().lower()\n"
        "            logger.info(f\"Input video codec: {video_codec}\")",
        "            _probe_parts = probe.stdout.strip().lower().split(\",\")\n"
        "            video_codec = _probe_parts[0].strip() if _probe_parts else \"\"\n"
        "            video_profile = _probe_parts[1].strip() if len(_probe_parts) > 1 else \"\"\n"
        "            logger.info(f\"Input video codec: {video_codec} profile: {video_profile}\")",
        "parse codec + profile (upload path)",
        "video_profile = _probe_parts[1]",
    )
    applied += did

    # 3. Remux fast-path only for Baseline / Constrained Baseline / Main.
    srv, did = edit_once(
        srv,
        "        if video_codec in ('h264', 'hevc', 'h265') and not needs_reencode:\n"
        "            logger.info(\"Video is H.264/HEVC - remuxing with faststart\")",
        "        if video_codec == 'h264' and video_profile in ('baseline', 'constrained baseline', 'main') and not needs_reencode:\n"
        "            logger.info(\"Video is H.264 Baseline/Main - remuxing with faststart\")",
        "remux fast-path requires Baseline/Main profile",
        "video_profile in ('baseline'",
    )
    applied += did

    # 4. convert_to_mp4 re-encode: High -> Baseline (+ yuv420p).
    srv, did = edit_once(
        srv,
        "'-profile:v', 'high', '-level', '4.0',",
        "'-profile:v', 'baseline', '-pix_fmt', 'yuv420p', '-level', '4.0',",
        "Baseline profile on convert re-encode",
        "'-profile:v', 'baseline', '-pix_fmt', 'yuv420p', '-level', '4.0',",
    )
    applied += did

    # 5. R2 re-encode commands (2x, double-quote style).
    srv, did = edit_all(
        srv,
        '"-c:v", "libx264", "-preset", "fast", "-crf", "23",',
        '"-c:v", "libx264", "-preset", "fast", "-crf", "23", "-profile:v", "baseline", "-pix_fmt", "yuv420p",',
        "Baseline profile on R2 re-encodes",
        2,
        '"-profile:v", "baseline", "-pix_fmt", "yuv420p",',
    )
    applied += did

    # 6. Library re-encode script.
    lib, did = edit_once(
        lib,
        "'-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22',",
        "'-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-profile:v', 'baseline',",
        "Baseline profile on library re-encode script",
        "'-profile:v', 'baseline',",
    )
    applied += did

    with open(SERVER, "w") as f:
        f.write(srv)
    with open(LIB, "w") as f:
        f.write(lib)
    print(f"\nDone: {applied} edit(s) applied.")
    print("BASELINE_PROFILE_V2_OK")


if __name__ == "__main__":
    main()
