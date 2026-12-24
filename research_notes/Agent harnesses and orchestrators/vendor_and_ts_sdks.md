# Vendor-backed agent SDKs and TypeScript-first agent frameworks (as of 21 Dec 2026)

Scope: OpenAI Agents SDK (Python + JS/TS), Claude Agent SDK, AWS Strands Agents (now the "Strands Harness SDK") and Amazon Bedrock AgentCore, Vercel AI SDK (agents and tool loops), Mastra, and the routing layers under them (LiteLLM, OpenRouter, Vercel AI Gateway). Also covered: frameworks that are clearly top-tier by late 2026 (Google ADK 2.x, Microsoft Agent Framework 1.x, Pydantic AI, Cloudflare Agents / Project Think, LangGraph(.js) for scale only).

Unless marked otherwise, all metrics were pulled on 2026-12-21 from the GitHub REST API, the npm downloads API (window 2026-11-20 to 2026-12-19) and pypistats.org ("last_month"). Context for the reader: vian's predecessor wrapped the OpenAI Agents SDK as its only runtime. Each section notes how hard it is to swap models or vendors.

---

## 1. Popularity signals, maturity and release status

### Takeaway
By the numbers, the Vercel AI SDK leads the TypeScript side (about 205M npm downloads a month) and LiteLLM leads the Python routing layer (about 127M PyPI a month). Among vendor agent SDKs, Claude Agent SDK and Strands lead on downloads, and OpenAI Agents SDK leads on GitHub stars. In December 2026 the OpenAI Python SDK is mid-transition to a Codex-based v1.0 (alpha). The others are on stable 1.x or fast-moving 0.x lines.

### Cited Findings

**Metrics table (pulled 2026-12-21)**

| Project | GitHub stars (repo) | Latest release (date) | Monthly downloads |
|---|---|---|---|
| OpenAI Agents SDK, Python | 31,415 (openai/openai-agents-python) | v0.28.0 (2026-12-18); v1.0.0-alpha.7 (2026-12-14) | PyPI `openai-agents`: 18.94M |
| OpenAI Agents SDK, JS/TS | 4,136 (openai/openai-agents-js) | @openai/agents 0.24.0 (2026-12-18) | npm `@openai/agents`: 9.40M |
| Claude Agent SDK, Python | 8,830 | v0.2.200 (2026-12-18) | PyPI `claude-agent-sdk`: 42.06M |
| Claude Agent SDK, TS | 1,948 | v0.3.353 (2026-12-18) | npm `@anthropic-ai/claude-agent-sdk`: 90.52M |
| Strands (monorepo `strands-agents/harness-sdk`, formerly `sdk-python`) | 9,547 | python/v1.70.0 and typescript/v1.29.0 (2026-12-15); harness-cli v0.7.1 (2026-12-16) | PyPI `strands-agents`: 38.52M; npm `@strands-agents/sdk`: 3.37M |
| Bedrock AgentCore Python SDK | 789 (aws/bedrock-agentcore-sdk-python) | v1.30.0 (2026-12-01) | PyPI `bedrock-agentcore`: 7.68M |
| Vercel AI SDK | 28,665 (vercel/ai) | ai@7.1.16 (2026-12-20); v5 line still patched (ai@5.0.302 same day) | npm `ai`: 205.12M; `@ai-sdk/openai` 108.66M; `@ai-sdk/anthropic` 105.06M |
| Mastra | 30,306 (mastra-ai/mastra) | @mastra/core 1.91.0 (2026-12-18) | npm `@mastra/core`: 15.45M |
| LiteLLM | 65,400 (BerriAI/litellm) | v1.114.2 (2026-12-19) | PyPI `litellm`: 126.62M |
| Vercel AI Gateway provider | n/a | — | npm `@ai-sdk/gateway`: 199.74M |
| OpenRouter AI SDK provider | 704 | — | npm `@openrouter/ai-sdk-provider`: 20.66M |
| Google ADK Python / JS | 22,747 / 1,538 | adk-python v2.17.1 (2026-12-17); v1.40.0 still maintained (2026-12-18) | PyPI `google-adk`: 12.01M; npm `@google/adk`: 2.12M |
| Microsoft Agent Framework | 439 stars but 2,712 forks (anomalous, see below) | python-1.29.0 (2026-12-18) | PyPI `agent-framework-core`: 1.94M; `agent-framework`: 0.15M |
| Pydantic AI | 21,827 | — | PyPI `pydantic-ai`: 6.66M |
| LangGraph (Py) / LangGraph.js | 46,564 / 3,475 | — | PyPI `langgraph`: 62.43M; npm `@langchain/langgraph`: 22.87M |
| Cloudflare Agents | 6,295 (cloudflare/agents) | — | npm `agents`: 15.32M |
| VoltAgent | 11,196 | — | npm `@voltagent/core`: 0.16M |

Sources: GitHub API (e.g. [openai-agents-python](https://api.github.com/repos/openai/openai-agents-python), [harness-sdk](https://api.github.com/repos/strands-agents/harness-sdk), [vercel/ai](https://api.github.com/repos/vercel/ai), [mastra](https://api.github.com/repos/mastra-ai/mastra), [litellm](https://api.github.com/repos/BerriAI/litellm), [microsoft/agent-framework](https://api.github.com/repos/microsoft/agent-framework)); npm ([api.npmjs.org downloads, e.g. `ai`](https://api.npmjs.org/downloads/point/last-month/ai)); PyPI ([pypistats, e.g. openai-agents](https://pypistats.org/api/packages/openai-agents/recent)).

**OpenAI Agents SDK**
- v1.0.0-alpha.1, posted 20 Nov 2026, is a "first preview from `feat/simple-codex`". It adds Codex as an opt-in model provider via `CodexProvider` and `RunConfig(model_provider=...)`. The wheel embeds Codex Core through PyO3, and wheels ship only through GitHub Releases. — [GitHub release v1.0.0-alpha.1](https://github.com/openai/openai-agents-python/releases/tag/v1.0.0-alpha.1)
- v1.0.0-alpha.7 (14 Dec 2026) states that v0 and v1 share the `openai-agents` distribution name ("A plain `pip install openai-agents` can select v0"). It says to "Import `openai_agents` for Codex or `openai_agents.classic` for the previous Python runner" and recommends keeping v0 in a separate environment. It also lists breaking changes: per-attempt approval IDs, MCP output schema validation, and saved-session incompatibility between alphas. — [GitHub release v1.0.0-alpha.7](https://github.com/openai/openai-agents-python/releases/tag/v1.0.0-alpha.7)
- Alpha.6 (9 Dec 2026) removed the default 10-turn `max_turns` cap for v1 agents. Alpha.5 added typed outputs, named-agent handoffs, guardrails and on-demand session compaction. — [mindpattern](https://mindpattern.ai/s/2026-12-09-openai-s-agents-sdk-v1-alpha-6-removes-the-default-10-call-limit-so-loops-now-run-unt); [aiagentnews](https://aiagentnews.io/stories/openai-agents-sdk-v1-0-0-alpha-5-adds-sandbox-env-inheritance-and-structured) (secondary sources)
- Framing conflict: one blog calls Codex "the default agent engine" in 1.0 alpha ([Pebblous](https://blog.pebblous.ai/blog/openai-agents-sdk-1-0-alpha-codex/en/)), but the alpha.1 release notes call it "opt-in" ([GitHub](https://github.com/openai/openai-agents-python/releases/tag/v1.0.0-alpha.1)).

**Claude Agent SDK**
- Very high release cadence: TS v0.3.351 to v0.3.353 shipped on 16 to 18 Dec 2026, roughly one release a day. The SDK is still 0.x. — [GitHub API releases](https://api.github.com/repos/anthropics/claude-agent-sdk-typescript/releases)
- Anthropic's docs say the bundled CLI binary is pinned to the SDK version and "Patch releases can include breaking changes". — [Hosting the Agent SDK](https://code.claude.com/docs/en/agent-sdk/hosting)
- Use is governed by Anthropic's Commercial Terms. Third parties may not offer claude.ai login or rate limits without approval. — [Agent SDK overview](https://code.claude.com/docs/en/agent-sdk/overview)

**Strands / AgentCore**
- Strands was first released 16 May 2025. AWS adopted the "harness" framing on 9 Sep 2026. The core repo was renamed `sdk-python` → `harness-sdk` (the old path redirects). — [xenospectrum](https://xenospectrum.com/en/strands-harness-sdk-agentcore-boundary/); [agenticwire](https://www.agenticwire.news/article/claude-agent-sdk-vs-strands)
- `strands-agents/sdk-typescript` was archived (last push 2026-06-03), and TypeScript now lives in the monorepo. The pre-assembled "Strands harness" agent shipped on PyPI as `strands-harness` on 21 Sep 2026. Harness Rust v0.1.0 shipped 1 Dec 2026. — [GitHub API org repos](https://api.github.com/orgs/strands-agents/repos); [Strands changelog](https://strandsagents.com/changelog/); [usecarly](https://www.usecarly.com/blog/strands-agents/)
- Other org repos: `box` (Rust sandbox with default-deny "Dogwood" policies, 872 stars), `evals` (287), `agent-sop` (1,258), `shell` (321) and `stash` (stateful workspace). The `tools`, `docs`, `agent-builder` and `mcp-server` repos are archived. — [GitHub API org repos](https://api.github.com/orgs/strands-agents/repos)
- AgentCore Harness (a managed agent loop built on Strands) went to preview in Apr 2026 and reached GA on 17 Jun 2026 in all commercial regions where AgentCore runs. — [AWS What's New](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-bedrock-agentcore-harness-generally-available); [AWS ML blog](https://aws.amazon.com/blogs/machine-learning/amazon-bedrock-agentcore-harness-is-now-generally-available-go-from-idea-to-production-grade-agent-in-minutes/)

**Vercel AI SDK**
- AI SDK 7 was published 25 Jun 2026. Vercel claimed "over 16 million weekly downloads" at launch. — [Vercel blog: AI SDK 7](https://vercel.com/blog/ai-sdk-7)
- The v5 line is still patched alongside v7 (ai@5.0.302 and ai@7.1.16 were both released 2026-12-20). — [GitHub API releases](https://api.github.com/repos/vercel/ai/releases)

**Mastra**
- 1.0 stable shipped Jan 2026 (reported as 20 or 21 Jan) after a Nov 2025 beta. Production users named in the official announcement are Replit, PayPal, Sanity, Marsh McLennan, Range and Counsel Health. Funding: $13M seed (Oct 2025), then a $22M Series A led by Spark Capital (reported Apr 2026, $35M total). — [Mastra 1.0 announcement](https://mastra.ai/blog/announcing-mastra-1); [byteiota](https://byteiota.com/mastra-1-0-typescript-ai-framework-reaches-production/)
- @mastra/core is on 1.91.0 (2026-12-18), with roughly weekly minor bumps. — [GitHub API releases](https://api.github.com/repos/mastra-ai/mastra/releases)

**Routing layers**
- OpenRouter raised a $113M Series B led by CapitalG at about $1.3B (26 May 2026). It claimed 100T tokens a month and 400+ models. — [TechCrunch](https://techcrunch.com/2026/05/26/openrouter-more-than-doubles-valuation-to-1-3b-in-a-year); [SiliconANGLE](https://siliconangle.com/2026/05/26/openrouter-raises-113m-bring-order-enterprise-ai-inference-routing/)
- Stripe agreed to acquire OpenRouter (announced Aug 2026). Terms were not disclosed and are reported at $7B to $8B+. OpenRouter is said to keep operating under the same name and product. — [Stripe newsroom](https://stripe.com/newsroom/news/stripe-agrees-to-acquire-openrouter); [Fortune](https://fortune.com/2026/08/16/stripe-7-billion-deal-ai-firm-openrouter-acquisition/); [SiliconANGLE](https://siliconangle.com/2026/08/19/stripe-buys-ai-model-router-openrouter-in-reported-7-5b-deal/)
- Vercel AI Gateway docs were last updated 2026-12-16. It is available on all plans, works from any cloud ("Your application does not need to run on Vercel"), and adds "zero markup to provider token prices, including with BYOK". — [Vercel AI Gateway docs](https://vercel.com/docs/ai-gateway)

**Other top-tier frameworks**
- Google ADK 2.0 moved to a graph-based Workflow Runtime (`BaseAgent` now subclasses `BaseNode`). GA dates: Python 19 May 2026, Go 30 Jun 2026, Java 14 Dec 2026. 2.0 changes the agent API, event model and session schema. — [adk.dev 2.0](https://adk.dev/2.0/); [Google Developers Blog](https://developers.googleblog.com/en/why-we-built-adk-20/)
- Microsoft Agent Framework 1.0 reached GA on 3 Apr 2026 (some sources say 2 Apr). It merges Semantic Kernel and AutoGen, ships for .NET and Python, and supports MCP and A2A. — [Microsoft devblog](https://devblogs.microsoft.com/agent-framework/microsoft-agent-framework-version-1-0/); [Visual Studio Magazine](https://visualstudiomagazine.com/articles/2026/04/06/microsoft-ships-production-ready-agent-framework-1-0-for-net-and-python.aspx)
- Cloudflare "Project Think", announced 15 Apr 2026, is the next-generation Agents SDK. It adds durable "fibers" (checkpoint and crash recovery), sub-agents as child Durable Objects, persistent sessions and sandboxed code execution. It requires AI SDK v7 and is labelled "experimental preview". — [Cloudflare blog](https://blog.cloudflare.com/project-think/); [InfoQ](https://infoq.com/news/2026/04/cloudflare-project-think)

### Inferences
- Download counts are inflated by transitive installs. `@ai-sdk/gateway` (199.7M) is almost certainly pulled in as a dependency of `ai` rather than chosen directly. Claude Agent SDK npm (90.5M) likely reflects tools and CI images that embed it. Stars and downloads therefore measure different things. LiteLLM (65k stars, 127M/month) is the most widely embedded routing layer in Python.
- OpenAI Agents SDK is the riskiest base to standardize on in Dec 2026. Its Python line is splitting into "classic" (v0) and Codex-core (v1), with a shared package name and session formats that are incompatible across versions. vian's predecessor wrapped exactly this SDK.
- The Claude Agent SDK's 0.x numbering, near-daily releases and "patch releases can include breaking changes" policy point to fast evolution rather than API stability.

### Gaps
- The Microsoft Agent Framework star count (439 stars against 2,712 forks) looks wrong. The repo may have been recreated, or its visibility toggled. I could not confirm why, so treat this star count as unreliable.
- No first-party named production customers were found for the OpenAI Agents SDK, the Claude Agent SDK or Strands in this pass. The Strands README "Used by" section was empty.
- I did not verify the exact Mastra 1.0 date or the Series A date against a primary source. Secondary sources disagree.

---

## 2. Model-agnosticism: vendor lock and swap difficulty

### Takeaway
Ranked from most to least model-agnostic: Vercel AI SDK, then Mastra, then Strands and Pydantic AI, then OpenAI Agents SDK (non-OpenAI providers are "best-effort, beta"), then Claude Agent SDK (Claude-only by policy). Gateways (LiteLLM, OpenRouter, Vercel AI Gateway) move the swap to the endpoint level. But protocol choice (Chat Completions, Responses or Anthropic Messages) still decides which advanced features survive a swap.

### Cited Findings

**OpenAI Agents SDK (Python)**
- Non-OpenAI models can be plugged in several ways: `OpenAIChatCompletionsModel` with any OpenAI-compatible `base_url`, `set_default_openai_client`, a per-run `ModelProvider`, per-agent `Agent.model`, `LitellmModel` / `litellm/...` (extra `openai-agents[litellm]`), and `AnyLLMModel` / `any-llm/...` (extra `[any-llm]`, Python 3.11+). There are also `MultiProvider` prefixes. — [OpenAI Agents SDK: Models](https://openai.github.io/openai-agents-python/models/)
- Stated losses when you leave OpenAI:
  - "many LLM providers still do not support the Responses API".
  - Tool search, programmatic tool calling and deferred loading "are rejected on Chat Completions models and on non-Responses backends".
  - Hosted tools and multimodal input may be unsupported.
  - Some providers can't take a `json_schema` for structured output.
  - Audio output isn't converted to run items.
  - Only `reasoning.effort` maps over.
  - Tracing needs an OpenAI key or a replacement processor, or you get 401 errors.
  - Third-party adapters are "best-effort, beta".
  - LiteLLM providers may not populate usage metrics.
  — [Models](https://openai.github.io/openai-agents-python/models/)
- v1 alpha: "Chat Completions and callback providers require client-managed history" (unlike the server-side state available with Responses). — [v1.0.0-alpha.7](https://github.com/openai/openai-agents-python/releases/tag/v1.0.0-alpha.7)

**OpenAI Agents SDK (JS/TS)**
- The `aisdk()` adapter from `@openai/agents-extensions/ai-sdk` wraps any Vercel AI SDK provider (spec v2, v3 or v4). It is "still in beta". OpenAI recommends "If you are using OpenAI models, prefer the default OpenAI model provider instead of this adapter". It does not support deferred tool loading (`toolNamespace`, `deferLoading`, `toolSearchTool`), Programmatic Tool Calling, or OpenAI file IDs for PDFs. Some providers reject strict tool schemas. — [OpenAI Agents JS: AI SDK integration](https://openai.github.io/openai-agents-js/extensions/ai-sdk/)

**Claude Agent SDK**
- The SDK "runs the Claude Code binary". The documented supported providers are the Anthropic API, Amazon Bedrock, Google Cloud's Agent Platform (Vertex) and Microsoft Foundry. — [Overview](https://code.claude.com/docs/en/agent-sdk/overview); [LLM gateway docs](https://code.claude.com/docs/en/llm-gateway)
- Anthropic "doesn't support routing Claude Code to non-Claude models through any gateway". Gateways must expose a supported API format, ideally a single Anthropic-format endpoint, and "a gateway that doesn't forward [new capabilities] breaks the corresponding features". — [Other LLM gateways](https://code.claude.com/docs/en/llm-gateway)
- Unofficial workarounds point `ANTHROPIC_BASE_URL` at an Anthropic-compatible endpoint: OpenRouter, Ollama's Anthropic-compatibility endpoint, or the LiteLLM proxy. Model tiers are remapped with `ANTHROPIC_DEFAULT_SONNET_MODEL` and similar variables. — [OpenRouter guide](https://openrouter.ai/docs/guides/community/anthropic-agent-sdk); [Ollama docs](https://docs.ollama.com/api/anthropic-compatibility.md); [LiteLLM tutorial](https://docs.litellm.ai/docs/tutorials/claude_agent_sdk)
- Auto permission mode is model-gated. Switching to an unsupported model drops the session to `default` mode ("auto mode unavailable for this model"). — [Permissions](https://code.claude.com/docs/en/agent-sdk/permissions)

**Strands**
- First-class providers: Amazon Bedrock (the default), Anthropic, OpenAI, and Gemini. Docs list further providers: Amazon Nova, LiteLLM, llama.cpp, LlamaAPI, MistralAI, Ollama, OpenAI Responses API, SageMaker, Vercel, Writer, custom providers and a "Model Routing" page. — [Strands README](https://github.com/strands-agents/harness-sdk); [Strands docs nav](https://strandsagents.com/latest/documentation/docs/)
- An independent analysis notes that "any model" doesn't mean every model works without configuration, and that Bedrock is the default. — [xenospectrum](https://xenospectrum.com/en/strands-harness-sdk-agentcore-boundary/)

**AgentCore**
- Runtime works with "any open-source framework, including CrewAI, LangGraph, LlamaIndex, Google ADK, OpenAI Agents SDK, and Strands Agents, any foundation model in or outside of Amazon Bedrock". Harness "works with Amazon Bedrock, OpenAI, Google Gemini, and any OpenAI-compatible model provider". — [What is AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)

**Vercel AI SDK**
- Uses a provider spec model (`@ai-sdk/*` packages plus community providers). Models can be referenced as strings such as `"anthropic/claude-sonnet-5.5"` that route via the AI Gateway when no default provider is configured. — [AI SDK agents overview](https://ai-sdk.dev/docs/agents/overview); [AI SDK decisions docs](https://ai-sdk.dev/docs/ai-sdk-core/decisions)
- AI SDK 7 adds a single `reasoning` option "mapped to provider-native settings", plus `uploadFile` and `uploadSkill`, which return provider references. — [AI SDK 7 blog](https://vercel.com/blog/ai-sdk-7)
- `HarnessAgent` (experimental, introduced 12 Jun 2026) runs whole third-party harnesses (Claude Code, Codex, Pi) behind one API. "To switch harnesses, you change the harness value." A v2 adapter landed 17 Dec 2026, and "V1 sessions cannot resume on v2". — [Vercel changelog](https://vercel.com/changelog/program-agent-harnesses-with-ai-sdk)

**Mastra**
- Mastra claims "9963 models from 320 providers through a single API" via `provider/model` strings. It supports application-level model fallbacks, dynamic model selection per request, and per-provider `providerOptions`. Mastra Gateway (`mastra/` prefix) provides one key with cross-provider failover, spend caps and cost tracking. — [Mastra Models](https://mastra.ai/models); [Mastra docs](https://mastra.ai/docs)

**Gateways**
- LiteLLM covers "100+ LLMs" in OpenAI format. The SDK offers a Router (retries, fallbacks) and OpenAI-type error mapping. The Proxy adds virtual keys, budgets, rate limits, load balancing, guardrails, an MCP gateway with per-key ACLs, A2A agent invocation, SSO and audit logs. — [LiteLLM docs](https://docs.litellm.ai/docs/)
- Vercel AI Gateway is reachable via the AI SDK, OpenAI Chat Completions, OpenAI Responses, Anthropic Messages, and the OpenAI and Anthropic SDKs in Python and Go. It provides provider and model fallbacks, BYOK, budgets (HTTP 402 when exhausted) and cross-provider `caching: 'auto'`. Modalities include "decisions". — [Vercel AI Gateway](https://vercel.com/docs/ai-gateway)
- OpenRouter offers 400+ models and is the endpoint the Claude Agent SDK community guide uses. — [SiliconANGLE](https://siliconangle.com/2026/05/26/openrouter-raises-113m-bring-order-enterprise-ai-inference-routing/); [OpenRouter guide](https://openrouter.ai/docs/guides/community/anthropic-agent-sdk)

### Inferences

Swap-difficulty ranking for vian (1 = trivial, 5 = effectively locked):

| SDK | Score | Why |
|---|---|---|
| Vercel AI SDK | 1 | Provider spec is the core abstraction |
| Mastra | 1–2 | Rides AI SDK providers plus its own router |
| Strands | 2 | Bedrock-default but multi-provider |
| Pydantic AI | 2 | |
| OpenAI Agents SDK | 3 | Works, but loses Responses-only features, hosted tools and default tracing, and adapters are beta |
| Claude Agent SDK | 5 | Officially Claude-only; non-Claude only via unsupported Anthropic-format shims, with feature loss and model-gated features such as auto mode |

- The main lesson from the predecessor's design: lock-in comes from wire protocol and server-side state (Responses `previous_response_id`, hosted tools, OpenAI trace backend, Anthropic-format-only CLI), not the model name. A harness that normalizes on its own message and tool schema, and treats each SDK as a pluggable runtime, avoids this.
- Gateways solve credentials, failover and spend centrally, but they do not make the Claude Agent SDK or OpenAI's Responses-only features portable.

### Gaps
- I found no measured study of quality or feature regression when running the OpenAI Agents SDK or the Claude Agent SDK on third-party models.
- Whether the OpenAI v1 (Codex-core) runner supports non-OpenAI providers in its current alpha is not stated in the release notes. The alpha.1 notes name only Codex, and alpha.7 mentions native Responses and Chat Completions plus "callback providers".

---

## 3. Agent loop design: tools, handoffs, sub-agents, context and compaction, sandboxing, MCP

### Takeaway
All of these SDKs converge on a tool loop with sub-agents and MCP. They differ in who owns the loop:
- Claude Agent SDK and Codex-based OpenAI v1 embed a full coding-agent binary with built-in file, shell and web tools and automatic compaction.
- Vercel AI SDK and OpenAI classic give you a thin, programmable loop.
- Mastra, Strands and ADK 2.0 add graph or workflow orchestration around the loop.

### Cited Findings

**OpenAI Agents SDK (classic v0 line)**
- Features: agents with instructions, tools, guardrails and handoffs; agents-as-tools; function tools with auto-generated schemas and Pydantic validation; remote MCP; sessions; tracing; realtime voice agents (`gpt-realtime-2.1`); voice pipelines. — [OpenAI Agents SDK docs](https://openai.github.io/openai-agents-python/)
- "Sandbox agents" get a persistent workspace defined by a manifest. Capabilities include filesystem editing, shell, image inspection, skills, memory and compaction. Clients are Unix-local (explicitly "not isolated for untrusted commands"), Docker (`openai-agents[docker]`) and hosted providers. Sessions can resume from `session`, `session_state` or `snapshot`. — [Sandbox agents](https://openai.github.io/openai-agents-python/sandbox_agents/)

**OpenAI v1 alpha**
- Adds Code Mode (with stored Responses: `previous_response_id` and `server_conversation_id`), a POSIX sandbox gateway, sandbox-scoped approval permissions, and `direct_only=True` to keep tools out of Code Mode cells. — [v1.0.0-alpha.7](https://github.com/openai/openai-agents-python/releases/tag/v1.0.0-alpha.7)

**Claude Agent SDK**
- `query()` spawns a `claude` CLI subprocess over stdio. "One agent session maps to one subprocess." — [Hosting](https://code.claude.com/docs/en/agent-sdk/hosting)
- Built-in tools: Read, Edit, Write, Glob, Grep, Bash, WebSearch, WebFetch, ToolSearch, Agent (subagents), Skill, AskUserQuestion, TaskCreate and TaskUpdate. Read-only tools run in parallel, and mutating tools run sequentially. — [Agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- Automatic compaction triggers near the auto-compact window and emits a `compact_boundary` message. A `PreCompact` hook and manual `/compact` are available. MCP tool schemas are deferred via tool search by default. Subagents return only their final response, which keeps the parent context small. — [Agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- `max_turns` and `max_budget_usd` both default to no limit, and the budget includes subagent spend. — [Agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- Also exposes skills, slash commands, CLAUDE.md memory and plugins, loaded from `.claude/`. — [Overview](https://code.claude.com/docs/en/agent-sdk/overview)

**Strands**
- Multi-agent patterns: A2A, Agents as Tools, Swarm, Graph and Workflow. Hooks, "Steering" interventions, MCP built in, structured output and session persistence ("File, S3, repository managers"). — [Strands docs](https://strandsagents.com/latest/documentation/docs/); [README](https://github.com/strands-agents/harness-sdk)
- Strands Box is a Rust sandbox combining OS isolation with default-deny Dogwood policies and credential injection. Strands Stash keeps large results out of the context window. — [GitHub API org repos](https://api.github.com/orgs/strands-agents/repos)

**AgentCore**
- Harness is "a managed agent loop … Each session runs in an isolated microVM with filesystem and shell access". Supporting services: Code Interpreter, Browser, Gateway (turns APIs and Lambdas into MCP tools), Registry, Memory, Identity, Payments (x402/MPP). — [What is AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)

**Vercel AI SDK**
- `ToolLoopAgent` is the recommended loop. It provides `prepareStep`, typed `runtimeContext` and a per-tool `toolsContext` (each tool sees only its `contextSchema`). Subagents are implemented as tools that call another agent. Their outputs are summarized to the parent via `toModelOutput`, each subagent starts with a fresh context, and subagent tools "cannot use approval flows". — [Agents overview](https://ai-sdk.dev/docs/agents/overview); [Subagents](https://ai-sdk.dev/docs/agents/subagents)
- Compaction is do-it-yourself: an official recipe rewrites `messages` in `prepareStep` using `pruneMessages`, and a summary-compaction cookbook also exists. — [AI SDK compaction recipe](https://ai-sdk.dev/cookbook/guides/agent-context-compaction); [pruneMessages](https://ai-sdk.dev/docs/reference/ai-sdk-ui/prune-messages)
- AI SDK 7 adds `SandboxSession` for "portable command execution", MCP Apps (model-visible vs app-only tools), and total, per-step, per-chunk and per-tool timeouts. — [AI SDK 7 blog](https://vercel.com/blog/ai-sdk-7)

**Mastra**
- Agents with tools, memory and subagents, plus "Supervisor agents". Workflows offer typed steps, branching, parallel execution, loops, suspension, snapshots, time travel and scheduling. — [Mastra llms.txt](https://mastra.ai/llms.txt)
- Memory types: message history, semantic recall, working memory and observational memory. — [Mastra llms.txt](https://mastra.ai/llms.txt)
- Sandboxes provide a filesystem, shell, code execution, LSP and "Computer". Connections cover MCP (client and server), A2A, ACP, and channels such as Slack, Discord and Telegram. `beforeToolCall` and `afterToolCall` hooks can block calls. — [Mastra llms.txt](https://mastra.ai/llms.txt); [Mastra docs](https://mastra.ai/docs)

**Google ADK 2.0**
- Graph Workflow Runtime with routing, parallel branches, loops, retries and human input. — [adk.dev 2.0](https://adk.dev/2.0/); [Google Developers Blog](https://developers.googleblog.com/en/why-we-built-adk-20/)

### Inferences
- For a "harness for LLMs + decision models + other architectures", the thin-loop SDKs (Vercel AI SDK, OpenAI classic, Pydantic AI) are better building blocks. The embedded-binary SDKs (Claude Agent SDK, OpenAI v1 Codex-core, AI SDK `HarnessAgent`) work best as pluggable "runtimes" behind vian's own interface. AI SDK's `HarnessAgent` already models this pattern.
- Compaction ranges from built-in (Claude Agent SDK, OpenAI sandbox and session compaction, Mastra observational memory) to manual (Vercel AI SDK).

### Gaps
- I did not verify Strands' built-in context-management and summarization defaults, or OpenAI classic's "Context management" page.
- Whether OpenAI sandbox hosted providers include E2B, Modal, Daytona or Cloudflare was not named on the fetched page.

---

## 4. Durability: sessions, checkpointing, resume, long-running tasks, durable-engine integrations

### Takeaway
Durable execution became table stakes in 2026:
- Temporal ships integrations for OpenAI Agents SDK (GA for Python) and Strands (experimental).
- Vercel ships `WorkflowAgent` on its Workflow DevKit.
- Mastra ships durable agents (beta) on its own evented engine or Inngest, with experimental Temporal support.
- Pydantic AI supports about ten engines.
- The Claude Agent SDK only has transcript persistence (`SessionStore`) and no durable-engine integration.

### Cited Findings

**OpenAI Agents SDK**
- Sessions: SQLAlchemy, advanced SQLite, encrypted and `DaprSession`. — [OpenAI Agents SDK docs](https://openai.github.io/openai-agents-python/)
- `RunState` serializes paused runs to JSON and can resume "in a different process". The SDK warns that it "does not authenticate serialized snapshots", that approval "doesn't guarantee exactly-once execution", and recommends storing a version marker because "a newer SDK may write checkpoints that older workers can't read". — [Human-in-the-loop](https://openai.github.io/openai-agents-python/human_in_the_loop/)
- Temporal integration: public preview 30 Jul 2025, Python GA 23 Mar 2026 (now the package `temporalio-openai-agents`). The agent loop runs inside a Workflow and model calls run as Activities. A sandbox integration entered public preview 16 Apr 2026, and a TypeScript integration exists. — [Temporal blog](https://temporal.io/blog/announcing-openai-agents-sdk-integration); [Temporal docs](https://docs.temporal.io/develop/python/integrations/openai-agents)
- v1 alpha.7 adds an experimental Temporal adapter (specialists, concurrent child agents, searchable tool catalogs), with the warning "Keep the original worker build for open workflows". — [v1.0.0-alpha.7](https://github.com/openai/openai-agents-python/releases/tag/v1.0.0-alpha.7)

**Claude Agent SDK**
- Sessions are JSONL under `~/.claude/projects/<encoded-cwd>/`, with continue, resume and fork (`fork_session`). The `SessionStore` adapter mirrors transcripts for cross-host resume. — [Sessions](https://code.claude.com/docs/en/agent-sdk/sessions)
- `SessionStore` caveats: mirroring is "best-effort" (on failure it emits `mirror_error` and continues). It covers "Transcripts only", not memory or working-directory files. — [Hosting](https://code.claude.com/docs/en/agent-sdk/hosting)
- File checkpointing is separate from sessions, and forking "branches the conversation history, not the filesystem". — [Sessions](https://code.claude.com/docs/en/agent-sdk/sessions)
- Known limitations: "No top-level session timeout", "Memory growth over long sessions", "No per-subagent wall-clock deadline". — [Hosting](https://code.claude.com/docs/en/agent-sdk/hosting)
- Managed Agents is the Anthropic-hosted alternative, with sessions in an Anthropic cloud sandbox or a self-hosted sandbox. — [Overview](https://code.claude.com/docs/en/agent-sdk/overview)

**Strands / AgentCore**
- Session managers persist interrupt state. Temporal's Strands plugin routes model, tool, MCP and hook calls through Activities, so a crashed worker "resumes from the last completed Activity". It is experimental in both Python (temporalio ≥1.28.0, `strands-agents` extra) and TS (`@temporalio/strands-agents`). A first-class AgentCore Runtime integration is "on our roadmap". — [Strands interrupts](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/interrupts/); [Temporal docs](https://docs.temporal.io/develop/python/integrations/strands-agents)
- AgentCore Runtime microVM sessions end after 15 minutes idle or 8 hours maximum (`maxLifetime` up to 28,800 s). Runtime "Instances" on a capacity provider allow up to 14 days. — [AgentCore lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html)

**Vercel AI SDK**
- `WorkflowAgent` (`@ai-sdk/workflow`) runs on the Workflow DevKit (`'use workflow'`, `'use step'`, `workflow@5`). Each model call and tool execution is a durable step with retries. A stream can reconnect via `WorkflowChatTransport`, and "the user can approve hours later and the agent will resume". A separate guide covers Azure Durable Task. — [AI SDK WorkflowAgent](https://ai-sdk.dev/docs/agents/workflow-agent); [AI SDK 7 blog](https://vercel.com/blog/ai-sdk-7)
- The agents overview points to "eve", an open-source framework built on the AI SDK for durable long-running agents. — [Agents overview](https://ai-sdk.dev/docs/agents/overview)

**Mastra**
- Durable agents were added in @mastra/core 1.45.0 and are labelled "Beta: Breaking changes may occur without a major version bump". They run the loop inside a workflow, with PubSub resumable streams and crash recovery from checkpoints. Engine choices: `default`, `evented` (multi-process with a shared PubSub, storage and cache such as Redis) or Inngest via `createInngestAgent()`. The engine "is fixed at registration or first execution". — [Mastra durable agents](https://mastra.ai/docs/harness/durable-agents.md)
- Workflows run on Inngest. "The `@mastra/temporal` package is experimental and not ready for production use." The harness also has background tasks, goals, schedules and signals. — [Mastra workflow runners](https://mastra.ai/docs/deployment/workflow-runners.md); [Mastra llms.txt](https://mastra.ai/llms.txt)

**Pydantic AI**
- Supports Temporal, DBOS, Prefect, Restate, Hatchet, AWS Lambda, Absurd, pgtask, Azure Durable Task and Apache Airflow. Temporal, DBOS, Prefect, Restate and Lambda are co-maintained with the vendors. The engine "journals the agent's model requests and the tool calls it wraps", and an agent can use only one durable engine. — [Pydantic AI durable execution](https://pydantic.dev/docs/ai/integrations/durable_execution/overview/)

**Cloudflare Project Think**
- Durable "fibers" with checkpointing and keepalive, on top of Durable Objects with per-agent SQLite. — [Cloudflare blog](https://blog.cloudflare.com/project-think/)

### Inferences
- Pydantic AI and Temporal are the most engine-neutral durability story for vian. On the TS side the options are Vercel Workflow DevKit, Mastra with Inngest, and Cloudflare Durable Objects.
- Wrapping the Claude Agent SDK durably means checkpointing at the session level, around a subprocess. You cannot get step-level journaling. Treat it as a coarse-grained activity.

### Gaps
- I couldn't confirm whether Vercel Workflow DevKit can run self-hosted (for example on Postgres) outside Vercel; the WorkflowAgent page doesn't say.
- I found no DBOS, Restate or Inngest integrations specific to the OpenAI Agents SDK or the Claude Agent SDK in this pass.

---

## 5. Human-in-the-loop: approvals, permissions, interrupts

### Takeaway
Every SDK now has tool-level approvals with serializable pause and resume:
- Claude Agent SDK has the richest permission model: six modes, hooks, deny, ask and allow rules, and a model classifier ("auto").
- Vercel AI SDK 7 adds HMAC-signed approvals.
- Strands has typed interrupts from hooks and tools.

### Cited Findings

**OpenAI Agents SDK**
- `needs_approval` (bool or async callable) works on `function_tool`, `Agent.as_tool`, `ShellTool` and `ApplyPatchTool`. Local MCP servers use `require_approval`, and hosted MCP uses `tool_config`.
- Paused runs expose `RunResult.interruptions` (a list of `ToolApprovalItem`). Callers resolve them with `state.approve()` / `state.reject()`, and sticky `always_approve` / `always_reject` decisions persist in `RunState`.
- Approvals from nested handoffs and agents-as-tools surface on the outer run.
— [Human-in-the-loop](https://openai.github.io/openai-agents-python/human_in_the_loop/)

**Claude Agent SDK**
- Evaluation order: hooks → deny rules → ask rules → permission mode → allow rules → `canUseTool` callback.
- Modes: `default`, `dontAsk`, `acceptEdits`, `bypassPermissions`, `plan`, `auto` (a model classifier reviews shell and network actions). Modes can change mid-session with `setPermissionMode()`.
- Deny rules apply "even in `bypassPermissions` mode".
- The docs warn that "Auto-approved tools never reach `canUseTool`" and recommend `PreToolUse` hooks for checks that must always run.
- Subagents inherit plan, acceptEdits, auto or bypass mode from the parent.
— [Permissions](https://code.claude.com/docs/en/agent-sdk/permissions)

**Strands**
- Interrupts can be raised from `BeforeToolCallEvent`, `BeforeToolsEvent` and `BeforeModelCallEvent` hooks, or from tools via `tool_context.interrupt`. The app loops while `stop_reason == "interrupt"` and responds with `interruptResponse`.
- Completed tool results are kept on resume, and the session manager persists pending interrupts.
- Multi-agent uses `BeforeNodeCallEvent` for Graph and Swarm.
— [Strands interrupts](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/interrupts/)
- AgentCore Harness lifecycle hooks: only Lambda hooks can change loop behaviour; SNS and EventBridge hooks only notify. — [AWS What's New / blog via search](https://aws.amazon.com/blogs/machine-learning/amazon-bedrock-agentcore-harness-is-now-generally-available-go-from-idea-to-production-grade-agent-in-minutes/)
- AgentCore Policy provides deterministic rules (natural language, or Dogwood/Cedar-compatible) enforced at Gateway on every tool call. — [What is AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)

**Vercel AI SDK 7**
- Per-tool `user-approval`, per-tool approval functions and catch-all functions on `ToolLoopAgent`, `generateText` and `streamText`. "opt-in HMAC-signed tool approvals to prevent forged approvals". Inputs and policies are revalidated on replay. — [AI SDK 7 blog](https://vercel.com/blog/ai-sdk-7)
- `needsApproval` is now deprecated in favour of `toolApproval`. — [Subagents](https://ai-sdk.dev/docs/agents/subagents)

**Mastra**
- Agents have human-in-the-loop approvals. Workflows support suspend/resume and HITL. Hooks can block tool calls. — [Mastra llms.txt](https://mastra.ai/llms.txt); [Mastra docs](https://mastra.ai/docs)

### Inferences
- OpenAI explicitly warns that serialized `RunState` snapshots are unauthenticated, and Vercel added HMAC signing for the same reason. A harness should sign or verify approval tokens itself, whichever SDK it uses.

### Gaps
- I did not fetch Mastra's agent HITL page, so its exact API names are unverified.

---

## 6. Guardrails, observability (tracing and OpenTelemetry), evals

### Takeaway
OpenTelemetry export is now universal (Claude SDK via environment variables, AI SDK via `@ai-sdk/otel`, Strands built in, AgentCore OTEL-native). The exception is the OpenAI Agents SDK, which still defaults to OpenAI's own trace backend. Evals ship first-party in Mastra, Strands and AgentCore. Vercel and OpenAI rely on partners.

### Cited Findings

**OpenAI Agents SDK**
- Guardrails: input guardrails run in parallel by default, so tokens and tools may already be consumed before a tripwire fires. Use `run_in_parallel=False` to block. Output guardrails run after completion. Tool guardrails wrap function tools.
- A guardrail "can call an external classifier directly; it does not need to run another agent".
— [Guardrails](https://openai.github.io/openai-agents-python/guardrails/)
- Tracing covers model calls, tools, guardrails and handoffs, and needs an OpenAI key or a custom processor. — [Models](https://openai.github.io/openai-agents-python/models/)
- A critique: the real lock-in points are hosted tools, server-side sessions and default tracing to OpenAI's backend. — [Beri](https://www.beri.net/article/openai-agents-sdk-alternatives-lock-in-runtime-migration) (opinion)

**Claude Agent SDK**
- Exports OTLP traces, metrics and logs via `CLAUDE_CODE_ENABLE_TELEMETRY=1`; traces also need `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1`.
- Prompt text and tool inputs are excluded by default.
- Cost and usage are reported on every `ResultMessage` (`total_cost_usd`, `modelUsage`).
— [Hosting](https://code.claude.com/docs/en/agent-sdk/hosting); [Agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)

**Strands**
- Tracing is built in ("traces every decision by default"), with OTel metrics, traces and logs. Guardrails "catch mistakes before they run". — [README](https://github.com/strands-agents/harness-sdk); [docs nav](https://strandsagents.com/latest/documentation/docs/)
- Strands Evals (v1.14.0, 16 Dec 2026) includes evaluators, detectors, simulators, red teaming, chaos testing, remote-trace evaluation and AgentCore evaluations. — [Strands docs](https://strandsagents.com/latest/documentation/docs/); [changelog](https://strandsagents.com/changelog/)

**AgentCore**
- Observability is OTEL-compatible. Evaluations run on sessions, traces and spans from Strands or LangGraph (OTel/OpenInference). Optimization does AI-generated prompt and tool-description changes with A/B tests through Gateway. — [What is AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)

**Vercel AI SDK 7**
- `@ai-sdk/otel` follows the latest GenAI semantic conventions. Integrations: Datadog, Langfuse, Braintrust, Raindrop, Sentry, Laminar and LangSmith. There is also a Node tracing channel, `ai:telemetry`.
- Per-step performance stats: time to first output and tokens per second.
- No first-party eval framework was mentioned.
— [AI SDK 7 blog](https://vercel.com/blog/ai-sdk-7)

**Mastra**
- Processors act as guardrails:
  - `UnicodeNormalizer`
  - `PromptInjectionDetector` (LLM-based, with a strategy option)
  - `LanguageDetector`
  - `SystemPromptScrubber`
  - `BatchPartsProcessor`
  - `ClassifierProcessor`
- Model-backed processors default to `errorStrategy: 'warn'` (fail-open) unless set to `'strict'`. — [Mastra guardrails](https://mastra.ai/docs/agents/guardrails.md)
- Evals: model-graded, rule-based and programmatic scorers, gates and verdicts, multi-turn evals, CI and Vitest integration, datasets and experiments. Tracing uses hierarchical spans, and Mastra platform observability adds trace intelligence and alerts. — [Mastra llms.txt](https://mastra.ai/llms.txt)

**LiteLLM Proxy**
- Guardrails (content filtering, PII masking) and observability callbacks (Langfuse, MLflow, Helicone). — [LiteLLM docs](https://docs.litellm.ai/docs/)

### Inferences
- Mastra's fail-open default for model-backed guardrails is a notable trap for a "robust" harness. Guardrails should fail closed by default.

### Gaps
- I did not verify which OTel semantic conventions the Claude Agent SDK and Strands emit, or whether they're compatible with AI SDK's GenAI conventions.

---

## 7. Support for non-LLM components (classifiers, decision models, rules) in the loop

### Takeaway
This is the most important late-2026 development for vian. "Decision models" have emerged as a model category: fast typed classifiers, such as TypeSafe AI's Jev and OpenAI's Decisions API on Luna. Vercel AI SDK now has a provider-neutral decision-model spec (`experimental_decide`, `decisionModel()` across nine providers). Mastra builds `Classifier` and `ClassifierProcessor` on it, and the Vercel and Mastra gateways route decisions as a modality. Elsewhere, non-LLM logic gets in mainly through guardrails, hooks, rules engines (AgentCore Policy / Dogwood-Cedar) and plain tools.

### Cited Findings

**Decision models as a category**
- Decision models are fast classifiers that pick among options with a confidence rating ("System One" models). TypeSafe's Jev created the category, and TypeSafe is valued at $7.6B; Jev 1.14 added images. — [TechCrunch, 22 Oct 2026](https://techcrunch.com/2026/10/22/openai-makes-its-jev-competitor-widely-available-as-decision-model-competition-heats-up/?type=AI)
- OpenAI's Decisions API was announced 29 Sep 2026 at DevDay and made available to all customers 22 Oct 2026. OpenAI cut response time from "one to three seconds to 100, 120, 180 milliseconds". Early users include Box, Datadog, Ramp and Speak. — [TechCrunch](https://techcrunch.com/2026/10/22/openai-makes-its-jev-competitor-widely-available-as-decision-model-competition-heats-up/?type=AI)
- Other reports put public beta at 6 Oct 2026, the endpoint at `POST /v1/decisions`, and the model at `gpt-6-luna`. — [techwyse](https://www.techwyse.com/news/platform-updates/openai-decisions-api-public-beta-gpt-6-luna-api-tiers); [The New Stack](https://thenewstack.io/openai-decision-api-luna/)
- The Decisions API wire format has question types `predicate` (probability), `choice` (2 to 255 choices) and `score` (2 to 10 ordered levels), with up to 400 questions per input, no streaming and a `refusal` answer type. Mastra Gateway exposes a compatible `/v1/decisions`. — [Mastra Gateway Decisions API](https://mastra.ai/docs/mastra-platform/gateway/api/decisions.md)

**Vercel AI SDK**
- `experimental_decide` "decides answers to named questions against one shared state using a decision model". Question types: `choice`, `score`, `box` (image regions) and `boolean` (probability required).
- Providers with `decisionModel()`: TypeSafe AI, Perplexity, OpenAI, Anthropic, Google, Google Vertex, HeyGen, Liquid and SubQ. Anthropic "adapts structured language-model output" rather than serving native decisions.
- The API is marked experimental "and may change in patch releases".
— [AI SDK decisions](https://ai-sdk.dev/docs/ai-sdk-core/decisions)
- `@ai-sdk/typesafe-ai` was first published 2026-09-16 (latest 3.0.57). — [npm registry](https://registry.npmjs.org/@ai-sdk/typesafe-ai)
- Vercel AI Gateway lists "decisions" as a modality. — [Vercel AI Gateway](https://vercel.com/docs/ai-gateway)

**Mastra**
- `Classifier` "asks a decision model one or more fixed-domain questions about shared state". It requires a `DecisionModelV4` and does not accept language models or `provider/model` strings. — [Mastra Classifier](https://mastra.ai/reference/classifier/classifier.md)
- `ClassifierProcessor` runs a classifier as an input/output processor. `onResult` can `abort()` (a tripwire) or `filter()`. "The classifier provides evidence … `onResult` owns application policy." — [Mastra ClassifierProcessor](https://mastra.ai/reference/processors/classifier-processor.md)

**OpenAI Agents SDK**
- Guardrails can call external classifiers directly. The guardrails docs link a "native OpenAI Decisions client example". — [Guardrails](https://openai.github.io/openai-agents-python/guardrails/)

**Claude Agent SDK**
- Hooks (`PreToolUse` etc.) run deterministic code in the app process and can deny calls. "auto" permission mode uses a model classifier for approvals. — [Permissions](https://code.claude.com/docs/en/agent-sdk/permissions); [Agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)

**Strands / AgentCore**
- AgentCore Policy provides "deterministic control" with rules in natural language or Dogwood (Cedar-compatible), enforced on every Gateway tool call. Strands Box uses default-deny Dogwood policies. — [What is AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html); [GitHub API org repos](https://api.github.com/orgs/strands-agents/repos)
- Strands steering and hooks can redirect the loop. — [README](https://github.com/strands-agents/harness-sdk)

**Google ADK 2.0**
- Graph nodes make deterministic routing first-class: "build deterministic agent workflows with more control over how tasks are routed and executed". — [adk.dev 2.0](https://adk.dev/2.0/)

### Inferences
- vian's "decision models" pillar has a ready-made provider-neutral interface to align with: the AI SDK `DecisionModelV4` spec and OpenAI Decisions-compatible wire format. Supporting both gives typed routing, guardrails and approvals with calibrated probabilities instead of parsing LLM text.
- None of the vendor agent SDKs (OpenAI, Claude, Strands) treat decision models as a first-class node type in the loop. They enter as tools, guardrails or hooks. That is a gap vian can fill.

### Gaps
- I found no primary pricing for OpenAI's Decisions API. One source's figure was garbled ("$.10 per 1M input tokens").
- I didn't verify whether Strands or AgentCore expose a decision-model abstraction, or whether Perplexity, Cloudflare or Amazon ship open-weight decision models. That claim came from a search summary only.

---

## 8. Known weaknesses and criticisms

### Takeaway
Each option has a distinct failure mode:
- **OpenAI:** version churn and OpenAI-centric features.
- **Claude Agent SDK:** a heavy subprocess per session, Claude-only by policy, and 0.x breaking patches.
- **Strands:** AWS-default gravity, plus naming and repo churn.
- **AI SDK:** a thin loop with DIY compaction, and many experimental flags.
- **Mastra:** beta durability and fail-open guardrails.
- **LiteLLM:** the March 2026 supply-chain compromise.
- **OpenRouter:** now owned by Stripe.

### Cited Findings

**OpenAI Agents SDK**
- v0 and v1 share a package name; there are breaking changes across alphas; sessions are incompatible between alphas. — [v1.0.0-alpha.7](https://github.com/openai/openai-agents-python/releases/tag/v1.0.0-alpha.7); [Pebblous](https://blog.pebblous.ai/blog/openai-agents-sdk-1-0-alpha-codex/en/)
- Non-OpenAI adapters are "best-effort, beta", and Responses-only features are lost off OpenAI. — [Models](https://openai.github.io/openai-agents-python/models/)
- Critics cite missing first-party long-term memory ([mem0](https://mem0.ai/blog/openai-agents-sdk-review), a vendor with a bias) and lock-in through hosted tools and tracing ([Beri](https://www.beri.net/article/openai-agents-sdk-alternatives-lock-in-runtime-migration)).

**Claude Agent SDK**
- One subprocess per session, 1 GiB RAM / 5 GiB disk / 1 CPU per agent "as a starting point", memory growth over long sessions, local-disk state lost on restart without `SessionStore`, best-effort mirroring, no session timeout. — [Hosting](https://code.claude.com/docs/en/agent-sdk/hosting)
- Multi-tenant leakage risk: settings, CLAUDE.md and auto-memory load from the filesystem unless disabled. — [Hosting](https://code.claude.com/docs/en/agent-sdk/hosting)
- No official support for non-Claude models. — [LLM gateway](https://code.claude.com/docs/en/llm-gateway)
- The permission model is complex (`canUseTool` is silently skipped for auto-approved tools). — [Permissions](https://code.claude.com/docs/en/agent-sdk/permissions)

**Strands**
- Bedrock is the default, and the SDK, Strands harness and AgentCore Harness boundary needed clarification from AWS. — [xenospectrum](https://xenospectrum.com/en/strands-harness-sdk-agentcore-boundary/)
- The TS repo was archived and folded into the monorepo, several satellite repos were archived, and version timelines are inconsistent across sources. — [GitHub API org repos](https://api.github.com/orgs/strands-agents/repos); [search summary of agenticwire/rywalker](https://rywalker.com/research/strands-agents)
- The Temporal integration is experimental. — [Temporal docs](https://docs.temporal.io/develop/python/integrations/strands-agents)

**AgentCore**
- 8-hour microVM lifetime cap and 15-minute idle timeout on Runtime. — [Lifecycle settings](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-lifecycle-settings.html)
- Evaluations support only Strands and LangGraph traces. — [What is AgentCore](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html)

**Vercel AI SDK**
- Many key features are experimental: `HarnessAgent` ("Expect breaking changes between releases"; v1 sessions cannot resume on v2), `experimental_decide`, approval secrets and sandbox options. — [Vercel changelog](https://vercel.com/changelog/program-agent-harnesses-with-ai-sdk); [WorkflowAgent](https://ai-sdk.dev/docs/agents/workflow-agent)
- Compaction is manual, and `prepareStep` lacks usage data according to a community report. — [AI SDK compaction search results](https://community.vercel.com/t/question-i-tried-to-implement-compaction/42071)
- Subagent tools can't use approvals. — [Subagents](https://ai-sdk.dev/docs/agents/subagents)
- Durability ties to the Workflow DevKit. Its portability outside Vercel is unverified.

**Mastra**
- Durable agents are beta. Temporal is "not ready for production use". — [Mastra durable agents](https://mastra.ai/docs/harness/durable-agents.md); [workflow runners](https://mastra.ai/docs/deployment/workflow-runners.md)
- Guardrail processors fail open by default (`errorStrategy: 'warn'`). — [Mastra guardrails](https://mastra.ai/docs/agents/guardrails.md)
- Plain-object tool definitions "silently fail to execute". — [Mastra docs](https://mastra.ai/docs)
- Very fast minor-version cadence (1.45 → 1.91 during 2026).

**LiteLLM**
- In March 2026 TeamPCP compromised the PyPI package with a credential-stealing backdoor after a Trivy compromise exposed the maintainer's PyPI token. Over 40k downloads of a compromised version were reported, and PyPI quarantined the package. Sources disagree on the affected versions (1.82.7/1.82.8 vs 1.107.0). The Docker proxy image was reported unaffected thanks to pinned dependencies. — [InfoQ](https://infoq.com/news/2026/03/litellm-supply-chain-attack/); [BleepingComputer](https://bleepingcomputer.com/news/security/popular-litellm-pypi-package-compromised-in-teampcp-supply-chain-attack); [NetSPI](https://www.netspi.com/blog/executive-blog/ai-ml-pentesting/litellm-supply-chain-compromise/)

**OpenRouter**
- Pending Stripe ownership (announced Aug 2026) raises vendor-neutrality questions, though the company says it will operate "same name, same product, same roadmap". — [Stripe newsroom](https://stripe.com/newsroom/news/stripe-agrees-to-acquire-openrouter); [Forrester](https://www.forrester.com/blogs/stripe-is-acquiring-openrouter-to-control-the-ai-consumption-layer/)

**Vercel AI Gateway**
- If a BYOK request fails it can fall back to Vercel's keys, and budgets are soft-cap. Strict provider-account use needs configuration. — [Vercel AI Gateway](https://vercel.com/docs/ai-gateway)

**Google ADK 2.0**
- Breaking changes to the agent API, event model and session schema. 2.0 sessions are readable only by ADK 1.28+. — [adk.dev 2.0 / dev.to](https://dev.to/peytongreen_dev/google-adk-20-is-now-stable-workflow-runtimes-breaking-changes-and-how-to-migrate-4ah8)

### Inferences
- For vian, a pattern holds across all these SDKs: whichever one you adopt as the single runtime, it will break your session format within about 12 months (OpenAI v0→v1, ADK 1→2, AI SDK HarnessAgent v1→v2, Mastra engine switching). Owning the session and checkpoint schema, and treating SDKs as adapters, is the main design lesson.
- Pin gateways and SDKs by hash: the LiteLLM incident shows the routing layer is a high-value supply-chain target, since it holds every provider key.

### Gaps
- I found no credible independent benchmark comparing these SDKs on reliability or latency in late 2026. Most "comparisons" found were vendor marketing.
- I didn't check whether LiteLLM's code quality and stability complaints (common in 2025) persist in late 2026.
