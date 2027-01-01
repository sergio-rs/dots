#!/usr/bin/env bash
# Copies a whole screen, the one named or else the one in use, and saves it where an area's capture goes (Config's
# screenSnip.savePath); with no folder there it only copies, as that one does.
#     screenshot-screen.sh [SCREEN]
screen=${1:-$(hyprctl monitors -j | jq -r '.[] | select(.focused) | .name')}
folder=$(jq -r '.screenSnip.savePath // ""' "$HOME/.config/illogical-impulse/config.json" 2>/dev/null)
shot=$(mktemp --suffix=.png) && trap 'rm -f "$shot"' EXIT
if ! grim -o "$screen" "$shot" || ! wl-copy --type image/png < "$shot"; then
    notify-send -a 'Screenshot' -- "Couldn't capture the screen"
    exit 1
fi
if [[ -z "$folder" ]]; then
    notify-send -a 'Screenshot' -- "Screenshot copied to clipboard"
    exit
fi
file="$folder/screenshot-$(date '+%Y-%m-%d_%H.%M.%S').png"
if mkdir -p -- "$folder" && cp -- "$shot" "$file"; then
    notify-send -a 'Screenshot' -i "$file" -- "Screenshot saved" "$file"
else
    notify-send -a 'Screenshot' -- "Screenshot copied, but not saved" "Can't write in $folder"
    exit 1
fi
