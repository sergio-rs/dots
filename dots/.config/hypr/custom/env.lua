-- The fork's own config: bin/dots install copies it over at each update. Yours goes in the file of the same
-- name in ~/.config/hypr/local/, which this one runs last.
-- See the corresponding files in ~/.config/hypr/hyprland for examples

-- bin/dots install links dots into this folder, which a clean Arch leaves off PATH: with it here, dots runs in
-- the desktop's terminal.
local bin = os.getenv("XDG_BIN_HOME")
if not bin or bin == "" then
    bin = os.getenv("HOME") .. "/.local/bin"
end
local path = os.getenv("PATH") or ""
if not (":" .. path .. ":"):find(":" .. bin .. ":", 1, true) then
    hl.env("PATH", bin .. ":" .. path)
end

require("custom.local")("env")
