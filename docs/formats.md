# Other formats

Two [extras](extras.md) write the dump in formats other programs read, next to the usual files.

- **`csv`**: a `messages.csv` in every topic folder, a row per message, with the columns `id`, `date`, `edit_date`, `topic_id`, `sender_id`, `sender`, `text`, `reply_to`, `fwd_from`, `media`, `file`, `action`, `views`, `forwards`, `replies`, `reactions`, `deleted_at`. It opens in Excel, LibreOffice or Google Sheets as it is, Cyrillic and emoji included. Like the other files it grows by the new messages on a repeat run. Turned on for a chat dumped before, it is written for all the saved messages at once.
- **`tdesktop`**: a `result.json` in the chat folder, the whole chat the way Telegram Desktop's own "Export chat history" writes it in JSON: the same field names, service messages, media and reactions, and the text with its formatting when the `markdown` extra saved it. Programs made for Telegram's exports, such as chat statistics, read it as they would read the real one. With the `files` extra the messages point at the downloaded files. It is written whole whenever something in the chat changed.

## Importing an export

It works the other way too. An export made by Telegram Desktop (*⋮ → Export chat history*, format JSON) is read into a dump, and no account is needed for that:

```sh
uv run dump.py --import "D:\Downloads\ChatExport_2024-05-01"   # the folder, or its result.json
uv run dump.py --import result.json --with html,csv            # with the extras that write files
```

The chat gets its database and its folder like any other, with the reader, and the photos and files the export came with are copied into it. An export of the whole account (*Settings → Advanced → Export Telegram data*) is read chat by chat.

- If the chat is dumped already, the export only adds the messages the dump does not have; the saved ones stay as they are. That brings back what was deleted from Telegram after an old export was made: import it, and those messages are in the dump again. `--refetch` then marks them as deleted, since it compares the whole chat with Telegram.
- A chat that was only imported can be dumped afterwards like any other: the run downloads it from Telegram and keeps what only the export had. Until then `--update-all` leaves it alone.
- Telegram's export does not say which forum topic a message is in. The topics are found by the replies: a message in a topic answers the topic's first message or another message of the topic. A reply to a message that is neither in the export nor in the dump cannot be placed and goes to General. In an export of a part of a forum, a missing message with six or more replies is taken for a topic's first one, and its folder is named by the id alone.
- The export has less than a dump: no link previews, buttons, reply quotes or view counts. The file is read into memory whole, so an export of a million messages needs a few gigabytes of it.
