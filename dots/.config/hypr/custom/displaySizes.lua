-- The size Settings chose for each screen (Interface, "Display size"), over whichever rule the screen has: only its
-- scale is another, and the mode, position, rotation, VRR and HDR are the rule's. hyprland.lua loads this before the
-- first file with an hl.monitor and calls apply() after the last one (monitors.lua, which nwg-displays writes), so the
-- choice wins wherever the screen's rule is, and no file with a rule is written.
--
-- Hyprland gives a screen the last rule that names it, whole. So this keeps the rules as they come, to make the
-- chosen one from the fields of the one that would win.
--
-- A new size is on trial for some seconds and then goes back, unless keep() comes first. The trial is Hyprland's and
-- not the shell's: it ends whatever becomes of the window that asked. The shell (services/DisplaySize.qml) calls
-- list(), try(), keep() and undo() through `hyprctl repl`, and each answers with all there is to show, as JSON.

local HOME = os.getenv("HOME")
-- Beside the shell's other choices for Hyprland: bin/dots never writes over that folder. A line each: scale,
-- connector, "one" or "alike", description
local FILE = HOME .. "/.config/hypr/hyprland/shellOverrides/display-sizes"
local TRIAL = 15 -- Seconds

local monitor = hl.monitor
local rules = {} -- The user's and the desktop's, the last one winning; each with all its fields, as Hyprland adds them up
local sizes = {} -- Kept: { scale, at, alike, description }. `scale` is a number or "auto"
local trial      -- { size, ends }
local ours = {}   -- The outputs Hyprland was given a rule for here
local fields = {} -- Those any rule has set
-- What each is when no rule says. Hyprland has no word for no `icc`, nor for no modeline
local DEFAULTS = { mode = "preferred", position = "auto", reserved = 0, disabled = false, transform = 0, mirror = "", bitdepth = 8, cm = "srgb",
    sdr_eotf = "default", sdrbrightness = 1, sdrsaturation = 1, vrr = -1, supports_wide_color = 0, supports_hdr = 0, sdr_min_luminance = 0.2,
    sdr_max_luminance = 80, min_luminance = -1, max_luminance = -1, max_avg_luminance = -1 }

hl.monitor = function(spec)
    if type(spec) == "table" and type(spec.output) == "string" then
        local rule = {}
        for i, other in ipairs(rules) do
            if other.output == spec.output then
                rule = table.remove(rules, i)
                break
            end
        end
        for field, value in pairs(spec) do
            if field == "mode" and tostring(value):find("^%d+x%d+$") then -- One with no rate keeps the rate there was
                value = value .. (tostring(rule.mode):match("@[%d.]+$") or "@60")
            end
            local known = field == "reserved_area" and "reserved" or field -- Two names for one
            rule[known] = value
            fields[known] = true
        end
        table.insert(rules, rule)
    end
    return monitor(spec)
end

local function names(output, name, description)
    local full = ("%s (%s)"):format(description, name) -- As Hyprland has it; its start is what hyprctl says
    local wanted = output:match("^desc:%s*(.-)%s*$")
    return output == name or wanted and full:sub(1, #wanted) == wanted
end

local function rule_of(name, description)
    for i = #rules, 1, -1 do
        if names(rules[i].output, name, description) then return rules[i] end
    end
    for _, rule in ipairs(rules) do
        if rule.output == "" then return rule end
    end
    return {}
end

-- A screen goes by its description, as its connector changes with the port it's plugged in; two that are `alike`, by
-- their connectors
local function screens_on()
    local screens = {}
    for _, each in ipairs(hl.get_monitors({ all = true })) do
        if each.name ~= "FALLBACK" then -- Hyprland's own, while there is no screen
            table.insert(screens, { name = each.name, description = each.description:match("^%s*(.-)%s*$"), monitor = each })
        end
    end
    for _, screen in ipairs(screens) do
        screen.alike = screen.description == ""
        for _, other in ipairs(screens) do
            if other ~= screen and other.description:sub(1, #screen.description) == screen.description then screen.alike = true end
        end
    end
    return screens
end

local function is_of(size, screen)
    return size.description == screen.description and (size.at == screen.name or not (size.alike or screen.alike))
end

local function size_of(screen)
    if trial and is_of(trial.size, screen) then return trial.size end
    local found
    for _, size in ipairs(sizes) do
        if is_of(size, screen) and (not found or size.at == screen.name) then found = size end
    end
    return found
end

-- Hyprland adds a rule to the one it has for that `output`, so each field is written, for none of a rule that lost to
-- come back. It drops the spaces before a description: with them, no rule of the user's has this `output`
local function send(screen, scale)
    local rule = {}
    for field in pairs(fields) do rule[field] = DEFAULTS[field] end
    for field, value in pairs(rule_of(screen.name, screen.description)) do rule[field] = value end
    rule.scale = scale or rule.scale or "auto"
    rule.output = screen.alike and screen.name or "desc:  " .. screen.description
    ours[rule.output] = true
    monitor(rule)
end

-- Gives each screen on what it should have, if it has a size or a rule from here reaches it: one sent for another
-- screen can. One that is as it was changes nothing, as Hyprland compares them
local function settle()
    local screens = screens_on()
    for _, screen in ipairs(screens) do
        local size, reached = size_of(screen), false
        for output in pairs(ours) do reached = reached or names(output, screen.name, screen.description) end
        if size or reached then send(screen, size and size.scale) end
    end
    return screens
end

local function load()
    local file = io.open(FILE, "r")
    if not file then return end
    for line in (file:read("a") or ""):gmatch("[^\n]+") do
        local scale, at, kind, description = line:match("^([%d.auto]+)\t([^\t]+)\t(%l+)\t(.*)$")
        scale = scale == "auto" and scale or tonumber(scale)
        if scale then table.insert(sizes, { scale = scale, at = at, alike = kind == "alike", description = description }) end
    end
    file:close()
end

local function save(all)
    local file = io.open(FILE .. ".new", "w")
    if not file then return false end
    local lines = { "# Settings writes this (Interface, Display size): the size of each screen" }
    for _, size in ipairs(all) do
        table.insert(lines, ("%s\t%s\t%s\t%s"):format(size.scale, size.at, size.alike and "alike" or "one", size.description))
    end
    local written = file:write(table.concat(lines, "\n"), "\n")
    return file:close() and written and os.rename(FILE .. ".new", FILE) and true or false
end

local function json(value)
    if type(value) == "string" then
        return '"' .. value:gsub('[%c"\\]', function(char) return ("\\u%04x"):format(char:byte()) end) .. '"'
    end
    return value == nil and "null" or tostring(value)
end

local function own_scale(screen)
    return tonumber(rule_of(screen.name, screen.description).scale) or "auto"
end

local function answer(screens, problem)
    local each = {}
    for _, screen in ipairs(screens) do
        local on, size = screen.monitor, size_of(screen)
        if on.enabled and not on.is_mirror then
            local serial = on.serial or ""
            local model = serial ~= "" and screen.description:sub(-#serial) == serial and screen.description:sub(1, -#serial - 1) or screen.description
            local placed = tostring(rule_of(screen.name, screen.description).position):find("^%-?%d+x%-?%d+$") ~= nil
            local parts = {}
            for _, field in ipairs({ { "name", screen.name }, { "model", model:match("^(.-)%s*$") }, { "width", on.width }, { "height", on.height },
                    { "x", on.x }, { "y", on.y }, { "scale", on.scale }, { "transform", on.transform }, { "chosen", size and size.scale },
                    { "own", own_scale(screen) }, { "placed", placed } }) do
                table.insert(parts, json(field[1]) .. ": " .. json(field[2]))
            end
            table.insert(each, "{" .. table.concat(parts, ", ") .. "}")
        end
    end
    local waiting = trial and ('{"name": %s, "left": %d}'):format(json(trial.size.at), math.max(0, trial.ends - os.time()))
    return ('{"screens": [%s], "trial": %s, "problem": %s}'):format(table.concat(each, ", "), waiting or "null", json(problem))
end

-- Hyprland leaves a floating window where it was, in points, and a larger size leaves it fewer: the window with the
-- question could be out of the screen, and nobody could say yes
local function bring_in(window)
    local on = window.monitor -- Nothing, if it has closed
    if not on or not window.floating then return end
    local width, height = on.width / on.scale, on.height / on.scale
    if on.transform % 2 == 1 then width, height = height, width end
    local left, top = window.at.x - on.x, window.at.y - on.y
    if left < 0 or top < 0 or left + window.size.x > width or top + window.size.y > height then
        hl.dispatch(hl.dsp.window.center({ window = "address:" .. window.address }))
    end
end

displaySizes = {}

function displaySizes.list()
    return answer(screens_on())
end

function displaySizes.undo()
    trial = nil
    return answer(settle())
end

-- SCALE is a number, or "auto" for Hyprland's own choice by how dense the screen is
function displaySizes.try(name, scale)
    trial = nil
    for _, screen in ipairs(screens_on()) do
        if screen.name == name then
            local size = { scale = scale, at = name, alike = screen.alike, description = screen.description }
            local mine = { size = size, ends = os.time() + TRIAL }
            trial = mine
            hl.timer(function()
                if trial == mine then displaySizes.undo() end
            end, { timeout = TRIAL * 1000, type = "oneshot" })
            local asker = hl.get_active_window()
            if asker then -- Once the size is another, and the window has fitted its own to it
                hl.timer(function() bring_in(asker) end, { timeout = 300, type = "oneshot" })
            end
        end
    end
    return answer(settle(), not trial and "gone" or nil)
end

-- For good, but for the size the screen's own rule gives: then there is nothing to keep, and the rule goes on deciding
function displaySizes.keep()
    if not trial then return answer(screens_on(), "over") end
    local size, all = trial.size, {}
    for _, other in ipairs(sizes) do
        if not is_of(other, { name = size.at, description = size.description, alike = size.alike }) then table.insert(all, other) end
    end
    local own = tonumber(rule_of(size.at, size.description).scale) or "auto"
    if own ~= size.scale and not (tonumber(own) and tonumber(size.scale) and math.abs(own - size.scale) < 0.004) then table.insert(all, size) end
    if not save(all) then return answer(screens_on(), "unsaved") end
    sizes, trial = all, nil
    return answer(settle())
end

-- A screen that isn't on has its rule waiting, for it to come on at its size: by the connector it was last on, as the
-- next isn't known. If it's another one, `settle` puts it right
function displaySizes.apply()
    local screens = screens_on()
    for _, size in ipairs(sizes) do
        local here = false
        for _, screen in ipairs(screens) do here = here or is_of(size, screen) end
        if not here then send({ name = size.at, description = size.description, alike = size.alike }, size.scale) end
    end
    settle()
end

load()
hl.on("monitor.added", settle)
hl.on("monitor.removed", function(screen) -- What comes in its place isn't what was asked about
    if trial and trial.size.at == screen.name then trial = nil end
end)
