-- The size Settings chose for the laptop's own screen (Interface, "Display size"), over whichever rule it has: only the
-- scale is another. hyprland.lua loads this before the first file with an hl.monitor and calls apply() after the last
-- one, so no file with a rule is written. Hyprland gives a screen the last rule that names it, whole. This keeps the
-- rules as they come, and writes one by the built-in screen's connector, where no other screen is ever plugged in.
--
-- A new size is on trial for some seconds and then goes back, unless keep() comes first. The trial is Hyprland's, so it
-- ends whatever becomes of the window that asked. The shell (services/DisplaySize.qml) calls these through
-- `hyprctl repl`, and each answers with all there is to show, as JSON. A size is a whole number of 120ths, as
-- Hyprland takes no other scale.

-- Beside the shell's other choices for Hyprland: bin/dots never writes over that folder
local FILE = os.getenv("HOME") .. "/.config/hypr/hyprland/shellOverrides/display-size"
local TRIAL = 15 -- Seconds
local LEAST_SIDE = 600 -- Points: less than this, and the Settings window doesn't fit

local monitor = hl.monitor
local rules = {} -- The user's and the desktop's, the last one winning: { output, fields, modeline, rate }, as Hyprland adds them up
local kept       -- { at, size }: the connector it was chosen on
local trial      -- { size, ends }
local written, automatic -- Whether a rule was written here, and the size the screen had before
local problem    -- What went wrong since the last answer: "refused", "overlap" or "unsaved"
local settle

local function rule_by(output)
    for i, rule in ipairs(rules) do
        if rule.output == output then return rule, i end
    end
end

hl.monitor = function(spec)
    monitor(spec)
    if type(spec) ~= "table" or type(spec.output) ~= "string" then return end
    local rule, i = rule_by(spec.output)
    rule = i and table.remove(rules, i) or { output = spec.output, fields = {} }
    for field, value in pairs(spec) do rule.fields[field] = value end
    rule.modeline = rule.modeline or tostring(spec.mode):lower():find("^modeline")
    rule.rate = tostring(spec.mode):match("^%d+x%d+@([%d.]+)") or rule.rate
    table.insert(rules, rule)
    if written then settle() end
end

local function rule_of(screen)
    local full = ("%s (%s)"):format(screen.description:match("^%s*(.-)%s*$"), screen.name) -- As Hyprland has it
    for i = #rules, 1, -1 do
        local wanted = rules[i].output:match("^desc:%s*(.-)%s*$")
        if rules[i].output == screen.name or wanted and full:sub(1, #wanted) == wanted then return rules[i] end
    end
    return rule_by("") or { fields = {} }
end

-- What to write for the screen to have the rule it has. Hyprland adds it to the connector's own, with no way to take a
-- field out. So nothing where that one lost to another, or where the rule has the screen off or as a mirror, or a
-- modeline but by another name: the size is then the config's alone
local function whole(screen)
    local rule, own, spec = rule_of(screen), rule_by(screen.name), {}
    if not screen.enabled or screen.is_mirror or rule.fields.disabled or (rule.fields.mirror or "") ~= "" then return end
    if rule ~= own and (own or rule.modeline) then return end
    for field, value in pairs(own and {} or rule.fields) do spec[field] = value end
    -- With no rate, Hyprland keeps the rule's last one, or its default. Not the screen's: a reload may be changing it
    if tostring(spec.mode):find("^%d+x%d+$") then spec.mode = spec.mode .. "@" .. (rule.rate or 60) end
    spec.output, spec.scale = screen.name, rule.fields.scale or "auto"
    return spec
end

local function size_now(screen)
    return math.floor(screen.scale * 120 + 0.5)
end

-- Where it is and ends, in points, and whether its rule says where: Hyprland puts any other beside the rest
local function box(screen, size)
    local width, height = screen.width * 120 / size, screen.height * 120 / size
    if screen.transform % 2 == 1 then width, height = height, width end
    local placed = tostring(rule_of(screen).fields.position):find("^%-?%d+x%-?%d+$")
    return screen.x, screen.y, screen.x + width, screen.y + height, placed
end

local function overlaps(screen, size, others)
    local left, top, right, bottom, placed = box(screen, size)
    for _, other in ipairs(others) do
        local l, t, r, b, too = box(other, size_now(other))
        if placed and too and left < r and l < right and top < b and t < bottom then return true end
    end
end

-- The built-in screen (the first, if there are two), its rule, the sizes it can have as the screens are now, whether
-- another is left out as it would lie over one, and the one it's to have, if not the configured one. The sizes leave a
-- whole number of points each way (Hyprland changes any other), each at least a quarter larger than the one before
local function look()
    local on, others = nil, {}
    for _, screen in ipairs(hl.get_monitors({ all = true })) do
        local kind = screen.name:match("^(%a+)%-[%w-]+$")
        if not on and (kind == "eDP" or kind == "LVDS" or kind == "DSI") then
            on = screen
        elseif screen.enabled and not screen.is_mirror then
            table.insert(others, screen)
        end
    end
    local spec = on and whole(on)
    if not spec then return on end
    if not written and not kept then automatic = size_now(on) end
    local wanted = trial and trial.size or kept and kept.at == on.name and kept.size
    local offered, least, cramped, chosen = {}, 120, false, nil
    for size = 120, math.min(on.width, on.height) * 120 // LEAST_SIDE do
        if size >= least and on.width * 120 % size == 0 and on.height * 120 % size == 0 then
            least = size * 1.25
            if overlaps(on, size, others) then
                cramped = true
            else
                table.insert(offered, size)
                chosen = size == wanted and size or chosen
            end
        end
    end
    return on, spec, offered, cramped, chosen
end

settle = function()
    local _, spec, _, _, size = look()
    if trial and not size then
        trial, problem = nil, spec and "overlap" or nil
        return settle()
    end
    if not spec or not size and not written then return end
    if size then spec.scale = size / 120 end
    written = true
    monitor(spec)
end

local function answer()
    local on, spec, offered, cramped, size = look()
    local screen = "null"
    if on then
        local scale = tonumber(rule_of(on).fields.scale)
        local own = scale and math.floor(scale * 120 + 0.5) or automatic
        screen = ('{"name": "%s", "width": %d, "height": %d, "size": %d, "own": %s, "chosen": %s, "kept": %s, "offered": [%s], "cramped": %s, "fixed": %s}'):format(
            on.name, on.width, on.height, size_now(on), own or "null", size or "null", kept and kept.at == on.name and kept.size or "null",
            table.concat(offered or {}, ", "), cramped or false, not spec)
    end
    local left = on and trial and ('{"left": %d, "sure": %s}'):format(math.max(0, trial.ends - os.time()), size_now(on) == trial.size) or "null"
    local said = ('{"screen": %s, "trial": %s, "problem": %s}'):format(screen, left, problem and '"' .. problem .. '"' or "null")
    problem = nil
    return said
end

displaySize = { apply = settle, list = answer }

function displaySize.undo()
    trial = nil
    settle()
    return answer()
end

-- With no size, as configured
function displaySize.set(at, size)
    local file = io.open(FILE .. ".new", "w")
    local all = file and file:write("# Settings writes this (Interface, Display size): the screen, and its size in 120ths\n", size and at .. "\t" .. size .. "\n" or "")
    if file and file:close() and all and os.rename(FILE .. ".new", FILE) then kept = size and { at = at, size = size } else problem = "unsaved" end
    return displaySize.undo()
end

function displaySize.keep()
    local on = look()
    if trial and on and size_now(on) == trial.size then return displaySize.set(on.name, trial.size) end
    return answer()
end

-- Hyprland leaves a floating window where it was, in points, and a larger size leaves it fewer: ASKER, with the
-- question, could be out of the screen, and nobody could say yes
local function bring_in(asker)
    local screen = asker and asker.monitor -- Nothing, if it has closed
    if not screen or not asker.floating then return end
    local left, top, right, bottom = box(screen, size_now(screen))
    if asker.at.x < left or asker.at.y < top or asker.at.x + asker.size.x > right or asker.at.y + asker.size.y > bottom then
        hl.dispatch(hl.dsp.window.center({ window = "address:" .. asker.address }))
    end
end

function displaySize.try(size)
    local mine, asker = { size = size, ends = os.time() + TRIAL }, hl.get_active_window()
    trial = mine
    settle()
    for _, time in ipairs({ 500, 2000, TRIAL * 1000 }) do
        hl.timer(function()
            if trial ~= mine or not look() then return end
            bring_in(asker)
            local refused = time > 500 and size_now(look()) ~= size -- Another program can hold it to a scale of its own
            if refused or time > 2000 then trial, problem = nil, refused and "refused" or nil end
            settle()
        end, { timeout = time, type = "oneshot" })
    end
    return answer()
end

local file = io.open(FILE, "r")
if file then
    local at, size = file:read("a"):match("\n([%w-]+)\t(%d%d%d)\n$")
    kept = at and { at = at, size = tonumber(size) }
    file:close()
end
hl.on("monitor.layout_changed", settle) -- After a screen comes or goes, or has another mode
