pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

// What happened to something asked for, step by step, down one line: a mark, the step and when at its right, and under
// it what is known of it. `steps` are { title, detail, at (its words, or ""), open (what is still to come: a ring),
// tone ("", "warning" or "error") }.
ColumnLayout {
    id: root
    property var steps: []
    spacing: 0

    Repeater {
        model: ScriptModel {
            values: root.steps.map((step, i) => Object.assign({key: i}, step))
            objectProp: "key"
        }
        delegate: Item {
            id: step
            required property var modelData
            required property int index
            readonly property bool last: step.index === root.steps.length - 1
            readonly property color tone: ({warning: Tokens.color.warning, error: Tokens.color.error})[step.modelData.tone] ?? Tokens.color.primary
            objectName: "step"
            Layout.fillWidth: true
            implicitHeight: words.implicitHeight + (step.last ? 0 : Tokens.space.groupGap)
            Accessible.role: Accessible.StaticText
            Accessible.name: StringUtils.spoken([step.modelData.title, step.modelData.at, step.modelData.detail])

            Rectangle { // On to the next step, from under this mark to over that one
                visible: !step.last
                anchors.horizontalCenter: mark.horizontalCenter
                y: mark.y + mark.height
                width: Appearance.sizes.stepLineWidth
                height: step.height - mark.height
                color: Tokens.color.outlineVariant
            }
            Rectangle {
                id: mark
                x: Appearance.sizes.groupHeadingInset
                y: (title.implicitHeight - height) / 2
                width: Appearance.sizes.stepMarkSize
                height: width
                radius: Tokens.shape.full
                color: step.modelData.open ? "transparent" : step.tone
                border.width: step.modelData.open ? Appearance.sizes.stepLineWidth : 0
                border.color: step.tone
            }
            ColumnLayout {
                id: words
                anchors.left: mark.right
                anchors.leftMargin: Appearance.sizes.groupRowIconGap
                anchors.right: parent.right
                anchors.rightMargin: Appearance.sizes.groupHeadingInset
                spacing: 0
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Appearance.sizes.iconTextSpacing
                    StyledText {
                        id: title
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: step.modelData.title
                        font.pixelSize: Appearance.font.pixelSize.small
                        color: Tokens.color.onSurface
                    }
                    StyledText {
                        Layout.alignment: Qt.AlignTop
                        visible: text.length > 0
                        text: step.modelData.at
                        font.pixelSize: Appearance.font.pixelSize.smallie
                        color: Tokens.color.subtext
                    }
                }
                StyledText {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    wrapMode: Text.Wrap
                    text: step.modelData.detail
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                }
            }
        }
    }
}
