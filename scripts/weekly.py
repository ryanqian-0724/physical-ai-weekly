"""Ship one weekly issue end to end. Each step is skipped if already done, so it's safe to re-run.

Usage: python scripts/weekly.py <yyyy-mm-dd> [--test-email] [--no-email] [--no-youtube] [--no-push]

Steps: validate → render video → upload to YouTube → build site → git commit + push (GitHub Pages deploys)
       → wait for the deploy → send the email (with website + video links).
State is kept in out/state-<date>.json (not committed).
"""
import json
import subprocess
import sys

from common import OUT, ROOT, load_issue, validate

PY = sys.executable


def run(*cmd, check=True, capture=False):
    print("$", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=capture)
    if check and r.returncode != 0:
        if capture:
            print(r.stdout, r.stderr)
        raise SystemExit(f"step failed: {' '.join(cmd)}")
    return r


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    d = args[0]
    flag = lambda f: f in sys.argv
    OUT.mkdir(exist_ok=True)
    state_file = OUT / f"state-{d}.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    save = lambda: state_file.write_text(json.dumps(state, indent=2))

    problems = validate(load_issue(d))
    if problems:
        sys.exit("issue has problems:\n  " + "\n  ".join(problems))

    # 1. video
    if not (OUT / f"video-{d}.mp4").exists():
        run(PY, "scripts/make_video.py", d)

    # 2. YouTube (never blocks the rest of the pipeline)
    if not flag("--no-youtube") and not load_issue(d).get("youtube_id"):
        r = run(PY, "scripts/upload_youtube.py", d, check=False)
        if r.returncode != 0:
            print("!! YouTube upload skipped/failed — site and email go out without the video link")
            state["youtube_error"] = True

    # 3. site → git push (GitHub Action builds and deploys to Pages)
    run(PY, "scripts/build_site.py")
    if not flag("--no-push"):
        run("git", "add", "content", "scripts", "site", "config.json", ".github", "README.md")
        if run("git", "diff", "--cached", "--quiet", check=False).returncode != 0:
            run("git", "commit", "-m", f"Issue {d}")
            run("git", "push")
            import time
            time.sleep(8)  # give GitHub a moment to register the workflow run
            rid = run("gh", "run", "list", "--workflow", "pages.yml", "--limit", "1", "--json", "databaseId",
                      "-q", ".[0].databaseId", capture=True).stdout.strip()
            if rid:
                run("gh", "run", "watch", rid, "--exit-status", "--interval", "10", check=False)
        state["site_pushed"] = True
        save()

    # 4. email (off unless "send_email": true in config.json)
    from common import load_config
    if flag("--no-email") or not load_config().get("send_email", False):
        print("email is turned off — the issue is on the website only")
        run(PY, "scripts/send_email.py", d, "--dry-run")
    elif flag("--test-email"):
        run(PY, "scripts/send_email.py", d, "--test")
    elif not state.get("emailed"):
        run(PY, "scripts/send_email.py", d)
        state["emailed"] = True
        save()
    else:
        print("email already sent for this issue")
    print(f"done: {d}")


if __name__ == "__main__":
    main()
