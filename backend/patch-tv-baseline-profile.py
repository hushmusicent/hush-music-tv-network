#!/usr/bin/env python3
"""Baseline H.264 profile fix for Hush Music TV Network backend (backend/server.py).

Problem: every upload is encoded (or remuxed) to H.264 with NO profile
constraint, so x264 auto-selects High profile. The 2016 Fire TV Stick
2nd gen cannot decode High profile -> black video with audio playing.
(The Oct-14 CFR fix addressed frame rate, not profile, so even NEW uploads
can show black on that Stick.)

Fix:
  1. All three libx264 encode commands in backend/server.py get
     '-profile:v baseline' + '-pix_fmt yuv420p' (universally decodable,
     including the 2016 Stick).
  2. The remux fast-path in convert_to_mp4() now probes the stream profile
     and only remuxes when it is already baseline/constrained-baseline/main.
     High-profile H.264 and HEVC now fall through to the re-encode branch
     instead of passing the problem through untouched.
  3. Same profile flag added to backend/fix_cfr_library.py so any future
     library re-encode runs also come out Baseline.

Usage (Emergent patch flow, run from the repo root):
    curl -sL "<RAW_GITHUB_URL>" -o tv-baseline-profile-patch.py && python3 tv-baseline-profile-patch.py
    python3 -c "import ast; ast.parse(open('backend/server.py').read()); print('syntax OK')"

Then hit Deploy in Emergent. Only NEW uploads get Baseline encoding --
re-upload any videos that show black on the Stick afterwards.

Idempotent: safe to run twice (each edit checks for its own marker first).
"""
import sys

SERVER = "backend/server.py"
LIB = "backend/fix_cfr_library.py"

APPLIED = 0
SKIPPED = 0


def replace_once(path, src, old, new, label, marker=None):
    """Replace exactly one occurrence; abort safely if the anchor is missing
    or ambiguous (never half-apply). `marker`, when given, is the string
    whose presence means the edit is already applied (defaults to the
    first 50 chars of `new`)."""
    global APPLIED, SKIPPED
    if (marker or new.strip()[:50]) in src:
        print(f"[skip] {label}: already applied")
        SKIPPED += 1
        return src
    count = src.count(old)
    if count != 1:
        print(f"[FAIL] {label}: anchor found {count}x (expected 1). Aborting.")
        sys.exit(1)
    print(f"[ok] {label}")
    APPLIED += 1
    return src.replace(old, new, 1)


def replace_all(path, src, old, new, label, expect):
    """Replace every occurrence; abort safely unless exactly `expect` found."""
    global APPLIED, SKIPPED
    if new.strip()[:50] in src:
        print(f"[skip] {label}: already applied")
        SKIPPED += 1
        return src
    count = src.count(old)
    if count != expect:
        print(f"[FAIL] {label}: anchor found {count}x (expected {expect}). Aborting.")
        sys.exit(1)
    print(f"[ok] {label}: {count} occurrence(s)")
    APPLIED += count
    return src.replace(old, new)


def main():
    with open(SERVER) as f:
        srv = f.read()

    # ------------------------------------------------------------------
    # 1. Probe the video profile too (convert_to_mp4, upload path).
    # ------------------------------------------------------------------
    old_probe = "'-show_entries', 'stream=codec_name', '-of', 'csv=p=0', input_path],"
    new_probe = "'-show_entries', 'stream=codec_name,profile', '-of', 'csv=p=0', input_path],"
    srv = replace_once(SERVER, srv, old_probe, new_probe,
                       "ffprobe fetches profile (upload path)")

    old_parse = """            video_codec = probe.stdout.strip().lower()
            logger.info(f"Input video codec: {video_codec}")"""
    new_parse = """            _fields = probe.stdout.strip().split(',')
            video_codec = _fields[0].strip().lower() if _fields else ''
            video_profile = _fields[1].strip().lower() if len(_fields) > 1 else ''
            logger.info(f"Input video codec: {video_codec} profile: {video_profile or 'unknown'}")"""
    srv = replace_once(SERVER, srv, old_parse, new_parse,
                       "parse codec + profile (upload path)")

    # ------------------------------------------------------------------
    # 2. Remux only when the stream is already Stick-decodable; otherwise
    #    fall through to the re-encode branch (which now forces Baseline).
    # ------------------------------------------------------------------
    old_remux = """        # If already H.264, just remux with faststart
        if video_codec in ('h264', 'hevc', 'h265'):"""
    new_remux = """        # Remux only if already Stick-decodable H.264 (Baseline/Main profile).
        # High-profile H.264 and HEVC fall through to re-encode below: the
        # 2016 Fire TV Stick 2nd gen shows black video on anything else.
        if video_codec == 'h264' and video_profile in ('baseline', 'constrained baseline', 'main'):"""
    srv = replace_once(SERVER, srv, old_remux, new_remux,
                       "remux fast-path requires Baseline/Main profile")

    # ------------------------------------------------------------------
    # 3. Force Baseline profile on every libx264 encode in server.py.
    #    Anchors are the short '-c:v', 'libx264', prefix so they survive
    #    any extra args the CFR patch added later in each command.
    # ------------------------------------------------------------------
    srv = replace_all(
        SERVER, srv,
        "'-c:v', 'libx264',",
        "'-c:v', 'libx264', '-profile:v', 'baseline', '-pix_fmt', 'yuv420p',",
        "Baseline profile on upload encode (single-quote style)", expect=1)

    srv = replace_all(
        SERVER, srv,
        '"-c:v", "libx264",',
        '"-c:v", "libx264", "-profile:v", "baseline", "-pix_fmt", "yuv420p",',
        "Baseline profile on admin re-encode commands (double-quote style)", expect=2)

    with open(SERVER, "w") as f:
        f.write(srv)

    # ------------------------------------------------------------------
    # 4. Same flag for the library re-encode script's command.
    # ------------------------------------------------------------------
    with open(LIB) as f:
        lib = f.read()
    lib = replace_once(
        LIB, lib,
        "'-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22',",
        "'-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-profile:v', 'baseline',",
        "Baseline profile on library re-encode script",
        marker="'-profile:v', 'baseline'")
    with open(LIB, "w") as f:
        f.write(lib)

    print(f"\nDone: {APPLIED} edit(s) applied, {SKIPPED} skipped.")
    if APPLIED:
        print("BASELINE_PROFILE_OK")


if __name__ == "__main__":
    main()
