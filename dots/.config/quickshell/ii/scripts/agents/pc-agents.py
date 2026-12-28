#!/usr/bin/env python3
"""Count the coding agents running on this PC, for the bar's Now pill, as one JSON line:

    {"running": 1, "idle": 1, "kinds": [{"kind": "claude", "state": "working"}, {"kind": "codex", "state": "idle"}]}

- Each agent T3 Code runs is a systemd scope t3code-<kind>-<id>.scope under app-t3code-agents.slice,
  "working" while it used at least WORKING of one core since the last run, else "idle". The site's own
  counter counts these for its status page: keep the two the same.
- Each one started in a terminal is a process of that name with a terminal, outside T3's scopes and not
  started by another agent. Claude Code says itself whether it's busy; the others draw their screen, so
  they work from TERMINAL_WORKING of one core (measured: 1.5 % at most waiting, 6 % at least answering).

Both count from their second run, so T3's half-minute probes never show.

The names and CPU counters kept between runs go to $XDG_RUNTIME_DIR, readable by this user alone.
"""
import json
import os
import re
import tempfile
import time
from pathlib import Path

WORKING = 0.01
TERMINAL_WORKING = 0.03
KINDS = ("claude", "codex", "opencode")
T3_SCOPE = re.compile(r"t3code-(claude|codex|opencode)-[0-9a-f]+\.scope")
T3_SLICE = "user.slice/user-{uid}.slice/user@{uid}.service/app.slice/app-t3code.slice/app-t3code-agents.slice"
STATE = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), "illogical-impulse-agents.json")


def read_scopes():
    """{scope name: its CPU time in µs} of every scope under T3's agents slice."""
    scopes = {}
    for stat in Path("/sys/fs/cgroup", T3_SLICE.format(uid=os.getuid())).glob("**/*.scope/cpu.stat"):
        try:
            scopes[stat.parent.name] = int(dict(line.split() for line in stat.read_text().splitlines())["usage_usec"])
        except FileNotFoundError:
            pass
    return scopes


def claude_says(process):
    """Whether Claude Code says it is busy, from the file it keeps for each session; None when it doesn't say."""
    try:
        environ = dict(line.split(b"=", 1) for line in (process / "environ").read_bytes().split(b"\0") if b"=" in line)
        folder = os.fsdecode(environ.get(b"CLAUDE_CONFIG_DIR") or b"") or Path.home() / ".claude"
        return json.loads(Path(folder, "sessions", f"{process.name}.json").read_text())["status"] == "busy"
    except (OSError, ValueError, KeyError, TypeError):
        return None


def read_terminals(proc=Path("/proc")):
    """{"<kind> <pid> <when it started>": (its CPU time in µs, whether it works, None if it can't be told but by that)}."""
    processes = {}
    for process in proc.glob("[0-9]*"):
        try:
            name, rest = (process / "stat").read_text(errors="replace").split("(", 1)[1].rsplit(")", 1)
        except OSError:
            continue  # Gone since it was listed
        fields = rest.split()  # From the third field of proc_pid_stat(5) on
        # Its own CPU alone: a server or a watcher it left running isn't work
        processes[int(process.name)] = (name, int(fields[1]), int(fields[4]), fields[19], int(fields[11]) + int(fields[12]), fields[0] in "Tt")

    def inside_another(pid):
        while (pid := processes[pid][1]) in processes:
            if processes[pid][0] in KINDS:
                return True
        return False

    found = {}
    for pid, (name, _, terminal, started, ticks, stopped) in processes.items():
        if name not in KINDS or not terminal or inside_another(pid):
            continue
        process = proc / str(pid)
        try:
            if process.stat().st_uid != os.getuid() or T3_SCOPE.search((process / "cgroup").read_text(errors="replace")):
                continue
        except OSError:
            continue
        says = False if stopped else claude_says(process) if name == "claude" else None  # Stopped (Ctrl+Z), it does nothing
        found[f"{name} {pid} {started}"] = (ticks * 1_000_000 // os.sysconf("SC_CLK_TCK"), says)
    return found


def busy(used_us, seconds, share=WORKING):
    return used_us / 1e6 >= share * max(seconds, 1)


def agents(scopes, state, now, terminals={}):
    """The agents block; state ("at", "scopes", "terminals") is the last run's, updated."""
    then = state.get("at", now - 60)
    kinds = []
    last = state.get("scopes") or {}
    for name, used in scopes.items():
        if (match := T3_SCOPE.fullmatch(name)) and name in last:
            kinds.append({"kind": match[1], "state": "working" if busy(used - last[name], now - then) else "idle"})
    last = state.get("terminals") or {}
    for key, (used, says) in terminals.items():
        if key in last:
            working = busy(used - last[key], now - then, TERMINAL_WORKING) if says is None else says
            kinds.append({"kind": key.split()[0], "state": "working" if working else "idle"})
    state["terminals"] = {key: used for key, (used, _) in terminals.items()}
    state["scopes"] = {name: used for name, used in scopes.items() if T3_SCOPE.fullmatch(name)}
    state["at"] = now

    kinds.sort(key=lambda k: (k["kind"], k["state"]))
    running = sum(k["state"] == "working" for k in kinds)
    return {"running": running, "idle": len(kinds) - running, "kinds": kinds}


def main():
    try:
        state = json.loads(STATE.read_text())
    except (OSError, ValueError):
        state = {}
    block = agents(read_scopes(), state, time.time(), read_terminals())
    os.umask(0o077)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE)
    print(json.dumps(block))


if __name__ == "__main__":
    main()
