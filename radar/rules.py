"""Board signals: plain arithmetic, no AI. The agent cannot change or hide these."""
import re

from .sprint import ticket_line

ACTIVE = {"In Progress", "In Review"}
KEY = re.compile(r"\b[A-Z][A-Z0-9]*-\d+\b")


def risk(signal, items, why, question, evidence, origin="rule"):
    return dict(signal=signal, items=list(items), why=why, question=question,
                evidence=evidence, origin=origin)


def board_signals(s: dict) -> list[dict]:
    ts = s["tickets"]
    active = [t for t in ts if t["status"] in ACTIVE]
    left = [t for t in ts if t["status"] != "Done"]
    ev = lambda group: [dict(source=t["key"], quote=ticket_line(t)) for t in group]
    keys = lambda group: [t["key"] for t in group]
    out = []

    queue = [t for t in active if t["status"] == "In Review" and t["days_in_status"] > 1]
    if len(queue) >= 3:
        out.append(risk("review_queue", keys(queue), f"{len(queue)} items have waited more than a day for review.",
                        "What would it take to get these reviewed today?", ev(queue)))
    else:
        queue = []
    for t in active:
        usual = s["median_days_by_status"].get(t["status"])
        if t.get("blocked"):
            out.append(risk("blocked", [t["key"]], f"Flagged blocked, {t['days_in_status']} days in this status.",
                            f"Who is chasing the blocker on {t['key']}, and when do we escalate?", ev([t])))
        elif usual and t["days_in_status"] > 1.5 * usual and t not in queue:
            out.append(risk("ageing_work", [t["key"]],
                            f"{t['days_in_status']} days in {t['status']}; {usual} is usual.",
                            f"What would help {t['key']} move?", ev([t])))
    if s["day"] >= 0.4 * s["length"]:
        for t in ts:
            if t["status"] == "To Do" and t["points"] >= 5:
                out.append(risk("big_item_not_started", [t["key"]],
                                f"{t['points']} points and not started on day {s['day']} of {s['length']}.",
                                f"Can we slice {t['key']}, or start it today?", ev([t])))
        if ts and all(t["status"] == "To Do" for t in ts):
            out.append(risk("nothing_started", keys(ts), f"The board shows nothing started on day {s['day']} of {s['length']}.",
                            "Is the board up to date? If it is, which one item should start today?", ev(ts)))
    if len(active) > s["wip_limit"]:
        out.append(risk("wip_over_limit", keys(active), f"{len(active)} items active, limit is {s['wip_limit']}.",
                        "Which item could we finish before starting anything else?", ev(active)))
    added = [t for t in ts if t.get("added_mid_sprint")]
    committed = sum(t["points"] for t in ts) - sum(t["points"] for t in added)
    if added and committed and sum(t["points"] for t in added) > 0.1 * committed:
        pts = sum(t["points"] for t in added)
        out.append(risk("scope_added", keys(added), f"{pts} points added to a {committed} point plan.",
                        "What did we agree to drop when this came in?", ev(added)))
    total = sum(t["points"] for t in left)
    # A one-person team always depends on one person, so that signal would only be noise.
    for role in sorted({t["role"] for t in left}) if s["team_size"] > 1 else []:
        mine = [t for t in left if t["role"] == role]
        if len(mine) >= 2 and sum(t["points"] for t in mine) > 0.4 * total:
            out.append(risk("single_role_dependency", keys(mine),
                            f"{sum(t['points'] for t in mine)} of {total} remaining points need one role.",
                            "Who else could pick up part of this work?", ev(mine)))
    off = [t for t in active if not t.get("linked_to_goal", True)]
    if active and len(active) - len(off) < 0.5 * len(active):
        out.append(risk("goal_drift", keys(off), f"{len(off)} of {len(active)} active items are not tied to the Sprint Goal.",
                        "Which of these can wait until next sprint?", ev(off)))
    return out


BLOCK = re.compile(r"\b(blocked (?:by|on)|stuck|can't|cannot|no access)\b", re.I)
DEPEND = re.compile(r"\b(waiting (?:on|for)|depends on|dependent on)\b", re.I)
CLEAR = re.compile(r"\b(not stuck|no blockers|unblocked|all good|moving again)\b", re.I)


def keyword_note_signals(s: dict) -> list[dict]:
    """The no-AI baseline for stand-up notes. It exists so the agent has something to beat."""
    flagged = {t["key"] for t in s["tickets"] if t.get("blocked")}
    latest = {}
    for n in sorted(s["notes"], key=lambda n: n["day"]):
        for key in KEY.findall(n["text"]):
            latest[key] = n
    out = []
    for key, n in latest.items():
        if key in flagged or CLEAR.search(n["text"]):
            continue
        signal = "hidden_dependency" if DEPEND.search(n["text"]) else "hidden_blocker" if BLOCK.search(n["text"]) else None
        if signal:
            out.append(risk(signal, [key], "The notes say this is held up, but the board does not show it.",
                            f"What does {key} need to move?", [dict(source=n["id"], quote=n["text"])], "keywords"))
    return out
