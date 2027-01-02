#!/usr/bin/env python3
"""Skill router (UserPromptSubmit).

Matches the user's message against the name and description of every installed skill and
prints the best two, so the agent remembers to load a skill that fits. Prints nothing when no
skill scores high enough.

Scoring: words of three or more letters, common words removed, light stemming. Each shared word
adds its rarity weight (a word found in few skills counts more). A skill name found in the
message adds a bonus.

Environment:
  FM_SKILL_ROUTER    set to 0 to turn the hook off
  FM_SKILL_DIRS      folders to scan, separated by the OS path separator. Default: the project's
                      .claude/skills folder and the user's skills folder (CLAUDE_CONFIG_DIR/skills
                      when that is set, else ~/.claude/skills). Skills installed by plugins are not
                      scanned by default: add their folders here.
  FM_ROUTER_TOP      how many skills to print (default 2)
  FM_ROUTER_MIN      minimum score to print a skill (default 4.0)

Standard library only. Fails open.
"""
import json
import math
import os
import re
import sys

STOP = set("""
the and for with that this from your you are was were will would should could have has had not but
any all can use used using when what which who how why into onto over under about than then them they
their there here its it's our out get got make made just also only more most very much many some such
each every other another one two three need needs want wants like please help thing things way ways
let lets new add run runs file files code work task tasks skill skills claude session agent agents
user users does did doing done know see look show give take keep set via per etc yes now today
""".split())

MAX_SKILLS = 3000
HEAD_BYTES = 8192
# A skill name is printed into the agent's context, so only plain names pass. Anything else (line
# breaks, brackets, instructions) falls back to the folder name, and the skill is skipped when that
# fails too.
SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")


def safe_name(name, entry):
    for candidate in (name, entry):
        if isinstance(candidate, str) and SAFE_NAME.fullmatch(candidate):
            return candidate
    return None


def stem(word):
    """A light stem that gives the singular and plural of a word the same form (class and classes, file and files)."""
    if len(word) > 5 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and re.search(r"(?:ss|x|z|ch|sh)es$", word):
        return word[:-2]
    if len(word) > 4 and word.endswith("s") and not re.search(r"(?:s|u|i)s$", word):
        word = word[:-1]
    if len(word) > 4 and word.endswith("e"):
        word = word[:-1]  # release, releases, released and releasing meet at releas
    for suf in ("ing", "ers", "ed", "er"):
        if len(word) > len(suf) + 3 and word.endswith(suf):
            return word[: -len(suf)]
    return word


def terms(text):
    words = re.findall(r"[a-z][a-z0-9+#-]{2,}", text.lower())
    return {stem(w) for w in words if w not in STOP}


def skill_dirs():
    env = os.environ.get("FM_SKILL_DIRS")
    if env:
        return [d for d in env.split(os.pathsep) if d]
    dirs = []
    proj = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    dirs.append(os.path.join(proj, ".claude", "skills"))
    config = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    dirs.append(os.path.join(config, "skills"))
    return dirs


def parse_front(text):
    """name and description from SKILL.md front matter (single line or folded block)."""
    if not text.startswith("---"):
        return None, None
    end = text.find("\n---", 3)
    block = text[3:end if end != -1 else len(text)]
    fields, key = {}, None
    for line in block.splitlines():
        m = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if m:
            key = m.group(1).lower()
            val = m.group(2).strip()
            fields[key] = "" if val in (">", "|", ">-", "|-") else val.strip("\"'")
        elif key and line.startswith((" ", "\t")):
            fields[key] = (fields[key] + " " + line.strip()).strip()
    return fields.get("name"), fields.get("description")


def load_skills():
    skills, seen = [], set()
    for base in skill_dirs():
        if not os.path.isdir(base):
            continue
        for entry in sorted(os.listdir(base)):
            path = os.path.join(base, entry, "SKILL.md")
            if not os.path.isfile(path):
                continue
            try:
                with open(path, encoding="utf-8", errors="replace") as fh:
                    head = fh.read(HEAD_BYTES)
            except OSError:
                continue
            name, desc = parse_front(head)
            name = safe_name(name, entry)
            if name is None or name in seen:
                continue
            seen.add(name)
            skills.append((name, desc or ""))
            if len(skills) >= MAX_SKILLS:
                return skills
    return skills


def rank(prompt, skills):
    want = terms(prompt)
    if not want:
        return []
    docs = [(name, terms(name.replace("-", " ") + " " + desc)) for name, desc in skills]
    n = len(docs)
    df = {}
    for _, t in docs:
        for w in t & want:
            df[w] = df.get(w, 0) + 1
    low = prompt.lower()
    scored = []
    for name, t in docs:
        shared = t & want
        score = sum(math.log((n + 1.0) / (df[w] + 0.5)) for w in shared)
        name_hit = re.search(r"(?<![a-z0-9-])%s(?![a-z0-9-])" % re.escape(name.lower()), low) is not None
        if name_hit:
            score += 5.0
        if len(shared) >= 2 or name_hit:
            scored.append((round(score, 2), name))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return scored


def main():
    if os.environ.get("FM_SKILL_ROUTER", "1") == "0":
        return 0
    data = json.loads(sys.stdin.read() or "{}")
    prompt = data.get("prompt") if isinstance(data, dict) else None
    if not isinstance(prompt, str) or len(prompt.split()) < 3:
        return 0
    try:
        top = int(os.environ.get("FM_ROUTER_TOP", "2"))
        floor = float(os.environ.get("FM_ROUTER_MIN", "4.0"))
    except ValueError:
        top, floor = 2, 4.0
    best = [(s, n) for s, n in rank(prompt, load_skills()) if s >= floor][:top]
    if not best:
        return 0
    names = ", ".join("%s (%.1f)" % (n, s) for s, n in best)
    print("[frontier-mode skill router] Skills that may fit this message: %s. "
          "Load one with the Skill tool if it fits the task; ignore this line if not." % names)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 0
    sys.exit(code)
