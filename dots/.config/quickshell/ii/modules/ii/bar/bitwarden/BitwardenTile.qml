import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// An item's mark: a login's first letter on a colour picked from its name, as the browser extension
// shows a site it has no icon for; the other types' own icon.
Rectangle {
    id: root
    property string name
    property string type: "login"
    property real size: 32
    readonly property string symbol: ({
            "note": "sticky_note_2",
            "card": "credit_card",
            "identity": "badge",
            "key": "key"
        })[root.type] ?? ""
    readonly property color tone: [Tokens.color.primary, Tokens.color.tertiary, Tokens.color.secondary,
        Tokens.color.success][(root.name.charCodeAt(0) || 0) % 4]
    implicitWidth: root.size
    implicitHeight: root.size
    radius: Tokens.shape.small
    color: Qt.alpha(root.symbol.length > 0 ? Tokens.color.onSurfaceVariant : root.tone, 0.18)
    StyledText {
        visible: root.symbol.length === 0
        anchors.centerIn: parent
        text: {
            const name = root.name.trim();
            if (!name.length)
                return "?";
            const first = name.charCodeAt(0);
            return name.slice(0, first >= 0xd800 && first <= 0xdbff ? 2 : 1).toUpperCase();
        }
        font.pixelSize: Math.max(Appearance.font.pixelSize.smallie, root.size * 0.45) // Never under the type scale's 13
        font.weight: Font.DemiBold
        color: root.tone
    }
    MaterialSymbol {
        id: symbol
        visible: root.symbol.length > 0
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height / 2 - symbol.inkMiddle
        text: root.symbol
        iconSize: root.size * 0.6
        color: Tokens.color.onSurfaceVariant
    }
}
