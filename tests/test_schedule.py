"""--schedule: the system runs --update-all on its own, by Task Scheduler on Windows and cron elsewhere."""

import contextlib
import io
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

import pytest

from tgdump import schedule
from tgdump.schedule import MARK, NAME, When, parse_when


def done(code=0, out="", err=""):
    return SimpleNamespace(returncode=code, stdout=out, stderr=err)


class Cron:
    """crontab as cron keeps it: -l prints the table or fails when there is none, - replaces it."""

    def __init__(self, table=None):
        self.table = table

    def __call__(self, args, input=None, **kw):
        assert args[0] == "crontab"
        if args[1] == "-l":
            return done(out=self.table) if self.table is not None else done(1, err="no crontab for ann")
        self.table = input
        return done()


class Tasks:
    """Task Scheduler behind schtasks: one task by our name, kept as the XML it was made from."""

    def __init__(self):
        self.xml, self.calls = None, []

    def __call__(self, args, input=None, **kw):
        assert args[0] == "schtasks" and args[args.index("/TN") + 1] == NAME
        self.calls.append(args[1])
        if args[1] == "/Create":
            raw = Path(args[args.index("/XML") + 1]).read_bytes()
            assert raw.startswith(b"\xff\xfe") and "/F" in args  # UTF-16 as its header says, and replacing the old one
            self.xml = raw.decode("utf-16")
        elif self.xml is None:
            return done(1, err="ERROR: The system cannot find the file specified.")
        elif args[1] == "/Delete":
            self.xml = None
        else:
            return done(out=self.xml)
        return done()


@pytest.fixture(autouse=True)
def data(monkeypatch, tmp_path):
    """A data folder of the test's own, where the titles of the scheduled chats are looked up."""
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(schedule, "DATA", tmp_path / "data")
    return tmp_path / "data"


@pytest.fixture
def linux(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sys, "executable", "/home/ann/.local/pipx/venvs/tg-chat-dump/bin/python")
    monkeypatch.delenv("TG_HOME", raising=False)


@pytest.fixture
def windows(monkeypatch, tmp_path):
    for name in ("python.exe", "pythonw.exe"):
        (tmp_path / name).write_bytes(b"")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))
    monkeypatch.delenv("TG_HOME", raising=False)
    monkeypatch.setenv("USERDOMAIN", "DESK")
    monkeypatch.setenv("USERNAME", "ann")
    return tmp_path


def said(text, run):
    lines = []
    schedule.apply(text, run, lines.append)
    return "\n".join(lines)


def test_times_are_read():
    assert parse_when("04:30") == When(4, 30) and parse_when(" 4:05 ") == When(4, 5)
    assert parse_when("hourly") == When(every=1) and parse_when("6H") == When(every=6)
    assert (str(When(4, 5)), str(When(every=1)), str(When(every=6))) == (
        "every day at 04:05",
        "every hour",
        "every 6 hours",
    )
    for wrong in ("", "25:00", "04:60", "0h", "13h", "noon", "4"):
        with pytest.raises(ValueError, match="cannot read the time"):
            parse_when(wrong)


def test_cron_gets_a_line_and_keeps_the_others(linux):
    cron = Cron("MAILTO=ann\n15 3 * * * backup --all\n")
    assert said(None, cron) == "No schedule is set."
    python = "/home/ann/.local/pipx/venvs/tg-chat-dump/bin/python"
    assert said("04:30", cron) == (
        "Every day at 04:30 the system will update all the dumped chats.\n"
        f"Run by: {python} -m tgdump --update-all\n"
        "Turn it off with --schedule off."
    )
    ours = f"30 4 * * * {python} -m tgdump --update-all {MARK}"
    assert cron.table == f"MAILTO=ann\n15 3 * * * backup --all\n{ours}\n"
    assert said("show", cron) == "Every day at 04:30 the system updates all the dumped chats."
    said("6h", cron)  # a new time replaces the old one
    assert cron.table.count(MARK) == 1 and "\n0 */6 * * * /home" in cron.table
    assert said("show", cron) == "Every 6 hours the system updates all the dumped chats."
    said("hourly", cron)
    assert "\n0 * * * * /home" in cron.table and schedule.current(cron) == When(every=1)
    assert said("off", cron) == "The schedule is removed." and cron.table == "MAILTO=ann\n15 3 * * * backup --all\n"
    assert said("off", cron) == "There was no schedule."


def test_cron_with_no_table_yet_and_a_home_of_its_own(linux, monkeypatch):
    monkeypatch.setenv("TG_HOME", "/data/my dumps")
    cron = Cron()
    said("23:05", cron)
    assert cron.table.startswith("5 23 * * * TG_HOME='/data/my dumps' /home/ann/") and cron.table.endswith(f"{MARK}\n")
    assert schedule.current(cron) == When(23, 5)
    said("off", cron)
    assert cron.table == ""


def test_windows_gets_a_task_that_catches_up_and_shows_no_window(windows):
    tasks = Tasks()
    assert said(None, tasks) == "No schedule is set."
    assert said("04:30", tasks).startswith("Every day at 04:30 the system will update all the dumped chats.")
    assert "<StartBoundary>2026-01-01T04:30:00</StartBoundary>" in tasks.xml and "<Repetition>" not in tasks.xml
    assert "<StartWhenAvailable>true</StartWhenAvailable>" in tasks.xml
    assert "<UserId>DESK\\ann</UserId>" in tasks.xml and "<LogonType>InteractiveToken</LogonType>" in tasks.xml
    ElementTree.fromstring(tasks.xml.split("?>", 1)[1])  # it is XML at all
    assert f"<Command>{windows / 'pythonw.exe'}</Command>" in tasks.xml
    assert "<Arguments>-m tgdump --update-all</Arguments>" in tasks.xml
    assert said("show", tasks) == "Every day at 04:30 the system updates all the dumped chats."
    said("6h", tasks)
    assert "<Interval>PT6H</Interval>" in tasks.xml and schedule.current(tasks) == When(every=6)
    assert said("off", tasks) == "The schedule is removed." and said("off", tasks) == "There was no schedule."
    assert tasks.calls.count("/Create") == 2


def test_windows_task_carries_a_home_of_its_own(windows, monkeypatch):
    monkeypatch.setenv("TG_HOME", r"D:\My dumps & more")
    tasks = Tasks()
    said("hourly", tasks)
    assert f"<Command>{windows / 'pythonw.exe'}</Command>" in tasks.xml  # not cmd.exe, which shows a window
    assert '"D:\\My dumps &amp; more" --update-all</Arguments>' in tasks.xml
    assert said("OFF", tasks) == "The schedule is removed."  # in any case


def test_the_home_reaches_the_scheduled_run(tmp_path):
    home = tmp_path / "my dumps"
    shown = "import os; print(os.environ['TG_HOME'], sys.argv[1:])"
    code = schedule.HOME_RUN.replace("from tgdump.cli import run; run()", shown)
    done = subprocess.run([sys.executable, "-c", code, str(home), "--update-all"], capture_output=True, text=True)
    assert done.stdout.strip() == f"{home} ['--update-all']"


def chosen(text, run, *chats):
    lines = []
    schedule.apply(text, run, lines.append, chats=chats)
    return "\n".join(lines)


def dumped(data, chat_id, **chat):
    """A dump in data/ as far as the schedule reads it: the chat's own details."""
    with contextlib.closing(sqlite3.connect(data / f"{chat_id}.sqlite")) as db, db:
        db.execute("CREATE TABLE chat (key TEXT PRIMARY KEY, value TEXT)")
        db.executemany("INSERT INTO chat VALUES (?, ?)", chat.items())


def test_cron_can_update_only_some_chats(linux, data):
    dumped(data, 1234567890, title="Garden club")
    dumped(data, 42, title="Some group", username="SomeGroup")
    cron = Cron("15 3 * * * backup --all\n")
    python = "/home/ann/.local/pipx/venvs/tg-chat-dump/bin/python"
    assert chosen("04:30", cron, "@somegroup", " -1001234567890 ", "@new") == (
        "Every day at 04:30 the system will update 3 chats:\n"
        "  @somegroup      Some group\n"
        "  -1001234567890  Garden club\n"
        "  @new            (not dumped yet)\n"
        f"Run by: {python} -m tgdump -- <the chats>\n"
        "Turn it off with --schedule off."
    )
    ours = f"30 4 * * * {python} -m tgdump -- @somegroup -1001234567890 @new {MARK}"
    assert cron.table == f"15 3 * * * backup --all\n{ours}\n"
    assert schedule.current(cron) == When(4, 30, chats=("@somegroup", "-1001234567890", "@new"))
    assert said("show", cron).startswith("Every day at 04:30 the system updates 3 chats:\n  @somegroup      Some")
    said("6h", cron)  # a time with no chats is all of them again, in place of the old line
    assert cron.table.count(MARK) == 1 and "--update-all" in cron.table and schedule.current(cron) == When(every=6)


def test_a_title_the_output_cannot_take_does_not_stop_the_command(monkeypatch):
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp1251", newline="\n")  # a file in a Windows code page
    monkeypatch.setattr(sys, "stdout", out)
    schedule.shown("  -1001234567890  Пешие походы 🚶")
    out.flush()
    assert out.buffer.getvalue().decode("cp1251") == "  -1001234567890  Пешие походы ?\n"


def test_a_cron_line_set_before_chats_could_be_named_is_still_read(linux):
    cron = Cron(f"30 4 * * * TG_HOME='/data/a -- b' /usr/bin/python -m tgdump --update-all {MARK}\n")
    assert schedule.current(cron) == When(4, 30) and said(None, cron).endswith("all the dumped chats.")


def test_windows_task_can_update_only_some_chats(windows, monkeypatch):
    tasks = Tasks()
    chosen("04:30", tasks, "@somegroup", "https://t.me/+AbC_d-1", "-1001234567890")
    assert "<Arguments>-m tgdump -- @somegroup https://t.me/+AbC_d-1 -1001234567890</Arguments>" in tasks.xml
    assert schedule.current(tasks).chats == ("@somegroup", "https://t.me/+AbC_d-1", "-1001234567890")
    assert "of the chats @somegroup, https://t.me/+AbC_d-1, -1001234567890</Description>" in tasks.xml
    chosen("04:30", tasks)
    assert "of every chat dumped before</Description>" in tasks.xml
    monkeypatch.setenv("TG_HOME", r"D:\My dumps & more")
    chosen("hourly", tasks, "@other")
    assert '"D:\\My dumps &amp; more" -- @other</Arguments>' in tasks.xml
    assert said("show", tasks) == "Every hour the system updates 1 chat:\n  @other  (not dumped yet)"


def test_chats_go_only_with_a_time_and_by_a_name_that_fits_one_word(linux):
    cron = Cron()
    for text in (None, "show", "off"):
        with pytest.raises(ValueError, match="chats go with a time"):
            chosen(text, cron, "@somegroup")
    for wrong in ("", "some group", "it's"):
        with pytest.raises(ValueError, match="cannot schedule the chat"):
            chosen("04:30", cron, wrong)
    assert cron.table is None  # nothing was set


def test_the_scheduled_chats_are_read_as_chats(monkeypatch):
    from tgdump.cli import parse_args

    run = schedule.command(("@somegroup", "-1001234567890"))
    monkeypatch.setattr(sys, "argv", ["tg-chat-dump", *run[3:]])
    a = parse_args()
    assert a.chats == ["@somegroup", "-1001234567890"] and not a.update_all and a.schedule is None
    monkeypatch.setattr(sys, "argv", ["tg-chat-dump", "--schedule", "04:30", "@somegroup", "-1001234567890"])
    a = parse_args()
    assert (a.schedule, a.named) == ("04:30", ["@somegroup", "-1001234567890"])


def test_the_log_of_many_runs_is_started_anew_when_it_has_grown(tmp_path):
    from tgdump.cli import fresh_log

    path = tmp_path / "dump.log"
    assert fresh_log(path) == path and not path.exists()  # the first run has none yet
    path.write_text("a run\n" * 10, encoding="utf-8")
    assert fresh_log(path, limit=1000) == path and path.exists()
    (tmp_path / "dump.log.1").write_text("long ago\n", encoding="utf-8")
    assert fresh_log(path, limit=20) == path and not path.exists()
    assert (tmp_path / "dump.log.1").read_text(encoding="utf-8") == "a run\n" * 10  # one old log is kept


def test_what_goes_wrong_is_said(linux, windows):
    def refuses(args, **kw):
        return done(1, err="ERROR: Access is denied.")

    with pytest.raises(OSError, match="Access is denied.*as administrator"):
        schedule.schedule(When(4, 30), refuses)

    def missing(args, **kw):
        raise FileNotFoundError(args[0])

    with pytest.raises(OSError, match="Task Scheduler"):
        said("04:30", missing)
    with pytest.raises(ValueError, match="cannot read the time"):
        said("sometimes", missing)
    assert schedule.command()[1:] == ["-m", "tgdump", "--update-all"]
    assert subprocess.list2cmdline(schedule.command()).endswith("pythonw.exe -m tgdump --update-all")
