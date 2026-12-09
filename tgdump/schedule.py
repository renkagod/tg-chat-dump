"""A schedule for --update-all, or for some chats only, kept by the system itself: Task Scheduler on Windows,
cron elsewhere. The chats are kept in the scheduled command itself, after a "--", so nothing else has to agree."""

import contextlib
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from xml.sax.saxutils import escape, unescape

from .config import DATA

NAME = "tg-chat-dump update"  # the task in Task Scheduler
MARK = "# tg-chat-dump update"  # the end of our line in the crontab
TASK = """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>tg-chat-dump: fetch the new messages of {what}</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>{repeat}
      <StartBoundary>2026-01-01T{hour:02d}:{minute:02d}:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">{user}
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <Enabled>true</Enabled>
    <ExecutionTimeLimit>PT12H</ExecutionTimeLimit>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{command}</Command>
      <Arguments>{arguments}</Arguments>
    </Exec>
  </Actions>
</Task>
"""
# what a scheduled run with a home of its own starts: TG_HOME is set before tgdump reads it
HOME_RUN = "import os, sys; os.environ['TG_HOME'] = sys.argv.pop(1); from tgdump.cli import run; run()"
REPEAT = """
      <Repetition>
        <Interval>PT{hours}H</Interval>
        <Duration>P1D</Duration>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>"""


@dataclass(frozen=True)
class When:
    """Every day at hour:minute, or every `every` hours on that minute; for these chats, or all the dumped ones."""

    hour: int = 0
    minute: int = 0
    every: int | None = None
    chats: tuple[str, ...] = ()

    def __str__(self):
        if self.every:
            return "every hour" if self.every == 1 else f"every {self.every} hours"
        return f"every day at {self.hour:02d}:{self.minute:02d}"


def parse_when(text):
    """04:30 for every day at that time, hourly, or 6h for every six hours."""
    text = (text or "").strip().lower()
    if text == "hourly":
        return When(every=1)
    if m := re.fullmatch(r"(\d{1,2})h", text):
        if 1 <= int(m[1]) <= 12:
            return When(every=int(m[1]))
    elif (m := re.fullmatch(r"(\d{1,2}):(\d{2})", text)) and int(m[1]) < 24 and int(m[2]) < 60:
        return When(int(m[1]), int(m[2]))
    raise ValueError(f"cannot read the time {text!r}; use 04:30 for every day at that time, hourly, or 6h, up to 12h")


def command(chats=()):
    """What the system runs: this very installation, by its own interpreter, with nothing on the screen."""
    exe = sys.executable
    if sys.platform == "win32" and (silent := Path(exe).with_name("pythonw.exe")).is_file():
        exe = str(silent)  # python.exe would flash a console window on every run
    # named chats are dumped as on the command line, which only fetches what is new; "--" lets an id like -100...
    # through as a chat, and is where the chats are found again when the schedule is shown
    return [exe, "-m", "tgdump", "--", *chats] if chats else [exe, "-m", "tgdump", "--update-all"]


def check_chats(chats):
    chats = tuple(c.strip() for c in chats)
    for chat in chats:
        if not chat or any(ch.isspace() or ch in "\"'" for ch in chat):
            raise ValueError(f"cannot schedule the chat {chat!r}; name it by id, @username or t.me link")
    return chats


def chats_after(arguments):
    """The chats at the end of a scheduled command; none for --update-all."""
    arguments = arguments.strip()
    _, dash, chats = arguments.rpartition(" -- ")  # chats have no spaces, so the last " -- " is ours
    return tuple(c.strip("\"'") for c in chats.split()) if dash and not arguments.endswith("--update-all") else ()


def cron_line(when, run):
    hours = f"*/{when.every}" if when.every and when.every > 1 else "*" if when.every else str(when.hour)
    home = f"TG_HOME={quote(os.environ['TG_HOME'])} " if os.getenv("TG_HOME") else ""
    return f"{when.minute} {hours} * * * {home}{' '.join(quote(part) for part in run)} {MARK}"


def quote(text):
    return text if re.fullmatch(r"[\w./:@%+=-]+", text) else "'" + text.replace("'", "'\\''") + "'"


def cron_when(line):
    minute, hours = line.split()[:2]
    chats = chats_after(line.rstrip().removesuffix(MARK))
    if hours == "*":
        return When(minute=int(minute), every=1, chats=chats)
    if hours.startswith("*/"):
        return When(minute=int(minute), every=int(hours[2:]), chats=chats)
    return When(int(hours), int(minute), chats=chats)


def task_xml(when, run):
    exe, *args = run
    if home := os.getenv("TG_HOME"):
        # a task has no environment of its own to keep it in; cmd.exe could set it, but would show a window
        args = ["-c", HOME_RUN, home, *args[2:]]
    arguments = subprocess.list2cmdline(args)
    repeat = REPEAT.format(hours=when.every) if when.every else ""
    # the task belongs to the one who sets it, and runs while they are logged in: no password is asked or kept
    name = "\\".join(filter(None, (os.getenv("USERDOMAIN"), os.getenv("USERNAME"))))
    user = f"\n      <UserId>{escape(name)}</UserId>" if os.getenv("USERNAME") else ""
    what = f"the chats {', '.join(when.chats)}" if when.chats else "every chat dumped before"
    return TASK.format(
        what=escape(what),
        repeat=repeat,
        user=user,
        hour=when.hour,
        minute=when.minute,
        command=escape(exe),
        arguments=escape(arguments),
    )


def task_when(xml):
    start = re.search(r"<StartBoundary>[^T<]*T(\d\d):(\d\d)", xml)
    every = re.search(r"<Interval>PT(\d+)H</Interval>", xml)
    arguments = re.search(r"<Arguments>([^<]*)</Arguments>", xml)
    if not start:
        return None
    chats = chats_after(unescape(arguments[1])) if arguments else ()
    return When(int(start[1]), int(start[2]), int(every[1]) if every else None, chats)


def call(args, text=None, run=subprocess.run):
    return run(args, input=text, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def current(run=subprocess.run):
    """The schedule that is set, or None."""
    if sys.platform == "win32":
        done = call(["schtasks", "/Query", "/TN", NAME, "/XML"], run=run)
        return task_when(done.stdout) if done.returncode == 0 else None
    done = call(["crontab", "-l"], run=run)
    lines = [ln for ln in done.stdout.splitlines() if ln.rstrip().endswith(MARK)] if done.returncode == 0 else []
    return cron_when(lines[0]) if lines else None


def remove(run=subprocess.run):
    """Take the schedule away; True when there was one."""
    if sys.platform == "win32":
        return call(["schtasks", "/Delete", "/TN", NAME, "/F"], run=run).returncode == 0
    done = call(["crontab", "-l"], run=run)
    lines = done.stdout.splitlines() if done.returncode == 0 else []
    kept = [ln for ln in lines if not ln.rstrip().endswith(MARK)]
    if len(kept) == len(lines):
        return False
    failed = call(["crontab", "-"], "\n".join(kept) + "\n" if kept else "", run=run)
    if failed.returncode:
        raise OSError(failed.stderr.strip() or "crontab refused the new table")
    return True


def schedule(when, run=subprocess.run):
    """Have the system run --update-all at these times, in place of any schedule set before."""
    if sys.platform == "win32":
        # from a file: the command line of schtasks can say neither "catch up on a missed run" nor "no window"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "task.xml"
            path.write_text(task_xml(when, command(when.chats)), encoding="utf-16")
            done = call(["schtasks", "/Create", "/TN", NAME, "/XML", str(path), "/F"], run=run)
        if done.returncode:
            why = done.stderr.strip() or done.stdout.strip() or "no reason given"
            if "denied" in why.lower():
                # some computers let only an elevated shell make tasks, even for the user's own account
                why += " Run it once from a terminal opened as administrator; the task still runs as you."
            raise OSError(f"Task Scheduler refused the task: {why}")
        return
    listed = call(["crontab", "-l"], run=run)
    lines = listed.stdout.splitlines() if listed.returncode == 0 else []  # no crontab yet is an error to crontab -l
    kept = [ln for ln in lines if not ln.rstrip().endswith(MARK)]
    done = call(["crontab", "-"], "\n".join([*kept, cron_line(when, command(when.chats))]) + "\n", run=run)
    if done.returncode:
        raise OSError(done.stderr.strip() or "crontab refused the new table")


def title(chat):
    """The title a dump in data/ keeps for the chat, by id, @username or t.me link; None for one not dumped."""
    ref = chat.strip()
    if ref.lstrip("-").isdigit():  # -100 marks a channel or supergroup in Telegram's full form of the id
        wanted = ref.removeprefix("-100") if ref.startswith("-100") else ref.lstrip("-")
        paths = [DATA / f"{wanted}.sqlite"]
    else:
        wanted = ref.rstrip("/").rsplit("/", 1)[-1].lstrip("@").casefold()
        paths = sorted(p for p in DATA.glob("*.sqlite") if p.stem.isdigit())
    for path in paths:
        if not path.is_file():
            continue
        with contextlib.suppress(sqlite3.Error), contextlib.closing(sqlite3.connect(path)) as db:
            keys = dict(db.execute("SELECT key, value FROM chat WHERE key IN ('title', 'username')"))
            if path.stem == wanted or (keys.get("username") or "").casefold() == wanted:
                return keys.get("title") or None
    return None


def told(when, chats, will):
    """The schedule as a reader takes it in: when, then the chats one to a line with the titles of their dumps."""
    verb = "will update" if will else "updates"
    if not chats:
        return [f"{str(when).capitalize()} the system {verb} all the dumped chats."]
    width = max(len(c) for c in chats)
    lines = [f"{str(when).capitalize()} the system {verb} {len(chats)} chat{'s' if len(chats) > 1 else ''}:"]
    return lines + [f"  {c:<{width}}  {title(c) or '(not dumped yet)'}" for c in chats]


def shown(line):
    """Print a line even where the output cannot take an emoji of a chat's title, as a file in a legacy code page."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(line.encode(encoding, "replace").decode(encoding))


def apply(text, run=subprocess.run, write=shown, chats=()):
    """What --schedule does: set the schedule, for some chats or all of them; show it (no value); or take it away."""
    try:
        text = text.strip().lower() if text else text
        if chats and text in ("off", "none", "no", None, "", "show"):
            raise ValueError("chats go with a time: --schedule 04:30 @somegroup -1001234567890")
        if text in ("off", "none", "no"):
            write("The schedule is removed." if remove(run) else "There was no schedule.")
        elif text in (None, "", "show"):
            now = current(run)
            for line in told(now, now.chats, will=False) if now else ["No schedule is set."]:
                write(line)
        else:
            when = replace(parse_when(text), chats=check_chats(chats))
            schedule(when, run)
            for line in told(when, when.chats, will=True):
                write(line)
            run_by = command(when.chats)[:3] + ([] if when.chats else ["--update-all"])
            write(f"Run by: {subprocess.list2cmdline(run_by)}{' -- <the chats>' if when.chats else ''}")
            write("Turn it off with --schedule off.")
    except FileNotFoundError as e:
        tool = "Task Scheduler (schtasks)" if sys.platform == "win32" else "cron (crontab)"
        raise OSError(f"{tool} is not found on this system") from e
