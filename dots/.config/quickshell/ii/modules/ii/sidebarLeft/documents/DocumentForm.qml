pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// A document's title, company, type and tags being edited (DocumentDraft), then Cancel and Save. Each of the last three is a
// row that opens the ones there are to pick from (DocumentPicker). Enter saves from the title. Back and Escape leave what was
// changed as it is, and Cancel drops it. Until the document's page is here it shows how that goes, and one this account
// may only read says so.
ColumnLayout {
    id: root
    required property var document // Documents.page's, null until it comes
    readonly property bool editable: root.document !== null && root.document.canChange !== false
    readonly property var fields: root.document ? DocumentDraft.shown(root.document) : DocumentDraft.read({})
    readonly property var draft: DocumentDraft.drafts[root.document?.id] ?? null
    signal pick(string name)
    signal saved()
    signal cancelled()
    spacing: Appearance.sizes.panelBlockSpacing

    function focusFirst() {
        if (root.editable && root.visible)
            title.forceActiveFocus();
    }
    function focusRow(name) { // Back from its picker
        KeyNav.focus([company, type, tags].find(row => row.name === name)?.plate, !KeyNav.shown);
    }
    function save() {
        if (DocumentDraft.ready(root.document))
            root.saved();
    }
    Component.onCompleted: Qt.callLater(root.focusFirst) // Once its page shows
    onEditableChanged: Qt.callLater(root.focusFirst)

    PopupSection {
        visible: root.document === null
        PopupStateRows {
            source: Documents.page
            count: 1
            room: 3
            twoLine: true
            errorIcon: Documents.trouble(Documents.page.errorKind, "").icon
            errorText: Documents.trouble(Documents.page.errorKind, Documents.page.error).text
        }
    }
    PopupButton {
        objectName: "documentFormRetry"
        visible: Documents.page.status === "error" && root.document === null
        symbol: "refresh"
        label: Translation.tr("Try again")
        onClicked: Documents.openPage(Documents.pageId)
    }
    PopupCallout {
        objectName: "documentReadOnly"
        visible: root.document !== null && !root.editable
        icon: "lock"
        text: Translation.tr("Your Paperless account can read this document, but not change it")
    }

    MaterialTextField {
        id: title
        objectName: "documentTitle"
        visible: root.editable
        Layout.fillWidth: true
        Layout.topMargin: Appearance.sizes.sectionSpacing // Its label rises onto its outline
        wrapMode: TextEdit.NoWrap
        placeholderText: Translation.tr("Title")
        onTextEdited: DocumentDraft.set(root.document, "title", title.text)
        onAccepted: root.save()
        Binding on text { // Not a plain binding, which typing breaks
            value: root.fields.title
        }
    }

    component Named: PopupRow { // What it is, and what is new: made in Paperless by the save
        id: named
        required property string name // "correspondent", "type" or "tags"
        readonly property var chosen: [].concat(root.fields[named.name] ?? [])
        readonly property var made: named.chosen.filter(item => item.id === 0).map(item => item.name)
        objectName: "documentField-" + named.name
        icon: DocumentDraft.words[named.name].icon
        label: named.chosen.map(item => item.name || Translation.tr("One you can't see")).join(", ") || DocumentDraft.words[named.name].none
        labelLines: 2
        muted: named.chosen.length === 0
        subtitle: named.made.length === 0 ? DocumentDraft.words[named.name].title
            : Translation.tr("%1 · new in Paperless: %2").arg(DocumentDraft.words[named.name].title).arg(named.made.join(", "))
        subtitleLines: 2
        tappable: true
        onTapped: root.pick(named.name)
    }
    PopupSection {
        objectName: "documentFields"
        visible: root.editable
        Named {
            id: company
            name: "correspondent"
        }
        Named {
            id: type
            name: "type"
        }
        Named {
            id: tags
            name: "tags"
        }
    }

    PopupCallout { // Why the last save wasn't taken, until something is changed
        objectName: "documentFailure"
        readonly property string said: root.fields.title.trim().length === 0 && root.draft !== null && "title" in root.draft ? Translation.tr("Write a title")
            : root.draft?.failure ?? ""
        visible: root.editable && said.length > 0
        icon: "error"
        error: true
        text: said
    }
    RowLayout {
        visible: root.editable
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        Item {
            Layout.fillWidth: true
        }
        PopupButton {
            objectName: "documentCancel"
            variant: "text"
            label: Translation.tr("Cancel")
            onClicked: root.cancelled()
        }
        PopupButton {
            objectName: "documentSaveEdit"
            variant: "filled"
            enabled: root.editable && DocumentDraft.ready(root.document)
            label: Translation.tr("Save")
            onClicked: root.save()
        }
    }
}
