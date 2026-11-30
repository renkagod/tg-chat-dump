# Extras

`takeout` and `html` are on by default, the others are off. Switch them with `x` in the interactive mode, `--with` on the command line (it replaces the saved list), or `TG_OPTIONS` in `.env`; `TG_OPTIONS=none` turns all of them off.

| Extra | Adds | Cost |
|---|---|---|
| `meta` | `reactions` (`{"👍": 12}`), `views`, `forwards`, `replies` | none, it is already in every message |
| `markdown` | `text_md`: the text as Markdown, with bold, links behind words, mentions | none |
| `comments` | for a channel: the comments under its posts, from the linked discussion group, in `comments/`, grouped by post | a second dump of the discussion group |
| `bio` | the bio of everyone who wrote in the chat, in `users.jsonl` and the `users` table | one request per person, and Telegram lets through about 50 a minute per account: 5,000 authors take an hour and a half with one account, under an hour with two. It runs after the messages are saved and exported, each person is asked about once, and a stopped run goes on with the rest next time |
| `who` | who reacted to each message and who voted in each poll: `reacted` and `voted` in `messages.jsonl`, the names under the message in `messages.txt` and in the reader | one request per message with reactions, about 10 a second per account: 40,000 such messages take about half an hour with two accounts. It runs after the messages are saved and exported, a message is asked about again only when its counts change, and a stopped run goes on with the rest next time |
| `files` | the photos, videos, voice messages, music and documents attached to the messages, in `files/` inside each topic folder, with the path in `extra.file.path` (see [Files](files.md)) | the download itself: it takes what your connection needs for the files within the limits, and their size on disk |
| `takeout` | runs the dump in Telegram's data-export mode, the one Telegram Desktop uses; it skips the usual rate limits, about 10× faster (see [Performance](performance.md)) | the first time, Telegram asks you to allow the export in the app (the interactive mode waits for it), otherwise it opens after 24 hours; until then the dump runs at normal speed |
| `html` | `index.html` in the chat folder: read the dump in a browser, offline, with topics, search, replies and jumps to a date | a few seconds on the first run for a chat of several hundred thousand messages, then a fraction of a second |
| `csv` | `messages.csv` in every topic folder, a row per message, for a spreadsheet (see [Other formats](formats.md)) | none |
| `tdesktop` | `result.json` in the chat folder: the whole chat in the format of Telegram Desktop's own export, for the programs that read it (see [Other formats](formats.md)) | the file is written whole on every run that found something new: about 3 seconds per hundred thousand messages |

`bio`, `who` and `files` run at the same time: each asks Telegram for a thing of its own, which it limits apart, so together they take about as long as the slowest of them. How much time each extra adds to a dump is in [What the extras add](performance.md#what-the-extras-add).

Turning an extra on later does not touch messages that are already saved. A new run adds it to new messages only; `--refetch` adds it to the saved ones too, and asks for the bios again. `files` and `who` are the exceptions: they cover the saved messages from the start (`who` those whose reaction counts are saved). Polls and checklists are always saved now; the old `polls` extra is still accepted and does nothing.
