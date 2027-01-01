#!/usr/bin/env bash
# Opens the system's default app for a kind of file or link, or with none the first installed of the commands given.
#     launch_default.sh TYPE CATEGORY COMMAND...
# With LAUNCH_SAY set it starts nothing and says which it would be: its .desktop file, or the command.
# It has to be of CATEGORY: with no default set, the system names any app that can open the TYPE, an editor for a folder.
type=$1 category=$2
shift 2
id=$(xdg-mime query default "$type" 2>/dev/null)
IFS=: read -ra folders <<< "${XDG_DATA_HOME:-$HOME/.local/share}:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
for folder in "${folders[@]}"; do
    file=$folder/applications/$id
    [[ -n "$id" && -f "$file" ]] || continue
    grep -qE "^Categories=(.*;)?$category(;|$)" "$file" || break
    if [[ -n "$LAUNCH_SAY" ]]; then
        printf '%s\n' "$file"
        exit
    fi
    gio launch "$file" && exit
    break
done
exec "$(dirname "$0")/launch_first_available.sh" "$@"
