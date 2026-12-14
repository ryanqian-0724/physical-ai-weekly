# Weekly task — instructions for the Monday Claude run

Working folder: `C:\Haorui\projects\Weekly tech news`. Full editorial spec: `physical-ai-weekly-handoff.md` (sections 2, 3 and 8 are binding).

## 1. Decide the issue date
- Issue date = today's date (Monday, Europe/Helsinki), `YYYY-MM-DD`. Coverage window = the previous 7 days.
- If `content/issues/<today>.json` **already exists**, skip research and go straight to step 4 (ship it).

## 2. Research and verify (accuracy rules are non-negotiable)
- Search for physical AI / embodied AI / robotics news and arXiv papers from the past 7 days (topics: handoff §3).
- **Open every source page yourself** (WebFetch). Keep an item only if the page loads and confirms the item exists,
  the date is in the window, and every name, number and claim. Otherwise leave it out and list it under `dropped`.
- Direct links only: original article, company announcement, or `https://arxiv.org/abs/...`. No aggregators.
- Paraphrase everything. Empty section → leave `items: []` (the site/email print "Nothing verified this week.").
- Build pick: pick from `content/build.json`, rotating — not one used in the previous 8 issues (check `build_pick.slug`
  in `content/issues/*.json`). Use only cost/difficulty/link from `build.json` (already verified).

## 3. Write `content/issues/<today>.json`
Copy the shape of the most recent issue file exactly. Rules:
- `number` = previous number + 1; `week_label` like `"Dec 7–13, 2026"`; `youtube_id: null`; `pipeline: {}`.
- Section keys in order: `top, research, robots, infra, opensource, money, policy, watch`.
- Each item: `headline, summary, source, outlet, source_date` (+ `why` for top/research, `authors` for papers).
- Each item that should appear in the video gets `video: {title (≤ 5 words), figure (short number or ""), detail (≤ 9 words), drawing}`.
  `drawing` ∈ humanoid, arm_cube, motion, cup, interfaces, aircraft, chip, excavator, cell, quadruped, hand, document, graph, drone, stack.
  Give `video` to every verified story: video length doesn't matter, include all the important news (owner's call, 2026-12-14).
- Run `python scripts/common.py <today>` and fix every problem it prints.

## 4. Ship
Run: `python scripts/weekly.py <today>`
It renders the video, uploads it to YouTube, rebuilds and pushes the website (the full issue goes on the site with the
video embedded) and waits for the deploy. Email is turned off (`"send_email": false` in `config.json`) — don't send any.
Re-running is safe (finished steps are skipped). If a step fails, fix the cause and re-run.

## 5. Report
Finish with: issue URL, YouTube URL (or why it's missing), and any dropped items.
