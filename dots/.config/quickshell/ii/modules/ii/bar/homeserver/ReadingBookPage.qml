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

// A series' or book's page in the Reading card, or the left sidebar's Read tab (Library.bookPage), under a back
// heading: its cover, the chapter Continue reading opens, its year, writer, genres and length, how far in, then
// Continue reading (Reader: the shell's own for manga, KOReader for a book: it spins until its window shows, then the
// page leaves), Mark as read, Read later, Add to collection and Remove from Continue reading, the menu's own writes; the summary; and a series' volumes, each opening in the reader on a
// tap, in a list that scrolls within what is left (room).
ColumnLayout {
    id: root
    // Where it shows, a card or a tab of the left sidebar: leave(go) leaves it for the reader or a web app, openMenu(row, title,
    // entries) opens a menu beside a row; and the room under the page's heading its lists scroll within
    required property QtObject host // A card is no Item
    required property real room
    readonly property var page: Library.bookPage
    readonly property var item: root.page.item
    readonly property var parts: root.page.parts ?? []
    readonly property bool volumes: root.parts.some(part => part.kind === "volume")
    readonly property bool later: Library.later.includes(root.seriesId)
    readonly property var known: Library.bookShelved // What it opens on, until its answer comes
    readonly property var seriesId: root.item?.seriesId ?? root.known?.seriesId
    readonly property bool onDeck: Library.continueReading.some(entry => entry.seriesId === root.seriesId)
    readonly property bool finished: root.item?.read ?? root.known?.progress === 1
    readonly property bool begun: (root.item?.pagesRead ?? root.known?.progress ?? 0) > 0
    spacing: Appearance.sizes.panelBlockSpacing // Its head, then its lists, blocks apart

    function read(url) {
        Reader.read({title: root.item.title, url: url}, root.host.leave);
    }
    function starting(url) {
        return Reader.starting.length > 0 && Reader.starting === Reader.bookOf({url: url});
    }
    function pagesLeft(pages) {
        return pages === 1 ? Translation.tr("1 page left") : Translation.tr("%1 pages left").arg(pages);
    }
    function count(number, one, many) {
        return number === 1 ? one : many.arg(number);
    }

    MediaItemHead {
        id: head
        Layout.fillWidth: true
        waiting: root.item === null
        cover: Library.seriesById.get(root.seriesId)?.cover || (root.known?.cover ?? "") // The list's, which may come after it
        icon: MediaKinds.readIcon
        headline: root.item?.next ? Translation.tr("Next: %1").arg(root.item.next) : root.item?.title
            ?? (root.onDeck ? Translation.tr("Next: %1").arg(root.known.subtitle) : root.known?.title ?? "")
        facts: root.item ? [root.item.year, root.item.writers?.[0] ?? "", (root.item.genres ?? []).slice(0, 2).join(", "),
            root.parts.length > 1 ? (root.volumes ? root.count(root.parts.filter(part => part.kind === "volume").length, Translation.tr("1 volume"), Translation.tr("%1 volumes"))
                : root.count(root.parts.length, Translation.tr("1 chapter"), Translation.tr("%1 chapters")))
            : root.item.pages > 0 ? root.count(root.item.pages, Translation.tr("1 page"), Translation.tr("%1 pages")) : ""]
            .filter(part => part.length > 0).join(" · ") : ""
        showsProgress: root.begun && !root.finished
        progress: (root.item ?? root.known)?.progress ?? 0
        summary: root.item?.summary ?? ""
        standing: root.item?.read ? Translation.tr("Read") : root.item?.pagesRead > 0 ? root.pagesLeft(root.item.pages - root.item.pagesRead) : ""

        PopupButton {
            objectName: "continueReading"
            variant: "filled"
            symbol: "menu_book"
            label: root.finished ? Translation.tr("Read again") : root.begun ? Translation.tr("Continue reading") : Translation.tr("Start reading")
            busy: root.starting(root.item?.url)
            onClicked: root.read(root.item.url)
        }
        PopupButton {
            objectName: "markRead"
            variant: "icon"
            symbol: root.finished ? "remove_done" : "done_all"
            tip: root.finished ? Translation.tr("Mark as unread") : Translation.tr("Mark as read")
            onClicked: Library.book(root.item.read ? "unread" : "read", root.item.seriesId)
        }
        PopupButton {
            objectName: "readLater"
            variant: "icon"
            symbol: root.later ? "bookmark_remove" : "bookmark_add"
            tip: root.later ? Translation.tr("Remove from Read later") : Translation.tr("Read later")
            onClicked: Library.book(root.later ? "not-later" : "later", root.item.seriesId)
        }
        PopupButton {
            id: collect
            objectName: "collect"
            variant: "icon"
            visible: Library.collections.length > 0
            symbol: "collections_bookmark"
            tip: Translation.tr("Add to collection")
            onClicked: root.host.openMenu(collect, Translation.tr("Add to collection"), MediaMenus.collections(root.item.seriesId))
        }
        PopupButton {
            objectName: "offDeck"
            variant: "icon"
            visible: root.onDeck
            symbol: "playlist_remove"
            tip: Translation.tr("Remove from Continue reading")
            onClicked: Library.book("off-deck", root.item.seriesId)
        }
    }

    PopupRow { // Its answer on its way, or the reason there's none; and with one from before, that it couldn't be asked again
        id: state
        objectName: "itemState"
        readonly property bool stale: root.item !== null && !["ok", "loading"].includes(root.page.state)
        visible: root.item === null || state.stale
        Layout.fillWidth: true
        busy: root.page.state === "loading"
        icon: ({not_configured: "key", rejected: "lock"})[root.page.state] ?? "cloud_off"
        label: root.page.state === "loading" ? Translation.tr("Loading") : ({not_configured: Translation.tr("Kavita isn't set up"),
            rejected: Translation.tr("Kavita refused its key")})[root.page.state] ?? Translation.tr("Can't reach Kavita")
        subtitle: state.stale ? Translation.tr("Couldn't refresh · from %1").arg(DateTime.momentWords(new Date(root.page.at), DateTime.clock.date))
            : root.page.state === "not_configured" ? ForkConfig.setUp("Kavita") : ""
        muted: true
        showsBelow: root.item === null && !["loading", "not_configured"].includes(root.page.state)
        below: PopupRowActions {
            actions: [{label: Translation.tr("Try again"), name: "tryAgain", run: () => Library.refreshBook()}]
        }
    }

    // A series' volumes, then its chapters in no volume; a book of one part has none
    PopupHeading {
        visible: partList.visible
        opacity: head.told
        Layout.fillWidth: true
        Layout.leftMargin: Appearance.sizes.groupHeadingInset
        Layout.rightMargin: Appearance.sizes.groupHeadingInset
        Layout.bottomMargin: Appearance.sizes.groupHeadingGap - root.spacing
        label: root.volumes ? Translation.tr("Volumes") : Translation.tr("Chapters")
    }
    MediaPageList {
        id: partList
        objectName: "partList"
        visible: root.parts.length > 1
        opacity: head.told
        Layout.fillWidth: true
        pageRoom: root.room
        model: ScriptModel {
            values: root.parts.length > 1 ? root.parts : []
            objectProp: "id"
        }
        delegate: MediaPageRow {
            id: part
            required property var modelData
            twoLine: part.modelData.kind === "volume"
            sourceComponent: PopupRow {
                objectName: "part"
                icon: part.modelData.read ? "check_circle" : part.modelData.pagesRead > 0 ? "play_circle" : "radio_button_unchecked"
                label: part.modelData.kind === "volume" ? Translation.tr("Vol. %1").arg(part.modelData.number)
                    : part.modelData.title || Translation.tr("Ch. %1").arg(part.modelData.number)
                subtitle: part.modelData.kind === "volume" ? root.count(part.modelData.chapters, Translation.tr("1 chapter"), Translation.tr("%1 chapters")) : ""
                value: part.modelData.read ? Translation.tr("Read") : part.modelData.pagesRead > 0 ? root.pagesLeft(part.modelData.pages - part.modelData.pagesRead) : ""
                tappable: true
                busy: root.starting(part.modelData.url)
                onTapped: root.read(part.modelData.url)
            }
        }
    }
}
