"""The choices: which modules are on (init, enable, disable) and each one's answers (init, config). Nothing here
installs anything; it writes the shell's two config files and the keyring, and only what isn't set yet."""
import getpass
import os
import re
import sys
import tomllib

from cli import checks, config as configs, install, ui
from cli.dev import Refusal
from cli.checks import COMMAND, MODULES


def load_presets(folder=MODULES):
    return tomllib.loads((folder / "presets.toml").read_text())["preset"]


def recommended(presets):
    return next(p for p in presets if p.get("recommended"))


def with_requirements(names, by_name):
    return ui.closure(names, lambda n: by_name[n].requires)


def needing(names, modules):
    """NAMES and every module that requires one of them, through any number of steps."""
    return ui.closure(names, lambda n: [m.name for m in modules if n in m.requires])


def selection(items, modules, presets):
    """Module and preset names ("all" for every one but the opt-in ones) as the set of modules they turn on,
    requirements included.
    LookupError names one that is neither."""
    by_name, by_preset = {m.name: m for m in modules}, {p["name"]: p for p in presets}
    chosen = set()
    for item in items:
        if item == "all":
            chosen |= {m.name for m in modules if not m.always and not m.opt_in}
        elif item in by_preset:
            chosen |= selection(by_preset[item]["modules"], modules, presets)
        elif item in by_name:
            chosen.add(item)
        else:
            raise LookupError(item)
    return with_requirements(chosen, by_name) - {m.name for m in modules if m.always}


def prompt_term(args):
    """Where questions go: stderr, asking only on a terminal (stdin and stderr), without --json, -y or CI."""
    tty = lambda stream: getattr(stream, "isatty", lambda: False)()
    return ui.Term(ui.detect(os.environ, tty(sys.stderr), tty(sys.stdin), args.no_color, args.json, not args.yes),
                   sys.stderr)


def usage(args, message):
    if not args.json:
        print(f"dots: {message}", file=sys.stderr)
    return 2, {"ok": False, "error": message}


def open_question(ask):
    return {"key": ask.key, "module": ask.module, "label": ask.label, "help": ask.help, "example": ask.example,
            "secret": ask.to.secret, "fix": ask.fix}


def parse_answer(ask, text):
    """The value to save for TEXT, or the reason it isn't one."""
    text = text.strip()
    if ask.list:
        value = [part.strip() for part in text.split(",") if part.strip()]
        bad = [part for part in value if ask.pattern and not re.search(ask.pattern, part)]
    else:
        value, bad = text, [text] if text and ask.pattern and not re.search(ask.pattern, text) else []
    if bad:
        return None, f"{ask.label}: that doesn't look right" + (f" (it looks like {ask.example})" if ask.example else "")
    if ask.to.secret and not value:
        return None, f"{ask.label}: empty, so nothing was saved"
    return value, ""


def turn(config, module, on, dry_run):
    """MODULE's on-key to ON."""
    if config.get(module.on_key) != on:
        config.put(module.on_key, on, dry_run)


def choose_modules(term, modules, presets):
    """A preset, and for "Pick my own" (or → on a preset) the checklist."""
    choosable = [m for m in modules if not m.always]
    by_name = {m.name: m for m in modules}
    titles = lambda names: ", ".join(by_name[n].title for n in sorted(names, key=[m.name for m in modules].index))
    choices = [(p["name"], p.get("icon", ""), p["title"] + (" (recommended)" if p.get("recommended") else ""),
                p["tagline"], "Includes: " + (titles(selection([p["name"]], modules, presets)) or "what you tick"))
               for p in presets]
    start = recommended(presets)["name"]
    while True:
        name, change = ui.choose(term, "How do you want to start?", choices, change="change what's in it", start=start)
        if name != "custom" and not change:
            return selection([name], modules, presets)
        heads, seen = {}, set()
        for m in choosable:
            if m.group not in seen:
                seen.add(m.group)
                heads[m.name] = m.group
        picked = ui.multiselect(term, "What do you want?" if name == "custom" else "Tick or untick",
                                [(m.name, m.icon, m.title, m.tagline, m.summary) for m in choosable],
                                sorted(selection([name], modules, presets)), needs={m.name: list(m.requires) for m in choosable},
                                back=True, heads=heads)
        if picked is not None:
            return set(picked)
        start = name


def ask(term, question):
    """One question on the terminal; the parsed answer, or None for later."""
    while True:
        text = ui.ask_text(term, question.label, question.help, question.example, secret=question.to.secret, gap=True)
        if not text:
            return None
        value, problem = parse_answer(question, text)
        if not problem:
            return value
        term.mark("warn", "warning", problem)


def cmd_init(args, out):
    modules = checks.load_modules()
    config, presets = configs.Config(), load_presets()
    term = prompt_term(args)
    interactive = term.s.interactive and not args.dry_run
    choosable = [m for m in modules if not m.always]
    # end-4's config.json has a weather switch of its own, so only the fork's file says whether choices were made
    fresh = all(config.get(m.on_key) is None for m in choosable if m.on_key.kind == "fork")
    try:
        if args.preset or args.modules:
            items = [args.preset] if args.preset else [n.strip() for n in args.modules.split(",") if n.strip()]
            chosen = selection(items, modules, presets)
        elif fresh:
            chosen = choose_modules(term, modules, presets) if interactive else \
                selection([recommended(presets)["name"]], modules, presets)
        else:  # the choices made before stay; a module the file has no on-key for yet keeps what it has in use
            chosen = {m.name for m in choosable if m.on}
    except LookupError as e:
        names = ", ".join(m.name for m in choosable)
        return usage(args, f"there's no module or preset called {e.args[0]!r}. Modules: {names}. "
                           f"Presets: {', '.join(p['name'] for p in presets)}")
    was_on = {m.name for m in modules if m.on}
    for m in choosable:
        turn(config, m, m.name in chosen, args.dry_run)
    modules = [checks.resolve(m, config) for m in modules]
    new = {m.name for m in choosable if m.name in chosen} - was_on
    answered, unanswered, optional = [], [], []
    for m in (m for m in modules if m.on):
        for question in m.asks:
            if config.is_set(question.to):
                continue
            # A question with nothing to lose by skipping it is asked once, as its module comes on; then it's listed
            needed = checks.needed(question, m, config)
            if not needed and not question.optional:
                continue
            asking = interactive and (needed or m.name in new)
            value = ask(term, question) if asking else None
            try:
                if value is not None:
                    config.put(question.to, value)
                    answered.append(question.key)
                    continue
            except OSError as e:  # the keyring said no: the question stays open, the rest still gets saved
                term.mark("warn", "warning", str(e))
            (unanswered if needed else optional).append(open_question(question))
    if not args.dry_run:
        config.save()
    on = [m.name for m in modules if m.on]
    nxt = ([f"{COMMAND} init in a terminal asks what's still open, or {COMMAND} config set <key> -"] if unanswered else []) \
        + [f"{COMMAND} doctor" if install.listfile().exists() else f"{COMMAND} install"]
    if not args.json:
        s = out.s
        out.gap()
        out.row("pass", "success", "On: " + ", ".join(m.title for m in modules if m.on))
        if args.dry_run and config.changed:
            out.row("info", "primary", f"Would change {len(config.changed)} setting{'s' * (len(config.changed) > 1)}: "
                    + ", ".join(config.changed))
        for q in unanswered:
            out.row("warning", "warning", f"{q['label']}: not set yet", q["fix"])
        if optional:
            out.row("dot", "border", s.paint(f"{len(optional)} optional question{'s' * (len(optional) > 1)} left empty "
                                             f"({COMMAND} config get lists them)", "muted-foreground"))
        out.row("dot", "border", "Next: " + "; ".join(nxt))
        out.gap()
    return 0, {"ok": True, "dry_run": args.dry_run, "modules": on, "changes": config.changed, "answered": answered,
               "unanswered": unanswered, "optional": optional, "next": nxt}


def find_modules(args, modules, names):
    by_name = {m.name: m for m in modules}
    unknown = [n for n in names if n not in by_name]
    if unknown:
        return None, f"there's no module called {unknown[0]!r} ({COMMAND} modules lists them)"
    always = [n for n in names if by_name[n].always]
    if always:
        return None, f"{by_name[always[0]].title} is always on"
    return [by_name[n] for n in names], ""


def change(args, out, on):
    modules = checks.load_modules()
    found, problem = find_modules(args, modules, args.module)
    if problem:
        return usage(args, problem)
    config = configs.Config()
    by_name = {m.name: m for m in modules}
    names = {m.name for m in found}
    names = with_requirements(names, by_name) if on else needing(names, modules)
    changed = [by_name[n] for n in sorted(names, key=[m.name for m in modules].index) if by_name[n].on != on]
    for m in changed:
        turn(config, m, on, args.dry_run)
    if not args.dry_run:
        config.save()
    open_ = [open_question(q) for m in (changed if on else []) for q in m.asks
             if checks.needed(q, m, config) and not config.is_set(q.to)]
    left = [] if on else checks.leftover([p for m in modules if m.name in names and m.opt_in for p in m.pkgbuilds])
    word = "enabled" if on else "disabled"
    if not args.json:
        out.gap()
        if changed:
            out.row("on" if on else "off", "success" if on else "border",
                    f"{'Would turn' if args.dry_run else 'Turned'} {'on' if on else 'off'}: " + ", ".join(m.title for m in changed))
        else:
            out.row("pass", "success", f"Already {'on' if on else 'off'}: nothing to change")
        for q in open_:
            out.row("warning", "warning", f"{q['label']}: not set yet", q["fix"])
        if left:
            out.row("warning", "warning", f"{', '.join(left)} is still installed, and works until it's removed",
                    checks.REMOVES_LEFTOVER)
        out.gap()
    return 0, {"ok": True, "dry_run": args.dry_run, word: [m.name for m in changed], "changes": config.changed,
               "unanswered": open_, "next": [f"{COMMAND} init asks what's still open"] if open_ else [checks.REMOVES_LEFTOVER] if left else []}


def questions(modules):
    return {q.key: q for m in modules for q in m.asks}


def cmd_config_get(args, out):
    modules = checks.load_modules()
    config, by_key = configs.Config(), questions(modules)
    if args.key is None:
        rows = [{"key": q.key, "module": q.module, "label": q.label, "secret": q.to.secret, "optional": q.optional,
                 "set": config.is_set(q.to)} for q in by_key.values()]
        if not args.json:
            for r in rows:
                out.row("on" if r["set"] else "off", "success" if r["set"] else "border",
                        f"{r['key']}  {out.s.paint(r['label'] + ('' if r['set'] else ': not set yet'), 'muted-foreground')}")
        return 0, {"ok": True, "keys": rows}
    q = by_key.get(args.key)
    if q is None:
        return usage(args, f"there's no setting called {args.key!r} ({COMMAND} config get lists them)")
    is_set = config.is_set(q.to)
    result = {"ok": is_set, "key": q.key, "set": is_set}
    if not q.to.secret:
        result["value"] = config.get(q.to)
    if not args.json:
        if q.to.secret or not is_set:
            print("set" if is_set else "not set", file=sys.stdout if is_set else sys.stderr)
        else:
            value = result["value"]
            print(", ".join(value) if isinstance(value, list) else value)
    return (0 if is_set else 1), result


def read_value(q, given):
    """The value given on the command line, or with -, read from stdin: a hidden prompt on a terminal."""
    if given != "-":
        return given
    if sys.stdin.isatty():
        if q.to.secret:
            return getpass.getpass(f"{q.label}: ", stream=sys.stderr)
        print(f"{q.label}: ", end="", file=sys.stderr, flush=True)
        return sys.stdin.readline()
    return sys.stdin.read().rstrip("\n")


def cmd_config_set(args, out):
    modules = checks.load_modules()
    q = questions(modules).get(args.key)
    if q is None:
        return usage(args, f"there's no setting called {args.key!r} ({COMMAND} config get lists them)")
    if args.restore:
        if args.value is not None:
            return usage(args, f"--restore brings back the earlier {q.label}, so it takes no value: "
                               f"{COMMAND} config set {q.key} --restore")
        if not q.to.secret:
            return usage(args, f"only a secret keeps the value it replaced, and {q.label} isn't one")
    elif args.value is None:
        return usage(args, f"give {q.label} a value, or - to read it from stdin: {COMMAND} config set {q.key} -")
    elif q.to.secret and args.value != "-":
        return usage(args, f"{q.label} is a secret, so it goes in through stdin, never on the command line: "
                           f"{COMMAND} config set {q.key} -")
    config = configs.Config()
    # Asked before the value is read, so nobody types a secret for nothing
    replacing = q.to.secret and not args.restore and config.is_set(q.to)
    if replacing and not args.replace:
        raise Refusal(f"{q.label} is already set, so it stays as it is. --replace changes it and keeps the old one, "
                      "which --restore brings back", f"{COMMAND} config set {q.key} - --replace", code=2)
    try:
        if args.restore:
            if not config.restore(q.to, args.dry_run):
                raise Refusal(f"there's no earlier {q.label} to bring back: one is kept only when --replace "
                              "changes it", f"{COMMAND} config set {q.key} - --replace")
        else:
            value, problem = parse_answer(q, read_value(q, args.value))
            if problem:
                return usage(args, problem)
            (config.replace if replacing else config.put)(q.to, value, args.dry_run)
    except OSError as e:
        if not args.json:
            print(f"dots: {e}", file=sys.stderr)
        return 1, {"ok": False, "error": str(e)}
    if not args.dry_run:
        config.save()
    if not args.json:
        where = " in your keyring" if q.to.kind == "keyring" else ""
        if args.restore:
            out.row("pass", "success", f"{q.label}: the earlier one {'would be' if args.dry_run else 'is'} back{where}",
                    f"{COMMAND} config set {q.key} --restore again swaps them back")
        else:
            out.row("pass", "success", f"{q.label}: {'would be saved' if args.dry_run else 'saved'}{where}",
                    f"{COMMAND} config set {q.key} --restore brings the old one back" if replacing else "")
    return 0, {"ok": True, "dry_run": args.dry_run, "key": q.key, "changes": config.changed,
               "restored": args.restore, "kept_previous": replacing}


def register(sub, common):
    s = sub.add_parser("init", help="choose the modules and answer their questions; asks only what isn't set yet",
                       parents=[common], allow_abbrev=False)
    which = s.add_mutually_exclusive_group()
    which.add_argument("--preset", help="start from a preset: " + ", ".join(
        p["name"] + (" (recommended)" if p.get("recommended") else "") for p in load_presets()))
    which.add_argument("--modules", help="exactly these modules, with commas between, such as watch,read; the others go off")
    s.set_defaults(fn=cmd_init)
    for name, on in (("enable", True), ("disable", False)):
        s = sub.add_parser(name, help=f"turn modules {'on, and what they need' if on else 'off, and what needs them'}",
                           parents=[common], allow_abbrev=False)
        s.add_argument("module", nargs="+", help="a module's name, as bin/dots modules lists it")
        s.set_defaults(fn=lambda args, out, on=on: change(args, out, on))
    s = sub.add_parser("config", help="read or change one setting; secrets are never shown", parents=[common],
                       allow_abbrev=False)
    verbs = s.add_subparsers(dest="verb", metavar="get|set", required=True)
    g = verbs.add_parser("get", help="without a key, which settings are set (never their values)", parents=[common],
                         allow_abbrev=False)
    g.add_argument("key", nargs="?", help="such as watch.url")
    g.set_defaults(fn=cmd_config_get)
    g = verbs.add_parser("set", help="change a setting; - reads it from stdin, the only way for a secret",
                         parents=[common], allow_abbrev=False)
    g.add_argument("key", help="such as watch.token")
    g.add_argument("value", nargs="?", help="the value, or - to read it from stdin (a hidden prompt in a terminal)")
    keep = g.add_mutually_exclusive_group()
    keep.add_argument("--replace", action="store_true", help="change a secret that is already set, keeping the old "
                      "one for --restore")
    keep.add_argument("--restore", action="store_true", help="swap a secret with the one --replace kept")
    g.set_defaults(fn=cmd_config_set)
