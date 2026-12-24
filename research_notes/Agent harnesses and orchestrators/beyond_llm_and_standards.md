# Orchestrating AI beyond LLMs, and cross-cutting agent standards (as of December 2026)

Research date: 2026-12-21. Every fact below carries a source. Facts dated before 2026 are marked "[older]". Vendor-stated numbers are labelled as such.

---

## 1. Model-serving and inference orchestrators with a generic model interface

### Takeaway
The serving world has settled on a two-track model. The **Open Inference Protocol (OIP / KServe V2)** is the typed tensor-in/tensor-out contract for predictive models (classifiers, regressors, vision, speech). LLMs are served through **OpenAI-compatible APIs**, often on a separate CRD or runtime. No major system exposes one protocol that serves both natively. The places where they meet are **composition layers** (Triton ensembles/BLS, Ray Serve deployment graphs, Seldon pipelines, Dynamo's frontend). Composition is code or a DAG over heterogeneous nodes, not a shared request schema.

### Cited Findings

**KServe / Open Inference Protocol (V2)**
- OIP defines three groups of operations: health (server live, server ready, model ready), metadata (server metadata, model metadata) and inference. REST paths look like `v2/models/<name>[/versions/<v>]/infer`, and each one has a gRPC equivalent (`GRPCInferenceService`, `ModelInfer`). — [KServe OIP docs](https://kserve.github.io/website/docs/concepts/architecture/data-plane/v2-protocol)
- Model metadata returns `name`, `versions`, `platform` (e.g. `onnx_onnxv1`, `pytorch_torchscript`), and `inputs` and `outputs` lists. Each tensor has `name`, `datatype` and `shape`, and `-1` marks a variable dimension. — [KServe OIP docs](https://kserve.github.io/website/docs/concepts/architecture/data-plane/v2-protocol)
- Datatypes: BOOL, UINT8–64, INT8–64, FP16/32/64, plus variable-length BYTES, which is how strings and blobs travel. Tensor data is flattened row-major. Requests carry `id`, `parameters`, `inputs[]` and optional `outputs[]`. `parameters` is a free key/value map that the protocol leaves undefined and that each server documents for itself. V2 has no explain endpoint (V1 did). — [KServe OIP docs](https://kserve.github.io/website/docs/concepts/architecture/data-plane/v2-protocol)
- The OIP page says nothing about generative AI or LLMs. KServe's data-plane docs say V1/V2 are for traditional ML, and that for generative AI KServe supports "the OpenAI-compatible API specification which has become the de facto standard." — [KServe Data Plane](https://kserve.github.io/website/docs/concepts/architecture/data-plane)
- [older, 2024] Red Hat said NVIDIA and Red Hat were working to make OIP compatible with the OpenAI schema. Current docs show the two staying as separate tracks. — [Red Hat Developers, Mar 2024](https://developers.redhat.com/articles/2024/03/13/empower-conversational-ai-scale-kserve)
- KServe v0.17 (13 Mar 2026) moved `LLMInferenceService` from experimental to a production-ready CRD "purpose-built for generative AI workloads", built on llm-d. — [KServe 0.17 release blog](https://kserve.github.io/website/blog/kserve-0.17-release)
- KServe v0.18 (29 Apr 2026) added multi-node inference without Ray, OpenAI Responses API routing and llm-d v0.6 integration. — [KServe 0.18 release blog](https://kserve.github.io/website/blog/kserve-0.18-release)
- The CNCF TOC accepted KServe as an incubating project (announced 11 Nov 2025). llm-d was accepted as a CNCF Sandbox project in March 2026. — [CNCF blog, Nov 2025](https://www.cncf.io/blog/2025/11/11/kserve-becomes-a-cncf-incubating-project/); [CNCF "Welcome llm-d", 24 Mar 2026](https://cncf.io/blog/2026/03/24/welcome-llm-d)

**NVIDIA Triton / Dynamo**
- NVIDIA renamed Triton to "NVIDIA Dynamo Triton" and folded it into the Dynamo platform (18 Mar 2025). NVIDIA's own pages disagree on whether Dynamo is the "successor" to Triton or builds on it. — [NVIDIA Dynamo-Triton](https://developer.nvidia.com/dynamo-triton); [NVIDIA Dynamo](https://developer.nvidia.com/dynamo)
- In the current Dynamo docs (latest v1.8.0, Triton image `tritonserver:26.11-py3`), the Dynamo Triton Runtime puts Triton into Dynamo's distributed runtime. Clients reach tensor models through the Dynamo Frontend over KServe gRPC. `--task classify` exposes an OpenAI-style `/v1/classify` endpoint that returns top-K class strings, and `--task embeddings` exposes `/v1/embeddings`. Any Triton backend works (TensorRT, ONNX Runtime, PyTorch, Python, DALI). Ensembles are supported, for example a Python tokenizer feeding a TensorRT model. The docs list two limits: no model-version selection and no shared-memory tensor I/O. — [Dynamo docs: Triton backend overview](https://docs.nvidia.com/dynamo/knowledge-base/modular-components/backends/triton/overview)
- The same page says the Triton runtime is packaged the same way as the vLLM, SGLang and TensorRT-LLM runtimes. KV-aware routing and disaggregated serving are LLM-only and "not applicable to generic tensor models". — [Dynamo docs](https://docs.nvidia.com/dynamo/knowledge-base/modular-components/backends/triton/overview)
- Triton has two composition primitives. **Ensembles** are declarative DAGs (`platform: "ensemble"`) that route tensors between models, suited to fixed pipelines. **Business Logic Scripting (BLS)** runs inside a Python-backend model's `execute()` and allows loops, conditionals and calls to other models (sync or async; since release 21.08 [older]). — [Triton BLS docs](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/bls.html); [Triton ensemble tutorial](https://docs.nvidia.com/deeplearning/triton-inference-server/user-guide/docs/tutorials/Conceptual_Guide/Part_5-Model_Ensembles/README.html)

**Ray Serve**
- A deployment is any Python class decorated with `@serve.deployment` that holds "ML models or business logic". `bind()` wires deployments together, and at runtime the constructor arguments become `DeploymentHandle`s. Calls return `DeploymentResponse` futures, which can be passed into another call without awaiting. Streaming goes through `handle.options(stream=True)`. Each deployment scales independently. — [Ray Serve model composition](https://docs.ray.io/en/latest/serve/model_composition.html)
- Ray Serve LLM is built on this same composition layer. It provides `LLMRouter`, `VLLMService` and `LLMConfig`, and many models can be served behind one router. — [Ray Serve LLM overview](https://docs.ray.io/en/master/serve/llm/overview.html); [Ray Serve LLM architecture](https://docs.ray.io/en/latest/serve/llm/architecture/overview.html)

**BentoML**
- Current BentoML derives the API, client and UI from Python type hints and Pydantic models, and validates input before the method runs. Its docs show both an iris classifier and an LLM `generate(prompt: str)` service with the same typing mechanism. The older 1.x `bentoml.io` descriptors (NumpyNdarray, PandasDataFrame, Image, Text, File) are a separate legacy API. — [BentoML IO types](https://docs.bentoml.com/en/latest/build-with-bentoml/iotypes.html); [BentoML 1.1 IO descriptors, older](https://docs.bentoml.com/en/v1.1.11/reference/api_io_descriptors.html)

**Seldon Core 2 / MLServer**
- In MLServer, a custom runtime subclasses `MLModel` and implements `load()`, `predict()` and `unload()`. Requests and responses use V2/OIP. **Codecs** chosen per request through `parameters.content_type` turn V2 tensors into pandas DataFrames, NumPy arrays and so on. A custom codec (e.g. Pillow for images) can be added. — [MLServer custom runtimes](https://mlserver.readthedocs.io/en/stable/user-guide/custom.html); [MLServer content types](https://mlserver.readthedocs.io/en/latest/user-guide/content-type.html)
- Seldon Core 2 uses Kafka as the backbone that joins Models into DAG pipelines, and it also supports cyclic pipelines (feedback loops). Kafka topics are created automatically per model and per pipeline. — [Seldon Core 2 architecture](https://docs.seldon.ai/seldon-core-2/about/architecture)
- License: Seldon Core moved to Business Source License 1.1 in v2.7.0 (Jan 2024) [older], and production use needs a commercial license. — [Seldon Core v2.7.0 release](https://newreleases.io/project/github/SeldonIO/seldon-core/release/v2.7.0); [Seldon Core README](https://raw.githubusercontent.com/SeldonIO/seldon-core/v2/README.md)

**ONNX Runtime**
- ONNX Runtime GenAI adds a separate `generate()` API on top of ONNX Runtime. It runs the generative loop: pre and post processing, inference, logits processing, search and sampling, and KV-cache management. Its docs still call it "in preview and subject to change". NuGet listings disagree on the latest version (0.17.1 dated 29 Sep 2026 vs 0.14.1 dated 2 Jun 2026). — [ONNX Runtime generate() API](https://onnxruntime.ai/docs/genai/); [NuGet Microsoft.ML.OnnxRuntimeGenAI](https://www.nuget.org/packages/Microsoft.ML.OnnxRuntimeGenAI/)

### Inferences
- In every system, the abstraction that spans model types is **a named, versioned endpoint with typed I/O metadata and a free-form `parameters` bag**. OIP is the most formal version of this. LLM-specific concerns (sampling params, chat messages, streaming tokens, tool calls) sit in a separate API surface because they fit poorly into tensors.
- Even NVIDIA and KServe, which have the strongest incentive to unify, ship LLM routing (KV-aware, disaggregated) as LLM-only. A harness should therefore not force LLMs through a tensor contract, or classifiers through a chat contract. It needs a **typed envelope with modality-specific payloads**.
- Dynamo's `--task classify` / `/v1/classify` is notable. It is a case of a non-LLM model being given a task-shaped, OpenAI-style endpoint. That pattern (task-typed endpoints such as classify, embed, generate, score) is a practical middle ground.
- Composition (ensembles, BLS, Ray handles, Seldon pipelines) is where heterogeneity actually gets handled. The harness should treat "pipeline of models" as a first-class construct and not leave it to the agent loop.

### Gaps
- I found no official 2026 Triton/Dynamo statement describing LLM workers and tensor-model workers deployed side by side in one Dynamo graph. The docs only imply it through shared packaging and name-based routing.
- I did not verify current Seldon Core 2 LLM features (e.g. its LLM module) or the BentoML 2026 changelog.
- The ONNX Runtime GenAI version conflict is unresolved.

---

## 2. Decision models, rules engines, RL policies and planners in agent loops

### Takeaway
The dominant 2025–2026 pattern is **"LLM for ambiguity and conversation, deterministic engine for the decision"**. The LLM gathers inputs and calls a DMN, rules, solver or verifier as a tool, and that engine produces an auditable, versioned result. Agent frameworks now allow non-LLM agents through a common agent base class (e.g. Microsoft Agent Framework). I found no mainstream agent framework that treats a classifier, RL policy or rule set as a first-class *model type* with its own typed contract. They show up as tools or as custom agents.

### Cited Findings

**DMN / rules engines (Apache KIE / Drools)**
- Apache KIE 10.2.0 (April 2026) implements DMN 1.6. DMN 1.5 shipped in Apache KIE 10.0.0 (Dec 2024), the first Apache release. — [Apache KIE DMN page](https://kie.apache.org/drools/dmn/)
- On the DMN TCK, Apache KIE Drools 10.2.0 passed 3388 of 3407 tests (submission dated 2026-04-27). — [DMN TCK](https://dmn-tck.github.io/tck/)
- Kogito microservices are built from the same assets as Drools and jBPM: DRL rules, DMN decisions and BPMN 2.0 processes. — [apache/incubator-kie GitHub](https://github.com/apache/incubator-kie)
- Drools documents a "Pragmatic AI" integration of ML models (PMML) with rules. — [Drools Pragmatic AI docs](https://kie.apache.org/docs/10.0.x/drools/drools/pragmatic-ai/index.html)
- QCon AI talk (InfoQ, 14 Sep 2026), Alex Porcelli (Aletyx, Apache KIE PMC). Business logic is authored as DMN, often converted by AI from spreadsheets, then published to a Drools engine with REST endpoints. AI generates a `Skill.md` from the model's structure. The LLM collects inputs conversationally and calls the engine as a tool, and "does not compute the decision itself". A variant generates NeMo Guardrails Colang rails from the skill spec to intercept I/O. The engine fails on missing or invalid inputs and does not invent data. Every execution is traced per model version. One customer case reported 18,000 TPS and 20M transactions in under 20 minutes. The recommendation is to use decision models only for the high-stakes minority of decisions and Kogito workflows to chain them. The live demos had errors (field casing, a misreported "A-A" vs "AAA"). The talk does not mention MCP. — [InfoQ: Decision Models in Agentic Architectures](https://www.infoq.com/presentations/decision-models-agentic-ai/)

**Formal verification / neuro-symbolic in production**
- Amazon Bedrock Guardrails Automated Reasoning checks went GA on 6 Aug 2025 [older] after a Dec 2024 preview. They encode domain rules as a policy and use formal verification to validate LLM output against it. AWS claims "up to 99%" accuracy at detecting correct responses (vendor-stated). The feature reached Sydney in June 2026. — [AWS What's New, Aug 2025](https://aws.amazon.com/about-aws/whats-new/2025/08/automated-reasoning-checks-amazon-bedrock-guardrails); [AWS News Blog](https://aws.amazon.com/blogs/aws/minimize-ai-hallucinations-and-deliver-up-to-99-verification-accuracy-with-automated-reasoning-checks-now-available); [AWS What's New, Jun 2026](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-bedrock-guardrails-sydney)
- VentureBeat calls this "neurosymbolic AI" for regulated-industry agents and notes that few companies offer productized neurosymbolic AI. AWS itself says "formal verification". — [VentureBeat](https://venturebeat.com/ai/for-regulated-industries-awss-neurosymbolic-ai-promises-safe-explainable-agent-automation)
- IJCAI 2025 survey (arXiv 2508.13678) classifies neuro-symbolic methods for LLM reasoning as Symbolic→LLM, LLM→Symbolic and LLM+Symbolic. — [arXiv 2508.13678](https://arxiv.org/abs/2508.13678)
- An agentic-AI survey (arXiv 2510.25445) separates symbolic/classical and neural agent lineages and identifies "a pressing need for hybrid neuro-symbolic architectures". — [arXiv 2510.25445](https://arxiv.org/html/2510.25445v1)

**Planner + LLM hybrids**
- A benchmark (Jul 2025) compares nine LLMs with the Fast Downward planner on five PDDL domains. It concludes that LLM approaches "require reliable integration with classical planning frameworks" to be consistent. — [arXiv 2507.23589](https://arxiv.org/abs/2507.23589)
- A Dec 2025 "solver-first" hybrid runs a classical planner first and calls the LLM only to review or repair plans and generate commonsense preconditions and subgoals. It reports more valid plans and higher success than the planner alone. — [arXiv 2512.00069](https://arxiv.org/html/2512.00069v1)
- Sense–Plan–Code–Act (MDPI MAKE, Jan 2026): an LLM turns perception into PDDL, a heuristic planner plans, and a second LLM turns the plan into code. — [MDPI MAKE 8(1):22](https://www.mdpi.com/2504-4990/8/1/22)
- A Mar 2026 preprint compares an agentic LLM acting as the search policy inside a PDDL simulator against classical baselines on 102 Blocksworld instances. — [arXiv 2603.06064](https://arxiv.org/pdf/2603.06064)

**RL policies**
- RLlib's external-application interface runs a policy as a service. `PolicyServerInput` serves policy requests, and a REST `PolicyClient` queries it. This is the closest built-in route to calling an RL policy from another system. — [RLlib external app docs](https://ray.readthedocs.io/en/latest/rllib/package_ref/external-app.html)
- I found no framework or documentation that exposes an RLlib policy as an agent tool. Recent "agentic RL" work (e.g. ROSE, Agent Lightning) is about *training LLM agents with RL*, which is the inverse direction. — [ROSE arXiv 2605.06534](https://arxiv.org/pdf/2605.06534); [Agent Lightning docs](https://microsoft.github.io/agent-lightning/0.2.0/deep-dive/serving-llm/)

**Decision intelligence platforms**
- FICO says it is a Leader in the 2026 Gartner Magic Quadrant for Decision Intelligence Platforms (self-reported). Its platform combines interpretable ML, rules and generative AI under one decisioning layer, with prebuilt agents (collections, fraud) and a "Decision Agent" that drafts strategies from policy documents. — [FICO platform governance](https://www.fico.com/en/platform/governance); [FICO Platform Core](https://www.fico.com/en/platform/fico-platform-core)
- Aera Technology is described by a competing vendor as combining rules, ML and an agentic engine for supply-chain decisioning. This is low-confidence secondary information. — [flur.ee comparison](https://flur.ee/compare/decision-intelligence)

**Agent frameworks with non-LLM agents**
- Microsoft Agent Framework derives every agent from a common `AIAgent` base (Python: the `SupportsAgentRun` protocol / `BaseAgent`). Custom agents implement streaming and non-streaming run methods. The docs' example is an echo agent that never calls a chat client, so deterministic, non-LLM agents fit into the same orchestrations. — [MS Agent Framework: agents](https://learn.microsoft.com/agent-framework/agents/); [MS Agent Framework: custom agents](https://learn.microsoft.com/nb-no/agent-framework/agents/providers/custom)

### Inferences
- The industry pattern models non-LLM components (DMN, rules, verifiers, planners, RL policies) as **tools or agents behind typed contracts**, not as "models" the LLM loop calls the same way it calls an LLM. For vian, the lesson is that "model" should mean *anything with a typed invoke contract*. An LLM is one specialization of that, with chat/tools/sampling semantics.
- The properties that make decision models valuable are determinism, failing on bad input, versioning and per-execution traces. A harness interface should carry **determinism/version/explanation metadata** as first-class outputs (decision id, model version, trace or explanation), and not only a text payload.
- Planner research points to **solver-first, LLM-as-repair**. The orchestrator should be able to make a non-LLM component the controller, not only a callee.

### Gaps
- I found no standard for exposing DMN decisions over MCP, A2A or OpenAPI beyond REST. I also found no agent framework with a first-class "RL policy" node.
- I found no independent analysis (only vendor claims) of decision-intelligence platforms' agent architectures.

---

## 3. Cross-cutting standards: MCP, A2A, AGNTCY/ACP, OTel GenAI, OIP, ONNX

### Takeaway
By late 2026 the agent protocol layer has consolidated under the **Linux Foundation's Agentic AI Foundation (AAIF)**. **MCP** (tool and context access) was a founding project in Dec 2025. **A2A** (agent-to-agent) joined AAIF in Aug 2026, reached v1.0, and absorbed IBM's ACP in 2025. **AGNTCY** (Cisco) is a separate LF project focused on discovery, directories and schemas (OASF). **OTel GenAI semconv** is the telemetry standard but is still not Stable. Its first standalone release (v0.1.0, Nov 2026) added agent, MCP and A2A spans. **OIP** remains the predictive-model inference standard.

### Cited Findings

**Agentic AI Foundation (AAIF)**
- The Linux Foundation launched AAIF on 9 Dec 2025 as a directed fund, with founding projects MCP (Anthropic), goose (Block) and AGENTS.md (OpenAI). Anthropic, Block and OpenAI co-founded it, with support from Google, Microsoft, AWS, Cloudflare and Bloomberg. The LF "will not dictate the technical direction of MCP", and MCP governance is unchanged. — [LF press release](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-agentic-ai-foundation); [MCP blog, 9 Dec 2025](https://blog.modelcontextprotocol.io/posts/2025-12-09-mcp-joins-agentic-ai-foundation/); [Anthropic announcement](https://anthropic.com/news/donating-the-model-context-protocol-and-establishing-of-the-agentic-ai-foundation)

**MCP**
- The current spec revision is **2026-07-28**. Changes:
  - **Stateless core:** the `initialize` handshake and `Mcp-Session-Id` are retired, and each request carries version, identity and capabilities in `_meta`. There is an optional `server/discover`.
  - **Multi Round-Trip Requests:** server-initiated elicitation and sampling are replaced by "input_required" results.
  - **Gateway-friendly headers:** `Mcp-Method` and `Mcp-Name`.
  - **Cacheable lists:** `ttlMs` and `cacheScope`.
  - **Formal extensions framework:** Tasks (`io.modelcontextprotocol/tasks`), MCP Apps and Enterprise Managed Authorization become extensions.
  - **Auth hardening:** RFC 9207 `iss`, and CIMD preferred over DCR.
  - **Deprecations:** Roots, Sampling, Logging, DCR and legacy HTTP+SSE are deprecated, under a 12-month deprecation policy.
  - **SDKs:** TypeScript, Python, Go and C# support it, Rust in beta.
  - **Adoption (vendor-stated):** Tier-1 SDKs at "close to half a billion downloads a month", and the TS and Python SDKs each past 1B total.
  — [MCP blog: The 2026-07-28 Specification](https://blog.modelcontextprotocol.io/posts/2026-07-28/)
- One secondary source reports the next revision targeted for 2027-03-30. This is unverified. — [AAIF blog on MCP 2026 changes](https://aaif.io/blog/mcp-2026-changes-the-rules)
- Typed tool contracts (since spec 2025-06-18 [older]):
  - A tool has `name`, `title`, `description`, `inputSchema` (JSON Schema), an optional `outputSchema`, and `annotations`.
  - If `outputSchema` is present, servers MUST return conforming `structuredContent`, and clients SHOULD validate it.
  - Unstructured content types are text, image, audio, resource_link and embedded resource, all with MIME types.
  - Tool annotations MUST be treated as untrusted unless the server is trusted.
  — [MCP spec 2025-06-18: Tools](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)

**A2A**
- Google launched A2A in April 2025 and donated it to the Linux Foundation [older, June 2025]. — [Google Developers Blog](https://developers.googleblog.com/en/google-cloud-donates-a2a-to-linux-foundation/)
- On 9 Apr 2026 the LF reported more than 150 supporting organizations (up from more than 50 in Apr 2025), including AWS, Cisco, Google, IBM, Microsoft, Salesforce, SAP and ServiceNow. It cited integration in Azure AI Foundry, Copilot Studio and Amazon Bedrock AgentCore Runtime, and production SDKs in Python, JS, Java, Go and .NET. v1.0 is the "first stable specification", with multi-protocol support, multi-tenancy, modernized security, signed Agent Cards and a migration path. AP2 (payments extension) has more than 60 supporting organizations. These are LF self-reported figures. — [LF press release, Apr 2026](https://www.linuxfoundation.org/press/a2a-protocol-surpasses-150-organizations-lands-in-major-cloud-platforms-and-sees-enterprise-production-use-in-first-year)
- A2A joined AAIF as a hosted project, announced 17 Aug 2026 (one outlet says 20 Aug). It keeps its own maintainers and release process. — [AAIF blog: A2A joins AAIF](https://aaif.io/blog/a2a-joins-aaif); [Axios, 17 Aug 2026](https://axios.com/2026/08/17/a2a-agentic-ai-foundation-open-ai-standards)
- A2A v1.0.0 spec details:
  - **Transports:** JSON-RPC, gRPC, HTTP+JSON/REST and custom bindings, all required to behave equivalently.
  - **Task states:** SUBMITTED, WORKING, INPUT_REQUIRED, AUTH_REQUIRED, COMPLETED, FAILED, CANCELED, REJECTED.
  - **Extensions:** declared in the AgentCard and requested with the `A2A-Extensions` header.
  - **Part:** exactly one of `text`, `raw` (bytes), `url` or `data` (arbitrary JSON), plus `mediaType`, `filename` and `metadata`.
  - **AgentCard:** requires `defaultInputModes` and `defaultOutputModes` (media types).
  - **AgentSkill:** `id`, `name`, `description` and `tags` are required. `examples`, `inputModes`, `outputModes` and `securityRequirements` are optional.
  - **Structured data:** §6.8 shows structured exchange as a JSON Schema placed in part metadata.
  — [A2A specification (latest, v1.0.0)](https://a2a-protocol.org/latest/specification/)
- A skeptical secondary view says A2A's production deployment scale is still much smaller than MCP's. — [Rost Glukhov, 2026](https://www.glukhov.org/ai-systems/comparisons/a2a-protocol-2026-adoption/)

**IBM ACP and AGNTCY (two different "ACPs")**
- IBM's Agent Communication Protocol (BeeAI) was donated to the LF in March 2025 and merged into A2A in late Aug 2025 [older]. The ACP repo is archived and there is an ACP→A2A migration guide. Sources disagree on the exact merge date (25 Aug, 29 Aug or 1 Sep 2025). — [LF AI & Data blog](https://lfaidata.foundation/?p=7689); [IBM ACP explainer](https://www.ibm.com/think/topics/agent-communication-protocol); [ACP GitHub](https://github.com/i-am-bee/acp)
- Cisco donated AGNTCY to the LF in late July 2025 [older], with Cisco, Dell, Google, Oracle and Red Hat committed. AGNTCY's "Agent Connect Protocol" is a different thing from IBM's ACP. — [The Register, Jul 2025](https://www.theregister.com/2025/07/30/agntcy_lf_donation/)
- AGNTCY's **OASF (Open Agentic Schema Framework)** is a schema system for agent capabilities and metadata. Its unit is a *record* extended by composable *modules*, and it has a skill taxonomy. The **Agent Directory Service** stores OASF records. The IETF draft draft-mp-agntcy-ads reached -02 in July 2026, and the arXiv paper describes a Kademlia DHT. The AGNTCY docs call the directory "centralized", which contradicts the distributed framing. — [OASF docs](https://docs.agntcy.org/pages/oasf.html); [IETF draft-mp-agntcy-ads-02](https://datatracker.ietf.org/doc/html/draft-mp-agntcy-ads-02); [arXiv 2509.18787](https://arxiv.org/html/2509.18787v1)

**OpenTelemetry GenAI semantic conventions**
- In v1.42.0 (12 Jun 2026), the GenAI, OpenAI and MCP conventions were deprecated in the core semconv repo and moved to a new `semantic-conventions-genai` repo. — [greptime blog, May 2026](https://greptime.com/blogs/2026-05-09-opentelemetry-genai-semantic-conventions); [John Hodge, Jul 2026](https://john-hodge.com/blog/opentelemetry-genai-semantic-conventions/)
- The first standalone release, **v0.1.0 (21 Nov 2026)**, depends on semconv v1.45.0. Changes:
  - Client agent span renamed `gen_ai.client.invoke_agent`, with `gen_ai.invoke_agent.internal` for in-process agents. The `invoke_workflow` span is merged into the internal invoke_agent span.
  - `gen_ai.execute_tool` span and duration metric.
  - New `plan` operation for planning and decomposition.
  - `gen_ai.agent.name` is sampling-relevant.
  - Token usage histogram split into input and output.
  - `top_k` becomes int.
  - MCP metrics adjusted.
  - **A2A client and server span conventions added.**
  — [semantic-conventions-genai releases](https://github.com/open-telemetry/semantic-conventions-genai/releases)
- Stability: every `gen_ai.*` attribute, span, metric and event is still "Development", not Stable (reported July and November 2026). — [John Hodge, Jul 2026](https://john-hodge.com/blog/opentelemetry-genai-semantic-conventions/); [dev.to azena-ai](https://dev.to/azena-ai/opentelemetrys-genai-semantic-conventions-are-not-stable-yet-heres-what-actually-shipped-in-2026-3mke)

**OIP and ONNX**
- OIP: see section 1. Dynamo's frontend also serves KServe v2 gRPC, so OIP is a cross-vendor contract between KServe, Triton/Dynamo and MLServer. — [Dynamo KServe gRPC frontend](https://docs.nvidia.com/dynamo/knowledge-base/modular-components/frontend/kserve-grpc-frontend); [MLServer docs](https://mlserver.readthedocs.io/en/stable/user-guide/custom.html)

### Inferences
- For a new harness in late 2026:
  - **MCP** is the default for exposing tools and resources, including non-LLM models wrapped as tools with `inputSchema`/`outputSchema`.
  - **A2A** is the default for exposing or consuming whole agents across process and vendor boundaries.
  - **OTel GenAI semconv** is the default for traces. Expect breaking renames, because it is still Development.
  - **OIP** is the default wire contract for calling tensor or predictive models.
  - ONNX (model format) is relevant only if vian packages or runs models itself.
- A2A's `Part` (text | raw bytes | url | JSON data, plus mediaType) and per-skill `inputModes`/`outputModes` form a usable **modality-neutral message envelope**. MCP's `outputSchema` + `structuredContent` provides **typed results**. Together they could express a classifier's call (JSON in, `{label, score}` out) as well as an LLM's.
- The OTel GenAI conventions now have spans for inference, invoke_agent, execute_tool, plan, MCP and A2A, but nothing for "predict" on a classical model. Classical ML calls would need custom attributes or generic RPC spans.

### Gaps
- I could not confirm the current AAIF project roster beyond MCP, goose, AGENTS.md and A2A. One source mentions Agent Skills, which is unverified.
- I found no independent (non-LF, non-vendor) adoption metrics for A2A.
- I found no 2026 status for AGNTCY beyond the IETF draft, or for whether AGNTCY is aligning OASF with A2A AgentCards.
- I did not verify the ONNX spec's 2026 version or any ONNX-for-LLM standard.

---

## 4. Framework-agnostic observability and evals platforms

### Takeaway
The open *standard* layer is **OpenTelemetry** (GenAI semconv) plus **OpenInference** (Arize's Apache-2.0 conventions). The platforms differ in license. Langfuse core is MIT (now owned by ClickHouse). OpenLLMetry is Apache-2.0 (Traceloop, now owned by ServiceNow). Phoenix is ELv2 source-available. LangSmith, Braintrust and W&B Weave are proprietary SaaS, but all three accept OTLP. 2026 was a consolidation year.

### Cited Findings
- **Langfuse:** ClickHouse announced its acquisition of Langfuse on 16 Jan 2026. Core features stay under MIT, Langfuse Cloud continues, and self-hosting is still supported. Langfuse has run on ClickHouse since v3. — [ClickHouse blog](https://clickhouse.com/blog/clickhouse-acquires-langfuse-open-source-llm-observability); [Langfuse: joining ClickHouse](https://langfuse.com/blog/joining-clickhouse); [InfoWorld](https://www.infoworld.com/article/4118621/clickhouse-buys-langfuse-as-data-platforms-race-to-own-the-ai-feedback-loop.html)
- **OpenLLMetry / Traceloop:** ServiceNow acquired Traceloop (reported 2 Mar 2026; one tracker says it closed 5 May 2026). OpenLLMetry stays Apache-2.0, and Traceloop goes into ServiceNow's AI Control Tower. The reported $60–80M price is unconfirmed. — [Traceloop blog](https://www.traceloop.com/blog/traceloop-is-joining-servicenow); [Dutch IT Channel, 3 Mar 2026](https://www.dutchitchannel.nl/news/726264/servicenow-neemt-ai-start-up-traceloop-over)
- **Arize Phoenix:** the server is under Elastic License 2.0 (source-available, not OSI). Self-hosting is free, but it cannot be offered as a managed service. Third parties report that the phoenix-otel and phoenix-client packages are Apache-2.0. — [Phoenix license docs](https://arize.com/docs/phoenix/self-hosting/license); [Langfuse comparison](https://langfuse.com/compare/arize-phoenix)
- **OpenInference:** Arize maintains it under Apache 2.0, and any OTel backend can consume it. Since May 2026, Phoenix converts OTel GenAI semconv attributes to OpenInference automatically. Arize AX added native OTel GenAI support, and Arize expects the two to converge. — [Phoenix release note, 15 May 2026](https://arize.com/docs/phoenix/release-notes/05-2026/05-15-2026-otel-semconv-conversion); [Arize AX blog](https://arize.com/blog/arize-ax-opentelemetry-genai-semantic-conventions/); [OpenInference GitHub](https://www.github.com/Arize-ai/openinference)
- **LangSmith** (proprietary) ingests OTLP at `<LANGSMITH_ENDPOINT>/otel` and has a collector proxy. — [LangSmith OTel docs](https://docs.langchain.com/langsmith/trace-with-opentelemetry); [LangChain blog: end-to-end OTel](https://blog.langchain.com/end-to-end-opentelemetry-langsmith)
- **W&B Weave** (proprietary) has an OTLP endpoint (protobuf only) and recommends a newer "OTel-native workflow" into its Agents view. One source claims Weave was succeeded by "CoreWeave Agent Lens", which is unverified and contradicted by active Weave docs. — [Weave OTel docs](https://docs.wandb.ai/weave/guides/tracking/otel); [Dash0 comparison](https://www.dash0.com/comparisons/best-llm-observability-tools)
- **Braintrust** (proprietary): secondary sources say it accepts OTLP, but I did not verify this against Braintrust docs. — [dev.to comparison](https://dev.to/gabrielanhaia/langfuse-vs-langsmith-vs-phoenix-vs-braintrust-the-honest-2026-comparison-253p)

### Inferences
- Emitting **OTel with GenAI semconv** (optionally with OpenInference attributes) keeps vian portable across all six platforms. Lock-in moves to the eval and dataset layer, not tracing.
- Given the acquisitions (ClickHouse, ServiceNow), the instrumentation standard is a safer dependency than any one vendor's SDK.

### Gaps
- I did not verify Braintrust's OTel support or license from primary docs.
- I found no comparison of how these platforms handle **non-LLM** spans (classifier predictions, rule firings). That is worth testing directly.

---

## 5. Design patterns for one interface spanning LLMs and non-LLM models

### Takeaway
The existing art converges on a few building blocks:
1. A **typed signature**: inputs schema, outputs schema and a params schema (MLflow, OIP metadata, MCP input/outputSchema, BentoML type hints).
2. **Modality-tagged parts or content** using media types (A2A Part, MCP content types).
3. A **capability descriptor**: skills, tags, modes and task type (A2A AgentCard/AgentSkill, OASF records/modules, Dynamo `--task`).
4. **Codecs** that turn wire payloads into native types (MLServer content types).
5. **Composition graphs** over heterogeneous nodes (ensembles, Ray handles, Seldon pipelines).

No single standard combines all five.

### Cited Findings
- **MLflow ModelSignature** has three parts: an inputs `Schema`, an outputs `Schema` and a `ParamSchema` for inference-time params with defaults. It is enforced when a model is loaded as pyfunc, and `AnyType` skips validation (MLflow ≥ 2.19). Array and Object types arrived in 2.10. — [MLflow signatures docs](https://mlflow.org/docs/latest/ml/model/signatures/)
- **OIP model metadata** carries tensor name, datatype and shape per input and output, plus `platform` and `versions`. Free-form `parameters` hold model-specific knobs. — [KServe OIP](https://kserve.github.io/website/docs/concepts/architecture/data-plane/v2-protocol)
- **MLServer codecs**: `content_type` decides how V2 tensors decode into pandas, NumPy, strings or custom types such as images. — [MLServer content types](https://mlserver.readthedocs.io/en/latest/user-guide/content-type.html)
- **MCP**: `inputSchema` plus optional `outputSchema`, with `structuredContent` that must conform. Content is MIME-typed: text, image, audio or resource. — [MCP Tools spec](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)
- **A2A**: AgentCard `defaultInputModes`/`defaultOutputModes`, AgentSkill `inputModes`/`outputModes`/`tags`/`examples`, and Part as a one-of text, raw, url or data with `mediaType`. — [A2A spec](https://a2a-protocol.org/latest/specification/)
- **OASF**: a record plus composable modules, with a skill taxonomy for describing agent capabilities. — [OASF docs](https://docs.agntcy.org/pages/oasf.html)
- **Task-typed endpoints**: Dynamo registers Triton models by `--task` (classify → `/v1/classify`, embeddings → `/v1/embeddings`). — [Dynamo Triton overview](https://docs.nvidia.com/dynamo/knowledge-base/modular-components/backends/triton/overview)
- **BentoML**: a Pydantic or type-hint signature generates the API, client and UI, and validates before execution, for both classifiers and LLMs. — [BentoML IO types](https://docs.bentoml.com/en/latest/build-with-bentoml/iotypes.html)
- **Common agent base class**: Microsoft Agent Framework's `AIAgent` / `SupportsAgentRun` lets LLM and non-LLM agents share one run interface. — [MS Agent Framework custom agents](https://learn.microsoft.com/nb-no/agent-framework/agents/providers/custom)

### Inferences (design guidance for vian; this is synthesis, not sourced fact)
- **Replace "instructions + prompt + tools" with a generic `invoke(Request) -> Response` contract**, where:
  - `Request` = typed `inputs` (validated against an input schema) + `params` (validated against a params schema, MLflow-style) + optional `context` (conversation, memory) + `metadata`.
  - `Response` = typed `outputs` (validated against an output schema) + `usage` + `trace/explanation` + `model_version` + `determinism` flag.
- **Make the LLM chat shape a specialization, not the base.** An `LLMModel` declares an input schema of `{messages: Part[], tools?: ToolSpec[], instructions?: str}` and an output schema of `{message, tool_calls?}`. A classifier declares `{features: object | tensor} → {label, scores}`. A DMN decision declares its own inputs and outputs and is `deterministic: true`. An RL policy declares `{observation} → {action, value?}`.
- **Use media-typed Parts (A2A-style) for payloads** so text, image, audio, tensors (e.g. `application/x-oip-tensor` or NumPy) and JSON all fit in one envelope.
- **Publish a capability descriptor per model** with:
  - task type (generate / classify / embed / decide / plan / act)
  - I/O schemas and modes
  - determinism
  - latency and cost class
  - version
  - provenance and model-card links

  Then the same descriptor can be projected outward as an MCP tool (`inputSchema`/`outputSchema`), an A2A AgentSkill, or an OIP model-metadata response.
- **Adapters at the edge:** OpenAI/Anthropic-style chat adapters for LLMs, an OIP client adapter for KServe/Triton/MLServer models, a REST adapter for DMN engines, and an RLlib PolicyClient adapter.
- **Composition as a first-class graph:** heterogeneous nodes, with the controller able to be an LLM, a planner or a rules engine. This follows the solver-first evidence in section 2.
- **Telemetry:** map LLM calls to OTel GenAI inference spans, agents to `invoke_agent`, tools to `execute_tool`, and planners to `plan`. Define custom attributes for classical `predict`/`decide`, because the GenAI semconv has none.

### Gaps
- I found no published standard or framework that defines a single cross-paradigm "model" interface covering LLMs, classifiers, decision models and RL policies together. This appears to be an open design space, which is itself a signal.
- I did not research Hugging Face model cards or pipeline task taxonomies, or ML metadata standards such as the ML Commons Croissant format, as capability-descriptor sources. Both are candidates for follow-up.
