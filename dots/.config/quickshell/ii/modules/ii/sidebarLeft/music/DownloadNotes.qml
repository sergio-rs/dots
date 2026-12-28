pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// Over the playlists: how far a playlist's download is, with Stop, then how it ended and a way to open its folder.
ColumnLayout {
    id: root
    spacing: 0
    Layout.fillHeight: false // With no note, it would share the page's
    readonly property var pulled: Music.pulled
    readonly property string pulledText: {
        const pulled = root.pulled;
        if (!pulled)
            return "";
        const failed = pulled.failed.length === 0 ? "" : pulled.failed.length === 1 ? Translation.tr("“%1” could not be copied (%2).").arg(pulled.failed[0].name).arg(Translation.said(pulled.failed[0].error))
            : Translation.tr("%1 files could not be copied, the first “%2” (%3).").arg(pulled.failed.length).arg(pulled.failed[0].name).arg(Translation.said(pulled.failed[0].error));
        const counts = [pulled.added === 1 ? Translation.tr("1 downloaded") : pulled.added > 1 ? Translation.tr("%1 downloaded").arg(pulled.added) : "",
            pulled.removed === 1 ? Translation.tr("1 removed") : pulled.removed > 1 ? Translation.tr("%1 removed").arg(pulled.removed) : ""]
            .filter(part => !!part).join(", ");
        const where = Music.shortFolder(pulled.folder ?? "");
        const did = counts.length > 0 ? Translation.tr("Done: %1.").arg(counts) : ""; // A sentence of its own, so what failed doesn't read as removed
        if (pulled.state === "no_folder")
            return Translation.tr("Nothing downloaded: %1. If it is on a drive, connect it, or pick another folder with “Download to…”.").arg(Translation.said(pulled.error));
        if (pulled.state !== "ok")
            return [Translation.tr("The download of %1 stopped: %2.").arg(pulled.name).arg(Translation.said(pulled.error)), did, failed].filter(part => !!part).join(" ");
        if (pulled.stopped)
            return [Translation.tr("Stopped downloading %1.").arg(pulled.name), did, Translation.tr("Download it again to finish.")].filter(part => !!part).join(" ");
        if (failed.length > 0)
            return [Translation.tr("%1 is only partly in %2.").arg(pulled.name).arg(where), did, failed].filter(part => !!part).join(" ");
        return counts.length > 0 ? Translation.tr("%1 is in %2: %3.").arg(pulled.name).arg(where).arg(counts) : Translation.tr("%1 was already up to date in %2.").arg(pulled.name).arg(where);
    }

    ArrivingNote {
        id: download
        gap: Appearance.sizes.panelBlockSpacing
        note: Music.pulling
        PopupRow {
            objectName: "download"
            segmented: true
            first: true
            last: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            icon: "download"
            label: Translation.tr("Downloading %1").arg(download.held.name ?? "")
            subtitle: (download.held.index ?? 0) === 0 ? Translation.tr("Looking at what %1 has…").arg(Music.shortFolder(Music.downloadFolder))
                : Translation.tr("%1 of %2").arg(download.held.index).arg(download.held.total) + " · " + download.held.file
            progress: (download.held.total ?? 0) > 0 ? Math.max(0, download.held.index - 1) / download.held.total : 0
            trailing: PopupButton {
                objectName: "stopDownload"
                label: Translation.tr("Stop")
                onClicked: Music.stopDownload()
            }
        }
    }
    ArrivingNote {
        id: result
        gap: Appearance.sizes.panelBlockSpacing
        // A folder that isn't there (a drive not connected) is no failure; a file or the server failing is
        note: root.pulled === null || Music.pulling !== null ? null : {
            icon: root.pulled.state === "no_folder" ? "folder_off" : root.pulled.stopped ? "cancel" : "download_done",
            error: root.pulled.state !== "no_folder" && (root.pulled.state !== "ok" || root.pulled.failed.length > 0),
            text: root.pulledText,
            folder: root.pulled.folder ?? ""
        }
        PopupCallout {
            objectName: "downloadResult"
            icon: result.held.icon ?? ""
            error: result.held.error === true
            text: result.held.text ?? ""
            PopupButton {
                objectName: "openFolder"
                visible: (result.held.folder ?? "").length > 0
                label: Translation.tr("Open folder")
                onClicked: Music.openFolder(result.held.folder)
            }
            PopupButton {
                variant: "icon"
                symbol: "close"
                tint: Tokens.color.onSurfaceVariant
                tip: Translation.tr("Dismiss")
                onClicked: Music.pulled = null
            }
        }
    }
}
