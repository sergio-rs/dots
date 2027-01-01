# Your own shortcuts

<kbd>Super</kbd>+<kbd>F1</kbd> shows every shortcut. Yours go in `~/.config/hypr/local/keybinds.lua`, which is loaded last and which
updates never touch. Make the folder first (`mkdir -p ~/.config/hypr/local`), and run `hyprctl reload` after a change. A
`description` puts yours on the sheet, in the group before its colon.

## Change one of ours

A new shortcut on keys that are taken doesn't replace the old one: both run. Take the old one off first:

```lua
hl.unbind("SUPER + Space")
hl.bind("SUPER + Space", hl.dsp.window.center(), { description = "Windows: Centre a floating one" })
```

## Layouts of windows, on Super+O

<kbd>Super</kbd>+<kbd>O</kbd> shows the layouts, each drawn as it goes on your screen: four ready to use and the ones you saved. A line says what
opening the selected one will do. Windows that are open move to their place, only what is missing starts, and the other
windows of the workspace go to the next free one. No window is closed.

| Keys | What they do |
|---|---|
| Arrows, or type a name | Choose one |
| <kbd>Enter</kbd> | Open it |
| <kbd>Ctrl</kbd>+<kbd>E</kbd> | Change what goes in each place first: another app, an open window, a film by its name or nothing |
| <kbd>Ctrl</kbd>+<kbd>S</kbd> | There, save it as one of yours |
| <kbd>Shift</kbd>+<kbd>Enter</kbd> | One of yours: open it with other files, or empty |
| <kbd>F2</kbd>, <kbd>Shift</kbd>+<kbd>Delete</kbd> | One of yours: rename it, delete it |
| <kbd>Esc</kbd> | Back a page, then close |

"Save these windows" keeps the workspace as it is now. The editor, browser and terminal are your default apps, and Monitor shows
`btop` and `cava` if you have them. Its server's place runs a command of yours, in Settings, Services, Window layouts.
Only videos and empty places need `mpv`. With an empty place in front, the same shortcut chooses what goes in it.

A film is looked for by its file's name in your Videos folder, in the folder you last chose one from and on the drives that are
connected, but not in network folders. With Jellyfin set up, in Settings, its films and series are found too. They need
`jellyfin-mpv-shim`, which shows one thing at a time, so a layout has room for one of them. A series opens at its next
episode. A layout you save keeps its film: if the file is gone its place opens empty, and if Jellyfin can't play it a
notification says why.

## In Settings, on Super+I

| Keys | What they do |
|---|---|
| Type a word | Find an option by its name or what it does |
| Up, Down, <kbd>Enter</kbd> | Choose a result, go to it |
| <kbd>Esc</kbd> | Clear the search |
| <kbd>Ctrl</kbd>+<kbd>F</kbd> | Back to the search, with your last words |
| <kbd>Ctrl</kbd>+<kbd>Page Up</kbd>, <kbd>Ctrl</kbd>+<kbd>Page Down</kbd> | The page before, the next one |

## Things that have no shortcut

Nothing else opens these. Copy the lines you want.

```lua
-- The scratchpad, a hidden workspace: show or hide it, and send a window to it
hl.bind("SUPER + Z", hl.dsp.workspace.toggle_special("special"), { description = "Workspaces: Scratchpad" })
hl.bind("SUPER + SHIFT + Z", hl.dsp.window.move({ workspace = "special:special", follow = false }), { description = "Windows: Send to the scratchpad" })

-- Widgets over your windows: notes, a crosshair, the recorder, what the PC is using and the volume of each app
hl.bind("SUPER + SHIFT + W", hl.dsp.global("quickshell:overlayToggle"), { description = "Shell: Widgets over your windows" })

-- Keep a floating window on every workspace
hl.bind("SUPER + CTRL + P", hl.dsp.window.pin(), { description = "Windows: Keep a floating one everywhere" })

-- Fullscreen inside its window: a video fills its window, not the screen
hl.bind("SUPER + ALT + F", hl.dsp.window.fullscreen_state({ internal = 0, client = 3, action = "toggle" }), { description = "Windows: Fullscreen inside its window" })

-- Type a password alone, while the Passwords module is on
hl.bind("SUPER + ALT + P", hl.dsp.exec_cmd("qs -c $qsConfig ipc call bitwarden autotypePassword"), { description = "Passwords: Type a password" })

-- Record an area without sound; the second line does it when the shell isn't running. Again to stop, also with the screen locked
hl.bind("SUPER + ALT + R", hl.dsp.global("quickshell:regionRecord"), { locked = true, description = "Capture: Record an area, without sound" })
hl.bind("SUPER + ALT + R", hl.dsp.exec_cmd("qs -c $qsConfig ipc call TEST_ALIVE || ~/.config/quickshell/$qsConfig/scripts/videos/record.sh"), { locked = true })

-- Record the whole screen without sound. Again to stop
hl.bind("CTRL + ALT + R", hl.dsp.exec_cmd("~/.config/quickshell/$qsConfig/scripts/videos/record.sh --fullscreen"), { locked = true, description = "Capture: Record the screen, without sound" })
```
