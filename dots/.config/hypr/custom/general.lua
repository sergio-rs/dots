-- The fork's own config: bin/dots install copies it over at each update. Yours goes in the file of the same
-- name in ~/.config/hypr/local/, which this one runs last.
-- See the corresponding files in ~/.config/hypr/hyprland for examples

local function output_of(command)
    local pipe = io.popen(command .. " 2>/dev/null")
    local output = pipe and pipe:read("a") or ""
    if pipe then
        pipe:close()
    end
    return output
end

-- What the shell's settings say (fork.json), read as Hyprland loads its config, so it is right before the shell is up;
-- the shell has Hyprland reload once it has saved a new one (ForkConfig.qml). jq reads the whole file before it says
-- anything, so a cut-off one says nothing.
local motion_scheme, keyboard_layout = output_of([[jq -rs 'if length == 1 then .[0] else error end
    | (.appearance | objects | .motionScheme | strings) // "", (.keyboardLayout | strings) // ""' \
    "${XDG_CONFIG_HOME:-$HOME/.config}/illogical-impulse/fork.json"]]):match("^([^\n]*)\n([^\n]*)\n$")

-- Whether XKB has the layout and it types every Latin letter and number with no more than Shift and AltGr: what a
-- password at the lock screen may need. Where the right Alt isn't AltGr, only Shift counts. scripts/keyboard_layouts.py in the shell offers the ones that do.
local function types_a_password(layout, variant)
    local keymap = output_of("xkbcli compile-keymap --layout '" .. layout .. "' --variant '" .. variant .. "'")
    local reached = keymap:match("key <RALT>[^}]*ISO_Level3_Shift") and 4 or 2
    local typed = {}
    for levels in keymap:gmatch("%[(%s[^%]%(]*)%]") do
        local level = 0
        for symbol in levels:gmatch("[^%s,]+") do
            level = level + 1
            typed[level <= reached and symbol or ""] = true
        end
    end
    for symbol in ("abcdefghijklmnopqrstuvwxyz0123456789"):gmatch(".") do
        if not typed[symbol] then
            return false
        end
    end
    return true
end

-- The keyboard layout, picked in the welcome window or in the shell's settings (General, "Keyboard layout"):
-- "layout" or "layout:variant". Without one that can type a password, US with AltGr for accents (its dead keys).
-- Loaded after hyprland.general (see hyprland.lua), so this wins even if an update resets that file's own.
local layout, variant = (keyboard_layout or ""):match("^([%w_-]+):?([%w_-]*)$")
if not layout or not types_a_password(layout, variant) then
    layout, variant = "us", "altgr-intl"
end
hl.config({
    input = {
        kb_layout = layout,
        kb_variant = variant,
    },
    general = {
        -- No window border.
        border_size = 0,
    }
})

-- By default Hyprland switches an HDR-capable monitor into HDR when a fullscreen app asks for it,
-- and back when it leaves: a full modeset each time, so the screen blanks and the monitor
-- re-syncs. Stay in SDR.
hl.config({
    render = {
        cm_auto_hdr = 0,
    },
})

-- Motion: three schemes, picked in the shell's settings (Quick, "Window motion"; fork.json's
-- appearance.motionScheme).
--
-- Each curve below is the cubic bezier nearest the step response of a spring from Material's motion
-- tokens (androidx compose material3, tokens 41.1.19). These beziers were chosen by eye;
-- Hyprland's own springs (hl.curve's type "spring") are untried here.
local curves = {
    -- Standard's spatial springs (damping 0.9), for what moves or scales. They pass their target by
    -- 0.15%, which this curve leaves out.
    spatial = {{0.24, 0.14}, {0.24, 1}},
    -- Expressive's default spatial spring (stiffness 380, damping 0.8). The curve passes its target by 2.5%, the spring by 1.5%.
    spatialBounce = {{0.32, 0.53}, {0.09, 1.16}},
    -- The effects springs (damping 1), for opacity.
    effects = {{0.26, 0.36}, {0.11, 1}},
    -- Leaving: AOSP's STANDARD_ACCELERATE.
    standardAccel = {{0.3, 0}, {1, 1}},
    -- The fork's ease-out until 9 Dec 2026, and still the curve of the shell's own motion
    -- (Tokens.motion.easeOut).
    calm = {{0.23, 1}, {0.32, 1}},
}
for name, points in pairs(curves) do
    hl.curve(name, { type = "bezier", points = points })
end

-- Each leaf's speed (in tenths of a second), curve and style.
--
-- Standard's speeds are the time its spring takes to settle within 0.2% of its target: the fast
-- spatial spring (stiffness 1400) 155 ms, the default (700) 220 ms, the fast effects spring (3800)
-- 140 ms, the default (1600) 210 ms. Three come from AOSP's desktop windowing instead: a window closes
-- down to 95% in 200 ms and is gone in a 100 ms linear fade (CloseDesktopTaskTransitionHandler), and
-- moves or resizes in 300 ms (ToggleResizeDesktopTaskTransitionHandler).
local standard = {
    -- Every fade without a leaf of its own (focus dim, shadows, an app's menus), which ran on end-4's
    -- global 800 ms.
    fade = {2.1, "effects"},
    -- Layers are the shell's panels and popups. The sidebars come and go the same way (their layer
    -- rules, custom/rules.lua).
    layersIn = {1.6, "spatial", "popin 97%"},
    fadeLayersIn = {1.4, "effects"},
    layersOut = {1.4, "effects", "fade"},
    fadeLayersOut = {1.4, "effects"},
    windowsIn = {2.2, "spatial", "popin 97%"},
    fadeIn = {1.4, "effects"},
    windowsOut = {2, "standardAccel", "popin 95%"},
    fadeOut = {1, "linear"},
    windowsMove = {3, "spatial", "slide"},
    -- Workspaces cross-fade with a fifth of a slide rather than sliding the whole screen across.
    workspaces = {3, "spatial", "slidefade 20%"},
    specialWorkspaceIn = {2.2, "spatial", "slidefadevert 20%"},
    specialWorkspaceOut = {2, "standardAccel", "slidefadevert 20%"},
}

local function with(base, changes)
    local scheme = {}
    for leaf, animation in pairs(base) do
        scheme[leaf] = animation
    end
    for leaf, animation in pairs(changes) do
        scheme[leaf] = animation
    end
    return scheme
end

local schemes = {
    standard = standard,
    -- Standard, with what comes in or moves on the bouncing curve. The workspace slide and every fade
    -- stay on curves that never pass their target. These four speeds are not from the tokens: they
    -- were chosen by eye.
    expressive = with(standard, {
        layersIn = {2.2, "spatialBounce", "popin 97%"},
        windowsIn = {3.0, "spatialBounce", "popin 97%"},
        windowsMove = {4.1, "spatialBounce", "slide"},
        specialWorkspaceIn = {3.0, "spatialBounce", "slidefadevert 20%"},
    }),
    -- The fork's motion until 9 Dec 2026, by eye: short, on one ease-out.
    calm = {
        layersIn = {1.8, "calm", "popin 97%"},
        fadeLayersIn = {1.8, "calm"},
        layersOut = {1.2, "calm", "fade"},
        fadeLayersOut = {1.2, "calm"},
        windowsIn = {1.6, "calm", "popin 97%"},
        fadeIn = {1.6, "calm"},
        windowsOut = {1.2, "calm", "popin 97%"},
        fadeOut = {1.2, "calm"},
        windowsMove = {2, "calm", "slide"},
        workspaces = {2, "calm", "slidefade 20%"},
        specialWorkspaceIn = {1.8, "calm", "slidefadevert 20%"},
        specialWorkspaceOut = {1.2, "calm", "slidefadevert 20%"},
    },
}

for leaf, animation in pairs(schemes[motion_scheme] or schemes.expressive) do
    hl.animation({
        leaf = leaf,
        enabled = true,
        speed = animation[1],
        bezier = animation[2],
        style = animation[3],
    })
end

require("custom.local")("general")
