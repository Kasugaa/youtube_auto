"""
Automated YouTube Shorts uploader (1 video every 4 hours on GitHub Actions).
Reads next unposted video from videos.csv, downloads from GitHub Releases,
uploads via YouTube Data API v3, and posts the top comment.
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

SHORTS_TITLES = [
    "PS1 Style 3D MODEL",
    "PSX Style 3D MODEL",
    "Low-Poly PS1 3D MODEL",
    "Retro PS1 3D MODEL",
    "PS1 Graphics 3D MODEL",
    "PlayStation 1 Style 3D MODEL",
    "PS1 Horror 3D MODEL",
    "PS1 Aesthetic 3D MODEL",
    "Blender PS1 Style 3D MODEL",
    "PSX Low-Poly 3D MODEL",
    "Retro PSX 3D MODEL",
    "90s PS1 Style 3D MODEL",
    "Classic PS1 3D MODEL",
    "Vintage PS1 3D MODEL",
    "PSX Graphics 3D MODEL",
    "PS1 Era 3D MODEL",
    "Old-School PS1 3D MODEL",
    "Nostalgic PS1 3D MODEL",
    "90s Console Style 3D MODEL",
    "PlayStation 1 3D MODEL",
    "PSX Aesthetic 3D MODEL",
    "Blender PSX 3D MODEL",
    "Unity PS1 Style 3D MODEL",
    "Godot PS1 Style 3D MODEL",
    "Unreal PS1 Style 3D MODEL",
    "Indie Horror PS1 3D MODEL",
    "Survival Horror PS1 3D MODEL",
    "PSX Horror 3D MODEL",
    "Dark PS1 Style 3D MODEL",
    "Creepy PS1 3D MODEL",
    "CRT Style PS1 3D MODEL",
    "VHS Retro PS1 3D MODEL",
    "Pixelated PS1 3D MODEL",
    "Dithered PS1 3D MODEL",
    "Low-Poly Retro 3D MODEL",
    "Game-Ready PS1 3D MODEL",
    "Indie Game PS1 3D MODEL",
    "PS1 Prop 3D MODEL",
    "PSX Prop 3D MODEL",
    "PS1 Environment 3D MODEL",
    "PSX Game Asset 3D MODEL",
    "PS1 Game Asset 3D MODEL",
    "Low-Poly PSX Prop 3D MODEL",
    "Retro Game 3D MODEL",
    "1998 PS1 Style 3D MODEL",
    "1999 PS1 Style 3D MODEL",
    "1997 PS1 Style 3D MODEL",
    "Early 2000s Style 3D MODEL",
    "Dreamcast Style 3D MODEL",
    "N64 & PS1 Style 3D MODEL",
    "PS1 Shader 3D MODEL",
    "PSX Shader 3D MODEL",
    "SU3YAKI PS1 3D MODEL",
    "SU3YAKI Retro 3D MODEL",
    "PS1 Textured 3D MODEL",
    "Low-Poly Horror 3D MODEL",
    "Analog Horror PS1 3D MODEL",
    "Liminal PS1 3D MODEL",
    "Liminal Space PS1 3D MODEL",
    "Backrooms PS1 3D MODEL",
    "Abandoned PS1 3D MODEL",
    "Urban PS1 Style 3D MODEL",
    "City PS1 Style 3D MODEL",
    "Street PS1 Style 3D MODEL",
    "Japanese PS1 Style 3D MODEL",
    "Tokyo Retro PS1 3D MODEL",
    "Cyber PS1 Style 3D MODEL",
    "Sci-Fi PS1 Style 3D MODEL",
    "Industrial PS1 3D MODEL",
    "Interior PS1 Style 3D MODEL",
    "Room Prop PS1 3D MODEL",
    "Building PS1 Style 3D MODEL",
    "Architecture PS1 3D MODEL",
    "Character PS1 Style 3D MODEL",
    "Stylized PS1 3D MODEL",
    "Handcrafted PS1 3D MODEL",
    "Custom PS1 Style 3D MODEL",
    "Authentic PS1 3D MODEL",
    "Pure PS1 Style 3D MODEL",
    "Original PS1 3D MODEL",
    "32-Bit Era 3D MODEL",
    "Fifth Gen Console 3D MODEL",
    "Retro 3D Art MODEL",
    "PS1 Render 3D MODEL",
    "PSX Render 3D MODEL",
    "Blender Low-Poly 3D MODEL",
    "Blender Retro 3D MODEL",
    "Game Dev PS1 3D MODEL",
    "Horror Game PS1 3D MODEL",
    "PS1 Cutscene Style 3D MODEL",
    "PS1 Demo Disc 3D MODEL",
    "90s PC & PS1 3D MODEL",
    "Gritty PS1 Style 3D MODEL",
    "Weathered PS1 3D MODEL",
    "Rusted Retro PS1 3D MODEL",
    "Lo-Fi PS1 Style 3D MODEL",
    "Chill Retro PS1 3D MODEL",
    "Arcade PS1 Style 3D MODEL",
    "Classic Console 3D MODEL",
    "Kasuga PS1 Style 3D MODEL",
]

AUTO_COMMENT = "🌞Download This Model From --> Kasuga.itch.io"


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


def build_description(title: str) -> str:
    return (
        f"{title}\n\n"
        "Download PSX / PS1 3D Assets:\n"
        "• Browse all Bundles: https://kasuga.short.gy/taplink\n"
        "• itch.io Store: https://kasuga.itch.io\n"
        "• Fab Store: https://kasuga.short.gy/FabKasugay\n"
        "• Render Using SU3YAKI: https://kasuga.short.gy/su3yaki\n\n"
        "#shorts #psx #ps1 #lowpoly #blender #3dmodel #gamedev #retro3d #su3yaki"
    )


def upload_to_youtube(access_token: str, video_path: pathlib.Path, title: str, description: str, tags: list[str]) -> dict:
    metadata = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
            "categoryId": "20",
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


def post_comment(access_token: str, video_id: str, text: str):
    payload = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {
                "snippet": {
                    "textOriginal": text,
                }
            },
        }
    }
    req = urllib.request.Request(
        "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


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

    idx = len(posted_urls)
    title = SHORTS_TITLES[idx % len(SHORTS_TITLES)]
    print(f"Uploading ({idx + 1}/{len(rows)}): {title}")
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
            title,
            build_description(title),
            tags[:15],
        )

    vid_id = res.get("id")
    privacy = (res.get("status") or {}).get("privacyStatus")
    print(f"Uploaded! Video ID: {vid_id} | Privacy: {privacy}")
    print(f"URL: https://youtube.com/shorts/{vid_id}")

    try:
        c_res = post_comment(access_token, vid_id, AUTO_COMMENT)
        print(f"Posted comment: {c_res.get('id')}")
    except Exception as exc:
        print(f"[warn] Auto-comment failed (continuing): {exc}")

    state.setdefault("posted", []).append(next_row["Media URL"])
    state["last_video_id"] = vid_id
    state["last_title"] = title
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
