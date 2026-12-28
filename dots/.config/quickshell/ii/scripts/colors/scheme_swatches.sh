#!/usr/bin/env bash
# scheme_swatches.sh IMAGE [#RRGGBB]: what each colour style makes of the wallpaper, or of the accent colour given, without
# applying any (of the shell's own wallpaper, when there is no such image or it can't be read): {"scheme-content": [primary, secondary, tertiary], ...} in JSON, each as {"dark", "light"}. "auto" is the
# style switchwall.sh would pick for the image.
set -euo pipefail
image="$1" color="${2:-}"
if [[ ! "$color" =~ ^#?[A-Fa-f0-9]{6}$ ]]; then
    source_color() { matugen image "$1" --source-color-index 0 --json hex --dry-run --quiet | jq -er '.colors.source_color.default.color'; }
    color="$(source_color "$image" 2> /dev/null)" || {
        image="$(dirname "$0")/../../assets/images/default_wallpaper.png"
        color="$(source_color "$image")"
    }
fi
auto="$(source "$(eval echo "$ILLOGICAL_IMPULSE_VIRTUAL_ENV")/bin/activate" && "$(dirname "$0")/scheme_for_image.py" "$image" 2> /dev/null)" || true
for type in content expressive fidelity fruit-salad monochrome neutral rainbow tonal-spot; do
    matugen color hex "$color" --type "scheme-$type" --json hex --dry-run --quiet |
        jq -c --arg type "scheme-$type" '{($type): [.colors.primary, .colors.secondary, .colors.tertiary | {dark: .dark.color, light: .light.color}]}'
done | jq -cs --arg auto "$auto" 'add | .auto = (.[$auto] // .["scheme-tonal-spot"])'
