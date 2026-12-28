-- A hyprlayout tile (loaded by hyprlayout.py into each slot's mpv). While it shows
-- the numbered placeholder it is an empty slot: no sound, no controls, no looping, and
-- a click or Enter asks what goes there. Once a real file opens in it (sent by
-- hyprlayout.py, or dropped onto it) it is a normal player with your mpv.conf again.
-- "script-message hyprlayout-empty", or a file that fails to open, turns it back
-- into the empty slot.
local utils = require "mp.utils"

local slot_title = os.getenv("HYPRLAYOUT_SLOT_TITLE") or "Slot"
local placeholder = os.getenv("HYPRLAYOUT_PLACEHOLDER")
local fill_cmd = utils.parse_json(os.getenv("HYPRLAYOUT_FILL") or "null")

-- what an empty slot changes; the player gets mpv.conf's values back
local EMPTY = {
    title = (slot_title:gsub("%$", "$$")),
    ["keep-open"] = "always",
    ["loop-playlist"] = "no", -- or the 0.1s placeholder reopens ten times a second
    ["osd-level"] = "0",
    ["cursor-autohide"] = "always",
    aid = "no",
}
local saved = {}
for k in pairs(EMPTY) do saved[k] = mp.get_property(k) end

local function fill()
    if not fill_cmd then return end
    local args = {"run"}
    for _, a in ipairs(fill_cmd) do args[#args + 1] = a end
    args[#args + 1] = "--pid=" .. mp.get_property("pid")
    mp.commandv((table.unpack or unpack)(args))
end

local KEYS = {MBTN_LEFT = fill, ENTER = fill, KP_ENTER = fill, MBTN_LEFT_DBL = function() end}

local empty = nil
local function set_empty(on)
    if on == empty then return end
    empty = on
    for k, v in pairs(EMPTY) do mp.set_property(k, on and v or saved[k]) end
    for key, fn in pairs(KEYS) do
        if on then
            mp.add_forced_key_binding(key, "hyprlayout-" .. key, fn)
        else
            mp.remove_key_binding("hyprlayout-" .. key)
        end
    end
    mp.commandv("script-message-to", "osc", "osc-visibility", on and "never" or "auto", "no-osd")
end

local loaded = false
mp.add_hook("on_load", 50, function()
    loaded = true
    set_empty(mp.get_property("stream-open-filename", ""):sub(1, 11) == "av://lavfi:")
end)

local function to_empty()
    if placeholder then mp.commandv("loadfile", placeholder, "replace") end
end
mp.register_script_message("hyprlayout-empty", to_empty)

-- nothing left to play (a missing or broken file): back to the empty slot, rather
-- than quitting and leaving a hole in the layout (the tile runs with --idle=yes)
mp.observe_property("idle-active", "bool", function(_, idle)
    if idle and loaded and not empty then to_empty() end
end)
