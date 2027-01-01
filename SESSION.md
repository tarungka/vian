# Vian: Working Session Context

This file is the project's shared memory. It holds the user's intent and
decisions, so that any session (human or agent) can pick up where the last one
left off.

**How to use this file**
- **Rule (user, 2026-12-16): this file captures the user's intent and
  decisions, not every message.** Project context lives here, not in other
  files such as `CLAUDE.md`.
- Read it at the start of every session.
- Add new intent, requirements and decisions as they come up, with the date.
- Keep the user's intent in their own words where possible; label anything
  inferred as an assumption.

---

## Vision

Build a **really robust, ambitious AI harness** that is **model-agnostic**.

(User, 2026-12-16)

## Core requirements (as stated)

1. **Model-agnostic.** The harness must not be tied to any one model or provider.
2. **Supports many kinds of AI architecture**, not only LLMs:
   - LLMs (large language models)
   - Decision models (removed from the loop design, 2026-12-31)
   - Any other kind of AI architecture
3. **Robust.** Reliability is a first-class goal.

## Prior art

### mononest agent harness (`develop`, `c02e2009012`, studied 2026-12-18)

The user's existing agent harness, studied as a reference for vian. The user
confirmed (2026-12-21) that "the AI harness in mononest" means
`libs/agent-sdk`, `libs/agents` and `libs/llm`. It runs two harnesses side by
side:

- **Legacy `libs/agents`.** Built on the OpenAI Agents SDK. Serves almost all
  live traffic. A 2.7k-line orchestrator class mixes persistence, locks,
  guardrails and routing.
- **New `libs/agent-sdk/*` ("Agency Runtime v1").** A framework-free core
  behind ports. Only onboarding chat uses it in production. Its one real
  runtime, `OpenAiAgentsRuntime`, wraps the legacy OpenAI runner.
- **`libs/llm`.** A separate client layer covering 6 vendors (OpenAI,
  Anthropic, Gemini, SambaNova, Groq, Perplexity). It is not connected to the
  agent runtime.

**Worth carrying into vian** (candidates, not yet decided):
- A core with no framework or vendor imports, enforced by lint. Runtime,
  memory, approvals and storage sit behind ports.
- Failures returned as values (discriminated unions), not thrown.
- Each tool call records whether its effect was applied or uncertain. A run is
  never retried once an effect is applied or uncertain.
- Human approval bound to the tool plus a digest of its arguments, redeemable
  once. Changed arguments trigger a new pause.
- Tool context passed explicitly. The tenant comes from the actor, never from
  tool arguments.
- Multiple agents: delegation, handoff (with a state machine) and parallel
  fan-out are kept separate. Each execution tree shares one budget and one
  deadline.
- Memory promotion policy: what a model says is a proposal, not a fact.
- Embedding profiles and datasets pinned to a model version.
- Tiered, state-seeded evals with a CI gate (`libs/agent-eval`).

**Mistakes to avoid** (these speak directly to vian's model-agnostic goal):
- The model interface (`ModelRuntimeRequest`) assumes a prompt and tools:
  instructions, a task string and text streaming. It can't express
  classifiers, decision models or rules engines.
- Only one real runtime exists, so being model-agnostic was never tested.
  Build at least two very different runtimes early.
- Retries, fallback models and stream watchdogs live inside the OpenAI adapter.
  They belong in the engine.
- No durability: agency state is in-process, and checkpoints sit in a side
  jsonb column. Resume after approval is still refused in production
  (`pending-approval.authorizer.ts:88`, open item O19).
- Docs drift from the code (the architecture doc still says "not wired").
- Two harnesses run in parallel, and the migration never finishes.

### Landscape research (2026-12-21)

The user asked for a thorough survey of the most popular, robust and capable
agent harnesses and orchestrators, including rex and herdr, and one dissection
artifact per project.

- Report: `reports/Agent harnesses and orchestrators.md`. Research notes are in
  `research_notes/Agent harnesses and orchestrators/`.
- 46 artifacts, one per project: links in `ARTIFACTS.md`, page sources
  in `artifacts/<slug>/index.html`.
- "rex" was identified as Superlogical's Rex terminal workspace. This is
  likely but **unconfirmed by the user**.

**Key takeaways for vian** (candidates, not yet decided):
- The leading frameworks have converged on one design. A run is a typed graph
  where any function can be a node and an LLM agent is just one node type.
  Each step is saved as it completes, approvals pause a run and survive
  restarts, tools go through MCP and traces through OpenTelemetry.
- Every major SDK broke its session format within about a year. vian should
  own its run and session schema and treat each SDK as an adapter.
- Durable engines (Temporal, Restate, DBOS, Inngest, Hatchet) work the same
  way: they record each completed model or tool call and skip it on recovery,
  which requires idempotency keys. Recommended: a pure loop that runs from its
  journal, with Postgres as the default store and Temporal or Restate adapters.
- **Decision models.** These are fast, typed classifiers that return
  probabilities. Interfaces for them now exist in Vercel AI SDK
  (`DecisionModelV4`), Pydantic AI, Strands, OpenHands, Mastra, DSPy and
  Google ADK. This corrects the report, which calls them rare. They usually
  sit beside the loop, not inside it. None of these frameworks has one
  interface covering LLMs, classifiers, rules engines and RL policies, and
  that gap is vian's opening.
- Supervisors such as herdr and Rex have a long-lived daemon that owns the
  processes, resume tokens and an open status protocol (OSC 7501 and 7577).

### Agent loop research (2026-12-21)

The user asked how agent loops are implemented, what problems each pattern
solves, and how to build a robust loop, including thinking.

- Report: `reports/Agent loop architecture.md`. Notes are in
  `research_notes/Agent loop architecture/`.
- Plain-language explainer with 20 Mermaid diagrams (user asked for it):
  `reports/Agent loops explained.md`. Extra notes in
  `research_notes/Agent loops explained/`.
- **Candidate takeaways:**
  - Every production harness runs the same ReAct-style core loop. Robustness
    comes from the guards around it, not from a cleverer loop.
  - Patterns that check against a signal the model didn't produce survived:
    plan mode, test- or lint-grounded repair, bounded orchestrator-workers
    and goal loops.
  - Reasoning (thinking) is an opaque, signed artifact that the loop must
    replay unchanged, so the history must be append-only. Start at low effort
    and raise it only after a verified failure.
  - Retry model calls only, never side effects. Detect stuck loops with an
    escalation ladder: observe at 2 repeats, block at 3, stop at 6. Compact
    the context cheapest first. Approvals return a signed, saveable pause.
    Save every model response and tool result to the journal.
  - The report proposes a generic loop for vian. It is built from a Decider
    (an LLM, decision model, RL policy or rules engine), a Policy Pipeline,
    a Journal, an Inbox and a defined state machine, with default limits.
    The Decider returns Act / Finish / Delegate / AskHuman / Unsure. Not yet
    decided.

### Agent communication research (2026-12-21)

The user asked how agents communicate and what the standards are.

- Report: `reports/Agent communication standards.md`. Notes are in
  `research_notes/Agent communication standards/`.
- Plain-language explainer with 23 Mermaid diagrams (user asked for it):
  `reports/Agent communication explained.md`. Extra notes in
  `research_notes/Agent communication explained/`.
- **Candidate takeaways:**
  - A2A is the standard between agents and MCP between agents and tools. The
    IETF is adding identity (WIMSE) and dialog tracking underneath them.
  - Exactly-once delivery isn't guaranteed anywhere. Messages from other
    agents are data, never authority.
  - Internally, vian would own one A2A-shaped message and task model on the
    append-only journal, with three primitives: delegate, handoff and
    publish/subscribe. At its edges it would use A2A, MCP and the OSC
    7501/7577 status signals. Not yet decided.

### Technical Requirements Document (2026-12-24)

The user shared an AgentCore-style layered architecture diagram ("Use this
diagram its beautiful") and asked for a running TRD built around it.

- `TRD.md` at the repo root is the running TRD. Every requirement is marked
  decided, candidate or open. Update it whenever a decision changes, and log
  the change in its revision history.
- The diagram is redrawn for vian as `docs/trd/architecture.svg`: the vian
  Harness (Deciders, Tools, Memory, Skills, Guards) orchestrates Runtime,
  Identity, Observability, and Evaluations & Optimization. "Models" was
  renamed to Deciders and Guards was added. These are assumptions the user
  can reverse.

### Loop architecture (2026-12-30)

The user wants solid architecture docs (what and why) **before any code**, and
chose to start with the loop, kept as a running artifact.

- Running doc: `artifacts/loop-architecture/index.html`, published as a private
  artifact (link in `ARTIFACTS.md`). Everything in it is a proposal unless
  marked Decided.
- Diagram of all the core parts (proposed): `docs/architecture/core.svg`.
- Comparison with Claude Code, Codex, LangGraph, OpenHands and goose (2026-12-31):
  `artifacts/loop-comparison/index.html`. Its borrow list is suggestions, not
  decisions.
- 2026-12-31: the user asked for shrinking long history, parallel actions and
  subagents to be designed, and for the five decision-model rules to be
  added. All are in v0.3 of the running doc **as proposals**. Core rule within
  one run: many can read at once, only one can change things. The journal never shrinks, only the
  decider's view. A subagent is another run paid from the main run's budget.
- Journal design: `artifacts/journal/index.html`. The user asked for it in detail,
  and for it to say that other agents also use plain text files. SQLite and
  J1 to J3 are decided; the rest is proposed. The user asked that restoring an old
  backup must not repeat actions. Proposed answer: a separate receipts file,
  checked at every start and before every action that changes something.
- Decision models were removed from the loop design on 2026-12-31, with L8,
  handovers and silent trials. Rules engines and RL policies were not mentioned
  and stay for now.
- L1 to L7 are all decided. Known gap from L7: nothing stops two subagents from
  clashing or sending the same thing twice, beyond advice to the AI.
- Implementation plan: `artifacts/implementation/index.html`. The user asked for
  it, with limits such as the step count configurable. Settings live in
  `~/.vian/config.toml`. Everything beyond the decided items is proposed:
  setting names and most defaults, the tool description
  fields, the build order and the command names.
- Python for the proof of concept, then a port to another language (user,
  2026-12-31). Proposed: the proof of concept is build steps 1 to 4; language-
  neutral files in `spec/` carry over; Go for the port. `apsw` instead of
  Python's own `sqlite3`, because the system SQLite is too old.
- **Built 2026-12-31** (user set the goal: the loop end to end, ready to test):
  plan steps 1 to 4 in `src/vian`, with `spec/` for the port and `tests/`.
  Reads side by side are included. Start with `README.md` and `vian demo`.
  Not built: long history, backup and restore commands, tracing.
  Not tested: real AI services (needs the user's go-ahead to spend) and a real
  power cut. What building changed is listed in the implementation plan.
- Built-in tools, added so there is something real to try: list, read and write
  text files in one folder. Hidden files are off limits; writes ask first.
- **Debugging UI** (user, 2026-12-31): "just a debugging UI that I will test this
  with, make it rustic and hacker like". Colours changed
  the same day: "hacker green and black", "I hate the brown". Red is kept for
  errors. Conway's Game of Life moves behind the chat (user asked for
  "really nice animations"); it is faster while vian works, and can be turned off.
  `vian ui` serves one local page
  (`src/vian/ui.py`, `ui.html`). It isn't meant as a product UI. It never writes
  to the journal: it uses the inbox and starts ordinary vian processes.
- **Open to anything** (user, 2026-12-31): "I need the loop fully open to anything
  please I dont want these hardcoded flows". The pretend flows are gone from the
  page and remain for tests and `vian demo`. Built for it, details proposed by Claude:
  - Chats. An answer opens a `reply` wait, which never expires. A turn that gets
    stuck or hits its steps or time also hands back instead of ending the run.
    Steps and time start again with each reply. Money covers the whole chat.
    This narrows L5 for chats: there, only money, a cancel or a history that is
    too long ends the run.
  - `run_command` runs any shell command, and asks every time.
  - Local models through Ollama, and any service with OpenAI's Responses API.
  - Real AI runs so far: `gpt-6-luna` on OpenAI (two short runs by the user in the
    terminal) and `gemma4:26b` on Ollama (a chat, with a kill and resume). Claude is
    still untested for real.
  - The page starts on a model that has a key, OpenAI first. Ollama only without one
    (user: "Why ollama when I have chatgpt").
- **Monitor in the page** (user, 2026-12-31): "a monitoring tool for this that I can see within the UI on what's
  happening in this turn", then "more info per turn". `src/vian/monitor.py` works out a turn from the journal and
  never writes. What the AI was sent is built again and compared with the saved fingerprint. Token counts are now
  saved with each answer. Proposed next: the AI's words and a command's output appearing live.
- **Chat boxes and markdown** (user, 2026-12-31): "proper chat boxes" and "render the md format that llms return",
  in the whole journal too. Only an AI's own words are read as markdown, by `src/vian/vendor/marked.js` (MIT, 18.4.5),
  which only splits the text up. The page never treats it as HTML, and pictures become links.
  Browser tests: `uv run --with playwright pytest tests/test_page.py`.
- The user asked about a mobile app and Go or Rust for the port (2026-12-31). Not decided. Suggested: Go, with the
  phone as a remote control; Rust if vian must run on the phone itself.
- **Tool time limit** (user, 2026-12-31): the default is 5 minutes, up from 2. It covers `run_command` and MCP
  tools. The built-in file tools stay at 30 seconds.
- The user wants a plan before code for new features ("dont start editing code directly", 2026-12-31).
- **Tool parity** (user, 2026-12-31): add the tools the other agents have and vian lacks, ordered by effort and
  difficulty: editing part of a file, searching files, a to-do list, web pages, web search, images, background
  commands, subagents. Planned first, then built as pull requests stacked on PR 1.
- **Tool parity, go-ahead** (user, 2027-01-01): "lgtm please implement this end to end and test it". All five groups
  are being built with the plan's suggested picks: a web search service with its own key, and "always allow".
  One pull request per group, each stacked on the one before.
- **Group 1, files** (2027-01-01): `edit_file`, line ranges and numbers in `read_file`, `search_files`, `update_todo`,
  and "always allow" for file changes or one exact command. A change that can't work is refused before anyone is asked,
  and one approved for a file that has changed since is refused too. An edit cut off by a crash asks the person.
  Tests use `script:<file.json>`, a pretend AI with the real tools.
- **Group 2, the web** (2027-01-01): `open_web_page` and `search_web`, both ask first (`src/vian/web.py`). Search uses Brave
  Search with the user's own `BRAVE_API_KEY` (Claude's choice of service; the user hasn't got a key yet, so it is only
  tested against a pretend service). Only searches can be always allowed: a page address could carry data anywhere.
- **Search without a Brave key** (user, 2027-01-01: "make web search work without a brave key"). `search_web` uses OpenAI's own
  web search with the OpenAI key the user already has, through a separate small `gpt-6-luna` request, so it works with any
  model. Brave is used instead if its key is set. Tools can now cost money: `most_cost` is set aside before the call, and
  the real cost is counted after it, or all of it if vian can't know.
- **Group 3, pictures** (2027-01-01): `view_image`, and pictures from MCP tools. Every picture is decoded, made at most
  2,000 pixels wide or high and saved again with Pillow, because one that a provider refuses would block the chat for
  good. Ollama silently drops pictures inside tool results, and the AI then makes up what it "sees", so services other
  than OpenAI and Claude get the picture in a message of its own.
- **Group 4, commands that keep running** (2027-01-01): `start_command`, `read_command`, `list_commands`, `stop_command`
  (`src/vian/commands.py`). Each has a small keeper process that outlives vian, holds a lock while it lives, and limits
  the saved output. After a crash vian checks whether the command started, so nobody is asked and it never starts twice.
  Tested on Linux only. `can_repeat` marks tools where asking again isn't going in circles.
- **Real tests use OpenAI** (user, 2027-01-01: "use openai for testing please"). Claude uses `gpt-6-luna` with a limit of
  $0.05 per run.
- **Preview on the right: planned, put off** (user, 2027-01-01: "plan the preview on the right, leave it in the docs and
  defer it to be done later"). The user asked about it after seeing the browser in the Codex app. The plan is in
  `docs/plans/preview.md`. Don't start it until the user says so. A real browser that the AI controls would come after
  it, as a plan of its own.
- **Group 5, subagents** (2027-01-01): `start_subagent`. A subagent is a run of its own (`<main run>-<action>`), saved together
  with the main run's entry that starts it, and worked on by threads in the main run's process. One level deep, as in L7.
  A subagent that fails is a result for the AI, not a failed change. "Always allow" in the main chat also holds for its
  subagents; given to a subagent, it holds for that subagent only.
- **They are called subagents** (user, 2027-01-01), the usual name. Earlier pages and notes say "helpers".
- vian asks when two subagents try the exact same change (`subagents.ask_on_same_change`, on by default). This was Claude's
  pick in the plan the user approved. They were asked about it separately and haven't answered.

## Open questions

These have not been discussed yet. Answer them as the design takes shape.

- **"Harness" scope:** which of these does it mean? Orchestration/runtime
  (running models and agents), evaluation (testing and benchmarking), or both?
- **Decision models:** what counts? For example, classical ML classifiers,
  RL policies, rule engines or planners.
- **Common interface:** how do models with very different inputs and outputs
  (text, tensors, actions) plug in through one interface?
- **Language and runtime:** for example Python, TypeScript or Rust.
- **Deployment:** local, cloud, or both. (The auto-mode rules mention `infra/`
  with Terraform and ECR, but this repo is empty so far.)
- **Users:** who uses it first, and what is the first concrete use case?
- **What "robust" means here:** for example retries, fallbacks, observability,
  reproducibility or sandboxing.

## Decisions log

| Date       | Decision                                              |
|------------|-------------------------------------------------------|
| 2026-12-16 | Default branch is `main` (renamed from `master`).     |
| 2026-12-16 | `SESSION.md` is the working memory and session context.|
| 2026-12-16 | `SESSION.md` holds intent and decisions, not a message log; no `CLAUDE.md` for now. |
| 2026-12-24 | Architecture follows the user's layered diagram (Harness over Runtime, Identity, Observability, Evaluations & Optimization). `TRD.md` is the running TRD. |
| 2026-12-30 | Architecture docs come before any code. Start with the loop, as a running artifact. |
| 2026-12-31 | vian must ship without making people install Postgres, so the journal can't need a database server. SQLite in one local file was proposed in its place. |
| 2026-12-31 | L1 decided: vian keeps its own journal in one SQLite file, `~/.vian/vian.db`. |
| 2026-12-31 | J1: keep finished runs until deleted, auto-delete as a setting. J2: no encryption in version 1. J3: save the recipe of what the AI saw, full text as a debug setting. |
| 2026-12-31 | L2: after approval, run exactly what was approved. L4: reads run together, changes run alone. L6: vian writes history summaries, using a model the user chooses. |
| 2026-12-31 | L3: if an action's result stays unknown after the automatic checks, pause for a person. L5: at the step limit, pause if a person is there, otherwise end, with an optional last wrap-up call from money set aside at the start. Money and time limits always end the run. |
| 2026-12-31 | Decision models are removed from the loop design. |
| 2026-12-31 | The proof of concept is written in Python, then ported to the final language, which is still to be chosen. |
| 2026-12-31 | Loop limits, such as the number of steps, are configurable settings. |
| 2026-12-31 | L7: subagents work as in Codex. They get the main run's permissions (never more) and can make changes side by side. |
| 2026-12-31 | Restoring an old backup must not repeat actions that were already done. |

## Repo state

- Remote: `origin` → `github.com/tarungka/vian` (public, not a fork).
- Local: branch `main`. Docs plus the Python proof of concept, on branch `feat/loop-poc`.

