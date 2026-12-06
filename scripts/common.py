"""Shared helpers: paths, config, issue loading, validation."""
import json
import os
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
ISSUES_DIR = CONTENT / "issues"
OUT = ROOT / "out"

SECTION_ORDER = ["top", "research", "robots", "infra", "opensource", "money", "policy", "watch"]
SECTION_TITLES = {
    "top": "Top story",
    "research": "Research papers",
    "robots": "Humanoids & robots",
    "infra": "Models, chips & infrastructure",
    "opensource": "Open-source robots",
    "money": "Money",
    "policy": "Policy & geopolitics",
    "watch": "One to watch next week",
}
DRAWINGS = {"humanoid", "arm_cube", "motion", "cup", "interfaces", "aircraft", "chip",
            "excavator", "cell", "quadruped", "hand", "document", "graph", "drone", "stack"}


def load_config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def load_env():
    """Read KEY=VALUE lines from .env (never committed) into a dict, falling back to os.environ."""
    env = dict(os.environ)
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def issue_path(d):
    return ISSUES_DIR / f"{d}.json"


def load_issue(d):
    return json.loads(issue_path(d).read_text(encoding="utf-8"))


def save_issue(issue):
    issue_path(issue["date"]).write_text(
        json.dumps(issue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def all_issues():
    """All issues, newest first."""
    out = []
    for p in sorted(ISSUES_DIR.glob("*.json"), reverse=True):
        out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


def latest_issue_date():
    files = sorted(ISSUES_DIR.glob("*.json"))
    return files[-1].stem if files else None


def stories(issue):
    """Flat list of (section_key, item) in reading order."""
    secs = {s["key"]: s for s in issue["sections"]}
    for key in SECTION_ORDER:
        for item in secs.get(key, {}).get("items", []):
            yield key, item


def date_title(issue):
    """Issue name, e.g. "Dec 7, 2026" (the issue's publication date)."""
    d = date.fromisoformat(issue["date"])
    return f"{d:%b} {d.day}, {d.year}"


def subject(issue):
    return f"Physical AI Weekly — {date_title(issue)}"


def validate(issue):
    """Return a list of problems; empty list means OK."""
    errs = []
    for f in ("number", "date", "week_label", "subject_hook", "sections"):
        if f not in issue:
            errs.append(f"missing field: {f}")
    try:
        date.fromisoformat(issue.get("date", ""))
    except ValueError:
        errs.append("date must be YYYY-MM-DD")
    keys = [s.get("key") for s in issue.get("sections", [])]
    for k in keys:
        if k not in SECTION_ORDER:
            errs.append(f"unknown section key: {k}")
    if "top" not in keys or not next((s for s in issue["sections"] if s["key"] == "top"), {}).get("items"):
        errs.append("top story missing")
    for key, it in stories(issue):
        where = f"[{key}] {it.get('headline', '?')[:50]}"
        for f in ("headline", "summary", "source", "outlet"):
            if not it.get(f):
                errs.append(f"{where}: missing {f}")
        if not re.match(r"^https?://", it.get("source", "")):
            errs.append(f"{where}: source must be a full URL")
        v = it.get("video")
        if v and v.get("drawing") not in DRAWINGS:
            errs.append(f"{where}: video.drawing must be one of {sorted(DRAWINGS)}")
    bp = issue.get("build_pick")
    if bp:
        for f in ("name", "summary", "cost", "difficulty", "link"):
            if not bp.get(f):
                errs.append(f"build_pick: missing {f}")
    return errs


if __name__ == "__main__":
    import sys
    d = sys.argv[1] if len(sys.argv) > 1 else latest_issue_date()
    problems = validate(load_issue(d))
    print("\n".join(problems) if problems else f"{d}: OK")
    sys.exit(1 if problems else 0)
