# Output

With the `html` [extra](extras.md) the chat folder gets **`index.html`**: double-click it to read the dump in a browser, with no network and no server. Topics are in a sidebar; the chat opens at the newest messages, replies jump to the quoted message, and there is search (`/`, Enter for the next match), a jump to a date or a message id, and links like `index.html#topic/12/msg/1042`. Its data lies in the hidden `.reader/` folder next to it, in parts of 10,000 messages; a repeat run rewrites only the newest part of each topic that got new messages, and the parts with edited or deleted ones, so it takes a fraction of a second. An edited message has its earlier texts under it, folded; a deleted one is dimmed and labelled. The chat's name opens its description and settings, topics have their icons, and a topic with pinned messages lists them behind the pin button. With the `who` extra a click on a reaction shows who put it, and a poll has its voters under the answers. Times are shown in your local timezone, while the text files keep UTC.

Each topic folder contains:

**`messages.txt`**: one line per message:

```
[2026-03-14 09:01:12] #1042 Alice: hi everyone  [👍 3 · 120 views]
  [reacted: 👍 Bob, Carol, Dave]
[2026-03-14 09:02:40] #1043 Bob (reply to #1042): <MessageMediaPhoto> look at this
[2026-03-14 09:05:00] #1044 Carol: <poll> Lunch? | Pizza (4) | Sushi (2) | 6 votes
[2026-03-14 09:06:10] #1045 Dave [admin] (reply to #1042) (quoting «hi»): <MessageMediaDocument: notes.pdf, 1.2 MB> the notes
  [buttons: Open <https://example.com/notes>]
[2026-03-14 09:08:30] #1046 Eve (edited 2026-03-14 09:12:05): see you at seven
  [until 2026-03-14 09:12:05: see you at six]
[2026-03-14 09:09:44] #1047 Frank (deleted): never mind
```

**`messages.jsonl`**: one JSON object per message:

| Field | Meaning |
|---|---|
| `id` | message id |
| `date`, `edit_date` | ISO 8601, UTC |
| `topic_id` | forum topic (`1` = General, `null` in non-forum chats) |
| `sender_id`, `sender` | author id and display name |
| `text` | message text |
| `reply_to`, `reply_top` | replied-to message and thread root |
| `fwd_from` | original author of a forwarded message |
| `media` | media type (`MessageMediaPhoto`, `MessageMediaDocument`, ...) |
| `action` | service message type (`MessageActionTopicCreate`, ...) |
| `grouped_id` | album id |
| `extra` | everything else the app shows, see below |
| `text_md`, `views`, `forwards`, `replies`, `reactions` | only with the matching [extras](extras.md) |
| `deleted_at` | when a run found the message gone from Telegram; absent while it is there |
| `reacted`, `voted` | with the `who` extra: who reacted (`user_id`, `name`, `reaction`, `date`) and who voted in the poll (`user_id`, `name`, `option`: the place of the answer in `extra.poll.answers`, from 0, `date`) |
| `edits` | earlier texts of an edited message, oldest first: `date` (when it was written), `text`, `replaced` (the edit that replaced it) |

`extra` holds only what a message has: `file` (name, size, type, duration, performer and title, sticker emoji; with the [`files` extra](files.md) also `path`, where the downloaded file is inside the topic folder, and a photo then has a `file` too, with `path`, `size`, `w` and `h`), `webpage` (link preview: site, title, description), `poll`, `todo`, `geo`, `venue`, `contact`, `dice`, `game`, `invoice`, `story`, `paid_media`, `media_info` (the fields of any other media), `buttons` (rows of `{text, url}`), `links` (addresses hidden behind words), `reply` (`quote`, and `peer`/`chat`/`from` for a reply to another chat), `fwd` (source id, date, signature), `author` (signature of a channel post), `rank` (admin title), `via_bot`, `action` (fields of a service message), `factcheck`, `restricted`, `effect`, `paid_stars`, `pinned`, `channel_post`. `rich: true` marks a rich message: Telegram's block layout of paragraphs, quotes, lists and tables, saved in `text` as plain text (and as Markdown in `text_md` with the `markdown` extra).

Next to the topic folders the chat folder has two more files, written whole by every run. **`chat.json`** is what is known about the chat: `kind` (`channel`, `group`, `forum`, `user`, `bot`), `title`, `about`, `members`, `username`, `link`, `invite`, `linked_chat`, `created`, `joined` (when the account joined), `slow_mode` and `auto_delete` in seconds, `members_cannot`, and for a forum `topics`: each with `title`, `date`, `creator_id`, `icon`, `color`, `closed`, `pinned`. Only what the chat has is there. **`users.jsonl`** has a line per person who wrote (with the `who` extra, also who reacted or voted): `id`, `name`, `username`, `bot`, `deleted`, `bio`, and `updated`, when Telegram was last asked.

Dumps made by versions before 1.3.0 lack some of this: rich messages there have an empty text, and media, buttons and replies have no details. `--refetch` downloads the saved messages again and fills that in; it takes about as long as the first dump, updates rows in place (messages deleted from Telegram since stay, marked as deleted), and rewrites the folders. Ctrl+C stops it, and the next run goes on with it.

## The database

The raw data is in `data/<chat id>.sqlite`, with tables `messages`, `topics`, `users`, `chat` (a fact about the chat per row, the picture included), `edits` (earlier texts of edited messages), `files` (what the `files` extra downloaded and where), `reacted` and `voted` (who reacted and who voted, with `asked` for what was asked about), `tasks` (download progress), `exports` (what was last written to each folder, so a repeat run only appends), `changed` (messages edited or deleted since the last export) and `state` (where Telegram's change log stood at the last run). A database from an older version is brought up to date when it is opened; the first run after that writes the folders again once, since the files show more than before. While a dump runs, `.sqlite-wal` and `.sqlite-shm` files sit next to the database; they are part of it and disappear when the run ends, so copy the database only after that.

## Limitations

- Files are downloaded only with the [`files` extra](files.md). Without it they are recorded by type and details: file name, size, duration.
- A file can be downloaded while its message is in Telegram. Of a message deleted before the extra was turned on, only the details remain.
- The reader does not play animated stickers in Telegram's own format (`.tgs`); the files are saved.
- The account only sees what Telegram shows it: if the chat hides history from new members, older messages are not available.
- People are saved when they have written in the chat, and with the `who` extra when they reacted or voted; the list of members is not downloaded.
- One run at a time uses the accounts. A second run started meanwhile, a scheduled one included, says so and stops at once; run it again when the first one ends. `--search` and `--import` do not use the accounts and run any time.
