pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts

// The Read tab's Requests page, as Watch's: a field to ask for a book or a manga (ReadAsk), then what needs the user (what
// somebody asked for, and copies held for a yes), what is on its way, what wasn't found, what comes by itself (the series
// followed and the monthly lists, which unfold in place) and what arrived. A tap on one asked for opens its page
// (ReadingRequestPage), and on one that arrived the book's own.
RequestsFrame {
    id: root
    signal opened(var item)
    signal openedBook(var series)
    readonly property int first: 6 // Of a group of requests, so the groups after it stay near: the others unfold
    property var unfolded: ({}) // By a row's key
    function unfold(key) {
        root.unfolded = Object.assign({}, root.unfolded, {[key]: !root.unfolded[key]});
    }
    readonly property var answers: ReadRequests.answers
    placeholder: Translation.tr("Ask for a book or a manga")
    onGone: root.unfolded = {}

    // Each row { key, row (what draws it), ... }: a request, or a line of its own
    function requests(key, items) {
        const all = root.unfolded[key] || items.length <= root.first;
        return (all ? items : items.slice(0, root.first)).map(item => ({key: item.key, kind: "request", item}))
            .concat(all ? [] : [root.line(key, "", Translation.tr("See all %1").arg(items.length), "", {unfolds: true})]);
    }
    function line(key, icon, label, subtitle, more) {
        return Object.assign({key, kind: "line", icon, label, subtitle, unfolds: false, seriesId: null}, more ?? {});
    }
    function folded(line, rows) {
        return rows.length === 0 ? [] : [Object.assign(line, {unfolds: true})].concat(root.unfolded[line.key] ? rows : []);
    }
    readonly property var need: root.answers.need.concat(ReadRequests.asked.filter(item => item.state === "guest"))
    readonly property var way: ReadRequests.asked.filter(item => item.state === "asking").concat(root.answers.way)
    readonly property int unseen: Math.max(0, ReadRequests.coming - root.answers.way.length)
    readonly property int titles: root.answers.lists.reduce((sum, list) => sum + list.titles, 0)
    groups: [
        {key: "need", label: Translation.tr("Needs you"), note: String(ReadRequests.needed), rows: root.requests("need", root.need)},
        {key: "way", label: Translation.tr("On the way"), note: ReadRequestWords.count(Math.max(ReadRequests.coming, root.way.length)), rows: root.requests("way", root.way)
            .concat(root.unseen > 0 && (root.unfolded.way || root.way.length <= root.first) ? [root.line("unseen", "more_horiz", Translation.tr("%1 more after them").arg(ReadRequestWords.count(root.unseen)), "")] : [])},
        {key: "lost", label: Translation.tr("Not found"), note: String(root.answers.lost.length), rows: root.requests("lost", root.answers.lost)},
        {key: "themselves", label: Translation.tr("By themselves"), rows: [].concat(
            root.folded(root.line("followed", "auto_stories", Translation.tr("Series you follow"), root.answers.followed.length === 1 ? Translation.tr("1 series") : Translation.tr("%1 series").arg(root.answers.followed.length)),
                root.answers.followed.map(series => root.line("followed:" + series.key, "", series.title, series.last > 0 ? Translation.tr("Up to volume %1").arg(series.last) : Translation.tr("Each volume as it comes out")))),
            root.folded(root.line("lists", "calendar_month", Translation.tr("Monthly lists"), root.titles === 1 ? Translation.tr("1 title") : Translation.tr("%1 titles").arg(ReadRequestWords.count(root.titles))),
                root.answers.lists.map(list => root.line("list:" + list.key, "", list.title, list.titles === 1 ? Translation.tr("1 title") : Translation.tr("%1 titles").arg(ReadRequestWords.count(list.titles))))))},
        {key: "arrived", label: Translation.tr("Arrived"), note: String(root.answers.arrived.length), rows: root.answers.arrived.map(item => ({key: item.key, kind: "arrived", item}))}
    ]

    onShowingChanged: ReadRequests.watchers += root.showing ? 1 : -1
    Component.onDestruction: if (root.showing) ReadRequests.watchers -= 1

    over: Component {
        ColumnLayout {
            id: over
            readonly property bool bare: ReadRequests.load.status !== "error" && root.groups.every(group => group.rows.length === 0) // Loading, or with none
            visible: asking.shows || ReadRequests.doubtful || over.bare
            spacing: Appearance.sizes.panelBlockSpacing
            ReadAsk {
                id: asking
                objectName: "asking"
                words: root.words
                on: root.showing
                brief: true
                onOpened: series => root.openedBook(series)
                Connections {
                    target: root
                    function onAsked() {
                        asking.now();
                    }
                }
            }
            PopupSection {
                visible: ReadRequests.doubtful
                ReadRequestsProblem {}
            }
            PopupSection {
                visible: over.bare
                PopupStateRows {
                    source: ReadRequests.load
                    count: 0
                    room: 3
                    twoLine: !ReadRequests.load.has
                    emptyIcon: "book"
                    emptyText: Translation.tr("No requests")
                }
            }
        }
    }
    delegate: GroupedRow {
        id: entry
        twoLine: entry.item?.kind !== "line" || entry.item.subtitle.length > 0
        // One of each kind of row, told apart: as with `item`, one replaced by another kind still reads its own
        property var asked: null
        property var came: null
        property var told: root.line("", "", "", "")
        onItemChanged: {
            const {kind, item} = entry.item;
            if (kind === "request")
                entry.asked = item;
            else if (kind === "arrived")
                entry.came = item;
            else
                entry.told = entry.item;
            entry.row = ({request, arrived})[kind] ?? line;
        }

        Component {
            id: request
            ReadRequestRow {
                modelData: entry.asked
                onTapped: if (!ReadRequests.justPressed(modelData)) root.opened(modelData)
            }
        }
        Component {
            id: arrived
            ArrivedRow {
                modelData: entry.came
                onTapped: root.openedBook(modelData)
            }
        }
        Component {
            id: line
            PopupRow {
                objectName: "line"
                posterSlot: true // Its words in line with the other rows'
                icon: entry.told.icon
                label: entry.told.label
                subtitle: entry.told.subtitle
                tappable: entry.told.unfolds
                chevron: root.unfolded[entry.told.key] ? "expand_less" : "expand_more"
                onTapped: root.unfold(entry.told.key)
            }
        }
    }
}
