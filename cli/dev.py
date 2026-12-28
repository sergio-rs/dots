"""restart, dev live and dev upstream: the recipes for trying a checkout in the running shell, and for end-4's new
commits, as commands. Each reads first, and changes nothing under --dry-run."""
import json
import os
import re
import signal
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from cli.checks import COMMAND, ROOT, run

SHELL_IN_CHECKOUT = Path("dots/.config/quickshell/ii")
SHAPES = SHELL_IN_CHECKOUT / "modules/common/widgets/shapes"
CONFIG = "ii"
KEEPER = "~/.config/hypr/hyprland/scripts/keep-shell.sh"  # Starts the shell again when it dies
# A shell that loads, or fails to: Quickshell's hot reload misses a new singleton or inline component, and says so
# with these. A clean start of the shell logs none of them.
LOAD_FAILED = re.compile(r"Failed to load configuration|\S+ is not a type|ReferenceError: [A-Z]\w* is not defined")
LOG_PREFIX = re.compile(r"^\S+ \S+\s+\w+(?: [\w.]+)?:\s+")
# Seconds: for the old shells to exit, for the new one to appear, for it to load, and how long one alone must last.
# The last outlasts Quickshell's crash handler, which brings back a shell that crashes on its way out about 0.8 s
# after it was told to exit.
STOP_TIMEOUT, START_TIMEOUT, LOAD_TIMEOUT, SETTLE = 5, 3, 15, 2
UPSTREAM = "upstream/main"
UPSTREAM_PATHS = ["dots/.config/hypr/", "dots/.config/quickshell/", "sdata/dist-arch/"]
REVIEWED = ROOT / "cli/upstream.toml"
REVIEWED_TEXT = """# The last of end-4's commits on {upstream} that has been reviewed: {command} dev upstream lists those after it,
# and {command} dev upstream --mark-reviewed COMMIT moves it.
reviewed = "{commit}"
"""


class Refusal(Exception):
    """What a command won't do, and what to do instead. code 2 is bad input, 1 a state it refuses to act in."""

    def __init__(self, message, fix="", code=1):
        super().__init__(message)
        self.message, self.fix, self.code = message, fix, code


def tilde(path):
    home = str(Path.home())
    return "~" + str(path)[len(home):] if str(path) == home or str(path).startswith(home + "/") else str(path)


def git(*args, cwd=ROOT, timeout=10):
    r = run(["git", "-C", str(cwd), *args], timeout=timeout)
    if r is None:
        raise Refusal("git isn't installed", "sudo pacman -S --needed git")
    return r


# Where the running shell reads its files from

@dataclass(frozen=True)
class Checkout:
    path: Path
    branch: str  # "" when detached
    main: bool


def checkouts():
    """This repo's checkouts, the main one first, as git worktree list gives them."""
    r = git("worktree", "list", "--porcelain")
    if r.returncode:
        raise Refusal(f"git can't list this repo's checkouts: {r.stderr.strip()}")
    found = []
    for block in r.stdout.strip().split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        if "worktree" in fields and "bare" not in fields:
            branch = fields.get("branch", "").removeprefix("refs/heads/")
            found.append(Checkout(Path(fields["worktree"]).resolve(), branch, not found))
    return found


def link_path():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "quickshell/ii"


def live():
    """What the running shell loads: the link, where it points, and which checkout that is."""
    link = link_path()
    state = {"link": str(link), "target": None, "kind": "missing", "checkout": None, "branch": None, "main": False}
    if link.is_symlink():
        target = Path(os.path.join(link.parent, os.readlink(link))).resolve()
        state.update(kind="link", target=str(target))
        for c in checkouts():
            if target == c.path / SHELL_IN_CHECKOUT:
                state.update(checkout=str(c.path), branch=c.branch, main=c.main)
    elif link.exists():
        state["kind"] = "folder"
    return state


def describe(state):
    if state["kind"] == "missing":
        return f"Nothing is live: {tilde(state['link'])} doesn't exist"
    if state["kind"] == "folder":
        return f"{tilde(state['link'])} is a folder of its own (an installed copy), not a link to a checkout"
    if not state["checkout"]:
        return f"Live: {tilde(state['target'])}, which is in no checkout of this repo"
    which = f"{state['branch'] or 'detached'}" + (", the main checkout" if state["main"] else "")
    return f"Live: {tilde(state['checkout'])} ({which})"


def pick(target):
    """The checkout `dev live` names: main, or a path in one of this repo's checkouts."""
    found = checkouts()
    if target == "main":
        return found[0]
    path = Path(target).expanduser()
    r = git("rev-parse", "--show-toplevel", cwd=path) if path.is_dir() else None
    top = Path(r.stdout.strip()).resolve() if r and r.returncode == 0 else None
    for c in found:
        if c.path == top:
            return c
    raise Refusal(f"{target} isn't a checkout of this repo",
                  "name one of: " + ", ".join(["main", *(tilde(c.path) for c in found[1:])]), code=2)


def locked():
    """Why the screen counts as locked, or "". The shell's own lock doesn't tell logind (no SetLockedHint), so the
    running shell is asked too; one that doesn't answer (none running, or one from before it could) leaves logind."""
    hint = run(["loginctl", "show-session", os.environ.get("XDG_SESSION_ID") or "auto", "-p", "LockedHint", "--value"])
    if hint is None or hint.returncode:
        raise Refusal("can't tell whether the screen is locked: loginctl "
                      + ("isn't installed" if hint is None else f"failed: {hint.stderr.strip()}"),
                      "run it from your desktop session")
    if hint.stdout.strip() == "yes":
        return "logind says the session is locked"
    shell = run(["qs", "-c", CONFIG, "ipc", "call", "lock", "isLocked"], timeout=5)
    if shell and shell.returncode == 0 and shell.stdout.strip() == "true":
        return "the shell's lock screen is up"
    return ""


def refuse_if_locked():
    why = locked()
    if why:
        raise Refusal(f"the screen is locked ({why}), and a shell restarted under its lock takes the lock down with it",
                      "unlock, then run it again")


def start_command(config=CONFIG):
    """From Hyprland, so the new shell gets the session's environment and not the caller's."""
    keeper = Path(KEEPER).expanduser().is_file()  # Not in a home installed before there was one
    return ["hyprctl", "eval", f'hl.dispatch(hl.dsp.exec_cmd("{f"{KEEPER} {config}" if keeper else f"qs -c {config} -d"}"))']


def instances(config=CONFIG):
    """The config's running shells, oldest first, as qs list gives them."""
    r = run(["qs", "list", "-c", config, "-j"])
    if r is None:
        raise Refusal("Quickshell isn't installed", "sudo pacman -S --needed quickshell")
    try:
        found = json.loads(r.stdout) if r.returncode == 0 else []
    except json.JSONDecodeError:  # "No running instances for …"
        found = []
    return sorted(found, key=lambda i: (i["launch_time"], i["pid"]))


def load_failure(instance):
    """Why the shell's latest load failed: "" when it loaded, None while it hasn't finished (or has no log)."""
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    try:
        text = (runtime / "quickshell/by-id" / instance["id"] / "log.log").read_text(errors="replace")
    except OSError:
        return None
    segment = text[max(text.rfind("INFO: Launching config"), text.rfind("INFO: Reloading configuration"), 0):]
    failed = LOAD_FAILED.search(segment)
    if not failed:
        return "" if "Configuration Loaded" in segment else None
    causes = re.findall(r"caused by (.+)", segment[failed.end():])  # each the cause of the one before it
    line = segment[segment.rfind("\n", 0, failed.start()) + 1:].partition("\n")[0]
    return causes[-1] if failed[0] == "Failed to load configuration" and causes else LOG_PREFIX.sub("", line)


def stop(pid):
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def hyprctl(command):
    r = run(command)
    if r is None:
        raise Refusal("hyprctl isn't installed, so the shell can't be restarted from Hyprland", "sudo pacman -S --needed hyprland")
    if r.returncode or (command[1] == "eval" and r.stdout.strip() not in ("", "ok")):
        raise Refusal(f"Hyprland didn't restart the shell: {(r.stderr or r.stdout).strip()}",
                      "run it from your desktop session, where HYPRLAND_INSTANCE_SIGNATURE is set")


def restart_shell(config=CONFIG):
    """Every running shell of config stopped, one started from Hyprland, and once it has loaded, that one alone left.
    qs kill -c stops only one shell, and Quickshell's crash handler starts a shell again when it crashes on its way
    out, beside the new one: so each old one is stopped by its pid, and any more that appear are killed outright (a
    killed shell can't crash). What the one left says about its load comes back as failure."""
    # Hyprland doesn't see a file replaced under it, so an install's new shortcuts wait for this. Before any shell stops,
    # so one outside Hyprland leaves them running
    hyprctl(["hyprctl", "reload"])
    old = {i["pid"] for i in instances(config)}
    for pid in old:
        run(["qs", "kill", "--pid", str(pid)])
    deadline = time.monotonic() + STOP_TIMEOUT
    while (left := old & {i["pid"] for i in instances(config)}) and time.monotonic() < deadline:
        time.sleep(0.1)
    for pid in left:
        stop(pid)
    started = time.monotonic()
    command = start_command(config)
    hyprctl(command)
    extra = set()
    while True:
        running = instances(config)
        for i in running[:-1]:
            stop(i["pid"])
            extra.add(i["pid"])
        elapsed = time.monotonic() - started
        failure = load_failure(running[-1]) if running else None
        loaded = failure is not None or elapsed >= START_TIMEOUT + LOAD_TIMEOUT
        if len(running) == 1 and elapsed >= SETTLE and loaded:
            return {"command": command, "stopped": len(old), "extra": len(extra), "instance": running[-1]["id"],
                    "failure": failure}
        if not running and elapsed >= START_TIMEOUT:
            raise Refusal(f"Hyprland ran {command[2]}, but no shell started",
                          f"qs -c {config} in a terminal shows why it doesn't")
        time.sleep(0.2)


def report_restart(out, restart, reason=""):
    """The rows a restart adds: why it ran, the shells beside it it stopped, and whether the new one loaded."""
    beside = f", after stopping {restart['extra']} that started beside it" if restart["extra"] else ""
    out.row("pass", "success", "Restarted the shell from Hyprland" + (f": {reason}" if reason else ""),
            "one shell runs" + beside, under=False)
    if restart["failure"]:
        out.row("error", "destructive", f"It doesn't load: {restart['failure']}",
                f"qs -c {CONFIG} in a terminal shows the rest", under=False)


def cmd_restart(args, out):
    refuse_if_locked()
    restart = None if args.dry_run else restart_shell()
    if not args.json:
        out.gap()
        if restart:
            report_restart(out, restart)
        else:
            out.row("info", "primary", "Would restart the shell from Hyprland",
                    f"stop every qs -c {CONFIG}, then start one: " + " ".join(start_command()[:2])
                    + f" '{start_command()[2]}'", under=False)
        out.gap()
    ok = not (restart and restart["failure"])
    return (0 if ok else 1), {"ok": ok, "dry_run": args.dry_run, "restarted": restart is not None,
                               "command": start_command(), "restart": restart}


def point(link, target):
    """link at target, swapped in one rename so the shell never sees it missing."""
    link.parent.mkdir(parents=True, exist_ok=True)
    temp = link.with_name(f".{link.name}.dots-{os.getpid()}")
    temp.unlink(missing_ok=True)
    os.symlink(target, temp)
    os.replace(temp, link)


def cmd_live(args, out):
    before = live()
    if args.target is None:
        if not args.json:
            out.gap()
            out.row("on" if before["checkout"] else "warning", "success" if before["checkout"] else "warning",
                    describe(before), "" if before["main"] or before["kind"] == "missing" else
                    f"{COMMAND} dev live main points it back at the main checkout", under=False)
            out.gap()
        return 0, {"ok": True, "live": before}
    checkout = pick(args.target)
    shell = (checkout.path / SHELL_IN_CHECKOUT).resolve()
    shapes = checkout.path / SHAPES
    if not shapes.is_dir() or not any(shapes.iterdir()):
        raise Refusal(f"{tilde(checkout.path)}'s shapes submodule isn't set up, and the shell can't load without it",
                      f"git -C {tilde(checkout.path)} submodule update --init --recursive")
    if before["kind"] == "folder":
        raise Refusal(f"{tilde(before['link'])} is a folder, not a link, and pointing it would replace it",
                      "move it aside, then run it again")
    moved = before["target"] != str(shell)
    running = [] if moved else instances()
    failure = load_failure(running[-1]) if running else None
    reason = ("the link moved" if moved else f"{len(running)} shells ran at once" if len(running) > 1 else
              f"its reload failed ({failure})" if failure else "")
    plan = [f"point {tilde(before['link'])} at {tilde(shell)}"] * moved + \
        [f"restart the shell from Hyprland, as {reason}"] * bool(reason)
    restart = None
    if plan:
        refuse_if_locked()
        if not args.dry_run:
            if moved:
                point(link_path(), shell)
            try:
                restart = restart_shell()
            except Refusal as e:
                raise Refusal(f"{e.message}. {tilde(before['link'])} already points at {tilde(shell)}",
                              f"{e.fix}, then {COMMAND} restart") from None
    after = None if args.dry_run and plan else live() if plan else before
    if not args.json:
        out.gap()
        out.row("dot", "border", "Before: " + describe(before).removeprefix("Live: "), under=False)
        if not plan:
            out.row("pass", "success", f"Already live, so nothing changed ({COMMAND} restart reloads it)", under=False)
        elif args.dry_run:
            for step in plan:
                out.row("info", "primary", f"Would {step}", under=False)
        else:
            out.row("pass", "success", "After: " + describe(after).removeprefix("Live: "), under=False)
            report_restart(out, restart, "" if moved else reason)
        out.gap()
    ok = not (restart and restart["failure"])
    return (0 if ok else 1), {"ok": ok, "dry_run": args.dry_run, "changed": bool(plan) and not args.dry_run,
                              "plan": plan, "reason": reason, "before": before, "after": after, "restart": restart}


# end-4's new commits

def reviewed():
    """The commit cli/upstream.toml records, or None."""
    m = re.search(r'^reviewed = "([0-9a-f]{40})"$', REVIEWED.read_text(), re.M) if REVIEWED.exists() else None
    return m[1] if m else None


def resolve(rev):
    r = git("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}")
    return r.stdout.strip() if r.returncode == 0 else None


def is_ancestor(a, b):
    return git("merge-base", "--is-ancestor", a, b).returncode == 0


def new_commits(since):
    """end-4's commits after since that touch the paths the fork takes from him, oldest first."""
    r = git("log", "--reverse", "--no-merges", "--format=%x1e%H%x1f%cs%x1f%an%x1f%s", "--name-only",
            f"{since}..{UPSTREAM}", "--", *UPSTREAM_PATHS)
    if r.returncode:
        raise Refusal(f"git log failed: {r.stderr.strip()}")
    commits = []
    for record in r.stdout.split("\x1e")[1:]:
        head, _, files = record.partition("\n")
        commit, date, author, subject = head.split("\x1f")
        commits.append({"commit": commit, "date": date, "author": author, "subject": subject,
                        "files": [f for f in files.splitlines() if f]})
    return commits


def cmd_upstream(args, out):
    plan = []
    if args.fetch:
        plan.append("fetch end-4's main (git fetch upstream main)")
        if not args.dry_run:
            if not args.json:
                print("Fetching end-4's main…", file=sys.stderr)
            r = git("fetch", "upstream", "main", timeout=120)
            if r.returncode:
                raise Refusal(f"git fetch upstream failed: {r.stderr.strip()}",
                              "git remote add upstream https://github.com/end-4/dots-hyprland, if it's missing")
    head = resolve(UPSTREAM)
    if not head:
        raise Refusal(f"there's no {UPSTREAM} here", f"{COMMAND} dev upstream --fetch (after git remote add upstream "
                      "https://github.com/end-4/dots-hyprland, if it's missing)")
    if args.mark_reviewed:
        return mark(args, out, head, plan)
    since = reviewed()
    if not since:
        raise Refusal(f"{REVIEWED.relative_to(ROOT)} doesn't name a reviewed commit",
                      f"{COMMAND} dev upstream --mark-reviewed COMMIT, with the last of end-4's you've reviewed")
    if not resolve(since):
        raise Refusal(f"the reviewed commit {since[:9]} isn't here", f"{COMMAND} dev upstream --fetch")
    if not is_ancestor(since, head):
        raise Refusal(f"the reviewed commit {since[:9]} isn't on {UPSTREAM} (was end-4's main rewritten?)",
                      f"{COMMAND} dev upstream --mark-reviewed COMMIT, with the last one of his you've reviewed")
    commits = new_commits(since)
    if not args.json:
        out.gap()
        for step in plan if args.dry_run else []:
            out.row("info", "primary", f"Would {step}", under=False)
        out.lines(f"end-4's commits since {since[:9]}, touching " + ", ".join(UPSTREAM_PATHS), "bold")
        for c in commits:
            files = ", ".join(c["files"][:3]) + (f" and {len(c['files']) - 3} more" if len(c["files"]) > 3 else "")
            out.row("dot", "border", f"{c['commit'][:9]} {c['date']} {c['subject']}", files)
        if commits:
            out.gap()
            out.row("info", "primary", f"Once one is reviewed: {COMMAND} dev upstream --mark-reviewed COMMIT",
                    under=False)
        else:
            out.row("pass", "success", "None: everything is reviewed")
        out.gap()
    return 0, {"ok": True, "dry_run": args.dry_run, "plan": plan, "reviewed": since, "upstream": head,
               "paths": UPSTREAM_PATHS, "commits": commits}


def mark(args, out, head, plan):
    commit = resolve(args.mark_reviewed)
    if not commit or not is_ancestor(commit, head):
        raise Refusal(f"{args.mark_reviewed} isn't a commit on {UPSTREAM}", f"{COMMAND} dev upstream lists them", code=2)
    since = reviewed()
    if since and since != commit and is_ancestor(commit, since):
        raise Refusal(f"{commit[:9]} comes before {since[:9]}, which is already reviewed", code=2)
    if since != commit:
        plan.append(f"record {commit[:9]} as reviewed in {REVIEWED.relative_to(ROOT)}")
        if not args.dry_run:
            temp = REVIEWED.with_name(f".{REVIEWED.name}.{os.getpid()}")
            temp.write_text(REVIEWED_TEXT.format(upstream=UPSTREAM, command=COMMAND, commit=commit))
            os.replace(temp, REVIEWED)
    if not args.json:
        out.gap()
        if since == commit:
            out.row("pass", "success", f"{commit[:9]} is already the reviewed commit", under=False)
        for step in plan:
            out.row("info" if args.dry_run else "pass", "primary" if args.dry_run else "success",
                    ("Would " if args.dry_run else "Done: ") + step, under=False)
        if since != commit and not args.dry_run:
            out.row("dot", "border", f"Commit {REVIEWED.relative_to(ROOT)} with the cherry-picks it covers", under=False)
        out.gap()
    return 0, {"ok": True, "dry_run": args.dry_run, "plan": plan, "reviewed": commit if not args.dry_run else since,
               "changed": since != commit and not args.dry_run}
