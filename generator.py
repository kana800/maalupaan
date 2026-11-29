"""Static site generator — extracted from the old Flask app.

No Flask, no database, no network. Give it a list of event dicts and it
renders templates/ into site/.

A template is plain HTML with two hooks:
  <!--#include "_nav.html"-->     resolved from the template's own directory
  const EVENTS = /*EVENTS_PLACEHOLDER*/[];   replaced with the event JSON
and any `const LAST_UPDATED = "...";` is rewritten with the build time.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent

TEMPLATE_PATH       = ROOT / "templates/template.html"
OUTPUT_HTML         = ROOT / "site/index.html"
EVENTS_JSON         = ROOT / "site/events.json"
DIARY_TEMPLATE      = ROOT / "templates/diary-template.html"
OUTPUT_DIARY        = ROOT / "site/diary.html"
PAST_TEMPLATE       = ROOT / "templates/past-template.html"
OUTPUT_PAST         = ROOT / "site/past.html"
FEED_TEMPLATE       = ROOT / "templates/feed-template.html"
OUTPUT_FEED         = ROOT / "site/feed.html"
GET_LISTED_TEMPLATE = ROOT / "templates/get-listed-template.html"
OUTPUT_GET_LISTED   = ROOT / "site/get-listed.html"


def fmt_date() -> str:
    n = datetime.now()
    return f"{n.day} {n.strftime('%b %Y')}, {n.strftime('%I:%M %p').lstrip('0')}"


def resolve_includes(content: str, base_dir: Path) -> str:
    """Resolve <!--#include "filename"--> directives in a template."""
    def _replacer(m):
        fpath = base_dir / m.group(1).strip()
        if fpath.exists():
            return fpath.read_text(encoding="utf-8")
        return f"<!-- include not found: {m.group(1).strip()} -->"
    return re.sub(r'<!--\s*#include\s+"([^"]+)"\s*-->', _replacer, content)


def rebuild_html(template_path: Path, output_path: Path, events: list, now_s: str,
                 require_events: bool = True) -> str | None:
    """Render one template. Returns an error string on failure, None on success."""
    if not template_path.exists():
        return f"Template not found: {template_path}"
    try:
        tmpl = resolve_includes(template_path.read_text(encoding="utf-8"), template_path.parent)
        if "/*EVENTS_PLACEHOLDER*/[]" in tmpl:
            # Minified: this payload ships inside every page, so indentation is pure weight.
            tmpl = tmpl.replace("/*EVENTS_PLACEHOLDER*/[]",
                                json.dumps(events, separators=(",", ":"), ensure_ascii=False))
        elif require_events:
            return (f"Placeholder '/*EVENTS_PLACEHOLDER*/[]' not found in {template_path.name}. "
                    f"The template needs exactly: const EVENTS = /*EVENTS_PLACEHOLDER*/[];")
        out = re.sub(r'const LAST_UPDATED\s*=.*?;', f'const LAST_UPDATED = "{now_s}";', tmpl)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(out, encoding="utf-8")
        return None
    except Exception as e:
        import traceback
        return f"{type(e).__name__}: {e}\n{traceback.format_exc()[-400:]}"


def build_site(events: list, past: list | None = None) -> list[str]:
    """Render every page. Returns a list of error strings (empty when all good)."""
    past = past if past is not None else []
    now_s = fmt_date()

    EVENTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    EVENTS_JSON.write_text(json.dumps(events, separators=(",", ":"), ensure_ascii=False),
                           encoding="utf-8")
    print(f"  ok   {EVENTS_JSON.name}")
    shutil.copy2(ROOT / "favicon.svg", EVENTS_JSON.parent / "favicon.svg")  # pages link to it relatively

    jobs = [
        (TEMPLATE_PATH,       OUTPUT_HTML,       events, True),
        (DIARY_TEMPLATE,      OUTPUT_DIARY,      events, True),
        (FEED_TEMPLATE,       OUTPUT_FEED,       events, True),
        (GET_LISTED_TEMPLATE, OUTPUT_GET_LISTED, [],     False),
        (PAST_TEMPLATE,       OUTPUT_PAST,       past,   False),
    ]
    errors = []
    for tpl, out, evs, require in jobs:
        if not tpl.exists():
            print(f"  skip {out.name} (no template)")
            continue
        err = rebuild_html(tpl, out, evs, now_s, require_events=require)
        if err:
            errors.append(f"{out.name}: {err}")
            print(f"  FAIL {out.name}: {err}")
        else:
            print(f"  ok   {out.name}")
    return errors
