import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts

// A project's colour dot and name
RowLayout {
    id: root
    required property int projectId
    property real pixelSize: Appearance.font.pixelSize.smaller
    readonly property string projectColor: Vikunja.projectColor(root.projectId)
    spacing: Appearance.sizes.iconTextSpacingCompact

    Rectangle {
        implicitWidth: Appearance.sizes.pingDotSize
        implicitHeight: Appearance.sizes.pingDotSize
        radius: Tokens.shape.full
        // A project without a colour of its own still gets one, the same every time
        color: root.projectColor.length > 0 ? root.projectColor
            : [Tokens.color.primary, Tokens.color.tertiary, Tokens.color.success, Tokens.color.pending][root.projectId % 4]
    }
    StyledText {
        Layout.fillWidth: true
        text: Vikunja.projectTitle(root.projectId)
        elide: Text.ElideRight
        font.pixelSize: root.pixelSize
        color: Tokens.color.subtext
    }
}
