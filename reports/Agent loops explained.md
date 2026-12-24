# Build robust agent loops one layer at a time

> Artifact version with all diagrams drawn: https://claude.ai/artifact/817dTb5J4Lxhk92pbB5sYz

Every production AI agent runs the same simple loop, which fits in six lines of code. It sends the conversation to a model, runs any tools the model asks for, appends the results, and repeats until the model answers without asking for a tool. Claude Code, OpenAI's Codex, Gemini CLI, the OpenAI Agents SDK, OpenHands, LangGraph, Pydantic AI, the Vercel AI SDK and goose all work this way. A source-code study of eleven coding harnesses found that "all eleven systems implement variations of the ReAct pattern" ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). What makes one harness robust and another fragile is the set of layers wrapped around that loop, each added to fix a specific failure. Parallel tools fix slowness. Streaming commits fix corrupted history. Typed stop reasons fix runaway or silent endings. Reasoning replay fixes lost thinking. Compaction fixes context overflow and "context rot". Durable pauses fix approvals. Journaling fixes crashes. Fingerprinted stuck detection fixes doom loops. External verifiers fix false "done" claims. Sub-agents fix context limits, and outer loops fix multi-hour work. Two late-2026 changes reshape the design. First, vendors now bind the model's hidden reasoning to the exact prior conversation, so a modern loop must treat its history as **append-only**. Second, measured evidence now exists for several guards: a snapshot that includes tool results recovers crashed runs **losslessly** ([arXiv 2612.00477](https://arxiv.org/abs/2612.00477)), and a stuck detector cut one demo's tool calls from **314 to 64** ([OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)). For vian, which must drive LLMs, decision models, RL policies and rules engines, the evidence points to a small loop that does not care which kind of decider it hosts. All the guards live in an ordered pipeline of pluggable policies, an append-only journal is the source of truth, and every run ends with a typed reason that says whether it finished naturally ("terminated") or was cut off ("truncated"). This report builds that loop from first principles, one concern at a time. It explains what each layer solves and how production harnesses implement it, then gives a concrete recommended architecture for vian, with 20 diagrams along the way.

## A short vocabulary before we start

The words below are used precisely throughout. Several of them, especially *turn* and *step*, are used loosely elsewhere, and confusing them causes real bugs.

| Term | Plain meaning in this report |
|---|---|
| **Harness** | The program around the model that runs the loop: it calls the model, runs tools, keeps history and enforces limits. Claude Code and Codex are harnesses. |
| **Decider** | Whatever chooses the next action. Usually an LLM, but in vian it can also be an RL policy, a decision model (a classifier that answers typed questions) or a rules engine. |
| **Tool** | A function the model may ask the harness to run, such as `run_tests` or `read_file`. It is described to the model by a name, a description and a JSON schema for its arguments. |
| **Tool call** | The model's request to run one tool with specific arguments. It carries an **ID** so its result can be matched to it. |
| **Tool result** | What the harness sends back after running a tool call, tagged with the same ID. Errors are results too. |
| **Step** | One model call (one request and one response). |
| **Turn** | Everything that happens between one user message and the final answer to it. A turn usually contains many steps. Anthropic puts it this way: "A tool loop is one assistant turn, however many requests it takes" ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/tool-use)). |
| **Run** | One invocation of the loop from start to a terminal outcome. It may cover one or several turns. |
| **Transcript / history** | The ordered list of messages sent to the model on every step. |
| **Token** | The unit models read and write, roughly three-quarters of an English word. Prices and limits are counted in tokens. |
| **Context window** | The maximum number of tokens the model can read in one request. |
| **Prompt cache** | A provider feature that stores the processed beginning (the "prefix") of a request, so re-sending that prefix is much cheaper and faster. |
| **Stop reason** | The provider's label for why a response ended, for example `tool_use` (wants a tool) or `end_turn` (finished). |
| **Terminated vs truncated** | Borrowed from Gymnasium, the reinforcement-learning standard. *Terminated* means the task itself ended (answer given, goal reached). *Truncated* means an outside limit stopped it (step cap, budget, timeout) ([Gymnasium](https://gymnasium.farama.org/api/env/)). |
| **Compaction** | Replacing older parts of the history with a summary so the conversation fits the context window. |
| **Sub-agent** | A second loop started by the first one to do a piece of work in its own fresh context. |
| **Outer loop** | A loop that treats one complete agent run as a single step, for example "keep re-running the agent until all tests pass". |
| **Verifier** | Anything that checks the agent's work and says pass or fail: tests, a linter, a schema validator, a rules engine or a judge model. |
| **Journal** | An append-only log of every completed step, used to resume after a crash. |

## The whole loop fits in six lines

### The problem it solves

A language model on its own can only produce text. It cannot look at your files, run your tests or check today's weather. The agent loop solves this by letting the model *ask* for actions and then *see* their results before deciding what to do next. This interleaving of reasoning, acting and observing is the ReAct pattern from 2022 ([arXiv 2210.03629](https://arxiv.org/abs/2210.03629)). It became the universal core of production agents because it keeps every decision grounded in fresh evidence.

### How it works

Here is the entire idea in Python-like pseudocode:

```python
messages = [user_message(task)]
while True:
    reply = model(system_prompt, tools, messages)   # one step
    messages.append(reply)                          # keep the model's message as-is
    if not reply.tool_calls:                        # no tool requested = finished
        return reply.text
    messages.append(tool_results([run(c) for c in reply.tool_calls]))
```

The model never runs anything itself. It emits structured tool calls, and the harness decides whether and how to execute them. The loop ends naturally when a response contains no tool calls. Anthropic's official client loop spells out the same five steps: run each `tool_use` block, append the response "unchanged" as an assistant message, add a user message with "one `tool_result` block for each `tool_use` block in that content, even if the tool failed", re-send with the same tools, and repeat while `stop_reason` is `tool_use` ([Anthropic: Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)).

```mermaid
flowchart TD
  A["User gives a task"] --> B["Send system prompt + tools + full history to the model"]
  B --> C{"Did the reply contain tool calls?"}
  C -- "yes" --> D["Run each requested tool"]
  D --> E["Append the reply, then one result per call, to history"]
  E --> B
  C -- "no" --> F["Return the reply as the final answer"]
```
*Diagram 1. The basic agent loop: sample, act, observe, repeat until the model stops asking for tools.*

### One turn, message by message

A concrete example makes the vocabulary real. A user asks a coding agent, "`test_parse_dates` is failing, fix it." The table shows the history after each step, in Anthropic's wire format. Note that the model makes five requests (five **steps**) inside a single **turn**, and that tool results travel inside `user` messages: the Claude API has no separate `tool` role ([Anthropic](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)).

| # | Role | Content | Stop reason |
|---|---|---|---|
| 1 | user | "test_parse_dates is failing, fix it." | — |
| 2 | assistant | `tool_use` id=t1 `run_tests(path="tests/test_dates.py")` | `tool_use` |
| 3 | user | `tool_result` t1: "1 failed: expected 2026-01-02, got 2026-02-01" | — |
| 4 | assistant | `tool_use` t2 `read_file("parser.py")` and `tool_use` t3 `grep("strptime")` | `tool_use` |
| 5 | user | `tool_result` t2 (file text), `tool_result` t3 (two matches) | — |
| 6 | assistant | `tool_use` t4 `edit_file(...)` swapping `%m` and `%d` | `tool_use` |
| 7 | user | `tool_result` t4: "ok" | — |
| 8 | assistant | `tool_use` t5 `run_tests(...)` | `tool_use` |
| 9 | user | `tool_result` t5: "all passed" | — |
| 10 | assistant | "Fixed: the format string had day and month swapped." | `end_turn` |

```mermaid
sequenceDiagram
  participant U as User
  participant H as Harness
  participant M as Model
  participant T as Tools
  U->>H: test_parse_dates is failing, fix it
  H->>M: step 1 = system + tools + user message
  M-->>H: tool_use t1 run_tests, stop_reason tool_use
  H->>T: run_tests
  T-->>H: 1 failed, expected 2026-01-02 got 2026-02-01
  H->>M: step 2 = history + tool_result t1
  M-->>H: tool_use t2 read_file and tool_use t3 grep
  par parallel batch
    H->>T: read_file parser.py
  and
    H->>T: grep strptime
  end
  T-->>H: file text and grep hits
  H->>M: step 3 = history + tool_result t2 + tool_result t3
  M-->>H: tool_use t4 edit_file
  H->>T: apply edit
  T-->>H: ok
  H->>M: step 4 = history + tool_result t4
  M-->>H: tool_use t5 run_tests
  H->>T: run_tests
  T-->>H: all passed
  H->>M: step 5 = history + tool_result t5
  M-->>H: final text, stop_reason end_turn
  H-->>U: Fixed, day and month were swapped
```
*Diagram 2. One turn of five steps. The model asks, the harness acts, and every request re-sends the whole history.*

### The same loop in three wire formats

The providers encode the same idea differently, and a model-agnostic harness must translate between them. Anthropic uses `tool_use` and `tool_result` content blocks paired by `id`/`tool_use_id`, with `stop_reason: end_turn` meaning "done". OpenAI's Responses API uses `function_call` and `function_call_output` items paired by `call_id`, and has no explicit done flag: a response without `function_call` items is the final answer ([OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling)). Gemini uses `functionCall` and `functionResponse` parts paired by `id`, with `finishReason: STOP` ([Gemini API reference](https://aistudio.google.com/api-reference/generate-content)).

| Concept | Anthropic Messages | OpenAI Responses | Gemini generateContent |
|---|---|---|---|
| Model asks for a tool | `tool_use` block | `function_call` item | `functionCall` part |
| Harness returns a result | `tool_result` block in a `user` message | `function_call_output` item | `functionResponse` part |
| Pairing key | `id` / `tool_use_id` | `call_id` | `id` |
| Failure flag | `is_error: true` | error text in `output` | `"error"` key in `response` |
| "Done" signal | `stop_reason: end_turn` | no `function_call` items | `finishReason: STOP` with no `functionCall` |

Two pairing rules trip up new harnesses. On Anthropic, "the `tool_result` blocks must come FIRST in the content array. Any text must come AFTER all tool results", and breaking this returns a 400 error reading "tool_use ids were found without tool_result blocks immediately after" ([Anthropic](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)). Adding text right after tool results also tends to produce empty `end_turn` responses ([Anthropic: stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)). The general lesson is that **every tool call must get exactly one result, placed immediately after it**. Every later layer in this report has to respect that invariant, including cancellation, approvals and steering.

## Fourteen concerns turn six lines into a production harness

The six-line loop works in a demo and fails in production. Each layer below starts with the failure it prevents, then shows how real harnesses build it. The layers are additive: a robust loop has all of them.

### Layer 1: errors become results, not exceptions

**The problem.** Tools fail constantly: files are missing, commands time out, arguments are malformed. If a tool error throws an exception out of the loop, the whole run dies over a recoverable mistake.

**How it works.** Every mature harness turns a tool failure into a normal tool result marked as an error, so the model can read it and adapt. Anthropic returns `tool_result` with `is_error: true`, while warning that Claude "might then call the tool again ... so limit how many retries your loop allows" ([Anthropic](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)). The OpenAI Agents SDK's per-tool timeout defaults to `"error_as_result"`, and an unknown tool name produces a model-visible "tool not found" output ([tool.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/tool.py)). Manus argues that keeping failed actions and stack traces in context lets the model "update its beliefs" ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)). Malformed arguments get a layered defence: strict or constrained decoding where the provider supports it (`strict: true` on Anthropic guarantees schema-valid inputs), then heuristic JSON repair, then schema validation, then the validation error returned as a tool error ([Pydantic AI](https://pydantic.dev/docs/ai/harness/repair-tool-arguments/)). One subtle trap: a hallucinated tool name left verbatim in history can make the provider reject the *next* request, so harnesses replace it with a placeholder and a synthetic error ([LangChain forum](https://forum.langchain.com/t/message-function-name-was-web-search-243532335-e-but-must-be-a-z-a-z-0-9-or-contain-underscores-dashes-and-non-consecutive-dots-with-a-maximum-length-of-256/2968)).

### Layer 2: parallel tools under a readers–writer rule

**The problem.** In the example above, the model asked for `read_file` and `grep` at once. Running them one after another wastes time. Running *everything* in parallel is dangerous: two edits to the same file, or an edit racing a test run, corrupt the workspace.

**How it works.** The industry converged on the database "readers–writer lock" idea. Tools that only read run together; tools that change state run alone, as barriers. Codex gives parallel-safe tools a read lock and all other tools a write lock on a shared `RwLock`, so an exclusive tool waits for every reader and blocks everyone else ([parallel.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/parallel.rs)). Claude's Agent SDK states it plainly: "Read-only tools (like `Read`, `Glob`, `Grep`, and MCP tools marked as read-only) can run concurrently. Tools that modify state (like `Edit`, `Write`, and `Bash`) run sequentially", and custom tools default to sequential unless marked `readOnlyHint` ([Agent SDK](https://code.claude.com/docs/en/agent-sdk/agent-loop)). Pydantic AI defines the barrier precisely: "A `sequential=True` tool is a barrier: tools emitted before it complete first, it runs alone, and tools emitted after it start only once it finishes" ([tool_manager.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/tool_manager.py)). Gemini CLI batches only *contiguous* parallelizable calls, forces edit tools to be serial, and lets the model demand ordering with `wait_for_previous: true` ([scheduler.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/scheduler/scheduler.ts)). Whatever the execution order, results go back **in the order the model emitted the calls** (Vercel's `mapWithConcurrency` "preserv[es] result order") ([tool-call-concurrency.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/tool-call-concurrency.ts)).

```mermaid
flowchart LR
  R["Model reply with 4 calls<br/>read A, read B, edit C, read D"] --> P["Check each tool's read_only flag"]
  P --> G1["Batch 1 runs together<br/>read A and read B share the read lock"]
  G1 --> G2["Barrier: edit C runs alone<br/>holding the write lock"]
  G2 --> G3["Batch 2<br/>read D"]
  G3 --> O["Results returned in emission order<br/>A, B, C, D"]
```
*Diagram 3. Readers–writer dispatch: reads overlap, writes are exclusive barriers, and results keep the model's order.*

### Layer 3: streaming, and committing only complete messages

**The problem.** Users want to see output as it is generated, so harnesses stream. But a stream can die halfway. If the harness has already added half a message to history, or started running a tool whose arguments were cut off, the transcript is corrupt and the side effect is wrong.

**How it works.** Tool-call arguments stream as *fragments of a JSON string*. On Anthropic the event order is `message_start`, then for each content block `content_block_start`, many `content_block_delta`s and `content_block_stop`, then `message_delta` (which carries the stop reason and usage) and `message_stop`. Anthropic notes that "the deltas are *partial JSON strings*, whereas the final `tool_use.input` is always an *object*", so you accumulate and parse only at `content_block_stop` ([Anthropic streaming](https://platform.claude.com/docs/en/build-with-claude/streaming)). OpenAI's equivalent closing events are `response.function_call_arguments.done` and `response.output_item.done` ([OpenAI](https://developers.openai.com/api/docs/guides/function-calling)). Harnesses then choose between two dispatch strategies. "Commit at message end" waits for the whole response and is what most frameworks do. "Dispatch at block end" starts each tool as soon as its block closes, overlapping tool time with generation. Codex does this by racing the next stream event against in-flight tool futures and cancellation inside a `tokio::select!` ([codex turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)). Either way, the **history** is committed only after the full response arrives. The practitioner rule is blunt: "Never store a half-finished assistant message. A partial `tool_use` block has incomplete input, and running it is a bug" ([Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)). Pydantic AI adds a related rule: if the consumer stops reading early, the node still runs the stream to completion, so a step is never half-applied ([_agent_graph.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_agent_graph.py)).

```mermaid
sequenceDiagram
  participant M as Model stream
  participant B as Block buffers
  participant L as Loop
  M->>B: message_start
  M->>B: block 0 text deltas, then block_stop 0
  M->>B: block 1 tool_use start, with id and name
  M->>B: input_json_delta fragments of the arguments
  M->>B: block_stop 1
  B->>L: parse block 1 JSON, the call is now complete
  Note over L: optional early dispatch here, as Codex does
  M->>L: message_delta with stop_reason tool_use and usage
  M->>L: message_stop
  Note over L: only now commit the assistant message to history
```
*Diagram 4. Streaming: buffer argument fragments per block, parse at block close, and commit history only at message end.*

Transport failures belong in this layer too. The practitioner consensus for late 2026 is "4xx means change the request; 429/5xx mean wait and resend". In practice, 400, 401, 403, 404 and 413 surface as bugs, 429 honours `retry-after`, and 500, 529 (overloaded) and connection errors back off or fail over to another model ([Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)). Two traps recur. SDKs already retry (the Anthropic TypeScript SDK retries twice by default), so a harness retry loop on top multiplies requests. SDK retries also cover only failures *before* the response starts; a mid-stream failure reaches your code. Stalled streams need a time-to-first-token timeout plus an inter-chunk idle timeout of roughly 30–60 seconds ([LearnBackend](https://learnbackend.com/guides/llm-api-retries-timeouts-fallbacks/)). The rule that ties this together: **retry the model call, never the side effect.**

### Layer 4: deciding when to stop is a multi-input decision

**The problem.** "Stop when there are no tool calls" is too simple. Models stop early, never stop, get truncated by `max_tokens`, refuse, or pause. Users type new instructions mid-run. And when a limit fires, a bare exception throws away everything the agent learned.

**How it works.** The provider's stop reason is the first input. Anthropic documents exactly seven values: `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal` and `model_context_window_exceeded` ([Anthropic: stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)). Each needs its own handling:

| Stop reason | What it means | Correct loop reaction |
|---|---|---|
| `tool_use` | Model wants a client tool | Run tools, send one result per call, continue |
| `end_turn` | Model believes it is finished | Run stop checks (verification, stop hooks), then finish |
| `max_tokens` | Output limit hit, possibly mid-`tool_use` | If the last block is an incomplete `tool_use`, retry with a higher limit; never execute it |
| `pause_turn` | Server-side tool loop hit its iteration limit (default 10) | Re-send the paused content unchanged, add no user message |
| `refusal` | Policy refusal, returned as HTTP 200 | Report it, or retry on a fallback model |
| `model_context_window_exceeded` | Response filled the window | Treat as truncated; compact, then retry |

Gemini adds loop-relevant values such as `MALFORMED_FUNCTION_CALL`, `TOO_MANY_TOOL_CALLS` and `MISSING_THOUGHT_SIGNATURE` ([Gemini API](https://aistudio.google.com/api-reference/generate-content)).

Mature harnesses then combine the stop reason with other inputs. Codex computes `needs_follow_up = model_needs_follow_up || has_pending_input || resume_prompt`, compacts mid-turn if needed, and only then runs Stop hooks ([turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)). Unofficial analyses of a leaked March 2026 Claude Code build count eight or nine distinct `continue` sites. Examples are reactive compaction after an HTTP 413, recovery after `max_tokens` (up to three times), a stop-hook block and a token-budget continuation, and the loop records *why* it continued in a `transition.reason` field ([harrisonsec, DEV](https://dev.to/harrisonsec/claude-code-deep-dive-part-2-the-1421-line-while-loop-that-runs-everything-121)). Claude Code's hooks make the stop decision programmable: a `Stop` hook that exits with code 2 "prevents Claude from stopping, continues the conversation", which is the mechanism behind goal and Ralph plugins ([hooks reference](https://code.claude.com/docs/en/hooks)).

Hard caps are the last input, and their defaults differ by more than two orders of magnitude. That spread shows there is no consensus number:

| Harness | Default cap | What happens at the cap |
|---|---|---|
| Claude Agent SDK | none (`max_turns`, `max_budget_usd` unset) | `error_max_turns` / `error_max_budget_usd` result ([docs](https://code.claude.com/docs/en/agent-sdk/agent-loop)) |
| OpenAI Agents SDK | 10 turns | `MaxTurnsExceeded`, unless an error handler supplies output ([run_config.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_config.py)) |
| Vercel AI SDK | 1 step (`generateText`), 20 (`ToolLoopAgent`) | `stopWhen` ends the loop ([generate-text.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/generate-text.ts)) |
| smolagents | 20 steps | one extra call to synthesize a final answer ([agents.py](https://github.com/huggingface/smolagents/blob/main/src/smolagents/agents.py)) |
| Pydantic AI | 50 requests | `UsageLimitExceeded`; warns at 80% ([usage.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/usage.py)) |
| Gemini CLI | 100 per prompt, 30 per sub-agent | sub-agents get a 60-second grace turn ([local-executor.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/agents/local-executor.ts)) |
| OpenHands | 500 iterations | `MaxIterationsReached` ([local_conversation.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py)) |
| LangGraph | 10,007 super-steps | `GraphRecursionError` ([LangGraph](https://docs.langchain.com/oss/python/langgraph/graph-api)) |

The best systems end gracefully rather than throwing. Gemini's sub-agents get a final 60-second chance ("You MUST call `complete_task` immediately with your best answer"), smolagents makes one more call to write a final answer, and goose asks the user "Would you like me to continue?" ([max_turns.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/max_turns.rs)). Budget timing matters as well. The Claude Agent SDK checks its budget *after* each response, so spend can overshoot by one response plus any running sub-agents, while Pydantic AI checks token limits *before* the next request ([Agent SDK](https://code.claude.com/docs/en/agent-sdk/agent-loop); [usage.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/usage.py)).

Put together, the loop is a small state machine. No vendor publishes one, so the diagram below is a reconstruction from the cited behaviour of Claude's SDK (`terminal_reason` values such as `aborted_streaming` and `aborted_tools`), the OpenAI Agents SDK's `NextStep*` types, OpenHands' RUNNING/PAUSED/STUCK/FINISHED statuses and Vercel's `shouldStartNextStep` ([types.py](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py); [turn_resolution.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_internal/turn_resolution.py)).

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Sampling: user input or resume
  Sampling --> Sampling: transient error, retry
  Sampling --> Interrupted: user abort mid-stream
  Sampling --> Classify: stream complete
  Classify --> Done: no tool calls and stop checks pass
  Classify --> Sampling: stop hook or goal check says continue
  Classify --> ToolGate: tool calls present
  Classify --> Truncated: max_tokens or window full after recovery fails
  ToolGate --> AwaitingApproval: needs a human
  AwaitingApproval --> ToolGate: approve or deny, resumed from saved state
  ToolGate --> Executing: allowed, denied calls become error results
  Executing --> Interrupted: user abort mid-tool
  Executing --> LimitCheck: all results gathered
  LimitCheck --> Truncated: step, budget or time cap hit
  LimitCheck --> Sampling: append results, next step
  Interrupted --> Idle: write cancelled results for open calls, save
  Done --> [*]
  Truncated --> [*]
```
*Diagram 5. The loop as a state machine, with pause, resume and cancel exits. Resume always re-enters at a step boundary, never mid-call.*

One consequence of the pairing rule deserves emphasis. If the user cancels while tools are running, the harness must still write a result for every outstanding call before the next request, or the API rejects the history. goose does exactly this, synthesizing "Tool call was interrupted before completing" for every pending request ([machine.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/machine.rs)).

### Layer 5: thinking, carried forward byte-for-byte

**The problem.** Reasoning models "think" before they answer, and that thinking is most valuable *between* tool calls: deciding what the last result means and what to try next. If the harness drops or edits the thinking when it sends the next request, the model loses its train of thought, or the request fails outright.

**How it works.** All four major API families now return reasoning as an opaque artifact attached to the assistant message, and require it to be sent back unchanged inside a tool loop. On Anthropic, thinking blocks hold "a summary or no text, never the raw thinking", plus a `signature`, "an encrypted copy of the full thinking" ([Anthropic: Thinking](https://platform.claude.com/docs/en/build-with-claude/thinking)). The loop rule is: "send the assistant message whole, with every `thinking` and `redacted_thinking` block in its original order". Editing or reordering returns a 400; dropping all blocks silently loses the reasoning ([Anthropic: Thinking with tool use](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/tool-use)). OpenAI says "any reasoning items returned in model responses with tool calls must also be passed back with tool call outputs" ([OpenAI](https://developers.openai.com/api/docs/guides/function-calling)). Gemini 3 and 4 "must pass back thought signatures during function calling, otherwise you will get a validation error" ([Google](https://aistudio.google.com/docs/thought-signatures?generate-content=true)). DeepSeek returns plaintext `reasoning_content` that "must be fully passed back" in tool loops or the API returns 400 ([DeepSeek](https://api-docs.deepseek.com/guides/thinking_mode)).

```mermaid
sequenceDiagram
  participant H as Harness
  participant M as Model API
  participant T as Tool
  H->>M: tools + system + history + user message, effort medium
  M-->>H: thinking block with signature, then tool_use id 1
  H->>T: run tool 1
  T-->>H: result
  H->>M: same prefix + assistant message UNCHANGED + tool_result id 1
  M-->>H: thinking block with signature, then final text, end_turn
  Note over H: never edit, reorder or drop earlier blocks<br/>append only, or reasoning is lost or the call fails with 400
```
*Diagram 6. Thinking blocks ride along inside the assistant message and must be replayed exactly on the next step.*

Late 2026 added a stricter rule that changes loop design. On the newest Claude models (Opus, Sonnet and Haiku 5.5, Fable and Mythos 5.x), a thinking block is bound to "`system`, `tools`, and every earlier message. If any of them changes, the block fails the prefix check, and the request can get a 400 error. So only add to a conversation" ([Anthropic: Preserved thinking](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking)). OpenAI's newer models likewise "drop reasoning items that follow a prefix change", where a prefix change includes shortening a tool result, rewriting a developer message or summarizing older turns ([OpenAI](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged.md)). Both APIs report silent drops in an `input_transformations` field, which a harness should watch. The practical consequence: **a modern loop's history is append-only**. Three more hazards follow. Changing the thinking setting mid-turn on Anthropic does not error; "It serves that request with thinking off and can strip thinking blocks" ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/tool-use)). Forced tool choice (`tool_choice: any` or a specific tool) returns a 400 on Opus 5.5, Sonnet 5.5 and Fable/Mythos 5.1–5.2, so a harness cannot force a `finish` tool there ([Anthropic: Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)). And opaque reasoning is account-bound: OpenAI encrypted content "only verifies in the issuing organization" ([Pydantic AI](https://pydantic.dev/docs/ai/advanced-features/thinking/)), so a gateway that load-balances one conversation across keys quietly degrades reasoning.

For a model-agnostic harness, the right shape is **one canonical transcript with per-provider renderers**. Anthropic's guidance is "Don't remove thinking, and don't keep a separate history for each model"; blocks another model cannot read are dropped for that request without error and come back when you switch back ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/preserved-thinking)). Pydantic AI shows the cross-provider fallback: a different provider receives the reasoning "as text in the model's thinking tags rather than dropping it" ([Pydantic AI](https://pydantic.dev/docs/ai/advanced-features/thinking/)). LiteLLM's `modify_params = True` is the cautionary counter-example: to avoid a 400 it drops the `thinking` parameter for that turn, so the turn silently runs without reasoning ([LiteLLM](https://docs.litellm.ai/docs/reasoning_content.md)).

**How much to think.** Thinking is now a per-call setting (an "effort" level from roughly `none` to `max`), not a separate loop step. Anthropic's 15 December 2025 update recommends native thinking over its own earlier "think" tool "in most cases" ([Anthropic Engineering](https://www.anthropic.com/engineering/claude-think-tool)). Vendors say "Most of the gain in capability is already present at `high`", and `max` is "often for only a small gain" ([Anthropic: Effort](https://platform.claude.com/docs/en/build-with-claude/effort)). The strongest 2026 evidence favours starting low: in a study across four benchmarks, starting at the lowest effort and escalating only after a *verified* failure "matches or improves on fixed top effort across all models and benchmarks". Top effort cost up to **42×** more on easy tasks and sometimes failed tasks that lower effort solved ([arXiv 2610.34491](https://arxiv.org/abs/2610.34491)). Extra compute pays off most when a reliable checker can pick among attempts. Repeated sampling raised SWE-bench Lite from 15.9% to **56%** with 250 samples because tests could identify the right one, while without a verifier majority voting plateaus ([arXiv 2407.21787](https://arxiv.org/abs/2407.21787), 2024). By contrast, asking the model to "reflect and try again" without outside feedback is unreliable: "LLMs struggle to self-correct their responses without external feedback" ([arXiv 2310.01798](https://arxiv.org/abs/2310.01798), 2023).

```mermaid
flowchart TD
  S["Step at default effort"] --> V{"Verified?<br/>tests, validator or judge"}
  V -->|"pass"| D["Continue"]
  V -->|"fail once"| E["Retry one effort level higher,<br/>with the error as feedback"]
  E --> V2{"Verified?"}
  V2 -->|"pass"| D
  V2 -->|"fail"| B["Best-of-N: sample N candidates,<br/>rank them with the verifier"]
  B --> V3{"Any candidate passes?"}
  V3 -->|"yes"| D
  V3 -->|"no"| X["Escalate: stronger model or a human"]
```
*Diagram 7. A "think more only when it is proven necessary" policy. Each rung costs more and needs an external signal.*

Thinking also costs money twice. It is billed as output tokens whether or not you see it, and on keep-all Claude models earlier thinking is re-billed as input "at the length of the full thinking, even when its `thinking` text is empty" ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/thinking/reference/context-and-caching)). When reasoning uses up the output limit, Gemini and OpenRouter return `status: "incomplete"` with no message and still bill the reasoning ([OpenRouter](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens)), which a loop must treat as its own failure class.

### Layer 6: context, the resource that runs out

**The problem.** Every step re-sends the whole history, so each request is larger than the last. Long runs hit the context window, cost grows much faster than step count, and quality degrades well before the window is full.

**How it works, first the arithmetic.** Agents take tens of steps (a typical Manus task "requires around 50 tool calls"), and input dominates output by about 100:1 ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)). A worked example shows why. The prices are Anthropic's December 2026 list for Claude Opus 5.5: $4 per million input tokens, $5 for 5-minute cache writes, $0.20 for cache reads and $20 for output ([Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)). The task shape is an illustrative assumption: a 15,000-token fixed prefix (system prompt, tools and task), and each step adds about 2,000 tokens (500 of model output plus 1,500 of tool result).

| Quantity | Calculation | Result |
|---|---|---|
| Input sent at step *n* | 15,000 + 2,000 × (*n* − 1) | step 1: 15k; step 10: 33k; step 20: 53k |
| Total input over 20 steps | 20 × 15k + 2k × (0 + 1 + … + 19) | **680,000 tokens** |
| Total output | 20 × 500 | 10,000 tokens (a 68:1 ratio) |
| Cost without caching | 680k × $4/M + 10k × $20/M | **≈ $2.92** |
| Cost with caching | ~627k cache reads × $0.20/M + ~53k writes × $5/M + output $0.20 | **≈ $0.60** (about 5× cheaper) |
| Doubling to 40 steps, uncached | 40 × 15k + 2k × 780 | ≈ 2.16M input tokens, more than 3× the 20-step figure |

Input grows **quadratically** with step count, so prompt caching is what makes agents affordable. OpenAI's Codex team describes the same effect: with cache hits, "sampling the model is linear rather than quadratic" ([OpenAI](https://openai.com/index/unrolling-the-codex-agent-loop)), and Manus calls KV-cache hit rate "the single most important metric for a production-stage AI agent". No authoritative per-step latency figures were found. Latency per step is time-to-first-token, plus output tokens divided by throughput, plus tool time, and should be measured per deployment.

**Keeping the cache warm.** Caches match on an exact prefix. Anthropic builds the prefix in the order `tools`, then `system`, then `messages`, and a change at one level invalidates that level and everything after it. Adding tool results as user messages keeps the cache valid, which is the normal loop step. Anthropic allows up to four cache breakpoints and a 5-minute default lifetime that refreshes on every hit ([Anthropic: Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)). OpenAI caches automatically, but "Cache reuse requires the entire rendered prefix to match" ([OpenAI: Prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching)). The design rules follow directly: keep the system prompt free of timestamps, enumerate tools in a stable order (an MCP tool-ordering bug caused Codex cache misses), and append configuration changes as new messages rather than editing old ones ([OpenAI](https://openai.com/index/unrolling-the-codex-agent-loop)). Manus goes further and masks unavailable tools at decoding time instead of removing their definitions, to keep the prefix intact ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)).

```mermaid
flowchart LR
  subgraph REQ["Request for step N, sent whole every time"]
    T["1 Tools"] --> S["2 System and project rules"] --> H["3 History, steps 1 to N-1<br/>with thinking and tool results"] --> R["4 New tool results for step N"]
  end
  T -.->|"cached"| C[("Provider prompt cache")]
  S -.->|"cached"| C
  H -.->|"cached up to the last breakpoint"| C
  BIG["Tool output over the size threshold"] -->|"offload"| F[("Files or memory store")]
  F -->|"path + short preview only"| R
```
*Diagram 8. What one step sends. The stable front is cached, the history only grows, and big outputs go to files with a pointer left behind.*

**Context rot.** "It fits in the window" is not the same as "the model will use it well". Chroma tested 18 models and found performance "grows increasingly unreliable as input length grows". On LongMemEval, focused prompts of about **300 tokens** scored significantly higher than full prompts of about **113k tokens** for every model family ([Chroma](https://www.trychroma.com/research/context-rot), 2025). The OpenDev terminal agent saw system-prompt rules stop being followed after about 15 tool calls ([arXiv 2603.05344](https://arxiv.org/html/2603.05344v3)). Smaller, focused context is a quality lever as well as a cost lever. The Chroma results come from 2025 models, and no replication on December 2026 frontier models was found.

**The reduction ladder, cheapest first.** Harnesses shrink context in order of cost and risk. The cheapest move is **offloading**: OpenDev writes tool outputs over 8,000 characters to files and keeps a 500-character preview, and Manus keeps compression "restorable" by dropping content but keeping the path or URL. Next is **clearing**: Anthropic's `clear_tool_uses_20250919` context edit triggers at 100k tokens by default and keeps the last three tool uses ([Anthropic: Context editing](https://platform.claude.com/docs/en/build-with-claude/context-editing)). Anthropic calls tool-result clearing the "safest lightest touch" ([Anthropic](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)). Then comes **compaction** (summarizing). Anthropic's threshold compaction defaults to a 150,000-token trigger (minimum 50,000). It returns a `compaction` block, and the API "automatically drops all content blocks prior to the `compaction` block" on later requests ([Anthropic](https://platform.claude.com/docs/en/build-with-claude/compaction-threshold)). Its newer on-demand compaction is "recommended wherever it is available", and is the only option that keeps retained turns' thinking valid on preserved-thinking models ([Anthropic: Compaction](https://platform.claude.com/docs/en/build-with-claude/compaction)). OpenAI's `/responses/compact` returns an encrypted compaction item; for custom compaction, "place the compacted item at the end of the model's context" ([OpenAI](https://developers.openai.com/api/docs/guides/keep-prefix-unchanged.md)). The last resort is a **fresh restart** from durable notes. OpenDev's staged ladder (warn at 70%, mask at 80%, prune at 85%, keep only recent outputs at 90%, summarize at 99%) cut peak observation context by about 54%, doubled session length from 15–20 to 30–40 turns, and cut cached-input cost by about 88% ([arXiv 2603.05344](https://arxiv.org/html/2603.05344v3)). Gemini CLI compresses at 50% and keeps the newest 30% ([chatCompressionService.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/context/chatCompressionService.ts)).

```mermaid
flowchart TD
  A["Context grows after each step"] --> B{"How full is the window?"}
  B -->|"under 70 percent"| N["Do nothing, keep the prefix stable for the cache"]
  B -->|"one huge output"| O["Offload it to a file,<br/>keep path + 500-char preview"]
  B -->|"about 80 percent"| E["Clear or mask old tool results and old thinking"]
  B -->|"about 85 to 90 percent"| P["Compact: summarize older turns,<br/>keep recent turns verbatim"]
  P --> M["Memory and notes files keep what must survive"]
  B -->|"stuck or rotted"| X["Restart a fresh context<br/>from plan, progress and git"]
```
*Diagram 9. The context-pressure ladder: cheap, reversible moves first, summarization late, fresh restart last.*

Two cautions apply. Every reduction step edits history, so it breaks the cache at that point and, on the newest models, can invalidate later reasoning. That is why vendors push native or end-appended compaction, with each compaction treated as a deliberate boundary. And summarizing earlier summaries accumulates errors, so OpenDev regenerates summaries from the full history instead ([arXiv 2603.05344](https://arxiv.org/html/2603.05344v3)).

**Memory beyond the window.** Compaction decides what to forget, and memory decides what must survive. Anthropic's client-side memory tool lets Claude `view`, `create`, `str_replace`, `insert`, `delete` and `rename` files under `/memories`. The API injects the instruction "ASSUME INTERRUPTION: Your context window might be reset at any moment", and the docs recommend pairing it with compaction: "compaction keeps the active context small… and memory preserves the information that must survive summarization" ([Anthropic: Memory tool](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)). Letta (the successor to MemGPT) uses a four-tier hierarchy: in-context editable memory blocks, partly loaded files, an archival vector store, and external retrieval ([Letta](https://docs.letta.com/guides/agents/context-hierarchy)). Production long-runners mostly use plain files. Codex long runs keep `prompt.md`, `plans.md`, `implement.md` and `documentation.md` ([OpenAI](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex)), and Manus rewrites a `todo.md` so it is "reciting its objectives into the end of the context" ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)).

### Layer 7: approvals and steering as durable pauses

**The problem.** Some actions need a human yes, such as deleting a branch, sending an email or paying an invoice. A loop that blocks a thread while waiting cannot survive a deploy, a laptop lid closing or a multi-day wait. Users also want to redirect a running agent ("use the staging database instead") without breaking it.

**How it works.** Approvals converged on one design: **the loop returns a serializable "pending decision" state** instead of blocking. In the OpenAI Agents SDK, a tool with `needs_approval` produces `NextStepInterruption`, and the run returns. The caller approves or rejects on a `RunState` that serializes with `to_json`, then resumes ([run_state.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_state.py)). OpenHands sets `WAITING_FOR_CONFIRMATION`, LangGraph calls `interrupt()` and resumes with `Command(resume=value)` on the same thread, and Pydantic AI ends the run with `DeferredToolRequests` ([LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts); [_deferred.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_deferred.py)). Two safety details matter. LangGraph's interrupted node "restarts from the beginning of the node", so any side effect before `interrupt()` runs twice and must be idempotent ([LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts)). OpenAI warns that `RunState` snapshots are unauthenticated, while AI SDK 7 HMAC-signs approvals ([OpenAI HITL](https://openai.github.io/openai-agents-python/human_in_the_loop/); [AI SDK 7](https://vercel.com/blog/ai-sdk-7)). A denied call still needs a result: Claude's SDK returns "a rejection message as the tool result" ([Agent SDK](https://code.claude.com/docs/en/agent-sdk/agent-loop)).

```mermaid
sequenceDiagram
  participant M as Model
  participant L as Loop
  participant S as State store
  participant P as Person
  M-->>L: tool_use delete_branch, policy says needs approval
  L->>S: save RunState with the pending call and a signed token
  L-->>P: approval request, run status paused
  Note over L: no thread waits, the process may exit
  P->>L: approve with token, minutes or days later
  L->>S: load RunState, check the token and expiry
  L->>L: run the tool once, with an idempotency key
  L->>M: history + tool_result
  Note over L,M: on reject, the tool_result says denied with is_error true
```
*Diagram 10. Approval as a durable pause: save state, return, and resume from the saved state when the decision arrives.*

Steering uses a pending-input queue drained at a defined **boundary**. Codex drains queued user input at the top of every iteration and can preempt an in-flight sample ([turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)). Vercel's `experimental_steering` "adds user messages to the generation at the next step boundary" ([generate-text.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/generate-text.ts)), and goose injects guidance "when the agent is between model and tool turns" ([steer.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/steer.rs)). The boundary rule is strict: never between a tool call and its result. Gemini CLI even withholds IDE context while a call is pending, because the "functionResponse part ... [must] immediately follow a functionCall part" ([client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts)). OpenDev bounds the queue at 10 and found reminders injected as user-role messages worked better than system-role ones ([arXiv 2603.05344](https://arxiv.org/html/2603.05344v3)).

### Layer 8: a journal that survives crashes

**The problem.** Processes crash, containers get rescheduled and laptops sleep. An agent that loses its conversation must redo work, and it may not even know what it already did, such as which emails it sent.

**How it works.** The best evidence arrived on 30 November 2026. IBM researchers injected crashes at model-call boundaries on TauBench and AppWorld. Resuming without a conversation snapshot passed only **78% and 95%** of runs and cost 22–25% more tokens. A snapshot that included tool results recovered "losslessly at every crash depth", with the same outcome, the same token count and the same sequence of model calls ([arXiv 2612.00477](https://arxiv.org/abs/2612.00477)). The minimal durable unit is therefore **each completed model response plus each tool result**. That is what durable-execution engines already journal: Temporal, Restate, DBOS and Inngest all record every external call and, on recovery, replay the orchestration code while serving completed calls from history ([Restate](https://docs.restate.dev/ai)). Restate notes that "completed model calls aren't paid for twice". No engine gives exactly-once side effects. Temporal warns an activity body "may run, and partially complete, more than once" ([Temporal](https://temporal.io/blog/idempotency-and-durable-execution)). Side-effecting tools therefore need **idempotency keys** derived from the tool-call ID or `(run_id, step_id)`, for example passed to a payment API or used with `ON CONFLICT DO NOTHING` ([Agentwright](https://dev.to/agentwrightapp/claude-api-errors-in-an-agent-loop-what-to-retry-what-to-surface-and-what-never-to-run-twice-4em6)).

```mermaid
sequenceDiagram
  participant L as Loop
  participant J as Journal
  participant M as Model
  participant T as Tool
  L->>M: step 7 request
  M-->>L: complete response
  L->>J: append step 7 response
  L->>T: run call c7 with key run42-step7-c7
  T-->>L: result
  L->>J: append step 7 result
  Note over L: process crashes here
  L->>J: on restart, read entries 1 to 7 and rebuild state
  Note over L: journaled steps are not re-run or re-billed
  L->>M: step 8 request with identical history
```
*Diagram 11. Journal-based crash recovery: append after every response and every result, rebuild on restart, and continue as if nothing happened.*

OpenHands and goose take this to its conclusion. OpenHands keeps an append-only event list as the source of truth and treats the agent as stateless over it, and goose reloads persisted state at the start of every iteration ([agent.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/agent/agent.py); [machine.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/machine.rs)). The IBM study also found something counterintuitive. For tasks that failed even without a crash, a restart *without* history sometimes succeeded by abandoning a bad trajectory, which makes a fresh restart a useful recovery rung, not just a crash handler.

### Layer 9: stuck detection with an escalation ladder

**The problem.** Models get stuck repeating the same action, a "doom loop". It wastes money and time, and shipped harnesses still miss it: a November 2026 OpenCode issue reports identical calls repeating with no circuit breaker ([opencode #66693](https://github.com/anomalyco/opencode/issues/66693)). In the MAST study of 1,642 multi-agent traces, **step repetition was the most common failure mode at 15.7%** ([MAST, arXiv 2503.13657](https://arxiv.org/html/2503.13657)).

**How it works.** Detection quality varies widely. Gemini CLI aborts after 5 identical tool calls or 10 repeated content chunks and adds an LLM self-check after 30 turns. OpenHands' `StuckDetector` covers five patterns (repeating action/observation, repeating action/error, monologue, alternating patterns and context-window error loops). Claude Code's detection is manual only, and Codex has none ([arXiv 2609.00006](https://arxiv.org/html/2609.00006); [loopDetectionService.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/services/loopDetectionService.ts)). The best-specified design is OpenRouter's from November 2026. It **fingerprints** each call as the tool name plus canonicalized arguments, counts a repeat only after the model has seen the prior result, and escalates: observe at a streak of 2, block at 3, stop at 6, with optional "steer" (nudge) and "escalate" (switch to a stronger model) rungs between. Models evade naive detectors by tweaking arguments (`INV-2291` → `inv-2291`), so a per-tool `loopKey` normalizes them, and a separate counter tracks consecutive failures regardless of arguments. In their demo, detection cut tool calls from **314 to 64** and spend from **$0.29 to $0.05** ([OpenRouter](https://openrouter.ai/blog/tutorials/ai-agent-infinite-loop/)). OpenDev adds the decisive design point: block execution, don't just warn, because "injected text can be ignored, but an execution halt cannot". Nudges need budgets too, and OpenDev caps error nudges at 3 and incomplete-todo nudges at 2 ([arXiv 2603.05344](https://arxiv.org/html/2603.05344v3)).

```mermaid
flowchart LR
  C["New tool call"] --> F["Fingerprint = tool name + canonical args<br/>or a per-tool loop_key"]
  F --> K{"Streak of identical fingerprints,<br/>counted after the model saw the last result"}
  K -->|"1"| RUN["Run normally"]
  K -->|"2"| OBS["Observe: log it, still run"]
  K -->|"3"| BLK["Block: skip execution, return an error result<br/>saying a retry will not help"]
  K -->|"4 to 5"| ST["Optional: steer nudge,<br/>or escalate to a stronger model"]
  K -->|"6"| STOP["Stop as truncated stuck,<br/>or pause for a human"]
```
*Diagram 12. The stuck-detection escalation ladder. Polling tools opt out by setting their loop key to off.*

### Layer 10: verification grounded in signals the model did not produce

**The problem.** Agents claim success too early. Anthropic saw three versions of this on long coding tasks: "one-shotting" too much at once, later sessions declaring the job done because progress existed, and features marked complete after unit tests even though they did not work end-to-end ([Anthropic](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). MAST counts verification failures at **23.5%** of all failures: incorrect verification 9.1%, missing or incomplete verification 8.2% and premature termination 6.2% ([MAST](https://arxiv.org/html/2503.13657)).

**How it works.** Verifiers differ in how far you can trust them. Strongest are deterministic checks such as tests, linters, type checkers, schema validators and the real environment state. Next come trained verifiers and reward models. Then LLM judges, which reach "over 80% agreement" with humans but show position, verbosity and self-enhancement biases ([arXiv 2306.05685](https://arxiv.org/abs/2306.05685), 2023). Weakest is self-critique with no external signal. Production harnesses wire verification into the stop decision. Hermes' verify-on-stop guard "turns a text-only answer into a continuation if code changed without fresh verification" ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). Aider feeds lint and test failures back as the next message, capped at 3 reflections ([base_coder.py](https://github.com/Aider-AI/aider/blob/main/aider/coders/base_coder.py)). OpenAI's long Codex runs use a "Stop-and-fix rule: if validation fails, repair before moving on" ([OpenAI](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex)). Anthropic's judge guidance adds three practices: calibrate against human experts, give the judge an "Unknown" option so it does not invent a verdict, and use one isolated judge per dimension ([Anthropic: evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)). Guardrail classifiers such as Llama Guard are a different kind of check: they screen for policy violations, not task correctness ([arXiv 2312.06674](https://arxiv.org/abs/2312.06674)). The payoff of external critics is large where they exist. LLM-Modulo paired a generator with sound critics and lifted Claude-3.5-Sonnet on TravelPlanner from 4.4% to 25% ([arXiv 2411.14484](https://export.arxiv.org/pdf/2411.14484)). Adding a task-objective verification step to ChatDev raised success by 15.6% ([MAST](https://arxiv.org/html/2503.13657)).

```mermaid
flowchart LR
  A["Agent proposes an action or result"] --> G{"Guardrail<br/>policy check"}
  G -->|"unsafe"| BLK["Block, or ask a human"]
  G -->|"ok"| X["Execute"]
  X --> V{"Verifier stack"}
  V --> V1["Deterministic: tests, lint, schema, env state"]
  V --> V2["Trained: reward or decision model"]
  V --> V3["LLM judge with rubric, Unknown allowed"]
  V1 & V2 & V3 --> R{"Verdict"}
  R -->|"pass"| N["Next step, or finish"]
  R -->|"fail + feedback"| F["Feed back as a tool error and retry,<br/>within the nudge budget"]
```
*Diagram 13. Guardrails ask "is this allowed?". Verifiers ask "is this correct?". Both return verdicts the loop can act on.*

### Layer 11: sub-agents, and how agents talk to each other inside a loop

**The problem.** One context window cannot hold a broad research task, and one long transcript rots. Splitting work across agents adds a new problem: they must communicate, and every message between them is a chance to lose or distort information.

**How it works.** There are four topologies, and they differ in who holds control and what flows back. With **agent-as-tool** (orchestrator-worker), the parent calls the child like a tool, the child runs its own loop in a fresh context, and only its final answer comes back as one tool result. Claude's SDK says "A subagent returns only its final response, so your main agent's context grows by a summary" ([Agent SDK](https://code.claude.com/docs/en/agent-sdk/agent-loop)), and Gemini CLI returns a typed `OutputObject {result, terminate_reason, turn_count, duration_ms}` ([Gemini CLI agents](https://github.com/google-gemini/gemini-cli/tree/main/packages/core/src/agents)). With a **handoff**, the same loop swaps which agent is active and the history continues. In the OpenAI Agents SDK, a handoff tool produces `NextStepHandoff`, which switches `current_agent` ([Agents SDK](https://openai.github.io/openai-agents-python/agents/)). A **router** classifies the input up front and dispatches to specialists. A **graph** uses explicit edges, such as LangGraph's `Command(goto=..., graph=Command.PARENT)` to jump to a parent graph node and `Send` to fan out the same node in parallel ([LangGraph](https://docs.langchain.com/oss/python/langgraph/graph-api)). OpenTelemetry's new GenAI conventions name the two communication modes directly: `gen_ai.transfer.mode` is `return_to_caller` or `pass_control` ([OTel execute tool](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/execute-tool.md)).

```mermaid
sequenceDiagram
  participant O as Orchestrator loop
  participant W1 as Worker loop 1
  participant W2 as Worker loop 2
  O->>O: sample, reply has tool_use Agent a and tool_use Agent b
  par fan out
    O->>W1: fresh context with task a, own tools, step cap, budget share
    W1->>W1: sample, tool, sample, until end_turn
    W1-->>O: tool_result a = final summary + terminate_reason + usage
  and
    O->>W2: fresh context with task b
    W2-->>O: tool_result b = final summary
  end
  O->>O: sample with both results, then synthesize or spawn more
```
*Diagram 14. Sub-agent nesting. Each worker is a complete loop, and only its summary crosses back into the parent's context.*

```mermaid
flowchart LR
  subgraph AAT["Agent as tool: control returns"]
    A1["Orchestrator"] -->|"task text only"| B1["Worker in a fresh context"]
    B1 -->|"final summary only"| A1
  end
  subgraph HO["Handoff: control moves"]
    A2["Triage agent"] -->|"whole shared history"| B2["Specialist agent"]
    B2 --> U2["Answers the user directly"]
  end
```
*Diagram 15. Agent-as-tool returns a summary to the caller. A handoff passes control and the full history to the next agent.*

The trade-offs are measured. LangChain compared the patterns and found that on multi-domain tasks sub-agents used about 5 calls and ~9K tokens versus 7+ calls and ~14K+ for handoffs, and that "Subagents processes 67% fewer tokens overall due to context isolation" compared with loading skills into one agent. Handoffs and skills saved 40–50% of calls on repeat requests ([LangChain](https://docs.langchain.com/oss/python/langchain/multi-agent)). Anthropic's research system had a lead agent spin up "3-5 subagents in parallel", cut research time "by up to 90% for complex queries", and beat single-agent Opus 4 by **90.2%** on an internal eval. Multi-agent runs used about **15×** the tokens of chat, against about 4× for single agents ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system), June 2025). The prompt encoded scaling rules: 1 agent with 3–10 calls for simple facts, 2–4 sub-agents for comparisons, more than 10 for complex research.

The communication risk is just as real. Cognition's parallel sub-agents built a Mario-style background and a mismatched bird for a Flappy Bird clone, because "actions carry implicit decisions, and conflicting decisions carry bad results"; it recommends a single-threaded agent for most coding work ([Cognition](https://cognition.com/blog/dont-build-multi-agents)). MAST's inter-agent misalignment category accounts for **32.4%** of failures. Its largest modes are reasoning–action mismatch at 13.2%, task derailment at 7.4% and failing to ask for clarification at 6.8% ([MAST](https://arxiv.org/html/2503.13657)). OpenDev found that sub-agents sharing the main agent's tools caused context pollution and conflicting todo updates, and fixed it by giving each role only the tools it needs ("The Planner cannot write because write tools do not exist in its schema") ([arXiv 2603.05344](https://arxiv.org/html/2603.05344v3)).

Asynchronous agents need a mailbox. Codex exposes `spawn_agent`, `send_message`, `wait_agent`, `interrupt_agent` and `close_agent`, plus a message board, and incoming mail can preempt the parent's sampling through the same mechanism as user steering ([multi_agents_spec.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/handlers/multi_agents_spec.rs)). That convergence is the key design insight: **user steering, sub-agent mail and approval decisions can share one inbox drained at step boundaries.** Gemini CLI also runs remote sub-agents over the A2A protocol, so a "sub-agent" can live in another process or organization behind the same tool interface ([Gemini CLI agents](https://github.com/google-gemini/gemini-cli/tree/main/packages/core/src/agents)). Limits on nesting matter. Gemini caps each sub-agent at 30 turns, Mastra caps delegated steps at the sub-agent's own default, goose limits sub-agent concurrency, and the Claude SDK's budget includes sub-agent spend. No cited harness documents a numeric recursion-depth limit; they cap turns per sub-agent instead.

### Layer 12: outer loops for work longer than one context

**The problem.** Some work takes hours or days: implementing 200 features, or pushing a performance score above a target. No single context window or single run can hold it, and long transcripts rot.

**How it works.** An outer loop treats one complete inner run as one step and decides between runs, carrying state in files and git rather than in the context window. The original "Ralph" loop is a bash one-liner, `while :; do cat PROMPT.md | claude-code ; done`. Each pass gets a fresh context, and tests and type checkers act as "backpressure" against bad output; its author expects about 90% completion and fits it to greenfield work ([Huntley](https://ghuntley.com/ralph/), July 2025). Anthropic's long-running harness formalized the pattern. An *initializer* session writes `init.sh`, a progress file, a JSON feature list of 200+ features all marked failing, and a first commit. Each later *coding* session reads git log and progress, picks the highest-priority failing feature, runs a smoke test first, implements one feature, tests it end-to-end, flips its `passes` flag and commits. "It is unacceptable to remove or edit tests" ([Anthropic](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). OpenAI reported a Codex run of about 25 hours and 13M tokens using frozen spec, milestone plan, runbook and status files, calling durable markdown memory "the most important technique" ([OpenAI](https://developers.openai.com/blog/run-long-horizon-tasks-with-codex)).

Anthropic now names four loop types ([Claude blog](https://claude.com/blog/getting-started-with-loops), June 2026). *Turn-based* loops stop when Claude judges the task complete. *Goal-based* `/goal` loops have an evaluator model check the condition "each time Claude tries to stop" and send the work back if it is unmet, for example `/goal get the homepage Lighthouse score to 90 or above, stop after 5 tries.` (deterministic criteria work best). *Time-based* `/loop` and `/schedule` loops run on a clock. *Proactive* routines combine these and can "spawn hundreds of agents". Under the hood, all of these are stop hooks or schedulers wrapped around the same inner loop.

```mermaid
flowchart TD
  S["Trigger: prompt, timer or event"] --> R["Load state from files and git<br/>plan, progress, feature list"]
  R --> I["Run the INNER agent loop<br/>with a fresh context on ONE item"]
  I --> V{"Verifier: tests, evaluator model or checklist"}
  V -->|"pass"| C["Commit and update progress"]
  V -->|"fail"| F["Record a failure note"]
  C --> D{"All done, or a cap hit?<br/>N tries, budget, time"}
  F --> D
  D -->|"no"| R
  D -->|"yes"| E["Stop and report"]
```
*Diagram 16. The outer loop covering Ralph, `/goal` and the feature-list harness. Durable files are the memory, and the transcript is disposable.*

The stop signal distinguishes the variants. Ralph has none built in, so a human stops it or the checklist empties. `/goal` uses an evaluator plus a try cap, the feature-list harness stops when all `passes` are true, and `/loop` stops on cancel. No published numbers on typical iteration counts or the cost of these runs were found. Their main failure modes are the author-reported ones: duplicate implementations, placeholder code and drift from bad specs ([Huntley](https://ghuntley.com/ralph/)).

### Layer 13: the same loop for non-LLM deciders

**The problem.** vian must drive more than LLMs. RL policies, contextual bandits, rules engines and trained decision models each have their own loop conventions, and a harness that hard-codes "chat messages and tool calls" cannot host them.

**How it works.** Classical control loops share the same skeleton: observe, decide, act, collect feedback, check for the end. Gymnasium's canonical loop is `obs, info = env.reset()`, then repeatedly `action = policy(obs); obs, reward, terminated, truncated, info = env.step(action)` until either flag is true. `terminated` means the task ended (the CartPole pole fell) and `truncated` means an outside limit hit (500 steps) ([Gymnasium](https://gymnasium.farama.org/introduction/basic_usage/)). A contextual bandit is a one-step episode with partial feedback. Context arrives, the policy picks one action (with epsilon-greedy exploration), and only that action's cost is observed and learned from, logged as `action:cost:probability | features` ([Vowpal Wabbit](https://vowpalwabbit.org/docs/vowpal_wabbit/python/latest/tutorials/python_Contextual_bandits_and_Vowpal_Wabbit.html)). Behavior trees re-"tick" from the root until no node returns RUNNING ([BehaviorTree.CPP](https://www.behaviortree.dev/docs/learn-the-basics/BT_basics)). Production rules engines run match–resolve–act cycles that halt when no rule matches or a cycle limit fires ([Production system](https://en.wikipedia.org/wiki/Production_system_(computer_science))). Model-predictive control plans over a horizon but applies only the first move before re-measuring ([MPC](https://en.wikipedia.org/wiki/Model_predictive_control)), which is exactly what plan-and-execute with re-planning should do.

| Generic slot | LLM tool loop | RL policy (Gymnasium) | Contextual bandit | Rules engine |
|---|---|---|---|---|
| Observation | messages + tool results | `obs` | context features | working-memory facts |
| Decide | model call (with thinking) | π(a\|s) | pick an arm, log its probability | match + conflict resolution |
| Act | tool calls | `env.step(action)` | serve the chosen action | fire the rule's action |
| Feedback | tool results, verifier verdict | `reward` | cost of the chosen action only | asserted facts |
| Natural end (*terminated*) | `end_turn` / final output | terminal state | after one decision | no rule matches / halt |
| External stop (*truncated*) | step, token, cost or time caps; stuck | time limit | — | cycle limit |

```mermaid
flowchart TD
  O["Observe: messages, obs, context or facts"] --> D{"Decider"}
  D -->|"LLM"| A1["Tool calls"]
  D -->|"RL policy"| A2["Environment action"]
  D -->|"Bandit"| A3["One arm, logged with its probability"]
  D -->|"Rules engine"| A4["Fire the chosen rule"]
  A1 & A2 & A3 & A4 --> E["Tools or environment act"]
  E --> F["Feedback: results, reward, cost or new facts"]
  F --> T{"terminated or truncated?"}
  T -->|"neither"| O
  T -->|"terminated"| N1["Natural end"]
  T -->|"truncated"| N2["External limit"]
```
*Diagram 17. One loop, many deciders. Only the decide box changes, and the terminated/truncated split gives every decider the same language for why it stopped.*

Small decision models already sit inside LLM loops at three points. The first is **routing**: RouteLLM trains a router that sends a query to the strong model only when it is likely to beat the weak one, claiming ">2x" cost reduction without substantial quality loss ([arXiv 2406.18665](https://arxiv.org/abs/2406.18665v4)). The second is **action masking**: Manus constrains the action space at decoding time with a state machine ([Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)). The third is **stop or continue**: Gemini CLI has an optional, off-by-default LLM "next speaker" check, `/goal` uses an evaluator model, and the Agents SDK lets a custom `tool_use_behavior` function decide when to end ([Agents SDK](https://openai.github.io/openai-agents-python/agents/)). Pydantic AI ships the cleanest bridge: a `DecisionModel` answers "typed questions about evidence rather than write text", and below a `decision_route_threshold` it raises `UnsureRoute` to hand the step to a fallback LLM ([decision.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/models/decision.py)). No production case study with numbers for a bandit choosing tools or models *per step* inside an agent loop was found, and no published framework unifies Gymnasium-style environments with LLM tool loops in one production abstraction.

### Layer 14: observability and evaluation that see the whole loop

**The problem.** Loops fail in ways that only show up across many steps and many runs. Without traces and repeatable evals, a harness change that doubles the loop rate or halves consistency goes unnoticed.

**How it works.** OpenTelemetry's GenAI semantic conventions now live in their own repository, whose first release, **v0.1.0**, shipped on 21 November 2026. Every page is still marked "Development" ([semantic-conventions-genai](https://github.com/open-telemetry/semantic-conventions-genai)). They define a natural span tree: one `invoke_agent` span per run, a client inference span per model call (with cache-read, cache-write and `reasoning.output_tokens` usage), and an `execute_tool` span per tool call carrying `gen_ai.tool.call.id`. Optional plan, memory and `gen_ai.evaluation.result` signals sit alongside ([OTel invoke agent](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/invoke-agent.md); [OTel client inference](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/client-inference.md)). Prompt and response content capture is **off by default** (`OTEL_INSTRUMENTATION_GENAI_CAPTURE_CONTENT=NO_CONTENT`), and content can live in external storage referenced from spans ([OTel GenAI docs](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md)). The conventions have no "step" span and no attributes for loop-guard events, so a harness needs custom attributes for those.

```mermaid
flowchart TD
  A["invoke_agent vian-coder, INTERNAL span<br/>conversation.id, agent.name"] --> P["plan, optional"]
  A --> S1["step 1, custom span"]
  S1 --> C1["chat claude-opus-5-5, CLIENT span<br/>tokens in and out, cache_read, reasoning tokens"]
  S1 --> T1["execute_tool run_tests, INTERNAL span<br/>tool.call.id, args and result by reference"]
  A --> S2["step 2, custom span"]
  S2 --> C2["chat ..."]
  S2 --> M2["memory search_memory"]
  A --> E["evaluation.result event<br/>judge or test score"]
```
*Diagram 18. The trace shape for one run, using OTel GenAI names where they exist. The step level is a vian addition.*

Evaluation must test the harness and the model together; Anthropic defines evaluating "an agent" as "evaluating the harness and model together". Its practical rules are to start with "20-50 simple tasks drawn from real failures", run each from a clean environment several times, grade outcomes with code first and transcripts with models second, and "Read the transcripts!" Use **pass^k** (all k attempts succeed) when consistency matters: at a 75% per-trial success rate, pass^3 is only about 42%. Capability suites should start with low pass rates, and saturated tasks "graduate" into a regression suite that should stay near 100% ([Anthropic: evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)). Grading bugs can dominate the numbers: Opus 4.5 scored 42% on CORE-Bench until grading and task fixes raised it to 95%. Public leaderboards cannot settle harness questions either. A December 2026 audit of the top-20 entries on Terminal-Bench 2.0 and SWE-bench Verified found no entry whose harness advantage could be certified as model-specific, and estimated that a clean comparison needs at least 20–28 runs ([arXiv 2612.00693](https://arxiv.org/abs/2612.00693)). Two robustness-specific methods exist: crash injection at every journal boundary, asserting the same model-call sequence after resume (the IBM method), and loop rate as a tracked metric ([DeLoop, arXiv 2610.19376](https://arxiv.org/pdf/2610.19376)).

## Why loops fail, and which layer fixes each failure

MAST is the most-cited failure taxonomy: 14 modes in 3 categories from 1,642 annotated traces across 7 multi-agent frameworks, with human inter-annotator agreement κ = 0.88 ([MAST](https://arxiv.org/html/2503.13657)). Its percentages come from 2024–2025 systems running models such as GPT-4o, so they show *relative* prevalence, not failure rates for single-agent loops on December 2026 models. Some secondary summaries misquote these figures; the table uses the paper's v3 numbers.

| Failure mode (MAST share) | What it looks like | The layer that addresses it |
|---|---|---|
| Step repetition (15.7%) | Same call, same result, forever | Layer 9 stuck ladder |
| Reasoning–action mismatch (13.2%) | Plan says one thing, the tool call does another | Layer 10 verifiers on arguments; tool schemas per role |
| Unaware of termination conditions (12.4%) | Never stops, or stops at random | Layer 4 explicit stop rules and typed reasons |
| Disobey task specification (11.8%) | Solves a different problem | Layer 6 recitation of goals; Layer 10 task-objective check |
| Incorrect verification (9.1%) | Checks the wrong thing | Layer 10 deterministic verifiers first |
| No or incomplete verification (8.2%) | Declares done without checking | Layer 10 verify-on-stop |
| Task derailment (7.4%) | Drifts to side quests | Layer 6 recitation; Layer 12 outer-loop checklists |
| Fail to ask for clarification (6.8%) | Guesses instead of asking | Layer 7 `AskHuman` as a durable pause |
| Premature termination (6.2%) | Stops before finishing | Layer 4 stop hooks; Layer 12 goal evaluator |
| Loss of conversation history (2.8%), conversation reset (2.2%) | Forgets what it did | Layer 8 journal; Layer 6 memory |

The interventions MAST tested help, but only partly. Clearer role specifications alone gave +9.4% success on ChatDev, and a high-level task-objective verification step gave +15.6%, while "not all failure modes were resolved" ([MAST](https://arxiv.org/html/2503.13657)). Single-agent failures outside MAST include overthinking ([arXiv 2502.08235](https://arxiv.org/abs/2502.08235)), context rot, crash state loss, and models evading loop detectors by tweaking arguments.

## The old loop patterns survived only as overlays on this core

The 2022–2024 pattern literature did not disappear. Each named pattern either merged into the simple loop or became an optional overlay, and the survivors all lean on a signal the model did not produce.

| Pattern | Problem it solves | How it solves it | Status in late 2026 |
|---|---|---|---|
| ReAct | Ungrounded reasoning | Interleave reason → act → observe | Universal core ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)) |
| Plan-and-Execute | Long-horizon coherence, reviewable plans | Plan first, execute steps, re-plan on divergence | "Plan mode" grafted onto ReAct in all four vendor coding harnesses |
| ReWOO / LLMCompiler | Redundant prompt tokens, serial latency | Plan a tool graph and run independent calls in parallel; LLMCompiler reported up to 3.7× lower latency and 6.7× lower cost ([arXiv 2312.04511](https://arxiv.org/abs/2312.04511)) | Absorbed by native parallel tool calls and caching |
| Reflexion / Self-Refine | Error correction | Self-critique fed into retries | Self-only form discredited ([arXiv 2310.01798](https://arxiv.org/abs/2310.01798)); survives as test-grounded repair |
| Evaluator-optimizer | Quality against clear criteria | A generator plus an evaluator, looped | Survives; the evaluator is increasingly tests, rules or a judge |
| Routing | Mixed input types | Classify, then dispatch | Common; the natural slot for non-LLM decision models |
| Orchestrator-workers | Breadth beyond one context | Lead splits work, workers return summaries | Bounded use for research; +90.2% at ~15× tokens ([Anthropic](https://www.anthropic.com/engineering/multi-agent-research-system)) |
| Tree of Thoughts / LATS | Search over options | Branch, score, backtrack | Niche; survives where tests act as the scoring function |
| CodeAct | Many tool calls per step | Emit code as the action | Lives in smolagents and every bash-centric harness |
| Ralph / goal loop | Context rot on multi-hour work | Restart with a fresh context; state in files | Productized as `/goal` in Claude Code and Codex |

The most important finding for vian's design budget: "loop sophistication does not predict benchmark performance". Mini-SWE-Agent, "a linear while over one bash tool", scores in the same range as OpenHands, yet even it had to add a wall-clock limit and a cap on consecutive malformed responses in version 2.4 ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). **The loop can stay simple. The guards cannot be skipped.**

## How the major harnesses implement each concern

The table compresses what the source-code reading found at fixed commits on 21 December 2026. Claude Code is closed source; entries marked "unofficial" come from community analyses of a leaked March 2026 build and may be stale.

| Harness | Loop shape | Default cap | Parallel tools | Stuck detection | Context management | Approvals / pause | Sub-agents |
|---|---|---|---|---|---|---|---|
| Claude Code / Agent SDK | `while(true)` async generator | none | read-only concurrent, writers serial (up to 10, unofficial) | manual only | auto-compact with `compact_boundary`, `PreCompact` hook | permission modes, `canUseTool`, hooks | `Agent` tool returns final text; budget includes sub-agents |
| Codex CLI | Rust `loop {}`, dispatch during streaming | budget object | `RwLock` read/write | none | mid-turn `/responses/compact` | approvals + guardian reviewer | async spawn, message board, mail preempts sampling |
| OpenAI Agents SDK | `while True` + `NextStep*` types | 10 turns | concurrent, isolated failures | none built in | server state via `previous_response_id` | `NextStepInterruption` + `RunState` JSON | agent-as-tool and handoffs |
| Gemini CLI | split generator + scheduler | 100 per prompt, 30 per sub-agent | contiguous parallel batches, edits serial | 5 identical calls, 10 chunks, LLM check after 30 turns | compress at 50%, keep 30%; mask old tool output | policy + confirmation bus | `complete_task` + grace turn; remote via A2A |
| OpenHands | event-sourced `while True` | 500 iterations | serial by default | `StuckDetector`, 5 patterns | LLM summarizing condenser | `WAITING_FOR_CONFIRMATION` | blocking task tool |
| LangGraph `create_agent` | Pregel graph | 10,007 super-steps | `Send` per call | middleware limits | summarization middleware | `interrupt()` + checkpoint | sub-graphs, `Command`, `Send` |
| Pydantic AI | typed node graph | 50 requests | barrier tools | none built in | in-graph compaction | `DeferredToolRequests` | `DecisionModel` routing |
| Vercel AI SDK | `do…while(shouldStartNextStep)` | 1 or 20 steps | ordered concurrency | none built in | user-managed | `waiting-for-tool-results`, signed approvals | durable WorkflowAgent |
| goose | ordered operation pipeline | ask-to-continue | — | — | compaction ops, large output to file | `ToolApproval` op | concurrency-limited sub-agents |

Sources: [Codex turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs), [Agents SDK run.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run.py), [Gemini CLI client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts), [OpenHands local_conversation.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py), [LangChain factory.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/factory.py), [Pydantic AI _agent_graph.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_agent_graph.py), [Vercel generate-text.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/generate-text.ts), [goose state_machine_builder.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/state_machine_builder.rs), [Claude Agent SDK docs](https://code.claude.com/docs/en/agent-sdk/agent-loop).

The structural lesson is about where extension points live. Codex inlines every concern into one 4,259-line `turn.rs`. goose instead walks an ordered list of operations (BangCommand, Compaction, ToolApproval, Steer, Retry, EmptyResponse, ThinkingRecovery, StopHook, MaxTurns and about twenty more), where "the first operation that returns `Applied(effects)` wins", and the model call is just one `Inference` step ([machine.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/machine.rs)). The goose shape is the cleanest template for a model-agnostic harness, because the decider becomes one replaceable step.

## Recommendation for vian: a decider-agnostic step machine with ordered policies

*This section is a recommendation, not a decision.* It combines goose's ordered operation pipeline, OpenHands' event log as source of truth, Gymnasium's terminated/truncated contract, Codex's readers–writer dispatch and multi-input continue decision, the OpenRouter stuck ladder, and the vendor reasoning rules. Where a number is vian's own choice rather than a sourced convention, the table says so.

### The loop after all fourteen layers

Before the formal pieces, here is the six-line loop again with every layer applied, as pseudocode:

```python
def run(spec, decider, runtime, policies, journal, inbox):
    state = journal.replay(spec.run_id)                       # L8: rebuild from the log
    while True:
        state.add(inbox.drain())                              # L7/L11: steering, mail, approvals
        if (r := policies.pre_decide(state)): return r        # L4 caps, L6 compaction, budget BEFORE the call
        decision = decider.decide(renderer.view(state, decider))   # L3 stream, L5 reasoning replay
        journal.append(decision)                              # commit only complete responses
        if (r := policies.post_decide(state, decision)): return r  # L9 stuck, malformed caps
        match decision:
            case Finish(out):
                if policies.on_stop(state, out).accepted:     # L10 verify-on-stop, goal check
                    return Outcome("terminated", "completed", out)
                continue                                      # feedback injected, nudge counted
            case Act(actions):
                for a in policies.admit(state, actions):      # approvals (L7), blocks (L9)
                    if a.needs_human: return Outcome("paused", "awaiting_approval")
                obs = runtime.execute(actions)                # L1 errors-as-results, L2 RW lock, idem keys
                journal.append(obs); policies.post_observe(state, obs)
            case Delegate(child_spec):                        # L11 sub-loop, own limits, parent budget
                obs = run(child_spec, ...); journal.append(obs)
            case AskHuman(q): return Outcome("paused", "awaiting_input")
            case Unsure(): decider = policies.fallback(decider)   # L13 decision model below threshold
```

### Components

vian's loop should have seven core components behind stable interfaces, plus a pluggable verifier role. The **Decider** is the only part that differs between an LLM, a decision model, an RL policy, a rules engine or a planner. It receives a rendered view and returns a typed `Decision`. The **Renderer** turns the canonical transcript into each decider's input: provider wire format for LLMs (with opaque reasoning replayed only to the same provider and account, and text-rendered otherwise), an observation tensor for an RL policy, working-memory facts for a rules engine. The **Action Runtime** executes actions with readers–writer admission, emission-ordered results, idle timeouts and idempotency keys. The **Policy Pipeline** is an ordered list of operations, each returning `NotApplicable` or `Applied(effects)`. Budgets, stuck detection, compaction, approvals, steering, verification and caps all live here, never in the decider. The **Journal** is the append-only event log and the only source of truth. The **Inbox** is one bounded queue for steering, sub-agent mail and approval decisions. The **Event Bus** carries one canonical event stream that every decider maps into, including deciders that emit no text. A **Verifier** is any check, deterministic or learned, that the pipeline consults before accepting a finish.

```mermaid
classDiagram
  class Loop {
    +run(spec) Outcome
  }
  class Decider {
    <<interface>>
    +decide(view, ctx) Decision
  }
  class Renderer {
    +view(journal, decider) View
  }
  class ActionRuntime {
    +execute(actions, idem_keys) Observations
  }
  class PolicyPipeline {
    +apply(state, phase) Effects
  }
  class Journal {
    +append(entry)
    +replay(run_id) LoopState
  }
  class Inbox {
    +push(message)
    +drain() Messages
  }
  class EventBus {
    +emit(event)
  }
  class Verifier {
    <<interface>>
    +verify(candidate, ctx) Verdict
  }
  Loop --> Decider : asks for the next decision
  Loop --> Renderer : builds the view
  Loop --> ActionRuntime : runs actions
  Loop --> PolicyPipeline : consults at every phase
  Loop --> Journal : appends every step
  Loop --> Inbox : drains at step boundaries
  Loop --> EventBus : streams events
  PolicyPipeline --> Verifier : on_stop phase
  Decider <|.. LLMDecider
  Decider <|.. RLPolicyDecider
  Decider <|.. RulesEngineDecider
  Decider <|.. DecisionModelDecider
```
*Diagram 19. Recommended vian components. Only the Decider implementations differ between substrates; everything else is shared.*

### Contracts

```text
Decider.decide(view: View, ctx: StepContext) -> AsyncStream[DecisionEvent] ending in Decision
  Decision = Act(actions: [Action])             # tool calls, env actions, fired rules
           | Finish(output, schema_valid: bool)  # natural end -> terminated
           | Delegate(loop_spec, input, budget)  # sub-loop; returns Outcome as an observation
           | AskHuman(question)                  # durable wait
           | Unsure(confidence, fallback_hint)   # decision model below threshold -> reroute
  DecisionEvent carries usage {input, output, reasoning, cache_read, cache_write}, ReasoningPart[], model version

ReasoningPart = {provider, model, account, visible_text?, opaque_payload, position, tokens}

ActionRuntime.execute(action, idem_key=(run_id, step_no, call_id)) -> Observation
  Observation = {content | blob_ref, is_error, error_class?, terminated?, reward?}
  ToolSpec    = {schema, read_only, needs_approval: bool | predicate, idle_timeout, loop_key?, effect_class}

Verifier.verify(candidate, ctx) -> {verdict: pass | fail | unknown, score?, feedback}

Policy.apply(state, phase) -> NotApplicable | Applied(effects[])
  phases: pre_decide | post_decide | pre_dispatch | post_observe | on_stop

Loop.run(spec, decider, runtime, policies) -> Outcome
  Outcome = {status: terminated | truncated | paused | failed, reason: TerminalReason, output?, usage, trace_id}

Journal entry = {run_id, step_no, kind, input_hash, output | blob_ref, status, attempt,
                 decider_version, toolset_version, ts}
```

This contract covers each kind of decider without special cases. A Gymnasium environment fits `Observation` directly: `terminated` and `reward` pass through, and time limits become `truncated` reasons owned by the policy pipeline. A rules engine returns `Act([fired_rule])` each cycle and `Finish` when no rule matches. A bandit is a one-step run whose `Act` logs the chosen action's probability for off-policy learning. A decision model answers a typed question and returns `Unsure` below its threshold, mirroring Pydantic AI's `UnsureRoute`. An LLM returns `Act` when it emits tool calls and `Finish` otherwise. The `Finish` path must not rely on forced `tool_choice`, because the newest Claude models reject it. A sub-agent is the same `Loop` with its own limits, charged against the parent's budget, returning only `{output, reason, usage}`.

### State machine

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Prepare: input or resume
  Prepare --> Decide: inbox drained, budget ok
  Prepare --> Grace: hard limit reached
  Decide --> Admit: Act
  Decide --> Verify: Finish
  Decide --> ChildLoop: Delegate
  Decide --> Paused: AskHuman
  Decide --> Decide: Unsure, reroute to fallback decider
  Decide --> Failed: provider fatal after retries
  ChildLoop --> Observe: child outcome becomes an observation
  Admit --> Paused: needs approval
  Admit --> Observe: blocked by stuck ladder, error result
  Admit --> Execute: allowed
  Execute --> Observe: results in emission order
  Observe --> Prepare: continue
  Verify --> Prepare: rejected, feedback injected
  Verify --> Terminated: accepted
  Paused --> Prepare: approved or answered
  Paused --> Truncated: approval expired
  Grace --> Truncated: one tools-off final answer
  Terminated --> [*]
  Truncated --> [*]
  Failed --> [*]
```
*Diagram 20. The recommended vian state machine. Every exit carries a typed reason, and every pause resumes at Prepare.*

Terminal reasons should form a closed set. **terminated** covers `completed`, `final_output`, `goal_met`, `no_applicable_rule` and `env_terminal`. **truncated** covers `max_steps`, `max_wallclock`, `token_budget`, `cost_budget`, `stuck`, `malformed_output_cap`, `nudge_cap`, `context_overflow` and `approval_expired`. **paused** covers `awaiting_approval`, `awaiting_input` and `operator_pause`. **failed** covers `provider_fatal`, `tool_fatal`, `policy_violation` and `cancelled`. Hermes already distinguishes eleven exit reasons ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). Following Restate's "pause instead of fail" idea, `stuck` should default to `paused` when a human is attached.

### Recommended default limits

| Guard | Recommended default | Grounding |
|---|---|---|
| Model steps per turn | 50 soft, then a grace turn or ask-to-continue | Pydantic AI 50; Gemini grace turn; goose ask-to-continue |
| Steps per run (hard) | 500 | OpenHands `max_iteration_per_run` |
| Sub-loop steps and depth | 30 steps; depth 1 (vian choice); budget charged to parent | Gemini sub-agent 30; Mastra caps delegated steps |
| Sub-loop fan-out | up to 5 concurrent (vian choice) | Anthropic lead spins up 3–5 in parallel |
| Cost / token budget | required at deployment, no "unlimited" default; checked *before* each call; warn at 80% | Claude checks after and can overshoot; Pydantic AI checks before, warns at 80% |
| Identical-action ladder | observe 2, block 3, stop or escalate 6; window 20; canonical args; per-tool `loop_key` | OpenRouter ladder; OpenDev 20-call window |
| Consecutive failures (any args) | stop or escalate at 5 | OpenRouter `failuresInARow >= 5` |
| Malformed or empty output | 3 consecutive retries, then truncate | goose empty-response 3; Claude Code `max_tokens` recovery 3 (unofficial) |
| Verifier reflections and nudges | 3 reflections; 3 error nudges; 2 todo nudges | Aider 3; OpenDev 3/2 |
| Transport retries | one owner; 2–3 with backoff honouring `retry-after`; 529 → failover; one deadline across retries | Agentwright; SDK defaults |
| Stream timeouts | time-to-first-token timeout; 30–60 s inter-chunk idle | LearnBackend |
| Tool execution | activity-based idle timeout, 120 s default (vian choice), per-tool override; process-group kill | OpenDev; Agents SDK `timeout_seconds` |
| Tool concurrency | read-only concurrent up to 10; writers exclusive | Claude Code 10 (unofficial); Codex `RwLock` |
| Large tool output | over 8,000 chars → blob with 500-char preview | OpenDev |
| Context ladder | provider-reported usage; 70% warn; 80% clear old tool results; ~85–90% native or end-appended compaction | OpenDev ladder; Anthropic and OpenAI compaction rules |
| Steering inbox | bounded at 10 | OpenDev |
| Effort | vendor mid level (`low` for sub-agents); one level up on verified failure; change only at turn boundaries or via append-only override | arXiv 2610.34491; Anthropic effort table |
| Outer loop | explicit try cap (e.g. 5) plus budget; deterministic success criterion | `/goal` guidance |
| Approval expiry | 24 h (vian choice), then `approval_expired` | signed-approval pattern from AI SDK 7 |

### Invariants

Nine rules matter more than any single default. **Append-only history:** nothing before the latest reasoning artifact is edited except at a deliberate compaction boundary, and any `input_transformations` drop or adapter fallback that disables thinking is emitted as a `downgrade` event. **Commit on completion:** an assistant item is journaled only after its stream finishes, and a partial tool call is never executed. **Retry the call, never the side effect:** model calls retry inside the adapter, and actions run once with an idempotency key. **Paired history:** every action gets exactly one observation, synthesized on cancel or block, returned in emission order. **Turn-scoped reasoning config:** effort and thinking mode change only between turns or through each vendor's append-only override. **Routed opaque reasoning:** payloads go only to the producing provider and account, and everyone else gets text or nothing. **Budgets before calls:** cost and token limits are checked before each model call and each sub-loop spawn. **Signed durable waits:** approvals and questions are serializable, signed and expiring. **Typed endings:** every run ends with a reason from the closed set, and that reason feeds dashboards and evals.

### Test plan

Each invariant maps to a test. A **scripted fake decider** should emit malformed JSON, unknown tools, identical repeats, argument-tweaked repeats, partial streams followed by stalls, `max_tokens` mid-tool-call, and 429 and 529 errors, with assertions that the right guard fires and the right terminal reason results. **Provider conformance tests** should replay real multi-step tool loops against each adapter and assert that thinking blocks round-trip unchanged, that `input_transformations` stays empty, that cancellation produces a result for every open call, and that forced tool choice is never sent to models that reject it. **Crash injection** at every journal boundary should assert an identical decider-call sequence and token count after resume (the IBM method). A **task suite** of 20–50 real-failure tasks per decider type should run k times each from clean environments, reporting pass@1, pass^k, cost and steps, with harness and model versions pinned in every record. **Production monitoring** should track loop rate, the terminal-reason distribution, cache-hit rate and downgrade events, attaching verifier verdicts as `gen_ai.evaluation.result` events on the run's trace.

## Conclusion

The center of gravity in loop design has moved from *how the agent reasons* to *what the harness is allowed to change*. In 2024 a harness could freely truncate, summarize and rewrite its transcript. By late 2026 vendors bind reasoning to the exact prior context, so the transcript has become a ledger that can only be appended to. Context engineering, model switching, gateway load-balancing, approval resumption and crash recovery all now pass through that constraint, and the largest source of silent quality loss is a harness that edits history without being told. The useful mental model for vian is therefore an event-sourced ledger with renderers, not a chat log. The same ledger gives lossless crash recovery, compaction as a boundary rather than an edit, and portability, because one record is rendered differently for each decider.

The second implication is that model-agnosticism is a property of the loop, not just of the model interface. Once stopping, stuck detection, budgets, approvals, context and verification live in an ordered policy pipeline and the decider only returns a typed `Decision`, an RL policy, a bandit, a rules engine, an unsure decision model and a frontier LLM become interchangeable at the one slot where they differ. Gymnasium's terminated/truncated split gives them a shared language for why runs end. Several things remain unproven and should be measured in vian's own conformance and eval suites rather than assumed. There is no rigorous evidence yet that a cheap router choosing "think or not" beats native adaptive thinking. No controlled study compares loop shapes outside coding and research agents. No published numbers exist for the iteration counts or cost of outer goal loops. And several Claude Code internals cited here come from unofficial analyses of a March 2026 build.
