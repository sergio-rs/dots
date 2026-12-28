#!/usr/bin/env bash
# Runs the shell (keep-shell.sh [config]), and again when it dies. Quickshell comes back by itself only from a crash:
# a screen unplugged while the shell is busy makes Hyprland (0.57) cut it off, and that just ends it.
# One runs per config: a new one ends the last, and its shell with it.
config="${1:-${qsConfig:-ii}}"
lock="$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/keep-shell-$config" # Held while this runs, with its pid
trap 'kill -KILL $(jobs -p); wait; exit 0' TERM
exec 9<> "$lock"
while flock -n 9; [ $? = 1 ]; do
    kill "$(< "$lock")"
    sleep 0.1
done
# One that was killed outright left its shell behind, perhaps still starting, where qs doesn't know it yet
{ shell=$(< "$lock.shell") && [ "$(< "/proc/$shell/comm")" = qs ] && kill -KILL "$shell"; } 2> /dev/null
[ ! -s "$lock" ] || timeout 2 qs kill -c "$config" > /dev/null 2>&1 9>&-
echo $$ > "$lock"

# Quickshell's allocator (jemalloc) makes four arenas a core, 80 on a 20-core laptop, each with 2 MB of its own and what
# it once held: with four the shell starts about 130 MB lower, and its panels open as fast
export MALLOC_CONF="${MALLOC_CONF:-narenas:4}"
again=()
deaths=0
while :; do
    began=$SECONDS
    # Waited for in the background, as a signal reaches bash only then. It would have the shell, and so all that the
    # shell opens, ignore Ctrl+C
    env --default-signal=INT,QUIT qs -c "$config" "${again[@]}" 9>&- &
    echo $! > "$lock.shell"
    wait $!
    case $? in 0 | 129 | 130 | 143) exit 0 ;; esac # Asked to stop, or another shell runs already
    hyprctl version > /dev/null 2>&1 9>&- &
    wait $! || exit 0 # The session has ended
    [ $((SECONDS - began)) -lt 60 ] || deaths=0
    deaths=$((deaths + 1))
    [ "$deaths" -le 5 ] || break
    sleep $((2 ** (deaths - 1))) 9>&- &
    wait $!
    again=(-n)
done
exec 9>&-
hyprctl notify 3 30000 0 "The shell keeps closing. Ctrl+Super+R starts it again." > /dev/null
# That key doesn't work under a lock, which would have no way out
hyprctl locked -j | grep -q true && { pidof hyprlock || hyprlock; }
