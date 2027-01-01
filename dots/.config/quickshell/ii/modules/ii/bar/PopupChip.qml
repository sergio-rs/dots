pragma ComponentBehavior: Bound
import qs.modules.common.functions
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// A chip, in a PopupChipRow: M3's chip of `kind` (ButtonVariants.chips). `filter`, the default, picks what shows and
// puts a check before its label while on; `assist` acts (a set to play), its symbol in the accent; `input` is
// something chosen that a click removes, a close glyph after its label. An optional symbol and count; selected while
// `toggled`. A chip that opens a menu of choices (`menu`) has M3's dropdown arrow after its label. It answers the pointer with M3's state layers in the pills' one fill (PillState), no ripple. On a card
// tinted from cover art (the player's chips), `scheme` is that card's AdaptedMaterialScheme, as on PopupButton.
RippleButton {
    id: root
    property string kind: "filter"
    property string symbol
    property string label
    property string count
    property bool menu: false
    property bool instant: false // Picked from the keys, so its check and its fill are there at once
    Accessible.name: StringUtils.spoken([root.label, root.count])
    Accessible.selectable: root.kind === "filter" && !root.menu
    Accessible.selected: root.toggled
    property QtObject scheme: null
    readonly property var look: ButtonVariants.tintedChip(ButtonVariants.chips[root.kind], root.scheme)
    readonly property var size: ButtonVariants.chipSize
    readonly property var selectedLook: ButtonVariants.tintedSelected(root.scheme)
    readonly property color foreground: root.toggled ? root.selectedLook.content : root.look.content
    readonly property string leading: root.toggled && root.look.check ? "check" : root.symbol
    readonly property bool removes: root.look.trailing.length > 0 // A click takes it away: the arrows land on it without pressing it
    readonly property string trailing: root.menu ? "arrow_drop_down" : root.look.trailing
    implicitHeight: root.size.height
    // A glyph sits closer to the chip's edge than a label does; the leading side moves with the check's room
    readonly property real startPadding: root.size.padding - (root.size.padding - root.size.iconPadding) * lead.open
    readonly property real endPadding: root.trailing.length > 0 ? root.size.iconPadding : root.size.padding
    implicitWidth: row.implicitWidth + root.startPadding + root.endPadding
    buttonRadius: root.size.shape
    // In a chip row, only its one stop takes Tab; the arrows reach the others
    property Item chipRow: null
    function findRow() {
        for (let node = root.parent; node; node = node.parent)
            if (typeof node.restop === "function")
                return node;
        return null;
    }
    focusPolicy: !root.chipRow || !root.chipRow.stop || root.chipRow.stop === root ? Qt.StrongFocus : Qt.ClickFocus
    onParentChanged: root.chipRow = root.findRow()
    onChipRowChanged: if (root.chipRow) Qt.callLater(root.chipRow.restop)
    onToggledChanged: if (root.chipRow) Qt.callLater(root.chipRow.restop)
    onVisibleChanged: {
        if (!root.chipRow)
            return;
        if (!root.visible && root.activeFocus)
            Qt.callLater(root.chipRow.leftBy, root);
        else
            Qt.callLater(root.chipRow.restop);
    }
    Component.onCompleted: root.chipRow = root.findRow()
    Component.onDestruction: if (root.chipRow) Qt.callLater(root.chipRow.restop)
    background: Item {
        PillState {
            pill: root
            instant: root.instant
            width: parent.width
            height: parent.height
            radius: root.size.shape
            panelOpen: root.toggled
            colHover: root.look.hover
            colPressed: root.look.press
            colOpen: root.selectedLook.container
            colOpenHover: root.selectedLook.hover
            colOpenPressed: root.selectedLook.press
        }
        Rectangle { // Over the pills' fill, which would cover it; it fades as the selected fill comes
            anchors.fill: parent
            visible: root.look.outline !== "transparent" && opacity > 0
            opacity: root.toggled ? 0 : 1
            Behavior on opacity {
                enabled: !root.instant
                NumberAnimation {
                    duration: Tokens.motion.exit.duration
                    easing.type: Tokens.motion.exit.type
                    easing.bezierCurve: Tokens.motion.exit.bezierCurve
                }
            }
            radius: root.size.shape
            color: "transparent"
            border.width: 1 // M3's FlatUnselectedOutlineWidth
            border.color: root.look.outline
        }
    }

    contentItem: Item {
        id: content
        implicitWidth: row.implicitWidth
        implicitHeight: row.implicitHeight
        RowLayout {
            id: row
            anchors.verticalCenter: parent.verticalCenter
            x: root.startPadding - content.x
            width: Math.min(row.implicitWidth, root.width - root.startPadding - root.endPadding) // A chip held narrower cuts its label short
            spacing: 0
            // The leading glyph's room opens and closes with it, so a filter's check widens its chip smoothly and the
            // chips after it slide rather than jump; with Reduce motion it is instant and only the glyph fades.
            Item {
                id: lead
                objectName: "chipLeading"
                property string shown // The last glyph, kept while its room closes; set, never bound, or a chip built on would drop its check at once
                Component.onCompleted: lead.shown = root.leading
                property real open: root.leading.length > 0 ? 1 : 0
                Behavior on open {
                    enabled: !root.instant
                    NumberAnimation {
                        duration: Tokens.motion.moveSmall.duration
                        easing.type: Tokens.motion.moveSmall.type
                        easing.bezierCurve: Tokens.motion.moveSmall.bezierCurve
                    }
                }
                Connections {
                    target: root
                    function onLeadingChanged() {
                        if (root.leading.length > 0)
                            lead.shown = root.leading;
                    }
                }
                visible: lead.open > 0
                clip: true
                Layout.preferredWidth: (root.size.iconSize + root.size.gap) * lead.open
                implicitHeight: glyph.implicitHeight
                MaterialSymbol {
                    id: glyph
                    anchors.verticalCenter: parent.verticalCenter
                    text: lead.shown
                    iconSize: root.size.iconSize
                    fill: 1
                    // A check is the selected look's, while its room closes too; the chip's own symbol takes the kind's colour at rest
                    color: root.toggled || lead.shown !== root.symbol ? root.selectedLook.content : root.look.icon
                    opacity: root.leading.length > 0 ? 1 : 0
                    Behavior on opacity {
                        enabled: !root.instant
                        NumberAnimation {
                            duration: Tokens.motion.standard.fastEffects.duration
                            easing.type: Tokens.motion.standard.fastEffects.type
                            easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
                        }
                    }
                }
            }
            StyledText {
                objectName: "chipLabel"
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.label
                font.pixelSize: Appearance.font.pixelSize.small
                color: root.foreground
            }
            StyledText {
                visible: root.count.length > 0
                Layout.leftMargin: root.size.gap
                text: root.count
                font.pixelSize: Appearance.font.pixelSize.smallie
                font.features: { "tnum": 1 }
                color: root.toggled || root.scheme ? root.foreground : Tokens.color.subtext
            }
            MaterialSymbol {
                objectName: "chipTrailing"
                visible: root.trailing.length > 0
                Layout.leftMargin: root.size.gap
                text: root.trailing
                iconSize: root.size.iconSize
                color: root.foreground
            }
        }
    }
}
