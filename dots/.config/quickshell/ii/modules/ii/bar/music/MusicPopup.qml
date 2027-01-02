pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The music pill's card, a glance at the Music tab in its look: the shell's player (CoverPlayer, a row with nothing
// playing, which the card grows with as something starts), the next three tracks (of the set, or of the queue; the Music tab's Up next
// page has them all), each with its cover as a song's row has (UpNextRow), then its rows: with nothing playing, one that plays the latest set, and one for the
// playlists. The Playlists row opens a page of them in the card (Liked songs first): a tap plays one from its start,
// its shuffle button shuffled, and the card comes back to the player. Picking a set and editing playlists are the Music
// tab's, which a click on the pill opens.
PopupFrame {
    id: root
    name: "music"
    style: PopupFrame.Card
    animateChanges: true // The Playlists page eases the card to its height once
    changesAtOnce: player.atOnce && !cardPages.open && !cardPages.handing // As the player does; a page of the card moves
    canGoBack: cardPages.open

    onOpenChanged: if (root.open) Music.load()
    onActiveChanged: MprisController.watch(root, root.active) // A paused song stays while its card is open
    Component.onDestruction: MprisController.watch(root, false)

    // While nothing plays, the set recorded last, from its start. It and Up next wait for the player, which opens a moment
    // after mpv starts: the card changes its height once
    readonly property var latestSet: Music.sets[0] ?? null
    readonly property bool offersSet: !player.open && root.latestSet !== null
    readonly property bool hasPlaylists: ForkConfig.options.library.music && ForkConfig.options.library.navidromeUrl.length > 0

    ColumnLayout {
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            Layout.fillWidth: true
            icon: MediaKinds.listenIcon
            title: Translation.tr("Music")
        }

        PopupPages {
            id: cardPages
            frame: root
            Layout.fillWidth: true

            CoverPlayer {
                id: player
                z: 1 // As it folds, what was under its foot comes out from under it
                Layout.fillWidth: true
                player: MprisController.activePlayer
                heightAtOnce: true
                eases: !Config.options.bar.bottom // Nor does the card there
                onOpenChanged: if (player.open && playlistsPage.played !== "") cardPages.back()
            }

            PopupSection {
                id: upNext
                objectName: "upNext"
                visible: player.open && Music.upNext.length > 0
                transform: Translate { y: player.lag * player.growth }
                Layout.fillWidth: true
                label: Music.set ? Translation.tr("Up next in the %1 set").arg(Music.setName(Music.set)) : Translation.tr("Up next")
                Repeater {
                    model: ScriptModel {
                        values: Music.upNext
                        objectProp: "id"
                    }
                    delegate: UpNextRow {
                        id: next
                        required property var modelData
                        entry: next.modelData
                    }
                }
            }

            PopupSection { // From its old place to its new one, whatever comes or goes over its last row
                visible: root.offersSet || root.hasPlaylists
                transform: Translate {
                    y: player.lag * (player.growth + (Music.upNext.length > 0 ? upNext.implicitHeight + Appearance.sizes.panelBlockSpacing : 0)
                        - (root.latestSet ? latestRow.implicitHeight + Tokens.space.connectedGap : 0))
                }
                Layout.fillWidth: true
                PopupRow {
                    id: latestRow
                    objectName: "latestSet"
                    visible: root.offersSet
                    icon: "play_arrow"
                    label: Translation.tr("Play the latest set")
                    subtitle: [root.latestSet?.name ?? "", root.latestSet?.recorded ? Music.setName(root.latestSet) : "",
                        Music.setLength(root.latestSet)].filter(part => part.length > 0).join(" · ")
                    tappable: true
                    showChevron: false
                    onTapped: Music.playSet(root.latestSet, 0)
                }
                PopupRow {
                    objectName: "playlists"
                    visible: root.hasPlaylists
                    icon: "queue_music"
                    label: Translation.tr("Playlists")
                    tappable: true
                    onTapped: cardPages.openPage(playlistsPage)
                }
            }
        }

        // The Playlists row's page: Liked songs, then their playlists, each played from here
        QtObject {
            id: playlistsPage
            objectName: "playlistsPage"
            readonly property string pageTitle: Translation.tr("Playlists")
            readonly property string pageNote: String(playlistsPage.pageRows.length)
            readonly property var pageRows: [Music.favouritesList].concat(Music.playlists)
            readonly property string pageKey: "id"
            readonly property Item seeAll: null
            // Played, then back to the player once it shows it, so the card goes from the one height to the other. One that
            // can't be played leaves the page for another
            property string played: ""
            readonly property bool open: cardPages.open
            onOpenChanged: playlistsPage.played = ""
            function play(id, shuffled) {
                Music.playPlaylist(id, shuffled);
                if (player.open)
                    return cardPages.back();
                playlistsPage.played = id;
            }
            readonly property Component pageRow: PopupRow {
                id: playlistRow
                required property var modelData
                required property int index
                width: ListView.view.width
                segmented: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                first: playlistRow.index === 0
                last: playlistRow.index === ListView.view.count - 1
                busy: playlistsPage.played === playlistRow.modelData.id && (Music.playlistPending === playlistRow.modelData.id || Music.starting)
                icon: playlistRow.modelData.favourites ? "favorite" : "queue_music"
                label: playlistRow.modelData.name
                subtitle: [Music.songCount(playlistRow.modelData.songCount),
                    playlistRow.modelData.duration > 0 ? Music.length(playlistRow.modelData.duration) : ""].filter(part => part.length > 0).join(" · ")
                tappable: true
                showChevron: false
                onTapped: playlistsPage.play(playlistRow.modelData.id, false)
                trailing: PopupButton {
                    variant: "icon"
                    symbol: "shuffle"
                    tip: Translation.tr("Shuffle")
                    onClicked: playlistsPage.play(playlistRow.modelData.id, true)
                }
            }
        }
    }
}
