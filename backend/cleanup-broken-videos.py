#!/usr/bin/env python3
"""Erase broken videos from Hush Music TV channels (checked 2026-12-17).

Removes 110 dead YouTube videos (deleted/private, verified via oEmbed +
thumbnail) and 27 uploads whose files are missing (404), from every
channel that contains them. Writes a backup of everything removed to
backend/cleanup-backup-2026-12-17.json, logs each removal to the
deleted_videos collection (same as the admin delete endpoint), and
purges today/future saved schedules for affected channels so they
regenerate without the broken videos.

No Deploy needed: this writes straight to MongoDB and the running
backend reads channels/schedules from the database.
Idempotent: re-running finds nothing left and deletes 0.
Run from the project root:  python3 backend/cleanup-broken-videos.py
"""
import json
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

BROKEN_YOUTUBE_IDS = ['-L7P0sXR6QI', '0CM61kA3UF0', '0Dc36h7Nm64', '0EUNmYXJoZc', '0fLlwxIahcM', '13YPkRU1EIQ', '1_LiI9YM8aw', '1j-IclnkJ28', '27Tmhx4Mx88', '2VuHzxN6Iys', '2WrCwSQGnv4', '2qC2YoTt1Xg', '55CG5mH03q8', '5MkuyRKaJHo', '5VarztpxFnE', '6Q_S6m-1soY', '7UcYnA38sx4', '7x5jfsZLDVo', '9xt3fr_lxnY', 'AMP1a86cgeQ', 'AXxdnjTJbFk', 'B1CmAJQvkRc', 'BUoLUd-25iE', 'DauWtzNhCMY', 'EXiZKtB1h8c', 'F20um2SgEjI', 'F5pd6KRtmnM', 'FVNsvjrkH4M', 'FxEst7IMH6k', 'FxVdmDO695o', 'HauZVtAXT3U', 'Hue6Vu3EF9s', 'JnFpXkceEXM', 'KDc3vOnywtI', 'MRDpe4qFA7Q', 'MktwhcbptVc', 'Mvu86PIO0Mg', 'N5ds3aI0QZw', 'NZ9r0mJ1tJc', 'ON_3XqRy4Sk', 'ONsSKvT3mQg', 'OWtPzWPGSLc', 'PMDQ82w1pAE', 'PV3lbwDVARw', 'RVUn-kqTv_4', 'RWs1Hm4JPG8', 'S5S9MdQLE6c', 'SFt0UqK62NY', 'T3fzYpjjWgI', 'Ty-oO_bdhyY', 'UBOf8DMfxTk', 'UXSj3ONEJ5k', 'VD2nm0x8yyU', 'W39UjZbqfQo', 'WG4JEdL0sos', 'WY8WJYKFHO4', 'Wn5Qpooe1fs', 'XcQKx93cIik', 'XcgX0_gw52o', 'XeRgIfdhmII', 'YKSCeXSwVRs', 'Z8ponbfjKlI', 'ZdggXmNI6js', 'Zwhsq1zuAXQ', '_J-s9OsrGRs', '_cqhGoUrbI0', '_kpwW4Y7yCA', 'a-igdIRE2V4', 'bKIPePnHAVU', 'bg_rYuS8bwA', 'bkn0jF2HHX0', 'byPQodOws_E', 'dNcueuW3PPI', 'dzQtQt31LLY', 'eEFtu0hnoic', 'eI-imVQM3JE', 'eXSVWR4nEkk', 'gJkGpNYe3a0', 'gWEk2tbvLaQ', 'gXUyDDVYjYA', 'hQlWEAeBqGw', 'jbGukjeXuIc', 'kwk-8HrYZaA', 'l34roJTpBrA', 'lWcm26YWbDo', 'leEKHvCg7HE', 'mE38FgkNeSU', 'mpZbiyAeGNc', 'nE782y0abFQ', 'nN0SROalJRg', 'n_ikdxZVXMU', 'njhtw6JVLZA', 'oEsgfNvG8cY', 'ovkigl_zwJY', 'piJMRpNf_wE', 'qKcn3Fkvdfg', 'qZ5Oqs7m_dw', 'rWI12Kvct2I', 't1M6jTbpUTM', 't9o8e8pkI9s', 'tSdMYvVn_uI', 'tqjaxGBACTc', 'u4gVlkWEveg', 'uR0LjUuV4HA', 'uSTQNb5XCOA', 'vbSCE24roMA', 'y1y8sn3FbFU', 'zcJmAH9b0Sg', 'zefVgr_RtP0', 'zxufPoGir0c']

BROKEN_VIDEO_URLS = ['/api/videos/02ddb72c-86b9-46d7-93b5-74fda6ce2e77.mp4', '/api/videos/075df8a5-2b89-464e-81ba-1a69ce3152a7.mp4', '/api/videos/11c9e3d0-dc3f-4f78-b12e-950e707ebae6.mp4', '/api/videos/1680a5af-ed71-4e51-bc65-cdf639036da4.mp4', '/api/videos/20f9f6d5-6a39-4d07-8cc0-31b49a18512d.mp4', '/api/videos/27cb254b-ce46-4b49-9974-9b4ea7cccaa5.mp4', '/api/videos/2e4f3de7-3ee8-4364-bdb0-d809e147f171.mp4', '/api/videos/40426ebc-b55f-48b2-a8dc-92972f6f7b40.mp4', '/api/videos/43e0a388-78cb-4c8d-8fa2-a5c362b6ca47.mp4', '/api/videos/4e927815-0da5-4983-bda6-f25a9aa4c300.mp4', '/api/videos/4eec15cf-3a98-4668-8b3b-c7e54d55cd63.mp4', '/api/videos/5142ff9c-06dd-468d-aaea-3df22b72b70a.mp4', '/api/videos/53b4811b-8883-4755-a3fe-56e29a8224db.mp4', '/api/videos/54e68902-4d68-4ebf-981c-06b35a2e8845.mp4', '/api/videos/5cdac644-126d-4d89-811f-41e62462f4b5.mp4', '/api/videos/89c4fa65-dca2-47f6-a0d6-dbec2f1adaeb.mp4', '/api/videos/9847a199-7e99-46d0-8e4f-d4f4a3ed9422.mp4', '/api/videos/adb5ec28-ab6c-4a82-87c9-59625a771aca.mp4', '/api/videos/b54f2fe0-4fcf-4517-b090-1f35846ff291.mp4', '/api/videos/c66f48f4-32f5-4256-946f-a3971b05ca9d.mp4', '/api/videos/db6c2bfa-4df5-4793-ab55-2076716c109c.mp4', '/api/videos/e870177b-74f9-47dd-b7e2-856874c967fd.mp4', '/api/videos/ed147a01-0906-4552-81e3-b919ddccb7a1.mp4', '/api/videos/f7006263-28bb-4df3-af6e-c9eeb9836a13.mp4', '/api/videos/f8cb8d34-7e28-4664-9c3d-4b06ccdd2411.mp4', '/api/videos/fb44275d-075a-46d0-9778-6267e15f711e.mp4', 'https://pub-49c62121e99b4925aa056a6df47d707e.r2.dev/videos/a647a1bc-645f-4e9a-af48-76eae0595074.mp4']

BACKUP_PATH = os.path.join("backend", "cleanup-backup-2026-12-17.json")


def load_env():
    env = dict(os.environ)
    for path in (os.path.join("backend", ".env"), ".env"):
        if os.path.exists(path):
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, _, val = line.partition("=")
                        env.setdefault(k.strip(), val.strip().strip('"').strip("'"))
    return env


def main():
    env = load_env()
    mongo_url = env.get("MONGO_URL")
    db_name = env.get("DB_NAME")
    if not mongo_url or not db_name:
        print("MISSING_ENV: MONGO_URL / DB_NAME not found")
        print("TV_CLEANUP_FAILED")
        return 1

    from pymongo import MongoClient
    db = MongoClient(mongo_url)[db_name]

    yt_set = set(BROKEN_YOUTUBE_IDS)
    up_set = set(BROKEN_VIDEO_URLS)

    # Find everything that will be removed (for backup + log).
    removed = []
    affected_channel_ids = set()
    for channel in db.channels.find({}, {"_id": 0, "id": 1, "name": 1, "videos": 1}):
        for video in channel.get("videos") or []:
            if video.get("youtube_id") in yt_set or video.get("video_url") in up_set:
                removed.append({
                    "channel_id": channel.get("id"),
                    "channel_name": channel.get("name"),
                    "video": video,
                })
                affected_channel_ids.add(channel.get("id"))

    print(f"Found {len(removed)} broken video slots in {len(affected_channel_ids)} channels")
    if not removed:
        print("Nothing to delete.")
        print("TV_CLEANUP_OK")
        return 0

    with open(BACKUP_PATH, "w") as f:
        json.dump(removed, f, indent=1, default=str)
    print(f"Backup written: {BACKUP_PATH}")

    now = datetime.now(timezone.utc).isoformat()
    db.deleted_videos.insert_many([{
        "youtube_id": r["video"].get("youtube_id"),
        "video_url": r["video"].get("video_url"),
        "channel_id": r["channel_id"],
        "title": r["video"].get("title", "Unknown"),
        "deleted_at": now,
        "reason": "broken_cleanup_2026-12-17",
    } for r in removed])

    res_yt = db.channels.update_many(
        {"videos.youtube_id": {"$in": BROKEN_YOUTUBE_IDS}},
        {"$pull": {"videos": {"youtube_id": {"$in": BROKEN_YOUTUBE_IDS}}}},
    )
    res_up = db.channels.update_many(
        {"videos.video_url": {"$in": BROKEN_VIDEO_URLS}},
        {"$pull": {"videos": {"video_url": {"$in": BROKEN_VIDEO_URLS}}}},
    )
    print(f"Channels updated: youtube {res_yt.modified_count}, uploads {res_up.modified_count}")

    today_eastern = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    res_sched = db.schedules.delete_many({
        "channel_id": {"$in": list(affected_channel_ids)},
        "schedule_date": {"$gte": today_eastern},
    })
    print(f"Saved schedules purged (regenerate clean): {res_sched.deleted_count}")

    print(f"Erased {len(removed)} broken videos.")
    print("TV_CLEANUP_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
