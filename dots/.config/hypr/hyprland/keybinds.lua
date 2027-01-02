-- Every shortcut, end-4's and the fork's. The rule: Super and one key for what is used daily, its own letter where that is
-- free, Shift for the same on a window or a variant of it, Alt and Ctrl almost never, and never four keys
-- (tests/test_shortcuts.py). A second key for something listed has no description, and the sheet (Super+F1) leaves it out.
-- Yours go in ~/.config/hypr/local/keybinds.lua: docs/shortcuts.md says how to bring back one that was removed.
require("hyprland.lib")
require("hyprland.variables")
if is_file_exists(HOME .. "/.config/hypr/custom/variables.lua") then
    require("custom.variables")
end

local qsScripts = "$HOME/.config/quickshell/$qsConfig/scripts"
local hyprScripts = "$HOME/.config/hypr/hyprland/scripts"
local qsIpcCall = "qs -c $qsConfig ipc call"
local qsIsAlive = qsIpcCall .. " TEST_ALIVE"

local searchToggle = hl.dsp.exec_cmd(qsIpcCall .. " search toggle || pkill fuzzel || fuzzel")
hl.bind("SUPER + SUPER_L", searchToggle,
    { release = true, description = "Start here: Launcher: apps, windows, sums, the web" })
hl.bind("SUPER + SUPER_R", searchToggle, { release = true })

hl.bind("SUPER_L", hl.dsp.global("quickshell:workspaceNumber"),
    { ignore_mods = true, transparent = true, description = "Workspaces: Their numbers on the bar, while held" })
hl.bind("SUPER_R", hl.dsp.global("quickshell:workspaceNumber"), { ignore_mods = true, transparent = true })
hl.bind("SUPER_L", hl.dsp.global("quickshell:workspaceNumber"),
    { ignore_mods = true, transparent = true, release = true })
hl.bind("SUPER_R", hl.dsp.global("quickshell:workspaceNumber"),
    { ignore_mods = true, transparent = true, release = true })
hl.bind("SUPER + V", hl.dsp.global("quickshell:overviewClipboardToggle"))
hl.bind("SUPER + Period", hl.dsp.global("quickshell:overviewEmojiToggle"))
hl.bind("SUPER + N", hl.dsp.global("quickshell:sidebarRightToggle"), { description = "Start here: Notifications and calendar: the right sidebar" })
hl.bind("SUPER + F1", hl.dsp.global("quickshell:cheatsheetToggle"), { description = "Start here: This sheet" })
hl.bind("SUPER + SHIFT + B", hl.dsp.global("quickshell:barAutoHideToggle"), { description = "Look: Bar: hide it until you hover its edge" })
hl.bind("SUPER + U", hl.dsp.global("quickshell:barKeys"), { description = "Shell: The bar, from the keyboard" })
hl.bind("CTRL + ALT + Delete", hl.dsp.global("quickshell:sessionToggle"), { description = "Session: Lock, sleep, power off" })
hl.bind("CTRL + ALT + Delete", hl.dsp.exec_cmd(qsIsAlive .. " || pkill wlogout || wlogout -p layer-shell"))

hl.bind("XF86MonBrightnessUp", hl.dsp.exec_cmd(qsIpcCall .. " brightness increment || brightnessctl s 5%+"),
    { locked = true, repeating = true })
hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd(qsIpcCall .. " brightness decrement || brightnessctl s 5%-"),
    { locked = true, repeating = true })
hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 2%+ -l 1.5"),
    { locked = true, repeating = true })
hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 2%-"),
    { locked = true, repeating = true })

hl.bind("CTRL + SUPER + R", hl.dsp.exec_cmd("killall ydotool qs quickshell; test -x $HOME/.config/hypr/hyprland/scripts/keep-shell.sh && exec $HOME/.config/hypr/hyprland/scripts/keep-shell.sh; qs -c $qsConfig"),
    { description = "Shell: Restart the shell" })

--##! Utilities
--# Screenshot, Record, OCR, Color picker, Clipboard history
hl.bind("SUPER + V", hl.dsp.exec_cmd(
        qsIsAlive .. " || pkill fuzzel || cliphist list | fuzzel --match-mode fzf --dmenu | cliphist decode | wl-copy"),
    { description = "Shell: Clipboard: what you copied before" })
hl.bind("SUPER + Period", hl.dsp.exec_cmd(
        qsIsAlive .. " || pkill fuzzel || " .. hyprScripts .. "/fuzzel-emoji.sh copy"),
    { description = "Shell: Copy an emoji" })
-- Super and S or R take an area, and with Shift the whole screen, also with the screen locked. A laptop's capture key that
-- types Super+Shift+S takes the screen, as Print does
local screenshotScreen = hl.dsp.exec_cmd(qsScripts .. "/images/screenshot-screen.sh")
hl.bind("SUPER + S", hl.dsp.global("quickshell:regionScreenshot"), { description = "Start here: Screenshot an area" })
hl.bind("SUPER + S",
    hl.dsp.exec_cmd(qsIsAlive .. " || pidof slurp || hyprshot --freeze --clipboard-only --mode region --silent"))
hl.bind("SUPER + SHIFT + S", screenshotScreen, { locked = true, description = "Capture: Screenshot the whole screen" })
hl.bind("Print", screenshotScreen, { locked = true })
hl.bind("SUPER + G", hl.dsp.global("quickshell:regionSearch"), { description = "Capture: Google Lens on an area" })
hl.bind("SUPER + G", hl.dsp.exec_cmd(qsIsAlive .. " || pidof slurp || " .. hyprScripts .. "/snip_to_search.sh"))
--# OCR
hl.bind("SUPER + T", hl.dsp.global("quickshell:regionOcr"),
    { description = "Capture: Text: copy it from an area" })
hl.bind("SUPER + T", hl.dsp.exec_cmd(
    qsIsAlive ..
    " || pidof slurp || grim -g \"$(slurp $SLURP_ARGS)\" \"/tmp/ocr_image.png\" && tesseract \"/tmp/ocr_image.png\" stdout -l $(tesseract --list-langs | awk 'NR>1{print $1}' | tr '\\\\n' '+' | sed 's/\\\\+$/\\\\n/') | wl-copy && rm \"/tmp/ocr_image.png\""
))
--# Recording stuff
-- With sound (the default sink's monitor), as the bar's record button and the overlay's
hl.bind("SUPER + R", hl.dsp.global("quickshell:regionRecordWithSound"),
    { locked = true, description = "Capture: Record an area, with sound" })
hl.bind("SUPER + R", hl.dsp.exec_cmd(qsIsAlive .. " || " .. qsScripts .. "/videos/record.sh --sound"), { locked = true })
hl.bind("SUPER + SHIFT + R", hl.dsp.exec_cmd(qsScripts .. "/videos/record.sh --fullscreen --sound"),
    { locked = true, description = "Capture: Record the whole screen, with sound" })

--##! Screen
--# Zoom
function zoomfunction(value)
    local zoomvalue = hl.get_config("cursor:zoom_factor")
    if (zoomvalue + value) > 3.0 then
        hl.config({ cursor = { zoom_factor = 3.0 } })
    elseif (zoomvalue + value) < 1.0 then
        hl.config({ cursor = { zoom_factor = 1.0 } })
    else
        hl.config({ cursor = { zoom_factor = zoomvalue + value } })
    end
end
hl.bind("SUPER + Minus", function() zoomfunction(-0.3) end, { repeating = true, description = "Look: Zoom out" })
hl.bind("SUPER + Equal", function() zoomfunction(0.3) end, { repeating = true, description = "Look: Zoom in" })
-- Where a layout types + with nothing held (Spanish, German), = is Shift and a digit
hl.bind("SUPER + plus", function() zoomfunction(0.3) end, { repeating = true, description = "Look: Zoom in" })

--# Zoom with keypad
hl.bind("SUPER + code:82", function() zoomfunction(-0.3) end, { repeating = true })
hl.bind("SUPER + code:86", function() zoomfunction(0.3) end, { repeating = true })

--##! Media
local mediaNextCommand =
"playerctl next || playerctl position `bc <<< \"100 * $(playerctl metadata mpris:length) / 1000000 / 100\"`"
hl.bind("XF86AudioNext", hl.dsp.exec_cmd(mediaNextCommand), { locked = true })
hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), { locked = true })
hl.bind("XF86AudioPlay", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
hl.bind("XF86AudioMute", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_SINK@ toggle"), { locked = true })
hl.bind("ALT + XF86AudioMute", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_SOURCE@ toggle"), { locked = true })
hl.bind("XF86AudioMicMute", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_SOURCE@ toggle"), { locked = true })

--#!
--##! Window
--# Focusing
hl.bind("SUPER + mouse:272", hl.dsp.window.drag(), { mouse = true, description = "Windows: Move, by dragging" })
hl.bind("SUPER + mouse:273", hl.dsp.window.resize(), { mouse = true, description = "Windows: Resize, by dragging" })
--#/# bind = SUPER + ←/↑/→/↓,, -- Focus in direction
for i = 1, 4 do
    local arrowkey = { "Left", "Right", "Up", "Down" }
    local focusdir = { "l", "r", "u", "d" }
    hl.bind("SUPER + " .. arrowkey[i], hl.dsp.focus({ direction = focusdir[i] }),
        { description = "Windows: Go to the one on that side" })
end
hl.bind("ALT + Tab", hl.dsp.window.cycle_next(), { description = "Windows: Go to the next one" })
--#/# bind = SUPER + SHIFT, ←/↑/→/↓,, -- Move in direction
for i = 1, 4 do
    local arrowkey = { "Left", "Right", "Up", "Down" }
    local focusdir = { "l", "r", "u", "d" }
    hl.bind("SUPER + SHIFT + " .. arrowkey[i], hl.dsp.window.move({ direction = focusdir[i] }),
        { description = "Windows: Move to that side" })
end
--# Right and Down make the window larger, Left and Up smaller
for key, by in pairs({ Left = { -40, 0 }, Right = { 40, 0 }, Up = { 0, -40 }, Down = { 0, 40 } }) do
    hl.bind("SUPER + ALT + " .. key, hl.dsp.window.resize({ x = by[1], y = by[2], relative = true }),
        { repeating = true, description = "Windows: Make larger or smaller" })
end

hl.bind("SUPER + Q", hl.dsp.window.close(), { description = "Start here: Close the window" })
hl.bind("ALT + F4", hl.dsp.window.close())
hl.bind("SUPER + SHIFT + Q", hl.dsp.exec_cmd("hyprctl kill"), { description = "Windows: Kill a frozen window: click it" })

-- O for organise: the windows put in a layout, a ready-made one or one of your own, saved from a workspace
hl.bind("SUPER + O", hl.dsp.global("quickshell:overviewLayoutsToggle"), { description = "Windows: Open or save a layout" })
hl.bind("SUPER + O", hl.dsp.exec_cmd(qsIsAlive .. " || pkill fuzzel || " .. hyprScripts .. "/hyprlayout.py"))

--# Positioning mode
hl.bind("SUPER + Space", hl.dsp.window.float({ action = "toggle" }), { description = "Windows: Float, or back in its place" })
hl.bind("SUPER + SHIFT + F", hl.dsp.window.fullscreen({ mode = "maximized", action = "toggle" }),
    { description = "Windows: Maximize" })
hl.bind("SUPER + F", hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" }),
    { description = "Windows: Fullscreen" })

--##! Workspace
--# Switching
--# Raw keycodes, because some keyboard layouts register number keys as different chars, and French types a digit only
--# with Shift. The codes can be verified with `wev`. One bind a key: with two, a press would send two windows
for i = 1, 10 do
    local numpadkey = { 87, 88, 89, 83, 84, 85, 79, 80, 81, 90 }
    local function go()
        hl.dispatch(hl.dsp.focus({ workspace = workspace_in_group(i) }))
    end
    local function send()
        hl.dispatch(hl.dsp.window.move({ workspace = workspace_in_group(i), follow = false }))
    end
    hl.bind("SUPER + code:" .. (9 + i), go, { description = "Start here: Go to a workspace" })
    hl.bind("SUPER + code:" .. numpadkey[i], go)
    hl.bind("SUPER + SHIFT + code:" .. (9 + i), send, { description = "Windows: Send to a workspace" })
    hl.bind("SUPER + SHIFT + code:" .. numpadkey[i], send)
end
--# The last one used on this screen, so two can take turns
hl.bind("SUPER + Tab", hl.dsp.focus({ workspace = "previous_per_monitor" }), { description = "Workspaces: Back to the last one used" })
--# The wheel goes right as it turns up, as over the bar's numbers, and with Shift takes the window along
for wheel, beside in pairs({ mouse_up = "r+1", mouse_down = "r-1" }) do
    hl.bind("SUPER + " .. wheel, hl.dsp.focus({ workspace = beside }), { description = "Workspaces: Go to the one beside" })
    hl.bind("SUPER + SHIFT + " .. wheel, hl.dsp.window.move({ workspace = beside }),
        { description = "Windows: Send to the workspace beside" })
end

--##! Virtual machines
hl.define_submap("virtual-machine", function()
    hl.bind("SUPER + ALT + F1", function()
        local currentsubmap = hl.get_current_submap()
        if currentsubmap == "virtual-machine" then
            hl.dispatch(hl.dsp.exec_cmd(
                "notify-send 'Exited Virtual Machine submap' 'Keyboard shortcuts are back on' -a 'Hyprland'"))
            hl.dispatch(hl.dsp.submap("reset"))
        elseif currentsubmap == "" then
            hl.dispatch(hl.dsp.exec_cmd(
                "notify-send 'Entered Virtual Machine submap' 'Keyboard shortcuts are off. Super+Alt+F1 turns them back on' -a 'Hyprland'"))
            hl.dispatch(hl.dsp.submap("virtual-machine"))
        end
    end, { submap_universal = true, description = "Windows: Give a virtual machine every key" })
end)

--##! Session
hl.bind("SUPER + L", hl.dsp.exec_cmd("loginctl lock-session"), { description = "Session: Lock" })
hl.bind("SUPER + SHIFT + L", hl.dsp.exec_cmd("systemctl suspend || loginctl suspend"),
    { locked = true, description = "Session: Sleep" }) -- Sleep
-- hl.bind("switch:on:Lid Switch", hl.dsp.exec_cmd("systemctl suspend || loginctl suspend"), {locked = true} ) -- # [hidden] Suspend when laptop lid is closed, uncomment if for whatever reason it's not the default behavior

--##! Apps
hl.bind("SUPER + Return", hl.dsp.exec_cmd(terminal), { description = "Start here: Terminal" })
hl.bind("SUPER + E", hl.dsp.exec_cmd(fileManager), { description = "Start here: Explorer: your files" })
hl.bind("SUPER + W", hl.dsp.exec_cmd(browser), { description = "Start here: Web browser" })
hl.bind("SUPER + C", hl.dsp.exec_cmd(codeEditor), { description = "Start here: Code editor" })
hl.bind("SUPER + I", hl.dsp.exec_cmd(settingsApp), { description = "Shell: Settings" })
hl.bind("CTRL + SHIFT + Escape", hl.dsp.exec_cmd(taskManager), { description = "Shell: Task manager" })

--##! Modules
-- What a module opens has its keys only while the module is on, so no key opens nothing. The shell knows which are on:
-- it writes them here, a name a line, and has Hyprland reload when they change (services/ShellKeys.qml). Until it has
-- first run, every module counts as on.
local on = { sidebar = true, read = true, music = true, home = true, server = true, passwords = true }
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
end
if on.read then
    hl.bind("SUPER + Y", hl.dsp.global("quickshell:sidebarReadToggle"), { description = "Shell: Read, in the left sidebar" })
end
if on.music then
    hl.bind("SUPER + M", hl.dsp.global("quickshell:sidebarMusicToggle"), { description = "Shell: Music, in the left sidebar" })
end
if on.home then
    hl.bind("SUPER + H", hl.dsp.global("quickshell:sidebarHomeToggle"), { description = "Shell: Home, in the left sidebar" })
end
if on.server then
    hl.bind("SUPER + J", hl.dsp.global("quickshell:sidebarServerToggle"), { description = "Shell: Server, in the left sidebar" })
end
if on.passwords then
    hl.bind("SUPER + P", hl.dsp.exec_cmd("qs -c ii ipc call bitwarden toggle"), { description = "Passwords: Open the vault" })
    hl.bind("SUPER + SHIFT + P", hl.dsp.exec_cmd("qs -c ii ipc call bitwarden autotype"), { description = "Passwords: Type a user name and password" })
end
if on.translate then
    hl.bind("SUPER + SHIFT + T", hl.dsp.global("quickshell:screenTranslate"), { description = "Capture: Translate the screen" })
end
