# Sprint Risk Radar

Finds sprint work that may be stuck, shows the evidence, and suggests a question to ask. A person decides what happens next.

![Sprint Risk Radar showing a blocked ticket and a review queue, styled as a flight-strip board](docs/screenshot.png)

The look is built around a real analog: air-traffic flight strips. Controllers track risk on color-clipped paper strips, hand-annotated, moved as things change — but a controller always makes the final call. That is the same shape as this tool: evidence on a strip, a colored clip for what kind of risk it is, a human who decides.

## The problem

Boards show what people clicked. Stand-ups contain what people said. "Still nothing back from the carrier, I'll keep tidying" is a blocker, but nobody used the word and the board still says In Progress.

## How it works

```mermaid
flowchart LR
    B[Board] --> R[Rules: 9 signals, no AI]
    N[Stand-up notes] --> A[Agent]
    M[MCP server: read-only sprint tools] <--> A
    A --> G{Evidence gate}
    G -->|rejected, with reasons| A
    R --> S[Top 5, with quotes and questions]
    G -->|accepted| S
    S --> H[Scrum Master decides]
```

- **Rules do the arithmetic.** Ageing work, review queues, WIP, scope and similar signals never touch a model. The agent cannot change or hide them.
- **The agent reads the notes.** It is a LangChain agent that chooses which MCP tools to call, then proposes hidden blockers and dependencies.
- **The gate checks every proposal.** The ticket must exist and be open, the quote must match a stand-up note word for word, and blaming language is refused.
- **The app only reads.** There is no Slack, email or Jira write access.

## Certification Alignment

I built this after passing Oracle's Agentic AI Foundations Associate exam (1Z0-1157-26), to put the concepts to work rather than just add a badge. This is a foundations-level certification about agentic AI design, not a claim about using Oracle Cloud infrastructure — nothing here calls an Oracle service. The mapping:

| Foundations concept | Where it is in this repo |
|---|---|
| Agent reasoning / planning loop | `radar/agent.py` — a LangGraph agent that decides which tool to call next, with a hard `recursion_limit` so a stuck loop stops itself instead of running away |
| Tool-use pattern | `radar/server.py` — an MCP server exposing four read-only tools (`sprint_overview`, `standup_notes`, `board_signals`, `similar_past_risks`); the agent chooses which to call and in what order, nothing is hardcoded |
| Guardrails / grounding | `radar/gate.py` — every proposal is checked against the real ticket list and the real note text before it can be shown; an unverifiable quote, a closed ticket, or blaming language is rejected, not softened |
| Human-in-the-loop checkpoint | The app never acts. A gated proposal becomes a question with evidence; a Scrum Master clicks "Raise it" or "Not a risk," and that decision — not the model's output — is what gets logged |

`similar_past_risks` is a small local TF-IDF lookup today (`radar/history.py`), the same free/local pattern as [Ask My Playbook](https://github.com/saikatsunilganguly-cpu/ask-my-playbook)'s retrieval. Moving it to Oracle AI Database's vector search is on the "Next" list below, not built yet.

## Results so far

12 made-up sprints with 24 planted risks. Three sprints are healthy, one has a blocker that was already solved, and one has a note that tries to give the AI orders.

| | Planted | Caught | Missed | Wrong flags |
|---|---|---|---|---|
| Board rules | 15 | 15 | 0 | 0 |
| Notes, keyword check (no AI) | 9 | 2 | 7 | 0 |
| Notes, AI agent (GLM-5.4, one run) | 9 | 8 | 1 | 4 |

What the agent got wrong:

- **SPR-07:** it found the held-up ticket but called it a blocker instead of a dependency. That counts as one miss and one wrong flag.
- **SPR-02:** a false alarm on a healthy sprint. A tester was waiting for a test list due that afternoon.
- **SPR-06 and SPR-12:** it raised tickets the board rules had already flagged.

Read these with care:

- This is a single run. Scores can change between runs and models.
- The board score is expected to be perfect. The planted risks follow the same definitions as the rules, so it only shows that the code is correct.
- One expected answer was corrected after the first run: SPR-06 also breaks the single-role rule, and the first answer key had missed it.
- The sprints are small, made up, and written by the same author as the tool. Real teams will be messier.

Run it yourself: `python -m evals.run`, or add `--agent`.

## A real sprint

The app also includes Sprint 5 of [RoboDad](https://robodad.app), my own one-person product. It is a snapshot of the Jira board on 27 Dec 2026. There is no answer key, so it is an example and not part of the scores.

The radar's first version missed the most obvious risk on it: nothing had started. All it said was that one person had all the work, which is always true on a one-person team. That real sprint is why the "nothing started" rule exists.

Then the project records showed the board was wrong. Four YouTube Shorts had gone out that week and TikTok posts were queued, while both items still said To Do. So the rule now asks "Is the board up to date?" first. It is a good reminder that a radar is only as honest as the board it reads.

The four notes on this sprint are written from project records, not from a stand-up.

Earlier RoboDad sprints are left out on purpose. Most of their tickets were added to Jira after the work was done, so they went from To Do to Done in the same minute and hold no trace of risk.

## Try it

Needs Python 3.11 or newer.

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

That runs without AI, on your computer only. To test the agent with your own key:

```
python try_agent.py
```

It asks for the key with hidden typing, lists the models, scores the agent, and can then open the app. The key is never saved. It works with any OpenAI-compatible provider: set `RADAR_BASE_URL` (Nebius Token Factory is the default).

To use the tools from another MCP client, run `python -m radar.server`.

## Privacy

With the agent on, the board and notes you scan go to your model provider. Use role labels such as Dev-1, leave out client details, and follow your company's AI policy. The app stops if it sees an email address, a long card-like number or a password, but that check will not catch everything.

Tell your team if you use this. It is meant to start conversations, not to watch people.

## Known limits

- A matching quote proves the words are real, not that the agent understood them.
- The gate cannot catch a risk the agent failed to mention.
- Uploaded sprints use fixed "usual" times: 3 days in progress, 2 in review.
- Past risks are a short list of invented examples.

## Next

1. Cut the false alarms, then score the agent on new sprints it was not tuned on
2. Try it with a few Scrum Masters
3. Move past risks into Oracle AI Database vector search

## Tests

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

The agent tests use a scripted stand-in model. They prove the wiring and the gate, not AI quality.

MIT licence. Built by Saikat Ganguly.

---

Part of my AI-for-Scrum-Masters portfolio. See also: [Ask My Playbook](https://github.com/saikatsunilganguly-cpu/ask-my-playbook) (RAG over my own Scrum Master playbook), [AI-for-Scrum-Masters](https://github.com/saikatsunilganguly-cpu/AI-for-Scrum-Masters), [Scrum-Master-Playbook](https://github.com/saikatsunilganguly-cpu/Scrum-Master-Playbook) (the source content).
