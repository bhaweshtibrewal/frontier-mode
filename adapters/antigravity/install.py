#!/usr/bin/env python3
"""Install Frontier Mode as a native Antigravity (agy) plugin.

Dry run by default: prints what would be copied without touching any file.
Pass --write to install.

Usage:
    python3 adapters/antigravity/install.py [--workspace DIR | --global] [--write]

Standard library only.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def plan_copies(dest):
    return [
        (os.path.join(HERE, "plugin.json"), os.path.join(dest, "plugin.json")),
        (os.path.join(HERE, "hooks.json"), os.path.join(dest, "hooks.json")),
        (os.path.join(HERE, "agy_hook_adapter.py"), os.path.join(dest, "agy_hook_adapter.py")),
        (os.path.join(REPO_ROOT, "hooks"), os.path.join(dest, "hooks")),
        (os.path.join(REPO_ROOT, "tools"), os.path.join(dest, "tools")),
        (os.path.join(REPO_ROOT, "skills", "frontier-mode"), os.path.join(dest, "skills", "frontier-mode")),
        (os.path.join(REPO_ROOT, "AGENTS.md"), os.path.join(dest, "rules", "AGENTS.md")),
    ]


def links_on(base, items):
    """Links at or below base that a copy would write or delete through."""
    found = set()
    for _, dst in items:
        path = dst
        while path != base and path != os.path.dirname(path):
            if os.path.islink(path):
                found.add(path)
            path = os.path.dirname(path)
    return sorted(found)


def copy_entry(src, dst):
    if os.path.isdir(src):
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install Frontier Mode for Antigravity (agy).")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--workspace", default=".", help="Workspace root (installs to .agents/plugins/frontier-mode)")
    target.add_argument("--global", dest="use_global", action="store_true",
                        help="Install to ~/.gemini/config/plugins/frontier-mode")
    parser.add_argument("--write", action="store_true", help="Actually copy files (default is dry run)")
    args = parser.parse_args(argv)

    if args.use_global:
        base = os.path.expanduser("~")
        dest = os.path.join(base, ".gemini", "config", "plugins", "frontier-mode")
    else:
        base = os.path.abspath(os.path.expanduser(args.workspace))
        dest = os.path.join(base, ".agents", "plugins", "frontier-mode")

    items = plan_copies(dest)
    missing = [src for src, _ in items if not os.path.exists(src)]
    if missing:
        for path in missing:
            print("missing source: %s" % path, file=sys.stderr)
        return 1

    links = links_on(base, items)
    if links:
        for path in links:
            print("refused, this is a link: %s" % path, file=sys.stderr)
        return 1

    mode = "install" if args.write else "dry run"
    print("frontier-mode Antigravity plugin (%s) -> %s" % (mode, dest))
    for src, dst in items:
        rel_src = os.path.relpath(src, REPO_ROOT)
        print("  %s -> %s" % (rel_src, dst))
        if args.write:
            copy_entry(src, dst)
    if not args.write:
        print("Re-run with --write to copy these files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
