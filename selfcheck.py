#!/usr/bin/env python3
"""selfcheck.py - runs a folder of small checks and tells you what changed since last time.

One file, Python 3.9 or newer, standard library only. macOS and Linux.

  selfcheck.py run FOLDER [--jobs 4] [--timeout 60] [--only WORD] [--history FILE]
  selfcheck.py history FOLDER [--last 10] [--history FILE]

A check is any file in FOLDER whose name starts with check_ and ends in .py or .sh.
  exit code 0   it passed
  exit code 77  it was skipped (say why in the last line)
  anything else it failed; the last line it printed is shown as the reason

A check that hangs is stopped after the timeout and counts as failed. A folder
without checks counts as failed too: a test run that tests nothing is not green.
Every whole run adds one line to the history file (FOLDER/history.jsonl).

Exit code of selfcheck itself: 0 all passed, 1 something failed, 2 it could not run.
"""
import argparse, concurrent.futures, datetime, json, os, signal, subprocess, sys, time

SKIP = 77


def find_checks(folder, only=""):
    return [os.path.join(folder, n) for n in sorted(os.listdir(folder))
            if n.startswith("check_") and n.endswith((".py", ".sh")) and only.lower() in n.lower()]


def last_line(text):
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    return lines[-1][:300] if lines else ""


def run_one(path, timeout):
    cmd = [sys.executable, path] if path.endswith(".py") else ["/bin/sh", path]
    began = time.time()
    name = os.path.splitext(os.path.basename(path))[0][len("check_"):].replace("_", " ")
    # its own process group, so a hanging check is stopped together with everything it started
    p = subprocess.Popen(cmd, cwd=os.path.dirname(path), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, start_new_session=True)
    try:
        out = p.communicate(timeout=timeout)[0].decode("utf-8", "replace")
        result = "pass" if p.returncode == 0 else "skip" if p.returncode == SKIP else "fail"
        why = last_line(out) or ("" if result == "pass" else "it said nothing (exit code %d)" % p.returncode)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
        p.communicate()
        result, why = "fail", "no answer after %g seconds" % timeout
    return {"name": name, "result": result, "why": why, "seconds": round(time.time() - began, 1)}


def read_history(path):
    out = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue                     # a half-written line never stops the next run
    return out


def failing_since(name, history):
    """When did the present row of failures start? None = it was fine last time."""
    since = None
    for run in reversed(history):
        if name in run.get("failed", []):
            since = run["when"]
        elif name in run.get("passed", []):
            break
    return since


def cmd_run(a):
    folder = os.path.realpath(a.folder)
    if not os.path.isdir(folder):
        print("There is no folder %s" % a.folder)
        return 2
    history_file = a.history or os.path.join(folder, "history.jsonl")
    checks = find_checks(folder, a.only)
    if not checks:
        print("FAILED: no checks found in %s" % a.folder)
        return 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        results = list(pool.map(lambda c: run_one(c, a.timeout), checks))
    history = read_history(history_file)
    before = {}
    for run in history:
        for n in run.get("failed", []):
            before[n] = "fail"
        for n in run.get("passed", []):
            before[n] = "pass"
    for r in results:
        note = ""
        if r["result"] == "fail":
            since = failing_since(r["name"], history)
            note = "  (failing since %s)" % since if since else "  (NEW)"
        elif r["result"] == "pass" and before.get(r["name"]) == "fail":
            note = "  (fixed)"
        print("%-4s  %-28s %5.1f s  %s%s" % (r["result"].upper(), r["name"], r["seconds"], r["why"], note))
    count = {k: [r["name"] for r in results if r["result"] == k] for k in ("pass", "fail", "skip")}
    names = {r["name"] for r in results}
    gone = sorted(n for n in (set(history[-1].get("failed", []) + history[-1].get("passed", []) + history[-1].get("skipped", []))
                              if history else set()) - names) if not a.only else []
    if gone:
        print("GONE since the last run (nobody checks this now): %s" % ", ".join(gone))
    print("%d passed, %d failed, %d skipped" % (len(count["pass"]), len(count["fail"]), len(count["skip"])))
    if not a.only:                               # a part of the checks is not a whole run
        line = {"when": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "passed": count["pass"], "failed": count["fail"], "skipped": count["skip"]}
        with open(history_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(line) + "\n")
    return 1 if count["fail"] else 0


def cmd_history(a):
    runs = read_history(a.history or os.path.join(a.folder, "history.jsonl"))[-a.last:]
    if not runs:
        print("No runs yet.")
    for r in runs:
        print("%s  %3d passed  %3d failed  %s" % (r["when"], len(r["passed"]), len(r["failed"]), ", ".join(r["failed"])))
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="selfcheck.py", description="Runs a folder of small checks and tells you what changed since last time.")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the checks")
    r.add_argument("folder")
    r.add_argument("--jobs", type=int, default=4, help="how many at the same time (4)")
    r.add_argument("--timeout", type=float, default=60, help="seconds before a check counts as hanging (60)")
    r.add_argument("--only", default="", help="only checks with this word in the name; not written to the history")
    r.add_argument("--history", help="another place for the history file")
    h = sub.add_parser("history", help="show the last runs")
    h.add_argument("folder")
    h.add_argument("--last", type=int, default=10)
    h.add_argument("--history")
    a = p.parse_args(argv)
    return {"run": cmd_run, "history": cmd_history}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
