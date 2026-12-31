#!/bin/bash
# The upgrade that services/SystemUpdates.qml asks for. It runs in a session of its own, so a shell that reloads or dies
# mid-way leaves it going, and the next shell finds it again and learns how it ended.
#
#   apply.sh start DIR LOG ID    starts it, what it upgrades (a line of JSON) read from stdin, then follows it
#   apply.sh follow DIR LOG ID   follows it
#   apply.sh stop DIR            ends it, for the time limit, unless something of it runs as root: pacman is never cut
#
# Both follow the one that is running, whoever started it. Following prints "running JSON" with what that one upgrades, or
# "ended SECONDS" with when ID did, then the log from its start, and exits with how it went: 0 well, 124 stopped by
# `stop`, 126 the password's question was closed, 127 nothing could ask it, 125 nobody knows (it was cut off before it
# could say), 1 anything else.
# In DIR: `lock` is held for as long as it runs (unlike a process's number, no other program can take it up afterwards);
# `run` is "ID PID" and the JSON, whole from the moment it is there; `result` is "ID CODE", the code once it ended.
set -u

# Something of the session PID runs as root, or asks for the password to. One that ended and nobody has reaped doesn't
as_root() {
    pgrep -s "$1" -u 0 -r D,R,S,T > /dev/null
}

# What there is no room for, in the words of the program that found none
no_room() {
    { printf '%4096s' '' > "$1/room"; rm -f "$1/room"; } 2>&1
}

run() {
    local dir=$1 log=$2 id=$3 what code sent='' stopped=''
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

    # What it says is read (UpdateLog), so in English whatever the language is
    LC_ALL=C.UTF-8 yay -Syu --noconfirm --answerclean None --answerdiff None --answeredit None --answerupgrade None \
        --sudo pkexec >> "$log" 2>&1 9>&-
    code=$?
    while as_root "$$"; do sleep 1; done # A pacman that outlived yay: it hasn't ended until that has
    if ((code)); then
        if [[ $stopped ]]; then code=124
        elif [[ $sent ]] || ((code > 128)); then code=125 # The session ended under it, whatever yay made of that
        elif grep -q 'textual authentication agent' "$log"; then code=127
        elif grep -q 'Request dismissed' "$log"; then code=126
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
    local dir=$1 log=$2 id=$3 pid='' what='' said child
    if ! said=$({ mkdir -p "$dir" "${log%/*}" && : >> "$dir/lock"; } 2>&1); then
        printf 'ended\n%s\n' "$said"
        exit 1
    fi
    exec 9<> "$dir/lock"
    until flock -n 9; do
        running "$dir" && watch "$dir" "$log"
    done
    exec 8< <(exec setsid bash "$0" run "$dir" "$log" "$id" 2>&1)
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

"$@"
