"""
Views report for Facebook + YouTube: every video with its views, likes, comments and length,
grouped by kind (long video / Short) and by content style (old life-lesson vs new history).
The report goes to the GitHub job summary. No keys are printed.

  python tools/stats_report.py
"""
import os
import re
import statistics
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER = "v23.0"
HISTORY_WORDS = re.compile(r"ancient|stone age|prehistoric|cave|humans? (did|really|first|kept|told|crossed|feared)|"
                           r"\bera\b|evolv|caveman|tribe|ice age|neanderthal|survive", re.I)


def style(title):
    return "history" if HISTORY_WORDS.search(title or "") else "life-lesson"


def iso_secs(d):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return 0
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s


# ------------------------------------------------------------------ YouTube
def yt_rows():
    if not os.environ.get("YT_REFRESH_TOKEN"):
        return [], "YouTube keys missing"
    sys.path.insert(0, ROOT)
    from life.publish_youtube import _service
    yt = _service()
    ch = yt.channels().list(part="contentDetails,statistics", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    subs = ch["statistics"].get("subscriberCount", "?")
    ids, tok = [], None
    for _ in range(20):
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    rows = []
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,statistics,contentDetails,status", id=",".join(ids[i:i + 50])).execute()
        for v in r.get("items", []):
            st, sn = v.get("statistics", {}), v["snippet"]
            if v["status"].get("privacyStatus") != "public":
                continue
            secs = iso_secs(v["contentDetails"].get("duration"))
            rows.append({"site": "YouTube", "date": sn.get("publishedAt", "")[:10], "title": sn["title"][:80],
                         "kind": "Short" if secs <= 65 else "Long", "secs": secs,
                         "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
                         "comments": int(st.get("commentCount", 0))})
    return rows, f"subscribers: {subs}"


# ------------------------------------------------------------------ Facebook
def fb_token():
    page, raw = os.environ.get("FB_PAGE_ID", ""), os.environ.get("FB_PAGE_TOKEN", "").strip()
    tok = raw
    try:
        me = requests.get(f"https://graph.facebook.com/{VER}/me", params={"fields": "id", "access_token": raw}, timeout=30).json()
        if str(me.get("id")) != str(page):
            pg = requests.get(f"https://graph.facebook.com/{VER}/{page}",
                              params={"fields": "access_token", "access_token": raw}, timeout=30).json()
            tok = pg.get("access_token", raw)
    except requests.RequestException:
        pass
    return page, tok


def fb_insight(vid, tok, metrics):
    for m in metrics:
        try:
            r = requests.get(f"https://graph.facebook.com/{VER}/{vid}/video_insights",
                             params={"metric": m, "access_token": tok}, timeout=30).json()
            for d in r.get("data", []):
                vals = d.get("values") or []
                if vals and isinstance(vals[0].get("value"), (int, float)):
                    return int(vals[0]["value"])
        except requests.RequestException:
            pass
    return None


def fb_rows():
    page, tok = fb_token()
    if not page or not tok:
        return [], "Facebook keys missing"
    rows, notes, seen = [], [], set()
    try:
        fans = requests.get(f"https://graph.facebook.com/{VER}/{page}",
                            params={"fields": "followers_count,fan_count", "access_token": tok}, timeout=30).json()
        notes.append(f"followers: {fans.get('followers_count', fans.get('fan_count', '?'))}")
    except requests.RequestException:
        pass
    for edge, kind in (("video_reels", "Short"), ("videos", "Long")):
        url = f"https://graph.facebook.com/{VER}/{page}/{edge}"
        params = {"fields": "id,title,description,created_time,length,published", "limit": 100, "access_token": tok}
        for _ in range(10):
            r = requests.get(url, params=params, timeout=60).json()
            if "error" in r:
                notes.append(f"{edge}: {r['error'].get('message', '')[:120]}")
                break
            for v in r.get("data", []):
                if v["id"] in seen or v.get("published") is False:
                    continue
                seen.add(v["id"])
                secs = int(float(v.get("length") or 0))
                k = "Short" if kind == "Short" or (secs and secs <= 90) else "Long"
                if k == "Short":
                    views = fb_insight(v["id"], tok, ["blue_reels_play_count", "fb_reels_total_plays", "total_video_views"])
                else:
                    views = fb_insight(v["id"], tok, ["total_video_views", "total_video_impressions"])
                title = (v.get("title") or (v.get("description") or "").split("\n")[0])[:80]
                eng = {}
                try:
                    eng = requests.get(f"https://graph.facebook.com/{VER}/{v['id']}",
                                       params={"fields": "likes.summary(true).limit(0),comments.summary(true).limit(0)",
                                               "access_token": tok}, timeout=30).json()
                except requests.RequestException:
                    pass
                rows.append({"site": "Facebook", "date": v.get("created_time", "")[:10], "title": title, "kind": k,
                             "secs": secs, "views": views if views is not None else -1,
                             "likes": (eng.get("likes") or {}).get("summary", {}).get("total_count", 0),
                             "comments": (eng.get("comments") or {}).get("summary", {}).get("total_count", 0)})
            nxt = r.get("paging", {}).get("next")
            if not nxt:
                break
            url, params = nxt, None
    return rows, "; ".join(notes)


def summary(rows):
    out = ["| Site | Kind | Style | Videos | Total views | Average | Median | Best |", "|---|---|---|---|---|---|---|---|"]
    groups = {}
    for r in rows:
        if r["views"] < 0:
            continue
        groups.setdefault((r["site"], r["kind"], style(r["title"])), []).append(r)
    for (site, kind, sty), g in sorted(groups.items()):
        v = [r["views"] for r in g]
        best = max(g, key=lambda r: r["views"])
        out.append(f"| {site} | {kind} | {sty} | {len(g)} | {sum(v)} | {sum(v) / len(v):.0f} | "
                   f"{statistics.median(v):.0f} | {best['views']} ({best['title'][:40]}) |")
    return out


def main():
    lines = ["## Views report", ""]
    yt, ytn = yt_rows()
    fb, fbn = fb_rows()
    lines.append(f"YouTube {ytn} - Facebook {fbn}")
    lines += [""] + summary(yt + fb) + [""]
    for name, rows in (("YouTube", yt), ("Facebook", fb)):
        lines += [f"### {name} - every video (newest first)", "",
                  "| Date | Kind | Style | Length | Views | Likes | Comments | Title |", "|---|---|---|---|---|---|---|---|"]
        for r in sorted(rows, key=lambda r: r["date"], reverse=True):
            v = "?" if r["views"] < 0 else r["views"]
            lines.append(f"| {r['date']} | {r['kind']} | {style(r['title'])} | {r['secs'] // 60}:{r['secs'] % 60:02d} | "
                         f"{v} | {r['likes']} | {r['comments']} | {r['title']} |")
        lines.append("")
    report = "\n".join(lines)
    print(report)
    summ = os.environ.get("GITHUB_STEP_SUMMARY")
    if summ:
        open(summ, "a").write(report + "\n")


if __name__ == "__main__":
    main()
