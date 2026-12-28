#!/usr/bin/env python3
"""Count the coding agents running on this PC, for the bar's Now pill, as one JSON line:

    {"running": 1, "idle": 1, "kinds": [{"kind": "claude", "state": "working"}, {"kind": "codex", "state": "idle"}]}

It counts the way the site's own counter does for its status page: keep the two the same.

- claude, codex, opencode: each agent T3 Code runs, a systemd scope t3code-<kind>-<id>.scope under
  app-t3code-agents.slice. A scope counts from its second run, so T3's half-minute probes never show.
- "working" while it used at least WORKING of one core since the last run, else "idle".

The scope names and CPU counters kept between runs go to $XDG_RUNTIME_DIR, readable by this user alone.
"""
import json
import os
import re
import tempfile
import time
from pathlib import Path

WORKING = 0.01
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


def busy(used_us, seconds):
    return used_us / 1e6 >= WORKING * max(seconds, 1)


def agents(scopes, state, now):
    """The agents block; state ("at", "scopes") is the last run's, updated."""
    then = state.get("at", now - 60)
    kinds = []
    last = state.get("scopes") or {}
    for name, used in scopes.items():
        if (match := T3_SCOPE.fullmatch(name)) and name in last:
            kinds.append({"kind": match[1], "state": "working" if busy(used - last[name], now - then) else "idle"})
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
    block = agents(read_scopes(), state, time.time())
    os.umask(0o077)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state))
    tmp.replace(STATE)
    print(json.dumps(block))


if __name__ == "__main__":
    main()
