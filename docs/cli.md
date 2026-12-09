# Interactive mode and command line

## Interactive mode

Run `tg-chat-dump` without arguments.

- Matching chats pop up under the cursor as you type; Tab fills in the highlighted one and Enter picks it. A pasted `t.me` link or an exact `@username` works too.
- `?` and some words search the messages of the chats you dumped before (see [Search](#search)).
- Enter on an empty search lists the chats you dumped before, the latest first, with how many messages are saved. Pick one to fetch its new messages, several to update them in a row (`2 5 7` or `4-6`), or `u` for all of them.
- In the list a search gives, a number picks a chat; several (`1 3` or `2-4`) are dumped one after another with the saved extras.
- If nothing in your chats matches the search, public groups and channels are searched too. Public chats can be dumped without joining.
- Every account that can see the chat is used. A private chat or a small (non-super) group is the exception: each account has its own copy of it, so you see how many messages each one has and pick one. Enter takes the account that saved the chat before, or the biggest copy.
- `/` opens the settings: add (`a`) or remove (`d N`) accounts, toggle the extras (`x`), set the output folder (`f`), have the dumps updated on a schedule (`s`). They are saved. By default the output goes to `~/tg-chat-dump`, or `out/` in a source checkout.
- Answering `f` instead of `Y` asks for filters for this one dump.
- When a dump is done, `o` opens it in the browser (with the `html` extra) and `f` opens the folder.
- **Ctrl+C** stops the dump; the next run resumes it.
- If Telegram is blocked in your network, set `TG_PROXY` in `.env`, for example `TG_PROXY=socks5://127.0.0.1:1080` (HTTP proxies work too).
- The interactive mode is colored in a terminal; set `NO_COLOR=1` to turn colors off.

## Command line

With arguments it runs without questions, for scripts and cron. Settings come from `.env` (see `.env.example`). The examples use the source checkout; with the installed package, replace `uv run dump.py` with `tg-chat-dump`:

```sh
uv run dump.py @somegroup                            # whole chat (or only new messages on repeat runs)
uv run dump.py https://t.me/somegroup                # the same; --chat @somegroup works too
uv run dump.py @somegroup @somechannel -1001234567890   # several chats, one after another
uv run dump.py --update-all                          # new messages of every chat dumped before
uv run dump.py --schedule 04:30                      # have the system run --update-all every day, see below
uv run dump.py --chat @somegroup --topics 12,37      # only these forum topics; 1 is General
uv run dump.py --chat @somegroup --with meta,markdown   # with extras
uv run dump.py --chat @somegroup --with files --file-size 50   # with files up to 50 MB
uv run dump.py --search "pizza cutter"               # look for words in every chat dumped before, see below
uv run dump.py --chat @somegroup --since 30d --with meta,who   # who reacted and voted in the last month
uv run dump.py --chat @somegroup --export-only       # rebuild the folders from the database, no network
uv run dump.py --chat @somegroup --with csv,tdesktop   # also as a spreadsheet and as Telegram Desktop's JSON
uv run dump.py --import "D:\Downloads\ChatExport"     # read an export made by Telegram Desktop
uv run dump.py --chat @somegroup --refetch           # download the saved messages again
uv run dump.py --chat @somegroup --recheck 7         # look for edits and deletions a week back
uv run dump.py --login acc2                          # add another account (see below)
uv run dump.py --chat @somegroup --workers 2         # workers per account, default 3
uv run dump.py --chat @friend --account acc2         # only this account: session name, @username or id
uv run dump.py --chat @somegroup --out "D:\Telegram dumps"   # output folder, remembered in .env
```

Several chats named in one run are dumped in a row with the same settings; the accounts log in and enter export mode once for all of them. A chat that cannot be dumped is reported and the others go on; the run then ends with exit code 1, as `--update-all` does.

See also: [Files](files.md) (`--file-size`, `--file-types`), [Edits and deletions](edits-and-people.md) (`--recheck`, `--refetch`), [Other formats](formats.md) (`--import`).

## Filters

```sh
uv run dump.py @somegroup --since 2026-01-01 --until 2026-03-31   # a date range, inclusive
uv run dump.py @somegroup --since 2026-03 --until 2026-03         # all of March
uv run dump.py @somegroup --since 7d                              # the last 7 days (also 2w, 3m)
uv run dump.py @somegroup --from @alice                           # one author
uv run dump.py @somegroup --type links                            # links, docs, photos, videos, voice, pinned, ...
```

A filtered dump gets its own database and folder, for example `out/1234567890_My_Chat_since-2026-01-01_links/`, so it never mixes with the full dump. Filters can be combined.

`--topics 12,37` takes single topics of a forum instead of the whole chat; `1` is General. On its own it is a part of the chat's dump: the topics are saved to the chat's database and written to their folders in the chat's folder, and a repeat run fetches what is new in them. Together with filters, the topics are brought up to date first and the filtered messages go to a folder of their own, such as `out/1234567890_My_Chat_topics-12-37_since-2026-01-01/`:

```sh
uv run dump.py @someforum --topics 1                       # General alone
uv run dump.py @someforum --topics 12,37 --since 30d       # the last 30 days of two topics
uv run dump.py @someforum --topics 12 --type photos --with files   # the photos of one topic, downloaded
```

When the whole chat is already dumped, the filters are applied to the saved copy: the whole chat is brought up to date first, then the filtered folder is written from it without downloading the messages again. That goes for `--type` too. The saved messages tell their media, files and pins apart, and links are found the way the app shows them: addresses, bare domain names, links under words, link previews. On a large chat that finds 98% of what Telegram's own search for links returns, and about 5% on top, mostly addresses inside code blocks. Only a dump that still has messages saved before 1.3.0 asks Telegram for `--type`, until `--refetch`.

## Search

`--search` looks for words in everything you have dumped, all chats at once, without the network:

```sh
uv run dump.py --search "pizza cutter"                    # messages that have both words, in any case
uv run dump.py --search '"pizza cutter"'                  # the phrase as it is
uv run dump.py --search pizza @somegroup --from @alice    # in one chat, from one author
uv run dump.py --search invoice --since 2026-01 --type docs --limit 100
```

```
Forum Club: 2 messages  file:///D:/Telegram%20dumps/1234567890_Forum_Club/index.html
  2026-03-14 09:02  Plans · Bob: pizza is fine, but who brings the pizza cutter?  #topic/12/msg/1043
  2026-03-14 09:01  Alice: no pizza for me  #topic/1/msg/1042
```

Every chat with matches is listed with the address of its reader and its newest matches, 20 unless `--limit` says otherwise. The end of a line is the message's place in the reader: `index.html#topic/12/msg/1043` opens it. The chat is named by id, `@username`, link or a part of its title, and `--from` takes an id, an `@username` or a part of a name: the search knows what is saved and asks Telegram nothing. Deleted messages are found too, and marked. Two million messages in nine chats are searched in about five seconds.

In the interactive mode, type the words after a question mark at the chat prompt: `?pizza cutter`.

## On a schedule

`--schedule` hands `--update-all` to the system's own scheduler, so the dumps keep up with their chats without a terminal open:

```sh
uv run dump.py --schedule 04:30    # every day at 04:30
uv run dump.py --schedule 6h       # every six hours; hourly for every hour
uv run dump.py --schedule 04:30 @somegroup -1001234567890   # only these chats
uv run dump.py --schedule          # show what is set
uv run dump.py --schedule off      # remove it
```

There is one schedule: setting it again replaces it, with or without chats. Name the chats after the time; each is dumped as on the command line, so the run fetches only what is new, and a chat not dumped before is dumped whole.

On Windows it is a task in Task Scheduler, "tg-chat-dump update": it runs under your account while you are logged in, without a window, and a run missed because the computer was off starts when it is on again. If Windows answers "Access is denied", run the command once from a terminal opened as administrator: some computers let only an elevated shell make tasks, and the task still runs under your account. On Linux and macOS it is a line in your crontab. The run is this very installation with its saved settings (the extras, the output folder), and it writes to `dump.log` in the data folder like any other run; past 10 MB the log is started anew and the old one is kept as `dump.log.1`. In the interactive mode the schedule is `s` in the settings.

## More accounts, more speed

Every extra account that is a member of the chat adds throughput. Add one with `a` in the interactive mode, or:

```sh
uv run dump.py --login acc2   # log in once, saved to data/acc2.session
```

It shows a QR code to scan in Telegram on a phone where that account is logged in (*Settings → Devices → Link Desktop Device*); type `p` instead to log in with the phone number and code.

Each `data/*.session` file is picked up automatically. Accounts that are not logged in or are not members of the chat are skipped with a warning. So is an account that Telegram has frozen: it is read-only and cannot even look up a public chat, and the warning gives the date by which to appeal via @SpamBot before Telegram deletes it. Private chats and small groups are numbered separately in every account, so they are always dumped by one account; on the command line it is the one that saved the chat before, or else the one with the most messages, unless `--account` names another.
