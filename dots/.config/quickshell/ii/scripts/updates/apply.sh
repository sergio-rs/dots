#!/bin/bash
# The upgrade that services/SystemUpdates.qml asks for. It runs in a session of its own, so a shell that reloads or dies
# mid-way leaves it going, and the next shell finds it again and learns how it ended.
#
#   apply.sh start DIR LOG ID [PACKAGE]   starts it, what it upgrades (a line of JSON) read from stdin, then follows it.
#                                With PACKAGE, that one of the AUR alone (see "One package" below)
#   apply.sh follow DIR LOG ID   follows it
#   apply.sh stop DIR            ends it, for the time limit, unless something of it runs as root: pacman is never cut
#
# Both follow the one that is running, whoever started it. Following prints "running JSON" with what that one upgrades, or
# "ended SECONDS" with when ID did, then the log from its start, and exits with how it went: 0 well, 124 stopped by
# `stop`, 126 the password's question was closed, 127 nothing could ask it, 125 nobody knows (it was cut off before it
# could say), 123 one package that needs the other updates first, 1 anything else.
# In DIR: `lock` is held for as long as it runs (unlike a process's number, no other program can take it up afterwards);
# `run` is "ID PID" and the JSON, whole from the moment it is there; `result` is "ID CODE", the code once it ended;
# `had` is what was installed before one package's.
#
# One package. Arch supports no partial upgrade of its own repos, so updating one of the AUR never upgrades an installed
# package of theirs, nor syncs their databases. yay alone would: it installs what the new version needs, and pacman
# upgrades an installed package to get there. So yay is asked first what it would do (`plan`), and refused before anything
# is changed; and each thing it then does as root passes through `guard`, which asks pacman what that would change, as a
# package can turn out to need more once it is built.
set -u

# What it upgrades with, whose words are read (UpdateLog), so in English whatever the language is
export LC_ALL=C.UTF-8
# No loop of `sudo -v` either, for who has `sudoloop` in yay's settings: with pkexec in sudo's place it never ends
unasked=(--noconfirm --answerclean None --answerdiff None --answeredit None --answerupgrade None --sudoloop=false)
# How pkexec says that the password's question was closed, or the password refused. Only at the start of a line, as a
# package's own tests can print the same words
closed=$'^(\x1b\\[[0-9;]*m)*Error executing command as another user: Request dismissed'
refused=$'^(\x1b\\[[0-9;]*m)*Error executing command as another user: Not authorized'

# Something of the session PID runs as root, or asks for the password to. One that ended and nobody has reaped doesn't
as_root() {
    pgrep -s "$1" -u 0 -r D,R,S,T > /dev/null
}

# What there is no room for, in the words of the program that found none
no_room() {
    { printf '%4096s' '' > "$1/room"; rm -f "$1/room"; } 2>&1
}

# Said in the log for UpdateLog: PACKAGE can't go alone, for OTHER, which the official repos' updates bring (itself: it
# has moved there)
needs() {
    echo "error: $1 needs $2 from the other updates"
}

# What a line of the log says after which nothing more is tried: yay takes a failed step's packages into its next one and
# goes on, which would ask for the password again after it was refused
over() {
    grep -E "$closed|$refused|textual authentication agent|\(failed to retrieve some files\)|^error: \S+ needs \S+ from the other updates$" "$UPDATE_LOG" | tail -n 1 | grep .
}

# Whether `pacman ARGUMENTS -- TARGETS` leaves the installed packages of the official repos as they are, by pacman's own
# reckoning (--print-format, which needs no root and does nothing). If not, or if pacman couldn't do it, it says why
leaves_repos() {
    local at said code found
    for ((at = 1; at <= $#; at++)); do [[ ${!at} == -- ]] && break; done
    said=$("${@:1:at-1}" --print-format %n "${@:at}" 2>&1)
    code=$?
    # One upgraded against another installed one's wish is named only in pacman's complaint
    found=$({ echo "$said"; sed -nE 's/^:: installing (\S+) \(.*breaks dependency.*/\1/p' <<< "$said"; } | of_repos) || return
    if [[ $found ]]; then
        needs "$UPDATE_ONE" "${found%%$'\n'*}"
        return 1
    fi
    ((code == 0)) || echo "$said"
    return "$code"
}

# Those of the names on stdin that are installed packages of the official repos
of_repos() {
    local installed
    installed=$(pacman -Qnq) || return
    grep -Fxf <(echo "$installed") || true
}

# Whether the package can be updated alone, asked before anything is changed. yay has no dry run: with no git to fetch
# with, it says what it would install and stops
plan() {
    local one=$1 said aur repos lacks deps dep found
    if [[ ! $one =~ ^[[:alnum:]@_+][[:alnum:]@._+-]*$ ]]; then
        echo "error: $one is not in the AUR"
        return 1
    fi
    if [[ $(of_repos <<< "$one") ]]; then
        needs "$one" "$one"
        return 1
    fi
    said=$(yay -S --aur "${unasked[@]}" --git false -- "aur/$one" 2>&1 | sed 's/\x1b\[[0-9;]*m//g')
    echo "$said"
    mapfile -t aur < <(planned AUR <<< "$said")
    mapfile -t repos < <(planned Sync <<< "$said")
    mapfile -t lacks < <(sed -nE 's/^ -> No AUR package found for +(\S+) +\(.*required by.*/\1/p' <<< "$said")
    if ((${#lacks[@]})); then # yay says no more than that, not what else it would do
        mapfile -t aur < <(sed -nE 's/^ -> No AUR package found for .*required by *: *([^)]*)\).*/\1/p' <<< "$said" | tr -d ' ' | tr , '\n')
        aur+=("$one")
    elif [[ " ${aur[*]} " != *" $one "* ]]; then # With no such package, yay takes one that says it provides it
        grep -q 'Failed to find AUR package for' <<< "$said" && echo "error: the AUR didn't answer" || echo "error: $one is not in the AUR"
        return 1
    fi
    # What they need and what is installed doesn't give. For one too old, yay may also take another package of the AUR
    # that conflicts with it, and find out only once that is built
    said=$(COLUMNS=1 yay -Si --aur -- "${aur[@]}" 2> /dev/null | sed 's/\x1b\[[0-9;]*m//g')
    mapfile -t deps < <(sed -nE '/^(Depends On|Make Deps|Check Deps) *: None$/d; s/^(Depends On|Make Deps|Check Deps) *: //p' <<< "$said" | tr -s ' ' '\n' | grep .)
    ((${#deps[@]} == 0)) || mapfile -t deps < <(pacman -T -- "${deps[@]}")
    for dep in "${deps[@]}"; do
        found=$(of_repos <<< "${dep%%[<>=]*}")
        # Or the repos have it since the database here was synced: checkupdates' own is newer (services/SystemUpdates.qml)
        if [[ ! $found && " ${lacks[*]} " == *" $dep "* ]]; then
            found=$(pacman -Sdd --dbpath "${TMPDIR:-/tmp}/checkup-db-$UID-ii" --print-format %n -- "$dep" 2> /dev/null | tail -n 1)
        fi
        if [[ $found ]]; then
            needs "$one" "$found"
            return 1
        fi
    done
    ((${#lacks[@]} == 0)) || return 1
    ((${#repos[@]} == 0)) || leaves_repos pacman -S --noconfirm -- "${repos[@]}"
}
# The names in yay's plan from AUR or Sync: "AUR Make Dependency (2): one-1.0-1, two-1:2.0-3"
planned() {
    sed -nE "s/^$1 [^:]*\([0-9]+\): //p" | tr -d ' ' | tr , '\n' | sed -E 's/-[^-]+-[^-]+$//'
}

# In pkexec's place for one package: `pacman ARGUMENTS -- TARGETS`. It becomes pkexec, as polkit remembers an answer for the
# process that asked
guard() {
    local argument does='' flags=''
    over && exit 126
    for argument; do # The operation first: a flag's letter means another thing in each
        case $argument in
        --) break ;;
        --sync) does+=S ;;
        --upgrade) does+=U ;;
        --remove) does+=R ;;
        --refresh) flags+=y ;;
        --sysupgrade) flags+=u ;;
        --*) ;;
        -*)
            does+=${argument//[^A-Z]/}
            flags+=${argument//[^a-z]/}
            ;;
        esac
    done
    case $does in
    S | F)
        if [[ $flags == *[yu]* ]]; then
            echo "error: this would sync or upgrade everything: $*"
            exit 1
        fi
        ;;&
    S | U) leaves_repos "$@" || exit 1 ;;
    R) takes_only_new "$@" || exit 0 ;; # The update went well, and only its clean-up is left undone
    D | F) ;;
    *)
        echo "error: this is nothing an update of one package does: $*"
        exit 1
        ;;
    esac
    exec pkexec "$@"
}

# Whether `pacman -R ARGUMENTS -- TARGETS` takes only what this update brought: with `removemake` in yay's settings, the make
# dependencies go afterwards, and with them whatever nothing else needs, which can have been there before
takes_only_new() {
    local at said had
    for ((at = 1; at <= $#; at++)); do [[ ${!at} == -- ]] && break; done
    if ! said=$("${@:1:at-1}" --print-format %n "${@:at}" 2>&1); then
        printf 'The make dependencies stay:\n%s\n' "$said"
        return 1
    fi
    had=$(grep -Fxf "$UPDATE_HAD" <<< "$said")
    (($? == 1)) && return
    echo "The make dependencies stay, as what was there before would go with them: ${had//$'\n'/ }"
    return 1
}

# In makepkg's place for one package: nothing is built once it is over
build() {
    over && exit 1
    exec makepkg "$@"
}

update_one() {
    export UPDATE_LOG=$1 UPDATE_ONE=$2 UPDATE_HAD=$3
    pacman -Qq > "$3" && plan "$2" && yay -S --aur "${unasked[@]}" --norebuild --makepkg "$0" --sudo "$0" --sudoflags guard -- "aur/$2"
}

# It failed for what the other updates bring: the last thing that went wrong says so
for_the_others() {
    local file cache stale=''
    # A file the mirrors no longer have: the database here is older than they are. One that another mirror had is in the cache
    if grep -q '(failed to retrieve some files)' "$1"; then
        while IFS= read -r file; do
            while IFS= read -r cache; do [[ -e $cache/$file ]] && continue 2; done < <(pacman-conf CacheDir)
            stale=$file
        done < <(sed -nE "s/^error: failed retrieving file '([^'/]+\.pkg\.tar[^'/]*)' .*error: 404.*/\1/p" "$1")
    fi
    [[ $stale ]] && needs "$2" "$(sed -E 's/-[^-]+-[^-]+-[^-]+$//' <<< "$stale")" >> "$1"
    grep -E '^(error|==> ERROR): |breaks dependency' "$1" | tail -n 1 | grep -qE 'from the other updates$|breaks dependency'
}

run() {
    local dir=$1 log=$2 id=$3 one=${4:-} what code sent='' stopped=''
    trap 'sent=1' TERM # The session's end, or `stop`, which says so first. This process stays to tell
    trap 'stopped=1' USR1
    # All it takes to follow it and to say how it ended is on the disk before anything starts, the result's room with it.
    # What goes wrong is said on stdout, or "ready"
    {
        IFS= read -r what &&
            printf '%-4096s\n' "$id" > "$dir/result" &&
            printf '%s %s\n%s\n' "$id" "$$" "$what" > "$dir/run.new" &&
            : > "$log" &&
            sync "$dir/result" "$dir/run.new" &&
            mv "$dir/run.new" "$dir/run"
    } || exit 1
    trap '' PIPE # The shell that asked may have gone just now
    echo ready
    trap - PIPE
    exec < /dev/null > /dev/null 2>&1

    if [[ $one ]]; then
        (update_one "$log" "$one" "$dir/had") >> "$log" 2>&1 9>&- # A process of its own, as this one keeps the lock open
    else
        yay -Syu "${unasked[@]}" --sudo pkexec >> "$log" 2>&1 9>&-
    fi
    code=$?
    while as_root "$$"; do sleep 1; done # A pacman that outlived yay: it hasn't ended until that has
    if ((code)); then
        if [[ $stopped ]]; then code=124
        elif [[ $sent ]] || ((code > 128)); then code=125 # The session ended under it, whatever yay made of that
        elif grep -q 'textual authentication agent' "$log"; then code=127
        elif grep -qE "$closed" "$log"; then code=126
        elif [[ $one ]] && for_the_others "$log" "$one"; then code=123
        else code=1; fi
    fi
    echo "$id $code" 1<> "$dir/result" # Over what is there: a full disk has no room for a new file
    exit "$code"
}

# Whether one is running, and then its `pid` and `what`. It holds the lock a moment before it has written `run`, where the
# last one's is until then: its number may be another program's by now, so only a process with the lock open counts
running() {
    local dir=$1
    while flock -sn "$dir/lock" true; (($? == 1)); do
        { read -r _ pid && IFS= read -r what; } < "$dir/run" && [[ /proc/$pid/fd/9 -ef $dir/lock ]] && return 0
        sleep 0.05
    done 2> /dev/null
    return 1
}

# Follows the running one to its end. The one that started it is told by the process itself, with no file between them
watch() {
    local dir=$1 log=$2 child=${3:-} code=''
    echo "running $what"
    # Until the lock is free: its process can stay listed after it ended, where nothing reaps it
    flock -s "$dir/lock" true &
    tail -n +1 -f --pid="$!" "$log"
    if [[ $child ]]; then
        wait "$child"
        code=$?
        ((code > 128)) && code=125
    else
        read -r _ code < "$dir/result"
    fi
    [[ $code == 1 ]] && no_room "$dir" # The log had no room for it either
    exit "${code:-125}"
}

follow() {
    local dir=$1 log=$2 id=$3 pid='' what='' of='' by='' code='' ended
    for _ in {1..20}; do # One asked for a moment ago may not be there yet
        running "$dir" && watch "$dir" "$log"
        [[ -e $dir/run ]] && read -r of _ < "$dir/run"
        [[ -e $dir/result ]] && read -r by code < "$dir/result"
        [[ -z $id || $of == "$id" ]] && break
        sleep 0.05
    done
    if [[ -z $id || $of != "$id" ]]; then # It never got to start: the log is another's
        echo ended
        exit 125
    fi
    [[ $by == "$id" ]] || code=''
    ended=$dir/result
    [[ $code ]] || ended=$log
    echo "ended $(stat -c %Y "$ended" 2> /dev/null)"
    cat "$log"
    exit "${code:-125}"
}

start() {
    local dir=$1 log=$2 id=$3 one=${4:-} pid='' what='' said child
    if ! said=$({ mkdir -p "$dir" "${log%/*}" && : >> "$dir/lock"; } 2>&1); then
        printf 'ended\n%s\n' "$said"
        exit 1
    fi
    exec 9<> "$dir/lock"
    until flock -n 9; do
        running "$dir" && watch "$dir" "$log"
    done
    exec 8< <(exec setsid bash "$0" run "$dir" "$log" "$id" "$one" 2>&1)
    child=$!
    exec 9>&-
    said=$(cat <&8)
    exec 8<&-
    if [[ $said != ready ]]; then
        rm -f "$dir/run.new"
        printf 'ended\n%s\n' "$said"
        exit 1
    fi
    pid=$child
    { read -r _ && IFS= read -r what; } < "$dir/run"
    watch "$dir" "$log" "$child"
}

stop() {
    local dir=$1 pid='' what='' process
    running "$dir" || return 0
    as_root "$pid" && return 0
    kill -USR1 "$pid"
    pkill -TERM -s "$pid"
    for _ in {1..50}; do
        [[ /proc/$pid/fd/9 -ef $dir/lock ]] || return 0
        sleep 0.1
    done
    as_root "$pid" && return 0
    for process in $(pgrep -s "$pid"); do
        ((process == pid)) || kill -KILL "$process"
    done
}

case ${1:-} in
start | follow | stop | run | guard) "$@" ;;
*) build "$@" ;; # yay starts makepkg with its flags alone, those of its settings first (`mflags`), as VAR=value too
esac
