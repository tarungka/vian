# Agent loop robustness in production (as of December 2026)

Scope: how agent loops fail in production and the techniques that fix them. Written for "vian", a model-agnostic harness that must survive restarts. Research done 2026-12-21. Dates are given for each source. Sources from 2025 are marked **[2025]** so the report writer can weigh them as older.

Source quality: the primary sources are vendor engineering posts (Anthropic, OpenAI, Manus, Cognition, Temporal, Restate), Claude API docs and arXiv papers. Several findings come from practitioner blogs, open-source READMEs or search summaries. Those are labelled as such, and their thresholds are implementation choices, not standards.

---

## 1. Failure modes of agent loops

### Takeaway
The failures that come up most often are:
- the loop repeats itself (doom loops and step repetition);
- the context rots or overflows;
- the agent stops too early or claims it is done without checking;
- the agent loses state when the process crashes;
- provider and stream errors, which corrupt history if handled naively;
- prompt injection through tool results.

Most of these are harness problems, not model problems. Several sources say a better model alone will not fix them.

### Cited Findings

**Doom loops and repeated tool calls**
- In the MAST taxonomy, built from 150 traces (kappa 0.88) and extended to 1,642 annotated traces across 7 multi-agent frameworks, failures fall into 3 categories: specification/system design, inter-agent misalignment, and task verification/termination. "Step repetition" and "unaware of termination conditions" are named failure modes **[2025, March]**. — [Cemri et al., "Why Do Multi-Agent LLM Systems Fail?" arXiv 2503.13657](https://arxiv.org/abs/2503.13657)
- Secondary summaries say step repetition is the most common mode (17.14%), followed by reasoning-action mismatch (13.98%) and failing to ask for clarification (11.65%). They disagree on the category split: one gives 44.2/32.3/23.5%, another 41.8/36.9/21.3%. Check the paper before quoting these numbers. — [AgentSwarms summary](https://agentswarms.fyi/blog/why-do-multi-agent-llm-systems-fail); [Tacnode summary](https://tacnode.io/post/why-multi-agent-systems-fail)
- Doom loops still show up in shipped harnesses in late 2026:
  - An OpenCode issue from late November 2026 reports the agent re-running an identical tool call (same input, same output) with no doom-loop detection or circuit breaker. — [opencode issue #66693](https://github.com/anomalyco/opencode/issues/66693)
  - A QwenPaw bug says its detector only catches *failing* repeats, so successful identical repeats get through. — [QwenPaw #6116](https://github.com/agentscope-ai/QwenPaw/issues/6116)
- Models get around naive loop detectors by changing arguments slightly after a block, for example `INV-2291` → `inv-2291` / `2291` / `INV2291`, or adding trailing whitespace. Each variant produces a new fingerprint. The block message's own advice to "try a different approach" partly causes this. — [OpenRouter, "How to Stop an AI Agent Stuck in an Infinite Loop" (2026-11-12)](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)
- DeLoop (arXiv, Oct 2026) defines a loop as a repeated call with identical arguments that returns the same observation, and measures a "loop rate" across runs. — [DeLoop, arXiv 2610.19376](https://arxiv.org/pdf/2610.19376) (search-result summary only; full paper not read)

**Context overflow, context rot, and instruction fade**
- Context rot: as token count grows, the model's "ability to accurately recall information from that context decreases". Context is an "attention budget" with diminishing returns **[2025-09-29]**. — [Anthropic, "Effective context engineering for AI agents"](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- Instruction fade-out: the OpenDev terminal agent saw attention drift after about 15 tool calls, when system-prompt rules stopped being followed. Typical sessions overflowed after 15–20 turns before the authors added adaptive compaction (March 2026). — [Bui, "Building Effective AI Coding Agents for the Terminal", arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- Manus tasks average about 50 tool calls, so goals drift and "lost-in-the-middle" effects appear even with 128K+ windows **[2025-07-18]**. — [Manus, "Context Engineering for AI Agents"](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- "Few-shot rut": models imitate patterns already in their context. Manus's agent fell into a repetitive rhythm while reviewing 20 resumes, which caused drift and hallucination **[2025]**. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- Summary drift: summarizing earlier summaries piles up errors. OpenDev switched to regenerating summaries from the full history. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)

**Premature completion, one-shotting, unverified "done"**
Anthropic saw three failure modes on multi-context-window coding tasks **[2025-11-26]**. — [Anthropic, "Effective harnesses for long-running agents"](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)
- **One-shotting:** the agent "tended to try to do too much at once" and ran out of context halfway through a feature.
- **Premature completion:** later sessions saw existing progress and declared the job done.
- **Unverified completion:** features were marked done after unit tests or curl checks, even though they did not work end-to-end.

**Malformed tool calls and hallucinated tools**
- Harnesses see these in production: truncated JSON, trailing commas, single-quoted keys, stray text before the arguments, and tool names that do not exist. Responses vary:
  - Pydantic AI runs a `json-repair` pass before validation and warns that repair is heuristic. — [Pydantic AI "repair tool arguments"](https://pydantic.dev/docs/ai/harness/repair-tool-arguments/)
  - Speakeasy's Gram does "tool call healing". — [Speakeasy](https://www.speakeasy.com/docs/mcp/build/hosting/tool-call-healing)
  - Others fuzzy-match unknown names to real ones, or filter and log them. — [NeuroLink toolCallRepair](https://app.unpkg.com/@juspay/neurolink@13.20.7/files/dist/utils/toolCallRepair.js)
- A LangChain forum thread shows a provider rejecting the *next* request because a hallucinated, invalid function name was left in history. The workaround was to replace the name with a placeholder and insert a synthetic error so the model can correct itself. — [LangChain forum](https://forum.langchain.com/t/message-function-name-was-web-search-243532335-e-but-must-be-a-z-a-z-0-9-or-contain-underscores-dashes-and-non-consecutive-dots-with-a-maximum-length-of-256/2968)
- Proposed replay test cases include truncated JSON, empty answers, stray think blocks and nonexistent tool names (a proposal, not shipped). — [renfield issue #1776](https://github.com/ebongard/renfield/issues/1776)

**Provider errors, stream stalls, timeouts**
- How errors divide (Anthropic API, practitioner write-up that checked SDK behaviour on 2026-11-05):
  - **Do not retry; surface as a bug:** 400, 401, 403, 404, 413.
  - **Retry after `retry-after`:** 429.
  - **Retry with backoff, optionally fall back to another model for that turn:** 500 and 529 (overloaded).
  - **Connection errors:** treat like 5xx.
  - Rule of thumb: "4xx means change the request; 429/5xx mean wait and resend." — [Agentwright, DEV (Dec 2026)](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- SDK retry behaviour:
  - The Anthropic TypeScript SDK retries 408/409/429/5xx and connection errors 2 times by default, with exponential backoff. Its timeouts are retried too, so wall-clock time can reach `timeout × (maxRetries+1)`.
  - Stacking your own retry loop on top multiplies requests.
  - SDK retries only cover failures *before* the response starts. A mid-stream failure reaches your code. — [Agentwright, DEV](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- 429 means *your* limit; 529 means the provider is saturated for everyone. Several practitioners argue a 529 calls for failover more than backoff. A spend-cap 429 will keep failing however often you retry. — [Particula](https://particula.tech/blog/anthropic-529-overloaded-error-agent-retry-policy); [ContinuumCode](https://continuumcode.ai/guides/llm-failover/); [Smouter](https://smouter.ai/blog/llm-api-fallbacks) (vendor/practitioner blogs; they disagree on retry counts)
- Stream stalls: use a short time-to-first-token timeout, then an idle timeout between chunks (one source suggests 30–60 s). Treat a stall as a failure to retry or fail over. — [LearnBackend](https://learnbackend.com/guides/llm-api-retries-timeouts-fallbacks/); [Infro](https://infro.io/guides/llm-failover-patterns) (practitioner)
- Tool timeouts: fixed `subprocess` timeouts killed long-running dev servers in OpenDev. Activity-based idle timeouts plus PTY execution fixed that, and process-group kills prevent orphaned children. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)

**Partial side effects and lost state on crash**
- "Never store a half-finished assistant message. A partial `tool_use` block has incomplete input, and running it is a bug." Retry model calls only; tool calls run once, outside any retry. — [Agentwright, DEV](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- **Most relevant to vian's lost-state problem:** IBM researchers injected crashes at LLM-call boundaries on TauBench and AppWorld (2026-11-30).
  - Resuming without a conversation snapshot passed only 78% (TauBench) and 95% (AppWorld) of runs.
  - Successful recoveries cost 22–25% more tokens, and the cost grew with crash depth. Most of the extra was re-work.
  - The failures came from information that lived *only* in the lost dialogue. Resetting the world did not help.
  - A conversation snapshot that included tool results recovered **losslessly at every crash depth**: same outcome, token count and LLM call sequence.
  - A VM snapshot was also faithful and kept work never recorded in a tool result.
  - Whether conversation-level recovery is enough "is a property of the workload". — [Suneja et al., "Measuring Session State Recovery for Crashed LLM Agents", arXiv 2612.00477](https://arxiv.org/abs/2612.00477)

**Runaway cost**
- OpenRouter demo (Nov 2026): adding doom-loop detection cut tool calls from 314 to 64 and spend from $0.29 to $0.05 across 18 runs. — [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)
- Without cache hits, the full-history-resend loop is quadratic in bytes sent. "When we get cache hits, sampling the model is linear rather than quadratic" (2026-01-23). — [OpenAI, "Unrolling the Codex agent loop"](https://openai.com/index/unrolling-the-codex-agent-loop)
- Manus measured an input:output token ratio of about 100:1. Cached input was about 10× cheaper ($0.30 vs $3/MTok on Sonnet), so KV-cache hit rate is "the single most important metric" **[2025]**. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)

**Prompt injection via tool results**
- The Dual-LLM pattern (privileged planner + quarantined reader with no tools) stops injected tool *calls*. It does not stop injected *content* inside values the plan later uses. — [Willison on CaMeL (2025-04-11)](https://simonwillison.net/2025/Apr/11/camel/); [Type-restricted privilege separation, arXiv 2509.25926](https://arxiv.org/html/2509.25926v1)
- CaMeL (Google DeepMind, 2025): the P-LLM writes restricted Python and Q-LLM outputs become capability-tagged variables. It "eliminates nearly all prompt injection attacks in AgentDojo" with comparable task performance **[2025]**. — [CaMeL, arXiv 2503.18813](https://arxiv.org/abs/2503.18813)
- Follow-ups in late 2026:
  - CaMeL extended to multi-agent systems. — [arXiv 2610.05640](https://arxiv.org/pdf/2610.05640)
  - CaMeL with temporal-logic verification. — [CaMeLoT, arXiv 2609.18674](https://arxiv.org/pdf/2609.18674)
  - (titles and abstracts only)
- Codex's sandbox applies only to its own shell tool. "Other tools, such as MCP tools, are not sandboxed by Codex and must enforce their own guardrails." — [OpenAI Codex loop post](https://openai.com/index/unrolling-the-codex-agent-loop)

**Goal drift and context conflicts across sub-agents**
- Cognition's Flappy Bird example: parallel sub-agents without shared context built a Mario-style background and a mismatched bird. Their principles are "Share context, and share full agent traces" and "Actions carry implicit decisions, and conflicting decisions carry bad results" **[2025-06-12]**. — [Cognition, "Don't Build Multi-Agents"](https://cognition.com/blog/dont-build-multi-agents)
- In OpenDev, sub-agents that shared the main agent's tools caused context pollution and conflicting todo updates. Restricting tools per role and adding explicit stop conditions fixed it. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)

### Inferences
- The failures fall into two layers, which suggests a layered design for vian:
  - **Transport layer:** provider errors, stalls and malformed output. These belong in the model adapter.
  - **Trajectory layer:** loops, drift, premature completion, context rot and cost. These belong in the engine and policies.
- The crash-recovery paper argues for journaling **each completed LLM response and each tool result** as the minimum durable unit. Restarting from a summary alone costs about 5–22% task success and more than 20% extra tokens.

### Gaps
- Public post-mortems of production agent loops (named companies, quantified impact) were not found. Most evidence is engineering blogs, GitHub issues and papers.
- Prompt-injection rates seen in deployed coding agents were not found.

---

## 2. Techniques that solve them

### Takeaway
The proven toolkit is:
- fingerprint-based loop detection with an escalation ladder;
- hard step, cost and wall-clock budgets enforced outside the model;
- retries that live only around model calls, with classified errors and model failover;
- repair-then-validate for tool arguments, with errors fed back as tool results;
- idle watchdogs on streams and tools;
- idempotency keys derived from tool-call or step IDs;
- a journal written after every step (durable execution);
- tiered context management, from cheap to expensive.

### Cited Findings

**Loop and repetition detection**
- OpenDev:
  - Each call is hashed as MD5 of tool name + arguments, kept in a sliding window of the last 20 calls.
  - 3 or more repeats trigger a system warning and **execution is skipped**. A recurrence after the warning pauses for user approval.
  - Rationale: "injected text can be ignored, but an execution halt cannot."
  - Simple repeat counts were too coarse; exact (tool, args) fingerprints caught loops much earlier.
  - An "exploration spiral" detector fires at 5+ consecutive reads. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- OpenRouter Agent SDK (Nov 2026):
  - Fingerprints use the tool name and *canonicalized* args (key order normalized). A repeat counts only after the model has seen the previous result.
  - Default ladder: observe at streak 2, block at 3, stop at 6. Optional rungs are `steer` (nudge) and `escalate` (run the next turn on a stronger model).
  - A per-tool `loopKey` normalizes arguments, e.g. stripping non-digits from an invoice ID. Setting it to `false` disables detection for polling tools.
  - A separate counter tracks consecutive failures regardless of arguments.
  - Server-side credit limits hold even when agent code has bugs.
  - When a call is blocked, it returns a tool error saying another try won't help. Most runs then wrote a final answer. — [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)
- Tool-design advice: return errors that tell the model what to do next, and never tell it to "retry until success". — [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)

**Step and cost budgets, stop conditions**
- Use `stopWhen: [stepCountIs(N), maxCost($), () => failuresInARow >= 5]`. An optional final turn with tools disabled lets the model summarize after a cap fires. — [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)
- OpenDev's loop ends on a final text response with no tool calls, or on a safety cap (iteration cap plus cooperative cancellation). Completion is deferred while todo items remain or user messages are queued. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)

**Retries, backoff, model fallback: where they live**
- Retry *model* calls only. Never put a side-effecting tool call inside a retry. — [Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- Own the retry policy in one place: disable SDK retries or don't add your own on top. — [Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- Use one deadline that covers the request plus all retries. — [LearnBackend](https://learnbackend.com/guides/llm-api-retries-timeouts-fallbacks/)
- For a mid-stream failure, either discard the partial turn and resend the same request (history is unchanged because the assistant message is committed only after the stream completes), or surface the partial output marked incomplete. — [Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- Durable engines can own the retry policy. Temporal runs LLM calls and tool calls as Activities with retry policies, while the Workflow "never calls the LLM or any external service directly". — [Temporal AI reference architecture](https://go.temporal.io/platform-hub/ai-engineering/ai-reference-architecture); [Temporal × Vercel AI SDK (2026-01-20)](https://temporal.io/blog/building-durable-agents-with-temporal-and-ai-sdk-by-vercel)
- OpenRouter's `escalate` rung is a trajectory-level fallback: switch to a stronger model when stuck. This is different from transport-level fallback on 529. — [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)

**Structured-output and tool-call repair**
- Layered approach:
  1. Use strict or constrained decoding where the provider supports it.
  2. Otherwise run a heuristic JSON repair, then schema validation.
  3. On failure, feed the validation error back as a tool error so the model retries.
  4. Fuzzy-match or reject unknown tool names.
  — [Pydantic AI](https://pydantic.dev/docs/ai/harness/repair-tool-arguments/); [Speakeasy tool-call healing](https://www.speakeasy.com/docs/mcp/build/hosting/tool-call-healing); [PromptLayer](https://blog.promptlayer.com/how-to-fix-bad-tool-arguments/) (practitioner/library docs; no benchmark of repair reliability found)
- OpenDev's edit tool: a two-pass matcher caused many "content not found" errors; 9 progressively relaxed matchers fixed most of them. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)

**Tool-error feedback**
- On tool failure, return `tool_result` with `is_error: true` rather than throwing out of the loop. — [Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- Keep failed actions and stack traces in context so the model "updates its beliefs". Manus calls error recovery one of the clearest signs of real agentic behaviour **[2025]**. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- OpenDev:
  - 6 error categories (permission, not found, edit mismatch, syntax, rate limit, timeout), each with a recovery template.
  - A budget of 3 nudges per error sequence, then the failure is accepted.
  - Reminders injected as **user-role** messages worked better than system-role ones.
  - Nudges are capped: incomplete-todo nudges at most 2, error nudges at most 3. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)

**Idle watchdogs and cancellation**
- Activity-based idle timeouts (not fixed wall-clock), PTY execution, and process-group kill. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- A bounded queue for user follow-ups (maxsize 10) lets users steer mid-run; cancellation is cooperative. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- Restate supports cancel, pause, resume and restart of a running agent, with per-call visibility in its UI. — [Restate AI docs](https://docs.restate.dev/ai)

**Idempotency keys**
- Use the `tool_use` block's `id` as the idempotency key for side-effecting tools, e.g. `ON CONFLICT DO NOTHING` or a payment API's idempotency key. — [Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)
- Practitioner guidance: derive keys from `(workflow_id, step_id)` for non-idempotent calls. — [Zylos durable execution patterns (2026-02-17)](https://zylos.ai/research/2026-02-17-durable-execution-ai-agents/) (practitioner)

**Durable checkpoint per step (journaling and replay)**
- Core mechanism: record every external call in a history. On recovery, re-run the workflow function and serve completed calls from history.
- Orchestration code must be deterministic. Direct LLM, HTTP or DB calls outside steps cause `NondeterminismError` or silent drift on replay. — [Matthew Wong](https://www.matthewswong.com/en/blog/durable-execution-ai-agent-workflows/); [Cadenya comparison](https://cadenya.com/other-content/durable-execution-for-ai-agents) (practitioner)
- How each engine does it:
  - **Temporal:** Workflow + Activities.
  - **Restate:** journal kept in the Restate server; handler replay.
  - **DBOS:** library that checkpoints to Postgres or SQLite.
  - **Inngest:** memoizes each step. — [Cadenya](https://cadenya.com/other-content/durable-execution-for-ai-agents); [Restate AI docs](https://docs.restate.dev/ai)
- Restate: SDK integrations make "model calls and tool calls durable steps", adding milliseconds per step. After a crash, only in-flight steps re-run, so "completed model calls aren't paid for twice". It suspends while waiting on a human, webhook or timer, including on Lambda. Integrations: Vercel AI SDK, OpenAI Agents SDK, Google ADK, Pydantic AI, LangChain. — [Restate AI docs](https://docs.restate.dev/ai)
- Temporal Agent Kit/Harness (2026-08-20, updated 2026-12-15, pre-public-preview):
  - Wraps an inner SDK's loop. "Every agent built with the harness is a Temporal Workflow."
  - One turn invokes the inner loop once.
  - A layered tool-approval policy pauses durably, for hours or days.
  - A replayable structured AgentEvents stream.
  - Typed agent interfaces, durable "Code Mode", and callback tools. — [Temporal blog](https://temporal.io/blog/temporal-agent-harness-durable-agent-infrastructure)
- A third-party guide says the Temporal × OpenAI Agents SDK integration reached GA on 2026-03-23 (unverified against Temporal). — [DEV guide](https://dev.to/jangwook_kim_e31e7291ad98/temporal-for-ai-agents-durable-execution-guide-2026-9hf)
- Checkpoint after every completed turn so a resume sees earlier tool results. — [Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6). Measured support: a snapshot including tool results gives lossless recovery. — [arXiv 2612.00477](https://arxiv.org/abs/2612.00477)

**Human escalation and "stop and ask"**
- Temporal's human approval uses Signals; Workflows block until the decision arrives. — [Temporal AI cookbook](https://docs.temporal.io/ai-cookbook)
- Temporal's harness approval policy is layered, changeable at runtime, scoped to tools or sessions, and extensible with custom predicates, e.g. `ToolApprovalPolicy.allow_inherently_safe()`. — [Temporal](https://temporal.io/blog/temporal-agent-harness-durable-agent-infrastructure)
- OpenDev escalates a repeated doom loop to the user (allow once, or break with guidance). — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- MAST lists "failing to ask for clarification" as a top failure mode. — [AgentSwarms summary](https://agentswarms.fyi/blog/why-do-multi-agent-llm-systems-fail)

**Context compaction strategies, cheapest first**
- **Tool-result clearing** is the "safest lightest touch" form **[2025-09]**. — [Anthropic context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- Claude API context editing (beta header `context-management-2025-06-27`):
  - `clear_tool_uses_20250919` defaults: trigger 100k input tokens, keep 3 tool uses. Also `clear_at_least` (so a clear is worth the cache invalidation), `exclude_tools` and `clear_tool_inputs`.
  - `clear_thinking_20251015` must be listed first in the edits array.
  - It pairs with the memory tool `memory_20250818`; the API warns Claude to save notes before clearing.
  - Server-side compaction is `compact_20260112` and is recommended for most long-running conversations.
  - The old SDK `compaction_control` (100k threshold) is deprecated, and removed in Python SDK v1.0.
  — [Claude API docs: Context editing](https://platform.claude.com/docs/en/build-with-claude/context-editing)
- **OpenAI:** Codex checks `auto_compact_limit`. The `/responses/compact` endpoint returns a replacement item list with an opaque, encrypted `type=compaction` item; it replaced an earlier manual `/compact` summary (2026-01). — [OpenAI Codex loop](https://openai.com/index/unrolling-the-codex-agent-loop). A blog reports that native Responses compaction shipped in March 2026 (secondary). — [search summary via Daniel Vaughan's Codex notes](https://codex.danielvaughan.com/2026/04/16/codex-cli-context-compaction-tuning-long-sessions/)
- **OpenDev's 5-stage ladder** (by context use):
  - 70%: warn.
  - 80%: mask observations to about 15-token pointers.
  - 85%: prune outside the recency window.
  - 90%: keep only the most recent outputs.
  - 99%: full LLM summary; history archived to a file, with an artifact index and the archive path kept.
  - Tool outputs over 8,000 chars are offloaded to files with a 500-char preview.
  - Results: about 54% lower peak observation context; sessions went from 15–20 to 30–40 turns; stable prompt caching cut cached input cost by about 88%.
  — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- **Restorable compression:** drop page or document content but keep the URL or path, using "the file system as the ultimate context" **[2025]**. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- **Claude Code compaction** keeps architectural decisions, unresolved bugs and implementation details, plus the 5 most recently accessed files. Maximize recall first, then precision **[2025]**. — [Anthropic](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- **Cognition** fine-tuned a smaller model dedicated to compressing history; they call it "hard to get right" **[2025]**. — [Cognition](https://cognition.com/blog/dont-build-multi-agents)
- **Research, 2026:**
  - Compaction is the dominant approach, and should be triggered well before the window fills (summary of a paper). — [Slipstream, arXiv 2605.08580](https://arxiv.org/pdf/2605.08580)
  - Synchronous compaction puts summarization on the critical path and hurts prefix-cache reuse. — [Microsoft Research, CompactionBench](https://microsoft.com/en-us/research/publication/benchmarking-long-horizon-agent-context-compaction-with-compactionbench)
  - Further work (titles/abstracts only): [Source-judged compaction, arXiv 2610.20927](https://arxiv.org/pdf/2610.20927); [CompAct-Bench, arXiv 2611.25673](https://arxiv.org/pdf/2611.25673); [Context Compaction Theory, arXiv 2608.01326](https://arxiv.org/pdf/2608.01326)
- **Unverified practitioner thresholds:** Codex compacts at about 90% and Claude Code at about 89%. — [search summary; personal PDF](https://codex.danielvaughan.com/premium-pdfs/08-context-compaction-and-memory.pdf)

**KV-cache-aware loop design**
- Keep the prompt prefix stable (no timestamps), keep context append-only with deterministic serialization, and **mask tools via logits/state machine instead of adding or removing them** mid-task **[2025]**. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- Codex keeps requests fully stateless (no `previous_response_id`). Config changes mid-conversation are appended as new messages to protect the cache prefix. MCP tools must be enumerated in a stable order; an ordering bug caused cache misses. — [OpenAI](https://openai.com/index/unrolling-the-codex-agent-loop)

**Guardrail placement**
- Enforce capability limits **by schema, not runtime check**: "The Planner cannot write because write tools do not exist in its schema." — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- Put approval policies around tool execution (Temporal harness). Put budgets server-side at the gateway or key (OpenRouter). Sandbox per tool (Codex). — [Temporal](https://temporal.io/blog/temporal-agent-harness-durable-agent-infrastructure); [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/); [OpenAI](https://openai.com/index/unrolling-the-codex-agent-loop)
- For injection: Dual-LLM or CaMeL-style privilege separation with capability tags on data derived from untrusted tool output. — [CaMeL](https://arxiv.org/abs/2503.18813)

**Verification and self-check**
- Anthropic: end-to-end testing via browser automation "as a human user would"; a JSON feature list where agents may only flip `passes`; and the rule "It is unacceptable to remove or edit tests". — [Anthropic harnesses](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)
- OpenAI Codex long-horizon run: validation commands at every milestone, plus a "Stop-and-fix rule: if validation fails, repair before moving on". — [OpenAI, "Run long horizon tasks with Codex"](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex)
- OpenDev: self-critique on every thinking step was too slow, so it runs only at the HIGH thinking level. — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)

### Inferences
- **Retry placement:** transport retries and 529 failover belong in the provider adapter, since they need per-provider error knowledge. The engine should only see "turn succeeded / turn failed after policy". Trajectory-level escalation (switch model when stuck, ask a human) belongs in the engine. This combines the Agentwright and OpenRouter evidence; no single source states it as a standard.
- **Journal boundary:** for a durable model-agnostic harness, journal *after* each fully received model response and *after* each tool result, keyed by `(run_id, step_no)`. Commit an assistant message only when its stream completes. This matches the Temporal and Restate designs and the crash-recovery paper.
- **Loop detection** should fingerprint normalized args, count only repeats where the model has seen the prior result, block (not just warn) at about 3, and keep a separate consecutive-failure counter. Per-tool exemptions are needed for polling tools.

### Gaps
- No authoritative benchmark comparing JSON-repair strategies against constrained decoding.
- No official numbers for Claude Code's internal loop limits or compaction trigger. Only practitioner estimates were found.
- No official retry-count guidance from providers beyond SDK defaults.

---

## 3. How long-horizon agents (2025–2026) keep loops healthy over hours

### Takeaway
Every leading system relies on **external durable artifacts**: spec, plan or milestone files, todo lists, progress logs and git. It **restarts or compacts** context instead of trusting one long transcript. It uses **sub-agents for context isolation, not for splitting decisions**. And it **verifies at each milestone**. Publicly reported runs reach about 25 hours (Codex) using these techniques.

### Cited Findings
- **Anthropic (Claude Agent SDK)** **[2025-11-26]**:
  - An initializer agent writes `init.sh`, `claude-progress.txt`, an initial git commit and a JSON feature list (200+ features, all failing at first).
  - Each coding session runs a fixed restart routine: `pwd`, read git log and progress, pick the highest-priority unfinished feature, run `init.sh` and a smoke test *before* new work, then end with a clean commit and a progress update.
  - Initializer and coder differ only in their first user prompt.
  - JSON was chosen over Markdown because the model is less likely to overwrite it inappropriately.
  — [Anthropic](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)
- **OpenAI Codex** (GPT-5.3-Codex, Extra High reasoning; post undated, early 2026):
  - About 25 hours uninterrupted, about 13M tokens, about 30k LOC.
  - Files used: `prompt.md` (frozen spec with "done when"), `plans.md` (milestones with acceptance criteria and validation commands), `implement.md` (runbook) and `documentation.md` (status and audit log).
  - Durable markdown memory is "the most important technique".
  - Plus plan mode, skills, automations and git worktrees.
  — [OpenAI developers blog](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex)
- **Codex loop mechanics** (2026-01-23): stateless requests, encrypted reasoning items carried forward (works under ZDR), and compaction via `/responses/compact`. — [OpenAI](https://openai.com/index/unrolling-the-codex-agent-loop)
- **Manus** **[2025-07]**: `todo.md` recitation pushes objectives into recent context; the file system is used as memory; errors are kept in context; tools are masked rather than removed. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- **Anthropic context engineering** **[2025-09]**: structured note-taking (todo list, NOTES.md, memory tool); sub-agents return distilled summaries of about 1,000–2,000 tokens; just-in-time retrieval via glob, grep and head/tail; CLAUDE.md loaded up front. — [Anthropic](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
- **Cognition (Devin)** **[2025-06]**: prefers a single-threaded linear agent with full trace sharing, plus a dedicated compression model for long tasks. — [Cognition](https://cognition.com/blog/dont-build-multi-agents)
- **OpenDev** (2026-03):
  - A read-only Planner sub-agent whose plan has 7 sections (goal, context, files to modify, new files, steps, verification criteria, risks).
  - Sub-agents get fresh history, reduced dependencies and schema-filtered tools; only the main agent manages todos.
  - A state-machine approach to plan mode was brittle (the agent got stuck read-only).
  - Episodic memory is regenerated every 5 messages.
  — [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3)
- **Claude Code practitioner reports** (unverified): tools are split into "compactable" (reads, shell, grep, glob, fetch, edits) and non-compactable; autonomous runs of 72+ hours are claimed. — [Medium](https://medium.com/@pbellapu09/how-claude-code-manages-infinite-sessions-without-blowing-the-context-window-8bccb35387fe); [DEV](https://dev.to/builtbyzac/context-window-management-in-long-autonomous-claude-code-runs-1p5b)
- **Restart from history vs from scratch:** on tasks that failed even without a crash, a history-free restart sometimes *succeeded* by abandoning the failing trajectory. — [arXiv 2612.00477](https://arxiv.org/abs/2612.00477)

### Inferences
- A deliberate "restart from artifacts" step works as a recovery tool and as a cure for doom loops and rot, not just for crash handling. Vian could offer it as an escalation rung: when a doom loop or drift is detected, start a fresh context from plan, progress and git state.
- The shared design across Anthropic, OpenAI and Manus treats the plan and progress file as the source of truth and the transcript as disposable cache. That fits a durable harness well: journal the artifacts and steps, and treat the context window as something rebuilt from them.

### Gaps
- No primary 2026 write-ups were found for Cursor Background Agents, Devin 2026, OpenHands or Deep Research loop internals in this pass. They should come from the harness-survey notes if covered there.
- Official Claude Code compaction and sub-agent internals for 2026 were not checked against Anthropic docs.

---

## 4. Evaluating loop robustness

### Takeaway
Capability benchmarks measure *whether* the agent can do the task. Reliability is better captured by **pass^k** (all k tries succeed), **METR time horizons**, crash-injection recovery metrics, and in-house **record/replay with fault injection** at the provider and tool boundary.

### Cited Findings
- **tau-bench pass^k:** the probability that all k independent attempts succeed. In the retail domain, pass^8 fell below 25%, showing that consistency drops as k grows **[2024 benchmark]**. — [decodethefuture benchmark roundup](https://decodethefuture.org/en/ai-agent-benchmarks-2026/) (secondary)
- **METR time horizon:**
  - TH1.1 (2026-01-29) gave a post-2023 doubling time of 131 days, versus 165 days under TH1. — [METR, Time Horizon 1.1](https://metr.org/blog/2026-01-29-time-horizon-1-1/)
  - Secondary trackers cite a November 2026 METR update of about 3.61 months, and 1.65 months on the TH2 verifiable subset. Unverified against METR's own site. — [AI 2027 Tracker](https://ai2027-tracker.com/predictions/metr-doubling/); [Pebblous summary](https://blog.pebblous.ai/report/metr-time-horizon-eval-cost-2026-11/en/)
- **Crash-recovery metric:** the IBM paper measured success rate, token overhead and LLM-call-sequence fidelity after crashes injected at LLM-call boundaries on TauBench and AppWorld, using a deterministic self-hosted inference setup. It is a directly reusable method for testing vian's durability claims. — [arXiv 2612.00477](https://arxiv.org/abs/2612.00477)
- **Loop rate** as a metric: DeLoop. — [arXiv 2610.19376](https://arxiv.org/pdf/2610.19376). Doom-loop stop-reason telemetry: OpenRouter's `doom_loop` / `max_turns` / `complete` session-end reasons. — [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)
- **Record/replay and fault injection tools (2026, open source, maturity unverified):**
  - agent-replay-harness: strict replay plus swapping in a tool response. — [repo](https://github.com/jhonydasilva/agent-replay-harness)
  - agent-replay: injects tool_timeout, malformed_tool_output and rate_limit; offline CI gate. — [repo](https://github.com/shashank11yadav/agent-replay)
  - Samsara: seeded fault schedules and certificates. — [repo](https://github.com/Maher-Reven/samsara)
  - pi-mock: mocks Anthropic, OpenAI and Google APIs with rate-limit and overload injection. — [repo](https://github.com/sshkeda/pi-mock)
  - AgentCheck: reproduce, intervene, mitigate over MCP. — [arXiv 2607.11098](https://arxiv.org/pdf/2607.11098)
  - Fault injection for multi-agent systems. — [arXiv 2608.24271](https://arxiv.org/pdf/2608.24271)
- **Compaction-specific benchmarks:** CompactionBench (Microsoft Research) and CompAct-Bench (arXiv 2611.25673). — [MSR](https://microsoft.com/en-us/research/publication/benchmarking-long-horizon-agent-context-compaction-with-compactionbench); [arXiv](https://arxiv.org/pdf/2611.25673)
- **Terminal-Bench:** search found references to Terminal-Bench 2.1 and a leaderboard listing "4.0". Version naming was not confirmed. — [decodethefuture](https://decodethefuture.org/en/ai-agent-benchmarks-2026/)
- **Error recovery** is "underrepresented in academic work and benchmarks" **[2025]**. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)

### Inferences
A practical test plan for vian:
1. A **scripted/fake model adapter** that emits canned turns: malformed JSON, unknown tool, repeated identical call, partial stream then stall, 429, 529.
2. **Crash injection** at every journal boundary, asserting an identical LLM-call sequence after resume. This is the IBM method.
3. **pass^k** on a small internal task set, to track consistency.
4. **Loop-rate and stop-reason dashboards** in production.

### Gaps
- Current (Dec 2026) official Terminal-Bench, SWE-bench Verified/Pro and tau²-bench leaderboard figures were not checked. Use primary leaderboards if numbers are needed.
- No industry-standard "loop robustness" benchmark exists. The evidence is spread across loop rate, pass^k, crash-recovery and compaction benchmarks.
