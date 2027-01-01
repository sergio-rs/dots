#!/usr/bin/env bash
# Runs the first of the commands given whose program is installed, and says so when none is. A command that opens its
# program inside another asks for it first: 'command -v btop && kitty -1 btop'.
# With LAUNCH_SAY set it starts nothing and says which it would be, for hyprlayout.py.
names=()
for cmd in "$@"; do
    [[ -z "$cmd" ]] && continue
    run=${cmd##* && }
    needs=${cmd%"$run"}
    if ! eval "${needs}true" >/dev/null 2>&1; then
        missing=${needs#command -v }
    elif ! eval "command -v ${run%% *}" >/dev/null 2>&1; then
        missing=$run
    elif [[ -n "$LAUNCH_SAY" ]]; then
        printf '%s\n' "$cmd"
        exit
    else
        eval "$run" &
        exit
    fi
    names+=("${missing%% *}")
done
[[ -n "$LAUNCH_SAY" ]] && exit 1
list=$(printf ', %s' "${names[@]}")
notify-send -a Hyprland "No app for this is installed" \
    "Install one of these: ${list:2}. Or name yours in ~/.config/hypr/local/variables.lua."
