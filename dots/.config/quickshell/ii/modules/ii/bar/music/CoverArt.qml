import qs.modules.common
import qs.services
import QtQuick
import Quickshell.Io

// A player's cover as a local file, fetched once into Directories.coverArt and kept there: Music's from Navidrome, any
// other player's trackArtUrl. The Music card and the bar's island show it; "" until it's there, or with none. An answer
// marked no-store (Navidrome's placeholder, when it briefly can't read a cover) is neither kept nor shown: the next
// fetch asks again.
Item {
    id: root
    required property var player
    property real size: Appearance.sizes.mediaCardWidth // Fetched for the card's width, so both share one file

    readonly property string url: Music.owns(root.player) && Music.current?.cover ? Music.coverUrl(Music.current.cover, root.size * 2)
        : root.player?.trackArtUrl ?? ""
    // "uncropped": a file kept from before uncrop (below) is fetched again
    readonly property string filePath: root.url.length > 0 ? `${Directories.coverArt}/${Qt.md5("uncropped " + root.url.replace(/^http:\/\/127\.0\.0\.1:\d+/, ""))}` : ""
    // A cover that's a video's frame (YouTube's, as Navidrome has a song fetched from YouTube Music): the square cover
    // between two flat bars, cut out, as the card crops a cover to its own shape and would show the bars as the cover's
    // edges, the square a block in the middle. Left as it is when the sides aren't one flat colour (a wide cover).
    readonly property string uncrop: `uncrop() {
    local size w h b
    size=$(magick identify -format '%w %h' "$1[0]" 2>/dev/null) || return 0
    read -r w h <<< "$size"
    [ "$w" -gt $((h * 6 / 5)) ] || return 0
    b=$(((w - h) / 2))
    [ "$(magick "$1[0]" -crop "$b"x"$h"+0+0 +repage -format '%[fx:standard_deviation<0.03]' info:)" = 1 ] || return 0
    [ "$(magick "$1[0]" -crop "$b"x"$h"+$((w - b))+0 +repage -format '%[fx:standard_deviation<0.03]' info:)" = 1 ] || return 0
    magick "$1[0]" -crop "$h"x"$h"+"$b"+0 +repage "png:$1.square" && mv "$1.square" "$1"
}
`
    // Any player names its cover, so it can be anything: an answer that never ends, a device, a pipe
    readonly property int mostSeconds: 20
    readonly property int mostBytes: 20 * 1024 * 1024
    property string art: ""
    // A cover on its way: art is "" meanwhile. True before art is cleared and false only once it's set or the fetch
    // failed, so art "" while it's false means the track has none.
    property bool fetching: false
    function fetch() {
        // Under the fixture only a file of its own is copied, never a player's cover from the network
        root.fetching = root.filePath.length > 0 && !(Fixture.active && !root.url.startsWith("file:"));
        root.art = "";
        if (!root.fetching || downloader.running) // A fetch under way fetches this one when it ends
            return;
        downloader.fetching = root.filePath;
        // A player's own file is copied too, as players delete theirs when the song changes. Its size is of what was read, as the file can change meanwhile
        let local = root.url.startsWith("file://") ? root.url.slice("file://".length).replace(/^localhost\//, "/") : "";
        try {
            local = decodeURIComponent(local);
        } catch (e) {} // A stray % in the name: the path as given
        downloader.command = ["bash", "-c", root.uncrop + 'mkdir -p "$1" && { [ -f "$2" ] || { if [ -n "$4" ]; then [ -f "$4" ] && timeout "$6" head -c "$(($5 + 1))" -- "$4" > "$2.$$" && [ -s "$2.$$" ] && [ "$(stat -c %s -- "$2.$$")" -le "$5" ]; else c=$(curl -4 -fsSLg --max-filesize "$5" --max-time "$6" --proto =http,https -w "%header{cache-control}" -o "$2.$$" -- "$3") && [[ ${c,,} != *no-store* ]]; fi && uncrop "$2.$$" && mv "$2.$$" "$2"; } || { rm -f "$2.$$"; false; }; }',
            "bash", Directories.coverArt, root.filePath, root.url, local, String(root.mostBytes), String(root.mostSeconds)];
        downloader.running = true;
    }
    onFilePathChanged: root.fetch()
    Component.onCompleted: root.fetch()
    Process {
        id: downloader
        property string fetching
        onExited: exitCode => {
            if (downloader.fetching !== root.filePath)
                root.fetch();
            else {
                if (exitCode === 0)
                    root.art = Qt.resolvedUrl(downloader.fetching);
                root.fetching = false;
            }
        }
    }
}
