"""Sprint Risk Radar.  Run: streamlit run app.py"""
import csv
import html
import io
import os
from datetime import datetime

import streamlit as st

from radar import history
from radar.run import SHOW, scan
from radar.sprint import from_upload, list_real, list_sprints, load_real, load_sprint, privacy_problems


def clip_class(signal: str) -> str:
    """Which flight-strip clip color a signal gets. Color carries meaning: it is set once
    here from the signal name, never picked for looks."""
    s = signal.lower()
    if "block" in s:
        return "clip-blocked"
    if "queue" in s or "ageing" in s or "wip" in s:
        return "clip-queue"
    if "not_started" in s or "nothing_started" in s:
        return "clip-idle"
    if "scope" in s or "drift" in s or "depend" in s:
        return "clip-scope"
    return "clip-dflt"

st.set_page_config(page_title="Sprint Risk Radar", page_icon="📡", layout="centered")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
:root{
  --board:#1B2225; --rail:#232B2E; --rail-line:#30393D;
  --paper:#F2F0EB; --paper-dim:#E6E2D8;
  --ink:#22262A; --fog:#9FADA7; --off:#ECEFEA; --accent:#8FD6CF;
  --blocked:#B23A2E; --queue:#C98A2E; --idle:#5C6B73; --scope:#7A4FA0; --dflt:#8A8F94;
}
.stApp{background:var(--board)!important}
[data-testid="stHeader"]{background:transparent}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li, .stCaption{
  font-family:'IBM Plex Sans',sans-serif; color:var(--fog)}
h1{font-family:'JetBrains Mono',monospace!important;font-weight:700!important;letter-spacing:1px;
   text-transform:uppercase;color:var(--off)!important;text-shadow:none!important;
   border-bottom:3px solid var(--accent);padding-bottom:10px;display:inline-block}
h3{font-family:'JetBrains Mono',monospace!important;color:var(--off)!important;font-weight:700!important}
[data-testid="stWidgetLabel"] p{color:var(--fog)!important;font-family:'JetBrains Mono',monospace;font-size:0.82rem}

/* Sprint picker: channel tabs, not radio dots */
div[data-testid="stRadioGroup"]{gap:0}
label[data-testid="stRadioOption"]{background:var(--rail);border:1px solid var(--rail-line);
   margin-right:-1px;padding:6px 14px;font-family:'JetBrains Mono',monospace;font-size:0.8rem}
label[data-testid="stRadioOption"][data-selected="true"]{background:var(--paper);border-color:var(--accent);z-index:1;position:relative}
label[data-testid="stRadioOption"] p{color:var(--fog)}
label[data-testid="stRadioOption"][data-selected="true"] p{color:var(--ink)}
label[data-testid="stRadioOption"] > div:first-child{display:none}

/* Selectbox */
.react-aria-ComboBox button, .react-aria-ComboBox input{background:var(--rail)!important;
   border:1px solid var(--rail-line)!important;color:var(--off)!important;border-radius:2px!important;
   font-family:'JetBrains Mono',monospace!important}

/* Toggle */
div[data-testid="stCheckbox"] label:has(input:checked) div{background:var(--accent)!important;border-color:var(--accent)!important}

/* Buttons: rubber-stamp */
.stButton button{border-radius:2px!important;font-family:'JetBrains Mono',monospace;letter-spacing:0.5px;
   text-transform:uppercase;font-size:0.78rem}
[data-testid="stBaseButton-primary"]{background:var(--off)!important;color:var(--board)!important;border:none!important}
[data-testid="stBaseButton-primary"]:hover{background:var(--accent)!important}
[data-testid="stBaseButton-secondary"]{background:var(--paper)!important;color:var(--ink)!important;border:1px solid var(--ink)!important}
[data-testid="stBaseButton-secondary"]:hover{background:var(--paper-dim)!important;border-color:var(--accent)!important}

/* Risk strip (flight-strip card) */
.clip{display:none}
div[data-testid="stLayoutWrapper"]:has(.clip){background:var(--paper)!important;
   border:1px solid #cfc9b8!important;border-left-width:6px!important;border-radius:2px!important;box-shadow:none!important}
div[data-testid="stLayoutWrapper"]:has(.clip-blocked){border-left-color:var(--blocked)!important}
div[data-testid="stLayoutWrapper"]:has(.clip-queue){border-left-color:var(--queue)!important}
div[data-testid="stLayoutWrapper"]:has(.clip-idle){border-left-color:var(--idle)!important}
div[data-testid="stLayoutWrapper"]:has(.clip-scope){border-left-color:var(--scope)!important}
div[data-testid="stLayoutWrapper"]:has(.clip-dflt){border-left-color:var(--dflt)!important}
div[data-testid="stLayoutWrapper"]:has(.clip) [data-testid="stMarkdownContainer"] p,
div[data-testid="stLayoutWrapper"]:has(.clip) [data-testid="stMarkdownContainer"] b,
div[data-testid="stLayoutWrapper"]:has(.clip) [data-testid="stMarkdownContainer"] small,
div[data-testid="stLayoutWrapper"]:has(.clip) .quote,
div[data-testid="stLayoutWrapper"]:has(.clip) .quote b,
div[data-testid="stLayoutWrapper"]:has(.clip) [data-testid="stCaptionContainer"] p{color:var(--ink)!important}
.tag{display:inline-block;background:var(--ink);color:var(--paper);padding:2px 9px;font-weight:700;
   font-family:'JetBrains Mono',monospace;font-size:0.72rem;letter-spacing:0.5px}
.quote{border-left:3px solid var(--ink);padding:3px 10px;margin:6px 0;background:var(--paper-dim);
   overflow-wrap:anywhere;font-size:0.9rem}
.ask{font-size:1.05rem;font-weight:700}
</style>""", unsafe_allow_html=True)
esc = html.escape
state = st.session_state
state.setdefault("log", [])

st.title("Sprint Risk Radar")
st.write("Finds work that may be stuck, shows the evidence, and gives you a question to ask. You decide what happens next.")

source = st.radio("Sprint", ["Sample sprint", "Real sprint: RoboDad", "My sprint"], horizontal=True)
sprint, problem = None, None
if source == "Sample sprint":
    names = {i: f"{load_sprint(i)['title']}" for i in list_sprints()}
    sprint = load_sprint(st.selectbox("Choose a made-up sprint", list(names), format_func=names.get))
elif source.startswith("Real"):
    real_names = {i: load_real(i)["title"] for i in list_real()}
    sprint = load_real(st.selectbox("Choose a real snapshot", list(real_names), format_func=real_names.get))
    st.caption(sprint["about"])
else:
    st.info("Use role labels such as Dev-1, not names. Leave out client details.")
    goal = st.text_input("Sprint Goal")
    c = st.columns(4)
    day, length = c[0].number_input("Day", 1, 30, 4), c[1].number_input("Sprint length", 1, 30, 10)
    team, wip = c[2].number_input("Team size", 1, 30, 6), c[3].number_input("WIP limit", 1, 60, 6)
    board = st.file_uploader("Board export (CSV)", type="csv",
                             help="Columns: key, title, status, points, role, days_in_status. "
                                  "Optional yes/no: blocked, linked_to_goal, added_mid_sprint.")
    notes = st.text_area("Stand-up notes, one per line", placeholder="4, Dev-3: I can start once the platform team is ready.")
    if board:
        try:
            text = board.getvalue().decode("utf-8-sig")
            found = privacy_problems(text + "\n" + notes)
            if found:
                problem = f"Remove {' and '.join(found)} first."
            else:
                sprint = from_upload(text, notes, goal, day, length, team, wip)
        except (ValueError, UnicodeDecodeError) as e:
            problem = str(e)
if problem:
    st.error(problem)

ready = bool(os.environ.get("RADAR_API_KEY") and os.environ.get("RADAR_MODEL"))
use_agent = st.toggle("Let the AI agent read the stand-up notes", value=ready, disabled=not ready,
                      help="Sends this sprint to the model provider you set up.")
if not ready:
    st.caption("AI agent is off: no model is set up. The board rules and a simple keyword check still run, on this computer only.")

current = (repr(sprint), use_agent)
if st.button("Scan sprint", type="primary", disabled=sprint is None):
    try:
        with st.spinner("Reading the sprint..."):
            state.result, state.sprint, state.scanned = scan(sprint, use_agent), sprint, current
            state.choice = {}
    except Exception as e:  # the model or network can fail; say so and keep the app usable
        state.pop("result", None)
        st.error(f"The scan did not finish ({type(e).__name__}). Nothing was saved. Turn the agent off to use the rules only.")

if "result" in state and state.scanned == current:
    res, s = state.result, state.sprint
    risks = res["risks"]
    st.subheader(f"Day {s['day']} of {s['length']}: {s['title']}")
    if s["goal"]:
        st.write(f"**Sprint Goal:** {s['goal']}")
    if res["stopped"]:
        st.warning(res["stopped"])
    if not risks:
        st.success("Nothing looks stuck today.")
    if len(risks) > SHOW:
        st.caption(f"Showing the top {SHOW} of {len(risks)}. Raise two at most at the Daily Scrum.")
    for i, r in enumerate(risks[:SHOW]):
        with st.container(border=True):
            found_by = {"agent": "AI agent, from the notes", "keywords": "keyword check, from the notes"}.get(r["origin"], "rule, from the board")
            quotes = "".join(f"<div class='quote'><b>{esc(e['source'])}</b> {esc(e['quote'])}</div>" for e in r["evidence"][:3])
            more = f"<small>and {len(r['evidence']) - 3} more</small>" if len(r["evidence"]) > 3 else ""
            st.markdown(f"<i class='clip {clip_class(r['signal'])}'></i>", unsafe_allow_html=True)
            st.markdown(f"<span class='tag'>{esc(r['signal'].replace('_', ' '))}</span> "
                        f"<b>{esc(', '.join(r['items']))}</b><p>{esc(r['why'])}</p>{quotes}{more}"
                        f"<p class='ask'>Ask: {esc(r['question'])}</p><small>Found by: {found_by}</small>",
                        unsafe_allow_html=True)
            past = history.similar(" ".join([r["why"]] + [e["quote"] for e in r["evidence"][:3]]), 1, 0.2)
            if past:
                st.caption(f"Similar example: {past[0]['risk']}. What helped: {past[0]['what_helped']}.")
            if i in state.choice:
                st.write(f"**{state.choice[i]}**")
            else:
                a, b, _ = st.columns([1, 1, 2])
                for col, label in ((a, "Raise it"), (b, "Not a risk")):
                    if col.button(label, key=f"{label}{i}", use_container_width=True):
                        state.choice[i] = label
                        state.log.append(dict(time=datetime.now().isoformat(timespec="seconds"), sprint=s["id"],
                                              signal=r["signal"], items=" ".join(r["items"]), found_by=r["origin"], decision=label))
                        st.rerun()
    if use_agent:
        with st.expander(f"What the agent did: {len(res['steps'])} tool calls, {len(res['rejected'])} proposals rejected"):
            for x in res["steps"]:
                st.text(f"{x['tool']}  {x['args']}")
            for x in res["rejected"]:
                st.text(f"Rejected {x['items']}: {'; '.join(x['problems'])}")
if state.log:
    buf = io.StringIO()
    w = csv.DictWriter(buf, state.log[0])
    w.writeheader()
    w.writerows(state.log)
    st.download_button("Download my decisions (CSV)", buf.getvalue(), "decisions.csv", "text/csv")
