# Agent reference

The longer notes behind `AGENTS.md`: details and rarer procedures. `AGENTS.md` is what every task reads (`CLAUDE.md` is a link to it, for Claude Code); this file is opened by section.

Before building or changing UI, read DESIGN.md and the files under docs/design it points to for what you touch.

The look is the Pixel's (Material 3 Expressive), on end-4's shell as the technical base; DESIGN.md's "Visual
language" says how components are built and how they move. A change that adds or alters motion (an animation, a
transition, a hover or a press) is also reviewed against Emil Kowalski's rules before its pull request. His skills are plain text
at [github.com/emilkowalski/skills](https://github.com/emilkowalski/skills): with any agent, or none, read
`review-animations` there and go through the diff with it, best in a reviewer given only the task and the diff. In
Claude Code they are a plugin that `.claude/settings.json` turns on here (`/plugin install emil@emilkowalski`
where it isn't offered); a person starts its `/emil:review-animations`, and an agent uses the `review-animations`
skill where it's installed. They are written for the web,
so take their rules (curves, durations, what to animate, interruption) and not their CSS. After a session that
corrected the design, `/emil:learn-taste` turns the corrections into rules in docs/design; keep those files' form for them
(the rule and its why; who asked and when goes in the commit).

## Installing the fork for someone

When a person asks you to install this desktop for them, follow docs/install-for-someone.md.

## Tests

`tests/` holds Python `unittest` suites. Most of them start an isolated, offscreen Quickshell
(`qs` with `QT_QPA_PLATFORM=offscreen`) per test, so `tests/run.py` runs each test in a process of
its own, several at a time (half the cores, at least 4 and up to 12; more on CI's 2 cores was no
faster, and its shells timed out): one file takes about as long as its slowest test (under 30s).
A shell start is most of a test's cost, and CI is CPU-bound, so a class whose tests only read what
one shell logged runs it once: it defines `run_once` (`tests/shell_harness.py`) instead of running
the harness in `setUp` (a `setUpClass` of its own ends with `super().setUpClass()`), and `run.py`
runs the class in one process. Use it for any new such class. A run
has an `XDG_RUNTIME_DIR` of its own, as each Quickshell leaves a folder there, in memory, that nothing
else removes. A harness's shell gets neither of the desktop's D-Bus buses (CI has none): a test that needs a
player or a notification brings a session bus of its own (`bar_fakes.private_bus`). A harness that
measures the bar reads until two reads agree, not once at a fixed time from the start, and reads what fades in
after its fade, not on the tick its data comes: on CI's loaded cores either read came early.

- **Per commit**, run only the file for the area you changed:
  `python3 tests/run.py todo` (matches any part of the file name; a word no file name has picks
  the tests whose name has it).
- **Once a branch is ready, open a pull request** into `main` on the fork (see "Pull
  requests" below): CI runs the whole suite on it while the user checks the change live, so don't
  run `python3 tests/run.py` in full yourself as well. Run it locally only when CI can't (it's
  down, or minutes are out), or to reproduce a CI failure (about 70s).
- A red test is a real signal. Read its state dump before blaming the harness.
- A test that fails is run once more, if no more than 5 failed (more is breakage, and they all
  fail as before); one that passes then doesn't fail the run, but the summary lists it as
  **flaky**, with the output of the attempt that failed, and on CI each is a "Flaky test" warning
  annotation on the run and the pull request's checks. So a green run can still hold one: look for
  them, and treat a test listed there, above all one your change touches, as a bug to fix rather
  than noise.
- GitHub Actions runs the whole suite and gitleaks over the history on each pull request and each
  push to `main`, in the `tests` job (`.github/workflows/ci.yml`: Arch, with Quickshell and the Qt
  modules the shell imports, as a plain user, in one job). It skips the push a pull request merged
  on GitHub makes (its merge commit, or a squash titled "… (#N)"), whose own run already checked
  it; a draft, until it's marked ready; a pull request that changes only Markdown files, which the
  `docs` job below checks; and a pull request's older run once a newer push comes. Push a branch
  once it's ready rather than after each commit. A QML import the shell gains needs its Arch
  package added
  there too. A `docs` job runs the private-terms test first; a change only to Markdown files gets
  nothing else. A pull request can't be merged until `tests` passed or was skipped that way.

### What not to test

- **Scrolling, layout or height changes in QML** (streaming text growing, rows re-measuring, the
  view following content). A harness that hosts the QML in a bare `Item`, with no window, runs no
  frame pass, so the transcript's Column never measures its rows and its `contentHeight` never
  moves on its own. These tests can't really pass or fail.
  Don't write new ones. Ask the user to check the behaviour in the running shell instead.
  A test that reads row widths runs the item in a `FloatingWindow`: there layouts do run their
  polish pass, and a width read a step later is the real one (`tests/test_sidebar_read_watch_qml.py`).
- **QML source text.** Don't assert that a file contains a string. Those tests break on every rename
  and catch nothing. Test the loaded behaviour, or don't test it.
- **What the code already says.** A token's value, a constant read back, a mock that does the work,
  or an expected value computed the way the code computes it. Before adding a test, name the
  behaviour, a credible mistake it catches, and where its expected value comes from if not the code.
- **The same case again.** Another screen width or bar edge is a new case only if the harness logs
  something different there; diff the two runs before adding (or keeping) one.

Never delete or weaken a failing test to turn a run green.

What offscreen loading *is* good for: a panel loading at all (missing imports, duplicate
bindings, out-of-scope names), plain property state and model-driven appends
(`tests/test_home_sidebar_qml.py` loads the left sidebar's tabs this way).

### Stop after two attempts

If two attempts at making a behaviour observable in a test have failed, stop. Don't add a third
probe, stage or harness tweak. Instead, tell the user in one message:

1. That the behaviour can't be observed from the test, and why.
2. What the tests do cover and what is left unverified.
3. A short numbered checklist of what to do in the running shell and what to look for.
4. What a useful report looks like (which case, what they did just before, what happened instead).
5. Whether they want to check it themselves or have you drive it with computer use. Never move
   their cursor unasked.


## Checking without touching the desktop

The user's mouse, keyboard and screen are theirs, and they may be watching something. For what
only the real shell shows, ask the user to look (the checklist above).
`.claude/hooks/guard-desktop-input` refuses direct `ydotool`, `wtype` and cursor moves. It reads
the command's text, so it stops habit, not intent: don't work around it.

## Trying a change in the running shell

The running shell reads `~/.config/quickshell/ii`, a link to a checkout's
`dots/.config/quickshell/ii` (normally `~/dots-hyprland`'s). Only one checkout is live at a time,
and the user may be trying another task's, so **ask the user before moving it**.
`bin/dots dev live` says which checkout is live. `bin/dots dev live <worktree>` points the link at
a worktree and restarts the shell from Hyprland, so it doesn't inherit your session's variables
(`bin/dots restart` does only the restart). Both refuse while the screen is locked, and
`--dry-run` shows what they would do. Once the user has checked it, `bin/dots dev live main`
points it back at the main checkout, always before removing a live worktree and before merging.
`keybinds.lua`, the `hypr` scripts and `hypridle.conf` are copies in `~/.config/hypr`, outside the
link: copy a changed one there to try it.

Commit once the user has checked it in the running shell, not before.

## The shell's own parts

ARCHITECTURE.md has the whole shell in short and the map of its files. This is the detail of the parts with the most to
know.

The left sidebar (`modules/ii/sidebarLeft/`, Super+B) is end-4's window with the fork's tabs:
Read, Watch, Music, Photos, Documents, Home and GitHub (`HomeSidebarContent.qml`, in place of end-4's Intelligence, Translator and
Anime, which are gone). Each tab's page is its folder's entry file
(`read/ReadTab.qml`, `watch/WatchTab.qml`, `music/MusicTab.qml`, `photos/PhotosTab.qml`, `documents/DocumentsTab.qml`, `home/HomeTab.qml`, `github/GithubTab.qml`);
`services/LeftSidebar.qml` says which one shows, and opens the sidebar on a tab for the bar's pills, Super+Y (Read),
Super+M (Music), Super+H (Home) and `qs ipc call sidebarTab open <read|watch|music|photos|documents|home|github>`. Photos is Immich's
On this day, latest photos and albums (`services/Immich.qml`, through `library.py photos`): a photo or a memory opens
full screen (`photoFullscreen/`), an album as a page of the tab whose photos come a page at a time (`library.py album`), and a video plays in
mpv (`library.py photo-play`, which hands mpv the key through a pipe, as its arguments are anyone's to read); the Photos card opens a photo in a viewer of its own first (`PhotoViewer.qml`). Both copy it, save its original into
Pictures and mark it a favourite, the one write to Immich (its key needs asset.update, and asset.download to save). Home is `homeAssistant.sections` (fork.json) as rows by
domain (`modules/ii/home/HomeSection.qml`, shared with the Home card), its attention sections pinned on top. A camera's `live`
video (`HomeLive.qml`) is fetched and decoded by `homeserver.py ha-live`, which hands Qt's player a pipe of raw pictures: the
stream's address holds a token, and Qt logs any address it opens; and Qt decoding in the shell holds it still each time a video starts or ends. A decoder that fails is passed over until the shell restarts. While hyprlock covers the session
(`lock.useHyprlock`, or `lock.sh` when the shell doesn't answer) the shell doesn't know it's locked, and a camera left open goes on playing under it. Read and Watch are Kavita's and Jellyfin's whole
lists, and the Reading and Watching pills' cards (`ReadingPopup.qml`, `WatchingPopup.qml`, on `MediaCard.qml`) their
glances, as the Photos pill's card (`PhotosPopup.qml`, On this day and the latest photos) is Photos'; all are built from the bar's popup
pieces (`PopupSection`, `PopupRow`, the library's `CoverRow`), with one item menu (`ItemMenu`, its
entries in `bar/library/MediaMenus.qml`), so they look and act alike. A manga opens in the shell's reader: `Reader.read`
(`services/Reader.qml`) is the one way in, `modules/ii/reader/` draws it in the tab or its window, and
`scripts/homeserver/kavita_reader.py` brings the pages (at most 1 GB on the disk, `~/.cache/quickshell/media/reader`) and
writes the progress by the rules it lists; pages Kavita hasn't been told of wait in `~/.local/state/quickshell/user/reading`.
`Reader.read` opens a book in KOReader through `scripts/homeserver/koreader.py`, which says how it's set up; its settings, and
the patch it runs with, are in `~/.local/state/quickshell/user/koreader`. If a KOReader update makes it stop as it
starts, the first to look at is that patch, `1-not-a-kobo.lua`: Arch's `hwdetect` package has the file KOReader knows a Kobo by.
A document opens as a page of the Docs tab (`documents/DocumentPage.qml`), read there: `services/DocumentReader.qml` keeps
`scripts/homeserver/paperless_reader.py` running while it is open, which brings the file and draws the pages near the view with poppler.
Its edit (`DocumentForm.qml`, `DocumentPicker.qml`) is a draft in `services/DocumentDraft.qml` that holds only what was changed;
`Documents.show` puts the values everywhere the document is, and answers asked for before the write don't undo them. Another address drops all of it.

- Staying up: `hypr/hyprland/scripts/keep-shell.sh` runs the shell at login, for Ctrl+Super+R and for `bin/dots restart`,
  and again when it dies. Quickshell comes back by itself only from a crash, and Hyprland (0.57) can cut off a busy shell
  when a screen goes, which just ends it. After 1, 2, 4, 8 and 16 s, for a shell that keeps dying within a minute, it stays
  closed. One asked to stop (`qs kill`, `killall`) does too. One keeper runs per config: a new one ends the last and
  its shell, also a shell whose keeper was killed on its own.
- The lock: while it's on, `LockScreen.qml` keeps what each screen hid in the session's folder (`shell-lock`, there from the
  moment the lock is asked for until the workspaces are back), so that the next shell takes back a lock of its own and
  nobody else's. A screen gets its own back late (after `hyprctl` failed, or another locker opened the session) only if it still
  shows the hidden one, as the user may be working by then. Hyprland lets a second locker replace the first and tells neither, so a locked shell asks each second
  whether the session is still locked. hypridle's lock step (`lock.sh`) gives the shell 2 s, then starts hyprlock.
- Keep awake (`services/Idle.qml`): off, while agents work, or always. Both hold the Wayland idle
  inhibitor (`services/IdleInhibit.qml`, its window apart as it can't exist offscreen), which stops
  the lock too: Always (the right sidebar's Keep awake toggle) for good, while agents work (its Awake for
  agents toggle, `AgentsAwakeToggle`) as long as this PC's coding agents are at work (`services/Agents.qml`) and five minutes
  after the last one, holding the lid while plugged in as well. hypridle's suspend step (`hypr/hyprland/scripts/idle-suspend.sh`) asks the shell
  (`qs ipc call idle timedOut`), suspending by itself on anything but the answer.
- The bar's GitHub card (`services/Github.qml`, `modules/ii/bar/github/`) is personal only:
  the open pull requests in the signed-in account's own repos (`user:@me`, so never a work org's)
  and those waiting on its review (`excludedOwners` leaves the orgs out of the search itself, as
  one that needs SSO fails it, and `excludedRepos` a work repo on the personal account; both
  lists only in the user's `fork.json`, empty by default), and this month's Actions minutes against
  `bar.github.includedActionsMinutes` (the billing API; gh needs the `user` scope, or the popup
  says how to add it). It opens from the GitHub pill, which shows while any is open, with a red
  dot on its icon while one of your own has checks failing and an amber one while they run; while
  one's checks run, the pull requests are refreshed every minute until they end.
- The left sidebar's GitHub tab (`modules/ii/sidebarLeft/github/`) lists the same pull requests, from the same service, so
  what is excluded never shows there either. A click on the pill or a row opens it; one's page (`services/GithubPull.qml`)
  is a single GraphQL question to `gh`, its files' changes one more, asked as the first file opens, and a failed
  check's log another. What is held is capped there (2,000 lines of a file, 500 characters of a line, the last 400
  lines of a log), and everything GitHub sends is drawn as plain text and given to `gh` only as arguments. What can be
  done to one is `Github.actions`, shared by the row and the page (`GithubPrActions.qml`). On the fixture the
  pages come from `FixturePull.qml` and an action ends well without asking anything. Test with a stand-in for `gh`
  (`tests/test_sidebar_github_qml.py`), never the real one: a merge there is a merge.

### What's end-4's and what's the fork's

end-4's shell is the technical base, and all of its UI moves to the Pixel's design (DESIGN.md's
"Visual language"). Restyle his UI in his own files, rather than in a copy beside them, so there is
one button, one dialog and one list to keep, and a fix of his lands where it's used. A widget of the
fork's own still goes in a file of its own.

`tests/test_token_lint.py` reads every QML file, his too, and tolerates nothing: an end-4 colour
or rounding, a literal colour, radius, gap, margin or padding, or a duration of its own fails the
run. A cherry-pick of his that brings one ports it onto the tokens in the same commit.

end-4's main is never merged whole any more: his useful fixes
are cherry-picked, one commit at a time, onto a branch off `main` like any other change.
`bin/dots dev upstream --fetch` lists his commits to the shell, Hyprland and the Arch packages since
the last one reviewed (`cli/upstream.toml`); once you've gone through them, cherry-picking what's
worth having and porting it onto ours where it conflicts, `--mark-reviewed COMMIT` moves that on.
His Arch packages are in `sdata/dist-arch` and ours in `packages/arch`, so a cherry-pick of one
leans on git's rename detection; check that the change landed in `packages/arch`. When it's
published, it becomes a repo
of its own (not a GitHub fork), starting from one squashed commit and crediting end-4 and Caelestia
under GPL-3.0.

Where the fork's code still sits apart from his:

- Settings: `ForkConfig` (`modules/common/ForkConfig.qml`) holds the fork's keys, in
  `~/.config/illogical-impulse/fork.json`; end-4's `Config.qml` holds only end-4's. The Bar
  page's fork rows are `ForkBarSections` and `ForkWeatherSettings`, in
  `modules/common/widgets`: the settings app runs as its own Quickshell, which only knows the
  types of folders its files import, so a component beside a page in `modules/settings` isn't
  found (`tests/test_settings_pages_qml.py` loads every page).
- Bar popups: `PopupFrame` (end-4's `StyledPopup` is gone). The to-do: `Vikunja` and
  `VikunjaBoard` (end-4's `Todo` and `TodoWidget` are gone).
- Hyprland: `hypr/custom/*.lua`, never `hypr/hyprland/*.lua`. `hl.bind` adds a bind next to any
  on the same chord, and both fire, so to take over one of end-4's chords, `hl.unbind` it first. A module's key is
  bound only while `services/ShellKeys.qml` says the module is on.
- Bug fixes to end-4's code stay here: with his fixes cherry-picked rather than merged, there's no
  merge conflict to save, so no patches go to him. Config.qml carries two such fixes (`blockWrites`
  and `notifications.forceMonitor`); a cherry-pick of his that touches them keeps ours.

### Two styling traps

- `Tokens.seeThrough.*`, and end-4's `Appearance.colors.colLayer0` to `colLayer4` and
  `colSurfaceContainer*`, carry the shell's transparency. A floating card (a menu, a toast) or a colour that fades or
  masks needs the solid `Tokens.color.*` (`Appearance.m3colors.m3*`), or whatever is behind it
  shows through.
- Don't rotate a `MaterialSymbol`: a glyph turns about its line box, not its own centre, and
  wobbles. For a spinner, use `LoadingIndicator` (a short wait) or `SpinnerRing` (a long one), which share one
  clock (`SpinnerClock`), as a looping animation would redraw the whole sidebar every frame.

## What was done before, and why

Git is this repo's changelog: each pull request's commits say in their bodies what changed and
why. Before changing a file, read its history:
`git log --no-merges --date=short --format='%h %ad %s%n%n%b' -- <path>` (`-n 10` for the latest
only). A pull request is squashed into one commit, whose title ends with its number, `(#N)`:
`gh pr view N -R "$(git remote get-url origin)"` has its discussion. The history starts with one commit that holds
end-4's work and the fork's up to 28 December 2026; `NOTICE.md` says which commit of his it is built on, and his own
history is in end-4/dots-hyprland.

## Working in parallel

Several agents may work on this repo at the same time, often on the same area,
each started from whatever app the user is in. They must not share a checkout.

- Each task works in its own git worktree, on a branch off `main`, in `~/dots-hyprland.worktrees/<topic>`. The branch is named for the
  kind of change, the usual way: `feat/<topic>`, `fix/<topic>`, `refactor/<topic>`,
  `docs/<topic>`, `test/<topic>` or `chore/<topic>` :
  `git worktree add -b feat/<topic> ~/dots-hyprland.worktrees/<topic> main`, unless
  the app you're in has its own way to make worktrees.
  A new worktree has an empty submodule (end-4's shapes);
  `python3 tests/run.py` sets them up on its first run, recursively.
- If your `cwd` is already a linked worktree of this repo, whatever made it, that already
  satisfies the rule above; don't make a second one. `git rev-parse --show-toplevel` names it: if that's
  anywhere other than `~/dots-hyprland` itself, you're already in one.
- If that worktree looks wrong (no `AGENTS.md`, or history stopping well short of what this file
  describes), fix it in place rather than starting over elsewhere: rename
  its branch (`git branch -m <old-name> feat/<topic>`) and reset it onto the right base
  (`git reset --hard main`). If you're not sure that's safe, stop and tell the user
  instead of quietly creating another worktree next to it.
- Stay in your worktree: edit, test and commit there. Leave `~/dots-hyprland` itself (the main
  checkout) to the user.
- Push your branch to `origin` and open its pull request yourself once it's ready (below); don't
  merge it, push to `main`, or remove the worktree: merging is the user's
  call.

### Pull requests

Changes reach `main` through a pull request on the fork, `origin`,
so CI runs on them before they land. The user is the only maintainer; the pull request is there
for its checks and its diff, not for anyone else's review.

- `gh` picks end-4's repo here by itself (it's `upstream`), so always pass
  `--repo "$(git remote get-url origin)"` (gh takes the remote's URL): `git push -u origin <branch>`, then
  `gh pr create --repo "$(git remote get-url origin)" --base main --fill` (or a title and
  body of your own: what changed and why, and what the user should check live). Never open one
  on end-4's repo, and never push to `main`.
- Then say so, with its link, and watch its checks (`gh pr checks <N> --repo
  "$(git remote get-url origin)" --watch`). A red check is yours to fix on the same branch.
- Merging is the user's word, every time: they merge it (from GitHub), or
  tell you to (`gh pr merge <N> --repo "$(git remote get-url origin)"` with the repo's usual way).
  Once it's merged, point the live link back (`bin/dots dev live main`) if it was on the worktree,
  and fast-forward the main checkout only if it is clean and on `main` (`git -C ~/dots-hyprland pull
  --ff-only`, then `submodule update --init --recursive`, as a pull doesn't fetch a submodule it
  brings); otherwise leave it to the user.
- The README's video isn't recorded again for each change. The "README video:" lines say what it lacks, since its last
  recording: `gh pr list --repo "$(git remote get-url origin)" --state merged --limit 200 --search "merged:>YYYY-MM-DD"
  --json number,title,body --jq '.[] | "\(.number) \(.title): " + (.body | scan("(?i)README video\\W*:[^\n]*"))'`. When a few have
  gathered, or a new module has nothing in it, offer the user to record it (the `readme-video` skill).

### Trying a worktree's change in the running shell

There is one running shell, so only one task's change is live at a time: see "Trying a change in
the running shell" above. Ask first, link the worktree, and point it back once the user has
checked it.

### Removing a worktree

Only when the user asks, and once its branch is merged. Plain `git worktree remove` refuses any
worktree whose submodules are set up, which is every one the tests ran in (`tests/run.py`
fetches them), even with nothing changed. `--force` gets past that, but it also skips the check
for uncommitted work, so make that check yourself first. Both of these must print nothing:

```sh
git -C <worktree> status --porcelain --ignore-submodules=none
git -C <worktree> submodule foreach --quiet --recursive 'git status --porcelain'
```

Then remove it and its branch:

```sh
git worktree remove --force <worktree>
git branch -d <branch>
```

If either check prints anything, stop and tell the user what is left rather than forcing.

The branch on GitHub is deleted when its pull request merges (the repo's `delete_branch_on_merge`), so there is nothing to delete there: after removing the local branch, `git fetch --prune origin` drops the stale ref. Don't offer to delete remote branches.

### Worktrees an app made

Whatever app made the worktree, it must be off `main` (see above). Before a live
worktree goes, run `bin/dots dev live main` (see "Trying a change in the running shell").

### Other agents and review

Most tasks here are one connected area (the shell's QML, its services, the bar and sidebars), so do the
work yourself. Hand implementation to another agent only for pieces that touch different files,
each in a worktree set up as above, and do the live check and the wrap-up yourself.

Before you finish, have the change reviewed by something that didn't write it, given only the task
as the user stated it and `git diff main...`, not your reasoning. Fix what holds up, and
tell the user what it found, and what you left and why. If your brief says the agent that started
you does the review, test and commit instead, then stop before you push and report that the review
is still to come; open the pull request once that agent or the user says to go on.
