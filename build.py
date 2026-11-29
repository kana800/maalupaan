"""Build the site from the approved rows of a spreadsheet.

    venv\\Scripts\\python build.py                 # uses events.csv
    venv\\Scripts\\python build.py path\\to.xlsx    # a downloaded sheet
    venv\\Scripts\\python build.py <google-csv-url> # a published Google Sheet
    venv\\Scripts\\python build.py --check          # report only, write nothing

Pipeline: organiser -> Google Form -> Sheet -> you tick APPROVED -> this -> site.

CSV needs nothing beyond the standard library, and a Google Sheet published
with File > Share > Publish to web > CSV can be passed straight in as a URL,
so there's no download step. .xlsx additionally needs `pip install openpyxl`.

Only rows whose APPROVED column is yes/y/true/1/x are published. Anything else
— blank, "no", "pending" — is ignored, so the sheet is the approval queue.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

import generator

ROOT = Path(__file__).resolve().parent
DEFAULT_SHEET = ROOT / "events.csv"

TRUTHY = {"yes", "y", "true", "1", "x", "approved", "✓"}

# Sheet heading -> event field. Matching is case/space/punctuation-insensitive,
# so "Event name", "event_name" and "EVENT NAME" all land on `title`.
COLUMNS = {
    "title":            ["event name", "title", "event"],
    "date":             ["date", "start date", "event date"],
    "dateEnd":          ["end date", "last day", "date end"],
    "time":             ["start time", "time"],
    "timeEnd":          ["end time", "finish time"],
    "location":         ["venue", "location"],
    "city":             ["city", "town", "area"],
    "description":      ["description", "about", "details"],
    "price":            ["price", "ticket price", "cost"],
    "categories":       ["category", "categories", "type"],
    "link":             ["event link", "link", "url", "ticket link"],
    "image":            ["image", "image url", "poster"],
    "instaSrc":         ["instagram", "organiser instagram", "organizer instagram", "source"],
    "registrationLink": ["registration link", "signup link", "register"],
    "approved":         ["approved", "approve", "publish", "status"],
}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def _map_headers(headers: list[str]) -> dict[str, int]:
    """Resolve each field to a column index, by alias. Unmatched fields are absent."""
    norm = [_norm(h) for h in headers]
    out = {}
    for field, aliases in COLUMNS.items():
        for alias in aliases:
            if alias in norm:
                out[field] = norm.index(alias)
                break
    return out


def read_rows(source: str) -> tuple[list[str], list[list]]:
    """Return (headers, rows) from a CSV path, a CSV URL, or an .xlsx path."""
    if str(source).startswith(("http://", "https://")):
        with urllib.request.urlopen(str(source), timeout=30) as r:
            text = r.read().decode("utf-8-sig", errors="replace")
        rdr = list(csv.reader(io.StringIO(text)))
        return (rdr[0], rdr[1:]) if rdr else ([], [])

    path = Path(source)
    if not path.exists():
        sys.exit(f"Sheet not found: {path}\nExport the Google Sheet as CSV, or pass a published CSV URL.")

    if path.suffix.lower() in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
        except ImportError:
            sys.exit("Reading .xlsx needs openpyxl:  venv\\Scripts\\pip install openpyxl\n"
                     "Or export the sheet as CSV, which needs nothing.")
        ws = load_workbook(path, data_only=True).active
        rows = [[c if c is not None else "" for c in r] for r in ws.iter_rows(values_only=True)]
        return (list(rows[0]), rows[1:]) if rows else ([], [])

    with path.open(encoding="utf-8-sig", newline="") as f:
        rdr = list(csv.reader(f))
    return (rdr[0], rdr[1:]) if rdr else ([], [])


def _cell(row: list, idx: int | None) -> str:
    if idx is None or idx >= len(row):
        return ""
    v = row[idx]
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def _iso_date(v: str) -> str:
    """Accept the formats a sheet realistically produces. '' if unparseable."""
    v = v.strip()
    if not v:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d %b %Y", "%d %B %Y",
                "%Y/%m/%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(v.split(" ")[0] if fmt == "%Y-%m-%d" else v, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return ""


def to_event(row: list, cols: dict) -> tuple[dict | None, str]:
    """Build one event dict. Returns (event, problem) — event is None when unusable."""
    title = _cell(row, cols.get("title"))
    if not title:
        return None, "no title"

    iso = _iso_date(_cell(row, cols.get("date")))
    if not iso:
        return None, f"unreadable date ({_cell(row, cols.get('date')) or 'blank'})"

    cats = [c.strip() for c in re.split(r"[,;/|]", _cell(row, cols.get("categories"))) if c.strip()]
    if not cats:
        cats = ["Other"]

    d = datetime.strptime(iso, "%Y-%m-%d")
    ev = {
        "id":        "x_" + hashlib.md5(f"{title}:{iso}".encode()).hexdigest()[:12],
        "title":     title,
        "date":      iso,
        "dateEnd":   _iso_date(_cell(row, cols.get("dateEnd"))),
        "dateLabel": f"{d.strftime('%a')} {d.day} {d.strftime('%b')}",
        "time":      _cell(row, cols.get("time")),
        "timeEnd":   _cell(row, cols.get("timeEnd")),
        "location":  _cell(row, cols.get("location")),
        "city":      _cell(row, cols.get("city")),
        "description": _cell(row, cols.get("description")),
        "price":     _cell(row, cols.get("price")),
        "categories": cats,
        "category":  cats[0],
        "link":      _cell(row, cols.get("link")),
        "image":     _cell(row, cols.get("image")),
        "instaSrc":  _cell(row, cols.get("instaSrc")),
        "imageEmoji": "📅",
        "published": True,
        "archived":  False,
    }
    reg = _cell(row, cols.get("registrationLink"))
    if reg:
        ev["registrationRequired"] = True
        ev["registrationLink"] = reg
    return ev, ""


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--check"]
    check_only = "--check" in sys.argv
    source = args[0] if args else DEFAULT_SHEET

    headers, rows = read_rows(source)
    if not headers:
        sys.exit(f"No rows in {source}")
    cols = _map_headers(headers)

    missing = [f for f in ("title", "date", "approved") if f not in cols]
    if missing:
        sys.exit(f"Sheet is missing required column(s): {', '.join(missing)}\n"
                 f"Found headings: {', '.join(headers)}")

    approved, skipped, problems = [], 0, []
    for i, row in enumerate(rows, start=2):          # row 1 is the header
        if not any(str(c).strip() for c in row):
            continue
        if _norm(_cell(row, cols["approved"])) not in TRUTHY:
            skipped += 1
            continue
        ev, problem = to_event(row, cols)
        if ev is None:
            problems.append(f"row {i}: {problem}")
            continue
        approved.append(ev)

    today = date.today().isoformat()
    upcoming = [e for e in approved if (e["dateEnd"] or e["date"]) >= today]
    past     = [e for e in approved if (e["dateEnd"] or e["date"]) <  today]
    upcoming.sort(key=lambda e: (e["date"], e["title"]))
    past.sort(key=lambda e: e["date"], reverse=True)

    print(f"source   : {source}")
    print(f"rows     : {len(rows)}  approved {len(approved)}  not approved {skipped}")
    print(f"publish  : {len(upcoming)} upcoming, {len(past)} past")
    for p in problems:
        print(f"  SKIPPED {p}")

    if check_only:
        print("\n--check: nothing written.")
        return 1 if problems else 0

    print("\nBuilding…")
    errors = generator.build_site(upcoming, past)
    if errors:
        print(f"\n{len(errors)} page(s) failed.")
        return 1
    print("\nDone. Run deploy-site.bat to publish.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
