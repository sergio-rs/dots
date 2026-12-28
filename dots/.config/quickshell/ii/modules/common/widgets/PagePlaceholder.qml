import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

Item {
    id: root

    property bool shown: true
    property alias icon: shapeWidget.text
    property alias title: widgetNameText.text
    property alias description: widgetDescriptionText.text
    property alias shape: shapeWidget.shape
    property alias descriptionHorizontalAlignment: widgetDescriptionText.horizontalAlignment
    // What can be done about it (a button), under the words; none by default.
    property Component action: null
    // Shown and gone at once: for one that typing or the arrows bring and take, many times a minute
    property bool instant: false

    // A fade in place, out quicker than in
    opacity: shown ? 1 : 0
    visible: opacity > 0
    anchors.fill: parent

    Behavior on opacity {
        id: fade
        enabled: !root.instant
        NumberAnimation { // By where it's going, as `shown`'s other bindings may not have run yet
            duration: fade.targetValue > 0 ? Tokens.motion.standard.defaultEffects.duration : Tokens.motion.exit.duration
            easing.type: Tokens.motion.standard.defaultEffects.type
            easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve // exit's too: both effects springs
        }
    }

    ColumnLayout {
        anchors.centerIn: parent
        spacing: Appearance.sizes.placeholderSpacing

        MaterialShapeWrappedMaterialSymbol {
            id: shapeWidget
            Layout.alignment: Qt.AlignHCenter
            padding: Appearance.sizes.placeholderIconPadding
            iconSize: 56
        }
        StyledText {
            id: widgetNameText
            visible: title !== ""
            Layout.alignment: Qt.AlignHCenter
            axes: Appearance.font.variableAxes.title
            font {
                family: Appearance.font.family.title
                pixelSize: Appearance.font.pixelSize.larger
            }
            color: Tokens.color.subtext
            horizontalAlignment: Text.AlignHCenter
        }
        StyledText {
            id: widgetDescriptionText
            visible: description !== ""
            Layout.fillWidth: true
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.subtext
            horizontalAlignment: Text.AlignLeft
            wrapMode: Text.Wrap
        }
        Loader {
            active: root.action !== null
            visible: active
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: Appearance.sizes.placeholderActionGap
            sourceComponent: root.action
        }
    }
}
