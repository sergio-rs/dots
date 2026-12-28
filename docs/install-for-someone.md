# Installing the fork for someone

The guide an agent follows to install this desktop for a person.

When a person asks you to install this desktop on their computer, `bin/dots` does it; [cli.md](cli.md) is its
reference. Every choice and every answer is theirs: you run the commands and ask the questions.

1. Check the machine: Arch Linux (`pacman` is there), a normal user who can use `sudo`, and `git` and Python 3.11 or
   newer. Run everything as that user, never as root or with `sudo` in front: dots refuses, and asks for `sudo`
   itself where it needs it.
2. Get the checkout with its submodules, before anything else: `git clone --recurse-submodules -b stable <url>`
   (the last release), or `git submodule update --init --recursive` in a checkout that is already there (it does
   nothing where they are set up). `install` refuses without them.
3. Ask the person what they want. `bin/dots --json modules` lists the modules and `modules/presets.toml` the
   presets; tell them each preset's title and tagline, and let them pick one, or the modules they want. Then
   `bin/dots --json init --preset <name>` (or `--modules a,b`) saves the choice and lists in `unanswered` and
   `optional` the questions only they can answer, each with its `label`, `help`, `example` and the `fix` that
   answers it. A first run with `-y` and neither flag takes the recommended preset.
4. Ask the person each open question that isn't a secret, in its `label`'s words, with its `help`, and save each
   answer with `bin/dots config set <key> <value>`. Leave the secrets (`"secret": true`: API keys, tokens) for step
   7: they go to the keyring, which isn't there until the desktop is installed and running.
5. Never invent an answer. No made-up address, no placeholder, no key generated to fill the gap: what the person
   doesn't know or doesn't give stays open, and `doctor` lists it with the command that answers it later. Never
   put a secret in a command's arguments or in what you write, and never print one back.
6. `bin/dots --dry-run install` shows what install will do; tell them, then `bin/dots install`. It refuses while
   `doctor` finds an error it can't put right itself, such as an address not set yet or one that doesn't answer, and lists
   each with its `fix`: go back to step 4 for those. Add `--force` only once the person has said to install with them
   still open. It needs `sudo`'s password, which only the person types: run it where they can type it (their own
   terminal) unless `sudo` already works without one. Without a terminal it never waits for a password; the step fails and says so. A run that
   stops carries on from where it did when it runs again: fix what its message (and its `fix`) says, then run it
   again. If it stops at the same step twice, or with nothing to fix, stop and tell the person what it said.
   Where nothing starts a login session (a container), the GTK settings have no session bus to write to: run it
   as `dbus-run-session -- bin/dots install`. Outside the desktop's own terminal `dots` is `bin/dots` in the
   checkout. Then the person logs out and chooses Hyprland on the login screen, or, where there is none, logs in
   on the console and runs `start-hyprland`.
7. In their Hyprland session, have the person answer each secret themselves in their own terminal with
   `dots config set <key> -`, which hides what they type (`dots init` asks all that's still open). A secret
   that is already set is refused; only the person changes it, adding `--replace` (`--restore` brings the old one
   back). Finish with
   `dots doctor` and tell them what it found, each problem with its `fix`. Before that login, or outside it (over
   SSH, in a container), the keyring's check fails, as nothing runs there to answer it.
