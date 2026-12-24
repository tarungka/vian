# Vian research review

Reviewed the December 21, 2026 research snapshot against the goals in [SESSION.md](SESSION.md#core-requirements). This is an assessment and a proposed research plan. Architecture choices remain open.

## Verdict

**8/10 as a technical survey, 5/10 as a design proposal, 2/10 as evidence of runtime reliability.** These are editorial judgments against three different questions. Can a reader understand the alternatives? Can two engineers independently implement compatible behavior? Can someone reproduce the promised outcomes? The first answer is largely yes. The last two are where the next research effort belongs.

The strongest result is the description of what happens *between* model calls. The weakest inference is that because several systems expose similar primitives, Vian can interchange their execution engines and model families without changing semantics. A shared vocabulary is plausible. Interchangeability needs a demonstration.

**Recommendation** — Keep the typed boundaries, explicit effect tracking and recorded run history as hypotheses worth testing. Defer committing to a graph scheduler, custom durable engine, supervisor daemon or full protocol suite. Start with one recoverable workflow and compare two implementations against the same failure cases.

## Inventory and audit limits

I inventoried all five Markdown reports, 14 supporting notes and 48 non-template HTML pages. I checked the structure of every project page, examined selected source trails and compared the design sections in detail. External verification was selective. I did not reproduce vendor benchmarks, recheck every upstream commit, verify every link or test the hosted Claude pages. No runnable Vian comparison or fault-test results were present in the reviewed material.

| Local source | Scale | What it contributes |
|---|---:|---|
| [Landscape](reports/Agent%20harnesses%20and%20orchestrators.md) | 4,850 words | Ecosystem, design synthesis and shortlist. Concise for its scope. |
| [Loop architecture](reports/Agent%20loop%20architecture.md) | 5,607 | Most implementation-ready material. Contracts, policy order, state transitions, defaults and proposed tests. |
| [Loop explainer](reports/Agent%20loops%20explained.md) | 13,191 and 20 diagrams | Best entry point for understanding streams, context, verification and failure handling. |
| [Communication standards](reports/Agent%20communication%20standards.md) | 3,614 | Concise mapping from internal concepts to external protocols. |
| [Communication explainer](reports/Agent%20communication%20explained.md) | 10,963 and 23 diagrams | Strong treatment of topology, authority, handoff and message reliability. |
| [Project catalog](ARTIFACTS.md) | 46 profiles | Every page has eight sections and includes API, trade-offs, use cases, Vian takeaways and sources. I counted 876 external link occurrences across these pages. |
| [Research notes](research_notes/) | 14 files | Often the best evidence. The [loop implementation notes](research_notes/Agent%20loop%20architecture/production_loop_implementations.md) record snapshot commits and describe direct code reading. |

The reports total 38,225 whitespace-delimited words including code and diagrams. About 63% is explanatory material. The explainers reuse earlier conclusions, so length and repeated citations overstate independent evidence. The [index](ARTIFACTS.md) omits direct links to the two shorter technical reports and does not distinguish source notes from recommendations. Add a reading order and a link from each recommendation to its strongest evidence.

## Coverage and depth

Depth here means how far the work gets from naming a concept to specifying behavior, comparing alternatives and demonstrating results. Counts refer to dedicated profiles. Other systems appear in the notes.

| Area | Depth | What is covered | Most valuable addition |
|---|---|---|---|
| Python frameworks (10), vendor and TypeScript SDKs (6) | Strong survey | Graphs, runners, middleware, checkpointing, context, human waits and provider coupling | Implement the same workflow in two finalists. Compare custom code, upgrade burden and lost capabilities. |
| Model routing (3) | Moderate | Provider routing, fallback, gateways and caching | Capability negotiation, residency constraints, partial responses, duplicate billing, quality loss after fallback. |
| Durable execution and compute (8) | Strong concepts, incomplete comparison | Replay, journals, queues, process recovery, versioning and serving | One crash matrix for arbitrary external writes, signal races, worker upgrades, retention and recovery cost. Compare like roles. Ray serving and workflow replay answer different questions. |
| Supervisors (8) | Strong descriptive work | CLI isolation, worktrees, reattachment, status inference and event loss | Test false idle, stale ownership, duplicate workers and reconnect. Confirm which Rex was intended before relying on it. |
| Protocols (2) and communication | Strong with one material correction below | MCP, A2A, handoff, delegation, publication, reducers, provenance, discovery and identity | Versioned wire fixtures, lost notifications, expired tasks, compatibility negotiation and degraded operation. |
| Model serving (3), decisions and other types (3) | Uneven | Tensor inference, decision routing, rules, serving and agent discovery | AGNTCY concerns discovery. Profile count overstates decision coverage. Demonstrate a calibrated predictor and a stateful policy with actual typed inputs. |
| Observability and evaluations (3) | Stronger on tracing | OTel vocabulary, trace stores, evaluation platforms, stop reasons and proposed repeated trials | Versioned dataset, independent state oracle, baselines, error taxonomy, variance and CI thresholds. |
| Loop internals | Deepest | Streaming, opaque provider state, retries, context pressure, admission, parallel tools, cancellation, verification and limits | Executable transitions and tests for competing policies. Separate hard constraints from tunable defaults. |
| Memory and context | Good within a run | Compaction, masking, references, reasoning continuity, context mapping | Cross-run provenance, conflicting evidence, stale retrieval, deletion, isolation and measuring whether memory improves outcomes. |
| Operations and product | Thin | Candidate deployments, local supervision, telemetry and some cost guards | First user, workload, SDK experience, service objectives, tenancy, incident recovery, operating cost and adoption path. |

The catalog goes well beyond a list of products. Its consistent structure makes each project readable. Its main limitation is comparison across projects. For example, a workflow engine can recover a recorded step, a runner can restore a conversation, and a terminal can reattach to a living process. A single “resume supported” cell would hide all three distinctions. Compare what is persisted, who owns it, where execution restarts, and what can happen twice.

## Findings in priority order

### 1. A missing webhook can strand a task

[Standards, lines 42–48 and 75](reports/Agent%20communication%20standards.md#L42) and [explainer, lines 439–460 and 519](reports/Agent%20communication%20explained.md#L439) describe at-least-once delivery. The explainer's own paragraph at line 441 and [wire notes, line 179](research_notes/Agent%20communication%20explained/protocol_wire_details.md#L179) preserve the crucial qualification. [A2A 1.0 §4.3.3](https://a2a-protocol.org/v1.0.0/specification/) requires an attempt. Retries are optional. A receiver may see zero notifications or duplicates.

Correct the heading, figure caption, table and derived guidance together. Treat push as a hint. Persist the remote task ID, reconcile stale tasks using GetTask where available, and define what happens after remote retention expires. A successful resubscription alone does not prove a complete history. Drop the only completion notification and confirm that the parent either converges or reports an explicit unresolved outcome by its deadline.

### 2. The identity of a write changes between documents

[Loop contract, lines 109–136](reports/Agent%20loop%20architecture.md#L109) uses run, step and call ID. [Communication explainer, line 716](reports/Agent%20communication%20explained.md#L716) uses task, step and call index. Neither specifies how these correspond when an adapter regenerates IDs or changes action order. The communication report already recognizes uncertain effects. The loop's error flag and synthetic cancellation observation do not carry that distinction through execution.

Persist a logical action ID and immutable input digest before dispatch. Bind approval to that action, actor, tenant, tool version and inputs. Track attempts separately. Keep execution outcome distinct from effect status such as pending, confirmed applied, confirmed absent or unknown. After a lost acknowledgement, reconcile or pause if the destination cannot deduplicate. A local journal alone cannot make an arbitrary remote write atomic.

**Test** — Kill the worker after the destination commits but before the local result is saved. Resume with a fresh provider call ID. Check destination state directly. Repeat with a destination that offers neither idempotency nor lookup. The second case must surface uncertainty without an automatic duplicate.

### 3. Hard limits have paths around them

The [state machine and defaults, lines 138–185](reports/Agent%20loop%20architecture.md#L138) check budget in PREPARE. Unsure routes directly back to DECIDE. A hard limit leads to another model call in GRACE. Concurrent children can also pass the same budget check unless spending is reserved. These are gaps in the written algorithm, not observed runtime bugs.

Require admission for every billable attempt, including fallback, retries and final summaries. Enforce one deadline and bounded fallback chain. Reserve shared capacity atomically, reconcile reported usage and define the policy when usage is unavailable. Permit grace only under a soft limit with remaining capacity. Test cyclic fallbacks, simultaneous children and zero remaining budget.

### 4. Pause, cancellation and completion need one mapping

The [landscape, lines 85–91](reports/Agent%20harnesses%20and%20orchestrators.md#L85) proposes a graph, terminal pause and supervisor states. The loop resumes a paused run through PREPARE. Communication uses tasks with their own states. All can coexist if the scope of each state is explicit. The current text leaves open whether resuming approval dispatches the original action or asks the model to create another one.

Define run, task, step, attempt, action and wait IDs with their cardinalities. Show one trace from request through approval, worker restart, action and completion. Include rejection, changed inputs, expiry racing with approval, cancellation during a write and a late child result. A paused invocation may return to its caller while the durable run remains open. Supervisor status should be derived from that run.

### 5. Model independence is the central unproven claim

[Landscape, line 83](reports/Agent%20harnesses%20and%20orchestrators.md#L83) proposes typed invocation. [Loop architecture, lines 109–136](reports/Agent%20loop%20architecture.md#L109) proposes a streaming decider with reasoning and token usage. These solve different problems. A classifier can return a score without deciding whether to act. Routing thresholds and the cost of a false positive belong to a policy that can be evaluated separately.

The proposed Observation carries reward and terminated but omits truncated and info. [Gymnasium's step API](https://gymnasium.farama.org/api/env/) exposes both end flags and additional information. An environment can truncate for reasons the outer budget policy cannot infer. Preserve both flags, typed observation and metadata. Define reset, seed, state snapshot and action validity before claiming RL support.

Separate typed model invocation, decision policy and durable execution. Test a batch predictor with shape and dtype, a rule evaluation with a versioned explanation, an LLM stream and a stateful environment. No synthetic prompt or fake token count should be required. Record capability gaps explicitly.

### 6. Journal ownership needs a narrower definition

[Landscape, line 87](reports/Agent%20harnesses%20and%20orchestrators.md#L87) recommends an owned journal over interchangeable engines. [Standards, line 84](reports/Agent%20communication%20standards.md#L84) also uses it for task ordering. A portable audit record, scheduler history and message outbox have different correctness requirements. If the engine records completion and Vian's append fails, which record wins?

Compare an engine that owns recovery with a Vian event projection against a Vian-owned transactional state machine. Specify atomic writes, single-writer enforcement, stale worker rejection, outbox relay recovery, projection rebuilds, schema migration and old-run compatibility. Define replay separately for inspecting recorded results, resuming unfinished work and intentionally rerunning with new models. Identical model calls after a crash are insufficient evidence of identical effects.

### 7. Narrow the strongest ecosystem claims

The [landscape opening](reports/Agent%20harnesses%20and%20orchestrators.md#L3) infers production use from package downloads. [PyPA's analysis guide](https://packaging.python.org/en/latest/guides/analyzing-pypi-package-downloads/) explains distortions from mirroring, caching and automation. Keep dated ecosystem-specific counts as visibility signals. Seek separate deployment evidence with workload and scale. Avoid ranking npm and PyPI as if they measured unique operators.

The claims about every major SDK breaking session formats and no independent benchmark existing need a defined sample and search method. Distinguish breaking API changes, incompatible stored histories and migrations that work. For the shortlist, record old version, new version, persisted fixture and actual upgrade result. Use “none identified in this review” for an incomplete search. Label borrowed thresholds, vendor claims, experimental features and Vian choices separately.

## What to research next

| Priority | Deliverable | Decision it enables |
|---|---|---|
| P0 | One-page workload brief with first user, irreversible action, acceptable delay, traffic, privacy boundary, cost ceiling and failure policy | Whether Vian needs a library, service, supervisor or evaluation harness first |
| P0 | One canonical lifecycle diagram, event schema, capability table and executable failure fixtures | Whether a common contract works beyond chat and survives interruption |
| P0 | Side-by-side implementation and measured results below | Which recovery layer to adopt and which code Vian must own |
| P1 | Threat model covering tenant isolation, untrusted tool output, delegated privileges, approval revocation, sandbox boundaries, secrets and trace redaction | What can be enabled for real users |
| P1 | Memory and data lifecycle study covering source attribution, corrections, retrieval quality, expiration, deletion across blobs and backups, and replay after deletion | Which data can safely persist across runs |
| P1 | Operational study covering queue fairness, backpressure, cold starts, outage recovery, old workers, restore drills and cost per successful task | Deployment and support requirements |
| P1 | Developer walkthrough from installing the SDK through writing a tool, testing locally, debugging a failed run and upgrading | Language choice and whether the abstractions simplify application work |
| P2 | Add targeted comparisons only when a decision depends on them | Avoid expanding a catalog that already has substantial breadth |

For P2, the most useful new deep dives would be a plain database-backed worker as a control, a stateful actor system for concurrent sessions, a sandboxed executor for untrusted code, a policy engine for authorization, and a model lifecycle system for versioning and drift. For each, name the alternative it could replace and the measurement that would change the recommendation. More general agent SDK profiles are a lower priority.

## Proposed first experiment

Use a synthetic onboarding request, inspired by the prior-art notes in [SESSION.md](SESSION.md#prior-art). This is a proposed test fixture, not a product decision. A classifier routes straightforward requests, a language model handles ambiguous ones, a deterministic rule requires approval for a write, and a fake external service records the actual effect. Pause, restart, resume and verify the resulting state. Run a separate small environment fixture for the RL claim.

1. **Baseline** — Implement the workload as a plain typed workflow with a database-backed worker. Use a scripted model for reproducible faults.
2. **Challenger** — Use one shortlisted durable engine, for example DBOS if Postgres is acceptable or Temporal if a separate workflow service is viable. Keep the model adapters, fake destination and assertions identical. Introduce a second engine if the first comparison leaves a decision open.
3. **Portability** — Swap two provider adapters and one non-LLM predictor independently. Check schema validity, capability loss, fallback behavior and cost. Compare the hybrid route with an LLM-only baseline on the same labeled inputs.
4. **Recovery** — Inject failures before dispatch, after external commit, before acknowledgement, during partial streaming, on duplicate approval, on missing webhook, across a version change and during concurrent budget reservations.
5. **Evidence** — Save pinned versions, fixtures, seeds, commands, raw outcomes and failure traces. Separate deterministic fault results from repeated live-model trials. Report sample sizes, uncertainty, latency percentiles, recovery time, storage growth, cost per verified success and implementation effort.

**Acceptance criteria** — Fail the candidate on any unauthorized write, duplicate committed effect, cross-tenant exposure, lost acknowledged approval or silent success with unknown effect in the test set. Require bounded waits, explicit reasons and verifiable final state. Set numerical latency, quality and cost targets with the workload owner before comparing results. Passing a finite test suite establishes behavior for those cases only.

**Decision rule** — Prefer the simplest candidate that satisfies the safety and workload criteria. If both pass, compare upgrade effort and operating burden. If only the custom implementation passes, document the specific missing engine guarantee before expanding the custom runtime. If neither passes, revise the contract before adding infrastructure.

## How to improve the report itself

- Lead with the three Vian requirements, open questions, recommendation confidence and the largest unresolved risk. Move popularity into an appendix.
- Add a comparison table with one row per candidate and columns for recovery boundary, durable wait, effect deduplication owner, upgrade path, typed non-LLM support, hosting, licensing and evidence quality. Use “unknown” where evidence is missing.
- Keep one canonical contract and derive diagrams and examples from it. Review the Markdown and HTML together whenever a guarantee changes.
- Extend the best notes' commit-pinning practice across the shortlist. Maintain a claim ledger with source, version, checked date, evidence type, counterexample and validation status.
- Close with decisions the research supports, decisions it leaves open and the experiment that could change each recommendation.

The most valuable next publication would be a short, reproducible account of what happened when the same approved action was interrupted at every persistence boundary. That would directly test Vian's robustness goal while exposing how much of the proposed architecture is actually needed.
