pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// One request's page (WatchRequests.page), in the left sidebar's Watch tab or the Watching card, under a back heading: its
// cover, how much of it is in and why the rest isn't, Play once something can be played, Search now for what's missing,
// or Approve and Decline while it waits for a yes; its steps with their times (StepList); and a series' episodes of the
// seasons asked for, those in playing on a tap. All in one list, so it scrolls as one and its length costs opening it
// nothing.
GroupedList {
    id: root
    required property QtObject host // As WatchingItemPage's
    required property real room
    readonly property var page: WatchRequests.page
    // The list's, which knows first of an answer or a search of its own, until the page's answer comes; then the page's
    readonly property var known: root.page.item ?? WatchRequests.shelved
    property var item: null
    onKnownChanged: if (root.known !== null || WatchRequests.asked.length > 0) root.item = root.known // Closed, it slides away still itself
    readonly property string standing: WatchRequests.standing(root.item)
    readonly property bool told: root.page.item !== null
    readonly property var look: root.item ? WatchRequests.looks[root.item.key] ?? null : null
    readonly property var problems: [["seerr", "Seerr"], ["sonarr", "Sonarr"], ["radarr", "Radarr"], ["jellyfin", "Jellyfin"]]
        .map(([key, app]) => ({app, state: root.page.sources?.[key]?.state ?? "ok", error: root.page.sources?.[key]?.error ?? ""})).filter(source => source.state !== "ok")
    implicitHeight: root.room > 0 ? Math.min(root.contentHeight, root.room) : root.contentHeight
    interactive: root.contentHeight > root.height
    rowKey: "id"
    groups: {
        const seasons = [...new Set(root.page.episodes.map(episode => episode.season))];
        return seasons.map(season => {
            const rows = root.page.episodes.filter(episode => episode.season === season);
            return {key: "season-" + season, label: seasons.length === 1 ? Translation.tr("Episodes") : RequestWords.seasons([season]), note: String(rows.length), rows};
        });
    }
    Component.onCompleted: {
        root.item = root.known;
        WatchRequests.watchers++;
    }
    Component.onDestruction: WatchRequests.watchers--

    Connections {
        target: Library
        enabled: root.visible
        function onPlaying() {
            root.host.leave(() => {});
        }
    }

    header: Item {
        width: root.width
        implicitHeight: column.implicitHeight + (root.count > 0 ? Appearance.sizes.panelBlockSpacing - root.spacing : 0)
        ColumnLayout {
            id: column
            width: parent.width
            spacing: Appearance.sizes.panelBlockSpacing

            MediaItemHead {
                objectName: "requestHead"
                Layout.fillWidth: true
                visible: root.item !== null
                waiting: root.item === null
                cover: root.item?.cover ?? ""
                icon: root.item?.kind === "movie" ? "movie" : "tv"
                headline: root.item ? RequestWords.headline(root.item) : ""
                facts: root.item ? RequestWords.joined([root.item.year, RequestWords.kind(root.item), RequestWords.seasons(root.item.seasons)]) : ""
                readonly property bool downloading: root.standing === "downloading"
                showsProgress: downloading || root.item?.kind === "tv" && root.item.here > 0 && root.item.here < root.item.total
                progress: !root.item ? 0 : downloading ? root.item.download?.progress ?? 0 : root.item.here / Math.max(1, root.item.total)

                PopupButton {
                    objectName: "play"
                    visible: root.page.play !== null
                    variant: root.standing === "pending" ? "tonal" : "filled" // Approve is the filled one then
                    symbol: "play_arrow"
                    label: Translation.tr("Play")
                    busy: root.page.play !== null && Library.starting === root.page.play.itemId
                    onClicked: Library.play(root.page.play)
                }
                PopupButton {
                    id: searchNow
                    objectName: "searchNow"
                    visible: WatchRequests.canLook(root.item)
                    symbol: "search"
                    label: Translation.tr("Search now")
                    opens: false
                    busy: WatchRequests.looking(root.item)
                    enabled: !searchNow.busy && !WatchRequests.lookingWithin(root.item)
                    onClicked: WatchRequests.look(root.item)
                }
                PopupButton {
                    objectName: "decline"
                    visible: root.standing === "pending"
                    label: Translation.tr("Decline")
                    opens: false
                    onClicked: WatchRequests.answer("decline", root.item.request)
                }
                PopupButton {
                    objectName: "approve"
                    visible: root.standing === "pending"
                    label: Translation.tr("Approve")
                    variant: "filled"
                    opens: false
                    onClicked: WatchRequests.answer("approve", root.item.request)
                }
            }
            PopupCallout { // What a search asked for here is doing: asked, taken, or why it wasn't
                objectName: "looking"
                visible: root.look !== null
                busy: root.look !== null && root.look.state !== "failed"
                error: root.look?.state === "failed"
                icon: "error"
                text: !root.look ? "" : root.look.state === "failed" ? Translation.tr("Couldn't look: %1").arg(Translation.said(root.look.error))
                    : root.look.state === "asking" ? Translation.tr("Asking %1 to look…").arg(RequestWords.app(root.item))
                    : Translation.tr("%1 is looking for what's missing…").arg(RequestWords.app(root.item))
            }

            PopupSection { // Its answer on its way, or the reason there's none, whole or of one server
                visible: !root.told || root.problems.length > 0
                PopupRow {
                    objectName: "requestState"
                    visible: !root.told
                    busy: root.page.state === "loading"
                    icon: root.page.state === "gone" ? "search_off" : "cloud_off"
                    label: root.page.state === "loading" ? Translation.tr("Loading") : root.page.state === "gone" ? Translation.tr("It isn't among the requests any more")
                        : Translation.tr("Can't reach %1").arg(RequestWords.source(WatchRequests.asked))
                    muted: true
                    showsBelow: !["loading", "gone"].includes(root.page.state)
                    below: PopupRowActions {
                        actions: [{label: Translation.tr("Try again"), name: "tryAgain", run: () => WatchRequests.open(WatchRequests.asked)}]
                    }
                }
                Repeater {
                    model: ScriptModel {
                        values: root.told ? root.problems : []
                        objectProp: "app"
                    }
                    delegate: SourceProblem {
                        required property var modelData
                        app: modelData.app
                        kind: modelData.state
                        reason: modelData.error
                    }
                }
            }

            StepList {
                objectName: "steps"
                Layout.fillWidth: true
                visible: root.told
                steps: root.told && root.item ? RequestWords.steps(root.item, root.page.steps) : []
            }
        }
    }

    delegate: GroupedRow {
        id: entry
        twoLine: true
        row: PopupRow {
            id: episode
            readonly property var told: entry.item
            readonly property bool here: episode.told.state === "here"
            objectName: "episode"
            icon: ({here: "check_circle", coming: "downloading", unaired: "schedule"})[episode.told.state] ?? "radio_button_unchecked"
            dotColor: episode.told.state === "missing" ? Tokens.color.warning : "transparent"
            label: [episode.told.number, episode.told.name].filter(part => String(part ?? "").length > 0).join(". ")
            subtitle: {
                const look = WatchRequests.looks[WatchRequests.lookKey(root.item, episode.told.id)];
                return look?.state === "failed" ? Translation.tr("Couldn't look: %1").arg(Translation.said(look.error))
                    : look?.state === "looking" ? Translation.tr("Looking for it…") : RequestWords.episode(episode.told);
            }
            tappable: episode.here && episode.told.jellyfinId.length > 0
            busy: episode.tappable && Library.starting === episode.told.jellyfinId
            onTapped: Library.play({itemId: episode.told.jellyfinId, title: episode.told.name,
                url: `${ForkConfig.options.bar.jellyfin.url}/web/#/details?id=${episode.told.jellyfinId}`})
            trailing: PopupButton {
                id: searchOne
                objectName: "searchEpisode"
                visible: episode.told.state === "missing" && WatchRequests.canLook(root.item)
                label: Translation.tr("Search")
                opens: false
                busy: WatchRequests.looking(root.item, episode.told.id)
                enabled: !searchOne.busy && !WatchRequests.looking(root.item) // The whole's asks for it too
                onClicked: WatchRequests.look(root.item, episode.told.id)
            }
        }
    }
}
