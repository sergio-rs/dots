pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

ComboBox {
    id: root

    property string buttonIcon: ""
    property string keywords // Other words the search finds it by (modules/settings/options.js)
    property string label // What it chooses, for a screen reader: beside it, its title says so
    Accessible.name: StringUtils.spoken([root.label, root.displayText])
    property real buttonRadius: height / 2
    property color colBackground: Tokens.color.secondaryContainer
    property color colBackgroundHover: ColorUtils.mix(Tokens.color.onSecondaryContainer, colBackground, Tokens.state.hover)
    property color colBackgroundActive: ColorUtils.mix(Tokens.color.onSecondaryContainer, colBackground, Tokens.state.press)
    // M3's disabled control: onSurface at the disabled opacities over clear
    readonly property color colContent: root.enabled ? Tokens.color.onSecondaryContainer : Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContent)
    property bool forceHover: false // Shows the hover the pointer would bring (the gallery's)

    implicitHeight: 40
    Layout.fillWidth: true

    background: Rectangle {
        radius: root.buttonRadius
        color: !root.enabled ? Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContainer)
            : (root.down && !root.popup.visible) ? root.colBackgroundActive
            : (root.hovered || root.forceHover) ? root.colBackgroundHover : root.colBackground

        Behavior on color {
            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
        }

        MouseArea {
            anchors.fill: parent
            acceptedButtons: Qt.NoButton
            cursorShape: Qt.PointingHandCursor
        }
    }

    FocusRing {
        targetRadius: root.buttonRadius
    }

    indicator: MaterialSymbol {
        x: root.width - width - 16
        y: root.height / 2 - height / 2
        text: menu.asked ? "keyboard_arrow_up" : "keyboard_arrow_down"
        iconSize: Appearance.font.pixelSize.larger
        color: root.colContent
    }

    contentItem: Item {
        implicitWidth: buttonLayout.implicitWidth
        implicitHeight: buttonLayout.implicitHeight

        RowLayout {
            id: buttonLayout
            anchors.fill: parent
            spacing: Appearance.sizes.iconTextSpacing
            anchors.leftMargin: Appearance.sizes.menuFieldPadding
            anchors.rightMargin: Appearance.sizes.menuFieldPadding

            Loader {
                Layout.alignment: Qt.AlignVCenter
                active: root.buttonIcon.length > 0 || (root.currentIndex >= 0 && typeof root.model[root.currentIndex] === 'object' && root.model[root.currentIndex]?.icon)
                visible: active
                sourceComponent: MaterialSymbol {
                    text: {
                        if (root.currentIndex >= 0 && typeof root.model[root.currentIndex] === 'object' && root.model[root.currentIndex]?.icon) {
                            return root.model[root.currentIndex].icon;
                        }
                        return root.buttonIcon;
                    }
                    iconSize: Appearance.font.pixelSize.larger
                    color: root.colContent
                }
            }

            StyledText {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                color: root.colContent
                text: root.displayText
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
            }
        }
    }

    delegate: ItemDelegate {
        id: itemDelegate
        width: ListView.view ? ListView.view.width : root.width
        implicitHeight: 40

        required property var model
        Accessible.name: root.textAt(itemDelegate.index)
        required property int index
        property color color: {
            const opacity = itemDelegate.down ? Tokens.state.press : itemDelegate.hovered ? Tokens.state.hover : 0;
            if (root.currentIndex === itemDelegate.index)
                return ColorUtils.mix(Tokens.color.onSecondaryContainer, Tokens.color.secondaryContainer, opacity);
            return Tokens.stateLayer(Tokens.color.onSurface, opacity);
        }
        property color colText: (root.currentIndex === itemDelegate.index) ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface

        background: Rectangle {
            anchors.fill: parent
            radius: Tokens.shape.medium
            color: itemDelegate.color

            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }

            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.NoButton
                cursorShape: Qt.PointingHandCursor
            }
        }

        FocusRing { // On the entry the arrows are on, while the menu's control keeps the focus
            holder: root
            active: root.activeFocus && root.highlightedIndex === itemDelegate.index
            targetRadius: Tokens.shape.medium
            inside: true
        }

        contentItem: RowLayout {
            spacing: Appearance.sizes.iconTextSpacing
            anchors.leftMargin: Appearance.sizes.menuItemPadding
            anchors.rightMargin: Appearance.sizes.menuItemPadding

            Loader {
                Layout.alignment: Qt.AlignVCenter
                Layout.preferredHeight: Appearance.font.pixelSize.larger
                active: typeof itemDelegate.model === 'object' && itemDelegate.model?.icon?.length > 0
                visible: active

                sourceComponent: Item {
                    implicitWidth: icon.implicitWidth
                    implicitHeight: Appearance.font.pixelSize.larger

                    MaterialSymbol {
                        id: icon
                        anchors.centerIn: parent
                        text: itemDelegate.model?.icon ?? ""
                        iconSize: Appearance.font.pixelSize.larger
                        color: itemDelegate.colText
                    }
                }
            }

            StyledText {
                Layout.fillWidth: true
                Layout.preferredHeight: Appearance.font.pixelSize.larger
                color: itemDelegate.colText
                text: itemDelegate.model[root.textRole]
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
            }
        }
    }

    popup: Popup {
        id: menu
        // Open or closing as asked, which `visible` only says once the exit fade ends
        property bool asked: false
        property bool leaving: false // On its way out, so asked back it turns round from where it is
        onAboutToShow: asked = true
        onAboutToHide: {
            asked = false;
            leaving = true;
        }
        onOpened: leaving = false
        onClosed: leaving = false
        y: root.height + 4
        width: root.width
        height: Math.min(listView.contentHeight + topPadding + bottomPadding, 300)
        padding: Appearance.sizes.menuPadding

        // Grows out of its control from 95% as it fades in, and only fades out, quicker. Asked for again on its way
        // out, it turns round from where it is (DESIGN.md, Motion). Reduce motion drops the grow and keeps the fades.
        // Qt puts opacity and scale back to 1 once the exit ends, so a cold open says where they start.
        transformOrigin: Popup.Top
        enter: Transition {
            NumberAnimation {
                property: "opacity"
                from: menu.leaving ? menu.opacity : 0
                to: 1
                duration: Tokens.motion.standard.defaultEffects.duration
                easing.type: Tokens.motion.standard.defaultEffects.type
                easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
            }
            NumberAnimation {
                property: "scale"
                from: menu.leaving ? menu.scale : 0.95
                to: 1
                duration: Tokens.motion.enter.duration
                easing.type: Tokens.motion.enter.type
                easing.bezierCurve: Tokens.motion.enter.bezierCurve
            }
        }
        exit: Transition {
            NumberAnimation {
                property: "opacity"
                to: 0
                duration: Tokens.motion.exit.duration
                easing.type: Tokens.motion.exit.type
                easing.bezierCurve: Tokens.motion.exit.bezierCurve
            }
        }

        background: Item {
            StyledRectangularShadow {
                target: popupBackground
            }

            Rectangle {
                id: popupBackground
                anchors.fill: parent
                radius: Tokens.shape.large
                color: Tokens.color.surfaceContainerHigh
            }
        }

        contentItem: StyledListView {
            id: listView
            clip: true
            implicitHeight: contentHeight
            spacing: Tokens.space.connectedGap
            model: root.popup.visible ? root.delegateModel : null
            currentIndex: root.highlightedIndex
        }
    }
}
