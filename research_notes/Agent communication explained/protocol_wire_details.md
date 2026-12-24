# Agent communication protocols at the wire level: how messages actually flow (as of 21 Dec 2026)

Research date: 2026-12-21. This file adds to `../Agent communication standards/agent_communication.md`, which covers A2A and MCP versions, the AAIF roster, SLIM, ANP, agentproto, WIMSE-AIMS, security, and framework patterns. It does not repeat that material. Here the focus is on **exact wire shapes, step-by-step flows, state machines and JSON examples** that can be turned into Mermaid sequence and state diagrams.

Primary sources were read directly from the spec repositories with `gh api` on 2026-12-21:
- A2A `docs/specification.md` and `specification/a2a.proto` at tags `v1.0.1`, `v1.1.0-rc` and `v0.3.0`
- MCP `docs/specification/2026-07-28/**` and `docs/extensions/tasks/overview.mdx`

"[older]" marks pre-2026 facts. "(derived)" marks a diagram or statement I assembled from the cited rules; the spec does not state it in that form.

---

## 1. A2A wire details: Agent Card, discovery, auth, methods, Task states, Message/Part/Artifact, streaming, push, transports, full example

### Takeaway
A2A v1.0.x is one abstract operation set with three equivalent bindings: JSON-RPC 2.0, gRPC, and HTTP+JSON/REST.
- **Discovery:** a client fetches `/.well-known/agent-card.json`, picks the first interface it supports from `supportedInterfaces`, gets credentials out-of-band, and calls `SendMessage`.
- **Response:** the reply is either a direct `Message` or a `Task`.
- **Task lifecycle:** a Task moves `SUBMITTED → WORKING`, then pauses in one of two *interrupted* states (`INPUT_REQUIRED`, `AUTH_REQUIRED`) or ends in one of four *terminal* states (`COMPLETED`, `FAILED`, `CANCELED`, `REJECTED`). Terminal tasks accept no more messages.
- **Updates:** they arrive by polling (`GetTask`), SSE/gRPC streaming (`SendStreamingMessage`, `SubscribeToTask`), or at-least-once webhooks.
- **v1.0 vs v0.3:** v1.0 renamed everything. v0.3's `message/send`, `"kind":"text"` and `"input-required"` became `SendMessage`, a oneof `Part`, and `TASK_STATE_INPUT_REQUIRED`.
- **v1.1-rc:** adds `generation`, a `timeline` that replaces `history`, and `SendLiveMessage`.

### Cited Findings

**Versions to cite** (GitHub API, 2026-12-21)
- Latest stable is **v1.0.1 (28 May 2026)**, and v1.0.0 was 12 Mar 2026. There is no v1.1.0 final release yet, only the `v1.1.0-rc` tag. — [a2aproject/A2A releases](https://github.com/a2aproject/A2A/releases)

**Discovery**
- "A2A Servers **MUST** make an Agent Card available." Clients find cards by three routes:
  - the well-known URI `https://{server_domain}/.well-known/agent-card.json`
  - registries or catalogs
  - direct configuration

  — [A2A spec v1.0.1 §8.1–8.2](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- Client protocol selection: parse `supportedInterfaces`, "select the first supported transport", prefer earlier entries, use that entry's URL, and set the `tenant` field in every request to exactly the value declared in that entry. — [A2A spec v1.0.1 §8.3](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- v1.1-rc prefers AI Catalog (`/.well-known/ai-catalog.json`) for multi-agent and multi-tenant domains (see earlier notes). — [PR #2240](https://github.com/a2aproject/A2A/pull/2240)
- The v0.3 well-known path was also `/.well-known/agent-card.json` [older]. — [A2A spec v0.3.0](https://github.com/a2aproject/A2A/blob/v0.3.0/docs/specification.md)

**Agent Card fields (proto, v1.0.1)**
- Required: `name`, `description`, `supportedInterfaces[]`, `version`, `capabilities`, `defaultInputModes[]`, `defaultOutputModes[]`, `skills[]`.
- Optional: `provider`, `documentationUrl`, `securitySchemes` (map), `securityRequirements[]`, `signatures[]`, `iconUrl`.

  — [a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto)
- Sub-objects:
  - `AgentInterface{url, protocolBinding ("JSONRPC" | "GRPC" | "HTTP+JSON"), tenant, protocolVersion}`
  - `AgentCapabilities{streaming, pushNotifications, extensions[], extendedAgentCard}`
  - Skills carry `id, name, description, tags, examples, inputModes, outputModes`

  — [a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto); [spec §8.5 sample card](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- Sample card excerpt (verbatim from spec §8.5, trimmed):
  ```json
  {
    "name": "GeoSpatial Route Planner Agent",
    "supportedInterfaces": [
      {"url": "https://georoute-agent.example.com/a2a/v1", "protocolBinding": "JSONRPC", "protocolVersion": "1.0"},
      {"url": "https://georoute-agent.example.com/a2a/grpc", "protocolBinding": "GRPC", "protocolVersion": "1.0"},
      {"url": "https://georoute-agent.example.com/a2a/json", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"}
    ],
    "provider": {"organization": "Example Geo Services Inc.", "url": "https://www.examplegeoservices.com"},
    "version": "1.2.0",
    "capabilities": {"streaming": true, "pushNotifications": true, "extendedAgentCard": true},
    "securitySchemes": {"google": {"openIdConnectSecurityScheme": {"openIdConnectUrl": "https://accounts.google.com/.well-known/openid-configuration"}}},
    "security": [{"google": ["openid", "profile", "email"]}],
    "defaultInputModes": ["application/json", "text/plain"],
    "defaultOutputModes": ["application/json", "image/png"],
    "skills": [{"id": "route-optimizer-traffic", "name": "Traffic-Aware Route Optimizer", "tags": ["maps","routing"], "examples": ["Plan a route from ... avoiding tolls."]}],
    "signatures": [{"protected": "eyJhbGciOiJFUzI1NiIs...", "signature": "QFdkNLNsz..."}]
  }
  ```
  — [A2A spec v1.0.1 §8.5](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- **Inconsistency in the spec:** the sample card uses `"security"`, but the proto field is `security_requirements` (JSON `securityRequirements`). Implementers should follow the proto. — [a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto) vs [spec §8.5](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- **Authenticated extended card:** `GetExtendedAgentCard` (REST `GET /extendedAgentCard`) returns a richer card once the client has authenticated. Errors with `ExtendedAgentCardNotConfiguredError` (-32007) if not configured. Spec §6.9 walks through it: fetch the public card, run OAuth out-of-band, fetch the extended card. — [A2A spec v1.0.1 §3.1.11, §5.4, §6.9](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

**Auth schemes**
- `SecurityScheme` variants: APIKey, HTTPAuth (e.g. Bearer/Basic), OAuth2 (flows AuthorizationCode, ClientCredentials, DeviceCode), OpenIdConnect, MutualTls.
- Credentials are obtained out-of-band and sent in HTTP headers (e.g. `Authorization: Bearer ...`) on every request. Signed cards use JWS over JCS-canonicalized JSON (details in earlier notes).

  — [A2A spec v1.0.1 §4.5, §7, §8.4](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

**Method names, three bindings (v1.0.1 §5.3, verbatim mapping)**

| Function | JSON-RPC method | REST endpoint |
|---|---|---|
| Send message | `SendMessage` | `POST /message:send` |
| Send streaming message | `SendStreamingMessage` | `POST /message:stream` |
| Get task | `GetTask` | `GET /tasks/{id}` |
| List tasks | `ListTasks` | `GET /tasks` |
| Cancel task | `CancelTask` | `POST /tasks/{id}:cancel` |
| Subscribe to task | `SubscribeToTask` | `POST /tasks/{id}:subscribe` (GET in v1.1-rc) |
| Push config CRUD | `Create/Get/List/DeleteTaskPushNotificationConfig` | `POST/GET/GET/DELETE /tasks/{id}/pushNotificationConfigs[/{configId}]` |
| Extended card | `GetExtendedAgentCard` | `GET /extendedAgentCard` |

  The gRPC method names are identical to the JSON-RPC names. — [A2A spec v1.0.1 §5.3](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md); [a2a.proto v1.1.0-rc HTTP annotations](https://github.com/a2aproject/A2A/blob/v1.1.0-rc/specification/a2a.proto)
- **v0.3 names [older]**, which still appear in many blogs and SDK versions: `message/send`, `message/stream`, `tasks/get`, `tasks/list`, `tasks/cancel`, `tasks/resubscribe`, `tasks/pushNotificationConfig/{set,get,list,delete}`. Objects carried a `"kind"` discriminator (`"kind":"text"`, `"kind":"task"`), and states were lowercase-hyphenated (`"input-required"`). — [A2A spec v0.3.0](https://github.com/a2aproject/A2A/blob/v0.3.0/docs/specification.md)
- **JSON conventions in v1.0:** field names are camelCase, and enums serialize as proto names in SCREAMING_SNAKE_CASE (`"TASK_STATE_INPUT_REQUIRED"`, `"ROLE_USER"`) per ProtoJSON (ADR-001). — [A2A spec v1.0.1 §5.5](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- **Headers ("service parameters"):** `A2A-Version` (e.g. `1.0`; empty means 0.3) and `A2A-Extensions` (comma-separated URIs). Media type is `application/a2a+json`. — [A2A spec v1.0.1 §9.2, §6.1](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

**Error codes (JSON-RPC / gRPC / HTTP)**

| Error | JSON-RPC | gRPC | HTTP |
|---|---|---|---|
| `TaskNotFoundError` | -32001 | NOT_FOUND | 404 |
| `TaskNotCancelableError` | -32002 | — | 400 |
| `PushNotificationNotSupportedError` | -32003 | — | — |
| `UnsupportedOperationError` | -32004 | — | — |
| `ContentTypeNotSupportedError` | -32005 | — | — |
| `InvalidAgentResponseError` | -32006 | — | 500 |
| `ExtendedAgentCardNotConfiguredError` | -32007 | — | — |
| `ExtensionSupportRequiredError` | -32008 | — | — |
| `VersionNotSupportedError` | -32009 | — | — |

  "—" means the cell was not extracted. — [A2A spec v1.0.1 §5.4](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

**Data model (proto v1.0.1)**
- `Task{id (req), contextId, status (req), artifacts[], history[] (Message), metadata}`
- `TaskStatus{state (req), message, timestamp}`
- `Message{messageId (req), contextId, taskId, role (req: ROLE_USER | ROLE_AGENT), parts[] (req), metadata, extensions[], referenceTaskIds[]}`
- **`Part` is a oneof** `text | raw (bytes) | url | data (any JSON value)`, plus `metadata, filename, mediaType`. This replaces v0.3's TextPart/FilePart/DataPart with `kind`.
- `Artifact{artifactId (req), name, description, parts[] (req), metadata, extensions[]}`

  — [a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto)
- Streaming event types:
  - `TaskStatusUpdateEvent{taskId, contextId, status, metadata}`
  - `TaskArtifactUpdateEvent{taskId, contextId, artifact, append, lastChunk, metadata}`. `append` and `lastChunk` allow chunked artifact streaming.
  - `StreamResponse` is a oneof: `task | message | statusUpdate | artifactUpdate`

  — [a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto)
- **v1.1.0-rc proto changes:**
  - new RPC `SendLiveMessage(stream StreamRequest) returns (stream StreamResponse)` at REST `POST /message:live`
  - new messages `TimelineEntry`, `TaskMessageUpdateEvent`, `StreamRequest`, `StreamError`
  - `Task.history` marked `deprecated = true` and replaced by `timeline` (field 8)
  - new `Task.generation` (int64, field 7)
  - the TaskState enum is unchanged

  — [a2a.proto v1.1.0-rc](https://github.com/a2aproject/A2A/blob/v1.1.0-rc/specification/a2a.proto)

**Task states**
- The enum in v1.0.1, unchanged in v1.1-rc:

  | Value | Name |
  |---|---|
  | 0 | `TASK_STATE_UNSPECIFIED` |
  | 1 | `SUBMITTED` |
  | 2 | `WORKING` |
  | 3 | `COMPLETED` |
  | 4 | `FAILED` |
  | 5 | `CANCELED` |
  | 6 | `INPUT_REQUIRED` |
  | 7 | `REJECTED` |
  | 8 | `AUTH_REQUIRED` |

  v0.3 also had `unknown` [older]. — [a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto)
- **Terminal states:** COMPLETED, FAILED, CANCELED, REJECTED. "Messages sent to Tasks that are in a terminal state ... cannot accept further messages" (`UnsupportedOperationError`). — [A2A spec v1.0.1 §3.1.1](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- **Interrupted states:** INPUT_REQUIRED and AUTH_REQUIRED. A blocking `SendMessage` (default, `returnImmediately` false) "MUST wait until the task reaches a terminal state ... or an interrupted state". With `returnImmediately: true` it returns right after task creation. — [A2A spec v1.0.1 §3.2.2](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- **Resuming:** the client sends a new message with the same `taskId` (and `contextId`). The agent "MUST infer contextId from the task if only taskId is provided" and MUST reject mismatched contextId/taskId. Task IDs are always server-generated, so clients cannot create tasks with their own IDs. — [A2A spec v1.0.1 §3.4](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- **AUTH_REQUIRED flow:**
  1. The agent moves the task to AUTH_REQUIRED with a status message explaining what is needed.
  2. It receives the credential **out-of-band** and "MAY immediately continue Task processing ... without a requirement that clients send a follow-up message".
  3. The client should keep a stream open, subscribe, register a webhook, or poll, so it does not miss the resume.

  A client that is itself an agent can propagate AUTH_REQUIRED up a chain of tasks. — [A2A spec v1.0.1 §7.6](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- **Cancel:** `CancelTask` on a terminal task returns `TaskNotCancelableError` (-32002). — [A2A spec v1.0.1 §3.3.2, §5.4](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

**Streaming (SSE)**
- If the agent returns a Task, the stream "MUST begin with the Task object, followed by zero or more TaskStatusUpdateEvent or TaskArtifactUpdateEvent objects", and it "MUST close when the task reaches a terminal state". — [A2A spec v1.0.1 §3.1.2](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- `SubscribeToTask` "MUST return a Task object as the first event", which avoids a gap between GetTask and subscribe. It errors on terminal tasks. Multiple concurrent streams per task are allowed and all receive the same events in the same order. Closing one stream does not affect the task. — [A2A spec v1.0.1 §3.1.6, §3.5.2](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- Wire examples:
  - REST SSE frames are bare `StreamResponse` objects, e.g. `data: {"statusUpdate": {"taskId": "task-uuid", "status": {"state": "TASK_STATE_COMPLETED"}}}`.
  - JSON-RPC SSE frames wrap each one: `data: {"jsonrpc":"2.0","id":1,"result":{ /* StreamResponse */ }}`.

  — [A2A spec v1.0.1 §6.2, §9.4.2](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

**Push notifications (webhooks)**
- Config fields: `TaskPushNotificationConfig{tenant, id, taskId, url (req), token, authentication}`. It can be passed inline in `SendMessage.configuration.taskPushNotificationConfig` or created later via CRUD. — [a2a.proto v1.0.1](https://github.com/a2aproject/A2A/blob/v1.0.1/specification/a2a.proto); [spec §6.6](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- Delivery:
  - The agent POSTs a `StreamResponse` (one of task / message / statusUpdate / artifactUpdate) to the webhook with `Authorization: {scheme} {credentials}`.
  - The client must return 2xx, process idempotently, and validate the taskId.
  - The agent "MUST attempt delivery at least once", MAY retry with exponential backoff, and SHOULD use a 10–30 s timeout.
  - Webhooks always use plain HTTP+JSON whatever binding the agent uses.

  — [A2A spec v1.0.1 §4.3.3, §3.5.1](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)
- Verbatim webhook example:
  ```http
  POST /webhook/a2a-notifications HTTP/1.1
  Host: client.example.com
  Authorization: Bearer secure-client-token-for-task-aaa
  Content-Type: application/a2a+json

  {"statusUpdate": {"taskId": "43667960-...", "contextId": "c295ea44-...",
    "status": {"state": "TASK_STATE_COMPLETED", "timestamp": "2024-03-15T18:30:00Z"}}}
  ```
  — [A2A spec v1.0.1 §6.6](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

**Full example exchange with an input-required pause (HTTP+JSON binding, verbatim from spec §6.3 with headers)**
```http
POST /message:send HTTP/1.1
Host: agent.example.com
Content-Type: application/a2a+json
Authorization: Bearer token

{"message": {"role": "ROLE_USER", "parts": [{"text": "Book me a flight"}], "messageId": "msg-1"}}
```
```http
HTTP/1.1 200 OK
Content-Type: application/a2a+json

{"task": {"id": "task-uuid",
  "status": {"state": "TASK_STATE_INPUT_REQUIRED",
    "message": {"role": "ROLE_AGENT", "parts": [{"text": "I need more details. Where would you like to fly from and to?"}]}}}}
```
```http
POST /message:send HTTP/1.1
...
{"message": {"taskId": "task-uuid", "role": "ROLE_USER", "parts": [{"text": "From San Francisco to New York"}], "messageId": "msg-2"}}
```
The spec's final response (not shown in §6.3) would be a Task in `TASK_STATE_COMPLETED` with `artifacts[]`, as in the §6.1 example: `{"task":{"id":"task-uuid","contextId":"context-uuid","status":{"state":"TASK_STATE_COMPLETED"},"artifacts":[{"artifactId":"artifact-uuid","name":"Weather Report","parts":[{"text":"..."}]}]}}`. — [A2A spec v1.0.1 §6.1, §6.3](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

The equivalent JSON-RPC envelope is `{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{...},"configuration":{...}}}`. The result contains either `"task"` or `"message"`. — [A2A spec v1.0.1 §9.4.1](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

### Inferences
- **A2A Task state diagram (derived from §3.1.1, §3.2.2, §3.4, §7.6):**
  ```mermaid
  stateDiagram-v2
    [*] --> SUBMITTED: SendMessage creates Task
    SUBMITTED --> WORKING
    SUBMITTED --> REJECTED: agent refuses
    WORKING --> INPUT_REQUIRED: agent needs info
    WORKING --> AUTH_REQUIRED: agent needs credential/approval
    INPUT_REQUIRED --> WORKING: client SendMessage(taskId)
    AUTH_REQUIRED --> WORKING: credential arrives out-of-band (or client message)
    WORKING --> COMPLETED
    WORKING --> FAILED
    WORKING --> CANCELED: CancelTask
    INPUT_REQUIRED --> CANCELED: CancelTask
    COMPLETED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
    REJECTED --> [*]
  ```
  The spec does not publish an explicit transition table. Whether e.g. SUBMITTED→FAILED or AUTH_REQUIRED→CANCELED are allowed is implementation-defined. Draw these as "typical" transitions.
- **A2A sequence for the explainer (derived):** Client → GET `/.well-known/agent-card.json` → pick interface → OAuth out-of-band → `SendStreamingMessage` → SSE: `task(SUBMITTED/WORKING)` → `artifactUpdate` chunks → `statusUpdate(INPUT_REQUIRED)` and the stream closes because the task is interrupted. *Uncertain:* the spec says streams close on terminal states. Whether a stream stays open on interrupted states is not stated in the extracted text. Then client `SendMessage(taskId, answer)` → `statusUpdate(COMPLETED)`.
- The simplest mental model for readers: **Message = one turn; Task = a durable job with a state machine; Artifact = the job's output; contextId = the conversation folder holding many tasks.**
- When explaining, warn readers that most 2025 tutorials show v0.3 shapes (`message/send`, `kind`, lowercase states) that v1.0 servers will reject unless `A2A-Version` is absent or 0.3 and the server supports 0.3.

### Gaps
- I did not extract the gRPC status mappings for every error, or the full `SendMessageConfiguration.historyLength` semantics.
- No normative transition table for TaskState exists in v1.0.1. PR #2270 (v1.1-rc) "clarified terminal vs interrupted semantics", but I did not read its final text.
- Whether a stream stays open across INPUT_REQUIRED in v1.0.1 was not confirmed. v1.1's `SendLiveMessage` is designed for that duplex case.

---

## 2. MCP wire details (spec 2026-07-28, with 2025-11-25 contrast): lifecycle, capabilities, tools/resources/prompts, MRTR, elicitation, sampling, roots, Tasks, structured output, transports, statelessness, OAuth

### Takeaway
MCP **2026-07-28** (final, released 28 Jul 2026, still the latest as of 21 Dec 2026) is a **stateless request/response protocol**.
- **No handshake:** there is no `initialize` and no `Mcp-Session-Id`. Every request carries version, client identity and capabilities in `params._meta`.
- **Discovery:** an optional `server/discover` returns server capabilities.
- **Server-to-client requests:** sampling, elicitation and roots are no longer pushed by the server. The server returns `resultType:"input_required"` with `inputRequests`, and the client **retries the original call** with `inputResponses` plus an opaque `requestState` (MRTR).
- **Long jobs:** the `io.modelcontextprotocol/tasks` extension returns a `taskId` to poll.
- **HTTP transport:** each message is a POST with `MCP-Protocol-Version`, `Mcp-Method` and `Mcp-Name` headers. The response is JSON or a per-request SSE stream, and closing that stream cancels the request.
- **Auth:** OAuth 2.1 with Protected Resource Metadata, PKCE, resource indicators, RFC 9207 `iss` checks, and Client ID Metadata Documents (DCR deprecated).
- **Deprecated:** Roots, Sampling and Logging.

### Cited Findings

**Version status**
- Releases: 2025-11-25 [older], 2026-07-28-RC (29 May 2026), **2026-07-28** (28 Jul 2026). There is no newer dated revision as of 2026-12-21. Only `draft` exists in the repo. — [MCP spec releases](https://github.com/modelcontextprotocol/modelcontextprotocol/releases); [spec tree](https://github.com/modelcontextprotocol/modelcontextprotocol/tree/main/docs/specification)
- Ecosystem size (lead maintainers' launch post): "close to half-a-billion downloads a month" across Tier 1 SDKs, with TypeScript and Python each over 1 billion total downloads. The TypeScript, Python, Go and C# SDKs were updated for 2026-07-28. — [MCP blog, 28 Jul 2026](https://blog.modelcontextprotocol.io/posts/2026-07-28/)

**Old lifecycle (2025-11-25 and earlier) [older], for contrast diagrams**
- The client sends `initialize` with `protocolVersion`, `capabilities` (e.g. `roots.listChanged`, `sampling`, `elicitation.form/url`, `tasks`) and `clientInfo`. The server replies with `protocolVersion`, its `capabilities` (`logging`, `prompts.listChanged`, `resources.subscribe/listChanged`, `tools.listChanged`, `tasks`) and `serverInfo`. The client then sends `notifications/initialized`. The HTTP session was bound with `Mcp-Session-Id`. — [MCP 2025-11-25 lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)

**New (2026-07-28) "lifecycle" = per-request metadata plus optional discover**
- From the changelog:
  - `initialize`/`notifications/initialized` are removed (SEP-2575).
  - Every request carries `_meta` `io.modelcontextprotocol/protocolVersion` and `io.modelcontextprotocol/clientCapabilities`, and SHOULD carry `io.modelcontextprotocol/clientInfo`. Results SHOULD carry `io.modelcontextprotocol/serverInfo`.
  - A mismatch returns `UnsupportedProtocolVersionError` (-32022).
  - Protocol-level sessions and `Mcp-Session-Id` are removed (SEP-2567).

  — [MCP 2026-07-28 changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- `server/discover` request and response (verbatim, trimmed):
  ```json
  {"jsonrpc":"2.0","id":"discover-1","method":"server/discover",
   "params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28",
     "io.modelcontextprotocol/clientInfo":{"name":"ExampleClient","version":"1.0.0"},
     "io.modelcontextprotocol/clientCapabilities":{}}}}
  ```
  ```json
  {"jsonrpc":"2.0","id":"discover-1","result":{"resultType":"complete",
    "supportedVersions":["2026-07-28"],"capabilities":{"tools":{},"resources":{}},
    "_meta":{"io.modelcontextprotocol/serverInfo":{"name":"ExampleServer","version":"1.0.0"}},
    "instructions":"This server provides weather and resource utilities.",
    "ttlMs":3600000,"cacheScope":"public"}}
  ```
  Servers MUST implement it. Clients MAY skip it. `serverInfo` is self-reported and "SHOULD NOT" be used for security decisions. — [MCP server/discover](https://modelcontextprotocol.io/specification/2026-07-28/server/discover)
- Backward compatibility:
  - On stdio a dual-era client "SHOULD send server/discover first" and falls back to `initialize` on any non-modern error.
  - On HTTP it inspects a 400 body before falling back.
  - A legacy client talking to a modern-only server fails, because "Legacy clients have no fall-forward mechanism".

  — [MCP versioning](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning)
- Removed: `ping`, `logging/setLevel` (now per-request `io.modelcontextprotocol/logLevel`), `notifications/roots/list_changed`, `resources/subscribe` and the HTTP GET stream (replaced by `subscriptions/listen`), and SSE resumability via `Last-Event-ID`. A broken stream means the client "MUST re-issue it as a new request with a new request ID". — [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Every result has a required `resultType`: `"complete"`, `"input_required"`, or `"task"` with the Tasks extension. — [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog); [Tasks](https://modelcontextprotocol.io/extensions/tasks/overview)

**Tools: full example**
- `tools/list` returns `tools[]` with `name, title, description, icons, inputSchema (JSON Schema 2020-12 default), outputSchema?, annotations?`, plus `nextCursor`, `ttlMs: 300000` and `cacheScope: "public"`. Tool annotations "MUST" be treated as untrusted unless the server is trusted. — [MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- Full HTTP `tools/call` (verbatim from the transport page):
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
  — [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
- Result with structured output: `{"resultType":"complete","content":[{"type":"text","text":"{\"temperature\": 22.5, ...}"}],"structuredContent":{"temperature":22.5,"conditions":"Partly cloudy","humidity":65}}`. Clients SHOULD validate `structuredContent` against `outputSchema`. In 2026-07-28, `structuredContent` may be any JSON value and schemas may use any 2020-12 keywords (SEP-2106). — [MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools); [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Content types: text, image, audio, resource links, embedded resources. — [MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- **Two error channels:**
  1. Protocol errors are JSON-RPC errors, e.g. `{"code":-32602,"message":"Unknown tool: invalid_tool_name"}`.
  2. Tool execution errors are a normal result with `isError: true` and explanatory text, which clients SHOULD feed back to the model "to enable self-correction".

  — [MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- **State without sessions:** the server mints a handle, e.g. `create_basket` → `structuredContent: {"basket_id":"bsk_a1b2c3"}`, and the model passes it back as an argument. "a handle is a name, not a capability", so authorization is checked on every call. — [MCP tools: Stateful Tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)

**MRTR: how elicitation, sampling and roots work now**
- Flow:
  1. The client calls a method (`tools/call`, `resources/read` or `prompts/get`; only these three).
  2. The server returns `{"resultType":"input_required","inputRequests":{key: {method, params}}, "requestState":"<opaque>"}`.
  3. The client fulfils each request and **retries the original call with a new JSON-RPC id**, adding `inputResponses` (same keys) and echoing `requestState` exactly.

  The server may ask again. — [MCP MRTR](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr)
- Verbatim retry example:
  ```json
  {"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_weather",
    "arguments":{"location":"New York"},
    "inputResponses":{"github_login":{"action":"accept","content":{"name":"octocat"}}},
    "requestState":"eyJsb2NhdGlvbiI6Ik5ldyBZb3JrIn0..."}}
  ```
  — [MCP tools](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)
- Security rules:
  - `requestState` is "attacker-controlled input". If it affects authorization or business logic, servers MUST integrity-protect it (HMAC/AEAD).
  - It SHOULD bind the principal, a short TTL and a request digest.
  - Single-use must be enforced server-side.
  - Servers MUST NOT send input requests the client did not declare capability for.

  — [MCP MRTR](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/mrtr)
- **Elicitation:**
  - `elicitation/create` comes in `mode: "form"` (with a `requestedSchema`) or `mode: "url"` (out-of-band web flow).
  - Responses use `action: "accept" | "decline" | "cancel"`.
  - 2026-07-28 removed `notifications/elicitation/complete` and `elicitationId`. Servers correlate through `requestState` instead.

  — [MCP elicitation](https://modelcontextprotocol.io/specification/2026-07-28/client/elicitation); [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- **Sampling** (`sampling/createMessage`, with `messages`, `systemPrompt`, `maxTokens` and `modelPreferences` hints and priorities) and **Roots** (`roots/list`) still work inside MRTR, but are **Deprecated** (SEP-2577). The suggested replacements are calling LLM provider APIs directly instead of Sampling, and passing paths as tool parameters or config instead of Roots. **Logging** is also deprecated in favour of stderr or OpenTelemetry. The minimum deprecation window is 12 months. — [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog); [sampling](https://modelcontextprotocol.io/specification/2026-07-28/client/sampling)

**Resources and prompts**
- `resources/list`, `resources/read`, `resources/templates/list`, `prompts/list` and `prompts/get` all carry `ttlMs` and `cacheScope` (CacheableResult). The resource-not-found code changed from -32002 to -32602. — [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Change notifications (`notifications/tools/list_changed`, `notifications/resources/updated`, and so on) only flow on a `subscriptions/listen` long-lived stream, which the client opens with an explicit filter. The server acknowledges with `notifications/subscriptions/acknowledged` and tags each notification with `io.modelcontextprotocol/subscriptionId`. — [MCP subscriptions](https://modelcontextprotocol.io/specification/2026-07-28/basic/patterns/subscriptions); [Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)

**Tasks extension `io.modelcontextprotocol/tasks` (SEP-2663)**
- Flow:
  1. The client declares `_meta["io.modelcontextprotocol/clientCapabilities"].extensions["io.modelcontextprotocol/tasks"] = {}`, and the server advertises the same in `server/discover`.
  2. On a supported request the server may return `resultType:"task"` with `taskId`, status, `ttlMs` and `pollIntervalMs`. The task is "durably created before the response is sent".
  3. The client polls `tasks/get`.
  4. On `input_required`, the poll response includes `inputRequests`, and the client answers through `tasks/update` (an empty-result ack).
  5. On `completed`, `result` equals what the synchronous call would have returned. On `failed`, the `error` field carries the JSON-RPC error.
  6. `tasks/cancel` is cooperative.
  7. `notifications/tasks` can be pushed over `subscriptions/listen`.

  Statuses: `working`, `input_required`, `completed`, `failed`, `cancelled`, with the last three terminal. — [MCP Tasks](https://modelcontextprotocol.io/extensions/tasks/overview)
- Compared with 2025-11-25 [older]: the blocking `tasks/result` and `tasks/list` were removed, and servers can return task handles unsolicited without a per-request opt-in. — [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)

**Transports**
- **stdio:**
  - Newline-delimited JSON-RPC on stdin/stdout, one shared channel.
  - The server writes responses, request-scoped notifications, and subscription notifications. It "MUST NOT write JSON-RPC requests to stdout".
  - Cancellation uses `notifications/cancelled`, which is valid only on stdio.
  - Shutdown: the client closes stdin, waits, then SIGTERM, then SIGKILL.
  - Auth: stdio servers "SHOULD NOT" use the OAuth spec and instead read credentials from the environment.

  — [MCP stdio](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio); [authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- **Streamable HTTP:**
  - Every client message is a new POST with `Accept: application/json, text/event-stream`.
  - The server answers with a single JSON object or an SSE stream scoped to that request, carrying progress and log notifications and then the final response.
  - Notifications are answered with 202.
  - Servers "MUST NOT send independent JSON-RPC requests" on the stream.
  - Closing the SSE stream "MUST be treated ... as cancellation".
  - Servers MUST validate `Origin` (DNS-rebinding defence, 403 if invalid) and SHOULD bind to 127.0.0.1 when local.
  - Required headers are `MCP-Protocol-Version` (must match `_meta`, otherwise 400 `HeaderMismatch` -32020), `Mcp-Method`, and `Mcp-Name` for tools/call, resources/read and prompts/get.
  - An unknown method returns 404 with -32601.
  - `X-Accel-Buffering: no` and `:` keep-alive comments are recommended.
  - The HTTP+SSE transport from 2024-11-05 is Deprecated.

  — [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http); [changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)
- Rationale from the maintainers: "any request can land on any instance behind a plain round-robin load balancer", and gateways and WAFs "can route and meter on those headers instead of parsing JSON bodies". — [MCP blog, 28 Jul 2026](https://blog.modelcontextprotocol.io/posts/2026-07-28/)
- Trace context: `_meta` keys `traceparent`, `tracestate` and `baggage` are documented (SEP-414). — [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)

**Authorization (HTTP)**
- Roles: the MCP server is an OAuth 2.1 resource server, the MCP client is the OAuth client, and the AS is separate or co-hosted. The spec is built on:
  - OAuth 2.1 (draft-13)
  - RFC 6750, RFC 8414, RFC 8707 (resource indicators), RFC 9728 (Protected Resource Metadata, a MUST for servers), RFC 9207 (iss)
  - CIMD (draft-ietf-oauth-client-id-metadata-document)
  - OIDC Discovery
  - RFC 7591 DCR (now deprecated)

  — [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Step-by-step flow (the spec's own Mermaid):
  1. The client sends a request without a token. The server replies `401` with `WWW-Authenticate: Bearer resource_metadata="https://mcp.example.com/.well-known/oauth-protected-resource", scope="files:read"`.
  2. The client fetches the PRM, chooses an AS, and fetches the AS metadata (RFC 8414 or OIDC).
  3. Registration happens via CIMD (an HTTPS URL as `client_id`, which the AS fetches), DCR, or pre-registration.
  4. PKCE, plus the `resource` parameter, plus scope selection (the challenge scope first, then `scopes_supported`).
  5. Browser authorization. The redirect carries `code` and `iss`, and the client validates `iss`.
  6. Token request with `code_verifier` and `resource`, returning an access token (plus refresh).
  7. MCP requests carry `Authorization: Bearer`.

  Runtime `insufficient_scope` triggers a step-up re-authorization. — [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- Credentials are bound to the issuer: clients MUST key them by issuer and re-register if the AS changes (SEP-2352). Enterprise Managed Authorization (EMA) and MCP Apps are separate extensions. — [MCP changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog); [MCP blog](https://blog.modelcontextprotocol.io/posts/2026-07-28/)

### Inferences
- **MCP tool-call sequence with MRTR (derived; the spec draws a near-identical diagram):**
  ```mermaid
  sequenceDiagram
    participant H as Host/Agent (MCP client)
    participant S as MCP server
    participant U as User
    H->>S: POST tools/call id=1 (_meta: version, caps)
    S-->>H: result resultType=input_required (elicitation/create, requestState)
    H->>U: show form
    U-->>H: accept {name}
    H->>S: POST tools/call id=2 (+inputResponses, requestState)
    S-->>H: result resultType=complete (content, structuredContent)
  ```
- **MCP Task state diagram (derived):** `[*] → working`; `working ⇄ input_required` (via `tasks/update`); `working → completed | failed | cancelled`; terminal states are final. Note the spelling: MCP uses `cancelled` (UK), A2A uses `CANCELED`.
- For explainer readers, the 2026 change is easiest to explain as **"MCP became like plain HTTP APIs: every request stands alone; the server asks questions by answering 'I need X, call me again with X'."** This is the opposite direction from A2A, which keeps rich server-side task state.
- Most docs, blogs and SDK examples written before mid-2026 show `initialize`, `Mcp-Session-Id` and server-initiated `sampling/createMessage`. These are now legacy-era behaviour.

### Gaps
- I did not extract `resources/read` or `prompts/get` JSON bodies verbatim. They follow the same `_meta` and `resultType` pattern.
- Exact `tasks/get` response JSON (field names beyond `taskId`, `status`, `ttlMs`, `pollIntervalMs`, `result`, `error`, `inputRequests`) was not extracted from SEP-2663.
- How widely clients have moved to 2026-07-28 vs legacy (adoption of the stateless era) is not measured anywhere I found.

---

## 3. Other protocols: are they alive? Comparison table

### Takeaway
Beyond A2A and MCP, the live protocols are complementary layers, not rivals:
- **AG-UI:** agent to front-end event stream. Very active, 23.5k stars, daily releases.
- **Agent payments:** x402 (LF x402 Foundation, HTTP 402) and AP2 (Google, an A2A/MCP extension, v0.2.0).
- **Model-API interop:** OpenAI's Open Responses (AAIF).
- **Agent hosting/runtime API:** LangChain's Agent Protocol (runs, threads, store). Its streaming sub-protocol is deprecated.

Dead or merged: IBM/BeeAI ACP (archived Aug 2025, merged into A2A) and Agora (dormant since early 2025). NLWeb's repo has been quiet since Aug 2026. ANP and SLIM are alive but small (earlier notes).

### Cited Findings
- **IBM/BeeAI ACP:** the repo `i-am-bee/acp` is **archived**. Last release v1.0.3 on 21 Aug 2025, last push 25 Aug 2025 [older]. This is consistent with the Aug 2025 merge into A2A described in the earlier notes. — [GitHub API, 2026-12-21](https://github.com/i-am-bee/acp)
- **Name clash:** "ACP" now also means OpenAI and Stripe's **Agentic Commerce Protocol**, "an interaction model and open standard for connecting buyers, their AI agents, and businesses to complete purchases". The repo has 1,621 stars, last pushed 18 Jul 2026. — [agentic-commerce-protocol repo](https://github.com/agentic-commerce-protocol/agentic-commerce-protocol)
- **AG-UI (Agent-User Interaction Protocol):**
  - Event types are grouped into Lifecycle (RunStarted, RunFinished, RunError, StepStarted, StepFinished), Text message (Start/Content/End/Chunk), Tool call (Start/Args/End/Result/Chunk), State (StateSnapshot, StateDelta, MessagesSnapshot), Activity, Raw/Custom, Reasoning (Start, Message*, End, EncryptedValue) and Subagent (Started/Finished/Error). THINKING_* events are deprecated.
  - Base fields are `type, timestamp, rawEvent, metadata`, with an optional `subagentRunId`.
  - A run MUST start with RunStarted and end with exactly one RunFinished or RunError.
  - Human-in-the-loop: `RunFinished.outcome.type = "interrupt"` with `interrupts[]`. The client resumes with a new run whose `RunAgentInput.resume[]` addresses every open interrupt.

  — [AG-UI events](https://docs.ag-ui.com/concepts/events)
- AG-UI positions itself as "Agent ↔ User Interaction" next to MCP (agent ↔ tools) and A2A (agent ↔ agent). It "builds on top of ... HTTP, WebSockets". It was "born from CopilotKit's initial partnership with LangChain and CrewAI". Listed integrations include Microsoft Agent Framework, Google ADK, AWS Strands and Bedrock AgentCore, Mastra, Pydantic AI, LlamaIndex, AG2, and community adapters for the Claude Agent SDK and OpenAI Agents SDK. — [AG-UI introduction](https://docs.ag-ui.com/introduction)
- AG-UI repo (GitHub API, 2026-12-21): 23,527 stars, releases on 18 and 20 Dec 2026. — [ag-ui-protocol/ag-ui](https://github.com/ag-ui-protocol/ag-ui)
- **LangChain Agent Protocol:**
  - A "framework-agnostic" API for serving agents. **Runs** (`POST /runs/wait`, `/runs/stream`, background `POST /runs`), **Threads** (`POST /threads`, history, copy, patch), **Store** (`PUT /store/items`, search, namespaces), **Agents** (search, schemas).
  - LangGraph Platform implements "a superset".
  - Its streaming section "is deprecated", and the `langchain-protocol` packages "get no more releases". The rest is unaffected.
  - 707 stars.

  — [langchain-ai/agent-protocol](https://github.com/langchain-ai/agent-protocol)
- **Open Responses:**
  - An "open-source specification ... for building multi-provider, interoperable LLM interfaces based on the OpenAI Responses API".
  - Items (message, function_call, reasoning) are the unit of context. Streaming is "a series of semantic events".
  - Provider-specific types are prefixed (e.g. `openai:web_search_call`).
  - Backers include Vercel, OpenRouter, Hugging Face and Ollama.

  — [openresponses.org](https://www.openresponses.org/); [InfoQ, Feb 2026](https://www.infoq.com/news/2026/02/openai-open-responses)

  It became an AAIF project on 22 Oct 2026. — [LF press release](https://www.linuxfoundation.org/press/agentic-ai-foundation-announces-four-new-projects-agent-skills-open-responses-openenv-and-opensandbox)

  Repo: 1,231 stars, last pushed 29 Oct 2026. — [GitHub API](https://github.com/openresponses/openresponses)
- **x402:**
  - The LF announced the x402 Foundation on 2 Apr 2026 when Coinbase contributed the protocol. It became operational on 14 Jul 2026. — [LF press, Apr 2026](https://www.linuxfoundation.org/press/linux-foundation-is-launching-the-x402-foundation-and-welcoming-the-contribution-of-the-x402-protocol); [LF press, Jul 2026](https://www.linuxfoundation.org/press/linux-foundation-announces-operational-launch-of-x402-foundation-to-standardize-internet-native-payments-for-ai-agents-and-applications)
  - About 40 founding members are reported, including Google and AWS (secondary source). — [BIIA](https://www.biia.com/visa-mastercard-and-stripe-back-open-standard-letting-ai-agents-pay-autonomously/)
  - Cointelegraph reports on-chain activity peaked in Nov 2025 and was quieter in 2026 (citing Dune). — [Cointelegraph](https://cointelegraph.com/news/big-tech-companies-join-x402-protocol-agentic-ai)
- **AP2 (Agent Payments Protocol):**
  - Announced by Google on 16 Sep 2025 [older].
  - Signed "mandates": an Intent Mandate captures the user's request and constraints, then a Cart Mandate locks items and price.
  - It runs as an extension of A2A and MCP. The A2A extension page is marked v0.1-alpha, and merchant agents should mark it required in their AgentCard.

  — [Google Cloud blog](https://cloud.google.com/blog/products/ai-machine-learning/announcing-agents-to-payments-ap2-protocol); [AP2 A2A extension](https://ap2-protocol.org/a2a-extension)

  GitHub: v0.2.0 on 28 Apr 2026, 3,307 stars, last push 17 Jun 2026. — [google-agentic-commerce/AP2](https://github.com/google-agentic-commerce/AP2)

  A secondary claim that AP2 was donated to the FIDO Alliance is **unverified**.
- **NLWeb:** the reference implementation (`nlweb-ai/NLWeb`, previously microsoft/NLWeb) has 6,263 stars, last pushed 11 Aug 2026, with no GitHub releases. — [GitHub API, 2026-12-21](https://github.com/nlweb-ai/NLWeb)
- **Agora:** the Python repo has 71 stars, last pushed 8 Mar 2025, last release 0.2.0 on 3 Jan 2025. It is effectively dormant [older]. — [agora-protocol/python](https://github.com/agora-protocol/python)
- **ANP, SLIM, agentproto, AI Catalog:** see the earlier notes. As of 2026-12-21, SLIM is at v3.6.0 (17 Dec 2026, 243 stars). — [agntcy/slim](https://github.com/agntcy/slim)

**Comparison table** (stars and dates from the GitHub API, 2026-12-21; other cells from the sources above and the earlier notes)

| Protocol | Purpose | Transport / wire | Maturity (Dec 2026) | Governance | Adoption signal |
|---|---|---|---|---|---|
| A2A | Agent ↔ agent tasks | JSON-RPC 2.0, gRPC, HTTP+JSON; SSE; webhooks | v1.0.1 stable; v1.1.0-rc | LF / AAIF, TSC | 27,026 stars; >150 orgs (LF self-report, Apr 2026) |
| MCP | Agent ↔ tools/data | JSON-RPC 2.0 over stdio or Streamable HTTP | 2026-07-28 stable; Tasks extension | LF / AAIF | ~0.5B SDK downloads/month (vendor); 95k+ registry entries (third party) |
| AG-UI | Agent ↔ user interface events | HTTP event stream / WebSockets | Rapid daily releases; pre-1.0 (deprecations "slated for removal in 1.0.0") | ag-ui-protocol org (CopilotKit-originated) | 23,527 stars; MS AF, ADK, Strands, Mastra integrations |
| Agent Protocol (LangChain) | Serve and run agents (runs/threads/store) | REST/OpenAPI | No versioned release; streaming part deprecated | LangChain | 707 stars; LangGraph Platform |
| Open Responses | Multi-provider model API (Responses-style) | HTTP + semantic SSE events | Spec plus compliance tests | AAIF (Oct 2026) | 1,231 stars; Vercel, OpenRouter, HF, Ollama |
| x402 | HTTP 402 micropayments by agents | HTTP headers plus on-chain settlement | Foundation operational Jul 2026 | LF x402 Foundation | ~40 members (secondary) |
| AP2 | Verifiable agent payment mandates | Extension on A2A/MCP | v0.2.0 (Apr 2026); A2A extension v0.1-alpha | Google-led | 3,307 stars |
| Agentic Commerce Protocol | Agent checkout with merchants | REST | Active 2026 | OpenAI + Stripe | 1,621 stars |
| IBM ACP | Agent ↔ agent REST | REST | **Archived** (Aug 2025), merged into A2A | was LF (BeeAI) | — |
| ANP | Decentralized agent web (DID) | HTTP + did:wba | v1.2 (Sep 2026) | W3C CG (not standards track) | 1,503 stars |
| AGNTCY SLIM | Secure group messaging fabric | gRPC over HTTP/2-3, MLS | IETF individual draft; v3.6.0 | Cisco-led, LF | 243 stars |
| Agora | LLM-negotiated protocols | Natural language → routines | Dormant since 2025 | Academic (Oxford) | 71 stars |
| NLWeb | Natural-language query over websites | HTTP (`ask`), MCP | No releases; quiet since Aug 2026 | Microsoft-originated | 6,263 stars |

### Inferences
- For the explainer, a **"four-lane highway" picture** works well. Lane 1: user ↔ agent UI (AG-UI). Lane 2: agent ↔ model API (Open Responses / provider APIs). Lane 3: agent ↔ tool (MCP). Lane 4: agent ↔ agent (A2A). Payments (x402, AP2) and identity (OAuth/WIMSE) cut across all four.
- AG-UI's run lifecycle (RunStarted → … → RunFinished(outcome=interrupt) → new run with `resume`) is the same "pause, answer, continue" idea as A2A INPUT_REQUIRED and MCP MRTR. The explainer can show all three side by side.

### Gaps
- I did not extract the AG-UI transport binding or the `RunAgentInput` fields from the docs (the events page omits them).
- x402 wire details (`PAYMENT-REQUIRED` / `X-PAYMENT` header names and the facilitator flow) were not verified this session. The canonical repo appears to have moved from `coinbase/x402`, which now has only 190 stars. The new location was not confirmed.
- NLWeb's current maintainer and status after Aug 2026 are unclear.
- I found no primary source for AP2's possible FIDO Alliance move.

---

## 4. IETF and identity work: agent identity, WIMSE, OAuth for agents (token exchange, on-behalf-of, RFC 8693), SPIFFE, signed agent cards

### Takeaway
The identity stack for agents is being assembled from existing OAuth and workload-identity pieces rather than a new "agent protocol":
- **SPIFFE/WIMSE** workload identities for each agent
- **RFC 8693 token exchange** per hop
- **OAuth Identity and Authorization Chaining Across Domains**, which became **RFC 10092** in Dec 2026 per datatracker
- **Transaction Tokens** (still a draft) inside a trust domain
- `draft-ietf-wimse-aims` tying these together for AI agents

A2A adds JWS-signed Agent Cards. MCP adds the OAuth 2.1 resource-server profile above.

### Cited Findings
- **Identity chaining is now an RFC:** datatracker lists `draft-ietf-oauth-identity-chaining` as **RFC 10092, Proposed Standard (December 2026)**. The latest draft was -17 (updated 2026-12-16), and the responsible AD is Deb Cooley. The flow:
  1. A client in domain A uses token exchange (RFC 8693) at A's authorization server to get a JWT authorization grant for domain B.
  2. It presents that grant to B's authorization server as a JWT bearer assertion (RFC 7523).
  3. It gets an access token for B's resource.

  — [datatracker: draft-ietf-oauth-identity-chaining](https://datatracker.ietf.org/doc/draft-ietf-oauth-identity-chaining/)

  *Caveat:* the RFC number comes from the datatracker page as summarized by the fetch tool. I did not verify it on rfc-editor.org.
- An independent implementation-status draft (June 2026) said identity chaining -15 was "approved by the IESG and is in the RFC Editor queue". It also said **Transaction Tokens (-08) was in Working Group Last Call**. — [draft-agnihotri-oauth-agent-impl-status-02](https://www.ietf.org/ietf-ftp/internet-drafts/draft-agnihotri-oauth-agent-impl-status-02.html)
- Follow-on profiles: `draft-fletcher-transaction-token-chaining-profile` (-02, Jul 2026) and `draft-fletcher-oauth-txn-token-chaining-profile-00` (Sep 2026) are still individual drafts. — [datatracker](https://datatracker.ietf.org/doc/draft-fletcher-oauth-txn-token-chaining-profile/); [draft -02](https://www.ietf.org/archive/id/draft-fletcher-transaction-token-chaining-profile-02.html)
- **WIMSE / AIMS (from the earlier notes, still current):**
  - `draft-ietf-wimse-aims-01` (2 Nov 2026) composes WIMSE and OAuth for AI agents.
  - Each agent gets one WIMSE identifier (e.g. a SPIFFE ID) with short-lived X.509-SVID, JWT-SVID or WIT credentials, authenticated via mTLS or WPT/HTTP Message Signatures.
  - User delegation uses the auth-code flow with `client_id` = agent and `sub` = user. RFC 8693 is used per hop, Transaction Tokens internally, Identity Chaining across domains, and CIBA for out-of-band human approval.
  - "The Large Language Model MUST NOT have access to an agent's credentials."

  — [draft-ietf-wimse-aims](https://datatracker.ietf.org/doc/draft-ietf-wimse-aims/); [draft-klrc-aiagent-auth-03](https://datatracker.ietf.org/doc/html/draft-klrc-aiagent-auth-03)
- **RFC 8693 (token exchange) on-behalf-of semantics:**
  - A `subject_token` (the user) plus an optional `actor_token` (the agent) produces a new token whose `act` claim records the acting party.
  - Nested `act` claims express a delegation chain.

  — [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693.html)

  The May 2026 IETF OAuth interim found 7 "delegation" drafts competing to extend actor claims (e.g. `oauth-actor-profile`, `mw-oauth-actor-chain`) or replace them with attenuating tokens (see the earlier notes). — [IETF OAuth interim slides](https://datatracker.ietf.org/meeting/interim-2026-oauth-03/materials/slides-interim-2026-oauth-03-sessa-ietf-individual-draft-analysis-00)
- **SPIFFE:**
  - A workload identity is a URI `spiffe://<trust-domain>/<path>`.
  - It is proven by an SVID (an X.509 certificate or JWT) issued by the SPIFFE Workload API (SPIRE is the reference implementation).
  - Trust bundles define which trust domains are accepted.

  WIMSE builds on this model. — [SPIFFE concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)
- **MCP's OAuth profile** (section 2): PRM (RFC 9728), PKCE, resource indicators (RFC 8707), RFC 9207 `iss`, and CIMD over DCR. MCP explicitly does not use OAuth for stdio. — [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
- **Signed Agent Cards (A2A §8.4):**
  - JWS (RFC 7515) over the JCS-canonicalized card (RFC 8785) with `signatures` excluded.
  - The protected header includes `alg` and `kid`, and optionally `jku`.
  - The sample shows `{"protected":"<b64url header>","signature":"<b64url>"}`.

  — [A2A spec v1.0.1 §8.4–8.5](https://github.com/a2aproject/A2A/blob/v1.0.1/docs/specification.md)

### Inferences
- **"Agent calls API on the user's behalf across orgs" sequence (derived, for a Mermaid diagram):**
  1. The user signs in, and the agent gets a user-delegated token (auth code + PKCE, `client_id` = agent).
  2. The agent authenticates as itself (SPIFFE SVID / mTLS).
  3. The agent calls its domain-A AS with token exchange (RFC 8693): `subject_token` = user token, `actor_token` = agent credential. It gets a JWT authorization grant for domain B.
  4. The agent presents the grant to B's AS (RFC 7523) and gets a B access token with an `act` chain.
  5. The agent calls B's A2A agent or MCP server with `Authorization: Bearer`.

  This composes RFC 8693, RFC 10092 (identity chaining) and RFC 7523, as described by the AIMS draft.
- None of A2A, MCP or AG-UI carries the end-user identity as a first-class wire field. Identity rides in OAuth tokens on the HTTP layer.

### Gaps
- I did not confirm RFC 10092's publication on rfc-editor.org (only the datatracker summary).
- The current Transaction Tokens draft number and state after June 2026 were not verified.
- No A2A-specific profile for RFC 8693 delegation exists in v1.0.1 that I found.

---

## 5. Adoption evidence (Dec 2026): who implements A2A and MCP, and how many servers and agents

### Takeaway
MCP's footprint is far larger and measurable: about 0.5B SDK downloads per month (vendor-stated, Jul 2026) and roughly 87k–96k servers in the official registry by mid-Dec 2026 (third-party counts). A2A has broad framework and cloud support but no public count of deployed agents. The best numbers are 27k GitHub stars and the LF's ">150 organizations" (Apr 2026). I found no Dec 2026 A2A adoption metric.

### Cited Findings
- MCP SDKs: "close to half-a-billion downloads a month" across Tier 1 SDKs, with TS and Python each above 1B total (MCP lead maintainers, 28 Jul 2026). — [MCP blog](https://blog.modelcontextprotocol.io/posts/2026-07-28/)
- Official MCP Registry size (third-party counts, method-dependent):
  - 35,491 servers from 20,581 publishers (24 Sep 2026)
  - 86,956 servers (Stingrai census, 9 Dec 2026), of which 85,667 have an active latest version. 25,345 servers first appeared in Nov 2026 alone.
  - 95,710 servers from 58,607 publishers (registry API read, 17 Dec 2026)

  — [Stingrai census](https://www.stingrai.io/blog/mcp-server-registry-census-2026); [devtoolhub](https://devtoolhub.com/mcp-registry-by-the-numbers/); [Oktopost analysis](https://www.oktopost.com/blog/mcp-registry-legacy-servers/)

  These are secondary sources. Oktopost reports that many listed servers stop updating.
- The registry repo `modelcontextprotocol/registry` has 7,593 stars, with v1.8.41 released 19 Dec 2026. — [GitHub API, 2026-12-21](https://github.com/modelcontextprotocol/registry)
- A2A: the LF reported ">150 organizations" supporting it at the one-year mark (9 Apr 2026). — [LF press](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year); [Google Open Source blog, Apr 2026](https://opensource.googleblog.com/2026/04/a-year-of-open-collaboration-celebrating-the-anniversary-of-a2a.html)

  GitHub has 27,026 stars, last pushed 16 Dec 2026. — [GitHub API](https://github.com/a2aproject/A2A)
- A2A implementations, carried forward from the earlier notes and verified there:
  - official SDKs in Python, Go, JS, Java, .NET and Rust
  - Microsoft Agent Framework (.NET A2A v1, Apr 2026)
  - OpenAI Agents SDK A2A extension (v0.28.0, 18 Dec 2026)
  - Google ADK
  - Amazon Bedrock AgentCore Runtime [older, Nov 2025]

  — [earlier notes §1](../Agent%20communication%20standards/agent_communication.md)
- AG-UI integration breadth (a proxy for which frameworks pair A2A and MCP with UI): Microsoft Agent Framework, Google ADK and Antigravity, AWS Strands and AgentCore, Mastra, Pydantic AI, Agno, LlamaIndex, AG2, with community adapters for the Claude Agent SDK and OpenAI Agents SDK. AG-UI also lists an "A2A Middleware" partnership. — [AG-UI intro](https://docs.ag-ui.com/introduction)
- A skeptical analysis says A2A is "just not universal" and most teams should treat it as a watchlist item. — [glukhov.org](https://glukhov.org/ai-systems/comparisons/a2a-protocol-2026-adoption/)

### Inferences
- In the explainer, present MCP as "deployed everywhere, measurable" and A2A as "standardized and supported by every major framework, but cross-org production usage is still mostly anecdotal".
- Registry counts grew about 2.7x between Sep and Dec 2026. The Nov 2026 spike may reflect bulk or automated publishing rather than real usage, because Oktopost notes widespread stale servers.

### Gaps
- No independent, dated count of deployed A2A agents or of public `/.well-known/agent-card.json` endpoints exists that I could find.
- No data shows what share of MCP servers or clients speak 2026-07-28 vs legacy versions.
- The registry counts were not independently re-queried this session.
