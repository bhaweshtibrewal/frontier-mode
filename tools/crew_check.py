#!/usr/bin/env python3
"""Crew setup and context files: create, check, merge and log. Standard library only.

The shared setup lives in the user's project:
  .crew/profile.md          shared facts every crew member reads (key list at the top, then notes). The
                            shared style keys look_off, min_text_px, long_dash and serial_comma live here too.
                            Whoever saves sets updated: YYYY-MM-DD each time; staleness is judged from it.
  .crew/<member-slug>.md    answers one member needs beyond the profile
  .crew/frontier-mode.md    Frontier Mode's own settings (window, wrap_at, autonomy, records, review_in, away_word,
                            heavy_cap, updated); init creates it and check reports it when missing
  .crew/context/            state.md, resume.md, decisions.md, lessons.md, updates.md (+ index.md)

Commands:
  check [--root .]                    "crew check": what is set up, stale, missing or over the size cap
  init  [--root .] [--write]          create .crew/ and the context files that are missing (dry run unless --write)
  merge FILE key=value ... [--write]  fill missing or empty keys in a file's key list; never overwrite a value
                                      someone wrote; prints the diff; writes only with --write
  log   TEXT [--file updates|decisions|lessons] [--root .]
                                      append one dated line, time from the system clock

Defaults you can change: FM_STALE_DAYS (90), FM_SPLIT_AT_CHARS (20000 characters, not bytes). Nothing that looks
like a secret is ever written or printed: store the NAME of an environment variable, never its value. A key named
like a secret (password, secret, token, api_key) is refused whatever its value. log takes a lock and replaces the
file in one step, so two helpers logging at once never lose a line.
"""
import argparse
import datetime as dt
import difflib
import os
import re
import sys
import tempfile

try:
    import fcntl
except ImportError:  # Windows: the replace below is still atomic, only the lock is skipped
    fcntl = None

CONTEXT_FILES = {
    "state.md": "# Current state\n\nOne screen: what is true now, what is in flight, who owns what.\n",
    "resume.md": "# Resume point\n\nThe exact next step, the files to open first and how to verify.\n",
    "decisions.md": "# Decisions\n\nNewest first. Date, the decision, the user's own words, what it replaces.\n",
    "lessons.md": "# Lessons\n\nWhat failed and why. Never retry an approach listed here.\n",
    "updates.md": "# Updates\n\nOne dated line per event, newest first.\n",
    "index.md": "# Context index\n\nstate.md, resume.md, decisions.md, lessons.md, updates.md. Parts split at the "
                "size cap are listed here.\n",
}
PROFILE = ("# Project profile\n\nname:\nwhat_it_does:\naudience:\nstage:\nvoice:\nstack:\nmarkets:\nlimits:\n"
           "save_work_in:\noff_limits:\nlook_off:\nmin_text_px:\nlong_dash:\nserial_comma:\nupdated:\n\nNotes:\n")
SETTINGS = ("# Frontier Mode settings\n\nwindow: 200k\nwrap_at: 140k\nautonomy: gated\nrecords: .crew/context\n"
            "review_in: chat\naway_word: away\nheavy_cap: 3\nupdated:\n\nNotes:\n")
KEY = re.compile(r"^\s*(?:[-*]\s+)?([A-Za-z][A-Za-z0-9_]*):[ \t]*(.*)$")  # the crew's scripts read the keys the same way
NOTES = re.compile(r"^(?:## |Notes:\s*$)")
SECRET = re.compile(r"(?i)(sk-[a-z0-9]{12,}|gh[pousr]_[a-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN|"
                    r"\b[a-z0-9_]*(secret|password|passwd|token|api_key|apikey)\s*[=:]\s*\S+|"
                    r"\b(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{32,}\b)")


SECRET_KEY = re.compile(r"(?i)(secret|password|passwd|token|api_?key)$")


def redact(line):
    """A line with anything that looks like a secret hidden, for printing."""
    m = KEY.match(line.lstrip("+- "))
    if m and (SECRET_KEY.search(m.group(1)) or SECRET.search(m.group(2)) or SECRET.search(line)):
        return line[:len(line) - len(line.lstrip("+- "))] + m.group(1) + ": [hidden]"
    return "[hidden line]" if SECRET.search(line) else line


def stale_days():
    raw = os.environ.get("FM_STALE_DAYS", "").strip()
    return int(raw) if raw.isdigit() else 90


def split_at():
    raw = os.environ.get("FM_SPLIT_AT_CHARS", "").strip()
    return int(raw) if raw.isdigit() else 20000


def read_keys(text):
    """The key list at the top of a crew file: key: value lines above the first ## heading or the line "Notes:"."""
    keys = {}
    for line in text.splitlines()[:top_end(text.splitlines())]:
        m = KEY.match(line)
        if m:
            keys[m.group(1).lower()] = m.group(2).strip()
    return keys


def top_end(lines):
    """Where the key list ends. A note further down that looks like a key is a note."""
    return next((i for i, line in enumerate(lines) if NOTES.match(line)), len(lines))


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return fh.read()


def age_days(path, today=None):
    today = today or dt.date.today()
    try:
        updated = read_keys(read(path)).get("updated", "")
        return (today - dt.date.fromisoformat(updated[:10])).days
    except (ValueError, OSError):
        try:
            return (today - dt.date.fromtimestamp(os.path.getmtime(path))).days
        except OSError:
            return None


def check(root):
    crew = os.path.join(root, ".crew")
    lines, missing = [], []
    if not os.path.isdir(root):
        print("crew check: no such folder: %s" % root, file=sys.stderr)
        return 2
    if not os.path.isdir(crew):
        print("crew check: no .crew/ folder yet. Run 'init --write' or let a member's self-setup create it.")
        return 0
    profile = os.path.join(crew, "profile.md")
    if os.path.isfile(profile):
        age = age_days(profile)
        flag = " STALE (older than %d days)" % stale_days() if age is not None and age > stale_days() else ""
        empty = [k for k, v in read_keys(read(profile)).items() if not v and k != "updated"]
        lines.append("profile.md: set%s%s" % (flag, ("; empty keys: " + ", ".join(empty)) if empty else ""))
    else:
        missing.append("profile.md")
    if not os.path.isfile(os.path.join(crew, "frontier-mode.md")):
        missing.append("frontier-mode.md")
    members = sorted(f[:-3] for f in os.listdir(crew) if f.endswith(".md") and f != "profile.md")
    for m in members:
        age = age_days(os.path.join(crew, m + ".md"))
        stale = age is not None and age > stale_days()
        lines.append("member %s: set%s" % (m, " STALE" if stale else ""))
    ctx = os.path.join(crew, "context")
    for name in CONTEXT_FILES:
        path = os.path.join(ctx, name)
        if not os.path.isfile(path):
            missing.append("context/" + name)
        elif len(read(path)) > split_at():
            lines.append("context/%s: over the %d character cap, split it into parts and list them in index.md"
                         % (name, split_at()))
    print("crew check (%s)" % os.path.abspath(root))
    for line in lines or ["no member files yet"]:
        print("  " + line)
    print("  missing: " + (", ".join(missing) if missing else "nothing"))
    return 0


def init(root, write):
    crew = os.path.join(root, ".crew")
    plan = []
    if not os.path.isfile(os.path.join(crew, "profile.md")):
        plan.append((os.path.join(crew, "profile.md"), PROFILE))
    if not os.path.isfile(os.path.join(crew, "frontier-mode.md")):
        plan.append((os.path.join(crew, "frontier-mode.md"), SETTINGS))
    for name, body in CONTEXT_FILES.items():
        path = os.path.join(crew, "context", name)
        if not os.path.isfile(path):
            plan.append((path, body))
    for path, body in plan:
        print(("create " if write else "would create ") + os.path.relpath(path, root))
        if write:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "x", encoding="utf-8") as fh:
                fh.write(body)
    if not plan:
        print("nothing to create")
    return 0


def merge(path, pairs, write):
    text = read(path) if os.path.isfile(path) else ""
    end = "\r\n" if "\r\n" in text else "\n"
    keys = read_keys(text)
    new_lines = text.splitlines()
    conflicts = []
    for pair in pairs:
        if "=" not in pair:
            print("merge: expected key=value, got %r" % pair, file=sys.stderr)
            return 2
        key, value = pair.split("=", 1)
        key, value = key.strip().lower(), value.strip()
        if not KEY.match(key + ":"):
            print("merge: bad key %r" % key, file=sys.stderr)
            return 2
        if SECRET.search(value) or SECRET.search("%s=%s" % (key, value)) or (SECRET_KEY.search(key) and value):
            print("merge: refused %s, the value looks like a secret. Store the environment variable NAME only." % key,
                  file=sys.stderr)
            return 2
        if keys.get(key):
            if keys[key] != value:
                shown = lambda v: "[hidden]" if SECRET.search(v) or SECRET.search("%s=%s" % (key, v)) else v
                conflicts.append("%s: kept %r (proposed %r)" % (key, shown(keys[key]), shown(value)))
            continue
        if key in keys:
            top = top_end(new_lines)
            new_lines = [(l[:KEY.match(l).start(2)].rstrip() + " " + value)
                         if i < top and KEY.match(l) and KEY.match(l).group(1).lower() == key else l
                         for i, l in enumerate(new_lines)]
        else:
            top = top_end(new_lines)
            idx = max([i for i, l in enumerate(new_lines[:top]) if KEY.match(l)] or [top - 1]) + 1
            new_lines.insert(idx, "%s: %s" % (key, value))
        keys[key] = value
    if new_lines != text.splitlines() and "updated" not in [p.split("=", 1)[0].strip().lower() for p in pairs]:
        today = dt.date.today().isoformat()  # whoever saves sets updated: to today
        top = top_end(new_lines)
        spot = [i for i, l in enumerate(new_lines[:top]) if KEY.match(l) and KEY.match(l).group(1).lower() == "updated"]
        if spot:
            new_lines[spot[0]] = "updated: " + today
        else:
            idx = max([i for i, l in enumerate(new_lines[:top]) if KEY.match(l)] or [top - 1]) + 1
            new_lines.insert(idx, "updated: " + today)
    result = end.join(new_lines) + end
    diff = list(difflib.unified_diff(text.splitlines(), result.splitlines(), path, path, lineterm=""))
    print("\n".join(redact(d) if not d.startswith(("---", "+++", "@@")) else d for d in diff) if diff else "no change")
    for c in conflicts:
        print("conflict, " + c)
    if write and diff:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(result)
    return 0


def log(root, text, which):
    if SECRET.search(text):
        print("log: refused, the text looks like it holds a secret", file=sys.stderr)
        return 2
    path = os.path.join(root, ".crew", "context", which + ".md")
    if not os.path.isfile(path):
        init(root, True)
    stamp = dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    folder = os.path.dirname(path)
    with open(os.path.join(folder, ".log.lock"), "a") as lock:
        if fcntl:
            fcntl.flock(lock, fcntl.LOCK_EX)  # held until the file is replaced, so no writer loses a line
        body = read(path).splitlines()
        head = 0
        for i, line in enumerate(body):
            if line.startswith("- "):
                head = i
                break
            head = i + 1
        body.insert(head, "- %s %s" % (stamp, " ".join(text.split())))
        fd, tmp = tempfile.mkstemp(dir=folder, prefix=".log-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write("\n".join(body) + "\n")
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
    print("logged to " + os.path.relpath(path, root))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Crew setup and context files")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check"); c.add_argument("--root", default=".")
    i = sub.add_parser("init"); i.add_argument("--root", default="."); i.add_argument("--write", action="store_true")
    m = sub.add_parser("merge"); m.add_argument("file"); m.add_argument("pairs", nargs="+")
    m.add_argument("--write", action="store_true")
    g = sub.add_parser("log"); g.add_argument("text"); g.add_argument("--root", default=".")
    g.add_argument("--file", choices=["updates", "decisions", "lessons"], default="updates")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return check(a.root)
    if a.cmd == "init":
        return init(a.root, a.write)
    if a.cmd == "merge":
        return merge(a.file, a.pairs, a.write)
    return log(a.root, a.text, a.file)


if __name__ == "__main__":
    sys.exit(main())
