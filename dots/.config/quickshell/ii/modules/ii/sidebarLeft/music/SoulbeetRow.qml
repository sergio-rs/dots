import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.music
import qs.services
import QtQuick

// The words typed, to look for in Soulbeet in the browser, where a song or an album is asked for: the last row of the tab's
// search (SearchPage), and what the Requests page does with words that are no link (MusicAsk).
PopupRow {
    id: root
    property string words
    objectName: "findInSoulbeet"
    tappable: true
    sidePadding: Appearance.sizes.groupRowSidePadding
    showChevron: false
    label: Translation.tr("Find “%1” in Soulbeet").arg(root.words.trim())
    subtitle: Translation.tr("Opens in the browser; what it downloads comes into your library")
    onTapped: Music.openSoulbeet(root.words)
    leading: CoverTile {
        icon: "travel_explore"
    }
    trailing: MaterialSymbol {
        text: "open_in_new"
        iconSize: Appearance.font.pixelSize.larger
        color: Tokens.color.subtext
    }
}
