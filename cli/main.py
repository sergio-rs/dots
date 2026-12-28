"""dots: install the fork of end-4's dots on Arch, every choice yours. It chooses the modules and answers what they
ask, installs them, lists them, checks the machine, and has the maintainers' commands for trying a checkout in the
running shell."""
import argparse
import json
import os
import sys

from cli import checks, choices, config, demo, dev, install, ui, update
from cli.checks import COMMAND, ROOT

EXAMPLES = f"""examples:
  {COMMAND}                  what is on, and what needs a look
  {COMMAND} modules          what there is, and what each module needs
  {COMMAND} init             choose the modules and answer what they ask
  {COMMAND} install          install what they need, copy their files, restart the shell
  {COMMAND} --dry-run install  what install would do, changing nothing
  {COMMAND} install --force  install even while doctor finds an error install can't put right
  {COMMAND} update --check   whether there's a new version, and what it changes
  {COMMAND} update           load the new version offscreen, then install it (refused if it doesn't load)
  {COMMAND} --dry-run uninstall  what uninstall would remove and put back
  {COMMAND} doctor           check this machine (fast, changes nothing)
  {COMMAND} doctor --shell   also load the shell's QML offscreen
  {COMMAND} --json doctor    the same as one JSON object
  {COMMAND} dev live         which checkout the running shell loads
  {COMMAND} dev live .       try this worktree in the running shell (dev live main points it back)
  {COMMAND} restart          restart the shell from Hyprland
  {COMMAND} dev upstream     end-4's new commits since the last one reviewed
"""
CHECK_MARKS = {"error": ("error", "destructive"), "warn": ("warning", "warning"), "info": ("info", "primary"),
               "ok": ("pass", "success")}  # in the order shown


class UsageError(Exception):
    """Bad input from the caller: exit code 2."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"{message} ({COMMAND} {self.prog.partition(' ')[2]} -h for help)".replace("  -h", " -h"))


def version():
    r = checks.run(["git", "-C", str(ROOT), "describe", "--tags", "--always"])
    return r.stdout.strip() if r and r.returncode == 0 else "unknown"


def heading(module, s):
    return (f"{module.icon} " if s.unicode and module.icon else "") + module.title


# What a module needs, by the kind of check that looks for it: the key in modules' JSON and the check's argument.
NEEDS = {"package": ("packages", "names"), "font": ("fonts", "family"), "submodule": ("submodules", "path"),
         "bus-name": ("services", "name")}


def needs(module):
    found = {key: [] for key, _ in NEEDS.values()}
    for check in (c for c in module.checks if c.kind in NEEDS):
        key, arg = NEEDS[check.kind]
        value = check.args[arg]
        found[key] += value if isinstance(value, list) else [value]
    return found


def cmd_modules(args, out):
    modules, presets = checks.load_modules(), choices.load_presets()
    if not args.json:
        s = out.s
        for module in modules:
            out.gap()
            state = "always on" if module.always else "on" if module.on else "off"
            out.lines(heading(module, s) + s.paint(f"  {module.name} {s.g('dot')} {state}", "muted-foreground"), "bold")
            out.row("on" if module.on else "off", "success" if module.on else "border", module.tagline)
            for key, values in needs(module).items():
                if values:
                    out.row("dot", "border", f"{key.capitalize()}: " + ", ".join(values))
            if module.asks:
                out.row("dot", "border", "Asks: " + ", ".join(a.label + (" (optional)" if a.optional else "")
                                                             for a in module.asks))
        out.gap()
        out.lines("Presets, for init --preset", "bold")
        for p in presets:
            title = (f"{p['icon']} " if s.unicode and p.get("icon") else "") + p["title"]
            out.row("dot", "border", f"{p['name']}: {title}" + (" (recommended)" if p.get("recommended") else ""),
                    p["tagline"])
        out.gap()
    return 0, {"ok": True, "modules": [
        {"name": m.name, "title": m.title, "tagline": m.tagline, "group": m.group, "on": m.on, "always": m.always,
         "requires": list(m.requires), "needs": needs(m), "questions": [choices.open_question(a) | {"optional": a.optional} for a in m.asks]} for m in modules],
        "presets": [{"name": p["name"], "icon": p.get("icon", ""), "title": p["title"], "tagline": p["tagline"],
                     "recommended": bool(p.get("recommended")), "modules": p["modules"]} for p in presets]}


def show_findings(out, modules, found):
    s, by_name = out.s, {m.name: m for m in modules}
    for name in dict.fromkeys(f["module"] for f in found):
        out.gap()
        out.lines(heading(by_name[name], s), "bold")
        for f in sorted((f for f in found if f["module"] == name), key=lambda f: list(CHECK_MARKS).index(f["level"])):
            out.row(*CHECK_MARKS[f["level"]], f["message"], f["fix"] if f["level"] != "ok" else "")


def cmd_overview(args, out):
    """What is on and what needs a look; before init, where to start."""
    settings = config.Config()
    if not settings.exists["fork"]:
        nxt = [f"{COMMAND} init chooses what you want and asks what only you know",
               f"{COMMAND} install then installs it"]
        if not args.json:
            out.gap()
            out.lines(f"dots {version()}: nothing chosen yet", "bold")
            for line in nxt:
                out.row("dot", "border", line)
            out.gap()
            out.row("dot", "border", f"{COMMAND} -h lists every command", under=False)
            out.gap()
        return 0, {"ok": True, "version": version(), "set_up": False, "modules": [], "attention": [], "next": nxt}
    modules = checks.load_modules(config=settings)
    attention = [f for f in checks.check_modules(modules, settings) if f["level"] in ("error", "warn")]
    on = [m for m in modules if m.on]
    errors = [f for f in attention if f["level"] == "error"]
    nxt = [f"fix the lines marked with it, then {COMMAND} doctor again"] if errors else [f"{COMMAND} update --check"]
    if not args.json:
        out.gap()
        out.lines(f"dots {version()}: {len(on)} of {len(modules)} modules on", "bold")
        out.row("on", "success", ", ".join(m.title for m in on))
        show_findings(out, modules, attention)
        out.gap()
        if errors:
            out.row("error", "destructive", f"Fix the lines marked with it, then {COMMAND} doctor again", under=False)
        elif attention:
            out.row("warning", "warning", f"{len(attention)} warning{'s' * (len(attention) > 1)} worth a look",
                    under=False)
        else:
            out.row("pass", "success", "Everything looks good", under=False)
        out.row("dot", "border", f"{COMMAND} -h lists every command", under=False)
        out.gap()
    return 0, {"ok": True, "version": version(), "set_up": True,
               "modules": [{"name": m.name, "title": m.title, "icon": m.icon, "on": m.on} for m in modules],
               "attention": attention, "next": nxt}


def cmd_doctor(args, out):
    modules = checks.load_modules()
    found = checks.check_modules(modules)
    if args.shell:
        if not args.json:
            print("Loading the shell offscreen…", file=sys.stderr)  # Progress, so not on stdout
        found.append(checks.check_shell())
    problems = [f for f in found if f["level"] != "ok"]
    failed = any(p["level"] == "error" for p in problems)
    if not args.json:
        show_findings(out, modules, found)
        out.gap()
        warned = sum(p["level"] == "warn" for p in problems)
        if failed:
            out.row("error", "destructive", f"Fix the lines marked with it, then run {COMMAND} doctor again", under=False)
        elif warned:
            out.row("warning", "warning", f"{warned} warning{'s' * (warned > 1)} worth a look", under=False)
        else:
            out.row("pass", "success", "Everything looks good", under=False)
        out.gap()
    return 1 if failed else 0, {"ok": not failed, "problems": problems,
                                "passed": [f for f in found if f["level"] == "ok"]}


def parser():
    # No abbreviations: --js would be --json to argparse, but not to the usage error's check for --json.
    p = Parser(prog="dots", description=__doc__, epilog=EXAMPLES, formatter_class=argparse.RawDescriptionHelpFormatter,
               allow_abbrev=False)

    def flags(parser, default):
        # Global flags work before or after the command (doctor --json). After it, an absent flag is suppressed so
        # it doesn't undo one given before.
        for names, text in ((["--json"], "print one JSON object on stdout; progress goes to stderr"),
                            (["--dry-run"], "show what would change, change nothing"),
                            (["--yes", "-y"], "never ask"),
                            (["--verbose", "-v"], "say more"),
                            (["--no-color"], "no colors (also NO_COLOR=1)")):
            parser.add_argument(*names, action="store_true", default=default, help=text)

    flags(p, False)
    p.add_argument("--version", action="store_true", help="print the version this checkout is on")
    common = Parser(add_help=False, allow_abbrev=False)
    flags(common, argparse.SUPPRESS)
    sub = p.add_subparsers(dest="command", metavar="command")
    sub.add_parser("modules", help="list the modules, which are on and what each needs", parents=[common], allow_abbrev=False) \
        .set_defaults(fn=cmd_modules)
    s = sub.add_parser("doctor", help="check this machine for the modules that are on; exit 1 if anything is missing",
                       parents=[common], allow_abbrev=False)
    s.add_argument("--shell", action="store_true", help="also compile the shell's QML in an offscreen Quickshell (slower)")
    s.set_defaults(fn=cmd_doctor)
    choices.register(sub, common)
    s = sub.add_parser("install", help="install the modules that are on: packages, their files in your home, the "
                       "setup steps, dots on your PATH, and a restart of the shell; a second run does only what's left",
                       parents=[common], allow_abbrev=False)
    s.add_argument("--packages-only", action="store_true", help="only the packages, nothing in your home and no "
                   "restart (update runs it before it loads the new version)")
    s.add_argument("--force", action="store_true", help="install even while doctor finds an error install can't "
                   "put right itself (an answer not set yet, an address that doesn't answer)")
    s.set_defaults(fn=install.cmd_install)
    s = sub.add_parser("update", help="bring this clone up to its branch: the new version's shell is loaded offscreen "
                       "first, and only if it loads are its files copied, its packages installed and the shell "
                       "restarted", parents=[common], allow_abbrev=False)
    s.add_argument("--check", action="store_true", help="say whether there's a new version and what it changes; "
                   "change nothing")
    s.set_defaults(fn=update.cmd_update)
    s = sub.add_parser("uninstall", help="remove what install put in your home and put back the files of yours it "
                       "replaced; asks first, unless -y", parents=[common], allow_abbrev=False)
    s.add_argument("--packages", action="store_true", help="also remove the packages install added (never ones you "
                   "had before)")
    s.set_defaults(fn=update.cmd_uninstall)
    demo.register(sub, common)
    sub.add_parser("restart", help="restart the shell from Hyprland, so it gets the session's environment; refused "
                   "while the screen is locked", parents=[common], allow_abbrev=False).set_defaults(fn=dev.cmd_restart)
    d = sub.add_parser("dev", help="for maintainers: try a checkout in the running shell, review end-4's commits",
                       parents=[common], allow_abbrev=False)
    dsub = d.add_subparsers(dest="dev", metavar="command", required=True)
    s = dsub.add_parser("live", help="say which checkout the running shell loads, or point it at another and restart",
                        parents=[common], allow_abbrev=False)
    s.add_argument("target", nargs="?", metavar="worktree|main", help="a path in one of this repo's worktrees, or "
                   "main for the main checkout; none says what is live")
    s.set_defaults(fn=dev.cmd_live)
    s = dsub.add_parser("upstream", help="end-4's commits on upstream/main touching the shell, Hyprland or the Arch "
                        "packages since the last one reviewed (cli/upstream.toml)", parents=[common], allow_abbrev=False)
    s.add_argument("--fetch", action="store_true", help="fetch end-4's main first (it only reads otherwise)")
    s.add_argument("--mark-reviewed", metavar="COMMIT", help="record COMMIT, and every one before it, as reviewed")
    s.set_defaults(fn=dev.cmd_upstream)
    return p


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        args = parser().parse_args(argv)
    except UsageError as e:
        if "--json" in argv:
            print(json.dumps({"ok": False, "error": str(e)}))
        else:
            print(f"dots: {e}", file=sys.stderr)
        return 2
    tty = lambda stream: getattr(stream, "isatty", lambda: False)()
    term = ui.Term(ui.detect(os.environ, tty(sys.stderr), tty(sys.stdin), args.no_color, args.json, not args.yes),
                   sys.stderr)
    out = ui.Term(ui.detect(os.environ, tty(sys.stdout), no_color=args.no_color, plain=args.json), sys.stdout)

    def fail(message, code):
        if args.json:
            print(json.dumps({"ok": False, "error": message}))
        else:
            term.mark("fail", "destructive", f"dots: {message}")
        return code

    if args.version:
        print(json.dumps({"ok": True, "version": version()}) if args.json else f"dots {version()}")
        return 0
    if not args.command:
        args.command, args.fn = "", cmd_overview
    if os.geteuid() == 0:
        again = f"{COMMAND} {args.command}".strip()
        return fail(f"run it as your normal user, without sudo: {again}. The desktop's files are "
                    "your user's, and it asks for sudo itself where it needs it.", 2)
    try:
        code, result = args.fn(args, out)
    except dev.Refusal as e:
        if args.json:
            print(json.dumps({"ok": False, "error": e.message, "fix": e.fix}))
        else:
            term.mark("fail", "destructive", f"dots: {e.message}")
            if e.fix:
                term.sub(e.fix)
        return e.code
    except KeyboardInterrupt:
        return fail("cancelled", 130)
    except checks.ManifestError as e:
        return fail(f"a module's manifest is broken: {e}", 1)
    except config.ConfigError as e:
        return fail(str(e), 1)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    return code
