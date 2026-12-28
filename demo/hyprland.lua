-- The demo profile's Hyprland (bin/dots demo): the desktop's look, on one output of the size asked
-- (DEMO_WIDTH x DEMO_HEIGHT), running only the shell. None of the session's other programs start: no idle
-- daemon (it would lock the demo), no keyring, no clipboard watcher.
require("hyprland.lib")
require("custom.displaySizes")
require("hyprland.env")
require("custom.workspaces")
require("hyprland.general")
require("hyprland.rules")
require("hyprland.colors")
require("custom.general")
require("custom.rules")
-- The fork's keys, for the cheatsheet to list (`hyprctl binds`); nothing presses them in the sandbox
require("hyprland.keybinds")
require("custom.keybinds")
require("hyprland.shellOverrides.main")

hl.monitor({
    output = "",
    mode = os.getenv("DEMO_WIDTH") .. "x" .. os.getenv("DEMO_HEIGHT") .. "@60",
    position = "0x0",
    scale = tonumber(os.getenv("DEMO_SCALE") or "1")
})
displaySizes.apply()
-- No pointer in the shots. No XWayland either: nothing here is an X11 program, and a Hyprland that starts it takes an
-- X display in /tmp (see demo/sandbox.sh's inner stage)
hl.config({ misc = { disable_watchdog_warning = true }, cursor = { invisible = true }, xwayland = { enabled = false } })
-- DEMO_FAKETIME (bin/dots demo, with libfaketime) gives the shell alone the demo's clock: the compositors keep the real
-- one, and their frame timing with it. glibc's allocator first: with Quickshell's own (jemalloc), libfaketime deadlocks
-- before main
local faketime = os.getenv("DEMO_FAKETIME")
hl.on("hyprland.start", function ()
    if faketime then
        hl.exec_cmd("LD_PRELOAD='/usr/lib/libc_malloc_debug.so.0 /usr/lib/faketime/libfaketime.so.1' FAKETIME='" .. faketime ..
            "' FAKETIME_DONT_FAKE_MONOTONIC=1 qs -c ii")
    else
        hl.exec_cmd("qs -c ii")
    end
end)
