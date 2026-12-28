pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common

// The edits of Paperless's documents half made in the Docs tab (DocumentForm, DocumentPicker), and what there is to pick
// from. A draft holds only what was changed, over whatever the document says by now, so nothing else is written, and of
// the tags only those put on or taken off. It outlives everything but a save or Cancel, in memory only: its page left,
// the sidebar closed, and a no from Paperless, whose reason it keeps.
//
// Saved, it shows at once wherever the document is (Documents.show), and is taken back if Paperless refuses.
//
// A type, a company or a tag is { id, name } here: id 0 is a new one, made in Paperless by the save, and null is none.
Singleton {
    id: root

    // By document: { title, type, correspondent, add, remove, saving, failure, unsure }, the first three only once changed;
    // unsure: the answer to the save was lost, so it isn't known if Paperless has it
    property var drafts: ({})
    readonly property string url: Documents.url
    onUrlChanged: { // The documents' numbers, and the names', are another Paperless's
        root.drafts = {};
        root.choices.clear();
    }
    readonly property LoadState choices: LoadState {} // { type, correspondent, tags }: every one there is, in Paperless's order

    // What each kind of name is called where it is picked
    readonly property var words: ({
        correspondent: {icon: "apartment", title: Translation.tr("Company"), none: Translation.tr("No company"), search: Translation.tr("Search companies"),
            empty: Translation.tr("No companies in Paperless yet"), made: Translation.tr("A new company, made when you save")},
        type: {icon: "category", title: Translation.tr("Type"), none: Translation.tr("No type"), search: Translation.tr("Search types"),
            empty: Translation.tr("No types in Paperless yet"), made: Translation.tr("A new type, made when you save")},
        tags: {icon: "sell", title: Translation.tr("Tags"), none: Translation.tr("No tags"), search: Translation.tr("Search tags"),
            empty: Translation.tr("No tags in Paperless yet"), made: Translation.tr("A new tag, made when you save")}
    })

    function same(one, other) {
        return (one?.id ?? null) === (other?.id ?? null) && (one?.id !== 0 || one.name === other.name);
    }
    function read(doc) {
        return {title: doc.title ?? "", type: doc.typeId ? {id: doc.typeId, name: doc.type} : null,
            correspondent: doc.correspondentId ? {id: doc.correspondentId, name: doc.correspondent} : null,
            tags: (doc.tagIds ?? []).map((id, i) => ({id: id, name: doc.tags[i]}))};
    }
    // The document's four fields with its draft over them
    function shown(doc) {
        const fields = root.read(doc);
        const draft = root.drafts[doc.id];
        if (!draft)
            return fields;
        for (const name of ["title", "type", "correspondent"]) {
            if (name in draft)
                fields[name] = draft[name];
        }
        fields.tags = fields.tags.filter(tag => !draft.remove.some(gone => root.same(gone, tag)))
            .concat(draft.add.filter(tag => !fields.tags.some(on => root.same(on, tag))));
        return fields;
    }

    function hold(id, draft) { // One that changes nothing is none
        const drafts = Object.assign({}, root.drafts, {[id]: draft});
        if (!["title", "type", "correspondent"].some(name => name in draft) && draft.add.length + draft.remove.length === 0)
            delete drafts[id];
        root.drafts = drafts;
    }
    function draftOf(id) {
        return Object.assign({add: [], remove: [], saving: false}, root.drafts[id], {failure: "", unsure: false});
    }
    function set(doc, name, value) {
        const draft = Object.assign(root.draftOf(doc.id), {[name]: value});
        const was = root.read(doc)[name];
        if (name === "title" ? value === was : root.same(value, was))
            delete draft[name];
        root.hold(doc.id, draft);
    }
    function toggle(doc, tag) {
        const draft = root.draftOf(doc.id);
        const [was, now] = [root.read(doc).tags, root.shown(doc).tags].map(tags => tags.some(on => root.same(on, tag)));
        for (const name of ["add", "remove"])
            draft[name] = draft[name].filter(other => !root.same(other, tag));
        if (was === now)
            draft[now ? "remove" : "add"].push(tag);
        root.hold(doc.id, draft);
    }
    function cancel(id) {
        root.hold(id, {add: [], remove: []});
    }
    function ready(doc) {
        const draft = root.drafts[doc.id];
        return draft !== undefined && !draft.saving && (!("title" in draft) || draft.title.trim().length > 0);
    }

    // The four fields as a document's page has them
    readonly property list<string> written: ["title", "type", "typeId", "correspondent", "correspondentId", "tags", "tagIds", "inbox"]
    function picked(doc, names) {
        return names.reduce((values, name) => Object.assign(values, {[name]: doc[name]}), {});
    }
    function save(doc) {
        if (!root.ready(doc))
            return;
        const draft = root.drafts[doc.id], fields = root.shown(doc);
        const asked = item => item === null ? null : item.id || {name: item.name}; // As document-edit takes them
        const changes = {}, values = {};
        if ("title" in draft && draft.title.trim() !== doc.title)
            changes.title = values.title = draft.title.trim();
        for (const name of ["type", "correspondent"].filter(name => name in draft)) {
            changes[name] = asked(draft[name]);
            values[name] = draft[name]?.name ?? "";
            values[name + "Id"] = draft[name]?.id ?? null;
        }
        if (draft.add.length + draft.remove.length > 0) {
            changes.addTags = draft.add.map(asked);
            changes.removeTags = draft.remove.map(asked);
            values.tags = fields.tags.map(tag => tag.name);
            values.tagIds = fields.tags.map(tag => tag.id);
            values.inbox = values.tagIds.some(id => Documents.inboxTags.includes(id));
        }
        if (Object.keys(changes).length === 0) // A space typed after the title
            return root.cancel(doc.id);
        root.hold(doc.id, Object.assign({}, draft, {saving: true, failure: "", unsure: false}));
        Documents.show(doc, values, Infinity);
        const now = Object.assign({}, doc, values);
        const url = root.url;
        const ended = answer => {
            const unsure = answer.state === "unknown" || answer.silent === true;
            const why = answer.state === "ok" ? "" : unsure ? Translation.tr("Paperless's answer never came, so it isn't known if your changes were saved. Check the document there before you save them again.")
                : root.reason(answer);
            const tell = text => Quickshell.execDetached(["notify-send", "-a", "Shell", // With no title: any user of the computer can read it here
                unsure ? Translation.tr("A document may not be changed") : Translation.tr("A document isn't changed"), text]);
            if (url !== root.url) { // Another Paperless by now
                if (answer.state !== "ok")
                    tell(why);
                return;
            }
            if (answer.state === "ok") {
                const written = answer.document ? root.picked(answer.document, root.written) : values;
                Documents.show(now, written, Fixture.active ? Number.MAX_VALUE : Documents.next()); // The demo's documents never change by themselves
                root.cancel(doc.id);
                if (!answer.document && Documents.pageId === doc.id) // Written, but not read back
                    Documents.openPage(doc.id);
                if ([draft.type, draft.correspondent, ...draft.add].some(item => item?.id === 0))
                    root.ask(true);
            } else {
                Documents.show(now, root.picked(doc, Object.keys(values)), -1);
                root.hold(doc.id, Object.assign({}, draft, {saving: false, failure: why, unsure: unsure}));
                if (Documents.pageId !== doc.id) // Else its page says so
                    tell(Translation.tr("%1 What you wrote is still in its Edit page.").arg(why));
            }
            Documents.refreshAfterWrite();
        };
        if (Fixture.active)
            Qt.callLater(ended, Fixture.documentEdit(doc, values));
        else
            Library.run(["document-edit", Documents.url, String(doc.id)], ended, null, () => {}, JSON.stringify(changes));
    }
    // Why Paperless didn't take it, whole sentences
    function reason({state, error, field}) {
        if (state === "refused") {
            const name = ({title: Translation.tr("Title"), document_type: Translation.tr("Type"), correspondent: Translation.tr("Company"), tags: Translation.tr("Tags")})[field];
            return name ? `${name}: ${Translation.said(error)}` : Translation.said(error);
        }
        return state === "forbidden" ? Translation.tr("Your Paperless account can't change this document.")
            : state === "gone" ? Translation.tr("This document is no longer in Paperless.") : Documents.trouble(state, Translation.said(error)).text;
    }

    // What there is to pick from, asked for as the form opens
    function ask(again) {
        if (Fixture.active)
            return root.choices.succeed(Fixture.documentChoices());
        if (!again && root.choices.has && !root.choices.stale && Date.now() - root.choices.updatedAt <= Documents.staleAfter)
            return;
        root.choices.begin();
        if (chooser.running) // Its answer is the one, or it is asked again as it ends
            return;
        chooser.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "document-choices", root.url];
        chooser.running = true;
    }
    Process {
        id: chooser
        stdout: StdioCollector {
            onStreamFinished: {
                if (!Documents.current(chooser))
                    return;
                const answer = Documents.answerOf(text);
                if (answer.state === "ok")
                    root.choices.succeed({type: answer.type, correspondent: answer.correspondent, tags: answer.tags});
                else
                    root.choices.fail(answer.state, answer.error);
            }
        }
        onExited: {
            if (Documents.current(chooser))
                root.choices.ended();
            else if (root.choices.status === "loading") // Another Paperless's: this one's are still to be asked for
                Qt.callLater(root.ask, true);
        }
    }
}
