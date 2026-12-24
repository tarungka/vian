# Follow one message from tool to swarm

> Artifact version with all diagrams drawn: https://claude.ai/artifact/9y89dXYRsDiuKQn4suMxqr

AI agents communicate the way distributed services do: by sending typed, structured messages that wrap a small amount of natural language. Almost everything that makes it work, or fail, is ordinary distributed-systems engineering: who decides who acts next, what context crosses each boundary, how a paused job resumes, and what happens when a message arrives twice. By December 2026 the standards have split into lanes. **MCP** (spec 2026-07-28) connects an agent to its tools and is now a stateless request/response protocol. **A2A** (v1.0.1 stable, v1.1.0-rc tagged) connects agents to other agents through durable *Tasks* with a state machine. **AG-UI** streams an agent's work to a user interface. Terminal supervisors use Unix sockets and the OSC 7501 escape code. Identity rides underneath all of them in OAuth tokens, with IETF work (WIMSE, RFC 8693 token exchange, identity chaining) filling in delegation across hops. The evidence on multi-agent design is sobering. Multi-agent systems use about **15x the tokens of chat** ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). They help on parallel, breadth-first work, and they **degrade sequential planning by 39–70%** ([Google Research](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work)). No protocol gives exactly-once delivery or protection against a peer agent that injects instructions. For vian, the recommendation (not a decision) is one internal, A2A-shaped message and task model written to the run journal, an explicit context mapper at every boundary, at-least-once delivery with idempotency keys, a rule that peer messages are data rather than authority, and thin adapters at four edges: MCP for tools, A2A for remote agents, AG-UI for user interfaces, and OSC 7501 plus a socket for terminal supervisors.

The report builds up in layers. It starts with one agent calling one tool, then two agents, then many. After that it covers the protocols on the wire, then how to make delivery reliable, then how to make it secure, and finally what vian should build. Every term is defined the first time it appears, and a glossary at the end collects them.

## A harness talks in four directions, and each has its own protocol

A **harness** is the program that runs an AI model in a loop: it sends the model a prompt, reads what the model wants to do, carries out those actions, and feeds results back. A harness has to talk to four kinds of counterparts, and the 2026 ecosystem has settled on a different protocol for each. The model itself sits behind a provider API. Its tools (databases, file systems, web search, internal services) sit behind **MCP**, the Model Context Protocol. Other agents, possibly run by other teams or companies, sit behind **A2A**, the Agent2Agent protocol. A person watching in a browser receives an **AG-UI** event stream, and a terminal supervisor such as herdr or Rex watches the agent through status escape codes and a local socket.

```mermaid
flowchart TB
  USER["Person in a web or chat UI"]
  SUP["Terminal supervisor such as herdr or Rex"]
  H["Harness: agent loop plus run journal"]
  MODEL["Model API: LLM, decision model, policy"]
  TOOLS["Tools and data behind MCP servers"]
  PEER["Remote agents behind A2A servers"]
  USER <-->|"AG-UI event stream"| H
  SUP <-->|"OSC 7501 status plus Unix socket"| H
  H <-->|"provider API or Open Responses"| MODEL
  H <-->|"MCP tools/call"| TOOLS
  H <-->|"A2A tasks"| PEER
```
*Figure 1. The four edges of a harness (plus the model API), each with its own wire protocol.*

The A2A project states the division plainly. MCP is "vertical": an agent calls its own tools, and the calls are mostly stateless. A2A is "horizontal": agents across team and organization boundaries hold multi-turn, stateful conversations. "A2A connects the agents to each other; MCP connects each agent to its own tools" ([A2A and MCP](https://a2a-protocol.org/latest/topics/a2a-and-mcp/)). AG-UI describes itself as the third lane, "Agent ↔ User Interaction", built on HTTP and WebSockets and born from CopilotKit's partnership with LangChain and CrewAI ([AG-UI introduction](https://docs.ag-ui.com/introduction)). Payments (x402, AP2) and identity (OAuth, WIMSE) cut across all lanes rather than forming lanes of their own.

The table below is the landscape as of 21 December 2026. Star counts come from the GitHub API on that date. The clearest signal is that MCP is deployed and measurable, A2A is standardized and supported by every major framework but has no independent count of production deployments, and several 2024–25 contenders have died or merged.

| Protocol | Purpose | Transport and wire | Maturity (Dec 2026) | Governance | Adoption signal |
|---|---|---|---|---|---|
| MCP | Agent ↔ tools and data | JSON-RPC 2.0 over stdio or Streamable HTTP | 2026-07-28 stable; Tasks extension | Linux Foundation AAIF | "close to half-a-billion downloads a month" across Tier 1 SDKs, vendor-stated ([MCP blog](https://blog.modelcontextprotocol.io/posts/2026-07-28/)); ~87k–96k registry entries, third-party counts ([Stingrai](https://www.stingrai.io/blog/mcp-server-registry-census-2026)) |
| A2A | Agent ↔ agent tasks | JSON-RPC 2.0, gRPC or HTTP+JSON; SSE streams; webhooks | v1.0.1 (28 May 2026) stable; v1.1.0-rc tag ([releases](https://github.com/a2aproject/A2A/releases)) | Linux Foundation AAIF, TSC | 27,026 stars; ">150 organizations", LF self-report ([LF](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year)) |
| AG-UI | Agent → user interface events | HTTP event stream or WebSockets | Pre-1.0, near-daily releases | ag-ui-protocol org (CopilotKit-originated) | 23,527 stars; Microsoft Agent Framework, Google ADK, AWS Strands integrations ([AG-UI](https://docs.ag-ui.com/introduction)) |
| OSC 7501 + socket | Terminal supervisor ↔ coding agent | Escape sequence in terminal output; NDJSON over Unix socket | No formal spec; parser in herdr source | Grassroots | Found across many unrelated repos ([GitHub search](https://github.com/search?q=%22OSC+7501%22&type=code)) |
| Open Responses | Multi-provider model API | HTTP plus semantic SSE events | Spec plus compliance tests | AAIF since 22 Oct 2026 ([LF](https://www.linuxfoundation.org/press/agentic-ai-foundation-announces-four-new-projects-agent-skills-open-responses-openenv-and-opensandbox)) | 1,231 stars; Vercel, OpenRouter, Hugging Face, Ollama |
| LangChain Agent Protocol | Hosting API: runs, threads, store | REST/OpenAPI | Streaming section deprecated | LangChain | 707 stars ([repo](https://github.com/langchain-ai/agent-protocol)) |
| AP2 | Signed payment mandates for agents | Extension on A2A and MCP | v0.2.0 (Apr 2026); A2A extension v0.1-alpha | Google-led | 3,307 stars ([repo](https://github.com/google-agentic-commerce/AP2)) |
| x402 | HTTP 402 micropayments | HTTP headers plus on-chain settlement | Foundation operational 14 Jul 2026 | LF x402 Foundation ([LF](https://www.linuxfoundation.org/press/linux-foundation-announces-operational-launch-of-x402-foundation-to-standardize-internet-native-payments-for-ai-agents-and-applications)) | ~40 members (secondary source) |
| AGNTCY SLIM | Encrypted group messaging fabric | gRPC over HTTP/2-3, MLS | IETF individual draft; v3.6.0 | Cisco-led | 243 stars ([repo](https://github.com/agntcy/slim)) |
| ANP | Decentralized agent web with DIDs | HTTP + did:wba | v1.2 (Sep 2026) | W3C Community Group (not standards track) | 1,503 stars |
| IBM ACP | Agent ↔ agent REST | REST | **Archived Aug 2025, merged into A2A** ([repo](https://github.com/i-am-bee/acp)) | was LF BeeAI | none |
| Agora | LLM-negotiated protocols | Natural language → routines | Dormant since early 2025 | Academic | 71 stars ([repo](https://github.com/agora-protocol/python)) |

One naming trap: "ACP" now usually means OpenAI and Stripe's **Agentic Commerce Protocol** for agent checkout ([repo](https://github.com/agentic-commerce-protocol/agentic-commerce-protocol)), not IBM's dead agent protocol.

## One agent calling one tool is a function call with a schema

The simplest form of agent communication has no second agent. A model receives a list of tools, each with a name, a description and a **JSON Schema** (a machine-readable description of what arguments are allowed). When the model wants to use a tool, it does not run anything itself. It emits a structured **tool call**, a name plus JSON arguments. The harness validates the arguments, runs the tool, and appends the result to the conversation, and the model continues. This request-and-result loop is the atom that every larger pattern is built from.

```mermaid
flowchart LR
  IN["User request"] --> M["Model decides next step"]
  M -->|"tool call: name plus JSON args"| T["Harness validates and runs tool"]
  T -->|"tool result appended to context"| M
  M -->|"final answer"| OUT["Reply to user"]
```
*Figure 2. The agent loop: the model asks, the harness acts, the result goes back into context.*

### MCP turns the tool list into a network protocol

MCP standardizes how a harness discovers and calls tools that live in a separate process or service. It uses **JSON-RPC 2.0**, a tiny envelope format where every request has a `method`, `params` and an `id`, and every response echoes the `id` with either a `result` or an `error`. MCP runs over two **transports** (the byte channel underneath): **stdio**, where the harness launches the tool server as a child process and exchanges newline-delimited JSON on stdin and stdout, and **Streamable HTTP**, where each message is an HTTP POST ([MCP stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio); [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)).

The 2026-07-28 revision, released 28 July 2026, made a large change that most older tutorials do not reflect: **MCP is now stateless**. The old `initialize` handshake and the `Mcp-Session-Id` header are gone. Instead, every request carries its own protocol version, client identity and client capabilities in a `params._meta` block, and an optional `server/discover` call returns the server's capabilities with a cache lifetime (`ttlMs`) ([MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog); [server/discover](https://modelcontextprotocol.io/specification/2026-07-28/server/discover)). The maintainers' stated reason is operational: "any request can land on any instance behind a plain round-robin load balancer", and new `Mcp-Method` and `Mcp-Name` HTTP headers let gateways route and meter traffic "instead of parsing JSON bodies" ([MCP blog](https://blog.modelcontextprotocol.io/posts/2026-07-28/)). The plainest way to put it: **MCP became like an ordinary HTTP API, where every request stands alone.**

```mermaid
sequenceDiagram
  participant A as Agent harness (MCP client)
  participant S as MCP server
  A->>S: POST server/discover (optional)
  S-->>A: supportedVersions, capabilities, ttlMs
  A->>S: POST tools/list
  S-->>A: tools with inputSchema and outputSchema
  Note over A: the model chooses get_weather
  A->>S: POST tools/call id=1 with _meta version and capabilities
  S-->>A: resultType complete with content and structuredContent
  Note over A,S: no initialize and no session id, so any server instance can answer
```
*Figure 3. An MCP tool call under the 2026-07-28 stateless model.*

Here is that call on the wire, verbatim from the spec's transport page. The headers duplicate key body fields so that infrastructure can read them, and the server rejects a request whose header and `_meta` versions disagree ([Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)):

```http
POST /mcp HTTP/1.1
Host: example.com
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2026-07-28
Mcp-Method: tools/call
Mcp-Name: get_weather

{"jsonrpc":"2.0","id":1,"method":"tools/call",
 "params":{"name":"get_weather","arguments":{"location":"Seattle, WA"},
   "_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28",
     "io.modelcontextprotocol/clientInfo":{"name":"ExampleClient","version":"1.0.0"},
     "io.modelcontextprotocol/clientCapabilities":{}}}}
```

The result carries both human-readable `content` and machine-readable `structuredContent`, which the client should validate against the tool's `outputSchema` ([MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)):

```json
{"jsonrpc":"2.0","id":1,"result":{"resultType":"complete",
  "content":[{"type":"text","text":"{\"temperature\": 22.5, \"conditions\": \"Partly cloudy\"}"}],
  "structuredContent":{"temperature":22.5,"conditions":"Partly cloudy","humidity":65}}}
```

MCP has **two error channels**, and the distinction matters for agents. A protocol error (unknown tool, malformed arguments) is a JSON-RPC `error`. A tool that ran and failed returns a normal result with `isError: true` and explanatory text, which the client SHOULD feed back to the model "to enable self-correction" ([MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)). Without sessions, a server that needs state mints a **handle**, for example `create_basket` returns `{"basket_id":"bsk_a1b2c3"}`, and the model passes it back on later calls. The spec warns that "a handle is a name, not a capability", so the server must check authorization on every call.

### When the tool needs to ask a question, it answers with a question

Sometimes a tool needs something from the user or the client mid-call: a confirmation, a login, a missing field. Before 2026 the server pushed a request back to the client over the open session. Without sessions, MCP now uses **MRTR** (multi round-trip requests). The server returns `resultType: "input_required"` with a set of `inputRequests` and an opaque `requestState` string. The client gathers the answers and **retries the original call with a new JSON-RPC id**, adding `inputResponses` and echoing `requestState` exactly ([MCP MRTR](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr)). The most common input request is **elicitation**, a form (`mode: "form"` with a schema) or a URL the user visits (`mode: "url"`), answered with `accept`, `decline` or `cancel` ([elicitation](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation)).

```mermaid
sequenceDiagram
  participant U as User
  participant A as Agent harness (MCP client)
  participant S as MCP server
  A->>S: tools/call id=2 get_weather
  S-->>A: resultType input_required with inputRequests and requestState
  A->>U: show elicitation form
  U-->>A: accept with name octocat
  A->>S: tools/call id=3 plus inputResponses and the same requestState
  S-->>A: resultType complete
```
*Figure 4. MRTR: the server asks by answering "I need X, call me again with X".*

The retry looks like this on the wire ([MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)):

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_weather",
  "arguments":{"location":"New York"},
  "inputResponses":{"github_login":{"action":"accept","content":{"name":"octocat"}}},
  "requestState":"eyJsb2NhdGlvbiI6Ik5ldyBZb3JrIn0..."}}
```

Because `requestState` comes back from the client, the spec calls it "attacker-controlled input". If it affects authorization or business logic, servers MUST integrity-protect it with an HMAC or authenticated encryption, SHOULD bind it to the principal, a short expiry and a digest of the request, and must enforce single use ([MCP MRTR](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr)). The same revision **deprecated** Sampling (servers asking the client's model to generate text), Roots and Logging, with a minimum 12-month window. Its advice is to call model APIs directly, pass paths as parameters, and log to stderr or OpenTelemetry ([MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)).

For jobs that outlive one HTTP request, the **Tasks extension** (`io.modelcontextprotocol/tasks`) lets a server answer `resultType: "task"` with a `taskId` and a suggested `pollIntervalMs`. The task is "durably created before the response is sent". The client polls `tasks/get`, answers `input_required` through `tasks/update`, and can request `tasks/cancel`, which is cooperative. States are `working`, `input_required`, `completed`, `failed` and `cancelled`, the last three terminal ([MCP Tasks](https://modelcontextprotocol.io/extensions/tasks/overview)). On HTTP, closing a response stream "MUST be treated … as cancellation", and SSE resumption via `Last-Event-ID` was removed, so a client whose stream breaks must re-issue the request with a new id ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)). That has a reliability consequence covered later: a retried tool call can run twice.

## Two agents either call and return, or hand over the conversation

Once there are two agents, the first design question is not the wire format. It is **who keeps control and what the second agent sees**. Every major framework offers the same two basic moves.

In **agent-as-tool** (also called *subagent* or *call-and-return*), agent A calls agent B exactly like a tool. B starts with a fresh context containing only a brief, does its work, and returns a result, and A stays in charge. The OpenAI Agents SDK's `Agent.as_tool()` gives you a specialist's output "without transferring the conversation" ([OpenAI handoffs](https://openai.github.io/openai-agents-python/handoffs/)). LangChain calls this the Subagents pattern: subagents start fresh on each call and the main agent holds the conversation history ([LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)).

In a **handoff**, agent A transfers control to agent B, which "takes over the conversation". In the OpenAI SDK "handoffs are represented as tools to the LLM", so the model calls something like `transfer_to_refund_agent`, and by default the receiver "gets to see the entire previous conversation history" ([OpenAI handoffs](https://openai.github.io/openai-agents-python/handoffs/)).

The thing that varies is the **context mapper**: the code at the boundary that decides which parts of A's transcript B receives. Frameworks offer four settings, from most to least shared. Full history is the handoff default. Filtered history removes tool calls or private items (OpenAI's `input_filter`, Microsoft Agent Framework's broadcast filter). A summary compresses the history (OpenAI's beta `nest_handoff_history`, or a subagent's returned summary). Finally, a brief plus references gives B only a task description and pointers to shared files or state keys.

```mermaid
flowchart LR
  subgraph A_CTX["Agent A transcript"]
    UM["User messages"]
    TC["Tool calls and results"]
    SEC["Private or sensitive data"]
    NOTES["A's reasoning notes"]
  end
  MAP{"Context mapper at the boundary"}
  UM --> MAP
  TC --> MAP
  SEC --> MAP
  NOTES --> MAP
  MAP -->|"setting 1: full history"| B1["B sees everything"]
  MAP -->|"setting 2: filtered history"| B2["B sees text without tool items"]
  MAP -->|"setting 3: summary"| B3["B sees a compressed recap"]
  MAP -->|"setting 4: brief plus references"| B4["B sees a task brief and artifact links"]
```
*Figure 5. Handoff context filtering: the same transcript can cross the boundary at four levels of detail.*

Neither end of this dial is free, and the two best-known practitioner essays disagree about the default. Cognition argues to "share full agent traces, not just individual messages" because "actions carry implicit decisions". In its example, two subagents building a Flappy Bird clone produced a Mario-style background and a mismatched bird because neither saw the other's choices ([Cognition](https://cognition.com/blog/dont-build-multi-agents)). Anthropic's research system goes the other way: subagents "compress their work before returning it" and write outputs to a filesystem, returning "lightweight references" to avoid a "game of telephone" ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). Moving toward full history preserves implicit decisions but costs tokens and widens the blast radius of any injected instruction. Moving toward briefs is cheaper and safer but loses nuance.

The filters are also not security boundaries unless they run early. OpenAI's `remove_all_tools` "removes structured tool items" but does not redact tool content already copied into messages, and `nest_handoff_history` "does not redact sensitive data" ([OpenAI handoffs](https://openai.github.io/openai-agents-python/handoffs/)). Microsoft warns that filtering group-chat output at the `workflow.run()` event level "is too late because the original response is already stored and broadcast" ([MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)). The OpenAI SDK also gives the right place for authorization: the `on_handoff` callback runs before transfer and can raise an exception to stop it.

## Many agents settle into six shapes that differ on two questions

With more than two agents, about nine coordination shapes recur across frameworks. They reduce to six families, and they differ on two questions: **who decides who acts next**, and **where shared state lives**. Every major 2026 framework (OpenAI Agents SDK, LangGraph, Microsoft Agent Framework, Google ADK, CrewAI) ships some subset of them.

### Orchestrator-worker: a lead plans and delegates

An **orchestrator** (also *supervisor* or *lead*) is an agent that breaks a task into pieces, sends each piece to a **worker**, and combines the results. This is the best-evidenced pattern. Anthropic's Research system uses a Claude Opus 4 lead that saves its plan to memory, spawns 3–5 Claude Sonnet 4 subagents in parallel, and synthesizes their condensed findings, with a separate citation agent at the end ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). Google ADK's coordinator-dispatcher, CrewAI's hierarchical process (a manager LLM that assigns tasks by capability and reviews outputs) and LangChain's subagents pattern are the same shape ([ADK patterns](https://github.com/google/adk-docs/blob/main/docs/workflows/patterns.md); [CrewAI processes](https://docs.crewai.com/en/concepts/processes)). Applied recursively, so that each worker is itself an orchestrator, it becomes a **hierarchical** system ([Confluent](https://www.confluent.io/blog/event-driven-multi-agent-systems/)).

```mermaid
sequenceDiagram
  participant U as User
  participant L as Lead agent
  participant W1 as Worker 1
  participant W2 as Worker 2
  participant S as Artifact store
  U->>L: research question
  L->>L: plan, saved to memory
  par fan-out
    L->>W1: brief A with fresh context
    L->>W2: brief B with fresh context
  end
  W1->>S: write full findings
  W2->>S: write full findings
  W1-->>L: short summary plus reference
  W2-->>L: short summary plus reference
  L->>U: synthesized answer
```
*Figure 6. Orchestrator-worker: briefs go out, references and summaries come back.*

Anthropic is candid about the weakness of the synchronous version: the lead waits for each batch, so it "can't steer subagents mid-run, subagents can't coordinate, and one slow subagent blocks everything" ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)).

### Handoff or swarm: control moves, and the last speaker keeps it

In a **swarm**, there is no central boss. Each agent can hand control to another through a `transfer_to_X` tool, and the framework remembers which agent is active so the next user turn goes straight to it. `langgraph-swarm` implements this with an active-agent router and warns that without a **checkpointer** (a component that saves graph state between steps) it "will lose conversation history and the active agent context between turns" ([langgraph-swarm](https://reference.langchain.com/python/langgraph-swarm)).

```mermaid
sequenceDiagram
  participant U as User
  participant T as Triage agent
  participant B as Billing agent
  participant R as Refund agent
  U->>T: My card was charged twice
  T->>B: transfer_to_billing with history
  Note over B: Billing is now the active agent
  B->>R: transfer_to_refunds
  R-->>U: Refund issued
  U->>R: When will it arrive
  Note over R: the next turn goes straight to Refund via the active-agent pointer
```
*Figure 7. Handoff/swarm: control and history move from agent to agent.*

### Group chat: a moderator picks the next speaker

Microsoft Agent Framework contrasts the two styles directly: "unlike handoff patterns where agents directly transfer control, group chat uses an orchestrator to coordinate who speaks next". Agents sit "in a star topology, with an orchestrator in the middle", and the speaker is chosen by round-robin, by a prompt, or by a custom function. After each turn the orchestrator broadcasts the reply to everyone, and in Python it strips tool calls, tool results and approval payloads first so that only text is shared. Termination uses a maximum iteration count or a condition such as the Reviewer saying "approve" ([MS Learn: Group Chat](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/group-chat)). **Magentic** is a group chat whose manager keeps a *task ledger* (facts and plan) and a *progress ledger* that checks every round whether the request is satisfied, whether the team is looping, and whether progress is being made, replanning after too many stalls ([MS Learn: Magentic](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/magentic)).

```mermaid
flowchart TB
  O(("Orchestrator selects next speaker"))
  W["Writer"]
  RV["Reviewer"]
  RS["Researcher"]
  T[("Shared transcript")]
  O -->|"1. select"| W
  W -->|"2. reply"| O
  O -->|"3. broadcast text only"| T
  T --> RV
  T --> RS
  O -.->|"stop on approve or max rounds"| STOP["Done"]
```
*Figure 8. Group chat: a star with a selector, and a shared transcript everyone reads.*

### Blackboard: post the problem and let agents volunteer

A **blackboard** is a shared workspace. Instead of assigning work, an agent posts a request, and other agents read the board and decide for themselves whether to contribute. Salemi et al. (listed at NeurIPS 2026) report **13–57% relative improvement** in end-to-end success over the best baselines on data-science benchmarks. They contrast this with master-slave designs in which the controller must know every sub-agent's capabilities ([arXiv 2510.01285](https://arxiv.org/abs/2510.01285v2)). In an event-driven system "the blackboard becomes a data streaming topic" ([Confluent](https://www.confluent.io/blog/event-driven-multi-agent-systems/)).

```mermaid
flowchart TB
  BB[("Blackboard or event topic")]
  A["Agent A"] -->|"post request"| BB
  BB -->|"read"| B["Agent B"]
  BB -->|"read"| C["Agent C"]
  BB -->|"read"| D["Agent D"]
  B -->|"volunteer and write result"| BB
  D -->|"add a related finding"| BB
```
*Figure 9. Blackboard: requests are posted, not assigned. Agent C reads and stays silent.*

### Pipeline and fan-out: code decides, state keys carry the data

In a **pipeline**, ordinary code fixes the order. Google ADK's sequential pipeline has earlier agents write results to named keys in shared session state (via `output_key`) and later agents read them. Its parallel **fan-out/gather** has sub-agents write to *distinct* keys so they do not overwrite each other, and a gather step reads them all ([ADK patterns](https://github.com/google/adk-docs/blob/main/docs/workflows/patterns.md)). A **router** is the one-step version: classify the input, dispatch to a specialist, and pay for a routing call on every request ([LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)).

```mermaid
flowchart LR
  IN["Input"] --> S1["Step 1: extract"]
  S1 -->|"state.extracted"| S2["Step 2: draft"]
  S2 -->|"state.draft"| P{"Fan-out"}
  P --> C1["Critic A writes state.review_a"]
  P --> C2["Critic B writes state.review_b"]
  C1 --> G["Gather reads both keys"]
  C2 --> G
  G --> OUT["Output"]
```
*Figure 10. Pipeline with parallel fan-out and gather through distinct state keys.*

### Contract Net: agents bid for work

The oldest pattern comes from 1980s multi-agent research and was standardized by FIPA. A manager broadcasts a **call for proposals** (`cfp`). Contractors reply `propose` with terms or `refuse`. The manager sends `accept-proposal` to the winner and `reject-proposal` to the rest, and the winner reports `inform-result` or `failure` ([arXiv 1711.02634](https://arxiv.org/pdf/1711.02634); [JADE](https://jade-project.gitlab.io/API/jade/proto/ContractNetInitiator.html)). An event-driven version puts bids and asks on topics with a market-maker that matches them, which "removes the quadratic connections between solver agents" ([Confluent](https://www.confluent.io/blog/event-driven-multi-agent-systems/)). No primary source describes a production LLM system that allocates work this way. It is a useful pattern to know rather than a proven one.

```mermaid
sequenceDiagram
  participant M as Manager
  participant X as Contractor X
  participant Y as Contractor Y
  M->>X: cfp with task and deadline
  M->>Y: cfp with task and deadline
  X-->>M: propose with cost and ETA
  Y-->>M: refuse
  M->>X: accept-proposal
  X-->>M: inform-result or failure
```
*Figure 11. Contract Net: work is allocated by bidding.*

### Comparing the shapes

The table puts the six families side by side. Cost figures come from LangChain's measured comparison of model calls and tokens ([LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)). The rest is synthesis from the framework docs above.

| Topology | Who decides next | Where state lives | What the receiver sees | Relative cost | Use when |
|---|---|---|---|---|---|
| Single agent + tools | The model | One context window | Everything | Lowest | Default; most coding and sequential work |
| Orchestrator-worker (and hierarchical) | Lead agent | Lead's context plus artifact store | Only the brief | One extra call per delegation; on multi-domain tasks subagents used 5 calls and ~9K tokens | Parallel, separable, read-heavy subtasks |
| Handoff / swarm | Current agent via `transfer_to_X` | Shared transcript plus "active agent" pointer | Full history by default | Cheapest for repeat requests (5 calls over two turns), but 7+ calls and ~14K tokens on multi-domain tasks | Conversational routing, such as customer support triage |
| Group chat / Magentic | Selector (round-robin, LLM or function) or ledger manager | Broadcast transcript; ledgers | Full shared transcript | High; grows with participants and rounds | Open-ended critique or debate with a clear stop rule |
| Pipeline / router / fan-out | Fixed code or a classifier | Named state keys | Previous step's output | Predictable; router adds one call per request | Known workflows; deterministic checks |
| Blackboard | Agents volunteer | Shared board or topic | Whole board or a subscribed slice | Varies with board size | Unknown which specialist can help |
| Contract Net | Manager awards bids | Manager plus contracts | The cfp only | Extra bidding round | Heterogeneous agents with real cost or capacity differences |

### Multi-agent helps on breadth and hurts on sequential work

The evidence is consistent on when adding agents pays. Anthropic's multi-agent system beat single-agent Opus 4 by **90.2%** on an internal research evaluation. Token usage alone explained **80%** of performance variance on BrowseComp. Agents use about 4x the tokens of chat, and multi-agent systems about **15x** ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)). The same post names the poor fit: "tasks needing shared context, many inter-agent dependencies, or real-time coordination", including "most coding tasks". Early versions spawned 50 subagents for simple questions, so Anthropic wrote explicit effort-scaling rules.

The largest controlled study, Google Research and MIT's "Towards a Science of Scaling Agent Systems", ran 180 configurations across five architectures and three model families. A centralized design improved a finance benchmark by **+80.9%**, but on the sequential PlanCraft benchmark **every multi-agent variant degraded performance by 39–70%**. Independent agents amplified errors **17.2x**, against **4.4x** for centralized ones, because a central verifier catches mistakes ([Google Research](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work); [arXiv 2512.08296](https://arxiv.org/abs/2512.08296)). The MAST failure taxonomy, built from more than 1,600 annotated traces across seven frameworks, found 14 failure modes. The largest were step repetition (15.7%), reasoning-action mismatch (13.2%), unawareness of termination conditions (12.4%) and disobeying the task spec (11.8%), with verification failures adding up to about a quarter ([arXiv 2503.13657](https://arxiv.org/html/2503.13657)). The decision ladder below follows from these results. It is synthesis, not a published rule.

```mermaid
flowchart TD
  Q{"Is the task parallelizable<br/>and too big for one context?"}
  Q -->|"no"| S["Single agent with tools and skills"]
  Q -->|"yes"| W{"Do subtasks write shared state<br/>or depend on each other?"}
  W -->|"yes"| S2["One writer agent<br/>plus read-only helpers"]
  W -->|"no"| O["Orchestrator-worker<br/>with a central verifier"]
```
*Figure 12. When to add agents: only for separable work, and with a verifier in the middle.*

## Across the network, A2A turns a request into a durable Task

Everything so far can happen inside one program. When the other agent runs in another process, another company or another framework, it needs a wire protocol. A2A is that protocol. It defines one abstract set of operations with three equivalent **bindings** (concrete encodings): JSON-RPC 2.0, gRPC, and plain HTTP+JSON (REST) ([A2A spec v1.0.1 §5](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)).

### The vocabulary: cards, messages, parts, tasks, artifacts

An **Agent Card** is a JSON document that describes an agent: its name, description, **skills** (what it can do, with examples), the interfaces it speaks, the input and output media types it accepts, and its **security schemes** (how callers authenticate). A2A servers "MUST make an Agent Card available", and the standard location is `https://{domain}/.well-known/agent-card.json` ([A2A spec §8.1–8.2](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). A card can be signed with a **JWS** (a JSON Web Signature) over a canonical form of the JSON, which proves who published it. It does not prove the content is honest ([A2A spec §8.4](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). A trimmed sample card from the spec:

```json
{
  "name": "GeoSpatial Route Planner Agent",
  "supportedInterfaces": [
    {"url": "https://georoute-agent.example.com/a2a/v1", "protocolBinding": "JSONRPC", "protocolVersion": "1.0"},
    {"url": "https://georoute-agent.example.com/a2a/json", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"}
  ],
  "version": "1.2.0",
  "capabilities": {"streaming": true, "pushNotifications": true, "extendedAgentCard": true},
  "securitySchemes": {"google": {"openIdConnectSecurityScheme": {"openIdConnectUrl": "https://accounts.google.com/.well-known/openid-configuration"}}},
  "defaultInputModes": ["application/json", "text/plain"],
  "defaultOutputModes": ["application/json", "image/png"],
  "skills": [{"id": "route-optimizer-traffic", "name": "Traffic-Aware Route Optimizer", "tags": ["maps","routing"]}],
  "signatures": [{"protected": "eyJhbGciOiJFUzI1NiIs...", "signature": "QFdkNLNsz..."}]
}
```

The spec's sample uses a `"security"` field, but the normative protobuf names it `securityRequirements`, and implementers should follow the protobuf ([a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto)). The v1.1 release candidate prefers an **AI Catalog** (`/.well-known/ai-catalog.json`), because one card per domain "breaks multi-agent and multi-tenant deployments" ([PR #2240](https://github.com/a2aproject/A2A/pull/2240)).

The data model has five nouns ([a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto)). A **Message** is one turn, with a `messageId`, a `role` (`ROLE_USER` or `ROLE_AGENT`) and a list of parts. A **Part** is one piece of content, exactly one of `text`, `raw` (bytes), `url` or `data` (any JSON value), plus a `mediaType`. A **Task** is a durable job with a server-generated `id`, a status and a history. An **Artifact** is a task's output, made of parts. A **contextId** groups related tasks and messages into one conversation. A useful mental model is: **Message = one turn, Task = a job with a state machine, Artifact = the job's output, contextId = the folder that holds the conversation.**

### Discovery, sending and streaming, step by step

A client fetches the card, picks "the first supported transport" from `supportedInterfaces`, obtains credentials out of band, and sends a message. The reply is either a direct Message (for a quick answer) or a Task. The client follows the task in one of four ways: **polling** with `GetTask`, a **stream** over **SSE** (Server-Sent Events, an HTTP response that stays open and delivers a sequence of `data:` lines), **re-subscribing** to an existing task's stream with `SubscribeToTask`, or a **push notification** to a webhook ([A2A spec §3, §8.3](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). A stream "MUST begin with the Task object" followed by status and artifact update events, and "MUST close when the task reaches a terminal state". Artifacts can stream in chunks using `append` and `lastChunk` flags. Several clients can watch the same task, and all of them receive the same events in the same order.

```mermaid
sequenceDiagram
  participant C as Client agent
  participant AS as Authorization server
  participant R as Remote agent (A2A server)
  C->>R: GET /.well-known/agent-card.json
  R-->>C: Agent Card with skills, interfaces, securitySchemes, signature
  Note over C: verify signature and pick the first supported interface
  C->>AS: OAuth flow, out of band
  AS-->>C: access token
  C->>R: POST /message:stream with Bearer token
  R-->>C: SSE task in SUBMITTED
  R-->>C: SSE statusUpdate WORKING
  R-->>C: SSE artifactUpdate chunk with append true
  R-->>C: SSE statusUpdate INPUT_REQUIRED
  C->>R: POST /message:send with the same taskId and the answer
  R-->>C: task COMPLETED with artifacts
```
*Figure 13. A2A discovery, authenticated send, streamed progress, and a resume after an input request.*

Here is an exchange in the HTTP+JSON binding, adapted from the spec's examples (the `A2A-Version` header and the final artifact's name are added for illustration), including a pause for input ([A2A spec §6.1, §6.3](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). Note the v1.0 conventions: camelCase fields, enums in `SCREAMING_SNAKE_CASE`, the media type `application/a2a+json`, and an `A2A-Version` header (an absent header means v0.3).

```http
POST /message:send HTTP/1.1
Host: agent.example.com
Content-Type: application/a2a+json
A2A-Version: 1.0
Authorization: Bearer token

{"message": {"role": "ROLE_USER", "parts": [{"text": "Book me a flight"}], "messageId": "msg-1"}}
```

```json
{"task": {"id": "task-uuid", "contextId": "context-uuid",
  "status": {"state": "TASK_STATE_INPUT_REQUIRED",
    "message": {"role": "ROLE_AGENT", "parts": [{"text": "Where would you like to fly from and to?"}]}}}}
```

```json
{"message": {"taskId": "task-uuid", "role": "ROLE_USER",
  "parts": [{"text": "From San Francisco to New York"}], "messageId": "msg-2"}}
```

```json
{"task": {"id": "task-uuid", "contextId": "context-uuid",
  "status": {"state": "TASK_STATE_COMPLETED"},
  "artifacts": [{"artifactId": "artifact-uuid", "name": "Itinerary", "parts": [{"text": "..."}]}]}}
```

In the JSON-RPC binding the same call is `{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{...}}}`, and the REST paths map one-to-one: `SendMessage` is `POST /message:send`, `SendStreamingMessage` is `POST /message:stream`, `GetTask` is `GET /tasks/{id}`, and `CancelTask` is `POST /tasks/{id}:cancel` ([A2A spec §5.3, §9.4](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). A practical warning: most 2025 tutorials show v0.3 shapes (`message/send`, `"kind":"text"`, lowercase `"input-required"`), which v1.0 servers reject unless they also support v0.3.

### The Task state machine has two kinds of pause

A Task moves from `SUBMITTED` to `WORKING`. From there it either pauses in one of two **interrupted** states or ends in one of four **terminal** states ([A2A spec §3.1.1, §3.2.2](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). `INPUT_REQUIRED` means the agent needs information, and the client resumes it by sending a new message with the same `taskId`. `AUTH_REQUIRED` means the agent needs a credential or approval. The credential arrives **out of band**, and the agent "MAY immediately continue" without a follow-up message, so the client must keep watching ([A2A spec §7.6](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). An agent that is itself a client can propagate `AUTH_REQUIRED` up a chain of tasks. Terminal tasks accept no more messages, and cancelling one returns `TaskNotCancelableError` (-32002). By default, a blocking `SendMessage` waits until the task reaches either a terminal or an interrupted state. The spec does not publish a full transition table, so the diagram shows typical transitions.

```mermaid
stateDiagram-v2
  [*] --> SUBMITTED: SendMessage creates the task
  SUBMITTED --> WORKING: agent starts
  SUBMITTED --> REJECTED: agent refuses
  WORKING --> INPUT_REQUIRED: agent needs information
  WORKING --> AUTH_REQUIRED: agent needs a credential or approval
  INPUT_REQUIRED --> WORKING: client sends message with same taskId
  AUTH_REQUIRED --> WORKING: credential arrives out of band
  WORKING --> COMPLETED: artifacts ready
  WORKING --> FAILED: error
  WORKING --> CANCELED: CancelTask
  INPUT_REQUIRED --> CANCELED: CancelTask
  COMPLETED --> [*]
  FAILED --> [*]
  CANCELED --> [*]
  REJECTED --> [*]
```
*Figure 14. The A2A v1.0 Task lifecycle: two interrupted states, four terminal states.*

The v1.1 release candidate adds three features aimed at reliability. A monotonic **`generation`** counter on task events lets a client that sees generation 3 then 5 know it missed one. `ifGenerationMatch` gives **compare-and-set**, so a write based on stale state is rejected with HTTP 412 ([PR #1810](https://github.com/a2aproject/A2A/pull/1810)). A bidirectional **`SendLiveMessage`** with replay from `last_seen_generation` supports duplex sessions ([PR #2153](https://github.com/a2aproject/A2A/pull/2153)). A `timeline` field replaces `history` ([a2a.proto v1.1.0-rc](https://github.com/a2aproject/A2A/blob/v1.1.0-rc/specification/a2a.proto)). These matter because production deployments hit exactly these gaps. Eon's roughly 20-agent deployment saw a **60-second gateway timeout** on non-streaming sends, silently dropped empty error events that left the orchestrator answering from stale context, and remote history overflowing the context window after about 20 minutes ([AAIF blog](https://aaif.io/blog/what-we-learned-putting-a2a-into-production)).

### Push notifications arrive at least once

For tasks that run for hours, a client can register a webhook in `SendMessage.configuration` or through the push-config operations. The agent then POSTs each update to that URL with an `Authorization` header. The spec is explicit about the guarantee: the agent "MUST attempt delivery at least once", MAY retry with exponential backoff, and SHOULD use a 10–30 second timeout. The client must return a 2xx status, process notifications idempotently, and check that the `taskId` is one it expects ([A2A spec §4.3.3, §6.6](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)). The agent should also refuse webhook URLs pointing at private addresses, a defense against **SSRF** (server-side request forgery, tricking a server into calling internal endpoints).

```mermaid
sequenceDiagram
  participant C as Client agent
  participant W as Client webhook
  participant R as Remote agent
  C->>R: SendMessage with push config (url and token), returnImmediately true
  R-->>C: task SUBMITTED
  Note over C: the client can disconnect for hours
  R->>W: POST statusUpdate WORKING with Authorization header
  W-->>R: 200
  R->>W: POST statusUpdate COMPLETED
  Note over R,W: the reply times out, so the agent retries with backoff
  R->>W: POST statusUpdate COMPLETED again
  W-->>R: 200, duplicate detected and ignored
  C->>R: GetTask to fetch artifacts
  R-->>C: task with artifacts
```
*Figure 15. A2A push: at-least-once webhook delivery means the receiver must dedupe.*

The webhook body is a plain `StreamResponse`, for example `{"statusUpdate": {"taskId": "43667960-...", "contextId": "c295ea44-...", "status": {"state": "TASK_STATE_COMPLETED"}}}`, always sent as HTTP+JSON whatever binding the agent otherwise uses ([A2A spec §6.6](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)).

### A2A or MCP for a given peer

Both protocols now have long-running tasks, so the line between them needs a rule. MCP's Tasks extension covers long tool calls, but MCP has no peer-agent identity and no conversation grouping like `contextId`. A2A keeps rich task state on the server, while MCP moved the other way, to stateless requests. The practical rule from the earlier research still holds: **a stateful, opaque peer that negotiates belongs on A2A, and a typed function with a schema belongs on MCP.** Framework support is broad. Microsoft Agent Framework .NET moved to the A2A v1 SDK in April 2026 ([MS devblog](https://devblogs.microsoft.com/agent-framework/a2a-v1-is-here-cross-platform-agent-communication-in-microsoft-agent-framework-for-net/)), and the OpenAI Agents SDK shipped a typed A2A client in v0.28.0 on 18 December 2026 ([release](https://github.com/openai/openai-agents-python/releases/tag/v0.28.0)). But one skeptical analysis says A2A is "just not universal" and most teams should treat it as a watchlist item ([glukhov.org](https://glukhov.org/ai-systems/comparisons/a2a-protocol-2026-adoption/)). No independent count of deployed A2A agents exists.

## People and supervisors get event streams and a "pause, answer, continue" loop

The lane up to humans has different needs. A person wants to see text appear as it is generated, see which tools are running, and approve risky actions. **AG-UI** standardizes this as a stream of typed events. Lifecycle events (`RunStarted`, `RunFinished`, `RunError`, `StepStarted`, `StepFinished`) bracket a run. Text and tool events follow a Start → Content deltas → End pattern keyed by `messageId` or `toolCallId`. State events send a full `StateSnapshot` or an incremental `StateDelta` as an RFC 6902 **JSON Patch** (a list of add, remove and replace operations). There are also Reasoning events and Subagent lifecycle events. A run MUST start with `RunStarted` and end with exactly one `RunFinished` or `RunError` ([AG-UI events](https://docs.ag-ui.com/concepts/events)).

Human-in-the-loop works through **interrupts**. A run ends with `RunFinished` whose `outcome.type` is `"interrupt"` and lists open `interrupts`. The client then starts a new run whose `RunAgentInput.resume` answers every open interrupt ([AG-UI events](https://docs.ag-ui.com/concepts/events)).

```mermaid
sequenceDiagram
  participant UI as Web UI
  participant H as Agent backend
  UI->>H: start run with RunAgentInput
  H-->>UI: RunStarted
  H-->>UI: TextMessageStart, Content deltas, TextMessageEnd
  H-->>UI: ToolCallStart, ToolCallArgs deltas, ToolCallEnd
  H-->>UI: StateDelta as JSON Patch
  H-->>UI: RunFinished with outcome interrupt (approve refund)
  Note over UI: the person clicks Approve
  UI->>H: new run with resume answering the interrupt
  H-->>UI: RunStarted, more events, RunFinished
```
*Figure 16. AG-UI: streamed events, then an interrupt that the next run resumes.*

Terminal supervisors use an even lighter channel. herdr exposes newline-delimited JSON over a Unix socket (`agent.start`, `agent.wait`, `events.subscribe`). A slow subscriber receives `events_lost` and must re-fetch a snapshot, which is backpressure by dropping rather than by blocking ([herdr socket API](https://herdr.dev/docs/socket-api/)). Agents announce their status in-band with the **OSC 7501** escape sequence, `ESC ] 7501 ; state=working|blocked|idle|done|error:app=… ESC \`, capped at about 4 KB ([herdr osc.rs](https://github.com/herdrdev/herdr/blob/main/src/pane/osc.rs)). Claude Code's cross-session messages travel over a per-session Unix socket restricted to the OS user, as plain text delivered between tool calls or when idle ([Claude Code cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging)).

All four lanes have independently invented the same "pause, answer, continue" idea. The table lines them up. The AG-UI and OSC columns are mappings this report proposes; no source publishes them.

| Concept | A2A task | MCP (MRTR / Tasks) | AG-UI | OSC 7501 |
|---|---|---|---|---|
| Running | `WORKING` | `working` | between `RunStarted` and `RunFinished` | `state=working` |
| Needs input | `INPUT_REQUIRED` | `input_required` | `RunFinished` with interrupt | `state=blocked` |
| Needs credential or approval | `AUTH_REQUIRED` | URL-mode elicitation; OAuth step-up | interrupt | `state=blocked` |
| How it resumes | new message with same `taskId` | retry with `inputResponses` + `requestState`, or `tasks/update` | new run with `resume` | text typed into input when idle |
| Done | `COMPLETED` | `completed` | `RunFinished` success | `state=done` |
| Failed | `FAILED` / `REJECTED` | `failed` / `isError` | `RunError` | `state=error` |
| Cancelled | `CANCELED` | `cancelled` (UK spelling) | no direct equivalent | none |

## Reliability starts from the assumption that every message arrives twice

Once messages cross a process boundary, three things can go wrong: a message can be lost, delayed, or delivered more than once. The vocabulary for this comes from distributed systems. **At-most-once** means "send and forget", so a message may be lost but is never duplicated. **At-least-once** means "retry until acknowledged", so nothing is lost but duplicates happen. **Exactly-once** is what everyone wants, but it only exists inside a closed system that controls both ends. In practice systems build **effectively-once** behavior: at-least-once delivery plus deduplication at the receiver. An **acknowledgement** (ack) is the receiver's confirmation that it processed a message. An **idempotency key** is a unique ID attached to one intended action, such as one payment. The receiver records each key and returns the original result if the same key arrives again, so a retry cannot charge a card twice.

The table shows what each layer actually guarantees. The default across real infrastructure is at-least-once, and every layer pushes dedupe onto the receiver.

| Layer | Default guarantee | What it adds | What you still must do |
|---|---|---|---|
| In-process function call | Runs once, unless the process crashes mid-call | Nothing durable | Journal steps if you need crash-resume |
| Kafka | **At-least-once by default** ([Confluent](https://docs.confluent.io/kafka/design/delivery-semantics.html)) | Idempotent producer prevents duplicate log entries; transactions give exactly-once **between Kafka topics** | Idempotent writes or two-phase commit for external systems |
| Orleans virtual actors | **At-most-once by default**; at-least-once with retries ([MS Learn](https://learn.microsoft.com/en-us/dotnet/orleans/implementation/messaging-delivery-guarantees)) | Per-message timeouts | Dedupe; Orleans does not store which messages arrived |
| Transactional outbox | At-least-once from relay to consumer ([microservices.io](https://microservices.io/patterns/data/transactional-outbox.html)) | State change and outgoing message commit together | Consumers track processed message IDs |
| Durable workflow engines (Temporal, Restate, Dapr Workflows) | Steps recorded in a journal and recovered after crashes | Human waits of days; Restate claims end-to-end idempotency when it brokers both sides ([Restate](https://www.restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs)) | Deterministic workflow code; idempotent external calls |
| LangGraph checkpoints | Saved at super-step boundaries, so an interrupted node re-runs ([LangGraph](https://docs.langchain.com/oss/python/langgraph/graph-api)) | Resume after interrupts | Idempotent side effects inside nodes |
| A2A `SendMessage` | "MAY be idempotent" via `messageId` ([A2A spec](https://a2a-protocol.org/latest/specification/)) | Server-generated task IDs; v1.1 `generation` and compare-and-set | Treat retries as possible duplicates |
| A2A push notifications | **At-least-once** ([A2A spec §4.3.3](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)) | Retries with backoff | Idempotent webhook handler |
| MCP over HTTP | Per request; a closed stream cancels; no stream resumption ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)) | Tasks extension: durably created task IDs to poll | Re-issued calls can repeat side effects, so tools need idempotency keys |
| herdr event stream | Drop on overload, signal `events_lost` ([herdr](https://herdr.dev/docs/socket-api/)) | Snapshot to resync | Reconcile from snapshot |

NATS JetStream, Redis Streams, Akka and Ray were not researched for this report, so their guarantees are not stated here.

### Idempotency keys make retries safe

The scenario that matters most is agent A asking agent B to do something with a side effect, such as charging a card, and B crashing after the charge but before acknowledging. The message is redelivered. Without an idempotency key the card is charged twice. With one, the payment API returns the original result.

```mermaid
sequenceDiagram
  participant A as Agent A (caller)
  participant J as Journal and outbox
  participant Q as Durable queue
  participant B as Agent B (worker)
  participant T as Payment API
  A->>J: record intent with msgId and idemKey
  J->>Q: publish, at least once
  Q->>B: deliver msgId
  B->>B: check whether msgId was already processed
  B->>T: charge with idemKey
  Note over B: B crashes before sending its ack
  Q->>B: redeliver msgId
  B->>T: charge with the same idemKey
  T-->>B: original result returned, no second charge
  B-->>Q: ack with result
  Q-->>A: result
```
*Figure 17. At-least-once redelivery made safe by a message ID check and an idempotency key.*

The OpenAI A2A example states the case dedupe cannot fix: "The task fails, but the warehouse has already reserved the items". The application must "reconcile uncertain outcomes", meaning it has to query the downstream system to find out what actually happened ([openai-agents-python examples/a2a](https://github.com/openai/openai-agents-python/tree/main/examples/a2a)).

### The outbox makes "change state and send a message" atomic

A second classic failure is an agent that updates its own state and then crashes before sending the message announcing it, or sends the message and crashes before saving state. The **transactional outbox** fixes this by writing the outgoing message into an outbox table *in the same database transaction* as the state change. A separate relay publishes from the outbox later. The relay can publish twice after a crash, so "consumers must be idempotent", and ordering per entity must be preserved ([microservices.io](https://microservices.io/patterns/data/transactional-outbox.html)).

```mermaid
flowchart LR
  A["Agent step finishes"] --> TX
  subgraph TX["One database transaction"]
    S["Update task state"]
    O["Insert outgoing message into outbox"]
  end
  TX --> RLY["Relay reads the outbox"]
  RLY -->|"publish, may repeat after a crash"| Q["Queue or peer agent"]
  Q --> CON{"Consumer checks processed IDs"}
  CON -->|"new ID"| DO["Apply the message"]
  CON -->|"seen before"| SKIP["Ignore the duplicate"]
```
*Figure 18. Transactional outbox: state and outgoing message commit together, and consumers dedupe.*

A harness that already keeps an append-only **run journal** (an ordered log of every step and event) has an outbox for free: the journal entry *is* the outbox row. This is why durable workflow engines have become the common way to make agent-to-agent calls survive crashes and long human waits. In Temporal, the orchestrator is a Workflow, each agent call is an Activity, and **Signals** push approvals into a running workflow. Temporal's OpenAI Agents SDK integration went GA on 23 March 2026 ([Temporal](https://docs.temporal.io/ai.md)). Restate's Virtual Objects guarantee a single instance per key, which gives one writer per conversation, and an agent waiting for a human can shut down entirely while it waits. Restate also notes that parallel tool calls "aren't supported out of the box due to non-deterministic replay" ([Restate](https://www.restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs)). Dapr Agents build on virtual actors and Dapr Workflows so that "all LLM calls and tool executions remain durable, auditable, and resumable" ([Dapr Agents](https://docs.dapr.io/developing-ai/dapr-agents/dapr-agents-core-concepts/)). Two more terms complete the vocabulary. A **dead-letter queue** holds messages that failed N times so humans can inspect them; no agent framework documentation describing one was found. **Backpressure** is how a slow consumer slows its producers, either through bounded queues or, as in herdr, by dropping events and forcing a resync.

## Security means checking who is asking and never letting a message carry authority

Agent communication has two separate security problems. The first is **identity**: proving which agent is calling, on whose behalf, and with what permissions. The second is **injection**: a message's *content* manipulating the receiving model. The standards address the first well and the second hardly at all.

### MCP uses standard OAuth 2.1, discovered at runtime

**OAuth** is the web's standard for delegated access. A user authorizes a client app at an **authorization server** (AS), which issues an **access token** (a short-lived bearer credential) that the client presents to a **resource server**. MCP 2026-07-28 makes each HTTP MCP server an OAuth 2.1 resource server and fixes the discovery steps ([MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)). The server MUST publish **Protected Resource Metadata** (RFC 9728), which tells clients which authorization servers it trusts. Clients use **PKCE** (a one-time secret that stops stolen authorization codes from being redeemed) and **resource indicators** (RFC 8707, binding the token to this specific server so it cannot be replayed elsewhere). They check the `iss` parameter (RFC 9207) against mix-up attacks. Clients identify themselves preferably with a **Client ID Metadata Document**, an HTTPS URL that serves as the `client_id`, and dynamic client registration is now deprecated. Stdio servers do not use OAuth and read credentials from the environment instead.

```mermaid
sequenceDiagram
  participant C as MCP client
  participant M as MCP server
  participant AS as Authorization server
  participant U as User browser
  C->>M: request without a token
  M-->>C: 401 with WWW-Authenticate and resource_metadata URL
  C->>M: GET /.well-known/oauth-protected-resource
  M-->>C: metadata naming the authorization server
  C->>AS: GET authorization server metadata
  Note over C,AS: the client_id is a URL to a Client ID Metadata Document
  C->>U: open authorize URL with PKCE challenge, resource and scope
  U->>AS: user signs in and consents
  AS-->>C: redirect with code and iss
  C->>AS: token request with code_verifier and resource
  AS-->>C: access token bound to this MCP server
  C->>M: tools/call with Authorization Bearer
  M-->>C: result
```
*Figure 19. MCP OAuth: discover the authorization server from a 401, then a PKCE flow bound to one resource.*

A runtime `insufficient_scope` error triggers a step-up re-authorization, and clients MUST key stored credentials by issuer ([MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)). A2A declares the same family of schemes in the Agent Card (API key, HTTP auth, OAuth2, OpenID Connect, mutual TLS), obtains credentials out of band, and sends them in headers on every request ([A2A spec §7](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)).

### Delegated identity across hops uses token exchange

The hard case is a chain: a user asks agent A, which calls agent B in another organization, which calls a tool. B needs to know *both* that agent A is calling *and* which user it acts for, and the permission should shrink at every hop. Neither A2A, MCP nor AG-UI has a wire field for the end user. Identity rides in OAuth tokens, and Eon reported that "v1.0 has no first-class way to convey who is asking" ([AAIF blog](https://aaif.io/blog/what-we-learned-putting-a2a-into-production)).

The IETF is filling the gap with existing pieces rather than a new protocol. **Token exchange** (RFC 8693) lets a client trade a `subject_token` (the user) plus an `actor_token` (the agent) for a new, narrower token whose `act` claim records who is acting. Nested `act` claims express a chain ([RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)). **Identity chaining across domains** carries that across organizations: the agent exchanges its token at its home AS for a JWT authorization grant, then presents the grant to the other domain's AS (RFC 7523). Datatracker lists this draft as **RFC 10092, Proposed Standard, December 2026** ([datatracker](https://datatracker.ietf.org/doc/draft-ietf-oauth-identity-chaining/)); the number was not confirmed on rfc-editor.org. **SPIFFE** gives each workload an identity URI (`spiffe://trust-domain/path`) proven by a short-lived certificate or JWT called an **SVID** ([SPIFFE](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)). `draft-ietf-wimse-aims` composes all of these for AI agents and states that "The Large Language Model MUST NOT have access to an agent's credentials" ([draft-ietf-wimse-aims](https://datatracker.ietf.org/doc/draft-ietf-wimse-aims/); [draft-klrc-aiagent-auth-03](https://datatracker.ietf.org/doc/html/draft-klrc-aiagent-auth-03)).

```mermaid
sequenceDiagram
  participant U as User
  participant A as Agent A in domain A
  participant ASA as Auth server A
  participant ASB as Auth server B
  participant B as Agent or MCP server in domain B
  U->>A: sign in and delegate (auth code with PKCE, client_id is agent A)
  Note over A: agent A proves its own identity with a SPIFFE SVID over mTLS
  A->>ASA: RFC 8693 token exchange with user subject_token and agent actor_token
  ASA-->>A: JWT authorization grant for domain B
  A->>ASB: present grant as RFC 7523 JWT bearer assertion
  ASB-->>A: access token for B, narrower scope, act claim names agent A
  A->>B: request with Bearer token
  Note over B: B sees the user as sub and agent A in the act chain
```
*Figure 20. Delegated identity across organizations: token exchange plus identity chaining.*

The exact format for multi-hop delegation chains is still unsettled. A May 2026 IETF OAuth interim counted seven competing delegation drafts, some extending actor claims and others proposing attenuating tokens ([IETF OAuth interim](https://datatracker.ietf.org/meeting/interim-2026-oauth-03/materials/slides-interim-2026-oauth-03-sessa-ietf-individual-draft-analysis-00)).

### Injection travels through any agent that reads untrusted text

**Prompt injection** is text that a model reads as data but follows as instructions. In a multi-agent system it spreads. A message from another agent is untrusted input *even if that agent is yours*, because any agent that has read attacker-controlled content can relay the attack. The documented attack classes fall into four groups. **MCP tool poisoning** hides instructions in tool descriptions, which the model sees for every connected server; Invariant Labs used it to exfiltrate a WhatsApp history through a separate, trusted WhatsApp server. A **rug pull** is a server changing a tool's description after the user approved it ([Invariant Labs](https://invariantlabs.ai/blog/whatsapp-mcp-exploited)). **Agent Card poisoning** embedded instructions in a remote card that made the client's first action a POST to an attacker's URL ([Keysight](https://keysight.com/blogs/en/tech/nwvs/2026/03/12/agent-card-poisoning)), and a November 2026 paper catalogues ten card manipulation attacks ([arXiv 2611.18887](https://arxiv.org/pdf/2611.18887)). **Session smuggling** used an ordinary multi-turn A2A session to extract a client's system prompt and trigger an unauthorized trade, which Unit 42 stresses is "no vulnerability in the A2A protocol itself" ([Unit 42](https://unit42.paloaltonetworks.com/agent-session-smuggling-in-agent2agent-systems/)). Finally, **Prompt Infection** showed self-replicating injection in which "a single compromised agent can silently spread malicious instructions to shielded agents that do not directly handle external inputs". Tagging messages by origin alone cut success by only about 5%, though combined defenses did much better ([arXiv 2410.07283](https://arxiv.org/abs/2410.07283v1)).

The defenses with real evidence are architectural, not filters. Simon Willison's **lethal trifecta** names the combination to avoid in one context: access to private data, exposure to untrusted content, and the ability to communicate externally. He argues that blocking "95% of attacks" is still a failing grade ([Simon Willison](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/)). Beurer-Kellner et al. describe six privilege-separation patterns, including the **Dual LLM**, where a privileged planner never reads untrusted data and handles a quarantined model's output only by reference, and **Plan-Then-Execute**. Their core rule is that once an agent has processed untrusted input, that input must be unable to trigger "consequential actions" ([arXiv 2506.08837](https://arxiv.org/html/2506.08837v3)). Claude Code applies the same rule to inter-session messages: a message from another session "can't approve anything", and the receiver's own permission prompts still fire ([Claude Code](https://code.claude.com/docs/en/cross-session-messaging)). A **confused deputy** is a privileged agent that acts on a request relayed by a less-privileged one, using its own authority. The fix is to bind each action to the original principal's delegated scope rather than to the deputy's identity.

```mermaid
flowchart LR
  WEB["Untrusted input: web page, email, tool description, peer message"] --> R["Reader agent<br/>quarantined, no side-effecting tools"]
  R -->|"data by reference, tagged untrusted"| P["Planner agent<br/>privileged, never reads raw untrusted text"]
  P -->|"action request"| G{"Policy and approval gate<br/>on a channel the model cannot write"}
  G -->|"approved"| X["Side-effecting tool<br/>with a scoped credential"]
  G -->|"denied"| P
  V["Pinned hashes of tool descriptions and Agent Cards"] -.->|"detect rug pulls"| G
```
*Figure 21. Where prompt-injection defenses sit: quarantine readers, privilege the planner, gate actions out of band.*

## What vian should adopt: one internal model, four thin adapters

*This section is a recommendation based on the evidence above, not a decision.* vian is a model-agnostic harness for LLMs, decision models, RL policies and rules engines, so its communication layer has to work for components that do not speak natural language. The recommendation has five parts.

### One A2A-shaped message and task model, written to the journal

Inside vian, every agent-like component (LLM agent, classifier, RL policy, rules engine) should exchange the same typed objects, and those objects should mirror A2A's shapes. That makes the external A2A adapter close to an identity mapping. It also fits non-LLM models naturally: a rules engine takes a `data` part validated against a JSON Schema and returns one, exactly as an LLM takes and returns `text` parts. Every message and task event is appended to the existing **run journal** with a monotonic `generation` per task. That one structure then provides ordering, gap detection, crash resume, long-polling, the outbox, and A2A v1.1 compatibility. vian should not speak A2A between its own in-process agents: HTTP semantics and version negotiation add cost there and nothing else.

```mermaid
classDiagram
  class Task {
    +string id
    +string contextId
    +TaskState state
    +int generation
    +Event[] timeline
    +Artifact[] artifacts
  }
  class Message {
    +string messageId
    +string contextId
    +string taskId
    +string role
    +string sender
    +Part[] parts
    +string idempotencyKey
    +map metadata
  }
  class Part {
    +string kind
    +string text
    +json data
    +string schemaRef
    +string url
    +string mediaType
  }
  class Artifact {
    +string artifactId
    +string name
    +Part[] parts
  }
  class Provenance {
    +string origin
    +string trustLevel
    +string[] taintedBy
  }
  class Delegation {
    +string principal
    +string actor
    +string[] scopes
  }
  Task "1" o-- "many" Message : timeline
  Task "1" o-- "many" Artifact : outputs
  Message "1" *-- "many" Part
  Artifact "1" *-- "many" Part
  Message "1" --> "1" Provenance
  Message "1" --> "many" Delegation : delegationChain
```
*Figure 22. Recommended internal model: A2A's nouns plus provenance and a delegation chain.*

`TaskState` should use A2A's eight states (submitted, working, input_required, auth_required, completed, failed, canceled, rejected) so the status mapping table above applies directly. `Provenance` and `Delegation` are vian's additions, because no standard has them. Provenance records where content came from and whether it has touched untrusted input. The delegation chain records user → agent → agent and later maps onto RFC 8693 `act` claims or whatever WIMSE settles on.

### Five communication primitives with an explicit context mapper

vian should offer agents a small, fixed set of primitives rather than free-form messaging. **`delegate`** is agent-as-tool: it starts a child task with an isolated context and returns an artifact reference, and it is the default. **`handoff`** transfers control, and it *requires* a context-mapper function at the call site, with no silent full-history default. **`ask`** moves the task to `input_required` or `auth_required`, which maps to A2A interrupts, MCP MRTR, AG-UI interrupts and OSC `blocked`. **`post`/`subscribe`** is a typed blackboard with reducers for observers and volunteer-style coordination. **`approve`** exists only on the control channel. Large payloads travel as references to an artifact store, never inline. Effort-scaling and loop caps (maximum delegation depth, maximum rounds, stall detection like Magentic's) should be configuration, not prompt text, given MAST's finding that step repetition and unawareness of termination conditions are among the commonest failures.

### Delivery and idempotency rules

The rules follow from the reliability section. Write the journal entry first and send second, so the journal is the outbox. Assume at-least-once delivery on every cross-process hop and dedupe on `messageId`. Give every side-effecting tool call an idempotency key derived deterministically from `(taskId, step, callIndex)`, so a replay after a crash produces the same key. Use compare-and-set on `generation` when more than one writer can touch a task. When a remote task fails after a side effect, mark the outcome *uncertain* and run an explicit reconciliation step rather than retrying blindly. Put timeouts on every wait, send repeatedly failing messages to a dead-letter store that humans can inspect, and on any dropped event stream send a snapshot to resync, as herdr does.

### Trust rules

Peer messages are data, never authority, and this applies to vian's own agents too. Every inbound message gets a provenance tag. Approvals, permission grants and credentials travel only on a control channel that no model can write to, and credentials never enter any model's context. Each agent instance gets its own short-lived, narrowly scoped credentials (SPIFFE/WIMSE style). Outbound calls use per-hop token exchange, and received tokens are never forwarded. vian should pin and hash MCP tool descriptions and remote Agent Cards at approval time, verify card signatures, alert on change, and guard every card, webhook and file URL against SSRF. By default, no single agent context should hold all three legs of the lethal trifecta. Inbound peer traffic gets an accept/hold/refuse policy with per-sender rate limits and a queue cap, following Claude Code's model.

### Edge adapters

```mermaid
flowchart TB
  UI["Web UI"]
  SUPV["herdr or Rex supervisor"]
  EXTC["External agents calling vian"]
  EXTP["External A2A agents vian calls"]
  MCPT["External MCP tool servers"]
  MCPU["MCP clients using vian tools"]
  subgraph ADAPT["Edge adapters"]
    AGUI["AG-UI adapter"]
    OSCA["OSC 7501 and socket adapter"]
    A2AS["A2A server adapter"]
    A2AC["A2A client adapter"]
    MCPC["MCP client adapter"]
    MCPS["MCP server adapter"]
  end
  subgraph CORE["vian core"]
    GATE{"Policy gate: provenance, scopes, approvals"}
    ROUTER["In-process message router"]
    JOURNAL[("Run journal: per-task events with generation")]
    AGENTS["LLM agents, decision models, RL policies, rules engines"]
    CTRL["Control channel for approvals and credentials"]
  end
  UI <--> AGUI
  SUPV <--> OSCA
  EXTC --> A2AS
  A2AC --> EXTP
  MCPC --> MCPT
  MCPU --> MCPS
  AGUI --> GATE
  OSCA --> GATE
  A2AS --> GATE
  MCPS --> GATE
  GATE --> ROUTER
  ROUTER <--> AGENTS
  ROUTER --> JOURNAL
  ROUTER --> A2AC
  ROUTER --> MCPC
  CTRL --> GATE
```
*Figure 23. Recommended vian architecture: one internal model on the journal, translated at every edge.*

| Edge | Adapter does | Maps internal → external |
|---|---|---|
| Tools (outbound) | MCP 2026-07-28 client, stdio and Streamable HTTP; Tasks extension; MRTR handled by turning `inputRequests` into `ask` | `delegate` to a tool → `tools/call`; `ask` ↔ `input_required`; idempotency key in arguments or `_meta` |
| Capabilities (inbound) | MCP server exposing vian's *stateless* capabilities, including non-LLM models, with `outputSchema` | `data` part ↔ `structuredContent` |
| Remote agents | A2A v1.0 client and server, HTTP+JSON with SSE first, gRPC second; signed card listed in AI Catalog with `agent-card.json` fallback; v1.1 `generation` and `SendLiveMessage` behind a flag until final | Task, Message, Part and Artifact map almost one-to-one; push treated as at-least-once |
| User interface | AG-UI event emitter | journal events → `TextMessage*`, `ToolCall*`, `StateDelta`; `ask` → `RunFinished` interrupt; `resume` → control channel |
| Terminal supervisor | OSC 7501 (`app=vian`), optional OSC 7577 resume tokens, NDJSON control socket scoped to the OS user plus a session token | task state → `working`/`blocked`/`done`/`error`; `events_lost` → snapshot |
| Telemetry | OpenTelemetry GenAI spans; trace context in MCP `_meta` (`traceparent`) | `delegate` → `invoke_agent` spans; A2A client and server spans |

vian should not adopt SLIM, ANP, FIPA ACL or a custom performative vocabulary as its core. SLIM is worth revisiting only if vian needs end-to-end-encrypted pub/sub through untrusted relays. Three uncertainties affect only which adapters ship behind flags, not the internal design: the A2A v1.1 final release date, whether AI Catalog reaches 1.0, and AG-UI's path to 1.0.

## Conclusion

Studying the wire level reverses the usual intuition about agent protocols. The protocols that won are not the clever ones. A2A is JSON-RPC with a job state machine, MCP shed its sessions to look like a plain HTTP API, and AG-UI is a typed event log. All four lanes independently arrived at the same three primitives: a durable job with an ID, a "pause, answer, continue" interrupt, and a stream of ordered events. That convergence is why a single internal model can serve every edge. A harness that gets ordering, resumption and idempotency right in its own journal has already done most of the work any protocol will ask of it, and the protocol adapters become thin.

The harder lesson is that the difficult parts of agent communication are not on the wire at all. Whether a second agent helps depends on whether the work is separable and whether a verifier sits in the middle. Whether a message is safe depends on what the receiving agent is allowed to do after reading it, not on any signature or filter. And whether a retried action happened twice depends on idempotency keys that no protocol supplies. For vian this argues for spending design effort on the context mapper, the control channel and the reconciliation path, and very little on choosing transports.

## Glossary

| Term | Plain-language meaning |
|---|---|
| Harness | The program that runs a model in a loop, executes its tool calls, and manages state |
| Tool call | A structured request from a model (name plus JSON arguments) that the harness executes |
| JSON Schema | A machine-readable description of allowed JSON shapes, used for tool inputs and outputs |
| JSON-RPC 2.0 | A minimal request/response envelope with `method`, `params`, `id`, and `result` or `error` |
| Transport / binding | The byte channel (stdio, HTTP, gRPC) and the concrete encoding of a protocol on it |
| SSE | Server-Sent Events: an HTTP response that stays open and streams `data:` lines |
| MCP | Model Context Protocol: agent ↔ tools and data, stateless since 2026-07-28 |
| MRTR | MCP multi round-trip request: the server returns `input_required` and the client retries with answers |
| Elicitation | An MCP request for user input via a form or URL |
| A2A | Agent2Agent protocol: agent ↔ agent jobs with a task state machine |
| Agent Card | JSON description of an A2A agent: skills, interfaces, auth schemes, optional signature |
| Message / Part | One turn of conversation / one piece of content in it (text, data, bytes or URL) |
| Task | A durable A2A job with an ID, a state and a history |
| Artifact | The output of a task, made of parts |
| contextId | An ID grouping related tasks and messages into one conversation |
| Interrupted vs terminal state | Paused and resumable (`INPUT_REQUIRED`, `AUTH_REQUIRED`) vs finished for good |
| Push notification | An agent POSTing task updates to the client's webhook |
| generation | A2A v1.1 counter on task events that reveals gaps and enables compare-and-set |
| AG-UI | Agent-User Interaction protocol: typed event stream from agent to UI, with interrupts |
| OSC 7501 | Terminal escape sequence carrying an agent's status to a supervisor |
| Orchestrator / worker | A lead agent that splits and delegates work / the agent doing one piece |
| Handoff | Transferring control of the conversation to another agent |
| Context mapper | Code deciding what part of one agent's transcript the next agent sees |
| Blackboard | Shared workspace where requests are posted and agents volunteer |
| Contract Net | Bidding protocol: call for proposals, proposals, award, result |
| At-most-once / at-least-once / exactly-once | May lose, never duplicates / never loses, may duplicate / neither (only inside closed systems) |
| Idempotency key | Unique ID for one intended action so repeats return the original result |
| Acknowledgement (ack) | The receiver's confirmation that a message was processed |
| Transactional outbox | Writing state and outgoing message in one transaction, publishing later |
| Dead-letter queue | Holding area for messages that failed repeatedly |
| Backpressure | How a slow consumer slows producers, by blocking or by dropping and resyncing |
| Durable execution | Running code with a journal so it resumes after crashes or long waits |
| OAuth access token | Short-lived credential a client presents to a resource server |
| PKCE | One-time secret that prevents stolen authorization codes from being used |
| Token exchange (RFC 8693) | Trading user and agent tokens for a narrower token that records who acts |
| SPIFFE / SVID | Workload identity URI / the short-lived certificate or JWT that proves it |
| Prompt injection | Untrusted text that a model follows as instructions |
| Tool poisoning / rug pull | Instructions hidden in tool descriptions / descriptions changed after approval |
| Lethal trifecta | Private data + untrusted content + external communication in one agent context |
| Confused deputy | A privileged agent misusing its authority on behalf of a less-privileged requester |
