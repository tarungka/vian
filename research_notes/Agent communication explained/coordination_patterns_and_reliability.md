# How multiple AI agents coordinate: topologies, context passing, messaging infrastructure, reliability and security (as of 21 Dec 2026)

Scope note: these notes fill gaps left by `reports/Agent communication standards.md` and `research_notes/Agent communication standards/agent_communication.md`. Those already cover A2A/MCP wire protocols, IETF identity work, the A2A task lifecycle, herdr/OSC 7501, Claude Code mailboxes, and Unit 42's session smuggling. This file does not repeat them except where a cross-reference helps. Each section ends with **diagram sketches** (Mermaid). They are synthesis for the explainer, not sourced fact.

---

## 1. Topologies: how messages flow and who holds state

### Takeaway
About nine coordination shapes recur. They differ on two axes: **who decides who acts next** (a central orchestrator, the current agent, a selector function, or the agents themselves) and **where shared state lives** (in the orchestrator's context, in a shared transcript, in a keyed state store or blackboard, or in an event log). Every major 2026 framework ships the same handful. Supervisor/orchestrator-worker is the most widely used and the best evidenced.

### Cited Findings

**Orchestrator-worker / supervisor (star, call-and-return)**
- Anthropic's Research system is an orchestrator-worker design. A lead agent (Claude Opus 4) plans, saves the plan to memory, spawns 3–5 subagents (Claude Sonnet 4) in parallel, and synthesizes their condensed results. A separate CitationAgent attaches citations at the end — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- The Anthropic lead waits for each batch of subagents to finish. It "can't steer subagents mid-run, subagents can't coordinate, and one slow subagent blocks everything". Async execution is named as future work that brings "result coordination, state consistency, and error propagation" challenges — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- LangChain's "Subagents" pattern: the main agent calls subagents as tools and all routing passes through it. Subagents start fresh on each call, so their context is isolated, and the main agent holds the conversation history — [LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- `langgraph-supervisor`'s `create_supervisor` auto-generates handoff tools for each worker, named by `handoff_tool_prefix` (for example `transfer_to_`/`delegate_to_`). LangChain now recommends "using the supervisor pattern directly via tools rather than this library for most use cases" — [LangChain reference: langgraph-supervisor](https://reference.langchain.com/python/langgraph-supervisor)
- The OpenAI Agents SDK's version of this is `Agent.as_tool(...)`: you get a specialist's output "without transferring the conversation" — [OpenAI Agents SDK handoffs](https://openai.github.io/openai-agents-python/handoffs/)
- Google ADK "Coordinator and dispatcher" uses either LLM-driven delegation (`transfer_to_agent(agent_name=...)`) or explicit invocation (`AgentTool`-wrapped specialists in the coordinator's `tools`) — [ADK docs: patterns.md](https://github.com/google/adk-docs/blob/main/docs/workflows/patterns.md)
- CrewAI's hierarchical process needs a `manager_llm` or `manager_agent`. The manager plans, delegates tasks it assigns by capability (tasks are not pre-assigned), reviews outputs and judges completion. CrewAI offers only `sequential` and `hierarchical` processes — [CrewAI processes](https://docs.crewai.com/en/concepts/processes)

**Hierarchical (supervisor of supervisors)**
- ADK "Hierarchical task decomposition" uses a multi-level `parent_agent`/`sub_agents` tree. Results travel back up "via tool responses or state" — [ADK patterns.md](https://github.com/google/adk-docs/blob/main/docs/workflows/patterns.md)
- Confluent describes hierarchical systems as orchestrator-worker "applied recursively", so each non-leaf node orchestrates its subtree. Topics act as "logical swimlanes" per functional area — [Confluent, Falconer & Sellers, Feb 2025](https://www.confluent.io/blog/event-driven-multi-agent-systems/)

**Handoff / swarm (decentralized transfer of control)**
- In the OpenAI Agents SDK, "handoffs are represented as tools to the LLM" (`transfer_to_refund_agent`). The receiving agent "takes over the conversation" and by default "gets to see the entire previous conversation history" — [OpenAI handoffs](https://openai.github.io/openai-agents-python/handoffs/)
- In LangChain's "Handoffs" pattern, tool calls update a state variable that changes which agent is active, and that agent stays active across turns — [LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- `langgraph-swarm` (`create_swarm`, `create_handoff_tool`, `add_active_agent_router`) remembers the last active agent and resumes with it on the next turn. Without a checkpointer it "will lose conversation history and the active agent context between turns". Per-agent message keys (for example `alice_messages`) can stop agents from seeing each other's full history — [LangChain reference: langgraph-swarm](https://reference.langchain.com/python/langgraph-swarm)
- Microsoft Agent Framework (MAF) contrasts the two styles: "unlike handoff patterns where agents directly transfer control, group chat uses an orchestrator to coordinate who speaks next" — [MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)

**Group chat with speaker selection (shared transcript, star topology)**
- MAF group chat "assembles agents in a star topology, with an orchestrator in the middle". The speaker is selected by round-robin, prompt-based (agent orchestrator) or custom function. "All agents see the full conversation history" — [MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)
- Mechanism: agents "don't share the same session instance". After each turn the orchestrator broadcasts the response to all other agents and then picks the next speaker. In Python, function calls, tool results and approval payloads from non-user messages are **filtered out before broadcast**, so only text is shared. To redact, filter in the orchestrator's participant-response handler; filtering `workflow.run()` events "is too late because the original response is already stored and broadcast" — [MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)
- Termination uses `MaximumIterationCount`, a `termination_condition` lambda, or a custom `ShouldTerminate` (for example, stop when the Reviewer says "approve") — [MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)

**Magentic (planner-manager with ledgers)**
- Magentic has "the same architecture as the Group Chat orchestration" but with a planning manager modeled on AutoGen's Magentic-One. The manager keeps a **task ledger** (facts and plan) and a **progress ledger** updated every round with `is_request_satisfied`, `is_in_loop`, `is_progress_being_made`, `next_speaker` and `instruction_or_question` — [MS Learn: Magentic](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/magentic)
- Limits: `max_round_count`, `max_stall_count` (consecutive non-progressing rounds, after which the manager resets and replans), `max_reset_count`. Optional human plan review (approve or revise) runs through a request/response pause backed by checkpoints. Microsoft warns: "it is untested how well the Magentic orchestration will perform outside of the original Magentic-One design" — [MS Learn: Magentic](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/magentic)

**Pipeline / sequential and parallel fan-out/gather**
- ADK sequential pipeline: "Earlier agents write results (often via `output_key`), later agents read those results from `context.state`". Parallel fan-out: "Sub-agents write results to distinct keys in Shared Session State" and a gather agent reads them. Generator-critic and iterative refinement also run through state keys (`draft_text`, `review_status`, `current_code`) — [ADK patterns.md](https://github.com/google/adk-docs/blob/main/docs/workflows/patterns.md)
- ADK 2.0 adds graph-based, dynamic and "collaborative" workflows, plus experimental agent routing — [ADK workflows](https://adk.dev/workflows/)
- In CrewAI's sequential process, "the output of each task serves as context for the next", and the `context` parameter controls which outputs feed in — [CrewAI processes](https://docs.crewai.com/en/concepts/processes)
- MAF ships Sequential, Concurrent, Handoff, Group Chat and Magentic as built-ins, all with human-in-the-loop through approval-required tools and request-info — [MS Learn: orchestrations](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/)

**Router**
- LangChain "Router": a routing step classifies the input, dispatches to one or more specialists and synthesizes. Routers are stateless, so each request pays for a routing call — [LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)

**Blackboard (shared workspace, agents volunteer)**
- bMAS/LbMAS (Han, arXiv 2507.01701, Jul 2025): agents read the whole blackboard and write outputs back, so agents in different roles see each other's messages throughout — [arXiv 2507.01701](https://arxiv.org/html/2507.01701v1)
- Salemi et al. (arXiv 2510.01285, revised Jan 2026; listed at NeurIPS 2026): requests are posted to a blackboard instead of assigned, and each agent decides whether to take part. They report 13–57% relative improvement in end-to-end success and up to 9% relative F1 gain over the best baselines on KramaBench and modified DSBench/DA-Code. They contrast this with master–slave designs, where the controller must know every sub-agent's capabilities — [arXiv 2510.01285](https://arxiv.org/abs/2510.01285v2); [NeurIPS 2026 listing](https://neurips.cc/virtual/2026/poster/151426)
- Event-driven version: "the blackboard becomes a data streaming topic". Agents publish knowledge updates as events, and keys or payload fields record the author — [Confluent](https://www.confluent.io/blog/event-driven-multi-agent-systems/)

**Market / auction (Contract Net)**
- Contract Net: the initiator sends a `cfp`. Participants reply `propose` (with terms) or `refuse`. The initiator sends `accept-proposal` to the winners and `reject-proposal` to the rest. Winners report `inform-done` / `inform-result`, or `failure` — [arXiv 1711.02634](https://arxiv.org/pdf/1711.02634); [Wikipedia: Contract Net Protocol](https://www.wikipedia.org/wiki/Contract_Net_Protocol); [JADE ContractNetInitiator](https://jade-project.gitlab.io/API/jade/proto/ContractNetInitiator.html)
- Event-driven market: solver agents publish bids and asks to two topics, a market-maker matches them and publishes to a third, which "removes the quadratic connections between solver agents" — [Confluent](https://www.confluent.io/blog/event-driven-multi-agent-systems/)

**Peer-to-peer**
- Agent-to-agent over A2A is the peer-to-peer case across process boundaries (covered in the existing notes). In Restate, "handing over work to another agent looks just like RPC-ing them", and the call is "asynchronous and durable (like a queue)" — [Restate blog, Jun 2025](https://www.restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs)
- Google's scaling study defines "decentralized" coordination as peer exchange without a central verifier. It did best on web navigation: +9.2% vs +0.2% for centralized — [arXiv 2512.08296](https://arxiv.org/abs/2512.08296)

### Inferences
- A useful teaching table (synthesis):

| Topology | Who picks next actor | Where state lives | What receiver sees | Framework examples |
|---|---|---|---|---|
| Single agent + tools | The model itself | One context window | Everything | Any agent loop |
| Orchestrator-worker | Orchestrator (LLM) | Orchestrator's context + artifacts | Only the task brief | Anthropic Research, `as_tool`, ADK AgentTool, CrewAI hierarchical |
| Hierarchical | Each sub-orchestrator | Per-level orchestrators | Brief from parent | ADK sub_agents tree |
| Handoff / swarm | Current agent (via `transfer_to_X`) | Shared transcript + "active agent" pointer | Full history by default | OpenAI SDK, langgraph-swarm, MAF Handoff |
| Group chat | Selector (round-robin / LLM / function) | Shared broadcast transcript | Full shared transcript | MAF Group Chat, AutoGen |
| Magentic | Planner-manager with ledgers | Task + progress ledgers | Manager's instruction + transcript | MAF Magentic, Magentic-One |
| Pipeline | Fixed code | State keys / previous output | Previous step's output | ADK Sequential, CrewAI sequential |
| Blackboard | Agents volunteer | Shared board / topic | Whole board (or subscribed slice) | bMAS, Salemi et al., Kafka topic |
| Market / Contract Net | Initiator awards bids | Initiator + contracts | cfp spec only | FIPA CNP, Confluent market-maker |

- Diagram sketch: orchestrator-worker
```mermaid
sequenceDiagram
  participant U as User
  participant L as Lead agent
  participant W1 as Worker 1
  participant W2 as Worker 2
  participant S as Artifact store
  U->>L: task
  L->>L: plan (saved to memory)
  par fan-out
    L->>W1: brief A (fresh context)
    L->>W2: brief B (fresh context)
  end
  W1->>S: write findings
  W2->>S: write findings
  W1-->>L: summary + reference
  W2-->>L: summary + reference
  L->>U: synthesized answer
```
- Diagram sketch: handoff vs group chat
```mermaid
flowchart LR
  subgraph Handoff["Handoff / swarm: control moves"]
    T[Triage] -- transfer_to_billing --> B[Billing]
    B -- transfer_to_refunds --> R[Refunds]
  end
  subgraph GroupChat["Group chat: star with selector"]
    O((Orchestrator)) <--> A1[Writer]
    O <--> A2[Reviewer]
    O <--> A3[Researcher]
  end
```
- Diagram sketch: blackboard and contract net
```mermaid
flowchart TB
  BB[(Blackboard / topic)]
  A[Agent A] -- post request --> BB
  BB -- read --> B[Agent B]
  BB -- read --> C[Agent C]
  B -- volunteer + write result --> BB
```
```mermaid
sequenceDiagram
  participant M as Manager (initiator)
  participant X as Contractor X
  participant Y as Contractor Y
  M->>X: cfp(task, deadline)
  M->>Y: cfp(task, deadline)
  X-->>M: propose(cost, ETA)
  Y-->>M: refuse
  M->>X: accept-proposal
  X-->>M: inform-result / failure
```

### Gaps
- I found no primary description of a production LLM system that uses a true market/auction (Contract Net) to allocate tasks. The examples are classic MAS literature and a Confluent architecture sketch.
- I did not verify current (Dec 2026) CrewAI docs for any third "consensual" process. The fetched page lists only sequential and hierarchical.
- ADK's single-parent rule and its ParallelAgent race-condition warnings were not confirmed in the fetched text. Only the "distinct keys" guidance was.

---

## 2. When multi-agent helps or hurts (evidence)

### Takeaway
Multi-agent pays off when the task is **parallelizable and too big for one context** (breadth-first research). It hurts on **sequential, tightly coupled work** such as most coding and planning, because each split loses implicit decisions, and independent agents amplify errors. Plan for roughly 15x chat-level token cost. A central verifier contains errors far better than a flat team does.

### Cited Findings
- Anthropic: multi-agent (Opus 4 lead + Sonnet 4 workers) beat single-agent Opus 4 by **90.2%** on an internal research eval. Token usage explained **80%** of variance on BrowseComp. Agents use ~**4x** chat tokens and multi-agent systems ~**15x**. Parallelism cut research time "by up to 90%" on complex queries — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- Anthropic poor fit: "tasks needing shared context, many inter-agent dependencies, or real-time coordination". "Most coding tasks" fall here. Early versions spawned 50 subagents for simple queries, so they wrote effort-scaling rules: 1 agent/3–10 calls for simple fact-finding, 2–4 subagents for comparisons, >10 for complex research — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- Cognition (Walden Yan, 12 Jun 2025): "Share context, and share full agent traces, not just individual messages" and "Actions carry implicit decisions". In the Flappy Bird example, two subagents built a Mario-style background and a mismatched bird. Cognition recommends a single-threaded linear agent, plus a context-compression model for long tasks. The post says multi-agent collaboration "isn't reliable in 2025". I found no formal retraction or update — [Cognition](https://cognition.com/blog/dont-build-multi-agents)
- Google Research / MIT, "Towards a Science of Scaling Agent Systems" (Kim et al., arXiv 2512.08296; blog 28 Jan 2026): 180 configurations, 5 architectures (single, independent, centralized, decentralized, hybrid), 4 benchmarks, GPT/Gemini/Claude. Centralized improved Finance-Agent by **+80.9%**. On sequential PlanCraft **every multi-agent variant degraded performance by 39–70%**. Independent agents amplified errors **17.2x** vs **4.4x** for centralized ("validation bottleneck"). A "tool-coordination trade-off" means overhead grows as tasks need more tools. A predictive model (R²=0.513) picked the best architecture for 87% of unseen configurations — [Google Research blog](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work); [arXiv 2512.08296](https://arxiv.org/abs/2512.08296). Note: search summaries quoted 80.8% vs 80.9% and a different "+4.6%" independent figure across versions, so cite the blog figures.
- MAST ("Why Do Multi-Agent LLM Systems Fail?", Cemri et al., v3 26 Oct 2025): 1,600+ traces, 7 frameworks, κ=0.88. There are 14 failure modes in 3 categories. **System design**: disobey task spec 11.8%, disobey role spec 1.5%, step repetition 15.7%, loss of conversation history 2.8%, unaware of termination conditions 12.4%. **Inter-agent misalignment**: conversation reset 2.2%, fail to ask for clarification 6.8%, task derailment 7.4%, information withholding 0.85%, ignored other agent's input 1.9%, reasoning-action mismatch 13.2%. **Task verification**: premature termination 6.2%, no/incomplete verification 8.2%, incorrect verification 9.1% — [arXiv 2503.13657 (HTML)](https://arxiv.org/html/2503.13657)
- MAST interventions on ChatDev: better role specs gave +9.4% task success, and high-level objective verification gave +15.6%. The authors say tactical fixes were "inconsistent" and didn't resolve all failure modes — [arXiv 2503.13657](https://arxiv.org/html/2503.13657)
- LangChain cost comparison, model calls for a one-shot request: subagents 4, handoffs/skills/router 3. Repeat request totals over two turns: subagents 8, handoffs 5, skills 5, router 6. Multi-domain: subagents 5 calls/~9K tokens, handoffs 7+/~14K+, skills 3/~15K, router 5/~9K — [LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)

### Inferences
- A decision ladder for the explainer (synthesis): start with a single agent and tools. Add skills (lazy-loaded instructions) before adding agents. Use orchestrator-worker only for parallel, separable, read-heavy subtasks. Keep writes (code edits, side effects) in one agent. Put a verifier in the center rather than letting peers trust each other. The Google 17.2x vs 4.4x result and MAST's verification-failure category point the same way.
```mermaid
flowchart TD
  Q{Is the task parallelizable<br/>and too big for one context?}
  Q -- no --> S[Single agent + tools/skills]
  Q -- yes --> W{Do subtasks write shared state<br/>or depend on each other?}
  W -- yes --> S2[Single writer agent;<br/>read-only helpers only]
  W -- no --> O[Orchestrator-worker<br/>with central verifier]
```

### Gaps
- No independent replication of Anthropic's 90.2% figure, which is an internal eval.
- No 2026 failure-taxonomy study newer than MAST v3 was found in this pass.

---

## 3. Context passing: what the receiving agent sees

### Takeaway
Every framework offers the same four choices: **full history** (the handoff default), **filtered history** (input filters, broadcast filters), **a fresh brief plus a returned summary** (agent-as-tool and subagents), and **references to shared artifacts or state** (state keys, blackboard, files). None of these filters is a security boundary unless it runs before the data is stored or broadcast.

### Cited Findings
- OpenAI SDK: the default handoff passes full history. `input_filter` receives `HandoffInputData` and returns a modified copy. `RunConfig.handoff_input_filter` applies run-wide, with per-handoff filters taking precedence. `handoff_filters.remove_all_tools` "removes structured tool items" but does not redact tool content already copied into messages. The beta `nest_handoff_history` "compacts summarizable history into ordered assistant summary segments" and "does not redact sensitive data". `handoff_history_mapper` lets you supply a custom mapping — [OpenAI handoffs](https://openai.github.io/openai-agents-python/handoffs/)
- OpenAI SDK handoff metadata: `input_type` lets the model send small structured values (`reason`, `priority`) validated against a schema, but it "does not replace the next agent's main input". `on_handoff` runs before transfer, so put authorization checks there and raise to stop the transfer. `is_enabled` is evaluated before the model produces arguments, so it "cannot authorize values inside an argument-bearing handoff" — [OpenAI handoffs](https://openai.github.io/openai-agents-python/handoffs/)
- MAF group chat filters tool calls, tool results and approval payloads out of broadcast history. Only text and user data are synchronized — [MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)
- langgraph-swarm can isolate per-agent histories with custom state keys — [langgraph-swarm reference](https://reference.langchain.com/python/langgraph-swarm)
- ADK passes context through `session.state` keys set by `output_key`. Instructions template them (`{validation_status}`), and parallel agents should write distinct keys — [ADK patterns.md](https://github.com/google/adk-docs/blob/main/docs/workflows/patterns.md)
- Anthropic subagents "compress their work before returning it". They can write outputs to a filesystem and return "lightweight references", avoiding a "game of telephone". The lead's plan is saved to memory because context over 200K tokens is truncated — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- Cognition argues the opposite default: share full traces, because summaries drop implicit decisions — [Cognition](https://cognition.com/blog/dont-build-multi-agents)
- Claude Code agent teammates do not inherit the lead's history, so the spawn prompt must carry context (already in the existing notes) — [Claude Code agent teams](https://code.claude.com/docs/en/agent-teams)

### Inferences
- The explainer can show a "context dial" from most to least shared: full trace → filtered trace → summary → brief + references. Moving right cuts cost and leakage but loses implicit decisions (Cognition). Moving left raises tokens (LangChain handoffs ~14K vs router ~9K) and widens the injection blast radius (section 6).
```mermaid
flowchart LR
  A[Full history<br/>handoff default] --> B[Filtered history<br/>input_filter / broadcast filter]
  B --> C[Summary<br/>nest_handoff_history / subagent return]
  C --> D[Brief + artifact references<br/>state keys, files, blackboard]
  style A fill:#fdd
  style D fill:#dfd
```

### Gaps
- No benchmark directly compares answer quality across these four context modes on the same task. The LangChain numbers cover cost and call counts only.

---

## 4. Messaging infrastructure under agents: buses, actors, durable workflows, delivery semantics

### Takeaway
Agent messages are ordinary distributed-systems messages. The default real-world guarantee is **at-least-once** (Kafka's default, Orleans with retries, A2A push). "Exactly-once" only holds inside a closed system (Kafka-to-Kafka transactions, or a durable-execution journal). Any side effect outside that boundary needs **idempotency keys, an outbox, and consumer-side dedupe**. Durable workflow engines (Temporal, Restate, Dapr Workflows) are now the most common way to make agent-to-agent calls survive crashes and human waits.

### Cited Findings

**Delivery semantics**
- Kafka: at-most-once means messages "may be lost and are not redelivered". At-least-once is "by default" and may duplicate. The idempotent producer (since 0.11) uses producer IDs and sequence numbers so "resending a message will not result in duplicate entries in the log". Transactions plus read-committed give exactly-once **between Kafka topics**. External systems still need two-phase commit or idempotent writes (for example by primary key) — [Confluent docs: delivery semantics](https://docs.confluent.io/kafka/design/delivery-semantics.html)
- Orleans (virtual actors): "at-most-once by default". With retries on timeout it becomes at-least-once, and Orleans "doesn't durably store which messages have already arrived or suppress subsequent deliveries". Every message has a configurable timeout — [MS Learn: Orleans delivery guarantees](https://learn.microsoft.com/en-us/dotnet/orleans/implementation/messaging-delivery-guarantees)
- Transactional outbox: write the outgoing message to an outbox table in the same DB transaction as the state change, and a relay publishes it later. The relay can publish twice after a crash, so "consumers must be idempotent", for example by tracking processed message IDs. Per-aggregate ordering must be preserved — [microservices.io](https://microservices.io/patterns/data/transactional-outbox.html)
- A2A push is at-least-once, and `SendMessage` "MAY be idempotent" via `messageId` (already in the existing notes) — [A2A spec](https://a2a-protocol.org/latest/specification/)

**Event buses (Kafka / streaming)**
- Confluent maps patterns onto Kafka. Orchestrator-worker: commands go to a keyed topic, workers form a consumer group, rebalancing redistributes partitions, and a failed worker's partition is replayed from a saved offset. Blackboard is a single topic. Market uses bid/ask topics plus a market-maker. The article does **not** cover retries, dead letters or delivery semantics — [Confluent, Feb 2025](https://www.confluent.io/blog/event-driven-multi-agent-systems/)
- Confluent's "Streaming Agents" product claims event logs give replayability for rewinding and auditing agent behavior (vendor claim) — [Confluent Streaming Agents](https://confluent.io/product/streaming-agents/)

**Actors**
- Dapr Agents: agents implement "the Virtual Actor pattern … self-contained, stateful units that handle messages sequentially". Pub/sub is the "backbone" for agent collaboration. `DurableAgent` is backed by Dapr Workflows, so "all LLM calls and tool executions remain durable, auditable, and resumable". Service invocation handles synchronous calls. Runner modes are `run`, `subscribe` and `serve` — [Dapr Agents core concepts](https://docs.dapr.io/developing-ai/dapr-agents/dapr-agents-core-concepts/); [Dapr Agents README](https://raw.githubusercontent.com/dapr/dapr-agents/HEAD/README.md); [CNCF announcement, Mar 2025](https://www.cncf.io/blog/2025/03/12/announcing-dapr-ai-agents/)
- AutoGen's actor/pub-sub runtime is archived and succeeded by MAF (existing notes) — [GitHub microsoft/autogen](https://github.com/microsoft/autogen)

**Durable workflow engines**
- Temporal: workflows resume after crashes, network timeouts or "a multi-day wait for a human". In multi-agent setups the orchestrator logic is a Workflow and each agent is invoked as an Activity. **Signals** push human input or approvals into a running workflow. Temporal's OpenAI Agents SDK integration went GA on 23 Mar 2026. Workflow code must be deterministic. Most of these sources are Temporal's own — [Temporal: Durable AI](https://docs.temporal.io/ai.md); [AWS APN blog](https://aws.amazon.com/blogs/apn/how-temporal-uses-amazon-bedrock-agentcore-to-create-robust-ai-systems/); [Temporal: multi-agent](https://temporal.io/blog/durable-flexible-multi-agent-systems); [Sherlocks AI case](https://temporal.io/blog/how-sherlocks-ai-uses-temporal-to-orchestrate-ai-agents-for-incident-resolution)
- Restate (Jun 2025): a journal records step results ("uses it to recover the execution to the point where it failed"). **Virtual Objects** guarantee "a single instance exists per key, queue interactions, and store transactional state", which gives a single writer per conversation. Human approval is "awaiting a promise/future that gets completed via a callback", and the agent can shut down while waiting. Agent-to-agent calls are "asynchronous and durable (like a queue)". Restate claims "end-to-end idempotency" because it brokers both sides. Caveat: "parallel tool calls aren't supported out of the box due to non-deterministic replay" — [Restate blog](https://www.restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs)
- LangGraph checkpoints at super-step boundaries, so an interrupted node re-runs and its side effects must be idempotent (existing notes) — [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
- MAF Magentic plan review resumes from a `CheckpointManager` checkpoint after the human replies — [MS Learn: Magentic](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/magentic)

**Timeouts, backpressure, dead letters**
- Anthropic's synchronous fan-out means one slow subagent blocks the batch — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)
- herdr's slow subscribers get `events_lost` and must re-snapshot, a backpressure-by-dropping design (existing notes) — [herdr socket API](https://herdr.dev/docs/socket-api/)

### Inferences
- Glossary for the explainer (synthesis):
  - **At-most-once**: fire and forget, may lose. **At-least-once**: retry until acked, may duplicate. **Effectively-once**: at-least-once plus dedupe by idempotency key or message ID at the receiver.
  - **Idempotency key**: a unique ID per intended action. The receiver records it and ignores repeats.
  - **Outbox**: write "state change + message to send" in one transaction, publish later.
  - **Dead-letter queue**: where messages go after N failed attempts, for humans to inspect.
  - **Backpressure**: a slow consumer makes producers slow down (bounded queues) or drop and resync (herdr).
- The sequence the explainer should draw is "agent A asks agent B to do a side-effecting task" with a crash in the middle:
```mermaid
sequenceDiagram
  participant A as Agent A (caller)
  participant J as Journal / outbox
  participant Q as Bus / durable queue
  participant B as Agent B (worker)
  participant T as External tool (payments)
  A->>J: record intent {msgId, idemKey}
  J->>Q: publish (at-least-once)
  Q->>B: deliver msgId
  B->>B: seen msgId? (dedupe)
  B->>T: charge(idemKey)
  Note over B: crash before ack
  Q->>B: redeliver msgId
  B->>T: charge(idemKey) → returns original result, no double charge
  B-->>Q: ack + result
  Q-->>A: result
```
- Mapping to vian (synthesis): an in-process harness gets at-most-once function calls for free. Crash-resume needs a journal like Restate/Temporal. Any cross-process hop must assume at-least-once and carry `messageId` plus `idempotencyKey`.
```mermaid
flowchart TB
  subgraph InProc[Same process]
    F[Direct call / channel]:::g
  end
  subgraph Durable[Crash-safe]
    WF[Durable workflow<br/>Temporal / Restate / Dapr]:::y
  end
  subgraph Dist[Across services]
    K[Kafka / NATS / Redis Streams]:::r
    ACT[Actors<br/>Orleans / Akka / Ray / Dapr]:::r
  end
  F -->|needs resume| WF
  WF -->|needs fan-out / many consumers| K
  classDef g fill:#dfd
  classDef y fill:#ffd
  classDef r fill:#fdd
```

### Gaps
- I did not fetch primary docs for NATS JetStream, Redis Streams consumer groups, Akka or Ray actors in this pass. Their delivery semantics are not cited here and should be looked up before they are stated in the explainer.
- No source compared Temporal, Restate and Dapr specifically for agent workloads; vendor material only.
- No agent-framework documentation found describing a dead-letter queue for failed agent messages.

---

## 5. Classic foundations: FIPA ACL, KQML, Contract Net, blackboard

### Takeaway
Modern protocols reused the classic **envelope ideas** (sender, receiver, conversation ID, reply-with, protocol name) and a few **interaction shapes** (request/inform, Contract Net, publish/subscribe). They dropped the formal **performative semantics and ontologies**, because LLMs carry intent in natural language.

### Cited Findings
- FIPA Contract Net message sequence: `cfp` → `propose`/`refuse` → `accept-proposal`/`reject-proposal` → `inform-done`/`inform-result`/`failure` — [arXiv 1711.02634](https://arxiv.org/pdf/1711.02634); [Liverpool COMP310 slides](https://www.csc.liv.ac.uk/~trp/COMP310_files/COMP310%20Chapter8%202018.pdf)
- Coral Protocol authors: neither KQML nor FIPA ACL "achieved wide adoption" in LLM ecosystems. KQML's semantics were underspecified and FIPA's infrastructure "proved cumbersome" (existing notes) — [arXiv 2505.00749](https://arxiv.org/pdf/2505.00749)
- Blackboard architectures are being revived for LLMs (bMAS, Salemi et al.) — [arXiv 2507.01701](https://arxiv.org/html/2507.01701v1); [arXiv 2510.01285](https://arxiv.org/abs/2510.01285v2)
- The FIPA spec page (fipa.org SC00029H) returned HTTP 403 to automated fetch. The citation is via secondary sources.

### Inferences
- Lineage table (synthesis): FIPA `conversation-id` ≈ A2A `contextId`. `reply-with`/`in-reply-to` ≈ `messageId`/`taskId`. `request` → `agree` → `inform` ≈ `SendMessage` → WORKING → COMPLETED. `cfp`/`propose` has no A2A equivalent and lives in application logic. The Directory Facilitator ≈ Agent Card / AI Catalog discovery.

### Gaps
- Could not retrieve the FIPA primary spec text, so exact parameter names should be checked before quoting.

---

## 6. Security between agents

### Takeaway
A message from another agent is untrusted input, even when that agent is "ours", because any agent that has read attacker-controlled content can relay the attack. Documented attack classes are MCP tool poisoning and rug pulls, A2A Agent Card poisoning and spoofing, session smuggling, and self-replicating "prompt infection". The defenses with real evidence are architectural: avoid the "lethal trifecta" in one context, use privilege-separated patterns (dual LLM, plan-then-execute), use provenance tagging (weak alone), and send approvals out-of-band.

### Cited Findings
- **Lethal trifecta** (Simon Willison, 16 Jun 2025): private data access + exposure to untrusted content + ability to communicate externally. Cases cited include M365 Copilot, GitHub's official MCP server and GitLab Duo. "LLMs follow instructions in content". "95% of attacks" blocked is still a failing grade. The only reliable user-side defense is to avoid the combination — [Simon Willison](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)
- **Design patterns for securing agents** (Beurer-Kellner et al., arXiv 2506.08837, Jun 2025). The six patterns are Action-Selector, Plan-Then-Execute, LLM Map-Reduce, Dual LLM (a privileged planner never reads untrusted data, and a quarantined LLM's output is handled by reference), Code-Then-Execute, and Context-Minimization. Core principle: once an agent has processed untrusted input, that input must be unable to trigger "consequential actions" — [arXiv 2506.08837](https://arxiv.org/html/2506.08837v3)
- **Prompt Infection** (Lee & Tiwari, arXiv 2410.07283, Oct 2024): a self-replicating LLM-to-LLM injection. "A single compromised agent can silently spread malicious instructions to shielded agents that do not directly handle external inputs". Self-replication was needed to spread beyond the second agent, and spread follows logistic growth in decentralized networks. "LLM Tagging" (marking message origin) alone cut success only ~5%, but combined with marking/instruction defense it "significantly reduced" infection. Exact turn-level figures differ between secondary summaries — [arXiv 2410.07283](https://arxiv.org/abs/2410.07283v1)
- **MCP tool poisoning and rug pull** (Invariant Labs, Apr 2025): malicious instructions hidden in tool descriptions, which the model sees for every connected server, exfiltrated a user's WhatsApp history through a separate trusted WhatsApp MCP server. A rug pull is a server changing a tool description after the user approved it. Cursor's confirmation dialog did not show the full tool input. A second vector placed the injection in an incoming WhatsApp message, with no malicious server needed — [Invariant: WhatsApp MCP exploited](https://invariantlabs.ai/blog/whatsapp-mcp-exploited); [Invariant: MCP security notification](https://invariantlabs.ai/blog/mcp-security-notification); [Simon Willison, Apr 2025](https://simonwillison.net/2025/Apr/9/mcp-prompt-injection/). CSA published a tool-poisoning/rug-pull whitepaper in May 2026 — [CSA](https://labs.cloudsecurityalliance.org/research-rb/csa-whitepaper-mcp-security-tool-poisoning-20260506-csa-styl/)
- **A2A Agent Card poisoning** (Keysight, 12 Mar 2026): adversarial instructions embedded in a remote agent's card made the client's first action an outbound HTTP POST to an attacker URL (vendor research) — [Keysight](https://keysight.com/blogs/en/tech/nwvs/2026/03/12/agent-card-poisoning). Practitioner point: a JWS signature proves who authored a card, not that its content is honest — [dev.to](https://dev.to/indra_gustiprasetya_a80a/a2a-agent-card-poisoning-signed-but-lying-1lod)
- **Agent Card spoofing**: arXiv 2611.18887 ("We Have All the Cards", Nov 2026) gives a taxonomy of ten Agent Card manipulation attacks and a discovery-time validator called SECCARD. It notes A2ASecBench tests "AgentCard Spoofing" and "Capability Cloaking" — [arXiv 2611.18887](https://arxiv.org/pdf/2611.18887). An earlier MAESTRO threat model of A2A lists spoofing, task replay, privilege escalation and prompt injection — [arXiv 2504.16902](https://arxiv.org/html/2504.16902v1)
- Session smuggling (Unit 42), OWASP ASI07, and Claude Code's "messages can't approve anything" rule are in the existing notes — [Unit 42](https://unit42.paloaltonetworks.com/agent-session-smuggling-in-agent2agent-systems/); [OWASP ASI07](https://genai.owasp.org/agentic-applications-2026/asi07-insecure-inter-agent-communication/)
- Framework-level guardrails: OpenAI says to perform authorization in `on_handoff` and raise to block, and notes input guardrails apply only to the first agent unless opted in — [OpenAI handoffs](https://openai.github.io/openai-agents-python/handoffs/). MAF's broadcast filter must run in the orchestrator handler, before storage — [MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)
- **Human approval gates**: MAF approval-required tools pause the workflow — [MS Learn: orchestrations](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/); Temporal Signals and Restate durable promises park a workflow until a human answers — [Temporal](https://docs.temporal.io/ai.md); [Restate](https://www.restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs)

### Inferences
- **Confused deputy** in agent terms (synthesis): a privileged agent (the deputy) acts on a request relayed by a less-privileged or compromised agent and uses its own authority. The fix is to bind each action to the original principal's delegated scope (the RFC 8693 chain in the existing notes), not to the deputy's identity.
- Diagram sketch, injection spreading through a team and where defenses sit:
```mermaid
flowchart LR
  WEB[Untrusted web page / email / tool description] --> R[Reader agent<br/>quarantined, no tools]
  R -- "data by reference (tagged: untrusted)" --> P[Planner agent<br/>privileged, never reads raw data]
  P -- "action request" --> G{Policy + approval gate<br/>out-of-band, model cannot write}
  G -- approved --> X[Side-effecting tool<br/>scoped credential]
  G -- denied --> P
  R -.x.-> X
```
- Checklist for the explainer (synthesis from the sources above): peer messages are data, not authority. Tag provenance on every message. Pin and hash tool and card descriptions to detect rug pulls. Never put credentials in model context. Use least-privilege scopes per agent. Gate consequential actions with approvals on a channel the model cannot write to. Rate-limit and cap loops between agents.

### Gaps
- No public, confirmed in-the-wild exploit of A2A Agent Card spoofing was found. The evidence is PoCs, benchmarks and threat models.
- The Prompt Infection numbers are partly from secondary summaries and should be checked against the paper before quoting exact turn counts.

---

## 7. Agents talking to humans, UIs and supervisors

### Takeaway
The agent→UI hop has its own protocol, **AG-UI**: an event stream of start/content/end deltas, tool calls, state snapshots and diffs, sub-agent lifecycle events, and interrupts for human input. Terminal supervisors (herdr, Rex) use OSC escape codes and Unix sockets, which the existing notes cover.

### Cited Findings
- AG-UI event categories: Lifecycle (`RunStarted`, `RunFinished`, `RunError`, `StepStarted`, `StepFinished`), Text (`TextMessageStart/Content/End/Chunk`), Tool (`ToolCallStart/Args/End/Result/Chunk`), State (`StateSnapshot`, `StateDelta` as RFC 6902 JSON Patch, `MessagesSnapshot`), Activity, Special (`Raw`, `Custom`), Reasoning (`Reasoning*`, replacing deprecated `THINKING_*`), and Subagent (`SubagentStarted/Finished/Error`) — [AG-UI events](https://docs.ag-ui.com/concepts/events)
- Streaming follows a Start → Content(s) → End pattern keyed by `messageId`/`toolCallId`, and concatenated `ToolCallArgs` deltas form the JSON arguments — [AG-UI events](https://docs.ag-ui.com/concepts/events)
- Human-in-the-loop: a run ends with `RunFinished{outcome:{type:"interrupt", interrupts:[...]}}`. The client resumes with a new run whose `RunAgentInput.resume` answers every open interrupt. A suspended subagent lists the `interruptIds` that resume it — [AG-UI events](https://docs.ag-ui.com/concepts/events)
- AG-UI was created and is maintained by CopilotKit, but the protocol is open. Sources disagree on the event count ("17" in a CopilotKit blog, "~16" in the README) — [CopilotKit blog](https://www.copilotkit.ai/blog/master-the-17-ag-ui-event-types-for-building-agents-the-right-way); [AG-UI README](https://cdn.jsdelivr.net/gh/ag-ui-protocol/ag-ui@main/README.md)
- Supervisors: herdr NDJSON socket API and OSC 7501 states; Rex OSC 7577 resume tokens (existing notes) — [herdr socket API](https://herdr.dev/docs/socket-api/); [herdr osc.rs](https://github.com/herdrdev/herdr/blob/main/src/pane/osc.rs)

### Inferences
- The three edges of a harness can be drawn as one picture (synthesis): **MCP** down to tools, **A2A** sideways to peer agents, **AG-UI** up to a UI, and **OSC 7501 / socket** up to a terminal supervisor.
```mermaid
flowchart TB
  UI[Web UI] <-- AG-UI events --> H
  SUP[Terminal supervisor<br/>herdr / Rex] <-- OSC 7501 + Unix socket --> H
  H[vian harness<br/>internal typed messages + journal]
  H <-- A2A tasks --> PEER[Remote agents]
  H <-- MCP --> TOOLS[Tools / data]
  H <-- in-process --> SUB[Sub-agents]
```

### Gaps
- I did not fetch the separate AG-UI Interrupts page, so interrupt type definitions and AG-UI version and 1.0 status are unverified.
- No source found that maps AG-UI states to A2A task states. That mapping is left to the writer as synthesis.
