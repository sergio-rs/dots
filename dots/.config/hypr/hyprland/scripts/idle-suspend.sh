#!/usr/bin/env bash
# hypridle's suspend step. The shell may hold it while the sidebar's agents work, so it's asked
# first; anything but its answer (not running, hung, too old to know this) suspends here. `ipc call`
# exits 0 even for a target that doesn't exist, so the answer is what counts.
config="${qsConfig:-ii}"

if [ "$1" = resume ]; then
    exec timeout 5 qs -c "$config" ipc call idle resumed
fi

[ "$(timeout 5 qs -c "$config" ipc call idle timedOut 2>/dev/null)" = handled ] && exit 0
systemctl suspend || loginctl suspend
