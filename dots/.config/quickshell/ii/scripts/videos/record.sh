#!/usr/bin/env bash
# Records the screen, or stops the recording that runs. The run that started it says how it ended, whatever ended it.

if pgrep wf-recorder > /dev/null; then
    pkill wf-recorder
    exit
fi

CONFIG_FILE="$HOME/.config/illogical-impulse/config.json"
JSON_PATH=".screenRecord.savePath"

CUSTOM_PATH=$(jq -r "$JSON_PATH" "$CONFIG_FILE" 2>/dev/null)

QUALITY=$(jq -r ".screenRecord.quality" "$HOME/.config/illogical-impulse/fork.json" 2>/dev/null) # the fork's own settings (ForkConfig)
QUALITY="${QUALITY,,}" # an unset key reads back as "null"
[[ -z "$QUALITY" || "$QUALITY" == "null" ]] && QUALITY="high"

RECORDING_DIR=""

if [[ -n "$CUSTOM_PATH" ]]; then
    RECORDING_DIR="$CUSTOM_PATH"
else
    RECORDING_DIR="$HOME/Videos" # Use default path
fi

getdate() {
    date '+%Y-%m-%d_%H.%M.%S'
}
getaudiooutput() {
    # The monitor of the sink sound is currently going to -- i.e. the desktop audio. Listing
    # every monitor instead (as this used to) returns one name per sink, and with more than one
    # sink (speakers + a Bluetooth headset, say) wf-recorder matches that multi-name string to no
    # node at all and silently falls back to the default *source*, which is the microphone.
    local sink
    sink="$(pactl get-default-sink 2>/dev/null)"
    if [[ -z "$sink" ]]; then
        # pactl too old for get-default-sink: the first sink is the built-in one.
        sink="$(pactl list short sinks 2>/dev/null | head -n1 | cut -f2)"
    fi
    [[ -n "$sink" ]] && printf '%s.monitor\n' "$sink"
}
getactivemonitor() {
    hyprctl monitors -j | jq -r '.[] | select(.focused == true) | .name'
}

if ! mkdir -p -- "$RECORDING_DIR" || ! cd -- "$RECORDING_DIR" || [[ ! -w . ]]; then
    notify-send -a 'Recorder' -- "Recording not saved" "Can't write in $RECORDING_DIR"
    exit 1
fi

# parse --region <value> without modifying $@ so other flags like --fullscreen still work
ARGS=("$@")
MANUAL_REGION=""
SOUND_FLAG=0
FULLSCREEN_FLAG=0
for ((i=0;i<${#ARGS[@]};i++)); do
    if [[ "${ARGS[i]}" == "--region" ]]; then
        if (( i+1 < ${#ARGS[@]} )); then
            MANUAL_REGION="${ARGS[i+1]}"
        else
            notify-send -a 'Recorder' -- "Recording cancelled" "No region specified for --region" & disown
            exit 1
        fi
    elif [[ "${ARGS[i]}" == "--sound" ]]; then
        SOUND_FLAG=1
    elif [[ "${ARGS[i]}" == "--fullscreen" ]]; then
        FULLSCREEN_FLAG=1
    fi
done

# Colour: the screen is sRGB, full-range RGB. Left to itself, wf-recorder writes limited-range
# pixels into a file tagged full range (yuvj420p) with no colour matrix, so players show black as
# dark grey and every colour washed out -- a static desktop averaged (14,32,49) on screen and
# (27,43,58) in the recording. So the conversion is spelled out: BT.709 matrix, limited range,
# the range every player assumes, and the same thing written into the file's tags. The transfer
# is tagged bt709 rather than sRGB (iec61966-2-1): mpv takes an sRGB tag literally and lifts the
# shadows again, while bt709 plays back matching the screen pixel for pixel on average.
# bicubic rather than the fast_bilinear that swscale otherwise uses for this step: the conversion,
# not the encoder, is where most of the sharpness went.
# -F replaces wf-recorder's filter chain; it has to name the output format itself, or the
# conversion is handed back to the default scaler.
#
# Quality: wf-recorder's defaults for libx264 are speed-first (preset=superfast, tune=zerolatency,
# crf=20); "balanced" keeps them. "high" spends CPU and disk on a low CRF. Both stay 4:2:0, which
# halves colour resolution (coloured text on a coloured background softens) but plays everywhere.
# "maximum" keeps full colour resolution (4:4:4, H.264 High 4:4:4): sharper coloured text, but
# only desktop players such as mpv or VLC open it -- not phones, TVs, most browsers or sites.
# Measured at 2560x1440 against a screenshot, as mpv shows it: the old pipeline 19.1 dB,
# high 39.6 dB, maximum 42.2 dB.
PIXEL_FORMAT=yuv420p
[[ "$QUALITY" == "maximum" ]] && PIXEL_FORMAT=yuv444p
CODEC_ARGS=(-F "scale=flags=bicubic:src_range=1:dst_range=0:out_color_matrix=bt709,format=$PIXEL_FORMAT"
            -p colorspace=bt709 -p color_primaries=bt709 -p color_trc=bt709 -p color_range=tv)
if [[ "$QUALITY" == "high" || "$QUALITY" == "maximum" ]]; then
    CODEC_ARGS+=(-c libx264 -p preset=veryfast -p tune=film -p crf=14)
fi

# How long the recording is, as a player writes it (2:34). Fails for a file no player could open: one cut off before its end
# was written has no index. Where there is no ffprobe to ask, any file with something in it passes, with no length.
length() {
    [[ -s "$1" ]] || return 1
    command -v ffprobe > /dev/null || return 0
    local seconds
    seconds="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$1" 2>/dev/null)" || return 1
    LC_ALL=C printf -v seconds '%.0f' "$seconds" 2>/dev/null || return 0
    if ((seconds >= 3600)); then
        printf '%d:%02d:%02d' $((seconds / 3600)) $((seconds % 3600 / 60)) $((seconds % 60))
    else
        printf '%d:%02d' $((seconds / 60)) $((seconds % 60))
    fi
}

notification_server() {
    busctl --user call org.freedesktop.DBus / org.freedesktop.DBus GetNameOwner s org.freedesktop.Notifications 2>/dev/null
}

# Its buttons work for an hour, as long as this waits. Then they go and the notification stays, unless the shell started
# again meanwhile: the number it had may be another one's now.
say_saved() {
    local file="$PWD/$1" about="$1${2:+ · $2}" server answer code
    server="$(notification_server)"
    mapfile -t answer < <(timeout 1h notify-send -a 'Recorder' -p -A "open=Open" -A "folder=Show in folder" -- "Recording saved" "$about")
    wait $!
    code=$?
    case "${answer[1]:-}" in
        open) xdg-open "$file" ;;
        folder)
            gdbus call --session --dest org.freedesktop.FileManager1 --object-path /org/freedesktop/FileManager1 \
                --method org.freedesktop.FileManager1.ShowItems \
                "['file://$(jq -rn --arg path "$file" '$path | @uri | gsub("%2F"; "/")')']" "" > /dev/null || xdg-open "$PWD" ;;
        *)
            if [[ $code == 124 && -n "${answer[0]:-}" && -n "$server" && "$(notification_server)" == "$server" ]]; then
                notify-send -a 'Recorder' -r "${answer[0]}" -- "Recording saved" "$about"
            fi ;;
    esac
}

# NAME, wf-recorder's exit code and its last lines
say_not_saved() {
    local free why
    free="$(df --output=avail . 2>/dev/null | tail -n 1)" # In KB; nothing where the folder itself is gone
    if [[ "$2" == 127 ]]; then
        notify-send -a 'Recorder' -- "Recording not saved" "wf-recorder isn't installed"
    elif [[ "$3" == *"No space left"* || "${free:-1024}" -lt 1024 ]]; then
        notify-send -a 'Recorder' -- "Recording not saved" "The disk is full"
    elif [[ -s "$1" ]]; then
        notify-send -a 'Recorder' -- "Recording not saved" "It was cut off, and $1 can't be played"
    else
        why="$(grep -iE 'fail|error|cannot|denied' <<< "$3" | tail -n 1)" # In its own words, or nothing
        notify-send -a 'Recorder' -- "Recording not saved" "$why"
    fi
}

WHAT=()
if [[ $FULLSCREEN_FLAG -eq 1 ]]; then
    WHAT=(-o "$(getactivemonitor)")
elif [[ -n "$MANUAL_REGION" ]]; then
    WHAT=(--geometry "$MANUAL_REGION")
elif region="$(slurp 2>&1)"; then
    WHAT=(--geometry "$region")
else
    notify-send -a 'Recorder' -- "Recording cancelled" "Selection was cancelled" & disown
    exit 1
fi
[[ $SOUND_FLAG -eq 1 ]] && WHAT+=(--audio="$(getaudiooutput)")

DATE="$(getdate)"
NAME="recording_$DATE.mp4"
for ((n = 2; ; n++)); do # A second one in the same second
    [[ -e "$NAME" ]] || break
    NAME="recording_${DATE}_$n.mp4"
done
notify-send -a 'Recorder' -- "Starting recording" "$NAME" & disown
SAID="$(wf-recorder "${CODEC_ARGS[@]}" "${WHAT[@]}" --pixel-format "$PIXEL_FORMAT" -f "./$NAME" -t 2>&1 | tail -n 20; exit "${PIPESTATUS[0]}")"
CODE=$?
if LENGTH="$(length "$NAME")"; then
    say_saved "$NAME" "$LENGTH"
else
    say_not_saved "$NAME" "$CODE" "$SAID"
fi
