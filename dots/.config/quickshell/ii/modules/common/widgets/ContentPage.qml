import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar

// A page of the settings app: its sections in a centred column that scrolls, faded at an edge with more past it. A
// ContentSubpage among them is a row that opens a page of its own, as a Pixel settings page's rows do: the page comes
// in on the shared axis (SharedAxisPages), under a top bar with the way back and the row's title, its rows scrolling
// under it. Back, Escape or Alt+Left returns; from the keys, at once.
Item {
    id: root
    property real baseWidth: Appearance.sizes.settingsColumnWidth
    property bool forceWidth: false
    property real bottomContentPadding: Appearance.sizes.settingsPageBottomPadding
    default property alias contentData: contentColumn.data
    readonly property bool settingsContentPage: true // Found by a ContentSubpage, which asks it to open
    readonly property real columnWidth: root.forceWidth ? root.baseWidth : Math.max(root.baseWidth, contentColumn.implicitWidth)
    property Item openSubpage: null // The subpage whose rows are on the second page, kept there once it's left
    property int current: 0

    implicitWidth: contentColumn.implicitWidth

    function open(subpage, atOnce) {
        if (root.openSubpage && root.openSubpage !== subpage)
            root.openSubpage.takeBack();
        root.openSubpage = subpage;
        subpage.body.parent = subpageColumn;
        subpageFlickable.contentY = 0;
        root.current = 1;
        if (atOnce) {
            pages.show(1, true);
            backButton.forceActiveFocus(); // The keys go on from the way back, as the row they came from is gone
        }
    }
    function back(atOnce) {
        step.leave(atOnce);
    }
    PageStep {
        id: step
        page: root
        open: root.current === 1
        place: root.openSubpage
        back: atOnce => root.showList(atOnce)
        reopen: subpage => subpage?.visible ? root.open(subpage, false) : false
    }
    function showList(atOnce) {
        root.current = 0;
        if (atOnce)
            pages.show(0, true);
        if (root.openSubpage?.visible)
            root.openSubpage.forceActiveFocus();
    }
    // To one of its options, at once, as the search leads there: `item`, in `subpage` or on the page itself, in view and
    // pointed out, with the keys on it. `group` is the titled part it is in, for while the page hides the option
    property Item pointed: null // The group with the mark: one option at a time
    function lead(subpage, item, group, fromKeys) {
        if (subpage)
            root.open(subpage, true);
        else if (root.current === 1)
            root.showList(true);
        const target = item.visible ? item : group;
        root.pointed?.unpoint();
        root.pointed = null;
        Qt.callLater(() => { // Once the page is laid out
            const controls = target.activeFocusOnTab ? [target] : KeyNav.focusables(target);
            if (target.enabled && controls.length > 0)
                KeyNav.focus(controls.find(control => control.toggled || control.selected) ?? controls[0], !fromKeys);
            KeyNav.reveal(target);
            for (let at = target.parent; at && target === item; at = at.parent)
                if (at.settingsRows === true) {
                    root.pointed = at;
                    return at.pointOut(target);
                }
        });
    }
    Shortcut {
        sequences: ["Escape", "Alt+Left"]
        enabled: root.current === 1 && root.visible // Not behind the search
        onActivated: root.back(true)
    }

    SharedAxisPages {
        id: pages
        anchors.fill: parent
        current: root.current

        Item { // A page of its own, as a Flickable's scroll bar sits beside it in its parent
            height: pages.height
            PopupFlickable {
                id: mainFlickable
                anchors.fill: parent
                contentHeight: contentColumn.implicitHeight + root.bottomContentPadding
                ColumnLayout {
                    id: contentColumn
                    width: root.columnWidth
                    anchors {
                        top: parent.top
                        horizontalCenter: parent.horizontalCenter
                        margins: Appearance.sizes.settingsPageMargin
                    }
                    spacing: Appearance.sizes.settingsSectionSpacing
                }
            }
        }

        Item {
            id: subpage
            height: pages.height
            RowLayout { // The Pixel's top bar: the way back in a tonal circle, then the page's title
                id: topBar
                width: root.columnWidth
                anchors {
                    top: parent.top
                    horizontalCenter: parent.horizontalCenter
                    topMargin: Appearance.sizes.settingsPageMargin
                }
                spacing: Appearance.sizes.settingsTopBarGap
                PopupButton {
                    id: backButton
                    objectName: "back"
                    variant: "tonal"
                    size: "small" // The Pixel's 40 dp circle, a density step under
                    symbol: "arrow_back"
                    tip: Translation.tr("Back")
                    onClicked: root.back(!backButton.pointerClick)
                }
                StyledText {
                    objectName: "subpageTitle"
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    text: root.openSubpage?.title ?? ""
                    font.pixelSize: Appearance.font.pixelSize.title
                    color: Tokens.color.onSurface
                }
            }
            PopupFlickable {
                id: subpageFlickable
                anchors {
                    top: topBar.bottom
                    topMargin: Appearance.sizes.settingsSectionSpacing
                    left: parent.left
                    right: parent.right
                    bottom: parent.bottom
                }
                contentHeight: subpageColumn.implicitHeight + root.bottomContentPadding
                ColumnLayout {
                    id: subpageColumn
                    width: root.columnWidth
                    anchors.horizontalCenter: parent.horizontalCenter
                }
            }
        }
    }
}
