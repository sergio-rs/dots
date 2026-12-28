import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// When a strip or a graph starts and ends, under its two ends
RowLayout {
    id: root
    property string start
    property string end
    Layout.fillWidth: true
    component End: StyledText {
        font.pixelSize: Appearance.font.pixelSize.smaller
        color: Tokens.color.subtext
    }
    End {
        Layout.fillWidth: true
        text: root.start
    }
    End {
        text: root.end
    }
}
