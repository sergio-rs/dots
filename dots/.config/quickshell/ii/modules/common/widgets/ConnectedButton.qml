import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// One segment of a connected row of buttons (PopupButtonGroup's sections, SplitButton's two halves): its sides on the
// row's ends are round, the sides it shares with a neighbour `inner`, going to `innerPressed` while held and round all
// over while `selected`, which also lays ButtonVariants' selected fill over it. Its looks come from ButtonVariants
// (`look`, `size`); hover and press are the pills' state layers (PillState). Corners ease on Tokens.motion.press and
// let go on release, so Reduce motion makes them instant; the fills keep their fades. The glyph is shown while
// `symbolShown`: its room opens (travel, on press and release) as it fades in (effects), so the label slides aside
// instead of jumping.
RippleButton {
    id: root
    property var look: ButtonVariants.segment
    property string size: "small"
    property bool selected: false
    // Selected lays ButtonVariants' selected fill over it (a group's pick); a split button's open menu half only rounds
    property bool selectedFill: true
    property bool roundStart: false
    property bool roundEnd: false
    property real inner: ButtonVariants.connected.group.inner
    property real innerPressed: ButtonVariants.connected.group.innerPressed
    property string symbol
    property bool symbolShown: root.symbol.length > 0
    property bool symbolFilled: false
    property string label
    property string tip
    Accessible.name: StringUtils.about(root.label || root.tip, root.about)
    Accessible.selectable: root.selectedFill
    Accessible.selected: root.selected
    readonly property var metrics: ButtonVariants.sizes[root.size]
    readonly property var selectedLook: ButtonVariants.selected
    readonly property color foreground: root.selected && root.selectedFill ? root.selectedLook.content : root.look.content

    z: root.activeFocus ? 1 : 0 // Its ring over the segment beside it, 2 px away
    implicitHeight: root.metrics.height
    implicitWidth: root.label.length === 0 ? root.implicitHeight : content.implicitWidth + 2 * root.metrics.padding
    // As wide as it is with its glyph shown, whole pixels: what a row that shows the glyph on its pick only must leave
    // every segment, so picking another never cuts its label
    readonly property real shownWidth: root.label.length === 0 ? root.implicitHeight
        : Math.ceil(title.implicitWidth + (root.symbol.length > 0 ? glyph.implicitWidth + root.metrics.gap : 0)) + 2 * root.metrics.padding

    // 0 to 1, eased: lets go quicker than it comes, picked from the target, as down's other bindings may not have run
    property real held: root.down ? 1 : 0
    Behavior on held {
        id: heldMotion
        NumberAnimation {
            duration: heldMotion.targetValue > 0 ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    property real round: root.selected ? 1 : 0
    Behavior on round {
        id: roundMotion
        NumberAnimation {
            duration: roundMotion.targetValue > 0 ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    readonly property real outer: root.height / 2
    // An inner side: round as far as `round` goes, then toward innerPressed as far as it's held (androidx: pressed wins)
    function side(isEnd) {
        if (isEnd)
            return root.outer;
        const rest = root.inner + (root.outer - root.inner) * root.round;
        return rest + (root.innerPressed - rest) * root.held;
    }
    readonly property real startRadius: root.side(root.roundStart)
    readonly property real endRadius: root.side(root.roundEnd)
    buttonEffectiveRadius: Math.min(root.startRadius, root.endRadius) // The focus ring's

    background: Rectangle {
        topLeftRadius: root.startRadius
        bottomLeftRadius: root.startRadius
        topRightRadius: root.endRadius
        bottomRightRadius: root.endRadius
        color: root.look.container
        PillState {
            pill: root
            width: parent.width
            height: parent.height
            panelOpen: root.selected && root.selectedFill
            colHover: root.look.hover
            colPressed: root.look.press
            colOpen: root.selectedLook.container
            colOpenHover: root.selectedLook.hover
            colOpenPressed: root.selectedLook.press
            startRadius: root.startRadius
            endRadius: root.endRadius
        }
        Rectangle { // Over the pills' fill, which would cover it
            anchors.fill: parent
            visible: root.look.outline !== "transparent"
            topLeftRadius: root.startRadius
            bottomLeftRadius: root.startRadius
            topRightRadius: root.endRadius
            bottomRightRadius: root.endRadius
            color: "transparent"
            border.width: 1 // M3's OutlinedOutlineWidth
            border.color: root.look.outline
        }
    }

    // With Reduce motion the room snaps, so it stays open until the glyph has faded out: fades stay, travel goes
    property real reveal: root.symbolShown || Tokens.motion.reduced && glyph.opacity > 0 ? 1 : 0
    Behavior on reveal {
        id: revealMotion
        NumberAnimation {
            duration: revealMotion.targetValue > 0 ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }

    contentItem: Item {
        implicitWidth: content.implicitWidth
        implicitHeight: content.implicitHeight
        RowLayout {
            id: content
            anchors.centerIn: parent
            spacing: 0
            Item { // The glyph's room, opening as it comes
                id: slot
                objectName: "connectedSymbol"
                visible: root.symbol.length > 0 && root.reveal > 0
                clip: true
                Layout.preferredWidth: (glyph.implicitWidth + (root.label.length > 0 ? root.metrics.gap : 0)) * root.reveal
                Layout.preferredHeight: glyph.implicitHeight
                MaterialSymbol {
                    id: glyph
                    anchors.verticalCenter: parent.verticalCenter
                    text: root.symbol
                    iconSize: root.label.length > 0 ? root.metrics.iconSize : root.metrics.iconButtonIconSize
                    fill: root.symbolFilled ? 1 : 0
                    color: root.foreground
                    opacity: root.symbolShown ? 1 : 0
                    Behavior on opacity {
                        id: fadeMotion
                        NumberAnimation {
                            duration: fadeMotion.targetValue > 0 ? Tokens.motion.standard.defaultEffects.duration : Tokens.motion.exit.duration
                            easing.type: Tokens.motion.exit.type
                            easing.bezierCurve: Tokens.motion.exit.bezierCurve
                        }
                    }
                }
            }
            StyledText {
                id: title
                visible: root.label.length > 0
                Layout.maximumWidth: Math.max(0, root.width - 2 * root.metrics.padding - (slot.visible ? slot.width : 0))
                elide: Text.ElideRight
                text: root.label
                font.pixelSize: Appearance.font.pixelSize.small
                font.weight: root.look.weight
                color: root.foreground
                Behavior on color {
                    ColorAnimation {
                        duration: Tokens.motion.exit.duration
                        easing.type: Tokens.motion.exit.type
                        easing.bezierCurve: Tokens.motion.exit.bezierCurve
                    }
                }
            }
        }
    }

    StyledToolTip {
        extraVisibleCondition: root.tip.length > 0
        text: root.tip
    }
}
