# Production Agent Loop Implementations (source-level, as of Dec 21, 2026)

Method: shallow-cloned the default branch of each open-source project on 2026-12-21 and read the loop code directly. Snapshot commits (all files cited below are at these commits; GitHub `blob/main` links may drift):

| Project | Repo @ commit (date) | Version in tree |
|---|---|---|
| OpenAI Codex CLI (Rust) | openai/codex @ f3db171 (2026-12-21) | codex-rs workspace |
| OpenAI Agents SDK (Python) | openai/openai-agents-python @ dc50355 (2026-12-20) | 0.28.0 |
| Google Gemini CLI | google-gemini/gemini-cli @ 84cf74b (2026-12-18) | 0.76.0-nightly.20261215 |
| OpenHands Software Agent SDK | OpenHands/software-agent-sdk @ 63e73d8 (2026-12-20) | 1.73.1 |
| LangChain `create_agent` | langchain-ai/langchain @ bb9a490 (2026-12-20) | langchain 1.7.0 |
| LangGraph runtime | langchain-ai/langgraph @ 88bcebd (2026-12-19) | 1.3.5 |
| Pydantic AI | pydantic/pydantic-ai @ 5cf7eb3 (2026-12-20) | v2.x (changelog through v2.78+) |
| Vercel AI SDK | vercel/ai @ a6c12c7 (2026-12-20) | ai 7.1.16; @ai-sdk/workflow 2.0.138 |
| Mastra | mastra-ai/mastra @ bc96aa35 (2026-12-20) | @mastra/core 1.92.0-alpha.3 |
| smolagents | huggingface/smolagents @ 50b4bec (2026-12-20) | 1.27.0.dev0 |
| goose | block/goose @ d7dcf76 (2026-12-18) | 1.64.0 |
| Aider | Aider-AI/aider @ 5dc9490 (2026-05-22, older) | — |
| Claude Agent SDK (Python wrapper) | anthropics/claude-agent-sdk-python @ a1ee244 (2026-12-18) | 0.2.200 |

Claude Code itself is closed source. Claude Code claims come from official docs. Some come from **unofficial** community analyses of the March 31, 2026 npm source-map leak (v2.1.88), and those are flagged.

## 1. Loop shape and where it lives (while-loop vs graph vs state machine vs event-sourced)

### Takeaway
Every production harness uses the same core cycle: sample, then dispatch tools, then append results, then continue while there are pending tool calls. They differ in the *substrate* around that cycle:
- **Imperative `loop {}` / `while True`**: Codex, Claude Code, OpenAI Agents SDK, smolagents, OpenHands.
- **Explicit graph**: LangGraph/`create_agent` (Pregel supersteps) and Pydantic AI (typed node graph).
- **Workflow DSL `dowhile`**: Mastra, Vercel WorkflowAgent.
- **Ordered operation pipeline over persisted state**: goose `StateMachine`.
- **Event log as source of truth**: OpenHands.

The mature systems (Codex, goose, OpenHands) make "should we continue?" an explicit, multi-input decision. Inputs include model follow-up, queued user input, stop hooks, budget, and compaction. It is never just "were there tool calls".

### Cited Findings
**Claude Code / Claude Agent SDK**
- Official description of the loop: the SDK "runs the same execution loop that powers Claude Code". A turn is "one pass through the loop: Claude produces output, and if it includes tool calls, the SDK executes them and the results feed back to Claude automatically". Turns continue "until Claude produces output with no tool calls." — [Claude Agent SDK: How the agent loop works](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- The Python/TS SDKs bundle a native Claude Code binary and drive it over a control protocol. Control request subtypes in the wrapper include `interrupt`, `can_use_tool`, `initialize`, `set_permission_mode`, `hook_callback`, `mcp_message`, `rewind_files`, `mcp_reconnect` and `mcp_toggle`. — [claude-agent-sdk-python types.py](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py); [agent-loop docs](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- `ResultMessage.terminal_reason` reports "why the query loop terminated (e.g. `completed`, `max_turns`, `aborted_streaming`)". `aborted_streaming`/`aborted_tools` mean the turn was cancelled by an interrupt. — [claude-agent-sdk-python types.py](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py)
- (UNOFFICIAL, from leak analyses) The loop lives in `src/query.ts`, an async generator of about 1,729 lines whose `while(true)` spans roughly lines 307–1728. `QueryEngine.ts` holds per-conversation state (`mutableMessages`, `abortController`, `permissionDenials`, `totalUsage`, `readFileState`). — [harrisonsec, DEV](https://dev.to/harrisonsec/claude-code-deep-dive-part-2-the-1421-line-while-loop-that-runs-everything-121); [claude-code-internals](https://claude-code-internals.pages.dev/internals/agent-loop)
- (UNOFFICIAL) Loop state fields include `autoCompactTracking`, `maxOutputTokensRecoveryCount`, `hasAttemptedReactiveCompact`, `stopHookActive`, `turnCount`, and `transition: {reason}`, which records *why* the loop continued. There are about 8–9 distinct `continue` sites: next tool call, reactive compact after 413, max-output-tokens recovery, stop-hook block, token-budget continuation. "Claude Code is not a recursive agent". — [harrisonsec, DEV](https://dev.to/harrisonsec/claude-code-deep-dive-part-2-the-1421-line-while-loop-that-runs-everything-121); [sfrangulov, DEV](https://dev.to/sfrangulov/claude-code-is-not-a-recursive-agent-i-read-the-source-and-checked-kll)

**OpenAI Codex CLI (Rust)**
- **Layer 1: `run_turn`.** `codex-rs/core/src/session/turn.rs::run_turn` (line ~281) is a `loop {}` around sampling requests within one user turn. Each iteration does the following:
  1. Drains pending input (`sess.take_for_sampling`; user steers queued mid-turn).
  2. Runs input hooks.
  3. Captures a per-step context snapshot ("Capture once so context, advertised tools, and tool calls share one request view").
  4. Calls `run_sampling_request`.
  5. Computes `needs_follow_up = model_needs_follow_up || has_pending_input || resume_prompt`.
  6. Decides whether to compact mid-turn and `continue`.
  7. Otherwise runs Stop hooks and post-turn compaction.

  — [codex turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)
- **Layer 2: `try_run_sampling_request`.** `try_run_sampling_request` (line ~3245) is an inner `loop` over the streaming Responses events. It uses a `tokio::select! { biased; ... }` that races tool cancellation, in-flight tool futures (`FuturesOrdered`), and the next stream event. — [codex turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)
- **Where `needs_follow_up` is set.** `needs_follow_up` is set in `stream_events_utils.rs` whenever an output item is a tool call (a `tool_future` is dispatched) or a tool output is recorded. A message without tool calls does not set it. — [codex stream_events_utils.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/stream_events_utils.rs)
- **Official account of the cycle.** OpenAI describes it this way: the agent cycles "until the model stops requesting tool calls". Reasoning, `function_call` and `function_call_output` items are appended so that "the old prompt is an exact prefix of the new prompt". Codex does not use `previous_response_id`, which keeps requests stateless and ZDR-compatible. That makes payload quadratic, but caching makes sampling cost roughly linear. — [OpenAI, Unrolling the Codex agent loop (Michael Bolin, Jan 23 2026)](https://openai.com/index/unrolling-the-codex-agent-loop)

**OpenAI Agents SDK**
- `Runner.run`/`run_streamed` in `src/agents/run.py` uses a `while True:` loop. Each turn produces a `SingleStepResult` whose `next_step` is one of four tagged types: `NextStepFinalOutput`, `NextStepRunAgain`, `NextStepHandoff` or `NextStepInterruption`.
- The decision is made in `run_internal/turn_resolution.py::get_single_step_result_from_response` and then `execute_tools_and_side_effects`. Processing goes response → `ProcessedResponse` (lists of handoffs, functions, computer actions, shell, apply_patch, MCP approvals) → execute → classify.
- [run.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run.py); [turn_resolution.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_internal/turn_resolution.py); [run_steps.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_internal/run_steps.py)

**Gemini CLI**
- Split loop. `GeminiClient.sendMessageStream` (`packages/core/src/core/client.ts`) is an async generator that runs ONE model turn via `processTurn` → `Turn.run` and yields `GeminiEventType` events. Tool execution happens in the caller:
  - Interactive UI: `useGeminiStream.handleCompletedTools` → `submitQuery(..., {isContinuation:true})`.
  - Headless: `nonInteractiveCli.ts` `while (true)` loop that calls `scheduler.schedule(...)` and then re-sends `[{role:'user', parts: toolResponseParts}]`.
- [client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts); [nonInteractiveCli.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/cli/src/nonInteractiveCli.ts); [useGeminiStream.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/cli/src/ui/hooks/useGeminiStream.ts)
- An optional "next speaker" check uses an LLM to decide whether the model should keep going after a text reply (`checkNextSpeaker`; recursion into `sendMessageStream`). It is disabled by default: `skipNextSpeakerCheck ?? true`. — [client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts); [config.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/config/config.ts)
- Subagents use a separate `LocalAgentExecutor` (`packages/core/src/agents/local-executor.ts`) with an explicit terminate-mode enum `AgentTerminateMode {ERROR, TIMEOUT, GOAL, MAX_TURNS, ABORTED, ERROR_NO_COMPLETE_TASK_CALL}`. — [agents/types.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/agents/types.ts)

**OpenHands Software Agent SDK**
- `LocalConversation._run` (`openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py`, around line 2956) is a `while True` loop under a FIFO state lock. Each iteration:
  1. Checks `execution_status` (PAUSED/STUCK → break; FINISHED → run Stop hooks, which may flip back to RUNNING).
  2. Runs stuck detection.
  3. Calls `agent.step(self, on_event=..., on_token=...)`.
  4. Drains the inbox and applies any pending pause.
  5. Checks the budget and `max_iteration_per_run` (default 500).
- `Agent.step` (`agent/agent.py`, around line 876) first executes any *unmatched* pending actions. These are actions that were persisted but not yet observed, for example after confirmation. It then condenses the view, calls the LLM once, and dispatches.
- State is an append-only event list (`state.events`, `conversation/event_store.py`). The agent is stateless over that log.
- [local_conversation.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py); [agent.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/agent/agent.py)

**LangChain `create_agent` / LangGraph**
- `langchain/agents/factory.py::create_agent` builds a `StateGraph` with a `model` node and a `tools` node (`ToolNode`), plus a node per middleware hook (`before_agent`, `before_model`, `after_model`, `after_agent`). Routing is done by conditional edges:
  - `_make_model_to_tools_edge`: no AIMessage → end; no tool calls → end ("the classic exit condition"); pending calls → `[Send("tools", [tool_call]) ...]`; fresh `structured_response` → end.
  - `_make_tools_to_model_edge`: all executed tools `return_direct` → end; structured-output tool executed → end; otherwise back to model.
  - Middleware can set `jump_to` ∈ {model, tools, end}.
  - [factory.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/factory.py)
- Execution is LangGraph's Pregel loop (`langgraph/pregel/_loop.py::PregelLoop.tick/after_tick`), which runs in supersteps with a checkpoint per superstep. — [langgraph _loop.py](https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/langgraph/pregel/_loop.py)

**Pydantic AI**
- `_agent_graph.py` defines typed graph nodes `UserPromptNode → ModelRequestNode → CallToolsNode`. `CallToolsNode.run` returns `ModelRequestNode | End[FinalResult]`. The graph is built by `build_agent_graph` (around line 9337) on `pydantic_graph`. Users can drive it node by node via `agent.iter()`. — [_agent_graph.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_agent_graph.py)
- Pydantic AI ships a `DecisionModel` base class for "models that answer typed questions about evidence rather than write text". These are yes/no, choice and score questions answered with probabilities, mapped onto an agent run. A `decision_route_threshold` makes the model raise `UnsureRoute` and hand the step to a fallback LLM. This is directly relevant to vian's "decision models". — [models/decision.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/models/decision.py)

**Vercel AI SDK**
- `generateText`/`streamText` (`packages/ai/src/generate-text/generate-text.ts`) implement the loop as a `do { ... } while (await shouldStartNextStep())`. The function `shouldStartNextStep` returns false in four cases:
  - the last step was `interrupted`;
  - not all client tool calls have outputs or denials (waiting for tool results or approval);
  - there are no tool calls, no pending deferred provider tool results and no steering messages;
  - a `stopWhen` condition is met.
  - [generate-text.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/generate-text.ts)
- `ToolLoopAgent` (`packages/ai/src/agent/tool-loop-agent.ts`) wraps this. `WorkflowAgent` (`packages/workflow/src/workflow-agent.ts`) runs the same loop as a durable workflow: model calls run as `'use step'` steps, and tools can themselves be workflow steps "for automatic retries and persistence". — [tool-loop-agent.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/agent/tool-loop-agent.ts); [workflow-agent.ts](https://github.com/vercel/ai/blob/main/packages/workflow/src/workflow-agent.ts)
- An experimental `@ai-sdk/harness` package (`HarnessAgent`, v2.0.9) wraps *other* harnesses, with packages `harness-claude-code`, `harness-codex`, `harness-opencode`, `harness-cursor` and others, behind one spec with sandbox sessions. — [packages/harness/README.md](https://github.com/vercel/ai/blob/main/packages/harness/README.md)

**Mastra**
- `packages/core/src/loop/loop-builder.ts::AgenticLoopBuilder`: "an outer `dowhile` workflow wrapping a single-iteration workflow". The iteration is `.then(llmExecutionStep).map(...).foreach(toolCallStep, {concurrency}).then(llmMappingStep).then(backgroundTaskCheckStep).then(signalDrainStep).then(isTaskCompleteStep).then(goalStep)`, run as `.dowhile(buildIterationWorkflow(), buildContinuationPredicate())`.
- A separate durable loop (`agent/durable/workflows/durable-loop-builder.ts`) implements the same shape.
- [loop-builder.ts](https://github.com/mastra-ai/mastra/blob/main/packages/core/src/loop/loop-builder.ts)

**smolagents**
- `MultiStepAgent._run_stream` (`src/smolagents/agents.py` line ~542): `while not returned_final_answer and self.step_number <= max_steps`. It runs an optional planning step every `planning_interval`, then an action step. For `CodeAgent` the action is Python code parsed from `<code>...</code>` and executed in a local, e2b, modal, docker or blaxel executor. The final answer is signalled by calling `final_answer(...)` inside the code. — [agents.py](https://github.com/huggingface/smolagents/blob/main/src/smolagents/agents.py)

**goose**
- goose now runs its loop on `oi-kit-agent::StateMachine` (`crates/oi-kit-agent/src/machine.rs`): "an ordered, re-entrant pipeline over persisted conversation state".
  - `step()` walks an ordered list of `Step::Operation | Step::Inference`. The first operation that returns `Applied(effects)` wins; `NotApplicable` falls through.
  - `run()` is `loop { load session; step; apply effects; if Yielded|Cancelled break }`.
  - [machine.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/machine.rs); [state_machine/mod.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/state_machine/mod.rs)
- The operation order is set in `crates/goose/src/agents/state_machine_builder.rs`: BangCommand, ContextRelevance, Compaction, FinalOutput, ToolApproval, Recipe, PlatformExtension, SubdirectoryHint, McpPrompt, ExpiredTools, Extension (tool calls), ToolDeferral, UnhandledToolCalls, Subagent, Steer, ToolPairCompaction, Doctor, Project, Retry, EmptyResponse, ThinkingRecovery, StopHook, ExitOnError, MaxTurns, Status. Inference (the LLM call) comes after these. — [state_machine_builder.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/state_machine_builder.rs)

**Aider (older, May 2026 snapshot)**
- `Coder.run_one`: `while message:` with a "reflection" loop. Lint, test or edit errors become the next message, capped at `max_reflections = 3`. — [base_coder.py](https://github.com/Aider-AI/aider/blob/main/aider/coders/base_coder.py)

### Inferences
- The "while-loop vs graph" debate is mostly about *where you put extension points*. Codex's loop body is huge (4,259-line `turn.rs`) because every concern is inlined. goose's operation pipeline and LangChain's middleware nodes push concerns into pluggable units with a defined order. For vian, the goose model (ordered, first-applicable operations over persisted state; effects applied by a runtime) is the cleanest template. It is also model-agnostic, because the "Inference" step is one replaceable operation.
- OpenHands and goose both re-load state from persistence every iteration. That makes crash-resume and remote execution natural, which suits a harness that must host non-LLM "decision models" or other AI as just another step type.
- Separating "turn" (one user request) from "step/sampling request" (one model call) is universal: Codex `run_turn` vs `run_sampling_request`, Claude Code `QueryEngine` vs `query()`, and Vercel steps. vian should model both explicitly.

### Gaps
- Claude Code's actual `query.ts` was not inspected. Line numbers and state fields come from unofficial leak write-ups of v2.1.88 (March 2026) and may be stale or inaccurate for current versions (the SDK docs reference v2.1.217+).
- Did not trace the Gemini CLI `useGeminiStream` continuation path in full; the description is based on grep of call sites.

## 2. Stop conditions and limits

### Takeaway
The universal primary stop is a model response with no tool calls. Everything else is a guard. The guards are:
- **Turn/step caps.** Defaults vary hugely: Agents SDK 10, Vercel 20 (agent) / 1 (raw `generateText`), smolagents 20, Gemini 100 per prompt (30 per subagent), Pydantic AI 50 requests, OpenHands 500 iterations, LangGraph about 10k supersteps, Claude Code none.
- **Cost/token budgets.**
- **Explicit "finish" tools.** OpenHands `FinishTool`, Gemini subagent `complete_task`, smolagents `final_answer`.
- **Structured-output validation**, with bounded retries.
- **Stop hooks** that can veto stopping.

### Cited Findings
- **Claude Agent SDK:**
  - `max_turns`/`maxTurns` and `max_budget_usd` both default to "No limit".
  - Result subtypes are `success`, `error_max_turns`, `error_max_budget_usd`, `error_during_execution` and `error_max_structured_output_retries`.
  - `stop_reason` reports the final model stop reason (`end_turn`, `max_tokens`, `refusal`).
  - The budget is checked *after* each response, so spend can exceed the cap by one response plus any running subagents.
  - The budget covers subagents: spawning fails with `Budget limit reached` (Claude Code v2.1.217+).
  - [Agent SDK agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Claude Agent SDK `TaskBudget`:** an "API-side task budget in tokens", sent as `output_config.task_budget` with beta header `task-budgets-2026-03-13`, so "the model is made aware of its remaining token budget so it can pace tool use and wrap up". — [claude-agent-sdk-python types.py](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py)
- **Claude Code `/goal`:** goal-based loops where "an evaluator model checks the condition each time Claude tries to stop and sends the work back if the goal isn't met". Anthropic recommends deterministic criteria and explicit turn caps. — [Claude blog, Getting started with loops (Jun 30 2026)](https://claude.com/blog/getting-started-with-loops)
- **Claude Code recovery (UNOFFICIAL):** on `max_tokens` it continues with `max_tokens_recovery` up to 3 times. `stop_reason === 'tool_use'` is called "unreliable", so tool calls are detected from `tool_use` blocks. — [claude-code-internals](https://claude-code-internals.pages.dev/internals/agent-loop); [harrisonsec](https://dev.to/harrisonsec/claude-code-deep-dive-part-2-the-1421-line-while-loop-that-runs-everything-121)
- **Codex:**
  - The turn ends when `!needs_follow_up` and the Stop hooks do not block.
  - A Stop hook with `should_block` and a continuation prompt injects a hook message and `continue`s, setting `stop_hook_active = true`. `should_block` without a prompt emits a Warning.
  - A `TurnWork`/budget-policy object (`work.accept_response`, `next.should_retry`, `next.is_finished`, `after_stop_hook`) gates continuation.
  - Tool dispatch is denied if `session.work_budget().is_exhausted()`.
  - [turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs); [tools/parallel.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/parallel.rs)
- **OpenAI Agents SDK:**
  - `DEFAULT_MAX_TURNS = 10` (`run_config.py`); exceeding it raises `MaxTurnsExceeded` unless an error handler handles it.
  - Final output happens when there are no tools or approvals to run and the text validates against `output_type`. An invalid structured output goes to `_resolve_invalid_final_output` or `NextStepRunAgain`.
  - `tool_use_behavior` can be `"run_llm_again"` (default), `"stop_on_first_tool"`, `{"stop_at_tool_names": [...]}`, or a callable returning `ToolsToFinalOutputResult`.
  - [run_config.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_config.py); [turn_resolution.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_internal/turn_resolution.py)
- **Gemini CLI:**
  - `MAX_TURNS = 100` per `sendMessageStream`, plus optional `maxSessionTurns`.
  - `ContextWindowWillOverflow` is yielded, and the turn stops, if the estimated request exceeds the remaining tokens.
  - `LoopDetectionService` thresholds: `TOOL_CALL_LOOP_THRESHOLD = 5` identical tool calls; `CONTENT_LOOP_THRESHOLD = 10` repeated 50-character chunks; an LLM loop check after 30 turns every 5–15 turns at confidence 0.9. The first detection triggers `_recoverFromLoop`; a second one aborts with `LoopDetected`.
  - [client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts); [loopDetectionService.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/services/loopDetectionService.ts)
- **Gemini subagents:**
  - `DEFAULT_MAX_TURNS = 30`.
  - Must call `complete_task`; stopping tool calls without it gives `ERROR_NO_COMPLETE_TASK_CALL`.
  - On timeout, max turns or that error, a `GRACE_PERIOD_MS = 60s` final chance is injected: "You MUST call `complete_task` immediately with your best answer".
  - [local-executor.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/agents/local-executor.ts); [agents/types.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/agents/types.ts)
- **OpenHands:**
  - `max_iteration_per_run = 500` gives ERROR `MaxIterationsReached`; a budget gives `MaxBudgetReached`.
  - Calls after `FinishTool` in the same batch are discarded (`_truncate_at_finish`).
  - A plain message reply transitions to FINISHED ("agent replied with a message").
  - `StuckDetector` checks repeating action/observation, repeating action/error, monologue, alternating patterns and context-window error loops, and nudges once on an action-error streak.
  - Stop hooks can deny stopping and inject feedback.
  - [local_conversation.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py); [stuck_detector.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/stuck_detector.py); [response_dispatch.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/agent/response_dispatch.py)
- **LangGraph:** `DEFAULT_RECURSION_LIMIT` is read from env `LANGGRAPH_DEFAULT_RECURSION_LIMIT`, default `"10007"` (supersteps); exceeding it raises `GraphRecursionError`. `create_agent` additionally ships `ModelCallLimitMiddleware` and `ToolCallLimitMiddleware`. — [_config.py](https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/langgraph/_internal/_config.py); [middleware dir](https://github.com/langchain-ai/langchain/tree/master/libs/langchain_v1/langchain/agents/middleware)
- **Pydantic AI:**
  - `UsageLimits.request_limit = 50` by default, plus optional `tool_calls_limit` and `total_tokens_limit` (checked *before* the next request); exceeding them raises `UsageLimitExceeded`. It warns at 80% of the default limit.
  - `end_strategy ∈ {'early','graceful','exhaustive'}` controls what happens to other tool calls when an output tool fires. The default changed from `'early'` to `'graceful'` in v2.
  - Output retries are bounded (`OutputRetriesExceeded`).
  - [usage.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/usage.py); [_agent_graph.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_agent_graph.py)
- **Vercel AI SDK:**
  - `generateText` defaults to `stopWhen = isStepCount(1)`. `ToolLoopAgent` defaults to `isStepCount(20)` and logs a warning when that default stops the loop. WorkflowAgent uses a default step limit of 20 in generate mode.
  - A step finishing with `length` or `content-filter` does not promote queued steering messages.
  - [generate-text.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/generate-text.ts); [default-stop-condition.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/agent/default-stop-condition.ts); [workflow-agent.ts](https://github.com/vercel/ai/blob/main/packages/workflow/src/workflow-agent.ts)
- **Mastra:**
  - The continuation predicate combines `isContinued` (the LLM wants to continue), `maxSteps` (retry steps excluded from the count), `stopWhen`, `isTaskComplete` scorers and a goal step.
  - The durable agent defaults to `MAX_STEPS: 5`.
  - [loop-builder.ts](https://github.com/mastra-ai/mastra/blob/main/packages/core/src/loop/loop-builder.ts); [durable/constants.ts](https://github.com/mastra-ai/mastra/blob/main/packages/core/src/agent/durable/constants.ts)
- **smolagents:** `max_steps = 20` by default. On the cap, `_handle_max_steps_reached` makes one extra LLM call (`provide_final_answer`) to synthesize an answer and records `AgentMaxStepsError`. `final_answer_checks` validate the answer, and a failure raises `AgentError`, which is logged and iterated. — [agents.py](https://github.com/huggingface/smolagents/blob/main/src/smolagents/agents.py)
- **goose:** the `MaxTurnsOperation` yields "I've reached the maximum number of actions I can do without user input. Would you like me to continue?". `EmptyResponseOperation` retries an empty model response up to `MAX_RETRIES = 3`. — [max_turns.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/max_turns.rs); [empty_response.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/empty_response.rs)

### Inferences
- Two good patterns for "soft" limits:
  - **Graceful wrap-up:** Gemini's 60-second `complete_task` grace turn and smolagents' forced final answer.
  - **Ask to continue:** goose's MaxTurns message.

  Both beat hard exceptions for user-facing agents. vian should return a typed terminal reason (Claude SDK `terminal_reason`, Gemini `AgentTerminateMode`) rather than throw.
- Defaults disagree by two orders of magnitude, which suggests per-deployment configuration plus loop/stuck detection (Gemini, OpenHands) matters more than any single cap.

### Gaps
- Codex's default `auto_compact_limit` and its `TurnWork` budget-policy defaults were not traced.
- Mastra's non-durable `maxSteps` default was not confirmed from source.

## 3. Tool-call dispatch: parallel vs sequential, ordering, errors, timeouts, cancellation

### Takeaway
The consensus model is: execute concurrently by default, but make state-mutating tools exclusive barriers, and return results in the model's emission order. Implementations:
- **Codex:** `RwLock` read for parallel-safe tools, write for others.
- **Claude Code:** `readOnlyHint` → concurrent.
- **Gemini:** contiguous parallelizable batches; edit tools are serial.
- **Pydantic AI:** `sequential=True` barriers.
- **Mastra:** approval or suspend forces sequential.

In all of them, errors become model-visible tool results, not exceptions.

### Cited Findings
- **Claude Agent SDK:** "Read-only tools (like `Read`, `Glob`, `Grep`, and MCP tools marked as read-only) can run concurrently. Tools that modify state (like `Edit`, `Write`, and `Bash`) run sequentially." Custom tools default to sequential unless `readOnlyHint` is set. A denied tool returns "a rejection message as the tool result". — [Agent SDK agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Claude Code (UNOFFICIAL):** `partitionToolCalls` batches by `isConcurrencySafe`, with `MAX_CONCURRENT_TOOLS = 10`. A `StreamingToolExecutor` starts tools while the model is still streaming, behind a `streamingToolExecution` gate. Tool errors are returned with `is_error: true`. — [claude-code-internals](https://claude-code-internals.pages.dev/internals/agent-loop); [harrisonsec](https://dev.to/harrisonsec/claude-code-deep-dive-part-2-the-1421-line-while-loop-that-runs-everything-121)
- **Codex:**
  - Tool futures are dispatched *as each output item completes in the stream* into a `FuturesOrdered`, so execution overlaps sampling and results stay ordered.
  - In `tools/parallel.rs`, `supports_parallel` tools take `lock.read()` and others take `lock.write()` on a shared `RwLock<()>`. Exclusive tools therefore serialize against everything.
  - Admission re-checks budget exhaustion after waiting for the lock.
  - `FunctionCallError::Fatal` aborts the turn; other errors are recorded as outputs, and `needs_follow_up = true`.
  - [turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs); [parallel.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/parallel.rs); [stream_events_utils.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/stream_events_utils.rs); [router.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/router.rs)
- **Gemini CLI scheduler** (`packages/core/src/scheduler/scheduler.ts`):
  - If the next queued call `isParallelizable`, it batches all *contiguous* parallelizable calls. It validates them with `Promise.all` (policy plus confirmation), then executes them with `Promise.all` only when all active calls are Scheduled or terminal.
  - `isParallelizable` returns false for edit tools and `update_topic`. The model can force ordering with a `wait_for_previous: true` argument.
  - [scheduler.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/scheduler/scheduler.ts); [tool-utils.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/utils/tool-utils.ts)
- **OpenAI Agents SDK:**
  - Function tools run concurrently via `gather_with_cancel` (`run_internal/tool_planning.py`); `isolate_parallel_failures` defaults to true when there is more than one tool run.
  - Per-tool `timeout_seconds` with `timeout_behavior` `"error_as_result"` (default, model-visible string) or `"raise_exception"` (`ToolTimeoutError`).
  - `failure_error_function` formats errors for the model.
  - An unknown tool name produces a model-visible "tool not found" output.
  - [tool.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/tool.py); [tool_planning.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_internal/tool_planning.py)
- **OpenHands:**
  - `ParallelToolExecutor` uses a `ThreadPoolExecutor(max_workers=tool_concurrency_limit)`, default `tool_concurrency_limit = 1` (serial).
  - A malformed function call (`FunctionCallValidationError`) becomes a user `MessageEvent` with the error text.
  - A content-policy block becomes a "please continue, rephrasing" nudge.
  - Malformed-history errors trigger condensation recovery.
  - [parallel_executor.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/agent/parallel_executor.py); [agent.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/agent/agent.py); [base.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/agent/base.py)
- **LangChain/LangGraph:** each pending tool call becomes its own `Send("tools", [tool_call])` task, so calls run in parallel within one superstep, "in the order the model emitted them". Already-answered calls (for example HITL rejections) are filtered out. `ToolNode(handle_tool_errors=...)` converts exceptions to `ToolMessage`s. — [factory.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/factory.py); [tool_node.py](https://github.com/langchain-ai/langgraph/blob/main/libs/prebuilt/langgraph/prebuilt/tool_node.py)
- **Pydantic AI:**
  - `ParallelExecutionMode = Literal['parallel','sequential','parallel_ordered_events']`.
  - "A `sequential=True` tool is a barrier: tools emitted before it complete first, it runs alone, and tools emitted after it start only once it finishes."
  - "Retry-wins" invariant: if any function tool asks for a retry (`ModelRetry`), `final_result` is suppressed so the model addresses the retries.
  - [tool_manager.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/tool_manager.py); [_tool_execution.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_tool_execution.py)
- **Vercel AI SDK:** `toolCallConcurrency` (integer ≥ 1, or unlimited) uses `mapWithConcurrency`, which "preserv[es] result order" and starts no more queued items after an abort or rejection. Tool-call repair is available via `repairToolCall`. — [tool-call-concurrency.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/tool-call-concurrency.ts)
- **Mastra:** `foreach(toolCallStep, {concurrency})`, where concurrency is recomputed after the model emits calls. "Called tools with a suspend schema, or whose policy requires approval for this call, still force sequential execution." An `EagerToolExecutionCoordinator` can start tools during streaming. — [tool-call-concurrency.ts](https://github.com/mastra-ai/mastra/blob/main/packages/core/src/loop/workflows/agentic-execution/tool-call-concurrency.ts); [loop-builder.ts](https://github.com/mastra-ai/mastra/blob/main/packages/core/src/loop/loop-builder.ts)
- **goose:** on cancel, `interrupted_tool_responses` synthesizes error results ("Tool call was interrupted before completing") for every pending tool request, keeping tool_use/tool_result pairing valid. — [machine.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/machine.rs)

### Inferences
- A robust default for vian:
  - Per-tool `concurrency_safe`/`read_only` metadata (MCP `readOnlyHint`).
  - A readers–writer admission lock (Codex).
  - Emission-ordered results.
  - Per-tool timeouts that become model-visible errors.
  - Synthesized error results for any call cancelled mid-flight, so history never has an orphaned tool call. Gemini's comment on functionResponse adjacency and OpenHands' malformed-history recovery show that this is a real failure mode.
- Streaming tool dispatch (start tools before the response ends) is a latency win adopted by Codex, Claude Code (reported) and Mastra. It complicates cancellation, so it needs the Codex-style `select!` racing.

### Gaps
- The Codex per-tool `supports_parallel` defaults for the shell and apply_patch tools were not enumerated.
- Gemini scheduler per-tool timeout behavior was not traced.

## 4. Interrupts, steering, approvals, pause/resume

### Takeaway
Three mechanisms recur:
- **Cancellation tokens / abort signals** checked at well-defined boundaries.
- **A pending-input queue ("steering")** drained into history at the next step boundary.
- **Approvals as a first-class loop state.** The loop *returns* with a serializable interruption (Agents SDK `NextStepInterruption`/`RunState`, OpenHands `WAITING_FOR_CONFIRMATION`, LangGraph `interrupt()`, Vercel approval requests) rather than blocking a thread.

### Cited Findings
- **Codex:**
  - At the top of each `run_turn` iteration it drains `pending_input` ("a message the user submitted through the UI while the model was running").
  - Mid-stream, a steer can preempt sampling. The stream "Drain" interrupt is sent for Responses-lite, `needs_follow_up = true`, and a `SampleResult::InterruptedContinuation` is recorded.
  - Tool cancellation is honored at item boundaries (`interrupt_at_boundary && between_items` gives `TurnAborted`).
  - Interrupt hooks run on abort (`run_turn_interrupt_hooks`).
  - Approvals: `tools/approvals.rs` and `guardian/` (a reviewer sub-session for approvals).
  - [turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs); [hook_runtime.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/hook_runtime.rs)
- **Claude Agent SDK:**
  - `ClaudeSDKClient.interrupt()` sends an `interrupt` control request.
  - Messages streamed mid-loop are emitted as `UserMessage`. A message queued when a turn hits max-turns "stays queued" and starts a new turn.
  - Permission flow: `allowed_tools` → `disallowed_tools` → `permission_mode` (`default`, `acceptEdits`, `plan`, `dontAsk`, `auto` (model classifier), `bypassPermissions`) → `canUseTool` callback. With no callback in `default` mode, the call is denied.
  - `PreToolUse` hooks can reject calls, and the model sees the rejection.
  - [Agent SDK agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop); [types.py](https://github.com/anthropics/claude-agent-sdk-python/blob/main/src/claude_agent_sdk/types.py)
- **OpenAI Agents SDK:**
  - Tools declare `needs_approval` (bool or callable). Pending approvals produce `NextStepInterruption(interruptions=[ToolApprovalItem...])`, and the run returns.
  - The caller does `state.approve(item, always_approve=...)` or `state.reject(...)` on `RunState` and re-runs with the state. `RunState.to_json`/`from_json` allow durable pause/resume.
  - [turn_resolution.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_internal/turn_resolution.py); [run_state.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run_state.py)
- **OpenHands:**
  - In confirmation mode, the first `run()` creates actions but doesn't execute them; status becomes `WAITING_FOR_CONFIRMATION` and the loop breaks. The second `run()` executes the pending actions (implicit confirmation).
  - `pause()` is applied between steps.
  - Concurrent `send_message()` during FINISHED flips the status to IDLE, so "concurrent messages would [not] be lost".
  - An LLM security analyzer can predict risk per action.
  - [local_conversation.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py)
- **LangChain:** `HumanInTheLoopMiddleware` calls LangGraph `interrupt(hitl_request)` and receives `decisions` (approve, edit, reject or respond). Answered calls are filtered out before the tools node. Resume is via checkpoint plus `Command(resume=...)`. — [human_in_the_loop.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/human_in_the_loop.py); [langgraph types.py](https://github.com/langchain-ai/langgraph/blob/main/libs/langgraph/langgraph/types.py)
- **Pydantic AI:** `ApprovalRequired` / `CallDeferred` exceptions and `ApprovalRequiredToolset` end the run with `DeferredToolRequests`. The caller resumes with results. — [_deferred.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_deferred.py); [exceptions.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/exceptions.py)
- **Vercel AI SDK:** `experimental_steering` "adds user messages to the generation at the next step boundary". A steering interrupt can cancel a step, which "is made again as the same step". If not all client tool calls have outputs (approval pending), the loop stops with `waiting-for-tool-results`. — [generate-text.ts](https://github.com/vercel/ai/blob/main/packages/ai/src/generate-text/generate-text.ts)
- **Gemini CLI:**
  - Each validating call goes through `evaluateBeforeToolHook`, then `checkPolicy`, then `resolveConfirmation` over a `MessageBus` (`ToolConfirmationRequest`). Policies can be updated ("always allow").
  - An `AbortSignal` is threaded through.
  - The IDE context is not injected while a function call is pending, because the "functionResponse part ... [must] immediately follow a functionCall part".
  - [scheduler.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/scheduler/scheduler.ts); [client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts)
- **goose:** `SteerOperation` "adds queued user guidance when the agent is between model and tool turns". `ToolApprovalOperation` handles approval. On cancel, `finalize` repairs interrupted steps. — [steer.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/steer.rs); [machine.rs](https://github.com/block/goose/blob/main/crates/oi-kit-agent/src/machine.rs)
- **smolagents:** `agent.interrupt()` sets `interrupt_switch`, which is checked only at the top of each step. — [agents.py](https://github.com/huggingface/smolagents/blob/main/src/smolagents/agents.py)

### Inferences
- For vian, approvals should be modeled as "loop yields a serializable pending-decision state", not as a blocking callback. Serializability is what enables web UIs, durable workflows and multi-day approvals (Agents SDK `RunState`, LangGraph checkpoints, OpenHands event log).
- Steering requires a defined injection boundary: between model and tool turns, never between a tool_use and its tool_result. Codex and Vercel additionally support preempting an in-flight sample.

### Gaps
- The exact Claude Code steering semantics while tools run (queued vs injected) are documented only partially.

## 5. Context management inside the loop

### Takeaway
All mature harnesses compact *inside* the loop:
- **Codex:** a mid-turn check after each sampling (remote `/responses/compact` with encrypted compaction items).
- **Claude Code:** layered compaction before each call, with a `compact_boundary` event.
- **Gemini:** compress at 50% of the context window and keep 30%, plus tool-output masking beyond a 50k-token protection window.
- **OpenHands:** a rolling LLM-summarizing condenser plus condensation on context-exceeded errors.
- **LangChain:** `SummarizationMiddleware` with token or message triggers.

Prompt-cache preservation (append-only history, stable tool order) is a first-class design constraint.

### Cited Findings
- **Codex:**
  - After each sampling request, `run_turn` computes `context_window_token_status`. If `needs_follow_up && token_limit_reached` (or an async compaction candidate is ready), it runs `run_auto_compact(..., CompactionPhase::MidTurn)` and `continue`s.
  - Post-turn compaction runs when `model_post_turn_compact_threshold_percent` is reached.
  - Async background compaction is supported (`async_compaction::maybe_start/take_ready`).
  - Code comment: "as long as compaction works well in getting us way below the token limit, we shouldn't worry about being in an infinite loop".
  - [turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)
- **Codex (OpenAI blog):**
  - Uses `/responses/compact`, which returns replacement items including `type=compaction` with opaque `encrypted_content`, when `auto_compact_limit` is exceeded.
  - Cache breakers: changing tools, model, sandbox, approval mode or cwd mid-conversation. Codex appends new developer/user messages instead of editing earlier ones.
  - An MCP tool-ordering bug caused cache misses.
  - [OpenAI blog](https://openai.com/index/unrolling-the-codex-agent-loop)
- **Claude Agent SDK:** compacts when approaching the auto-compact window, emits `compact_boundary`, and supports a `PreCompact` hook. CLAUDE.md is re-injected every request, so persistent rules survive. MCP tool schemas are deferred via tool search. "A subagent returns only its final response". — [Agent SDK agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Claude Code (UNOFFICIAL):**
  - Layers in priority order: Snip Compact, then Micro Compact ("operates purely by tool_use_id"), then Context Collapse, then Auto Compact.
  - On a 413, it drains context collapse, then reactive compact (once per turn via `hasAttemptedReactiveCompact`).
  - [harrisonsec](https://dev.to/harrisonsec/claude-code-deep-dive-part-2-the-1421-line-while-loop-that-runs-everything-121)
- **Gemini CLI:**
  - `DEFAULT_COMPRESSION_TOKEN_THRESHOLD = 0.5` and `COMPRESSION_PRESERVE_THRESHOLD = 0.3` (`context/chatCompressionService.ts`).
  - `ToolOutputMaskingService` protects the newest `protectionThresholdTokens` (default 50,000) of tool output and masks older output.
  - A newer `contextManager.renderHistory` path ("cleaned or distilled") exists behind `getContextManagementConfig().enabled`.
  - [chatCompressionService.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/context/chatCompressionService.ts); [toolOutputMaskingService.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/context/toolOutputMaskingService.ts); [client.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/client.ts)
- **OpenHands:**
  - `LLMSummarizingCondenser(max_size=240, keep_first=2)` condenses when the view exceeds `max_size`, down to about `max_size // 2`.
  - `prepare_llm_messages` may return a `Condensation` event instead of messages, which is emitted before sampling.
  - `LLMContextWindowExceedError` emits a `CondensationRequest()`.
  - [llm_summarizing_condenser.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/context/condenser/llm_summarizing_condenser.py); [agent.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-sdk/openhands/sdk/agent/agent.py)
- **LangChain:** `SummarizationMiddleware(trigger=..., keep=("messages", N))`. Triggers support AND within a dict and OR across a list (for example `{"tokens": 4000, "messages": 10}`). `ContextEditingMiddleware` handles tool-result clearing. — [summarization.py](https://github.com/langchain-ai/langchain/blob/master/libs/langchain_v1/langchain/agents/middleware/summarization.py)
- **Pydantic AI:** in-loop compaction is part of the graph (`_AttemptCompaction`, `CompactionPart`, a `compact_history()` run). The changelog notes that rendering changes cause a one-time prompt-cache miss. — [_agent_graph.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_agent_graph.py); [changelog](https://github.com/pydantic/pydantic-ai/blob/main/docs/changelog.md)
- **goose:**
  - Separate operations handle compaction, `ToolPairCompaction` and `ContextRelevance`.
  - `large_response_handler.rs` writes tool text over `DEFAULT_LARGE_TEXT_THRESHOLD = 200_000` characters to a temporary file instead of the context.
  - [large_response_handler.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/large_response_handler.rs); [state_machine_builder.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/state_machine_builder.rs)

### Inferences
- A robust loop should do four things:
  - Measure tokens after every sample using provider-reported usage (Gemini feeds `promptTokenCount` back as "ground truth").
  - Apply cheap reductions first: tool-output masking or truncation, and spilling large outputs to files.
  - Summarize only when needed.
  - Never mutate the cached prefix except at compaction boundaries.

### Gaps
- The Codex default auto-compact thresholds and Claude Code's current auto-compact percentage were not extracted. The docs link to "default auto-compact thresholds", which was not fetched.

## 6. Streaming: partial output and events

### Takeaway
Every harness exposes the loop as an **async event stream** with a typed union of events: deltas, tool-call start and end, tool results, compaction, retries and terminal results. These come from an async generator (Claude SDK, Gemini, Agents SDK, smolagents, Pydantic AI), Rust channel events (Codex `EventMsg`), callbacks (OpenHands `on_event`/`on_token`), or a ReadableStream (Vercel, Mastra). The terminal event carries usage, cost and stop reason.

### Cited Findings
- **Claude Agent SDK:** message types are `SystemMessage` (`init`, `compact_boundary`, `informational`, `worker_shutting_down`), `AssistantMessage` (one per content block), `UserMessage` (tool results), `StreamEvent` (raw API deltas when `include_partial_messages`), and `ResultMessage` (final result, usage, cost, `session_id`, `num_turns`). — [Agent SDK agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Gemini CLI:** `GeminiEventType` = Content, ToolCallRequest, ToolCallResponse, ToolCallConfirmation, UserCancelled, Error, ChatCompressed, Thought, MaxSessionTurns, Finished, LoopDetected, Citation, Retry, ContextWindowWillOverflow, InvalidStream, ModelInfo, AgentExecutionStopped, AgentExecutionBlocked. — [turn.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/core/turn.ts)
- **OpenAI Agents SDK:** `run_streamed` yields `RawResponsesStreamEvent` (model deltas), `RunItemStreamEvent` (semantic items such as tool calls and outputs) and `AgentUpdatedStreamEvent` (handoff). — [stream_events.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/stream_events.py)
- **Codex:**
  - Streams Responses API events (over WebSocket or HTTP).
  - Assistant text is parsed incrementally (`AssistantMessageStreamParsers`, plan-mode stream state).
  - Events go to the client via `sess.send_event(EventMsg::...)`.
  - A turn-scoped `ModelClientSession` "caches WebSocket + sticky routing state" across retries within a turn.
  - [turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)
- **Pydantic AI:** `CallToolsNode.stream()` yields `AgentStreamEvent`s. If a consumer stops early, the node "run[s] the stream to completion", so a step is never left half-applied. — [_agent_graph.py](https://github.com/pydantic/pydantic-ai/blob/main/pydantic_ai_slim/pydantic_ai/_agent_graph.py)
- **smolagents:** `_run_stream` yields `ChatMessageStreamDelta`, `ActionStep`, `PlanningStep` and `FinalAnswerStep`. — [agents.py](https://github.com/huggingface/smolagents/blob/main/src/smolagents/agents.py)
- **Vercel WorkflowAgent:** streams through a workflow `getWritable()` so UI streams survive durable step boundaries. — [workflow-agent.ts](https://github.com/vercel/ai/blob/main/packages/workflow/src/workflow-agent.ts)

### Inferences
- vian should define one canonical event schema: delta, item started/completed, tool lifecycle, approval-needed, compaction, retry, terminal. Every model backend, including non-LLM decision models that emit no text deltas, should map into it. Pydantic AI's "drain to completion on early consumer exit" rule is a good invariant.

### Gaps
- None material.

## 7. Sub-agents: spawning nested loops and returning results

### Takeaway
There are two dominant patterns:
- **Agent-as-tool:** a nested loop runs to completion and returns only its final answer as the tool result. Used by Claude Code's `Agent` tool, Agents SDK `as_tool`, Gemini `LocalAgentExecutor` with `complete_task`, OpenHands `task` tool, smolagents managed agents, and Mastra delegation.
- **Handoff:** control transfers to another agent in the same loop (Agents SDK `NextStepHandoff`).

Codex has gone further, to a multi-agent toolset (spawn, send_message, wait and others) with asynchronous agents and a message board.

### Cited Findings
- **Claude Agent SDK:** "A subagent returns only its final response, so your main agent's context grows by a summary". There are `SubagentStart`/`SubagentStop` hooks and per-subagent `effort`/`tools` via `AgentDefinition`. The budget cap includes subagent spend. — [Agent SDK agent loop](https://code.claude.com/docs/en/agent-sdk/agent-loop)
- **Codex:**
  - Multi-agent tools in `tools/handlers/multi_agents_spec.rs`: `spawn_agent`, `send_input`, `send_message`, `followup_task`, `resume_agent`, `wait_agent`, `list_agents`, `close_agent`, `stop_agent`, `interrupt_agent` (namespace `multi_agent_v1`, plus a v2 handler set).
  - The workspace also contains `agent-message-board-*` and `message-board` crates.
  - Mailbox delivery can preempt sampling (`mailbox_preempted`, `should_preempt_sampling_for_mail`).
  - [multi_agents_spec.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/tools/handlers/multi_agents_spec.rs); [turn.rs](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/turn.rs)
- **OpenAI Agents SDK:** `Agent.as_tool(...)` (`agent.py` line ~671) wraps a nested `Runner` run. Handoffs are tools that produce `NextStepHandoff`, which switches `current_agent` inside the same `while True` loop. — [agent.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/agent.py); [run.py](https://github.com/openai/openai-agents-python/blob/main/src/agents/run.py)
- **Gemini CLI:** `agent-tool.ts` and `local-invocation.ts` run `LocalAgentExecutor`, which returns `OutputObject {result, terminate_reason, turn_count, duration_ms}`. Remote subagents go over A2A (`a2a-client-manager.ts`, `remote-invocation.ts`). Agent-kind tools are scheduled specially in the scheduler. — [agents/](https://github.com/google-gemini/gemini-cli/tree/main/packages/core/src/agents); [scheduler.ts](https://github.com/google-gemini/gemini-cli/blob/main/packages/core/src/scheduler/scheduler.ts)
- **OpenHands:** the `openhands-tools/task` package: "Launch and run a (blocking) sub-agent task" (`TaskToolSet`). There are also `delegate` and `child_conversation` tools. — [task/__init__.py](https://github.com/OpenHands/software-agent-sdk/blob/main/openhands-tools/openhands/tools/task/__init__.py)
- **Mastra:** sub-agent delegation caps the delegated `maxSteps` at the sub-agent's `defaultOptions.maxSteps` ("Delegation maxSteps exceeds sub-agent default, capping"). — [agent.ts](https://github.com/mastra-ai/mastra/blob/main/packages/core/src/agent/agent.ts)
- **goose:** `SubagentOperation` has `with_max_concurrency(...)`. Subagents get recipe-defined `max_turns`. — [state_machine_builder.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/state_machine_builder.rs); [subagent_handler.rs](https://github.com/block/goose/blob/main/crates/goose/src/agents/subagent_handler.rs)
- **smolagents:** `CodeAgent` supports `managed_agents`, exposed to the model as callable tools (configured in `agents.py`). — [agents.py](https://github.com/huggingface/smolagents/blob/main/src/smolagents/agents.py)

### Inferences
- For vian, a sub-agent should be the same loop type, instantiated with its own limits, tools and budget (budget shared with or charged to the parent). It should return a typed `{result, terminate_reason, usage}` (Gemini's `OutputObject` is a good template). An explicit completion tool (`complete_task`) makes the end condition unambiguous for nested agents, and a grace turn handles limits.
- Asynchronous sub-agents (Codex spawn, wait and message board; Claude Code background subagents) need the parent loop to accept mailbox input at step boundaries. This is the same mechanism as user steering, so vian should implement one "pending input" queue for both.

### Gaps
- Did not read the Claude Code `Agent` tool internals (closed source) or the Codex v2 multi-agent runtime in depth.
- Did not verify the smolagents managed-agent call path line by line.
