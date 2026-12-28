import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

ListView {
    id: root
    required property var directory
    property var breadcrumbDirectory: ""
    Component.onCompleted: breadcrumbDirectory = directory;
    // Going up keeps the deeper folders on the trail, but only those inside the new one ("/a/Pictures2" isn't
    // inside "/a/Pictures")
    onDirectoryChanged: {
        const folder = directory.replace(/\/+$/, "");
        if (breadcrumbDirectory === folder || breadcrumbDirectory.startsWith(folder + "/")) return;
        breadcrumbDirectory = directory
    }

    signal navigateToDirectory(string path)

    // The root, then each folder: a path's empty parts (the root's own "/", a trailing slash) are no folder
    function folders(path) {
        return [""].concat(path.split("/").filter(part => part.length > 0));
    }

    orientation: ListView.Horizontal
    clip: true
    layer.enabled: true // Fades toward a side with more of the trail past it, as StyledListView does
    layer.effect: EdgeFade {
        target: root
        vertical: false
    }
    spacing: Tokens.space.connectedGap

    model: root.folders(root.breadcrumbDirectory)
    delegate: SelectionGroupButton {
        id: folderButton
        required property var modelData
        required property int index
        buttonText: index === 0 ? "/" : modelData
        toggled: index === root.folders(root.directory).length - 1
        leftmost: index === 0
        rightmost: index === root.count - 1

        onClicked: {
            root.navigateToDirectory("/" + root.folders(root.breadcrumbDirectory).slice(1, index + 1).join("/"))
        }
    }
}
