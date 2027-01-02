<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo-light.svg" alt="dots" height="72">
  </picture>
</h1>

A desktop for Arch Linux on [Hyprland](https://hypr.land): a bar, two sidebars, a launcher, notifications, a lock
screen and a settings app that belong together, in the look of a Pixel phone (Material 3 Expressive) and in colours
taken from your wallpaper. If you run your own servers, your books, films, music, photos and home are a click away in
the same bar.

It is built with [Quickshell](https://quickshell.org) on
[end-4's dots-hyprland](https://github.com/end-4/dots-hyprland) ("illogical-impulse"), redesigned and extended.

![A tour of the desktop: the cards that open from the bar; the left sidebar with books, films, music, photos, documents and the home; the song, passwords, calendar and updates; the right sidebar; windows moved from the keyboard; a new wallpaper changing the colours; coding agents; and the installer](docs/images/tour.webp)

The tour is made with the real shell and no real account. The films, music, books and manga in it, and the wallpaper,
belong to their owners and don't come with the desktop. The film that plays is
[Sintel](https://durian.blender.org), © Blender Foundation ([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)),
shortened. The cat's camera is a 3D scene, not a real one. The website the agents work on is its author's own; the rest
is invented.

![The desktop with the left sidebar open on Read: books in progress, and the whole library under them](docs/images/desktop-read.webp)

![The desktop with the right sidebar open: sliders, quick settings, notifications, and a calendar with the day's events](docs/images/desktop-right.webp)

In these two, the books are in the public domain and the rest is invented: `bin/dots demo` draws them.

## What you need

- Arch Linux, with your own user account that can use `sudo`.
- A graphics card that runs Hyprland (see [Hyprland's wiki](https://wiki.hypr.land) for NVIDIA).
- About 5 GB of free disk, and up to half an hour: it builds part of the desktop on your computer.
- `git` and Python 3.11 or newer: `sudo pacman -S --needed git python`.

## What install changes

- It copies its settings for Hyprland, the shell and the apps you choose into `~/.config`. What it replaces is kept
  in a backup folder, and it says where.
- It installs packages, some from the AUR, and changes a few system settings: groups for your user, services, and
  GNOME's and KDE's look.
- The keyboard layout becomes US with AltGr for accents. Pick yours in the welcome window, or later in Settings
  → General → Keyboard layout.

`bin/dots --dry-run install` lists every step and changes nothing.

## Install

Open a terminal and run these one at a time, as your normal user (not with `sudo` in front):

1. Download it, with the parts it borrows from other projects. The address is behind the green **Code** button on
   this repository's page:

   ```sh
   git clone --recurse-submodules -b stable <the repository's address> ~/dots-hyprland
   cd ~/dots-hyprland
   ```

2. Choose what you want:

   ```sh
   bin/dots init
   ```

   It offers a few starting points. **Just the desktop** needs no server and asks one question, your city, which you
   can leave empty, and it's where the cursor starts. Press → to tick or untick parts. Then it asks what only you
   know, such as the address of your film server. Leave empty what you don't know yet, and every key or password:
   those can only be saved once the desktop is running.

3. Install it:

   ```sh
   bin/dots install
   ```

   It asks for your password once. If it stops halfway, fix what it says and run it again: it carries on from where
   it stopped. It won't start while an address is missing or doesn't answer, and lists the command that fixes each;
   `bin/dots install --force` installs anyway.

4. Restart the computer and start the desktop. A freshly installed Arch has no login screen: log in on the text
   console and run the command below. If yours has a login screen, choose Hyprland on it.

   ```sh
   start-hyprland
   ```

   The first time something saves a key, a window asks you to choose a password for a new keyring: that is where
   your keys are kept.

5. Open a terminal (<kbd>Super</kbd>+<kbd>Return</kbd>) and check it:

   ```sh
   dots doctor
   ```

   It changes nothing, and lists what is missing with the command that fixes each. `dots init` asks what is still
   open, keys and passwords too.

Keep the folder you cloned: `dots` runs from it. To have an AI agent install it for you, point it at
[docs/install-for-someone.md](docs/install-for-someone.md).

## Shortcuts

<kbd>Super</kbd> and one key do what you use every day, and <kbd>Shift</kbd> does the same to a window, or a variant of it.
<kbd>Super</kbd>+<kbd>F1</kbd> shows them all. To start with:

| Keys | |
| --- | --- |
| <kbd>Super</kbd> | The launcher: your windows, apps, sums, web search, the clipboard |
| <kbd>Super</kbd>+<kbd>Return</kbd>, <kbd>E</kbd>, <kbd>W</kbd>, <kbd>C</kbd> | Terminal, files, browser, code editor: your default files and browser, or the first one it finds (install one, such as `firefox`) |
| <kbd>Super</kbd>+<kbd>B</kbd>, <kbd>N</kbd> | The left sidebar (once you have a module with a tab in it, such as Read or Home) and the right one |
| <kbd>Super</kbd>+<kbd>Y</kbd>, <kbd>M</kbd>, <kbd>H</kbd>, <kbd>J</kbd> | The left sidebar on Read, Music, Home and Server, each while its module is on |
| <kbd>Super</kbd>+<kbd>U</kbd> | Up to the bar: the arrows go along it, <kbd>Enter</kbd> opens a card and <kbd>Esc</kbd> goes back, then to your window |
| <kbd>Super</kbd>+<kbd>S</kbd>, <kbd>T</kbd>, <kbd>R</kbd> | Capture part of the screen: a picture, the text in it, or a video with sound (again to stop). <kbd>Shift</kbd> with S or R takes the whole screen |
| <kbd>Super</kbd>+<kbd>V</kbd>, <kbd>.</kbd> | What you copied before, and emoji |
| <kbd>Super</kbd>+<kbd>P</kbd> | Your passwords, while their module is on; with <kbd>Shift</kbd>, type a user name and password |
| <kbd>Super</kbd>+<kbd>Q</kbd>, <kbd>Space</kbd> | Close the window, float it |
| <kbd>Super</kbd>+<kbd>F</kbd> | Full screen; with <kbd>Shift</kbd>, maximise |
| <kbd>Super</kbd>+<kbd>←</kbd> <kbd>↑</kbd> <kbd>→</kbd> <kbd>↓</kbd> | Go to the window on that side; with <kbd>Shift</kbd>, move this one there; with <kbd>Alt</kbd>, change its size |
| <kbd>Super</kbd>+<kbd>1</kbd> to <kbd>0</kbd> | Go to a workspace; with <kbd>Shift</kbd>, send the window there. The wheel goes to the one beside, and <kbd>Tab</kbd> back to the last one |
| <kbd>Super</kbd>+<kbd>O</kbd> | Arrange your windows in a layout: for work, a film, two halves or a monitor, or one you saved. What is open moves there and only what is missing starts (videos need `mpv`) |
| <kbd>Super</kbd>+<kbd>L</kbd>, <kbd>I</kbd> | Lock, settings |

[docs/shortcuts.md](docs/shortcuts.md) says how to add your own, and has the lines for what has no shortcut until you give it one, such as
the scratchpad. If you update and already have your own on Super+S, T, R, G, P, O, U, Tab or Space, or on Super+Shift+S, R, P, Q, F or B,
both now run: put an `hl.unbind` before yours, as in `hl.unbind("SUPER + S")`.

## Modules

Everything past the desktop itself is a module, off unless you choose it. `dots modules` lists them. To
add one: `dots enable NAME`, then `dots init` for its questions, then `dots install`. To drop one: `dots disable NAME`,
then `dots install`.

<!-- modules: python3 scripts/readme_modules.py writes these tables from modules/*.toml -->
These work on their own:

| Module | What you get |
| --- | --- |
| Apps' look | Apps in the desktop's colours, and previews in the file manager |
| Keep awake | The screen stays on while you need it, and locks when you don't |
| Low memory | A job that needs too much memory slows the PC down instead of freezing it |
| Terminal and shell | A terminal and a friendly shell, themed like the desktop |
| Video player | A fast player (mpv) that can cut a clip or save a frame |
| Weather | The temperature in the bar, and the forecast in its card |
| Coding agents | Keep the machine awake while coding agents work |
| One password per update | An update from the bar asks for your password once, not at every step |
| Updates | The Arch and AUR updates waiting, with the kernel and drivers flagged; an AUR package updated on its own; how the last one ended, whether the PC needs a restart, and settings files to review |

These need an account or a server of yours:

| Module | What you get | What it needs |
| --- | --- | --- |
| DJ | Your playlists on a drive for rekordbox, and your recorded sets | The Music module |
| Documents | Your paperwork: what waits in the inbox and what came in lately | Paperless-ngx |
| Downloads | What's downloading, and when it's ready to watch | Sonarr and Radarr; Decypharr optional |
| Music | Your own music library, played from the sidebar, and the playlists and better copies on their way to it | Navidrome; Soulbeet to ask for more; a requests service of your own to follow playlists |
| Photos | Your photo library's memories, latest photos and albums | Immich |
| Read | Your books and manga, where you left off, and what you asked for: waiting for you, on its way or here | Kavita; a requests service of your own to ask for more |
| Watch | Your films and series, who's watching, and what you asked for: on its way, missing or here | Jellyfin; Seerr to ask for more; Sonarr and Radarr to say where it is |
| Calendar | Your day's events beside the clock, to add and change there with a CalDAV server | A CalDAV server (Radicale, Nextcloud), or Google Calendar and a Google Cloud key |
| Home | Your Home Assistant in the bar and the left sidebar | Home Assistant, and [the list of what to show](#home) |
| Passwords | Copy a password or a code without opening the vault | Bitwarden or Vaultwarden (sign in with `bw login`) |
| Server status | Your homeserver at a glance, and a ping when something's wrong | Uptime Kuma, with a public status page whose name `init` asks for; ntfy, Beszel and Backrest optional |
| To-do lists | Your tasks in the bar, and a board in the sidebar | Vikunja |
| GitHub | Your pull requests in the bar and the left sidebar: their checks, comments and changes | GitHub (sign in with `gh auth login`) |

<!-- /modules -->

Keys and passwords go to your keyring, never into a settings file.

### Home

The Home card stays empty until you list what it shows, by hand for now: `homeAssistant.sections` in
`~/.config/illogical-impulse/fork.json`. [demo/fork.json](demo/fork.json) has an example, with a title and the
entities of each section.

A camera shows a picture every ten seconds. To see it live in the left sidebar while its section is open, name the
camera to play as `live`, the same one or its sharper stream:

```json
{ "entity": "camera.living_room", "live": "camera.living_room_clear" }
```

### The lock screen

Under the clock it shows your next event's time, the music playing and which apps have notifications you haven't seen, never
what they say. The event's title stays hidden, as anyone in front of the screen could read it. To show it: Settings →
Interface → Lock screen → "Show the next event's title" (`lock.eventTitle` in `fork.json`).

## Your own changes

- **How it looks and behaves:** the Settings app, <kbd>Super</kbd>+<kbd>I</kbd>. Type what you want to change to find it.
- **Hyprland:** put yours in `~/.config/hypr/local/` (make the folder first: `mkdir -p ~/.config/hypr/local`), in a file
  named after what it changes: `keybinds.lua`, `rules.lua`, `general.lua`, `execs.lua`, `env.lua`, or `variables.lua`
  for your terminal, browser and editor. It is loaded last, so it wins, and updates never touch it. The settings
  offer no keyboard layout without Latin letters (Russian, Greek, Arabic), as on its own it can't type most passwords.
  Put one after a Latin one, which is on when you log in, with keys to switch, in `~/.config/hypr/local/general.lua`:

  ```lua
  hl.config({ input = { kb_layout = "us,ru", kb_variant = "altgr-intl,", kb_options = "grp:alt_shift_toggle" } })
  ```

- **How large everything is:** each screen's scale is chosen from how dense the screen is. On a laptop, Settings →
  Interface → "Display size" changes the built-in one's. A new size goes back by itself after 15 seconds unless you keep
  it, it wins over your own files without writing to them, and "As configured" removes it. For any other screen, add a
  rule with its name to the same `general.lua`. `hyprctl monitors` lists the names, and a larger scale makes everything
  larger:

  ```lua
  hl.monitor({ output = "DP-1", mode = "preferred", position = "auto", scale = 1.25 })
  ```

  If `~/.config/hypr/monitors.lua` (nwg-displays) names that screen, change its scale there instead: that file loads later,
  so it wins. Settings can't change a built-in screen that is off or a mirror, or that has a rule by its name (`eDP-1`)
  and a later one by its description (`desc:`), or a modeline by its description: leave one rule, by its name.

- **The video player (mpv):** put your options in `~/.config/mpv/local.conf`, which updates never touch: `panscan=1.0` fills
  the window by cropping, and `loop-playlist=inf` starts again at the end.

- **Workspaces:** with several screens, each has its own 1, 2, 3. To share one series out yourself, bind any numbered
  workspace to a screen in `~/.config/hypr/local/workspaces.lua` (or with nwg-displays), and yours are the only rules:

  ```lua
  hl.workspace_rule({ workspace = "1", monitor = "eDP-1" })
  ```

- **Most other files install copied** are replaced at the next update, and files you added to its folders may go;
  both are kept in the backup folder. For a few, yours stays and the new one is put beside it, ending in `.new`.

## Update and uninstall

```sh
dots update --check   # what a new version would change
dots update           # install it, only if its shell loads without errors
dots uninstall        # remove what install copied and put your files back
```

`dots uninstall` leaves the packages (`dots uninstall --packages` removes the ones it added), and the groups,
services and GNOME and KDE settings that install changed.
[docs/cli.md](docs/cli.md) is the reference for every command.

## If something goes wrong

Run `dots doctor --shell`: it checks the computer and loads the shell to look for errors. If that doesn't settle it,
open an issue with what it says and what you were doing.

## Working on it

- [AGENTS.md](AGENTS.md) has the rules for a change, for people and for coding agents, and
  [docs/agent-reference.md](docs/agent-reference.md) the details behind them.
- [ARCHITECTURE.md](ARCHITECTURE.md) says how it's put together, where each part lives and how to add a module.
- [DESIGN.md](DESIGN.md) has the design rules in short; [docs/design](docs/design) has each one whole, with its reason.
- `python3 tests/run.py` runs the tests, each in an offscreen shell of its own.
- Changes land on `main`, and reach `stable`, which people install and `bin/dots update` follows, with a
  release: `gh workflow run release.yml -f version=v1.0.0`. end-4's fixes come in one at a
  time with `bin/dots dev upstream`.

## Credits and licence

- [end-4](https://github.com/end-4/dots-hyprland) and his contributors, whose shell this is built on.
- [Caelestia's shell](https://github.com/caelestia-dots/shell), for parts that came through end-4's files.
- [Quickshell](https://quickshell.org), [Hyprland](https://hypr.land),
  [Material Symbols](https://fonts.google.com/icons) and
  [matugen](https://github.com/InioX/matugen).

GPL version 3 only (`GPL-3.0-only`, see [`LICENSE`](LICENSE)). This is modified code from end-4/dots-hyprland and
Caelestia's shell, both under GPL-3.0: it changes their files and adds its own. Code taken from other projects carries
its own notice, with licence texts in [`licenses/`](licenses/). Names and logos of apps and services belong to their
owners.
