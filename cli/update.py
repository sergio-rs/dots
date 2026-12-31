"""update and uninstall. update brings this clone up to its branch on GitHub: it loads the new tree's shell offscreen
first, and only once it loads moves the clone and runs the new tree's install, which copies the files, installs what
changed and restarts the shell. A tree that doesn't load is refused, and the clone and the desktop stay as they are.
uninstall takes away what install put in your home and puts back the files of yours it replaced."""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass
from pathlib import Path

from cli import checks, choices, config as configs, dev, install, ui
from cli.checks import COMMAND, ROOT, run

# What a commit's files are, for the person: the first prefix that matches names it.
AREAS = (("dots/.config/quickshell/", "the shell"), ("dots/", "your desktop's files"),
         ("modules/", "what the modules install"), ("packages/arch/", "end-4's packages"),
         ("cli/", f"{COMMAND} itself"), ("bin/", f"{COMMAND} itself"))
OTHER = "the repo's other files (docs, tests)"


def git(*args, cwd=ROOT, timeout=10):
    r = dev.git(*args, cwd=cwd, timeout=timeout)
    if r.returncode:
        raise dev.Refusal(f"git {args[0]} failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


# update

@dataclass(frozen=True)
class Change:
    old: str
    new: str
    upstream: str  # as origin/main
    commits: list
    areas: dict  # area -> its files that change


def tracking():
    """The branch this clone follows, refused while it is in no state to move: detached, without an upstream, or
    with changes of yours to its files, which a fast-forward could clash with."""
    branch = dev.git("symbolic-ref", "--quiet", "--short", "HEAD").stdout.strip()
    if not branch:
        raise dev.Refusal(f"{dev.tilde(ROOT)} is on no branch (detached HEAD), so there is nothing to update it to",
                          f"git -C {dev.tilde(ROOT)} switch stable")
    r = dev.git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    if r.returncode:
        raise dev.Refusal(f"{branch} follows no branch on GitHub", f"git -C {dev.tilde(ROOT)} branch -u origin/{branch}")
    if git("status", "--porcelain", "--untracked-files=no", "--ignore-submodules=dirty"):
        raise dev.Refusal(f"{dev.tilde(ROOT)} has changes of yours to its files, and an update could clash with them",
                          f"git -C {dev.tilde(ROOT)} stash them (or commit them), then {COMMAND} update again")
    return branch, r.stdout.strip()


def area(path):
    return next((name for prefix, name in AREAS if path.startswith(prefix)), OTHER)


def fetch(upstream, quiet):
    remote = upstream.partition("/")[0]
    if not quiet:
        print(f"Asking {remote} for new commits…", file=sys.stderr)
    r = dev.git("fetch", "--quiet", remote, timeout=120)
    if r.returncode:
        raise dev.Refusal(f"git couldn't reach {remote}: {r.stderr.strip()}", "check the connection, then try again")


def pending(upstream):
    """What the update brings, or None when the clone is up to date."""
    old, new = git("rev-parse", "HEAD"), git("rev-parse", f"{upstream}^{{commit}}")
    if old == new or dev.is_ancestor(new, old):
        return None
    if not dev.is_ancestor(old, new):
        raise dev.Refusal(f"this clone has commits {upstream} doesn't, so it can't move to it without losing them",
                          f"git -C {dev.tilde(ROOT)} log {upstream}..HEAD lists them")
    log = git("log", "--reverse", "--format=%H%x1f%s", f"{old}..{new}")
    commits = [dict(zip(("commit", "subject"), line.split("\x1f", 1))) for line in log.splitlines()]
    areas = {}
    for path in git("diff", "--name-only", "--no-renames", old, new).splitlines():
        areas.setdefault(area(path), []).append(path)
    return Change(old, new, upstream, commits, areas)


def extract(repo, commit, path, dest):
    """PATH as COMMIT has it, from REPO, into DEST, with each submodule in it at the commit COMMIT names. A
    submodule's commit that isn't here yet is fetched into the submodule, which changes none of its files."""
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", commit, path], capture_output=True)
    if data.returncode:
        raise dev.Refusal(f"git can't read {path} at {commit[:9]}: {data.stderr.decode(errors='replace').strip()}")
    with tarfile.open(fileobj=io.BytesIO(data.stdout)) as tar:
        tar.extractall(dest, filter="data")
    for line in git("ls-tree", "-r", "-z", commit, "--", path, cwd=repo).split("\0"):
        mode, _, rest = line.partition(" ")
        if mode != "160000":
            continue
        sha, sub = rest.split(" ", 1)[1].split("\t", 1)
        where = Path(repo) / sub
        if not (where / ".git").exists():
            raise dev.Refusal(f"{dev.tilde(where)} (a submodule) isn't set up",
                              f"git -C {dev.tilde(repo)} submodule update --init --recursive")
        if dev.git("cat-file", "-e", f"{sha}^{{commit}}", cwd=where).returncode:
            dev.git("fetch", "--quiet", "origin", sha, cwd=where, timeout=120)
        target = Path(dest) / sub
        shutil.rmtree(target, ignore_errors=True)
        with tempfile.TemporaryDirectory() as inner:
            extract(where, sha, ".", inner)
            shutil.copytree(inner, target)


def show_change(out, change):
    out.lines(f"{len(change.commits)} new commit{'s' * (len(change.commits) != 1)} on {change.upstream}", "bold")
    for c in change.commits[-10:]:
        out.row("dot", "border", f"{c['commit'][:9]} {c['subject']}")
    if len(change.commits) > 10:
        out.row("dot", "border", f"and {len(change.commits) - 10} before them")
    out.gap()
    out.lines("What changes", "bold")
    for name, files in change.areas.items():
        out.row("dot", "border", f"{name.capitalize()}: {install.counted(len(files), 'file')}",
                ", ".join(files[:3]) + (f" and {len(files) - 3} more" if len(files) > 3 else ""))


def install_from(tree, args, *extra, capture=False):
    """TREE's own bin/dots install, so a change to install comes with the update: its output as it goes, or, with
    --json or CAPTURE, its one object."""
    flags = [f for f, on in (("--yes", args.yes), ("--verbose", args.verbose), ("--no-color", args.no_color)) if on]
    json_out = args.json or capture
    cmd = [sys.executable, str(tree / "bin/dots"), *(["--json"] if json_out else []), "install", *extra, *flags]
    r = subprocess.run(cmd, stdout=subprocess.PIPE if json_out else None)
    if not json_out:
        return r.returncode, None
    try:
        return r.returncode, json.loads(r.stdout)
    except json.JSONDecodeError:
        return 1, None


def to_install(report):
    """The packages steps a dry run of the new tree's install found still to do."""
    return [f"{s['label']}: {s['text']}" for s in (report or {}).get("steps", []) if s["state"] == "todo"]


def runs_from_here(change):
    """Whether the running shell reads this clone's own files, as `dev live` points it, and CHANGE is in them. Then
    install finds nothing to copy, and so nothing to restart for, and the shell has only hot-reloaded: that misses a
    new enum or singleton, which on the lock screen could keep a right password from opening it."""
    shell = str((ROOT / dev.SHELL_IN_CHECKOUT).resolve())
    return (bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")) and dev.live()["target"] == shell
            and any(f.startswith(f"{dev.SHELL_IN_CHECKOUT}/") for files in change.areas.values() for f in files))


def restart_here(args, out):
    """The restart for runs_from_here, and what is left to do if it didn't work: the update carries on either way."""
    try:
        dev.refuse_if_locked()
        restart = dev.restart_shell()
    except dev.Refusal as e:
        restart = {"failure": e.message}
        if not args.json:
            out.row("warning", "warning", f"The shell didn't restart: {e.message}", e.fix, under=False)
    else:
        if not args.json:
            dev.report_restart(out, restart, "it runs from this checkout")
    return restart


def cmd_update(args, out):
    branch, upstream = tracking()
    fetch(upstream, args.json)
    change = pending(upstream)
    head = {"ok": True, "dry_run": args.dry_run, "check": args.check, "branch": branch, "upstream": upstream}
    if change is None:
        if not args.json:
            out.gap()
            out.row("pass", "success", f"Up to date with {upstream}", under=False)
            out.gap()
        return 0, {**head, "update": False, "changed": False, "next": []}
    found = dict(head, update=True, changed=False, **{"from": change.old, "to": change.new},
                 commits=change.commits, changes=change.areas)
    with tempfile.TemporaryDirectory(prefix="dots-update-") as temp:
        # The new version, read from git: the clone itself moves only once it has loaded.
        tree = Path(temp)
        extract(ROOT, change.new, ".", tree)
        return apply(args, out, change, found, tree)


def apply(args, out, change, found, tree):
    plan = [f"install the packages {change.new[:9]} adds (its {COMMAND} install --packages-only), "
            "and remove those of an opt-in module that is off",
            f"load its shell offscreen ({COMMAND} doctor --shell), and stop there if it fails",
            f"move {dev.tilde(ROOT)} to {change.new[:9]}, with its submodules",
            *["restart the shell, which runs from this checkout"] * runs_from_here(change),
            f"run its {COMMAND} install: copy the files that changed and restart the shell"]
    if args.check or args.dry_run:
        _, report = install_from(tree, args, "--dry-run", "--packages-only", capture=True)
        packages = to_install(report)
        if not args.json:
            out.gap()
            show_change(out, change)
            for line in packages:
                out.row("dot", "border", f"Packages: {line}")
            out.gap()
            for step in plan if args.dry_run else []:
                out.row("info", "primary", f"Would {step}", under=False)
            out.row("dot", "border", f"Next: {COMMAND} update", under=False)
            out.gap()
        return 0, {**found, "plan": plan, "packages": packages, "next": [f"{COMMAND} update"]}
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        dev.refuse_if_locked()  # the shell reloads as the clone or its files move, and a reload under the lock ends it
    if not args.json:
        out.gap()
        show_change(out, change)
        out.gap()
    code, packages = install_from(tree, args, "--packages-only")
    found["packages"] = packages
    if code:
        nxt = (packages or {}).get("next") or [f"fix what stopped it, then {COMMAND} update again"]
        if not args.json:
            out.row("error", "destructive", f"Stopped: {change.new[:9]}'s packages didn't install, so "
                    f"{dev.tilde(ROOT)} stays on {change.old[:9]}", under=False)
            out.row("dot", "border", "Next: " + "; ".join(nxt), under=False)
            out.gap()
        return 1, {**found, "ok": False, "next": nxt}
    shell = tree / checks.SHELL.relative_to(ROOT)
    progress = None if args.json else ui.Term(ui.detect(os.environ, sys.stderr.isatty(), no_color=args.no_color),
                                              sys.stderr)
    if progress:
        with progress.step(f"Loading {change.new[:9]}'s shell offscreen") as step:
            check = checks.check_shell(shell)
            step.failed = "it doesn't load" if check["level"] == "error" else ""
    else:
        check = checks.check_shell(shell)
    if check["level"] == "error":
        nxt = [f"wait for a fix on {change.upstream}, then {COMMAND} update again"]
        if not args.json:
            out.row("error", "destructive", f"Refused: {check['message']}", under=False)
            out.row("dot", "border", f"{dev.tilde(ROOT)} stays on {change.old[:9]}, and so do your desktop's files "
                    "and the running shell (the packages the new version adds stay installed)", under=False)
            out.row("dot", "border", "Next: " + "; ".join(nxt), under=False)
            out.gap()
        return 1, {**found, "ok": False, "refused": True, "problems": [check], "next": nxt}
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        dev.refuse_if_locked()  # again: the packages and the load can take minutes
    git("merge", "--ff-only", "--quiet", change.new)
    r = dev.git("submodule", "update", "--init", "--recursive", timeout=300)
    if r.returncode:
        git("reset", "--keep", "--quiet", change.old)
        dev.git("submodule", "update", "--init", "--recursive", timeout=300)
        raise dev.Refusal(f"git couldn't bring the new commit's submodules: {r.stderr.strip()}, so {dev.tilde(ROOT)} "
                          f"is back on {change.old[:9]}", "check the connection, then try again")
    if not args.json:
        out.row("pass", "success", f"Moved {dev.tilde(ROOT)} to {change.new[:9]}; installing", under=False)
    if runs_from_here(change):  # before install, which can take a while
        found["restart"] = restart_here(args, out)
    # The new version loaded offscreen, so this install is the update's end: doctor's errors (an address that is
    # down) don't stop it halfway, with the checkout already moved.
    code, report = install_from(ROOT, args, "--force")
    nxt = [f"{COMMAND} install again: it picks up where it stopped"] if code else [f"{COMMAND} doctor"]
    if report and report.get("next"):
        nxt = report["next"]
    if found.get("restart", {}).get("failure"):
        nxt = [f"{COMMAND} restart", *nxt]
    return (1 if code else 0), {**found, "ok": not code, "changed": True, "install": report,
                                "manual": (report or {}).get("manual", []), "next": nxt}


# uninstall

@dataclass(frozen=True)
class Action:
    kind: str  # remove, save (a file install wrote that you have changed since: it goes to the backups), restore, keep (a file of yours install would put back is in the way), linked, outside
    # (a listed path in none of the folders install writes, so not dots') or packages
    path: str
    source: str = ""  # restore: the backup it comes from


KEPT = ("keep", "linked", "outside")


def removable(path):
    return path.is_symlink() or path.exists()


def link_above(path, home):
    """The link among PATH's folders below HOME, if one is: what is past it is the link's (a checkout the shell is
    pointed at), not install's, as install leaves a link alone."""
    return next((p for p in reversed(path.parents) if p.is_relative_to(home) and p != home and p.is_symlink()), None)


def roots():
    """Where install writes: your home, and XDG's folders where they are set elsewhere."""
    return [install.home(), install.xdg("XDG_CONFIG_HOME", ".config"), install.xdg("XDG_DATA_HOME", ".local/share"),
            install.xdg("XDG_STATE_HOME", ".local/state")]


def under(path):
    return next((r for r in roots() if path.is_relative_to(r)), None)


def sources():
    """PATH -> the file in this clone that install copies there, or None: for a file listed without a hash (an
    older install, or end-4's)."""
    entries = [(install.place(f["path"]), ROOT / "dots" / f["path"]) for m in checks.load_modules() for f in m.files]

    def source(path):
        return next((src / path.relative_to(dest) for dest, src in entries if path.is_relative_to(dest)), None)

    return source


def edited(path, hashes, source):
    """Whether PATH no longer holds what install wrote. Without its hash, what this clone would copy there tells; a
    file that matches neither counts as changed, so it is saved rather than lost. A folder (the shell's venv) is the
    tool's that made it."""
    if path.is_dir() and not path.is_symlink():
        return False
    if str(path) in hashes:
        return install.fingerprint(path) != hashes[str(path)]
    src = source(path)
    return not (src is not None and (src.is_symlink() or src.exists()) and install.same(src, path))


def uninstall_plan(packages):
    listed = [Path(p) for p in install.lines(install.listfile())]
    hashes, source = install.read_hashes(), sources()
    plan, links = [], {}
    for p in listed:
        root = under(p)
        link = link_above(p, root) if root else None
        if link:
            links.setdefault(str(link), Action("linked", str(link), os.readlink(link)))
        elif root and removable(p):
            plan.append(Action("save" if edited(p, hashes, source) else "remove", str(p)))
        elif not root and removable(p):
            plan.append(Action("outside", str(p)))
    plan += links.values()
    going = {a.path for a in plan}
    for path, backup in install.read_originals().items():
        root = under(Path(path))
        if not root or not removable(Path(backup)) or link_above(Path(path), root):
            continue
        blocked = removable(Path(path)) and path not in going
        plan.append(Action("keep" if blocked else "restore", path, backup))
    permissions = [n for m in checks.load_modules() if m.opt_in for n in m.pkgbuilds]  # They go with the desktop
    plan += [Action("packages", n) for n in checks.leftover(permissions)]
    names = [n for n in install.lines(install.packages_file()) if n not in permissions] if packages else []
    if names := checks.leftover(names):
        plan.append(Action("packages", " ".join(names)))
    return plan


def describe(action):
    path = dev.tilde(action.path)
    return {"remove": f"remove {path}", "save": f"move {path}, which you have changed, to the backups", "restore": f"put back your {path} (from {dev.tilde(action.source)})",
            "keep": f"leave {path} as it is: yours from before install is in {dev.tilde(action.source)}, and "
                    "something else is there now",
            "linked": f"leave what is in {path} as it is: it's a link to {action.source}, and what's there isn't "
                      "install's",
            "outside": f"leave {path} as it is: install writes only in your home and XDG's folders",
            "packages": f"remove {action.path} (pacman -R)" if " " not in action.path else
                        f"remove the {install.counted(len(action.path.split()), 'package')} install added (pacman -R)"}[action.kind]


def prune(folder, stop):
    """FOLDER and the folders above it up to STOP, while each is empty."""
    while folder != stop and folder.is_relative_to(stop) and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


def act(ctx, action):
    path = Path(action.path)
    if action.kind == "save":
        ctx.saved.append(str(ctx.back_up(path)))
        prune(path.parent, under(path))
    elif action.kind == "remove":
        if path.is_dir() and not path.is_symlink():
            install.remove(path)
        else:
            path.unlink()
        prune(path.parent, under(path))
    elif action.kind == "restore":
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(action.source, path)
        prune(Path(action.source).parent, install.state())
    elif action.kind == "packages":
        ctx.sh([*ctx.sudo(), "pacman", "-R", "--noconfirm", *action.path.split()])


def forget(packages, plan):
    """The records of what install did, once it is undone: the packages' only with --packages, so a later
    uninstall --packages still knows them; the backups' only once none of yours is left in them; and the list only
    once nothing it names is left out."""
    kinds = {a.kind for a in plan}
    for path in (*([] if "outside" in kinds else [install.listfile(), install.hashes_file()]),
                 *([] if "keep" in kinds else [install.originals_file()]),
                 *([install.packages_file()] if packages else ())):
        path.unlink(missing_ok=True)
    for folder in (install.state() / "backups", install.state()):
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def confirm(args, plan):
    term = choices.prompt_term(args)
    if not term.s.interactive:
        raise dev.Refusal("uninstall asks before it removes anything, and there's no one here to answer",
                          f"{COMMAND} uninstall -y, once {COMMAND} --dry-run uninstall shows what it would do")
    options = [("yes", "", "Uninstall", f"{install.counted(len(plan), 'step')}, as listed"),
               ("no", "", "Not now", "change nothing")]
    if ui.choose(term, "Uninstall dots from your home?", options, start="no") != "yes":
        raise KeyboardInterrupt


def cmd_uninstall(args, out):
    plan = uninstall_plan(args.packages)
    left = lambda: sorted(str(p) for p in (install.state() / "backups").rglob("*") if p.is_file() or p.is_symlink()) \
        if (install.state() / "backups").is_dir() else []
    if not args.json:
        out.gap()
        out.lines("Uninstall", "bold")
        would = "Would " if args.dry_run or not args.yes else ""
        folders = {}
        for a in plan:
            if a.kind in ("remove", "save") and not args.verbose:
                root = under(Path(a.path))
                folders.setdefault((a.kind, root.joinpath(*Path(a.path).relative_to(root).parts[:2])), []).append(a)
                continue
            kept = a.kind in KEPT
            text = describe(a) if kept or not would else would + describe(a)
            out.row("warning" if kept else "info", "warning" if kept else "primary", text[0].upper() + text[1:],
                    a.path if a.kind == "packages" and args.verbose else "")
        for (kind, folder), group in folders.items():
            n = install.counted(len(group), "file")
            what = describe(group[0]) if len(group) == 1 else f"remove {n} in {dev.tilde(folder)}" \
                if kind == "remove" else f"move {n} in {dev.tilde(folder)}, which you have changed, to the backups"
            out.row("info", "primary", (would + what) if would else what[0].upper() + what[1:])
        if not plan:
            out.row("pass", "success", "Nothing to do: nothing install put here is left")
        out.gap()
    steps = [{"action": a.kind, "path": a.path, **({"from": a.source} if a.source else {}), "text": describe(a)}
             for a in plan]
    result = {"ok": True, "dry_run": args.dry_run, "steps": steps, "changed": False, "next": [], "manual": []}
    todo = [a for a in plan if a.kind not in KEPT]
    if args.dry_run or not todo:
        if todo:
            result["next"] = [f"{COMMAND} uninstall" + " --packages" * args.packages]
        if not args.dry_run:
            forget(args.packages, plan)
        return 0, result
    if not args.yes:
        confirm(args, todo)
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        dev.refuse_if_locked()  # the shell reloads as its files go, and a reload under the lock ends it
    tty = lambda stream: getattr(stream, "isatty", lambda: False)()
    ctx = install.Context(tty(sys.stdin) and tty(sys.stderr) and not args.json and not args.yes and "CI" not in
                          os.environ, None if args.json else ui.Term(ui.detect(os.environ, tty(sys.stderr),
                                                                               no_color=args.no_color), sys.stderr))
    ctx.saved = []
    failed = None
    for a, step in zip(plan, steps):
        if a not in todo:
            continue
        try:
            ctx.current = describe(a)
            act(ctx, a)
            step["state"] = "changed"
        except (install.Failed, OSError) as e:
            failed = getattr(e, "message", str(e))
            step.update(state="failed", error=failed)
            break
    ctx.close()
    if not failed:
        forget(args.packages, plan)
    result.update(ok=not failed, changed=True)
    result["saved"] = ctx.saved
    result["manual"] = ["log out and back in: the desktop's own files are gone or yours again"] + \
        ([f"what you had changed since install ({install.counted(len(ctx.saved), 'file')}) is in "
          f"{dev.tilde(ctx.backup)}, under its path from your home"] if ctx.saved else []) + \
        ([f"what is left in {dev.tilde(install.state() / 'backups')} is dots' own files from earlier installs; "
          "delete it once you don't need them"] if left() else []) + \
        [f"what install set up beyond your files stays: the groups it added you to, its services, its settings"
         + ("" if args.packages else f", and its packages ({COMMAND} uninstall --packages removes those)")]
    result["next"] = [f"fix what stopped it, then {COMMAND} uninstall again"] if failed else []
    if not args.json:
        out.row("error" if failed else "pass", "destructive" if failed else "success",
                f"Stopped: {failed}" if failed else "Uninstalled", under=False)
        for line in result["manual"]:
            out.row("warning", "warning", f"By hand: {line}", under=False)
        out.gap()
    return 1 if failed else 0, result
