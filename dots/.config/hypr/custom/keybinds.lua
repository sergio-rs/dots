-- The fork's own config: bin/dots install copies it over at each update. Yours goes in the file of the same
-- name in ~/.config/hypr/local/, which this one runs last.
-- See the corresponding files in ~/.config/hypr/hyprland for examples

hl.bind("SUPER + F1", hl.dsp.global("quickshell:cheatsheetToggle"), { description = "Start here: This sheet" })
hl.bind("SUPER + SHIFT + J", hl.dsp.global("quickshell:barAutoHideToggle"), { description = "Look: Hide the bar until you point at it" })

-- Chords taken over from end-4's hyprland/keybinds.lua. hl.bind adds a bind and never replaces one
-- on the same chord (both would fire), so end-4's binds for each are dropped first.
hl.unbind("SUPER + ALT + A")
hl.unbind("SUPER + B")
hl.unbind("SUPER + SHIFT + R")
hl.unbind("SUPER + ALT + R")
hl.unbind("CTRL + ALT + R")
hl.unbind("SUPER + M")
hl.unbind("SUPER + mouse_down")
hl.unbind("SUPER + mouse_up")
hl.unbind("CTRL + SUPER + mouse_down")
hl.unbind("CTRL + SUPER + mouse_up")

local qsScripts = "$HOME/.config/quickshell/$qsConfig/scripts"
local hyprScripts = "$HOME/.config/hypr/hyprland/scripts"
local qsIsAlive = "qs -c $qsConfig ipc call TEST_ALIVE"

-- Where a layout types + with nothing held (Spanish, German), = is Shift and a digit, so end-4's Super+= can't fire.
hl.bind("SUPER + plus", function() zoomfunction(0.3) end, { repeating = true, description = "Look: Zoom in" })

-- Right and Down make the window larger, Left and Up smaller.
for key, by in pairs({ Left = { -40, 0 }, Right = { 40, 0 }, Up = { 0, -40 }, Down = { 0, 40 } }) do
    hl.bind("SUPER + ALT + " .. key, hl.dsp.window.resize({ x = by[1], y = by[2], relative = true }),
        { repeating = true, description = "Windows: Make larger or smaller" })
end

hl.bind("ALT + Tab", hl.dsp.window.cycle_next(), { description = "Windows: Go to the next one" })

-- The number keys by their place, as French types a digit only with Shift. One bind each: with a second on the same
-- key a press would send two windows.
for i = 1, 10 do
    local numpad = { 87, 88, 89, 83, 84, 85, 79, 80, 81, 90 }
    local function send()
        hl.dispatch(hl.dsp.window.move({ workspace = workspace_in_group(i), follow = false }))
    end
    hl.bind("SUPER + SHIFT + code:" .. (9 + i), send, { description = "Windows: Send to a workspace" })
    hl.bind("SUPER + SHIFT + code:" .. numpad[i], send)
    hl.bind("SUPER + ALT + code:" .. (9 + i), send)
end

-- Super + wheel moves through workspaces the other way from end-4's: wheel up goes right, and with Shift or Alt it
-- takes the window along.
hl.bind("SUPER + mouse_up", hl.dsp.focus({ workspace = "r+1" }), { description = "Workspaces: Go to the one beside" })
hl.bind("SUPER + mouse_down", hl.dsp.focus({ workspace = "r-1" }), { description = "Workspaces: Go to the one beside" })
hl.bind("CTRL + SUPER + mouse_up", hl.dsp.focus({ workspace = "r+1" }))
hl.bind("CTRL + SUPER + mouse_down", hl.dsp.focus({ workspace = "r-1" }))
for _, mod in ipairs({ "SHIFT", "ALT" }) do
    local flags = mod == "SHIFT" and { description = "Windows: Send to the workspace beside" } or {}
    hl.bind("SUPER + " .. mod .. " + mouse_up", hl.dsp.window.move({ workspace = "r+1" }), flags)
    hl.bind("SUPER + " .. mod .. " + mouse_down", hl.dsp.window.move({ workspace = "r-1" }), flags)
end

-- The main record chords pass --sound (the default sink's monitor, i.e. the desktop audio), the
-- same as the bar's record button and the overlay's own record buttons. The extra-modifier chords
-- are the silent variants.
hl.bind("SUPER + SHIFT + R", hl.dsp.global("quickshell:regionRecordWithSound"),
    { locked = true, description = "Capture: Record an area, with sound" })
hl.bind("SUPER + SHIFT + R", hl.dsp.exec_cmd(qsIsAlive .. " || " .. qsScripts .. "/videos/record.sh --sound"), { locked = true })
hl.bind("SUPER + ALT + R", hl.dsp.global("quickshell:regionRecord"),
    { locked = true, description = "Capture: Record an area, without sound" })
hl.bind("SUPER + ALT + R", hl.dsp.exec_cmd(qsIsAlive .. " || " .. qsScripts .. "/videos/record.sh"), { locked = true })
hl.bind("CTRL + ALT + R", hl.dsp.exec_cmd(qsScripts .. "/videos/record.sh --fullscreen"),
    { locked = true, description = "Capture: Record the screen, without sound" })
hl.bind("CTRL + SUPER + L", hl.dsp.exec_cmd(hyprScripts .. "/hyprlayout.py"),
    { description = "Windows: Save or load a layout" })

-- What a module opens has its keys only while the module is on, so no key opens nothing. The shell knows which are on:
-- it writes them here, a name a line, and has Hyprland reload when they change (services/ShellKeys.qml). Until it has
-- first run, every module counts as on.
local on = { sidebar = true, read = true, music = true, home = true, passwords = true }
local names = io.open((os.getenv("XDG_STATE_HOME") or os.getenv("HOME") .. "/.local/state") .. "/quickshell/user/shell-keys")
if names then
    on = {}
    for name in names:lines() do
        on[name] = true
    end
    names:close()
end
if on.sidebar then
    hl.bind("SUPER + B", hl.dsp.global("quickshell:sidebarLeftToggle"), { description = "Start here: Left sidebar: your media and your home" })
    hl.bind("SUPER + A", hl.dsp.global("quickshell:sidebarLeftToggle"))
    hl.bind("SUPER + ALT + B", hl.dsp.global("quickshell:sidebarLeftToggleDetach"), { description = "Shell: Left sidebar as a window, or back" })
end
if on.read then
    hl.bind("SUPER + Y", hl.dsp.global("quickshell:sidebarReadToggle"), { description = "Shell: Left sidebar on Read" })
end
if on.music then
    hl.bind("SUPER + M", hl.dsp.global("quickshell:sidebarMusicToggle"), { description = "Shell: Left sidebar on Music" })
end
if on.home then
    hl.bind("SUPER + H", hl.dsp.global("quickshell:sidebarHomeToggle"), { description = "Shell: Left sidebar on Home" })
end
if on.passwords then
    hl.bind("SUPER + CTRL + P", hl.dsp.exec_cmd("qs -c ii ipc call bitwarden toggle"), { description = "Passwords: Open the vault" })
    hl.bind("SUPER + ALT + P", hl.dsp.exec_cmd("qs -c ii ipc call bitwarden autotype"), { description = "Passwords: Type a user name and password" })
    hl.bind("SUPER + ALT + SHIFT + P", hl.dsp.exec_cmd("qs -c ii ipc call bitwarden autotypePassword"), { description = "Passwords: Type a password" })
end
if on.translate then
    hl.bind("SUPER + SHIFT + T", hl.dsp.global("quickshell:screenTranslate"), { description = "Capture: Translate the screen" })
end

require("custom.local")("keybinds")
