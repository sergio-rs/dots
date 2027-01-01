import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

// A choice of one in a settings row. A fixed choice of two to four is a PopupButtonGroup across the row, the icon on the
// picked segment only (DESIGN.md, "Which button": on a monitor one row beats a radio list); more, or a list built from
// data (`wraps`), is end-4's row of SelectionGroupButtons that wraps onto more lines.
Item {
    id: root
    Layout.fillWidth: true
    property list<var> options: [
        {
            "displayName": "Option 1",
            "icon": "check",
            "value": 1
        },
        {
            "displayName": "Option 2",
            "icon": "close",
            "value": 2
        },
    ]
    property var currentValue: null
    property string keywords // Other words the search finds it by (modules/settings/options.js)
    property var swatches: null // Colour styles: each value's colours, or {} until they are known
    property string about: "" // What it chooses, said after each choice where another choice beside it has the same
    property bool wraps: false // A list built from data, which can grow: it keeps the wrapping row
    readonly property bool connected: !root.wraps && root.options.length >= 2 && root.options.length <= 4

    signal selected(var newValue)

    implicitWidth: root.connected ? group.implicitWidth : flow.implicitWidth
    implicitHeight: root.connected ? group.implicitHeight : flow.implicitHeight

    PopupButtonGroup {
        id: group
        visible: root.connected
        width: root.width
        options: root.connected ? Array.from(root.options).map((option, index) => ({
            key: String(index),
            label: option.displayName,
            icon: option.icon ?? "",
            said: StringUtils.spoken([option.said ?? option.displayName, root.about])
        })) : []
        current: String(Array.from(root.options).findIndex(option => option.value == root.currentValue))
        onPicked: key => root.selected(root.options[Number(key)].value)
    }

    Flow {
        id: flow
        visible: !root.connected
        width: root.width
        spacing: Tokens.space.connectedGap

        Repeater {
            model: root.connected ? [] : root.options
            delegate: SelectionGroupButton {
                id: paletteButton
                required property var modelData
                required property int index
                onYChanged: {
                    if (index === 0) {
                        paletteButton.leftmost = true
                    } else {
                        var prev = flow.children[index - 1]
                        var thisIsOnNewLine = prev && prev.y !== paletteButton.y
                        paletteButton.leftmost = thisIsOnNewLine
                        prev.rightmost = thisIsOnNewLine
                    }
                }
                leftmost: index === 0
                rightmost: index === root.options.length - 1
                buttonIcon: modelData.icon || ""
                swatch: root.swatches ? root.swatches[modelData.value] ?? [] : null
                buttonText: modelData.displayName
                Accessible.name: StringUtils.spoken([modelData.said ?? modelData.displayName, root.about]) // `said` where it shows only a glyph or a number
                toggled: root.currentValue == modelData.value
                onClicked: {
                    root.selected(modelData.value);
                }
            }
        }
    }
}
