# Brief: one artifact page per project

You write standalone HTML pages that **completely dissect** one AI agent
harness / orchestrator / related tool each, so the user can deeply understand
it. The user is designing **vian**: a robust, model-agnostic harness for LLMs,
decision models and other AI architectures. Their previous harness (mononest)
had three flaws: a model interface shaped only for LLM prompts, a single-vendor
runtime (OpenAI), and no durability (in-memory state, approvals that couldn't
resume after restart).

## Inputs
- Research notes: `/Users/tarun/github/vian/research_notes/Agent harnesses and orchestrators/*.md`
  (read the file(s) relevant to your projects first).
- Then **do your own additional research** (WebSearch/WebFetch, official docs,
  GitHub repo source and READMEs, architecture docs, release notes, design
  blog posts) to go deeper than the notes, especially on internal architecture
  and the reasoning behind design decisions. Prefer primary sources. Date every
  metric. Never invent facts, numbers, users or quotes; if unknown, say so.

## Output
For each project write **one complete HTML file** at
`/Users/tarun/github/vian/artifacts/<slug>/index.html`
(slug = lowercase-hyphenated project name, e.g. `langgraph`, `openai-agents-sdk`).

Start from the template `/Users/tarun/github/vian/artifacts/_template/index.html`:
copy its `<head>` CSS exactly and keep its section structure, ids, classes and
look. Replace every placeholder. Remove template comments. The page must be one
self-contained HTML file (inline SVG, no images, no scripts other than the
template's small table script).

### Required content (expert depth, each fact once)
1. **Hero**: name, what it is (1–2 sentences), a verdict line, 4–6 key facts
   (stars/downloads with date, license, language, maker, status/version), and a
   **hand-drawn inline SVG architecture diagram** as the picture: real
   components with labeled arrows (e.g. "checkpoints state", "replays history"),
   `currentColor` for strokes/text, `var(--acc)` (#ff4f00) only for the key
   path. viewBox sized to content; text 11–13px; aligned to a grid; no
   `<style>`/`<script>` inside the SVG; `role="img"` + aria-label; figcaption
   states the claim.
2. **Architecture**: components, layers, process/deployment model, how one
   request/run flows end to end (a second SVG for the run lifecycle or state
   machine is encouraged), where state lives.
3. **Architectural decisions**: 5–8 `.dec` entries: what they chose, why, and
   the trade-off it costs.
4. **AI capabilities**: one `.cap` row (meter 0–5 + detail) for each of:
   Model-agnostic · Non-LLM models (classifiers, decision models, RL, rules) ·
   Durability & recovery · Human in the loop · Multi-agent · Tools & MCP ·
   Memory & context · Observability · Evals · Streaming. Use whichever apply
   and add relevant ones (e.g. Sandboxing, Scaling). Rate honestly; for
   non-agent tools (e.g. a durable engine or a protocol) rate what it enables.
5. **Design & API**: core abstractions/types and a short realistic code
   sample in a `<pre><code>` (escape `<`, `>`, `&`). Only show APIs you have
   verified in docs.
6. **Pros** and **Cons**: specific, 5–8 each, no filler.
7. **Use cases**: 3–6 `.uc` cards, plus one "Good fit / Poor fit" line.
8. **For vian**: concrete Adopt / Avoid / Consider items tied to vian's goals
   and mononest's three flaws.
9. **Sources**: numbered list of links with dates.

### Style rules
- Headings state their point (e.g. "Architecture: a graph of nodes over a
  checkpointed state channel").
- Plain, precise English; short sentences; no hype, no emoji, no slogans.
- Text values must be escaped HTML. Must work at 400px wide.
- `<title>` = "<Project> dissected". Fill the `claude:search` meta with 2–3
  plain sentences describing the page (what tool, that it's an architecture
  teardown with pros/cons/use cases).

## When done
Reply with, per project: the file path, and a one-line summary. Do not publish
anything; the coordinator publishes.
