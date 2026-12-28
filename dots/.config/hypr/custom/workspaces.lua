-- Each screen has workspaces of its own, 1, 2, 3... With several on, the first has Hyprland's 1 to 10, the second 11
-- to 20 and so on (workspaceGroupSize), each bound to its screen; with one, it has them all, as without this file.
-- What an unplugged screen leaves goes on after the ones of the screen it lands on, and back to its place when the
-- screen returns. It's done by giving workspaces another id, so their windows and tiling stay as they are.
--
-- Your own hl.workspace_rule with a `monitor` or `persistent` on a numbered workspace turns all of this off: those
-- numbers are yours.
--
-- The shell (HyprlandData.qml) and hyprlayout.py read which screen has which from the session's file, so that they say
-- 1 for the second screen's 11.

local stateHome = os.getenv("XDG_STATE_HOME")
if not stateHome or stateHome == "" then stateHome = os.getenv("HOME") .. "/.local/state" end
-- Every screen seen, a line each, first come first: the order they share the groups out in
local knownFile = stateHome .. "/quickshell/user/workspace-screens"
-- This session's: `on` first last name description, and `away` id place description
local sessionFile = (os.getenv("XDG_RUNTIME_DIR") or "") .. "/hypr/" .. (os.getenv("HYPRLAND_INSTANCE_SIGNATURE") or "") .. "/workspace-screens"

local ENDLESS = 0x3fffffff -- One screen's last. Past it are ids that aren't the user's: the lock screen's, and
local PASSING = 1000       -- first this many of ours, for a moment, as two may trade ids
local known = {}           -- Descriptions
local on = {}              -- The screens as last arranged: { key, name, first, last }
-- By workspace id: { key, place }, the screen it is of and its number there, where the id doesn't say: an unplugged
-- screen's on another, and one past a screen's tenth, whose number is its id
local away = {}
local pending = {}         -- The renumbering under way: { from, aside, to, at, ... }
local groups = 1           -- The most screens on at once since the config loaded, so how many groups have rules
local settled = false      -- Not until the session starts: its screens come one by one
local theirs = false       -- The user binds numbered workspaces themselves

local workspace_rule = hl.workspace_rule
hl.workspace_rule = function(spec)
    if type(spec) == "table" and (spec.monitor or spec.persistent) and not tostring(spec.workspace):find("^%a+:") then
        theirs = true
    end
    return workspace_rule(spec)
end

local function lines_of(path)
    local lines = {}
    local file = io.open(path, "r")
    if file then
        for line in (file:read("a") or ""):gmatch("[^\n]+") do table.insert(lines, line) end
        file:close()
    end
    return lines
end

local function write(path, lines)
    local file = io.open(path, "w")
    if not file then -- The shell makes its folder on its first run
        os.execute("mkdir -p \"$(dirname '" .. path:gsub("'", "'\\''") .. "')\"")
        file = io.open(path, "w")
    end
    if file then
        file:write(table.concat(lines, "\n"), #lines > 0 and "\n" or "")
        file:close()
    end
end

local function save_session()
    local lines = {}
    for _, screen in ipairs(on) do
        table.insert(lines, ("on\t%d\t%d\t%s\t%s"):format(screen.first, screen.last, screen.name, screen.key))
    end
    for id, home in pairs(away) do
        table.insert(lines, ("away\t%d\t%d\t%s"):format(id, home.place, home.key))
    end
    write(sessionFile, lines)
end

local function load()
    known = lines_of(knownFile)
    for _, line in ipairs(lines_of(sessionFile)) do
        local first, last, name, key = line:match("^on\t(%d+)\t(%d+)\t([^\t]*)\t(.*)$")
        if first then
            table.insert(on, { key = key, name = name, first = tonumber(first), last = tonumber(last) })
        end
        local id, place, from = line:match("^away\t(%d+)\t(%d+)\t(.*)$")
        if id then away[tonumber(id)] = { key = from, place = tonumber(place) } end
    end
end

-- The screens on, in the known order, each with its group; none while Hyprland is between screens
local function screens_on()
    local screens, rank = {}, {}
    for _, monitor in ipairs(hl.get_monitors()) do
        if monitor.name == "FALLBACK" then return {} end -- Hyprland's own, while there is no screen
        if monitor.enabled and not monitor.is_mirror then
            local description = monitor.description:gsub("%s+", " "):gsub("^ $", "")
            table.insert(screens, { name = monitor.name, id = monitor.id, plain = description ~= "" and description or monitor.name })
        end
    end
    -- Of two alike the first seen goes by its description, the other by its connector too. Each keeps the one it had
    local function claim(screen, key)
        if not screen.key and not rank[key] then screen.key, rank[key] = key, 0 end
    end
    local function named(screen) return screen.plain .. " " .. screen.name end
    for _, screen in ipairs(screens) do
        for _, was in ipairs(on) do
            if was.name == screen.name and (was.key == screen.plain or was.key == named(screen)) then claim(screen, was.key) end
        end
    end
    for _, screen in ipairs(screens) do
        for _, key in ipairs(known) do
            if key == named(screen) then claim(screen, key) end
        end
    end
    for _, screen in ipairs(screens) do
        claim(screen, screen.plain)
        claim(screen, named(screen))
    end
    -- Two never seen: a laptop's own first, as it's the one that is always there
    local function own(screen) return screen.name:find("^eDP") or screen.name:find("^LVDS") or screen.name:find("^DSI") end
    table.sort(screens, function(a, b)
        if (own(a) ~= nil) ~= (own(b) ~= nil) then return own(a) ~= nil end
        return a.id < b.id
    end)
    for i, key in ipairs(known) do
        if rank[key] == 0 then rank[key] = i end
    end
    local new = false
    for _, screen in ipairs(screens) do
        if rank[screen.key] == 0 then
            table.insert(known, screen.key)
            rank[screen.key] = #known
            new = true
        end
    end
    if new then write(knownFile, known) end
    table.sort(screens, function(a, b) return rank[a.key] < rank[b.key] end)
    for i, screen in ipairs(screens) do
        screen.first = (i - 1) * workspaceGroupSize + 1
        screen.last = #screens > 1 and i * workspaceGroupSize or ENDLESS
    end
    return screens
end

-- Hyprland ends a handler after 50 ms, wherever it is, so this goes on from where it was
local function renumber()
    local function change(move, id)
        hl.dispatch(hl.dsp.workspace.change_id({ workspace = tostring(move.at), id = id }))
        move.at = id
    end
    for _, move in ipairs(pending) do
        if move.at == move.from and move.at ~= move.to then change(move, move.aside) end
    end
    for _, move in ipairs(pending) do
        if move.at ~= move.to then change(move, move.to) end
    end
    pending = {}
end

-- Puts every workspace in its screen's group. Done again with nothing changed, it changes nothing.
local function arrange()
    renumber()
    local screens = screens_on()
    if #screens == 0 then return end
    groups = math.max(groups, #screens)
    local byName, byKey = {}, {}
    for _, screen in ipairs(screens) do
        byName[screen.name], byKey[screen.key] = screen, screen
    end

    local was_on = {}
    for _, screen in ipairs(on) do was_on[screen.key] = true end
    local taken, moves, highest = {}, {}, ENDLESS
    for _, workspace in ipairs(hl.get_workspaces()) do
        local id = workspace.id
        local here = workspace.monitor and byName[workspace.monitor.name]
        if id and not workspace.special and id <= ENDLESS + PASSING then
            highest = math.max(highest, id)
            if here then
                local was -- The screen whose group this id was in
                for _, screen in ipairs(on) do
                    if id >= screen.first and id <= screen.last then was = screen end
                end
                local home, place = away[id], nil
                if home then
                    if byKey[home.key] and not was_on[home.key] then here = byKey[home.key] end -- Its screen is back
                    if byKey[home.key] then home, place = nil, home.place end
                elseif was then
                    place = id - was.first + 1
                    if not byKey[was.key] then home = { key = was.key, place = place } end -- Its screen went
                    -- Hyprland's empty one for a new screen, or a guest
                    if home or was.key ~= here.key and workspace.windows == 0 then place = nil end
                elseif #on > 0 then
                    place = id <= ENDLESS and id or nil
                elseif workspace.windows > 0 then
                    place = (id - 1) % workspaceGroupSize + 1
                end
                table.insert(moves, { from = id, at = id, screen = here, place = place, home = home, windows = workspace.windows })
            else
                taken[id] = true
            end
        end
    end
    -- First those with a number to keep, then those that take the next free one, the empty last
    table.sort(moves, function(a, b)
        if (a.place ~= nil) ~= (b.place ~= nil) then return a.place ~= nil end
        if (a.windows > 0) ~= (b.windows > 0) then return a.windows > 0 end
        return a.from < b.from
    end)
    local past = (#screens > 1 and groups or 1) * workspaceGroupSize -- What a full group has no room for goes after it
    for _, move in ipairs(moves) do
        local first, last = move.screen.first, move.screen.last
        local to = move.place and first + move.place - 1
        if move.place and move.place > workspaceGroupSize then
            to = move.place > past and (#screens > 1 or #on == 1) and move.place or past + 1
            while taken[to] do to = to + 1 end
        elseif move.home then -- A guest goes after the screen's last, while the number keys reach that far
            to = first + workspaceGroupSize - 1
            while to > first and not taken[to - 1] do to = to - 1 end
        end
        if not to or taken[to] then
            to = first
            while taken[to] and to <= last do to = to + 1 end
            if to > last then
                to = past + 1
                while taken[to] do to = to + 1 end
            end
        end
        taken[to] = true
        move.to = to
    end

    away = {}
    for i, move in ipairs(moves) do
        move.aside = highest + i
        away[move.to] = move.home or #screens > 1 and move.to > past and { key = move.screen.key, place = move.to } or nil
    end
    on, pending = screens, moves
    if #screens > 1 then
        for _, screen in ipairs(screens) do
            for id = screen.first, screen.last do
                workspace_rule({ workspace = tostring(id), monitor = screen.name })
            end
        end
        for _, move in ipairs(moves) do
            if move.to > past then workspace_rule({ workspace = tostring(move.to), monitor = move.screen.name }) end
        end
    end
    renumber()
    save_session()
end

local function settle()
    if theirs then
        on, away = {}, {}
        save_session()
    elseif settled and not pcall(arrange) then
        hl.timer(arrange, { timeout = 50, type = "oneshot" })
    end
end

load()
hl.on("hyprland.start", function()
    settled = true
    settle()
end)
hl.on("config.reloaded", function()
    settled = settled or #hl.get_monitors() > 0
    settle()
end)
hl.on("monitor.added", settle)
hl.on("monitor.removed", settle)
hl.on("workspace.created", function(workspace)
    local id = workspace.id
    if not id or theirs or id > ENDLESS then return end
    local home -- One that closed and was opened anew is no longer the other screen's
    if #on > 1 and id > groups * workspaceGroupSize and workspace.monitor then
        for _, screen in ipairs(on) do
            if screen.name == workspace.monitor.name then home = { key = screen.key, place = id } end
        end
    end
    if home or away[id] then
        away[id] = home
        save_session()
    end
end)

-- The number keys count in the group of the one in use; from one past a screen's tenth, in the screen's own
local in_group = workspace_in_group
function workspace_in_group(n)
    local workspace = hl.get_active_workspace()
    if #on > 1 and workspace and workspace.monitor and (workspace.id or 0) > groups * workspaceGroupSize then
        for _, screen in ipairs(on) do
            if screen.name == workspace.monitor.name then return screen.first + n - 1 end
        end
    end
    return in_group(n)
end

require("custom.local")("workspaces")
