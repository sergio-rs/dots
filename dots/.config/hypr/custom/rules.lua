-- The fork's own config: bin/dots install copies it over at each update. Yours goes in the file of the same
-- name in ~/.config/hypr/local/, which this one runs last.
-- See the corresponding files in ~/.config/hypr/hyprland for examples

-- The system update terminal (Quickshell's "Update now" buttons, apps.update/apps.updateAll)
-- is spawned detached, so the dwindle layout tiles it in wherever the currently active
-- workspace happens to have room - if that workspace already has a couple of windows open, it
-- can get squeezed into a barely-visible sliver instead of a usable terminal. Float and center
-- it instead so it's always a normal, visible, appropriately-sized window regardless of what
-- else is tiled in that workspace.
hl.window_rule({match = {title = "^(System Update)$" },                      float = true})
hl.window_rule({match = {title = "^(System Update)$" },                      center = true})
hl.window_rule({match = {title = "^(System Update)$" },                      size = {"(monitor_w*0.5)", "(monitor_h*0.65)"} })


-- Keep the bar drawing in front of other panels it may overlap (e.g. a pinned left/right
-- sidebar spans the same row while the bar is anchored top+left+bottom): without this, whichever
-- panel mapped later wins the stacking order, so the bar could render behind the sidebar.
hl.layer_rule({ match = { namespace = "quickshell:bar" }, order = -1})

-- Reserve the bar's row before anything else on its level: panels that reserve space are laid out
-- in this order, each in what the ones before it left. The bar goes away while the screen is locked
-- or it's toggled off, so without this it comes back after a pinned sidebar left open, which has
-- by then taken the full height and stays up under the bar until it's reopened.
hl.layer_rule({ match = { namespace = "quickshell:barSpacer" }, order = 1})


-- The fork's bar cards (PopupFrame) are quickshell:popupSwitch, which isn't animated: a card grows from its
-- widget by itself.
hl.layer_rule({ match = { namespace = "quickshell:popup.*" }, xray = false}) -- No weird color for bar tooltips (this in theory should suffice)
hl.layer_rule({ match = { namespace = "quickshell:popup.*" }, ignore_alpha = 1}) -- No weird color for bar tooltips (but somehow this is necessary)
hl.layer_rule({ match = { namespace = "quickshell:popupSwitch" }, no_anim = true})

-- The sidebars slide in from their own edge and back out to it in the shell (common/SidebarSlide.qml), on the Pixel's
-- shade's curves at a desktop's pace, which Hyprland can't give one layer: its own animation would play on top. Everything else on a layer
-- keeps the scheme's own style (custom/general.lua's layersIn and layersOut): a fade with a slight zoom.
hl.layer_rule({ match = { namespace = "quickshell:sidebarLeft" }, no_anim = true})
hl.layer_rule({ match = { namespace = "quickshell:sidebarRight" }, no_anim = true})

-- The OSD answers the volume and brightness keys, so it shows at once rather than zooming in behind them; it fades
-- out by itself (onScreenDisplay/OnScreenDisplay.qml).
hl.layer_rule({ match = { namespace = "quickshell:onScreenDisplay" }, no_anim = true})

-- A photo full screen grows from its place in the Photos card and fades out in the shell
-- (photoFullscreen/PhotoFullscreenContent.qml): Hyprland's zoom about the screen's centre would play on top.
hl.layer_rule({ match = { namespace = "quickshell:photoFullscreen" }, no_anim = true})

-- What the lock leaves over the desktop as it opens is there beforehand and fades out by itself (ii/lock/LockVeil.qml),
-- and Hyprland would blur what's behind it as it goes (hyprland/rules.lua's blur for every layer of the shell's).
hl.layer_rule({ match = { namespace = "quickshell:lockVeil" }, no_anim = true})
hl.layer_rule({ match = { namespace = "quickshell:lockVeil" }, blur = false})

-- The notification toasts come and go one by one in the shell (common/widgets/NotificationListView.qml): Hyprland's
-- fade of the layer would play on top of the first one's.
hl.layer_rule({ match = { namespace = "quickshell:notificationPopup" }, no_anim = true})

-- The wallpaper selector comes from the keys (Ctrl+Super+T, the launcher), so it is there at once rather than sliding
-- in from the top behind them (end-4's rule in hyprland/rules.lua).
hl.layer_rule({ match = { namespace = "quickshell:wallpaperSelector" }, no_anim = true})

-- The file picker comes from the keys (hyprlayout's "Choose files…", picked in the overview's search), so it is there
-- at once rather than popping in behind them.
hl.layer_rule({ match = { namespace = "quickshell:filePicker" }, no_anim = true})

-- The cheatsheet (Super+/) and the on-screen keyboard (Super+K) come from the keys, so they are there at once rather
-- than sliding up from the bottom behind them (end-4's rules in hyprland/rules.lua).
hl.layer_rule({ match = { namespace = "quickshell:cheatsheet" }, no_anim = true})
hl.layer_rule({ match = { namespace = "quickshell:osk" }, no_anim = true})

require("custom.local")("rules")
