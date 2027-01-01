# Working in this repo

A Quickshell desktop shell on Hyprland: end-4's shell as the technical base, with the Pixel's look
(Material 3 Expressive). Before building or changing UI, read DESIGN.md, then the files it points to
for what you touch. A change that adds or alters motion is also reviewed against Emil Kowalski's rules
before its pull request (the `review-animations` skill; docs/agent-reference.md says how without Claude Code). ARCHITECTURE.md says where each thing lives and
how to add a module.

This file holds what an agent needs on every task. The rest is in `docs/agent-reference.md`: open the
part you need when you try a worktree in the running shell, remove a worktree, cherry-pick from end-4,
or wonder what the offscreen harness can test. To install this desktop for someone, follow
`docs/install-for-someone.md`.

## Tests

- `python3 tests/run.py <word>` runs the test files whose name has the word. Per commit, run only the
  file for the area you changed; CI runs the whole suite on the pull request.
- A red test is a real signal, and so is one the summary lists as flaky. Never delete or weaken a
  failing test.
- After two failed attempts at making a behaviour observable in a test, stop and give the user a
  checklist to check it in the running shell.

### What not to test

What the offscreen harness can't see (scrolling, layout, heights), QML source text, or what the code
already says. A click, a hover fill, a menu opening and what a service was asked are observable: test
them.

## The running shell is the user's

`.claude/hooks/guard-desktop-input` refuses an agent's commands that would, in Claude Code, Codex (once you trust the
repo's hooks: `/hooks`) and OpenCode; with any other agent this rule is all there is. Never move the user's pointer, type, or restart or relink the running shell unasked (`bin/dots dev
live`, `bin/dots restart`). What only the real shell shows, the user checks: list it in the pull
request under "To check live", and the merge waits for it. CI reads the description
(`tests/pr_body.py`): that list, a "No test:" line when QML changes without a test, a "Docs:" line when a new module,
setting, shortcut or command changes no Markdown, and a "README video:" line when a surface changes: which section of the
README's tour (`demo/tour/tour.toml`) is out of date, or why none is.

## What's end-4's and what's the fork's

Restyle end-4's UI in his own files. `tests/test_token_lint.py` fails on any literal colour, radius,
gap or duration: use the tokens. Hyprland changes go in `hypr/custom/*.lua`, except
the shortcuts, which are all in `hypr/hyprland/keybinds.lua`. The fork's settings are
in `ForkConfig` (`fork.json`). His fixes are cherry-picked, never merged whole.

Every text the shell shows goes through `Translation.tr()` and has its Spanish in
`translations/es_ES.json`: `python3 tests/run.py translations_lint` says what to add.

### Two styling traps

- `Tokens.seeThrough.*`, and end-4's `Appearance.colors.colLayer0` to `colLayer4` and
  `colSurfaceContainer*`, carry the shell's transparency. A floating card (a menu, a toast) or a colour that fades or
  masks needs the solid `Tokens.color.*` (`Appearance.m3colors.m3*`), or whatever is behind it
  shows through.
- Don't rotate a `MaterialSymbol`: a glyph turns about its line box, not its own centre, and
  wobbles. For a spinner, use `LoadingIndicator` (a short wait) or `SpinnerRing` (a long one), which share one
  clock (`SpinnerClock`), as a looping animation would redraw the whole sidebar every frame.

## Git

- Git is the changelog: read a file's history before changing it.
- Each task works in its own worktree on a branch off `main` (`feat/<topic>`,
  `fix/<topic>` and so on), never in `~/dots-hyprland` itself.
- Open the pull request yourself: `git push -u origin <branch>`, then `gh pr create --repo
  "$(git remote get-url origin)" --base main` (`gh` picks end-4's repo otherwise). Never
  merge, and never push to `main`.
- Before you finish, have the change reviewed by something that didn't write it, given only the task
  and the diff.
