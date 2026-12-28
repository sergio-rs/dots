import qs.modules.ii.bar
import qs.services
import QtQuick

// A track still to come of what plays (a row of Music.upcoming), with its cover as a song's row has: its title and
// artist, and when a set's track comes in where a song says its length. A tap goes there (Music.jump). The music
// card's Up next, and the Music tab's Up next page for a set's tracks and what isn't a song of the library.
PopupRow {
    id: root
    required property var entry
    tappable: true
    showChevron: false
    label: root.entry.title
    subtitle: root.entry.artist
    value: [root.entry.time >= 0 ? Music.length(root.entry.time) : "", root.entry.note ?? ""].filter(part => !!part).join(" · ")
    onTapped: Music.jump(root.entry)
    leading: CoverTile {
        cover: root.entry.cover
    }
}
