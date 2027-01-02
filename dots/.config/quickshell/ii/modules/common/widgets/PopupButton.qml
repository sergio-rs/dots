import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// A bar popup's or a sidebar page's button, drawn from ButtonVariants: `variant` (filled, tonal, the default, outlined,
// text, icon, destructive) × `size` (xsmall, the default without a label, or small). In a Compact popup a labelled
// button is a text link; in a Glance one the filled button fills its row. The icon variant is the icon button of a row,
// a header or a sidebar page, its glyph a size up and on its ink's middle, in `tint` (filled while `symbolFilled`),
// with what it does as its `tip` (given a label too, it is a quiet button of both); one that opens a menu of choices (`menu`) has M3's dropdown arrow after its label, as
// PopupChip's; `toggled` (a mode that's on: shuffle, repeat) lays the selected fill over it; its
// `toolbar` size is a floating toolbar's (Toolbar), as tall as the toolbar leaves it. On a card tinted from cover art
// (the player), `scheme` is that card's AdaptedMaterialScheme: the glyph, hover, press and selected fill take its
// colours, as end-4's player buttons do, instead of the shell's.
RippleButton {
    id: root
    property string symbol
    property string image // An app's own icon (its theme name) in the glyph's place
    property string label
    property string variant: "tonal"
    property string size: root.iconOnly ? "xsmall" : "small"
    property real unit: 1 // How much larger than its size it's drawn, for a surface read from further away (the lock)
    property bool menu: false
    property bool symbolFilled: false
    property bool instantFill: false // A change of fill takes its colour at once: one the keys made (DESIGN.md, "Motion")
    property bool square: false // M3's square icon button, at its size's squareShape (round when the size has none)
    property QtObject scheme: null
    property string tip
    property Item holder: null // The row or heading it is in, which says which one: "Open, Electricity bill"
    Component.onCompleted: { // Once, not bound: a binding would look again at each change of a parent on the way up
        let node = root.parent;
        while (node && node.spokenAs === undefined)
            node = node.parent;
        root.holder = node;
    }
    about: root.holder?.spokenAs ?? ""
    Accessible.name: StringUtils.about(root.label || root.tip, root.about)
    property bool busy: false // On its way: the loading indicator in the glyph's place, or in the label's with no glyph
    opacity: root.enabled || root.busy ? 1 : 0.4 // Off while it's on its way, it still shows that it is
    property bool opens: true // In a Compact popup a labelled one is a link, its "›" saying it opens something; an action in place has none
    // A new glyph slides out and back in (StyledText's animateChange), as a toolbar's buttons always have
    property bool animateSymbolChange: root.size === "toolbar"
    readonly property int popupStyle: PopupStyle.of(root)
    readonly property bool compact: root.popupStyle === PopupStyle.compact
    readonly property bool glance: root.popupStyle === PopupStyle.glance
    readonly property bool iconOnly: root.label.length === 0
    readonly property string shownVariant: root.compact && !root.iconOnly && root.variant !== "icon" ? "text" : root.variant
    readonly property var look: ButtonVariants.tinted(ButtonVariants.variants[root.shownVariant], root.scheme)
    readonly property var selectedLook: ButtonVariants.tintedSelected(root.scheme) // While toggled
    readonly property var metrics: ButtonVariants.scaled(ButtonVariants.sizes[root.size], root.unit)
    property color tint: root.look.content
    // A toggle eases the content as the fill eases; turning disabled, often from typing (a field left empty),
    // takes its colour at once, as the 0.4 opacity does (DESIGN.md, "Motion")
    property color easedForeground: root.toggled ? root.selectedLook.content : root.tint
    Behavior on easedForeground { animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this) }
    readonly property color foreground: !root.enabled && root.shownVariant === "icon" ? Tokens.color.subtext : root.easedForeground
    Layout.fillWidth: root.glance && root.variant === "filled"
    Layout.fillHeight: root.metrics.fillsHeight === true
    // A toolbar's sizes from its glyph, as end-4's did, and takes the rest of its row's height
    implicitHeight: root.metrics.fillsHeight ? root.implicitContentHeight + root.topPadding + root.bottomPadding : root.metrics.height
    implicitWidth: !root.iconOnly ? row.implicitWidth + 2 * root.metrics.padding
        : root.metrics.fillsHeight ? root.height : root.implicitHeight
    buttonRadius: root.square && root.metrics.squareShape !== undefined ? root.metrics.squareShape : Tokens.shape.full // One shape for every control: the search, the chips, the tabs
    // Material 3 Expressive's press: the round button squares off to its pressed corner while held. From half its
    // height, not shape.full's 9999, so the change shows over the whole press.
    buttonRadiusPressed: root.metrics.pressedShape
    readonly property real restShape: Math.min(root.buttonRadius, root.height / 2)
    property real held: root.down ? 1 : 0 // Eased, so only the press moves the shape, never a change of height
    Behavior on held {
        id: heldMotion
        NumberAnimation {
            duration: heldMotion.targetValue > 0 ? Tokens.motion.press.duration : Tokens.motion.release.duration // Lets go quicker than it comes; the target, as down's other bindings may not have run yet
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    readonly property real shape: root.restShape + (Math.min(root.buttonRadiusPressed, root.restShape) - root.restShape) * root.held
    buttonEffectiveRadius: root.shape // The focus ring's too
    // The pills' fill (PillState), not RippleButton's: one colour for hover, press and selected that eases over the
    // rest fill, so a popup's button answers the pointer as the bar's pills do.
    background: ButtonFill { // Eased, so a button that turns from one variant to another (Start to Pause) fades over
        radius: root.shape
        goal: root.look.container
        cut: root.instantFill
        PillState {
            pill: root
            width: parent.width
            height: parent.height
            radius: root.shape
            panelOpen: root.toggled
            colHover: root.look.hover
            colPressed: root.look.press
            colOpen: root.selectedLook.container
            colOpenHover: root.selectedLook.hover
            colOpenPressed: root.selectedLook.press
        }
        Rectangle { // Over the pills' fill, which would cover it
            anchors.fill: parent
            visible: root.look.outline !== "transparent"
            radius: root.shape
            color: "transparent"
            border.width: 1 // M3's OutlinedOutlineWidth
            border.color: root.look.outline
        }
    }

    contentItem: Item {
        implicitWidth: row.implicitWidth
        implicitHeight: row.implicitHeight

        RowLayout {
            id: row
            // Held narrower than its label (a long action in a narrow card), the label is cut short; an icon alone keeps its size
            width: root.iconOnly ? implicitWidth : Math.max(0, Math.min(Math.ceil(implicitWidth), root.width - 2 * root.metrics.padding))
            height: implicitHeight
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: title.truncated ? 0 : width / 2 - inkCenter.x // Cut short, it fills the button
            anchors.verticalCenterOffset: height / 2 - inkCenter.y
            spacing: root.metrics.gap

            readonly property point inkCenter: {
                if (root.iconOnly)
                    return Qt.point(width / 2, glyph.visible ? glyph.inkMiddle : height / 2); // An icon button of any variant sits on its glyph's ink
                const t = labelMetrics.tightBoundingRect;
                const l = (glyph.visible ? glyph.implicitWidth + spacing : 0) + t.x;
                const r = l + t.width + (arrow.visible ? spacing + arrow.implicitWidth : 0);
                // Up and down, a capital's ink rather than the label's own, so labels with and without descenders share
                // a baseline side by side (Reply beside Mark as read)
                const c = capMetrics.tightBoundingRect;
                const top = (height - title.implicitHeight) / 2 + title.baselineOffset + c.y;
                const bottom = top + c.height;
                if (!glyph.visible)
                    return Qt.point((l + r) / 2, (top + bottom) / 2);
                const g = glyphMetrics.tightBoundingRect;
                const gx = g.x;
                const gy = (height - glyph.implicitHeight) / 2 + glyph.baselineOffset + g.y;
                return Qt.point(
                    (Math.min(l, gx) + Math.max(r, gx + g.width)) / 2,
                    (Math.min(top, gy) + Math.max(bottom, gy + g.height)) / 2);
            }

            MaterialSymbol {
                id: glyph
                visible: root.symbol.length > 0 && (!root.compact || root.iconOnly)
                text: root.symbol
                iconSize: root.iconOnly || root.shownVariant === "icon" ? root.metrics.iconButtonIconSize : root.metrics.iconSize // An icon button's glyph, whatever its fill (M3's filled and tonal icon buttons too)
                fill: root.symbolFilled ? 1 : 0
                animateChange: root.animateSymbolChange
                color: root.busy ? "transparent" : root.foreground
            }
            IconImage {
                visible: root.image.length > 0
                source: root.image.length > 0 ? Quickshell.iconPath(root.image, "image-missing") : ""
                implicitSize: root.metrics.iconButtonIconSize
            }
            StyledText {
                id: title
                visible: !root.iconOnly
                Layout.fillWidth: true
                Layout.maximumWidth: Math.ceil(implicitWidth) // Whole pixels, as the layout gives them: a fraction less would cut it
                elide: Text.ElideRight
                text: root.compact && root.opens ? root.label + "  ›" : root.label
                font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
                font.weight: root.look.weight
                color: root.busy && !glyph.visible ? "transparent" : root.foreground
            }
            MaterialSymbol {
                id: arrow
                objectName: "menuArrow"
                visible: root.menu
                text: "arrow_drop_down"
                iconSize: root.metrics.iconSize
                color: root.foreground
            }
        }

        Loader {
            parent: glyph.visible ? glyph : title
            anchors.centerIn: parent
            active: root.busy
            sourceComponent: LoadingIndicator {
                implicitSize: Math.round(glyph.iconSize * 48 / 38) // The glyph's size: the shape fills 38/48 of its box
                color: root.foreground
            }
        }

        TextMetrics { id: glyphMetrics; font: glyph.font; text: glyph.text }
        TextMetrics { id: labelMetrics; font: title.font; text: title.text }
        TextMetrics { id: capMetrics; font: title.font; text: "H" }
    }

    StyledToolTip {
        extraVisibleCondition: root.tip.length > 0
        text: root.tip
    }
}
