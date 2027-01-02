#!/usr/bin/env python3
"""Run every hook test file. Exit code 1 if any test fails. No test framework needed."""
import glob
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
bad, passed = 0, 0
files = sorted(glob.glob(os.path.join(here, "test_*.py")))
for path in files:
    print("==", os.path.basename(path), flush=True)
    proc = subprocess.run([sys.executable, path], capture_output=True, text=True)
    sys.stdout.write(proc.stdout + proc.stderr)
    passed += sum(1 for line in proc.stdout.splitlines() if line.startswith("PASS "))
    bad += proc.returncode != 0
if not files or not passed:
    print("FAIL: no tests ran")  # an empty run is never a pass
    sys.exit(1)
print("ALL PASS (%d tests in %d files)" % (passed, len(files)) if not bad else "%d test file(s) failed" % bad)
sys.exit(1 if bad else 0)
