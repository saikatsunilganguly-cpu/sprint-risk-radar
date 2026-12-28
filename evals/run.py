"""Score the radar.  Run: python -m evals.run [--agent]"""
import argparse
import json
import os
from pathlib import Path

from radar.gate import NOTE_SIGNALS
from radar.run import scan
from radar.sprint import load_sprint

HERE = Path(__file__).parent


def match(want: dict, got: dict) -> bool:
    return want["signal"] == got["signal"] and (not want["items"] or bool(set(want["items"]) & set(got["items"])))


def score(want: list, got: list) -> tuple[int, list, list]:
    left, missed = list(got), []
    for w in want:
        hit = next((g for g in left if match(w, g)), None)
        left.remove(hit) if hit else missed.append(w)
    return len(want) - len(missed), missed, left


def evaluate(use_agent=False, model_for=lambda sid: None) -> dict:
    expected = json.loads((HERE / "expected.json").read_text(encoding="utf-8"))
    totals = {g: dict(planted=0, caught=0, missed=0, wrong=0) for g in ("board", "notes")}
    detail = {}
    for sid, want in expected.items():
        if use_agent:
            print(f"  checking {sid}", flush=True)
        got = scan(load_sprint(sid), use_agent, model_for(sid))["risks"]
        detail[sid] = {}
        for g in totals:
            pick = lambda rs: [r for r in rs if (r["signal"] in NOTE_SIGNALS) == (g == "notes")]
            caught, missed, wrong = score(pick(want), pick(got))
            t = totals[g]
            t["planted"] += len(pick(want)); t["caught"] += caught; t["missed"] += len(missed); t["wrong"] += len(wrong)
            detail[sid][g] = dict(missed=missed, wrong=[dict(signal=w["signal"], items=w["items"]) for w in wrong])
    return dict(mode="agent" if use_agent else "keyword baseline",
                model=os.environ.get("RADAR_MODEL") if use_agent else None, totals=totals, detail=detail)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--agent", action="store_true")
    a = p.parse_args()
    res = evaluate(a.agent)
    (HERE / f"results_{'agent' if a.agent else 'baseline'}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"Mode: {res['mode']}")
    for g, t in res["totals"].items():
        print(f"{g:6} planted {t['planted']:2}  caught {t['caught']:2}  missed {t['missed']:2}  wrong flags {t['wrong']:2}")
    for sid, d in res["detail"].items():
        for g in d:
            for kind in ("missed", "wrong"):
                for r in d[g][kind]:
                    print(f"  {sid} {kind:6} {r['signal']} {', '.join(r['items'])}")
