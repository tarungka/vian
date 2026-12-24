# Agent loop patterns, and a generic loop that covers LLM and non-LLM AI (state as of December 2026)

Scope: a catalogue of agent loop architectures (LLM and classical), what each solves, how it is built, evidence, costs and failure modes, which production systems use it, and how one generic loop abstraction could cover them all for the vian harness. Research done 2026-12-21. Every source is dated; anything from before 2025 is marked **[older]**. Numbers I could not re-check against the primary source this session are labelled as such.

---

## Q1. LLM agent loop patterns: what each one is and solves, and which ones survived into 2025-2026 production

### Takeaway
The production loop in 2026 is almost always a **hand-rolled ReAct-style loop**: call the model, run its tool calls, add the results, repeat until it stops calling tools or hits a budget. Other patterns are layered on top as overlays: plan mode, a verify/repair step, coordinator-worker subagents, and an outer "Ralph"/goal loop. Patterns built on heavy, separate machinery have largely stayed in research or niche use. That includes ToT/LATS tree search, ReWOO and LLMCompiler planners, and intrinsic self-reflection. They failed on cost and complexity, and because native parallel tool calling and stronger models absorbed most of their benefit.

### Catalogue (one entry per pattern)

**1. ReAct (reason + act, interleaved)** **[older: Yao et al., Oct 2022, ICLR 2023]** ([arXiv 2210.03629](https://arxiv.org/abs/2210.03629))
- *What it is:* the loop alternates a reasoning trace with a concrete action, and each observation feeds the next step ([Data Science Dojo, 2026](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/)).
- *Structure:* `while not done: msg = LLM(history); if msg.tool_calls: history += exec(tool_calls) else: done`.
- *Production status (2026):* universal. A source-code study of 11 coding harnesses found "all eleven systems implement variations of the ReAct pattern", and 9 of the 11 use the plain iterative action-observation cycle ([Barbaste et al., "Harness Engineering", arXiv 2609.00006, Jul 2026](https://arxiv.org/html/2609.00006)). Practitioner guides call it "the foundation of most 2026 production agents at the leaves" ([DEV Community, 2026](https://dev.to/gabrielanhaia/react-plan-and-execute-or-reflection-the-three-agent-patterns-every-engineer-needs-in-2026-355p)) (practitioner blog, lower weight).
- *Failure modes:* it can get stuck retrying the same failed action ([arXiv 2509.08646, 2025](https://arxiv.org/pdf/2509.08646)). It also has runaway loops, context growth and compounding errors. Anthropic warns of "higher costs, and the potential for compounding errors" ([Anthropic, Building effective agents, 19 Dec 2024](https://www.anthropic.com/engineering/building-effective-agents)).

**2. Plan-and-Execute / Plan-and-Solve (with re-planner)** **[older: Plan-and-Solve, Wang et al., May 2023]** ([arXiv 2305.04091](https://arxiv.org/abs/2305.04091))
- *What it is:* a planner writes the whole task breakdown up front, an executor runs each step, and a re-planner adjusts when execution diverges. "Plan-and-Execute commits to a plan. ReAct recalibrates at every step." ([DEV Community, 2026](https://dev.to/gabrielanhaia/react-plan-and-execute-or-reflection-the-three-agent-patterns-every-engineer-needs-in-2026-355p))
- *Problem solved:* long-horizon coherence, fewer expensive model calls per step, and plans a human can review. On error recovery: "A P-t-E agent equipped with a re-planning loop can approach error recovery more strategically" than a ReAct agent ([arXiv 2509.08646, 2025](https://arxiv.org/pdf/2509.08646)). That paper also presents plan-then-execute as a security pattern, because a fixed plan limits how much injected tool output can hijack control flow.
- *Production status:* survives as **"plan mode"**. Plan modes in all four provider-native coding harnesses are "plan-execute grafted onto ReAct" ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). It is not a separate runtime.

**3. ReWOO (Reasoning WithOut Observation)** **[older: Xu et al., May 2023]**
- *What it is:* it "detaches the reasoning process from external observations". The plan, with variable placeholders, is written once, workers fill it in, and a solver composes the answer. The problem it targets is that interleaved systems re-send the prompt on every tool call, causing "redundant prompt tokens" ([arXiv 2305.18323](https://arxiv.org/abs/2305.18323)).
- *Evidence:* 5x token efficiency and +4% accuracy on HotpotQA, and it holds up under tool failure ([arXiv 2305.18323](https://arxiv.org/abs/2305.18323)).
- *Status:* faded as a named runtime. Its idea (plan the tool DAG once, then execute) lives on in plan modes and parallel tool calls. Prompt caching has also reduced the cost of re-sending prompts (inference, not sourced).

**4. LLMCompiler (parallel function calling)** **[older: Kim et al., Dec 2023, ICML 2024]**
- *What it is:* a planner emits a DAG of function calls, a Task Fetching Unit dispatches them, and an executor runs independent calls in parallel ([arXiv 2312.04511](https://arxiv.org/abs/2312.04511)).
- *Evidence:* compared with ReAct, up to 3.7x lower latency, 6.7x lower cost and about 9% better accuracy ([arXiv 2312.04511](https://arxiv.org/abs/2312.04511)).
- *Status:* the idea was absorbed into model APIs and harnesses as native parallel tool calls. Claude Code splits tools by concurrency safety and runs read-only tools in parallel. OpenHands runs each response's tool calls as a batch under a resource-lock manager. Gemini CLI forces edit tools to run sequentially (since v0.45) and has a `wait_for_previous` flag ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).

**5. Reflexion, Self-Refine, and generate-test-repair** **[older: Reflexion, Shinn et al., Mar 2023, NeurIPS 2023 ([arXiv 2303.11366](https://arxiv.org/abs/2303.11366)); Self-Refine, Madaan et al., Mar 2023 ([arXiv 2303.17651](https://arxiv.org/abs/2303.17651))]**
- *What it is:* Reflexion is ReAct plus self-critique stored in memory and fed into later attempts ([Data Science Dojo, 2026](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/)). Self-Refine has the model generate, critique and revise its own output.
- *Key evidence against intrinsic (self-only) reflection:* "LLMs struggle to self-correct their reasoning without external feedback, and at times, their performance even degrades after self-correction" ([Huang et al., ICLR 2024, arXiv 2310.01798](https://arxiv.org/abs/2310.01798)) **[older]**. Another paper observes that plain chain-of-thought often beats ToT and Reflexion ([arXiv 2504.12951](https://arxiv.org/pdf/2504.12951v1)).
- *What survived:* reflection **grounded in external signals**. Aider's `run_one()` applies edits, runs lint and tests, and re-invokes the LLM with the failures, up to 3 reflections by default. Aider is the only one of the 11 studied systems whose main loop has this shape. Hermes moves reflection into the stop condition: its verify-on-stop guard "turns a text-only answer into a continuation if code changed without fresh verification" ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). Anthropic's Agent SDK loop is "gather context -> take action -> verify work -> repeat". Its verification options are rules or lint first, then visual feedback, then LLM-as-judge, which it notes is "not very robust" and adds latency ([Anthropic, 29 Sep 2025](https://claude.com/blog/building-agents-with-the-claude-agent-sdk)).

**6. Evaluator-optimizer** ([Anthropic, Dec 2024](https://www.anthropic.com/engineering/building-effective-agents) **[older]**; [LangGraph docs](https://docs.langchain.com/oss/python/langgraph/workflows-agents))
- *What it is:* one LLM generates, another evaluates and gives feedback, in a loop until the result is accepted.
- *When:* "when evaluation criteria are clear and iterative refinement adds measurable value", for example literary translation, or multi-round search where the evaluator decides whether more searching is needed ([Anthropic](https://www.anthropic.com/engineering/building-effective-agents)).
- *Generic form:* proposer plus verifier. The verifier can be an LLM, tests, a rules engine or a human (see Q3).

**7. Routing** ([Anthropic](https://www.anthropic.com/engineering/building-effective-agents) **[older]**)
- *What it is:* classify the input, then send it to a specialized follow-up. Use it "when distinct input categories are better handled separately" and can be classified accurately "by an LLM or a more traditional classification model/algorithm". An example is sending easy questions to a small model and hard ones to a capable one ([Anthropic](https://www.anthropic.com/engineering/building-effective-agents)).
- *Status:* in wide use. The router is a natural slot for a non-LLM decision model (relevant to vian).

**8. Parallelization: sectioning and voting** ([Anthropic](https://www.anthropic.com/engineering/building-effective-agents) **[older]**)
- *Sectioning* splits independent subtasks across parallel calls. *Voting* runs the same task several times. Examples are guardrails run by a separate model instance and multi-prompt vulnerability review.

**9. Orchestrator-workers / coordinator-worker / supervisor** ([Anthropic](https://www.anthropic.com/engineering/building-effective-agents) **[older]**)
- *What it is:* a central LLM breaks the task down, delegates to workers and synthesizes the results. Unlike parallelization, the subtasks "aren't pre-defined, but determined by the orchestrator based on the specific input."
- *Evidence:* Anthropic's Research system (Opus 4 lead with Sonnet 4 subagents) beat single-agent Opus 4 by **90.2%** on an internal eval. Token usage alone explained about 80% of BrowseComp variance. Agents use about **4x** the tokens of chat, and multi-agent systems about **15x**. Parallel subagents cut research time by up to 90% ([Anthropic, 13 Jun 2025](https://www.anthropic.com/engineering/multi-agent-research-system)).
- *When it is NOT a fit:* when agents must share the same context or depend heavily on each other, for "most coding tasks", for low-value tasks, and for real-time coordination ([Anthropic, Jun 2025](https://www.anthropic.com/engineering/multi-agent-research-system)). Cognition (12 Jun 2025) argues that "running multiple agents in collaboration only results in fragile systems", because "actions carry implicit decisions" and context cannot be shared well enough. It recommends a single-threaded linear agent plus context compression ([Cognition, Jun 2025](https://cognition.com/blog/dont-build-multi-agents)).
- *Observed failure modes:* spawning too many subagents for simple queries, endless searching, subagents distracting each other, vague delegation that duplicates work, and small errors compounding ([Anthropic, Jun 2025](https://www.anthropic.com/engineering/multi-agent-research-system)).
- *Production:* Claude Code's coordinator spawns subagents through AgentTool with forked context, and workers report back as task-notification XML. Codex's `spawn_agent()` gives each subagent its own thread and typed mailbox, with `SpawnAgentForkMode` set to `FullHistory` or `LastNTurns(N)`. Hermes gates nested delegation with a spawn-depth setting and has a Kanban mode (planner root, workers, verifier) over a SQLite blackboard ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). OpenAI names two variants: the **manager pattern**, where specialist agents are called as tools and the manager keeps the final answer, and the **decentralized pattern**, where a "handoff" is a one-way transfer of control together with the conversation state ([OpenAI, A practical guide to building agents, PDF dated 2025-04-07](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)).

**10. Tree of Thoughts / LATS (search over reasoning or actions)** **[older: ToT, Yao et al., May 2023 ([arXiv 2305.10601](https://arxiv.org/abs/2305.10601)); LATS, Zhou et al., Oct 2023 ([arXiv 2310.04406](https://arxiv.org/abs/2310.04406))]**
- *What it is:* branch into candidate thoughts or actions, score them with a value function (LLM-scored or environment-scored), and search with BFS/DFS (ToT) or Monte Carlo tree search (LATS).
- *Evidence (secondary, not re-verified):* Game of 24 rose from 4% to 74% with ToT, and LATS reached 92.7% pass@1 on HumanEval ([tutorial summary](https://learn-traeai.pages.dev/t/ai-engineering/phases/14-agent-engineering/04-tree-of-thoughts-lats)).
- *Costs:* "generating and evaluating multiple reasoning paths" needs many model queries, which becomes expensive as models grow ([arXiv 2601.03606, Jan 2026](https://arxiv.org/html/2601.03606v1)). ToT is worst on tasks where chain-of-thought already works ([FutureAGI, 2026](https://futureagi.com/blog/what-is-tree-of-thoughts-prompting-2026/)) (vendor blog).
- *Status:* niche. "Most production agents don't run LATS". Tree search shows up mainly in coding agents that use tests as the value function, in deep-research agents and in some planning-heavy flows ([tutorial](https://learn-traeai.pages.dev/t/ai-engineering/phases/14-agent-engineering/04-tree-of-thoughts-lats)) (secondary). Reasoning models have largely moved this kind of search inside the model (inference; no source found).

**11. CodeAct (code as action)** **[older: Wang et al., Feb 2024]** ([arXiv 2402.01030](https://arxiv.org/abs/2402.01030))
- *What it is:* the agent emits executable Python as its action instead of JSON tool calls, so one action can contain loops, variables and several tool calls.
- *Evidence:* smolagents reports that code actions use "30% fewer steps (thus 30% fewer LLM calls)" (the library's own claim) ([smolagents repo](https://github.com/huggingface/smolagents)).
- *Costs:* code execution needs a sandbox (E2B, Modal, Docker, Pyodide/Deno, Blaxel) ([smolagents on PyPI](https://pypi.org/project/smolagents/)). Parsing code out of markdown is error-prone, so Hugging Face (May 2025) proposed wrapping code inside structured JSON ([HF blog](https://huggingface.co/blog/structured-codeagent)).
- *Status:* survives in smolagents and, implicitly, in every coding harness whose main tool is bash. Mini-SWE-Agent is "a linear while over one bash tool" and scores in the same range as far more elaborate loops ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).

**12. State-machine / graph agents (LangGraph style)**
- *What it is:* the loop is an explicit graph of nodes (LLM call, tool, check, human) with conditional edges, plus checkpointed state. LangGraph's docs present all of Anthropic's workflows and the agent loop (model node and tool node in a cycle) as graphs, and list persistence as a benefit ([LangGraph docs, 2026](https://docs.langchain.com/oss/python/langgraph/workflows-agents)).
- *Production reality:* among coding harnesses, "no agent runtime imports a general-purpose agentic framework". The field runs on "hand-rolled async loops". Production loops are still state machines in practice, for example Codex's Tokio async state machine and OpenHands' event-sourced engine ([arXiv 2609.00006](https://arxiv.org/abs/2609.00006)). Anthropic warns that frameworks "create extra layers of abstraction that can obscure the underlying prompts and responses" ([Anthropic, Dec 2024](https://www.anthropic.com/engineering/building-effective-agents)).

**13. "Ralph" loop (outer loop with a fresh context each pass)** (July 2025)
- *What it is:* `while :; do cat PROMPT.md | claude-code ; done`. Each pass does one item with a fresh context window, and state persists only in files (specs, plan, git). "Backpressure" from tests, type systems and static analysers rejects bad output ([Huntley, 14 Jul 2025](https://ghuntley.com/ralph/)).
- *Failure modes (author's own list):* duplicate implementations because code search is non-deterministic, placeholder code, drift from bad specs, a codebase that no longer compiles and needs `git reset --hard`, context overflow from mass compile errors, and a poor fit for existing codebases. The author expects about 90% completion and sees it as best for greenfield work ([Huntley](https://ghuntley.com/ralph/)).
- *Productization:* Anthropic shipped an official plugin in December 2025 that formalizes the loop with Stop Hooks. Huntley argues the plugin misses parts of the original approach (reported in a search summary of [VentureBeat](https://venturebeat.com/ai/how-ralph-wiggum-went-from-the-simpsons-to-the-biggest-name-in-ai-right-now/) and [The Register, 27 Jan 2026](https://www.theregister.com/2026/01/27/ralph_wiggum_claude_loops/)). Native persistent loops followed: Claude Code `/goal` (v2.1.139, 12 May 2026) and Codex CLI `/goal` (v0.128.0) ([Data Science Dojo, 2026](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/)). These version numbers are secondary and not verified against changelogs. ThoughtWorks lists the technique on its Technology Radar ([ThoughtWorks](https://www.thoughtworks.com/en-us/radar/techniques/ralph-loop)).
- *"Loop engineering" (June 2026):* Steinberger's dictum is "design loops that prompt your agents". Osmani frames the practice as triggers, topology, verifiers and stop rules. The harness paper treats it as an **outer loop composing the inner action-observation cycle** ([arXiv 2609.00006](https://arxiv.org/html/2609.00006); [Data Science Dojo](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/)).

**14. Inner/outer dual loop (Magentic-One)**: an outer loop resets strategy when the inner execution loop stalls ([Data Science Dojo](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/), secondary; Magentic-One is a Microsoft 2024 system **[older]**).

**15. Recursive / self-spawning agents (AutoGPT lineage)**: AutoGPT was released 30 Mar 2023. It was "expensive and unreliable, often getting stuck in loops" and stayed a technical experiment ([Data Science Dojo](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/)) **[older]**. Recursion survives only in **bounded** form: depth-gated spawning (Hermes spawn-depth) and forked subagent contexts (Claude Code, Codex) ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).

### Cited findings on loop mechanics in production (from the 11-harness study, Jul 2026)
- **Termination** ranges from `end_turn` in most systems, to turn caps (Gemini CLI defaults to 100), to no cap at all (Pi, OpenCode). Hermes has a 90-iteration budget plus a final grace call and **eleven exit reasons** ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- **Stuck/loop detection:** Gemini CLI aborts after 5 identical tool calls or 10 identical content chunks, and after 30 turns runs an LLM self-check at an adaptive interval. OpenHands' StuckDetector covers 5 scenarios and is on by default. OpenCode raises a `doom_loop` permission prompt after 3 identical calls. Hermes warns after 2 identical failures and halts after 8, though the hard stop ships disabled. Mini-SWE-Agent v2.4 added a wall-clock limit and a cap on consecutive malformed responses: "the corpus's minimal system has acquired a minimal stuck detector." Claude Code's stuck detection is manual only, and Codex has none ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- **Turn policies as middleware:** Mistral Vibe has six turn policies: turn, price, token, auto-compact, context warning and read-only ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- **Steering:** Pi's `steer()` queue injects input mid-run, and `followUp()` drains only when the agent would otherwise stop ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- **Durability:** OpenCode uses the message log as its work queue, so it resumes after restarts. OpenHands is event-sourced ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)). Anthropic's Research system executes durably and resumes from where the agent was after errors, combining retries and checkpoints with telling the agent when a tool is failing ([Anthropic, Jun 2025](https://www.anthropic.com/engineering/multi-agent-research-system)).
- **Retry:** Pi uses a ~40-pattern allowlist of transient errors plus one compact-and-retry on context overflow. OpenCode uses exponential backoff that respects retry-after ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- **Compaction** has converged across systems. Claude Code keeps a 13k-token buffer and restores up to 5 files. Gemini CLI triggers at 50% and keeps the newest 30%. Hermes rotates to a child session instead of rewriting the transcript ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- **"Loop sophistication does not predict benchmark performance"**: Mini-SWE-Agent's minimal loop scores in the same range as OpenHands ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- OpenAI: "Every orchestration approach needs the concept of a 'run', typically implemented as a loop that lets agents operate until an exit condition is reached. Common exit conditions include tool calls, a certain structured output, errors, or reaching a maximum number of turns." ([OpenAI guide, 2025](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf))

### Inferences
- **Survived:** ReAct as the core; routing; orchestrator-workers, bounded and mainly for breadth-first research; verification against external signals (tests, lint, rules); plan mode as an overlay; outer goal/Ralph loops with fresh context; code-as-action through bash or sandboxes.
- **Faded or absorbed:** ReWOO and LLMCompiler as standalone runtimes (absorbed by native parallel tool calls and plan modes); intrinsic Reflexion and self-refine without external feedback (undermined by Huang et al.); ToT and LATS in general production (cost; reasoning models do search internally); unbounded AutoGPT-style recursion.
- The common reason things faded: separate machinery added cost and complexity, and stronger models plus API features (parallel tools, extended thinking, caching) got most of the benefit inside the simple loop.
- "Thinking" belongs inside the policy step (extended reasoning or a planner call) rather than as a separate loop shape. In practice, reflection is a *verifier* hook on the loop.

### Gaps
- I did not re-verify the primary-paper numbers for ToT, LATS and CodeAct this session. They are cited through secondary sources.
- I found no adoption survey quantifying how many production systems outside coding use plan-execute or tree search. The 11-harness study covers coding agents only.
- I did not verify the Claude Code `/goal` and Codex `/goal` version numbers against official changelogs.
- I could not read the harness paper's 18 recommendations and its 90-line minimum-viable-harness scaffold (text past offset 200k not read).

---

## Q2. Non-LLM and classical loops, and one generic loop abstraction that covers them and LLM loops

### Takeaway
Every classical loop has the same core: **observe, decide (a policy of any kind), act on an environment, collect feedback, check termination**. Gymnasium's `reset/step -> (obs, reward, terminated, truncated, info)` is the most mature, widely adopted contract for this. Its split between *terminated* (the task itself ended) and *truncated* (an external limit ended it) maps directly onto LLM loops (`end_turn` versus max-turns or budget). PettingZoo's AEC API adds multi-agent turn-taking. A vian loop can adopt this contract with a pluggable "decider" (LLM, RL policy, rules engine, planner, decision model).

### Cited findings
- **RL agent-environment loop (Gymnasium):** `step(action) -> (observation, reward, terminated, truncated, info)` and `reset(seed, options) -> (observation, info)`. `terminated` means the MDP reached a terminal state. `truncated` means "a condition outside the MDP" ended the episode, such as a time limit. `done` was removed in Gym v0.26. `reset()` must follow either flag, and each call must return fresh objects, not mutated buffers ([Gymnasium Env API](https://gymnasium.farama.org/api/env/)).
- **Multi-agent (PettingZoo AEC):** `for agent in env.agent_iter(): obs, reward, termination, truncation, info = env.last(); env.step(action)`. Agents act one at a time, `terminations` and `truncations` are per-agent dicts, and dead agents are stepped with `None`. The Parallel API (all agents act at once) can cause race conditions, which AEC avoids ([PettingZoo AEC](https://pettingzoo.farama.org/api/aec/)).
- **Production rules engines (match-resolve-act / recognize-act):** match rule conditions against working memory (Rete algorithm, Forgy 1974, OPS5), form a **conflict set**, choose a rule with a conflict-resolution strategy (order, priority, recency, specificity), then fire it. The loop stops on user interrupt, a cycle limit, an explicit "halt" action, or when no rule matches ([Wikipedia: Production system](https://en.wikipedia.org/wiki/Production_system_(computer_science))) **[older, classical]**.
- **BDI agents:** the idealized interpreter loops: generate options from the event queue, deliberate, update intentions, execute, collect new external events, then drop unsuccessful and impossible attitudes. Implementations include PRS/OpenPRS, AgentSpeak/Jason and JACK. *Commitment* (Bratman) separates intentions from desires. The architecture has "no lookahead or forward planning" by design ([Wikipedia: BDI](https://en.wikipedia.org/wiki/Belief%E2%80%93desire%E2%80%93intention_software_model)) **[older, classical]**. Integrating ML/LLMs into BDI is active research: one review of 98 papers found 31 of the 38 with public code were LLM-based ([Moonlight review](https://www.themoonlight.io/review/integrating-machine-learning-into-belief-desire-intention-agents-current-advances-and-open-challenges)). A Bologna thesis extends the AgentSpeak(L) cycle so it can generate plans on the fly ([UniBo thesis](https://amslaurea.unibo.it/35555/1/Battistini%20Riccardo%20-%20tesi.pdf)).
- **Model-predictive control (receding horizon):** measure the state, optimize over a finite horizon, **apply only the first move**, re-measure and repeat. Used in process industries since the 1980s. It is "not optimal" but works very well in practice ([Wikipedia: MPC](https://en.wikipedia.org/wiki/Model_predictive_control)) **[older, classical]**.
- **OODA (Boyd):** Observe, Orient, Decide, Act. The Orient step is the key difference from plain sense-think-act ([Data Science Dojo](https://datasciencedojo.com/blog/agentic-loops-explained-from-react-to-loop-engineering-2026-guide/), secondary).
- **Classical planners with execution:** LLM+P has an LLM translate the problem into PDDL and a classical planner solve it. It found optimal solutions for most benchmark problems, where plain LLMs mostly failed to produce feasible plans ([LLM+P, arXiv 2304.11477, 2023](https://arxiv.org/abs/2304.11477)) **[older]**.

### Inferences: a generic loop abstraction for vian (design proposal, not sourced)
The shared skeleton, with each loop family mapped onto it:

| Generic slot | LLM ReAct loop | RL (Gymnasium) | Rules engine | BDI | MPC / planner |
|---|---|---|---|---|---|
| Observation | messages plus tool results | `obs` | working memory facts | events/beliefs | measured state |
| Decider/policy | LLM call (with thinking) | π(a\|s) | match plus conflict resolution | deliberate/select intention | optimizer / planner |
| Action | tool call(s), final answer, spawn/handoff | env action | fire rule RHS | execute intention step | first control move / next plan step |
| Environment | tools, sandbox, user | `Env.step` | working memory | world plus internal events | plant / world plus monitor |
| Feedback signal | tool result, verifier verdict | `reward` | facts asserted | event | error vs. setpoint / plan deviation |
| Natural end (`terminated`) | `end_turn` / final structured output | terminal state | no rule matches / halt | goals achieved/dropped | goal reached |
| External stop (`truncated`) | max turns, tokens, cost, wall-clock, stuck detector | time limit | cycle limit / interrupt | (n/a) | horizon / time limit |
| Re-decide cadence | every step | every step | every cycle | on event / reconsideration | every step (receding horizon) / on plan failure |

Suggested core contract (pseudocode):
```
Environment:  reset(seed, options) -> (Observation, Info)
              step(Action | [Action]) -> (Observation, Feedback, terminated, truncated, Info)
Decider:      decide(Observation, State) -> Decision
              Decision = Act(actions[]) | Finish(output) | Delegate(subloop, input) | AskHuman(q) | Replan
Loop:         run(env, decider, policies[budget, stuck, verify, checkpoint], hooks) -> Outcome(reason, output, trace)
```
- Keep **terminated and truncated separate**, as Gymnasium does. It records *why* a run stopped (compare Hermes' 11 exit reasons) and matters for learning and evaluation.
- Make **stop rules, stuck detection, budgets, compaction and verification pluggable policies** (as Mistral Vibe's turn-policy middleware does), not hard-coded in the decider.
- Make the **event log the source of truth** (OpenHands event sourcing, OpenCode log-as-queue) so any decider type can be checkpointed and resumed.
- `Delegate` gives orchestrator-workers and recursion with an explicit depth budget. PettingZoo AEC is a model for turn-taking among several deciders.
- MPC's lesson ("plan over a horizon, commit only the first step, re-observe") applies directly to LLM plan-and-execute with replanning.

### Gaps
- I found no published framework that already unifies Gymnasium-style environments with LLM tool loops as one production abstraction. The table above is my synthesis.
- HTN execution monitoring and replanning (for example SHOP2 or ROS planning stacks) were not researched in depth this session. No source is cited for them beyond LLM+P.
- No 2025-2026 BDI+LLM survey with a confirmed date was found.

---

## Q3. Hybrid designs: LLM with planners, decision models and verifiers

### Takeaway
The strongest-evidenced hybrid is **LLM proposes, an external verifier or solver decides** (LLM-Modulo, LLM+P, test-gated coding loops). The LLM is used for translation and generation. Correctness comes from sound critics: tests, planners, rules engines, type checkers. Routing with a cheap classifier or decision model in front of the LLM is the established gate pattern.

### Cited findings
- **LLM-Modulo (Kambhampati et al., Feb 2024):** auto-regressive LLMs "cannot, by themselves, do planning or self-verification" but help inside a generate-test loop with external model-based critics, which can give formal correctness guarantees. The LLM's roles range from guessing candidate plans to helping acquire the domain models that drive the critics ([arXiv 2402.01817](https://arxiv.org/html/2402.01817v3)) **[older]**.
- **LLM-Modulo empirical result (Nov 2024):** on TravelPlanner, GPT-4o rose from 8.3% to 23.89% and Claude-3.5-Sonnet from 4.4% to 25%. "Every solution that the LLM-Modulo system produces is deemed correct by the critics" ([arXiv 2411.14484](https://export.arxiv.org/pdf/2411.14484)) **[older]**.
- **LLM + classical planner:** LLM+P translates to PDDL and a classical planner solves it ([arXiv 2304.11477](https://arxiv.org/abs/2304.11477)) **[older]**.
- **Decision model as router:** routing can be done by "an LLM or a more traditional classification model/algorithm" ([Anthropic, Dec 2024](https://www.anthropic.com/engineering/building-effective-agents)).
- **Rules as verifier and guardrail:** Anthropic's Agent SDK puts rule-based checks first among its verification options, ahead of visual feedback and LLM-as-judge ([Anthropic, Sep 2025](https://claude.com/blog/building-agents-with-the-claude-agent-sdk)). OpenAI layers LLM-based guardrails, rules-based guardrails such as regex, and moderation as a "layered defense mechanism" ([OpenAI guide, 2025](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)).
- **Tests as value function:** tree search survives where tests score the candidates ([tutorial](https://learn-traeai.pages.dev/t/ai-engineering/phases/14-agent-engineering/04-tree-of-thoughts-lats)). Ralph's "backpressure" also relies on tests, types and static analysis ([Huntley, Jul 2025](https://ghuntley.com/ralph/)).
- **ML inside BDI:** the review found most ML-in-BDI work with code is LLM-based ([Moonlight review](https://www.themoonlight.io/review/integrating-machine-learning-into-belief-desire-intention-agents-current-advances-and-open-challenges)).

### Inferences
- For vian, "verifier" and "router/gate" should be first-class roles that any decider type can fill. Examples: an LLM proposes and a rules engine accepts, or an RL policy acts while an LLM explains or escalates.
- Hybrid topologies to support: (a) a gate in front (classifier or decision model routes to an LLM or a deterministic handler); (b) a verifier behind (propose, verify, repair, with the critic's verdict as the feedback signal); (c) LLM as translator into a formal solver (PDDL, constraint or MIP solver) with execution monitoring and replanning.

### Gaps
- I found no production case studies (2025-2026) with numbers for LLM + RL-policy hybrids or LLM + Rete rules engines in live systems. The evidence is mainly academic or vendor guidance.

---

## Q4. Design guidance: which loop shape to default to, and how to compose patterns

### Takeaway
Default to **one ReAct-style loop with good tools, external verification and hard budgets**. Add structure only when measured: a workflow or router when paths are predictable, plan mode for long tasks, orchestrator-workers for wide parallel research, an outer goal/Ralph loop with fresh context for long autonomous work. Composition is nesting: an outer verification or goal loop, a planner, inner ReAct executors, and verifier hooks.

### Cited findings
- "find the simplest solution possible, and only increasing complexity when needed". Start with LLM APIs directly, and add stopping conditions "such as a maximum number of iterations" ([Anthropic, Dec 2024](https://www.anthropic.com/engineering/building-effective-agents)).
- "maximize a single agent's capabilities first … often a single agent with tools is sufficient". Split agents only when instructions get too complex or tool selection keeps failing ([OpenAI guide, 2025](https://cdn.openai.com/business-guides-and-resources/a-practical-guide-to-building-agents.pdf)).
- A single-threaded linear agent plus context compression is the default; parallel subagents are fragile ([Cognition, Jun 2025](https://cognition.com/blog/dont-build-multi-agents)).
- Scale effort to the query: simple fact-finding uses 1 agent with 3-10 tool calls, comparisons use 2-4 subagents, and complex research uses more than 10 ([Anthropic, Jun 2025](https://www.anthropic.com/engineering/multi-agent-research-system)).
- A common composition: a Plan-and-Execute outer loop, a ReAct agent per executor step, and a Reflection pass that re-runs failing tests ([DEV Community, 2026](https://dev.to/gabrielanhaia/react-plan-and-execute-or-reflection-the-three-agent-patterns-every-engineer-needs-in-2026-355p)) (practitioner). Production loops "compose primitives (ReAct, generate-test-repair, plan-execute, retry) rather than implementing one" (Rombaut's taxonomy, cited in [arXiv 2609.00006](https://arxiv.org/html/2609.00006)).
- Minimal loops are competitive, but even minimal loops ended up needing stuck detection and caps (Mini-SWE-Agent v2.4) ([arXiv 2609.00006](https://arxiv.org/html/2609.00006)).

### Inferences: recommended building blocks for a robust vian loop
1. **Core:** a decider-agnostic step loop (Q2 contract) with typed `Decision`s and parallel-safe action batching (read-only actions concurrent, mutating actions serialized, as in Claude Code and OpenHands).
2. **Policies (middleware):** turn, token, cost and wall-clock budgets; a stuck detector (repeated identical actions or errors, as in Gemini CLI, OpenHands and OpenCode); malformed-output cap; context compaction; a verify-on-stop guard (Hermes); human-approval interrupts.
3. **Durability:** an append-only event log as the source of truth, checkpoint and resume, idempotent tool execution, retry with backoff and a transient-error allowlist.
4. **Overlays:** plan mode; generate-test-repair with external verifiers; bounded `Delegate` (depth and fan-out limits, forked or limited context); an outer goal loop (Ralph-style, fresh context, state in files or the store, externally checked completion).
5. **Thinking:** treat it as part of the decide step, using extended reasoning or a planner sub-call. Avoid separate intrinsic self-critique loops unless they are grounded in external signals.
6. **Termination taxonomy:** record the stop reason (`terminated`: done or answered; `truncated`: budget, stuck, error, human cancel) for evaluation and learning.

### Gaps
- No controlled 2025-2026 study compares default loop shapes across non-coding domains. The guidance draws mainly on coding and research agents.
