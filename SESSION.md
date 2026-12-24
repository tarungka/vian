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
   - Decision models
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

## Repo state

- Remote: `origin` → `github.com/tarungka/vian` (public, empty, not a fork).
- Local: branch `main`, no commits yet.

