-- The size Settings chose for each screen (Interface, "Display size"), over whichever rule the screen has: only its
-- scale is another, and the mode, position, rotation, VRR and HDR are the rule's. hyprland.lua loads this before the
-- first file with an hl.monitor and calls apply() after the last one (monitors.lua, which nwg-displays writes), so the
-- choice wins wherever the screen's rule is, and no file with a rule is written.
--
-- Hyprland gives a screen the last rule that names it, whole. So this keeps the rules as they come, and makes the
-- chosen one from the fields of the one that would win. It goes by connector, the one name that reaches no other screen.
--
-- A new size is on trial for some seconds and then goes back, unless keep() comes first. The trial is Hyprland's and
-- not the shell's: it ends whatever becomes of the window that asked. The shell (services/DisplaySize.qml) calls
-- list(), try(), keep() and undo() through `hyprctl repl`, and each answers with all there is to show, as JSON.
--
-- A size is "auto" or a whole number of 120ths: Hyprland takes no other scale.

-- Beside the shell's other choices for Hyprland: bin/dots never writes over that folder
local FILE = os.getenv("HOME") .. "/.config/hypr/hyprland/shellOverrides/display-sizes"
local TRIAL = 15 -- Seconds
local LEAST_SIDE = 600 -- Points: less than this, and the Settings window doesn't fit
local STEPS, NEAR = { 120, 150, 180, 210, 240, 300, 360 }, 12
-- What each field is when no rule says. Hyprland has no word for no `icc`, nor for no modeline (see `locked`)
local DEFAULTS = { mode = "preferred", position = "auto", scale = "auto", reserved = 0, disabled = false, transform = 0, mirror = "", bitdepth = 8,
    cm = "srgb", sdr_eotf = "default", sdrbrightness = 1, sdrsaturation = 1, vrr = -1, supports_wide_color = 0, supports_hdr = 0,
    sdr_min_luminance = 0.2, sdr_max_luminance = 80, min_luminance = -1, max_luminance = -1, max_avg_luminance = -1 }

local monitor = hl.monitor
local rules = {}   -- The user's and the desktop's, the last one winning: { output, modeline, fields }, as Hyprland adds them up
local used = { scale = true } -- The fields any of them has
local sizes = {}   -- Kept: { size, at, description }
local waiting = {} -- The connectors of those whose screen can still come for the first time
local given = {}   -- The connectors Hyprland was given a rule for here
local trial        -- { at, description, size, ends, sure }: `sure` once the screen is seen to have it
local problem      -- What went wrong since the last answer: "refused", "overlap" or "unsaved"
local settle

hl.monitor = function(spec)
    local done = monitor(spec)
    if type(spec) ~= "table" or type(spec.output) ~= "string" then return done end
    local rule = { output = spec.output, fields = {} }
    for i, other in ipairs(rules) do
        if other.output == spec.output then
            rule = table.remove(rules, i)
            break
        end
    end
    for field, value in pairs(spec) do
        local known = field == "reserved_area" and "reserved" or field -- Two names for one
        if field == "mode" and tostring(value):lower():find("^modeline") then
            rule.modeline = value
        elseif field == "mode" and tostring(value):find("^%d+x%d+$") then -- One with no rate keeps the rate there was
            value = value .. (tostring(rule.fields.mode):match("@[%d.]+$") or "@60")
        end
        if field ~= "output" then rule.fields[known], used[known] = value, true end
    end
    table.insert(rules, rule)
    if next(given) then settle() end
    return done
end

local function rule_of(name, description)
    local full = description and ("%s (%s)"):format(description, name) -- As Hyprland has it; its start is what hyprctl says
    for i = #rules, 1, -1 do
        local wanted = full and rules[i].output:match("^desc:%s*(.-)%s*$")
        if rules[i].output == name or wanted and full:sub(1, #wanted) == wanted then return rules[i] end
    end
    for _, rule in ipairs(rules) do
        if rule.output == "" then return rule end
    end
    return { fields = {} }
end

-- Hyprland adds a rule to the one it has for that connector, and there is no taking one back. So one of these two in
-- the screen's rule and not in the connector's would stay for the next screen there, and the other way round for this one
local function locked(screen)
    local rule, bare = rule_of(screen.name, screen.description), rule_of(screen.name)
    return rule.fields.icc ~= bare.fields.icc or rule.modeline ~= bare.modeline
end

local function own_size(screen)
    local scale = tonumber(rule_of(screen.name, screen.description).fields.scale)
    return scale and math.floor(scale * 120 + 0.5) or "auto"
end

local function screens_on()
    local screens = {}
    for _, on in ipairs(hl.get_monitors({ all = true })) do
        if on.name ~= "FALLBACK" then -- Hyprland's own, while there is no screen
            local screen = { name = on.name, description = on.description:match("^%s*(.-)%s*$"), on = on, size = math.floor(on.scale * 120 + 0.5) }
            screen.shown = on.enabled and not on.is_mirror
            screen.placed = tostring(rule_of(screen.name, screen.description).fields.position):find("^%-?%d+x%-?%d+$") ~= nil
            table.insert(screens, screen)
        end
    end
    return screens
end

-- A few sizes for a screen of these pixels: the nearest to each step that leaves a whole number of points each way
-- (Hyprland changes any other), clearly larger than the one before and with room for a window
local function sizes_for(on)
    local found = {}
    for _, step in ipairs(STEPS) do
        for i = 0, NEAR * 2 do
            local size = step + (i % 2 == 1 and 1 or -1) * ((i + 1) // 2)
            if size >= 120 and on.width * 120 % size == 0 and on.height * 120 % size == 0 then
                if math.min(on.width, on.height) * 120 / size >= LEAST_SIDE and size >= (found[#found] or 0) * 1.1 then table.insert(found, size) end
                break
            end
        end
    end
    return found
end

local function has(list, value)
    for _, each in ipairs(list) do
        if each == value then return true end
    end
    return false
end

-- Whether the screen, at this size, comes within SLACK points of another: with none, whether it would lie over one.
-- Hyprland itself moves one with no place of its own out of the way
local function meets(screen, size, screens, slack)
    local function box(of, at)
        local width, height = of.on.width * 120 / at, of.on.height * 120 / at
        if of.on.transform % 2 == 1 then width, height = height, width end
        return of.on.x, of.on.y, of.on.x + width, of.on.y + height
    end
    local left, top, right, bottom = box(screen, size)
    for _, other in ipairs(screens) do
        if other.shown and other.name ~= screen.name and (slack > 0 or screen.placed and other.placed) then
            local l, t, r, b = box(other, other.size)
            if left < r + slack and l < right + slack and top < b + slack and t < bottom + slack then return true end
        end
    end
    return false
end

-- What is kept for this screen on this connector or, for one that has moved, on the only other it is known on, if no
-- other screen here could be the one meant. Nothing that Settings wouldn't offer for it
local function size_of(screen, screens)
    if trial and trial.at == screen.name then return trial.size end
    local here, elsewhere = nil, {}
    for _, kept in ipairs(sizes) do
        if kept.description == screen.description then
            if kept.at == screen.name then here = kept else table.insert(elsewhere, kept) end
        end
    end
    for _, other in ipairs(screens) do
        if other.name ~= screen.name and other.description == screen.description then elsewhere = {} end
    end
    local kept = here or #elsewhere == 1 and screen.description ~= "" and elsewhere[1]
    if kept and (kept.size == "auto" or not screen.on or has(sizes_for(screen.on), kept.size)) then return kept.size end
end

local function give(output, fields, size)
    local spec = {}
    for field, value in pairs(fields) do spec[field] = value end
    if size then spec.scale = size == "auto" and size or size / 120 end
    spec.output = output
    monitor(spec)
end
-- Every field is written, for none that was on this connector before to stay
local function give_whole(name, rule, size)
    local fields = {}
    for field in pairs(used) do fields[field] = DEFAULTS[field] end
    for field, value in pairs(rule.fields) do fields[field] = value end
    give(name, fields, size)
end

-- The user's rules as if there were none from here, then one for each screen with a size. Hyprland applies them
-- together, and does nothing to a screen whose rule is as it was
settle = function()
    local screens, wanted = screens_on(), {}
    local function want(screen)
        local rule, size = rule_of(screen.name, screen.description), size_of(screen, screens)
        -- Hyprland doesn't say when a screen comes that its rule has off, so it couldn't be put right
        if size and not rule.fields.disabled and not locked(screen) then wanted[screen.name] = { rule = rule, size = size } end
    end
    for _, kept in ipairs(sizes) do
        if waiting[kept.at] then want({ name = kept.at, description = kept.description }) end
    end
    for _, screen in ipairs(screens) do
        waiting[screen.name], wanted[screen.name] = nil, nil
        want(screen)
    end
    if next(given) then
        for name in pairs(given) do give_whole(name, rule_of(name)) end
        for _, rule in ipairs(rules) do give(rule.output, rule.fields) end
    end
    for name, new in pairs(wanted) do
        given[name] = true
        give_whole(name, new.rule, new.size)
    end
end

local function load()
    local file = io.open(FILE, "r")
    if not file then return end
    for line in (file:read("a") or ""):gmatch("[^\n]+") do
        local size, at, description = line:match("^(%w+)\t([^%c]+)\t([^%c]*)$")
        size = size == "auto" and size or size and size:find("^%d+$") and math.tointeger(tonumber(size))
        if size and (size == "auto" or size >= STEPS[1] and size <= STEPS[#STEPS] + NEAR) then
            table.insert(sizes, { size = size, at = at, description = description })
            waiting[at] = true
        end
    end
    file:close()
end

local function save(all)
    local file = io.open(FILE .. ".new", "w")
    if not file then return false end
    local lines = { "# Settings writes this (Interface, Display size): the size of each screen in 120ths, its connector and what it is" }
    for _, kept in ipairs(all) do table.insert(lines, ("%s\t%s\t%s"):format(kept.size, kept.at, kept.description)) end
    local written = file:write(table.concat(lines, "\n"), "\n")
    return file:close() and written and os.rename(FILE .. ".new", FILE) and true or false
end

local function json(value)
    if type(value) == "table" then
        local parts = {}
        for _, each in ipairs(value) do table.insert(parts, type(each) == "table" and json(each[1]) .. ": " .. json(each[2]) or json(each)) end
        return (type(value[1]) == "table" and "{%s}" or "[%s]"):format(table.concat(parts, ", "))
    elseif type(value) == "string" then
        return '"' .. value:gsub('[%c"\\]', function(char) return ("\\u%04x"):format(char:byte()) end) .. '"'
    end
    return value == nil and "null" or tostring(value)
end

local function answer()
    local screens, each = screens_on(), {}
    for _, screen in ipairs(screens) do
        if screen.shown then
            local on, chosen, own = screen.on, size_of(screen, screens), own_size(screen)
            local offered, cramped = {}, false
            for _, size in ipairs(sizes_for(on)) do
                if size == screen.size or not meets(screen, size, screens, 0) then table.insert(offered, size) else cramped = true end
            end
            if (chosen or own) ~= "auto" and not has(offered, screen.size) then table.insert(offered, screen.size) end
            table.sort(offered)
            local serial = on.serial or ""
            local model = serial ~= "" and screen.description:sub(-#serial) == serial and screen.description:sub(1, -#serial - 1) or screen.description
            table.insert(each, json({ { "name", screen.name }, { "model", model:match("^(.-)%s*$") }, { "width", on.width }, { "height", on.height },
                { "size", screen.size }, { "chosen", chosen }, { "own", own }, { "offered", offered }, { "cramped", cramped }, { "locked", locked(screen) },
                { "apart", chosen ~= nil and #screens > 1 and not meets(screen, screen.size, screens, 1) } }))
        end
    end
    local left = trial and json({ { "name", trial.at }, { "left", math.max(0, trial.ends - os.time()) }, { "sure", trial.sure } }) or "null"
    local said = ('{"screens": [%s], "trial": %s, "problem": %s}'):format(table.concat(each, ", "), left, json(problem))
    problem = nil
    return said
end

-- Hyprland leaves a floating window where it was, in points, and a larger size leaves it fewer: the window with the
-- question could be out of the screen, and nobody could say yes
local function bring_in(window)
    local on = window and window.monitor -- Nothing, if it has closed
    if not on or not window.floating then return end
    local width, height = on.width / on.scale, on.height / on.scale
    if on.transform % 2 == 1 then width, height = height, width end
    local left, top = window.at.x - on.x, window.at.y - on.y
    if left < 0 or top < 0 or left + window.size.x > width or top + window.size.y > height then
        hl.dispatch(hl.dsp.window.center({ window = "address:" .. window.address }))
    end
end

-- The trial is over: each screen has what is kept for it, or its own
local function finish(why)
    trial, problem = nil, why
    settle()
end

-- What is wrong with the size on trial, as its screen is now
local function fault()
    local screens = screens_on()
    for _, screen in ipairs(screens) do
        if screen.name == trial.at then
            if trial.size ~= "auto" and screen.size ~= trial.size then return "refused" end
            return meets(screen, screen.size, screens, 0) and "overlap" or nil
        end
    end
end

-- Hyprland changes the size a moment after it is given, and another program can hold the screen to a scale of its own.
-- What "auto" comes to isn't known, so it is given the time
local function watch(mine, asker, looks)
    hl.timer(function()
        if trial ~= mine then return end
        local wrong = fault()
        if looks > 1 and (wrong == "refused" or mine.size == "auto" and looks > 3) then
            watch(mine, asker, looks - 1)
        elseif wrong then
            finish(wrong)
        else
            mine.sure = true
            bring_in(asker)
        end
    end, { timeout = 300, type = "oneshot" })
end

displaySizes = { apply = settle, list = answer }

function displaySizes.undo()
    finish()
    return answer()
end

function displaySizes.try(name, size)
    finish()
    for _, screen in ipairs(screens_on()) do
        if screen.name == name and not locked(screen) and (size == "auto" or has(sizes_for(screen.on), size)) then
            local mine = { at = name, description = screen.description, size = size, ends = os.time() + TRIAL, sure = false }
            trial = mine
            settle()
            watch(mine, hl.get_active_window(), 6)
            hl.timer(function()
                if trial == mine then finish() end
            end, { timeout = TRIAL * 1000, type = "oneshot" })
        end
    end
    return answer()
end

-- For good. The size the screen's own rule gives is nothing to keep, and the rule goes on deciding, unless one kept on
-- another connector would come instead
function displaySizes.keep()
    if not trial or not trial.sure then return answer() end
    local all, elsewhere, why = {}, false, fault()
    for _, kept in ipairs(sizes) do
        if kept.at ~= trial.at or kept.description ~= trial.description then
            table.insert(all, kept)
            elsewhere = elsewhere or kept.description == trial.description
        end
    end
    if elsewhere or trial.size ~= own_size({ name = trial.at, description = trial.description }) then
        table.insert(all, { size = trial.size, at = trial.at, description = trial.description })
    end
    if not why and not save(all) then why = "unsaved" end
    if not why then sizes = all end
    finish(why)
    return answer()
end

load()
-- After a screen comes or goes, or has another mode, which other sizes fit
hl.on("monitor.layout_changed", settle)
hl.on("monitor.removed", function(screen) -- What comes in its place isn't what was asked about
    if trial and trial.at == screen.name then trial = nil end
end)
