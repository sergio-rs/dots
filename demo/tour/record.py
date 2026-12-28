"""Records the takes of the README's tour: the real shell, used with a pointer, headless in `bin/dots demo`'s sandbox.

    python3 demo/tour/record.py NAME...      (moves/NAME.txt; into MATERIAL/takes/NAME.mkv, with NAME.times beside it)

It records this checkout as committed, plus data.patch: the invented data only the tour needs (the cat's camera, the
robot's map, whole papers). It works in a worktree of its own, so nothing here changes and you can go on editing.
MATERIAL is tour.toml's `material`, which lists what it holds.

Watch a take before you use it: the pointer goes to fixed points of the 2560x1440 layout, so when the shell moves a
control, its line in moves/ has to follow, or the click lands beside it.

A move is a line: `windows` (first: real terminals, windows.py), `warm CALL` (opened once before recording, so that it is loaded), `to X Y [MS]` (a glide),
`click`, `scroll N`, `wait MS`, `say TEXT` (typed), `key NAME`, `combo A+B`, `ipc CALL`, and `mark NAME`, which
tour.toml's shots are cut by."""
import fcntl
import math
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tomllib
from datetime import datetime

import windows

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STORY = tomllib.loads((HERE / "tour.toml").read_text())
MATERIAL = pathlib.Path(os.environ.get("MATERIAL", STORY["material"])).expanduser()
SLOW = STORY["slow"]  # The shell and the pointer run this many times slower; the edit speeds the take up again
CACHE = pathlib.Path.home() / ".cache/dots-tour"
SIZE = (3840, 2160, 1.5)  # Laid out as on a 2560x1440 monitor, in 4K


def git(*args, cwd=ROOT):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout.strip()


def checkout():
    """This commit and the tour's data, in a worktree of its own."""
    tree = CACHE / "tree"
    repair = (f"data.patch no longer applies whole. In {tree}, fix the files it changes and `git add` them, then save "
              f"`git diff --cached HEAD` as {HERE / 'data.patch'}, before you run this again")
    if tree.is_dir():
        if git("diff", "--name-only", "--diff-filter=U", cwd=tree):
            sys.exit(repair)
        git("reset", "-q", "--hard", cwd=tree)
        git("checkout", "-q", "--detach", git("rev-parse", "HEAD"), cwd=tree)
    else:
        CACHE.mkdir(parents=True, exist_ok=True)
        git("worktree", "prune")
        git("worktree", "add", "-q", "--detach", str(tree), "HEAD")
    git("submodule", "update", "-q", "--init", cwd=tree)
    done = subprocess.run(["git", "apply", "--3way", str(HERE / "data.patch")], cwd=tree, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"{repair}\n{done.stderr}")
    return tree


def script(name):
    """The sandbox's shell script for a take."""
    warm, steps, pos = [], [], [960, 620]
    for line in (HERE / "moves" / f"{name}.txt").read_text().splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "windows":
            continue
        if p[0] == "warm":
            warm.append(f"call {line[5:]}\nsleep 3\n")
        elif p[0] == "to":
            x, y = float(p[1]), float(p[2])
            far = math.hypot(x - pos[0], y - pos[1])
            ms = int(p[3]) if len(p) > 3 else int(260 + far * .33)
            n = max(2, ms // 8)
            path = []
            for i in range(1, n + 1):  # As a hand moves: quick off, slow to land, on a slight arc
                t = i / n
                e = 10 * t**3 - 15 * t**4 + 6 * t**5
                bend = math.sin(math.pi * e) * far * .05
                px = pos[0] + (x - pos[0]) * e + (y - pos[1]) / max(far, 1) * bend
                py = max(min(16, y), pos[1] + (y - pos[1]) * e - (x - pos[0]) / max(far, 1) * bend)
                path.append(f"move {px:.1f} {py:.1f}; wait {8 * SLOW:.0f}")
            steps.append((f"to {x:.0f} {y:.0f} {ms}", f'sent "{"; ".join(path)}"\n'))
            pos = [x, y]
        elif p[0] == "say":
            keys = "; ".join(f"key {'space' if c == ' ' else c}; wait {(38 + 23 * (i % 3)) * SLOW:.0f}"
                             for i, c in enumerate(line[4:]))
            steps.append((line, f'sent "{keys}"\n'))
        elif p[0] == "wait":
            steps.append((line, f"sleep {int(p[1]) * SLOW / 1000}\n"))
        elif p[0] == "ipc":
            steps.append((line, f"call {line[4:]}\n"))
        elif p[0] == "mark":
            steps.append((line, ""))
        elif p[0] in ("click", "scroll", "key", "combo"):
            steps.append((line, f'sent "{line}"\n'))
        else:
            sys.exit(f"moves/{name}.txt: {line!r} isn't a move")
    return "".join(warm) + ("back\nsleep 2\n" if warm else "") + f'''echo "move 960 620" > "$pointer_in"; sleep 2
stamp() {{ echo "$(date +%s.%N) $*" >> "$out/{name}.times"; }}
sent() {{
    n=$(wc -l < "$out/pointer.log"); echo "$1" > "$pointer_in"
    for _ in $(seq 6000); do [ "$(wc -l < "$out/pointer.log")" -gt "$n" ] && break; sleep 0.005; done
}}
wf-recorder -y -r 60 -f "$out/{name}.mkv" -c libx264 -x yuv420p -p preset=ultrafast -p crf=6 > "$out/record.log" 2>&1 &
recording=$!; sleep 1.5
''' + "".join(f"stamp {label!r}\n{does}" for label, does in steps) + '''stamp end
sleep .3
kill -INT $recording; wait $recording || true
'''


def slowed(demo, tree, current):
    """demo.prepare with a pointer to be seen, and the shell's clock and Hyprland's animations slowed down."""
    prepare = demo.prepare

    def edit(path, *changes):
        text = path.read_text()
        for old, new in changes:
            assert old in text, f"{path.name} has no {old!r} now: the sandbox changed"
            text = text.replace(old, new)
        path.write_text(text)

    def with_pointer(*args, **kwargs):
        made = prepare(*args, **kwargs)
        hypr = demo.WORK / "home/.config/hypr"
        edit(hypr / "demo.lua", ("cursor = { invisible = true }", "cursor = { invisible = false, no_hardware_cursors = 1 }"),
             ("hl.monitor({", 'hl.env("XCURSOR_THEME", "Bibata-Modern-Classic")\nhl.env("XCURSOR_SIZE", "26")\nhl.monitor({'),
             ("FAKETIME_DONT_FAKE_MONOTONIC=1 ", ""), ("faketime ..\n", f'faketime .. " x{1 / SLOW}" ..\n'))
        edit(hypr / "custom/general.lua", ("speed = animation[1]", f"speed = math.min(100, animation[1] * {SLOW})"))
        general = hypr / "hyprland/general.lua"
        text, found = re.subn(r"(\n    speed = )([0-9.]+),", lambda m: f"{m[1]}{min(100, float(m[2]) * SLOW)},",
                              general.read_text())
        assert found, "general.lua sets no animation speeds now: the sandbox changed"
        general.write_text(text)
        if (HERE / "moves" / f"{current[0]}.txt").read_text().startswith("windows\n"):
            windows.add(demo.WORK, pathlib.Path.home(), tree / "dots/.config", HERE, MATERIAL / "terminal", SLOW)
        return made
    demo.prepare = with_pointer


def failures(out):
    """Steps the sandbox only noted: the pointer's errors, and calls the shell refused or found nothing for."""
    return [line for log, wrong in (("pointer.log", r"error "), ("sandbox.log", r"no |ipc call .* failed$"))
            for line in (out / log).read_text().splitlines() if re.match(wrong, line)]


def main(names):
    if not names or any(not (HERE / "moves" / f"{n}.txt").is_file() for n in names):
        sys.exit(f"record.py NAME..., of: {', '.join(sorted(p.stem for p in (HERE / 'moves').glob('*.txt')))}")
    CACHE.mkdir(parents=True, exist_ok=True)
    lock = open(CACHE / "lock", "w")  # Held until this ends: two takes at once would share one sandbox
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("another take is being recorded")
    tree = checkout()
    sys.path.insert(0, str(tree))
    from cli import demo
    from cli.demo_capture import venv
    demo.WORK = CACHE / "run"
    demo.WORK.mkdir(exist_ok=True)
    if not demo.faketime():  # The shell would run at its own speed
        sys.exit(demo.clock_note())
    current = [None]
    slowed(demo, tree, current)
    takes = MATERIAL / "takes"
    takes.mkdir(parents=True, exist_ok=True)
    for name in names:
        current[0] = name
        try:
            turn = demo.turn(alone=True)  # Beside another job the shell draws too few frames, and the take jumps
        except demo.Refusal as why:
            sys.exit(str(why))
        with turn:  # One a take, so another job goes between two
            out, calls = demo.sandbox(*SIZE, 6, script(name), datetime(2026, 12, 10, 9, 12), timeout=900, venv=venv(),
                                      wallpaper=MATERIAL / "wallpaper.png", library=MATERIAL / "library")
        if wrong := calls + failures(out):  # The take in MATERIAL stays as it was
            sys.exit(f"{name}: not saved, as these steps failed:\n" + "\n".join(wrong))
        # wf-recorder writes BT.601 and names no colours: say so, or players guess
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"{name}.mkv"), "-c", "copy", "-bsf:v",
                        "h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:"
                        "matrix_coefficients=6", str(takes / f"{name}.new.mkv")], check=True)
        shutil.copy(out / f"{name}.times", takes / f"{name}.times")
        (takes / f"{name}.new.mkv").replace(takes / f"{name}.mkv")
        print(takes / f"{name}.mkv")


if __name__ == "__main__":
    main(sys.argv[1:])
