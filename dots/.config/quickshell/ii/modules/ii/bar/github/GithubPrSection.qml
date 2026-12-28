import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.ii.bar

// A titled list of pull requests, in the GitHub popup and the left sidebar's GitHub tab. A row opens its pull request's
// page in the tab, and has a button for the one on GitHub. A right click opens its menu: open it, and what can
// be done in place (Github.actions), merge asked once more in the row's place; the row then keeps the outcome in
// words until the card or the tab closes.
PopupSection {
    id: root

    required property var model
    required property LoadState source // The search its rows come from
    property string emptyText: ""
    // Past the first few, See all opens a page of every one (PopupPages): a long list made the card taller than
    // the screen.
    property real maxVisible: 8 // real: Infinity for all of them
    property PopupPages pages: null // The card's, for See all; the tab lists them all
    readonly property alias seeAll: seeAllRow
    readonly property string pageTitle: root.label
    readonly property string pageNote: String(root.model.length)
    readonly property var pageRows: root.model
    readonly property string pageKey: "url"
    readonly property Component pageRow: GithubPrRow {
        required property int index
        section: root
        width: ListView.view.width
        segmented: true
        sidePadding: Appearance.sizes.groupRowSidePadding
        first: index === 0
        last: index === ListView.view.count - 1
    }
    // Its rows' second line: the repo, and the author when it isn't you.
    property bool showOwnAuthor: false
    signal menuRequested(Item row, string title, var entries)
    property var leave: go => go() // The card's: it closes before the tab opens
    function open(pr) {
        root.leave(() => GithubPull.openInTab(pr));
    }

    // With nothing held, an error is the card's to say, once, above its sections
    visible: root.model.length > 0 || (root.emptyText.length > 0 && (root.source.has || root.source.status === "loading"))
    note: root.model.length > 0 ? String(root.model.length) : ""

    PopupStateRows {
        source: root.source
        count: root.model.length
        loadingText: Translation.tr("Checking…")
        emptyText: root.emptyText
    }

    Repeater {
        // What GitHub sent, even with an error about the rest (the popup says it, above).
        model: ScriptModel { // Each refresh keeps the rows it already shows
            values: root.model.slice(0, root.maxVisible)
            objectProp: "url"
        }

        GithubPrRow {
            section: root
        }
    }

    PopupSeeAll {
        id: seeAllRow
        visible: root.model.length > root.maxVisible
        pages: root.pages
        source: root
        count: root.model.length
        leading: Item { // The titles' column, past the pull requests' icons
            implicitWidth: Appearance.sizes.rowIconSlot
            implicitHeight: Appearance.sizes.rowIconSlot // A positioner leaves out an item with no height
        }
    }
}
