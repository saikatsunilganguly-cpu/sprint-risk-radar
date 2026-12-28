"""Put it together.  Run: python -m radar.run SPR-01 [--agent]"""
import argparse

from . import agent, rules
from .sprint import list_sprints, load_sprint

SHOW = 5


def rank(sprint: dict, risks: list[dict]) -> list[dict]:
    """Sprint Goal first, then hidden risks, then the longest wait."""
    t = {x["key"]: x for x in sprint["tickets"]}
    return sorted(risks, key=lambda r: (
        not any(t[k].get("linked_to_goal", True) for k in r["items"]),
        r["signal"] not in {"hidden_blocker", "hidden_dependency", "blocked"},
        -max((t[k]["days_in_status"] for k in r["items"]), default=0)))


def scan(sprint: dict, use_agent: bool = False, model=None) -> dict:
    board = rules.board_signals(sprint)
    extra = dict(risks=rules.keyword_note_signals(sprint), rejected=[], steps=[], stopped=None)
    if use_agent:
        extra = agent.investigate(sprint, model)
    return dict(extra, risks=rank(sprint, board + extra["risks"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("sprint", choices=list_sprints())
    p.add_argument("--agent", action="store_true", help="read the notes with the AI agent")
    a = p.parse_args()
    s = load_sprint(a.sprint)
    result = scan(s, a.agent)
    print(f"SPRINT RISK RADAR | {s['title']} | day {s['day']} of {s['length']}\n")
    if not result["risks"]:
        print("Nothing looks stuck today.")
    for i, r in enumerate(result["risks"][:SHOW], 1):
        print(f"{i}. {r['signal'].replace('_', ' ')}: {', '.join(r['items'])}\n   {r['why']}\n   Ask: {r['question']}")
        print(f"   Evidence [{r['evidence'][0]['source']}]: {r['evidence'][0]['quote']}\n")
    if len(result["risks"]) > SHOW:
        print(f"{len(result['risks']) - SHOW} more not shown.")
    if result["stopped"]:
        print(result["stopped"])
