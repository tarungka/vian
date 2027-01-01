# Plan: a preview on the right

> **Status: planned, not started.** Put off on 2027-01-01 at the user's request ("defer it to be done later").
> Nothing here is built. Check it against the code before starting, since both may have moved on.

## What it's for

When the AI builds a web page, you should see it next to the chat, without opening another tab. The Codex desktop app has
this as part of a full built-in browser. This plan is only the small first step: looking at what was built.

It also fits the idea of an AI that builds screens for small businesses, such as salons and clinics ("AI-built UI").

## What you would see

    +--------+--------------------+--------------------------+
    | runs   | chat               | [facts] [preview]        |
    |        |                    | localhost:8765  reload   |
    |        | you: make a salon  | desktop  phone  new tab  |
    |        | booking page       | +----------------------+ |
    |        |                    | |                      | |
    |        | vian: done         | |   the page itself    | |
    |        |                    | +----------------------+ |
    |        | > type a message   |                          |
    +--------+--------------------+--------------------------+

- The right side gets two tabs: **facts** (what is there now) and **preview**. The preview is wider, and you can drag its edge.
- **Show preview** appears when there is something to show. It never opens by itself.
- It reloads after the AI changes a file. Buttons: reload, desktop or phone width, open in a new tab.
- On a narrow screen the preview takes the place of the chat, with a button to go back.

## What it can show

| | How |
|---|---|
| A site from `start_command` | vian finds its address in the command's output. You can also type one |
| An HTML file in the chat's folder | vian serves the folder itself, for reading only |
| A public website | No. Many refuse to be shown inside another page. It opens in a new tab instead |

Only addresses on this computer (`localhost`, `127.0.0.1`) are accepted.

## How it works

1. **Showing a page:** an `iframe`, which is a page inside the page. vian's page allows none today, so its security rules
   (`Content-Security-Policy` in `src/vian/ui.py`) get `frame-src` for this computer's addresses only.
2. **Keeping it apart:** the previewed page runs code that an AI wrote. It is always on another port than vian's own page, so
   the browser treats it as a different site, and it can't read the chat or press **approve**. The `iframe` is also
   sandboxed: no moving the main page elsewhere, no pop-ups, no downloads.
3. **Serving files:** a second small server on its own random port, for one folder. It has a secret in its address, and refuses
   hidden files and anything outside the folder, by the same rules as `read_file`.
4. **Internet:** pages that vian serves may only load things from the folder. Otherwise a page could read other files there
   and send them out. That rule doesn't stop a page from moving itself to another address, so this lowers the risk but
   doesn't remove it. A site from `start_command` isn't limited, but you approved that command.
5. **Reloading:** the page already hears about finished actions. It reloads after `write_file`, `edit_file` or `run_command`.
6. **Sites that refuse:** vian checks the site's headers first, and says so instead of showing an empty box.

Nothing goes in the journal, because looking at a page isn't a step of the run. The AI gets no new tool.

## Not in this step

- The AI can't see the preview, click in it or take screenshots.
- Clicking on part of the page to comment on it.
- Signing in to websites.

Those need a real browser that vian controls (Chromium). That would be a separate plan, and much more work.

## Build order

One pull request:

1. The two tabs and the wider right side, with an address you type.
2. Finding the address in a command's output, and the **Show preview** button.
3. Serving HTML files from the folder.
4. Reloading after changes, and the phone width.
5. `README.md`, `SESSION.md` and `TRD.md`.

## It's done when

- A page the AI just built shows up after one click, from a file and from a started server.
- A change by the AI shows without touching reload.
- Tests prove that a previewed page can't read the chat, approve anything, move vian's page elsewhere, or open hidden files or files
  outside the folder.
- Addresses that aren't on this computer are refused, including ones that only look local (`localhost.example.com`).
- Stopping the command or ending the chat leaves a clear message, not a blank box.

## To decide when it starts

- **Pages that use the internet**, such as fonts or Tailwind from another site. Suggested: blocked at first, with a button to allow it
  for that chat.
- **Links that start with `/`** break if the secret is part of the path. Suggested: accept that, and have
  the AI start a server for such a site. A cookie isn't safe for the secret, because every port on this computer shares cookies.
