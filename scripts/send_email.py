"""Render an issue as an email and send it through Gmail SMTP.

Usage:
  python scripts/send_email.py 2026-12-07 --dry-run   # write out/email-<date>.html/.txt, send nothing
  python scripts/send_email.py 2026-12-07 --test      # send only to yourself (SMTP_USER)
  python scripts/send_email.py 2026-12-07             # send to you + everyone in recipients.txt (BCC)

Needs in .env:  SMTP_USER=you@gmail.com   SMTP_APP_PASSWORD=<16-char Google app password>
Recipients: recipients.txt, one address per line (# comments allowed). Both files are git-ignored.
"""
import smtplib
import ssl
import sys
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from html import escape

from common import OUT, ROOT, SECTION_ORDER, SECTION_TITLES, date_title, load_config, load_env, load_issue, subject

NAVY, TEAL, INK, ACCENT, CARD = "#0E1A2B", "#3DD6C4", "#EAF2F8", "#FF8A3D", "#13233a"
MONO = "Consolas,'JetBrains Mono',monospace"
SANS = "Inter,'Segoe UI',Arial,sans-serif"


def issue_url(cfg, issue):
    return f"{cfg['site_url'].rstrip('/')}/issues/{issue['date']}/"


def render_html(issue, cfg):
    url = issue_url(cfg, issue)
    secs = {s["key"]: s for s in issue["sections"]}
    rows = []

    def p(text, style=""):
        rows.append(f'<p style="margin:6px 0;{style}">{text}</p>')

    rows.append(f'<p style="font:12px {MONO};letter-spacing:2px;color:{TEAL};margin:0">'
                f'ISSUE #{issue["number"]} · WEEK OF {escape(issue["week_label"]).upper()}</p>')
    rows.append(f'<h1 style="font:800 28px/1.2 {SANS};color:{INK};margin:10px 0">{escape(date_title(issue))}</h1>')
    if issue.get("intro"):
        p(escape(issue["intro"]), "color:#9fb3c6")
    links = [f'<a href="{url}" style="color:{TEAL}">Read on the website</a>']
    if issue.get("youtube_id"):
        links.insert(0, f'<a href="https://youtu.be/{escape(issue["youtube_id"])}" style="color:{ACCENT}">'
                        f'▶ Watch the 90-second video</a>')
    p(" &nbsp;·&nbsp; ".join(links), f"font:14px {MONO}")

    n = 0
    for key in SECTION_ORDER:
        sec = secs.get(key)
        if sec is None:
            continue
        n += 1
        rows.append(f'<h2 style="font:600 13px {MONO};letter-spacing:3px;color:{TEAL};margin:30px 0 8px">'
                    f'<span style="color:{ACCENT}">{n:02d}</span>&nbsp;&nbsp;{escape(SECTION_TITLES[key]).upper()}</h2>')
        items = sec.get("items", [])
        if not items and not (key == "opensource" and issue.get("build_pick")):
            p("<i>Nothing verified this week.</i>", "color:#9fb3c6")
        for it in items:
            block = [f'<p style="margin:0 0 6px;font:700 17px/1.3 {SANS}"><a href="{escape(it["source"])}" '
                     f'style="color:{INK};text-decoration:none">{escape(it["headline"])}</a></p>']
            if it.get("authors"):
                block.append(f'<p style="margin:0 0 6px;color:#9fb3c6;font-size:14px">{escape(it["authors"])}</p>')
            block.append(f'<p style="margin:0 0 6px">{escape(it["summary"])}</p>')
            if it.get("why"):
                block.append(f'<p style="margin:0 0 6px"><b style="color:{ACCENT}">Why it matters:</b> {escape(it["why"])}</p>')
            block.append(f'<p style="margin:0;font:12px {MONO};color:{TEAL};word-break:break-all">Source: '
                         f'<a href="{escape(it["source"])}" style="color:{TEAL}">{escape(it["source"])}</a></p>')
            rows.append(f'<div style="background:{CARD};border:1px solid #23415f;'
                        f'{"border-color:" + ACCENT + ";" if key == "top" else ""}padding:14px 16px;margin:10px 0">'
                        + "".join(block) + "</div>")
        if key == "opensource" and issue.get("build_pick"):
            bp = issue["build_pick"]
            if not items:
                p("<i>No new open-source releases verified this week.</i>", "color:#9fb3c6")
            rows.append(f'<div style="background:{CARD};border:1px solid {TEAL};padding:14px 16px;margin:10px 0">'
                        f'<p style="margin:0 0 6px;font:12px {MONO};color:{TEAL}">BUILD IT YOURSELF — THIS WEEK\'S PICK</p>'
                        f'<p style="margin:0 0 6px;font:700 17px {SANS}"><a href="{escape(bp["link"])}" style="color:{INK}">{escape(bp["name"])}</a></p>'
                        f'<p style="margin:0 0 6px">{escape(bp["summary"])}</p>'
                        f'<p style="margin:0 0 6px"><b style="color:{ACCENT}">{escape(bp["cost"])}</b> · difficulty: {escape(bp["difficulty"])}</p>'
                        f'<p style="margin:0;font:12px {MONO}"><a href="{escape(bp["link"])}" style="color:{TEAL}">Official build guide</a> · '
                        f'<a href="{cfg["site_url"].rstrip("/")}/build/" style="color:{TEAL}">More robots to build</a></p></div>')

    rows.append(f'<p style="margin-top:34px;color:#9fb3c6;font-size:13px">Every story was checked against its source page. '
                f'Archive: <a href="{cfg["site_url"]}" style="color:{TEAL}">{cfg["site_url"]}</a><br>'
                f'You get this because a friend added you to Physical AI Weekly. Reply "unsubscribe" to be removed.</p>')
    return (f'<!DOCTYPE html><html><body style="margin:0;background:{NAVY}">'
            f'<div style="background:{NAVY};padding:28px 14px"><div style="max-width:640px;margin:0 auto;'
            f'font:16px/1.55 {SANS};color:{INK}">{"".join(rows)}</div></div></body></html>')


def render_text(issue, cfg):
    secs = {s["key"]: s for s in issue["sections"]}
    lines = [subject(issue), "", issue.get("intro", ""), "", f"Website: {issue_url(cfg, issue)}"]
    if issue.get("youtube_id"):
        lines.append(f"Video: https://youtu.be/{issue['youtube_id']}")
    n = 0
    for key in SECTION_ORDER:
        sec = secs.get(key)
        if sec is None:
            continue
        n += 1
        lines += ["", f"{n}. {SECTION_TITLES[key].upper()}"]
        items = sec.get("items", [])
        if not items and not (key == "opensource" and issue.get("build_pick")):
            lines.append("Nothing verified this week.")
        for it in items:
            lines += ["", f"* {it['headline']}"]
            if it.get("authors"):
                lines.append(f"  {it['authors']}")
            lines.append(f"  {it['summary']}")
            if it.get("why"):
                lines.append(f"  Why it matters: {it['why']}")
            lines.append(f"  Source: {it['source']}")
        if key == "opensource" and issue.get("build_pick"):
            bp = issue["build_pick"]
            lines += ["", f"Build it yourself — this week's pick: {bp['name']}", f"  {bp['summary']}",
                      f"  {bp['cost']} · {bp['difficulty']}", f"  Guide: {bp['link']}"]
    lines += ["", "Every story was checked against its source page.", 'Reply "unsubscribe" to be removed.']
    return "\n".join(lines)


def recipients():
    p = ROOT / "recipients.txt"
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line and "@" in line:
            out.append(line)
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    issue = load_issue(args[0])
    cfg = load_config()
    html, text = render_html(issue, cfg), render_text(issue, cfg)
    OUT.mkdir(exist_ok=True)
    (OUT / f"email-{issue['date']}.html").write_text(html, encoding="utf-8")
    (OUT / f"email-{issue['date']}.txt").write_text(text, encoding="utf-8")
    if "--dry-run" in sys.argv:
        print(f"dry run: wrote out/email-{issue['date']}.html and .txt")
        return

    env = load_env()
    user, pw = env.get("SMTP_USER"), env.get("SMTP_APP_PASSWORD")
    if not user or not pw:
        sys.exit("SMTP_USER / SMTP_APP_PASSWORD missing from .env — see README.md")
    bcc = [] if "--test" in sys.argv else [r for r in recipients() if r.lower() != user.lower()]

    msg = EmailMessage()
    msg["Subject"] = subject(issue)
    msg["From"] = formataddr((cfg["email_from_name"], user))
    msg["To"] = user
    msg["Message-ID"] = make_msgid(domain=user.split("@")[1])
    msg["List-Unsubscribe"] = f"<mailto:{user}?subject=unsubscribe>"
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP_SSL(env.get("SMTP_HOST", "smtp.gmail.com"), int(env.get("SMTP_PORT", 465)),
                          context=ssl.create_default_context()) as s:
        s.login(user, pw)
        s.send_message(msg, to_addrs=[user] + bcc)
    print(f"sent '{msg['Subject']}' to {user} + {len(bcc)} BCC recipient(s)")


if __name__ == "__main__":
    main()
