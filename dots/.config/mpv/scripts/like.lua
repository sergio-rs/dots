-- Like what is playing: Ctrl+f or a click puts the file in "<folder> (liked)", beside its own folder
-- (beside, not inside, so playing the folder doesn't play its likes twice), as a hard link,
-- or a copy where the disk has none. That folder plays as a playlist of its own. Ctrl+f
-- again takes the file back out, also while playing the liked folder, as long as the
-- original is still in its folder.

local mp = require "mp"
local utils = require "mp.utils"
local msg = require "mp.msg"

local SUFFIX = " (liked)"

local function show(text)
    mp.osd_message(text, 2)
    msg.info(text)
end

local function run(...)
    local r = mp.command_native({name = "subprocess", args = {...}, playback_only = false,
                                 capture_stderr = true})
    return r.status == 0, (r.stderr or ""):gsub("%s+$", "")
end

local function toggle()
    local path = mp.get_property("path")
    if not path or path:find("^%a[%w+.-]*://") then return show("Only local files can be liked") end
    path = mp.command_native({"normalize-path",  -- without ./ or ../
                              utils.join_path(mp.get_property("working-directory"), path)})
    local folder, name = utils.split_path(path)
    folder = folder:gsub("/$", "")

    local original, liked = path, folder .. SUFFIX .. "/" .. name
    if folder:sub(-#SUFFIX) == SUFFIX then
        original, liked = folder:sub(1, -#SUFFIX - 1) .. "/" .. name, path
    end
    if utils.file_info(liked) then
        -- the liked one may be the last copy (the original deleted, even while playing)
        if not utils.file_info(original) then return show("The original is gone: kept in" .. SUFFIX) end
        local ok, err = os.remove(liked)
        return show(ok and ("Unliked: " .. name) or ("Couldn't unlike: " .. tostring(err)))
    end
    local ok, err = run("mkdir", "-p", "--", (utils.split_path(liked)))
    if ok then
        ok, err = run("ln", "-L", "--", original, liked)  -- -L: a link's target, not the link
        if not ok then ok, err = run("cp", "--reflink=auto", "-n", "--", original, liked) end
    end
    show(ok and ("Liked: " .. name) or ("Couldn't like: " .. err))
end

mp.add_key_binding("Ctrl+f", "like-toggle", toggle)
-- a double click (fullscreen) clicks twice: only its first click counts
local last_click = -math.huge  -- mp.get_time() starts near 0
mp.add_key_binding("MBTN_LEFT", "like-click", function()
    local now = mp.get_time()
    if now - last_click > 0.5 then toggle() end
    last_click = now
end)
