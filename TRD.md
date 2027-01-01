# vian: Technical Requirements Document

> **Running document.** It changes as decisions are made. Version **1.2 (draft)**, last updated **2027-01-01**.
> The user's intent and decisions live in [SESSION.md](SESSION.md). This document turns them into requirements.
> When a requirement changes status, update it here, add a line to [Revision history](#16-revision-history), and log the decision in SESSION.md.

**Status legend**

| Mark | Meaning |
|---|---|
| ✅ Decided | The user stated or approved it. |
| 🟡 Candidate | Proposed by the research. Not decided. |
| ❓ Open | No proposal yet, or the research disagrees with itself. |

---

## 1. Purpose

vian is a **robust, model-agnostic AI harness**. It runs agents whose decisions can come from LLMs, decision models (classifiers), RL policies, rules engines or any other kind of AI model. (Decision models were removed from the loop design on 2026-12-31.) It provides the same durability, safety, identity, observability and evaluation for all of them.

| ID | Requirement | Status | Source |
|---|---|---|---|
| G-01 | The harness is not tied to any one model or provider. | ✅ | User, 2026-12-16 |
| G-02 | It supports LLMs and "any other kind of AI architecture". Decision models were part of this until the user removed them from the loop design. | ✅ | User, 2026-12-16; changed 2026-12-31 |
| G-03 | Robustness is a first-class goal. | ✅ | User, 2026-12-16 |
| G-04 | The architecture follows the layered diagram in §3: a harness on top of Runtime, Identity, Observability and Evaluations & Optimization. | ✅ | User, 2026-12-24 |

## 2. Scope

| ID | Item | Status |
|---|---|---|
| S-01 | Orchestration runtime (running models and agents) | ❓ In scope? (SESSION open question) |
| S-02 | Evaluation harness (testing and benchmarking) | ❓ In scope? The diagram includes an Evaluations layer, which suggests yes. |
| S-03 | Interface: library, service, supervisor daemon, or a mix | ❓ |
| S-04 | Language and runtime: Python for the proof of concept, then a port. Final language ❓ (Go proposed). | ✅ for the proof of concept |
| S-05 | Deployment: local, cloud, or both | ❓ |
| S-06 | First user and first concrete use case | ❓ |

**Out of scope for now:** training models, hosting model weights, and building a UI beyond the run view in §7 and the local debugging page (`vian ui`).

## 3. Architecture

![vian architecture: the Harness orchestrates and invokes Runtime, Identity, Observability, and Evaluations & Optimization](docs/trd/architecture.svg)

*Figure 1. vian's layers. The layout is adapted from the AWS Bedrock AgentCore Harness diagram the user shared. vian changes two things: "Models" becomes **Deciders**, so that any model type fits, and **Guards** is added as its own block, because the research found that robustness comes from the guards around the loop.*

| Layer | Responsibility | Section |
|---|---|---|
| **Harness** | Defines an agent (deciders, tools, memory, skills, guards) and runs its loop. Exposes `create` and `invoke`. | §4 |
| **Runtime** | Runs each session durably and in isolation: journal, resume, sandbox, pluggable engine. | §5 |
| **Identity** | Authenticates who invokes the agent and what the agent calls. Carries tenant and actor through every step. | §6 |
| **Observability** | Traces, logs and metrics for every run, with one unified view. | §7 |
| **Evaluations & Optimization** | Scores behavior, recommends changes, runs A/B tests, versions and rolls back agents. | §8 |

**Layer rule (🟡 candidate):** the core of the harness has no framework or vendor imports. Each lower layer sits behind a port, and providers, engines and stores are adapters. Lint enforces this. *(Carried over from mononest `libs/agent-sdk`.)*

## 4. Harness layer

### 4.1 Deciders: the model-agnostic contract

The Decider is the one slot where an LLM, a classifier, an RL policy and a rules engine differ. Everything else is shared.

| ID | Requirement | Status | Source |
|---|---|---|---|
| D-01 | One typed contract that every decider fills: `Decider.decide(view, ctx) → stream of DecisionEvent, ending in a Decision`. | 🟡 | [Loop architecture §recommended loop](reports/Agent%20loop%20architecture.md) |
| D-02 | `Decision` is one of `Act`, `Finish`, `Delegate`, `AskHuman` or `Unsure`. `Unsure` sends the step to a fallback decider. | 🟡 | Loop architecture |
| D-03 | A **Renderer** turns the canonical transcript into each decider's input: provider wire format for an LLM, an observation tensor for an RL policy, working-memory facts for a rules engine. | 🟡 | Loop architecture |
| D-04 | No decider has to fake being an LLM: no synthetic prompt and no fake token count. | 🟡 | [Research review, finding 5](RESEARCH_REVIEW.md) |
| D-05 | Keep **typed model invocation**, **decision policy** (thresholds, cost of a false positive) and **durable execution** as three separate concerns. A classifier returns a score; a policy decides whether to act on it. | 🟡 | Research review, finding 5 |
| D-06 | RL support keeps Gymnasium's `terminated` and `truncated` flags and `info`, and defines reset, seed, state snapshot and action validity. | 🟡 | Research review, finding 5 |
| D-07 | At least two very different deciders (for example an LLM and a classifier) run end to end before the contract is frozen. | 🟡 | mononest lesson: one runtime never tested agnosticism |
| D-08 | A capability table records what each decider supports (streaming, reasoning replay, tools, structured output, probabilities). Gaps are explicit, not papered over. | 🟡 | Research review |
| D-09 | Reasoning artifacts (signed or encrypted "thinking") are replayed byte for byte, and only to the same provider. | 🟡 | Loop architecture |

### 4.2 Tools

| ID | Requirement | Status | Source |
|---|---|---|---|
| T-01 | MCP is the protocol between agents and tools. Target the 2026-07-28 stateless spec. | 🟡 | [Communication standards](reports/Agent%20communication%20standards.md) |
| T-02 | A2A is the protocol between agents. Remote agents appear as tools or delegates. | 🟡 | Communication standards |
| T-03 | Readers run in parallel; writers act as barriers. Results come back in the order the calls were emitted. | ✅ | User, 2026-12-31; Loop architecture |
| T-04 | Every tool call has a logical action ID and an immutable input digest, saved **before** dispatch. | 🟡 | Research review, finding 2 |
| T-05 | Every call records its effect status: pending, confirmed applied, confirmed absent or unknown. A step is never retried automatically once its effect is applied or unknown. | 🟡 | mononest; Research review |
| T-06 | Tool output and messages from other agents are data, never authority. | 🟡 | Communication explained |
| T-07 | Tool context is passed explicitly. The tenant comes from the actor, never from tool arguments. | 🟡 | mononest |
| T-08 | vian has its own file tools: list, read (whole or some lines), search, edit one place, write. A change is shown as lines taken out and put in before it is approved, and is refused if the file has changed since. | ✅ | User, 2027-01-01 (tool plan) |
| T-09 | A person can always allow file changes, or one exact command, for the rest of a run. Old backups, long idle times and changed tools still ask. | ✅ | User, 2027-01-01 (tool plan) |
| T-10 | Web pages are opened as plain text, one approval per address. Only public addresses, checked again after every redirect, with limits on size and time. Web search uses OpenAI, or Brave Search if its key is set, with the user's own key, and works with every model. What a search costs at OpenAI counts towards the run's money limit. | ✅ | User, 2027-01-01 (tool plan) |
| T-11 | Tool results can hold pictures as well as text. Each one is decoded and saved again in a form every provider accepts. An AI that can't see gets a clear error instead. | ✅ | User, 2027-01-01 (tool plan) |
| T-12 | A command can keep running while vian waits for a person and its own process is gone. It is stopped when its run ends, is cancelled or is deleted. | ✅ | User, 2027-01-01 (tool plan) |
| T-13 | A subagent is a run with its own journal, started in the same save as the main run's entry. It is paid from the main run's money, can't start subagents, and never has more permission than the main run. | ✅ | User, L7 and 2027-01-01 (tool plan) |

### 4.3 Memory

| ID | Requirement | Status | Source |
|---|---|---|---|
| M-01 | Anything a model says is a **proposal**, not a fact. A promotion policy decides what becomes memory. | 🟡 | mononest |
| M-02 | Embedding profiles and datasets are pinned to a model version. | 🟡 | mononest |
| M-03 | Memory records keep their source, and support correction, expiry and deletion (including from backups and replays). | ❓ | Research review, P1 study |

### 4.4 Skills

| ID | Requirement | Status |
|---|---|---|
| K-01 | A skill is a packaged, versioned bundle of instructions, tools and policies that an agent loads on demand. | 🟡 |
| K-02 | Skills are versioned like agents (§8), so a run can be replayed with the exact skill versions it used. | 🟡 |

### 4.5 Guards (policy pipeline)

| ID | Requirement | Status | Source |
|---|---|---|---|
| P-01 | Guards are an ordered pipeline of policies, each returning `NotApplicable` or `Applied(effects)`. Budgets, stuck detection, compaction, approvals, steering, verification and caps all live here, never inside a decider. | 🟡 | Loop architecture (after goose) |
| P-02 | **Every billable attempt is admitted against the budget**, including fallbacks, retries and final summaries. Shared budget is reserved atomically across concurrent children. | 🟡 | Research review, finding 3 |
| P-03 | One deadline and one budget per execution tree. Fallback chains are bounded. | 🟡 | mononest; Research review |
| P-04 | Stuck detection escalates: observe at 2 repeats, block at 3, stop at 6. | 🟡 | Loop architecture |
| P-05 | Retry model calls only, never side effects. | 🟡 | Loop architecture |
| P-06 | Compact context cheapest first, using boundaries on the journal, never edits to it. | 🟡 | Loop architecture |
| P-07 | A human approval is bound to the action ID, actor, tenant, tool version and input digest. It can be redeemed once. Changed inputs trigger a new pause. | 🟡 | mononest; Research review, finding 2 |
| P-08 | Steering goes through one bounded inbox, drained at step boundaries. | 🟡 | Loop architecture |

### 4.6 Harness API

| ID | Requirement | Status |
|---|---|---|
| A-01 | `create(spec) → harness` defines an agent: deciders, tools, memory, skills, guards and limits. | 🟡 |
| A-02 | `invoke(harness, input) → run` starts or resumes a run. A paused invocation can return to its caller while the durable run stays open. | 🟡 |
| A-03 | Every run ends with a typed terminal reason, split Gymnasium-style into *terminated* (natural end) and *truncated* (budget, deadline, stuck, cancelled). | 🟡 |
| A-04 | Failures are returned as values (discriminated unions), not thrown. | 🟡 (mononest) |
| A-05 | vian owns its run and session schema. Each SDK or provider is an adapter. | 🟡 (Landscape research: every major SDK broke its session format within about a year) |

## 5. Runtime layer

| ID | Requirement | Status | Source |
|---|---|---|---|
| R-01 | An append-only **journal** records every model response and tool result. State is re-derived from it. | 🟡 | Loop architecture |
| R-02 | A run survives a crash, restart or deploy and resumes from the journal without repeating a committed effect. | 🟡 | Landscape research |
| R-03 | The durable engine is pluggable. The default is vian's own journal in one embedded SQLite file, with no database server to install. Postgres, Temporal, Restate or DBOS could be optional adapters (🟡). | ✅ | User, 2026-12-31; Landscape research |
| R-04 | vian's own journal is the only record (✅), so no engine can disagree with it. The rest is proposed in `artifacts/journal/index.html`: define single-writer enforcement, stale-worker rejection, outbox relay recovery, projection rebuilds and schema migration. | 🟡 | User, 2026-12-31; Research review, finding 6 |
| R-05 | Define replay as three separate operations: inspect recorded results, resume unfinished work, and deliberately rerun with new models. | 🟡 | Research review, finding 6 |
| R-06 | Each session runs isolated, with its own filesystem and shell when tools need them. Bring-your-own-container is supported. | 🟡 | Diagram (AgentCore Runtime analog) |
| R-07 | Streamed output is committed to history only once the stream completes. | 🟡 | Loop architecture |
| R-08 | Push notifications (A2A webhooks) are treated as hints. Remote task IDs are saved and reconciled with `GetTask`. A missing notification can't strand a task past its deadline. | 🟡 | Research review, finding 1 |
| R-09 | Restoring an old backup must not repeat an action already done (✅). Proposed: a receipts file kept apart from the database, checked at start and before every action that changes something. Rolling back the whole machine can't be fully detected. | 🟡 | User, 2026-12-31 |

## 6. Identity layer

| ID | Requirement | Status | Source |
|---|---|---|---|
| I-01 | Inbound authentication: who may invoke an agent (OAuth, API keys). | 🟡 | Diagram |
| I-02 | Outbound authentication: what credentials an agent uses to call tools and other agents, obtained by token exchange (RFC 8693) rather than shared secrets. | 🟡 | Communication standards |
| I-03 | Actor and tenant travel with every step, approval and tool call. Track IETF WIMSE for workload identity. | 🟡 | Communication standards |
| I-04 | Threat model covering tenant isolation, untrusted tool output, delegated privileges, approval revocation, sandbox boundaries, secrets and trace redaction. | ❓ | Research review, P1 |

## 7. Observability layer

| ID | Requirement | Status | Source |
|---|---|---|---|
| O-01 | OpenTelemetry traces, logs and metrics for every run, step, decision and tool call, for every decider type. | 🟡 | Landscape research |
| O-02 | One canonical event stream: delta, item started/completed, tool lifecycle, approval needed, compaction, retry, downgrade, terminal. Deciders that emit no text map into it too. | 🟡 | Loop architecture |
| O-03 | One unified run view, built from the journal. | 🟡 | Diagram |
| O-04 | Production metrics include loop rate, terminal-reason distribution, cost per verified success and recovery time. | 🟡 | Loop architecture; Research review |
| O-05 | Status signals for supervisors and terminals (OSC 7501/7577) are derived from the durable run. | 🟡 | Communication research |

## 8. Evaluations & Optimization layer

| ID | Requirement | Status | Source |
|---|---|---|---|
| E-01 | Tiered, state-seeded evals with a CI gate. | 🟡 | mononest `libs/agent-eval` |
| E-02 | pass^k on an internal task set for every decider type. | 🟡 | Loop architecture |
| E-03 | A scripted fake decider that emits malformed JSON, unknown tools, repeats, stalled streams and 429/529 errors. | 🟡 | Loop architecture |
| E-04 | Crash injection at every journal boundary. After resume, check the destination's actual state, not only the sequence of model calls. | 🟡 | Research review |
| E-05 | Recommendations for prompts, tools and policies, backed by eval results. | 🟡 | Diagram |
| E-06 | A/B tests between agent versions or deciders on the same inputs. | 🟡 | Diagram |
| E-07 | Versioned endpoints with instant rollback. A run records the versions of its decider, toolset, skills and policies. | 🟡 | Diagram; Loop architecture |

## 9. Non-functional requirements

"Robust" is ✅ a goal but ❓ not yet defined (SESSION open question). Proposed meaning:

| ID | Requirement | Status |
|---|---|---|
| N-01 | **Safety invariants.** No unauthorized write, no duplicate committed effect, no cross-tenant exposure, no lost approval that was acknowledged, no silent success with an unknown effect. | 🟡 (Research review acceptance criteria) |
| N-02 | **Bounded waits.** Every wait has a deadline and ends with an explicit reason. | 🟡 |
| N-03 | **Reproducibility.** Pinned versions, fixtures and seeds. Deterministic fault tests are reported separately from live-model trials. | 🟡 |
| N-04 | Latency, quality and cost targets, set with the workload owner. | ❓ |
| N-05 | Throughput, queue fairness, backpressure and cold starts. | ❓ |

## 10. Core data model

🟡 Candidate. The research uses different IDs in different documents (Research review, findings 2 and 4). This table is the single place to settle them.

| Entity | Meaning | Cardinality |
|---|---|---|
| Run | One durable execution of a harness | 1 per invoke chain |
| Task | A unit of work, possibly delegated (A2A-shaped) | many per run |
| Step | One decide → act cycle | many per task |
| Action | One logical tool call, with ID and input digest | many per step |
| Attempt | One try at executing an action | many per action |
| Wait | A pause: approval, input, timer or remote task | 0..many per run |

❓ Still to define: one end-to-end trace from request through approval, worker restart, action and completion. It must cover rejection, changed inputs, approval expiry, cancellation during a write and a late child result.

## 11. Communication

| ID | Requirement | Status |
|---|---|---|
| C-01 | Internally, one A2A-shaped message and task model on the journal, with three primitives: delegate, handoff, publish/subscribe. | 🟡 |
| C-02 | Delivery is at-least-once everywhere. Consumers deduplicate by idempotency key; outgoing messages use an outbox. | 🟡 |
| C-03 | Delegation, handoff and parallel fan-out stay separate mechanisms. | 🟡 (mononest) |

## 12. Risks and unproven claims

| Risk | Why it matters | Mitigation |
|---|---|---|
| Model independence is unproven. | It is vian's central claim. | D-04, D-07, D-08 and the portability step in §13. |
| Two sources of truth (engine history and vian journal). | They can disagree after a crash. | Settled: vian's journal is the only record (R-04). |
| Limits with gaps (fallbacks, grace calls, concurrent children). | Budgets can be overspent. | P-02, P-03. |
| Remote writes can't be made atomic by a local journal. | Duplicates or silent unknowns. | T-04, T-05; pause when the destination can't deduplicate. |
| Ecosystem claims are based on download counts. | They may overstate adoption. | Treat as visibility signals only. |
| Docs drift from code (a mononest lesson). | The TRD stops being trustworthy. | Update this file in the same change as the code. |

## 13. Validation plan

🟡 Candidate first experiment (from [RESEARCH_REVIEW.md](RESEARCH_REVIEW.md#proposed-first-experiment)): a synthetic onboarding request. A classifier routes simple requests, an LLM handles ambiguous ones, a rule requires approval for a write, and a fake external service records the real effect.

1. **Baseline.** A plain typed workflow with a database-backed worker and a scripted model.
2. **Challenger.** One durable engine (DBOS or Temporal), with the same adapters and assertions.
3. **Portability.** Swap two provider adapters and one non-LLM predictor independently.
4. **Recovery.** Inject failures before dispatch, after external commit, before acknowledgement, mid-stream, on duplicate approval, on a missing webhook, across a version change and during concurrent budget reservations.
5. **Evidence.** Pinned versions, raw outcomes, latency percentiles, recovery time, cost per verified success.

**Decision rule:** pick the simplest candidate that passes N-01.

## 14. Open questions

Kept in sync with [SESSION.md → Open questions](SESSION.md#open-questions).

1. Harness scope: runtime, evaluation, or both (S-01, S-02)?
2. ~~Which decision models count, and through which common interface (D-01)?~~ Removed from the loop design 2026-12-31.
3. Final language for the port (S-04)? The proof of concept is in Python.
4. Deployment (S-05)?
5. First user and use case (S-06)? *A one-page workload brief is the research review's top P0.*
6. What "robust" means (§9)?
7. ~~Engine-owned recovery or a vian-owned state machine (R-04)?~~ Decided 2026-12-31: vian-owned, in SQLite.

## 15. Decisions

Mirrors the architecture entries in the [SESSION.md decisions log](SESSION.md#decisions-log).

| Date | Decision | Affects |
|---|---|---|
| 2027-01-01 | The debugging page gets a preview of pages the AI builds, later. Planned in [docs/plans/preview.md](docs/plans/preview.md), not started. | None yet |
| 2026-12-16 | vian is model-agnostic and supports LLMs, decision models and other AI architectures. Robustness is first-class. | G-01 to G-03 |
| 2026-12-31 | The default journal must not need a database server such as Postgres. vian keeps its own journal in one SQLite file. | R-03, R-04 |
| 2026-12-31 | An approved action runs exactly as approved. Reads run together and changes run alone. vian writes history summaries, using a model the user chooses. | T-03, P-06 |
| 2026-12-31 | An action whose result stays unknown after automatic checks pauses the run for a person. At the step limit, a run pauses if a person is there and otherwise ends, with an optional prepaid wrap-up call. | T-05, P-02, P-03 |
| 2026-12-31 | Decision models are removed from the loop design. | G-02, D-05, D-07 |
| 2026-12-31 | The proof of concept is written in Python, then ported to the final language. | S-04 |
| 2026-12-31 | Loop limits, such as the number of steps, are configurable settings. | P-01 to P-04 |
| 2026-12-31 | Subagents work as in Codex: they get the main run's permissions, never more, and can make changes side by side. T-03 applies within one run. | T-03, C-03 |
| 2026-12-31 | Finished runs are kept until deleted; no encryption in version 1; the journal saves a recipe of what the AI saw. Old backups must not repeat actions. | R-01, R-09 |
| 2026-12-24 | The architecture follows the layered diagram (§3). The TRD is a running document at `TRD.md`. | G-04 |

## 16. Revision history

| Version | Date | Change |
|---|---|---|
| 1.2 | 2027-01-01 | Plan added for a preview on the right of the debugging page. Put off for later. |
| 1.1 | 2027-01-01 | T-10 changed: search works with an OpenAI key. Tools can cost money. |
| 1.0 | 2027-01-01 | T-13 added and built: subagents. |
| 0.9 | 2027-01-01 | T-12 added and built: commands that keep running. |
| 0.8 | 2027-01-01 | T-11 added and built: pictures. |
| 0.7 | 2027-01-01 | T-10 added and built: web pages and web search. |
| 0.6 | 2027-01-01 | T-08 and T-09 added and built: editing, searching and reading part of files, a to-do list, and "always allow". |
| 0.5 | 2026-12-31 | The local debugging page has a chat with markdown, and shows each turn: who was busy, tokens, cost, results and what the AI was sent. Token counts are saved with each answer. |
| 0.4 | 2026-12-31 | Open chats, a command tool that asks every time, Ollama and other OpenAI-style services, and a local debugging page. |
| 0.3 | 2026-12-31 | Python proof of concept built: the loop, journal, limits, approvals, receipts, crash recovery, Claude, OpenAI, rules files and MCP tools. S-04 decided for the proof of concept. |
| 0.2 | 2026-12-31 | R-03: the default store must not need a database server. vian's own journal in SQLite chosen instead of Postgres. R-04: open question 7 settled. R-09 added: old backups must not repeat actions. T-03 decided. G-02 changed: decision models removed. |
| 0.1 | 2026-12-24 | First draft. Architecture diagram from the user's AgentCore-style layout. Requirements drawn from SESSION.md, the four research reports and RESEARCH_REVIEW.md. All research-derived items marked 🟡. |
