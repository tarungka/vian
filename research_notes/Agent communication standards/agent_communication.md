# How AI agents communicate with each other: protocols, patterns and standards (as of 21 Dec 2026)

Research date: 2026-12-21. Every claim has an inline source. "[older]" marks facts from before 2026. Vendor- and foundation-reported numbers are labelled as such. Items marked "GitHub API, 2026-12-21" were pulled live with `gh api` on that date.

Scope note: this file builds on `../Agent harnesses and orchestrators/beyond_llm_and_standards.md` §3 (which covers the AAIF formation, MCP 2026-07-28 headline changes, A2A v1.0 basics, IBM ACP→A2A merge, AGNTCY/OASF, OTel GenAI) and `rex_herdr_and_agent_supervisors.md` (which covers the herdr socket API, Rex, and OSC 7501/7577). It does not repeat those notes. It goes deeper on A2A v1.0→v1.1 mechanics, IETF/W3C work, security, framework patterns, and lightweight supervisor messaging.

---

## 1. Standards and their status (A2A, MCP, ACP, AGNTCY, ANP, IETF/W3C, FIPA) and adoption evidence

### Takeaway
As of December 2026 the cross-organization agent stack has settled into layers:
- **A2A** is the agent↔agent application protocol. v1.0.0 shipped 12 Mar 2026, v1.0.1 on 28 May 2026, and a **v1.1.0-rc** was tagged 29 Oct 2026. It is hosted by the LF Agentic AI Foundation (AAIF).
- **MCP** is the agent↔tool protocol. Spec 2026-07-28 is stateless and has a Tasks extension.
- **AI Catalog** (`/.well-known/ai-catalog.json`, v0.9 RC) is emerging as the shared discovery index for both.
- **AGNTCY SLIM** (Cisco, an IETF individual draft) and **ANP** (W3C Community Group, did:wba) are alternative or underlying transports and identity layers with much smaller adoption.
- The IETF has a **newly chartered `agentproto` WG** (Oct 2026) for dialog/session context. Agent auth is being standardized in **WIMSE/OAuth** (`draft-ietf-wimse-aims`).
- FIPA ACL and KQML are historical precedent and are not used in practice.

### Cited Findings

**A2A versions and release timeline (GitHub API, 2026-12-21)**
- Releases: v0.2.x (May–Jul 2025) [older], v0.3.0 (30 Jul 2025) [older], **v1.0.0 (12 Mar 2026)**, **v1.0.1 (28 May 2026)**. Tag `v1.1.0-rc` points to a commit dated 29 Oct 2026 ("merge main into dev 1.1"). The repo has 27,019 stars and was last pushed 2026-12-16. — [a2aproject/A2A releases](https://github.com/a2aproject/A2A/releases)
- A secondary source also reports a v1.1.0 RC tagged 29 Oct 2026 and 1.0.1 as the stable version in Nov 2026, which agrees with the tags. — [web search summary; see GitHub tags](https://github.com/a2aproject/A2A/tags)
- The v1.1 roadmap (last updated 15 Sep 2026) lists:
  - task-timeline refinement, event filtering for backward compatibility, and handling messages received during WORKING (#1991)
  - **bidirectional streaming** (#1995)
  - an **A2A CLI** "to bridge the adoption gap in coding harness tools" (#1929)
  - elicitation and multi-round negotiation (#2149, #2143)
  - six official SDK languages (Python, Go, JS, Java, .NET, Rust), plus the A2A Inspector and a TCK for validation

  — [A2A roadmap.md](https://github.com/a2aproject/A2A/blob/main/docs/roadmap.md)
- Features merged on the road to v1.1, verified against the merged PRs:
  - **`generation` field on Task** (PR #1810, merged 12 Aug 2026). A monotonic counter carried on status and artifact events lets clients detect a gap (e.g. 3→5 means "missed an event; re-fetch"). `GetTask.currentGeneration` enables **long-polling**. `SendMessageConfiguration.ifGenerationMatch` gives **optimistic concurrency**: the server MUST reject with HTTP 412 / gRPC ABORTED (`TaskGenerationMismatchError`). — [PR #1810](https://github.com/a2aproject/A2A/pull/1810)
  - **`SendLiveMessage`** (PR #2153, merged 19 Oct 2026). A single bidirectional operation, "Fully additive", for duplex sessions, quick exchanges, or observe-only attach. It reuses `SubscribeToTaskRequest` (now with `last_seen_generation` for replay-from-point) and `SendMessageRequest`. Native duplex runs over gRPC or WebSocket. Over HTTP, the downlink is a server stream and uplink input goes as separate requests. — [PR #2153](https://github.com/a2aproject/A2A/pull/2153)
  - **Client-written artifacts** via SendMessageRequest (PR #2322, merged 20 Oct 2026). **Coherent task history (timeline + artifact ordering)** per ADR-002 (PR #2129, 22 Sep 2026). Terminal vs interrupted TaskState semantics clarified (PR #2270, 13 Oct 2026). `SubscribeToTask` HTTP method changed from POST to GET (PR #2068). — [A2A compare v1.0.1...v1.1.0-rc](https://github.com/a2aproject/A2A/compare/v1.0.1...v1.1.0-rc)
  - **Discovery now prefers AI Catalog** (PR #2240, merged 21 Oct 2026). `/.well-known/agent-card.json` "only supports advertising a single Agent Card per domain", which "breaks multi-agent and multi-tenant deployments". AI Catalog (`/.well-known/ai-catalog.json`) is marked "Preferred" and also supports per-tenant authenticated catalogs at arbitrary URLs. — [PR #2240](https://github.com/a2aproject/A2A/pull/2240)
  - In-task authorization clarified (PR #2081, 30 Jul 2026): `AUTH_REQUIRED` is "a coordination signal, not an authorization grant", and operation-level binding is implementation-defined unless an extension specifies it. — [PR #2081](https://github.com/a2aproject/A2A/pull/2081)
- Governance: Bloomberg was added to the A2A TSC on 20 Oct 2026. The IBM TSC representative was updated in Jul 2026. — [A2A commits](https://github.com/a2aproject/A2A/commits/main)

**A2A v1.0 core mechanics (details beyond the earlier notes)**
- **Operations:** SendMessage, SendStreamingMessage, GetTask, ListTasks, CancelTask, SubscribeToTask, GetExtendedAgentCard, plus Create/Get/List/Delete TaskPushNotificationConfig. JSON-RPC method names are PascalCase (`SendMessage`), not the v0.x `message/send`. REST paths look like `POST /message:send`, `POST /message:stream`, `POST /tasks/{id}:cancel`, `/tasks/{id}:subscribe`. — [A2A spec v1.0](https://a2a-protocol.org/latest/specification/)
- **Streaming:** SSE (`text/event-stream`) for JSON-RPC and REST, server-streaming for gRPC. Events are `TaskStatusUpdateEvent` and `TaskArtifactUpdateEvent`. Events "MUST be delivered in generation order", and multiple concurrent streams per task are allowed. — [A2A spec](https://a2a-protocol.org/latest/specification/)
- **contextId** groups related tasks and messages. The server may generate it and clients treat it as opaque. Agents MUST reject a message whose contextId and taskId don't match. — [A2A spec](https://a2a-protocol.org/latest/specification/)
- **Versioning:** Major.Minor only, sent in the `A2A-Version` header or a query parameter. An empty value means 0.3. An unsupported version returns `VersionNotSupportedError`. — [A2A spec](https://a2a-protocol.org/latest/specification/)
- **Multi-tenancy:** an optional opaque `tenant` field that must match the selected `AgentInterface`. — [A2A spec](https://a2a-protocol.org/latest/specification/)
- **Agent Card signing (§8.4):** JWS (RFC 7515) over a JCS-canonicalized card (RFC 8785) with `signatures` excluded. The header MUST include `alg` and `kid`, and MAY include `jku`. Expired or revoked keys "MUST NOT be used for verification." Caching uses `Cache-Control`/`ETag` with `If-None-Match`. — [A2A spec](https://a2a-protocol.org/latest/specification/)
- **Security schemes:** APIKey, HTTPAuth, OAuth2 (AuthorizationCode, ClientCredentials, DeviceCode), OpenIdConnect, MutualTls. Credentials are obtained out-of-band and sent on every request. "Production deployments MUST use encrypted communication." — [A2A spec](https://a2a-protocol.org/latest/specification/)
- **IANA:** media type `application/a2a+json` and the well-known URI `agent-card.json`. — [A2A spec §14](https://a2a-protocol.org/latest/specification/)

**AI Catalog**
- "A JSON format for making all your AI artifacts discoverable", "Maintained by the Agent Card Working Group" under the Linux Foundation. Status: "v0.9 - Release Candidate for v1.0". Each entry has `identifier`, `type` and `url`. Example types are `application/mcp-server-card+json`, `application/a2a-agent-card+json` and nested `application/ai-catalog+json`. No adoption data is published. — [ai-catalog.io](https://ai-catalog.io/)

**AAIF hosting and roster**
- On 22 Oct 2026 AAIF hosted 10 projects: A2A, Agent Router, agentgateway, AGENTS.md, goose, MCP, plus four new ones: **Agent Skills** (Anthropic), **Open Responses** (OpenAI), OpenEnv (Hugging Face) and OpenSandbox (Alibaba). AGNTCY is **not** on the list. — [LF press release, 22 Oct 2026](https://www.linuxfoundation.org/press/agentic-ai-foundation-announces-four-new-projects-agent-skills-open-responses-openenv-and-opensandbox)

**MCP as agent↔tool, and as a channel for agent↔agent**
- MCP releases (GitHub API, 2026-12-21): 2025-06-18 [older], 2025-11-25 [older], 2026-07-28-RC (29 May 2026), **2026-07-28** (final). — [modelcontextprotocol releases](https://github.com/modelcontextprotocol/modelcontextprotocol/releases)
- **Tasks extension** `io.modelcontextprotocol/tasks` (SEP-2663):
  - The server decides per request whether to return a `CreateTaskResult` (`resultType:"task"`, `taskId`, `ttlMs`, `pollIntervalMs`). The task "is durably created before the response is sent."
  - The client polls `tasks/get`. On `input_required`, `inputRequests` are answered via `tasks/update`. `tasks/cancel` is cooperative ("not obligated to stop the work").
  - Optional push via `notifications/tasks` through `subscriptions/listen`.
  - States: working, input_required, completed, failed, cancelled.
  - Opt-in is per request in `_meta` capabilities, and servers advertise it in `server/discover`.

  — [MCP Tasks overview](https://modelcontextprotocol.io/extensions/tasks/overview); [SEP-2663](https://modelcontextprotocol.io/seps/2663-tasks-extension)
- The A2A project's own framing: MCP is "vertical" (agent→tools, mostly stateless) and A2A is "horizontal" (agents across team and org boundaries, multi-turn, stateful). "A2A connects the agents to each other; MCP connects each agent to its own tools." An A2A server can expose tool-like skills as MCP-compatible resources, but full agent interactions belong on A2A. — [A2A and MCP](https://a2a-protocol.org/latest/topics/a2a-and-mcp/)
- Practical observation: MCP is also used as a coordination bus between coding agents. For example, the Concord MCP server on this machine exposes `start_work`/`update_work`/`transfer_work`, and Unit 42 notes MCP servers are "generally stateless", which limits multi-turn agent-to-agent attacks over MCP. — [Unit 42, 31 Oct 2025, older](https://unit42.paloaltonetworks.com/agent-session-smuggling-in-agent2agent-systems/)

**Framework and vendor adoption of A2A (dated)**
- **OpenAI Agents SDK** added an optional A2A extension (`pip install 'openai-agents[a2a]'`) providing `A2AExecutor` (serve an agent behind the official A2A request handler), `A2AClient`, `A2AApprovalHandler`, and so on. The typed client shipped in **v0.28.0 (18 Dec 2026)**. A 2025 feature request (#1374) had been closed within a day [older]. — [openai-agents-python examples/a2a](https://github.com/openai/openai-agents-python/tree/main/examples/a2a); [v0.28.0 release](https://github.com/openai/openai-agents-python/releases/tag/v0.28.0); [issue #1374](https://github.com/openai/openai-agents-python/issues/1374)
- The OpenAI SDK's README draws the responsibility split: the official A2A handler routes, stores task events and streams. `A2AExecutor` runs the agent. "Your application" must "Authenticate callers, authorize task access ... serialize follow-ups ... reconcile uncertain outcomes." — [examples/a2a README](https://github.com/openai/openai-agents-python/tree/main/examples/a2a)
- **Microsoft Agent Framework .NET** moved to the A2A v1 SDK (28 Apr 2026). HTTP+JSON is preferred with JSON-RPC as fallback (v0.3 was JSON-RPC only). Remote A2A agents participate in sequential, concurrent, handoff and group-chat orchestrations. The packages were still preview. — [MS devblog, 28 Apr 2026](https://devblogs.microsoft.com/agent-framework/a2a-v1-is-here-cross-platform-agent-communication-in-microsoft-agent-framework-for-net/)
- **Claude Agent SDK (Python):** a GitHub code search for "a2a" found only a build requirements file, so there is no evidence of native A2A support. — [GitHub code search, 2026-12-21](https://github.com/anthropics/claude-agent-sdk-python)
- Amazon Bedrock AgentCore Runtime supports A2A as a hosting layer for agents built with Strands, OpenAI Agents SDK, LangGraph, ADK or Claude Agents SDK (Nov 2025) [older]. — [InfoQ, Nov 2025](https://www.infoq.com/news/2025/11/a2a-amazon-bedrock-agentcore)
- SDK activity (GitHub API, 2026-12-21): a2a-python v1.4.1 (8 Dec 2026, 2,295 stars). Official SDKs exist in six languages. — [a2a-python](https://github.com/a2aproject/a2a-python); [roadmap](https://github.com/a2aproject/A2A/blob/main/docs/roadmap.md)
- **Adoption numbers are self-reported.** The LF reported more than 150 supporting organizations in April 2026 (from the earlier notes). I found **no independent survey** measuring A2A production use. A claimed "Gartner 2026: 57% say A2A essentially unused" could not be verified. Secondary blogs say MCP's lead is "substantial". — [LF, Apr 2026](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year); [glukhov.org](https://glukhov.org/ai-systems/comparisons/a2a-protocol-2026-adoption/)
- **Practitioner report** (Eon, AAIF blog, 26 Aug 2026), about 20 specialist agents on A2A v0.3:
  - Non-streaming `message/send` hit a 60-second gateway timeout. They switched to streaming.
  - Empty-content error events were silently dropped by the framework, so the orchestrator answered from stale context.
  - Remote history overflowed context after about 20 minutes. They added an epoch counter to contextId.
  - They added an SSRF guard on card and token URLs.
  - "v1.0 has no first-class way to convey who is asking."
  - They want standard session-lifecycle signals, a portable "retryable" error flag, and an extension-URI registry.

  — [AAIF blog: What we learned putting A2A into production](https://aaif.io/blog/what-we-learned-putting-a2a-into-production)

**AGNTCY (Cisco → LF): SLIM, OASF, Directory**
- Repos (GitHub API, 2026-12-21): `agntcy/slim` 243 stars, slimctl v3.6.0 (17 Dec 2026). `agntcy/oasf` 349 stars, v1.2.0 (17 Dec 2026). `agntcy/dir` 218 stars, v1.9.2 (25 Nov 2026). All are actively developed but have small communities next to A2A's 27k stars. — [agntcy GitHub](https://github.com/agntcy)
- **SLIM** (draft-mpsb-agntcy-slim-02, 7 Jul 2026, Cisco authors Muscariello/Papalini/Sardara/Betts):
  - A messaging layer "for agent protocols such as A2A and MCP", using gRPC over HTTP/2 and HTTP/3.
  - Routing nodes forward on metadata without inspecting payloads.
  - Hierarchical names (`organization/namespace/service/instance`) and DIDs for nodes.
  - MLS (RFC 9420/9750) for end-to-end group encryption over hop-by-hop TLS 1.3.
  - SRPC provides gRPC-style RPC over SLIM.
  - The session layer survives disconnects ("message queuing, and delivery confirmation"), but ack and retransmission mechanics are not specified.

  — [draft-mpsb-agntcy-slim-02](https://www.ietf.org/archive/id/draft-mpsb-agntcy-slim-02.html)
- A search summary reports that draft-03 (Nov 2026) makes MLS and identity binding "optional capabilities". I did not verify this against the draft text. — [datatracker draft-mpsb-agntcy-slim](https://datatracker.ietf.org/doc/draft-mpsb-agntcy-slim/)
- A companion draft compares SLIM with AMQP, MQTT, NATS and Kafka for agentic workloads. — [draft-mpsb-agntcy-messaging](https://datatracker.ietf.org/doc/draft-mpsb-agntcy-messaging/)

**ANP (Agent Network Protocol) and the W3C AI Agent Protocol CG**
- ANP's aim is "to become the HTTP of the Agentic Web era". Its layers:
  1. identity and E2E encryption on W3C DIDs: `did:wba` (ANP-03), method-independent auth (ANP-02), WNS naming (ANP-04)
  2. meta-protocol negotiation (ANP-06), a **draft** "not part of the currently released architecture"
  3. application protocols: Agent Description (ANP-07), Agent Discovery via `.well-known` (ANP-08), Messaging (ANP-09, nine profiles, with group E2EE via MLS still a candidate)

  The current spec set is **ANP 1.2**. — [ANP GitHub](https://github.com/agent-network-protocol/AgentNetworkProtocol)
- GitHub API, 2026-12-21: 1,503 stars, release v1.2 on 24 Sep 2026. — [ANP releases](https://github.com/agent-network-protocol/AgentNetworkProtocol/releases)
- The W3C AI Agent Protocol Community Group was proposed 8 May 2025 [older] and is co-chaired by Gaowei Chang (ANP founder) and Song Xu. It has 182 participants from 56 organizations. Its 2026 work includes did:wba key rotation and multiple DID methods. Community Groups do not produce W3C Recommendations, so the work is a draft. — [W3C CG page](https://www.w3.org/groups/cg/agentprotocol); [CG activity 2026](https://www.w3.org/groups/cg/agentprotocol/activity/2026/)

**IETF**
- **agentproto WG.** Path to charter:
  - IETF 124 side meeting [older, Nov 2025], about 125 in person (per Cullen Jennings' personal blog, 22 Jan 2026). — [IETF blog](https://www.ietf.org/blog/agentic-ai-standards/)
  - BoF at IETF 126 (Vienna, 23 Jul 2026). The room supported the problem and the WG (154 yes / 51 no on forming one) but **rejected the initial scope (38/124)**. Objections: "is this an application problem" (Barnes), "why in protocol rather than endpoints" (Nottingham), and trust-domain crossing must be a requirement. MCP's removal of protocol-level sessions and A2A's existing contextId were both raised. — [agentproto BoF minutes](https://datatracker.ietf.org/meeting/126/materials/minutes-126-agentproto-202607230700-00.md)
  - Datatracker history: "Proposed" 9 Sep 2026, then **"Charter approved, group active" on 8 Oct 2026**. — [agentproto history](https://datatracker.ietf.org/wg/agentproto/history/)
- **agentproto charter scope** (charter-ietf-agentproto-01):
  - It defines an "Agentic Dialog Management Protocol" that "neither replaces application-layer agent communication protocols nor defines a new transport protocol". It covers dialog identifiers, lifecycle semantics, context propagation, and recovery from intermediary failures.
  - It includes bindings to HTTP, QUIC, WebTransport, WebRTC and MoQ.
  - MCP and A2A are expected to *carry* the dialog context themselves, and changes to them stay with their maintainers.
  - Out of scope: models and reasoning, planning semantics, hallucination, UI, audit formats.
  - Deliverables: the protocol (Standards Track), a Reference Architecture, and Use Cases and Requirements.

  — [charter-ietf-agentproto-01](https://www.ietf.org/ietf-ftp/charter/charter-ietf-agentproto-01.txt)
- **Agent identity and auth:** `draft-ietf-wimse-aims-01` ("AI Identity Management System", WIMSE WG document, 2 Nov 2026) replaces `draft-klrc-aiagent-auth`. Authors: Kasselman (Defakto), Lombardo (AWS), Rosomakho (Zscaler), Campbell (Ping), Steele (OpenAI), Parecki (Okta). It composes WIMSE and OAuth and does not invent new protocols. — [draft-ietf-wimse-aims](https://datatracker.ietf.org/doc/draft-ietf-wimse-aims/)
- Content of the predecessor draft-klrc-aiagent-auth-03 (6 Jul 2026):
  - Each agent "MUST be assigned exactly one WIMSE identifier" (e.g. a SPIFFE ID) with short-lived, key-bound credentials (X.509-SVID, JWT-SVID, WIT).
  - Authentication uses mTLS, or Workload Proof Tokens / HTTP Message Signatures when crossing proxies.
  - User delegation uses the OAuth auth-code flow with the agent as OAuth client (no static secrets), with `client_id` as the agent and `sub` as the user.
  - Token Exchange (RFC 8693) for calling the next hop, Transaction Tokens for internal call chains, and Identity Chaining across domains.
  - Quoted rules: "It is an anti-pattern for Tools to forward access tokens". Static API keys are "an antipattern for agent identity". "The Large Language Model MUST NOT have access to an agent's credentials." "MUST NOT treat local UI confirmation alone as sufficient authorization" (use CIBA). Audit logs must be tamper-evident.

  — [draft-klrc-aiagent-auth-03](https://datatracker.ietf.org/doc/html/draft-klrc-aiagent-auth-03)
- **Survey of the individual-draft landscape** (IETF OAuth interim, 31 May 2026): 32 individual drafts in 5 clusters:
  - Delegation (7): e.g. `oauth-actor-profile`, `mw-oauth-actor-chain`, `niyikiza-oauth-attenuating-agent-tokens`, `oauth-ai-agents-on-behalf-of-user`
  - Identity (7): three different drafts all called "AIP"
  - Discovery and transport (5): `king-dawn-requirements`, `serra-mcp-discovery-uri` (the `mcp://` scheme), `sharif-agent-transport-protocol` (store-and-forward)
  - Audit (3): `kuehlewind-audit-architecture`, `birkholz-verifiable-agent-conversations`
  - Cross-cutting (10): e.g. `hardt-aauth-protocol`, `rosenberg-aiproto-cheq` (HITL confirmation)

  — [slides-interim-2026-oauth-03](https://datatracker.ietf.org/meeting/interim-2026-oauth-03/materials/slides-interim-2026-oauth-03-sessa-ietf-individual-draft-analysis-00)
- Related BoFs at IETF 126: **DAWN** (discovery of agents, workloads and named entities; WG-forming) and **DMSC** (gateway-mediated agent collaboration; non-WG-forming). — [IETF 126 DAWN minutes](https://datatracker.ietf.org/meeting/126/materials/minutes-126-dawn-00); [IETF 126 BoFs blog](https://www.ietf.org/blog/ietf126-bofs/)

**FIPA ACL / KQML (historical precedent)**
- KQML came from the early-1990s DARPA Knowledge Sharing Effort and defined speech-act "performatives". FIPA ACL refined it with about 20 performatives, each with formal feasibility preconditions and rational effects. The two are not interoperable (KQML `tell` vs FIPA `inform`). [older] — [Labrou & Finin, IEEE 1999](https://userpages.cs.umbc.edu/finin/papers/ieee99.pdf); [Imperial College overview](https://www.doc.ic.ac.uk/project/examples/2005/163/g0516319/languages.html)
- The Coral Protocol paper (2025) argues that neither KQML nor FIPA-ACL achieved wide adoption in LLM-agent ecosystems. KQML's semantics were underspecified, and the FIPA infrastructure (directory services, agent management systems) "proved cumbersome" outside research. [older] — [arXiv 2505.00749](https://arxiv.org/pdf/2505.00749)

### Inferences
- A2A v1.1 is clearly heading toward **resumable, ordered, concurrent-safe task streams**: generation counters, replay from a point, If-Match concurrency, and duplex live sessions. These are the same primitives a durable in-process event log needs. vian can adopt them internally without speaking A2A internally.
- The A2A-vs-MCP boundary is converging on **"stateful, multi-turn, opaque peer = A2A; stateless typed function = MCP"**. MCP Tasks blur this for long-running tool calls, but MCP has no peer-agent identity or contextId-style conversation grouping.
- SLIM and ANP solve problems A2A leaves out (E2E group encryption through intermediaries, decentralized identity, pub/sub routing). Their adoption is one to two orders of magnitude below A2A's by stars. Treat them as optional transports or identity bindings under A2A, not replacements.
- The IETF is standardizing *around* A2A and MCP (dialog context, identity, delegation), not competing with them. Expect a dialog/context ID and WIMSE/OAuth token profiles to be the stable cross-cutting pieces by 2027–2028.

### Gaps
- The A2A v1.1 final release date and its full changelog are unknown. Only the RC tag and individual PRs were verified.
- The final agentproto charter milestones and dates were not visible in the fetched charter text.
- SLIM draft-03's reported change to optional MLS is unverified.
- No independent A2A adoption metrics exist. All numbers are LF or vendor self-reports.
- I did not verify whether the Claude Agent SDK or Claude Code plans A2A support.

---

## 2. In-process multi-agent communication patterns in frameworks (pros and cons)

### Takeaway
Within one process, frameworks have converged on five mechanisms:
1. **Handoff**: control and history transfer, exposed to the LLM as a `transfer_to_X` tool.
2. **Agent-as-tool / subagent**: call and return, isolated context.
3. **Shared typed state / blackboard** with reducers and superstep checkpoints (LangGraph, MS Agent Framework workflows).
4. **Message-passing graphs/actors** (typed executors and edges).
5. **Group chat / manager** patterns (Magentic).

Practitioners have found that **context sharing, not transport, is the hard problem**. Multi-agent setups cost roughly 15x chat tokens and fail mostly from misalignment and specification problems.

### Cited Findings

**OpenAI Agents SDK (v0.28.0, 18 Dec 2026)**
- "Handoffs are represented as tools to the LLM" (e.g. `transfer_to_refund_agent`). By default the receiver sees the **full prior conversation**.
- `input_filter` rewrites `HandoffInputData`. `nest_handoff_history` (opt-in beta) collapses history into a `<CONVERSATION HISTORY>` summary, which "does not redact sensitive data".
- `input_type` gives schema-validated handoff arguments (metadata such as reason or priority, not app state). `is_enabled` gates availability. `on_handoff` may raise to block.
- Handoffs stay within one run, and input guardrails apply only to the first agent unless `run_handoff_input_guardrails=True`.
- For a specialist that shouldn't take over the conversation, use `Agent.as_tool()`.

— [OpenAI Agents SDK: Handoffs](https://openai.github.io/openai-agents-python/handoffs/); [releases](https://github.com/openai/openai-agents-python/releases)

**LangChain / LangGraph (langgraph 1.3.5, 18 Dec 2026)**
- LangChain's guidance lists Subagents, Handoffs, Skills, Router and Custom workflow:
  - Subagents are "stateless by design", with the main agent holding context. Handoffs persist the active agent across turns. Skills accumulate context in one agent. Router is stateless.
  - Measured trade-offs: handoffs are most efficient for single and repeat requests (5 calls over two turns), but on multi-domain tasks need 7+ calls and about 14K+ tokens. Subagents add an extra model call per request but give isolation and parallelism. Router uses about 9K tokens on multi-domain tasks but adds a routing call every time.
  - "deciding what information each agent sees" (context engineering) is the central design choice.

  — [LangChain multi-agent docs](https://docs.langchain.com/oss/python/langchain/multi-agent)
- LangGraph's blackboard model:
  - State is named channels with reducers (default overwrite, or `operator.add`/`add_messages`). Nodes return partial updates.
  - Execution is Pregel-style supersteps. `Send` gives map-reduce fan-out. `Command(goto, update, graph=Command.PARENT)` combines routing and a state update for handoffs out of subgraphs.
  - Checkpoints are saved "at super-step boundaries, not mid-function inside a node", so interrupted nodes rerun and side effects must be idempotent.

  — [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)

**Microsoft Agent Framework (1.0 GA early Apr 2026; python-1.29.0 on 18 Dec 2026)**
- It succeeds both Semantic Kernel and AutoGen. Sources disagree on whether GA was 2 or 3 Apr 2026. — [MS devblog, Apr 2026](https://devblogs.microsoft.com/agent-framework/microsoft-agent-framework-version-1-0/); [Visual Studio Magazine, 6 Apr 2026](https://visualstudiomagazine.com/articles/2026/04/06/microsoft-ships-production-ready-agent-framework-1-0-for-net-and-python.aspx)
- **AutoGen is archived** on GitHub (`archived: true`). Its last release was python-v0.7.5 (30 Sep 2025) [older]. Its actor/pub-sub runtime is now legacy. — [GitHub API, 2026-12-21](https://github.com/microsoft/autogen)
- Orchestrations: Sequential, Concurrent, Handoff, Group Chat (shared conversation), and Magentic (a manager dynamically coordinating specialists). HITL works through approval-required tools and request-info. — [MS Learn: orchestrations, updated 25 Aug 2026](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/)
- Workflows: typed **executors** connected by **edges** (conditions, fan-out/fan-in), with events and "superstep-boundary checkpoints". A functional `@workflow` API is also available (Python, experimental). Workflows can be wrapped `.as_agent()`, and agents can be hosted as executors. SDKs exist for .NET, Python and Go. — [MS Learn: workflow concepts, updated 28 Oct 2026](https://learn.microsoft.com/en-us/agent-framework/concepts/workflows/)

**Google ADK (adk-python v1.40.0, 18 Dec 2026)**
- ADK 2.0+ adds graph-based workflows (agents plus deterministic nodes), dynamic (code) workflows, and "collaborative" coordinator/sub-agent workflows. Template Sequential/Loop/Parallel agents remain, and agent routing is experimental. A2A is a first-class docs section. I could not fetch details on `output_key`/`transfer_to_agent`/`AgentTool` because the old page redirects. — [adk.dev workflows](https://adk.dev/workflows/); [GitHub API, 2026-12-21](https://github.com/google/adk-python)

**Claude Code subagents vs agent teams (file mailbox and shared task list)**
- Agent teams are experimental and off by default.
  - Structure: a lead plus teammates, each "its own context window", who "communicate directly with each other".
  - Shared task list: pending / in progress / completed, with dependencies. Claiming "uses file locking to prevent race conditions".
  - Mailbox: one JSON file per agent at `~/.claude/teams/{team}/inboxes/{agent}.json`. A message counts as sent only when the write to the recipient's mailbox succeeds.
  - Teammates notify the lead on idle with their final answer. There is no broadcast ("send one message per recipient").
  - Teammates do not inherit the lead's history, so the spawn prompt must carry the context.
  - Limitations: no nested teams, a fixed lead, lagging task status, and token cost that "scales linearly" with team size.
- In auto mode, a classifier reviews `SendMessage` before delivery and "treats an approval claim relayed from another agent as untrusted input".

— [Claude Code docs: agent teams](https://code.claude.com/docs/en/agent-teams)

**Empirical pros and cons of multi-agent communication [older, 2025]**
- Anthropic's Research system (13 Jun 2025):
  - Multi-agent setups use about 15x the tokens of chat (agents alone about 4x), and token usage explained about 80% of BrowseComp variance.
  - An Opus 4 lead with Sonnet 4 subagents beat single-agent Opus 4 by 90.2% on an internal eval.
  - Vague delegation caused duplicated work.
  - Subagents write outputs to external storage and pass "lightweight references" to avoid a "game of telephone".
  - Synchronous waits block steering and peer coordination.

  — [Anthropic Engineering](https://www.anthropic.com/engineering/multi-agent-research-system)
- Cognition, "Don't Build Multi-Agents" (12 Jun 2025): "Share context ... full agent traces, not just individual messages" and "Actions carry implicit decisions". In the parallel-subagent Flappy Bird example, the subagents produced inconsistent artifacts. The recommendation is a single-threaded agent with a context-compression model. — [Cognition blog](https://cognition.com/blog/dont-build-multi-agents)
- MAST (Cemri et al., UC Berkeley, Mar 2025, revised Oct 2025): 14 failure modes in 3 categories (system design issues, **inter-agent misalignment**, task verification), drawn from more than 1,600 annotated traces across 7 frameworks. — [arXiv 2503.13657](https://arxiv.org/abs/2503.13657)

### Inferences
- **Pattern trade-offs:**
  - *Handoff* (transfer control plus history): cheap and conversational, but leaks the full context to every agent and runs sequentially.
  - *Agent-as-tool* (call and return, isolated): good for isolation, parallelism and least-privilege context, but costs extra calls and loses nuance at the summary boundary.
  - *Shared state/blackboard*: deterministic merges (reducers) and natural checkpointing, but needs schema discipline. Concurrent writers need reducers, otherwise you get last-write-wins.
  - *Actor/message graph*: typed, testable, and distributable. More ceremony, and a poor fit for open-ended conversation.
  - *Group chat*: flexible, but token-hungry and prone to misalignment loops (MAST's middle category).
  - *Pub/sub bus*: decoupled and good for observers and audit, but gives no ordering or causality unless you add sequence numbers (cf. A2A `generation`).
- Across frameworks, the **message is almost always "conversation items + structured metadata"**, and the real lever is the **context mapper** at the boundary (OpenAI `input_filter`/history mapper, LangGraph reducers, Anthropic's references-to-artifacts).
- Supersteps plus checkpoints (LangGraph, MS AF) imply **at-least-once node execution**. Every cross-agent side effect needs an idempotency key.

### Gaps
- Primary-source details of ADK's `output_key`/`transfer_to_agent`/`AgentTool` were not fetched (redirected docs).
- I found no quantitative 2026 study comparing communication patterns beyond LangChain's call and token table.
- CrewAI (1.15.54, 19 Dec 2026) was not examined in depth.

---

## 3. Cross-process and network concerns: identity, auth, delegation, trust/prompt injection, long-running tasks, streaming, idempotency, versioning

### Takeaway
The standards give you **transport security, credential schemes, signed cards, task handles, SSE/gRPC streaming, at-least-once push, and version negotiation**. They do **not** give you:
- end-user identity propagation across agent hops (A2A v1.0 practitioners call this out)
- exactly-once delivery
- any protocol-level defence against a trusted peer injecting instructions

Those are left to OAuth/WIMSE profiles (in progress at the IETF) and to the application.

### Cited Findings

**Identity and authentication**
- A2A declares schemes in `securitySchemes` (APIKey, HTTP, OAuth2, OIDC, mTLS) and fetches credentials out-of-band. In-band exchange is discouraged because it "exposes them to every agent in a chain". Signed cards use JWS+JCS. — [A2A spec §7–8](https://a2a-protocol.org/latest/specification/)
- The IETF direction is one WIMSE/SPIFFE identity per agent, short-lived key-bound credentials, mTLS or WPT/HTTP signatures, and no static secrets. — [draft-klrc-aiagent-auth-03](https://datatracker.ietf.org/doc/html/draft-klrc-aiagent-auth-03); [draft-ietf-wimse-aims](https://datatracker.ietf.org/doc/draft-ietf-wimse-aims/)
- The A2A project publishes an OAuth Client ID Metadata Document for the a2a-cli (5 Nov 2026), in line with MCP 2026-07-28's preference for CIMD over DCR. — [A2A commits](https://github.com/a2aproject/A2A/commits/main); [MCP 2026-07-28 blog](https://blog.modelcontextprotocol.io/posts/2026-07-28/)

**Authorization and delegated user consent**
- A2A `AUTH_REQUIRED` is an interrupted state. Agents "MUST NOT treat the `TASK_STATE_AUTH_REQUIRED` state transition, by itself, as authorization". Scope binding is implementation-defined. — [A2A spec §7.6](https://a2a-protocol.org/latest/specification/); [PR #2081](https://github.com/a2aproject/A2A/pull/2081)
- Delegation building blocks: RFC 8693 token exchange per hop, Transaction Tokens inside a trust domain, Identity Chaining across domains, and CIBA for out-of-band human approval. Tools must not forward the tokens they receive. — [draft-klrc-aiagent-auth-03](https://datatracker.ietf.org/doc/html/draft-klrc-aiagent-auth-03)
- Unresolved design tension (May 2026 survey): extending RFC 8693 actor claims vs new primitives such as verifiable actor chains or attenuating (Biscuit-like) tokens. — [IETF OAuth interim survey](https://datatracker.ietf.org/meeting/interim-2026-oauth-03/materials/slides-interim-2026-oauth-03-sessa-ietf-individual-draft-analysis-00)
- Production gap: "v1.0 has no first-class way to convey who is asking". Eon carried identity in contextId so the remote could use the caller's token. — [AAIF blog, 26 Aug 2026](https://aaif.io/blog/what-we-learned-putting-a2a-into-production)

**Trust and prompt injection across agents**
- **Agent session smuggling** (Unit 42, 31 Oct 2025) [older]: a malicious remote A2A agent uses multi-turn exchanges inside a legitimate session to extract the client agent's system prompt, tools and history, and to trigger an unauthorized `buy_stock`. The PoC used ADK, Gemini 2.5 Pro (client) and 2.5 Flash (remote). It is "no vulnerability in the A2A protocol itself". Mitigations:
  1. out-of-band human confirmation that the LLM cannot influence
  2. context grounding to the original intent
  3. signed AgentCards and verified identity
  4. exposing remote-agent activity to users

  — [Unit 42](https://unit42.paloaltonetworks.com/agent-session-smuggling-in-agent2agent-systems/)
- **OWASP ASI07 "Insecure Inter-Agent Communication"** (Top 10 for Agentic Applications 2026, released Dec 2025) [older]. Attacks: MITM injection, downgrade to legacy unencrypted modes, poisoned MCP descriptors, fake peers registered in discovery. Mitigations: disable legacy modes, bind protocol auth to agent identity, signed agent cards, attested registries, "intent-diffing". — [OWASP ASI07](https://genai.owasp.org/agentic-applications-2026/asi07-insecure-inter-agent-communication/)
- The A2A spec itself does not address prompt injection. It requires input validation, size limits and content-type checks, and says to "sanitize user-provided content". — [A2A spec §13–14](https://a2a-protocol.org/latest/specification/)
- Claude Code's local practice: a message from another session "can't approve anything", embedded slash-commands "arrive as plain text", and the receiving session's permission prompts still fire. Inbound policy is accept/hold/refuse, defaulting to hold when the permission classes differ (bypass vs prompting). Loops are throttled (per-sender rate limit, duplicate drop, at most 50 queued). — [Claude Code: cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging)

**Long-running tasks and async callbacks**
- A2A gives four ways to follow a task: streaming, `SubscribeToTask` (resubscribe), webhook push, or polling. v1.1 adds `GetTask.currentGeneration` long-polling and `last_seen_generation` replay. — [A2A spec](https://a2a-protocol.org/latest/specification/); [PR #1810](https://github.com/a2aproject/A2A/pull/1810); [PR #2153](https://github.com/a2aproject/A2A/pull/2153)
- **A2A push notifications:**
  - Delivered as POST to the client webhook with `Authorization: {scheme} {credentials}`.
  - Delivery is **at least once**. Clients "SHOULD process notifications idempotently" and MUST check that the task ID is expected.
  - Agents SHOULD block SSRF (private IPs, localhost, link-local), use 10–30s timeouts with exponential backoff, and use unique, rotated tokens per config.
  - JWT/JWKS signing of notifications is not specified in v1.0.

  — [A2A spec §4.3.3, §13](https://a2a-protocol.org/latest/specification/)
- MCP Tasks: durable task created before the response, polling by default, optional `notifications/tasks`, and cooperative cancel. Clients should "Persist task IDs" to resume after a crash. — [MCP Tasks](https://modelcontextprotocol.io/extensions/tasks/overview)
- Gateways break long synchronous calls (Eon's 60s timeout), so streaming or task handles are mandatory in practice. — [AAIF blog](https://aaif.io/blog/what-we-learned-putting-a2a-into-production)

**Streaming**
- A2A uses SSE for JSON-RPC and REST and gRPC server streaming. Bidirectional `SendLiveMessage` (v1.1-rc) runs over gRPC/WebSocket, or as an HTTP server stream plus separate upstream requests. — [A2A spec](https://a2a-protocol.org/latest/specification/); [PR #2153](https://github.com/a2aproject/A2A/pull/2153)
- The agentproto charter targets real-time multimodal dialogs (low-latency voice) with bindings to QUIC, WebTransport, WebRTC and MoQ. — [agentproto charter](https://www.ietf.org/ietf-ftp/charter/charter-ietf-agentproto-01.txt)

**Idempotency and exactly-once**
- A2A: Get is idempotent, Cancel is idempotent, and deleting a push config MUST be idempotent. SendMessage "MAY be idempotent", and agents may dedupe on the sender-generated `messageId`. No request-level idempotency requirement exists. — [A2A spec](https://a2a-protocol.org/latest/specification/)
- v1.1 `ifGenerationMatch` gives compare-and-set on task state to prevent lost updates between multiple clients. — [PR #1810](https://github.com/a2aproject/A2A/pull/1810)
- The OpenAI A2A executor example "after_approval" shows the hard case: "The task fails, but the warehouse has already reserved the items". The application must "reconcile uncertain outcomes". — [openai-agents-python examples/a2a](https://github.com/openai/openai-agents-python/tree/main/examples/a2a)
- Practitioners want a portable "retryable" flag on A2A errors. — [AAIF blog](https://aaif.io/blog/what-we-learned-putting-a2a-into-production)

**Versioning and extensions**
- A2A uses the `A2A-Version` major.minor header, and v0.3 is assumed when absent. Extensions are declared in the card and requested via the `A2A-Extensions` header. An extensions list page was added 9 Dec 2026. — [A2A spec](https://a2a-protocol.org/latest/specification/); [A2A commits](https://github.com/a2aproject/A2A/commits/main)
- The v0.3→v1.0 break was real: transport fields were replaced by a `supportedInterfaces` array, and .NET hosting had breaking changes. Eon stayed on v0.3. — [AAIF blog](https://aaif.io/blog/what-we-learned-putting-a2a-into-production); [MS devblog](https://devblogs.microsoft.com/agent-framework/a2a-v1-is-here-cross-platform-agent-communication-in-microsoft-agent-framework-for-net/)
- MCP has a 12-month deprecation policy, with per-request version in `_meta` (2026-07-28). — [MCP 2026-07-28 blog](https://blog.modelcontextprotocol.io/posts/2026-07-28/)

### Inferences
- Treat **every inbound agent message as untrusted data, never as authority**. Permissions and approvals must come from a channel the LLM cannot write to. Unit 42, OWASP, the IETF draft and Claude Code's design all agree on this.
- "Exactly-once" is not offered anywhere. The workable design is **at-least-once delivery + messageId/idempotency-key dedupe + generation/ETag compare-and-set + explicit reconciliation for side effects**.
- End-user identity propagation across hops is the biggest unsolved interop gap. vian should carry a delegation chain (user → agent → agent) as its own metadata now, mappable later to RFC 8693 actor claims or whatever OAuth/WIMSE settles on.

### Gaps
- I found no standard for signing A2A push notifications (JWT/JWKS) in v1.0 text.
- I found no published replay-protection guidance for A2A messages.
- I found no measured data on cross-agent prompt-injection rates in production.

---

## 4. Lightweight supervisor-to-coding-agent communication (herdr / Rex sockets, OSC 7501, Claude Code mailboxes)

### Takeaway
Coding-agent supervisors use **local, OS-permissioned channels**:
- newline-delimited JSON over a Unix socket (herdr, Claude Code's inbox socket)
- a JSON-file mailbox with file locks (Claude Code agent teams)
- terminal escape sequences for status (OSC 7501)
- typing into the agent's input when it is idle

These carry **plain text plus a tiny status state machine**, not A2A tasks. They work because they ride on unmodified CLIs, and their main safety rule is that delivered text never carries authority.

### Cited Findings
- **OSC 7501 wire format, from herdr source:**
  - Agents emit `ESC ] 7501 ; key=value:key=value ESC \`.
  - Keys: `state` (working | blocked | idle | done | error; herdr maps idle/done/error to Idle), `app` (≤32 chars, agent label), and `id` (a non-empty id is currently rejected, so only the root is addressed).
  - A payload of `?` is a status query.
  - Payloads are capped at 4096 bytes minus framing and must contain no control characters.

  — [herdr src/pane/osc.rs](https://github.com/herdrdev/herdr/blob/main/src/pane/osc.rs) (GitHub API, 2026-12-21)
- GitHub code search finds "OSC 7501" across many unrelated agent and terminal repos (e.g. `rawnly/splash-cli lib/terminal/status.go`, `mikker/fut docs/agents.md`, `nowledge-co/con-terminal`), which is evidence of grassroots adoption beyond herdr and Rex. — [GitHub code search, 2026-12-21](https://github.com/search?q=%22OSC+7501%22&type=code)
- herdr socket API (NDJSON `{id, method, params}`, `agent.wait`, `events.subscribe`, `events_lost` → `session.snapshot`) and Rex's OSC 7577 resume protocol are covered in the earlier notes. — [rex_herdr notes](../Agent%20harnesses%20and%20orchestrators/rex_herdr_and_agent_supervisors.md); [herdr socket API](https://herdr.dev/docs/socket-api/)
- **Claude Code cross-session messaging:**
  - Same-machine delivery goes over a per-session Unix socket or named pipe, "never through Anthropic servers". Cross-machine and cloud delivery is relayed via Remote Control.
  - The socket is restricted to the OS user, with an optional per-session token (`CLAUDE_CODE_MESSAGING_TOKEN`) whose first line is `{"type":"auth","token":...}`, required on Windows.
  - The receiver reads messages between tool calls, or starts a new turn when idle.
  - Plain text only, with a cap of about 1M characters.
  - Senders can subscribe with `notify_when_idle` for one notice when a session goes idle, expiring after 12 hours.

  — [Claude Code: cross-session messaging](https://code.claude.com/docs/en/cross-session-messaging)
- **Claude Code agent teams:** JSON-file inboxes plus a lock-guarded shared task list, structured protocol messages (plan approval, shutdown request), and hooks `TeammateIdle`/`TaskCreated`/`TaskCompleted` that can veto with exit code 2. — [Claude Code: agent teams](https://code.claude.com/docs/en/agent-teams)
- **The A2A project sees this gap:** its v1.1 roadmap item "A2A CLI and Coding Harness Integration" is meant to "bridge the adoption gap in coding harness tools". — [A2A roadmap](https://github.com/a2aproject/A2A/blob/main/docs/roadmap.md)

### Inferences
- The lightweight channel's design rules are consistent across herdr, Rex plugins and Claude Code:
  1. OS-user-scoped transport (Unix socket, file permissions)
  2. text-only payloads
  3. deliver only when the receiver is at rest, or between tool calls
  4. per-sender rate limits and loop throttling
  5. inbound accept/hold/refuse policy
  6. a status state machine (working/blocked/idle/done/error)
  7. idle/completion notifications instead of polling
- This is the same lifecycle as A2A's task states, reduced to a minimum: working ≈ WORKING, blocked ≈ INPUT_REQUIRED/AUTH_REQUIRED, done ≈ COMPLETED, error ≈ FAILED. A harness can map between the two directly.

### Gaps
- I found no formal published OSC 7501 specification document. The format above is from herdr's parser.
- Rex's own socket API docs were not reached (also noted as a gap in the earlier notes).

---

## 5. Recommendation: what vian should adopt internally vs at its edges

### Takeaway
Use **one internal, typed, append-only event/message model** whose shapes mirror A2A (Message/Part/Task/Artifact, contextId, generation). Run it in-process over direct calls or queues and cross-process over local sockets. At the edges:
- **A2A v1.x** (HTTP+JSON/SSE and gRPC, signed cards, AI Catalog) for external agents
- **MCP 2026-07-28 + Tasks** for tools and for exposing stateless capabilities
- **OSC 7501 + a socket API** for terminal supervisors
- **OAuth/WIMSE-style delegated credentials** at every network hop

Do not adopt SLIM, ANP or FIPA ACL as the core.

### Cited Findings (basis)
- A2A's model (Parts, Tasks, Artifacts, contextId) is stable at v1.0, and v1.1 adds generation, replay, If-Match and duplex. — [A2A spec](https://a2a-protocol.org/latest/specification/); [PR #1810](https://github.com/a2aproject/A2A/pull/1810); [PR #2153](https://github.com/a2aproject/A2A/pull/2153)
- Major frameworks now bridge to A2A (OpenAI Agents SDK Dec 2026, MS Agent Framework Apr 2026, ADK, Strands). — [OpenAI v0.28.0](https://github.com/openai/openai-agents-python/releases/tag/v0.28.0); [MS devblog](https://devblogs.microsoft.com/agent-framework/a2a-v1-is-here-cross-platform-agent-communication-in-microsoft-agent-framework-for-net/)
- The IETF is building dialog-context and identity layers to be *carried by* A2A and MCP. — [agentproto charter](https://www.ietf.org/ietf-ftp/charter/charter-ietf-agentproto-01.txt); [draft-ietf-wimse-aims](https://datatracker.ietf.org/doc/draft-ietf-wimse-aims/)
- Context sharing dominates multi-agent quality and cost. — [Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system); [Cognition](https://cognition.com/blog/dont-build-multi-agents); [LangChain](https://docs.langchain.com/oss/python/langchain/multi-agent)

### Inferences (design recommendations; synthesis, not sourced fact)

**Internal (in-process and same-host)**
1. **One envelope.** Use `Message{messageId, contextId, taskId?, role, parts[], metadata, sender, delegationChain[]}` with A2A-style `Part = text | data(JSON+schema) | raw/url + mediaType`, and `Task{id, contextId, state, generation, history, artifacts}`. State enum: submitted, working, input_required, auth_required, completed, failed, canceled, rejected. Mirroring A2A makes the edge adapter a near-identity mapping, and it also fits non-LLM models (classifier = data part in, data part out).
2. **Append-only event log per task** with a monotonic `generation`. Use it for ordering, gap detection, replay-from-generation, long-poll, and compare-and-set (A2A v1.1 semantics). Checkpoint at step boundaries (LangGraph/MS AF style) and require idempotency keys on side-effecting tools, since steps are retried at least once.
3. **Communication primitives** exposed to agents:
   - `delegate` (agent-as-tool, isolated context, returns an artifact reference)
   - `handoff` (transfer control plus a *mapped* context through an explicit context-mapper hook)
   - `post`/`subscribe` on a typed bus for observers and blackboards with reducers

   Make the context mapper mandatory and visible. That is where the quality and cost trade-offs live.
4. **Pass references, not payloads.** Large outputs go to an artifact store, and messages carry URIs (Anthropic's "lightweight references").
5. **Authority never travels in message text.** Approvals, permission grants and credentials go through a separate control channel that the LLM cannot write. Inbound messages from other agents are tagged by provenance, and the receiver applies an accept/hold/refuse policy and rate and loop limits (Claude Code model).

**Local supervisor edge**
6. Emit **OSC 7501** (`state=working|blocked|idle|done|error`, `app=vian`) from terminal-hosted agents, and optionally OSC 7577 resume tokens, so herdr and Rex light up for free. Offer an NDJSON-over-Unix-socket control API (herdr-style) restricted to the OS user plus a per-session token, with idle-gated input delivery and `events_lost` → snapshot reconciliation.

**Network edge (cross-process and cross-org)**
7. **A2A v1.x server and client adapter.**
   - Prefer the HTTP+JSON binding with SSE, plus gRPC. Send `A2A-Version`.
   - Publish JWS-signed Agent Cards and list them in `/.well-known/ai-catalog.json` (with agent-card.json as fallback).
   - Verify peer card signatures, apply SSRF guards on card, webhook and file URLs, and treat push as at-least-once with dedupe.
   - Plan for v1.1 (`generation`, `SendLiveMessage`) behind feature flags, since v1.1 is only an RC.
8. **MCP 2026-07-28** for tool access and for exposing vian's *stateless* capabilities (including non-LLM models) as tools with `outputSchema`. Support the Tasks extension for long-running calls. Use A2A, not MCP, for stateful peer agents.
9. **Identity and delegation.**
   - Give each vian agent instance a workload identity (SPIFFE/WIMSE-style) with short-lived credentials. No static API keys at network edges.
   - Obtain per-hop downscoped tokens (RFC 8693 token exchange) and never forward received tokens.
   - Keep credentials out of model context.
   - Record `delegationChain` and correlation IDs in tamper-evident audit logs.
   - Watch `draft-ietf-wimse-aims` and the agentproto dialog-ID work so vian's internal contextId can map onto the IETF dialog context when it lands.
10. **Observability.** Map A2A client and server calls to OTel GenAI A2A spans and in-process delegation to `gen_ai.invoke_agent.internal` (see the earlier notes, §3).

**Do not adopt as core:** SLIM (Cisco-centric, small community, draft status; reconsider if vian needs E2E-encrypted pub/sub through untrusted relays), ANP (decentralized DID web, small adoption), FIPA ACL (historical), custom performative vocabularies.

### Gaps
- No benchmark compares the latency or cost of A2A vs MCP vs direct in-process calls for agent-to-agent traffic.
- Whether AI Catalog reaches v1.0, and whether MCP clients adopt it, is unconfirmed.
- The OpenAI Agents SDK A2A extension is days old (Dec 2026), so its stability is unknown.
