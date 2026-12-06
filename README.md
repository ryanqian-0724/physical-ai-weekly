# Physical AI Weekly

Every Monday a scheduled Claude task researches the week's physical AI and robotics news, verifies each item, and writes `content/issues/<date>.json`. `scripts/weekly.py` then:

1. renders a ~90 s Blueprint-style video (`out/video-<date>.mp4`) with music and chapters,
2. uploads it to YouTube and saves the video ID into the issue,
3. rebuilds the website and pushes it to GitHub. GitHub Pages deploys it, and the page embeds the video,
4. (optional, currently off) emails a digest — set `"send_email": true` in `config.json` to turn it on.

| Piece | File |
|---|---|
| Issue data (one source for all outputs) | `content/issues/*.json` |
| Robots for the Build page (links verified 2026-12-06) | `content/build.json` |
| Website generator → `_site/` | `scripts/build_site.py`, `site/static/style.css` |
| Email (Gmail SMTP) | `scripts/send_email.py` |
| Video + YouTube description | `scripts/make_video.py` |
| YouTube upload | `scripts/upload_youtube.py` |
| Run everything | `scripts/weekly.py` |
| Instructions for the Monday Claude run | `WEEKLY_TASK.md` |

## One-time setup

**Email.** Copy `.env.example` to `.env` and add your Gmail address and a Google App Password. App Passwords require 2-Step Verification on the Google account. Then copy `recipients.example.txt` to `recipients.txt` and add your friends' addresses, one per line. Both files are git-ignored. Send yourself a test:

```powershell
python scripts/send_email.py 2026-12-07 --test
```

**YouTube.**
1. In the Google Cloud console, create a project and enable **YouTube Data API v3**.
2. On the OAuth consent screen, choose External and add yourself as a test user.
3. Under Credentials, create an OAuth client ID of type **Desktop app**. Download the JSON file and save it as `secrets/client_secret.json`.
4. Run this once and approve access in the browser:

```powershell
python scripts/upload_youtube.py --auth
```

Until Google audits your API project, uploaded videos may be locked to Private. If that happens, open YouTube Studio and switch the video to Public by hand. You can also request an audit from the YouTube API Services form.

**Website.** The site lives at `https://ryanqian-0724.github.io/physical-ai-weekly/`. To preview it locally:

```powershell
python scripts/build_site.py --local; python -m http.server -d _site 8000
```

## Manual run

```powershell
python scripts/weekly.py 2026-12-07
```

Optional flags: `--test-email` sends only to you, `--no-email` skips sending, `--no-youtube` skips the upload, `--no-push` skips publishing. Re-running is safe because finished steps are skipped and the email never goes out twice.

The scheduled task needs this PC to be on and the Claude desktop app running on Monday morning. If the PC was off, the task runs at the next opportunity.
