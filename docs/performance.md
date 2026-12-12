# Performance

Measured on a large forum supergroup (several hundred thousand messages):

| Accounts | Speed | Full dump |
|---|---|---|
| 1 | ~6,000–7,000 messages/min | ~1h 45m |
| 2 | ~11,500 messages/min | ~1h |
| 2, with `takeout` | ~115,000 messages/min | ~6m |
| Telegram Desktop export, for comparison | ~29,000 messages/min | ~25m (extrapolated) |

The Telegram Desktop row comes from a separate side-by-side test on one 420,912-message public group, text only: Telegram Desktop exported ~29,000 messages/min and tg-chat-dump with `takeout` ~110,000. Its full-dump time in the table is extrapolated from that rate.

Telegram's per-account rate limit sets the ceiling: about 6,000 messages/min without takeout and about 60,000 with it. More than 3 workers per account does not help (3, 6 and 12 measured the same), and with many more Telegram adds flood waits. Turning on `takeout` gives the biggest jump; after that, more speed comes only from more accounts.

The flood waits along the way cost nothing. Telegram lets an account through at a fixed average rate and sends it to wait once it is ahead, so the waits only give back what the bursts before them took. The same 450,000-message group took 3m 53s as it is, with 30 waits of 10–14 seconds, and just as long with the requests paced to stay under the limit, 10 a second per account, when only 2 waits were left.

## Repeat runs

A repeat run adds the new messages to the end of the text files. An edit or a deletion makes it write them again, but only from the message before the change: the files keep where every thousandth message starts. An edit of a recent message in a 490,000-message group costs 0.1 seconds instead of the 9 of writing it all; one 100,000 messages from the start, 7. Several chats in one run overlap: a chat's files are written while the next one downloads. Nine chats with about 500 new messages between them took half a minute, nearly all of it waiting on Telegram.

## What the extras add

A 450,000-message group takes about 4 minutes with two accounts and `takeout`. Each [extra](extras.md) adds roughly this:

| Extra | Adds | Grows with |
|---|---|---|
| `meta`, `markdown` | nothing: it comes with the messages. A repeat run that read Telegram's change log asks `meta` for the reactions of the last days apart: a request per 100 messages | messages of the last days |
| `csv` | ~0.4 s per 100,000 messages | messages |
| `html` | ~0.6 s per 100,000 messages | messages |
| `tdesktop` | ~3 s per 100,000 messages, on every run that finds something new | messages |
| `comments` | a dump of the discussion group, at the same speed | its messages |
| `who` | ~20 messages a second with two accounts: 40,000 messages with reactions take about 35 minutes | messages with reactions |
| `bio` | ~100 people a minute with two accounts: 5,000 authors take about 50 minutes | authors |
| `files` | the download: ~5 MB/s through a proxy in our tests, so about 3–4 minutes per GB | the size of the files |
| no `takeout` | the dump runs ~10× slower: about 40 minutes for the same group | messages |

`bio`, `who` and `files` run at the same time, so with several of them on, the run is about as long as the slowest one. The messages are saved and exported before they start: stop a long run and the messages are all there, and the next run goes on with what is left.
