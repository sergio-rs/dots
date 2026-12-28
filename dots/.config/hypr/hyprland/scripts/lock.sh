#!/usr/bin/env bash
# hypridle's lock step: the shell's lock, or hyprlock with no shell to do it. One that is only starting doesn't hear the
# first time, so it's asked until Hyprland says the session is locked. For 2 s at most, whatever hangs: logind holds a
# suspend for 5.
exec 9> "$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/locking"
flock -n 9
[ $? != 1 ] || exit 0 # Another is at it
timeout -k 0.5 2 bash -c '
    while pidof qs quickshell; do
        hyprctl dispatch "hl.dsp.global(\"quickshell:lock\")"
        sleep 0.2
        hyprctl locked -j | grep -q true && exit 0
    done
    exit 1' > /dev/null && exit 0
exec 9>&- # A hyprlock with it open would keep the next run out for as long as it lives
pidof hyprlock || hyprlock
