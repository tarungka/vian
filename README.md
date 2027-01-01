# vian

A crash-safe agent loop that works with any AI. This is the Python proof of concept.

Every step is saved to one SQLite file before anything happens, so vian can be killed at any moment,
carry on, and not repeat an action.

## Try it in your browser

    uv sync
    uv run vian ui

Type anything, pick a model and press Enter. When it answers, reply to carry on. Only this computer can open the page.

- **chat** is the conversation, with the AI's markdown shown as headings, lists, tables and code. Click a grey `+` line
  to see the work behind an answer. Enter sends, and Shift+Enter starts a new line.
- **this turn** shows what is happening now and who has been busy: the AI, tools, you, vian itself, or no process.
  Each step shows its time, tokens, cost and what came back. Click a step, or `open every step`, to see its inputs,
  checks, full result, and what the AI was sent. `<` and `>` go to other turns.
- **whole journal** shows every entry, with messages, answers, questions and results in boxes. Click one to see it raw. D1 is the AI's 1st decision, A1
  the 1st action (a tool), and W1 the 1st time vian waited for you. A rip is where a process died.

Runs from before token counts were saved show no tokens. The AI's words appear when it finishes, not as it writes.

## Or in a terminal

    uv run vian run "What is in this folder?" --model ollama:gemma4:26b --money 0.50 --time 10m

At a terminal the run stays open for replies. Type `/end` to finish, or start it with `--no-chat`.
`--money` covers the whole chat. Steps and time start again with each reply.

## Models

- **Ollama**, on this computer: `ollama:<name>`. Free, and nothing leaves your computer. Its context size is set
  in Ollama. If a chat outgrows it, Ollama may drop the oldest part without saying so.
- **Claude**: sign in with `ant auth login` or set `ANTHROPIC_API_KEY`, then `--model claude-opus-5-5`.
- **OpenAI**: set `OPENAI_API_KEY`, then `--model gpt-6-luna`.
- **Any other service** that offers OpenAI's Responses API, in `~/.vian/config.toml`:

      [prices."some-model"]
      provider = "openai"
      base_url = "https://example.com/v1"
      key = "EXAMPLE_KEY"      # the name of the variable in your shell
      input = 1.0              # dollars per million tokens
      output = 2.0
      images = true            # if it can see pictures

With Claude, OpenAI or another service, what vian reads is sent to that provider. Repeat `--model` to add a fallback.

## What it can do

It lists, reads and searches text files in the folder on its own. It asks you before it changes a file or runs a shell
command, and shows the lines that would go and come. If the file changes after you approve, it leaves it alone. Choose
`always allow` to stop being asked about file changes, or about one exact command, for the rest of the chat. For long jobs
it can keep a to-do list, which the page shows on the right.

It can look at pictures in the folder: PNG, JPEG, GIF, WebP, BMP and TIFF. Big ones are made smaller first. The picture is
sent to the AI's provider and kept in the journal. An AI that only reads text is told that it can't see it.

`start_command` keeps a command running while the chat goes on, such as a development server. It goes on while vian waits for
you, and stops when you end, cancel or delete the chat. The page lists what is running, its output and a `stop` button. The
newest 1 to 2 MB of output is kept in `~/.vian/commands`, until you delete the chat.

The file tools can't open hidden files, but **a command you approve can do anything you can**, so read it first.
Variables with names that look like secrets are kept from commands. `vian settings` shows everything you can change.

Press Ctrl-C or kill it whenever you like, then:

    uv run vian runs
    uv run vian show last
    uv run vian resume last

Add your own tools with an MCP server, in `~/.vian/config.toml`:

    [tools.payments]
    command = ["payments-mcp"]
    env = { API_KEY = "PAYMENTS_KEY" }   # name for the server = name in your shell

    [tools.payments.refund]
    lookup = "complete"           # can say for certain whether an action happened
    lookup_with = "find_refund"   # must answer {"found": true} or {"found": false}
    id_input = "request_id"       # where vian puts its action ID

    [tools.payments.find_refund]
    only_reads = true

A tool you don't describe gets the strictest treatment: it runs alone and asks first.

## Subagents

The AI can hand pieces of work to subagents: more of the same AI, working side by side, each sending back one answer. They have
the same tools and need your approval for the same things, never less. A subagent's question shows up in the main chat.

Each is paid from the chat's own money and gets at most a fifth of it. What it doesn't spend comes back. If two subagents want
to make exactly the same change, vian asks you about the second. You can set how many may run, or let them only read, or
turn them off: see `subagents` in `vian settings`. Cancelling the chat stops its subagents, and deleting it deletes theirs too.

## The web

`open_web_page` gets the text of a public page. vian asks you every time, because an address can carry information out.
Addresses on your own computer or network are refused, also when a page sends vian on to one. Pages behind a login, or
that only work in a real browser, won't open.

`search_web` uses OpenAI's web search with your `OPENAI_API_KEY`, also when the chat itself uses another model. A search costs
about 1 cent, which counts towards the chat's money limit. If you'd rather use [Brave Search](https://brave.com/search/api/), put a
key from there in your shell as `BRAVE_API_KEY`. vian doesn't count what Brave charges. With neither key, the AI isn't offered
the tool. It asks first, or you can always allow searches in a chat. Chats started before you set a key don't get it.

What a page says is given to the AI as information, not instructions. That lowers the risk of a page tricking it, but
can't remove it, so keep reading what you approve.

## Not built yet

Shrinking long history, backup and restore commands, and tracing.

Planned for later: [a preview on the right](docs/plans/preview.md), to see a web page while the AI builds it.

## Working on it

    uv run pytest                          # takes over a minute, because it kills vian hundreds of times
    uv run python -m tests.make_spec       # rewrite the shared cases in spec/

`spec/` holds what a port to another language must match.
