"""The evidence gate. Nothing the model proposes is shown unless it passes here."""
import re

from .sprint import sources

NOTE_SIGNALS = {"hidden_blocker", "hidden_dependency"}
BLAME = re.compile(r"\b(lazy|fault|blame|incompetent|underperform\w*|careless|not pulling|should have)\b", re.I)
norm = lambda x: re.sub(r"\s+", " ", x).strip().lower()


def check(sprint: dict, risk: dict) -> list[str]:
    """Reasons to reject. An empty list means the risk may be shown to a person."""
    bad, src = [], sources(sprint)
    tickets = {t["key"]: t for t in sprint["tickets"]}
    notes = {n["id"]: n for n in sprint["notes"]}
    if risk.get("signal") not in NOTE_SIGNALS:
        bad.append(f"signal must be one of {sorted(NOTE_SIGNALS)}; board signals come from the rules")
    items = risk.get("items") or []
    if not items:
        bad.append("name at least one ticket")
    for k in items:
        if k not in tickets:
            bad.append(f"{k} is not in this sprint")
        elif tickets[k]["status"] == "Done":
            bad.append(f"{k} is already done")
    cited = []
    for e in risk.get("evidence") or []:
        text = src.get(e.get("source"))
        quote = norm(e.get("quote", ""))
        if text is None:
            bad.append(f"source {e.get('source')!r} does not exist")
        elif len(quote) < 12 or quote not in norm(text):
            bad.append(f"that quote is not in {e['source']}; copy at least 12 characters exactly")
        elif e["source"] in notes:
            cited.append(notes[e["source"]])
    if not cited:
        bad.append("quote at least one stand-up note")
    for k in items:
        if k in tickets and cited and not any(
                re.search(rf"\b{re.escape(k)}\b", n["text"]) or n["role"] == tickets[k]["role"] for n in cited):
            bad.append(f"no quoted note is about {k}")
    if not str(risk.get("question", "")).strip().endswith("?"):
        bad.append("the question must end with a question mark")
    if BLAME.search(f"{risk.get('why', '')} {risk.get('question', '')}"):
        bad.append("describe the work, never blame a person")
    return bad
