pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.modules.ii.bar.music
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The Music tab's Requests page, as Read's and Watch's: a field for a playlist's link, or words for Soulbeet (MusicAsk), then
// what needs a look (songs that arrived wrong or couldn't be filed, links refused), the links that wait, the playlists followed,
// each with what it still lacks under it, those that fill themselves (Navidrome's), and the better copies looked for: on
// their way, the last ones swapped, and the many nobody shares behind one row. A tap on a playlist opens the tab's own page of it.
RequestsFrame {
    id: root
    signal openedPlaylist(string id)
    readonly property int first: 6 // Of a group, so the groups after it stay near: the others unfold
    property var unfolded: ({}) // By a row's key
    function unfold(key) {
        root.unfolded = Object.assign({}, root.unfolded, {[key]: !root.unfolded[key]});
    }
    readonly property var answers: MusicRequests.answers
    readonly property bool settled: MusicRequests.load.has || MusicRequests.load.status === "error"
    readonly property bool soulbeet: ForkConfig.options.library.soulbeetUrl.length > 0
    placeholder: root.soulbeet ? Translation.tr("A playlist's link, or words for Soulbeet") : Translation.tr("A playlist's link")
    onAsked: root.ask?.go()
    onGone: root.unfolded = {}
    property MusicAsk ask: null // While the page is made

    // Each row { key, kind (what draws it), item }; a line of the page's own is its item too
    function row(kind, key, item) {
        return {key, kind, item};
    }
    function line(key, icon, label, more) {
        return root.row("line", key, Object.assign({key, icon, label, subtitle: "", value: "", at: 0}, more ?? {}));
    }
    function some(key, rows) {
        return root.unfolded[key] || rows.length <= root.first ? rows
            : rows.slice(0, root.first).concat([root.line(key, "more_horiz", Translation.tr("See all %1").arg(rows.length))]);
    }
    function folded(key, icon, label, songs) {
        return songs.length === 0 ? [] : [root.line(key, icon, label, {value: String(songs.length), at: Math.max(...songs.map(song => song.searched))})]
            .concat(root.unfolded[key] ? songs.map(song => root.row("song", song.key, song)) : []);
    }
    readonly property var needRows: MusicRequests.looked.map(song => root.row("song", song.key, song)).concat(MusicRequests.refused.map(one => root.row("link", one.key, one)))
    readonly property var linkRows: [].concat(
        MusicRequests.handed.filter(press => press.state !== "failed" && !root.answers.waiting.some(one => one.url === press.url))
            .map(press => root.row("link", "link:" + press.url, {state: press.state, url: press.url, at: 0, why: "", kind: ""})),
        root.answers.waiting.map(one => root.row("link", "link:" + one.key, {state: "waiting", url: one.url, at: one.at, why: "", kind: ""})))
    readonly property var followedRows: {
        const all = root.unfolded.followed || MusicRequests.followed.length <= root.first;
        const shown = all ? MusicRequests.followed : MusicRequests.followed.slice(0, root.first);
        return [].concat(...shown.map(item => {
            const key = "lacking:" + item.key;
            const track = (state, song) => root.row("track", `${state}:${item.key}:${song.key}`, {state, item: song});
            return [root.row("playlist", "followed:" + item.key, item)].concat(item.coming.length + item.missing.length === 0 ? []
                : [root.line(key, item.coming.length > 0 ? "hourglass_empty" : "music_off", MusicRequestWords.lacking(item))],
                root.unfolded[key] ? item.coming.map(song => track("coming", song)).concat(item.missing.map(song => track("missing", song))) : []);
        })).concat(all ? [] : [root.line("followed", "more_horiz", Translation.tr("See all %1").arg(MusicRequests.followed.length))]);
    }
    readonly property var smart: root.settled ? Music.playlists.filter(playlist => playlist.smart) : []
    readonly property var betterRows: {
        const songs = MusicRequests.way.concat(MusicRequests.looked.length > 0 ? [] : MusicRequests.look); // Those all pressed on: they wait their turn
        return root.some("better", songs.map(song => root.row("song", song.key, song)).concat((root.answers.swapped ?? []).map(song => root.row("track", "swapped:" + song.key, {state: "swapped", item: song}))))
            .concat(root.folded("none", "search_off", Translation.tr("Nobody shares them yet"), MusicRequests.none),
                root.folded("unsearched", "schedule", Translation.tr("Not looked for yet"), MusicRequests.unsearched));
    }
    groups: [
        {key: "need", label: Translation.tr("Needs a look"), note: String(MusicRequests.needed), rows: root.some("need", root.needRows)},
        {key: "links", label: Translation.tr("Links handed over"), note: String(root.linkRows.length), rows: root.some("links", root.linkRows)},
        {key: "follows", label: Translation.tr("Playlists you follow"), note: String(MusicRequests.followed.length), rows: root.followedRows},
        {key: "themselves", label: Translation.tr("They fill themselves"), note: String(root.smart.length), rows: root.some("smart", root.smart.map(playlist => root.row("smart", playlist.id, playlist)))},
        {key: "copies", label: Translation.tr("Better copies"), note: MusicRequestWords.betterNote, rows: root.betterRows}
    ]

    over: Component {
        ColumnLayout {
            id: over
            readonly property bool asks: root.words.length > 0
            readonly property bool down: MusicRequests.load.errorKind.length > 0
            readonly property var troubles: over.down ? [] : [{pass: "followed", trouble: MusicRequests.followedTrouble}, {pass: "better", trouble: MusicRequests.betterTrouble}].filter(one => one.trouble !== "")
            readonly property bool bare: !over.down && root.groups.every(group => group.rows.length === 0) // Loading, or with none
            visible: over.asks || over.down || over.troubles.length > 0 || over.bare
            spacing: Appearance.sizes.panelBlockSpacing
            MusicAsk {
                id: ask
                objectName: "asking"
                visible: over.asks
                words: root.words
                onHanded: root.clear()
                Component.onCompleted: root.ask = ask
            }
            PopupSection {
                visible: over.down || over.troubles.length > 0
                SourceProblem {
                    objectName: "requestsProblem"
                    visible: over.down
                    app: MusicRequestWords.service
                    kind: MusicRequests.load.errorKind
                    refused: Translation.tr("The music's requests aren't open to this computer")
                    reason: MusicRequests.load.reason
                    retry: () => MusicRequests.refresh()
                    retrying: MusicRequests.load.retrying || MusicRequests.load.refreshing
                }
                Repeater {
                    model: ScriptModel {
                        values: over.troubles
                        objectProp: "pass"
                    }
                    delegate: PopupRow {
                        required property var modelData
                        objectName: "passTrouble"
                        icon: modelData.trouble === "never" ? "schedule" : "warning"
                        iconColor: modelData.trouble === "never" ? Tokens.color.onSurfaceVariant : Tokens.color.warning
                        label: MusicRequestWords.trouble(modelData.pass, modelData.trouble)
                        labelLines: 3
                    }
                }
            }
            PopupSection {
                visible: over.bare && (!MusicRequests.load.has || over.troubles.length === 0)
                PopupStateRows {
                    source: MusicRequests.load
                    count: 0
                    room: 3
                    twoLine: !MusicRequests.load.has
                    emptyIcon: "library_music"
                    emptyText: Translation.tr("No requests")
                }
            }
        }
    }
    delegate: GroupedRow {
        id: entry
        twoLine: entry.item?.kind !== "line" || entry.item.item.subtitle.length > 0 || entry.item.item.at > 0
        property var told: ({}) // The last item of each kind of row, told apart: as with `item`, one replaced by another kind still reads its own
        onItemChanged: {
            entry.told = Object.assign({}, entry.told, {[entry.item.kind]: entry.item.item});
            entry.row = ({song, playlist, smart, link, track})[entry.item.kind] ?? line;
        }

        Component {
            id: song
            BetterCopyRow {
                song: entry.told.song
                leading: CoverTile {
                    cover: root.covers[root.coverKey(entry.told.song)] ?? ""
                }
            }
        }
        Component {
            id: playlist
            PopupRow {
                objectName: "followed"
                readonly property var item: entry.told.playlist
                readonly property var here: Music.playlists.find(one => one.id === item.playlist) ?? null
                label: item.name || MusicRequestWords.store(item.url)
                subtitle: MusicRequestWords.playlist(item)
                subtitleLines: 3
                value: MusicRequests.inStep(item) ? Translation.tr("In step") : ""
                tappable: here !== null
                onTapped: root.openedPlaylist(item.playlist)
                leading: CoverTile {
                    cover: here?.cover ?? ""
                    icon: "queue_music"
                }
                trailing: MusicRequestActions {
                    thing: item
                }
            }
        }
        Component {
            id: smart
            PopupRow {
                objectName: "smart"
                label: entry.told.smart.name
                subtitle: RequestWords.joined([Music.songCount(entry.told.smart.songCount), entry.told.smart.comment])
                tappable: true
                onTapped: root.openedPlaylist(entry.told.smart.id)
                leading: CoverTile {
                    cover: entry.told.smart.cover
                    icon: "auto_awesome"
                }
            }
        }
        Component {
            id: link
            PopupRow {
                objectName: "link"
                readonly property var item: entry.told.link
                label: MusicRequestWords.store(item.url)
                subtitle: RequestWords.joined([MusicRequestWords.link(item), item.at > 0 ? RequestWords.moment(item.at) : "", MusicRequestWords.bare(item.url)])
                subtitleLines: 3
                leading: CoverTile {
                    icon: item.state === "refused" || item.state === "failed" ? "link_off" : "link"
                }
                trailing: RowLayout {
                    spacing: Appearance.sizes.iconTextSpacingCompact
                    PopupButton {
                        objectName: "sendAgain"
                        visible: item.state === "failed" && (item.kind === "busy" || item.kind === "unreachable")
                        enabled: MusicRequests.current
                        label: Translation.tr("Send again")
                        opens: false
                        onClicked: MusicRequests.hand(item.url)
                    }
                    PopupButton {
                        objectName: "dismiss"
                        visible: item.state === "failed" || item.state === "refused"
                        variant: "icon"
                        symbol: "close"
                        tint: Tokens.color.onSurfaceVariant
                        tip: Translation.tr("Dismiss")
                        onClicked: MusicRequests.dismiss(item)
                    }
                }
            }
        }
        Component {
            id: track
            PopupRow {
                objectName: "track"
                label: MusicRequestWords.name(entry.told.track.item)
                subtitle: MusicRequestWords.track(entry.told.track)
                subtitleLines: 3
                leading: CoverTile {
                    cover: root.covers[root.coverKey(entry.told.track.item)] ?? ""
                }
                trailing: MusicRequestActions {
                    thing: entry.told.track.item // Only one missing takes anything
                }
            }
        }
        Component {
            id: line
            PopupRow {
                objectName: "line"
                readonly property var item: entry.told.line
                label: item.label
                subtitle: item.at > 0 ? Translation.tr("last looked %1").arg(RequestWords.moment(item.at)) : item.subtitle
                value: item.value
                tappable: true
                chevron: root.unfolded[item.key] ? "expand_less" : "expand_more"
                onTapped: root.unfold(item.key)
                leading: CoverTile {
                    icon: item.icon
                }
            }
        }
    }

    // A song's cover, the library's own of its artist and title, found once for all the rows
    function coverKey(song) {
        return `${song.artist}\n${song.title}`.toLowerCase();
    }
    readonly property var covers: { // An object: a Map took 58 ms of 5,000 songs, this 8
        const covers = {};
        for (const song of root.made ? Music.songs : [])
            covers[root.coverKey(song)] = song.cover;
        return covers;
    }
}
