# Durable execution and workflow engines as the backbone for robust AI agents (state as of 21 Dec 2026)

Scope: Temporal, Inngest (incl. AgentKit), Restate (incl. Restate Harness), DBOS, Ray, Prefect/ControlFlow/Marvin, Dagster, Hatchet, Trigger.dev, plus engines that clearly matter for agents by late 2026: Vercel Workflow (WDK), AWS Lambda durable functions, Cloudflare Workflows/Agents SDK, Azure Durable Task Scheduler, LangGraph checkpointers, Golem, Orkes Conductor, and the "build your own on Postgres" camp (Absurd, pgtask). Context: informs "vian", a model-agnostic harness whose predecessor had in-memory state and approvals that could not resume after restart.

Research date: 2026-12-21. GitHub star counts were pulled live from the GitHub API on that date. Items from 2024–2025 are marked as older.

---

## 1. Execution model: event-sourced replay vs checkpointing vs journaling, determinism, and how LLM/tool calls are treated

### Takeaway
Every serious engine records completed side effects (LLM calls, tool calls) and skips them on recovery. They differ on (a) whether the orchestration code between steps must be deterministic and is fully re-executed against a history (Temporal, DBOS, AWS Lambda durable, Azure Durable Task, Vercel WDK), or (b) only completed steps are checkpointed and the code between them may vary (Absurd-style "checkpoint replay"). Inngest, Restate and Hatchet sit in between: they journal steps and re-run the function, so the step sequence still needs to be stable. The universal agent mapping is "agent loop = workflow/handler; each model call and each tool call = activity/step".

### Cited Findings
**Temporal (event-sourced deterministic replay)**
- Workflow code reruns against a recorded Event History and must issue the same commands in the same order. That is why `Date.now()`, `Math.random()` and direct I/O are problematic inside workflows. This gives a stronger, more uniform model, but the framework has to mediate more of your code (ZenML, 11 May 2026) — [ZenML](https://www.zenml.io/blog/where-durable-execution-is-headed)
- OpenAI Agents SDK integration: "every agent invocation is executed through a Temporal Activity". OpenAI made `Runner` an abstract base class so Temporal could supply an implementation that creates one Activity per agent invocation. Orchestration runs in a `@workflow.defn` class. Public preview 30 Jul 2025, Python GA 23 Mar 2026 — [Temporal blog](https://temporal.io/blog/announcing-openai-agents-sdk-integration)
- TypeScript integration keeps the agent loop, tool selection and handoffs in the Workflow, and runs each model call, MCP operation and sandbox operation as an Activity. Streaming is supported via `{ stream: true }`. Sandbox agents are experimental — [Temporal docs (TS)](https://docs.temporal.io/develop/typescript/integrations/openai-agents) (via search summary)
- AI framework integrations went GA on 30 Oct 2026: Google ADK (Py/Go/TS), OpenAI Agents SDK (Py/TS), AWS Strands (Py/TS), LangGraph (Py, `execute_in` labels per node), LangSmith, Vercel AI SDK (TS), Gemini SDK (Py). Model calls are Activities. "Framework retry loops are turned off or should be, so Temporal handles retries and timeouts." Partner-built: Pydantic AI, Mastra, Braintrust — [Temporal blog, 30 Oct 2026](https://temporal.io/blog/ai-framework-integrations)
- History limits: hard limit of 51,200 events or 50 MB per Workflow Execution, with warnings at 10,240 events or 10 MB. By default each type allows 2,000 pending Activities, Child Workflows, Signals and Cancellation requests per execution — [Temporal docs](https://docs.temporal.io/workflow-execution/limits)
- Large AI payloads: "External Payload Storage" (S3 or custom driver) entered public preview for Python and Go at Replay, 6 May 2026 — [Temporal Replay 2026](https://temporal.io/blog/replay-2026-product-announcements)

**DBOS (library, Postgres checkpoints, deterministic workflow functions)**
- An open-source library rather than a server: "DBOS is entirely contained in the open-source library". It checkpoints program state in Postgres — [DBOS docs](https://docs.dbos.dev/why-dbos)
- Workflow functions must be deterministic. Given the same inputs and step results, they must call the same steps with the same inputs in the same order. Non-deterministic work goes in steps. DBOS raises `DBOSStepNondeterminismError` on a mismatch — [DBOS workflow tutorial](https://docs.dbos.dev/python/tutorials/workflow-tutorial)
- In Pydantic AI, DBOS runs function tools in workflow code without wrapping them (other engines wrap tools as activities) — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)

**Restate (journal held in its own server/log)**
- Records the results of intermediate steps in a journal. Model calls are wrapped via middleware (`durableCalls`) and tool calls run inside `ctx.run(...)`. Parallel tool calls were not supported out of the box "because of non-deterministic replay" (Jun 2025, older) — [Restate blog](https://restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs)
- Restate Harness (TypeScript, MIT) journals every model call and tool call. Parallel tool calls recover per branch, and in "durable code mode" the model writes a JS program whose individual tool calls are each journaled. It is built on Restate's "durable coroutines", signals and state. Repo created 18 Sep 2026; 38 stars on 21 Dec 2026 — [restatedev/harness README](https://github.com/restatedev/harness). A Japanese secondary source dates the public release to Dec 2026 — [ai-heartland](https://ai-heartland.com/agent/restate-harness/)
- Restate built its own storage, replication and redundancy instead of using an external database (TechCrunch, 30 Sep 2026) — [TechCrunch](https://techcrunch.com/2026/09/30/restate-lands-20m-as-the-need-for-durable-infrastructure-increases-with-ai-agents/)

**Inngest (step memoization via re-invocation)**
- Each model and tool call runs in `step.run()`, and each completed step is saved as a checkpoint. On resume the function re-runs and returns saved results until it reaches new work. "Random values, current time, and API calls belong inside steps." Step results are capped at 4 MiB each and run state at 32 MiB — [Inngest durable agents docs](https://www.inngest.com/docs/learn/durable-agents)
- `step.ai.infer` sends inference through Inngest's gateway. On serverless the function stops while the model request is in flight, so you aren't billed for the wait. `step.ai.wrap` wraps an existing AI SDK call such as Vercel AI SDK's `generateText` (post Nov 2024, updated 7 Jan 2026) — [Inngest blog](https://www.inngest.com/blog/ai-orchestration-with-agentkit-step-ai)

**Hatchet (durable tasks with an event log)**
- Each completed piece of a durable task creates a checkpoint in a durable event log. After a crash the task replays from the last checkpoint, which Hatchet describes as "closer to exactly-once semantics" than ordinary task queues. Durable tasks are meant only to wait (sleep/event) or spawn child tasks — [Hatchet docs](https://docs.hatchet.run/home/durable-execution)

**Vercel Workflow DevKit / Vercel Workflows**
- Compiler directives: `"use workflow"` marks a function and `"use step"` marks each unit of work. An event log records every step input and output, stream chunk, sleep, hook and error, and serves as "the single source of truth". Workflows 5 adds "a snapshot-based runtime to reduce replay overhead as event histories grow". Pluggable "Worlds" supply the event log, compute and queue: managed Vercel, a self-hosted Postgres reference, local, and community MongoDB/Redis/Turso/Cloudflare (post 16 Apr 2026, updated for Workflow SDK 5 GA) — [Vercel blog](https://vercel.com/blog/a-new-programming-model-for-durable-execution)

**AWS Lambda durable functions**
- Checkpoint/replay: "your code runs from the beginning but skips over completed checkpoints". SDKs exist for JS, TS, Python, Java, Go, Rust and C#. Executions can last up to one year, with a 15-minute cap per invocation. Durable mode can only be set when the function is created — [AWS docs](https://docs.aws.amazon.com/lambda/latest/dg/durable-functions.html); determinism is validated against the checkpoint log (operation names and types must match) — [AWS durable execution SDK](https://docs.aws.amazon.com/lambda/latest/dg/durable-execution-sdk.html) (via search summary)

**Checkpoint replay without determinism (Absurd)**
- Absurd is SQL-only: a single SQL file of stored procedures with a thin SDK. When `ctx.step(...)` already has a stored result, it is loaded from Postgres instead of being re-run. Code between steps may be nondeterministic. The TS SDK is ~1,400 lines and the Python SDK ~1,900, against ~170,000 lines in Temporal's Python SDK (Absurd introduced 3 Nov 2025; production report 4 Apr 2026) — [Armin Ronacher](https://lucumr.pocoo.org/2026/4/4/absurd-in-production/), [original post](https://lucumr.pocoo.org/2025/11/3/absurd-workflows/)

**LangGraph (framework-level checkpointing)**
- Three durability modes: `"exit"` persists only when execution exits (success, error, or a HITL interrupt), `"async"`, and `"sync"` (writes every checkpoint before continuing). A checkpointer is required (`PostgresSaver` for production). When resumed, an interrupted node starts again from its beginning — [LangChain docs](https://docs.langchain.com/oss/python/langgraph/durable-execution), [Durability reference](https://reference.langchain.com/python/langgraph/types/Durability)

**Pydantic AI as a cross-engine abstraction**
- Pydantic AI supports ten durable backends: Temporal, DBOS, Prefect, Restate, Hatchet, AWS Lambda, Absurd, pgtask, Azure Durable Task and Airflow. "Each engine journals model requests and the tool calls it wraps. A restarted run replays completed steps." Wrapper agents (`TemporalAgent`, `DBOSAgent`, `PrefectAgent`) are deprecated in favour of `*Durability` capabilities. One engine per agent. Non-replayable capabilities such as browsers and IPython are refused. "State functions must be deterministic" — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)

### Inferences
- Agent and model code is inherently non-deterministic, but every engine copes the same way: the LLM call is the side effect that gets recorded. The determinism burden falls only on the glue code (routing, loop control). For vian, keeping the controller loop thin and pushing every model, tool, decision-model or GPU call behind a recorded "step" boundary makes the harness portable across engines.
- Temporal's 50 MB/51,200-event history cap means long-running agents with big prompts and outputs need Continue-As-New, external payload storage, or both. A harness that stores large context blobs by reference (object store plus hash in the journal) avoids the problem on any engine.
- Pydantic AI's design (one durability capability over ten engines) is a strong precedent for vian: define a small "durable step / wait / signal" interface and implement adapters, instead of binding the harness to one engine.

### Gaps
- No primary-source documentation of Restate's internal log/replay mechanics in the agent docs fetched; the AI landing page does not describe the journaling mechanism.
- Hatchet's exact determinism rules are not stated on the durable-execution page.
- I did not verify Temporal's current Continue-As-New guidance for agent loops; the limits page doesn't give it.

---

## 2. Failure handling: retries, timeouts, idempotency, exactly-once, compensation/sagas, crash recovery

### Takeaway
No engine provides true exactly-once side effects. All provide "effectively once": at-least-once step execution, results recorded once, and idempotency keys for external mutations. The concrete value for agents is that completed LLM calls are never re-paid after a crash, and that only the failed step retries.

### Cited Findings
- Temporal: activities are at-least-once by default because retries are unlimited by default. Temporal guarantees an activity is *observed* as completed exactly once, but the body may run, and partially complete, more than once. Recommended idempotency key: Workflow Run ID + Activity ID — [Temporal docs](https://docs.temporal.io/activity-definition), [Temporal blog](https://temporal.io/blog/idempotency-and-durable-execution)
- A successful activity run and the recording of its result are not atomic; in rare cases the activity succeeds but the result isn't recorded — [Temporal community](https://community.temporal.io/t/is-it-sufficient-for-the-safety-of-an-activity-if-it-is-atomic-even-if-not-idempotent/8162)
- Research framing: true exactly-once is generally unattainable, so systems pair at-least-once delivery with idempotent effects ("effectively-once") (2021, older) — [arXiv 2103.00033](https://arxiv.org/pdf/2103.00033)
- Temporal + OpenAI Agents SDK: rate-limited LLM calls wait and resume, downstream requests are retried until they succeed, and a restarted app resumes using stored Activity results, "which saves compute and token costs" — [Temporal blog](https://temporal.io/blog/announcing-openai-agents-sdk-integration)
- DBOS: steps are at-least-once, but "once a step has completed, it will never be re-executed". Database transactions commit exactly once. A custom workflow ID acts as an idempotency key, with `workflow_id_reuse_policy="reject"` available. Timeouts are durable and cancel children. Workflows that throw an uncaught exception end in `ERROR` and are not recovered — [DBOS docs](https://docs.dbos.dev/python/tutorials/workflow-tutorial)
- Inngest: only the failed step retries, with backoff and a configurable `retries` count. `NonRetriableError` stops retries for permanent errors. Exhausted retries throw, and the error can be fed back to the model as a tool result. Failure handlers do cleanup (a compensation hook), idempotency keys protect writes and payments, and runs can be cancelled externally — [Inngest docs](https://www.inngest.com/docs/learn/durable-agents)
- Restate 1.5 (1 Oct 2025, older) added *pausing* as an alternative to failing once retries run out. Restate 1.6 (11 Feb 2026) added manual pause/resume, restart from any point in the journal, and moving invocations between deployments — [Restate 1.5](https://www.restate.dev/blog/announcing-restate-1-5), [Restate 1.6](https://restate.dev/blog/announcing-restate-1-6) (via search summary). Multi-agent calls are durable async RPC with end-to-end idempotency — [Restate blog](https://restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs)
- Azure Durable Task for Vercel AI SDK (public preview, 9–10 Dec 2026): `durableTool` with a `RetryPolicy` retries a flaky tool without repeating completed model steps. Activities run "at least once", so external mutations should use `options.durable.idempotencyKey` — [Microsoft Tech Community](https://techcommunity.microsoft.com/blog/appsonazureblog/announcing-azure-durable-task-integration-for-the-vercel-ai-sdk/4579107)
- Absurd: retries happen at task level but resume from the last completed step. Production hardening required claim handling, watchdogs that kill broken workers, deadlock prevention, leases and event-race fixes — [Armin Ronacher, Apr 2026](https://lucumr.pocoo.org/2026/4/4/absurd-in-production/)
- Ray Core: provides retries for tasks and actors and lineage reconstruction of lost objects, but if an object's owner dies, `ray.get` raises `OwnerDiedError`. The fault-tolerance docs do not claim persisted application progress across a full cluster failure — [Ray docs](https://docs.ray.io/en/latest/ray-core/fault-tolerance.html)
- Ray Workflows (the durable layer) was deprecated and scheduled for removal (Anyscale notes, 30 Mar 2025). The Ray team said "We do not plan to replace this functionality" and pointed to Airflow or Temporal — [Anyscale release notes](https://docs.anyscale.com/release-notes/platform/2025), [Ray forum](https://discuss.ray.io/t/ray-workflows-deprecated/22132)

### Inferences
- vian's journal must store, per step: an idempotency key derived from (run id, step id, attempt-independent), the input hash, the result, and the status. External tool adapters should accept that key. This is what every engine converges on.
- Compensation/sagas are not a first-class agent feature in any engine reviewed. They are expressed as ordinary code (try/catch plus compensating steps, or Inngest failure handlers). vian should model "undo" as tool metadata rather than expect it from an engine.
- "Pause instead of fail" (Restate 1.5, Pydantic's `DeferredToolRequests`) suits agents well: a stuck step becomes an operator-visible state rather than a dead run.

### Gaps
- I found no first-party saga/compensation API documentation for agents in Temporal, Restate or DBOS. Saga support exists as a pattern, but I did not fetch those pages.
- Chris Gillum's "Common pitfalls with durable execution frameworks" (Medium) returned 403, so it was not read.

---

## 3. Long-running work and human-in-the-loop: signals, multi-day approvals, timers

### Takeaway
This is the main reason to adopt durable execution for a harness whose approvals could not survive a restart. Every engine offers "wait for event/signal with timeout" that holds no worker, thread or connection, persisted durable timers, and resume on a different process after a restart. They differ in whether in-flight work keeps running during a wait.

### Cited Findings
- Inngest: `step.waitForEvent()` pauses until a matching event arrives or a timeout (examples use 24 h) passes. The docs say to handle approved, rejected and no-response. `step.sleep`/`sleepUntil` are also available. "Waiting holds no worker or connection." `step.invoke()` runs sub-agents durably. A sandbox can be paused while awaiting approval — [Inngest docs](https://www.inngest.com/docs/learn/durable-agents)
- Restate: suspends an agent waiting for "a person, a webhook, or a timer" and resumes when the answer arrives, including on AWS Lambda — [Restate docs](https://docs.restate.dev/ai). Restate Harness exposes `ask`, `steer`, `approve` and `interrupt` handlers. Signals steer or interrupt a running loop, and interrupting the parent cancels sub-agents — [restatedev/harness](https://github.com/restatedev/harness)
- DBOS: `DBOS.recv(topic, timeout_seconds)` waits for messages. `DBOS.sleep()` stores the wakeup time in Postgres and survives restarts. `suspend=True` (Enterprise Extensions) frees memory, threads and queue capacity during long waits — [DBOS docs](https://docs.dbos.dev/python/tutorials/workflow-tutorial). Waits can last "days or weeks" — [DBOS](https://docs.dbos.dev/why-dbos)
- Temporal: agents "can wait for human or external input without polling". Token streaming goes through Workflow Streams (public preview, Python/TS) — [Temporal blog, 30 Oct 2026](https://temporal.io/blog/ai-framework-integrations)
- Pydantic AI's comparison of engine wait behaviour: Temporal, Prefect and Azure Durable Task keep work running across a wait. DBOS does too. Hatchet's evicted tasks end running work. AWS Lambda, Absurd and pgtask end the run when a wait starts. Render Workflows refuses waits; there you end the run with `DeferredToolRequests` and start a new one, which "works on every engine" — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)
- Pydantic AI caveat: on Temporal, "events from activities arrive when the activity completes, not while it runs", which limits mid-activity streaming — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)
- Hatchet: approval gates use WaitForEvent, which frees the worker slot while waiting. Sleep and event waits can be combined with OR — [Hatchet agents guide](https://docs.hatchet.run/guides/ai-agents) (via search summary), [Hatchet docs](https://docs.hatchet.run/home/durable-execution)
- Trigger.dev v4 (GA 18 Aug 2025, older): Waitpoints pause runs for HITL approval, HTTP callbacks and idempotency. One waitpoint can block many runs, and a run can wait on many waitpoints — [Trigger.dev changelog](https://trigger.dev/changelog/trigger-v4-ga), [launch week](https://trigger.dev/launchweek/2/trigger-v4-ga)
- AWS Lambda durable functions: waits suspend without compute charges, and total execution can last up to 1 year — [AWS docs](https://docs.aws.amazon.com/lambda/latest/dg/durable-functions.html)
- Vercel Workflows: hooks pause until an external trigger (HITL). Sleep ranges from minutes to months with no compute used. `getWritable()` gives resumable persistent streams, and `WorkflowChatTransport` resumes a chat stream from the last event received — [Vercel blog](https://vercel.com/blog/a-new-programming-model-for-durable-execution). AI SDK's `WorkflowAgent` (`@ai-sdk/workflow`) handles step boundaries and tool-approval flows — [AI SDK docs](https://ai-sdk.dev/docs/reference/ai-sdk-workflow) (via search summary)
- Azure Durable Task + Vercel AI SDK: a tool's `needsApproval` pauses the run, which can wait "hours or days" without holding a worker thread or HTTP request. Decisions persist and survive restarts. `DurableChatTransport` handles browser reconnection — [Microsoft](https://techcommunity.microsoft.com/blog/appsonazureblog/announcing-azure-durable-task-integration-for-the-vercel-ai-sdk/4579107)
- Cloudflare: Workflows GA (Apr 2025, older) added `step.waitForEvent`. Agents SDK v0.3.7 (3 Feb 2026) integrated Workflows with `step.updateAgentState`, and the docs show approval-with-timeout — [Cloudflare blog](https://blog.cloudflare.com/workflows-ga-production-ready-durable-execution/), [changelog](https://developers.cloudflare.com/changelog/2026-02-03-agents-workflows-integration)
- LangGraph: in `"exit"` durability mode, state persists on a HITL interrupt. Resuming sends a `Command`, and the interrupted node re-runs from its start — [LangChain docs](https://docs.langchain.com/oss/python/langgraph/durable-execution)

### Inferences
- The pattern that would fix vian's predecessor: an approval is a durable "wait(signal_name, timeout)" journal entry plus an inbound API that appends the decision to the journal. A restart simply re-reads the journal. The run process does not need to exist while waiting.
- Because LangGraph re-runs the whole interrupted node on resume, any side effect before an `interrupt()` in that node repeats. Engines with per-step journaling avoid this. That favours fine-grained steps in vian.
- Pydantic's `DeferredToolRequests` pattern (end the run, persist pending approvals, start a new run with results) is the most portable HITL mechanism and needs no engine-level waits. It is a good baseline for a build-your-own journal.

### Gaps
- I did not obtain Temporal's specific Signal/Update docs for agent approvals in this pass, beyond the blog statement.
- I did not confirm Hatchet's maximum wait durations or Inngest's maximum `waitForEvent` timeout.

---

## 4. Concurrency, fan-out, scaling, multi-tenant isolation

### Takeaway
Agent workloads need per-tenant fairness and per-key concurrency limits (to cap model spend and respect provider rate limits) more than raw throughput. Inngest, Hatchet, Temporal (Priority & Fairness GA in 2026), DBOS queues and Restate (per-key Virtual Objects, Virtual Queues) all provide this. Ray is the outlier: built for compute scaling, not durable orchestration.

### Cited Findings
- Inngest flow control: concurrency per function or per key (user/account), throttling of run starts, and multi-tenancy "gives each tenant a fair share" — [Inngest docs](https://www.inngest.com/docs/learn/durable-agents). Concurrent steps by plan: Free 5, Pro 100, Business 500 — [Inngest pricing](https://www.inngest.com/pricing)
- Temporal: Task Queue Priority & Fairness reached GA at Replay (6 May 2026). Multi-region/multi-cloud replication is GA with a 20-minute RTO. Serverless Workers (starting with AWS Lambda) are in pre-release — [Temporal Replay 2026](https://temporal.io/blog/replay-2026-product-announcements). Snap moves 414M Stories/day on Temporal, and August 2026 saw 1.9 trillion billable actions — [Temporal Series E blog](https://temporal.io/blog/temporal-raises-usd550m-series-e-at-usd12-55b-valuation-ai)
- Hatchet: `GROUP_ROUND_ROBIN` concurrency dispatches the next queued run per group in round-robin order, which "prevents any one group from monopolizing the available resources". Worker affinity (beta) uses labels with required or weighted matching, useful for GPU routing. There is also a worker-level `max_runs` cap — [Hatchet concurrency docs](https://docs.hatchet.run/home/features/concurrency/round-robin), [worker affinity](https://docs.hatchet.run/v1/advanced-assignment/worker-affinity) (via search summary)
- DBOS: Postgres-backed queues with concurrency limits, rate limits, timeouts and priorities — [DBOS](https://dbos.dev/dbos-transact). Explicit queue listening (Mar 2026) lets processes listen only to specific queues, such as separate GPU, CPU or per-tenant queues — [DBOS March 2026](https://www.dbos.dev/blog/dbos-new-features-march-2026). Vendor claim of >1M workflows/s across 50 Postgres shards (unverified benchmark) — [DBOS](https://dbos.dev) (via search summary)
- Restate: each session is a Virtual Object that handles one request at a time, so concurrent messages cannot interleave a conversation. Concurrency limits cap concurrent agents to control model spend — [Restate docs](https://docs.restate.dev/ai). v1.8.0 (14 Oct 2026) turned on Virtual Queues by default — [Restate changelog](https://docs.restate.dev/changelog/)
- Cloudflare Workflows: 50,000 concurrency and a 300 creation rate limit after a control-plane rearchitecture (Agents Week 2026) — [Cloudflare blog](https://blog.cloudflare.com/agents-week-in-review) (via search summary)
- Inngest Connect: outbound persistent WebSocket workers (no inbound endpoint). Free plan allows 3 concurrent worker connections, paid plans 20. Still listed as public beta — [Inngest docs](https://www.inngest.com/docs/setup/connect) (via search summary)
- Temporal OpenAI integration: parallel agent calls each run as their own Activity and scale independently across processes — [Temporal blog](https://temporal.io/blog/announcing-openai-agents-sdk-integration)

### Inferences
- For vian, model concurrency keys (per tenant, per model provider, per GPU pool) as first-class step attributes. Every engine maps these to its own primitives, and they matter more than workflow throughput.
- The single-writer-per-session semantics (Restate Virtual Objects, Inngest concurrency key = session) solve a real agent bug class: two user messages racing on one conversation's state. A home-built journal needs a per-session lock or queue.

### Gaps
- No independent (non-vendor) benchmarks comparing engines' throughput or latency for agent-shaped workloads were found.
- Temporal's own per-namespace multi-tenant isolation guidance was not fetched.

---

## 5. Integration with agent frameworks; model-agnosticism

### Takeaway
By late 2026 the integration matrix is dense and largely commoditised. Temporal has GA plugins for OpenAI Agents SDK, Google ADK, AWS Strands, LangGraph, Vercel AI SDK and Gemini SDK. Restate covers Vercel AI SDK, OpenAI Agents, Google ADK, Pydantic AI and LangChain, plus its own harness. DBOS covers OpenAI Agents, Pydantic AI, LlamaIndex and Vercel AI SDK. Pydantic AI supports ten engines. All engines are model-agnostic, because the model call is just user code inside a step.

### Cited Findings
- Temporal GA integrations (30 Oct 2026) are built on the Temporal Plugin API in `temporalio/ai-integrations`. Partner-built: Pydantic AI, Mastra, Braintrust — [Temporal blog](https://temporal.io/blog/ai-framework-integrations), [GitHub](https://github.com/temporalio/ai-integrations). The integration also emits data into OpenAI's tracing, so runs appear in both dashboards — [Temporal blog](https://temporal.io/blog/announcing-openai-agents-sdk-integration). Sandbox-agent demo shipped in OpenAI's repo (Apr 2026) — [Temporal blog](https://temporal.io/blog/introducing-temporal-and-agentic-sandboxes-openai-agents-sdk) (via search summary)
- Restate offers three routes: Restate Harness, SDK integrations (Vercel AI SDK, OpenAI Agents SDK, Google ADK, Pydantic AI, LangChain), or a custom harness in any Restate SDK language. Virtual Objects, workflows and service calls "don't depend on the harness", so you can switch frameworks — [Restate docs](https://docs.restate.dev/ai)
- DBOS: OpenAI Agents SDK (SQLite or Postgres backed, HITL, parallel tool calls), Pydantic AI, and a DBOS MCP server for agents to inspect and fork workflows (Mar 2026) — [DBOS](https://www.dbos.dev/blog/dbos-new-features-march-2026). Also LlamaIndex and Vercel AI SDK (`@dbos-inc/vercel-ai`) — [LlamaIndex docs](https://developers.llamaindex.ai/python/llamaagents/workflows/dbos/), [DBOS](https://dbos.dev) (via search summary)
- Inngest durable agents use any provider SDK. Examples use the Anthropic SDK in TS/Python and go-openai in Go — [Inngest docs](https://www.inngest.com/docs/learn/durable-agents). AgentKit (TypeScript) has networks, routers and state (early access in Nov 2024). The repo shows 983 stars on 21 Dec 2026 with its last push on 29 Apr 2026, which suggests slower development than the core engine — [Inngest blog](https://www.inngest.com/blog/ai-orchestration-with-agentkit-step-ai), [GitHub](https://github.com/inngest/agent-kit). Mastra has a separate `createInngestAgent()` — [Mastra](https://mastra.ai/reference/agents/inngest-agent)
- Pydantic AI: ten engines listed in §1. Credentials in model settings, `deps` and tool arguments end up in engine history unless resolved via `resolve_model_settings()`. Changing tool placement on a deployed agent can break in-flight runs (except on DBOS) — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)
- Hatchet: `HatchetDurability` in Pydantic AI runs model requests and tool calls as Hatchet child tasks and needs engine ≥ v0.80.0 — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/hatchet/) (via search summary)
- Trigger.dev v4 can convert tasks into AI SDK tools — [Trigger.dev](https://trigger.dev/changelog/trigger-v4-ga)
- Prefect: ControlFlow was archived. Its engine merged into Marvin 3.0, which Prefect "passively maintain[s]" (archive pushed 22 Aug 2025) — [ecosyste.ms](https://awesome.ecosyste.ms/projects/github.com%2Fprefect-archive%2FControlFlow), [Marvin README](https://github.com/PrefectHQ/marvin), [Prefect forum](https://linen.prefect.io/t/29740260/hi-guys-do-you-know-if-the-prefect-developers-gave-up-on-htt). Prefect's durable agent path today is `PrefectDurability` in Pydantic AI (tasks with caching and idempotency keys) — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)
- Thoughtworks Radar vol. 35 (15 Apr 2026) puts "ignoring durability in agent workflows" in Caution/Hold. "Teams should start with native durable execution support in their agent framework" (LangGraph, Pydantic AI) and move to standalone platforms (Temporal, Restate, Golem) as workflows become more critical — [Thoughtworks](https://www.thoughtworks.com/en-in/radar/techniques/ignoring-durability-in-agent-workflows)

### Inferences
- Model-agnosticism is not a differentiator between engines; framework-integration quality is. For a harness like vian, which is itself the framework layer, the relevant question is which engine's primitives (step, wait, signal, child, state) are easiest to target from its own loop. Restate (custom harness on durable coroutines), DBOS (library) and Temporal (Plugin API) all explicitly support "bring your own harness".
- The Pydantic AI caveats (credentials recorded in history, tool-placement changes breaking in-flight runs) are general lessons for vian's journal design: redact or secret-reference step inputs, and version the tool catalogue per run.

### Gaps
- I did not verify a first-party LangGraph-on-Restate or LangGraph-on-DBOS integration.
- Microsoft Agent Framework's own durable-agent integration was referenced but not detailed in the fetched page.

---

## 6. Suitability for heterogeneous models (LLMs plus ML/decision models, GPU inference)

### Takeaway
Durable engines orchestrate. They don't serve models. For a harness mixing LLM APIs, decision models and GPU inference, the robust pattern is a durable engine (journal, waits, retries) whose steps call into a serving layer (Ray Serve/vLLM, provider APIs), with routing of steps to GPU-labelled workers or queues. Ray is the strongest serving/compute layer but no longer has a durable workflow layer of its own.

### Cited Findings
- Ray Serve LLM is engine-agnostic (vLLM, SGLang via an LLMEngine protocol), with autoscaling including scale-to-zero and custom request routing — [Ray docs](https://docs.ray.io/en/latest/serve/llm/architecture/overview.html) (via search summary). Anyscale reports Ray Serve LLM matching vllm-router throughput on prefill-heavy, decode-heavy and "agentic multi-turn" workloads (vendor claim) — [Anyscale blog](https://www.anyscale.com/blog/ray-serve-inference-lower-latency-higher-throughput-haproxy) (via search summary). Anyscale positions Ray Serve for multi-model mixed CPU+GPU pipelines — [Anyscale](https://www.anyscale.com/composite-ai-inference) (via search summary)
- Ray Workflows is deprecated with no replacement; Ray pointed users to Airflow or Temporal (Mar 2025, older) — [Ray forum](https://discuss.ray.io/t/ray-workflows-deprecated/22132)
- Ray Core does not document persisted application progress across a full cluster failure. Objects whose owner died are unrecoverable (`OwnerDiedError`) — [Ray docs](https://docs.ray.io/en/latest/ray-core/fault-tolerance.html)
- ZenML's critique of long-lived worker pools: they create problems with versioning, state cleanup and "heterogeneous resource needs (LLM, GPU, large memory)". The alternative is one ephemeral container per execution (ZenML's Kitaru) — [ZenML, May 2026](https://www.zenml.io/blog/where-durable-execution-is-headed)
- Engine-level routing to specialised hardware: Hatchet worker-affinity labels (beta) — [Hatchet](https://docs.hatchet.run/v1/advanced-assignment/worker-affinity); DBOS explicit queue listening for "GPU, CPU, or per-tenant queues" — [DBOS](https://www.dbos.dev/blog/dbos-new-features-march-2026); Temporal task queues per worker pool plus Standalone Activities (public preview May 2026) — [Temporal Replay 2026](https://temporal.io/blog/replay-2026-product-announcements)
- Prefect acquired Dagster Labs (announced 13 Jul 2026). Dagster and Dagster+ keep their names, license and roadmap, ~40 Dagster staff join Prefect, and Prefect "has operated profitably for the past year". Dagster's agent positioning centres on data and asset context (Compass, `dg` CLI) rather than durable agent execution — [Dagster letter](https://dagster.io/blog/prefect-is-acquiring-dagster), [Pulse2](https://pulse2.com/prefect-acquiring-dagster-labs/), [dagster.io](https://dagster.io/) (via search summary)

### Inferences
- For vian: treat a GPU or decision-model inference call as just another journaled step. The journal records input, output and model version, which also makes decision-model outputs auditable and replayable. Put serving (Ray Serve/vLLM/Triton) behind an endpoint and keep it out of the durable layer.
- Dagster and Prefect are useful when agent runs depend on data/ML pipeline state (features, retraining), not as the per-step agent journal.

### Gaps
- No engine-specific GPU-scheduling benchmark or case study for agent workloads was found.
- I did not confirm the latest Ray release number or any 2026 Ray-native durable-agent effort.

---

## 7. Popularity and maturity signals (late 2026)

### Takeaway
Temporal is the clear category leader by funding, revenue growth and AI-lab adoption (OpenAI). The second tier is Restate, Inngest, DBOS, Hatchet and Trigger.dev, plus hyperscaler-native options (AWS Lambda durable, Cloudflare, Azure Durable Task, Vercel Workflows) that matter a lot for teams already on those platforms.

### Cited Findings
**GitHub stars (GitHub API, 21 Dec 2026):** Temporal 25,185 (MIT); Ray 44,571 (Apache-2.0); LangGraph 46,564 (MIT); Airflow 48,000; Prefect 24,361; Trigger.dev 16,992 (Apache-2.0); Dagster 16,569; Hatchet 8,483 (MIT); Cloudflare agents 6,295 (MIT); Marvin 6,226; Inngest 6,144 (SSPL with Apache-2.0 future license, i.e. delayed open source); Restate 4,850 (BSL 1.1, which bars offering a public Restate platform service); Vercel workflow 2,583; DBOS transact-py 1,770 and transact-ts 1,479 (MIT); Golem 1,537 (BSL 1.1); AgentKit 983; Restate Harness 38 — [GitHub API](https://api.github.com/repos/temporalio/temporal) (and equivalent per-repo endpoints, e.g. [restatedev/restate](https://github.com/restatedev/restate), [inngest/inngest](https://github.com/inngest/inngest))

**Temporal**
- Series E of $550M at a $12.55B valuation (14 Sep 2026), led by Lightspeed. Series D of $300M at $5B (Feb 2026, a16z). Series C of $146M at $1.72B (Mar 2025, older). About $1.2B raised in total — [Temporal blog](https://temporal.io/blog/temporal-raises-usd550m-series-e-at-usd12-55b-valuation-ai), [SiliconANGLE](https://siliconangle.com/2026/09/14/software-reliability-specialist-temporal-valued-at-12-55b-in-550m-round/), [Temporal Series D](https://temporal.io/blog/temporal-raises-usd300m-series-d-at-a-usd5b-valuation)
- Metrics from the Series E post: ARR up >200% YoY; >4,300 paying customers (+139% YoY); 43M+ OSS installs; 1.9T billable actions in Aug 2026; OpenAI's Temporal usage grew 60× in under a year; team of 570. OpenAI VP Infra: "Durable Execution is more than ever a core requirement for modern AI systems." — [Temporal blog](https://temporal.io/blog/temporal-raises-usd550m-series-e-at-usd12-55b-valuation-ai)
- Codex relies on Temporal for "core control flows" according to Temporal (May 2025, older, Temporal's own claim) — [Temporal blog](https://temporal.io/blog/improving-java-sdk-codex-openai) (via search summary)
- 2026 releases: Worker Versioning GA (30 Mar 2026); Worker Controller GA (4 May 2026); and at Replay (6 May 2026) Workflow Streams (preview), External Payload Storage (preview), Standalone Activities (preview), Rust SDK (preview), and Nexus GA for Python — [Temporal Worker Versioning GA](https://temporal.io/blog/ga-worker-versioning-public-preview-upgrade-on-continue-as-new), [Replay 2026](https://temporal.io/blog/replay-2026-product-announcements)

**Restate**
- $7M seed (Jun 2024, older, Redpoint). $20M Series A on 30 Sep 2026 led by Singular, with Redpoint and Capital One Ventures; $27M total. Named customer: Replit. Unnamed Fortune 500 financial customers. "Multiple six- and seven-figure contracts". Founders include Stephan Ewen (Apache Flink co-creator) — [TechCrunch](https://techcrunch.com/2026/09/30/restate-lands-20m-as-the-need-for-durable-infrastructure-increases-with-ai-agents/), [TechCrunch 2024](https://techcrunch.com/2024/06/12/restate-raises-7m-for-its-lightweight-workflows-as-code-platform)
- Releases: v1.6 (Feb 2026), v1.8.0 (14 Oct 2026), v1.8.1-hotfix.3 (20 Nov 2026) — [Restate changelog](https://docs.restate.dev/changelog/). An agent company, Aient, runs about 87 controller loops and services on Restate — [Restate](https://restate.dev/use-cases/aient) (via search summary)

**Inngest**
- $21M Series A (Sep 2025, older). Reported leads differ: Altimeter vs Notable. Total roughly $30–34M per aggregators, which disagree — [Inngest blog](https://inngest.com/blog/announcing-inngest-series-a), [CB Insights](https://www.cbinsights.com/company/inngest/financials). Customer mentioned: SoundCloud. No 2026 round found.

**DBOS**
- $8.5M seed (Mar 2024, older). Co-founded by Mike Stonebraker (Postgres creator) and Matei Zaharia (Databricks/Spark) — [TechCrunch](https://techcrunch.com/2024/03/12/new-startup-from-postgres-creator-puts-the-database-at-heart-of-software-stack/). Patent on its durable execution architecture announced Aug 2026 — [Webull/PRNewswire](https://www.webull.com/news/15345284632241152) (via search summary). Monthly feature releases through 2026, including a Databricks/Lakebase partnership — [DBOS blog](https://www.dbos.dev/blog/building-durable-agents-dbos-databricks). No newer funding found.

**Others**
- Trigger.dev: $16M Series A (Dec 2025, Standard Capital); v4 GA Aug 2025 — [Trigger.dev blog](https://trigger.dev/blog/series-a). An aggregator mentions SOC 2 Type II (30 Oct 2026) and an early-November 2026 security disclosure. Unverified, treat with caution — [Simplify](https://simplify.jobs/c/Trigger-Dev)
- Hatchet: MIT-licensed, Postgres-backed. 8,483 stars. Funding not verified in this pass.
- Vercel Workflows: GA reported 23 Apr 2026 (secondary source — [Dutch IT Channel](https://www.dutchitchannel.nl/news/730354/vercel-workflows-nu-officieel-beschikbaar)). Vercel's own post references "Workflow SDK 5 going generally available" — [Vercel blog](https://vercel.com/blog/a-new-programming-model-for-durable-execution)
- Golem 1.5 "The Agent Runtime" (WASM-based). The Cloud service was in Developer Preview, with paid GA planned for Q3 2026 per Golem's own site; the 1.5 year is unconfirmed — [Golem](https://deploy-preview-3590--golemcloud.netlify.app/blog/golem-1-5-the-agent-runtime) (via search summary)
- Orkes (Netflix Conductor lineage) raised $60M (BusinessWire, 23 Apr 2026). The page returned 403, so this is known from search title only — [BusinessWire](https://www.businesswire.com/news/home/20260423550324/en/Orkes-Raises-60M-as-Developers-Increasingly-Use-Its-Platform-to-Deploy-AI-Confidently-in-Production)
- Analyst signal: Gartner (Oct 2025) says durable execution "will become a differentiator for agent performance in complex, long-running tasks at scale" (abstract only) — [Gartner](https://www.gartner.com/en/documents/7094332)

### Inferences
- License matters for a product like vian. Temporal, DBOS, Hatchet and Absurd use permissive licenses (MIT). Restate and Golem use BSL (no competing hosted platform). Inngest uses SSPL, with a delayed Apache-2.0 grant. If vian might be offered as a hosted multi-tenant platform, check Restate's and Inngest's license terms carefully.
- Temporal's revenue and OpenAI adoption make it the lowest-risk "won't disappear" choice. Restate's Series A and own-harness release make it the most agent-native of the challengers.

### Gaps
- I couldn't verify Hatchet's funding, Inngest's 2026 metrics, or any DBOS customer names from primary sources.
- The Orkes funding details could not be read (403).

---

## 8. Costs, operational burden, and criticisms

### Takeaway
The main costs are (1) operating a separate cluster or paying per action (Temporal), (2) versioning in-flight executions under deterministic replay, the most-cited pain, and (3) the determinism discipline itself. Library-style engines (DBOS, Absurd, the pgtask family) trade features and UI for "just Postgres". Serverless options (AWS Lambda durable, Vercel, Cloudflare, Inngest) trade portability for zero ops.

### Cited Findings
- Temporal Cloud pricing: pay-as-you-go with no base fee (support is 10% of usage). Business is "greater of $500/mo or 10% of usage". Actions cost $50/M for the first 5M, tapering to $25/M at 100–200M. Active storage is $0.042/GBh and retained storage $0.00105/GBh. Activity starts *and retries*, timers, signals, updates and queries all count as actions. Replay actions are not billed — [Temporal pricing](https://temporal.io/pricing)
- Inngest pricing: Free gives 50k executions/month. Pro starts at $99/month with 1M executions and 100 concurrent steps. Business starts at $499/month with 10M executions. Every step counts as an execution (a function with 5 steps uses 6 executions). Self-hosting is possible, but support isn't guaranteed for self-hosted instances — [Inngest pricing](https://www.inngest.com/pricing), [Inngest self-hosting](https://www.inngest.com/docs/self-hosting)
- DBOS: Conductor (management plane) self-hosted uses a proprietary license, and commercial or production use requires a paid key. Alerting requires the Teams plan — [DBOS March 2026](https://www.dbos.dev/blog/dbos-new-features-march-2026)
- DBOS's critique of Temporal: it requires a separate orchestration server, a worker cluster and datastores (Cassandra/Elasticsearch) "on the critical path" (vendor claim) — [DBOS](https://docs.dbos.dev/why-dbos)
- Vercel's critique of dedicated orchestrators: they need long-lived processes in Kubernetes and are "distributed systems you pay for on top of your core application compute" (vendor claim) — [Vercel blog](https://vercel.com/blog/a-new-programming-model-for-durable-execution)
- Versioning is the most-cited pain. Reordering or inserting a step or renaming an activity can invalidate in-flight executions. Mitigations are patch markers, worker versioning, or running old and new code side by side — [Superdurable](https://superdurable.io/blog/durable-execution-is-still-early/), [Victor Bona](https://www.victorbona.dev/blog/durable-execution-youre-already-building-it-badly) (practitioner blogs, via search summary). Temporal's answer: Worker Versioning GA (Mar 2026) pins workflows to the build that started them, used with rainbow deployments. Requires Server ≥ v1.29.1 — [Temporal](https://temporal.io/blog/ga-worker-versioning-public-preview-upgrade-on-continue-as-new), [docs](https://docs.temporal.io/production-deployment/worker-deployments/worker-versioning/)
- DBOS workflow patching (Mar 2026): new executions take the new path and existing ones resume with their original logic — [DBOS](https://www.dbos.dev/blog/dbos-new-features-march-2026)
- Latency: "almost all current generation durable execution systems have cumulative latency overheads that scale with the depth of the task graph" — [Superdurable](https://superdurable.io/blog/durable-execution-is-still-early/) (via search summary). Restate claims it "adds only milliseconds per step" (vendor) — [Restate docs](https://docs.restate.dev/ai)
- Durable engines can be a poor fit for short, independent, idempotent jobs — [CodeWords](https://www.codewords.ai/blog/what-is-durable-execution) (via search summary)
- Agent-specific tension: durable engines forbid non-deterministic workflow bodies, while LLM-authored or frequently changed agent code makes the allowed edits unclear (arXiv 2611.06967) — [arXiv](https://arxiv.org/pdf/2611.06967) (via search summary)
- LangGraph: a forum post reports 30 bugs in durable-execution features (interrupts, resumes, retries); resolution status unknown — [LangChain forum](https://forum.langchain.com/c/oss-product-help-lc-and-lg/langgraph/13.md) (via search summary)
- Durability is not storage. Pydantic offers `StepPersistence` for save/resume/fork without an engine — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)

### Inferences
- Per-action pricing interacts badly with chatty agents. Each LLM call, tool call, retry, timer and signal is a billable action on Temporal Cloud, so a 50-step agent with retries and approvals can generate hundreds of actions per run. Model this before committing (roughly $0.025–$0.05 per 1,000 actions at list price).
- Pinning (Temporal) or patching (DBOS) solves versioning only if vian records a code/tool-catalogue version per run. A build-your-own journal should do this from day one.

### Gaps
- No independent total-cost-of-ownership comparison (self-hosted Temporal vs DBOS vs Restate) was found.
- Restate Cloud and DBOS Cloud pricing were not fetched.

---

## 9. Lessons for vian: build on an engine vs build your own journal

### Takeaway
2026 evidence supports a hybrid. Design vian around an engine-neutral durable interface (step, wait-for-signal with timeout, sleep, child run, per-key concurrency, run/step versioning) with a Postgres journal as the built-in default, following Absurd/DBOS/pgtask/Pydantic `StepPersistence`, plus adapters for Temporal and/or Restate when users need scale, multi-region or managed ops. Building a journal is small. Operating one is where the work is: leases, watchdogs, event races, partition cleanup, UI.

### Cited Findings
- A home-built Postgres engine (Absurd) needed, in five months of production, hardened claim handling, watchdogs, deadlock prevention, lease management and event-race fixes, plus a CLI and dashboard. Known gaps: no scheduler, no push or webhooks, no partitioning (cleanup is expensive). Ronacher: a durable execution library "can't support a company" on its own, and a good ecosystem (UI and debugging tools) is hard to get from a "throwaway implementation" — [Armin Ronacher, Apr 2026](https://lucumr.pocoo.org/2026/4/4/absurd-in-production/)
- Design convergence in agent-oriented engines: checkpoint replay, state in a database, compute released during waits, and an interface for external agents (skills, MCP). Drivers: "agent steps cost money, so retries from scratch are unacceptable", small teams need low ops, and waiting should be free — [ZenML, May 2026](https://www.zenml.io/blog/where-durable-execution-is-headed)
- Restate positions its harness as a reference: "Adapt it, or reuse its patterns in your custom harness", built on durable coroutines, signals and state. A reference architecture includes a queue, approvals, schedules, sandboxes and child agents — [restatedev/harness](https://github.com/restatedev/harness)
- Thoughtworks: start with framework-native durability and move to standalone platforms as criticality grows — [Thoughtworks Radar, Apr 2026](https://www.thoughtworks.com/en-in/radar/techniques/ignoring-durability-in-agent-workflows)
- Pydantic AI demonstrates one agent API over ten engines, plus engine-free `StepPersistence`. It also lists the pitfalls: secrets in history, non-replayable capabilities, and tool-placement changes breaking in-flight runs — [Pydantic AI docs](https://pydantic.dev/docs/ai/capabilities/durable_execution/)
- Temporal's OpenAI integration needed upstream cooperation (OpenAI made `Runner` abstract), which shows that the harness loop has to expose a pluggable "runner" seam for engine integration — [Temporal blog](https://temporal.io/blog/announcing-openai-agents-sdk-integration)
- DBOS shows the "library + Postgres" model as a product: no separate server, Postgres queues, durable sleep and messaging, patching, and a fork-workflow capability exposed via MCP — [DBOS](https://docs.dbos.dev/why-dbos), [DBOS March 2026](https://www.dbos.dev/blog/dbos-new-features-march-2026)

### Inferences
- Concrete day-one requirements for vian distilled from all engines: (1) append-only run journal with one entry per model, tool, decision-model, wait and signal event, holding run_id, step_id, kind, input hash, output or blob reference, status, attempt, code_version and tool_catalog_version; (2) step results returned from the journal on resume, with no re-billing of LLM calls; (3) approvals as durable waits with timeout and explicit approved/rejected/expired outcomes; (4) a per-session single-writer lock or queue; (5) leases plus heartbeats plus a watchdog for worker claims; (6) idempotency keys passed to tools; (7) blob storage for large prompts and outputs; (8) secret redaction in step inputs; (9) a "pause instead of fail" terminal state and operator actions (resume, restart-from-step, fork); (10) a run-level version pin.
- Seam design: keep vian's agent loop as a pure function of (journal so far, new events), with all effects going through a `DurableContext` interface. That one seam lets the same harness run on a built-in Postgres journal, on Temporal (loop in a Workflow, effects as Activities), on Restate (loop in a handler or Virtual Object), or on DBOS (loop in a workflow, effects as steps).
- Choosing an external engine for scale: Temporal for maximum maturity, multi-language support, multi-region, and AI-lab adoption, at the price of cost per action and a determinism/versioning discipline. Restate for an agent-native harness, low latency and a single binary, with BSL licensing. DBOS for minimum ops if you already run Postgres. Inngest or Vercel for TypeScript/serverless-first teams. AWS Lambda durable, Cloudflare or Azure Durable Task if vian is tied to one cloud.

### Gaps
- No published post-mortem was found from a team that migrated off a home-built agent journal to an engine (or vice versa) with quantified results.
- No neutral benchmark of journal overhead per agent step across engines was found.
