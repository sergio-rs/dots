# Architecture

How the desktop is put together, where each part lives and how to add one. The rules for a change are in
[AGENTS.md](AGENTS.md), the look in [DESIGN.md](DESIGN.md), and each file's own header says how that file works.

`tests/test_architecture.py` keeps "The map" true: a new service, script or surface fails the run until it's listed
here, and so does a listed one that's gone.

## The parts

| Part | Where |
| --- | --- |
| The shell: bar, sidebars, launcher, lock screen, notifications | `dots/.config/quickshell/ii/` |
| Hyprland: `hyprland/` is end-4's (with every shortcut, in `keybinds.lua`), `custom/` the fork's, loaded after it | `dots/.config/hypr/` |
| The other apps' settings (kitty, fish, mpv...) | `dots/.config/` |
| `bin/dots`: installs, updates, checks and configures it all | `cli/` |
| What can be turned on, one manifest each | `modules/` |
| The Arch packages the desktop is made of | `packages/arch/` |
| The demo profile, and the README video's storyboard | `demo/` |

`dots install` copies all of `dots/.config/` it needs into `~/.config`. To work on the shell, make
`~/.config/quickshell/ii` a link to a checkout instead (move the installed folder away first): an edit there is then live,
and `bin/dots dev live CHECKOUT` moves the link to another. Hyprland's files stay copies.

## Inside the shell

`shell.qml` starts the services that must run from the first moment, then loads `panelFamilies/IllogicalImpulseFamily.qml`,
which lists every window. `settings.qml` and `welcome.qml` are apps of their own, in a process each.

| Folder | What it holds |
| --- | --- |
| `services/` | The data and the actions, a singleton each. They draw nothing |
| `scripts/` | What runs outside the shell: the network, the disk, anything slow |
| `modules/ii/` | The surfaces, a folder each; `home/` and `library/` are parts that cards and tabs share |
| `modules/common/` | What surfaces share: the design tokens, the settings files, `widgets/` |
| `modules/settings/` | The Settings app's pages |
| `translations/` | The texts in other languages |
| `GlobalStates.qml` | Which panels are open |

### From a server to the screen

```
server ──> script ──JSON──> service ──properties──> pill, card, tab
             ^                 ^                          |
          keyring          fork.json                      |
             └──────── the action asked for ──────────────┘
```

Documents, as an example:

1. `services/Documents.qml` reads the address from `ForkConfig` and runs `scripts/homeserver/library.py documents`.
2. The script reads the token from the keyring, asks Paperless and prints one JSON answer. The token reaches neither QML
   nor a command line.
3. The service keeps the answer in its properties, with its state (loading, failed, stale). `LoadState` holds that for a
   new service.
4. The bar's pill, its card and the sidebar's tab bind to those properties. None of them fetches.
5. A click calls a function of the service, which runs the script again to write.

### Where things are kept

| What | Where |
| --- | --- |
| end-4's settings | `~/.config/illogical-impulse/config.json`, through `Config` |
| The fork's settings | `~/.config/illogical-impulse/fork.json`, through `ForkConfig` |
| Keys and passwords | The keyring, service `illogical-impulse-bar`, an account per server, read by scripts alone. Two exceptions: Vikunja's token is in a file, and the Google Cloud key has its own entry, which `KeyringStorage` reads into the shell |
| What the shell remembers between starts | `~/.local/state/quickshell/`, partly through `Persistent`. What is pinned in the clipboard is in `~/.local/state/quickshell/user/clipboard/`, readable by its user alone |
| Covers, thumbnails and pages, but also the notifications' history and pictures on their way to a task | `~/.cache/quickshell/` |

### Colours

`scripts/colors/switchwall.sh` sets the wallpaper and has matugen make a palette from it. matugen writes the palette
through its templates (`dots/.config/matugen/`), `MaterialThemeLoader` loads the shell's, and `Tokens` names each colour
by its use. Widgets take colours from `Tokens`.

## The map

Paths are inside `dots/.config/quickshell/ii/`: `services/`, `scripts/` and `modules/ii/`. A service or script shows once,
under what it's mainly for: `homeserver/library.py` also serves Films, Photos and Documents, and
`homeserver/homeserver.py` also Films and Downloads.

| Area | Services | Scripts | Surfaces |
| --- | --- | --- | --- |
| Reading | `Library` `ReadLibrary` `Reader` `ReadRequests` | `homeserver/library.py` `homeserver/book_requests.py` `homeserver/requests_service.py` `homeserver/kavita_reader.py` `homeserver/koreader.py` | `reader` `library` |
| Films and series | `Jellyfin` `WatchLibrary` `Downloads` `WatchRequests` | `homeserver/jellyfin_player.py` `homeserver/media_requests.py` | |
| Music | `Music` `MusicRequests` `DjMusic` `MprisController` `SongRec` | `music/navidrome.py` `homeserver/music_requests.py` `music/djpull.py` `music/dj.py` `musicRecognition/recognize-music.sh` | |
| Photos | `Immich` | | `photoFullscreen` |
| Documents | `Documents` `DocumentReader` `DocumentDraft` | `homeserver/paperless_reader.py` | |
| Home and server | `HomeAssistant` `Homeserver` | `homeserver/homeserver.py` | `home` |
| Tasks and calendar | `Vikunja` `Agenda` `GoogleCalendar` `EventDraft` `TimerService` `DateTime` | `todo/vikunja.py` `todo/save-image.py` `homeserver/caldav.py` `homeserver/caldav_write.py` | |
| Passwords and keys | `Bitwarden` `KeyringStorage` `GoogleCloud` `PolkitService` | `vault/bw.sh` `keyring/try_lookup.sh` `keyring/is_unlocked.sh` `keyring/unlock.sh` | `polkit` |
| Coding and updates | `Github` `GithubPull` `Agents` `SystemUpdates` | `agents/pc-agents.py` `updates/apply.sh` `updates/system-signs.sh` | |
| Bar and sidebars | `LeftSidebar` `TrayService` `Weather` | | `bar` `sidebarLeft` `sidebarRight` |
| Launcher and windows | `LauncherSearch` `AppSearch` `TaskbarApps` `ShellPicker` `Emojis` `Cliphist` `WindowLayouts` `HyprlandData` | `clipboard/clipboard.py` `clipboard/links.py` `clipboard/texts.py` | `overview` `dock` `filePicker` |
| Sound, screen, network | `Audio` `EasyEffects` `Brightness` `DisplaySize` `Hyprsunset` `HyprlandAntiFlashbangShader` `Network` `BluetoothStatus` | | `onScreenDisplay` |
| Power and session | `Battery` `Idle` `IdleInhibit` `SessionWarnings` | | `lock` `sessionScreen` |
| Resources and widgets over the windows | `ResourceUsage` `ResourceApps` | `resources/apps.py` | `overlay` |
| Notifications | `Notifications` | | `notificationPopup` |
| Capture and translate | `Capture` | `videos/record.sh` `images/find-regions-venv.sh` `images/find_regions.py` `images/lens-search.sh` `images/screenshot-screen.sh` `images/text-color-venv.sh` `images/text_color.py` | `regionSelector` `screenTranslator` |
| Wallpaper and colours | `Wallpapers` `MaterialThemeLoader` | `colors/scheme_swatches.sh` `colors/switchwall.sh` `colors/applycolor.sh` `colors/generate_colors_material.py` `colors/scheme_for_image.py` `colors/code/material-code-set-color.sh` `thumbnails/thumbgen-venv.sh` `thumbnails/thumbgen.py` `thumbnails/generate-thumbnails-magick.sh` `images/least-busy-region-venv.sh` `images/least_busy_region.py` | `background` `wallpaperSelector` |
| Keyboard and input | `HyprlandKeybinds` `HyprlandXkb` `ShellKeys` `GlobalFocusGrab` `Ydotool` | `keyboard_layouts.py` `key_names.py` | `cheatsheet` `onScreenKeyboard` `screenCorners` |
| The shell itself | `Translation` `FirstRunExperience` `ConflictKiller` `SystemInfo` `HyprlandConfig` | `hyprland/hyprconfigurator.py` `demo/covers.py` `demo/library.py` | `gallery` |

`gallery` shows every shared widget in one window, and `demo/` fills the shell with invented data.

## Adding a module

A module is a feature someone can turn on. In the order that lets each step be tried:

1. **Its settings:** the keys in `modules/common/ForkConfig.qml`, off by default.
2. **Its manifest:** `modules/<name>.toml`, with the questions `dots init` asks, the server or account it `uses` and what
   `dots doctor` checks. The keys are
   in [docs/cli.md](docs/cli.md#modules).
3. **Its script:** `scripts/<area>/`, which reads the secret itself and prints JSON. Test it against a fake server.
4. **Its service:** `services/<Name>.qml`. While `Fixture.active` it fetches nothing; add its invented data to
   `modules/common/Fixture.qml`, which the tests and the demo show.
5. **Its surface:** a pill and its card in `modules/ii/bar/`, placed in `CalmBar.qml`. For a sidebar tab, also its page in
   `modules/ii/sidebarLeft/`, and its name in `HomeSidebarContent.qml` and `services/LeftSidebar.qml`.
   A page that opens in it, with a way back, declares a `PageStep`, which the arrow, Escape and the mouse's side buttons use.
6. **Its texts:** `Translation.tr()`, and the Spanish in `translations/es_ES.json`.
7. **Its place here:** a row or a name in the map. `python3 scripts/readme_modules.py` writes its row in the README.
