"""Load a sprint and turn it into quotable text sources."""
import csv
import io
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
YES = {"yes", "true", "1", "y"}
REQUIRED = {"key", "title", "status", "points", "role", "days_in_status"}


REAL = "ROBODAD-5"  # the default real sprint. Real data has no answer key, so it is never scored.


def list_real() -> list[str]:
    return sorted(p.stem for p in (DATA / "real").glob("*.json"))


def load_real(real_id: str = REAL) -> dict:
    return json.loads((DATA / "real" / f"{real_id}.json").read_text(encoding="utf-8"))


def list_sprints() -> list[str]:
    return sorted(p.stem for p in (DATA / "sprints").glob("*.json"))


def load_sprint(sprint_id: str) -> dict:
    if sprint_id not in list_sprints():
        raise ValueError(f"Unknown sprint {sprint_id!r}. Known: {', '.join(list_sprints())}")
    return json.loads((DATA / "sprints" / f"{sprint_id}.json").read_text(encoding="utf-8"))


def ticket_line(t: dict) -> str:
    bits = [t["title"], t["status"], f"{t['points']} points", t["role"],
            f"{t['days_in_status']} days in status"]
    if t.get("blocked"):
        bits.append("flagged blocked")
    if not t.get("linked_to_goal", True):
        bits.append("not linked to Sprint Goal")
    if t.get("added_mid_sprint"):
        bits.append("added mid-sprint")
    return " | ".join(bits)


def sources(sprint: dict) -> dict[str, str]:
    """Everything a risk may quote, by id: ticket keys and note ids."""
    out = {t["key"]: ticket_line(t) for t in sprint["tickets"]}
    out.update({n["id"]: n["text"] for n in sprint["notes"]})
    return out


def privacy_problems(text: str) -> list[str]:
    """Obvious things that should not leave your machine. A net, not a guarantee."""
    found = []
    if re.search(r"[\w.+-]+@[\w-]+\.\w+", text):
        found.append("an email address")
    if re.search(r"\b(?:\d[ -]?){13,19}\b", text):
        found.append("a long number that could be a card or account")
    if re.search(r"(?i)\b(api[_ -]?key|password|secret)\s*[:=]\s*\S+", text):
        found.append("something that looks like a password or key")
    return found


def from_upload(csv_text: str, notes_text: str, goal: str, day: int, length: int,
                team_size: int, wip_limit: int) -> dict:
    """Build a sprint from a board CSV and notes written as 'day, role: text' per line."""
    rows = list(csv.DictReader(io.StringIO(csv_text.lstrip("\ufeff"))))
    missing = REQUIRED - set(rows[0] if rows else [])
    if missing:
        raise ValueError(f"The CSV needs these columns: {', '.join(sorted(missing))}")
    tickets = []
    for n, r in enumerate(rows, 2):
        try:
            points, days = float(r["points"] or 0), float(r["days_in_status"] or 0)
        except ValueError:
            raise ValueError(f"CSV row {n}: points and days_in_status must be numbers") from None
        flag = lambda k, d="no": (r.get(k) or d).strip().lower() in YES
        tickets.append(dict(key=r["key"].strip(), title=r["title"].strip(), status=r["status"].strip(),
                            points=int(points) if points == int(points) else points,
                            role=r["role"].strip(), days_in_status=int(days) if days == int(days) else days,
                            blocked=flag("blocked"), linked_to_goal=flag("linked_to_goal", "yes"),
                            added_mid_sprint=flag("added_mid_sprint")))
    notes = []
    for line in filter(str.strip, notes_text.splitlines()):
        m = re.match(r"\s*(?:day\s*)?(\d+)\s*,\s*([^:]+):\s*(.+)", line, re.I)
        if not m:
            raise ValueError(f"Write notes as 'day, role: what they said'. Could not read: {line.strip()[:60]}")
        notes.append(dict(id=f"N{len(notes) + 1}", day=int(m[1]), role=m[2].strip(), text=m[3].strip()))
    return dict(id="UPLOAD", title="Your sprint", goal=goal, day=day, length=length, team_size=team_size,
                wip_limit=wip_limit, median_days_by_status={"In Progress": 3, "In Review": 2},
                tickets=tickets, notes=notes)
