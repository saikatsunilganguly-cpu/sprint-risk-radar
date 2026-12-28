"""MCP server: read-only sprint tools for any MCP client.  Run: python -m radar.server"""
import json
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from . import history, rules
from .sprint import list_sprints, load_sprint, ticket_line

mcp = FastMCP("sprint-risk-radar", log_level="WARNING")


def _load(sprint_id: str) -> dict:
    extra = os.environ.get("RADAR_SPRINT_FILE")  # an uploaded sprint, set by the app
    if extra and sprint_id == "UPLOAD":
        return json.loads(Path(extra).read_text(encoding="utf-8"))
    return load_sprint(sprint_id)


@mcp.tool()
def list_available_sprints() -> list[str]:
    """List the sample sprints."""
    return list_sprints()


@mcp.tool()
def sprint_overview(sprint_id: str) -> str:
    """Sprint Goal, current day, and one line per ticket."""
    s = _load(sprint_id)
    lines = [f"Goal: {s['goal']}", f"Day {s['day']} of {s['length']}. Team of {s['team_size']}. WIP limit {s['wip_limit']}."]
    return "\n".join(lines + [f"{t['key']}: {ticket_line(t)}" for t in s["tickets"]])


@mcp.tool()
def standup_notes(sprint_id: str, ticket: str = "") -> str:
    """Stand-up notes in day order. Pass a ticket key for notes that mention it or come from its role."""
    s = _load(sprint_id)
    role = next((t["role"] for t in s["tickets"] if t["key"] == ticket), None)
    ns = [n for n in s["notes"] if not ticket or ticket in n["text"] or n["role"] == role]
    return "\n".join(f"[{n['id']}] day {n['day']}, {n['role']}: {n['text']}" for n in ns) or "No notes."


@mcp.tool()
def board_signals(sprint_id: str) -> str:
    """Risks the rules already found from the board. Do not repeat these."""
    found = rules.board_signals(_load(sprint_id))
    return "\n".join(f"{r['signal']}: {', '.join(r['items'])} - {r['why']}" for r in found) or "None."


@mcp.tool()
def similar_past_risks(description: str) -> str:
    """What helped last time something like this happened."""
    return "\n".join(f"{p['risk']} -> {p['what_helped']}" for p in history.similar(description)) or "Nothing similar on file."


if __name__ == "__main__":
    mcp.run()
