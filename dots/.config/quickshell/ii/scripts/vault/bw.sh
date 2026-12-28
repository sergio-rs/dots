#!/usr/bin/env bash
# The vault's calls to bw, for services/Bitwarden.qml, over one of two ways in:
#
#   BW_SOCKET set: `bw serve`'s REST API on that unix socket, one bw kept running while the vault is unlocked,
#     so a call takes milliseconds. The socket is the user's alone (0600, in a 0700 folder).
#   otherwise: a bw process per call with BW_SESSION, about three seconds each, as before `bw serve`.
#
# A secret comes in on stdin and goes out on stdout only: never an argument, never a log.
set -o pipefail
op=$1
shift

# One request to bw serve: api METHOD PATH [curl arguments]. Prints the answer's .data; what bw says is wrong
# goes to stderr. A socket nothing listens on is a vault that is locked. The answer goes straight from curl to
# jq: held in a variable, bash would write a large one (the whole vault's list) to a temporary file.
api() {
    local method=$1 path=$2 status
    shift 2
    curl --silent --max-time 60 --unix-socket "$BW_SOCKET" -X "$method" -H 'Content-Type: application/json' \
        "$@" "http://bw$path" 2>/dev/null |
        jq -c 'if .success == true then .data else ((.message // "bw serve gave no answer") + "\n" | halt_error(1)) end'
    status=("${PIPESTATUS[@]}")
    case ${status[0]} in
        0) return "${status[1]}" ;;
        7) echo "Vault is locked." >&2 ;;
        *) echo "bw serve gave no answer" >&2 ;;
    esac
    return 1
}

# Runs the command on stdin only if stdin has something: a write mustn't go on with an empty item when what read it
# failed (bw would take an empty edit as an item with nothing in it). The first byte, a JSON's `{`, is read and put back.
if_any() {
    local first
    IFS= read -r -n 1 first || return 1
    { printf %s "$first"; cat; } | "$@"
}
edit_item() {
    bw encode | bw edit item "$1" --nointeraction
}

# Whether the process a folder's pid file names is the bw serve on that folder's socket.
serving() {
    local dir=$1 pid
    pid=$(cat "$dir/pid" 2>/dev/null) || return 1
    [[ $pid =~ ^[0-9]+$ ]] && [ -r "/proc/$pid/cmdline" ] && tr '\0' ' ' <"/proc/$pid/cmdline" | grep -qF "unix://$dir/bw.sock"
}

case $op in
    # Ends a bw serve a shell that crashed left behind: by its recorded pid, and only if that pid still serves
    # this folder's socket. Then the folder is empty again.
    reap)
        dir=$1
        if serving "$dir"; then
            pid=$(cat "$dir/pid")
            kill "$pid" 2>/dev/null
            for _ in $(seq 1 20); do
                kill -0 "$pid" 2>/dev/null || break
                sleep 0.1
            done
            kill -KILL "$pid" 2>/dev/null
        fi
        rm -f "$dir/bw.sock" "$dir/pid"
        ;;
    # Becomes bw serve on the folder's socket, locked until `unlock`. The pid file is this process's, which bw
    # keeps across the exec. It ends with the shell that started it, even one that crashed (setpriv's signal).
    serve)
        dir=$1
        "$0" reap "$dir"
        umask 077
        mkdir -p "$dir" && chmod 700 "$dir" || exit 1
        echo $$ >"$dir/pid"
        exec setpriv --pdeathsig TERM bw serve --hostname "unix://$dir/bw.sock"
        ;;
    # The master password on stdin; prints the session key. Exit 4: bw serve isn't there to ask.
    unlock)
        if [ -n "$BW_SOCKET" ]; then
            dir=$(dirname "$BW_SOCKET")
            # bw serve takes about a second to listen. Only the one the folder's pid file names counts. One that
            # has ended never will listen (a bw with no serve ends at once); nor one with no pid file by then.
            for tick in $(seq 1 150); do
                if serving "$dir"; then
                    curl --silent --max-time 2 --unix-socket "$BW_SOCKET" -o /dev/null http://bw/status 2>/dev/null && break
                else
                    pid=$(cat "$dir/pid" 2>/dev/null)
                    if [ -n "$pid" ] && [ "$tick" -gt 5 ] && ! kill -0 "$pid" 2>/dev/null; then exit 4; fi
                    if [ -z "$pid" ] && [ "$tick" -gt 20 ]; then exit 4; fi
                fi
                sleep 0.1
            done
            serving "$dir" || exit 4
            chmod 600 "$BW_SOCKET"
            answer=$(jq -Rs '{password: .}' | curl --silent --max-time 60 --unix-socket "$BW_SOCKET" -X POST \
                -H 'Content-Type: application/json' --data-binary @- http://bw/unlock 2>/dev/null) || exit 4
            if [ "$(jq -r '.success' <<<"$answer" 2>/dev/null)" != true ]; then
                # bw serve's own words for a wrong password say nothing to a person
                echo "Invalid master password." >&2
                exit 1
            fi
            jq -j '.data.raw' <<<"$answer"
        else
            BW_PASSWORD=$(cat)
            export BW_PASSWORD
            exec bw unlock --raw --nointeraction --passwordenv BW_PASSWORD
        fi
        ;;
    # The folders, then the items, as two JSON arrays.
    list)
        if [ -n "$BW_SOCKET" ]; then
            api GET /list/object/folders | jq -c '.data' && api GET /list/object/items | jq -c '.data'
        else
            bw list folders --nointeraction && bw list items --nointeraction
        fi
        ;;
    sync)
        if [ -n "$BW_SOCKET" ]; then api POST /sync >/dev/null; else bw sync --nointeraction >/dev/null; fi
        ;;
    # get FIELD ID: a password, username, totp or notes as text, an item as JSON.
    get)
        if [ -z "$BW_SOCKET" ]; then
            exec bw get "$1" "$2" --nointeraction
        elif [ "$1" = item ]; then
            api GET "/object/item/$2"
        else
            api GET "/object/$1/$2" | jq -j '.data'
        fi
        ;;
    # generate, with bw generate's own options.
    generate)
        if [ -z "$BW_SOCKET" ]; then
            exec bw generate "$@" --nointeraction
        fi
        query=()
        while [ $# -gt 0 ]; do
            case $1 in
                --length | --words | --separator)
                    query+=(--data-urlencode "${1#--}=$2")
                    shift
                    ;;
                --passphrase | --capitalize | --includeNumber) query+=(--data-urlencode "${1#--}=true") ;;
                -[ulns]*)
                    [[ $1 == *u* ]] && query+=(--data-urlencode uppercase=true)
                    [[ $1 == *l* ]] && query+=(--data-urlencode lowercase=true)
                    [[ $1 == *n* ]] && query+=(--data-urlencode number=true)
                    [[ $1 == *s* ]] && query+=(--data-urlencode special=true)
                    ;;
            esac
            shift
        done
        api GET /generate -G "${query[@]}" | jq -j '.data'
        ;;
    # A new item as JSON on stdin; prints its id only, as bw prints the item back, secrets and all.
    create)
        if [ -n "$BW_SOCKET" ]; then
            api POST /object/item --data-binary @- | jq -r '.id'
        else
            bw encode | bw create item --nointeraction | jq -r '.id'
        fi
        ;;
    # favorite ID: flips the star, read, changed and written back here; prints {id, favorite}.
    favorite)
        if [ -n "$BW_SOCKET" ]; then
            api GET "/object/item/$1" | jq -c '.favorite = (.favorite | not)' | api PUT "/object/item/$1" --data-binary @- | jq -c '{id, favorite}'
        else
            bw get item "$1" --nointeraction | jq -c '.favorite = (.favorite | not)' | bw encode | bw edit item "$1" --nointeraction | jq -c '{id, favorite}'
        fi
        ;;
    # set-password ID: the login's new password on stdin, never a variable, an argument or a file: jq reads it from
    # the caller's stdin, kept on fd 3, as the item goes by. bw moves the old one into the item's password history
    # itself, and overwrites any history the item carries, so only the password is set. Prints {id} only.
    set-password)
        exec 3<&0
        set_login='if .type == 1 then .login.password = $password else ("Only a login has a password to set.\n" | halt_error(1)) end'
        if [ -n "$BW_SOCKET" ]; then
            api GET "/object/item/$1" | jq -c --rawfile password /dev/fd/3 "$set_login" |
                if_any api PUT "/object/item/$1" --data-binary @- | jq -c '{id}'
        else
            bw get item "$1" --nointeraction | jq -c --rawfile password /dev/fd/3 "$set_login" |
                if_any edit_item "$1" | jq -c '{id}'
        fi
        ;;
    # delete ID: to the vault's trash.
    delete)
        if [ -n "$BW_SOCKET" ]; then api DELETE "/object/item/$1" >/dev/null; else bw delete item "$1" --nointeraction >/dev/null; fi
        ;;
    send-list)
        if [ -n "$BW_SOCKET" ]; then api GET /list/object/send | jq -c '.data'; else bw send list --nointeraction; fi
        ;;
    # send-link ID: prints the Send's link, which carries its key.
    send-link)
        if [ -n "$BW_SOCKET" ]; then
            api GET "/object/send/$1" | jq -r '.accessUrl'
        else
            bw send get "$1" --nointeraction | jq -r '.accessUrl'
        fi
        ;;
    # send-create [FILE]: the Send as JSON on stdin; prints its link. bw serve makes no file Sends, so one goes
    # through a bw of its own, with the session.
    send-create)
        if [ -n "$1" ] && [ ! -f "$1" ]; then exit 3; fi
        if [ -n "$BW_SOCKET" ] && [ -z "$1" ]; then
            api POST /object/send --data-binary @- | jq -r '.accessUrl'
        else
            bw encode | bw send create --nointeraction | jq -r '.accessUrl'
        fi
        ;;
    send-delete)
        if [ -n "$BW_SOCKET" ]; then api DELETE "/object/send/$1" >/dev/null; else bw send delete "$1" --nointeraction >/dev/null; fi
        ;;
    *)
        echo "bw.sh: unknown call $op" >&2
        exit 64
        ;;
esac
