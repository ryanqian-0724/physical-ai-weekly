"""Build the static website into _site/ from content/issues/*.json and content/build.json.

Usage: python scripts/build_site.py [--local]
  --local  use base path "" so the site can be previewed from _site/ with a local server.
"""
import json
import shutil
import sys
from datetime import date, datetime, timezone
from email.utils import format_datetime
from html import escape
from urllib.parse import urlparse

from common import CONTENT, ROOT, SECTION_ORDER, SECTION_TITLES, all_issues, load_config

DIST = ROOT / "_site"
cfg = load_config()
BASE = "" if "--local" in sys.argv else cfg["base_path"].rstrip("/")
SITE_URL = cfg["site_url"].rstrip("/")
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Inter+Tight:wght@800'
         '&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">')


def u(path):
    return f"{BASE}{path}"


def page(title, body, active="", description=""):
    desc = escape(description or cfg["tagline"])
    nav = "".join(
        f'<a href="{u(href)}" class="{"on" if active == key else ""}">{label}</a>'
        for key, href, label in [("home", "/", "Latest"), ("issues", "/issues/", "Archive"),
                                 ("build", "/build/", "Build a robot"), ("about", "/about/", "About")])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{escape(title)}"><meta property="og:description" content="{desc}">
{FONTS}
<link rel="stylesheet" href="{u('/style.css')}">
<link rel="alternate" type="application/rss+xml" title="{escape(cfg['site_name'])}" href="{u('/rss.xml')}">
</head><body>
<header class="site"><div class="wrap">
<a class="brand" href="{u('/')}">Physical AI <span>Weekly</span></a><nav>{nav}</nav>
</div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap">
<p>{escape(cfg['tagline'])} Every story is checked against its source; each item links to the page we verified.</p>
<p class="mono"><a href="{u('/rss.xml')}">RSS</a> · <a href="{u('/privacy/')}">Privacy</a> · New issue every Monday</p>
</div></footer>
</body></html>"""


def domain(url):
    return urlparse(url).netloc.removeprefix("www.")


def render_item(it):
    h = f'<a href="{escape(it["source"])}">{escape(it["headline"])}</a>'
    out = [f'<article class="sheet"><h3>{h}</h3>']
    if it.get("authors"):
        out.append(f'<p class="authors">{escape(it["authors"])}</p>')
    out.append(f'<p>{escape(it["summary"])}</p>')
    if it.get("why"):
        out.append(f'<p class="why"><b>Why it matters:</b> {escape(it["why"])}</p>')
    out.append(f'<p class="src">Source: {escape(it["outlet"])} · '
               f'<a href="{escape(it["source"])}">{escape(it["source"])}</a></p></article>')
    return "".join(out)


def render_pick(bp):
    diff = escape(bp["difficulty"].lower())
    return (f'<article class="sheet pick"><p class="meta">BUILD IT YOURSELF — THIS WEEK\'S PICK (not news)</p>'
            f'<h3><a href="{escape(bp["link"])}">{escape(bp["name"])}</a></h3>'
            f'<p>{escape(bp["summary"])}</p>'
            f'<p><span class="pill {diff}">{diff}</span> <span class="cost">{escape(bp["cost"])}</span></p>'
            f'<p class="src">Official build guide · <a href="{escape(bp["link"])}">{escape(bp["link"])}</a></p>'
            f'</article>')


def video_block(issue):
    vid = issue.get("youtube_id")
    if vid:
        return (f'<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{escape(vid)}" '
                f'title="Physical AI Weekly — {escape(issue["week_label"])}" allowfullscreen '
                f'allow="accelerometer; encrypted-media; gyroscope; picture-in-picture"></iframe></div>'
                f'<p class="meta"><a href="https://youtu.be/{escape(vid)}">Watch the 90-second recap on YouTube →</a></p>')
    return '<div class="video-pending meta">90-second video recap: coming soon.</div>'


def render_issue_body(issue, heading_level_title=True):
    secs = {s["key"]: s for s in issue["sections"]}
    parts = [f'<p class="meta">ISSUE #{issue["number"]} · WEEK OF {escape(issue["week_label"]).upper()}</p>',
             f'<h1>{escape(issue["subject_hook"])}</h1>']
    if issue.get("intro"):
        parts.append(f'<p class="lede">{escape(issue["intro"])}</p>')
    parts.append(video_block(issue))
    n = 0
    for key in SECTION_ORDER:
        sec = secs.get(key)
        if sec is None:
            continue
        n += 1
        cls = ' class="top"' if key == "top" else ""
        parts.append(f'<section{cls}><h2 class="section"><b>{n:02d}</b>{escape(SECTION_TITLES[key])}</h2>')
        items = sec.get("items", [])
        if items:
            parts.extend(render_item(it) for it in items)
        elif key != "opensource" or not issue.get("build_pick"):
            parts.append('<p class="empty">Nothing verified this week.</p>')
        if key == "opensource":
            if not items and issue.get("build_pick"):
                parts.append('<p class="empty">No new open-source releases verified this week.</p>')
            if issue.get("build_pick"):
                parts.append(render_pick(issue["build_pick"]))
        parts.append("</section>")
    if issue.get("dropped"):
        parts.append('<section><h2 class="section"><b>—</b>Left out (couldn\'t verify)</h2><ul>')
        parts.extend(f"<li>{escape(d)}</li>" for d in issue["dropped"])
        parts.append("</ul></section>")
    return "".join(parts)


def write(rel, html):
    p = DIST / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")


def build_page(robots):
    cards = []
    for r in robots:
        cards.append(
            f'<article class="sheet" data-type="{escape(r["type_group"])}" data-budget="{escape(r["budget"])}">'
            f'<p class="meta">{escape(r["type"]).upper()}</p>'
            f'<h3><a href="{escape(r["link"])}">{escape(r["name"])}</a></h3>'
            f'<p class="cost">{escape(r["cost"])}</p><p>{escape(r["why"])}</p>'
            f'<p><span class="pill {escape(r["difficulty"])}">{escape(r["difficulty"])}</span>'
            + (f'<span class="pill">{escape(r["license"])}</span>' if r.get("license") else "")
            + f'</p><p class="src"><a href="{escape(r["link"])}">{escape(domain(r["link"]))}</a>'
            + (f' · checked {escape(r["checked"])}' if r.get("checked") else " · not yet re-checked")
            + '</p></article>')
    types = sorted({r["type_group"] for r in robots})
    opts = "".join(f'<option value="{escape(t)}">{escape(t)}</option>' for t in types)
    body = f"""<h1>Build your own robot</h1>
<p class="lede">Open-source robots with published design files you can build yourself, from a few-hundred-dollar arm to a full humanoid.
Prices are rough and change — always check the project's own bill of materials before buying parts.</p>
<div class="filters">
<select id="f-type"><option value="">All types</option>{opts}</select>
<select id="f-budget"><option value="">Any budget</option><option value="under-500">Under $500</option>
<option value="500-2500">$500 – $2,500</option><option value="2500-plus">$2,500+</option><option value="varies">Varies</option></select>
</div>
<div class="grid" id="robots">{''.join(cards)}</div>
<h2 class="section"><b>+</b>Software to pair with them</h2>
<p><b>LeRobot</b> (Hugging Face) for data collection, training and policies · <b>MuJoCo</b> / <b>Isaac Lab</b> for simulation · <b>ROS 2</b> for robot plumbing.</p>
<script>
const t=document.getElementById('f-type'),b=document.getElementById('f-budget');
function f(){{document.querySelectorAll('#robots .sheet').forEach(c=>{{
c.style.display=((!t.value||c.dataset.type===t.value)&&(!b.value||c.dataset.budget===b.value))?'':'none';}});}}
t.onchange=f;b.onchange=f;
</script>"""
    return page("Build your own robot — Physical AI Weekly", body, "build",
                "Open-source robots you can build yourself, filterable by type and budget.")


ABOUT = """<h1>About</h1>
<p class="lede">Physical AI Weekly is a short Monday digest on physical AI, embodied AI and robotics: research papers,
humanoids and robots, chips and models, open-source hardware, funding and policy. It arrives as an email, a page on
this site and a ~90-second video.</p>
<h2 class="section"><b>01</b>Accuracy rules</h2>
<article class="sheet"><ul>
<li>Every item is verified by opening the source page itself — not a search snippet. We check the item exists, the date is within the past 7 days, and every name, number and claim matches the page.</li>
<li>Every item links directly to the page we verified: the original article, the company's own announcement, or the paper's arXiv abstract page.</li>
<li>Primary sources and established outlets first. No aggregators or SEO listicles when an original exists.</li>
<li>If an item can't be verified, it's left out. Shorter beats wrong. No older news as filler.</li>
<li>Papers: title, authors and date are confirmed on arXiv; results come from the abstract; institutions are named only when the page states them.</li>
<li>Everything is written in our own words.</li>
</ul></article>
<h2 class="section"><b>02</b>Get it</h2>
<p>New issue every Monday morning (Helsinki time). Follow via <a href="RSSURL">RSS</a>, or ask to be added to the email list.</p>
<p class="meta">Video robot drawings are generic illustrative sketches, not any company's real design.</p>"""


PRIVACY = """<h1>Privacy</h1>
<p class="lede">Physical AI Weekly is a personal, non-commercial project.</p>
<article class="sheet">
<h3>This website</h3>
<p>The site is a set of static pages hosted on GitHub Pages. We don't use cookies, analytics or trackers and we
don't collect personal data. GitHub may keep standard server logs; see GitHub's privacy statement. Embedded YouTube
videos use the privacy-enhanced youtube-nocookie.com player and are covered by Google's privacy policy.</p>
</article>
<article class="sheet">
<h3>The email digest</h3>
<p>The weekly email goes only to people who asked the editor to be added. Addresses are kept privately by the editor,
used only to send the digest, never shared or sold, and removed on request — reply "unsubscribe" to any issue.</p>
</article>
<article class="sheet">
<h3>YouTube uploader (Google API)</h3>
<p>Our "Physical AI Weekly" Google API app is used only by the editor to upload the weekly recap video to the
project's own YouTube channel. It requests permission to upload videos and read that channel's basic information,
and uses this data for nothing else. Access tokens are stored only on the editor's computer, never shared, and can
be revoked at any time at myaccount.google.com/permissions. Its use of information received from Google APIs adheres
to the Google API Services User Data Policy, including the Limited Use requirements.</p>
</article>
<p class="meta">Contact: reply to any issue of the email digest.</p>"""


def rss(issues):
    items = []
    for i in issues[:20]:
        link = f"{SITE_URL}/issues/{i['date']}/"
        pub = format_datetime(datetime.combine(date.fromisoformat(i["date"]), datetime.min.time(),
                                               tzinfo=timezone.utc).replace(hour=6))
        items.append(f"<item><title>{escape(i['subject_hook'])} — week of {escape(i['week_label'])}</title>"
                     f"<link>{link}</link><guid>{link}</guid><pubDate>{pub}</pubDate>"
                     f"<description>{escape(i.get('intro', ''))}</description></item>")
    return (f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
            f"<title>{escape(cfg['site_name'])}</title><link>{SITE_URL}/</link>"
            f"<description>{escape(cfg['tagline'])}</description>{''.join(items)}</channel></rss>")


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    shutil.copytree(ROOT / "site" / "static", DIST, dirs_exist_ok=True)
    (DIST / ".nojekyll").write_text("")
    issues = all_issues()
    if not issues:
        sys.exit("no issues found")

    for i in issues:
        title = f"{i['subject_hook']} — Physical AI Weekly, {i['week_label']}"
        write(f"issues/{i['date']}/index.html", page(title, render_issue_body(i), "issues", i.get("intro", "")))

    latest = issues[0]
    home = (render_issue_body(latest)
            + f'<div class="cta"><a class="btn" href="{u("/issues/")}">All issues →</a>'
              f'<a class="btn alt" href="{u("/build/")}">Build your own robot →</a>'
              f'<a class="btn" href="{u("/rss.xml")}">RSS</a></div>')
    write("index.html", page(f"Physical AI Weekly — {latest['week_label']}", home, "home", latest.get("intro", "")))

    lis = "".join(f'<li><p class="meta">ISSUE #{i["number"]} · {escape(i["week_label"]).upper()}</p>'
                  f'<a href="{u("/issues/" + i["date"] + "/")}">{escape(i["subject_hook"])}</a>'
                  + (' <span class="pill">video</span>' if i.get("youtube_id") else "") + "</li>"
                  for i in issues)
    write("issues/index.html", page("Archive — Physical AI Weekly",
                                    f'<h1>Archive</h1><ul class="archive">{lis}</ul>', "issues"))

    robots = json.loads((CONTENT / "build.json").read_text(encoding="utf-8"))
    write("build/index.html", build_page(robots))
    write("about/index.html", page("About — Physical AI Weekly", ABOUT.replace("RSSURL", u("/rss.xml")), "about"))
    write("privacy/index.html", page("Privacy — Physical AI Weekly", PRIVACY, "about"))
    write("rss.xml", rss(issues))
    write("404.html", page("Not found — Physical AI Weekly",
                           f'<h1>Sheet not found</h1><p><a href="{u("/")}">Back to the latest issue →</a></p>'))
    print(f"built {len(issues)} issue(s) into {DIST}")


if __name__ == "__main__":
    main()
