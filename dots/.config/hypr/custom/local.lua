-- ~/.config/hypr/local/ is yours: bin/dots install copies this folder over at each update, and never writes there.
-- Each file here ends by running its namesake from it (local/keybinds.lua after keybinds.lua), so yours comes
-- last and wins: an hl.unbind there takes off one of the fork's binds.
return function(name)
    local path = os.getenv("HOME") .. "/.config/hypr/local/" .. name .. ".lua"
    local file = io.open(path, "r")
    if file then
        file:close()
        dofile(path)
    end
end
