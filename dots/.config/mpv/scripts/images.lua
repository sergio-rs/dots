-- Left and Right go to the previous and next file while an image shows (a slideshow), as
-- seeking means nothing there. A video, or a song's cover art, keeps them for seeking.
local function step(command)
    return function() mp.command(command) end
end

local function update()
    local track = mp.get_property_native("current-tracks/video")
    if track and track.image and not track.albumart then
        mp.add_forced_key_binding("RIGHT", "images-next", step("playlist-next"), {repeatable = true})
        mp.add_forced_key_binding("LEFT", "images-prev", step("playlist-prev"), {repeatable = true})
    else
        mp.remove_key_binding("images-next")
        mp.remove_key_binding("images-prev")
    end
end

-- Between two files there is no track for a moment. The arrows stay as they were through it: taken away there and
-- given back once the next image was in, a Right pressed as it came seeked instead, and the slideshow stood still.
-- The file that comes says what they are, a song with no picture too (no track, so only its load tells).
mp.observe_property("current-tracks/video", "native", function(_, track)
    if track then update() end
end)
mp.register_event("file-loaded", update)
