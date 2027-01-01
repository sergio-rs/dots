import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.music
import qs.services
import QtQuick

// What Enter does with what is typed in the Requests page's field, said before it is pressed: a link is handed to the music's
// requests service, which follows its playlist; words are looked for in Soulbeet, in the browser, where that is set up. A tap
// does the same.
PopupSection {
    id: root
    required property string words
    readonly property string link: MusicRequests.linkOf(root.words)
    readonly property string known: root.link.length > 0 ? MusicRequests.known(root.link) : ""
    readonly property bool soulbeet: ForkConfig.options.library.soulbeetUrl.length > 0
    signal handed()
    function go() {
        if (root.link.length === 0 && root.soulbeet)
            Music.openSoulbeet(root.words);
        else if (root.link.length > 0 && MusicRequests.hand(root.link))
            root.handed();
    }

    PopupRow {
        objectName: "handLink"
        visible: root.link.length > 0
        label: root.known === "followed" ? Translation.tr("You follow it already") : root.known === "waiting" ? Translation.tr("It's waiting already") : Translation.tr("Follow this playlist")
        subtitle: !MusicRequests.current && root.known === "" ? Translation.tr("It can't be sent now") : MusicRequestWords.store(root.link)
        muted: !tappable
        tappable: root.known === "" && MusicRequests.current
        showChevron: false
        onTapped: root.go()
        leading: CoverTile {
            icon: "playlist_add"
        }
    }
    SoulbeetRow {
        visible: root.link.length === 0 && root.soulbeet
        words: root.words
    }
    PopupRow {
        objectName: "noLink"
        visible: root.link.length === 0 && !root.soulbeet
        label: Translation.tr("That's no link")
        subtitle: Translation.tr("Paste the link of a playlist to follow it")
        muted: true
        leading: CoverTile {
            icon: "link_off"
        }
    }
}
