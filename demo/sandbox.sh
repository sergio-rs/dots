#!/bin/bash
# bin/dots demo's sandbox (cli/demo.py starts it), in two stages.
#
# outer: run by unshare as root of a user namespace of its own, with mount, network, UTS and PID namespaces. It
# hides this machine's displays, input devices and sound cards, puts the demo's home over the user's and the demo's
# runtime folder over theirs (so no file, socket or session of theirs can be reached), names the host desk, and runs
# inner as the user again. The network namespace has no interface but loopback: nothing inside reaches the network.
#
# inner: a D-Bus session of its own, a headless KWin (its virtual backend draws into memory, on no screen), Hyprland
# nested in it on an output of the size asked, and the shell on the demo fixture (QS_FIXTURE=demo). Once the shell
# has loaded, the steps cli/demo.py wrote run: shots with grim, surfaces opened over Quickshell's IPC, where the
# controls are, clips with wf-recorder. Then everything stops.
set -euo pipefail

stage=$1
case $stage in
outer)
    # outer DEMO HOME UID GID SHELL_DIR, then inner's arguments
    demo=$2 home=$3 uid=$4 gid=$5 shell_dir=$6
    shift 6
    mount -t tmpfs none /dev/input
    for card in /dev/dri/card*; do
        mount --bind /dev/null "$card"
    done
    [ -d /dev/dri/by-path ] && mount -t tmpfs none /dev/dri/by-path
    [ -d /dev/snd ] && mount -t tmpfs none /dev/snd
    [ -d /dev/bus/usb ] && mount -t tmpfs none /dev/bus/usb
    # Nothing that could type into the session, or read a camera or a key
    for device in /dev/uinput /dev/video* /dev/hidraw*; do
        [ -e "$device" ] && mount --bind /dev/null "$device"
    done
    # sysfs as this network namespace sees it (only loopback, not the machine's interfaces), and /proc as this PID
    # namespace does (none of the machine's processes)
    mount -t sysfs none /sys
    mount -t proc proc /proc
    # The machine's /tmp and /dev/shm are the running shell's too (its media caches), and /tmp is in memory: the demo's
    # are folders of its own on disk. The system bus's socket is hidden, whatever a program's default address.
    mount --bind "$demo/tmp" /tmp
    mount --bind "$demo/shm" /dev/shm
    mount --bind "$demo/empty" /run/dbus
    # The shell is the checkout's, read-only
    mount --bind "$shell_dir" "$demo/home/.config/quickshell/ii"
    mount -o remount,bind,ro "$demo/home/.config/quickshell/ii"
    # The fakes' venv (cli/demo.py makes it in ~/.cache when asked), read-only
    if [ -n "${DEMO_VENV:-}" ]; then
        mkdir -p "$demo/home/.cache/dots-demo-venv"
        mount --bind "$DEMO_VENV" "$demo/home/.cache/dots-demo-venv"
        mount -o remount,bind,ro "$demo/home/.cache/dots-demo-venv"
    fi
    mkdir -p "/run/user/$uid"
    mount --bind "$demo/run" "/run/user/$uid"
    cp "$0" "/run/user/$uid/sandbox.sh"
    mount --rbind "$demo/home" "$home"
    cd "$home" # The folder this started in is still the machine's own, under the mounts, for whoever is in it
    unset OLDPWD # Its path, which cd leaves behind for every program
    hostname desk
    exec unshare --user --map-user="$uid" --map-group="$gid" -- \
        dbus-run-session -- bash "/run/user/$uid/sandbox.sh" inner "$@"
    ;;
inner)
    # inner WIDTH HEIGHT SCALE WAIT
    width=$2 height=$3 scale=$4 wait=$5
    out="$XDG_RUNTIME_DIR/out"
    mkdir -p "$out"
    log() { printf '%s\n' "$*" >> "$out/sandbox.log"; }
    # Hyprland takes an X display whose lock names a process that is gone, and in this PID namespace every process of
    # the machine's is: with the machine's /tmp here it took the session's display, and deleted its sockets on its way
    # out (19 Dec 2026: no X11 program started until the next login). So no X display may be within reach.
    if compgen -G '/tmp/.X*-lock' > /dev/null || [ -n "$(ls -A /tmp/.X11-unix 2>/dev/null)" ]; then
        log "An X display is within reach in /tmp: the sandbox needs a /tmp of its own"
        exit 8
    fi

    trap 'kill $(jobs -p) 2>/dev/null; wait 2>/dev/null' EXIT

    # Asked for (DEMO_VENV): a music playing, a laptop battery and Bluetooth headphones (demo/fakes.py), the last two
    # on a system bus of the sandbox's own
    if [ -n "${DEMO_VENV:-}" ]; then
        dbus-daemon --config-file=/usr/share/dbus-1/session.conf --address="unix:path=$XDG_RUNTIME_DIR/system_bus" \
            --nofork --nopidfile > "$out/system-bus.log" 2>&1 &
        for _ in $(seq 50); do [ -S "$XDG_RUNTIME_DIR/system_bus" ] && break; sleep 0.1; done
        export DBUS_SYSTEM_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/system_bus"
        "$HOME/.cache/dots-demo-venv/bin/python" "$XDG_RUNTIME_DIR/fakes.py" \
            "file://$HOME/.config/quickshell/ii/assets/demo/covers/low-tide-signals.jpg" \
            "${QS_FIXTURE_LIBRARY:-}" > "$out/fakes.log" 2>&1 &
        for _ in $(seq 100); do grep -q ready "$out/fakes.log" 2>/dev/null && break; sleep 0.1; done
        grep -q ready "$out/fakes.log" || { log "The fakes didn't start"; exit 6; }
    fi

    kwin_wayland --virtual --no-lockscreen --no-global-shortcuts --width "$width" --height "$height" --socket host-0 > "$out/kwin.log" 2>&1 &
    for _ in $(seq 100); do [ -S "$XDG_RUNTIME_DIR/host-0" ] && break; sleep 0.1; done
    [ -S "$XDG_RUNTIME_DIR/host-0" ] || { log "KWin didn't start"; exit 3; }

    DEMO_WIDTH=$width DEMO_HEIGHT=$height DEMO_SCALE=$scale WAYLAND_DISPLAY=host-0 \
        start-hyprland -- --config "$HOME/.config/hypr/demo.lua" > "$out/hyprland.log" 2>&1 &
    display=""
    for _ in $(seq 200); do
        display=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -regex '.*/wayland-[0-9]+' -printf '%f\n' | sort | head -1)
        [ -n "$display" ] && break
        sleep 0.1
    done
    [ -n "$display" ] || { log "Hyprland didn't start"; exit 4; }
    export WAYLAND_DISPLAY=$display

    # The shell has loaded once its IPC answers with its targets
    for _ in $(seq 600); do
        grep -q 'target sidebarTab' < <(qs -c ii ipc show 2>/dev/null) && break
        sleep 0.1
    done
    grep -q 'target sidebarTab' < <(qs -c ii ipc show 2>/dev/null) || { log "The shell didn't load"; exit 5; }
    log "shell loaded"
    # Headless, nothing reads the screen, so the compositor asks the shell for no frames: its animations stand still,
    # and a window left without them a few seconds fails to draw (eglSwapBuffers) and goes. Something reads it, ten
    # times a second, uncompressed, until the end.
    ( while :; do grim -t ppm - > /dev/null 2>&1; sleep 0.1; done ) &
    sleep "$wait"

    # A pointer of the sandbox's own (demo/pointer.py; this Hyprland has no input device): `point X Y` rests it on a
    # control, in the layout's points, so the shell draws its hover. Between, it waits in the bottom right corner,
    # where nothing answers it (only the top corners open a sidebar).
    layout_w=$(python3 -c "print(round($width / $scale))") layout_h=$(python3 -c "print(round($height / $scale))")
    pointer_in="$XDG_RUNTIME_DIR/pointer.in"
    mkfifo "$pointer_in"
    python3 "$XDG_RUNTIME_DIR/pointer.py" "$pointer_in" "$layout_w" "$layout_h" > "$out/pointer.log" 2>&1 &
    for _ in $(seq 50); do grep -q ready "$out/pointer.log" 2>/dev/null && break; sleep 0.1; done
    grep -q ready "$out/pointer.log" || { log "The pointer didn't start"; exit 7; }
    point() { echo "$1 $2" > "$pointer_in"; sleep 0.05; }
    park() { point $((layout_w - 1)) $((layout_h - 1)); }
    park

    # The steps (cli/demo.py writes them into the runtime folder): shots, IPC calls, where the controls are, clips
    export HYPRLAND_INSTANCE_SIGNATURE
    HYPRLAND_INSTANCE_SIGNATURE=$(ls -1 "$XDG_RUNTIME_DIR/hypr" | head -1)
    shot() { grim "$out/$1.png" && log "shot $1"; }
    settle() { sleep 1.5; } # An opening or closing surface's motion, done
    call() { qs -c ii ipc call "$@" >> "$out/sandbox.log" 2>&1 || log "ipc call $* failed"; }
    back() { # Whatever opened closes
        qs -c ii ipc call sidebarLeft close > /dev/null 2>&1 || true
        qs -c ii ipc call sidebarRight close > /dev/null 2>&1 || true
        qs -c ii ipc call demo closeAll > /dev/null 2>&1 || true # A card, the overview, the session screen
        qs -c ii ipc call cheatsheet close > /dev/null 2>&1 || true
        settle
    }
    hits() { # hits NAME TYPES: the controls of those types, and where each layer is
        qs -c ii ipc call demo hits "$2" > "$out/$1.hits.json" 2>> "$out/sandbox.log" || log "hits $1 failed"
        hyprctl layers -j > "$out/$1.layers.json" 2>> "$out/sandbox.log" || log "layers $1 failed"
    }
    hovers() { # hovers NAME NAMESPACES [full]: the pointer rests on each thing that lights there (demo/hovers.py) and
        # shoots it as it shows then, hover-X-Y; a pill's card waits out its open delay and its fade in
        python3 "$XDG_RUNTIME_DIR/hovers.py" "$out/$1.hits.json" "$out/$1.layers.json" "$2" "$layout_w" "$layout_h" ${3:-} \
            > "$out/$1.hovers" 2>> "$out/sandbox.log" || log "hovers $1 failed"
        local name x y region
        while read -r name x y region; do
            point "$x" "$y"
            if [ "$region" = full ]; then
                sleep 0.9
                grim "$out/$1.hover-$name.png" || log "hover $1 $name failed"
                park
                sleep 0.6 # Closed, so the next pill opens cold, as a visitor's first does
            else
                sleep 0.4
                grim -g "$region" "$out/$1.hover-$name.png" || log "hover $1 $name failed"
            fi
        done < "$out/$1.hovers"
        park
        sleep 0.4
    }
    recording=""
    record() { # record NAME: until stop, at 60 frames a second, near lossless, at most 1920 wide (a 4K output's
        # frames, encoded whole, came too slowly to hold the move), encoded again after
        wf-recorder -y -r 60 -F "scale='min(1920,iw)':-2" -f "$out/$1.mkv" -c libx264 -x yuv444p -p preset=ultrafast \
            -p crf=8 > "$out/record.log" 2>&1 &
        recording=$!
        sleep 2 # Its first frames come late while the shell draws the whole 4K screen (the wallpaper's parallax)
    }
    stop() { kill -INT "$recording" 2>/dev/null || log "the recorder had stopped: see record.log"; wait "$recording" 2>/dev/null || true; recording=""; }
    # shellcheck source=/dev/null # written per run
    . "$XDG_RUNTIME_DIR/steps.sh"
    log "done"
    ;;
esac
