#!/bin/bash
# The upgrade that services/SystemUpdates.qml asks for. It runs in a session of its own, so a shell that reloads or dies
# mid-way leaves it going, and the next shell finds it again and learns how it ended.
#
#   apply.sh start DIR LOG ID    starts it (unless one is running already), then follows it
#   apply.sh follow DIR LOG ID   follows the one ID started
#   apply.sh stop DIR            ends it, for the time limit
#
# Following prints "running", or "ended SECONDS" with when it did, then the log from its start, and exits with how the
# upgrade went: 0 well, 124 stopped by `stop`, 126 the password's question was closed, 127 nothing could ask it,
# 125 nobody knows (it was cut off before it could say), 1 anything else.
# DIR/lock is held for as long as it runs: unlike a process's number, no other program can take it up afterwards.
set -u

run() {
    local dir=$1 log=$2 id=$3 code
    trap : TERM # `stop` ends the whole session's processes; this one stays to say so
    # What it says is read (UpdateLog), so in English whatever the language is
    LC_ALL=C.UTF-8 yay -Syu --noconfirm --answerclean None --answerdiff None --answeredit None --answerupgrade None \
        --sudo pkexec >> "$log" 2>&1 9>&-
    code=$?
    if ((code)); then
        if [[ -e $dir/stopped ]]; then code=124
        elif grep -q 'textual authentication agent' "$log"; then code=127
        elif grep -q 'Request dismissed' "$log"; then code=126
        elif ((code > 128)); then code=125 # A signal: the session ended under it
        else code=1; fi
    fi
    echo "$id $code" > "$dir/result.new" && mv "$dir/result.new" "$dir/result"
}

follow() {
    local dir=$1 log=$2 id=$3 pid='' of='' code='' ended
    [[ -e $dir/run ]] && read -r of pid < "$dir/run"
    if [[ $of != "$id" ]]; then # It never got to start: the log is another's
        echo ended
        exit 125
    fi
    if flock -n "$dir/lock" true; then
        ended=$dir/result
        [[ -e $ended ]] && read -r of code < "$ended"
        [[ $of == "$id" && -n $code ]] || ended=$log
        echo "ended $(stat -c %Y "$ended" 2> /dev/null)"
        cat "$log"
    else
        echo running
        tail -n +1 -f --pid="$pid" "$log"
    fi
    of='' code=''
    [[ -e $dir/result ]] && read -r of code < "$dir/result"
    [[ $of == "$id" ]] || code=125
    exit "${code:-125}"
}

start() {
    local dir=$1 log=$2 id=$3
    mkdir -p "$dir" "${log%/*}"
    exec 9<> "$dir/lock"
    if flock -n 9; then
        rm -f "$dir/result" "$dir/stopped"
        : > "$log"
        setsid bash "$0" run "$dir" "$log" "$id" > /dev/null 2>&1 < /dev/null &
        echo "$id $!" > "$dir/run"
    else
        read -r id _ < "$dir/run"
    fi
    exec 9>&-
    follow "$dir" "$log" "$id"
}

stop() {
    local dir=$1 pid
    flock -n "$dir/lock" true && return
    read -r _ pid < "$dir/run"
    : > "$dir/stopped"
    kill -TERM -- "-$pid"
}

"$@"
