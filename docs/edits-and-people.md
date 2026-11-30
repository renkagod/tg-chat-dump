# Edits, deletions and the chat's people

## Edits and deletions

A repeat run does more than fetch the new messages: it brings the saved ones in line with Telegram. An edited message gets its new text and the earlier one is kept. A deleted message is not dropped from the dump, it is marked as deleted.

- A channel or supergroup has a log of changes on Telegram's side, and the run reads it from where the last run stopped. The log lists every edit and deletion in the chat, however old the message, and reading it takes a few requests: a day of a busy group, with thousands of new messages, is read in about ten seconds. It works for a public channel you have not joined too.
- The log is not endless: it holds about the last 100,000 changes, new messages included. That is years of a quiet channel and several days of a group with thousands of messages a day. A private chat or a small group has none. In these cases the messages written from two days before the last run on are downloaded again and compared with the saved ones; two days is how long Telegram lets a member edit a message. `--recheck 7` goes a week back instead, `--recheck 0` turns the whole check off.
- `--refetch` compares the whole chat.
- Reactions are not in the log. With `meta` or `who` on, a run that read the log also asks for the reaction counts of the messages from those same days before the last run, a hundred messages a request; reactions put or taken back on older messages come with `--refetch`. Counts that are gone, all the reactions taken back, are gone from the dump too, and so are the names of who put them.

Only what a run saw can be kept: a text replaced before the first dump, or written and replaced between two runs, is not known. The date of a deletion is the day the run found the message missing. A filtered dump is not checked on its own; one made from the saved whole chat gets the edits and deletions with it.

## The chat and its people

Every run also saves what the app shows around the messages, and brings it up to date.

- **The chat itself**: description, picture, member count, username and invite link, the linked channel or discussion group, slow mode, auto-delete, and what members are not allowed to do. It is written to `chat.json`, and the reader shows it when you click the chat's name.
- **Forum topics**: when and by whom a topic was created, its icon and colour, whether it is closed or pinned. The reader shows the icons, lists pinned topics first and marks closed ones. A topic deleted in Telegram keeps what was saved of it.
- **Pinned messages**: the marks follow the chat's own list, so a message unpinned a year after it was saved loses its mark. The reader lists a topic's pinned messages behind the pin button. Telegram lists pins only as far back as the account sees the chat; marks on older messages stay as they were.
- **People**: everyone who wrote, with name, username, and whether it is a bot or a deleted account, in `users.jsonl` and the `users` table. A message keeps the name it was sent under; the table has the current one. People who wrote since the last run are updated as their messages arrive. The others are asked about again, those not asked about for the longest first, as many as Telegram answers without a wait: about 400 per account in one run, so a chat with thousands of authors goes round in several runs. The `bio` [extra](extras.md) adds their bios.
- **Who reacted and who voted**, with the `who` [extra](extras.md): for every message with reactions, who put which one and when; for a poll, who chose which answer. These people are added to `users.jsonl` too. Telegram tells this only in groups: a channel does not say who reacted to its posts, and neither does a post that came to a group from its channel. The voters of a poll are shown when the poll is not anonymous, and only to an account that has voted in it itself; the dump never votes. Reactions are asked about for the messages whose counts are saved, which the `meta` extra and `who` itself do; for messages saved without them, run `--refetch` once. With a filter or `--topics`, only the messages of that dump are asked about.
