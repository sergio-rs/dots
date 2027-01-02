# bin/dots

`bin/dots` installs this desktop on Arch Linux and keeps it in step with your choices. It follows one
CLI standard for its flags, exit codes, JSON and prompts, which `tests/cli_conformance.py` checks. This page says how
dots applies it. An agent installing the
desktop for someone follows [install-for-someone.md](install-for-someone.md).

In the checkout it runs as `bin/dots`. Once `bin/dots install` has run, `dots` runs from anywhere in the desktop's
terminal: it links
`~/.local/bin/dots` (`$XDG_BIN_HOME/dots` where that is set) to the checkout's `bin/dots`. It needs Python 3.11 or
newer and nothing else, so it runs before anything is installed. It refuses to run as root (exit 2): the desktop's
files are your user's, and `install` asks for `sudo` itself where it needs it.

To try it without changing this machine, run `scripts/dots-demo.sh`: the real `bin/dots` in a home folder of its own
in a temporary folder, with fake `pacman`, `busctl`, `fc-list` and `secret-tool`, no session bus and no Hyprland. It
runs `init` (which asks, in a terminal), `modules`, `doctor`, `--dry-run install` and the overview, then deletes the
folder. `scripts/dots-demo.sh doctor` runs one command there; `install`, `update`, `uninstall`, `restart` and `dev`
run only with `--dry-run`, as they would change the machine or the checkout.

## Global flags

Each works before or after the command: `dots --json doctor` and `dots doctor --json` are the same.

| Flag | Effect |
|---|---|
| `--json` | One JSON object on stdout; progress and the output of steps go to stderr. |
| `--dry-run` | Says what the command would change or run, and changes nothing. |
| `--no-color` | Plain text (as `NO_COLOR=1`, `TERM=dumb` or output that isn't a terminal do). `FORCE_COLOR` turns colour on. |
| `-v`, `--verbose` | The whole output of each step, instead of a spinner. |
| `-y`, `--yes` | Takes the defaults and never asks. |
| `-h`, `--help` | Help for dots, or for one command. |
| `--version` | The checkout's `git describe`; with `--json`, `{"ok": true, "version": "..."}`. |

A command asks a question only when stdin and stderr are both terminals and `--json`, `-y` and `CI` are all unset.
Otherwise it takes the default or leaves the question open, and never waits.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done. |
| 1 | A check or a step failed, or a module's manifest is broken. |
| 2 | Bad usage: an unknown command, flag, module or setting, a missing argument, a secret given as an argument, a secret already set without `--replace`, or a run as root. |
| 130 | Cancelled with Ctrl-C, or with Esc in a prompt. |

## JSON

Every object has `ok`, true exactly when the exit code is 0. A usage error is `{"ok": false, "error": "..."}`, and a
refusal (`install` without choices, `restart` under the lock) adds `fix`, the command that gets past it. `next` is
the list of steps to take next, one per item, and `manual` what a person has to do by hand.

A problem from `doctor` is `{"level", "module", "message", "fix"}`: `level` is `error`, `warn` or `info` (`ok` in
`passed`), `module` the module's name, and `fix` the command that fixes it or, where no command does, a short
instruction.

## Files

| What | Where |
|---|---|
| The modules | `modules/<name>.toml`, one file each, and `modules/presets.toml`. |
| Which modules are on, and the fork's answers | `~/.config/illogical-impulse/fork.json` (the shell's own file). |
| end-4's answers (the weather's city, for one) | `~/.config/illogical-impulse/config.json` (the shell's own file). |
| Secrets | The keyring, through `secret-tool` (service `illogical-impulse-bar`), or a file of mode 600 that a setting names (Vikunja's token). |
| What `install` wrote | `~/.config/illogical-impulse/installed_listfile`, end-4's list, and what it wrote in each file in `~/.local/state/dots/hashes.json` (a file's sha256, or a link's target). |
| What `install` replaced | `~/.local/state/dots/backups/<time>/`, under each file's path from your home; which of those were yours (not dots' own earlier copies) in `~/.local/state/dots/originals.json`. |
| The packages `install` added | `~/.local/state/dots/packages`, one a line, dependencies included: what `uninstall --packages` removes. |

`$XDG_CONFIG_HOME` moves `~/.config`. A config file is written whole, through a temporary file renamed over it, and
only the keys that change are touched, so what the Settings app saved stays.

With a mistake in one of the two (a comma too many, after editing it by hand), the shell shows a notice, starts with the
defaults and writes nothing to it. `dots doctor` says where the mistake is, and once it's mended the shell reads the file.

## Commands

### dots

With no command, the overview: the version, which modules are on, and what needs a look (doctor's errors and
warnings, each with its fix). Before `init` has run, where to start. It exits 0 either way: `doctor` is the check.
`dots -h` is the help.

```json
{"ok": true, "version": "...", "set_up": true, "modules": [{"name": "watch", "title": "Watch", "icon": "🎬",
  "on": true}], "attention": [{"level": "error", "module": "watch", "message": "...", "fix": "..."}],
  "next": ["fix the lines marked with it, then bin/dots doctor again"]}
```

### modules

Every module: whether it is on (or always on), what it is for, what it needs and what it asks, then the presets
`init --preset` takes.

```console
$ dots modules
$ dots --json modules
```

```json
{"ok": true, "modules": [{"name": "watch", "title": "Watch", "tagline": "...", "group": "Your media", "on": true,
  "always": false, "requires": [], "needs": {"packages": [], "fonts": [], "submodules": [], "services": []},
  "questions": [{"key": "watch.url", "label": "Your Jellyfin's address", "help": "...", "example": "...",
  "optional": false, "secret": false, "fix": "bin/dots config set watch.url <value>"}]}],
  "presets": [{"name": "desktop", "icon": "🖥️", "title": "Just the desktop", "tagline": "...",
  "recommended": true, "modules": ["terminal", "..."]}]}
```

`questions` is every question a module asks, on or off, answered or not, so an agent can say what to fetch before it
turns one on.

### init

Chooses the modules and answers what they ask. On a first run it offers the presets (`modules/presets.toml`), then
the checklist for the one picked if you press → on it, then each question of the modules that are on. Leaving an
answer empty leaves it for later. On a later run it keeps the choices made and asks only what is still open; a
question marked optional is asked once, when its module comes on, and is listed after that.

| Flag | Effect |
|---|---|
| `--preset NAME` | Start from a preset: `desktop` (the recommended one), `media`, `homeserver` or `everything` (every module but the `opt_in` ones). `custom` ticks nothing: it's the prompt's way to the checklist, so with the flag only the always-on modules stay. |
| `--modules a,b` | Exactly these modules (and those they require); every other goes off. |

Without a terminal, or with `-y` or `--json`, a first run takes the recommended preset and asks nothing. `-y` never
invents an answer: every question stays open until it's answered with `init` in a terminal or `config set`.

```json
{"ok": true, "dry_run": false, "modules": ["core", "watch"], "changes": ["fork:bar.jellyfin.enable"],
  "answered": ["watch.url"], "unanswered": [{"key": "watch.token", "module": "watch", "label": "A Jellyfin API key",
  "help": "In Jellyfin: Dashboard, API Keys, ...", "example": "", "secret": true,
  "fix": "bin/dots config set watch.token -"}], "optional": [], "next": ["bin/dots doctor"]}
```

### enable, disable

```console
$ dots enable watch read
$ dots disable music
```

`enable` turns modules on with the modules they require, and `disable` turns them off with the modules that require
them. An always-on module can't be turned off (exit 2). Neither installs or removes anything: `dots install` does.

```json
{"ok": true, "dry_run": false, "enabled": ["watch"], "changes": ["fork:bar.jellyfin.enable"],
  "unanswered": [{"key": "watch.url", "...": "..."}], "next": ["bin/dots init asks what's still open"]}
```

`disable` gives `disabled` in place of `enabled`, and its `unanswered` is always empty. While the package of an `opt_in`
module it turned off is still installed, it says so and `next` is `dots install --packages-only`, which removes it.
Otherwise `next` is empty.

### config get, config set

One setting, named `<module>.<question>` as `config get` lists them.

```console
$ dots config get                    # every setting, set or not, never a value
$ dots config get watch.url          # one value; exit 1 if it isn't set
$ dots config set watch.url https://jellyfin.example.com
$ dots config set watch.token -      # a secret: from stdin, or a hidden prompt in a terminal
$ dots config set watch.token - --replace   # change a secret that is set, keeping the old one
$ dots config set watch.token --restore     # swap it with the one --replace kept
```

A secret goes in only through stdin (`-`): given as an argument it is refused (exit 2), as arguments show up in `ps`
and the shell's history. `config get` of a secret says `set` or `not set`, never the value. A value that doesn't
look right (an address without `https://`) is refused with an example. A secret needs `secret-tool` and a running
keyring, so on a new machine it can be saved only once `install` has run and you have logged in to Hyprland;
before that, `config set` exits 1 and says so.

A secret that is already set stays as it is: `config set` refuses it (exit 2) before reading anything, with the
same command and `--replace` as its `fix`. `--replace` first keeps the old value, in the keyring account
`<account>.previous` or the file `<file>.previous` (mode 600), one value deep, and `--restore` swaps the two, so a
second `--restore` undoes the first. Without a kept value, `--restore` exits 1. `doctor`'s fix for a key the
service refuses carries `--replace`.

```json
{"ok": true, "keys": [{"key": "watch.url", "module": "watch", "label": "Your Jellyfin's address", "secret": false,
  "optional": false, "set": true}]}
{"ok": true, "key": "watch.url", "set": true, "value": "https://jellyfin.example.com"}
{"ok": true, "dry_run": false, "key": "watch.token", "changes": ["keyring:jellyfin"], "restored": false,
  "kept_previous": true}
{"ok": false, "error": "A Jellyfin API key is already set, so it stays as it is. ...",
  "fix": "bin/dots config set watch.token - --replace"}
```

### doctor

Checks the machine for the modules that are on, and changes nothing: their packages, fonts and submodules, the
desktop's own services on the session bus, that each question is answered, that each address answers, with the key
once you've given it, and that Uptime Kuma has the status page you named. The checks run at once and take at most
about 10 seconds. It exits 1 when any problem is an `error`. Every problem has a `fix`, a check that crashed or ran
out of time included. An open question is "<label>: not set yet", with `"ask": true`, the command that answers it as
`fix` and where to find the answer as `help`; an optional one is `info`. A package that an `opt_in` module left behind
when it went off is a `warn`, with `dots install --packages-only` as its fix.

| Flag | Effect |
|---|---|
| `--shell` | Also loads the shell's QML in an offscreen Quickshell and reports what fails to load (slower). |

Outside a desktop session (over SSH, or in a container) the session-bus checks fail, as nothing is running there.

```json
{"ok": false, "problems": [{"level": "error", "module": "watch", "message": "A Jellyfin API key: not set yet",
  "fix": "bin/dots config set watch.token -", "ask": true, "help": "In Jellyfin: Dashboard, API Keys, ..."}],
  "passed": [{"level": "ok", "module": "core", "message": "...", "fix": ""}]}
```

### install

Makes the choices real. It refuses before `init` has run, while the shapes submodule is missing (`git submodule
update --init --recursive` sets it up), and in a Hyprland session while the screen is locked (the shell reloads as
its files are copied, and a reload under the lock ends it).

It also refuses, exit 1, while `doctor` finds an error that install can't put right itself: an answer not set yet,
an address that doesn't answer or a key it refuses, a status page Uptime Kuma doesn't have, a submodule that isn't
set up. It lists them, each with its fix, and `--force` installs anyway. The errors install itself puts right never stop it: a package, a font or a service that
isn't there yet, and what only works once it has run and you have logged in (the session bus, the keyring that a key
is read from). So a new machine installs once its questions are answered, and its keys come after, as below.

```json
{"ok": false, "dry_run": false, "refused": true, "steps": [], "problems": [{"level": "error", "module": "watch",
  "message": "Your Jellyfin's address: not set yet", "fix": "bin/dots config set watch.url <value>", "ask": true}],
  "next": ["bin/dots config set watch.url <value>", "bin/dots install again, or bin/dots install --force to ..."]}
```

Then, in order:

1. On Arch: first it removes the packages of each `opt_in` module that is off. The packages of any other module stay when
   it goes off. Then the modules' packages from Arch's repos (`pacman`), `yay` if it's missing, and end-4's meta packages,
   built from `packages/arch` with `makepkg` in `cache/pkgbuild`. `sudo`'s password is asked once, before the
   first step that needs it. A build compiles as many files at once as there are cores, and no more than one per GB
   of free memory (`CMAKE_BUILD_PARALLEL_LEVEL` sets another number).
2. Each module's files under `dots/`, copied into your home in the mode its manifest gives (below). What a copy
   replaces or removes goes to the backup folder first.
3. On Arch: each module's setup steps (a Python environment, a font, your user in a group, a kernel module, a
   service, a GNOME or KDE setting).
4. `dots` on your PATH.
5. When something changed and Hyprland is running, a restart of the shell, as `dots restart` does.

Each step first looks at what is there and acts only on the difference, then looks again, so a second run has
nothing to do, and a run that stopped carries on from where it did. Without `pacman` it copies the files and skips
the packages and setup steps, for `doctor` to list what's missing. `--dry-run` lists every step it would take.

```json
{"ok": true, "dry_run": false, "arch": true, "changed": true, "steps": [{"section": "Packages",
  "label": "Packages", "state": "changed", "text": "install hyprland, ..."}], "backup": "/home/you/...",
  "next": ["bin/dots doctor"], "manual": []}
```

A step's `state` is `done` (already so), `todo` (what `--dry-run` would do), `changed`, `skipped` (with why, and a
`fix` where something does it anyway) or `failed` (with `fix` where there is one). A failed step stops the run, which
exits 1. Where nothing starts a session bus (a container, a login with `su`), the GTK settings are skipped, with
`dbus-run-session -- bin/dots install` as their fix.

| Flag | Effect |
|---|---|
| `--force` | Install even while `doctor` finds the errors above. |
| `--packages-only` | Only step 1: nothing in your home, and no restart. `update` runs the new version's install this way before it loads it. |

Each package a run adds, dependencies included, is recorded (`pacman -Qq` before and after each command), so
`uninstall --packages` removes those and never one you had before.

### restart

Stops every running `qs -c ii`, then starts one from Hyprland (`hyprctl eval` running `hypr/hyprland/scripts/keep-shell.sh`,
which starts it again if it dies, or `qs -c ii -d` in a home without that script), so it gets
the desktop session's environment rather than the terminal's. Once the new shell has loaded, it is the only one: `qs
kill -c ii` stops just one shell, and Quickshell's crash handler starts again a shell that crashes on its way out
(one that has run more than 10 seconds), beside the new one. Each old shell is stopped by its pid, and any other that
appears is killed outright, which a shell can't crash on. It then reads the new shell's log: one that doesn't load
says why, and exits 1. It refuses while the screen is locked, as a restart under the lock ends it, and outside a
Hyprland session, before it stops anything.

```json
{"ok": true, "dry_run": false, "restarted": true, "command": ["hyprctl", "eval", "..."],
  "restart": {"command": ["..."], "stopped": 1, "extra": 0, "instance": "...", "failure": ""}}
```

`stopped` is the shells it stopped, `extra` the ones that started beside the new one, and `failure` why the new one
doesn't load (`""` when it did).

### update

Brings the checkout up to the branch it follows on GitHub, without ever making a version that doesn't load live.
It refuses a checkout on no branch, one whose branch follows none, one with changes of yours to its files, and one
with commits the branch doesn't have. Then, in order:

1. `git fetch`, and the new commits, if there are any.
2. The new commit read from git into a temporary copy, submodules included: the checkout doesn't move yet.
3. That copy's own `install --packages-only`: the packages the new version adds. It removes only those of an `opt_in`
   module that is off, which the shell never loads, so it can't break the running desktop, and a version whose shell
   imports a QML module from a new package can load.
4. The copy's shell loaded offscreen, as `doctor --shell` does. If it fails, the update is refused (exit 1): the
   checkout, your files and the running shell stay as they were, and the packages from step 3 stay installed.
5. The checkout fast-forwarded to the new commit, and its submodules updated (put back where it was if they fail).
6. A restart of the shell, if it runs from this checkout (`dev live`) and its files changed: there is nothing to copy
   then, and a hot reload can miss part of the new version. If it fails, `next` starts with `dots restart`.
7. The new version's own `install --force`, so a change to install comes with the update, and an address that is
   down doesn't stop it halfway: it copies the files that changed and restarts the shell. If it stops, the checkout
   stays on the new version, and `dots install` carries on.

A Hyprland session refuses while the screen is locked, as for `install`, and looks again just before step 5.

| Flag | Effect |
|---|---|
| `--check` | Says whether there is a new version: its commits, the files they change (grouped: the shell, your desktop's files, the modules, end-4's packages, dots itself) and the packages it would install. It changes nothing (a `git fetch` aside). `--dry-run` says the same and lists the steps. |

```json
{"ok": true, "update": true, "branch": "main", "upstream": "origin/main",
  "from": "...", "to": "...", "commits": [{"commit": "...", "subject": "..."}],
  "changes": {"the shell": ["dots/.config/quickshell/ii/shell.qml"]}, "packages": ["From Arch's repos: install ..."],
  "plan": ["..."], "next": ["bin/dots update"]}
{"ok": false, "update": true, "refused": true, "problems": [{"level": "error", "module": "core",
  "message": "The shell loads: 1 QML error: shell.qml:2: ...", "fix": "..."}], "next": ["wait for a fix on ..."]}
{"ok": true, "update": true, "changed": true, "packages": {"...": "install --packages-only's object"},
  "restart": {"...": "restart's, from step 6"}, "install": {"...": "install's object"}, "next": ["bin/dots doctor"], "manual": []}
```

`update` is `false` when the checkout is up to date.

### uninstall

Takes away what `install` put in your home, and puts back the files of yours it replaced. It asks first unless
`-y`, and refuses (exit 1) when there's no one to answer; `--dry-run` shows the plan. For each path
`installed_listfile` names:

- Still as install wrote it (`hashes.json`): removed. A folder install made (the shell's Python environment) goes
  whole.
- Changed since: moved to a backup folder, which the result names, rather than deleted.
- Listed without a hash (by an older install, or by end-4's installer): removed only if it matches what this
  checkout would copy there, and saved like a changed file otherwise.
- Reached through a link (`~/.config/quickshell/ii` pointing at a checkout): left alone, as what is past the link
  isn't install's.

Then the first backup of each of your own files goes back in its place; one where something else now stands is
left in the backups. Empty folders it leaves are removed. The packages of an `opt_in` module go too, with or without
`--packages`.

| Flag | Effect |
|---|---|
| `--packages` | Also removes the packages install added (`pacman -R`), never one you had before. |

What install set up beyond your files stays (the groups it added you to, its services, its GNOME and KDE settings),
and so do dots' own earlier copies in the backups; `manual` says so.

```json
{"ok": true, "dry_run": false, "changed": true, "steps": [{"action": "remove", "path": "...", "text": "...",
  "state": "changed"}, {"action": "save", "path": "...", "state": "changed"}, {"action": "restore", "path": "...",
  "from": "...", "state": "changed"}], "saved": ["/home/you/.local/state/dots/backups/.../kitty.conf"],
  "next": [], "manual": ["..."]}
```

A step's `action` is `remove`, `save`, `restore`, `keep` (yours is in the backups, and something else is there),
`linked`, `outside` (a listed path outside your home and XDG's folders) or `packages`.

### demo

Screenshots of the desktop on invented data, for the README and the website: the shell on the demo fixture
(`QS_FIXTURE=demo`, `modules/common/Fixture.qml`), with its settings from `demo/` (`fork.json`, `config.json`).
It runs headless, in a sandbox (`demo/sandbox.sh`), and nothing of it reaches a screen:

- Linux namespaces of its own: no network but loopback, the host named `desk`, its own `/proc` and `/sys`, and
  no display, input, sound, camera or USB devices (nor `/dev/uinput`, which could type into your session).
- Its own `/tmp` and `/dev/shm` on disk, as your running shell keeps its caches in `/tmp`, and no system bus
  socket. Your session's X display lives in `/tmp` too, and a Hyprland that can't see your processes takes it for
  an abandoned one and deletes its sockets when it stops: so the sandbox starts nothing while an X display is
  within reach there, and its Hyprland runs without XWayland.
- The demo's home over yours and its runtime folder over yours, so none of your files, sockets or sessions is
  reachable.
- A D-Bus session of its own and no system bus (`capture` gives it one of its own, below).
- A headless KWin (`kwin_wayland --virtual`), with Hyprland nested in it on an output of the size asked
  (`demo/hyprland.lua`). Headless, nothing reads the screen, so the compositor would ask the shell for no frames:
  its animations would stand still and its windows fail to draw after a few seconds. The sandbox reads the screen
  ten times a second, and the shell's animations run by the clock (`QSG_USE_SIMPLE_ANIMATION_DRIVER`).

Its files go in `~/.cache/dots-demo`, on disk, made afresh each run (one run at a time), and the shots in
`~/.cache/dots-demo-shots` unless `--out` says otherwise, once every shot is in. The pointer is hidden. The sandbox's PATH has stand-ins for the commands that could reach an account or
your files (`secret-tool`, `curl`, `gh`, `bw` and others). Each writes down how it was called and fails, and a
call to one fails the run (exit 1). `nmcli` is a fake that answers with invented Wi-Fi networks.

Then the leak check reads each shot with OCR (`tesseract`), looking for two kinds of terms. One is your private
terms, from the list `tests/test_private_terms.py` uses (`$DOTS_PRIVATE_TERMS`, or
`~/.config/dots-hyprland/private-terms`). The other is what this machine would give away:
- your user and real name, its host name and home folder, and git's name and email;
- the Wi-Fi networks it has saved, its addresses and hardware addresses, and its DNS search domains (a tailnet's);
- its tailnet's machines, its paired Bluetooth devices, and the hosts in `/etc/hosts` and `~/.ssh/config`.
- the hosts of the services the shell's own settings name (`config.json`, `fork.json`).

A machine or domain named with a plain word (a router's `home`, a service's `music`) is left out, as the shell
says those words itself; one with a digit, a dash or a dot is kept. Terms are compared in lower case, with letters
and digits only and accents dropped, line by line. A hit fails the run. It is reported as the shot and what the
term is ("private term 3", "the user name"), never the term itself. Nothing is saved where the shots go, and they
stay in `~/.cache/dots-demo/run/out` for a look. A shot OCR can't read fails the run too.

The demo has a clock of its own, `--time` (Thursday 10 December 2026, 09:12, by default), when libfaketime is
installed (`sudo pacman -S --needed libfaketime`), so two runs give the same pixels. Only the shell gets it; the
compositors keep the real clock. Without it, the clock is this
machine's, and it says so; the same if Quickshell hangs under it, which the demo tries first. (Quickshell allocates
with jemalloc, which deadlocks with libfaketime before main, so the shell starts with glibc's allocator loaded first.) The sidebar has two invented notifications, a few minutes old at that time.

`--wallpaper` shows an image of yours instead of the shell's, cut to the output, with the colours the shell would
make from it: matugen, with only the shell's own template and no hooks, writing into the demo's home. The image is
copied only into the run's folder; a shot of it is only yours to publish if the image is.

`--library FOLDER` shows titles of your own in place of the free set: books and manga, films and series, the
music's albums and playlists with the song playing, and Home's readings, each with its cover, and a `fork.json` of
settings over the demo's (Home's sections, the Homeserver card's rows). The folder stays outside the repo; the run
gets a copy. `scripts/demo/library.py build FOLDER` makes it from `FOLDER/picks.json` (what to show, in the
script's own help): books' and films' covers from what the shell cached from Kavita and Jellyfin, nothing asked of
either, and the music from Navidrome through the shell's own helper, read-only. Only titles, names, years, authors,
lengths, tempos and covers are kept: no account or address, and no progress but what picks.json says. A DJ set's
tracklist comes from its recording's cue sheet. Home's readings, the tasks, events, notifications and pull requests
are what picks.json says, invented. A `CREDITS.md` in the folder goes into a capture in place of the free set's.

```console
$ dots demo                                         # the desktop at 2560x1440
$ dots demo --size laptop --open read --open music  # 1920x1080: the Read and Music tabs
```

| Flag | |
|---|---|
| `--size` | `desktop` (2560x1440, the default), `laptop` (1920x1080) or `WIDTHxHEIGHT`. |
| `--scale` | The output's scale, 1 by default. |
| `--open` | A shot to take, again for more: `desktop`, `read`, `watch`, `music`, `photos`, `home`, `server` (the left sidebar's tabs) or `right` (the right sidebar). The desktop alone by default. |
| `--time` | The demo's clock, `YYYY-MM-DD HH:MM`; it needs libfaketime. |
| `--wait` | Seconds to let the shell settle before the first shot (4). |
| `--wallpaper` | An image as the wallpaper, the colours made from it (it needs `matugen`). |
| `--library` | A folder of your own titles, covers, music and Home readings in place of the free set. |
| `--out` | Where the shots go. |

It needs `kwin` (for `kwin_wayland`), `hyprland`, `quickshell`, `grim` and `tesseract` (with
`tesseract-data-eng`), and about 1 GB of free memory; it
refuses with less than 2 GB, as there may be no swap to fall back on.

It first waits for its turn in the queue this PC's heavy jobs share, whatever repo they come from, and says so; Ctrl+C
gives up. The queue is files in `/tmp` any job can lock (`flock`), made when missing: a job locks `heavy-job.gate`
exclusively, then `heavy-job.lock`, shared if it can run beside others or exclusively if it needs the PC to itself, then
lets the gate go and starts. One project's jobs can go before those that wait: write its folder's name in
`~/.config/heavy-job/first`. Then a job started in a folder under one of that name first locks `heavy-job.first`, shared,
until it has its turn, and any other locks `heavy-job.line`, exclusively, until it has its own. Each time one that isn't
of that project tries the lock, it also tries `heavy-job.first`, exclusively: if it can have it, it lets go of it at once;
if not, it lets the lock and the gate go until it can. A job that knows only the gate and the lock still takes turns, but
passes those that hold or wait for the line. Nothing that runs is stopped. A turn ends with the job, killed or not. `dots demo`, `dots demo capture`, a session
of `tests/break_cards.py` and `scripts/wallpaper.py` take a shared one, and each take of `demo/tour/record.py` the PC to
itself, or the film would jump (`turn` in `cli/demo.py`); the tests take none.

```json
{"ok": true, "size": "2560x1440", "scale": 1.0, "shots": ["desktop"], "out": "...", "time": "2026-12-10 09:12",
 "saved": ["..."], "calls": [], "leaks": []}
```

The README's tour is recorded in this sandbox too: `python3 demo/tour/record.py NAME`, with its storyboard in
`demo/tour/tour.toml`.

### demo capture

The desktop demo a website plays: a folder of stills, clips and the manifest that ties them. In the same sandbox, it takes:

- A still of each state: the desktop; the left sidebar's Read, Watch, Music (and its liked albums and DJ sets), Photos, Docs, Home and GitHub; the right sidebar (its calendar, tasks and notifications); the cards
  a click on the homeserver, the date, the weather and the updates pins; the emoji picker (Super+.); and the session screen (the
  right sidebar's power button).
- Where each state's controls are, asked of the shell: under the fixture, `qs ipc call demo hits TYPES` answers
  where each shown item of those QML types (or objectNames) is (`modules/common/DemoProbe.qml`; the bar, the
  sidebars, the cards and the session screen add their windows to it), and `hyprctl layers` in the
  sandbox where each window is. `demo click TYPE[:TEXT]` clicks one, as a visitor would, and `demo closeAll` closes
  every card and panel. They become the manifest's hits, in the layout's points (the manifest's `size`): the bar's
  pills with their keys (Super+M, H; the status icons for the right sidebar, Super+N), Super+B and Super+., the
  sidebar's tabs, the power button, and a quiet click beside a panel or card that closes it.
- A clip of a move (the desktop to Music), recorded with `wf-recorder` at 60 frames a second and cut to the motion.

It takes them twice (`--mood` for one), by day and by night: the same layout, so one set of hits serves both, with the night's
wallpaper darker and bluer, its colours made from it, at `--night-time`. Stills are AVIF and clips WebM, each
made smaller until it is within the site's budget (350 kB a still, 900 kB a clip). Every still, and four frames a
second of every clip, pass the leak check, and no stand-in may be called, before anything is written; the folder
then gets a whole capture (`manifest.json`, `stills/`, `clips/`, each replaced) or nothing.

The shell has more to show here than in `dots demo`'s shots: a song playing (MPRIS), a laptop battery (UPower) and
Bluetooth headphones (BlueZ), all invented, the last two on a system bus of the sandbox's own (`demo/fakes.py`). They
need `dbus-next`, from a venv `capture` makes on first use in `~/.cache/dots-demo-venv` with `uv` (on the system's
Python, as the sandbox sees only that one; mounted read-only into it).

It needs libfaketime, so a capture is the same every time; `--real-clock` takes one with this machine's clock, as a
preview. It also needs `libavif` (`avifenc`), `ffmpeg`, `wf-recorder`, `imagemagick` and `uv`, and takes about ten
minutes and 1.5 GB of memory at 3840x2160. The covers, posters and pictures it shows are in `assets/demo` (`scripts/demo/covers.py` makes them; their
`CREDITS.md` says where each comes from), and app icons come from the installed breeze-dark theme, and the one of a dock app installed for your user alone from `~/.local/share/icons`. Each mood's run is kept in `~/.cache/dots-demo-capture-raw` until the next capture.

```console
$ dots demo capture ~/website/public/desktop-demo --wallpaper ~/Pictures/mine.png
```

| Flag | |
|---|---|
| `--size` | The stills' pixels, 16:9: `WIDTHxHEIGHT` (3840x2160, the default), `desktop` (2560x1440) or `laptop` (1920x1080). |
| `--scale` | The shell's scale, 2 by default: a laptop's 1920x1080 layout (the manifest's `size`), drawn at 3840x2160, the size whose text stays readable on the site's screen. 1.5 gives a 2560x1440 desk monitor's layout, everything a quarter smaller. |
| `--mood` | `both` (the default), or `day` or `night` alone, for a quicker look. |
| `--wallpaper` | An image as the wallpaper, the colours made from it. It is published with the capture: only an image that is yours to publish. |
| `--library` | A folder of your own titles, covers, music and Home readings (as for `dots demo`). The capture publishes them: only what you would show. |
| `--time`, `--night-time` | The day's and the night's clocks (09:12 and 21:30 on 10 December 2026). |
| `--real-clock` | Without libfaketime, this machine's clock: a preview. |
| `--wait` | Seconds to let the shell settle before the first shot (4). |

### dev live

For maintainers. The running shell reads `~/.config/quickshell/ii`, a link to one checkout's
`dots/.config/quickshell/ii`.

```console
$ dots dev live                      # which checkout is live
$ dots dev live ~/dots-hyprland.worktrees/topic   # point it at a worktree, and restart the shell
$ dots dev live main                 # back to the main checkout
```

Pointing the link restarts the shell as `restart` does: Quickshell doesn't reload when the link moves, as it watches
the files the link led to when it started. Naming the checkout that is already live (`dots dev live main` after a
pull into it) restarts the shell only if its last reload failed (Quickshell's hot reload doesn't pick up a new
singleton or inline component: its log says `Failed to load configuration`, `X is not a type` or `ReferenceError: X
is not defined` for a type), or if more than one shell runs. It restarts once, and says why.

It refuses while the screen is locked, when the target's shapes submodule isn't set up, and when the live path is a
folder rather than a link (an installed copy, which pointing would replace).

```json
{"ok": true, "live": {"link": "...", "target": "...", "kind": "link", "checkout": "...", "branch": "...",
  "main": true}}
{"ok": true, "dry_run": false, "changed": true, "plan": ["point ... at ...", "restart the shell from Hyprland, as ..."],
  "reason": "the link moved", "before": {"...": "..."}, "after": {"...": "..."}, "restart": {"...": "..."}}
```

`kind` is `link`, `folder` or `missing`.

### dev upstream

For maintainers. end-4's commits on `upstream/main` that touch the shell, Hyprland or the Arch packages since the
last one reviewed, which `cli/upstream.toml` records.

| Flag | Effect |
|---|---|
| `--fetch` | Fetch end-4's main first; without it, it only reads. |
| `--mark-reviewed COMMIT` | Record COMMIT, and every one before it, as reviewed. |

```json
{"ok": true, "dry_run": false, "plan": [], "reviewed": "<sha>", "upstream": "<sha>", "paths": ["..."],
  "commits": [{"commit": "<sha>", "date": "2026-12-01", "author": "...", "subject": "...", "files": ["..."]}]}
```

With `--mark-reviewed`, the answer is `{"ok", "dry_run", "plan", "reviewed", "changed"}`, `reviewed` being the
commit now recorded.

## Modules

A module is one file in `modules/`. Beside the standard's `title`, `icon`, `tagline`, `summary`, `group`, `always`,
`requires`, `[[ask]]` and `[[setup]]`, dots has these keys. A key it doesn't know breaks the manifest, so a typo
can't drop a step without a word.

| Key | Meaning |
|---|---|
| `on` | The setting that says whether it's on, such as `fork:bar.jellyfin.enable`. |
| `opt_in` | `true` for a module that gives a permission. Only its own name turns it on: no preset has it, `everything` included. Its `pkgbuilds` are removed once it's off, and by `uninstall`. The only one is [One password per update](updates-password.md). |
| `uses` | The account or server of yours it needs, in Markdown, for the README's module tables. `python3 scripts/readme_modules.py` writes those from the manifests. |
| `packages` | Packages from Arch's repos. |
| `pkgbuilds` | Folders of `packages/arch` whose PKGBUILDs `install` builds. |
| `[[files]]` | `path` under `dots/`, `mode` and `except` (paths left out). `sync` makes it the same, removing what the repo doesn't have; `update` copies and removes nothing; `soft-backup` leaves a file you changed and puts the new one beside it as `.new`; `skip-if-exists` copies it only once. |
| `[[check]]` | What `doctor` checks: `kind` (`package`, `font`, `submodule`, `bus-name`, `command`, `file`, `http`, `status-page`, `auth`) and `label`, with the kind's own keys. |

An `[[ask]]` has `name`, `to` (where the answer goes: `fork:<key>`, `end4:<key>`, `keyring:<account>` or
`file:<fork key>`), `label`, and may have `help`, `example`, `pattern`, `optional`, `unless` (another of the module's questions, whose answer does in place of this one's), `with` (one
without whose answer this isn't asked) and `list`. A `[[setup]]` step's
`run` is one of `venv`, `font`, `groups`, `kernel-module`, `service`, `gsettings` and `kconfig`, and its `when` is
`install`.

## Where dots differs from the standard

- `install` refuses on `doctor`'s errors except those it puts right itself (packages, fonts, services, a key not
  set yet, the session bus and the keyring), where the standard names every error: they are what install is for, and
  homeserver's `up` likewise checks only after its own setup steps have run.

- The standard's `extras` and `recommends` keys aren't read, as no module has optional parts and none works better with
  another. A manifest with one is refused as an unknown key, so the first module that needs one brings the CLI's
  support with it.
