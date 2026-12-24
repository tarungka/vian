# Rex, herdr and the agent-supervisor / agent-multiplexer category (as of 2026-12-21)

Method note: Facts marked "GitHub API, 2026-12-21" were pulled live with `gh api` on 2026-12-21. Web articles are dated where the source gives a date. Rex itself is closed source, so its internals come only from press and review articles, which do not always agree.

## 1. What exactly are "rex" and "herdr"? (identification)

### Takeaway
**herdr** can be identified with high confidence: it is herdr.dev, an Apache-2.0 Rust "runtime your coding agents live on" (a TUI multiplexer plus a newer desktop app and a headless core). **"rex"** is most likely **Rex, the closed-source terminal workspace/multiplexer from Superlogical** (Mitchell Hashimoto's company). It opened to everyone on 2026-12-03 and has a large ecosystem of agent-orchestration plugins. Several smaller GitHub projects called "rex-*" are plugins *for* that Rex, not separate products. Confidence: high, but the user did not say which one they meant, so verify with them.

### Cited Findings
**herdr**
- Repo `herdrdev/herdr`: "the runtime your coding agents live on", Rust, Apache-2.0, created 2026-03-27, 56,030 stars, 4,516 forks, last push 2026-12-05 — [GitHub API, 2026-12-21](https://github.com/herdrdev/herdr)
- Sibling repos: `herdrdev/herdr-app` (desktop app, Rust, created 2026-10-16, 4,276 stars) and `herdrdev/herdr-core` ("terminals for coding agents", Rust, 1,337 stars) — [GitHub API, 2026-12-21](https://github.com/herdrdev/herdr-app), [herdr-core](https://github.com/herdrdev/herdr-core)
- Release cadence: v0.7.4 on 2026-07-15, last stable v0.9.5 on 2026-10-14, then rolling "preview-YYYY-MM-DD" builds (latest 2026-12-05) — [GitHub releases](https://github.com/herdrdev/herdr/releases)
- Top contributor: `ogulcancelik` with 1,322 commits, far ahead of the next human contributor (150). Bot accounts (`akbash-bot`, `kangal-bot`) also have many commits, so a single maintainer built most of it with agent help — [GitHub contributors API](https://github.com/herdrdev/herdr)
- Herdr's own site names no company or founder. It links the `herdrdev` GitHub org, Discord and X. Everything is free and open source (app, herdr-core, TUI) — [herdr.dev](https://herdr.dev/)
- Third-party sources disagree on authorship and popularity. One credits ogulcancelik with about 22.1k stars, another "Herdr, Inc." with about 9.2k. Both figures are older snapshots than the 56k measured on 2026-12-21 — [skillsllm](https://skillsllm.com/skill/herdr); conflict noted via [web search summary of Paralect/Medium/etc.](https://www.paralect.com/stack/herdr)
- heise/iX (2026-11-02): Herdr released a standalone desktop app for Linux, macOS and Windows, built on the GPUI framework. It relies on a new background service, herdr-core (`hc`). The older console version keeps its own server, and the two do not share sessions — [heise](https://www.heise.de/en/news/Herdr-desktop-app-A-hub-for-AI-coding-agents-11508175.html)

**Rex**
- Rex is "the terminal workspace by Superlogical". It has a documented Lua config, CLI and server API, and the awesome list described it as being "in closed beta" — [awesome-rex](https://github.com/beejmaxx/awesome-rex)
- Superlogical was co-founded by Mitchell Hashimoto (Ghostty, HashiCorp/Terraform/Vagrant/Vault). About 50 people used Rex privately for months. The public beta opened 2026-10-05 and had over 100,000 daily active testers. Just under 140,000 people were invited from the waitlist, and the waitlist was removed for everyone on 2026-12-03 — [Kunal Ganglani review](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)
- HN reception figures conflict: "#1 on Hacker News with 996+ points and 347+ comments" ([Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)) versus "over 700 Hacker News upvotes" ([search summary of aitoolly/geekiki/etc.](https://aitoolly.com/ai-news/article/2026-12-04-rex-is-now-available-to-everyone-superlogical-launches-its-modern-terminal-tool)). A separate HN thread on the company's founding (2026-07-29) reportedly reached 796 points and 458 comments — same search summary, unverified.
- Rex is free and self-hosted with no per-seat fee, but closed source. Paid team features are signalled on the roadmap — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer); final pricing and licensing tiers are unannounced — [CodeSource, 2026-12-04](https://codesource.io/blog/superlogical-rex-architecture-libghostty-multiplexer)
- No public "Rex" source repo turned up in a GitHub search. The top "rex terminal" repos are community add-ons: awesome-rex (647 stars), gorex clone (396), frex (168), etc. — [GitHub search, 2026-12-21](https://github.com/beejmaxx/awesome-rex)

**Other candidates named "rex" (lower likelihood)**
- `rex-dtx/agent-orchestrator`, an "Agent IDE" that plans tasks, spawns agents and handles CI fixes, merge conflicts and reviews. The URL now redirects to `harrydev86/agent-orchestrator` (0 stars, created 2026-09-03), so it looks like a fork or copy of the popular `agent-orchestrator` project — [GitHub](https://github.com/rex-dtx/agent-orchestrator); [GitHub API, 2026-12-21]
- Rex plugins named "rex-orchestrator", "rex-pack", "rex-agent-teams", "rex-agent" and "rex-agents" (dcsg, rudoi, boundsj, davidbzyk, iliyavalchanov, lapierrejl). Each one orchestrates Claude Code, Codex, Grok, Gemini or Pi *inside Rex panes*. All are unofficial. For example, rex-agents says "Not made or endorsed by Superlogical", is MIT licensed and is written in Go — [rex-agents README](https://github.com/lapierrejl/rex-agents); [dcsg/rex-orchestrator](https://github.com/dcsg/rex-orchestrator); [boundsj/rex-pack](https://github.com/boundsj/rex-pack)

### Inferences
- The user names rex and herdr together, and both are "persistent terminal servers that supervise coding agents with working/blocked/done status", so "rex" almost certainly means Superlogical Rex. The two are also explicitly linked: a `herdr2rex` migration tool exists, and herdr and Rex both use the OSC 7501 status protocol (see below).
- Both launched in 2026 and grew fast: herdr from creation in March to 56k stars by December, and Rex to about 140k invites. That makes them the two most prominent "agent multiplexers" of late 2026.

### Gaps
- The legal entity behind herdr ("Herdr, Inc."?) and the maintainer's full identity are not confirmed by a primary source.
- The original Rex HN launch thread was not fetched. Points and comments figures conflict and are reported secondhand.
- The New Stack article on Rex returned 403 and could not be read.

## 2. Architecture: how they run, supervise and persist agents

### Takeaway
Both are **"own the PTY, not the agent"** designs. A long-lived local or remote server holds the terminal processes, and thin, disposable clients attach to it. Agents stay unmodified CLIs (Claude Code, Codex and others). Supervision comes from a status channel (escape sequences, hooks or screen heuristics) plus a scriptable CLI/socket API, so agents can drive other agents. Neither one sandboxes agents. Isolation is left to git worktrees, remote machines or VMs.

### Cited Findings
**herdr (TUI `herdr` + desktop app + headless `hc` core)**
- A background server keeps terminals running when the client closes or SSH drops, and `ctrl+b q` detaches. It is "one rust binary, no electron" and runs in whatever terminal you already use. herdr does not wrap or replace agents: "it owns their terminals." — [herdr README](https://github.com/herdrdev/herdr)
- Desktop app: agents run in herdr-core, "a small server on your machine". Quitting, updating or crashing the app leaves agents running. If herdr-core stops or the machine reboots, the programs stop, and panes come back as a shell in the same folder — [herdr.dev](https://herdr.dev/)
- herdr-core (`hc`) "draws nothing" and can be used from a shell, an agent or your own app: `hc run`, `hc run --bg --name web`, `hc ls`, `hc attach`, `hc read --lines 100`. `hc run --keep` keeps a terminal through program loss, and "Recovery starts a fresh shell, never reruns the task." An optional `restore_screen` shows the lost program's last screen — [herdr-core README](https://github.com/herdrdev/herdr-core)
- herdr-core has "draft wait": sends and parent notes wait up to 60s (configurable) while the human has an unfinished draft in the input box, so agent messages don't clobber human typing — [herdr-core README](https://github.com/herdrdev/herdr-core)
- Persistence (TUI): `session.json` stores workspaces, tabs, panes, cwd, layout and focus. `session-snapshots/` keeps up to 48 snapshots at most once per 15 min. `session-backups/` keeps the last 3 corrupt or newer-version files and never auto-restores them. Pane screen history is opt-in because output may contain secrets — [herdr session state docs](https://herdr.dev/docs/session-state/)
- What survives: detach keeps everything. A server restart keeps the layout but not the processes, and conversations come back only via native session resume, where official integrations report a session ref (e.g. `claude --resume <id>`, `codex resume <id>`; Claude Code needs integration v6 and Codex v5). Anything unsupported or stale falls back to a shell in the saved dir. An experimental `herdr update --handoff` transfers live PTYs and processes across an upgrade, but in-flight API waits and subscriptions are interrupted. There is a 64-pane batch limit on older servers. On Linux with logind, herdr asks for a brief shutdown delay to save — [herdr session state docs](https://herdr.dev/docs/session-state/)
- Socket API: a Unix domain socket or Windows named pipe carrying newline-delimited JSON {id, method, params}. Methods include `workspace.create`, `tab.create`, `pane.split`, `agent.start`, `pane.send_text/keys/input`, `pane.read`, `agent.wait` (server-owned, event-driven, and pinned to the pane occupant so a replacement process cannot satisfy it), `agent.prompt` with wait, `events.subscribe`, `session.snapshot`, and worktree methods. Event history is bounded and not durable. A slow subscriber gets `events_lost` and must resubscribe and reconcile via `session.snapshot`. No explicit socket auth is documented — [herdr socket API docs](https://herdr.dev/docs/socket-api/)
- Remote: SSH machines are added (`hc machine add vps`) and appear in one combined sidebar with independent reconnects. Tailscale works. Mobile apps (iOS/Android) connect directly to your machines, with "No account" and no relaying through Herdr's servers — [herdr.dev](https://herdr.dev/); [README](https://github.com/herdrdev/herdr)
- Agent-to-agent: `hc run --bg codex "..."` starts helpers, `hc send` steers them, and helpers report back as `<hc from=...>` messages in the caller's input. `hc --skill` prints agent docs in one read — [herdr.dev](https://herdr.dev/); [herdr-core README](https://github.com/herdrdev/herdr-core)
- Customization: plain files in `~/.config/herdr-app` plus JavaScript "mods" that run unsandboxed with user permissions, which the developers themselves warn about. The gallery lists 899 layouts, 1,812 mods and 1,545 people — [heise](https://www.heise.de/en/news/Herdr-desktop-app-A-hub-for-AI-coding-agents-11508175.html); [herdr.dev](https://herdr.dev/)

**Rex (Superlogical)**
- Rex merges terminal emulator, transport and multiplexer into one program. Clients get the full PTY stream, not a screen-diffed viewport. The server is the source of truth and clients are disposable. Scrollback is per client. Sessions persist across disconnects, server updates, crashes and reboots. Hashimoto: the server has "no concept of a terminal", and a terminal is one kind of "block" — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)
- The Rex 1.0 server holds PTYs and process trees on Linux, FreeBSD and Windows. It does no server-side re-emulation and tees raw PTY bytes to clients, which emulate with libghostty (MIT, Zig/C). SSH and Tailscale are built in. Every CLI subcommand supports JSON output, and config is Lua 5.1 `init.lua` — [CodeSource, 2026-12-04](https://codesource.io/blog/superlogical-rex-architecture-libghostty-multiplexer)
- Clients: a native macOS app (which can host its own server), iPhone and iPad. The Windows client was in testing with about 5,000 users, and Android was internal only — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer). Linux and Windows desktop clients are still in testing — [CodeSource](https://codesource.io/blog/superlogical-rex-architecture-libghostty-multiplexer). The community fills the gap with many unofficial Android, Linux and web clients — [awesome-rex](https://github.com/beejmaxx/awesome-rex)
- Agent CLI: an agent or script can start a command in a new pane on any host and wait for completion or a signal ([Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)). Reported commands include `rex split --split=right`, `rex send` and `rex send-key`. `rex skill setup` installs a skill into supported agents and a start hook for agents with hooks (Claude Code, Codex, OpenCode, Pi) — [search summary of MindStudio/other reviews](https://www.mindstudio.ai/blog/rex-terminal-mitchell-hashimoto) (not independently verified against Rex docs)
- Status and recovery protocols: **OSC 7501 Program Status Protocol** (idle/working/blocked/done/error) and **OSC 7577 Program Resume Protocol** (PIDs, launch args, timestamps and cryptographic tokens, so state can be verified and restored after server restarts). Both are open escape-sequence specs — [CodeSource](https://codesource.io/blog/superlogical-rex-architecture-libghostty-multiplexer). Community integrations such as `opencode-osc7577` and `nvim-osc7577` adopt the resume protocol — [awesome-rex](https://github.com/beejmaxx/awesome-rex)
- "Activity Mode" groups processes into working / waiting on you / done and sends rich notifications on state change — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)
- Despite the claim of persistence across reboots, the community built many recovery add-ons (rexume, rexurrect, rex-resurrect, rex-agent-resume, rex-recover) to restore sessions and agent conversations "after the Rex server stops". That suggests process survival across server restarts is not complete in practice — [awesome-rex](https://github.com/beejmaxx/awesome-rex)

### Inferences
- **Shared protocol layer:** herdr's desktop app reads OSC 7501, the same status protocol CodeSource attributes to Rex. Which project originated it is unclear, but it is becoming a de facto cross-tool standard for "agent says what state it is in". A harness that emits OSC 7501/7577 (or an equivalent event) gets free UI support in both tools.
- **Honest durability model:** neither tool can make a crashed agent process survive. Both persist *layout plus a resumable conversation reference* and rely on the agent's own resume command. Durability of the conversation therefore lives in the agent (e.g. Claude Code's transcript), not in the multiplexer.
- Rex's "persists across reboots" marketing claim is contradicted in practice by the community recovery tools. Treat it as "server restarts are survivable with resume tokens", not "processes survive".

### Gaps
- Rex's official docs were not reached. CLI command names come from secondary reviews.
- Rex's implementation language is not stated (the clients use libghostty, Zig/C).
- Neither tool documents authentication on its local control socket. herdr's relies on local transport permissions.

## 3. Supported agents and model/agent-agnosticism

### Takeaway
Both are agent-agnostic by construction. Anything that runs in a terminal works, and richer status or resume comes from per-agent integrations or self-reporting via escape sequences. herdr publishes the most explicit support matrix (around 25 CLIs).

### Cited Findings
- herdr detects state by finding the agent's process in each pane and reading the bottom of the screen against a "detection manifest". Integration reports override screen reading, and self-reporting agents decide their own state. "Blocked" is strict: it is set only when the screen matches known approval, question or permission UI, otherwise it falls back to idle — [herdr agents docs](https://herdr.dev/docs/agents/)
- herdr support tiers: screen-read plus installable integration for Claude Code, Codex, GitHub Copilot CLI, Cursor Agent CLI, Droid, Devin CLI, Hermes Agent, Qoder, Qwen Code, Grok CLI, Antigravity CLI and Letta Code. Integrations also report state for OpenCode, Pi, Kimi Code and Kilo Code. OMP and MastraCode need the integration for state. Amp, Kiro CLI and Maki have state only, and Gemini CLI and Cline are "less tested". Self-reporting with nothing to install: Command Code, Crush, Kiro CLI, Muse Code, Prime Agent — [herdr agents docs](https://herdr.dev/docs/agents/)
- The desktop app says any terminal agent works. Agents implementing OSC 7501 report status, and those without it show none. Agents run inside tmux within Herdr can't report through tmux — [herdr.dev](https://herdr.dev/)
- Rex: Claude Code and Codex CLI ran side by side without special configuration in testing. The `rex skill setup` targets are Claude Code, Codex, OpenCode and Pi — [search summary of the Ganglani/MindStudio reviews](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer). Community plugins add Grok, Gemini, Amp, Copilot CLI, Hermes, T3 Code and Gas City — [awesome-rex](https://github.com/beejmaxx/awesome-rex)

### Inferences
- "Model-agnostic" here means agent-CLI-agnostic. Neither tool calls models. They supervise whatever agent binary you bring, which carries its own subscription or credentials. The rex-* plugins explicitly pitch "on your existing sign-in" — [rex-pack](https://github.com/boundsj/rex-pack).
- Screen-scraping detection is brittle, since every agent UI change can break the manifest. That is why both tools push agents toward self-reporting protocols.

### Gaps
- No public data on how often herdr's detection manifests break across agent releases.

## 4. Human-in-the-loop, parallelism, isolation, observability

### Takeaway
The human loop is **attention routing**. A sidebar or notifications show which agent is blocked, and you can attach and type, including from a phone. Parallelism is unlimited panes across local and remote hosts. Isolation is weak by default (same user, same filesystem). Worktrees, VMs and diff-review panes come from plugins or the socket API. Observability is live screens plus status events, not structured traces.

### Cited Findings
- herdr: every pane is marked working/blocked/idle, "never hunt for the stuck one" — [README](https://github.com/herdrdev/herdr). Mobile apps let you see which agents need you and reply by typing, pasting screenshots or talking — [herdr.dev](https://herdr.dev/)
- herdr's socket API exposes worktree methods and `worktree.*` events, plus `pane.output_matched` events — [socket API](https://herdr.dev/docs/socket-api/)
- herdr-core lets you attach to any terminal and "take over" from an agent — [herdr-core README](https://github.com/herdrdev/herdr-core)
- Rex's isolation, review and worktree features come from the community: `bullpen` (a Rex pane plus git worktree per task with a live board), `rex-launch` (an agent in a new worktree), `orbital` (a review pane where you comment on diff lines and send the review back), `Glade` (a self-hosted SSH gateway running each Rex session on a separate machine or container), and `rexboard` (a cross-host attention board) — [awesome-rex](https://github.com/beejmaxx/awesome-rex); [GitHub search, 2026-12-21](https://github.com/xuorig/orbital)
- Rex reviewer: the agent-facing CLI is "a privileged attack surface". Approval gates and prompt-injection defences must be added above it — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)
- rex-agents' message delivery types into an agent's pane only "while the agent is at rest, never while it is working, waiting on a permission prompt, or holding a draft in its input box" — [rex-agents README](https://github.com/lapierrejl/rex-agents)

### Inferences
- These tools deliberately keep the agent's native TUI as the human interface and add a supervision layer around it. That contrasts with Conductor- or Vibe-Kanban-style apps that re-render agent output in their own UI.

### Gaps
- No structured telemetry export (OTel, traces, cost) was documented for either tool.

## 5. Strengths and known weaknesses

### Takeaway
herdr is open source, fast-moving, explicit about failure semantics and has a rich API, but it is mostly a single-maintainer project with a split TUI/app session model and unsandboxed mods. Rex has world-class terminal engineering, cross-device handoff and open status/resume protocols, but it is closed source, Mac-first and very new.

### Cited Findings
- herdr weaknesses: restored sessions don't keep original processes, and Windows is beta ("endpoint-protected Windows") — [README](https://github.com/herdrdev/herdr). TUI and app sessions are not shared — [heise](https://www.heise.de/en/news/Herdr-desktop-app-A-hub-for-AI-coding-agents-11508175.html). Event history is non-durable, and `events_lost` forces a full reconcile — [socket API](https://herdr.dev/docs/socket-api/). Package-manager installs can't use live handoff — [session state](https://herdr.dev/docs/session-state/)
- Rex weaknesses: Mac-first with Windows/Android gaps and harder Linux support, closed source and not auditable, tmux muscle memory and plugins don't carry over, young ecosystem — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)
- Rex strengths versus tmux/zellij: no leader key, native scrolling and selection, agents drive it through a first-class CLI instead of scraping, cross-device handoff by default — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)

### Inferences
- Rex's ecosystem (dozens of add-ons within weeks, per awesome-rex) and herdr's star count both show strong demand for a supervision substrate that is not tied to any single agent vendor.

### Gaps
- No independent reliability benchmarks (crash rates, max panes) were found for either tool.

## 6. The wider category and its main peers (metrics from GitHub API, 2026-12-21)

### Takeaway
The category splits into (a) **terminal-level supervisors/multiplexers** (herdr, Rex, cmux, Claude Squad and dozens of small TUIs), (b) **desktop/web parallel-agent apps with worktree plus diff review** (Vibe Kanban, Conductor-likes such as Paradev, Crystal/Nimbalyst, Coder's app, Agent Orchestrator), (c) **autonomous task runners and swarms** (OpenAI Symphony, Gas Town) and (d) **full agent platforms** (OpenHands). The curated awesome-agent-orchestrators list (2,604 stars) uses roughly this taxonomy.

### Cited Findings
- awesome-agent-orchestrators categories: Parallel Coding Agents (Terminal), Parallel Coding Agents (Desktop & Web), Multi-Agent Swarms, Autonomous Loop Runners, Autonomous Task Runners, Agent Infrastructure & Primitives, Personal Assistants. It lists around 40 terminal tools alone (agent-deck, dmux, pando, pohunek, Calyx, termany, Termio, Vigil, Cyclops and others) — [awesome-agent-orchestrators](https://github.com/andyrewlee/awesome-agent-orchestrators)
- Peer metrics (stars / language / license / created / last push):
  - OpenHands: 95,961 / TypeScript / MIT / 2024-03 / 2026-12-21 — [GitHub](https://github.com/OpenHands/OpenHands)
  - herdr: 56,030 / Rust / Apache-2.0 / 2026-03 / 2026-12-05 — [GitHub](https://github.com/herdrdev/herdr)
  - tmux, for reference: 51,001 / C / ISC — [GitHub](https://github.com/tmux/tmux)
  - cmux (manaflow-ai): 29,261 / Swift / unspecified license / 2026-01 / 2026-12-21, "Ghostty-based macOS terminal with vertical tabs and notifications for AI coding agents" — [GitHub](https://github.com/manaflow-ai/cmux)
  - Vibe Kanban (BloopAI): 29,063 / Rust / Apache-2.0 / 2025-06 / 2026-12-05 — [GitHub](https://github.com/BloopAI/vibe-kanban)
  - OpenAI Symphony: 28,562 / Elixir / Apache-2.0 / 2026-02 / last push 2026-09-15, "turns project work into isolated, autonomous implementation runs" — [GitHub](https://github.com/openai/symphony)
  - Gas Town (Steve Yegge's, now `gastownhall/gastown`): 19,164 / Go / MIT / 2025-12, "multi-agent workspace manager" — [GitHub](https://github.com/gastownhall/gastown)
  - Paradev (the repo `superset-sh/superset` redirects here): 17,580 / TypeScript / MIT, "open-source Codex App and Conductor alternative… with your own subscriptions" — [GitHub](https://github.com/ParadevAI/Paradev)
  - Agent Orchestrator (`OrchestratorInc/agent-orchestrator`, which `ComposioHQ/agent-orchestrator` redirects to): 16,044 / TypeScript / Apache-2.0, "Plan, run and supervise fleets of agents from task to merged PR… Claude Code, Codex & 35+ coding agents", desktop plus iPhone/Android — [GitHub](https://github.com/OrchestratorInc/agent-orchestrator)
  - Claude Squad: 9,005 / Go / AGPL-3.0 / 2025-03 / 2026-11-13, a detached background session plus worktree per agent — [GitHub](https://github.com/smtg-ai/claude-squad); [awesome list](https://github.com/andyrewlee/awesome-agent-orchestrators)
  - Crystal: 3,134 / TypeScript / MIT, now renamed "Nimbalyst", last push 2026-02 — [GitHub](https://github.com/stravu/crystal)
  - Coder's parallel-agent desktop app (`coder/mux` now resolves to `coder/xum`): 2,092 / TypeScript / AGPL-3.0 — [GitHub](https://github.com/coder/xum)
  - uzi: 583 / Go / MIT, last push 2025-06-04 (effectively dormant) — [GitHub](https://github.com/devflowinc/uzi)
  - Imbue Sculptor: 289 / Python / MIT, active 2026-12-20 — [GitHub](https://github.com/imbue-ai/sculptor)

### Inferences
- By popularity in late 2026, herdr is the leading open-source **supervisor/runtime** (about 2x cmux and Vibe Kanban). Rex is the leading closed-source one by user count. Early-2025 tools (uzi, Crystal, Claude Squad) have plateaued or been renamed.
- The category is converging on a common feature set: persistent server, attention states, agent-drives-agent API, worktree per task, diff-review-and-send-back, mobile replies.

### Gaps
- Conductor (Melty Labs, closed-source Mac app) has no public repo metrics and was not researched in depth here.
- Star counts are a weak proxy, and no download or DAU figures were found except Rex's beta numbers.

## 7. Lessons for "vian" (a model-agnostic harness)

### Takeaway
The robust pattern is to separate a durable **supervision substrate** (process ownership, status, resume, messaging) from the **agent/model**. State should be expressed in open, tiny protocols, and the system should be honest about what survives which failure.

### Cited Findings (bases for the lessons)
- Status as an open escape-sequence protocol (OSC 7501) and resume as a verifiable token protocol (OSC 7577) — [CodeSource](https://codesource.io/blog/superlogical-rex-architecture-libghostty-multiplexer)
- herdr's published survival matrix (detach / restart / update / handoff) and fallback-to-shell semantics — [herdr session state](https://herdr.dev/docs/session-state/)
- `agent.wait` pinned to the pane occupant, bounded events with `events_lost` plus snapshot reconcile — [herdr socket API](https://herdr.dev/docs/socket-api/)
- Draft-wait / "type only when at rest" input safety — [herdr-core](https://github.com/herdrdev/herdr-core); [rex-agents](https://github.com/lapierrejl/rex-agents)
- `hc run --keep`: "Recovery starts a fresh shell, never reruns the task" — [herdr-core](https://github.com/herdrdev/herdr-core)
- The agent-facing control API is a privileged attack surface that needs approval gates — [Ganglani](https://www.kunalganglani.com/blog/rex-terminal-ai-agent-multiplexer)

### Inferences (design recommendations)
1. **Server owns execution, clients are disposable.** Run agents or models under a long-lived vian daemon, with UI/CLI/mobile as reattachable views.
2. **A standard lifecycle state machine** (idle/working/blocked/done/error) that every backend emits: LLM, decision model or external agent CLI. Consider emitting OSC 7501-compatible signals so vian-run agents light up in herdr or Rex for free.
3. **Resume by reference, not by process.** Persist a verifiable resume token per run (à la OSC 7577), and publish an explicit survival matrix. Never silently rerun non-idempotent work (herdr's "never reruns the task").
4. **Strict "blocked" semantics.** Flag human-needed only on positive evidence, to avoid alert fatigue.
5. **Race-safe waits and messaging.** Pin waits to run identity, support event subscription with loss detection plus snapshot reconcile, and gate injected input on agent/human idleness.
6. **Agents drive agents through the same API humans use,** with a one-read skill/doc (`hc --skill`), and with approval policies because that API is privileged.
7. **Isolation is a pluggable layer** (worktree, container, remote VM). The multiplexers leave it out, and plugins fill the gap inconsistently. vian can make it first-class.
8. **Prefer self-reported state over screen scraping.** herdr's manifest approach works but is brittle.

### Gaps
- Not evaluated: how either tool handles cost or token accounting, or non-coding agents (decision models, other AI architectures). Both are coding-agent and terminal centric.
