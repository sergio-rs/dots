-- Cut and join sections of the open video, losslessly (ffmpeg -c copy).
--   L       mark start, press again to mark end: the section is added
--   Shift+L remove the last section (or the pending start)
--   Ctrl+L  clear every section
--   Ctrl+E  export every section, in time order, joined into one clip
-- Sections show as marks on the seek bar. Cuts snap to keyframes.

local mp = require "mp"
local utils = require "mp.utils"
local msg = require "mp.msg"

local sections = {}   -- { {a, b}, ... }
local pending = nil   -- start of the section being marked
local file_chapters = nil

local function show(text, secs)
    mp.osd_message(text, secs or 3)
    msg.info(text)
end

local function fmt(t)
    return string.format("%d:%05.2f", math.floor(t / 60), t % 60)
end

local function sorted()
    local list = {}
    for _, s in ipairs(sections) do list[#list + 1] = s end
    table.sort(list, function(x, y) return x[1] < y[1] end)
    return list
end

-- Draw the sections as chapter marks; give the file's own chapters back when empty.
local function refresh()
    if #sections == 0 and not pending then
        if file_chapters then mp.set_property_native("chapter-list", file_chapters) end
        mp.set_property("ab-loop-a", "no")
        mp.set_property("ab-loop-b", "no")
        return
    end
    local marks = {}
    for i, s in ipairs(sorted()) do
        marks[#marks + 1] = { time = s[1], title = "section " .. i .. " start" }
        marks[#marks + 1] = { time = s[2], title = "section " .. i .. " end" }
    end
    if pending then marks[#marks + 1] = { time = pending, title = "start" } end
    table.sort(marks, function(x, y) return x.time < y.time end)
    mp.set_property_native("chapter-list", marks)
end

local function summary()
    local lines, total = {}, 0
    for i, s in ipairs(sorted()) do
        lines[#lines + 1] = string.format("%d  %s → %s", i, fmt(s[1]), fmt(s[2]))
        total = total + s[2] - s[1]
    end
    if pending then lines[#lines + 1] = "…  " .. fmt(pending) .. " → ?" end
    lines[#lines + 1] = string.format("total %s  ·  Ctrl+E export", fmt(total))
    return table.concat(lines, "\n")
end

local function mark()
    local pos = mp.get_property_number("time-pos")
    if not pos then return end
    if not pending then
        pending = pos
        mp.set_property_number("ab-loop-a", pos)
        mp.set_property("ab-loop-b", "no")
    elseif pos <= pending then
        show("End must be after start " .. fmt(pending))
        return
    else
        sections[#sections + 1] = { pending, pos }
        pending = nil
        mp.set_property("ab-loop-a", "no")
    end
    refresh()
    show(summary(), 4)
end

local function undo()
    if pending then
        pending = nil
    elseif #sections > 0 then
        table.remove(sections)
    else
        show("No sections")
        return
    end
    refresh()
    show(#sections == 0 and not pending and "Sections cleared" or summary(), 3)
end

local function clear()
    if #sections == 0 and not pending then
        show("No sections")
        return
    end
    sections, pending = {}, nil
    refresh()
    show("Sections cleared", 2)
end

-- One line saying why FFmpeg failed: a plain reason for the common cases, else its last line.
local function failure_reason(r)
    local err = r.stderr or ""
    if r.error_string == "init" then return "Could not run ffmpeg" end
    if err:find("Permission denied", 1, true) or err:find("Read%-only file system") then
        return "Can't write to this folder (read-only?)"
    end
    if err:find("No space left on device", 1, true) then return "No space left on the disk" end
    local last
    for raw in err:gmatch("[^\r\n]+") do
        local line = raw:gsub("^%s+", ""):gsub("%s+$", "")
        if line ~= "" and line ~= "Conversion failed!" then last = line end
    end
    return last and last:gsub("^%[[^%]]+%]%s*", "") or ("ffmpeg exited with status " .. tostring(r.status))
end

-- Runs ffmpeg; returns nil on success, else why it failed.
local function ffmpeg(args)
    local cmd = { "ffmpeg", "-hide_banner", "-loglevel", "error", "-y" }
    for _, a in ipairs(args) do cmd[#cmd + 1] = a end
    local r = mp.command_native({ name = "subprocess", args = cmd, capture_stderr = true, playback_only = false })
    if r.status == 0 then return nil end
    msg.error(r.stderr or "ffmpeg failed")
    return failure_reason(r)
end

local function export()
    local path = mp.get_property("path")
    if not path or path:match("^%a+://") then
        show("Open a local file first")
        return
    end
    local list = sorted()
    if #list == 0 then
        show("No sections: press L at the start and at the end")
        return
    end

    local dir, name = utils.split_path(path)
    local base, ext = name:match("^(.*)(%.[^%.]+)$")
    if not base then base, ext = name, ".mp4" end
    local out = utils.join_path(dir, base .. "_cut_" .. os.date("%Y%m%d_%H%M%S") .. ext)
    show(string.format("Exporting %d section(s)…", #list), 30)

    local tmp = string.format("/tmp/mpv-cut-%s-%d", mp.get_property("pid"), os.time())
    os.execute("mkdir -p '" .. tmp .. "'")
    local parts, err = {}, nil
    for i, s in ipairs(list) do
        local part = string.format("%s/%03d%s", tmp, i, ext)
        err = ffmpeg({ "-ss", tostring(s[1]), "-i", path, "-t", tostring(s[2] - s[1]),
                      "-c", "copy", "-avoid_negative_ts", "make_zero", part })
        if err then break end
        parts[#parts + 1] = "file '" .. part:gsub("'", "'\\''") .. "'"
    end
    if not err then
        local listfile = tmp .. "/list.txt"
        local f = io.open(listfile, "w")
        f:write(table.concat(parts, "\n"), "\n")
        f:close()
        err = ffmpeg({ "-f", "concat", "-safe", "0", "-i", listfile, "-c", "copy", out })
    end
    os.execute("rm -rf '" .. tmp .. "'")

    if err then
        show("✗ Export failed\n" .. err, 8)
    else
        show("✓ Saved " .. select(2, utils.split_path(out)), 6)
    end
end

mp.register_event("file-loaded", function()
    sections, pending = {}, nil
    file_chapters = mp.get_property_native("chapter-list")
end)

mp.add_key_binding("l", "cut-mark", mark)
mp.add_key_binding("L", "cut-undo", undo)
mp.add_key_binding("Ctrl+l", "cut-clear", clear)
mp.add_key_binding("Ctrl+e", "cut-export", export)
mp.register_script_message("export-loop", export)
