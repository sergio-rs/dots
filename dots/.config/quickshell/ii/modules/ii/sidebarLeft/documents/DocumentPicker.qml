pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.bar.homeserver
import QtQuick
import QtQuick.Layouts
import Quickshell

// The companies, types or tags there are in Paperless, to pick a document's from (DocumentForm): a search over them, then
// the list, those the document has first. A company or a type picked goes back to the form, and tags go on and off.
// Words no name is offer a new one last, made in Paperless by the save. Enter in the search picks the first match,
// but never makes one: it goes to that row. A match is by any part of the name, whatever its accents and capitals.
Item {
    id: root
    required property string name // "correspondent", "type" or "tags"
    required property var document
    required property real room // What the tab leaves it
    readonly property bool many: root.name === "tags"
    readonly property var words: DocumentDraft.words[root.name]
    readonly property var choices: { // With the document's own, off or not: a new one's save can be later than these names
        const names = DocumentDraft.choices.value?.[root.name] ?? [];
        const own = root.document ? [].concat(DocumentDraft.read(root.document)[root.name] ?? []) : [];
        return names.concat(own.filter(item => !names.some(other => DocumentDraft.same(other, item))));
    }
    readonly property var chosen: root.document ? [].concat(DocumentDraft.shown(root.document)[root.name] ?? []) : []
    property var first: [] // Those it had as this opened: they stay there as they are picked and unpicked
    readonly property string typed: search.text.trim()
    signal done()
    implicitHeight: root.room

    function folded(text) {
        return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    }
    function has(item) {
        return root.chosen.some(other => DocumentDraft.same(other, item));
    }
    // The rows: { key, kind ("choice", "none", "nothing" or "new"), item }
    readonly property var options: {
        const choice = item => ({key: `${item.id}-${item.name}`, kind: "choice", item: item});
        const rest = root.choices.filter(item => !root.first.some(other => DocumentDraft.same(other, item)));
        const all = root.first.concat(rest);
        if (!DocumentDraft.choices.has)
            return [];
        if (root.typed.length === 0)
            return (root.many ? [] : [{key: "none", kind: "none", item: null}]).concat(all.map(choice));
        const words = root.folded(root.typed);
        const found = all.map(item => ({item: item, at: root.folded(item.name).indexOf(words)})).filter(match => match.at >= 0);
        const starts = found.filter(match => match.at === 0), others = found.filter(match => match.at > 0);
        const shown = starts.concat(others).map(match => choice(match.item));
        if (all.some(item => item.name.toLowerCase() === root.typed.toLowerCase()))
            return shown;
        return shown.concat(shown.length === 0 ? [{key: "nothing", kind: "nothing", item: null}] : [])
            .concat([{key: "new", kind: "new", item: {id: 0, name: root.typed}}]);
    }
    function pick(option) {
        if (root.many) {
            DocumentDraft.toggle(root.document, option.item);
            if (option.kind === "new") { // It shows among the document's
                root.first = root.first.concat([option.item]);
                search.text = "";
                search.focusField();
            }
            return;
        }
        DocumentDraft.set(root.document, root.name, option.item);
        root.done();
    }
    function enter() {
        if (root.typed.length === 0)
            return;
        const match = root.options[0];
        if (match?.kind !== "choice")
            return KeyNav.arrow(root.Window.activeFocusItem, Qt.Key_Down);
        root.pick(match);
        if (root.many)
            search.text = "";
    }
    function clearWords() { // The words go before the page does
        const typed = search.text.length > 0;
        search.text = "";
        return typed;
    }
    Component.onCompleted: {
        root.first = root.chosen;
        Qt.callLater(search.focusField); // Once its page shows
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Tokens.space.groupGap

        MediaSearchField {
            id: search
            objectName: "pickerSearch"
            placeholderText: root.words.search
            onAccepted: root.enter()
        }
        PopupSection {
            visible: names.loading || names.empty || names.failed
            PopupStateRows {
                id: names
                objectName: "pickerState"
                source: DocumentDraft.choices
                count: root.choices.length + root.typed.length // Words with nothing there still offer a new one
                room: 6
                emptyIcon: root.words.icon
                emptyText: root.words.empty
                errorIcon: Documents.trouble(DocumentDraft.choices.errorKind, "").icon
                errorText: Documents.trouble(DocumentDraft.choices.errorKind, DocumentDraft.choices.error).text
            }
        }
        PopupButton {
            objectName: "pickerRetry"
            visible: names.failed
            symbol: "refresh"
            label: Translation.tr("Try again")
            onClicked: {
                search.focusField(); // It goes as they are asked for
                DocumentDraft.ask(true);
            }
        }
        PopupListView {
            id: list
            objectName: "pickerList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            animateAppearance: false
            model: ScriptModel {
                values: root.options
                objectProp: "key"
            }
            delegate: MediaPageRow {
                id: slot
                required property var modelData
                readonly property bool chosen: slot.modelData.kind === "none" ? root.chosen.length === 0 : slot.modelData.kind === "choice" && root.has(slot.modelData.item)
                twoLine: slot.modelData.kind === "new"
                sourceComponent: PopupRow {
                    objectName: "option-" + slot.modelData.key
                    icon: slot.modelData.kind === "new" ? "add" : slot.modelData.kind === "nothing" ? "search_off"
                        : root.many ? (slot.chosen ? "check_box" : "check_box_outline_blank") : slot.chosen ? "radio_button_checked" : "radio_button_unchecked"
                    label: slot.modelData.kind === "new" ? Translation.tr("Make “%1”").arg(slot.modelData.item.name)
                        : slot.modelData.kind === "nothing" ? Translation.tr("Nothing matches")
                        : slot.modelData.kind === "none" ? root.words.none : slot.modelData.item.name || Translation.tr("One you can't see")
                    subtitle: slot.modelData.kind === "new" ? root.words.made : ""
                    muted: slot.modelData.kind === "nothing"
                    selected: slot.chosen
                    picks: ["none", "choice"].includes(slot.modelData.kind)
                    tappable: slot.modelData.kind !== "nothing"
                    showChevron: false
                    onTapped: root.pick(slot.modelData)
                }
            }
        }
    }
}
