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

## Things that have no shortcut

Nothing else opens these. Copy the lines you want.

```lua
-- The scratchpad, a hidden workspace: show or hide it, and send a window to it
hl.bind("SUPER + Z", hl.dsp.workspace.toggle_special("special"), { description = "Workspaces: Scratchpad" })
hl.bind("SUPER + SHIFT + Z", hl.dsp.window.move({ workspace = "special:special", follow = false }), { description = "Windows: Send to the scratchpad" })

-- Widgets over your windows: notes, a crosshair, the recorder, what the PC is using and the volume of each app
hl.bind("SUPER + SHIFT + W", hl.dsp.global("quickshell:overlayToggle"), { description = "Shell: Widgets over your windows" })

-- Save this workspace's windows as a layout, or load one (it needs mpv)
hl.bind("SUPER + CTRL + L", hl.dsp.exec_cmd("~/.config/hypr/hyprland/scripts/hyprlayout.py"), { description = "Windows: Save or load a layout" })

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
