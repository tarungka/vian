# vian

A crash-safe agent loop that works with any AI. This is the Python proof of concept.

Every step is saved to one SQLite file before anything happens, so vian can be killed at any moment,
carry on, and not repeat an action.

## Try it, no keys or money needed

    uv sync
    uv run vian demo            # list the demos
    uv run vian demo crash      # killed right after a refund leaves
    uv run vian demo refund     # you approve the refund

## Try it with a real AI

Sign in with `ant auth login` or set `ANTHROPIC_API_KEY`. For OpenAI, set `OPENAI_API_KEY`.

    uv run vian run "Read the files here and write a summary to summary.txt" \
        --folder ~/some/folder --model claude-opus-5-5 --money 0.50 --time 10m

vian can list, read and write text files in that folder. What it reads is sent to the AI provider.
It asks before every write. Hidden files are off limits. `vian settings` shows everything you can change.
Repeat `--model` to add a fallback.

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

## Not built yet

Shrinking long history, helper agents, backup and restore commands, and tracing.

## Working on it

    uv run pytest                          # takes over a minute, because it kills vian hundreds of times
    uv run python -m tests.make_spec       # rewrite the shared cases in spec/

`spec/` holds what a port to another language must match.
