# Python-first LLM agent orchestration frameworks (state as of 2026-12-21)

Scope: LangGraph and LangChain v1 agents (plus Deep Agents), CrewAI, Microsoft Agent Framework (MAF), Google ADK, Pydantic AI, LlamaIndex Workflows/Agents, smolagents, DSPy, Agno. Added as clearly top-tier by late 2026: OpenAI Agents SDK and AWS Strands Agents, based on download volume.

Method note: I pulled GitHub stars, latest releases and major-version dates directly from the GitHub API (`gh api`) on 2026-12-21 at about 06:20 IST, and PyPI downloads from the pypistats.org API (`/recent`, trailing 30 days) at the same time. Source links for these: GitHub repo pages (`https://github.com/<org>/<repo>`) and `https://pypistats.org/packages/<pkg>`. Third-party blog figures that conflict with these are flagged.

A recurring 2026 theme: several vendors now ship something they explicitly call a **"harness"**. These are Pydantic AI Harness (Mar 2026), MAF's "Harness Agent", LangChain Deep Agents ("the batteries-included agent harness"), and AWS Strands, whose repo was renamed `strands-agents/harness-sdk`. "Harness" now means an opinionated agent loop with planning, context compaction, file system or memory, and approvals, layered over a smaller core.

---

## 1. Popularity signals, backing, maturity and 2026 activity

### Takeaway
By raw usage, LangChain/LangGraph is far ahead: langchain has about 170M and langgraph about 62M PyPI downloads a month. Strands (about 39M), OpenAI Agents SDK (about 19M), Google ADK (about 12M) and Deep Agents (about 11.5M) follow, then DSPy, Pydantic AI and LlamaIndex (5–7M). CrewAI and Agno have many GitHub stars but relatively low downloads (about 2.5–2.9M). MAF has low downloads (about 146K) despite being Microsoft's GA successor to AutoGen and Semantic Kernel. Every major framework had releases in December 2026 except LlamaIndex core, whose last tag is November 2026, and smolagents, which has slowed sharply.

### Cited Findings
**GitHub stars (2026-12-21) / latest release / PyPI downloads, last 30 days (2026-12-21)**
- LangChain (`langchain-ai/langchain`): 150,998 stars; latest langchain-core 1.9.5 (2026-12-14); `langchain` 170.4M/mo, `langchain-core` 159.6M/mo — [GitHub](https://github.com/langchain-ai/langchain), [pypistats](https://pypistats.org/packages/langchain)
- LangGraph (`langchain-ai/langgraph`): 46,564 stars; latest 1.3.5 (2026-12-18); 62.4M/mo. 1.0.0 shipped 2025-10-17, 1.1.0 on 2026-03-10, 1.2.0 on 2026-05-12, 1.3.0 on 2026-12-08 — [GitHub releases](https://github.com/langchain-ai/langgraph/releases), [pypistats](https://pypistats.org/packages/langgraph)
- Deep Agents (`langchain-ai/deepagents`, described as "The batteries-included agent harness"): 32,124 stars; created 2025-07-27; 11.5M/mo — [GitHub](https://github.com/langchain-ai/deepagents), [pypistats](https://pypistats.org/packages/deepagents)
- CrewAI (`crewAIInc/crewAI`): 62,089 stars; latest 1.15.54 (2026-12-19); 1.0.0 shipped 2025-10-20; 2.47M/mo — [GitHub](https://github.com/crewAIInc/crewAI), [pypistats](https://pypistats.org/packages/crewai)
- Microsoft Agent Framework (`microsoft/agent-framework`): **439 stars but 2,712 forks**. This anomaly suggests the star count was reset, for example by a repo re-creation or transfer, so do not use stars as a signal here. Latest python-1.29.0 (2026-12-18). python-1.0.0 and dotnet-1.0.0 were GA on 2026-04-02. `agent-framework` has 146K downloads/mo — [GitHub](https://github.com/microsoft/agent-framework), [1.0.0 release notes](https://github.com/microsoft/agent-framework/releases/tag/python-1.0.0)
- AutoGen (`microsoft/autogen`): **archived**, 62,010 stars, last release python-v0.7.5 (2025-09-30); `autogen-agentchat` still 439K/mo. Semantic Kernel: 28,897 stars, still releasing (python-1.48.0, 2026-12-08), 366K/mo — [GitHub autogen](https://github.com/microsoft/autogen), [GitHub SK](https://github.com/microsoft/semantic-kernel)
- Google ADK (`google/adk-python`): 22,747 stars; latest v2.17.1 (2026-12-17); v1.0.0 2025-05-20; **v2.0.0 GA 2026-05-19**; `google-adk` 12.0M/mo — [GitHub](https://github.com/google/adk-python), [v2.0.0 notes](https://github.com/google/adk-python/releases/tag/v2.0.0)
- Pydantic AI (`pydantic/pydantic-ai`): 21,827 stars; latest v2.83.0 (2026-12-19); v1.0.0 2025-09-05; **v2.0.0 2026-06-23**; 6.66M/mo. Third-party sources cite versions anywhere from 2.48 to 2.80 as "latest", which reflects the very fast minor cadence — [GitHub](https://github.com/pydantic/pydantic-ai), [v2 announcement](https://pydantic.dev/articles/pydantic-ai-v2), [Speakeasy comparison noting version spread](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- LlamaIndex (`run-llama/llama_index`): 53,315 stars; latest v0.14.26 (2025-11-13 per GitHub API; note **this is a 0.x version**); `llama-index-core` 5.13M/mo. The workflows engine lives in `run-llama/llama-agents` (formerly workflows-py): 475 stars, v1.0.0 2025-06-25, v2.0.0 2025-08-29, latest `llama-agents@0.13.2` 2026-12-02; `llama-index-workflows` 4.63M/mo — [GitHub](https://github.com/run-llama/llama_index), [GitHub llama-agents](https://github.com/run-llama/llama-agents)
- smolagents (`huggingface/smolagents`): 30,918 stars; v1.0.0 2024-12-31; 2026 releases: v1.24.0 (Jan 16), v1.25.0 (May 14), v1.26.0 (May 29), then only a bugfix v1.26.1 (Dec 16); 720K/mo — [GitHub releases](https://github.com/huggingface/smolagents/releases)
- DSPy (`stanfordnlp/dspy`): 39,598 stars; latest 3.5.1 (2026-12-18); 3.0.0 2025-08-12; 3.5.0 2026-11-10; 7.04M/mo — [GitHub](https://github.com/stanfordnlp/dspy), [3.5.0 release](https://github.com/stanfordnlp/dspy/releases/tag/3.5.0)
- Agno (`agno-agi/agno`): 43,562 stars; latest v3.3.5 (2026-12-18); v1.0.0 2025-01-30, v2.0.0 2025-09-09, **v3.0.0 2026-08-24**; 2.91M/mo — [GitHub](https://github.com/agno-agi/agno), [v3.0.0 release](https://github.com/agno-agi/agno/releases/tag/v3.0.0)
- OpenAI Agents SDK (`openai/openai-agents-python`): 31,415 stars; stable line v0.28.0 (2026-12-18), with a **v1.0.0 alpha line in progress** (alpha.7 on 2026-12-14); 18.9M/mo — [GitHub releases](https://github.com/openai/openai-agents-python/releases)
- AWS Strands Agents (repo now `strands-agents/harness-sdk`, Python/TS/Rust): 9,547 stars; python/v1.70.0 (2026-12-15); `strands-agents` **38.5M/mo**. Speakeasy also observed "about 9,200 GitHub stars but about 38 million monthly PyPI downloads" — [GitHub](https://github.com/strands-agents/harness-sdk), [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- Mastra (TypeScript, for context only): 30,306 stars, @mastra/core 1.91.0 — [GitHub](https://github.com/mastra-ai/mastra)

**Backing and production users**
- LangChain Inc. backs LangGraph. LangGraph Platform was renamed LangSmith Deployment in October 2025. A late-2026 review claims a further rename to "LangSmith Agent Server" (Nov 2026), which is unverified. A May 2025 LangChain post named LinkedIn, Uber, Klarna and Elastic as LangGraph users (older info) — [LangChain changelog](https://changelog.langchain.com/announcements/product-naming-changes-langsmith-deployment-and-langsmith-studio), [FruitPunch review](https://fruitpunch.ai/review/langsmith-langgraph), [LangChain blog](https://blog.langchain.com/why-langgraph-platform/)
- CrewAI Inc. backs CrewAI and sells "CrewAI AMP" (managed deployment, observability, governance, on-prem option). Its README claims "over 100,000 developers certified" via its courses but names no customers — [CrewAI README](https://github.com/crewAIInc/crewAI)
- Microsoft backs MAF, built by "the same teams" as AutoGen and SK and described as "the next generation of both" — [MS Learn overview](https://learn.microsoft.com/en-us/agent-framework/overview/)
- Google backs ADK, which spans Python, TypeScript, Go, Java and Kotlin. Java 2.0 was announced 2026-12-16 and Kotlin 2.0 about a week earlier — [Google Dev Blog](https://developers.googleblog.com/announcing-adk-for-java-20-graph-based-workflows-for-production-jvm-agents/), [adk.dev](https://adk.dev/)
- Pydantic Inc. backs Pydantic AI and sells Logfire and the Pydantic AI Gateway commercially — [v2 announcement](https://pydantic.dev/articles/pydantic-ai-v2)
- Agno Inc. backs Agno. The 3.0 post claims "thousands of companies" use it, with no names — [Agno 3.0 post](https://www.agno.com/articles/agno-3-0)
- Hugging Face backs smolagents; Stanford NLP and the community back DSPy; LlamaIndex Inc. backs LlamaIndex; OpenAI backs the Agents SDK; AWS backs Strands.

### Inferences
- GitHub stars and real usage have diverged sharply. Strands and ADK have low star counts but heavy downloads, likely driven by cloud-platform defaults (Bedrock AgentCore, Vertex). CrewAI and Agno show the reverse pattern. For "what will people actually run in prod", downloads are the better signal, but they are inflated by CI and transitive installs. For example, langchain-core is pulled in by many other packages.
- 2026 was the "second major version" year. ADK 2.0 (May), Pydantic AI 2.0 (June) and Agno 3.0 (Aug) all shipped, MAF went GA (Apr), and DSPy 3.5 shipped as a breaking release (Nov). Every one of these releases added graph or workflow orchestration and durability. That direction is now consensus.
- AutoGen is a dead end for new work: it was archived and its successor is MAF.

### Gaps
- No reliable, dated production-customer lists for 2026 exist for any framework. Vendor claims are unnamed ("thousands of companies").
- I could not determine why MAF's star count is 439. The forks-to-stars ratio suggests a reset rather than low interest.
- I did not verify whether `run-llama/llama_index` has newer PyPI releases than its last GitHub release tag (2025-11-13).

---

## 2. Model-agnosticism (abstraction, providers, local models, vendor ties)

### Takeaway
Pydantic AI, LangChain/LangGraph, Agno and Strands are the most genuinely provider-neutral. CrewAI, DSPy and smolagents are neutral, but largely through LiteLLM or OpenAI-compatible routes. ADK is "optimized for Gemini but model-agnostic", and its managed services are GCP-tied. MAF's only *GA* model connectors are OpenAI and Foundry: Anthropic, Bedrock, Gemini, Mistral and Ollama connectors are still **beta**. The OpenAI Agents SDK is the most vendor-tied. Critically for vian, **every framework's model interface is a chat/LLM interface**. The only first-class non-generative "model" abstraction found is ADK's experimental `BaseClassifier`.

### Cited Findings
- **Pydantic AI**: `<provider>:<model>` strings. Its Model / Provider / Profile split separates wire format, endpoint and auth, and per-model capabilities. Providers include OpenAI, Anthropic, Gemini, Cohere, Mistral, xAI, DeepSeek, Kimi, Qwen, Bedrock, Vertex, Azure Foundry, Snowflake Cortex, OCI, Groq, Together, Fireworks, HF, Cerebras, OpenRouter, Vercel AI Gateway, and more. Local options are `ollama:`, `vllm:`, and LiteLLM proxy over HTTP (not the litellm package). `FallbackModel` and the newer `ModelFallback` capability are available, and custom `Model` subclasses are supported, with the caveat that private methods may change — [Pydantic AI models overview](https://pydantic.dev/docs/ai/models/overview/)
- Pydantic AI v2 made the long tail of providers (bedrock, groq, mistral…) opt-in extras; OpenAI, Anthropic and Google are included by default. `openai:` now means the Responses API, and `openai-chat:` gives Chat Completions — [v2 announcement](https://pydantic.dev/articles/pydantic-ai-v2)
- **LangChain v1**: `create_agent` takes a provider model string, and the model-fallback middleware is built in. Speakeasy describes LangChain as model-agnostic with "over 1,000 integrations" — [LangChain middleware docs](https://docs.langchain.com/oss/python/langchain/middleware/overview), [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- **Google ADK**: Gemini and Claude resolve via direct strings or a registry. Other providers go through connector wrappers (`LiteLlm`, Apigee, Ollama, vLLM, LiteRT-LM). Model fallbacks, runtime model routing and "classifier models" are also supported — [ADK models](https://adk.dev/agents/models/). Speakeasy: "optimized for Gemini but model-agnostic"; "ADK's managed memory services and one-command managed deployment depend on Google Cloud" — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- **MAF**: provider-specific chat clients (`FoundryChatClient`, etc.). The docs list Foundry, Anthropic, Azure OpenAI, OpenAI, Ollama "and more" — [MS Learn overview](https://learn.microsoft.com/en-us/agent-framework/overview/). PACKAGE_STATUS.md (Dec 2026) lists `agent-framework-openai` and `-foundry` as **released**. `-anthropic`, `-bedrock`, `-gemini`, `-mistral`, `-ollama`, `-foundry-local` and `-claude` are **beta**; `-cohere` and `-nvidia` are **alpha** — [PACKAGE_STATUS.md](https://github.com/microsoft/agent-framework/blob/main/python/PACKAGE_STATUS.md). Speakeasy notes that quickstarts default to Azure — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- **CrewAI**: 1.12.1 (2026-03-25) added native OpenAI-compatible providers (OpenRouter, DeepSeek, Ollama, vLLM, Cerebras, Dashscope); 1.14.7 added Snowflake Cortex; 1.15.34 (2026-11-01) added a standalone LiteLLM catalog; 1.15.53 (2026-12-18) moved `instructor` into the `litellm` extra — [CrewAI changelog](https://docs.crewai.com/edge/en/changelog). Speakeasy: "over 20 LLM providers", with native SDKs for several and LiteLLM for the rest — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- **DSPy 3.5**: LiteLLM and the OpenAI SDK became **optional**. DSPy now uses the lightweight "lm15" engine, with LiteLLM kept as a compatibility path — [DSPy 3.5.0 release](https://github.com/stanfordnlp/dspy/releases/tag/3.5.0)
- **smolagents**: `InferenceClientModel` (HF Inference providers), `LiteLLMModel` (OpenAI, Anthropic, etc.), `TransformersModel` (local) and Ollama; multimodal inputs are supported — [smolagents docs](https://huggingface.co/docs/smolagents/index)
- **OpenAI Agents SDK**: Speakeasy: "The ceiling is provider lock-in", since hosted tools such as WebSearchTool and Code Interpreter are OpenAI-only — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). v1.0.0-alpha.6 (2026-12-09) added "choose a model provider for each agent" — [GitHub release](https://github.com/openai/openai-agents-python/releases)
- **Strands**: "model portability" in core. Speakeasy lists first-class Bedrock, Anthropic, OpenAI and Gemini support — [Strands README](https://github.com/strands-agents/harness-sdk), [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- **ADK non-LLM model hook**: `ClassifierNode` accepts "any `BaseClassifier` instance, including your own subclass". The docs say "a dedicated decision model can answer without generating text". It returns probability distributions per label, and Binary questions route on a threshold. It lives in `google.adk.labs.classifiers`, which is **experimental**. ADK 2.17.0 (2026-12-15) added the Vertex AI Decisions API backend (`GeminiDecisionsClassifier`, default `gemini-decision-2`) — [ClassifierNode guide](https://github.com/google/adk-python/blob/main/docs/guides/labs/classifiers/classifier_node/index.md), [ADK v2.17.0 release](https://github.com/google/adk-python/releases)

### Inferences
- Pydantic AI's three-way split (Model = wire format, Provider = endpoint and auth, Profile = per-model capability flags) is the cleanest pattern found for a multi-vendor LLM interface, and it is worth copying for vian's LLM adapter layer.
- ADK's `BaseClassifier` and `ClassifierNode` are the closest existing precedent for a *typed decision-model interface*: question in, probability distribution out, graph-validated routes. It is still experimental and Gemini-centric in its examples, though. No framework offers a general "model" protocol covering regressors, RL policies or rule engines. Those are always modelled as plain function nodes or tools.
- "Model-agnostic" claims hide a GA-vs-beta gap. MAF is the clearest case: if vian needed non-OpenAI models on MAF today, it would be running on beta packages.

### Gaps
- I did not verify Agno's exact provider count from primary docs. The overview page did not list it, and v3.0 notes mention new providers (RampRouter, SuperGrok OAuth).
- I did not verify LlamaIndex's 2026 LLM integration list.

---

## 3. Orchestrating non-LLM components (classical ML, decision models, RL policies, rules, arbitrary Python as nodes)

### Takeaway
All graph or workflow engines accept arbitrary Python callables as nodes or steps, so a sklearn classifier, rules engine or RL policy can be wrapped in a function. How first-class this is varies. Nodes are plain functions in LangGraph, MAF, Pydantic-graph, LlamaIndex Workflows, Agno Workflows and ADK 2.0. CrewAI Flows use plain methods. DSPy, smolagents and the OpenAI Agents SDK are LLM-program or agent-loop centric, with no general graph. Only ADK has a typed decision-model node, and it is experimental.

### Cited Findings
- **LangGraph**: Graph API nodes are Python functions over state. The Functional API "wraps ordinary Python functions" with persistence, HITL and streaming via `@entrypoint` and `@task`. Task outputs are checkpointed and must be JSON-serializable — [LangGraph Functional API](https://docs.langchain.com/oss/python/langgraph/functional-api). LangChain v1 agents built with `create_agent` compile to LangGraph and can be used as a node in a larger `StateGraph` — [LangChain middleware docs](https://docs.langchain.com/oss/python/langchain/middleware/overview)
- **MAF**: "Workflows: Functional and graph-based workflows that connect agents and functions through explicit execution paths". The docs also advise: "If you can write a function to handle the task, do that instead of using an AI agent." Custom `Executor` classes with `@handler` methods are the node type, and agents are wrapped in `AgentExecutor` — [MS Learn overview](https://learn.microsoft.com/en-us/agent-framework/overview/), [MAF checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints)
- **Google ADK 2.0**: GA release notes describe a "model-agnostic engine for orchestrating non-linear, conditional, and cyclical agent execution patterns" — [ADK v2.0.0](https://github.com/google/adk-python/releases/tag/v2.0.0). In the 2.0 graph model "Everything is a Node". Graphs mix `LlmAgent`s, functions (`FunctionNodes`), tools-as-nodes and nested workflows, with typed ports validated at build time, `JoinNode` barriers, and per-node `RetryConfig` and timeouts. The Java announcement says this model was "introduced in ADK Python" — [Google Dev Blog, Java 2.0](https://developers.googleblog.com/announcing-adk-for-java-20-graph-based-workflows-for-production-jvm-agents/). `ClassifierNode` accepts custom `BaseClassifier` subclasses (experimental) — [ClassifierNode guide](https://github.com/google/adk-python/blob/main/docs/guides/labs/classifiers/classifier_node/index.md)
- **Pydantic AI / pydantic-graph**: nodes are dataclasses subclassing `BaseNode` with a `run` method. Edges come from return-type annotations (`AnotherNode | End[int]`). The library is standalone, with "no dependency on pydantic-ai". The docs recommend graphs only "when control flow is the hard part" — [pydantic-graph docs](https://pydantic.dev/docs/ai/graph/)
- **LlamaIndex Workflows**: event-driven steps; "regular Python describes the logic inside each edge". `Resource(...)` holds clients and models outside serialized state. The engine is standalone via `pip install llama-index-workflows` — [LlamaIndex Workflows](https://developers.llamaindex.ai/python/workflows/)
- **Agno Workflows**: each `Step` wraps an Agent, a Team, a **Function (custom Python)** or a nested Workflow, with `Parallel`, `Condition`, `Loop` and `Router` containers. Function steps can read all prior outputs via `StepInput` — [Agno workflows](https://docs.agno.com/workflows/overview)
- **DSPy**: programs are Python modules composing LM calls. RLM and Flex run code inside sandboxed interpreters (Deno and Pyodide) — [DSPy 3.5.0](https://github.com/stanfordnlp/dspy/releases/tag/3.5.0)
- **smolagents**: `CodeAgent` writes Python actions that call tools, and any Python function can be a tool. There is no graph runtime — [smolagents docs](https://huggingface.co/docs/smolagents/index)

### Inferences
- For vian, the pattern every serious framework converged on in 2026 is a **typed graph or workflow engine whose nodes are arbitrary callables, with agents as one node type**. Examples are ADK 2.0 ("everything is a node"), MAF executors, Agno Step(Function) and LangGraph nodes and tasks. This directly fixes vian's "model interface shaped only for LLM prompts" lesson: LLMs should be one node kind, not the substrate.
- None of these frameworks gives non-LLM models first-class treatment for model versioning, feature schemas, batch inference, latency SLOs or calibrated-probability outputs. vian could differentiate by generalizing ADK's `BaseClassifier` idea (typed question → distribution → validated routes) into a family: classifier, regressor, ranker, policy and rules.
- Checkpointing frameworks require node outputs to be serializable (JSON in LangGraph tasks; pickle with allow-lists in MAF). Wrapping ML models therefore needs care: models belong in "resources" (LlamaIndex `Resource`, Pydantic AI `deps`) rather than in state.

### Gaps
- I found no framework with documented RL-policy integration or rules-engine (Drools, OPA, and similar) integration. That would be custom code in all of them.
- I did not verify whether CrewAI Flows' `@start` and `@listen` methods can be mixed with non-crew steps in 2026 docs. This is widely known from 2025 docs, but not re-checked here.

---

## 4. Durability: checkpointing, crash resume, long-running work, time travel and replay

### Takeaway
LangGraph has the most mature *built-in* durability: per-superstep checkpoints to Postgres or SQLite, resume, and time travel (replay and fork), including within subgraphs. MAF has superstep checkpoints (file, Cosmos DB, in-memory) and, since Python 1.13, "complete workflow run replayable" entry checkpoints. Pydantic AI took a different route and delegates durability to external engines, with **10 backends** (Temporal, DBOS, Prefect, Restate, Hatchet, AWS Lambda, Absurd, pgtask, Azure Durable Task, Airflow). ADK has event-sourced "resumability" with at-least-once tool semantics. Agno 3.0 added a DB-backed durable job queue. CrewAI added checkpoint, resume, fork and diff in April 2026. LlamaIndex has manual Context snapshots or a DBOS runtime. smolagents and DSPy have essentially no durable execution.

### Cited Findings
- **LangGraph**: checkpointers (`InMemorySaver`, `SqliteSaver`, `PostgresSaver` recommended for prod) store per-thread state for "human-in-the-loop workflows, time travel, and fault tolerance". Checkpoints grow unbounded unless pruned — [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/durable-execution). Time travel: `get_state_history` → replay from a checkpoint, which re-runs that node and later ones; `update_state` forks a new branch while preserving history. Subgraphs with `checkpointer=True` get their own history — [LangGraph time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel). Functional API: resume replays the entrypoint from the start, completed `@task` results are restored, and in-flight tasks may re-run, so idempotency keys are recommended — [Functional API](https://docs.langchain.com/oss/python/langgraph/functional-api). LangGraph 1.2.0 (2026-05-12) added "durable error-handler resume across host crashes" and delta-channel snapshots (beta); checkpoint 4.0.0 shipped 2026-01-12; a `checkpoint-conformance` lib exists for third-party savers — [LangGraph releases](https://github.com/langchain-ai/langgraph/releases), [repo libs](https://github.com/langchain-ai/langgraph/tree/main/libs)
- **MAF**: checkpoints at the end of each superstep capture executor state, pending messages, pending requests/responses and shared state. Python storage options are `InMemoryCheckpointStorage`, `FileCheckpointStorage` and `CosmosCheckpointStorage`, all implementing one `CheckpointStorage` protocol. Workflows resume via `workflow.run(checkpoint_id=...)` or rehydrate a new instance, which must keep the same topology and executor IDs. "Starting in Python version 1.13.0, workflows also create an entry checkpoint… These checkpoints make the complete workflow run replayable." Serialization uses a restricted unpickler with `allowed_checkpoint_types` — [MAF checkpoints, updated 2026-12-18](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints). A Durable Task integration (`agent-framework-durabletask`) was prerelease as of May 2026 — [Start Debugging, May 2026](https://startdebugging.net/2026/05/agent-framework-durable-workflows-checkpoint-restart/); the Cosmos and durable-task packages remain beta per [PACKAGE_STATUS.md](https://github.com/microsoft/agent-framework/blob/main/python/PACKAGE_STATUS.md)
- **Pydantic AI**: ten engines via durability *capabilities* (`TemporalDurability`, `DBOSDurability`, `PrefectDurability`, `RestateAgent`, `HatchetDurability`, `AWSLambdaDurability`, `AbsurdDurability`, `PGTaskDurability`, `AzureDurableTaskDurability`, Airflow `AgentOperator(durable=True)`). Model requests and tool calls become journaled units; replay reuses completed units. Agent state functions must be deterministic. Some capabilities (browsers, IPython code mode) are refused under durability. `TemporalAgent`, `DBOSAgent` and `PrefectAgent` are deprecated, with removal in v3 — [Pydantic AI durable execution](https://pydantic.dev/docs/ai/integrations/durable_execution/overview/). At the v2 launch (2026-06-23) durable execution was still "moving onto the same capability layer" — [v2 announcement](https://pydantic.dev/articles/pydantic-ai-v2). v2.78.0 made agent-graph waits durable on Lambda, Absurd and pgtask (secondary source) — [search summary of GitHub releases](https://github.com/pydantic/pydantic-ai/releases/tag/v2.67.0)
- **Google ADK**: `ResumabilityConfig` on `App`; resume with the invocation ID via `runner.run_async` or `/run_sse`. Completed events are reinstated, and Sequential, Loop and Parallel agents resume at the right sub-agent or iteration. Tools are "at least once". Custom agents are not resumable by default, and agents must not be changed before resume — [ADK resume](https://adk.dev/runtime/resume/). Java 2.0 describes "resumability" that rebuilds node progress from session events — [Google Dev Blog](https://developers.googleblog.com/announcing-adk-for-java-20-graph-based-workflows-for-production-jvm-agents/)
- **Agno 3.0** (2026-08-24): `AgentOS(queue=QueueConfig(durable=True))` makes accepted runs "committed rows that survive crashes/restarts/deploys, executed by any replica", with an `Idempotency-Key` dedupe and the new `agno_runs` and `agno_jobs` tables. A DB migration is required before upgrading — [Agno v3.0.0 release](https://github.com/agno-agi/agno/releases/tag/v3.0.0)
- **CrewAI**: 1.14.0 (2026-04-07) added runtime state checkpointing (`CheckpointConfig`, `SqliteProvider`); 1.14.2 added checkpoint resume, diff, prune and forking with lineage; 1.14.3 extended this to standalone agents; 1.15.51 (2026-12-08) added paginated SQLite state history — [CrewAI changelog](https://docs.crewai.com/edge/en/changelog)
- **LlamaIndex Workflows**: "ephemeral by default". `Context.to_dict()` and `from_dict()` snapshots resume in a new process, but "There's no built-in checkpointer": you snapshot on `StepStateChanged` events yourself. Resume is at-least-once. A DBOS runtime plugin journals step transitions so crashed workflows can resume — [LlamaIndex durable workflows](https://developers.llamaindex.ai/python/workflows/durable_workflows/)
- **OpenAI Agents SDK**: "no native checkpointing comparable to LangGraph's"; integrates with Temporal, Dapr, Restate and DBOS — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). v1.0.0-alpha.7 has an "experimental Temporal adapter" — [GitHub releases](https://github.com/openai/openai-agents-python/releases)

### Inferences
- There are two architectural camps. One is **built-in checkpointers**: LangGraph, MAF, CrewAI, Agno and ADK, which store state in the framework's own store. The other is **delegate to a durable-execution engine**: Pydantic AI, OpenAI SDK and LlamaIndex with DBOS, where model and tool calls become activities. For vian, the delegation approach gives stronger guarantees and reuses mature infrastructure such as Temporal and DBOS. The built-in approach gives time travel and forking more cheaply. A pluggable `CheckpointStorage`-style protocol plus an optional durable-engine adapter, as Pydantic AI does with capabilities, covers both.
- Every framework converged on the same rules: at-least-once node and tool execution on resume, a requirement for idempotent side effects, deterministic code outside journaled units, and serializable state. vian should make these explicit contracts, with idempotency keys and declared side-effect classes per node.
- Stable node and executor identity matters for resume: MAF requires the same topology and IDs, and ADK forbids adding or removing agents before resume. vian needs versioned graph definitions and a migration story for in-flight runs.

### Gaps
- I did not find documentation on LangGraph's `durability` modes (exit/async/sync) in the fetched pages. The fetched URL returned the persistence page instead.
- I did not verify Agno workflow-level resume semantics after mid-step crashes, beyond the queue.

---

## 5. Human-in-the-loop (interrupts, approvals, resume)

### Takeaway
HITL is now table stakes. LangGraph `interrupt()` and `Command(resume=)` is the reference design. MAF has request/response events captured in checkpoints. Pydantic AI uses deferred tools with resume tokens. ADK has `require_confirmation` and `requestInput` in function nodes. Agno uses `active_requirements` and `continue_run`. CrewAI has `@human_feedback` and tool approval in conversational flows. A common caveat is that on resume, the interrupted node usually re-executes from its start.

### Cited Findings
- **LangGraph**: `interrupt(value)` pauses and saves state; resume with `Command(resume=...)` on the same `thread_id`. A checkpointer is required. "On resume, the node restarts from its beginning", interrupts are matched by index (order must be stable), and side effects before an interrupt must be idempotent. Parallel interrupts are resumed via an ID → value map. `response_schema` validation was added in langgraph ≥1.2.12 — [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts). LangChain v1 has `HumanInTheLoopMiddleware(interrupt_on={"send_email": True})` — [middleware docs](https://docs.langchain.com/oss/python/langchain/middleware/overview)
- **MAF**: checkpoints include "Pending requests and responses", and entry checkpoints are written when responses to request events are delivered (Python ≥1.13) — [MAF checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints). Handoff orchestration takes `checkpoint_storage=` to pause and resume across restarts — [MAF handoff](https://learn.microsoft.com/en-us/agent-framework/workflows/orchestrations/handoff). The Harness Agent includes "don't-ask-again tool approval" — [MS Learn overview](https://learn.microsoft.com/en-us/agent-framework/overview/)
- **Pydantic AI**: `HandleDeferredToolCalls` with a resume token, or `AskUser`. Where an engine refuses waits, the run ends with `DeferredToolRequests` output and a new run starts with the results, which "works on every engine". "Whoever holds the resume token can decide pending calls" — [Pydantic AI durable execution](https://pydantic.dev/docs/ai/integrations/durable_execution/overview/)
- **ADK**: `require_confirmation=True` on tools — [adk.dev](https://adk.dev/). In 2.0 graphs, `FunctionNodes.requestInput(...)` pauses until a human approves, rejects or revises (Java docs; the model is shared with Python) — [Google Dev Blog](https://developers.googleblog.com/announcing-adk-for-java-20-graph-based-workflows-for-production-jvm-agents/)
- **Agno**: requirements are confirmation, user input, external execution and audited approval. The flow is `run_response.active_requirements` → `confirm()`/`reject()` → `continue_run(run_id, ...)`. This works for Teams, with the triggering member identified. Cross-process continuation requires the same DB and session — [Agno HITL](https://docs.agno.com/hitl/overview)
- **CrewAI**: `@human_feedback` arrived in 1.8.0 (around Jan 2026) — [Releasebot summary](https://releasebot.io/updates/crewai). 1.15.46 (2026-11-30) lets users answer feedback in chat; 1.15.48 (2026-12-02) "pauses a conversation turn for approval before listed tools run" — [CrewAI changelog](https://docs.crewai.com/edge/en/changelog). By default feedback blocks on console input unless you configure a provider — [comparison blog](https://www.matthewswong.com/en/blog/langgraph-vs-crewai-production-agents/)

### Inferences
- The Pydantic AI pattern of *ending the run with a typed "deferred requests" output and starting a new run with results* is the most portable HITL design. It works without a long-lived process or a workflow engine. vian should support both that and in-place suspend and resume.
- The "node restarts from its beginning on resume" semantics (LangGraph, ADK) is a footgun. vian could resume at sub-node granularity by journaling within nodes, as Pydantic AI does with durable units.

### Gaps
- I did not verify smolagents, DSPy or LlamaIndex HITL specifics in 2026 docs. LlamaIndex lists a "Human in the Loop" guide but the fetched page gave no API details.

---

## 6. Multi-agent patterns (supervisor, handoff, swarm, graph, A2A)

### Takeaway
MAF ships the richest set of *named* orchestrations: Sequential, Concurrent, Handoff, GroupChat and Magentic. ADK 2.0 offers graph workflows plus Sequential, Parallel and Loop agents and native A2A. LangGraph offers arbitrary graphs and subgraphs; supervisor and swarm patterns are in separate prebuilt packages (older info). CrewAI offers Crews (sequential or hierarchical) plus Flows. Agno offers Teams plus Workflows. Pydantic AI offers agent delegation, graphs and SubAgents. A2A support is broad but uneven in maturity.

### Cited Findings
- **MAF**: built-in orchestration builders default-named `Concurrent`, `Sequential`, `GroupChat`, `Handoff` and `Magentic` — [MAF checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints). `agent-framework-a2a` is **beta**; hosting-a2a and foundry-hosting-a2a are **alpha** — [PACKAGE_STATUS.md](https://github.com/microsoft/agent-framework/blob/main/python/PACKAGE_STATUS.md)
- **ADK**: 2.0 GA includes "parallel sub-agent workers, nested hierarchical team structures" and "Native Inter-Agent Routing… control state handoffs" — [ADK v2.0.0](https://github.com/google/adk-python/releases/tag/v2.0.0). It also has A2A with Agent Cards, for both exposing and consuming agents — [adk.dev](https://adk.dev/)
- **LangGraph**: graphs and subgraphs; `create_agent` agents compose as nodes — [LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware/overview)
- **CrewAI**: crews with sequential or hierarchical process plus Flows. "Delegation in hierarchical crews is a known reliability issue" — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). GitHub issue #4783, "[BUG] Hierarchical process delegation fails - manager agents cannot delegate to worker agents", was opened 2026-03-09 and closed **not_planned** on 2026-04-16 (verified via GitHub API) — [GitHub issue #4783](https://github.com/crewAIInc/crewAI/issues/4783). Enterprise and OSS A2A docs were added in 1.14.2 (2026-04-16) — [CrewAI changelog](https://docs.crewai.com/edge/en/changelog)
- **Agno**: Teams (model-driven delegation) vs Workflows (fixed control flow) — [Agno workflows](https://docs.agno.com/workflows/overview)
- **Pydantic AI**: `SubAgents(dynamic_agents=...)` is supported under durable execution as of v2.67.0 (2026-11-10) — [v2.67.0 release](https://github.com/pydantic/pydantic-ai/releases/tag/v2.67.0). Speakeasy notes Pydantic AI "lacks handoff lists" — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- **OpenAI Agents SDK**: handoffs are first-class, but there is "no declarative parallel node and no graph-based orchestration" — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). v0.28.0 (2026-12-18) added "an optional typed A2A client" — [GitHub releases](https://github.com/openai/openai-agents-python/releases)
- **smolagents**: manager `CodeAgent` with managed sub-agents — [smolagents docs](https://huggingface.co/docs/smolagents/index)

### Inferences
- Supervisor, handoff and swarm are now thin conveniences on top of a graph or message-passing runtime. vian should build the runtime and ship these as library patterns, not as core concepts.
- The CrewAI hierarchical-delegation issue closed as "not planned" is a concrete warning against LLM-driven manager routing as the only control mechanism. Deterministic routing, as in ADK `ClassifierNode` or graph edges, is safer.

### Gaps
- I did not re-verify LangGraph's `langgraph-supervisor` / `langgraph-swarm` package status in 2026, or Agno and Pydantic AI A2A support in 2026 docs (both had A2A in 2025).

---

## 7. Tooling: MCP, structured output, streaming

### Takeaway
MCP client support is universal across all the frameworks surveyed. Several now also *expose* agents as MCP servers: ADK `to_mcp_server`, MAF hosting-mcp (alpha), Agno AgentOS over MCP, and the Strands MCP server. Structured output is strongest in Pydantic AI, with typed outputs and output validation, and is now standard elsewhere. Streaming is typed in LangGraph 1.1+ (`version="v2"`) and is event-based in MAF and LlamaIndex.

### Cited Findings
- **LangGraph 1.1** (2026-03-10): opt-in `version="v2"` gives typed `StreamPart`s (values, updates, messages, custom, tasks, debug, checkpoints). `invoke()` returns `GraphOutput(.value, .interrupts)`, coercing to Pydantic or dataclass state types — [LangGraph 1.1.0 release](https://github.com/langchain-ai/langgraph/releases/tag/1.1.0)
- **Pydantic AI v2**: native `WebSearch` and `WebFetch` (falling back to local implementations), `CodeMode` and `ToolSearch` built on public hooks, `defer_loading=True` capabilities, and `MCP(url=...)` running locally by default. Capabilities are serializable, so agents can be loaded from spec files — [v2 announcement](https://pydantic.dev/articles/pydantic-ai-v2)
- **ADK 2.17.0**: `to_mcp_server` exports a full `App` as an MCP server; McpToolset improvements — [ADK releases](https://github.com/google/adk-python/releases). Docs: "Connect to any Model Context Protocol server, or expose ADK tools over MCP" — [adk.dev](https://adk.dev/)
- **MAF**: MCP clients are a foundational building block, and trace context propagates to MCP servers via `params._meta` — [MS Learn overview](https://learn.microsoft.com/en-us/agent-framework/overview/), [MAF observability](https://learn.microsoft.com/en-us/agent-framework/agents/observability)
- **CrewAI**: MCP hardening through 2026 (cyclic JSON schemas, stdio env-leak prevention, per-request `httpx.Auth` signing in 1.15.48) — [CrewAI changelog](https://docs.crewai.com/edge/en/changelog)
- **Agno 3.0**: `CodeMode(tools=[...])` (IPython kernel), tool-result offloading over 16,000 chars to AgentFS, and media offloading to S3 or GCS. AgentOS serves agents "over REST, Slack, MCP, email, and iMessage" — [Agno v3.0.0](https://github.com/agno-agi/agno/releases/tag/v3.0.0), [Agno 3.0 post](https://www.agno.com/articles/agno-3-0)
- **smolagents**: tools from MCP servers, LangChain and HF Spaces — [smolagents docs](https://huggingface.co/docs/smolagents/index)
- **DSPy 3.5**: tools can return images and files as content parts; XMLAdapter is the new default output parsing, which changes prompts even with unchanged signatures — [DSPy 3.5.0](https://github.com/stanfordnlp/dspy/releases/tag/3.5.0)
- **Strands**: MCP, structured output and streaming in core — [Strands README](https://github.com/strands-agents/harness-sdk)

### Inferences
- "Code mode" (the model writes Python that calls tools as functions) appeared in Pydantic AI v2, Agno 3.0, OpenAI Agents SDK v1 alpha and smolagents CodeAgent. It is a 2026 trend. vian should treat it as an optional execution strategy that requires sandboxing.

### Gaps
- I did not verify LlamaIndex's 2026 MCP support details.

---

## 8. Observability and evals

### Takeaway
OpenTelemetry with GenAI semantic conventions is the norm. MAF, ADK, Pydantic AI (Logfire is OTel-native), CrewAI (spans, plus a Datadog guide) and Strands are all OTel-based, while LangGraph's first-class path is LangSmith. Built-in eval tooling exists in ADK (trajectory and response eval, user simulation), CrewAI (`crewai eval`, since Oct 2026), Agno (Control Plane evals), Strands (separate evals SDK), Pydantic (pydantic-evals) and LangSmith. DSPy is uniquely *optimization*-centric (GEPA, MIPROv2) rather than an observability tool.

### Cited Findings
- **MAF**: emits traces, logs and metrics per the OpenTelemetry GenAI Semantic Conventions via `configure_otel_providers()`; exporters are not installed by default — [MAF observability](https://learn.microsoft.com/en-us/agent-framework/tutorials/agents/enable-observability)
- **ADK**: OTel traces, metrics and logs export to Cloud Trace, Datadog, Arize or Langfuse. Evals score trajectories and responses, with criteria, user simulation and custom metrics (`agents-cli eval run`) — [adk.dev](https://adk.dev/)
- **Pydantic AI v2**: instrumentation defaults to version 5 with aggregated token-usage attributes. Logfire traces are used for agents that self-diagnose runs — [v2 announcement](https://pydantic.dev/articles/pydantic-ai-v2). Speakeasy notes it is "built on OpenTelemetry" — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison)
- **CrewAI**: 1.15.16 records the release on every span; 1.15.24 (2026-10-07) added `crewai eval` commands with per-run cost and time tracking; a Datadog guide was added in June 2026 — [CrewAI changelog](https://docs.crewai.com/edge/en/changelog). Built-in telemetry is anonymous usage data sent to CrewAI and is not a queryable trace store; disable it with `CREWAI_DISABLE_TELEMETRY=true` (vendor blog) — [OpenObserve](https://openobserve.ai/blog/instrument-crewai-opentelemetry/)
- **LangSmith**: Observability, Evaluation and Deployment are its three services — [LangChain changelog](https://changelog.langchain.com/announcements/product-naming-changes-langsmith-deployment-and-langsmith-studio)
- **Agno**: Control Plane covers "sessions, traces, evals, and usage metrics" — [Agno 3.0 post](https://www.agno.com/articles/agno-3-0)
- **DSPy 3.5**: RLM, Flex and GEPA graduated from experimental; MIPROv2 and BootstrapFewShot fixes landed. The upgrade guide says to re-evaluate and recompile optimized programs, because prompts and defaults changed — [DSPy 3.5.0](https://github.com/stanfordnlp/dspy/releases/tag/3.5.0), [DSPy upgrade guide](https://dspy.ai/current/community/upgrading-to-3-5/)
- **smolagents**: an MLflow integration doc was added in v1.25.0 (2026-05-14) — [smolagents releases](https://github.com/huggingface/smolagents/releases)
- **Strands**: tracing plus a separate `strands-agents/evals` SDK — [Strands README](https://github.com/strands-agents/harness-sdk)

### Inferences
- vian should emit OTel GenAI semantic-convention spans natively. That makes Logfire, Langfuse, Arize, Datadog and Phoenix all work without vendor lock-in. MAF's propagation of trace context into MCP `_meta` is a detail worth copying, and the same idea applies to A2A.

### Gaps
- I did not verify whether LangGraph emits OTel natively without LangSmith in 2026, or the details of LlamaIndex's 2026 observability.

---

## 9. Known weaknesses and common criticisms

### Takeaway
LangChain/LangGraph draws criticism for abstraction depth, a steep learning curve and deep stack traces. CrewAI draws criticism for unreliable hierarchical delegation, opaque abstractions, cost and default telemetry. MAF is young, Azure-first, and most connectors are still in beta. ADK's managed pieces are tied to GCP and many classifier and workflow features sit in "labs". Pydantic AI churns fast (now a 3-month no-break window between majors) and has a smaller ecosystem and no auth or RBAC. Agno and DSPy ship breaking majors with migrations. smolagents has stalled, and its local executor is not a sandbox. LlamaIndex Workflows lacks a built-in checkpointer.

### Cited Findings
- **LangGraph/LangChain**: one team said "LangChain's abstractions meant it often wasn't easy or possible to write the lower-level code they needed"; the framework has a steep learning curve and deep stack traces, and scored lowest on DX in one benchmark — [Speakeasy, 2026-11-09](https://www.speakeasy.com/blog/ai-agent-framework-comparison). Community reports cite stack traces through "15+ abstraction layers" and frequent breaking changes (older thread, anecdotal) — [Latenode community](https://community.latenode.com/t/what-are-the-current-limitations-of-using-langchain-and-langgraph-frameworks/39038). Checkpoint tables grow unbounded without pruning — [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/durable-execution). LangGraph 1.3.0 dropped Python 3.10 — [1.3.0 release](https://github.com/langchain-ai/langgraph/releases/tag/1.3.0)
- **CrewAI**: "Delegation in hierarchical crews is a known reliability issue"; abstractions are hard to debug; there is no built-in token budget — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). Issue #4783 was closed not_planned — [GitHub](https://github.com/crewAIInc/crewAI/issues/4783). A TDS analysis argues the manager-worker process doesn't behave as documented — [Towards Data Science](https://towardsdatascience.com/why-crewais-manager-worker-architecture-fails-and-how-to-fix-it/). There were breaking executor changes in 2026: `CrewAgentExecutor` was deprecated in 1.14.5 and removed in 1.15.29 (2026-10-23) — [CrewAI changelog](https://docs.crewai.com/edge/en/changelog)
- **MAF**: quickstarts default to Azure, there is no TypeScript, and "The current Python self-hosting packages are prerelease" — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). Most connectors and the A2A, Cosmos and hosting packages are beta or alpha; 1.0 itself shipped with breaking removals — [PACKAGE_STATUS.md](https://github.com/microsoft/agent-framework/blob/main/python/PACKAGE_STATUS.md), [1.0.0 notes](https://github.com/microsoft/agent-framework/releases/tag/python-1.0.0). Python 1.13 introduced "minor breaking changes" to checkpoint ordering — [MAF checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints). Pickle-based checkpoint serialization is a trust boundary — [MAF checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints)
- **ADK**: many concepts to learn; managed memory and one-command deploy depend on Google Cloud — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). Classifiers are experimental "labs"; resume isn't supported from the Web UI or CLI, and custom agents need manual checkpoint support — [ClassifierNode guide](https://github.com/google/adk-python/blob/main/docs/guides/labs/classifiers/classifier_node/index.md), [ADK resume](https://adk.dev/runtime/resume/)
- **Pydantic AI**: "no built-in auth or RBAC", no handoff lists, smaller ecosystem — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). The no-breaking-changes window between majors was cut from 6 to 3 months; the v2 OpenAI default switched to the Responses API — [v2 announcement](https://pydantic.dev/articles/pydantic-ai-v2). The durable wrappers (`TemporalAgent`, etc.) are deprecated after about a year — [durable docs](https://pydantic.dev/docs/ai/integrations/durable_execution/overview/)
- **Agno**: v3.0 requires a DB migration and removed features (the culture feature and `reasoning=True` on agents) — [Agno v3.0.0](https://github.com/agno-agi/agno/releases/tag/v3.0.0). Three majors in 19 months (Jan 2025, Sep 2025, Aug 2026) — GitHub API, [releases](https://github.com/agno-agi/agno/releases)
- **DSPy 3.5**: breaking; "changes prompts, defaults and integration APIs, even when your Signature stays the same"; CodeAct and ProgramOfThought were removed — [DSPy upgrade guide](https://dspy.ai/current/community/upgrading-to-3-5/), [3.5.0 release](https://github.com/stanfordnlp/dspy/releases/tag/3.5.0)
- **smolagents**: `LocalPythonExecutor` "is not a security sandbox". v1.25.0 fixed a remote-executor vulnerability and removed legacy pickle payloads — [PyPI/third-party summary](https://pypi.org/project/smolagents/). Only one bugfix release since 2026-05-29 — [GitHub releases](https://github.com/huggingface/smolagents/releases)
- **OpenAI Agents SDK**: provider lock-in via hosted tools; no graph or parallel nodes — [Speakeasy](https://www.speakeasy.com/blog/ai-agent-framework-comparison). v1 alpha has breaking changes, for example a default 10-model-call limit was introduced in alpha.5 and then removed in alpha.6 — [GitHub releases](https://github.com/openai/openai-agents-python/releases)
- **LlamaIndex Workflows**: "There's no built-in checkpointer"; resume is at-least-once; one unencodable value fails the whole `to_dict()` — [LlamaIndex durable workflows](https://developers.llamaindex.ai/python/workflows/durable_workflows/)

### Inferences
- Breaking-change churn is industry-wide in 2026. vian should own a stable internal interface and treat any framework it wraps as a replaceable adapter.

### Gaps
- There are no rigorous, independent 2026 benchmarks of framework reliability. Most criticism is practitioner blogs. The often-quoted "62% vs 54% LangGraph vs CrewAI success" figure could not be traced to a primary study.

---

## 10. Relevance to vian's known gaps (LLM-only model interface, single-vendor runtime, no durability)

### Takeaway
No existing framework is a turnkey "model-agnostic harness for LLMs *and* decision models". The best building blocks to study or borrow are: ADK 2.0's typed node graph with `ClassifierNode`/`BaseClassifier` (decision models as routing nodes); MAF's `CheckpointStorage` protocol and superstep checkpoints; LangGraph's checkpoint, replay and fork model and its checkpoint-conformance tests; Pydantic AI's Model/Provider/Profile split and its pluggable durable-engine capabilities; and Agno 3.0's DB-backed durable job queue with idempotency keys.

### Cited Findings
- ADK: "Everything is a Node"; typed ports validated at build time; per-node retries and timeouts — [Google Dev Blog](https://developers.googleblog.com/announcing-adk-for-java-20-graph-based-workflows-for-production-jvm-agents/). `BaseClassifier` returns probability distributions, and a "dedicated decision model can answer without generating text" — [ClassifierNode guide](https://github.com/google/adk-python/blob/main/docs/guides/labs/classifiers/classifier_node/index.md)
- MAF: three interchangeable stores behind one `CheckpointStorage` protocol; entry checkpoints make runs "replayable" — [MAF checkpoints](https://learn.microsoft.com/en-us/agent-framework/workflows/checkpoints)
- LangGraph: replay and fork semantics, plus a `checkpoint-conformance` package for third-party savers — [time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel), [repo libs](https://github.com/langchain-ai/langgraph/tree/main/libs)
- Pydantic AI: ten durable engines behind one capability interface; model and tool calls become journaled units — [durable docs](https://pydantic.dev/docs/ai/integrations/durable_execution/overview/); Model/Provider/Profile separation — [models overview](https://pydantic.dev/docs/ai/models/overview/)
- Agno: durable queue rows "survive crashes/restarts/deploys, executed by any replica", with `Idempotency-Key` dedupe — [Agno v3.0.0](https://github.com/agno-agi/agno/releases/tag/v3.0.0)
- MAF guidance: "If you can write a function to handle the task, do that instead of using an AI agent" — [MS Learn overview](https://learn.microsoft.com/en-us/agent-framework/overview/)

### Inferences
- **Gap 1, LLM-only model interface.** Define a `Model` protocol family keyed by I/O contract (generative chat, classifier → distribution, regressor, ranker, policy → action, rules → decision), not by vendor. The LLM adapter can follow Pydantic AI's Model/Provider/Profile split. Decision models should follow ADK's typed-question/distribution approach with build-time route validation. All of these should be usable as graph nodes, not only as tools.
- **Gap 2, single-vendor runtime.** Avoid frameworks whose GA surface is one cloud: MAF (GA only for OpenAI and Foundry) and ADK managed services (GCP). Owning the runtime and wrapping provider SDKs through adapters mirrors how Pydantic AI, Strands and LangChain stay neutral. Adapters for running a LangGraph, ADK or Pydantic AI agent *as a node* inside vian would let vian orchestrate across ecosystems, and A2A gives the same at the process boundary.
- **Gap 3, no durability.** Minimum viable: superstep or node-level checkpoints behind a pluggable storage protocol (in-memory, SQLite, Postgres), with resume-by-run-id, at-least-once semantics, idempotency keys, deterministic-replay rules, and replay and fork like LangGraph. Optional: a durable-engine adapter (Temporal or DBOS) in the Pydantic AI style for strict exactly-once journaling of model and tool calls. Also needed are typed suspend and resume for HITL (LangGraph interrupt plus Pydantic AI deferred-request pattern), checkpoint-format versioning (MAF 1.13 shows the cost of skipping it), and a safe serializer (avoid unrestricted pickle).
- If vian wraps a framework instead of building its own runtime, the strongest candidates on the evidence above are LangGraph (most mature durability and ecosystem, but heavy abstraction) and ADK 2.0 (closest to the "LLM + decision model nodes" vision, but GCP gravity and experimental classifiers). Pydantic AI plus a durable engine such as Temporal or DBOS is the strongest option for typed, provider-neutral design with industrial-grade durability, but its graph layer is less central.

### Gaps
- I found no public benchmarks comparing checkpoint overhead or latency across frameworks.
- I found no framework documentation on versioned non-LLM model registries or feature stores integrated into the agent runtime. This appears to be unaddressed territory.
