#!/usr/bin/env python3
"""Re-encode the commercial library to Baseline profile.

Commercial MP4s are H.264 High profile; TV browsers cannot decode
them, so breaks error and skip. This adds a background sweep at
backend startup: probe each MP4 commercial, re-encode the High /
oversized ones to Baseline yuv420p max-720p, upload back to the
same R2 key (URLs unchanged), mark baseline_fixed. Sequential,
gentle on the small container. Runs in production, so it fixes the
live library. Idempotent. Marker: COMMERCIAL_BASELINE_OK
"""
import os
import sys

TARGET = os.path.join("backend", "server.py")
EDITS = [('@app.on_event("startup")\nasync def _kickoff_background_warmup():', '\nasync def _commercial_baseline_sweep():\n    """Re-encode MP4 commercials to Baseline profile in the background.\n\n    The commercial library was uploaded in H.264 High profile, which\n    TV browsers / weak sticks cannot decode (error -> break skipped).\n    On startup, walk MP4 commercials not yet marked baseline_fixed,\n    probe each, and re-encode the ones that need it (Baseline,\n    yuv420p, max 720p) back to the SAME R2 key so URLs never change.\n    Sequential and gentle: one at a time with a breather between.\n    """\n    try:\n        await asyncio.sleep(15)\n        from r2_service import get_r2_client, R2_BUCKET_NAME, is_r2_configured\n        if not is_r2_configured():\n            logger.info("[commercial-baseline] R2 not configured; skip")\n            return\n        query = {\n            "url": {"$exists": True, "$ne": None},\n            "youtube_id": {"$in": [None, ""]},\n            "vimeo_id": {"$in": [None, ""]},\n            "baseline_fixed": {"$ne": True},\n        }\n        # youtube_id/vimeo_id keys may not exist at all on MP4 docs;\n        # $in [None, ""] matches missing fields too.\n        docs = await db.commercials.find(query, {"_id": 0}).to_list(None)\n        docs = [d for d in docs if d.get("url") and ".mp4" in d["url"]]\n        if not docs:\n            logger.info("[commercial-baseline] nothing to do")\n            return\n        logger.info(f"[commercial-baseline] checking {len(docs)} commercials")\n        fixed = 0\n        for doc in docs:\n            try:\n                url = doc["url"]\n                # Probe profile/height straight from the R2 URL.\n                probe = await asyncio.create_subprocess_exec(\n                    "ffprobe", "-v", "error", "-select_streams", "v:0",\n                    "-show_entries", "stream=profile,height",\n                    "-of", "csv=p=0", url,\n                    stdout=asyncio.subprocess.PIPE,\n                    stderr=asyncio.subprocess.DEVNULL,\n                )\n                out, _ = await asyncio.wait_for(probe.communicate(), timeout=60)\n                parts = out.decode(errors="ignore").strip().split(",")\n                profile = parts[0].strip() if parts else ""\n                height = int(parts[1]) if len(parts) > 1 and parts[1].strip().isdigit() else 0\n                if profile in ("Baseline", "Constrained Baseline", "Main") and 0 < height <= 720:\n                    await db.commercials.update_one(\n                        {"id": doc["id"]}, {"$set": {"baseline_fixed": True}}\n                    )\n                    continue\n                # Needs re-encode: download, convert, upload to same key.\n                r2_key = url.split(".r2.dev/", 1)[-1] if ".r2.dev/" in url else None\n                if not r2_key:\n                    logger.warning(f"[commercial-baseline] cannot derive R2 key: {url}")\n                    continue\n                with tempfile.TemporaryDirectory() as work:\n                    local_in = os.path.join(work, "in.mp4")\n                    local_out = os.path.join(work, "out.mp4")\n                    dl = await asyncio.create_subprocess_exec(\n                        "curl", "-sSfL", "-o", local_in, url,\n                        stdout=asyncio.subprocess.DEVNULL,\n                        stderr=asyncio.subprocess.PIPE,\n                    )\n                    await asyncio.wait_for(dl.communicate(), timeout=300)\n                    if dl.returncode != 0:\n                        logger.warning(f"[commercial-baseline] download failed {doc[\'id\']}")\n                        continue\n                    ff = await asyncio.create_subprocess_exec(\n                        "ffmpeg", "-y", "-i", local_in,\n                        "-vf", "scale=w=\'min(1280,iw)\':h=\'min(720,ih)\':force_original_aspect_ratio=decrease,scale=trunc(iw/2)*2:trunc(ih/2)*2",\n                        "-c:v", "libx264", "-profile:v", "baseline", "-level", "3.1",\n                        "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-crf", "24",\n                        "-c:a", "aac", "-b:a", "128k", "-ar", "48000",\n                        "-movflags", "+faststart", local_out,\n                        stdout=asyncio.subprocess.DEVNULL,\n                        stderr=asyncio.subprocess.PIPE,\n                    )\n                    _, ferr = await asyncio.wait_for(ff.communicate(), timeout=900)\n                    if ff.returncode != 0:\n                        logger.warning(\n                            f"[commercial-baseline] ffmpeg failed {doc[\'id\']}: {ferr[-160:]!r}"\n                        )\n                        continue\n                    r2 = get_r2_client()\n                    with open(local_out, "rb") as fh:\n                        r2.upload_fileobj(\n                            fh, R2_BUCKET_NAME, r2_key,\n                            ExtraArgs={\n                                "ContentType": "video/mp4",\n                                "CacheControl": "public, max-age=3600",\n                            },\n                        )\n                    new_size = os.path.getsize(local_out)\n                await db.commercials.update_one(\n                    {"id": doc["id"]},\n                    {"$set": {"baseline_fixed": True, "size": new_size}},\n                )\n                fixed += 1\n                logger.info(\n                    f"[commercial-baseline] re-encoded {doc[\'id\']} "\n                    f"({profile or \'?\'}, {height}p -> baseline 720p max) [{fixed}]"\n                )\n            except Exception as e:\n                logger.warning(f"[commercial-baseline] {doc.get(\'id\')} skipped: {e}")\n            await asyncio.sleep(2)  # breather so serving keeps priority\n        logger.info(f"[commercial-baseline] sweep done, re-encoded {fixed}")\n    except Exception as e:\n        logger.warning(f"[commercial-baseline] sweep error (non-fatal): {e}")\n\n\n@app.on_event("startup")\nasync def _kickoff_background_warmup():'), ('        asyncio.create_task(_nightly_schedule_prewarm())', '        asyncio.create_task(_nightly_schedule_prewarm())\n        asyncio.create_task(_commercial_baseline_sweep())')]


def main():
    if not os.path.exists(TARGET):
        print(f"MISSING_FILE:{TARGET}")
        print("COMMERCIAL_BASELINE_FAILED")
        return 1
    with open(TARGET, "r", encoding="utf-8") as f:
        text = f.read()
    if "_commercial_baseline_sweep" in text:
        print("[skip] commercial baseline sweep already present")
        print("COMMERCIAL_BASELINE_OK")
        return 0
    for i, (old, new) in enumerate(EDITS, 1):
        count = text.count(old)
        if count != 1:
            print(f"[missing] edit {i} anchor found {count}x, not applying anything")
            print("COMMERCIAL_BASELINE_FAILED")
            return 1
    for i, (old, new) in enumerate(EDITS, 1):
        text = text.replace(old, new)
        print(f"[ok] edit {i} applied")
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(text)
    print("COMMERCIAL_BASELINE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
