pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// A titled row of covers that scrolls sideways: "Continue reading", Watch's Resume, Next up, Latest. Each item's `key`
// keeps its cover in place across a refresh: its url, unless that changes as you go (Kavita's next chapter).
ColumnLayout {
    id: root
    property string title
    property var items: []
    property string key: "url"
    property real cellWidth
    property real cellHeight
    property real cellSpacing: 0 // CoverMetrics.cellSpacing
    property string icon: "book_2"
    property bool active: false // The keyboard is in this row
    property var busyOn: item => false // Whether what a cover's press began is still on its way
    property bool loading: false // A further page is on its way: a spinner where the next cover goes
    readonly property ListView view: list
    property int currentIndex: 0
    readonly property bool keyGroup: true // One stop for Tab (KeyNav.group)

    signal activated(var item)
    signal menuRequested(var item, Item cell)
    signal hovered(int index)

    function positionAt(index) {
        list.positionViewAtIndex(index, ListView.Contain);
    }

    visible: root.items.length > 0
    spacing: 0

    StyledText {
        id: heading
        visible: root.title.length > 0
        Layout.margins: Appearance.sizes.wallpaperSelectorTitleMargin
        Layout.bottomMargin: Tokens.belowText(Tokens.space.inset.medium, heading) // A hovered plate reaches up to its letters' baseline, not over them
        font {
            pixelSize: Appearance.font.pixelSize.normal
            weight: Font.Medium
        }
        text: root.title
    }

    ListView {
        id: list
        Layout.fillWidth: true
        // The plates reach one padding past the content edge, so the covers start on it.
        Layout.leftMargin: -Tokens.space.inset.medium
        Layout.rightMargin: -Tokens.space.inset.medium
        Layout.topMargin: -Tokens.space.inset.medium // And above: the covers a plate's padding under the heading's letters
        implicitHeight: root.cellHeight
        orientation: ListView.Horizontal
        spacing: root.cellSpacing
        clip: true
        layer.enabled: true // Fades toward a side with more covers past it, as StyledListView does
        layer.effect: EdgeFade {
            target: list
            vertical: false
        }
        boundsBehavior: Flickable.StopAtBounds
        model: KeyedRows {
            rows: root.items
            objectProp: root.key
        }
        footer: Item {
            width: root.loading ? root.cellWidth + root.cellSpacing : 0
            height: root.cellHeight
            LoadingIndicator {
                objectName: "coverRowSpinner"
                anchors.centerIn: parent
                visible: root.loading
            }
        }
        delegate: CoverItem {
            id: cell
            required property var modelData
            required property int index
            item: modelData
            icon: root.icon
            busy: root.busyOn(modelData)
            width: root.cellWidth
            height: root.cellHeight
            selected: root.active && index === root.currentIndex || containsMouse
            onEntered: root.hovered(index)
            onActivated: root.activated(modelData)
            onMenuRequested: root.menuRequested(modelData, cell)
        }
    }
}
