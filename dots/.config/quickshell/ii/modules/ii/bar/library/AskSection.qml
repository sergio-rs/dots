pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick

// What can be asked for, under what the library has for the same words (a card's or a tab's search) or under a Requests
// page's own field: ReadAsk and SeerrAsk give it the catalogue and a match's row. The catalogue is asked once the typing
// stops (`rest`) or at once on Enter (now), never at each letter nor for one or two. Other words drop its answer, and a
// surface that closes while it looks stops it. It shows under the library's rows and only once they are there, so what
// it finds moves nothing over it: one row says that it looks, and the matches take that row's place and grow down.
PopupSection {
    id: root
    required property string words // What is typed, trimmed
    property bool on: true // Its surface shows, and what it asks is set up
    property bool handedOn: false // The words went to another surface, whose section goes on with their answer
    property bool brief: false // Enter asks for one or two letters too: its field does nothing else
    property bool libraryPending: false // What the library has for the words isn't known yet, so neither is what it lacks
    property bool libraryFirst: false // Nor has it anything on show from before: its rows come first
    property bool libraryMore: false // More of its rows are to come over this one
    property bool libraryHas: false // It shows some for the words
    property int most: 0 // The matches shown before See all, which needs `pages`; all of them with 0
    property PopupPages pages: null

    // The catalogue
    required property string askedWords // The words it was last asked
    required property bool looking
    required property bool failed
    required property var look // Asks it for some words, "" to drop what it has
    property bool partial: false // A part of it didn't answer, and says so itself
    required property var matches // What it found that the library doesn't show already, each with a `key`
    required property Component matchRow
    property Component pageRow // The same row on See all's page

    readonly property int least: 3
    readonly property bool asked: root.on && root.words.length > 0 && root.askedWords === root.words
    readonly property bool shows: (rest.running || root.asked) && !root.libraryFirst && !root.libraryMore
    readonly property bool found: root.asked && !root.looking && !root.libraryPending
    property string sent: "" // The words whose answer is this section's to drop

    readonly property alias seeAll: more
    readonly property string pageTitle: root.label
    readonly property string pageNote: String(root.matches.length)
    readonly property var pageRows: root.matches
    readonly property string pageKey: "key"

    visible: root.shows
    label: Translation.tr("Ask for it")
    posterColumn: true

    function now() {
        if (root.on && root.words.length >= (root.brief ? 1 : root.least) && (!root.asked || root.failed))
            root.ask();
    }
    function hold() { // The field was emptied, and its words stay while what they found fades out
        rest.stop();
    }
    function ask() {
        rest.stop();
        root.sent = root.words;
        root.look(root.words);
    }
    function follow() {
        rest.stop();
        const empty = root.words.length === 0;
        if (!root.on || empty) {
            if (!root.handedOn && root.sent.length > 0 && root.askedWords === root.sent && (root.looking || empty))
                root.look("");
            if (root.handedOn || empty)
                root.sent = "";
            return;
        }
        if (root.askedWords === root.words) {
            root.sent = root.words;
            return;
        }
        if (root.askedWords.length > 0)
            root.look("");
        root.sent = "";
        if (root.words.length >= root.least)
            rest.restart();
    }
    onWordsChanged: root.follow()
    onOnChanged: root.follow()
    Component.onCompleted: root.follow()
    Component.onDestruction: if (root.sent.length > 0 && root.looking && root.askedWords === root.sent) root.look("")

    Timer { // The typing has stopped. A wait, not a motion: Reduce motion leaves it
        id: rest
        interval: 900
        onTriggered: root.ask()
    }

    PopupRow {
        objectName: "looking"
        visible: root.shows && !root.found
        busy: true
        label: Translation.tr("Searching…")
        muted: true
    }
    PopupRow {
        objectName: "nothingToAsk"
        visible: root.found && !root.failed && !root.partial && root.matches.length === 0
        icon: "search_off"
        label: root.libraryHas ? Translation.tr("Nothing else to ask for") : Translation.tr("Nothing called “%1”").arg(root.words)
        muted: true
    }
    Repeater {
        model: KeyedRows {
            rows: !root.found ? [] : root.most > 0 ? root.matches.slice(0, root.most) : root.matches
            objectProp: "key"
        }
        delegate: root.matchRow
    }
    PopupSeeAll {
        id: more
        objectName: "seeAllMatches"
        visible: root.found && root.most > 0 && root.matches.length > root.most
        pages: root.pages
        source: root
        count: root.matches.length
    }
}
