pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.modules.ii.bar.music
import qs.modules.ii.bar.tasks
import qs.modules.ii.bar.today
import qs.modules.ii.bar.weather
import qs.services
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Layouts

// The bar's island, on its middle: one live thing at a time, as a page. The song playing (its title, artist and a
// thin progress line), each of Home Assistant's attention items ("Office CO₂ high", its reading, in amber), the
// day's next item from Today, and last, always unless turned off, the memory and CPU in use (in amber past their
// warnings or the swap's), with a dot per page while there is more than one, amber for one that warns. A click steps to
// the next page; hovering opens that page's own card (the music's, Home's, Today's, CPU and memory's), a right click
// pins it.
BarPill {
    id: root
    objectName: "liveIsland"
    what: root.shown?.title ?? ""
    reading: root.shown?.detail ?? ""
    // The most the bar has room for: the texts elide to keep within it
    property real maxWidth: Infinity
    // The least it takes on a horizontal bar: its icon, every text elided away
    readonly property real minWidth: Appearance.sizes.rowPadding * 2 + pageIcon.implicitWidth

    // Every live thing, in this order: { key, kind ("music", "home", "today" or "resources"), icon, title, detail, tone,
    // for the song, whether it is "timed" and its length in seconds (its progress is the shell's one playback clock,
    // MprisController.position), and for a page whose words tick (the figures), "steady": they change in place rather
    // than fade in as a new page }. A paused song keeps its page as long as MprisController holds it (live).
    readonly property var pages: {
        const found = [];
        const track = MprisController.track;
        if (MprisController.live && track.trackTitle.length > 0) {
            const title = StringUtils.cleanMusicTitle(track.trackTitle);
            const artist = track.trackArtist;
            // A video's title often holds its artist already ("Tessel – Glasswing"), which needn't show twice
            found.push({ key: "music", kind: "music", icon: MediaKinds.listenIcon, title: title,
                detail: artist.length > 0 && title.includes(artist) ? "" : artist, tone: "neutral",
                timed: MprisController.timed, length: track.length });
        }
        for (const row of HomeAssistant.attention)
            found.push({ key: "home:" + row.entity, kind: "home", icon: row.icon ?? "notification_important",
                title: HomeAssistant.name(row), detail: HomeAssistant.attentionText(row), tone: "warn" });
        if (HomeAssistant.co2High && !HomeAssistant.attention.some(row => [row.entity, row.reading].includes(HomeAssistant.settings.co2)))
            found.push({ key: "home:co2", kind: "home", icon: "co2", title: Translation.tr("CO₂ high"),
                detail: Translation.tr("%1 ppm").arg(Math.round(HomeAssistant.co2)), tone: "warn" });
        if (Agenda.next)
            found.push({ key: "today", kind: "today", icon: Agenda.next.icon, title: Agenda.next.title, detail: Agenda.next.label ?? "",
                tone: "neutral" });
        const limits = Config.options.bar.resources;
        // Past a warning on the reading itself, not on the rounded figure
        const memoryHot = ResourceUsage.memoryUsedPercentage * 100 >= limits.memoryWarningThreshold;
        const cpuHot = ResourceUsage.cpuUsage * 100 >= limits.cpuWarningThreshold;
        const swapHot = ResourceUsage.swapUsedPercentage * 100 >= limits.swapWarningThreshold;
        const hot = memoryHot || cpuHot || swapHot;
        // Turned off (Settings → Bar → Island), only past a warning: nothing else on the bar tells it
        if ((ForkConfig.options.bar.island.resources || hot) && ResourceUsage.memoryTotal > 1) {
            const memory = Translation.tr("Memory %1%").arg(Math.round(ResourceUsage.memoryUsedPercentage * 100));
            const cpu = Translation.tr("CPU %1%").arg(Math.round(ResourceUsage.cpuUsage * 100));
            const swap = Translation.tr("Swap %1%").arg(Math.round(ResourceUsage.swapUsedPercentage * 100));
            // The one past its warning is the detail, the text a page's amber is on (CPU's first, the swap's last)
            const detail = cpuHot || !hot ? cpu : memoryHot ? memory : swap;
            found.push({ key: "resources", kind: "resources", icon: "memory", title: detail === memory ? cpu : memory, detail: detail,
                steady: true, tone: hot ? "warn" : "neutral" });
        }
        return found;
    }
    // The page shown is tracked by its key, so a list that changes keeps showing the same thing (or the first). A live
    // thing that wasn't there before, or the page shown going, lets go of the key, so a click to another page doesn't
    // hide what comes later: the first page, in the order above, shows again.
    property string currentKey: ""
    property var knownKeys: []
    onPagesChanged: {
        const keys = root.pages.map(page => page.key);
        if (keys.some(key => !root.knownKeys.includes(key)) || !keys.includes(root.currentKey))
            root.currentKey = "";
        root.knownKeys = keys;
    }
    readonly property var page: root.pages.find(page => page.key === root.currentKey) ?? root.pages[0] ?? null
    // What shows, kept while the bar fades the island out (too short for it)
    property var shown: null
    Binding on shown {
        when: root.page !== null
        value: root.page
        restoreMode: Binding.RestoreNone
    }
    readonly property string shownKey: root.shown?.key ?? ""
    // Another page, or the next song on the music's, comes in fading where the last was; on a page of figures a new
    // reading changes them in place, and only passing a warning (or back) fades it in
    readonly property string swapKey: root.shownKey + "\n" + (root.shown?.steady ? root.shown.tone : root.shown?.title ?? "")
    // The pages' keys, changing only as a page comes or goes, not with each reading: the pager's dots follow them
    readonly property string keyList: root.pages.map(page => page.key).join("\n")
    // While the bar hides the island it changes at once: the group's own fade is its entrance. A swap while one still
    // fades in carries on from where that one is, so clicking through the pages never flashes the island empty.
    function appear(fade) {
        if (root.visible && !fade.running)
            fade.restart();
    }
    onSwapKeyChanged: root.appear(textAppear)
    readonly property string shownIcon: root.shown?.icon ?? ""
    onShownIconChanged: root.appear(iconAppear)
    readonly property string kind: root.shown?.kind ?? ""
    // A card pinned for one page doesn't stay behind another's
    onKindChanged: {
        for (const kind in root.popups) {
            if (kind !== root.kind && root.popups[kind].card?.pinned)
                root.popups[kind].forceClose();
        }
    }
    readonly property color toneColor: root.shown?.tone === "warn" ? Tokens.color.warning : Tokens.color.onSurfaceVariant

    function step() {
        const at = root.pages.findIndex(page => page.key === root.page?.key);
        root.currentKey = root.pages[(at + 1) % root.pages.length]?.key ?? "";
    }

    readonly property var popups: ({ music: musicPopup, home: homePopup, today: todayPopup, resources: resourcesPopup })
    // Today's card opens its weather and tasks in its place, as the Today pill's does
    readonly property var details: ({ weather: weatherDetail, tasks: tasksDetail })
    function openDetail(name, from) {
        root.details[name].made().openFrom(from); // Headed with the way back to it
    }

    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    onClicked: {
        if (root.pages.length > 1)
            root.step();
        else
            root.popups[root.kind]?.made().togglePin();
    }
    altAction: () => root.popups[root.kind]?.made().togglePin()

    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    clip: true
    property real easedWidth: implicitWidth
    Layout.preferredWidth: easedWidth
    Behavior on easedWidth {
        enabled: root.visible
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }

    // Room for the texts: the island's most less what else it shows. The detail keeps what the title leaves, at most
    // half once the title wants more; each at most end-4's media module at its narrowest.
    readonly property real textRoom: Math.max(0, root.maxWidth - Appearance.sizes.rowPadding * 2 - pageIcon.implicitWidth
        - (progress.visible ? progress.implicitWidth + rowLayout.spacing : 0) - (pager.visible ? pager.implicitWidth + pager.Layout.leftMargin + rowLayout.spacing : 0)
        - rowLayout.spacing * (detailText.text.length > 0 ? 2 : 1))
    readonly property real detailRoom: Math.min(Appearance.sizes.barCenterSideModuleWidthHellaShortened, detailText.implicitWidth,
        Math.max(root.textRoom / 2, root.textRoom - titleText.implicitWidth))
    readonly property real titleRoom: Math.min(Appearance.sizes.barCenterSideModuleWidthHellaShortened,
        Math.max(0, root.textRoom - (detailText.text.length > 0 ? root.detailRoom : 0)))

    PillRow {
        id: rowLayout
        anchors.left: parent.left
        anchors.leftMargin: Appearance.sizes.rowPadding
        anchors.verticalCenter: parent.verticalCenter
        spacing: Appearance.sizes.iconTextSpacingCompact
        FadeIn {
            id: iconAppear
            target: pageIcon
        }

        RowIcon {
            id: pageIcon
            objectName: "island:icon"
            slotted: false
            icon: root.shown?.icon ?? ""
            fill: root.kind === "music" ? 1 : 0
            color: root.toneColor
            textItem: titleText.visible ? titleText : null
            Layout.alignment: Qt.AlignCenter

            StyledImage { // The song's cover in the icon's place, fading in over the note once it's there (as the Music card's)
                id: cover
                objectName: "island:cover"
                anchors.fill: parent
                // Kept loaded under the other pages, so coming back to the song shows it at once
                visible: root.kind === "music" && opacity > 0
                Binding on source { // The last song's until the next one's is there, not the note in between
                    when: !coverArt.fetching
                    value: coverArt.art
                    restoreMode: Binding.RestoreNone
                }
                sourceSize.width: pageIcon.size * 2
                sourceSize.height: pageIcon.size * 2
                fillMode: Image.PreserveAspectCrop
                layer.enabled: true
                layer.effect: OpacityMask {
                    maskSource: Rectangle {
                        width: cover.width
                        height: cover.height
                        radius: Tokens.shape.extraSmall
                    }
                }
            }
            Rectangle { // Paused: a mark over the cover or the note, in its room, so nothing beside it moves
                objectName: "island:paused"
                anchors.fill: parent
                visible: root.kind === "music" && opacity > 0
                opacity: MprisController.isPlaying ? 0 : 1
                radius: Tokens.shape.extraSmall
                color: Tokens.color.secondaryContainer
                Behavior on opacity {
                    animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                }
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "pause"
                    fill: 1
                    iconSize: Appearance.font.pixelSize.normal
                    color: Tokens.color.onSecondaryContainer
                }
            }
        }
        CounterText { // A page of figures keeps each digit's room, so a reading doesn't move the centred island
            id: titleText
            objectName: "island:title"
            Layout.minimumWidth: root.shown?.steady ? Math.min(titleText.reservedWidth, root.titleRoom) : 0 // Never past its room: a cramped bar still elides
            Layout.alignment: Qt.AlignCenter
            Layout.maximumWidth: root.titleRoom
            elide: Text.ElideRight
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurface
            text: root.shown?.title ?? ""
            ParallelAnimation {
                id: textAppear
                FadeIn {
                    target: titleText
                }
                FadeIn {
                    target: detailText
                }
            }
        }
        CounterText {
            id: detailText
            objectName: "island:detail"
            Layout.minimumWidth: root.shown?.steady ? Math.min(detailText.reservedWidth, root.detailRoom) : 0
            visible: text.length > 0
            Layout.alignment: Qt.AlignCenter
            Layout.maximumWidth: root.detailRoom
            elide: Text.ElideRight
            font.pixelSize: Appearance.font.pixelSize.small
            color: root.shown?.tone === "warn" ? root.toneColor : Tokens.color.subtext
            text: root.shown?.detail ?? ""
        }
        StyledProgressBar {
            id: progress
            objectName: "island:progress"
            visible: root.shown?.timed ?? false
            Layout.alignment: Qt.AlignCenter
            valueBarWidth: Appearance.sizes.islandProgressWidth
            animatesValue: false // It follows the playback clock, which glides on its own
            value: (root.shown?.length ?? 0) > 0 ? Math.min(1, MprisController.position / root.shown.length) : 0
        }
        Row {
            id: pager
            objectName: "island:pager"
            visible: root.pages.length > 1
            Layout.alignment: Qt.AlignCenter
            // Set apart from the page, so the progress line's stop point doesn't read as one more page
            Layout.leftMargin: Appearance.sizes.iconTextSpacing - rowLayout.spacing
            spacing: Appearance.sizes.iconTextSpacingCompact
            Repeater {
                model: root.keyList.split("\n")
                Rectangle {
                    required property string modelData
                    width: Appearance.sizes.pagerDotSize
                    height: Appearance.sizes.pagerDotSize
                    radius: Tokens.shape.full
                    // Amber for a page that warns, so one behind another is seen without the island turning to it
                    color: root.pages.find(page => page.key === modelData)?.tone === "warn" ? Tokens.color.warning
                        : modelData === root.shownKey ? Tokens.color.onSurfaceVariant : Tokens.color.outlineVariant
                    Behavior on color {
                        animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                    }
                }
            }
        }
    }

    CoverArt {
        id: coverArt
        player: MprisController.track
    }
    BarCard {
        id: musicPopup
        hoverOpens: root.kind === "music"
        MusicPopup {
            hoverTarget: root
            hoverOpens: root.kind === "music"
        }
    }
    BarCard {
        id: homePopup
        hoverOpens: root.kind === "home"
        HomePopup {
            hoverTarget: root
            hoverOpens: root.kind === "home"
            onActiveChanged: if (active) HomeAssistant.refresh() // As the Home pill's card does
        }
    }
    BarCard {
        id: todayPopup
        hoverOpens: root.kind === "today"
        TodayPopup {
            hoverTarget: root
            hoverOpens: root.kind === "today"
        }
    }
    BarCard {
        id: resourcesPopup
        hoverOpens: root.kind === "resources"
        ResourcesPopup {
            hoverTarget: root
            hoverOpens: root.kind === "resources"
        }
    }
    BarCard {
        id: weatherDetail
        hoverOpens: false
        WeatherPopup {
            hoverTarget: root
            hoverOpens: false
        }
    }
    BarCard {
        id: tasksDetail
        hoverOpens: false
        TasksPopup {
            hoverTarget: root
            hoverOpens: false
        }
    }
}
