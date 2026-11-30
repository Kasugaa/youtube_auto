"""
Automated YouTube Shorts uploader (1 video every 4 hours on GitHub Actions).
Reads next unposted video from videos.csv, downloads from GitHub Releases,
and uploads via YouTube Data API v3.
"""

import csv
import json
import os
import pathlib
import tempfile
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).parent
CATALOG_CSV = ROOT / "videos.csv"
STATE_FILE = ROOT / "yt_posted.json"


def get_access_token(tok_cfg: dict) -> str:
    data = urllib.parse.urlencode({
        "client_id": tok_cfg["client_id"],
        "client_secret": tok_cfg["client_secret"],
        "refresh_token": tok_cfg["refresh_token"],
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request(
        tok_cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
        data=data,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))["access_token"]


def build_description(row: dict) -> str:
    return (
        f'{row["Title"]}\n\n'
        "Download PSX / PS1 3D Asset Bundles:\n"
        "• Browse all Bundles: https://kasuga.short.gy/taplink\n"
        "• itch.io Store: https://kasuga.itch.io\n"
        "• Fab Store: https://kasuga.short.gy/FabKasugay\n"
        "• Render Using SU3YAKI: https://kasuga.short.gy/su3yaki\n\n"
        "#shorts #psx #ps1 #lowpoly #blender #3dmodel #gamedev #retro3d #su3yaki"
    )


def upload_to_youtube(access_token: str, video_path: pathlib.Path, title: str, description: str, tags: list[str]) -> dict:
    # Ensure #Shorts in title and <= 100 chars
    yt_title = title.strip()
    if "#shorts" not in yt_title.lower():
        if len(yt_title) <= 92:
            yt_title = f"{yt_title} #Shorts"
        else:
            yt_title = yt_title[:92].rstrip() + " #Shorts"

    metadata = {
        "snippet": {
            "title": yt_title[:100],
            "description": description,
            "tags": tags,
            "categoryId": "20",  # Gaming (also fits 3D game assets)
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }

    video_bytes = video_path.read_bytes()
    init_req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(metadata).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(len(video_bytes)),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(init_req, timeout=60) as resp:
            upload_url = resp.headers["Location"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"YouTube init failed HTTP {e.code}: {e.read().decode('utf-8', 'ignore')}") from e

    up_req = urllib.request.Request(
        upload_url,
        data=video_bytes,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(len(video_bytes)),
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(up_req, timeout=300) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"YouTube upload failed HTTP {e.code}: {e.read().decode('utf-8', 'ignore')}") from e


def main():
    raw_tok = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()
    if not raw_tok:
        raise RuntimeError("Missing YOUTUBE_TOKEN_JSON environment variable.")
    tok_cfg = json.loads(raw_tok)

    with open(CATALOG_CSV, "r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {"posted": []}
    posted_urls = set(state.get("posted", []))

    next_row = next((r for r in rows if r["Media URL"] not in posted_urls), None)
    if not next_row:
        print(f"All {len(rows)} videos already uploaded to YouTube! Skipping.")
        return

    print(f"Uploading ({len(posted_urls) + 1}/{len(rows)}): {next_row['Title']}")
    print(f"Source: {next_row['Media URL']}")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_mp4 = pathlib.Path(tmpdir) / "short.mp4"
        req = urllib.request.Request(next_row["Media URL"], headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            tmp_mp4.write_bytes(resp.read())
        print(f"Downloaded {tmp_mp4.stat().st_size} bytes")

        access_token = get_access_token(tok_cfg)
        tags = [t.strip() for t in (next_row.get("Keywords") or "").split(",") if t.strip()]
        tags.extend(["shorts", "su3yaki", "kasugay"])
        res = upload_to_youtube(
            access_token,
            tmp_mp4,
            next_row["Title"],
            build_description(next_row),
            tags[:15],
        )

    vid_id = res.get("id")
    privacy = (res.get("status") or {}).get("privacyStatus")
    print(f"Uploaded! Video ID: {vid_id} | Privacy: {privacy}")
    print(f"URL: https://youtube.com/shorts/{vid_id}")

    state.setdefault("posted", []).append(next_row["Media URL"])
    state["last_video_id"] = vid_id
    state["last_title"] = next_row["Title"]
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
