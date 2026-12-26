"""
Daily life-lesson video factory.

  python main.py                 # make + post today's videos (needs keys in env)
  python main.py --demo          # render the sample scripts (no AI, no posting)
  python main.py --no-upload     # make videos, don't post
  python main.py --only 1        # just the first item of today's plan
  python main.py --only -1       # just one Short
  python main.py --now           # post right away (ignore posting_times_ist)
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import traceback
import zlib

import yaml

from life import script as S
from life import topics as T
from life import cast as CASTMOD
from life.render import render, thumbnail, plan
from life.thumb_v import thumbnail_vertical
from life.thumbs import thumbnail_wide, thumbnail_tall
from life.voice import synthesize

ROOT = os.path.dirname(os.path.abspath(__file__))
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
HIST = os.path.join(ROOT, "data", "life_history.json")


def load_hist():
    try:
        return json.load(open(HIST))
    except Exception:
        return []


def save_hist(h):
    os.makedirs(os.path.dirname(HIST), exist_ok=True)
    json.dump(h[-1000:], open(HIST, "w"), ensure_ascii=False, indent=1)


def publish_time(today, hhmm):
    h, m = map(int, hhmm.split(":"))
    t = dt.datetime(today.year, today.month, today.day, h, m, tzinfo=IST)
    if t < dt.datetime.now(IST) + dt.timedelta(minutes=20):
        return None
    return t.astimezone(dt.timezone.utc)


def next_time(hhmm):
    """Next time this clock time comes round (India time), at least 20 min from now. Used for US-evening YouTube posts."""
    h, m = map(int, hhmm.split(":"))
    now = dt.datetime.now(IST)
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if t < now + dt.timedelta(minutes=20):
        t += dt.timedelta(days=1)
    return t.astimezone(dt.timezone.utc)


def seconds_of(ep, cfg, workdir):
    voices = synthesize([b["say"] for b in ep["beats"]], cfg["voice"], os.path.join(workdir, "..", "voice_cache"))
    return plan(ep["beats"], voices, False, "x")[1]


BASE_TAGS = ["#psychology", "#selfimprovement", "#mindset", "#lifelessons", "#motivation",
             "#selfhelp", "#humanlessons"]


def _hashtag(t):
    t = re.sub(r"[^0-9A-Za-z_]", "", str(t))
    return "#" + t.lower() if len(t) >= 3 else None


def hashtags_for(ep, short):
    """10-12 clean hashtags: #shorts first for Shorts, then the video's own, then the channel's."""
    desc = ep.get("description", "")
    found = list(ep.get("hashtags") or []) + re.findall(r"#\w+", desc)
    out = ["#shorts"] if short else []
    for t in found + BASE_TAGS:
        h = _hashtag(t)
        if h and h not in out:
            out.append(h)
    return out[:12]


def meta_for(ep, short):
    tags = [t.strip("# ") for t in ep.get("tags", []) if t][:15]
    desc = re.sub(r"(?:\s*#\w+)+\s*$", "", ep.get("description", "").strip()).strip()   # move loose hashtags to the end line
    footer = ("\U0001F449 One small fix for your life, explained by a stick figure. "
              "Subscribe so you don't miss the next one.")
    desc = desc + "\n\n" + footer + "\n\n" + " ".join(hashtags_for(ep, short))
    return {"youtube_title": ep.get("youtube_title", ep["title"]), "fb_title": ep["title"],
            "description_full": desc, "tags": tags}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--only", type=int, default=0)
    ap.add_argument("--now", action="store_true")
    a = ap.parse_args()

    cfg = yaml.safe_load(open(os.path.join(ROOT, "config.yaml")))
    hist = load_hist()
    today = dt.datetime.now(IST).date()
    times = cfg.get("posting_times_ist", ["18:00", "13:00", "20:30"])
    yt_times = cfg.get("youtube_times_ist") or times
    jobs = [("long", i) for i in range(cfg.get("long_videos_per_day", 1))] + \
           [("short", i) for i in range(cfg.get("shorts_per_day", 2))]
    if a.only > 0:
        jobs = jobs[:a.only]
    elif a.only < 0:                      # e.g. --only -1 -> just one Short (re-post a failed one)
        jobs = [("short", i) for i in range(-a.only)]
    used = [h.get("topic", "") for h in hist]
    long_topics = T.pick(T.LONG, used, cfg.get("long_videos_per_day", 1), seed=str(today))
    short_topics = T.pick(T.SHORT, used, cfg.get("shorts_per_day", 2), seed=str(today) + "s")
    out_root = os.path.join(ROOT, "output", str(today))
    failures = 0
    yt_done = 0
    yt_max = cfg["youtube"].get("max_per_day", 6)

    for n, (kind, i) in enumerate(jobs):
        when = None if a.now else publish_time(today, times[n % len(times)])
        yt_when = None if a.now else next_time(yt_times[n % len(yt_times)])
        topic = long_topics[i % len(long_topics)] if kind == "long" else short_topics[i % len(short_topics)]
        name = f"{n + 1}_{kind}"
        wd = os.path.join(out_root, name)
        os.makedirs(wd, exist_ok=True)
        print(f"=== {n + 1}/{len(jobs)} [{kind}] topic: {topic}")
        try:
            if a.demo:
                ep = S.validate(json.load(open(os.path.join(ROOT, "samples",
                                f"demo_{'long' if kind == 'long' else 'short'}.json"))), short=True)
            else:
                ep = S.write_unique(kind, topic, hist, cfg)
            vertical = kind == "short"
            look = CASTMOD.restyle(zlib.crc32((ep["title"] + str(today)).encode()))
            print(f"   new look: Leo {look['leo'][0]} {look['leo'][1]}, Mia {look['mia'][1]}, Max {look['max'][1]}")
            if kind == "long" and not a.demo:
                for _ in range(2):
                    secs = seconds_of(ep, cfg, wd)
                    print(f"   length with voice: {secs:.0f}s")
                    if secs >= cfg.get("min_video_seconds", 600):
                        break
                    need = int((cfg["min_video_seconds"] - secs) / 60 * 135) + 120
                    ep = S.extend(ep, cfg, need)
            mp4 = os.path.join(wd, "video.mp4")
            secs = render(ep, cfg, wd, mp4, vertical=vertical, seed=hash(ep["title"]) % 1000,
                          max_seconds=cfg.get("short_max_seconds", 58) if vertical else None)
            thumb = os.path.join(wd, "thumbnail.jpg")
            try:
                (thumbnail_tall if vertical else thumbnail_wide)(ep, thumb)
            except Exception as e:
                print("   new thumbnail failed, using simple one:", str(e)[:200])
                try:
                    (thumbnail_vertical if vertical else thumbnail)(ep, thumb)
                except Exception as e:
                    print("   thumbnail failed:", str(e)[:200]); thumb = None
            json.dump(ep, open(os.path.join(wd, "script.json"), "w"), ensure_ascii=False, indent=1)
            meta = meta_for(ep, vertical)
            with open(os.path.join(wd, "upload_info.txt"), "w") as f:
                f.write(f"TITLE: {meta['youtube_title']}\n\nPOST AT (India time): "
                        f"{when.astimezone(IST).strftime('%Y-%m-%d %H:%M') if when else 'now'}\n"
                        f"YOUTUBE AT (India time): {yt_when.astimezone(IST).strftime('%Y-%m-%d %H:%M') if yt_when else 'now'}\n\n"
                        f"DESCRIPTION:\n{meta['description_full']}\n\nTAGS: {', '.join(meta['tags'])}\n")
            if not a.no_upload and not a.demo:
                if cfg["facebook"].get("enabled") and os.environ.get("FB_PAGE_TOKEN"):
                    try:
                        from factory import publish_facebook as FB
                        if vertical:
                            FB.upload_reel(mp4, meta["fb_title"] + "\n\n" + meta["description_full"], when, cfg, thumb)
                        else:
                            FB.upload(mp4, thumb, meta, when, cfg)
                    except Exception as e:
                        print("   Facebook failed:", str(e)[:300]); failures += 1
                if cfg["youtube"]["mode"] == "auto" and yt_done >= yt_max:
                    print(f"   YouTube skipped: daily limit of {yt_max} reached (download from GitHub to post by hand)")
                elif cfg["youtube"]["mode"] == "auto" and os.environ.get("YT_REFRESH_TOKEN"):
                    try:
                        from life import publish_youtube as YT
                        YT.upload(mp4, thumb, meta, yt_when, cfg, "en")
                        yt_done += 1
                    except Exception as e:
                        print("   YouTube failed:", str(e)[:300]); failures += 1
                else:
                    print("   YouTube manual mode: download from GitHub Artifacts (see upload_info.txt)")
            if not a.demo:
                hist.append({"date": str(today), "kind": kind, "topic": topic, "title": ep["title"]})
                save_hist(hist)
            print(f"   DONE: {mp4} ({secs:.0f}s)")
        except Exception:
            traceback.print_exc()
            failures += 1
    if failures and failures == len(jobs):
        sys.exit(1)


if __name__ == "__main__":
    main()
