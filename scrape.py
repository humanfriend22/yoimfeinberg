"""Download every comment on a YouTube channel with yt-dlp.

One JSON file per finished video goes in data/comments/. Finished videos are
skipped on the next run, so stop with Ctrl-C and rerun at any time.
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

DATA = Path(__file__).parent / "data"
VIDEOS = DATA / "videos.json"
COMMENTS = DATA / "comments"
KEEP = ("id", "parent", "author", "author_id", "author_is_uploader",
        "text", "like_count", "timestamp", "_time_text")
MAX_FAILURES_IN_A_ROW = 6  # probably blocked: stop instead of hammering YouTube


def write_json(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False))
    tmp.replace(path)


def list_videos(channel):
    out = subprocess.run(
        ["yt-dlp", "--flat-playlist", "--dump-json", f"https://www.youtube.com/@{channel}/videos"],
        capture_output=True, text=True, check=True).stdout
    rows = [json.loads(line) for line in out.splitlines()]
    return [{"id": r["id"], "title": r["title"], "views": r.get("view_count")} for r in rows]


def fetch(video):
    """Return (record, error); exactly one is None."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            p = subprocess.run(
                ["yt-dlp", "--ignore-config", "--skip-download", "--ignore-no-formats-error",
                 "--write-comments", "--write-info-json", "--extractor-retries", "5",
                 "-o", f"{tmp}/v", "--", video["id"]],
                capture_output=True, text=True, timeout=1800)
        except subprocess.TimeoutExpired:
            return None, "timed out"
        log = p.stdout + p.stderr
        info_path = Path(tmp) / "v.info.json"
        if p.returncode or not info_path.exists():
            errors = [l for l in log.splitlines() if "ERROR" in l]
            return None, (errors or ["no info file"])[-1]
        info = json.loads(info_path.read_text())
    m = re.search(r"Downloading ~(\d+) comments", log)
    comments = info.get("comments")
    # No header and no comments: disabled or none. A header but no list: a failure.
    if comments is None and m:
        return None, "comments advertised but not returned"
    comments = comments or []
    return {
        "video_id": video["id"],
        "title": info.get("title"),
        "upload_date": info.get("upload_date"),
        "views": info.get("view_count"),
        "advertised": int(m.group(1)) if m else None,
        "gave_up": "Giving up" in log,
        "warnings": sorted({l for l in log.splitlines() if l.startswith("WARNING")}),
        "fetched_at": int(time.time()),
        "comments": [{k: c.get(k) for k in KEEP} for c in comments],
    }, None


def fetch_with_retry(video):
    """YouTube returns an occasional one-off 403, so wait and try once more."""
    rec, error = fetch(video)
    if error:
        time.sleep(30)
        rec, error = fetch(video)
    return rec, error


def is_incomplete(rec):
    return rec["gave_up"] or len(rec["comments"]) < (rec["advertised"] or 0)


def save(rec):
    """Save, merging with any earlier attempt so a retry never loses comments."""
    path = COMMENTS / f"{rec['video_id']}.json"
    if path.exists():
        old = json.loads(path.read_text())
        merged = {c["id"]: c for c in old["comments"]}
        merged.update({c["id"]: c for c in rec["comments"]})
        rec["comments"] = list(merged.values())
    write_json(path, rec)


def report(videos):
    recs = [json.loads(p.read_text()) for p in COMMENTS.glob("*.json")]
    short = [r for r in recs if is_incomplete(r)]
    print(f"videos done: {len(recs)}/{len(videos)}")
    print(f"comments: {sum(len(r['comments']) for r in recs)} fetched, "
          f"{sum(r['advertised'] or 0 for r in recs)} advertised")
    print(f"no comments section: {sum(r['advertised'] is None for r in recs)}")
    print(f"incomplete: {len(short)} videos, "
          f"{sum(max(0, (r['advertised'] or 0) - len(r['comments'])) for r in short)} comments short")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--channel", default="FeinbergSucks")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--limit", type=int, help="only fetch this many pending videos")
    ap.add_argument("--refresh-list", action="store_true", help="re-list the channel to find new videos")
    ap.add_argument("--retry-incomplete", action="store_true", help="refetch videos that came up short")
    ap.add_argument("--report", action="store_true", help="print totals and exit")
    args = ap.parse_args()

    COMMENTS.mkdir(parents=True, exist_ok=True)
    if args.refresh_list or not VIDEOS.exists():
        write_json(VIDEOS, list_videos(args.channel))
    videos = json.loads(VIDEOS.read_text())
    if args.report:
        return report(videos)

    def pending(v):
        path = COMMENTS / f"{v['id']}.json"
        if not path.exists():
            return True
        return args.retry_incomplete and is_incomplete(json.loads(path.read_text()))

    todo = [v for v in videos if pending(v)][:args.limit]
    print(f"{len(videos)} videos listed, {len(todo)} to fetch", flush=True)

    stop = threading.Event()
    failures, streak = [], 0
    with ThreadPoolExecutor(args.workers) as pool:
        jobs = {pool.submit(lambda v: None if stop.is_set() else fetch_with_retry(v), v): v for v in todo}
        try:
            for n, job in enumerate(as_completed(jobs), 1):
                v, result = jobs[job], job.result()
                if result is None:
                    continue
                rec, error = result
                if error:
                    failures.append(v["id"])
                    streak += 1
                    print(f"[{n}/{len(todo)}] {v['id']} FAILED {error}", flush=True)
                    if streak >= MAX_FAILURES_IN_A_ROW and not stop.is_set():
                        stop.set()
                        print("Too many failures in a row, stopping. Rerun later to resume.", flush=True)
                    continue
                streak = 0
                got = len(rec["comments"])
                save(rec)
                flag = " INCOMPLETE" if is_incomplete(rec) else ""
                print(f"[{n}/{len(todo)}] {v['id']} {got}/{rec['advertised']}{flag}", flush=True)
        except KeyboardInterrupt:
            stop.set()
            print("Stopping after current videos...", flush=True)
    report(videos)
    if failures:
        print("failed:", " ".join(failures))
        sys.exit(1)


if __name__ == "__main__":
    main()
