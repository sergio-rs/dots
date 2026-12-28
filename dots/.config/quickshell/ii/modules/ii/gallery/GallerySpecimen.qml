import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// One shared component on the gallery: `name` is its file's (tests/test_gallery_qml.py checks that the specimen builds
// it), `note` what it is for, and its children its variants and states, each a GalleryState.
ColumnLayout {
    id: root
    required property string name
    property string note
    default property alias states: flow.data
    Layout.fillWidth: true
    spacing: Appearance.sizes.sectionSpacing
    StyledText {
        text: root.name
        font.pixelSize: Appearance.font.pixelSize.small
        font.weight: Font.Medium
        color: Tokens.color.onSurface
    }
    StyledText {
        visible: root.note.length > 0
        Layout.fillWidth: true
        text: root.note
        wrapMode: Text.Wrap
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.subtext
    }
    Flow {
        id: flow
        Layout.fillWidth: true
        Layout.topMargin: Appearance.sizes.sectionSpacing
        spacing: Appearance.sizes.popupMargin
    }
}
