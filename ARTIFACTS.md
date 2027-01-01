# Artifacts for review

One dissection page per project, created 2026-12-21 from the landscape research.
Each page covers architecture, architectural decisions, AI capabilities, design
and API, pros, cons, use cases and what vian should take from it.

- Overall report: `reports/Agent harnesses and orchestrators.md`
- Page sources: `artifacts/<slug>/index.html`
- The artifacts are private to you until you share them from claude.ai.

## Running architecture docs

- [vian loop architecture](https://claude.ai/artifact/Xgd1oRFnQmo5tHwaYoej15): the loop's states, journal, crash handling, limits, long history, parallel actions, subagents and open decisions. Updated as decisions are made. Source: `artifacts/loop-architecture/index.html`.
- [vian journal design](https://claude.ai/artifact/ErHcbduwfkxWGwsPJ9ZYDm): the SQLite file that records every step of a run: tables, entries, saving, crash recovery, backups and open decisions. Source: `artifacts/journal/index.html`.
- [vian implementation plan](https://claude.ai/artifact/QdcXm2PSBNwf6WmLxypr6D): settings with an editor, the Python proof of concept and later port, program parts, tool descriptions, database layout, build order and commands. Source: `artifacts/implementation/index.html`.
- [vian loop comparison](https://claude.ai/artifact/MSmj5b6Dvor2RLHawpiihU): the proposed loop next to Claude Code, Codex, LangGraph, OpenHands and goose, checked 2026-12-31. Source: `artifacts/loop-comparison/index.html`.

## Explainers (loops and agent communication)

- [Agent loops explained](https://claude.ai/artifact/817dTb5J4Lxhk92pbB5sYz): how agent loops work, built up layer by layer, with 20 diagrams and a recommended loop for vian. Source: `reports/Agent loops explained.md`.
- [Agent communication explained](https://claude.ai/artifact/9y89dXYRsDiuKQn4suMxqr): MCP, A2A, multi-agent topologies, reliability and security, with 23 diagrams and a recommended design for vian. Source: `reports/Agent communication explained.md`.

## Python agent frameworks

| Project | Link | In one line |
|---|---|---|
| LangGraph | https://claude.ai/artifact/38JPrDiDHci5UKpfEqafbV | Step-based graph over versioned state channels, with a checkpoint after every step |
| Deep Agents | https://claude.ai/artifact/6TC1obzR179ha3fDnytodM | Middleware on LangGraph: virtual filesystem, sub-agents and compaction |
| Microsoft Agent Framework | https://claude.ai/artifact/94aqxvbedNSqJutE3Cteu4 | Checkpointed workflow engine; most provider connectors still beta |
| Google ADK | https://claude.ai/artifact/8aia98CmoEQ46AqFxXS3yr | Graph runtime with a typed classifier node (labs) and session event replay |
| Pydantic AI | https://claude.ai/artifact/Pqd8XfUzy8ggo6BwcMBASB | Cleanest multi-vendor model layer, `DecisionModel` interface, durability delegated to 10 engines |
| CrewAI | https://claude.ai/artifact/1NyCPJeYy7ZLiZFvv71erS | Flows wrapping role-play Crews; hierarchical delegation is the weak spot |
| Agno | https://claude.ai/artifact/QnZ3c9EC49sweeQ6TUVDQA | AgentOS runtime: each run is a DB row, with a durable queue and typed approvals |
| smolagents | https://claude.ai/artifact/DaEBBFWvBtBjgfSt9sHhMK | Reference code-as-action agent with swappable sandboxes; no durability |
| DSPy | https://claude.ai/artifact/YXArkySeSnnc2utogzmbfF | A compiler for LM programs (signatures and optimizers), not a runtime |
| LlamaIndex | https://claude.ai/artifact/CtcrDxrHcE7XjnjpCkYCQc | Event-driven Workflows engine whose control loop is a pure reducer over steps |

## Vendor and TypeScript SDKs

| Project | Link | In one line |
|---|---|---|
| OpenAI Agents SDK | https://claude.ai/artifact/MFq3eKpJUjMRMV1LoB5Knk | Thin runner loop; lock-in lives in the Responses API data format; v1 alpha embeds Codex |
| Claude Agent SDK | https://claude.ai/artifact/UHd8s7HbCe4BJSz3T35w1m | One Claude Code subprocess per session; best permission model; Claude-only |
| Strands Agents | https://claude.ai/artifact/TGPmJdhUR87AEJbojqsGRh | AWS loop where the model drives control flow; first-class `DecisionModel` |
| Bedrock AgentCore | https://claude.ai/artifact/FtXroHp6xEhBPn1aqYQtmh | AWS infrastructure around an agent: one microVM per session, 8-hour cap |
| Vercel AI SDK | https://claude.ai/artifact/1Ne1xzc38a3pRLkYoY5ptz | Versioned provider specs incl. `DecisionModelV4`; durable `WorkflowAgent` |
| Mastra | https://claude.ai/artifact/JcKDA7oUi79NAfpPXE8HmF | The agent loop is itself a workflow; classifiers built on AI SDK decisions |

## Model routing

| Project | Link | In one line |
|---|---|---|
| LiteLLM | https://claude.ai/artifact/LbSEojdERgZpPMLTWsQXpb | SDK plus proxy, Rust routing core; PyPI backdoor in March 2026 |
| OpenRouter | https://claude.ai/artifact/Y8PjfDDgZCfTv5gW2CaNTK | Model fallbacks, then provider routing; Stripe deal announced |
| Vercel AI Gateway | https://claude.ai/artifact/VY2vDBqx133tSbgymxUofk | Named routing configs, confidence-based decision fallbacks, automatic caching |

## Durable execution and compute

| Project | Link | In one line |
|---|---|---|
| Temporal | https://claude.ai/artifact/5yoEBYTNpdWcQzL7pAZS8r | Deterministic replay of workflow code over an event history; GA AI integrations |
| Restate | https://claude.ai/artifact/95FSi3QwtK4b4kMYPjN4TW | Single Rust binary journaling every step to its own log; BSL license |
| Inngest | https://claude.ai/artifact/L44djXD1w1i8PZCLompve6 | Server-owned step state calling stateless endpoints; SSPL server |
| DBOS | https://claude.ai/artifact/RHXwG5cAbBB5RSov8eJCnm | Postgres-only durable workflows as a library; strongest versioning |
| Hatchet | https://claude.ai/artifact/XQcXNFiWVvUYXC4oAFvR9J | Postgres task queue; durable tasks can be evicted and replayed |
| Ray | https://claude.ai/artifact/QgkAvCUeFgYrYPQgmNiHUH | Best for serving mixed models (LLM, classifier, RL); no durability |
| Trigger.dev | https://claude.ai/artifact/RhT7Fk3x5X7E6buxVAuY1t | Waitpoints and process checkpoints rather than a replay journal |
| Prefect | https://claude.ai/artifact/2S5kKyez8LjWN3LHvbqxmb | Orchestrator with durable bookkeeping; typed approval-input forms |

## Agent supervisors (incl. rex and herdr)

| Project | Link | In one line |
|---|---|---|
| herdr | https://claude.ai/artifact/VJw4N2V8Cf9gmDTXz6U8RX | Open-source Rust runtime that supervises unmodified coding-agent CLIs |
| Rex | https://claude.ai/artifact/EgzHCCLKnhGY8Ly8twzyv6 | Superlogical's terminal workspace (likely the "rex" you meant; please confirm) |
| cmux | https://claude.ai/artifact/XMEHWKWkBEnXLkkcvF12Wf | macOS terminal tracking agent state via hooks and resume commands |
| OpenAI Symphony | https://claude.ai/artifact/GqEYk8CyA83JY64q259WYb | Spec plus Elixir reference: one Codex session per tracker issue |
| Gas Town | https://claude.ai/artifact/5vyuf6Txt8u48T8R6v1F1d | Yegge's role-based multi-agent manager; now superseded by Gas City |
| OpenHands | https://claude.ai/artifact/TDGqdY328sU2HSRV37PEDP | Event-sourced agent SDK; interrupted tool calls are never re-run |
| Vibe Kanban | https://claude.ai/artifact/KtQ4SCxGqD4csF58LJN8gt | Local Rust server running agent CLIs in worktrees; approvals in memory |
| Claude Squad | https://claude.ai/artifact/CNVXcLCywoEqTPNEA7x1TE | tmux plus worktrees per agent; status guessed from screen hashes |

## Protocols and standards

| Project | Link | In one line |
|---|---|---|
| MCP | https://claude.ai/artifact/C6gBw16dGGA3G7H2sDvzBL | Stateless 2026 spec, typed tool outputs, Tasks extension; not a durability layer |
| A2A | https://claude.ai/artifact/Ff2BbCzCg9kyA7Tv3h5UEt | v1.0: Agent Cards, Task state machine, media-typed Parts |

## Model serving

| Project | Link | In one line |
|---|---|---|
| KServe | https://claude.ai/artifact/Rg27mKtDzgJxZ7UVHhRVo1 | Typed Open Inference Protocol for predictive models; separate LLM track |
| NVIDIA Dynamo | https://claude.ai/artifact/9zP1BVoXB52pQrfFewakxS | LLM-first serving with Triton for tensor models; resume from produced tokens |
| BentoML | https://claude.ai/artifact/WzGmCZdEff3pT4qwJRQ6eJ | Python type hints as the model contract for tensors and LLMs |

## Decision models and other model types

| Project | Link | In one line |
|---|---|---|
| Apache KIE | https://claude.ai/artifact/YGcvpS8M1TDaCfs5fTLgxG | Drools DMN decisions as deterministic tools agents can call |
| Seldon Core | https://claude.ai/artifact/J8ihSPiALNL57n6RAsQsxC | Kafka pipelines joining different model types over the inference protocol |
| AGNTCY | https://claude.ai/artifact/MrEV4MJMsX4PvfKrSU7A4e | Describes, signs and discovers agents (OASF, directory); does not run them |

## Observability and evals

| Project | Link | In one line |
|---|---|---|
| OTel GenAI conventions | https://claude.ai/artifact/JVH8Vy4SPjiW4g8ALKQZhC | Trace vocabulary for LLM, agent and tool calls; still "Development" |
| Langfuse | https://claude.ai/artifact/W7kkqgjbQ6Mf3Rp4LUUVf3 | MIT tracing and evals; S3-first ingestion; owned by ClickHouse |
| Arize Phoenix | https://claude.ai/artifact/TvcvqVjMJjmBZYyg9awUZC | Single-process tracing on OpenInference, which added a `DECISION` span kind |

## Blog reading list

Collected on 2026-12-24 with the Parallel Search API: 114 searches across the topics of the vian research, deduplicated to 708 posts.
Papers, GitHub repositories, social posts and reference docs are left out. ★ marks 127 posts from primary sources: the companies, teams and long-standing writers who build or study these systems. Read those first; the rest are practitioner write-ups of mixed quality.
Within each topic, ★ posts come first, then newest first. Dates are the publish dates the search API reported, where it had one.

[Harness engineering and what an agent is](#harness-engineering-and-what-an-agent-is) · [Agent loops and loop engineering](#agent-loops-and-loop-engineering) · [Inside coding agents](#inside-coding-agents-claude-code-codex-cursor-and-others) · [Long-running agents and outer loops](#long-running-agents-and-outer-loops) · [Thinking and reasoning inside the loop](#thinking-and-reasoning-inside-the-loop) · [Context engineering, compaction and memory](#context-engineering-compaction-and-memory) · [Designing tools for agents](#designing-tools-for-agents) · [Reliability](#reliability-retries-stuck-loops-failure-modes) · [Human in the loop](#human-in-the-loop-approvals-pause-and-resume) · [Durable execution for agents](#durable-execution-for-agents) · [Multi-agent systems and orchestration](#multi-agent-systems-and-orchestration) · [Agent communication protocols](#agent-communication-protocols-mcp-a2a-ag-ui) · [Agent security](#agent-security) · [Model routing and LLM gateways](#model-routing-and-llm-gateways-model-agnostic-infrastructure) · [Decision models and non-LLM models in agents](#decision-models-and-non-llm-models-in-agents) · [Evaluating agents](#evaluating-agents) · [Observability and tracing](#observability-and-tracing) · [Agent frameworks](#agent-frameworks-design-notes-and-comparisons) · [Running many agents](#running-many-agents-herdr-rex-and-terminal-supervisors)

### Harness engineering and what an agent is

46 posts.

- ★ [What agents do when you're not looking](https://www.thoughtworks.com/insights/blog/generative-ai/what-agents-do-when-you-arent-looking) — thoughtworks.com, 2026-12-15
- ★ [The harness is a product](https://www.thoughtworks.com/en-us/insights/blog/generative-ai/harness-is-a-product) — thoughtworks.com, 2026-11-04
- ★ [The Agent Harness: What it is and Two Ways to Build One - InfoQ](https://www.infoq.com/articles/agent-harness-build-one?topicPageSponsorship=b515a903-63ec-45c7-8206-1ce34952fdf9) — infoq.com, 2026-09-25
- ★ [What is an AI agent?](https://www.langchain.com/blog/what-is-an-agent?from=bd_signal) — langchain.com, 2026-08-01
- ★ [Stop Overengineering Your Agent Harness – O’Reilly](https://www.oreilly.com/radar/stop-overengineering-your-agent-harness) — oreilly.com, 2026-07-22
- ★ [Agent Harness Engineering](https://addyosmani.com/blog/agent-harness-engineering) — addyosmani.com, 2026-04-19
- ★ [Agentic Engineering: How Swarms of AI Agents Are Redefining Software Engineering](https://langchain.com/blog/agentic-engineering-redefining-software-engineering) — langchain.com, 2026-04-17
- ★ [Better Harness: A Recipe for Harness Hill-Climbing with Evals](http://blog.langchain.com/better-harness-a-recipe-for-harness-hill-climbing-with-evals) — blog.langchain.com, 2026-04-08
- ★ [Harness engineering for coding agent users](https://martinfowler.com/articles/harness-engineering.html) — martinfowler.com, 2026-04-02
- ★ [The Anatomy of an Agent Harness](https://blog.langchain.com/the-anatomy-of-an-agent-harness) — blog.langchain.com, 2026-03-11
- ★ [Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering?aid=rec8Ycuaj7w08hI9d) — openai.com, 2026-02-11
- ★ [Making friends with agents: A mental model for Agentic AI applications](https://temporal.io/blog/a-mental-model-for-agentic-ai-applications) — temporal.io, 2025-06-04
- ★ [12 Factor Agents](http://humanlayer.dev/blog/12-factor-agents) — humanlayer.dev, 2025-04-03
- ★ [Building effective AI agents](https://www.anthropic.com/engineering/building-effective-agents) — anthropic.com, 2024-12-19
- [Agent, automation, subagents, orchestration, and harness: what each one means](https://builder.aws.com/content/3NgzRZGZdMcsKa3aPF0l3atianZ/agent-automation-subagents-orchestration-and-harness-what-each-one-actually-is) — builder.aws.com, 2026-12-19
- [Agentic Development, Part 1: Inside the Loop - Surya Rao Rayarao Blog](https://blog.suryarao.in/2026/12/11/agentic-development-1-inside-the-loop) — blog.suryarao.in, 2026-12-11
- [Understanding Agentic AI: From LLMs to Autonomous Agents](https://builder.aws.com/content/3NJueo1MVWL0GONgKxG5PcaNhrR/understanding-agentic-ai-from-llms-to-autonomous-agents) — builder.aws.com, 2026-12-11
- [The Great Unharnessing — Iddo Gino](https://iddogino.com/writing/the-great-unharnessing) — iddogino.com, 2026-12-03
- [Harness Engineering 2.0 for Coding Agents – Rajiv Shah - rajistics blog](http://rajivshah.com/blog/building-a-better-ai-agent.html) — rajivshah.com, 2026-11-28
- [Best practices for building agentic AI applications with Foundry Agent Service](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/best-practices-for-building-agentic-ai-applications-with-foundry-agent-service/4571094) — techcommunity.microsoft.com, 2026-11-11
- [Beyond Coding Assistants: The Engineering Behind Reliable AI Agents](https://clinford.dev/blog/agentic-engineering-reliable-ai-agents) — clinford.dev, 2026-11-10
- [A Software Engineer’s Guide to Agents — Shane Hobson](https://shanehobson.me/blog/a-software-engineers-guide-to-agents) — shanehobson.me, 2026-10-22
- [Harness Engineering, Part 1: The Model Is Not the Agent — Oguzhan Ozturk](https://oguzhanozturk.dev/blog/harness-engineering-what-a-harness-is) — oguzhanozturk.dev, 2026-10-13
- [Harness Engineering: What We Learnt Building AI Agents](https://winder.ai/harness-engineering) — winder.ai, 2026-10-11
- [Harness engineering: the model plus everything around it](https://mayurpatil.ai/writing/harness-engineering) — mayurpatil.ai, 2026-10-06
- [A close reading of the Anthropic blog: three statements on building effective agents｜HYD](https://hydblog.xyz/en/2026/10/03/anthropic-agent-engineering-three-essays) — hydblog.xyz, 2026-10-03
- [On the Evaluation of Agent Harnesses](https://blog.debargha.com/essays/on-agent-harnesses) — blog.debargha.com, 2026-10-01
- [Designing an agent harness: from task to architecture](https://slavadubrov.com/blog/2026/09/28/first-langchain-agent-harness) — slavadubrov.com, 2026-09-28
- [Building an agent harness that survives production](https://blogs.oracle.com/developers/building-an-agent-harness-that-survives-production) — blogs.oracle.com, 2026-09-03
- [The Harness is the Product](https://builder.aws.com/content/3IS39SjCrpN9KHPrGvLVxvWxL5t) — builder.aws.com, 2026-09-01
- [Agentic Engineering: Beyond Prompt Engineering](https://iborn.net/blog/agentic-engineering-building-the-system-around-the-model) — iborn.net, 2026-08-19
- [The Anatomy of an Agentic Harness — Akshansh Bhatt](https://www.akshansh.me/blog/anatomy-of-an-agentic-harness) — akshansh.me, 2026-08-07
- [Two reading lists on agent engineering - roselabs](https://blog.roselabs.io/posts/two-reading-journeys) — blog.roselabs.io, 2026-07-21
- [AI Agents Explained: How to Build with Them Safely](https://www.docker.com/blog/what-are-ai-agents) — docker.com, 2026-07-16
- [Evolving Agentic Engineering at Prisma](https://blog.prisma.io/blog/evolving-agentic-engineering-at-prisma) — blog.prisma.io, 2026-06-22
- [Engineering the Agentic SDLC](http://www.optiver.com/insights/technology-blog/engineering-the-agentic-sdlc) — optiver.com, 2026-06-22
- [Agentic Engineering - by Neo Kim and Paul Hoekstra](https://newsletter.systemdesign.one/p/agentic-engineering?action=share) — newsletter.systemdesign.one, 2026-06-17
- [What an Agent Actually Is](https://raskell.io/articles/what-an-agent-actually-is) — raskell.io, 2026-06-02
- [Agentic Engineering, Part 1: Building your AI harness — PBLD](https://pbld.ai/blog/agentic-engineering-part-1-building-your-ai-harness) — pbld.ai, 2026-05-22
- [Designing an Agentic Platform: The Infrastructure That Makes Agents Work](https://www.mongodb.com/company/blog/technical/designing-an-agentic-platform-infrastructure-that-makes-agents-work) — mongodb.com, 2026-04-23
- [Building High-Performance Agentic Systems](https://techcommunity.microsoft.com/blog/azuredevcommunityblog/building-high-performance-agentic-systems/4497391) — techcommunity.microsoft.com, 2026-03-05
- [Demystifying AI agents - Amazon Science](https://www.amazon.science/blog/demystifying-agents) — amazon.science, 2025-10-16
- [The canonical agent architecture: A while loop with tools - Blog - Braintrust](http://www.braintrust.dev/blog/agent-while-loop) — braintrust.dev, 2025-08-07
- [Six Principles for Production AI Agents - Neon](https://neon.com/blog/six-principles-for-production-ai-agents) — neon.com, 2025-07-28
- [Agentic Engineering: Building Reliable Software With AI Agents](https://davidkaya.com/blog/agentic-engineering) — davidkaya.com
- [Agentic engineering: the series map and how to read it](http://memo.d.foundation/agentic-engineering-series) — memo.d.foundation

### Agent loops and loop engineering

35 posts.

- ★ [The Art of Loop Engineering](https://blog.langchain.dev/the-art-of-loop-engineering) — blog.langchain.dev, 2026-06-16
- [Agent 工程实战（四）：多步工具调用什么时候该停？](https://jerryluo.com/2026/12/14/agent-engineering-04-when-to-stop) — jerryluo.com, 2026-12-14
- [Tokens In, Tokens Out, or What the Loop Adds](https://monad.hu/posts/checks-inside-the-agent-loop) — monad.hu, 2026-12-10
- [Closing the loop: a program that improves an agent harness](https://slavadubrov.com/blog/2026/11/26/closing-the-loop-agent-harness) — slavadubrov.com, 2026-11-26
- [Loop Engineering in Production: The Loops We Run and What Stops Them](https://vindler.solutions/blog/loop-engineering-in-production) — vindler.solutions, 2026-11-25
- [Build an AI Agent from Scratch: The Loop and Its Guards](https://khalidaboubakr.com/blog/production-ai-agent-loop-from-scratch) — khalidaboubakr.com, 2026-11-11
- [The agent loop: model, tool, result, repeat — Cagatay Cali](https://cagatay.my/blog/the-agent-loop) — cagatay.my, 2026-11-10
- [Open, closed, inner, outer: the loops around a coding agent](https://dagu.sh/blog/loops-around-a-coding-agent) — dagu.sh, 2026-11-06
- [Inside Pi: The Agent Loop](https://hanyuliu.me/posts/inside-pi-the-agent-loop) — hanyuliu.me, 2026-11-05
- [Loop Engineering: How to Design Agent Loops That Stop](https://aelsha.com/insights/loop-engineering) — aelsha.com, 2026-11-04
- [How the Strands Agent Loop Actually Works](https://builder.aws.com/content/3LdLIKF4QRX5tQAloHWqkS7Rr2u/how-the-strands-agent-loop-actually-works) — builder.aws.com, 2026-11-04
- [Loop engineering: when an agent should stop](https://mayurpatil.ai/writing/loop-engineering) — mayurpatil.ai, 2026-11-04
- [Loop engineering: how to build AI agent loops that stop](https://bigcircle.ai/guides/loop-engineering) — bigcircle.ai, 2026-11-01
- [The Agent Loop: How Coding Agents Execute Model Responses](https://fusheng-ji.github.io/blog/posts/harness-runtime-loop) — fusheng-ji.github.io, 2026-10-22
- [Reliability at the core: five ground rules for building an agent loop — Dragos Bilaniuc](https://dbln.me/blog/5-rules-for-building-reliable-ai-agents) — dbln.me, 2026-10-14
- [Loop Engineering: Designing the Loops Around a Model](https://akshayshinde.com/blog/loop-engineering) — akshayshinde.com, 2026-10-04
- [Engineering Reliable Agentic Loops in Production](https://sameerkumar.dev/blog/engineering-reliable-agentic-loops-in-production) — sameerkumar.dev, 2026-09-17
- [What an Agent Harness Needs Before Production: Eleven Failures and the Part That Stops Each – C4: Container, Code, Cloud & Context](https://www.dataa.dev/2026/09/15/agent-harness-production-eleven-failures) — dataa.dev, 2026-09-15
- [QQ 飞车 Agentic 研发转型过程中的Loop Engineering - InfoQ](https://www.infoq.cn/article/ifpS7rhLq24FjWYM6IqW) — infoq.cn, 2026-09-15
- [Loop engineering: stop prompting, start looping](https://blog.postman.com/loop-engineering-stop-prompting-start-looping) — blog.postman.com, 2026-09-08
- [An agent tool-use loop from scratch: states and stop rules](https://matrixcognition.com/posts/agent-tool-use-loop.html) — matrixcognition.com, 2026-09-08
- [从零实现 ReAct Agent：原理、代码与工程实践 — Cheng Cui](https://zhangthird.github.io/research/react-agent-loop) — zhangthird.github.io, 2026-08-21
- [Seams & Turns: Reverse-Engineering a Production Agent Harness — Sonu Jha](https://skj092.github.io/blog/2026/08/15/seams-and-turns-building-an-agent-harness) — skj092.github.io, 2026-08-15
- [From chat to agent: tool loops and collapse breakers](https://kaguc.com/blog/agent-loop) — kaguc.com, 2026-07-29
- [Harness Engineering for AI Agents: Designing Control Loops](https://slavadubrov.com/blog/2026/07/22/ai-agent-harness-engineering) — slavadubrov.com, 2026-07-22
- [Harness engineering for AI agents: designing the loop ...](https://slavadubrov.github.io/blog/2026/07/22/ai-agent-harness-engineering) — slavadubrov.github.io, 2026-07-22
- [Loop Engineering in Production: Putting AI Agents on Call — Inside Atlan Blog](https://blog.atlan.com/engineering/loop-engineering-in-production-putting-ai-agents-on-call) — blog.atlan.com, 2026-07-17
- [One exit is a hope: bounding an agent loop yourself — Subrata Mondal](https://www.subrata.cloud/blog/bounding-an-agent-loop) — subrata.cloud, 2026-06-26
- [Agent Harnesses and Loop Engineering](https://jongkwan.dev/en/posts/agent-harness-loop-engineering) — jongkwan.dev, 2026-06-18
- [Building the Production Agent Loop](https://aiinpracticehub.com/articles/building-the-production-agent-loop) — aiinpracticehub.com, 2026-06-17
- [The Agent Loop Decoded](https://blogs.oracle.com/developers/the-agent-loop-decoded-three-levels-every-agent-engineer-must-know?SC=:ad:nw:op:awr:a_emea::RC_DEVT260603P00041:Om&source=:ad:nw:op:awr:a_emea::RC_DEVT260603P00041:Om) — blogs.oracle.com, 2026-06-11
- [The Anatomy of an Agent Loop](https://stevekinney.com/writing/agent-loops) — stevekinney.com, 2026-03-19
- [Designing Loops](https://agentic-engineering.swmansion.com/becoming-productive/designing-loops) — agentic-engineering.swmansion.com
- [Building an AI agent from scratch: the loop and tool design](https://diffox.ai/blog/build-ai-agent-from-scratch) — diffox.ai
- [02 — The Agent Loop](https://ghdaru.github.io/harness_engineering/en/02-agent-loop.html) — ghdaru.github.io

### Inside coding agents (Claude Code, Codex, Cursor and others)

29 posts.

- ★ [Improved token efficiency for longer agent runs](https://cursor.com/blog/improved-token-efficiency) — cursor.com, 2026-09-23
- ★ [Continually improving our agent harness](https://cursor.com/blog/continually-improving-agent-harness) — cursor.com, 2026-04-30
- ★ [Seeing like an agent: how we design tools in Claude Code](https://claude.com/blog/seeing-like-an-agent) — claude.com, 2026-04-10
- ★ [Minions: Stripe’s one-shot, end-to-end coding agents—Part 2](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2) — stripe.dev, 2026-02-19
- ★ [How Codex is built - by Gergely Orosz](https://newsletter.pragmaticengineer.com/how-codex-is-built) — newsletter.pragmaticengineer.com, 2026-02-17
- ★ [Towards self-driving codebases](https://cursor.com/blog/self-driving-codebases) — cursor.com, 2026-02-05
- ★ [Unlocking the Codex harness: how we built the App Server](https://openai.com/index/unlocking-the-codex-harness) — openai.com, 2026-02-04
- [Harness Engineering Dissected: 11 Coding Agents Studied](https://www.ahood.dev/blog/harness-engineering-eleven-coding-agents) — ahood.dev, 2026-11-18
- [AI Agent Tool Calling: How Harnesses Design Tools](https://harnesslab.co/blog/ai-agent-tool-design) — harnesslab.co, 2026-11-15
- [Context Engineering for Agents: What Harnesses Do](https://harnesslab.co/blog/context-engineering-agents) — harnesslab.co, 2026-11-15
- [Agent Harness Architecture: The 8 Layers Explained](https://harnesslab.co/blog/agent-harness-layers) — harnesslab.co, 2026-11-15
- [The coding-agent harness: how OpenCode, Cursor, and the others are built — Stuzhuk Lab — Chemistry of Code](https://stuzhuk.page/blog/coding-agent-architecture) — stuzhuk.page, 2026-11-01
- [The subsystems of a harness, according to a source-code study of 11 agents](https://web3web.com.br/en/blog/subsistemas-harness-estudo-codigo-11-agentes) — web3web.com.br, 2026-10-27
- [Coding-agent harnesses, taken apart: Codex, Claude Code, Cursor, OpenCode, Aider, Goose, Cline and T3 Code](https://loams.dev/blog/coding-agent-harnesses) — loams.dev, 2026-10-18
- [Open-Source Agent Architecture & Design - Daniel Lopes](https://journal.daniellopes.dev/p/anatomy-and-architectures-of-open-source-agents) — journal.daniellopes.dev, 2026-10-12
- [从 Claude Code 到 Codex：聊聊 Coding Agent 的 Harness-51CTO.COM](https://www.51cto.com/article/857765.html) — 51cto.com, 2026-10-10
- [Harness engineering: how 11 coding agents are built (paper)](https://academy.codearia.com/en/articles/harness-engineering-coding-agents-source-study) — academy.codearia.com, 2026-10-06
- [拆开 Claude Code、Codex 等 11 个 coding agent：没有一个用 LangChain，也没有一个用向量检索代码 - 掘金](https://juejin.cn/post/7692705360348217379) — juejin.cn, 2026-10-06
- [Claude Code、Codex、Hermes、Piなど11のCoding Agentから見る「Agent Harness」の設計原則](https://zenn.dev/ryodev/articles/3dbd9d26e3a094) — zenn.dev, 2026-10-04
- [How Coding Agents Work: Claude Code and Cursor, from Their Documentation](https://residual-stream.lvtan71.workers.dev/posts/how-coding-agents-work) — residual-stream.lvtan71.workers.dev, 2026-10-02
- [OpenAI Codex Harness 架构深度拆解：Agent 循环、上下文管理与长期记忆源码解析 - 与非网](https://www.eefocus.com/article/2086782.html) — eefocus.com, 2026-09-14
- [Dismantling the Harness: How I Reverse Engineered What Coding Agents Do Under the Hood](https://abpatramsft.github.io/abhishekp/2026/09/02/dismantling-the-harness) — abpatramsft.github.io, 2026-09-02
- [Three Agent Harnesses, One Loop](https://harrisonsec.com/blog/three-harnesses-one-loop) — harrisonsec.com, 2026-09-01
- [コーディングエージェント7実装のソースを全部読んだ](https://zenn.dev/waribashi/articles/agent-harness-01-overview) — zenn.dev, 2026-08-25
- [Inside 13 Coding Agents: Control Loops, Tools, and Tradeoffs](https://www.benrombaut.ca/blog/coding-agent-architectures) — benrombaut.ca, 2026-03-19
- [Anatomy of Agentic Coding Systems: What Claude Code, Cursor, OpenCode, and OpenClaw Actually Share](https://kuanglixie.github.io/posts/2026-03-06-anatomy-of-agentic-coding-systems) — kuanglixie.github.io, 2026-03-06
- [How Claude Code Works](http://ai.engineer/talks/RFKCzGlAU6Q-claude-code-works) — ai.engineer, 2025-10-20
- [Agent Harness Anatomy #5: Codex CLI — the sandbox-first agent that speaks one wire protocol](https://dpsm.github.io/agent-harness-anatomy/codex) — dpsm.github.io
- [Harness Engineering: How Production Coding Agents Are Built](https://trishampatil.com/engineering/harness-engineering) — trishampatil.com

### Long-running agents and outer loops

29 posts.

- ★ [Building Persistent Agents](https://www.langchain.com/blog/building-persistent-agents) — langchain.com, 2026-12-08
- ★ [How to Build Durable Agentic Systems with Google Antigravity: From Instructions to Loops](https://cloud.google.com/blog/topics/developers-practitioners/how-to-build-durable-agentic-systems-with-google-antigravity-from-instructions-to-loops) — cloud.google.com, 2026-11-18
- ★ [Building always-on agents: agentic AI architecture](http://claude.com/resources/articles/building-always-on-agents) — claude.com, 2026-11-13
- ★ [Agents Are Going Async](https://www.langchain.com/blog/agents-are-going-async) — langchain.com, 2026-11-05
- ★ [Practical Loop Engineering](https://addyosmani.com/blog/practical-loop-engineering) — addyosmani.com, 2026-08-14
- ★ [What is “loop engineering?” - by Gergely Orosz](https://newsletter.pragmaticengineer.com/p/what-is-loop-engineering) — newsletter.pragmaticengineer.com, 2026-07-14
- ★ [Loop engineering: Getting started with loops](https://claude.com/blog/getting-started-with-loops?ref=jacknjoroge.com) — claude.com, 2026-06-30
- ★ [Loop Engineering – O’Reilly](https://www.oreilly.com/radar/loop-engineering) — oreilly.com, 2026-06-22
- ★ [Long-running Agents](https://addyosmani.com/blog/long-running-agents) — addyosmani.com, 2026-04-28
- ★ [The Runtime Behind Production Deep Agents](https://www.langchain.com/blog/runtime-behind-production-deep-agents) — langchain.com, 2026-04-20
- ★ [Running Subagents in the Background](https://blog.langchain.com/running-subagents-in-the-background) — blog.langchain.com, 2026-04-16
- ★ [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps?text=1) — anthropic.com, 2026-03-24
- ★ [Long-running Claude (Anthropic research)](https://www.anthropic.com/research/long-running-Claude?vno=z7) — anthropic.com, 2026-03-23
- ★ [Building a C compiler with parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler) — anthropic.com, 2026-02-05
- ★ [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents) — cursor.com, 2026-01-14
- ★ [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) — anthropic.com, 2025-11-26
- [Long-Running Agents Should Be Built to Be Interrupted](https://www.ddhigh.com/en/2026/12/23/agent-long-running) — ddhigh.com, 2026-12-23
- [How Shelley Handles Asynchronous Tool Calls - exe.dev blog](https://blog.exe.dev/async-tools) — blog.exe.dev, 2026-12-21
- [My coding agents spent half their time waiting](https://chabot.dev/blog/my-coding-agents-spent-half-their-time-waiting) — chabot.dev, 2026-10-29
- [Keeping a shared event loop fast across sixty agents](https://chabot.dev/blog/keeping-a-shared-event-loop-fast-across-sixty-agents) — chabot.dev, 2026-10-17
- [What six months of running persistent agents taught me](https://ouro.foundation/blog/running-a-fleet-of-persistent-agents) — ouro.foundation, 2026-09-22
- [Long-running agents beyond prompt engineering – n8n Blog](https://blog.n8n.io/long-running-agents-beyond-prompt-engineering) — blog.n8n.io, 2026-08-31
- [Sleeping at Scale](https://buildkite.engineering/sleeping-at-scale) — buildkite.engineering, 2026-08-19
- [The 30-Hour Agent Is an Infrastructure Problem. — Sugeerth Murugesan](https://sugeerth.github.io/blog/agent-loop-infra) — sugeerth.github.io, 2026-08-02
- [Building Durable Loops with Conductor, Part 1: Why Agentic Loops, and Why Now? — Orkes](https://content.orkes.io/blog/building-durable-loops-with-conductor-part-1) — content.orkes.io, 2026-06-30
- [Autonomous agents that sleep — Vitalii Elenhaupt](https://veelenga.github.io/autonomous-agents-that-sleep) — veelenga.github.io, 2026-06-05
- [Long-Running AI Agent Runtime: Sessions and Checkpoints](https://slavadubrov.com/blog/2026/05/26/ai-agent-runtime) — slavadubrov.com, 2026-05-26
- [Long-Running AI Agent Runtime in 2026: Sessions, Sandboxes ...](https://slavadubrov.github.io/blog/2026/05/26/ai-agent-runtime) — slavadubrov.github.io, 2026-05-26
- [Long Running Agent Engineering — Nicolas Bustamante](https://nicolasbustamante.com/blog/long-running-agent-engineering) — nicolasbustamante.com, 2026-05-12

### Thinking and reasoning inside the loop

34 posts.

- ★ [Controlling Reasoning Effort in LLMs](https://magazine.sebastianraschka.com/p/controlling-reasoning-effort-in-llms?isFreemail=true&post_id=207499060&publication_id=1174659&r=37qtv&triedRedirect=true) — magazine.sebastianraschka.com, 2026-07-18
- ★ [Improving Deep Agents with harness engineering - LangChain](https://www.langchain.com/blog/improving-deep-agents-with-harness-engineering) — langchain.com, 2026-02-17
- ★ [Interleaved Thinking Unlocks Reliable MiniMax-M2 Agentic Capability - MiniMax News](https://www.minimax.io/news/why-is-interleaved-thinking-important-for-m2) — minimax.io, 2025-11-03
- ★ [Why We Think](https://lilianweng.github.io/posts/2025-05-01-thinking) — lilianweng.github.io, 2025-05-01
- ★ [The "think" tool: Enabling Claude to stop and think](https://www.anthropic.com/engineering/claude-think-tool) — anthropic.com, 2025-03-20
- [Your agent can lose reasoning_content without an error](https://manthanlabs.io/blog/reasoning-content-round-trip-agents) — manthanlabs.io, 2026-12-20
- [Passing reasoning back: thinking blocks, reasoning items and thought signatures in agent loops](https://agenttoolbox.net/blog/passing-reasoning-back-in-agent-loops) — agenttoolbox.net, 2026-12-13
- [Reasoning Models and Extended Thinking in Agent Loops - kindatechnical()](https://kindatechnical.com/agentic-ai/chain-of-thought-and-step-by-step-reasoning) — kindatechnical.com, 2026-11-19
- [My Biggest Engineering Work: Building a Harness From Scratch](https://manuotel.com/blog/building-a-harness-from-scratch) — manuotel.com, 2026-11-05
- [Reasoning Models Stuck Thinking During Tool Calls: Budgets and Parsers - Big Iron](https://www.bigiron.cc/guides/reasoning-models-stuck-thinking-during-tool-calls-budgets-and-parsers) — bigiron.cc, 2026-11-03
- [Chain of Thought and Reasoning Models, Explained](https://www.trefon.com/notes/reasoning-chain-of-thought) — trefon.com, 2026-10-27
- [Azure Encrypted Reasoning Replay Tests — TR Notes](https://www.xiaohei.co/articles/azure-encrypted-reasoning) — xiaohei.co, 2026-10-26
- [Understanding Thinking Effort in AI Agents: What Developers Need to Know](https://hdquangsgt.github.io/blog/understanding-thinking-effort-in-ai-agents) — hdquangsgt.github.io, 2026-10-22
- [When reasoning models help (and waste tokens) in agent loops](https://agenttoolbox.net/blog/reasoning-models-in-agent-loops) — agenttoolbox.net, 2026-10-19
- [How Reasoning Models Work: Test-Time Compute](https://thinkidiot.com/blog/reasoning-models-chain-of-thought-test-time-compute) — thinkidiot.com, 2026-10-19
- [Inside Agentic AI Workloads](https://gimletlabs.ai/blog/inside-agentic-ai-workloads) — gimletlabs.ai, 2026-10-13
- [Agent Architectures: ReAct, Plan-and-Execute and Reflection, Compared](https://residual-stream.lvtan71.workers.dev/posts/agent-architectures-react-plan-reflection) — residual-stream.lvtan71.workers.dev, 2026-10-02
- [ReAct Pattern Revisited, in depth: native and parallel tool calls, reasoning models, the token economics of the loop and when a workflow should replace it — Belgavi.AI Lab](http://aicassindra.com/blogs/agents/react_pattern_revisited.html) — aicassindra.com, 2026-10-01
- [Reliable Reasoning, Part 1](https://patrickcannon.cc/blog/reliable-reasoning-part-1) — patrickcannon.cc, 2026-09-18
- [The Thinking Tax: Controlling Reasoning Cost in Local Agent Loops](https://aiclearinghouse-site.vercel.app/blog/reasoning-thinking-tax-local-agent-loops) — aiclearinghouse-site.vercel.app, 2026-08-26
- [Reasoning Effort Is Not a Free Upgrade for Tool-Heavy Agents](https://productionnotes.dev/blog/reasoning-effort-is-not-a-free-upgrade) — productionnotes.dev, 2026-08-12
- [Interleaved Thinking and Tool Use in Claude](https://multigrid.ai/learn/claude-interleaved-thinking-tool-use) — multigrid.ai, 2026-08-11
- [Scaling Test-Time Compute in Search Mode - weaviate.io](https://weaviate.io/blog/search-mode-effort) — weaviate.io, 2026-08-11
- [The Reasoning Sink Hypothesis – Jonathan Chang’s Blog](https://jonathanc.net/blog/reasoning-sink-hypothesis) — jonathanc.net, 2026-06-16
- [Let’s talk about encrypted reasoning – A Few Thoughts on Cryptographic Engineering](https://blog.cryptographyengineering.com/2026/05/29/fooling-around-with-encrypted-reasoning-blobs) — blog.cryptographyengineering.com, 2026-05-29
- [Reasoning models plus tools: agentic workflows and function calling](https://ironclad.academy/ai-engineering/articles/reasoning-models-tool-use-agents) — ironclad.academy, 2026-05-09
- [Test-Time Cognition for Agentic Tasks](https://voaige.com/research/test-time-cognition-for-agentic-tasks) — voaige.com, 2026-04-08
- [Agent Reasoning: The Thinking Layer](https://blogs.oracle.com/developers/agent-reasoning-the-thinking-layer) — blogs.oracle.com, 2026-03-25
- [Test-Time Compute Orchestration for SWE-bench with AI21 Maestro](https://www.ai21.com/blog/test-time-compute-swe-bench) — ai21.com, 2026-01-07
- [Kimi K2 Thinking Outperforms Proprietary Models With New Techniques for Agentic Tool Use](https://www.deeplearning.ai/the-batch/kimi-k2-thinking-outperforms-proprietary-models-with-new-techniques-for-agentic-tool-use) — deeplearning.ai, 2025-11-19
- [Thinking Deeper in Gemini](http://ai.engineer/talks/8EQo4J2BWKw-thinking-deeper-in-gemini) — ai.engineer, 2025-05-20
- [Reasoning travels with its tool call — When the History Won't Fit](https://insanalytics.github.io/agentic-ai-course/04-context-and-memory/04-when-the-window-fills/04-reasoning-travels-with-its-tool-call) — insanalytics.github.io
- [Humans Still Beat AI in the Long Horizon: Revisiting Test-Time Scaling in the Agent Era](https://joyemang33.github.io/blog/2026/humans-dont-just-sample) — joyemang33.github.io
- [Planning and Reasoning in Agents — Nick Gustafson](https://thegustafson.com/blog/planning-and-reasoning) — thegustafson.com

### Context engineering, compaction and memory

43 posts.

- ★ [Agent Memory: 4 Designs Tested Across 12 Sessions](https://openrouter.ai/blog/agent-memory) — openrouter.ai, 2026-12-04
- ★ [Context Rot: Why Your AI Agent Gets Worse in Long Sessions](https://openrouter.ai/blog/context-rot) — openrouter.ai, 2026-12-01
- ★ [Context rot in AI agents: How to recognize and fix it](https://www.thoughtworks.com/insights/blog/generative-ai/what-is-context-rot) — thoughtworks.com, 2026-11-05
- ★ [MemCurrent: Designing Persistent Memory for Production Agents](https://www.databricks.com/blog/memcurrent-designing-persistent-memory-production-agents) — databricks.com, 2026-10-20
- ★ [Context Engineering with Deep Agents: How To Remember Without Keeping Everything In Context](https://blog.langchain.com/context-engineering-deep-agents-remember) — blog.langchain.com, 2026-10-14
- ★ [How to Build Memory into AI Agents](https://blog.langchain.dev/how-to-give-your-agent-memory) — blog.langchain.dev, 2026-06-24
- ★ [Autonomous context compression](https://blog.langchain.com/autonomous-context-compression) — blog.langchain.com, 2026-03-11
- ★ [Context Management for Deep Agents](https://blog.langchain.com/context-management-for-deepagents) — blog.langchain.com, 2026-01-28
- ★ [Effective context engineering for AI agents](http://anthropic.com/engineering/effective-context-engineering-for-ai-agents) — anthropic.com, 2025-09-29
- ★ [Context Engineering](https://blog.langchain.dev/context-engineering-for-agents) — blog.langchain.dev, 2025-07-02
- [AI agent memory design: A retrieval and lifecycle problem](http://www.elastic.co/search-labs/blog/agent-memory-retrieval-lifecycle-design) — elastic.co, 2026-12-16
- [Context compaction in Quarkus LangChain4j: eight strategies, one outage - Quarkus](https://quarkus.io/blog/context-compaction) — quarkus.io, 2026-11-30
- [An Agent's Context Is a View of Its History, Not the History Itself](https://www.ddhigh.com/en/2026/11/23/agent-context-management) — ddhigh.com, 2026-11-23
- [LangGraph Deep Agents Context Engineering: Summarization](http://vadim.blog/langgraph-deep-agents-context-engineering) — vadim.blog, 2026-11-19
- [Context Engineering: Managing an Agent's Context, Compaction and Memory — Mert Özen](https://www.mertozen.com/en/blog/context-engineering-agent-compaction-memory) — mertozen.com, 2026-11-08
- [Context Engineering for AI Agents and Where Memory Lives](http://aerospike.com/blog/context-engineering-ai-agents) — aerospike.com, 2026-11-03
- [The Prefix Is a Contract: Context Engineering for Long-Running Agents](https://ethan6188.github.io/posts/agent-long-run-context) — ethan6188.github.io, 2026-11-02
- [Context Management for AI Agents](https://daveth.com/ai-engineering/ai-agents/agent-context-management) — daveth.com, 2026-10-28
- [Context engineering for agents: caching, compaction and the cost of memory](https://kliente360.com/blog/en/engenharia-de-contexto-agentes-cache-compactacao) — kliente360.com, 2026-10-21
- [Context rot in long-running agents: clearing, compaction, memory and sub-agents](https://balazscsorba.com/blog/context-rot-compaction-long-running-agents) — balazscsorba.com, 2026-10-16
- [Context Compaction Strategies in Extended LLM Agent Sessions](https://scixa.com/en/article/context-compaction-strategies) — scixa.com, 2026-10-14
- [Context Engineering for AI Agents: Memory, Retrieval, and Working Context — Fernando Abishai](https://blog.triherm.com/en/2026/10/02/context-engineering-ai-agents) — blog.triherm.com, 2026-10-02
- [How We Built Long-Term Memory for an AI Agent](http://arize.com/blog/alyx-agent-long-term-memory-architecture) — arize.com, 2026-10-01
- [Harness Engineering Series: Context Engineering for Long-Horizon Agents – Policy Gradient Lab](https://policy-gradient-lab.github.io/posts/2026/harness-engineering-context-engineering) — policy-gradient-lab.github.io, 2026-09-30
- [Context engineering for AI agents: compaction, memory, notes](https://howaiworks.dev/context-engineering) — howaiworks.dev, 2026-09-26
- [Agent Memory and Planning — Pratik Dhanave](https://pratikdhanave.com/blog/posts/ai-eng-go-12-agent-memory-and-planning.html) — pratikdhanave.com, 2026-08-08
- [Context Engineering: Compaction, Tool Clearing, and Memory](https://residual-stream.lvtan71.workers.dev/posts/context-engineering-compaction-clearing-memory) — residual-stream.lvtan71.workers.dev, 2026-07-26
- [Building Agent Memory Compaction Yourself — From the Multi-Turn Loop to Caching and Long-Term Memory](https://data-dynamics.io/en/blog/agent-memory-compaction-deep-dive) — data-dynamics.io, 2026-06-25
- [Agent memory on Elasticsearch: hybrid retrieval and DLS](https://www.elastic.co/search-labs/blog/agent-memory-elasticsearch) — elastic.co, 2026-06-16
- [Context Is All You Need: Context Engineering for Agents](https://hyacehila.github.io/en/blog/2026/06/11/agent-context-engineering) — hyacehila.github.io, 2026-06-10
- [Which Agent Memory Approach Is Best for Long Conversations?](https://blogs.oracle.com/developers/which-agent-memory-approach-is-best-for-long-conversations) — blogs.oracle.com, 2026-06-05
- [Architecting memory for AI agents - Red Hat Emerging Technologies](https://next.redhat.com/2026/06/01/from-context-to-dreams-architecting-memory-for-ai-agents) — next.redhat.com, 2026-06-01
- [「Agentic AI Dev Note」 Managing Agent Memory in a Distributed Systems](https://elbanic.github.io/posts/managing-agent-memory-in-a-distributed-systems) — elbanic.github.io, 2026-05-17
- [A deep-dive on how to assemble context for an LLM agent](http://indepth.dev/posts/2030/en/context-assembly-strategies) — indepth.dev, 2026-05-05
- [Long-Term Memory Architectures for AI Agents](http://redis.io/blog/long-term-memory-architectures-ai-agents) — redis.io, 2026-04-28
- [Context Engineering for Long-Running AI Agents: What to Fetch, Compress, and Forget](https://vietdoo.github.io/blog/context-engineering-long-running-ai-agents) — vietdoo.github.io, 2026-04-11
- [The design of AI memory systems](http://tombedor.dev/approaches-to-agent-memory) — tombedor.dev, 2026-03-21
- [Adaptive Context Management for Production AI Agents | Blog](https://relevanceai.com/blog/adaptive-context-management-for-production-ai-agents) — relevanceai.com, 2026-02-26
- [What is context engineering in AI agents? A practical guide](https://neo4j.com/blog/agentic-ai/what-is-context-engineering) — neo4j.com, 2025-12-19
- [Context Engineering for AI Agents: Memory and Tools](https://slavadubrov.com/blog/2025/10/05/context-engineering-ai-agents) — slavadubrov.com, 2025-10-05
- [Cutting Through the Noise: Smarter Context Management for LLM-Powered Agents - The JetBrains Blog](https://blog.jetbrains.com/research/2025/12/efficient-context-management) — blog.jetbrains.com
- [Context Engineering: A Practical Guide for AI Agents (2026)](https://sourcegraph.com/blog/context-engineering) — sourcegraph.com
- [Context Engineering: Compaction, Clearing, and Memory — Nick Gustafson](https://thegustafson.com/blog/context-engineering) — thegustafson.com

### Designing tools for agents

40 posts.

- ★ [Code execution with MCP: building more efficient AI agents](https://www.anthropic.com/engineering/code-execution-with-mcp?ck_subscriber_id=3577206632) — anthropic.com, 2025-11-04
- ★ [Writing effective tools for AI agents—using AI agents](https://www.anthropic.com/engineering/writing-tools-for-agents?__readwiseLocation) — anthropic.com, 2025-09-11
- [How to Design Tools for AI Agents, GeekTech](https://www.geektech.com/insights/design-tools-for-ai-agents) — geektech.com, 2026-12-15
- [AI Agent Tool Calling: Designing Tools Agents Use Well](https://www.vertexcybertech.com/blog/ai-agent-tool-calling) — vertexcybertech.com, 2026-12-10
- [LLM Agent Tool Calling Best Practices for Reliable AI](https://www.pankajvashisht.in/blog/llm-agent-tool-calling) — pankajvashisht.in, 2026-12-09
- [Writing tools for AI agents: the eval loop and five principles from Anthropic](https://pjsofts.github.io/blog/writing-tools-for-agents) — pjsofts.github.io, 2026-12-08
- [Writing Effective Tools for Agents - OpenML's AI & Quantum Computing Blogs](https://blogs.openml.io/posts/agent-tools) — blogs.openml.io, 2026-11-29
- [How to build tools for AI agents and MCP servers](https://sugarmosh.com/blog/build-tools-for-ai-agents) — sugarmosh.com, 2026-11-29
- [How to design tools for AI agents](https://learnetto.com/design-ai-agent-tools) — learnetto.com, 2026-11-20
- [Tool Engineering for AI Agents: Schemas, Errors and Safe Retries](https://kalunchan.dev/writing/tool-engineering-agent-actions) — kalunchan.dev, 2026-11-18
- [Why Agents Are Soon Only Going to Have 1 Tool](https://www.philschmid.de/code-mode) — philschmid.de, 2026-11-01
- [Direct APIs, MCP tools and Code Mode: three ways an agent reaches your systems](https://stackunseen.com/journal/direct-apis-mcp-and-code-mode) — stackunseen.com, 2026-10-29
- [Designing Tools LLM Agents Can Actually Use](https://saidyaka.com/en/posts/designing-tools-llm-agents-can-use) — saidyaka.com, 2026-10-22
- [AI Tool Calling in Production: Contracts and Retries - Levy Street](https://levystreet.com/engineering/ai-tool-calling-in-production) — levystreet.com, 2026-10-19
- [Designing Tools for Agents: The Agent-Computer Interface](https://agentengineering.org/articles/designing-tools-for-agents) — agentengineering.org, 2026-10-12
- [Designing Tools for Agents: Why Your API Is Not an Agent Interface](https://pavlo.sh/blog/designing-tools-for-agents-why-your-api-is-not-an-agent-interface) — pavlo.sh, 2026-10-10
- [How to Design Tools for LLM Agents: Fit Them to the Task](https://aiagentsengineered.com/blog/how-to-design-tools-for-llm-agents) — aiagentsengineered.com, 2026-10-06
- [Agent tool use architecture, in depth: registry, policy gate, parallel dispatch and result shaping — Belgavi.AI Lab](http://aicassindra.com/blogs/agents/agents_tool_use.html) — aicassindra.com, 2026-10-01
- [Tool Calling Best Practices, in depth: designing the tool surface a model sees, from granularity and names to schemas, error messages, return payloads and evals — Belgavi.AI Lab](http://aicassindra.com/blogs/agents/tool_calling_best_practices.html) — aicassindra.com, 2026-10-01
- [Testing tool-calling reliability in LLM applications](https://iamsatya.com/insights/tool-calling-reliability-testing) — iamsatya.com, 2026-09-24
- [Designing tools for LLM agents: names, schemas, outputs and errors that models get right](https://stackthrow.com/blog/tool-design-for-llm-agents) — stackthrow.com, 2026-09-21
- [Code mode: why your agent should write code instead of calling tools](https://arize.com/blog/code-mode) — arize.com, 2026-09-08
- [Field Notes on Harness Design: Tools](https://georgefa.com/blog/agent-tool-design) — georgefa.com, 2026-09-08
- [The last mile problem in agentic AI: Why tool calling reliability is harder than it looks](https://www.redhat.com/en/blog/last-mile-problem-agentic-ai-why-tool-calling-reliability-harder-it-looks) — redhat.com, 2026-08-31
- [Just Let Agents Write Code](https://redo.com/eng-blog/just-let-agents-write-code) — redo.com, 2026-07-26
- [Designing APIs for agents](https://webflow.com/blog/designing-apis-for-agents) — webflow.com, 2026-07-21
- [Tool Calling Design for AI Agents](https://nactore.com/blog/tool-calling-design-for-agents) — nactore.com, 2026-07-20
- [Designing tools that AI can actually use](https://blog.wentland.io/blog/designing-tools-for-ai) — blog.wentland.io, 2026-06-30
- [Production Design for AI Agent Tool Use: Wiring Claude and OpenAI Function Calling to Be Idempotent, Safe, and Observable](https://tomodahinata.com/en/blog/ai-agent-tool-use-function-calling-production-design) — tomodahinata.com, 2026-06-24
- [Function Calling and Tool Use: Patterns That Survive Production - Calliope AI Blog](https://calliopeai.blog/function-calling-and-tool-use-patterns-that-survive-production) — calliopeai.blog, 2026-06-22
- [Tools: How Agents Actually Do Things](https://raskell.io/articles/tools-how-agents-actually-do-things) — raskell.io, 2026-06-09
- [Building reliable tools for LLMs — LeanLogics](https://leanlogics.com/blog/building-reliable-tools-for-llms) — leanlogics.com, 2026-05-18
- [Tool design for agents: APIs the model can actually use: Mohith G](https://mohithg.com/writing/tool-design-for-agents) — mohithg.com, 2026-05-04
- [Designing Reliable AI Agent Tool Calls](https://neob.dev/engineering/reliable-tool-calls) — neob.dev, 2026-04-15
- [AI Agent Tool Use in 2026: MCP, CLI, Skills, and Code Execution](https://slavadubrov.github.io/blog/2026/03/24/ai-agent-tool-use) — slavadubrov.github.io, 2026-03-24
- [Tool design: write tools the way you write APIs](https://jayporelabs.com/blog/tool-design-like-apis) — jayporelabs.com, 2026-03-23
- [Do stricter MCP tool schemas increase agent reliability?](http://blog.pamelafox.org/2026/03/do-stricter-mcp-tool-schemas-increase.html?featured_on=talkpython) — blog.pamelafox.org, 2026-03-16
- [54 Patterns for Building Better MCP Tools](https://blog.arcade.dev/mcp-tool-patterns) — blog.arcade.dev, 2026-02-09
- [Building Tool-Using Agents That Work Reliably](https://vidyal.ai/blog/reliable-tool-using-agents) — vidyal.ai, 2026-01-19
- [Designing Tools for Function-Calling Agents – Carson Rodrigues](https://carsonrodrigues.com/blog/designing-agent-tools) — carsonrodrigues.com, 2025-10-19

### Reliability: retries, stuck loops, failure modes

41 posts.

- ★ [How to Stop an AI Agent Stuck in an Infinite Loop](https://openrouter.ai/blog/ai-agent-infinite-loop) — openrouter.ai, 2026-11-12
- [Idempotency and Retries for AI Agents](https://nejckorasa.github.io/posts/ai-agents-idempotency-and-retries) — nejckorasa.github.io, 2026-12-18
- [Prevent Retry Storms in AI Agents Safely - Igor Gawrys](https://gawrys.me/blog/preventing-retry-storms-ai-agents) — gawrys.me, 2026-12-15
- [Design durable AI agents that survive retries and failures](https://www.datadoghq.com/blog/durable-ai-agents) — datadoghq.com, 2026-12-14
- [AI Agent Reliability: Retries, Fallbacks and Agent SLOs](https://www.vertexcybertech.com/blog/ai-agent-reliability) — vertexcybertech.com, 2026-12-10
- [7 Ways AI Agents Fail in Production (and How to Catch Each One) - MachineLearningMastery.com](https://machinelearningmastery.com/7-ways-ai-agents-fail-in-production-and-how-to-catch-each-one) — machinelearningmastery.com, 2026-11-20
- [AI Agents in Production: What Breaks](https://sprintcoders.com/blog/ai-agents-in-production-what-breaks) — sprintcoders.com, 2026-11-18
- [Retry Policies and Backoff for Unreliable Tool Calls](http://blog.redlinesoft.net/posts/retry-policies-backoff-unreliable-tool-calls) — blog.redlinesoft.net, 2026-11-16
- [Designing Reliable LLM Workflows — Snehal Agrawal](https://snehalagrawal.com/articles/designing-reliable-llm-workflows) — snehalagrawal.com, 2026-11-14
- [Designing Tool-Using AI Agents: Permissions and Retries](https://visioncolab.com/designing-tool-using-ai-agents) — visioncolab.com, 2026-11-10
- [AI Agent Retries: Prevent Duplicate Actions and Recover from Timeouts](https://pito.dev/blog/agent-retries-idempotency-recovery) — pito.dev, 2026-11-09
- [AI agents in production: timeouts, retries, cost caps](https://bluepes.com/blog/ai-agents-production-reliability) — bluepes.com, 2026-11-06
- [Errors, Retries and Stopping Conditions - MLHub](https://mlhub.blog/mlhub-agents-robotics/errors-retries-and-stopping-conditions-u14qeed0) — mlhub.blog, 2026-10-21
- [AI Agents for Real Work: Architecture, Guardrails and Failure Modes](https://semicolonweb.com/blog/ai-agents-architecture-guardrails) — semicolonweb.com, 2026-10-20
- [Designing Reliable AI Agents: Reference Architecture](https://levystreet.com/engineering/designing-reliable-ai-agents) — levystreet.com, 2026-10-19
- [AI Agent Loop Guardrails: Stopping the 340-Call Ticket](https://jaizetech.nl/en/blog/ai-agent-loop-guardrails-production) — jaizetech.nl, 2026-10-09
- [How to Make AI Agents More Reliable: A Build Order](https://aiagentsengineered.com/blog/how-to-make-ai-agents-more-reliable) — aiagentsengineered.com, 2026-10-07
- [Why Your AI Agent Keeps Looping, and How to Stop It](https://aiagentsengineered.com/blog/ai-agent-keeps-looping) — aiagentsengineered.com, 2026-10-07
- [Safe retries for multi-agent workflows: never run a side effect twice](http://backendbyte.com/posts/systems/safe-retries-multi-agent-workflows) — backendbyte.com, 2026-10-07
- [AI Agent Failure Modes: A Field Taxonomy for Reading Traces](https://aiagentsengineered.com/blog/ai-agent-failure-modes) — aiagentsengineered.com, 2026-10-05
- [Reliability engineering for multi-agent workflows](https://iamsatya.com/case-studies/multi-agent-reliability-engineering) — iamsatya.com, 2026-10-03
- [Agent failure handling patterns](https://iamsatya.com/insights/agent-failure-handling-patterns) — iamsatya.com, 2026-09-26
- [5 Resilience Patterns for AI Agents - The T-Shaped Dev](https://thetshaped.dev/p/5-resilience-patterns-for-ai-agents-retries-checkpoints-idempotency?action=share) — thetshaped.dev, 2026-09-24
- [Building Reliable AI Agents: Guardrails & HITL](https://qoraapi.com/blog/reliable-ai-agents) — qoraapi.com, 2026-09-16
- [Designing reliable AI agent control loops — SigLayer](http://siglayerlabs.com/blog/reliable-agent-control-loops) — siglayerlabs.com, 2026-09-09
- [When Agents Disagree: Multi-Agent Failure Modes on AWS.](https://builder.aws.com/content/3IJa5Hc63zEeigL2OraCk2LWxz2/when-agents-disagree-multi-agent-failure-modes-on-aws) — builder.aws.com, 2026-08-23
- [Reliable AI Agent Tool Calls: Retries, Idempotency and Approval Gates](https://hoook.io/blog/reliable-ai-agent-tool-calls) — hoook.io, 2026-08-21
- [Why Is My AI Agent Stuck in a Loop? Diagnose and Fix It — Marius Manolachi](https://mariusmanolachi.com/blog/ai-agent-stuck-in-a-loop) — mariusmanolachi.com, 2026-08-17
- [AI Agent Reliability: Failures, Retries, Guardrails](https://www.tracify.tech/blog/ai-agent-reliability-failures-retries-guardrails) — tracify.tech, 2026-08-13
- [AI Agent Reliability: Failures, Retries, and Guardrails](https://www.uncoil.dev/blog/ai-agent-reliability-failures-retries-guardrails) — uncoil.dev, 2026-08-13
- [When AI Agents Fail: Engineering Reliable Recovery with Microsoft Foundry](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/when-ai-agents-fail-engineering-reliable-recovery-with-microsoft-foundry/4546388) — techcommunity.microsoft.com, 2026-08-12
- [Build Durable AI Agents](http://stanleycyang.com/writing/durable-ai-agents) — stanleycyang.com, 2026-07-18
- [Handle Agent Failures — Building AI Agents, Part 5](https://www.shiftquality.com/post/tutorial-5-handle-agent-failures) — shiftquality.com, 2026-07-08
- [An Agent Stuck in a Loop Never Raises — Convilyn Blog](https://blog.convilyn.com/posts/eng-agent-loops-never-raise.html) — blog.convilyn.com, 2026-07-04
- [Building Reliable AI Agents: Guardrails, Retries & Fallbacks](https://ilmtec.ai/blog/building-reliable-ai-agents) — ilmtec.ai, 2026-07-04
- [Applying Site Reliability Engineering to Autonomous AI Agents](https://techcommunity.microsoft.com/blog/linuxandopensourceblog/applying-site-reliability-engineering-to-autonomous-ai-agents/4521357) — techcommunity.microsoft.com, 2026-05-19
- [Reliable AI Agents in Production — Engineering Guide - Qyvera Technology](https://qyvera.tech/blog/reliable-ai-agents-in-production) — qyvera.tech, 2026-04-07
- [Reliable AI agents in production: patterns that hold up in 2026](https://www.forthclover.tech/insights/reliable-agents-production-patterns) — forthclover.tech, 2026-03-22
- [AI Agent Error Handling: 5 Patterns to Catch Silent Failures](https://blog.jztan.com/ai-agent-error-handling-patterns) — blog.jztan.com, 2026-02-12
- [Agents Part 2: The Agent Loop and Tool Design: Schemas, Errors, and Idempotency](https://ai.nal.co.jp/en/articles/agents-loop-and-tool-design) — ai.nal.co.jp
- [Exception Handling and Recovery: How an Agent Should Fail When the Model Service Is Down - Bill.Lin's Notes](https://bill-lin.dev/en/post/agent/exception-recovery) — bill-lin.dev

### Human in the loop: approvals, pause and resume

40 posts.

- [How to Add LangGraph Human-in-the-Loop Approval With SQLite](https://towardsdatascience.com/how-to-pause-a-langgraph-agent-for-human-approval-and-resume-it-after-a-shutdown) — towardsdatascience.com, 2026-12-22
- [An Agent's Permission Boundary Belongs in the Harness, Not the Prompt](https://www.ddhigh.com/en/2026/12/21/agent-permissions) — ddhigh.com, 2026-12-21
- [How to Pause an AI Agent Until Approval - Vincent Schmalbach](https://www.vincentschmalbach.com/how-to-pause-an-ai-agent-until-approval) — vincentschmalbach.com, 2026-12-21
- [LangGraph Human-in-the-Loop: interrupt() and Time Travel](https://mr-rwdy.com/posts/human-in-the-loop-and-time-travel-in-langgraph-pause-approve-rewind) — mr-rwdy.com, 2026-12-13
- [Human in the Loop AI Agents: Approve, Edit, Reject (Tested)](https://www.dothedev.com/blog/human-in-the-loop-ai-agents) — dothedev.com, 2026-12-08
- [How to add human approval before an AI agent sends or pays | Blog](http://www.copilotkit.ai/blog/human-in-the-loop-approvals) — copilotkit.ai, 2026-12-07
- [LangGraph Human-in-the-Loop: Interrupts and Approvals](https://abdullahdev.website/blog/langgraph-human-in-the-loop-interrupts-approvals) — abdullahdev.website, 2026-12-05
- [Human in the loop with Deep Agents – baeke.info](https://baeke.info/2026/11/30/human-in-the-loop-with-deep-agents) — baeke.info, 2026-11-30
- [Human approval gates in agent workflows: where to pause, how to resume, and how to stop rubber-stamping — Beyond HI Labs](http://beyondhilabs.com/blog/human-approval-gates-for-agents) — beyondhilabs.com, 2026-11-30
- [LangGraph Interrupt: Pause, Approve and Resume a Graph](https://glorytecks.com/blog/langgraph-interrupt) — glorytecks.com, 2026-11-23
- [LangGraph Deep Agents Human-in-the-Loop Tool Approvals](https://vadim.blog/langgraph-deep-agents-human-in-the-loop) — vadim.blog, 2026-11-19
- [Designing human approval into AI agent systems](https://farside.works/insights/human-approval-in-agent-systems) — farside.works, 2026-11-16
- [Designing Human-in-the-Loop Approvals for AI Agents](https://hellonaman.com/blog/human-in-the-loop-ai-agents) — hellonaman.com, 2026-11-08
- [Human Approval for Agent Actions: Interrupts, Not Turn Re-Runs](https://builder.aws.com/content/3LfBVMBz5fdT3Ye311vCDvs0eu8/human-approval-for-agent-actions-interrupts-not-turn-re-runs) — builder.aws.com, 2026-11-04
- [LangGraph interrupt vs HumanInTheLoopMiddleware](https://deedglass.com/blog/langgraph-interrupt-vs-middleware-approval) — deedglass.com, 2026-10-26
- [How to Add Human-in-the-Loop Approval to a LangGraph Agent (2026)](https://www.ajayk.sh/blog/langgraph-agent-human-in-the-loop-guide) — ajayk.sh, 2026-10-20
- [How to Design Human-in-the-Loop Checkpoints for Autonomous AI Agents](https://www.analyticsvidhya.com/blog/2026/10/human-in-the-loop-ai-agent-langgraph) — analyticsvidhya.com, 2026-10-11
- [LangGraph Human in the Loop: interrupt () and Resume](https://www.jahanzaib.ai/blog/langgraph-human-in-the-loop) — jahanzaib.ai, 2026-10-06
- [Human-in-the-Loop AI Agents: Approval Patterns That Work](https://contextser.com/blog/human-in-the-loop-ai-agents) — contextser.com, 2026-10-01
- [Human-in-the-loop for Amazon Bedrock AgentCore agents in single-page apps](https://builder.aws.com/content/3K2zHWDIxMVHSs9wMeIfN3zxZQq/human-in-the-loop-for-amazon-bedrock-agentcore-agents-in-single-page-apps) — builder.aws.com, 2026-09-30
- [Human in the Loop AI Agents: Oversight That Actually Works](https://dataaspirant.com/blog/human-in-the-loop-ai-agents) — dataaspirant.com, 2026-09-22
- [AI agent orchestration: pause and resume where it stopped](https://www.elastic.co/search-labs/blog/ai-agent-orchestration-human-approval-workflow) — elastic.co, 2026-09-21
- [Scale Human in the Loop LLMs with MLflow for Engineers](https://www.mlflow.org/articles/human-in-the-loop-llm) — mlflow.org, 2026-09-20
- [HITL for autonomous agents: Where does the human go?](https://www.tigera.io/blog/hitl-for-autonomous-agents-where-does-the-human-go) — tigera.io, 2026-09-17
- [Agents for Humans: Pausing a Strands agent for human verification, and resuming after a tap](https://builder.aws.com/content/3JKG2tNTQWAICanKIpDCJsYSEYe/agents-for-humans-pausing-a-strands-agent-for-human-verification-and-resuming-after-a-tap) — builder.aws.com, 2026-09-14
- [What Runs Again When a LangGraph Run Resumes — Convilyn Blog](https://blog.convilyn.com/posts/eng-what-reruns-on-resume.html) — blog.convilyn.com, 2026-09-09
- [Human-in-the-Loop Interrupts](https://www.fernandohermida.com/posts/agentic-ai-engineering-journey/06-human-in-the-loop-interrupts) — fernandohermida.com, 2026-08-10
- [Human in the loop for AI agents: where to put approval gates](https://balazscsorba.com/blog/human-in-the-loop-ai-agents) — balazscsorba.com, 2026-07-28
- [Human in the Loop, Without the Hacks: Pausing an Agent Mid-Run for Approval (Workflows suspend/resume + Postgres for state)](https://render.com/articles/human-in-the-loop-without-the-hacks-pausing-an-agent-mid-run-for-approval-workfl) — render.com, 2026-07-28
- [Implementing Confidence Thresholds and Approval Gates in Agent Pipelines](http://airbyte.com/blog/agent-pipeline-approval-gates) — airbyte.com, 2026-07-22
- [Human-in-the-Loop, Tools, and the Send API — Pratik Dhanave](https://pratikdhanave.com/blog/posts/langgraph-10-human-in-the-loop-and-tools.html) — pratikdhanave.com, 2026-07-18
- [Human-in-the-Loop in DeepAgents (TypeScript Guide)](https://folarin.dev/blog/human-in-the-loop-in-deepagents) — folarin.dev, 2026-06-23
- [LangGraph human-in-the-loop in TypeScript: the interrupt pattern](https://veraexmachina.com/tech/langgraph-human-in-the-loop-in-typescript-the-interrupt-pattern) — veraexmachina.com, 2026-06-15
- [Human-in-the-Loop: Pausing for Approval](https://engineers-musings.dev/blog/langgraph/09-human-in-the-loop) — engineers-musings.dev, 2026-06-12
- [LiteLLMとLangGraphのHuman-in-the-Loopでエージェントに人間の判断を挟んでみる](https://dev.classmethod.jp/articles/python-litellm-hitl) — dev.classmethod.jp, 2026-05-12
- [LangGraph human-in-the-loop: interrupt vs middleware](https://sobalabs.ai/blog/langgraph-interrupts-production) — sobalabs.ai, 2026-05-10
- [Human-in-the-Loop Patterns for LLM Agents](https://www.subodhjena.com/blog/human-in-the-loop-patterns) — subodhjena.com, 2026-04-29
- [re:Invent 2025 - Implementing Human-in-the-Loop controls for multi-agent AI systems](https://repost.aws/articles/ARoAKFARXvRBOam8zeOs1ZbA) — repost.aws, 2026-04-01
- [Oversee a prior art search AI agent with human-in-the-loop ...](https://www.ibm.com/think/tutorials/human-in-the-loop-ai-agent-langraph-watsonx-ai) — ibm.com, 2025-09-16
- [Human-in-the-Loop: Wait for Approval Before the Agent Acts, and Where Approval Itself Fails - Bill.Lin's Notes](https://bill-lin.dev/en/post/agent/human-in-the-loop) — bill-lin.dev

### Durable execution for agents

32 posts.

- ★ [Durable Actors on Restate: Durable Objects that run in sandboxes and workflows](https://restate.dev/blog/durable-actors) — restate.dev, 2026-12-17
- ★ [Benchmarking durable execution at scale: Restate vs. Temporal vs. DBOS](https://restate.dev/blog/durable-execution-benchmark) — restate.dev, 2026-12-15
- ★ [Coordinated snapshots of agent state - Hatchet.run](https://hatchet.run/blog/agent-statefulness) — hatchet.run, 2026-11-13
- ★ [Long-horizon agents and durable execution](https://martinfowler.com/articles/durable-execution-agents.html) — martinfowler.com, 2026-11-10
- ★ [Durable Execution means deciding what survives failure](http://temporal.io/blog/durable-execution-means-deciding-what-survives-failure) — temporal.io, 2026-11-04
- ★ [Durable Coroutines for TypeScript: Fault-tolerant Agents with millisecond overhead](https://restate.dev/blog/durable_coroutines) — restate.dev, 2026-11-03
- ★ [Building a durable /goal agent loop that survives crashes](https://www.inngest.com/blog/building-a-durable-goal-agent-loop-that-survives-crashes) — inngest.com, 2026-11-02
- ★ [The Queue is Durable. Your Worker is Not](https://www.inngest.com/blog/the-queue-is-durable-your-worker-is-not) — inngest.com, 2026-10-23
- ★ [All your workflows are about to be long running. Build for it.](https://www.inngest.com/blog/all-your-workflows-are-about-to-be-long-running) — inngest.com, 2026-10-01
- ★ [Build durable agents with Temporal and Lakebase](https://www.databricks.com/blog/build-durable-agents-temporal-and-lakebase) — databricks.com, 2026-09-08
- ★ [The thread is the Workflow: Durable AI agents without changing Agent code](https://temporal.io/blog/manetu-the-thread-is-the-workflow) — temporal.io, 2026-09-03
- ★ [Agent checkpointing is far from production-grade resiliency](https://restate.dev/blog/why-checkpointing-is-not-production-grade-durable-execution) — restate.dev, 2026-06-15
- ★ [How to Build a Durable AI Agent with Inngest - Inngest Blog](https://inngest.com/blog/ai-agents-inngest-durable-steps) — inngest.com, 2026-03-17
- ★ [How to think about durable execution - Hatchet.run](https://hatchet.run/blog/durable-execution) — hatchet.run, 2025-12-11
- ★ [Durable AI Loops: Fault Tolerance across Frameworks and without Handcuffs](https://restate.dev/blog/durable-ai-loops-fault-tolerance-across-frameworks-and-without-handcuffs) — restate.dev, 2025-06-19
- [Temporal/Restate/DBOS を Go で比較し Durable Execution を理解する](https://jedipunkz.rocks/post/durable-agent-loop) — jedipunkz.rocks, 2026-12-02
- [Durable Execution in 2026: Temporal, Restate and DBOS Compared](https://varcore.dev/blog/durable-execution-temporal-restate-and-dbos-compared) — varcore.dev, 2026-11-14
- [What's the best workflow engine for enterprise AI agents? We pushed DBOS, Temporal, and Hatchet to their limits to find out.](http://cenna.io/blog/best-workflow-engine-for-enterprise-ai-agents) — cenna.io, 2026-10-28
- [Durable execution: how Temporal, DBOS and Restate survive a crash](https://mehmetozen.dev/blog/durable-execution-how-temporal-dbos-and-restate-survive-a-crash) — mehmetozen.dev, 2026-10-27
- [Durable Execution for AI Agents: 4 Frameworks Compared](https://www.utilix.tech/blog/durable-execution-ai-agents-langgraph-temporal-inngest-dbos) — utilix.tech, 2026-10-20
- [Durable Execution for AI Agents: Recovery Isn’t Coordination](http://tacnode.io/post/durable-execution) — tacnode.io, 2026-10-19
- [Durable Execution for AI Agents: Checkpoints, Retries and Resume](https://www.developersdigest.tech/blog/durable-execution-for-ai-agents) — developersdigest.tech, 2026-10-17
- [Durable execution in 2026: revisit Temporal, Restate and DBOS before you hand-roll retries, sagas and cron jobs](https://revisit.tech/blog/durable-execution-in-2026-revisit-temporal-restate-and-dbos-before-you-hand-roll-retries-sagas-and-cron-jobs) — revisit.tech, 2026-10-11
- [Durable execution for AI agents: Actae vs Temporal, Inngest, Restate, DBOS, and LangGraph checkpointers — Actae](https://actae.dev/blog/durable-execution-ai-agents-compared) — actae.dev, 2026-10-07
- [AI agents need continuity, not just context](https://www.pulumi.com/blog/neo-kopia-workspace-snapshots) — pulumi.com, 2026-09-25
- [Temporal vs Restate vs Inngest vs DBOS: where the agent’s ...](https://menuagentic.com/blogs/temporal-vs-restate-vs-inngest-vs-dbos) — menuagentic.com, 2026-08-29
- [Durable Execution: Temporal vs Inngest vs Hatchet vs Restate](https://www.llms.blog/posts/durable-execution-engines-for-ai-agents-in-production-comparing-temporal-inngest-hatchet-and-restate) — llms.blog, 2026-08-27
- [Durable execution: how an agent survives its own crash](https://pjsofts.github.io/blog/durable-execution-for-agents) — pjsofts.github.io, 2026-08-24
- [Agent State Machines for Long-Running Workflows](https://airbyte.com/blog/agent-state-machines-for-business-workflows) — airbyte.com, 2026-08-19
- [AI 에이전트는 크래시 후 어디서부터 다시 실행되나: Temporal 리플레이와 LangGraph 체크포인팅으로 보는 내구성 실행 설계](https://zemyalpha.github.io/techlog/2026/08/16/durable-execution-ai-agent-temporal-restate-dbos-langgraph) — zemyalpha.github.io, 2026-08-15
- [Durable execution for long-running agents: checkpoints, retries, idempotent tools and resuming after failure — Beyond HI Labs](http://beyondhilabs.com/blog/durable-execution-for-agents) — beyondhilabs.com
- [Restate, Temporal, DBOS and Inngest: what happens to an agent's job when something dies](https://newruntime.com/tested/durable-workflow-engines-2026-12) — newruntime.com

### Multi-agent systems and orchestration

37 posts.

- ★ [Agent swarms and the new model economics](https://cursor.com/blog/agent-swarm-model-economics) — cursor.com, 2026-07-20
- ★ [Orchestration Patterns for Multi-Agent Systems: Performance and Trade-offs - ISE Developer Blog](https://devblogs.microsoft.com/ise/coordinator-patterns-multi-agent-systems) — devblogs.microsoft.com, 2026-06-12
- ★ [Multi-Agents: What's Actually Working](https://cognition.com/blog/multi-agents-working) — cognition.com, 2026-04-22
- ★ [Multi-agent coordination patterns: Five approaches and when to use them](http://claude.com/blog/multi-agent-coordination-patterns) — claude.com, 2026-04-10
- ★ [When to use multi-agent systems (and when not to)](https://claude.com:8443/blog/building-multi-agent-systems-when-and-how-to-use-them) — claude.com, 2026-01-23
- ★ [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) — anthropic.com, 2025-06-13
- ★ [Benchmarking Multi-Agent Architectures](https://blog.langchain.com/benchmarking-multi-agent-architectures) — blog.langchain.com, 2025-06-11
- ★ [The Orchestrator's Tax](https://martinfowler.com/articles/orchestrator-tax.html) — martinfowler.com
- ★ [Towards a science of scaling agent systems: When and why agent systems work](https://research.google/blog/towards-a-science-of-scaling-agent-systems-when-and-why-agent-systems-work) — research.google
- [More Agents, Better Results? What Makes AI Agent Teams Effective - Salesforce](https://www.salesforce.com/blog/agent-swarm) — salesforce.com, 2026-12-22
- [Multi-agent orchestration: who decides, how work flows, and what fails silently — Zakaria Bouazza](https://blog.zakaria.lu/multi-agent-orchestration-who-decides-how-work-flows-and-what-fails-silently) — blog.zakaria.lu, 2026-12-20
- [Multi Agent Systems: When to Split Work Across AI Agents and How to Orchestrate Them](https://opensphere.ca/blog/multi-agent-systems-orchestration) — opensphere.ca, 2026-12-15
- [Do Coding Agent Swarms Need a Leader? A 24-Agent Experiment – Rajiv Shah - rajistics blog](https://rajivshah.com/blog/every-swarm-needs-a-leader-and-a-notebook.html) — rajivshah.com, 2026-12-06
- [Subagents and Multi-Agent Systems: When to Split the Work, and How to Merge It](https://iaseen.com/blog/subagents-multi-agent-systems) — iaseen.com, 2026-11-24
- [Multi-agent systems: when to use more than one agent](https://aiskillscentral.com/articles/multi-agent-systems-when-to-use) — aiskillscentral.com, 2026-11-21
- [Multi-Agent Systems: When They Help and When They Fail](https://acruxcore.com/blog/multi-agent-systems) — acruxcore.com, 2026-11-15
- [When do more AI agents actually help? What the evidence says — Clemens Huck](https://www.c-huck.com/pages/blog/when-more-ai-agents-help) — c-huck.com, 2026-11-13
- [Multi-Agent Orchestration: How It Works and Key Patterns](https://iii.dev/blog/multi-agent-orchestration) — iii.dev, 2026-11-10
- [From Roles to Swarms: How LLM Multi-Agent Systems Have Evolved](https://leao1995.github.io/blog/2026-11-08-evolution-of-multi-agent-systems) — leao1995.github.io, 2026-11-08
- [Multi-Agent Systems in 2026: +90% on Research, -70% on Planning, 15x Tokens](https://ajayk.sh/blog/multi-agent-systems-when-they-help-2026) — ajayk.sh, 2026-10-31
- [When Agents Collaborate: Design Lessons for Multi-Agent Systems on the Cloud](https://builder.aws.com/content/3LKkOQI7XnSwbsHgWYyoUWICjAU) — builder.aws.com, 2026-10-28
- [Multi-agent orchestration in practice](https://wonmor.io/research/multi-agent-orchestration) — wonmor.io, 2026-10-26
- [Agents calling agents in one process – Suhas Chatekar – Hands-On Technology Executive | Engineering and AI Leadership | Generative and Agentic AI | Cloud-Native Architecture](http://chatekar.com/agents-calling-agents-in-one-process) — chatekar.com, 2026-10-25
- [Agent Swarms: Many Agents, One Shared State](https://tacnode.io/post/agent-swarm) — tacnode.io, 2026-10-19
- [Multi-Agent Systems in Production](https://trida.ai/blog/multi-agent-systems-in-production) — trida.ai, 2026-10-16
- [Multi-Agent Systems: When They Pay Off and How to Build the Harness Around Them - Nish Blog - Learning, building, and sharing](http://nishbhana.com/Multi-Agent-Systems) — nishbhana.com, 2026-10-10
- [Orchestrator-Worker Patterns Across Large Task Graphs: Beyond the Basics](https://scixa.com/article?lang=en&slug=orchestrator-worker-patterns-across-large-task-graphs) — scixa.com, 2026-10-10
- [Multi-Agent Orchestration — LangGraph, CrewAI Patterns](https://dineshblog.com/blog/session-121-multi-agent-orchestration) — dineshblog.com, 2026-10-08
- [Multi-Agent Systems: When to Split, How to Orchestrate](https://zyneto.com/blog/multi-agent-system) — zyneto.com, 2026-09-24
- [Multi-Agent Orchestration Patterns Compared](https://www.tracify.tech/blog/multi-agent-orchestration-patterns) — tracify.tech, 2026-08-26
- [Multi-Agent Orchestration Patterns, Compared with Code](https://www.uncoil.dev/blog/multi-agent-orchestration-patterns) — uncoil.dev, 2026-08-26
- [Multi-agent systems: when they beat one agent, and when they do not](https://balazscsorba.com/blog/multi-agent-systems-when-worth-it) — balazscsorba.com, 2026-08-07
- [When Agent Swarms Help—and When They Hurt](http://stanleycyang.com/writing/agent-swarms-when-multiple-agents-help) — stanleycyang.com, 2026-07-18
- [Multi-Agent Systems: Orchestrators, Sub-agents and A2A, Measured](https://vidyal.ai/blog/multi-agent-systems) — vidyal.ai, 2026-07-06
- [Multi-Agent LLM Systems: When They Help and Why They Fail](https://glorytecks.in/blog/building-a-multi-agent-system-patterns-and-pitfalls) — glorytecks.in, 2026-05-06
- [Debugging multi-agent AI: When the failure is in the space between agents](https://blog.sentry.io/debugging-multi-agent-ai-when-the-failure-is-in-the-space-between-agents?original_referrer=https%3A%2F%2Fdocs.google.com%2F) — blog.sentry.io, 2026-04-16
- [Evaluating multi-agent systems in enterprise tool use](https://snorkel.ai/blog/multi-agents-in-the-context-of-enterprise-tool-use) — snorkel.ai, 2025-10-09

### Agent communication protocols (MCP, A2A, AG-UI)

50 posts.

- ★ [A2A v1.0: a builder's guide, part 1 - discovery, tasks, and clients](http://aaif.io/blog/a2a-v1-0-a-builder-s-guide-part-1-discovery-tasks-and-clients) — aaif.io, 2026-08-27
- ★ [The 2026-07-28 Specification](https://blog.modelcontextprotocol.io/posts/2026-07-28) — blog.modelcontextprotocol.io, 2026-07-28
- ★ [Architecting Agentic MLOps: A Layered Protocol Strategy with A2A and MCP - InfoQ](https://infoq.com/articles/architecting-agentic-mlops-a2a-mcp) — infoq.com, 2026-02-16
- ★ [Designing Collaborative Multi-Agent Systems with the A2A Protocol – O’Reilly](https://www.oreilly.com/radar/designing-collaborative-multi-agent-systems-with-the-a2a-protocol) — oreilly.com, 2025-06-18
- ★ [A2A vs MCP: Protocol comparison for agent system architects](https://vercel.com/i/a2a-vs-mcp) — vercel.com
- [A2A in Action: Agents from Three Teams Vet One Dependency](https://foojay.io/today/a2a-in-action-agents-from-three-teams-vet-one-dependency) — foojay.io, 2026-12-21
- [Spring AI Agent meets A2A: calling and exposing agents across the network](https://spring.io/blog/2026/12/17/spring-ai-agent-meets-a2a) — spring.io, 2026-12-17
- [An Agent Inside MCP: Is A2A Still Needed?](https://stacktoheap.com/blog/2026/12/01/agent-inside-mcp-vs-a2a) — stacktoheap.com, 2026-12-01
- [Patterns Endure: A2A Needs an Agent Registry Before It Needs More Agents - Communications of the ACM](https://cacm.acm.org/blogcacm/patterns-endure-a2a-needs-an-agent-registry-before-it-needs-more-agents) — cacm.acm.org, 2026-11-30
- [The Agent Protocol Stack in Late 2026: MCP, A2A, ACP v2, AG-UI, A2UI and the Payment Protocols, Layer by Layer](https://aiagentinterviews.com/blog/agent-protocol-stack-late-2026-mcp-a2a-acp-ag-ui) — aiagentinterviews.com, 2026-11-24
- [AI Agent Protocols Explained: MCP, A2A and AG-UI Mapped](https://personalportfolio.website/blog/ai-agent-protocols-mcp-a2a-map) — personalportfolio.website, 2026-11-19
- [MCP and A2A: what agent protocols standardize](https://farside.works/insights/agent-interoperability-protocols) — farside.works, 2026-11-16
- [Agent Protocols: MCP, A2A and ANP](https://tieukhoimai.me/blog/agent-protocols) — tieukhoimai.me, 2026-11-15
- [Getting started with AG-UI — the agent-user interaction protocol](https://www.infoworld.com/article/4248550/getting-started-with-ag-ui-the-agent-user-interaction-protocol.html) — infoworld.com, 2026-11-14
- [Multi-Agent Communication Protocols: MCP, A2A, AG-UI, ANP](https://aiagentschoice.com/multi-agent-communication-protocols) — aiagentschoice.com, 2026-11-10
- [MCP and A2A: Interoperability Protocols for the Enterprise AI Factory — Marcio Parente](https://www.deixei.com/research/mcp-and-a2a-interoperability) — deixei.com, 2026-11-10
- [MCP vs. A2A for agent integrations](http://nango.dev/blog/mcp-vs-a2a-agent-integrations) — nango.dev, 2026-11-05
- [Agentic Development Has a Protocol Stack: ANP, ACP, A2A, MCP and More](https://hiteshlabs.com/blog/agentic-development-protocols) — hiteshlabs.com, 2026-11-01
- [Agent interoperability protocols: MCP, A2A and the rest](https://wta-h.com/blog/agent-interoperability-protocols) — wta-h.com, 2026-10-27
- [A2A vs MCP: How the Agent2Agent Protocol and Model Context Protocol Fit Together](http://agitracker.io/blog/a2a-vs-mcp) — agitracker.io, 2026-10-15
- [A2A vs MCP: the A2A protocol and MCP compared](https://thefrontierwire.com/articles/a2a-vs-mcp) — thefrontierwire.com, 2026-10-15
- [MCP vs A2A vs ACP vs WebMCP: AI Agent Protocols 2026](https://www.danilchenko.dev/posts/ai-agent-protocols) — danilchenko.dev, 2026-10-04
- [A2A + MCP Interop Patterns, in depth: four bridge topologies, mapping A2A 1.0 tasks onto MCP tasks, identity across the hop and the failure modes of a bridge — Belgavi.AI Lab](https://aicassindra.com/blogs/a2a/a2a_mcp_interop_patterns.html) — aicassindra.com, 2026-10-02
- [Agent architecture: A2A vs MCP — tools inside your agent vs agents across the org chart, and where the line falls now that MCP went stateless and gained Tasks](https://www.vadim.blog/a2a-vs-mcp-agent-architecture) — vadim.blog, 2026-10-02
- [Agent Protocols Explained: Where MCP, A2A, and AG-UI Each Belong — AI Development Tutorial — DeepseekModel](https://deepseekmodel.com/en/blog/%E6%99%BA%E8%83%BD%E4%BD%93%E5%8D%8F%E8%AE%AE%E5%85%A8%E6%99%AF%E7%9A%84%E8%81%8C%E8%B4%A3%E8%BE%B9%E7%95%8C%E4%B8%8E%E4%BA%92-agent-protocol-ecosystem) — deepseekmodel.com, 2026-10-01
- [The Emerging Standards Behind AI Agents - by Bilgin Ibryam](https://generativeprogrammer.com/p/the-emerging-standards-behind-ai) — generativeprogrammer.com, 2026-09-26
- [Agent Orchestration (Part 2)](https://haddley.github.io/posts/orchestration2) — haddley.github.io, 2026-09-24
- [What changes when you connect agents over A2A?](https://kuberneteslab.dev/en/blog/a2a-when-to-use) — kuberneteslab.dev, 2026-09-13
- [AI Agent Protocols in 2026: Choose the Boundary Before the Standard](https://metronforge.dev/posts/ai-agent-protocols-choose-the-boundary) — metronforge.dev, 2026-09-10
- [Agent-to-Agent Protocols in 2026: A2A Reached 1.0, Three ACPs Died or Merged, and MCP Learned to Do Most of the Same Job](https://www.ajayk.sh/blog/agent-to-agent-protocols-a2a-mcp-2026) — ajayk.sh, 2026-09-09
- [MCP, A2A, and ACP: How AI Agents Reach Tools and Each Other](https://www.levelupit.xyz/mcp-a2a-and-acp-how-ai-agents-reach-tools-and-each-other) — levelupit.xyz, 2026-08-13
- [The A2A Protocol, Sixteen Months In: What Agent-to-Agent Interop Actually Looks Like](https://arielsofi.com/blog/a2a-protocol) — arielsofi.com, 2026-08-11
- [Agent Communication Protocols: A2A vs ACP vs MCP (2026)](https://crystl.dev/blog/agent-communication-protocols) — crystl.dev, 2026-07-31
- [Model Context Protocol (MCP) vs. Agent2Agent (A2A): which protocol do you need?](https://redis.io/blog/mcp-vs-a2a-which-protocol-do-you-need) — redis.io, 2026-07-22
- [The Agent Communication Matrix: When MCP, A2A, and Plain REST Each Win](https://blogs.oracle.com/developers/the-agent-communication-matrix-when-mcp-a2a-and-plain-rest-each-win) — blogs.oracle.com, 2026-06-25
- [AI Agent Interoperability Standards 2026: MCP, A2A](https://gravity.fast/blog/ai-agent-interoperability-standards-2026) — gravity.fast, 2026-06-13
- [MCP, A2A, ACP: the agent-protocol landscape](https://mart.traagel.dev/blog/mcp-a2a-acp-the-agent-protocol-landscape) — mart.traagel.dev, 2026-05-24
- [AI Agent Protocols Compared: MCP vs A2A, and What Happened to ACP](https://blog.prompt20.com/posts/ai-agent-protocols) — blog.prompt20.com, 2026-05-18
- [Agents Don’t Just Think, They Communicate: Communication and Coordination Protocols for Agentic AI](https://www.computer.org/csdl/magazine/so/2026/03/11527432/2gE8zCm6SFa) — computer.org, 2026-05-01
- [MCP vs A2A vs ACP: Agent Protocols Explained (and Why There ...](https://casys.ai/blog/mcp-a2a-acp-agent-protocols) — casys.ai, 2026-04-28
- [Agent Protocols - MCP, A2A, A2UI, AG-UI - Mete Atamel](https://atamel.dev/posts/2026/03-17_agent_protocols_mcp_a2a_a2ui_agui) — atamel.dev, 2026-03-17
- [Deciphering the alphabet soup of agentic AI protocols • The Register](https://www.theregister.com/2026/01/30/agnetic_ai_protocols_mcp_utcp_a2a_etc) — theregister.com, 2026-01-29
- [A Security Engineer's Guide to the A2A Protocol](https://semgrep.dev/blog/2025/a-security-engineers-guide-to-the-a2a-protocol) — semgrep.dev, 2025-12-17
- [MCP vs A2A: Agentic AI protocols take shape • The Register](https://www.theregister.com/2025/07/12/ai_agent_protocols_mcp_a2a) — theregister.com, 2025-07-12
- [MCP vs A2A: Which AI Agent Protocols Survived the Wild West - Jack Klimov](https://jack.direct/blog/wild-west-of-ai-protocols) — jack.direct, 2025-07-01
- [A developer’s guide to AI protocols: MCP, A2A, and ACP](https://www.infoworld.com/article/4007686/a-developers-guide-to-ai-protocols-mcp-a2a-and-acp.html) — infoworld.com, 2025-06-16
- [How agents connect: MCP, A2A and UTCP](https://abhinavbhatia.co.uk/blogs/production-ready-agents-part-1-9-how-agents-connect) — abhinavbhatia.co.uk
- [AI Agent Protocols Compared, MCP vs A2A vs AG-UI in 2026](https://www.getgalaxy.io/articles/ai-agent-protocols) — getgalaxy.io
- [AI Agent Communication in 2026 with MCP, A2A, and AG-UI](https://www.getgalaxy.io/articles/ai-agent-communication) — getgalaxy.io
- [The Agent Protocol Stack: MCP, A2A, AG-UI, Agent Skills and AGENTS.md](https://samirsahoo.github.io/enterprise-ai/agentic-ai/agent-protocols) — samirsahoo.github.io

### Agent security

40 posts.

- ★ [Isolating, observing and controlling AI agents](https://netflixtechblog.com/isolating-observing-and-controlling-ai-agents-c8f6e4c505e7) — netflixtechblog.com, 2026-12-14
- ★ [Defending the Confused Deputy: Why AI Agents Need More Than Just System-Prompt Guardrails - Google Bug Hunters](https://bughunters.google.com/blog/defending-the-confused-deputy?hl=en&gl=us) — bughunters.google.com, 2026-12-03
- ★ [If you want a secure AI agent, start restricting its environment.](https://commandline.microsoft.com/azure-sre-agent-restricting-environment-ai-safety) — commandline.microsoft.com, 2026-08-21
- ★ [Four Ways to Deploy More Secure AI Agents](https://developer.nvidia.com/blog/four-ways-to-deploy-more-secure-ai-agents) — developer.nvidia.com, 2026-07-30
- ★ [Emerging Security Practices for AI Agents - Frontier Model Forum](https://www.frontiermodelforum.org/issue-briefs/emerging-security-practices-for-AI-agents) — frontiermodelforum.org, 2026-06-03
- ★ [How we contain Claude across products](https://www.anthropic.com/engineering/how-we-contain-claude?from=bd_signal) — anthropic.com, 2026-05-25
- ★ [Designing AI agents to resist prompt injection](https://openai.com/blog/designing-agents-to-resist-prompt-injection) — openai.com, 2026-03-11
- ★ [Agent Guardrails and Controls](https://engineering.block.xyz/blog/agent-guardrails-and-controls) — engineering.block.xyz, 2026-01-11
- ★ [Agents Rule of Two: A Practical Approach to AI Agent Security](https://ai.meta.com/blog/practical-ai-agent-security) — ai.meta.com, 2025-10-31
- ★ [The lethal trifecta for AI agents: private data, untrusted content, and external communication](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta) — simonwillison.net, 2025-06-16
- ★ [Design Patterns for Securing LLM Agents against Prompt Injections](https://simonwillison.net/2025/jun/13/prompt-injection-design-patterns) — simonwillison.net, 2025-06-13
- [Prompt Injection and Tool Authorization for AI Agents](https://mojoauth.com/blog/prompt-injection-and-tool-authorization-for-ai-agents) — mojoauth.com, 2026-12-21
- [Assume the agent is compromised: running a coding agent safely - Tim de Pater](https://timdepater.com/articles/running-a-coding-agent-safely) — timdepater.com, 2026-12-20
- [Securing AI Agents: Threats and Defenses for MCP and Tool-Using Systems - My Framer Site](https://zapcom.ai/blogs/securing-ai-agents-threats-and-defenses-for-mcp-and-tool-using-systems) — zapcom.ai, 2026-12-05
- [Securing AI Agents and MCP Servers: Prompt Injection, Tool Poisoning, and Least Privilege](https://www.cswithvarun.com/blog/2026/11/29/securing-ai-agents-and-mcp-servers) — cswithvarun.com, 2026-11-29
- [MCP servers your coding agent should not trust](https://hackerhermanos.com/posts/mcp-servers-your-coding-agent-should-not-trust) — hackerhermanos.com, 2026-11-09
- [AI agent and MCP security](https://www.resilientprivacy.com/resources/blog/ai-agent-mcp-security) — resilientprivacy.com, 2026-11-09
- [Securing AI Agents Requires More Than a Gateway](https://www.tigera.io/blog/securing-ai-agents-requires-more-than-a-gateway) — tigera.io, 2026-11-09
- [MCP and Agent Security: Tool Poisoning, Confused Deputy, Least Privilege and Sandboxing — Mert Özen](https://www.mertozen.com/en/blog/mcp-agent-guvenligi-confused-deputy-least-privilege) — mertozen.com, 2026-11-08
- [AI agent security and MCP servers — key risks and controls](https://nflo.tech/knowledge-base/ai-agent-security-and-mcp-servers) — nflo.tech, 2026-11-07
- [AI Agent Security: Vulnerabilities and Attack Kill Chains](https://cymulate.com/blog/ai-agent-security-kill-chains) — cymulate.com, 2026-11-03
- [AI Agent & MCP Security: Prompt Injection to SSRF](https://razelbaz.com/research/securing-ai-agents-and-mcp) — razelbaz.com, 2026-10-28
- [Mapping the Agent Before Anyone Attacks It](https://www.sakurasky.com/blog/agent-security-in-practice-part-1) — sakurasky.com, 2026-10-14
- [Securing agents: assume the model will be fooled](https://aiagentichandbook.com/blog/securing-agents) — aiagentichandbook.com, 2026-10-12
- [How Hard Is It Really to Break an AI Agent Out of Its Sandbox?](https://www.nccgroup.com/research/how-hard-is-it-really-to-break-an-ai-agent-out-of-its-sandbox?sq=) — nccgroup.com, 2026-10-06
- [Local Agent Security](https://adrian.withy.io/blog/2026/10/local-agent-security) — adrian.withy.io, 2026-10-05
- [MCP Security: A Threat Model for Agent Tool Access](http://trent.ai/blog/mcp-security) — trent.ai, 2026-09-24
- [How to Mitigate the Lethal Trifecta That Infects 98% of Agents - Netskope](https://www.netskope.com/blog/how-to-mitigate-the-lethal-trifecta-that-infects-98-of-agents) — netskope.com, 2026-09-16
- [How Tailscale and Aperture mitigate the lethal trifecta for AI agents](https://tailscale.com/blog/aperture-lethal-trifecta) — tailscale.com, 2026-08-06
- [Beyond MCP: The New Security Playbook for Coding Agents](http://www.endorlabs.com/learn/beyond-mcp-the-new-security-playbook-for-coding-agents) — endorlabs.com, 2026-07-21
- [I built an MCP security gateway. Then I found the attack every layer allowed.](https://purplehootie.com/posts/mcp-gateway-i-built) — purplehootie.com, 2026-07-19
- [The Three Questions Agent Security Has to Answer](https://www.mongodb.com/company/blog/technical/three-questions-agent-security-has-to-answer) — mongodb.com, 2026-07-16
- [Choosing the right tool safety approach for coding agents](http://blog.scottlogic.com/2026/07/15/choosing-the-right-tool-safety-approach-for-coding-agents.html) — blog.scottlogic.com, 2026-07-15
- [Securing AI agents: When AI tools move from reading to acting](https://www.microsoft.com/en-us/security/blog/2026/06/30/securing-ai-agents-ai-tools-move-from-reading-acting) — microsoft.com, 2026-06-30
- [The Agent Identity Problem: Applying Zero Trust to AI Agents](https://www.sans.org/blog/the-agent-identity-problem-applying-zero-trust-to-ai-agents) — sans.org, 2026-06-15
- [Exploiting Tool and Function Calling in LLM Agents](https://blog.sentry.security/exploiting-tool-and-function-calling-in-llm-agents) — blog.sentry.security, 2026-05-21
- [Securing MCP: A Control Plane for Agent Tool Execution - Microsoft for Developers](https://developer.microsoft.com/blog/securing-mcp-a-control-plane-for-agent-tool-execution) — developer.microsoft.com, 2026-04-22
- [AI Agent Security: Permissions, Sandboxes, and MCP Threats](https://slavadubrov.com/blog/2026/04/20/ai-agent-security) — slavadubrov.com, 2026-04-20
- [Beyond good vibes: Securing AI agents by design](https://yanirseroussi.com/2025/08/08/beyond-good-vibes-securing-ai-agents-by-design) — yanirseroussi.com, 2025-08-08
- [Protecting against indirect prompt injection attacks in MCP - Microsoft for Developers](https://developer.microsoft.com/blog/protecting-against-indirect-injection-attacks-mcp) — developer.microsoft.com, 2025-04-28

### Model routing and LLM gateways (model-agnostic infrastructure)

41 posts.

- ★ [Route AI Agents Across Models with NVIDIA NeMo Switchyard](https://developer.nvidia.com/blog/route-ai-agent-workloads-across-models-with-nvidia-nemo-switchyard) — developer.nvidia.com, 2026-08-11
- ★ [6 LLM routing strategies for teams running multi-model production traffic](https://vercel.com/i/llm-routing-strategies) — vercel.com, 2026-07-09
- [LiteLLM vs OpenRouter: LLM Gateways for AI Agents - ZenML Blog](https://www.zenml.io/blog/litellm-vs-openrouter) — zenml.io, 2026-12-22
- [【CNDW2026】LLMを組織全体で効率的に利用するための環境をいかに構築するか、LINEヤフーがAgent Routerで実現するマルチテナント推論基盤 | CloudNative Days Winter 2026レポート](http://thinkit.co.jp/article/39835) — thinkit.co.jp, 2026-12-17
- [LLM gateway comparison: routing, failover, and streaming across six gateways](https://ngrok.com/blog/llm-gateway-comparison) — ngrok.com, 2026-12-16
- [Loosely coupled AI inference: Swap models without changing your app](https://allthingsopen.org/articles/loosely-coupled-ai-inference-litellm-ollama) — allthingsopen.org, 2026-12-14
- [LLM Model Routing Platforms Compared, and One Tested](https://dineshsolanki.in/blogs/llm-model-routing-platforms-compared) — dineshsolanki.in, 2026-12-08
- [LLM Gateways Compared: LiteLLM vs OpenRouter vs Portkey, and When You Need One](https://www.schoolofweb.net/en/posts/llm-gateway-router) — schoolofweb.net, 2026-11-27
- [Route AI traffic locally between LLM models and providers](https://some-natalie.dev/blog/route-llm-traffic) — some-natalie.dev, 2026-11-14
- [LiteLLM now routes every request to the right OCI Generative AI model with a trained classifier](https://blogs.oracle.com/ai-and-datascience/litellm-routes-oci-generative-ai-models) — blogs.oracle.com, 2026-11-12
- [LLM routing cuts costs. Here's how to check it doesn't cut quality](https://www.evalshift.dev/blog/llm-router) — evalshift.dev, 2026-11-07
- [Routing a coding agent across two local… — William Boyden](https://willboyden.github.io/portfolio/writing/routing-coding-agent-two-local-models) — willboyden.github.io, 2026-10-24
- [社内のLLMリクエストを一か所に集約したAI Gateway構築記](https://zenn.dev/inflab/articles/67931ba77edb50) — zenn.dev, 2026-10-23
- [LLM gateways and model routing: cutting cost without losing quality](https://www.forthclover.tech/insights/llm-gateway-model-routing-cost) — forthclover.tech, 2026-10-21
- [Designing an LLM Gateway like LiteLLM or Portkey](https://roundz.ai/blog/system-design-llm-gateway) — roundz.ai, 2026-10-21
- [LLM Gateways - Choosing Between OpenRouter, LiteLLM ...](https://pythonstrup.com/blog/llm-gateway) — pythonstrup.com, 2026-10-19
- [LLM Gateway: Routing, Failover & Cost Control](https://rerun.build/blog/llm-gateway) — rerun.build, 2026-10-07
- [Why I Kept My Own LLM Gateway over LiteLLM and 9Router](http://ndthuan.com/own-llm-gateway-over-litellm-and-9router) — ndthuan.com, 2026-10-06
- [社内のLLMリクエストを一か所に集約したAI Gateway構築記 #生成AI - Qiita](https://qiita.com/pokabook/items/313ea12638f140ff803f) — qiita.com, 2026-10-06
- [Three-tier model routing on Amazon Bedrock with LiteLLM](https://builder.aws.com/content/3K9vGsFlfOVO9azNe0I3JuiFgRC/three-tier-model-routing-on-amazon-bedrock-with-litellm) — builder.aws.com, 2026-10-04
- [模型网关与多模型路由](https://plumephp.com/llm-gateway-multi-model-routing) — plumephp.com, 2026-10-04
- [Routing LLM traffic across inference providers by cost, speed and reliability](https://getunblocked.com/blog/adaptive-routing-inference-providers) — getunblocked.com, 2026-09-29
- [OpenRouter in .NET: Multi-Model Routing, Fallbacks, and Cost Controls](https://chrismalpass.net/posts/openrouter-dotnet-routing) — chrismalpass.net, 2026-09-14
- [One client, multiple LLM providers - Kellerstein](https://blog.kellerstein.org/blog/one-client-multiple-llm-providers) — blog.kellerstein.org, 2026-08-31
- [AI Model Gateways: Routing, Fallbacks, Rate Limits and Tenant Budgets](https://blog.prompt20.com/posts/ai-model-gateways-routing-fallbacks) — blog.prompt20.com, 2026-08-08
- [AI gateway best practices: Model routing, reliability, and budget controls for production agents](https://www.datadoghq.com/blog/ai-gateways-best-practices) — datadoghq.com, 2026-07-23
- [Building a Self-Routing Multi-LLM Architecture with Alibaba Cloud AI Gateway - Alibaba Cloud Community](https://www.alibabacloud.com/blog/603381) — alibabacloud.com, 2026-07-21
- [AI Load Balancers: Route and Govern LLM Traffic at Scale](https://divero.pro/blog/optimization-techniques/ai-load-balancers) — divero.pro, 2026-07-07
- [Routing agent traffic is really three decisions](http://blog.aks.azure.com/2026/06/29/llm-routing-on-aks) — blog.aks.azure.com, 2026-06-29
- [Routing: LiteLLM, OpenRouter, and Automatic Token Routing](https://paul.barrick.dev/blog/token-routing-litellm-openrouter) — paul.barrick.dev, 2026-06-29
- [Giving AgentGateway a Semantic Brain with vLLM Semantic Router](https://vllm-sr.ai/blog/agentgateway-semantic-brain-homelab) — vllm-sr.ai, 2026-06-28
- [Multi-Provider LLM Routing in an LLM Gateway](https://dvarahq.com/blog/multi-provider-llm-routing) — dvarahq.com, 2026-06-26
- [Build a local LiteLLM AI gateway to test model routing and cost attribution](https://builder.aws.com/content/3FSm2sdhLGlHbGFc4kLvPDleEFa/build-a-local-litellm-ai-gateway-to-test-model-routing-and-cost-attribution) — builder.aws.com, 2026-06-22
- [社内 LLM Gateway を作った話 - RevComm Tech Blog](https://tech.revcomm.co.jp/llm-gateway-litellm) — tech.revcomm.co.jp, 2026-06-18
- [AI 网关工程实战：把多模型路由、缓存、限流、可观测性装进生产架构](https://blog.lonae.com/posts/ai-28basK) — blog.lonae.com, 2026-06-13
- [AI gateways: why and how](http://blog.frankel.ch/ai-gateways) — blog.frankel.ch, 2026-05-31
- [How We Built DigitalOcean Inference Router](https://www.digitalocean.com/blog/inference-router-architecture) — digitalocean.com, 2026-05-20
- [Architecting Cost-Aware LLM Workloads with Model Router in Microsoft Foundry](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/architecting-cost-aware-llm-workloads-with-model-router-in-microsoft-foundry/4514440) — techcommunity.microsoft.com, 2026-04-27
- [Intelligent LLM Routing: Spending Compute Where It Matters](https://www.skelfresearch.com/blog/llm-cognition/intelligent-llm-routing) — skelfresearch.com, 2026-03-08
- [LLM gateway (SemiAI tech blog)](https://semiai.ai/en/tech-blog/llm-gateway) — semiai.ai
- [LLM Model Routing: One Term, Three Decisions](https://tekkminds.com/blog/2026/11/llm-model-routing-one-term-three-decisions) — tekkminds.com

### Decision models and non-LLM models in agents

40 posts.

- ★ [Decision models in ADK](https://cloud.google.com/blog/topics/developers-practitioners/decision-models-in-adk) — cloud.google.com, 2026-12-10
- ★ [How to Build a Model Router in the Harness](https://www.langchain.com/blog/how-to-build-a-model-router-in-the-harness) — langchain.com, 2026-10-01
- [Don't Use an LLM for Every Decision — Designing Agents with Decision Models](https://builder.aws.com/content/3NsOMQSqqW6cj967xttTcfoPX1x/dont-use-an-llm-for-every-decision-designing-agents-with-decision-models) — builder.aws.com, 2026-12-23
- [Routing LLM requests with a decision model](https://turion.ai/blog/routing-llm-requests-decision-model) — turion.ai, 2026-12-22
- [Catching a small model's mistakes from the inside](https://www.filevine.com/blog/catching-a-small-models-mistakes-from-the-inside) — filevine.com, 2026-12-18
- [Workflow mode: teaching small models to write workflows](https://agentrun.ai/blog/workflow-mode-teaching-small-models-to-write-workflows) — agentrun.ai, 2026-12-13
- [Let a classifier pick your AI model: routing with Microsoft Decision-1 - DEV Community](https://loker.qzz.io/expecho/let-a-classifier-pick-your-llm-model-routing-with-microsoft-decision-1-l85) — loker.qzz.io, 2026-12-09
- [Ranking, Routing, Filtering, Judging: Practical Use Cases for Decision Models](https://glaforge.dev/posts/2026/12/07/when-to-use-decision-models-ranking-routing-filtering-judging) — glaforge.dev, 2026-12-07
- [Decision models: a new primitive for agent runtimes - Loomcycle](https://loomcycle.dev/blog/decision-models-a-new-primitive-for-agent-runtimes) — loomcycle.dev, 2026-11-21
- [Using the d3 Decision Model in HiRoute for Turn-by-Turn Agent Routing](https://vllm-sr.ai/blog/hiroute-local-d3) — vllm-sr.ai, 2026-11-18
- [What we learned giving an agent a decision model](https://rprem.com/notes/small-model-agents) — rprem.com, 2026-11-16
- [Two assistants, one chat: routing every message with a small classifier](https://krishansubudhi.github.io/agents/2026/11/14/small-classifier-routing.html) — krishansubudhi.github.io, 2026-11-14
- [Many Agent Steps Are Classification in Disguise](https://schristoph.online/blog/decision-models-part-1?utm=rss-feed) — schristoph.online, 2026-11-13
- [Not everything needs an LLM - by Jina Yoon - build mode](https://newsletter.posthog.com/p/decision-models) — newsletter.posthog.com, 2026-11-09
- [We Tested 8 Decision Models: How to Choose the Right One](https://www.dataiku.com/tech-blog/decision-models-part-2) — dataiku.com, 2026-10-29
- [Local Decision Models for Routing Agent Messages: CPU and GPU Comparison](https://oneyerge.com/writing/decision-model-message-routing) — oneyerge.com, 2026-10-29
- [What are decision models? Uses, examples, and tradeoffs - CircleCI](https://circleci.com/blog/decision-models) — circleci.com, 2026-10-27
- [Train your own decision model - Comet](https://www.comet.com/site/blog/train-a-decision-model) — comet.com, 2026-10-26
- [AI Decision Model: Faster, Cheaper Routing in Agent Mesh](https://solace.com/blog/ai-decision-models-agent-mesh-decision-nodes) — solace.com, 2026-10-23
- [Not all decision models are created equal: model cascades need calibrated ones](http://samaya.ai/blog/calibrated-decision-models) — samaya.ai, 2026-10-20
- [Should You Use an LLM for Every Agent Decision?](http://superlinked.com/blog/decision-models-for-agent-routing) — superlinked.com, 2026-10-19
- [LangGraph Only for the Handoff: A Support Chatbot Where a Decision Model Picks Who Answers](https://gabrielcaiana.com/blog/langgraph-only-for-the-handoff-a-support-chatbot-where-a-decision-model-picks-who-answers) — gabrielcaiana.com, 2026-10-16
- [Beyond One-Size-Fits-All: Decision Routing for GitHub Copilot in CLI & VS Code](https://techcommunity.microsoft.com/blog/azuredevcommunityblog/beyond-one-size-fits-all-decision-routing-for-github-copilot-in-cli--vs-code/4564778?monitor=20261020) — techcommunity.microsoft.com, 2026-10-15
- [Should Your Intent Router Be a Decision Model? — Woolr](https://www.danieljwoolridge.com/blog/decision-models-for-intent-routing.html) — danieljwoolridge.com, 2026-10-12
- [Integrating Decision Models into Agent Harnesses](https://vivekhaldar.com/articles/llms-do-too-much-offload-to-decision-models) — vivekhaldar.com, 2026-10-10
- [Benchmarking Strands Decider, LLM Classifiers and Bedrock Routing for Model Routing](https://builder.aws.com/content/3KRx3G8JMf1G06ZFu2dDEdE2DLw) — builder.aws.com, 2026-10-09
- [Explore how decision models bring efficiency and control to agentic systems built on watsonx Orchestrate](https://community.ibm.com/community/user/blogs/watsonx-orchestrate-blog-team/2026/10/07/explore-how-decision-models-bring-efficiency-and-control-to-agentic-systems-built-on-watsonx-orchestrate) — community.ibm.com, 2026-10-07
- [Routing with Decision Models, part 3: replacing my custom planner with LangChain4j’s decision router – Kevin Dubois](https://www.kevindubois.com/2026/10/07/routing-with-decision-models-part-3-replacing-my-custom-planner-with-langchain4js-decision-router) — kevindubois.com, 2026-10-07
- [Decision models for AI agents: when the next LLM call should be a decision](https://valdepeace.com/blog/decision-models-for-ai-agents) — valdepeace.com, 2026-10-04
- [Where Jev Fits in an Agent Loop — Zehua Pei](https://jarvispei.github.io/blog/jev-agent-control-plane.html) — jarvispei.github.io, 2026-10-02
- [Choosing a System One model for your workflow — Brainbase](https://brainbaselabs.com/research/choosing-a-system-one-model) — brainbaselabs.com, 2026-09-30
- [Jev-directed Model Routing](https://tetrate.io/blog/jev-directed-model-routing) — tetrate.io, 2026-09-30
- [Jev as an LLM Router: Fast Typed Decisions for Model Selection](https://builder.aws.com/content/3JoJL1whRdHoUerKMxjg23g2rNe/route-the-work-using-jev-as-an-llm-router-on-amazon-bedrock) — builder.aws.com, 2026-09-25
- [Rule engines are back: combining predictable logic with probabilistic LLMs](https://www.inspireailab.com/blog/rule-engines-plus-llms) — inspireailab.com, 2026-09-18
- [Small LLMs, Big Reasoning: How a Neuro-Symbolic Expert System Makes Haiku Agents Reliable](https://orndorff.dev/posts/neuro-symbolic-agents-nexus) — orndorff.dev, 2026-04-09
- [Routine Work Stays Local, Hard Turns Go to the Cloud: A Test Run with Qwen3.8-27B, the d3 Decision Model and Qwen4-Max - Alibaba Cloud Community](https://www.alibabacloud.com/blog/routine-work-stays-local-hard-turns-go-to-the-cloud-a-test-run-with-qwen3-8-27b-the-d3-decision-model-and-qwen4-max_603829) — alibabacloud.com, 2003-08-27
- [One request, several agents: semantic routing with Apache Camel and Jev](https://camel.apache.org/blog/2026/10/semantic-agent-routing) — camel.apache.org
- [Train a Decision Model and Pair It with an LLM](https://domino.ai/blog/built-in-domino/train-decision-model-pair-with-llm) — domino.ai
- [The Power of Decision Models in Enterprise Use Cases](https://hangtensystem.com/blog/decision-models) — hangtensystem.com
- [The Role of Jev-Style Classifiers in Modern Agentic Systems](https://lightfield.app/blog/the-role-of-jev-style-classifiers-in-modern-agentic-systems) — lightfield.app

### Evaluating agents

32 posts.

- ★ [One attempt isn't enough: Letting coding agents try again changes the leaderboard](https://www.databricks.com/blog/one-attempt-isnt-enough-letting-coding-agents-try-again-changes-leaderboard) — databricks.com, 2026-12-03
- ★ [Lessons from 12 Evals: Where They Break and What to Measure Instead](https://eugeneyan.com/writing/public-evals) — eugeneyan.com, 2026-11-22
- ★ [Emerging Trends in AI Agent Evaluation](https://sage.cs.princeton.edu/trends/emerging-trends-paper.pdf) — sage.cs.princeton.edu, 2026-10-19
- ★ [The Most Common Questions About Agent Evals, Answered](https://www.langchain.com/blog/common-questions-about-agent-evals) — langchain.com, 2026-10-15
- ★ [How to Evaluate AI Agents From Tool Calls to Task Completion](https://developer.nvidia.com/blog/how-to-evaluate-ai-agents-from-tool-calls-to-task-completion) — developer.nvidia.com, 2026-09-21
- ★ [Mastering Agentic Techniques: AI Agent Evaluation](https://developer.nvidia.com/blog/mastering-agentic-techniques-ai-agent-evaluation) — developer.nvidia.com, 2026-05-19
- ★ [How we build evals for Deep Agents](https://blog.langchain.com/how-we-build-evals-for-deep-agents) — blog.langchain.com, 2026-03-26
- ★ [Quantifying infrastructure noise in agentic coding evals](https://www.anthropic.com/engineering/infrastructure-noise) — anthropic.com, 2026-02-05
- ★ [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents?from=bd_signal) — anthropic.com, 2026-01-09
- ★ [A methodical approach to agent evaluation](https://cloud.google.com/blog/topics/developers-practitioners/a-methodical-approach-to-agent-evaluation) — cloud.google.com, 2025-11-18
- ★ [Agents are users, so your software needs evals - Vercel](https://vercel.com/blog/agent-evals) — vercel.com
- [How to Evaluate AI Agent Performance: Metrics, Methods and Tools](https://mlflow.org/articles/how-to-evaluate-ai-agent-performance) — mlflow.org, 2026-12-22
- [Agents Part 5: Evaluating Agents in Production: Success Rate, Trajectory Grading, and Regression Tests](https://ai.nal.co.jp/en/articles/agents-evaluation-and-ops) — ai.nal.co.jp, 2026-12-18
- [Agent evaluation: trajectories, judges and pass^k](https://www.ozercemkelahmet.com/articles/agent-evaluation-trajectories-judges-benchmarks) — ozercemkelahmet.com, 2026-11-23
- [Agent evaluation metrics and AI agent benchmarks: what each one measures](https://www.evalshift.dev/blog/agent-evaluation-metrics) — evalshift.dev, 2026-11-14
- [How to Evaluate an AI Agent Using Production Traces](https://mlflow.org/articles/evaluate-ai-agent-production-traces) — mlflow.org, 2026-11-14
- [How to evaluate an AI agent: outcomes, trajectories and cost — Tutti AI](https://tutti-ai.com/blog/evaluate-ai-agent-outcomes-trajectories-cost) — tutti-ai.com, 2026-11-10
- [Small Evals, Big Noise: 9 Checks Before You Trust an Agent Benchmark Score – Ali Darbehani](https://alidarbehani.com/2026/11/08/small-evals-big-noise-agent-benchmarks) — alidarbehani.com, 2026-11-08
- [AI agent evaluation: metrics, graders, and benchmarks](https://theaiengineering.com/articles/ai-agent-evaluation) — theaiengineering.com, 2026-10-31
- [Evaluating Agent Trajectories: Why pass@k Hides Unreliable Agents](http://www.aicassindra.com/blogs/agents/trajectory-evals.html) — aicassindra.com, 2026-10-30
- [AI agent evaluation: why passing benchmarks isn’t enough](https://www.appen.com/blog/ai-agent-evaluation-benchmarks) — appen.com, 2026-10-29
- [How to benchmark AI agents at scale against real data](https://posthog.com/blog/how-to-benchmark-ai-agents) — posthog.com, 2026-10-28
- [Evaluating AI agents: grading trajectories, outcomes and reliability](https://balazscsorba.com/blog/evaluating-ai-agents-trajectories) — balazscsorba.com, 2026-10-16
- [Evaluating and Observing Agents: Outcomes, Trajectories, Traces and Spans](https://residual-stream.lvtan71.workers.dev/posts/evaluating-and-observing-agents) — residual-stream.lvtan71.workers.dev, 2026-10-02
- [How to Evaluate AI Agents: Benchmarks and Regression Tests](https://www.decodingai.com/p/evaluate-ai-agents-benchmarks-regression-tests) — decodingai.com, 2026-09-22
- [Evaluating AI Agents on Tool Calling and Planning](https://splunk.com/en_us/blog/artificial-intelligence/agent-evaluation-tool-calling-planning) — splunk.com, 2026-08-20
- [AI agent evaluation: Tips from Anthropic on building evals you can trust - Arize AI](https://arize.com/blog/ai-agent-evaluation-how-to-build-evals-you-can-trust) — arize.com, 2026-07-28
- [Tips from Anthropic on building agent evals you can trust](https://arize.com/blog/anthropic-tips-how-to-build-evals-you-can-trust) — arize.com, 2026-07-28
- [Did your agent really improve?](https://fidian.ai/blog/did-your-agent-really-improve-updated) — fidian.ai, 2026-06-15
- [Evaluating AI Agents in Production: From Traces to Test Suites](https://slavadubrov.github.io/blog/2026/06/10/agent-evals-traces-to-test-suites) — slavadubrov.github.io, 2026-06-10
- [How to Evaluate AI Agents: Metrics, Evals, and Benchmarks](https://technokeen.com/blog/evaluating-ai-agents) — technokeen.com, 2026-06-01
- [Evaluating AI Agents: State Diffs, Partial Credit and pass^k](https://reinforcedlabs.ai/research/agent-trajectory-evals) — reinforcedlabs.ai, 2025-05-06

### Observability and tracing

30 posts.

- ★ [Inside the LLM Call: GenAI Observability with OpenTelemetry](https://opentelemetry.io/blog/2026/genai-observability) — opentelemetry.io
- [How to trace an LLM agent: spans, tool calls, cost](https://graphnoe.com/blog/how-to-trace-an-llm-agent) — graphnoe.com, 2026-12-22
- [AI agent observability: what to trace (2026)](https://sdclabs.com/blog/ai-agent-observability) — sdclabs.com, 2026-12-21
- [OpenTelemetry for AI Agents: What It Covers, What to Add](https://ctxflow.sh/blog/opentelemetry-for-ai-agents) — ctxflow.sh, 2026-12-20
- [LLM Tracing: What a Trace Holds and How to Set It Up](https://ctxflow.sh/blog/llm-tracing) — ctxflow.sh, 2026-12-19
- [Observing AI Agents with OpenTelemetry](https://hectorhdzg.com/writing/genai-observability-otel) — hectorhdzg.com, 2026-12-18
- [LLM OpenTelemetry: trace an agent with GenAI conventions](https://www.aiskillscentral.com/tutorials/trace-an-agent-with-opentelemetry) — aiskillscentral.com, 2026-11-20
- [Agent Observability Tracing: What to Log on Every Step](https://agentloopnotes.com/posts/agent-observability-tracing) — agentloopnotes.com, 2026-11-15
- [AI Agent Observability: Traces, Metrics and Cost Per Task](https://jenzo.ai/blog/ai-agent-observability) — jenzo.ai, 2026-11-13
- [OpenTelemetry GenAI: Reproducible Agent Tracing Example - Jeremy Cleland](https://jeremycleland.com/blog/opentelemetry-genai-agent-tracing) — jeremycleland.com, 2026-11-12
- [LLM Tracing with OpenTelemetry: GenAI Semantic Conventions in Practice](https://langwatch.ai/blog/opentelemetry-for-llm-apps) — langwatch.ai, 2026-11-07
- [AI agent observability: LLM tracing with OpenTelemetry](http://www.elastic.co/observability-labs/blog/ai-agent-observability-opentelemetry) — elastic.co, 2026-11-05
- [LLM Observability Tools Compared (2026): Langfuse vs LangSmith vs Phoenix](https://ajayk.sh/blog/llm-observability-tools-compared-2026) — ajayk.sh, 2026-10-31
- [Tracing agent runs with OpenTelemetry: the GenAI span names, attributes and privacy defaults](https://agenttoolbox.net/blog/tracing-agent-runs-with-opentelemetry) — agenttoolbox.net, 2026-10-30
- [AI Agent Observability with OpenTelemetry and Langfuse: Trace Every Tool Call and Decision](https://devs-core.com/blog/ai-agent-observability-opentelemetry-langfuse) — devs-core.com, 2026-10-30
- [AI agent observability: what to trace, what to measure, when to alert - IOANN](https://ioann-ai.ru/en/blog/ai-agent-observability) — ioann-ai.ru, 2026-10-29
- [The Agent Says "Done". The Telemetry Has Questions](https://blcknb.tech/posts/ai-observability) — blcknb.tech, 2026-10-26
- [Own Your AI Agent's Traces with OpenTelemetry](https://blog.agentailor.com/posts/own-your-agent-traces-opentelemetry) — blog.agentailor.com, 2026-10-22
- [Tracing AI agents end to end with OpenTelemetry](https://www.forthclover.tech/insights/llm-observability-opentelemetry-agents) — forthclover.tech, 2026-10-07
- [LLM Tracing With OpenTelemetry: The Agent Span Contract](https://aiagentsengineered.com/blog/llm-tracing-with-opentelemetry) — aiagentsengineered.com, 2026-10-06
- [LLM observability: tracing, metrics and debugging for AI applications in production](https://stackthrow.com/blog/llm-observability-tracing) — stackthrow.com, 2026-09-26
- [AI Agent Observability and Tracing: Tokens, Paths, Regressions](https://last9.io/blog/ai-agent-observability-best-practices) — last9.io, 2026-09-22
- [Putting the trace before the loop — Dragos Bilaniuc](https://dbln.me/blog/building-an-ai-agent-observability-first) — dbln.me, 2026-09-10
- [Tracing DeepSeek Harness with OpenTelemetry - Alibaba Cloud Community](https://www.alibabacloud.com/blog/603485) — alibabacloud.com, 2026-08-20
- [Agent observability: how to trace, debug, and improve AI agents](https://arize.com/guides/ai-agent-handbook/agent-observability) — arize.com, 2026-07-30
- [Production Tracing and Observability for LLM Systems](https://jatinbansal.com/ai-engineering/llm-observability) — jatinbansal.com, 2026-05-19
- [How OpenTelemetry Traces LLM Calls, Agent Reasoning, and MCP Tools](https://greptime.com/blogs/2026-05-09-opentelemetry-genai-semantic-conventions) — greptime.com, 2026-05-09
- [Tracing and Observability for Agent Systems](https://agentengineering.org/articles/tracing-and-observability-for-agent-systems) — agentengineering.org, 2026-03-23
- [Observability for LLM agents with OpenTelemetry: traces, tokens, PII and evals](https://balazscsorba.com/blog/agent-observability-opentelemetry) — balazscsorba.com
- [LLM observability: traces, OpenTelemetry GenAI, Langfuse and peers, evals in the loop](https://khalit7.github.io/technical_knowledge_base/agents_and_retrieval/topic_agentic_frameworks/llm_observability) — khalit7.github.io

### Agent frameworks: design notes and comparisons

37 posts.

- ★ [Dropped, never forgotten: the context engine behind the Strands harness](https://strandsagents.com/blog/jit-context-retrieval) — strandsagents.com, 2026-12-10
- ★ [Engineering Durable AI Agents for Production: Design Decisions Behind the GA Release of the Durable Extension for Microsoft Agent Framework](https://devblogs.microsoft.com/agent-framework/engineering-durable-ai-agents-for-production-design-decisions-behind-ga) — devblogs.microsoft.com, 2026-12-01
- ★ [Building a software factory for AI SDK](https://vercel.com/blog/building-a-software-factory-for-ai-sdk?from=graph&relationship=semantic&source_path=%2Fdocs%2Feve%2Fsoftware-factory&source_site=vercel-docs) — vercel.com, 2026-08-12
- ★ [3 Years of Graph Engineering with LangGraph](http://langchain.com/blog/3-years-of-graph-engineering-with-langgraph) — langchain.com, 2026-07-22
- ★ [Multi-agent orchestration and how it works](http://mastra.ai/blog/multi-agent-orchestration) — mastra.ai, 2026-07-17
- ★ [When agents build agents: the loop](https://pydantic.dev/articles/when-agents-build-agents) — pydantic.dev, 2026-07-14
- ★ [Reduced cost, better isolation, and more resilience: Strands Agents evolves next-gen capabilities](https://strandsagents.com/blog/reduced-cost-better-isolation-more-resilience) — strandsagents.com, 2026-06-18
- ★ [Microsoft Agent Framework: How we designed a layered SDK](https://commandline.microsoft.com/agent-framework-layered-sdk-loops-workflows-harnesses) — commandline.microsoft.com, 2026-05-27
- ★ [What We Learned from One Year of Building Production Agents](http://strandsagents.com/blog/what-we-learned-from-one-year-of-building-production-agents) — strandsagents.com, 2026-05-15
- ★ [Building agents with the Claude Agent SDK](https://www.anthropic.com/engineering/building-agents-with-the-claude-agent-sdk) — anthropic.com, 2025-09-29
- ★ [Strands Agents and the Model-Driven Approach](https://strandsagents.com/blog/strands-agents-model-driven-approach?sc_channel=el&trk=a76ecb1b-1eaf-4e12-a22a-c872d8279680) — strandsagents.com, 2025-09-12
- ★ [Agent Middleware](https://blog.langchain.com/agent-middleware) — blog.langchain.com, 2025-09-08
- ★ [Building LangGraph: Designing an Agent Runtime from first principles](http://langchain.com/blog/building-langgraph) — langchain.com, 2025-09-04
- ★ [How to think about agent frameworks](https://blog.langchain.dev/how-to-think-about-agent-frameworks) — blog.langchain.dev, 2025-04-20
- [Agent Frameworks: What They Give You, and How to Keep Your Rules Out of Them](https://www.bobbyencoded.com/blog/2026/12/06/building-ai-agents-15-frameworks) — bobbyencoded.com, 2026-12-06
- [ADK vs LangChain, CrewAI, AutoGen, and OpenAI Agents SDK: Comparative Architecture](https://blog.redlinesoft.net/posts/adk-vs-langchain-crewai-autogen-openai-agents) — blog.redlinesoft.net, 2026-11-23
- [Building the Same Agent in Three SDKs: A Portability Case Study](http://blog.redlinesoft.net/posts/same-agent-three-sdks-portability) — blog.redlinesoft.net, 2026-11-16
- [Choosing an agent framework in 2026: LangGraph, CrewAI, PydanticAI, Google ADK, Claude Agent SDK, and more](https://www.speakeasy.com/blog/ai-agent-framework-comparison) — speakeasy.com, 2026-11-09
- [AI Agent Frameworks in 2026: LangGraph, CrewAI, ADK Compared — Anis Afifi](https://www.anisafifi.com/blog/tech/ai/ai-agent-frameworks-2026-compared) — anisafifi.com, 2026-11-07
- [AI Agent Frameworks Compared (2026): How to Choose](http://orkio.si/blog/ai-agent-frameworks) — orkio.si, 2026-11-02
- [AI agent frameworks comparison: how to choose one](https://theaiengineering.com/articles/ai-agent-frameworks) — theaiengineering.com, 2026-11-02
- [Best AI agent framework in 2026: five built, one task](https://dawloom.com/blog/best-ai-agent-framework) — dawloom.com, 2026-10-28
- [Agent frameworks, and where ADK fits](https://abhinavbhatia.co.uk/blogs/production-ready-agents-part-1-75-agent-frameworks) — abhinavbhatia.co.uk, 2026-10-27
- [AI agent SDKs compared: OpenAI, Claude, LangGraph, Pydantic AI (2026) - Dbggr](https://dbggr.dev/articles/agent-frameworks-compared) — dbggr.dev, 2026-10-16
- [Comparing Agent SDKs and Frameworks: Who Owns the Loop, State, and Runtime?](https://prov1dence.top/posts/ai-agents/comparing-agent-sdks) — prov1dence.top, 2026-10-15
- [AI agent frameworks compared: when you need one](https://fenbs.ai/blog/ai-agent-frameworks) — fenbs.ai, 2026-09-28
- [AI agent frameworks compared on state, approvals, tracing and lock-in](https://9io.ai/blog/ai-agent-frameworks-compared) — 9io.ai, 2026-09-24
- [Agent Orchestration Frameworks Compared](https://contextualradar.com/posts/agent-orchestration-frameworks-compared) — contextualradar.com, 2026-09-23
- [AI agent frameworks compared: which ones scale in production](https://ml.ai/blog/ai-agent-frameworks) — ml.ai, 2026-09-10
- [AI agent frameworks compared: LangGraph, CrewAI, AutoGen, and more](https://arize.com/ai-agents/agent-frameworks) — arize.com, 2026-07-30
- [Four Agent Frameworks in Sixteen Months](https://engineering.vasco.app/articles/four-agent-frameworks) — engineering.vasco.app, 2026-07-24
- [The Archeology of Agent Frameworks](https://prassanna.io/blog/agent-framework-generations) — prassanna.io, 2026-03-26
- [Nine Agent Frameworks, Compared with Data and Code](https://blog.mikegchambers.com/posts/agentic-framework-landscape) — blog.mikegchambers.com, 2026-03-11
- [The Agent Assembly Line](https://lokahq.github.io/tech-blog/the-agent-assembly-line) — lokahq.github.io, 2026-03-02
- [Building for Agentic AI - Agent SDKs & Design Patterns](https://blog.ai.gov.sg/building-for-agentic-ai-agent-sdks-design-patterns) — blog.ai.gov.sg, 2025-09-11
- [Comparing Open-Source AI Agent Frameworks](https://langfuse.com/blog/2025-03-19-ai-agent-comparison) — langfuse.com, 2025-03-19
- [Forward deployed engineering, Part 6: Agent frameworks compared — Abhinav Bhatia](https://www.abhinavbhatia.co.uk/blogs/forward-deployed-engineering-part-6-agent-frameworks-compared) — abhinavbhatia.co.uk

### Running many agents: herdr, Rex and terminal supervisors

32 posts.

- ★ [3 years of work in 1 day](https://www.whatnot.com/engineering/3-years-of-work-in-1-day) — whatnot.com, 2026-11-24
- [A Terminal Workspace for a Team of Coding Agents: herdr + nexus-lite + loom](https://qradiomics.com/posts/2026-12-20-herdr-lite-loom-agent-workspace) — qradiomics.com, 2026-12-20
- [Agentic dev tool update: Superlogical Rex](https://clarkezone.net/posts/agentic-dev-tool-update-superlogical-rex) — clarkezone.net, 2026-12-10
- [scaling to hundreds of agents on a single machine — Andrew Neumann](https://andrewjneumann.com/thinking/scaling-to-hundreds-of-agents-on-a-single-machine) — andrewjneumann.com, 2026-12-04
- [Rex vs tmux vs Herdr: Terminals for Coding Agents](https://drydock.si/guides/rex-vs-tmux) — drydock.si, 2026-12-04
- [Rex vs Herdr: comparing two terminal servers for coding agents - Flavio Copes](https://flaviocopes.com/rex-vs-herdr) — flaviocopes.com, 2026-12-03
- [Running Claude Code, Codex and Cursor agents in parallel: one machine each, from splitting the work to merging it](https://sandscale.dev/blog/running-coding-agents-in-parallel-one-machine-each) — sandscale.dev, 2026-12-01
- [Running a crew of coding agents](https://www.goranpavlovic.ca/blog/running-a-crew-of-coding-agents) — goranpavlovic.ca, 2026-11-24
- [Rex vs Herdr vs tmux (2026): Superlogical Rex Compared](https://redock.dev/blog/rex-vs-herdr-vs-tmux) — redock.dev, 2026-11-24
- [The Harness Is Eating the Orchestrator](https://dikrana.dev/blog/harness-eats-the-orchestrator) — dikrana.dev, 2026-11-23
- [Running a Team of Coding Agents: One Supervisor, a Shared Job Board, and Throwaway Containers - William M. Mongan, Ph.D.](https://www.billmongan.com/posts/2026/11/agent-team-board-containers) — billmongan.com, 2026-11-15
- [Running a Team of AI Agents in One Terminal with Herdr](https://blog.keerthivibisan.com/agentic-ai/herdr-multi-agent) — blog.keerthivibisan.com, 2026-11-15
- [Running a crew of AI coding agents from Zellij](https://jonathanhebert.com/zellij-agent-crew-orchestration) — jonathanhebert.com, 2026-11-14
- [Herdr, Rex, and Orca: Free Tools for Running AI Coding Agents in Parallel](https://syntackle.com/blog/herdr-rex-and-orca-free-tools-for-running-ai-coding-agents-in-parallel) — syntackle.com, 2026-11-14
- [Run Multiple AI Coding Agents in Parallel: Worktrees, tmux ...](https://redock.dev/blog/multiple-ai-coding-agents-workflow) — redock.dev, 2026-11-13
- [The Herdr Loop: One Opus Manager, a Herd of Coding Sessions](https://spaceterran.com/posts/herdr-loop-claude-code-manager) — spaceterran.com, 2026-11-12
- [One Agent, Three Helpers: Running an Agent Crew in herdr](https://sysadminas.eu/Herdr-Agent-Crew) — sysadminas.eu, 2026-11-08
- [How I orchestrate coding agents in Rex](https://mauriciowolff.com/blog/rex-coordinator) — mauriciowolff.com, 2026-11-02
- [Splitting Coding Agents by Role and Repository with herdr](https://noisonnoiton.github.io/en/blogs/005_ml/agentic_coding/multi-agent-repo-collaboration) — noisonnoiton.github.io, 2026-10-28
- [Claude Code and Codex on One Screen: Splitting Work Between Two Agents and Having Them Review Each Other with Herdr](https://dantelearn.com/blog/en/posts/2026/10/herdr-agent-workspace) — dantelearn.com, 2026-10-24
- [How to Run Multiple Claude Code Sessions in tmux (and Why ...](https://blog.authon.dev/claude-code-tmux-parallel-agents-setup-and-ceiling) — blog.authon.dev, 2026-10-20
- [One worktree per task: how I run parallel AI coding agents with herdr and pi](https://azri.dev/blog/one-worktree-per-task-how-i-run-parallel-ai-coding-agents-with-herdr-and-pi) — azri.dev, 2026-10-10
- [The Multiplexer That Knows Its Agents: Herdr Against tmux for Concurrent Coding Agents, and Compiling Out the Phone-Home](https://puretensor.ai/blog/the-multiplexer-that-knows-its-agents) — puretensor.ai, 2026-09-30
- [My terminal-native setup for parallel coding agents - Igor Kulman](https://blog.kulman.sk/terminal-native-setup-for-parallel-coding-agents) — blog.kulman.sk, 2026-09-16
- [How I Manage Parallel Coding Agents with Herdr and a VPS](https://codewithandrea.com/articles/parallel-coding-agents-herdr-vps) — codewithandrea.com, 2026-09-09
- [herdrでマルチエージェント運用を実践する方法：役割分担からエージェント間連携まで - GMOインターネットグループ グループ研究開発本部](https://recruit.group.gmo/engineer/jisedai/blog/herdr_multi_coding_agent) — recruit.group.gmo, 2026-09-01
- [How I actually run a swarm of coding agents](https://georgediab.com/posts/2026/how-i-run-a-swarm-of-coding-agents) — georgediab.com, 2026-07-13
- [How to Run Multiple Claude Code Agents: Multi-Agent Setup](https://www.arafatops.com/blogs/engineering/run-multiple-claude-code-agents) — arafatops.com, 2026-07-01
- [Herding parallel agents on a remote box with herdr](https://coles.codes/posts/herding-agents-with-herdr) — coles.codes, 2026-06-10
- [How I run 4–8 parallel coding agents with tmux and Markdown specs](https://schipper.ai/posts/parallel-coding-agents) — schipper.ai, 2026-02-26
- [Managing multiple AI agents with Herdr](https://blog.ayjc.net/posts/agent-orchestration-with-herdr) — blog.ayjc.net
- [Running 20 AI Agents in Parallel From My Home Directory — pkarnal.com](https://pkarnal.com/blog/parallel-ai-agents?dev=1&v=3) — pkarnal.com
