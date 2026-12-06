"""Upload the week's MP4 to YouTube (YouTube Data API v3) and store the video id in the issue JSON.

One-time setup (see README.md):
  1. Google Cloud console → new project → enable "YouTube Data API v3".
  2. OAuth consent screen (External, add yourself as test user) → Credentials → OAuth client ID → "Desktop app".
  3. Download the JSON as  secrets/client_secret.json
  4. python scripts/upload_youtube.py --auth     (opens a browser once; saves secrets/youtube_token.json)

Weekly:  python scripts/upload_youtube.py 2026-12-07
Note: until Google audits your API project, uploads may be locked to private. Check the video in YouTube Studio.
"""
import sys

from common import OUT, ROOT, load_config, load_issue, save_issue

SECRETS = ROOT / "secrets"
CLIENT = SECRETS / "client_secret.json"
TOKEN = SECRETS / "youtube_token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]


def credentials(interactive):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds or not creds.valid:
        if not interactive:
            sys.exit("YouTube not authorised yet — run: python scripts/upload_youtube.py --auth")
        if not CLIENT.exists():
            sys.exit(f"missing {CLIENT} — see the setup steps at the top of this file")
        creds = InstalledAppFlow.from_client_secrets_file(str(CLIENT), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return creds


def main():
    if "--auth" in sys.argv:
        SECRETS.mkdir(exist_ok=True)
        credentials(True)
        print("YouTube authorised; token saved.")
        return
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    d = args[0]
    issue, cfg = load_issue(d), load_config()
    if issue.get("youtube_id") and "--force" not in sys.argv:
        print(f"already uploaded: https://youtu.be/{issue['youtube_id']}")
        return
    mp4, txt = OUT / f"video-{d}.mp4", OUT / f"youtube-{d}.txt"
    if not mp4.exists() or not txt.exists():
        sys.exit("render the video first: python scripts/make_video.py " + d)
    title, _, description = txt.read_text(encoding="utf-8").partition("\n\n")

    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    yt = build("youtube", "v3", credentials=credentials(False))
    body = {
        "snippet": {"title": title.strip(), "description": description.strip(),
                    "tags": ["robotics", "physical AI", "embodied AI", "humanoid robots", "AI news"],
                    "categoryId": cfg.get("youtube_category_id", "28")},
        "status": {"privacyStatus": cfg.get("youtube_privacy", "public"), "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": False},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(mp4), mimetype="video/mp4", chunksize=8 * 1024 * 1024,
                                                        resumable=True))
    resp = None
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"  uploaded {int(status.progress() * 100)}%")
    vid = resp["id"]
    issue["youtube_id"] = vid
    save_issue(issue)
    print(f"uploaded: https://youtu.be/{vid}  (privacy: {resp['status']['privacyStatus']})")

    thumb = OUT / f"thumb-{d}.png"
    if thumb.exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb), mimetype="image/png")).execute()
            print("thumbnail set")
        except Exception as e:  # custom thumbnails need a verified channel
            print(f"thumbnail skipped ({e.__class__.__name__}); verify your channel to enable custom thumbnails")


if __name__ == "__main__":
    main()
