-- The fork's own config: bin/dots install copies it over at each update. Yours goes in the file of the same
-- name in ~/.config/hypr/local/, which this one runs last.
-- See the corresponding files in ~/.config/hypr/hyprland for examples

hl.on("hyprland.start", function ()
    -- earlyoom says which process it ended on the system bus; this passes it on as a notification (the Low
    -- memory module installs it).
    hl.exec_cmd("command -v systembus-notify > /dev/null && systembus-notify")
end)

require("custom.local")("execs")
