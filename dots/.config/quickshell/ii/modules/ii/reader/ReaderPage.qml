import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// The reader in the left sidebar's Read tab: the way back and the volume's name, the page, and where it is.
FocusScope {
    id: root
    signal back()
    Keys.onPressed: event => view.key(event)
    function turn(forward) { // The mouse's side buttons, anywhere over the panel
        view.forceActiveFocus();
        if (forward)
            Reader.next(view.two);
        else
            Reader.previous(view.two);
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Appearance.sizes.panelPageMargin
        spacing: Tokens.space.groupGap

        RowLayout {
            Layout.fillWidth: true
            PopupBackHeading {
                objectName: "readerHeading"
                Layout.fillWidth: true
                label: Reader.title
                note: Reader.chapter?.subtitle ?? ""
                onBack: root.back()
            }
            PopupButton {
                objectName: "readerWindow"
                variant: "icon"
                symbol: "open_in_full"
                tip: Translation.tr("Open in a window (F)")
                onClicked: Reader.popOut()
            }
        }
        ReaderPages {
            id: view
            objectName: "readerPages"
            focus: true
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: -Appearance.sizes.panelPageMargin // As wide as the tab: a page is read, not framed
            Layout.rightMargin: -Appearance.sizes.panelPageMargin
            onDismissed: root.back()
            onClosed: root.back()
        }
        ReaderProgress {
            Layout.fillWidth: true
        }
    }
}
