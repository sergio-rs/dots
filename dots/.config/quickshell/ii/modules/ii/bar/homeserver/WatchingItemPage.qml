pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// A film's or series' page in the Watching card, or the left sidebar's Watch tab (Library.itemPage), under a back
// heading: its poster, what's next, its year, genres and length, how far in, then Play (Library.play: it
// spins until it plays, then the page leaves), Mark as watched and Remove from Continue watching, the menu's own
// writes; the plot; and a series' season, each episode playing on a tap, in a list that scrolls within what's left
// (room), with its seasons as chips over it to show another in its place.
ColumnLayout {
    id: root
    // Where it shows, a card or a tab of the left sidebar, whose leave(go) leaves it for what opens; and the room under
    // the page's heading its lists scroll within
    required property QtObject host // A card is no Item
    required property real room
    readonly property var page: Library.itemPage
    readonly property var item: root.page.item
    readonly property var known: Library.itemShelved // What it opens on, until its answer comes
    readonly property bool series: root.item?.kind === "series"
    spacing: Appearance.sizes.panelBlockSpacing // Its head, then its lists, blocks apart

    Connections {
        target: Library
        enabled: root.visible
        function onPlaying() {
            root.host.leave(() => {});
        }
    }
    function minutesLeft(minutes) {
        return minutes <= 1 ? Translation.tr("1 min left") : Translation.tr("%1 min left").arg(minutes);
    }

    MediaItemHead {
        id: head
        Layout.fillWidth: true
        waiting: root.item === null
        cover: root.known?.cover || (root.item?.cover ?? "") // The shelf's all along, so it doesn't blink as the answer comes
        icon: MediaKinds.watchIcon
        headline: root.item === null ? (root.known?.kind === "Episode" ? Translation.tr("Next: %1").arg(root.known.subtitle) : root.known?.title ?? "")
            : root.series ? (root.item?.next ? Translation.tr("Next: %1").arg(root.item.next) : "") : root.item.title
        readonly property int seasons: root.page.seasons.length
        facts: root.item ? [root.item.year, (root.item.genres ?? []).slice(0, 2).join(", "), root.series
            ? (seasons === 1 ? Translation.tr("1 season") : seasons > 1 ? Translation.tr("%1 seasons").arg(seasons) : "")
            : root.item.minutes > 0 ? Translation.tr("%1 min").arg(root.item.minutes) : ""]
            .filter(part => part.length > 0).join(" · ") : ""
        readonly property real begun: root.known?.progress ?? 0
        showsProgress: root.item ? root.item.left > 0 : begun > 0 && begun < 1
        progress: root.item?.progress ?? begun
        summary: root.item?.overview ?? ""
        standing: root.item?.played ? Translation.tr("Watched") : (root.item?.left ?? 0) > 0 ? root.minutesLeft(root.item.left) : ""

        PopupButton {
            objectName: "play"
            variant: "filled"
            symbol: "play_arrow"
            label: Translation.tr("Play")
            busy: Library.starting === root.item?.itemId
            onClicked: Library.play(root.item)
        }
        PopupButton {
            objectName: "markWatched"
            variant: "icon"
            symbol: root.item?.played ? "remove_done" : "done_all"
            tip: root.item?.played ? Translation.tr("Mark as unwatched") : Translation.tr("Mark as watched")
            onClicked: Library.video(root.item.played ? "unwatched" : "watched", root.item.itemId)
        }
        PopupButton {
            objectName: "forget"
            variant: "icon"
            visible: head.showsProgress
            symbol: "playlist_remove"
            tip: Translation.tr("Remove from Continue watching")
            onClicked: Library.video("forget", root.item.itemId)
        }
    }

    PopupRow { // Its answer on its way, or the reason there's none
        objectName: "itemState"
        visible: root.item === null
        Layout.fillWidth: true
        busy: root.page.state === "loading"
        icon: ({not_configured: "key", rejected: "lock"})[root.page.state] ?? "cloud_off"
        label: root.page.state === "loading" ? Translation.tr("Loading") : ({not_configured: Translation.tr("Jellyfin isn't set up"),
            rejected: Translation.tr("Jellyfin refused its key")})[root.page.state] ?? Translation.tr("Can't reach Jellyfin")
        subtitle: root.page.state === "not_configured" ? ForkConfig.setUp("Jellyfin") : ""
        muted: true
        showsBelow: root.item === null && !["loading", "not_configured"].includes(root.page.state)
        below: PopupRowActions {
            actions: [{label: Translation.tr("Try again"), name: "tryAgain", run: () => Library.refreshItem()}]
        }
    }

    // A series' seasons, one chip each, the one shown chosen: one tap shows another in its place. A row that scrolls
    // sideways, opening on the chosen one
    PopupChipRow {
        id: seasonChips
        objectName: "seasons"
        visible: root.series && root.page.seasons.length > 1
        choosing: true
        opacity: head.told
        Layout.fillWidth: true
        Layout.bottomMargin: Appearance.sizes.sectionTitleGap - root.spacing // Inside its section, as far from its heading as a heading is from its rows
        Repeater {
            model: ScriptModel {
                values: root.series ? root.page.seasons : []
                objectProp: "id"
            }
            PopupChip {
                id: chip
                required property var modelData
                objectName: "season"
                label: chip.modelData.name
                toggled: chip.modelData.id === root.page.season
                onToggledChanged: if (chip.toggled) Qt.callLater(() => seasonChips.reveal(chip))
                Component.onCompleted: if (chip.toggled) Qt.callLater(() => seasonChips.reveal(chip))
                onClicked: if (!chip.toggled) Library.openItem(Library.itemAsked.itemId, chip.modelData.id)
            }
        }
    }

    // The season shown: each episode plays on a tap. Another on its way, these wait, dimmed, until its episodes take
    // their place
    PopupHeading {
        visible: episodeList.visible
        opacity: head.told
        Layout.fillWidth: true
        Layout.leftMargin: Appearance.sizes.groupHeadingInset
        Layout.rightMargin: Appearance.sizes.groupHeadingInset
        Layout.bottomMargin: Appearance.sizes.groupHeadingGap - root.spacing
        label: root.page.seasons.length > 1 ? Translation.tr("Episodes") : root.page.seasons[0]?.name ?? Translation.tr("Episodes")
        note: String(root.page.episodes.length)
    }
    MediaPageList {
        id: episodeList
        objectName: "episodes"
        visible: root.series && root.page.episodes.length > 0
        Layout.fillWidth: true
        pageRoom: root.room
        opacity: root.item === null ? 0 : root.page.state === "loading" ? Tokens.state.disabledContent : 1
        Behavior on opacity {
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
        model: ScriptModel {
            values: root.series ? root.page.episodes : []
            objectProp: "itemId"
        }
        // A season's episodes open on what's next in it, the one before it in view; another season, on its first. A
        // read of the same season again (after Mark as watched) leaves the list where it is
        readonly property string shownSeason: root.page.state === "ok" ? root.page.season : ""
        property string placedSeason: ""
        function placeSeason() {
            if (episodeList.shownSeason.length === 0 || episodeList.shownSeason === episodeList.placedSeason)
                return;
            episodeList.placedSeason = episodeList.shownSeason;
            Qt.callLater(() => episodeList.showFrom(Math.max(0,
                root.page.episodes.findIndex(episode => episode.itemId === root.item?.itemId))));
        }
        onShownSeasonChanged: episodeList.placeSeason()
        Component.onCompleted: episodeList.placeSeason() // A page made with its answer already there
        delegate: MediaPageRow {
            id: episode
            required property var modelData
            twoLine: episode.modelData.minutes > 0
            sourceComponent: PopupRow {
                objectName: "episode"
                icon: episode.modelData.played ? "check_circle" : episode.modelData.left > 0 ? "play_circle" : "radio_button_unchecked"
                label: [episode.modelData.number, episode.modelData.name].filter(part => part !== null && part !== undefined && part !== "").join(". ")
                subtitle: episode.modelData.minutes > 0 ? Translation.tr("%1 min").arg(episode.modelData.minutes) : ""
                value: episode.modelData.played ? Translation.tr("Watched") : episode.modelData.left > 0 ? root.minutesLeft(episode.modelData.left) : ""
                tappable: true
                busy: Library.starting === episode.modelData.itemId
                onTapped: Library.play(episode.modelData)
            }
        }
    }
}
