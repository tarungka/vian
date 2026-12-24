# Agent loop mechanics and topologies: step by step, for diagrams (as of Dec 21, 2026)

Scope note: this file adds to `research_notes/Agent loop architecture/production_loop_implementations.md` and `loop_patterns_and_generic_loops.md`. Those files already cover source-level loop shapes, stop guards, dispatch, compaction, and the Ralph loop in depth. This file adds:
- wire-level message sequences (roles, IDs, stop reasons);
- streaming event grammars;
- state machines;
- multi-agent topologies and how results return;
- outer loops;
- non-LLM deciders;
- worked numbers.

Facts tagged "(from prior notes)" are cited from the earlier research files, which read the source code at fixed commits on 2026-12-21. Mermaid sketches appear under "Inferences" because they are my synthesis of the cited facts. They are not diagrams copied from a source.

## 1. What happens in one turn, message by message, in the reference loops

### Takeaway
Every reference loop runs the same exchange. The model returns an assistant message that contains zero or more tool calls, each with an ID. The harness runs the calls and returns one result per call, linked by that ID. It then calls the model again with the full history. The loop ends when a response has no tool calls. The details differ by provider:
- **Wire format.** Anthropic uses `user`/`assistant` content blocks. OpenAI Responses uses typed `function_call`/`function_call_output` items. Gemini uses `functionCall`/`functionResponse` parts.
- **Stop signal.** Anthropic uses `stop_reason`. OpenAI has no explicit "done" flag. Gemini uses `finishReason`.
- **Hook positions.** These differ by harness.

### Cited Findings

**Anthropic Messages API: the base protocol under Claude Code and the Claude Agent SDK**
- **Stop reasons.** There are exactly seven documented `stop_reason` values: `end_turn`, `max_tokens`, `stop_sequence`, `tool_use`, `pause_turn`, `refusal` and `model_context_window_exceeded`. — [Anthropic: Handling stop reasons](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- **`tool_use`** means "Claude is calling a tool that you need to run". — [same](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- **`pause_turn`** is returned "when the server-side sampling loop reaches its iteration limit while running server tools such as web search". The default limit is 10 iterations per request. "When Claude stops to call a tool that you run, the stop reason is `tool_use`, never `pause_turn`." To continue, append the paused assistant content unchanged, add no user message, and re-send with the same tools. The example wraps this in a loop with `max_requests` (default 5). — [same](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- **`refusal`** comes back "as a normal HTTP 200 response, not an error". `stop_details` names the policy category. Suggested handling is to retry on a fallback model. — [same](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- **`max_tokens`** can cut a response off in the middle of a `tool_use` block. If the last block is an incomplete `tool_use`, retry with a higher `max_tokens`. — [same](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- **`model_context_window_exceeded`** means the response filled the context window and should be treated as truncated. — [same](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- **Empty `end_turn` gotcha.** Empty `end_turn` responses "often come from adding text blocks right after `tool_result` blocks". Send tool results with no extra text. — [same](https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons)
- **The official five-step client loop:**
  1. Run each `tool_use` block.
  2. Append the response content *unchanged* as an `assistant` message.
  3. Add a `user` message with "one `tool_result` block for each `tool_use` block in that content, even if the tool failed".
  4. Re-send with the same `tools`.
  5. Repeat while `stop_reason` is `tool_use`.

  — [Anthropic: Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- **Pairing rules:**
  - Each `tool_use` block has `id` (for example `toolu_01A09q...`), `name` and `input`.
  - Each `tool_result` block has `tool_use_id`, optional `content` (string or text/image/document/search_result blocks) and optional `is_error`.
  - "Tool result blocks must immediately follow their corresponding tool use blocks in the message history."
  - "the `tool_result` blocks must come FIRST in the content array. Any text must come AFTER all tool results."
  - Text before a `tool_result` causes a 400 error. The error string to look for is "tool_use ids were found without tool_result blocks immediately after".
  - [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- **Roles.** The Claude API has no `tool` or `function` role. "`user` messages include client content and `tool_result`, whereas `assistant` messages contain AI-generated content and `tool_use`." — [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- **Mixed server and client tools.** A response can contain both a client `tool_use` and a `server_tool_use` that has no result yet. Reply with *only* `tool_result` blocks for the client tools. Adding text "ends the turn early" or returns a 400 error. — [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- **Errors.** Errors are returned as `tool_result` with `is_error: true`. Claude "might then call the tool again ... so limit how many retries your loop allows". `strict: true` on tool definitions guarantees inputs match the schema. — [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- **Async tools (2026).** `tool_result` has an optional `status` field. It lets you answer a slow tool's call early and send the real result in a later message, which relaxes the "immediately follow" rule for later blocks. — [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls)
- **`tool_choice`** options are `auto` (the default with tools), `any`, `tool` and `none`. A forced response "starts with the `tool_use` block" and skips thinking. Forced tool use returns a 400 error on Claude Opus 5.5, Sonnet 5.5, Fable 5.1/5.2 and Mythos 5.1/5.2. Changing `tool_choice` between requests invalidates the cached messages. — [Anthropic: Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)
- **Example assistant turn shape:**

  ```json
  {"role":"assistant","content":[{"type":"text","text":"I'll check..."},{"type":"tool_use","id":"toolu_01...","name":"get_weather","input":{"location":"San Francisco, CA"}}]}
  ```

  The reply is `{"role":"user","content":[{"type":"tool_result","tool_use_id":"toolu_01...","content":"15 degrees"}]}`. — [Handle tool calls](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls); [Define tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)

**Claude Agent SDK / Claude Code (harness layer on top of the API)**
- **What a turn is** (from prior notes). A turn is "one pass through the loop: Claude produces output, and if it includes tool calls, the SDK executes them and the results feed back". It continues "until Claude produces output with no tool calls". — [Agent SDK: How the agent loop works](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Emitted messages** (from prior notes). The SDK emits `SystemMessage(init)`, then an `AssistantMessage` per content block, then a `UserMessage` with tool results, and so on, ending with a `ResultMessage`. The `ResultMessage` subtype is `success`, `error_max_turns`, `error_max_budget_usd`, `error_during_execution` or `error_max_structured_output_retries`. It carries the final model `stop_reason`. — [agent-loop docs](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Hook positions in the turn.** The lifecycle order is: `SessionStart` → `UserPromptSubmit` (exit 2 blocks the prompt) → `PreToolUse` (exit 2 blocks the call) → `PermissionRequest` → `PostToolUse` / `PostToolUseFailure` → `PostToolBatch` ("after a parallel tool batch resolves, before the next model call"; can stop the loop) → `Stop` (exit 2 "prevents Claude from stopping, continues the conversation"). `SubagentStart` and `SubagentStop`, `PreCompact` and `PostCompact`, and `SessionEnd` fire around those. — [Claude Code hooks reference](https://code.claude.com/docs/en/hooks)
- **Stop-hook precedence.** On `Stop` and `SubagentStop`, `continue: false` takes precedence over exit code 2 and ends the turn. Text feedback from a Stop hook is delivered "at the end of the turn. The conversation continues so Claude can act on the feedback." — [hooks reference](https://code.claude.com/docs/en/hooks)

**OpenAI Responses API and Codex CLI**
- **Function calls.** They arrive as `function_call` items in `output` with `call_id`, `name` and JSON-string `arguments`. Results go back as `{"type":"function_call_output","call_id":...,"output": "<string>"}`. "any reasoning items returned in model responses with tool calls must also be passed back with tool call outputs." — [OpenAI function calling guide](https://developers.openai.com/api/docs/guides/function-calling)
- **Parallel calls.** A response "can include zero, one, or multiple function calls", and you must "return a result for each call". `parallel_tool_calls: false` "ensures exactly zero or one tool is called". Built-in tools cannot be in a parallel function-call batch. — [same](https://developers.openai.com/api/docs/guides/function-calling)
- **`tool_choice`** options are `auto`, `required`, a forced function, `allowed_tools` and `none`. — [same](https://developers.openai.com/api/docs/guides/function-calling)
- **No done flag.** The guide defines no explicit "done" flag. A response without `function_call` items is the final answer. It also lists stopping when a limit is reached, "the model refuses the request, or the response is incomplete". — [same](https://developers.openai.com/api/docs/guides/function-calling) (the fetched page did not cover Chat Completions `finish_reason` values; see Gaps)
- **Codex append-only prompt** (from prior notes). Codex appends reasoning, `function_call` and `function_call_output` items so that "the old prompt is an exact prefix of the new prompt". It does not use `previous_response_id` (stateless/ZDR). Payload growth is quadratic, but caching makes sampling cost roughly linear. — [OpenAI: Unrolling the Codex agent loop (Jan 23 2026)](https://openai.com/index/unrolling-the-codex-agent-loop)
- **Codex per-iteration sequence** (from prior notes). `run_turn` drains pending input, runs hooks and snapshots context. It then calls `run_sampling_request` and sets `needs_follow_up = model_needs_follow_up || has_pending_input || resume_prompt`. If no follow-up is needed it runs Stop hooks and ends. — [codex turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)

**OpenAI Agents SDK Runner**
- **The loop:**
  1. Call the LLM for the current agent.
  2. If the output "produces text output with the desired type, and there are no tool calls", return the final output.
  3. If it is a handoff, swap `current_agent` and re-run.
  4. If it has tool calls, run them, append the results and re-run.
  5. "If another turn would exceed `max_turns`, the runner raises `MaxTurnsExceeded`."

  — [Agents SDK: Running agents](https://openai.github.io/openai-agents-python/running_agents/). Default `max_turns` is 10 (from prior notes, [run.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run.py)).
- **Where guardrails run:**
  - Input guardrails "check incoming messages before processing", which means the first agent's input.
  - Output guardrails run on the final response.
  - `run_handoff_input_guardrails` (default False) runs the destination agent's input guardrails after a handoff.
  - Tool input guardrails run by default "after approval, immediately before execution". `pre_approval_tool_input_guardrails=True` moves them before the approval interruption.
  - [Running agents](https://openai.github.io/openai-agents-python/running_agents/)
- **Turn-end policy (`tool_use_behavior`):**
  - `"run_llm_again"` (default).
  - `"stop_on_first_tool"` makes the first tool's output the final response.
  - `StopAtTools([...])`.
  - A custom function that decides whether to end.
  - The SDK "automatically resets `tool_choice` to "auto" after a tool call" to prevent infinite loops (`reset_tool_choice=True`).
  - [Agents SDK: Agents](https://openai.github.io/openai-agents-python/agents/)
- **Error handlers.** `error_handlers` keys are `max_turns`, `model_refusal` and `invalid_final_output`. Each returns a fallback output instead of raising. The `invalid_final_output` handler "does not retry the model call or replay any tool side effects". — [Running agents](https://openai.github.io/openai-agents-python/running_agents/)
- **Conversation state.** `conversation_id` or `previous_response_id` lets you send only the new user turn, with the history kept on the server. The two are mutually exclusive, and neither can be combined with client Sessions. — [Running agents](https://openai.github.io/openai-agents-python/running_agents/)

**LangGraph / LangChain `create_agent`**
- **Graph shape** (from prior notes). The graph is model node → conditional edge. With no tool calls it goes to END. With pending calls it fans out `Send("tools", call)` per call, then routes tools → model. Middleware nodes `before_agent`, `before_model`, `after_model` and `after_agent` are where hooks and guardrails sit. — [factory.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/factory.py)
- **Execution model:**
  - Execution runs in Pregel super-steps. "A node becomes active when it receives input on an incoming edge."
  - "The run ends when every node is inactive and no messages remain in transit."
  - "The recursion limit caps how many super-steps one run may execute". Exceeding it raises `GraphRecursionError`.
  - The default is 10,007 super-steps from v1.1.4 (10,000 in 1.0.6–1.1.3).
  - [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)

**Gemini API / Gemini CLI**
- **Wire format.** Calls are `functionCall {name, args, id?}` parts. Results are `functionResponse {name, response, id?}` parts, where `id` must match the call's id and an `"error"` key reports failure. Content `role` is `'user'` or `'model'`. — [Gemini API generateContent reference](https://aistudio.google.com/api-reference/generate-content)
- **Loop-relevant `finishReason` values:**
  - `STOP`
  - `MAX_TOKENS`
  - `MALFORMED_FUNCTION_CALL`
  - `UNEXPECTED_TOOL_CALL` (a tool call with no tools enabled)
  - `TOO_MANY_TOOL_CALLS` ("too many consecutive tool calls, so execution was halted")
  - `MISSING_THOUGHT_SIGNATURE`
  - `MALFORMED_RESPONSE`
  - `CONTINUATION`: "the per-request token limit was reached ... Resume with the returned `continuationToken`"
  - Plus safety values: `SAFETY`, `RECITATION`, `BLOCKLIST`, `PROHIBITED_CONTENT`, `SPII` and others.
  - [same](https://aistudio.google.com/api-reference/generate-content)
- **Gemini CLI headless loop** (from prior notes). The headless loop re-sends `[{role:'user', parts: toolResponseParts}]` after `scheduler.schedule(...)`. — [nonInteractiveCli.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/cli/src/nonInteractiveCli.ts)

### Inferences
- **A provider-neutral turn has six phases**, which is the backbone for a sequence diagram:
  1. Build the request: system + tools + history + new input.
  2. Sample: stream the response.
  3. Classify the stop: tool calls / final / truncated / refused / paused.
  4. Gate each call: hooks, guardrails, permission.
  5. Execute the batch in parallel and gather results in call order.
  6. Append the assistant message and the result message, then loop.

  The provider differences are only in the encoding of (3) and (5).
- **Sequence diagram sketch (Anthropic encoding):**
```mermaid
sequenceDiagram
  participant U as User
  participant H as Harness
  participant M as Model API
  participant T as Tools
  U->>H: prompt
  H->>H: UserPromptSubmit hook / input guardrail
  H->>M: system + tools + messages[user]
  M-->>H: assistant[text, tool_use id=A, tool_use id=B], stop_reason=tool_use
  par parallel batch
    H->>H: PreToolUse(A) allow
    H->>T: run A
  and
    H->>H: PreToolUse(B) allow
    H->>T: run B
  end
  T-->>H: result A, result B (PostToolUse each, PostToolBatch)
  H->>M: ...messages + assistant(as-is) + user[tool_result A, tool_result B]
  M-->>H: assistant[text], stop_reason=end_turn
  H->>H: Stop hook (may block -> continue loop)
  H-->>U: ResultMessage(success, num_turns=2, usage, cost)
```
- **Rosetta table for the writer:**
  - The "assistant tool call" is `tool_use` (Anthropic) = `function_call` item (OpenAI Responses) = `functionCall` part (Gemini).
  - The "result" is `tool_result` in a `user` message = `function_call_output` item = `functionResponse` part.
  - The pairing key is `id`/`tool_use_id` = `call_id` = `id`.
  - "Done" is `stop_reason=end_turn` = no `function_call` items = `finishReason=STOP` without `functionCall` parts.

### Gaps
- OpenAI Chat Completions `finish_reason` values (historically `stop`, `length`, `tool_calls`, `content_filter`, `function_call`) were not confirmed on a fetched 2026 page. Treat them as older or unverified.
- Gemini's role for `functionResponse` was not stated explicitly in the fetched reference. Gemini CLI sends it as `role:'user'` (prior notes).
- I did not find official per-step latency numbers for any of these loops.

## 2. State machines: states, transitions, interruption, resume, cancellation

### Takeaway
Under the different names, each loop is a small state machine: `Idle → Sampling → (ToolGate → Executing) → Sampling … → Done`. There are three side exits:
- **Interrupted/Cancelled:** a user abort mid-stream or mid-tool.
- **Paused/AwaitingApproval:** a serializable pause that resumes from saved state.
- **Truncated:** turn, budget or recursion limits.

Resume always works by re-entering at a step boundary from persisted state. It never continues in the middle of a call.

### Cited Findings
- **Claude Agent SDK** (from prior notes). `ResultMessage.terminal_reason` takes values such as `completed`, `max_turns`, `aborted_streaming` and `aborted_tools`. The last two mean an interrupt cancelled the turn while streaming or while tools were running. The control protocol has `interrupt`, `can_use_tool` and `rewind_files` requests. — [claude-agent-sdk-python types.py](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py)
- **Agents SDK** (from prior notes). `next_step` ∈ {`NextStepFinalOutput`, `NextStepRunAgain`, `NextStepHandoff`, `NextStepInterruption`}. — [turn_resolution.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_internal/turn_resolution.py)
- **Agents SDK approvals.** If a tool needs approval, "the run pauses first". The caller resumes by passing a `RunState`, and resumed runs keep the saved `conversation_id`/`previous_response_id` settings. — [Running agents](https://openai.github.io/openai-agents-python/running_agents/)
- **LangGraph `interrupt()`.** It pauses at that point, saves state via the checkpointer, and surfaces the payload (`result.interrupts` in v2, `__interrupt__` in v1). Resume is `Command(resume=value)` on the *same* `thread_id`. "The node restarts from the beginning of the node where the interrupt was called". Code before `interrupt()` re-runs, so side effects there must be idempotent. Multiple interrupts in one node are matched "strictly index-based". Static `interrupt_before`/`interrupt_after` are "not recommended for human-in-the-loop". — [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- **Gemini CLI subagents** (from prior notes). The terminal states are `AgentTerminateMode {ERROR, TIMEOUT, GOAL, MAX_TURNS, ABORTED, ERROR_NO_COMPLETE_TASK_CALL}`. — [agents/types.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/agents/types.ts)
- **OpenHands** (from prior notes). `execution_status` is RUNNING, PAUSED, STUCK or FINISHED. A Stop hook can flip FINISHED back to RUNNING. — [local_conversation.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py)
- **Vercel AI SDK** (from prior notes). `shouldStartNextStep` is false when:
  - the step was `interrupted`;
  - client tool calls lack outputs or approval;
  - there are no tool calls or steering messages;
  - `stopWhen` is met.

  — [generate-text.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/generate-text.ts)
- **Streaming error recovery (Anthropic).** Save the partial response, then send a continuation. "Tool use and thinking blocks cannot be partially recovered. You can resume streaming from the most recent text block." For Claude 4.6+, add a user message asking the model to continue, instead of prefilling the partial assistant content. — [Anthropic streaming docs](https://platform.claude.com/docs/en/build-with-claude/streaming)

### Inferences
- **State diagram sketch** (a union of the above; the names are mine):
```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Sampling: user input / resume(RunState)
  Sampling --> Classify: stream complete
  Sampling --> Interrupted: user abort (aborted_streaming)
  Sampling --> Sampling: transient error -> retry / pause_turn -> re-send
  Classify --> Done: no tool calls (end_turn) and Stop hook allows
  Classify --> Sampling: Stop hook blocks / goal unmet (continue)
  Classify --> ToolGate: tool calls present
  Classify --> Truncated: max_tokens / context exceeded (after recovery fails)
  Classify --> Handoff: handoff tool
  Handoff --> Sampling: current_agent = target
  ToolGate --> AwaitingApproval: needs human
  AwaitingApproval --> ToolGate: approve/deny (resume from checkpoint)
  ToolGate --> Executing: allowed (denied => error tool_result)
  Executing --> Interrupted: user abort (aborted_tools)
  Executing --> LimitCheck: all results gathered
  LimitCheck --> Truncated: max_turns / budget / recursion_limit
  LimitCheck --> Sampling: append results, next turn
  Interrupted --> Idle: synthesize missing tool_results, persist
  Done --> [*]
  Truncated --> [*]
```
- **Interrupting while tools run.** The pairing rule in section 1 forces one behaviour: if an interrupt lands while tools run, the harness must still write a `tool_result` (for example "cancelled", with `is_error`) for every outstanding `tool_use` before the next request. Otherwise the next API call fails with the "tool_use ids were found without tool_result blocks" error. This is my inference from the pairing rule. I did not confirm how each harness implements it.
- **Terminated vs truncated.** Map `Done` to Gymnasium's `terminated` and `Truncated` to `truncated`, as in the prior notes.

### Gaps
- I found no official state diagram from any vendor. All diagrams here are reconstructions.
- I did not confirm how Claude Code fills in missing tool results after `aborted_tools`.

## 3. Streaming: deltas, partial tool-call JSON, and when the loop commits

### Takeaway
Tool-call arguments stream as *partial JSON strings*. A loop must buffer them per block or item index, and may only parse and dispatch a call once the block is closed: Anthropic `content_block_stop`, OpenAI `response.function_call_arguments.done` / `response.output_item.done`. The turn's stop reason arrives last (Anthropic `message_delta`). That is when the loop decides "tools or final".

### Cited Findings
- **Anthropic SSE grammar.** The order is `message_start`, then for each content block `content_block_start` → N × `content_block_delta` → `content_block_stop`, then one or more `message_delta`, then `message_stop`. `ping` events may appear anywhere. Each block's `index` matches its position in the final `content` array. — [Anthropic streaming](https://platform.claude.com/docs/en/build-with-claude/streaming)
- **Anthropic delta types:**
  - `text_delta`;
  - `input_json_delta` with `partial_json` for tool inputs;
  - `thinking_delta`, plus a `signature_delta` "just before `content_block_stop`";
  - some blocks arrive whole with no deltas, such as `redacted_thinking` and server tool results like `web_search_tool_result`.

  — [same](https://platform.claude.com/docs/en/build-with-claude/streaming)
- **Anthropic tool-input JSON.** "the deltas are *partial JSON strings*, whereas the final `tool_use.input` is always an *object*." You "can accumulate the string deltas and parse the JSON once you receive a `content_block_stop` event". Example deltas: `""`, `{"location":`, ` "San`, ` Francisc`, `o,`, ` CA"}`, followed by `content_block_stop` and then `message_delta {stop_reason:"tool_use"}`. — [same](https://platform.claude.com/docs/en/build-with-claude/streaming)
- **Anthropic usage and errors.** `message_delta` usage counts are cumulative. Errors such as `overloaded_error` (HTTP 529 equivalent) can arrive mid-stream as `event: error`. — [same](https://platform.claude.com/docs/en/build-with-claude/streaming)
- **Anthropic fine-grained streaming.** Fine-grained tool streaming of parameter values is enabled per tool with `eager_input_streaming`. — [same](https://platform.claude.com/docs/en/build-with-claude/streaming)
- **OpenAI Responses streaming:**
  - `response.output_item.added` is emitted for each function call.
  - `response.function_call_arguments.delta` carries argument fragments, which you concatenate.
  - `response.function_call_arguments.done` carries the full arguments.
  - `response.output_item.done` carries the completed item.

  — [OpenAI function calling guide](https://developers.openai.com/api/docs/guides/function-calling)
- **Codex** (from prior notes). The inner loop `try_run_sampling_request` races the next stream event against in-flight tool futures (`FuturesOrdered`) and cancellation in a `tokio::select!`. Tools are dispatched as each `function_call` item completes, *while the stream is still running*, and results are kept in call order. — [codex turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)
- **Pydantic AI** (from prior notes). If the consumer stops early, the node will "run the stream to completion", so a step is never half-applied. — [_agent_graph.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_agent_graph.py)
- **Claude Agent SDK** (from prior notes). With `include_partial_messages`, the SDK emits raw `StreamEvent` deltas. Without it, the SDK emits one `AssistantMessage` per completed content block. — [agent-loop docs](https://code.claude.com/docs/en/agent-sdk/agent-loop)

### Inferences
- **Two dispatch strategies:**
  - "Commit at message end": wait for `message_stop`, then dispatch the whole batch. This is simple, and the Anthropic SDK tool runner and most frameworks behave this way.
  - "Commit at block end": dispatch each tool when its block or item closes, overlapping tool latency with generation. Codex does this.

  Both commit the *history* only after the full response is received.
- **Streaming sequence sketch:**
```mermaid
sequenceDiagram
  participant M as Model stream
  participant B as Block buffers
  participant L as Loop
  M->>B: message_start
  M->>B: content_block_start(0,text) ... text_delta* ... stop(0)
  M->>B: content_block_start(1,tool_use id,name)
  M->>B: input_json_delta "{\"loc" ... "CA\"}"
  M->>B: content_block_stop(1)
  B->>L: parse JSON(1) -> ready call (optional early dispatch)
  M->>L: message_delta(stop_reason=tool_use, usage)
  M->>L: message_stop -> commit assistant message, run/await tools
```

### Gaps
- I did not verify whether the Claude Agent SDK dispatches tools at block end or at message end.

## 4. Sub-agents and multi-agent topologies: how inner results return to the outer loop

### Takeaway
There are four topologies, and they differ in *who holds control* and *what flows back*:
- **Agent-as-tool / orchestrator-worker:** a nested loop runs to completion, and its final text becomes one `tool_result` in the parent.
- **Handoff:** the same loop swaps the active agent, and the history continues.
- **Router:** a classifier step picks the agent(s) up front.
- **Graph or swarm:** explicit edges or `Command(goto=…)`.

Parallel fan-out is done by issuing several agent-tool calls in one assistant message, or by LangGraph `Send`.

### Cited Findings
- **LangChain's five patterns:**
  - **Subagents:** "a main agent coordinates subagents as tools". "All routing passes through the main agent". Subagents "are stateless by design".
  - **Handoffs:** "Tool calls update a state variable that triggers routing or configuration changes".
  - **Skills:** loaded on demand.
  - **Router:** "a routing step classifies input and directs it to one or more specialized agents", and the results are synthesized.
  - **Custom workflow.**

  — [LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- **LangChain measured comparison:**
  - One-shot: Subagents 4 model calls; Handoffs, Skills and Router 3.
  - Repeat request: Handoffs and Skills save 40–50% of calls.
  - Multi-domain: Subagents 5 calls / ~9K tokens; Handoffs 7+ calls / ~14K+; Skills 3 calls / ~15K; Router 5 calls / ~9K.
  - "Subagents processes 67% fewer tokens overall due to context isolation" compared with Skills.

  — [LangChain multi-agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- **LangGraph primitives.** `Command(update=..., goto=..., graph=Command.PARENT)` navigates "from a subgraph node ... to a node in the parent graph". This is the handoff primitive. `Send` runs the same node once per item in parallel ("often called map-reduce or orchestrator-worker"), and the results merge through reducers. — [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
- **OpenAI Agents SDK:**
  - "Manager (agents as tools)": the manager "invokes specialized sub‑agents as tools and retains control of the conversation".
  - "Handoffs": "Peer agents hand off control to a specialized agent that takes over the conversation".

  — [Agents SDK: Agents](https://openai.github.io/openai-agents-python/agents/)
- **Anthropic multi-agent Research (Jun 2025, older):**
  - The lead agent "spins up 3-5 subagents in parallel rather than serially". Subagents "use 3+ tools in parallel". This "cut research time by up to 90% for complex queries".
  - Subagents "act as intelligent filters" and return condensed findings.
  - An artifact pattern stores outputs externally and passes references back.
  - The lead decides after each round whether to spawn more. A CitationAgent runs at the end.
  - "our lead agents execute subagents synchronously", which blocks the lead.
  - Scaling rules in the prompt: "Simple fact-finding requires just 1 agent with 3-10 tool calls"; comparisons need "2-4 subagents with 10-15 calls each"; complex research uses ">10 subagents".
  - The setup beat single-agent Opus 4 by 90.2% on an internal eval.

  — [Anthropic: How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Claude Agent SDK** (from prior notes). "A subagent returns only its final response, so your main agent's context grows by a summary". There are `SubagentStart`/`SubagentStop` hooks, and the budget includes subagent spend. — [agent-loop docs](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Gemini CLI** (from prior notes). A subagent returns `OutputObject {result, terminate_reason, turn_count, duration_ms}`. Each subagent is capped at 30 turns. — [Gemini CLI agents](https://github.com/google-gemini/gemini-cli/tree/main/packages/core/src/agents)
- **Codex** (from prior notes). Codex supports asynchronous multi-agent work. Its tools are `spawn_agent`, `send_message`, `wait_agent`, `interrupt_agent` and `close_agent`, plus a message board. Mail can preempt sampling. — [multi_agents_spec.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/handlers/multi_agents_spec.rs)
- **Depth caps** (from prior notes). Mastra caps a delegated `maxSteps` at the sub-agent's default, and goose has `with_max_concurrency` for subagents. — [mastra agent.ts](https://github.com/mastra-ai/mastra/blob/main/packages/core/src/agent/agent.ts); [goose state_machine_builder.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/state_machine_builder.rs)

### Inferences
- **Nested-loop sketch:**
```mermaid
sequenceDiagram
  participant O as Orchestrator loop
  participant W1 as Worker loop 1
  participant W2 as Worker loop 2
  O->>O: sample -> assistant[tool_use Agent(a), tool_use Agent(b)]
  par
    O->>W1: fresh context: task a (own tools, max_turns, budget share)
    W1->>W1: sample/tool/sample... until end_turn
    W1-->>O: tool_result(a) = final text only (+terminate_reason, usage)
  and
    O->>W2: fresh context: task b
    W2-->>O: tool_result(b)
  end
  O->>O: sample with both results -> synthesize or spawn more
```
- **Handoff vs agent-as-tool, as a flowchart contrast:**
  - In a handoff the arrow goes A → B and never comes back to A unless B hands back. The history is shared.
  - With agent-as-tool, the arrow goes A → B → A, and only B's summary is shared.
- **Recursion depth.** No cited harness documents a recursion-depth number for nested sub-agents. They cap turns per sub-agent instead. Claude Code subagents cannot spawn subagents, as I recall from Claude Code docs, but I did not verify this in this session, so treat it as unconfirmed.

### Gaps
- I did not fetch the current Claude Code subagent docs to confirm nesting rules or background-subagent semantics.
- I found no 2026 swarm-specific library docs (for example `langgraph-swarm`) in this pass.

## 5. Outer loops: Ralph, /goal, plan-execute-verify, eval-driven, scheduled and long-running

### Takeaway
An outer loop treats one full inner agent run as a single step. It decides between runs, using one of these signals:
- a **file or checklist** (Ralph, the feature-list harness);
- an **evaluator model** checking a condition (`/goal`);
- a **clock** (`/loop`, `/schedule`);
- **events** (proactive routines).

State crosses iterations through files, git and progress logs, not through the context window.

### Cited Findings
- **Anthropic's four loop types (Jun 30 2026):**
  - **Turn-based:** stops when "Claude judges it has completed the task".
  - **Goal-based `/goal`:** "Each time Claude tries to stop, an evaluator model checks your condition" and sends Claude back if the condition is unmet. It stops on goal met or a max turn count, for example `/goal get the homepage Lighthouse score to 90 or above, stop after 5 tries.` Deterministic criteria work best.
  - **Time-based `/loop` and `/schedule`:** for example `/loop 5m`. Stops when you cancel or the work completes. `/loop` runs locally.
  - **Proactive:** routines compose `/schedule`, `/goal`, skills and workflows. Dynamic workflows "can spawn hundreds of agents". Route routine work to smaller models.

  — [Claude blog: Getting started with loops](https://claude.com/blog/getting-started-with-loops)
- **Stop-hook mechanism.** Exit 2 on a `Stop` hook "prevents Claude from stopping, continues the conversation". This is the mechanism behind Ralph-style and goal plugins. — [hooks reference](https://code.claude.com/docs/en/hooks)
- **Ralph** (from prior notes, Jul 2025). `while :; do cat PROMPT.md | claude-code ; done`. Each pass gets a fresh context, state lives in files and git, and tests act as "backpressure". The author expects about 90% completion. — [Huntley](https://ghuntley.com/ralph/)
- **Long-running harness (Nov 26 2025, older):**
  - An *initializer agent* runs the first session only. It writes `init.sh`, `claude-progress.txt`, a JSON feature list (200+ features, all marked failing) and an initial git commit.
  - A *coding agent* runs every later session. Its startup routine is: `pwd` → read git log and progress → pick the highest-priority failing feature → run `init.sh` plus an end-to-end smoke test → implement one feature → test end-to-end (Puppeteer) → set `passes` → commit plus progress note.
  - Agents may only change `passes`. "It is unacceptable to remove or edit tests".
  - The failure modes it fixes are one-shotting, premature "victory", untested "done" and undocumented half-work.

  — [Anthropic: Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)
- **Plan in memory.** The research lead saves its plan to memory because "if the context window exceeds 200,000 tokens it will be truncated". When limits approach, it spawns fresh subagents and hands off through stored state. — [multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Todo recitation.** Manus rewrites `todo.md` so it is "reciting its objectives into the end of the context". This is a mini plan-execute-verify inside one loop. — [Manus: Context engineering](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- **Aider reflection** (from prior notes). Aider turns lint and test failures into the next message, capped at `max_reflections = 3`. — [aider base_coder.py](https://github.com/Aider-AI/aider/blob/main/aider/coders/base_coder.py)

### Inferences
- **Outer-loop sketch** (covers Ralph, /goal and the feature-list harness):
```mermaid
flowchart TD
  S[Start / trigger: prompt, timer, event] --> R[Load state from files+git: plan, progress, feature list]
  R --> I[Run INNER agent loop with fresh context on ONE item]
  I --> V{Verifier: tests / evaluator model / checklist}
  V -- pass --> C[Commit + update progress]
  V -- fail --> F[Record failure note]
  C --> D{All done? or cap: N tries, budget, time}
  F --> D
  D -- no --> R
  D -- yes --> E[Stop / report]
```
- **Classification by the stop signal:**
  - Ralph: none built in, so it is human-stopped or checklist-empty.
  - `/goal`: an evaluator model plus a cap.
  - Feature-list harness: all `passes=true`.
  - `/loop`: cancel or completion.
  - Eval-driven: a metric threshold.

  Note: "eval-driven" here is my generalisation of `/goal` with a numeric criterion. I found no separate primary source naming it.

### Gaps
- I found no published numbers on the typical iteration counts or cost of Ralph or `/goal` runs.

## 6. Loops for non-LLM deciders, and classifiers inside LLM loops

### Takeaway
The same "observe, decide, act, feedback, check end" cycle covers all of these:
- **Gymnasium:** `step` returns `terminated`/`truncated`.
- **Contextual bandits:** one decision per episode, feedback only for the chosen action.
- **Behavior trees:** re-tick until not `RUNNING`.
- **Rules engines and BDI:** see prior notes.

Inside LLM loops, small decision models already sit at three points: **routing** (which model or agent), **tool masking or selection**, and **stop/continue** decisions.

### Cited Findings
- **Gymnasium canonical loop:** `obs, info = env.reset()`; `while not episode_over: action = policy(obs); obs, reward, terminated, truncated, info = env.step(action); episode_over = terminated or truncated`; `env.close()`. `terminated` means the task completed or failed (CartPole: the pole falls). `truncated` means an external limit (CartPole: 500 steps). After either, call `reset()`. — [Gymnasium basic usage](https://gymnasium.farama.org/introduction/basic_usage/)
- **Contextual bandit loop:**
  - "Some context x arrives and is observed".
  - Choose an action. With epsilon-greedy, the policy is used with probability 1−ε, otherwise a random action.
  - "observes a loss/cost/reward for the chosen action only".
  - `learn`.
  - Logged format is `action:cost:probability | features`, for example `1:2:0.4 | a c`.

  — [Vowpal Wabbit contextual bandits tutorial](https://vowpalwabbit.org/docs/vowpal_wabbit/python/latest/tutorials/python_Contextual_bandits_and_Vowpal_Wabbit.html)
- **Behavior trees:**
  - "A signal called "tick" is sent to the root of the tree and propagates through the tree until it reaches a leaf node". Nodes return SUCCESS, FAILURE or RUNNING ("the action needs more time").
  - Sequence: stops at the first FAILURE.
  - Fallback: stops at the first SUCCESS.
  - Decorators can "alter the result of its child or tick it multiple times".
  - Async actions return RUNNING and must be ticked "again, until SUCCESS or FAILURE".

  — [BehaviorTree.CPP: BT basics](https://www.behaviortree.dev/docs/learn-the-basics/BT_basics)
- **RouteLLM (ICLR 2025):**
  - A trained router estimates the probability that a strong model beats a weak one and routes to the strong model only above a threshold α.
  - It is trained on Chatbot Arena preference data, and the routers transfer to new model pairs without retraining.
  - The authors claim ">2x" cost reduction without substantial quality loss.

  — [RouteLLM, arXiv 2406.18665](https://arxiv.org/abs/2406.18665v4)
  - A later analysis (seen only via a search-result summary, so lower confidence) reports benchmark-dependent savings of about 3.66x on MT-Bench and about 1.4–1.5x on GSM8K/MMLU at the 50% operating point. — [arXiv 2611.15911](https://arxiv.org/pdf/2611.15911)
- **Pydantic AI `DecisionModel`** (from prior notes). These are "models that answer typed questions about evidence rather than write text". `decision_route_threshold` raises `UnsureRoute`, which falls back to an LLM. — [pydantic-ai decision.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/models/decision.py)
- **Logit masking (Manus).** Manus "masks the token logits during decoding" to restrict actions, instead of removing tool definitions, which keeps the KV cache intact. This is a rule- or state-machine-based decider constraining the LLM's action space. — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- **Stop/continue deciders:**
  - Gemini CLI's optional `checkNextSpeaker` is an LLM classifier that decides whether to continue after a text reply. It is disabled by default (from prior notes, [client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts)).
  - `/goal`'s evaluator model ([Claude blog](https://claude.com/blog/getting-started-with-loops)).
- **Agents SDK custom `tool_use_behavior`.** A custom function "decides whether to end the run with a final output", so a deterministic rule decides the stop. — [Agents SDK: Agents](https://openai.github.io/openai-agents-python/agents/)

### Inferences
- **Mapping for a diagram:**
  - An LLM step = Gymnasium `step` with `action = tool_calls`, `observation = tool_results`, `terminated = end_turn`, `truncated = max_turns/budget`.
  - A bandit = a one-step episode with partial feedback. Use it for model, tool or prompt selection, logging `(action, cost, probability)` per decision.
  - A behavior tree = a deterministic outer controller whose leaves can be LLM loops. `RUNNING` corresponds to an agent run in progress or async tools.
- **Hybrid sketch:**
```mermaid
flowchart LR
  In[Input] --> Router{Router classifier / bandit}
  Router -- cheap --> Small[Small model loop]
  Router -- hard --> Big[Frontier model loop]
  Big --> Mask[Action mask: rules/state machine]
  Mask --> Tools[Tools]
  Tools --> Stop{Stop decider: verifier / evaluator / rule}
  Stop -- continue --> Big
  Stop -- done --> Out[Output + log reward for router]
  Out -. feedback .-> Router
```

### Gaps
- I found no production case study with numbers for a bandit-selected tool or model *inside* an agent loop. RouteLLM is per-query routing, not per-step.
- I did not refresh BDI, OODA or rules engines; they are covered in the prior notes.

## 7. Worked numeric examples: steps, token growth, latency, cost

### Takeaway
Agent runs take tens of steps. Input tokens dominate (about 100:1 input to output at Manus). Because each step re-sends the whole history, input grows roughly quadratically with step count. Prompt caching is what makes it affordable.

### Cited Findings
- **Step counts:**
  - Manus: "A typical task in Manus requires around 50 tool calls on average." — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
  - Anthropic Research: 3–10 tool calls for simple fact-finding; 2–4 subagents × 10–15 calls for comparisons; more than 10 subagents for complex research. — [Anthropic multi-agent](https://www.anthropic.com/engineering/multi-agent-research-system)
  - Default caps (from prior notes): Agents SDK 10, Vercel 20, smolagents 20, Gemini CLI 100 per prompt (30 per subagent), Pydantic AI 50, OpenHands 500, LangGraph about 10k super-steps, Claude Code none. — [production_loop_implementations.md sources](https://github.com/openai/openai-agents-python/blob/main/src/agents/run.py)
- **Token ratios:**
  - "the average input-to-output token ratio is around 100:1". — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
  - Agents use about 4× the tokens of chat; multi-agent systems about 15×. Token usage alone explains 80% of BrowseComp variance. — [Anthropic multi-agent](https://www.anthropic.com/engineering/multi-agent-research-system)
- **Quadratic growth:**
  - Codex re-sends the full prefix each step, which is quadratic payload with roughly linear cost thanks to caching. — [OpenAI: Unrolling the Codex agent loop](https://openai.com/index/unrolling-the-codex-agent-loop)
  - "the KV-cache hit rate is the single most important metric for a production-stage AI agent". — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- **Fixed overhead per request:**
  - Tool-use system prompt: 286 tokens for Opus 5.5 and Sonnet 5.5 (`auto`).
  - Bash tool: +325 tokens (4.7+ models).
  - Text editor: +974.
  - Computer-use toolset: about 4,500.
  - Browser toolset: about 6,600.
  - An average webpage fetched is about 2,500 tokens; a 100 kB doc page about 25,000.

  — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- **Prices (Dec 2026):**
  - Claude Opus 5.5: $4/MTok input, $5 for 5-minute cache writes (1.25×), $0.20 cache hits (0.05×), $20 output.
  - Sonnet 5.5: $2 / $2.50 / $0.10 / $10.
  - Haiku 5.5 (≤100k prompt): $0.10 / $0.125 / $0.01 / $0.50.
  - Claude 4.7+ tokenizer yields about 30% more tokens for the same text.

  — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)
  - Manus, quoting older Sonnet prices: cached $0.30 vs uncached $3/MTok (10×). — [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)
- **Official worked example (Managed Agents).** A 1-hour Opus 5.5 session with 50k input and 15k output costs $0.58. With 40k of the input as cache reads it costs $0.428. — [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)

### Inferences (illustrative arithmetic; the assumptions are mine, the prices are from the cited page)
- **Assumptions for a 20-step run on Opus 5.5:**
  - Fixed prefix (system prompt + tool definitions + task) of 15,000 tokens.
  - Each step adds about 2,000 tokens to history: about 500 tokens of model output (text + tool call) plus about 1,500 of tool result.
- **Input per step.** Step n sends 15,000 + 2,000·(n−1) tokens. Step 1 is 15k, step 10 is 33k, step 20 is 53k.
- **Total input.** 20·15k + 2k·(0+1+…+19) = 300k + 380k = **680k input tokens**. Output is 20·500 = **10k tokens**. That is a 68:1 ratio, the same order as Manus's 100:1.
- **No caching.** 680k × $4/M = $2.72, plus 10k × $20/M = $0.20, for **about $2.92**.
- **With caching** (each step reads the prior prefix and writes its new tokens):
  - Cache reads ≈ 680k − 53k = 627k × $0.20/M ≈ $0.13.
  - Cache writes ≈ 53k × $5/M ≈ $0.27.
  - Output $0.20.
  - Total **about $0.60**, roughly 5× cheaper.

  The 53k is the 15k prefix plus 19 × 2k of new tokens.
- **Doubling the steps.** 40 steps would mean about 2.16M input tokens uncached (15k·40 + 2k·780), more than 3× the 20-step figure. This is why compaction and sub-agent context isolation matter.
- **Latency.** I found no authoritative per-step latency figure in this pass. A writer should present latency as (time-to-first-token + output tokens ÷ throughput) + tool time per step, summed over steps. Real numbers should be measured.
- **Token-growth chart.** A line chart for the explainer could plot input tokens per step (linear) against cumulative input (quadratic), with cached vs uncached cost lines.

### Gaps
- I found no sourced per-step latency, time-to-first-token or tokens-per-second figures for current models.
- I found no vendor-published distribution of steps per task for Claude Code or Codex. The 50 tool calls is Manus-specific.
- The cost example is a simplified model. It ignores the cache TTL, thinking tokens, the 286-token tool prompt, and compaction.
