# The systems around an agent loop: context and memory, thinking, verification, evaluation, observability, and failure taxonomy (as of 2026-12-21)

Scope note: these notes add to three existing files, which they do not repeat:
- `reports/Agent loop architecture.md`
- `research_notes/Agent loop architecture/thinking_in_the_loop.md` (TITL)
- `research_notes/Agent loop architecture/loop_robustness.md` (LR)

Where those files already cover a topic in depth, the notes point to them as "see TITL §n" or "see LR §n" and add only new material. Vendor doc pages carry no publication dates, so "as of 2026-12-21" means "what the live page said that day". Anything older is dated in place. Some draft Mermaid diagrams appear under Inferences. They are my own syntheses of the cited mechanisms, not copied from sources.

---

## 1. Context engineering inside the loop: what goes in the prompt, caching, offloading, compaction, context rot, memory tiers

### Takeaway
Each loop step re-sends the whole prompt, in this order: tools, then system, then messages. The cheapest loop keeps that prefix byte-stable and only appends, so prompt caching makes each step cost roughly linear instead of quadratic. When context grows, harnesses use a ladder of tools from cheap to expensive:
1. offload big tool outputs to files;
2. clear old tool results or old thinking;
3. summarize ("compaction");
4. restart from durable notes or memory.

Context rot is measurable. Chroma tested 18 models and all of them degraded as input length grew. On LongMemEval, a focused 300-token prompt beat a full 113k-token prompt. So "it fits in the window" is not the same as "the model will use it well".

### Cited Findings

**What is in the prompt every step, and in what order (Anthropic)**
- The cache prefix is built in a fixed order: "Cache prefixes are created in the following order: `tools`, `system`, then `messages`." Caching covers the prefix "up to and including the block designated with `cache_control`". — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- A change at one level invalidates that level and everything after it. Changing tool definitions invalidates tools, system and messages. `tool_choice` and adding or removing images invalidate system and messages. Changes to thinking parameters or effort have model-specific effects. Dropping thinking blocks invalidates system and messages. — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- To change instructions mid-conversation without breaking the cache, use a mid-conversation system message (`{"role": "system"}`) instead of editing the top-level system prompt. — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- "Cache remains valid when only tool results are provided as user messages." This is the normal loop step. — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)

**Prompt caching mechanics and prices**
- Anthropic:
  - Up to **4 cache breakpoints**. Automatic caching uses one slot, so sending 4 explicit breakpoints plus automatic caching returns a 400.
  - Lookback checks at most **20 positions** per breakpoint. A run of consecutive `tool_use` blocks counts as one position, and so does a run of consecutive `tool_result` blocks.
  - Default TTL is **5 min**, refreshed free on every hit and counted from the start of the request. `"ttl": "1h"` is optional. 1-hour entries must come before 5-minute entries.
  - — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- Anthropic prices, as multiples of base input price:
  - 5-minute write: **1.25×**. 1-hour write: **2×**.
  - Read: **0.1×** by default, **0.05×** on Opus 5.5 and Sonnet 5.5, **0.025×** on Fable/Mythos 5.1–5.2.
  - Worked example (Opus 5.5, $4/MTok base): $5 per MTok for a 5-minute write, $8 for a 1-hour write, $0.20 for a read.
  - Minimum cacheable prefix: 512 tokens on 5.x models, up to 4,096 tokens on Opus 4.5/4.6 and Haiku 4.5. A prompt below the minimum is simply not cached, with no error.
  - Accounting: `total_input_tokens = cache_read_input_tokens + cache_creation_input_tokens + input_tokens`.
  - — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- Thinking blocks "cannot be cached directly with `cache_control`". They are cached along with the assistant turns that contain them, and count as input when read from cache. — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- OpenAI:
  - Caching is automatic by default, with a discount on cached input of "up to 95%".
  - GPT-5.6+ caches a prefix of at least 1,024 tokens, with the implicit breakpoint at the end of the latest eligible message. GPT-5.5 uses 2,048-token intervals.
  - "Cache reuse requires the entire rendered prefix to match."
  - `prompt_cache_key` influences routing but does not guarantee a hit. On GPT-5.6+ it is mainly for accounting.
  - Retention: `prompt_cache_options.ttl` is `"30m"` (default) or `"12h"` on GPT-5.6+. Older models use `prompt_cache_retention` `in_memory` or `24h`.
  - Usage field: `usage.input_tokens_details.cached_tokens`.
  - Best practice: put "stable developer instructions and shared reference material first", put timestamps and user data later, and append messages instead of rewriting them.
  - — [OpenAI: Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)
- Why caching matters for loops: with cache hits, "sampling the model is linear rather than quadratic" (OpenAI Codex, 2026-01-23). Manus measured an input:output ratio of about 100:1 and called KV-cache hit rate "the single most important metric" **[2025]**. — see LR §1 ([OpenAI](https://openai.com/index/unrolling-the-codex-agent-loop); [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus))

**Tool-result truncation and offloading**
- OpenDev offloads tool outputs over 8,000 chars to files and keeps a 500-char preview in context (2026-03). Manus uses "restorable compression": drop the content, keep the URL or path, and treat the file system as "the ultimate context" **[2025]**. — see LR §2 ([arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3); [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus))
- Anthropic memory tool `view`: Claude's tool description says it "truncates the text view of files longer than 16,000 characters". The docs also suggest capping how many characters `view` returns and letting Claude page with `view_range`. This is the same paging pattern applied to memory. — [Anthropic: Memory tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)

**Context editing (clearing rather than summarizing)**
- `clear_tool_uses_20250919` defaults to a 100k-token trigger and keeps the last 3 tool uses, with options `clear_at_least`, `exclude_tools` and `clear_tool_inputs`. `clear_thinking_20251015` must be listed first. — see LR §2 ([Anthropic: Context editing](https://platform.claude.com/docs/en/build-with-claude/context-editing))

**Compaction (summarizing): what is summarized, when, what is kept**
- Anthropic now offers three ways to compact:
  - **(a) On demand.** Beta header `compact-2026-09-04` plus a top-level `compaction` parameter. You decide when, and you put the returned block first in `messages`. It can keep recent turns word for word and run in the background. It is "recommended wherever it is available".
  - **(b) At a token threshold.** The API decides inside an ordinary request.
  - **(c) Your own summarizer.**
  - Only (a) keeps the kept turns' thinking valid on preserved-thinking models. With your own summarizer, that thinking "fails the prefix check".
  - — [Anthropic: Compaction overview](https://platform.claude.com/docs/en/build-with-claude/compaction)
- Threshold compaction details:
  - Edit type `compact_20260112`, beta header `compact-2026-01-12`.
  - `trigger` defaults to `{"type":"input_tokens","value":150000}`, with a minimum of **50,000**.
  - `pause_after_compaction` (default false) produces `stop_reason: "compaction"`, so you can re-insert recent turns.
  - `instructions` "completely replaces the default prompt".
  - The response starts with a `{"type":"compaction","content":"Summary…"}` block. On later requests "the API automatically drops all content blocks prior to the `compaction` block".
  - — [Anthropic: Compaction at a token threshold](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold)
- Default summary prompt (one model's version): "write a summary of the transcript… to provide continuity so you can continue to make progress towards solving the task in a future context… wrap your summary in a <summary></summary> block." — [Anthropic: Compaction at a token threshold](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold)
- Caveats:
  - With custom `instructions`, Fable/Mythos 5.x, Opus 5.5, Sonnet 5.5 and Haiku 5.5 summarize only the visible conversation, so "details found only in earlier thinking blocks don't reach the summary".
  - `max_tokens` also caps the summary. If it is too low, the summary is truncated or missing, with no error.
  - Compaction is billed as an extra sampling step that appears only in `usage.iterations`. The example shows 180,000 input and 3,500 output tokens for the compaction step.
  - — [Anthropic: Compaction at a token threshold](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold)
- OpenAI equivalent: `/responses/compact` returns an opaque encrypted `compaction` item. For custom compaction, "place the compacted item at the end of the model's context". — see TITL §1 and LR §2 ([OpenAI: Keep the prefix unchanged](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged.md))
- What practitioners keep:
  - Claude Code keeps architectural decisions, unresolved bugs, implementation details and the 5 most recently accessed files **[2025]**.
  - OpenDev uses a 70/80/85/90/99% ladder that ends in a full summary plus an archived-history path.
  - Re-summarizing earlier summaries causes drift, so OpenDev rebuilds summaries from the full history.
  - — see LR §1–2 ([Anthropic context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents); [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3))

**Context rot evidence**
- Chroma "Context Rot" (2025-07-14) **[2025]** tested 18 LLMs, including GPT-4.1, Claude 4, Gemini 2.5 and Qwen3. Its headline finding is that performance "grows increasingly unreliable as input length grows".
  - Repeated-words task: "As context length increases, performance consistently degrades across all models."
  - Needle and question semantically less similar: performance degrades faster with length.
  - Distractors: one distractor hurts, four hurt more.
  - Haystack structure: shuffled haystacks beat coherent ones across all 18 models ("structural coherence consistently hurts").
  - LongMemEval (306 prompts): focused prompts of about **300 tokens** scored significantly higher than full prompts of about **113k tokens** for every model family.
  - — [Chroma: Context Rot](https://www.trychroma.com/research/context-rot)
- Anthropic describes context as an "attention budget" with diminishing returns **[2025-09-29]**. OpenDev saw instruction fade after about 15 tool calls. — see LR §1

**Memory tiers**
- **Anthropic memory tool** (`{"type":"memory_20250818","name":"memory"}`, stable, no beta header):
  - It runs client-side. Claude requests file operations under `/memories`, and your handler maps that path to real storage.
  - Commands: `view` (with optional `view_range`), `create`, `str_replace`, `insert`, `delete`, `rename`.
  - The API auto-injects a system prompt: "ALWAYS VIEW YOUR MEMORY DIRECTORY BEFORE DOING ANYTHING ELSE… ASSUME INTERRUPTION: Your context window might be reset at any moment".
  - Security: you must block path traversal (`../`, URL-encoded `%2e%2e%2f`), cap file sizes and expire stale files.
  - Recommended pairing: "compaction keeps the active context small… and memory preserves the information that must survive summarization".
  - Documented multi-session pattern: an initializer session writes a progress log and feature checklist, each later session reads them first, and each session updates them before it ends.
  - — [Anthropic: Memory tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)
- **MemGPT** (arXiv 2310.08560, 2023) **[older]**: "virtual context management" modeled on OS memory hierarchies, which move data between fast and slow memory, plus "interrupts to manage control flow". — [MemGPT](https://arxiv.org/abs/2310.08560)
- **Letta context hierarchy** (MemGPT's successor), current docs:
  - (1) **Memory blocks**: in-context and editable. Tools `memory_rethink`, `memory_replace`, `memory_insert`. Keep each block under 50k chars and use fewer than 20 blocks.
  - (2) **Files**: read-only and partly in context. Tools `open`, `close`, `semantic_search`, `grep`. Up to 5 MB per file, fewer than 100 files.
  - (3) **Archival memory**: a vector DB with no in-context presence. Tools `archival_memory_insert` and `archival_memory_search`.
  - (4) **External RAG** through custom tools or MCP.
  - Rule of thumb: "For smaller amounts of data, it is best to simply place everything into the context window with memory blocks."
  - — [Letta: Context hierarchy](https://docs.letta.com/guides/agents/context-hierarchy)
- Letta's newer Agent SDK memory is "MemFS… git-tracked and leverages agent dreaming". The page gives no details. — [Letta: MemGPT concepts](https://docs.letta.com/concepts/memgpt)
- Durable-file "memory" in production harnesses: Codex long runs use `prompt.md`/`plans.md`/`implement.md`/`documentation.md`, and Manus recites `todo.md`. — see LR §3

### Inferences
- A simple picture of what goes into each step, as four tiers:
  - **(1) Fixed prefix:** tools, system and project instructions. Cached and never edited.
  - **(2) Durable notes:** plan, todo, memory files. Re-read on demand, or recited near the end of context.
  - **(3) Working transcript:** append-only. Old tool results are cleared and big ones offloaded.
  - **(4) Current step:** the latest tool results and any steering message.
- Compaction replaces tier 3 with a summary. Memory keeps whatever must survive.
- Draft diagram, "what one loop step sends":
```mermaid
flowchart LR
  subgraph Prompt["Request for step N (sent whole every time)"]
    T[Tools] --> S[System / project rules] --> H[History: turns 1..N-1<br/>incl. thinking + tool results] --> R[Step N: new tool results]
  end
  T -.cached.-> C[(Provider prompt cache)]
  S -.cached.-> C
  H -.cached up to last breakpoint.-> C
  BIG[Tool output > threshold] -->|offload| F[(Files / memory store)]
  F -->|path + preview only| R
```
- Draft diagram, "context pressure ladder":
```mermaid
flowchart TD
  A[Context grows] --> B{Usage level}
  B -->|low| N[Do nothing; keep prefix stable for cache]
  B -->|medium| O[Offload large tool outputs to files<br/>keep path + preview]
  B -->|high| E[Clear old tool results / old thinking<br/>context editing]
  B -->|very high| P[Compaction: summarize older turns<br/>keep recent turns verbatim]
  P --> M[Memory/notes files hold what must survive]
  B -->|stuck or rotted| X[Restart fresh context from plan + progress + git]
```
- Every context-reduction step breaks the cache at the point where it edits history, and on the newest Anthropic and OpenAI models it can also invalidate later reasoning (see TITL §1). This is why vendors now push native or append-at-end compaction. For vian:
  - prefer provider-native compaction where available;
  - otherwise compact at turn boundaries and place the summary at the end, accepting the loss of earlier reasoning.
- The Chroma results suggest keeping context *small and focused* is a quality lever, not only a cost lever. That supports triggering compaction or offloading well before the window fills.

### Gaps
- I did not verify official Claude Code or Codex tool-output truncation limits. Practitioner numbers exist but were not checked.
- I did not read the on-demand compaction page (`compact-2026-09-04`) in full: its parameter names, how many recent turns are kept, and its usage shape.
- I found no Dec 2026 replication of the Chroma context-rot study on current frontier models (Opus 5.5, GPT-6.x, Gemini 4). The evidence dates from 2025 models.
- The Letta page did not confirm a `conversation_search` (recall memory) tool in the current docs.
- I found no independent benchmark comparing memory approaches (memory tool vs vector memory vs MemFS) on agent tasks.

---

## 2. Thinking per provider (Dec 2026): request and response shapes, and how a model-agnostic harness should normalize them

### Takeaway
TITL §1–2 covers this in depth and nothing found here contradicts it. In short:
- **Anthropic:** adaptive thinking plus `output_config.effort`, signed thinking blocks, interleaved thinking after tool results, preserved-thinking prefix checks.
- **OpenAI:** reasoning items with `encrypted_content`, `previous_response_id`, `reasoning.effort` from `none` to `max`.
- **Gemini:** thought signatures and `thinking_level`.
- **DeepSeek and Qwen:** plaintext `reasoning_content`, which must be passed back inside tool loops.

Every provider requires that reasoning is round-tripped verbatim and that history is append-only. This pass adds two things: how caching interacts with thinking, and the OTel attributes that give a vendor-neutral way to *record* reasoning settings.

### Cited Findings
- See TITL §1 for all vendor mechanics (Anthropic, OpenAI, Gemini, DeepSeek, Qwen) and TITL §2 for normalization layers (OpenRouter, LiteLLM, Vercel AI SDK, Pydantic AI).
- New on caching:
  - On Opus 4.5+, Sonnet 4.6+, Haiku 5.5 and all Fable/Mythos models, thinking blocks are kept by default, so adding a normal user message keeps the cache valid.
  - On other models that message strips earlier thinking and invalidates the cache.
  - Thinking blocks read from cache "DO count as input tokens".
  - — [Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
- Compaction and thinking: custom compaction instructions on 5.5-generation models skip thinking-only details, and kept turns keep valid thinking only under on-demand compaction. — [Anthropic: Compaction overview](https://platform.claude.com/docs/en/build-with-claude/compaction); [Compaction at a token threshold](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold)
- Vendor-neutral telemetry for reasoning (answers a TITL §5 gap):
  - OTel GenAI defines `gen_ai.request.reasoning.level` ("The value SHOULD be the exact string value sent to the provider", e.g. `low`/`medium`/`high`).
  - It also defines `gen_ai.usage.reasoning.output_tokens`, which SHOULD be included in `gen_ai.usage.output_tokens`, plus the metric `gen_ai.client.inference.usage.reasoning.output_tokens`.
  - The time-to-first-chunk definition counts reasoning chunks "including opaque payloads".
  - — [OTel GenAI registry](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/README.md); [OTel client inference](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)
- Illustrative shapes, assembled from the fields cited in TITL §1. These are **not** verbatim vendor examples. Anthropic response: `content: [{type:"thinking", thinking:"", signature:"Eos…"}, {type:"text"}, {type:"tool_use", id, name, input}]`, `stop_reason:"tool_use"`. The next request appends that assistant message unchanged, then a user message with `[{type:"tool_result", tool_use_id, content}]`. OpenAI Responses: `output: [{type:"reasoning", id:"rs_…", encrypted_content:"…"}, {type:"function_call", call_id, name, arguments}]`. The next request either sends `previous_response_id`, or replays all items plus `{type:"function_call_output", call_id, output}`. — [Anthropic: Thinking with tool use](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/tool-use); [OpenAI: Reasoning guide](https://developers.openai.com/api/docs/guides/reasoning)

### Inferences
- Normalization recipe for vian, building on the TITL §2 inferences:
  - **(1) Canonical transcript.** Store each provider-native reasoning artifact verbatim as a `ReasoningPart{provider, model, account, visible_text, opaque_payload, position, tokens}`.
  - **(2) Per-provider renderers.** Replay the opaque payload only to the same provider and account. Other providers get nothing, or a text rendering.
  - **(3) A common effort enum.** Pass it natively and record it as `gen_ai.request.reasoning.level`.
  - **(4) Change effort only at turn boundaries, or through append-only overrides.**
  - **(5) Watch `input_transformations`** for silently dropped reasoning.
- Draft diagram, "one tool step with thinking":
```mermaid
sequenceDiagram
  participant H as Harness
  participant M as Model API
  participant T as Tool
  H->>M: tools + system + history + user msg (effort=medium)
  M-->>H: [thinking(signature) , tool_use(id=1)]  stop=tool_use
  H->>T: run tool 1
  T-->>H: result
  H->>M: same prefix + assistant msg UNCHANGED + tool_result(id=1)
  M-->>H: [thinking(signature) , text]  stop=end_turn
  Note over H: never edit or reorder earlier blocks;<br/>append only, or reasoning is dropped / 400
```

### Gaps
- Same gaps as TITL §1–2: the exact shape of OpenAI's `configuration_update`, whether Gemini still accepts `thinking_budget`, and official Qwen rules for Qwen3.6/Qwen4. None were re-checked in this pass.
- I did not capture any verbatim, complete vendor request/response example with thinking plus tool use. The shapes above are assembled from documented fields.

---

## 3. When to think more: adaptive compute, test-time scaling, escalation, self-consistency, verifier loops

### Takeaway
Extra compute at inference time helps most when (a) the problem is of medium difficulty for the model and (b) there is a reliable way to choose among attempts: tests, a verifier, or a vote.
- Without a verifier, gains plateau.
- With a real verifier, coverage keeps rising: repeated sampling took SWE-bench Lite from 15.9% to 56% with 250 samples (2024).
- In agent loops, the 2026 evidence favors starting low and escalating effort only after a verified failure, rather than running at maximum effort all the time.

### Cited Findings
- **Compute-optimal test-time scaling** (Snell et al., 2024-08) **[older]**:
  - Allocating test-time compute per prompt "by difficulty" improves efficiency by **more than 4×** over best-of-N.
  - FLOPs-matched, a smaller model plus test-time compute beat a **14× larger** model on problems where the small model had non-trivial success rates.
  - Two mechanisms were studied: search against process reward models, and revising answers.
  - — [arXiv 2408.03314](https://arxiv.org/abs/2408.03314)
- **Repeated sampling ("Large Language Monkeys", 2024)** **[older]**:
  - Coverage grows roughly log-linearly with samples over four orders of magnitude. SWE-bench Lite went from 15.9% (1 sample) to **56% (250 samples)**, against a 43% single-sample state of the art.
  - Where answers can be auto-verified, coverage turns into real performance.
  - Without a verifier, "majority voting and reward models" plateau after several hundred samples.
  - — [arXiv 2407.21787](https://arxiv.org/abs/2407.21787)
- **Self-consistency** (Wang et al., 2022; ICLR 2023) **[older]**: sample several reasoning paths and take the majority answer. Gains: GSM8K **+17.9%**, SVAMP +11.0%, AQuA +12.2%, StrategyQA +6.4%, ARC-c +3.9%. It applies only when answers can be compared, so it fits final answers better than open-ended agent actions. — [arXiv 2203.11171](https://arxiv.org/abs/2203.11171)
- **Effort escalation in agents (2026-10)**: starting at the lowest effort and escalating only after a verified failure "matches or improves on fixed top effort across all models and benchmarks". Top effort cost up to **42×** more on easy tasks, and higher effort sometimes failed tasks that lower effort solved. — see TITL §3–4 ([arXiv 2610.34491](https://arxiv.org/abs/2610.34491))
- **Overthinking** (2025-02): choosing lower-overthinking trajectories gave about 30% better performance and 43% less compute on SWE-bench Verified. — see TITL §3 ([arXiv 2502.08235](https://arxiv.org/abs/2502.08235))
- **Vendor guidance**: "Most of the gain in capability is already present at `high`". `max` is "often for only a small gain". — see TITL §4 ([Anthropic: Effort](https://platform.claude.com/docs/en/build-with-claude/effort))
- **Verifier-based selection in agents (2026-07)**:
  - "LLM-as-a-Verifier" (Kwok et al., including Finn, Stoica and Mirhoseini) turns an LLM judge's scoring-token logits into continuous scores, and treats verification as a scaling axis: score granularity, repeated evaluation, criteria decomposition.
  - Reported **86.5% on Terminal-Bench V2** and **78.2% on SWE-Bench Verified**.
  - The abstract gives no baseline or cost numbers, so the size of the gain is unknown from the abstract.
  - — [arXiv 2607.05391](https://arxiv.org/abs/2607.05391)
- **Intrinsic self-correction does not reliably help** (Huang et al., 2023) **[older]**: "LLMs struggle to self-correct their responses without external feedback", and performance can drop. — [arXiv 2310.01798](https://arxiv.org/abs/2310.01798)

### Inferences
- A simple "think more" policy for vian, in order of cost:
  1. Use the native adaptive thinking default.
  2. On a *verified* failure (test, validator or judge), retry at higher effort.
  3. If it still fails, sample N candidates and pick one with a verifier (tests first, LLM judge second).
  4. If it still fails, switch to a stronger model or ask a human.
- Never add "reflect and try again" without an external signal (Huang et al.).
- Draft diagram:
```mermaid
flowchart TD
  S[Step at default effort] --> V{Verified?<br/>tests / validator / judge}
  V -->|pass| D[Continue]
  V -->|fail #1| E[Retry with higher effort + error feedback]
  E --> V2{Verified?}
  V2 -->|pass| D
  V2 -->|fail| B[Best-of-N: sample N, rank with verifier]
  B --> V3{Any candidate passes?}
  V3 -->|yes| D
  V3 -->|no| X[Escalate: stronger model or human]
```
- Majority vote and self-consistency suit decision-model outputs, such as a classification or a choice among actions, more than free-form code. Best-of-N with tests suits code.

### Gaps
- I found no 2026 agent-specific study of the dollar cost and gain of best-of-N versus effort escalation in the same harness.
- I did not obtain per-benchmark tables for arXiv 2610.34491 or the baselines for 2607.05391.

---

## 4. Verification inside loops: test/lint-grounded repair, LLM-as-judge, critic models, process reward models, guardrail models

### Takeaway
Verification signals vary in reliability. From strongest to weakest:
1. deterministic checks such as tests, linters, type checkers, schema validators and the actual outcome in the environment;
2. trained verifiers or reward models;
3. LLM judges, which are flexible but biased and need calibration;
4. the model critiquing itself with no external signal, which is unreliable.

Guardrail classifiers (such as Llama Guard) are a separate kind of check. They screen inputs and outputs for policy violations, not for task correctness.

### Cited Findings
- **Test-grounded repair in production harnesses:**
  - OpenAI Codex long runs use a "Stop-and-fix rule: if validation fails, repair before moving on".
  - Anthropic's long-running harness requires end-to-end browser tests and makes it "unacceptable to remove or edit tests".
  - OpenDev runs self-critique only at its HIGH thinking level, because critiquing every step was too slow.
  - — see LR §2 ([OpenAI](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex); [Anthropic](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents); [arXiv 2603.05344v3](https://arxiv.org/html/2603.05344v3))
- **LLM-as-judge** (Zheng et al., 2023) **[older]**: GPT-4 judges reached "over 80% agreement" with humans, the same as human-human agreement. Known biases: **position, verbosity, self-enhancement**, and limited reasoning. — [arXiv 2306.05685](https://arxiv.org/abs/2306.05685)
- Anthropic's judge guidance (2026-01-09): calibrate against human experts, give the judge an "Unknown" option so it does not hallucinate a verdict, and use one isolated judge per dimension. — [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Process reward models** (Lightman et al., "Let's Verify Step by Step", 2023) **[older]**:
  - Process supervision, which gives feedback on each step, "significantly outperforms outcome supervision".
  - The resulting model solves 78% of a representative MATH subset.
  - The PRM800K dataset has 800,000 step-level labels.
  - Snell et al. use PRMs as the verifier for test-time search.
  - — [arXiv 2305.20050](https://arxiv.org/abs/2305.20050); [arXiv 2408.03314](https://arxiv.org/abs/2408.03314)
- **Verifier as a scaling axis (2026)**: LLM-as-a-Verifier, described in section 3. — [arXiv 2607.05391](https://arxiv.org/abs/2607.05391)
- **Guardrail models** (Llama Guard, 2023-12) **[older]**: an LLM-based safeguard. It is Llama2-7b, instruction-tuned to classify user prompts and model responses against a risk taxonomy, giving safe/unsafe verdicts. The taxonomy can be adapted zero- or few-shot. — [arXiv 2312.06674](https://arxiv.org/abs/2312.06674)
- **Verification failures are common**: in MAST, "No or incomplete verification" is 8.2% of failures and "Incorrect verification" 9.1%. Adding a high-level task-objective verification step to ChatDev raised success by **+15.6%**. See section 7. — [MAST, arXiv 2503.13657](https://arxiv.org/html/2503.13657)
- **Self-correction without external feedback is unreliable.** — [arXiv 2310.01798](https://arxiv.org/abs/2310.01798)

### Inferences
- In vian, verification can be a pluggable `Verifier` interface with the same contract for every kind: `verify(candidate, context) -> {verdict: pass|fail|unknown, score?, feedback}`. Implementations would be the test runner, linter, schema validator, rules engine, LLM judge, reward or decision model, and guardrail classifier. Two kinds of policy then use the verdict:
  - **Repair policies** feed the `feedback` back as a tool error and retry, with a nudge budget (LR §2).
  - **Gate policies** use guardrails to block or ask a human.
- A rules engine or a trained decision model is often a *better* verifier than an LLM judge for structured domains, because it is deterministic and cheap. This fits vian's multi-substrate design.
- Draft diagram:
```mermaid
flowchart LR
  A[Agent proposes action/result] --> G{Guardrail<br/>policy check}
  G -->|unsafe| BLK[Block / ask human]
  G -->|ok| X[Execute]
  X --> V{Verifier stack}
  V --> V1[Deterministic: tests, lint, schema, env state]
  V --> V2[Trained: reward / decision model]
  V --> V3[LLM judge: rubric, Unknown allowed]
  V1 & V2 & V3 --> R{Verdict}
  R -->|pass| N[Next step]
  R -->|fail + feedback| F[Feed back as tool error → retry<br/>within budget]
```

### Gaps
- CriticGPT and other 2026 critic-model papers were not fetched, and I cite no numbers for them.
- I found no current (2026) guardrail-model benchmarks (Llama Guard 4+ and others) in this pass.
- No study compared PRM-style step verification with outcome verification inside *tool-using agent* loops, as opposed to math.

---

## 5. Evaluating loops: benchmarks, trajectory evals, pass^k, regression testing

### Takeaway
Evaluate the harness and the model together. Anthropic's definition: "evaluating 'an agent' means evaluating the harness and model together". Use three kinds of grader (code, model, human) on both the *outcome* and the *transcript*. Report pass^k when consistency matters. Start with 20–50 tasks drawn from real failures. Promote passing capability tasks into a regression suite that should stay near 100%.

Public leaderboard numbers for December 2026 are inconsistent across secondary sources. A December 2026 audit found that public leaderboards cannot separate harness effects from model effects.

### Cited Findings
- **Vocabulary** (Anthropic, 2026-01-09):
  - **task**: "a single test with defined inputs and success criteria";
  - **trial**: one attempt at a task;
  - **grader**: logic that scores some aspect of performance;
  - **transcript/trajectory**: the full record of a trial, including tool calls and reasoning;
  - **outcome**: the final environment state, for example whether the reservation actually exists in the database;
  - **eval harness** vs **agent harness**.
  - — [Anthropic: Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Graders**:
  - Code-based: fast, cheap and reproducible, but brittle.
  - Model-based: flexible, but non-deterministic and in need of calibration.
  - Human: the gold standard, but slow.
  - "it's often better to grade what the agent produced, not the path it took."
  - — [Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **pass@k vs pass^k**: pass@k is the chance that at least one of k trials succeeds. pass^k is the chance that all k succeed. With a 75% per-trial success rate, pass^3 = 0.75³ ≈ 42%. Use pass^k for customer-facing agents that must be consistent. — [Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents). In τ-bench retail, pass^8 was below 25% **[2024]**. — see LR §4
- **Capability vs regression evals**: capability evals should start with a low pass rate ("a hill to climb"). Regression evals should sit near 100%. Capability tasks "graduate" into the regression suite. "An eval at 100% tracks regressions but provides no signal for improvement." — [Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Practical rules**:
  - "20-50 simple tasks drawn from real failures is a great start."
  - A good task is one where two experts would agree on pass/fail.
  - A 0% pass rate across many trials usually means the task is broken.
  - Start every trial from a clean environment. In one case Claude gained an edge by reading git history left by earlier trials.
  - Run multiple trials, because results are non-deterministic.
  - "Read the transcripts!"
  - Grading bugs can dominate: Opus 4.5 scored 42% on CORE-Bench until grading and task fixes raised it to 95%.
  - — [Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Benchmarks** (as described by Anthropic, 2026-01):
  - **SWE-bench Verified**: GitHub issues in Python repos, graded by tests. Scores went from about 40% to over 80% in one year.
  - **Terminal-Bench**: end-to-end technical tasks, such as building a Linux kernel or training an ML model.
  - **τ-bench / τ²-bench**: multi-turn retail and airline tasks, with a simulated user.
  - **WebArena**: browser tasks.
  - **OSWorld**: full OS control, checked through file, config, DB and UI state.
  - **BrowseComp**: hard-to-find web facts.
  - — [Anthropic](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- **Leaderboard snapshots** (low confidence, secondary sources):
  - An aggregator synced from benchlm.ai lists GPT-5.5 at 82.0% on Terminal-Bench 2.0 and Qwen3.8 Max at 86.1% on OSWorld-Verified. — [awesome-llm-bench](https://github.com/leoncuhk/awesome-llm-bench)
  - An Onyx blog cites SWE-bench Verified at about 95% (Grok 4.6 / Claude Fable 5), Claude Opus 5.5 at 87.6% on Terminal-Bench 2.1, and Opus 5.5 at 81.8% on OSWorld. — [Onyx](https://onyx.app/insights/best-llms-for-coding-2026)
  - These sources conflict and I did not verify them against the primary leaderboards.
- **Harness effects are not identifiable from public leaderboards** (arXiv 2612.00693, 2026-12-01):
  - An audit of the top-20 entries on Terminal-Bench 2.0 and SWE-bench Verified found that public records cannot certify whether a harness advantage is model-specific for *any* entry.
  - No complete "2 models × 2 harnesses" square has all four runs within 30 days and with matching harness versions.
  - A clean comparison needs at least 28 runs (Terminal-Bench) or 20 runs (SWE-bench Verified).
  - — [arXiv 2612.00693](https://arxiv.org/abs/2612.00693)
- **Robustness-specific evals** (crash injection, loop rate, record/replay with fault injection, compaction benchmarks): see LR §4.
- OTel defines a `gen_ai.evaluation.result` event that SHOULD be parented to the GenAI span being evaluated, so eval scores can be attached to traces. — [OTel GenAI evaluation](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/evaluation.md)

### Inferences
- A regression-testing setup for vian, in four layers:
  - **(1) Unit layer.** A scripted fake model adapter for guard behavior (LR §4).
  - **(2) Task layer.** 20–50 real-failure tasks, each run k times, with outcome graders (code-first) plus a transcript judge for things like no-loop behavior and policy compliance. Report pass@1 and pass^k.
  - **(3) Promotion.** Move tasks from capability to regression as they saturate.
  - **(4) Production.** Attach `gen_ai.evaluation.result` events to live traces for online scoring.
- Because harness and model are confounded, vian should pin both harness version and model version in every eval record, and compare harness changes on the same model.
- Draft diagram:
```mermaid
flowchart LR
  F[Real failures / user reports] --> T[Task set 20-50]
  T --> R[Run each task k times<br/>clean env per trial]
  R --> TR[(Transcripts)]
  R --> OUT[(Outcome state)]
  OUT --> CG[Code graders]
  TR --> MG[Model graders / rubric]
  TR --> HG[Human spot-check]
  CG & MG & HG --> M[pass@1, pass^k, cost, steps]
  M -->|saturated ~100%| REG[Regression suite in CI]
  M -->|low| CAP[Capability hill-climb]
```

### Gaps
- I did not verify official December 2026 leaderboard numbers on swebench.com, tbench.ai, the OSWorld site, τ²-bench or the GAIA leaderboard. GAIA in particular was not researched.
- I found no primary source on how specific companies run loop regression tests in CI, beyond Anthropic's guidance and open-source tools (LR §4).

---

## 6. Observability: OpenTelemetry GenAI semantic conventions for agent loops

### Takeaway
The OTel GenAI conventions now live in their own repository, `open-telemetry/semantic-conventions-genai`. Its first release, **v0.1.0**, came out on 2026-11-21, and every page there is still **"Development"** status. The conventions define a natural span tree for a loop:
- one `invoke_agent` span per run;
- a `chat`/inference span for each model call;
- an `execute_tool` span for each tool call;
- optional `plan`, memory, retrieval and evaluation signals.

Prompt and response **content capture is off by default** and controlled by an explicit opt-in.

### Cited Findings
- The repository contains GenAI client, MCP, A2A and provider-specific (OpenAI, Anthropic, AWS, Azure) conventions, with docs generated from YAML in `model/`. — [semantic-conventions-genai repo](https://github.com/open-telemetry/semantic-conventions-genai). The first GitHub release is `v0.1.0`, published 2026-11-21 (from the GitHub releases API, `gh api repos/open-telemetry/semantic-conventions-genai/releases`). The old spec page says it "is no longer maintained in this repository". — see TITL §5
- **Agent span** `gen_ai.invoke_agent.internal`: "an in-process GenAI agent, workflow, or framework entrypoint invocation". The span name SHOULD be `{gen_ai.operation.name} {gen_ai.agent.name}`, for example `invoke_agent support-bot`, and the span kind SHOULD be `INTERNAL`. Metrics: `gen_ai.invoke_agent.duration`, `gen_ai.invoke_agent.inference_calls` and `gen_ai.invoke_agent.tool_calls`. Remote agents use the separate client-invoke-agent conventions. — [OTel invoke agent](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/invoke-agent.md); [span definition](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/spans/gen_ai.invoke_agent.internal.md)
- **Inference span** `gen_ai.client.inference`: kind `CLIENT`, covering OpenAI Responses and Chat, Anthropic Messages and Gemini Interactions and generateContent. Metrics:
  - duration, `time_to_first_chunk`, `time_per_output_chunk`;
  - input and output tokens;
  - `usage.cache_read.input_tokens`, `usage.cache_write.input_tokens`;
  - `usage.reasoning.output_tokens`.
  - Events: `gen_ai.client.inference.operation.details` (chat history and parameters) and `gen_ai.client.inference.exception`.
  - — [OTel client inference](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)
- **Tool span** `gen_ai.execute_tool`: the span name SHOULD be `{gen_ai.operation.name} {gen_ai.tool.name}`, kind `INTERNAL`.
  - Required: `gen_ai.operation.name` and `gen_ai.tool.name`.
  - Conditionally required: `gen_ai.agent.name`, `gen_ai.conversation.id`, `gen_ai.tool.call.id` (the model- or provider-supplied ID), and `gen_ai.transfer.mode` / `gen_ai.transfer.target.name` for agent-as-tool handoffs. `gen_ai.transfer.mode` is `return_to_caller` or `pass_control`.
  - Recommended: `gen_ai.tool.description` and `gen_ai.tool.type`.
  - Opt-in: `gen_ai.tool.call.arguments`, `…arguments_ref`, `gen_ai.tool.call.result`, `…result_ref` (references point to external storage).
  - There are also skill-loading spans (`gen_ai.skill.name`, `gen_ai.skill.source.uri`).
  - — [OTel execute tool](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md); [OTel registry](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/README.md)
- **Other agent-loop signals**:
  - `gen_ai.plan.internal` ("agent planning or task decomposition phase");
  - `gen_ai.memory.client` (memory store and record operations);
  - retrieval spans;
  - the `gen_ai.evaluation.result` event.
  - — [OTel plan](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/plan.md); [OTel memory](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-memory.md); [OTel evaluation](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/evaluation.md)
- **Well-known `gen_ai.operation.name` values**:
  - `chat`, `generate_content`, `text_completion`, `embeddings`;
  - `create_agent`, `invoke_agent`, `invoke_workflow`, `invoke_runner`;
  - `execute_tool`, `plan`, `retrieval`;
  - `create_memory`, `search_memory`, `update_memory`, `upsert_memory`, `delete_memory`, plus memory-store create and delete;
  - `fetch_response`, `realtime_inference`, `user_speech`.
  - Response status values include `completed`, `incomplete`, `failed`, `cancelled`, `in_progress` and `queued`. Provider names include `anthropic`, `openai`, `deepseek`, `mistral`, `ollama`, `x_ai` and others.
  - — [OTel registry](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/README.md)
- **Reasoning attributes**: `gen_ai.request.reasoning.level` and `gen_ai.usage.reasoning.output_tokens`. The latter is included in `gen_ai.usage.output_tokens`. — [OTel registry](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/README.md)
- **Content capture is opt-in**: capturing "model instructions, prompts, completions, tool definitions, retrieval queries, prompt template variables, and memory records is gated by an explicit user opt-in". The environment variable `OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT` takes `NO_CONTENT` (default), `SPAN_ONLY`, `EVENT_ONLY` or `SPAN_AND_EVENT`, and invalid values fall back to `NO_CONTENT`. Content can instead go to external storage, with only references recorded on spans. — [OTel GenAI docs README](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md)

### Inferences
- Trace shape for one vian run:
```mermaid
flowchart TD
  A["invoke_agent vian-coder  (INTERNAL)<br/>gen_ai.conversation.id, agent.name"] --> P["plan (optional)"]
  A --> S1["step 1"]
  S1 --> C1["chat claude-opus-5-5  (CLIENT)<br/>tokens in/out, cache_read, reasoning.output_tokens,<br/>reasoning.level, response.status"]
  S1 --> T1["execute_tool run_tests  (INTERNAL)<br/>tool.call.id, args/result by ref"]
  A --> S2["step 2 ..."]
  S2 --> C2["chat ..."]
  S2 --> M2["memory: search_memory"]
  A --> E["evaluation.result event<br/>(judge / tests score)"]
```
- The "step" span is not in the conventions. It is my suggestion for grouping one model call with its tool calls. The conventions only define the agent, inference and tool levels.
- What vian should log per step, using OTel names where they exist:
  - model and provider;
  - `reasoning.level`;
  - token usage, including cache read/write and reasoning tokens;
  - `response.status` and stop reason;
  - every `tool.call.id` and its tool name, duration and error flag;
  - loop-guard decisions (repeat fingerprint, nudges, budget remaining);
  - compaction and context-edit events and any `input_transformations` drops;
  - verifier verdicts as `gen_ai.evaluation.result`.
- Store full content (prompts, tool results, opaque reasoning) in the transcript journal and link to it with `*_ref` attributes, instead of turning on inline content capture.

### Gaps
- The `gen_ai.client.inference` span-name template was not captured verbatim; the docs give a list of templates.
- I found no OTel attribute for "loop step number" or for loop-guard events. vian would need custom attributes for these.
- I did not check which vendors' SDKs and frameworks (OpenAI Agents SDK, Claude Agent SDK, LangGraph, Pydantic AI/Logfire) emit these v0.1.0 conventions today.

---

## 7. Failure taxonomy: documented ways agent loops fail, with frequencies

### Takeaway
MAST (arXiv 2503.13657) is the most-cited taxonomy. It has 14 failure modes in 3 categories, built from 1,642 annotated traces across 7 multi-agent frameworks. Its most frequent modes are:
- **step repetition** (15.7%);
- **reasoning-action mismatch** (13.2%);
- **unaware of termination conditions** (12.4%);
- **disobeying the task specification** (11.8%).

Verification failures together make up 23.5%. Two figures differ from the secondary summaries quoted in LR §1: the paper's v3 gives step repetition as 15.7%, not 17.14%, and "fail to ask for clarification" as 6.8%, not 11.65%. Use the paper's numbers.

### Cited Findings
- **MAST** (Cemri et al., arXiv v3; first version 2025-03) **[2025]**:
  - Dataset: 1,642 annotated traces from 7 frameworks (MetaGPT, ChatDev, HyperAgent, AppWorld, AG2, Magentic-One, OpenManus).
  - Human inter-annotator agreement κ = 0.88. An LLM-as-judge annotator (o1, few-shot) reached accuracy 0.94, κ 0.77. On unseen systems, human agreement was κ = 0.79.
  - — [MAST, arXiv 2503.13657](https://arxiv.org/html/2503.13657)
- **FC1 System design** (sums to 44.2%):
  - disobey task specification 11.8%;
  - disobey role specification 1.5%;
  - **step repetition 15.7%**;
  - loss of conversation history 2.8%;
  - **unaware of termination conditions 12.4%**.
  - — [MAST](https://arxiv.org/html/2503.13657)
- **FC2 Inter-agent misalignment** (sums to 32.35%):
  - conversation reset 2.2%;
  - fail to ask for clarification 6.8%;
  - task derailment 7.4%;
  - information withholding 0.85%;
  - ignored other agent's input 1.9%;
  - **reasoning-action mismatch 13.2%**.
  - — [MAST](https://arxiv.org/html/2503.13657)
- **FC3 Task verification** (sums to 23.5%):
  - premature termination 6.2%;
  - no or incomplete verification 8.2%;
  - incorrect verification 9.1%.
  - — [MAST](https://arxiv.org/html/2503.13657)
- **Interventions**:
  - Clearer role specifications alone gave **+9.4%** success on ChatDev (same model).
  - A high-level task-objective verification step gave **+15.6%**.
  - The authors note that tactical fixes were inconsistent, "not all failure modes were resolved", and task completion rates stayed low.
  - — [MAST](https://arxiv.org/html/2503.13657)
- **Other documented single-agent failure patterns**: see TITL §3 and LR §1.
  - Overthinking (Analysis Paralysis, Rogue Actions, Premature Disengagement) — [arXiv 2502.08235](https://arxiv.org/abs/2502.08235)
  - Anthropic's one-shotting, premature completion and unverified completion — [Anthropic](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)
  - Doom loops and argument-perturbation evasion — [OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)
  - Crash state loss: 78% and 95% resume success without a snapshot — [arXiv 2612.00477](https://arxiv.org/abs/2612.00477)
  - Context rot — [Chroma](https://www.trychroma.com/research/context-rot)

### Inferences
- For single-agent vian loops, the MAST categories map onto guards:
  - step repetition → fingerprint loop detector;
  - unaware of termination / premature termination → explicit stop conditions plus completion gating on verification;
  - reasoning-action mismatch → validate tool args against the stated plan or with a judge;
  - verification failures → the verifier stack from section 4;
  - loss of history and conversation reset → journaling and compaction that keeps state.
- Draft diagram:
```mermaid
mindmap
  root((Why loops fail · MAST %))
    System design 44.2
      Step repetition 15.7
      Unaware of termination 12.4
      Disobey task spec 11.8
      Loss of history 2.8
      Disobey role 1.5
    Inter-agent misalignment 32.4
      Reasoning-action mismatch 13.2
      Task derailment 7.4
      No clarification asked 6.8
      Conversation reset 2.2
      Ignored input 1.9
      Info withheld 0.85
    Verification 23.5
      Incorrect verification 9.1
      Missing verification 8.2
      Premature termination 6.2
```
- MAST was built on 2024–2025 multi-agent systems running models such as GPT-4o. The percentages show *relative* prevalence on those systems, not failure rates for single-agent loops on December 2026 models.

### Gaps
- I found no 2026 taxonomy study of single-agent tool loops with frequencies on current frontier models. Search did not surface one, and the 2026 papers in LR (DeLoop, AgentCheck) were read as abstracts only.
- MAST's per-framework breakdown was not captured.
