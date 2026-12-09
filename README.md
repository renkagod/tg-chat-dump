# tg-chat-dump

[![PyPI](https://img.shields.io/pypi/v/tg-chat-dump.svg)](https://pypi.org/project/tg-chat-dump/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)
[![Telethon](https://img.shields.io/badge/built%20with-Telethon-26A5E4.svg)](https://github.com/LonamiWebs/Telethon)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Donate](https://img.shields.io/badge/Donate-crypto-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/renkagod/.github/blob/main/DONATE.md)

<p align="center"><img src="assets/speed.svg" width="100%" alt="Over 100,000 messages per minute: ~115,000 with tg-chat-dump, ~29,000 with Telegram Desktop's export, ~6,000 through the regular API"></p>

<p align="center"><img src="assets/demo.gif" width="100%" alt="Interactive mode: find a chat with live suggestions, then dump 421,393 messages in 3m 47s"><br><sub>A 421,393-message group dumped in 3m 47s with two accounts (the download part is sped up 12×; account names are blurred).</sub></p>

Dump an entire Telegram chat into SQLite and a folder per forum topic at **over 100,000 messages a minute**. It runs Telegram's own data-export mode with parallel workers on several accounts, so a chat of several hundred thousand messages is done in minutes: about 4× faster than Telegram Desktop's own export, and a whole forum in one pass instead of topic by topic.

```
out/1234567890_My_Chat/
├── index.html          the offline reader (html extra)
├── 1_General/
│   ├── messages.jsonl
│   └── messages.txt
├── 12_Off-topic/
│   ├── messages.jsonl
│   └── messages.txt
└── 37_Announcements/
    ├── messages.jsonl
    └── messages.txt
```

## Features

- **Fast.** Over 100,000 messages a minute with Telegram's export mode and two accounts: about 4× Telegram Desktop's export and 10× the regular API ([Performance](https://github.com/renkagod/tg-chat-dump/blob/main/docs/performance.md)). Every extra account adds about as much speed as the first.
- **Whole forums in one pass**, sorted into a folder per topic, or single topics with the same filters as a whole chat.
- **Repeat runs take seconds.** Progress is saved to SQLite, an interrupted run resumes, a later run fetches only what is new. It also finds messages edited or deleted since: an edited one keeps its earlier text, a deleted one stays in the dump and is marked ([Edits and deletions](https://github.com/renkagod/tg-chat-dump/blob/main/docs/edits-and-people.md)).
- **Everything the app shows**, not only text: rich messages, link previews, polls, buttons, quotes, forward sources, service actions, the chat's own details, topic icons, pins and everyone who wrote.
- **Extras, each a toggle:** reactions and views, who reacted and who voted, Markdown with hidden links, comments under channel posts, bios, and files: photos, videos, voice messages and documents.
- **Offline reader** (`index.html`), `messages.txt` for an editor, `messages.jsonl` for scripts, the SQLite database for queries, a CSV, and the JSON of Telegram Desktop's own export, which can also be read back in ([Other formats](https://github.com/renkagod/tg-chat-dump/blob/main/docs/formats.md)).
- **Filters** by date, author, message type or forum topic; **search** across all your dumps, offline; a **daily schedule** kept by the system itself.
- Sleeps through `FLOOD_WAIT` on its own; SOCKS5 and HTTP proxies for networks where Telegram is blocked.

## Quick start

1. Create an app at [my.telegram.org](https://my.telegram.org) → *API development tools* and note its `api_id` and `api_hash`.
2. Install and run:

   ```sh
   pipx install tg-chat-dump
   tg-chat-dump
   ```

   `uv tool install tg-chat-dump` or `pip install tg-chat-dump` work too. Installed this way, settings and sessions are kept in `~/.tg-chat-dump` and dumps go to `~/tg-chat-dump`.

   From source, with [uv](https://docs.astral.sh/uv/), everything stays inside the checkout (`.env`, `data/`, `out/`):

   ```sh
   git clone https://github.com/renkagod/tg-chat-dump.git
   cd tg-chat-dump
   uv run dump.py
   ```

The first start asks for `api_id` and `api_hash`, saves them to `.env` and logs you in: scan a QR code in Telegram on your phone (*Settings → Devices → Link Desktop Device*), or type `p` to log in with the phone number. On the first dump Telegram asks to allow the fast export mode: the "Telegram" chat gets a data export request, tap Allow there and press Enter. After that it works like this:

```
Accounts: Alice @alice, Bob
Extras: takeout, html   Output: D:\Telegram dumps
Loading your chats… 312 found.

Search chat (name, @username, id or t.me link; Enter: your dumps, /: settings): forum
   1) Forum Club  @forumclub  [forum]  2/2 accounts
   2) Forum News  @forumnews  [channel]  1/2 accounts
Number, [p] search public chats, or type to search again > 1

Forum Club  [forum]  id -1001234567890
~152,310 messages
Dump it with 2 accounts, extras: takeout, html? [Y/n, f = filters]
[████████░░░░░░░░░░░░]  41%  62,104 saved  112,400/min  ETA 48s
```

Find a chat as you type, paste a `t.me` link, press Enter on an empty line to update the chats you dumped before, type `?` and some words to search them, `/` opens the settings (accounts, extras, output folder, schedule). **Ctrl+C** stops a dump and the next run resumes it. More in [Interactive mode](https://github.com/renkagod/tg-chat-dump/blob/main/docs/cli.md#interactive-mode).

## Command line

With arguments it runs without questions, for scripts and cron. With the installed package use `tg-chat-dump`; from a source checkout, `uv run dump.py`:

```sh
tg-chat-dump @somegroup                        # the whole chat, or only new messages on a repeat run
tg-chat-dump --update-all                      # new messages of every chat dumped before
tg-chat-dump @somegroup --since 30d --type links   # filters: dates, author, type, forum topics
tg-chat-dump @somegroup --with meta,files      # with extras
tg-chat-dump --search "pizza cutter"           # look through everything you dumped, offline
tg-chat-dump --schedule 04:30                  # update everything daily, by the system's scheduler
tg-chat-dump --schedule 04:30 @somegroup       # the same for only the chats named
tg-chat-dump --login acc2                      # add another account for more speed
```

Every option, with filters, search, schedule and several accounts: [Command line](https://github.com/renkagod/tg-chat-dump/blob/main/docs/cli.md).

## Extras

`takeout` and `html` are on by default. Switch them with `x` in the interactive mode, `--with` on the command line, or `TG_OPTIONS` in `.env`.

| Extra | Adds |
|---|---|
| `meta` | reactions, views, forwards, reply counts |
| `markdown` | the text as Markdown, with links behind words and mentions |
| `comments` | for a channel: the comments under its posts, from the linked discussion group |
| `bio` | the bio of everyone who wrote |
| `who` | who reacted to each message and who voted in each poll |
| `files` | photos, videos, voice messages, music and documents, within limits on size and type ([Files](https://github.com/renkagod/tg-chat-dump/blob/main/docs/files.md)) |
| `takeout` | Telegram's data-export mode, about 10× faster; Telegram asks you to allow it once |
| `html` | `index.html`: read the dump in a browser, offline |
| `csv` | `messages.csv` for a spreadsheet |
| `tdesktop` | `result.json` in the format of Telegram Desktop's own export |

What each one costs in time and traffic: [Extras](https://github.com/renkagod/tg-chat-dump/blob/main/docs/extras.md).

## More

- [Output](https://github.com/renkagod/tg-chat-dump/blob/main/docs/output.md): the folders, `messages.txt`, the fields of `messages.jsonl`, the database, limitations.
- [Edits and deletions, the chat and its people](https://github.com/renkagod/tg-chat-dump/blob/main/docs/edits-and-people.md).
- [Other formats](https://github.com/renkagod/tg-chat-dump/blob/main/docs/formats.md): CSV, Telegram Desktop's JSON, importing its export.
- [Performance](https://github.com/renkagod/tg-chat-dump/blob/main/docs/performance.md): measurements and what the extras add.
- [Development](https://github.com/renkagod/tg-chat-dump/blob/main/docs/development.md): tests and the map of the code.

## Responsible use

Using your own account through the API falls under Telegram's [API Terms of Service](https://core.telegram.org/api/terms). Dumps contain other people's messages, so keep them private and comply with your local data-protection laws. `data/*.session` files are full logins to your accounts: never share or commit them.

## Support

If this project is useful to you, you can support it with crypto: [donation addresses](https://github.com/renkagod/.github/blob/main/DONATE.md).

## License

[MIT](LICENSE)
