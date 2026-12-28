import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// What can be done with a photo in place, in the card's viewer and its full screen: Favourite (Immich's one write),
// Copy (its preview to the clipboard) and Save (its original into Pictures), then Immich's web client for the rest. A
// video has only the way to Immich here, and Play on its picture (PhotoPicture), and a file on this computer only Copy.
RowLayout {
    id: root
    required property var photo
    property var leave: go => go() // The way out, for Immich's web client
    property bool spread: true // Immich at the far end (the card's row), or beside the rest (a bar of its own)
    readonly property bool video: root.photo?.video === true
    readonly property bool file: root.photo?.file === true
    spacing: Appearance.sizes.detailButtonGap

    PopupButton {
        objectName: "favouritePhoto"
        visible: !root.video && !root.file
        enabled: root.photo !== null
        symbol: "favorite"
        symbolFilled: root.photo?.favorite === true
        toggled: root.photo?.favorite === true
        label: Translation.tr("Favourite")
        onClicked: Immich.favourite(root.photo.id, root.photo.favorite !== true)
    }
    PopupButton {
        objectName: "copyPhoto"
        visible: !root.video
        enabled: root.photo !== null && Immich.copying.length === 0
        symbol: "content_copy"
        label: Translation.tr("Copy")
        onClicked: Immich.copy(root.photo.id)
    }
    PopupButton {
        objectName: "savePhoto"
        visible: !root.video && !root.file
        readonly property bool done: Immich.saved.includes(root.photo?.id ?? "")
        enabled: root.photo !== null && Immich.saving.length === 0 && !done
        symbol: done ? "check" : "download"
        label: done ? Translation.tr("Saved") : Immich.saving === root.photo?.id ? Translation.tr("Saving…") : Translation.tr("Save")
        onClicked: Immich.save(root.photo.id)
    }
    Item {
        visible: root.spread
        Layout.fillWidth: true
    }
    PopupButton {
        objectName: "openInImmich"
        visible: !root.file
        variant: "text"
        symbol: "open_in_new"
        label: Translation.tr("Immich")
        onClicked: root.leave(() => Library.openUrl(root.photo?.url ?? ""))
    }
}
