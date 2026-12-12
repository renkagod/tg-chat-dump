"""Command-line mode, and the entry point that picks it or the interactive mode."""

import argparse
import asyncio
import contextlib
import logging
import sqlite3
import sys
from pathlib import Path

from telethon import errors, utils

from . import interactive
from .accounts import Busy, find_account, login, make_client, open_accounts, resolve
from .config import DATA, OPTIONS, ensure_api_keys, load_settings, parse_options, save_settings
from .export import export_db
from .fetch import RECHECK_DAYS, Later, Takeouts, dump_chat, saved_dumps
from .files import DEFAULT_SIZE, DEFAULT_TYPES, TYPES, file_limits
from .imports import import_result
from .schedule import apply as set_schedule
from .scope import KINDS, Scope, parse_date
from .search import LIMIT, report
from .store import find_saved
from .util import parse_chat

log = logging.getLogger("dump")
LINE = "%(asctime)s %(levelname)s %(name)s: %(message)s"
LOG_LIMIT = 10_000_000  # bytes; past this dump.log is started anew, and the old one stays as dump.log.1


def setup_logging(console=True):
    """Log to data/dump.log and, unless the interactive mode draws its own progress, to the console."""
    DATA.mkdir(parents=True, exist_ok=True)
    file = logging.FileHandler(fresh_log(DATA / "dump.log"), encoding="utf-8")
    file.setFormatter(logging.Formatter(LINE, "%Y-%m-%d %H:%M:%S"))  # scheduled runs fill it day after day
    handlers = [file]
    if console and sys.stderr is not None:  # a scheduled run has no console at all
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, format=LINE, datefmt="%H:%M:%S", handlers=handlers)


def fresh_log(path, limit=LOG_LIMIT):
    """The log to write to; one that has grown past the limit is put aside first."""
    with contextlib.suppress(OSError):  # none yet, or another run has it open: then it grows a little more
        if path.stat().st_size > limit:
            path.replace(path.with_name(path.name + ".1"))
    return path


def parse_args():
    s = load_settings()
    p = argparse.ArgumentParser(
        prog="dump.py" if sys.argv[0].endswith("dump.py") else "tg-chat-dump",
        description="Dump a Telegram chat, forum topics included, into SQLite and per-topic folders.",
        epilog="Run without arguments for the interactive mode.",
    )
    p.add_argument(
        "target",
        nargs="*",
        metavar="CHAT",
        help="chat id, @username or t.me link; several chats are dumped one after another",
    )
    p.add_argument("--chat", help="one more way to name a chat: id, @username or t.me link")
    p.add_argument("--update-all", action="store_true", help="fetch the new messages of every chat dumped before")
    p.add_argument(
        "--schedule",
        nargs="?",
        const="show",
        metavar="WHEN",
        help="have the system run --update-all on its own: 04:30 for every day at that time, hourly, or 6h for "
        "every six hours; with chats named, only those are updated; off removes the schedule, and without a "
        "value it is shown",
    )
    p.add_argument(
        "--topics",
        help="only these forum topics, comma-separated ids (1 is General); with filters, the filtered messages "
        "of these topics go to a folder of their own",
    )
    p.add_argument("--workers", type=int, default=3, help="parallel workers per account")
    p.add_argument(
        "--account",
        metavar="NAME",
        help="dump with this account only: session name (as in --login), @username or user id; "
        "private chats default to the account that saved them, or the one with the most messages",
    )
    p.add_argument(
        "--with",
        dest="options",
        default=s["TG_OPTIONS"],
        metavar="OPTIONS",
        help="comma-separated extras: " + "; ".join(f"{k}: {v}" for k, v in OPTIONS.items()),
    )
    p.add_argument("--since", metavar="DATE", help="only messages from this day on: YYYY-MM-DD, YYYY-MM, YYYY, 7d, 2w")
    p.add_argument("--until", metavar="DATE", help="only messages up to this day, inclusive; a month means its end")
    p.add_argument("--from", dest="from_user", metavar="USER", help="only messages from this user (@username or id)")
    p.add_argument("--type", dest="kind", choices=KINDS, help="only messages of this type")
    p.add_argument(
        "--file-types",
        metavar="TYPES",
        help=f"what the files extra downloads, comma-separated: {', '.join(TYPES)}, or all "
        f"(default {s['TG_FILE_TYPES'] or DEFAULT_TYPES})",
    )
    p.add_argument(
        "--file-size",
        metavar="MB",
        help="the largest file the files extra downloads, in megabytes; 0 for no limit "
        f"(default {s['TG_FILE_SIZE'] or DEFAULT_SIZE})",
    )
    p.add_argument("--out", metavar="DIR", help="output folder; it is saved to .env and used from now on")
    p.add_argument("--export-only", action="store_true", help="rebuild the output folders from the database")
    p.add_argument(
        "--search",
        metavar="TEXT",
        help="look for these words in every chat dumped before, without the network; a chat named with it and "
        "--since, --until, --from, --type narrow the search",
    )
    p.add_argument(
        "--limit",
        type=int,
        default=LIMIT,
        metavar="N",
        help=f"how many matches --search shows per chat (default {LIMIT})",
    )
    p.add_argument(
        "--import",
        dest="import_path",
        metavar="PATH",
        help="read an export made by Telegram Desktop (its result.json, or the folder it is in) into a dump: "
        "no account is needed, and messages that are saved already stay as they are",
    )
    p.add_argument(
        "--refetch",
        action="store_true",
        help="download the saved messages again, to fill in what older versions did not keep (rich messages, "
        "file names, link previews, buttons...); rows are updated in place, nothing saved is dropped",
    )
    p.add_argument(
        "--recheck",
        type=int,
        default=RECHECK_DAYS,
        metavar="DAYS",
        help="when Telegram cannot list the edits and deletions since the last run, download again what was "
        f"written from this many days before it (default {RECHECK_DAYS}); 0 does not look for them at all",
    )
    p.add_argument("--login", metavar="NAME", help="log in one more account to data/NAME.session and exit")
    a = p.parse_args()
    a.named = [*a.target, *([a.chat] if a.chat else [])]  # the chats named on the command line
    a.chats = a.named or [c for c in [s["TG_CHAT"]] if c]
    asked = a.login or a.update_all or a.import_path or a.search is not None or a.schedule is not None
    if not a.chats and not asked:
        p.error("name a chat (tg-chat-dump @somegroup), pass --update-all, or set TG_CHAT in .env")
    if a.topics and len(a.chats) > 1:
        p.error("--topics names the topics of one chat")
    try:
        a.options = parse_options(a.options)
        a.files = file_limits(a.file_types, a.file_size)
        a.topics = sorted({int(t) for t in a.topics.split(",") if t.strip()}) if a.topics else None
        a.scope = Scope(parse_date(a.since), parse_date(a.until, end=True), a.from_user, a.kind).within(a.topics)
    except ValueError as e:
        p.error(str(e))
    return a


async def update_all(clients, workers, options, takeouts, again=False, recheck=RECHECK_DAYS, files=None):
    """Fetch the new messages of every whole-chat dump in data/; a chat that fails does not stop the others."""
    dumps = saved_dumps()
    if not dumps:
        raise SystemExit("No chats dumped yet")
    # every account's chats as its dialogs show them: no chat has to be asked for again, one request per chat
    # and account that a chat of people would also wait for when Telegram has had enough of such requests
    listed = {}
    lists = await asyncio.gather(*(c.get_dialogs() for c in clients), return_exceptions=True)
    for c, found in zip(clients, lists, strict=True):
        if isinstance(found, Exception):  # the other accounts go on; this one finds its chats one by one
            log.warning(f"Cannot list the chats of an account: {found}")
        else:
            listed[c] = {d.entity.id: d.entity for d in found}
    failed = []
    async with Later() as later:  # a chat's files are written while the next one downloads
        for chat_id, _, _ in dumps:
            entity = next((chats[chat_id] for chats in listed.values() if chat_id in chats), None)
            target = utils.get_peer(entity) if entity else chat_id
            try:
                await dump_chat(
                    clients,
                    target,
                    workers=workers,
                    options=options,
                    takeouts=takeouts,
                    again=again,
                    recheck=recheck,
                    files=files,
                    seen={c: chats.get(chat_id) for c, chats in listed.items()},
                    later=later,
                )
            except (ValueError, errors.RPCError) as e:
                log.warning(f"Cannot update {chat_id}: {e}")
                failed.append(chat_id)
    log.info(f"Updated {len(dumps) - len(failed)} of {len(dumps)} chats")
    if failed:
        raise SystemExit(1)


def export_saved(a, chat, chat_id, title):
    """--export-only for one chat: its folders written again, whole, from its database."""
    db_path = DATA / f"{chat_id}{a.scope.db_suffix()}.sqlite"
    if not db_path.is_file():
        raise ValueError("it has not been dumped yet")
    export_db(db_path, chat_id, title, scope=a.scope, full=True, reader="html" in a.options, formats=a.options)


def export_offline(a):
    """--export-only for the chats whose dumps know their id and title, with no account and no network.

    Returns the chats left for Telegram to name, and those that failed; a failed chat does not stop the rest.
    """
    left, failed = [], []
    for chat in a.chats:
        found = find_saved(DATA, chat)
        if not found and not isinstance(parse_chat(chat), int) or found and not found[1]:
            left.append(chat)  # an @username or a title older dumps did not keep
            continue
        try:
            if not found:  # an id names the database itself, so there is none
                raise ValueError("it has not been dumped yet")
            export_saved(a, chat, *found)
        except (ValueError, OSError, sqlite3.Error) as e:
            log.warning(f"Cannot export {chat}: {e}")
            failed.append(chat)
    return left, failed


async def look_up(clients, chat):
    """The chat as the first account that sees it does: any of them may be the only one in it."""
    for c in clients:
        with contextlib.suppress(ValueError):
            return await resolve(c, parse_chat(chat))
    raise ValueError("none of the accounts can find it")


async def main():
    a = parse_args()
    if a.import_path:  # nothing is asked of Telegram, so no keys and no account
        if a.out:
            save_settings({"TG_OUT": str(Path(a.out).expanduser().resolve())})
        try:
            found = import_result(a.import_path, reader="html" in a.options, formats=a.options)
        except (OSError, ValueError, KeyError) as e:
            raise SystemExit(f"Cannot read the export: {e}") from None
        if not found:
            raise SystemExit("The export has no chats with messages")
        return
    if a.schedule is not None:
        try:
            set_schedule(a.schedule, chats=a.named)  # not TG_CHAT from .env: no chats named is all of them
        except (ValueError, OSError) as e:
            raise SystemExit(f"--schedule: {e}") from None
        return
    if a.search is not None:  # the saved dumps are read as they are
        try:
            report(a.search, a.scope, a.named, a.limit)
        except ValueError as e:
            raise SystemExit(f"--search: {e}") from None
        return
    failed = []
    if a.export_only:  # the saved dumps are enough; Telegram is asked only about chats they cannot name
        if a.out:
            save_settings({"TG_OUT": str(Path(a.out).expanduser().resolve())})
        a.chats, failed = export_offline(a)
        if not a.chats:
            if failed:
                raise SystemExit(1)
            return
    ensure_api_keys()
    if a.out:
        save_settings({"TG_OUT": str(Path(a.out).expanduser().resolve())})

    if a.login:
        c = make_client(a.login)
        try:
            me = await login(c)
            log.info(f"Account {utils.get_display_name(me)} saved to data/{a.login}.session")
        finally:
            await c.disconnect()
        return

    clients, _ = await open_accounts()
    try:
        if not clients:  # first run: log in the main account interactively
            clients = [make_client("session")]
            await login(clients[0])
        using = clients
        if a.account:
            try:
                using = [await find_account(clients, a.account)]
            except ValueError as e:
                raise SystemExit(f"--account: {e}") from None
        if a.update_all:
            async with Takeouts() as takeouts:
                await update_all(using, a.workers, a.options, takeouts, a.refetch, a.recheck, a.files)
            return
        if a.export_only:
            for chat in a.chats:
                try:
                    entity = await look_up(using, chat)
                    export_saved(a, chat, entity.id, utils.get_display_name(entity))
                except (ValueError, OSError, sqlite3.Error) as e:
                    log.warning(f"Cannot export {chat}: {e}")
                    failed.append(chat)
            if failed:
                raise SystemExit(1)
            return
        # export mode is entered once for all the chats; it also covers a channel's comments, dumped right after it
        # a chat's files are written while the next one downloads
        async with Takeouts() as takeouts, Later() as later:
            for chat in a.chats:
                try:
                    await dump_chat(
                        using,
                        parse_chat(chat),
                        topics=a.topics,
                        workers=a.workers,
                        options=a.options,
                        scope=a.scope,
                        takeouts=takeouts,
                        again=a.refetch,
                        recheck=a.recheck,
                        files=a.files,
                        later=later,
                    )
                except (ValueError, errors.RPCError) as e:
                    if len(a.chats) == 1:
                        raise
                    log.warning(f"Cannot dump {chat}: {e}")  # the other chats are still dumped
                    failed.append(chat)
        if len(a.chats) > 1:
            log.info(f"Dumped {len(a.chats) - len(failed)} of {len(a.chats)} chats")
        if failed:
            raise SystemExit(1)
    finally:
        for c in clients:
            await c.disconnect()


def run():
    interactive_mode = len(sys.argv) == 1
    setup_logging(console=not interactive_mode)
    try:
        asyncio.run(interactive.main() if interactive_mode else main())
    except (KeyboardInterrupt, EOFError):
        log.info("Stopped, progress is saved")
        if interactive_mode:
            print("\nStopped, progress is saved." if interactive.dumped else "\nBye.")
    except Busy as e:
        log.warning(e)  # also into dump.log, for a scheduled run that has no console
        if interactive_mode:
            print(f"\n{e}")
        raise SystemExit(1) from None
    except Exception:
        log.exception("Crashed")
        raise
