-- Every shortcut is in hyprland/keybinds.lua. Yours go in ~/.config/hypr/local/keybinds.lua, which this runs last: an
-- hl.bind there adds one, and as it never replaces one on the same keys (both would run), hl.unbind those first.

require("custom.local")("keybinds")
