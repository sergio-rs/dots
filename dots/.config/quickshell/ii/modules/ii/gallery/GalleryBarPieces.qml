pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.library
import qs.modules.ii.bar.music
import QtQuick
import QtQuick.Layouts
import Quickshell

GalleryPage {
    id: page
    title: "The bar's popup pieces"

    readonly property string picture: Quickshell.shellPath("assets/images/default_wallpaper.png")
    readonly property var covers: [
        {url: "left-hand", title: "The Left Hand of Darkness", subtitle: "Chapter 12", cover: page.picture, progress: 0.4},
        {url: "frieren", title: "Frieren", subtitle: "Vol. 3", cover: page.picture, progress: 0.85},
        {url: "no-cover", title: "No picture yet", subtitle: "The book icon stands in", cover: ""},
        {
            url: "long",
            title: "The Hitchhiker's Guide to the Galaxy, the trilogy in five parts",
            subtitle: "Part one of five, Fit the first",
            cover: page.picture
        }
    ]
    readonly property var menuEntries: [
        {icon: "menu_book", text: "Continue reading", note: "Chapter 12"},
        {icon: "done_all", text: "Mark as read"},
        {icon: "bookmark_add", text: "Read later"},
        {icon: "collections_bookmark", text: "Add to collection", submenu: [
            {icon: "check", text: "Favourites", note: "In it"},
            {icon: "collections_bookmark", text: "Science fiction"}
        ]},
        {icon: "playlist_remove", text: "Remove from Continue reading and from every shelf it sits on"},
        {separator: true},
        {icon: "left_panel_open", text: "Open in sidebar"}
    ]

    GallerySpecimen {
        name: "PopupButton"
        note: "A card's or a sidebar page's button, every look from ButtonVariants: variant × size. "
            + "Tonal by default, at most one filled per card; icon is a row's or a header's icon button."
        Repeater {
            model: ["filled", "tonal", "outlined", "text", "icon", "destructive"]
                .reduce((all, variant) => all.concat([{variant, size: "xsmall"}, {variant, size: "small"}]), [])
            delegate: GalleryState {
                id: kind
                required property var modelData
                label: kind.modelData.variant + " · " + kind.modelData.size
                Row {
                    spacing: Appearance.sizes.popupMargin
                    Repeater {
                        model: ["rest", "hover", "pressed", "toggled", "toggled · hover", "disabled", "focused"]
                        delegate: GalleryState {
                            id: cell
                            required property string modelData
                            label: cell.modelData
                            PopupButton {
                                property bool containsMouse: cell.modelData.endsWith("hover") || hovered
                                variant: kind.modelData.variant
                                size: kind.modelData.size
                                symbol: "refresh"
                                label: kind.modelData.variant === "icon" ? "" : "Refresh"
                                tip: "Refresh"
                                down: cell.modelData === "pressed"
                                toggled: cell.modelData.startsWith("toggled")
                                enabled: cell.modelData !== "disabled"
                                focusRing.opacity: cell.modelData === "focused" || focusRing.shown ? 1 : 0
                            }
                        }
                    }
                }
            }
        }
        GalleryState { label: "icon, with a label"; PopupButton { variant: "icon"; symbol: "undo"; label: "Undo" } }
        GalleryState { label: "label only"; PopupButton { label: "Cancel" } }
        GalleryState { label: "icon, symbolFilled"; PopupButton { variant: "icon"; symbol: "favorite"; symbolFilled: true; tip: "Liked" } }
        GalleryState { label: "xxsmall, tonal"; PopupButton { variant: "tonal"; size: "xxsmall"; symbol: "close"; tip: "Remove image" } }
        GalleryState { label: "medium, filled"; PopupButton { variant: "filled"; size: "medium"; symbol: "play_arrow"; symbolFilled: true; tip: "Play" } }
        GalleryState { label: "xlarge, square, tonal"; PopupButton { variant: "tonal"; size: "xlarge"; square: true; symbol: "dark_mode"; tip: "Sleep" } }
        GalleryState {
            label: "xlarge, square, held"
            PopupButton {
                variant: "tonal"
                size: "xlarge"
                square: true
                symbol: "dark_mode"
                tip: "Sleep"
                down: true
            }
        }
        GalleryState { label: "xlarge, filled"; PopupButton { variant: "filled"; size: "xlarge"; symbol: "lock"; tip: "Lock" } }
        GalleryState { label: "busy"; PopupButton { variant: "filled"; symbol: "play_arrow"; label: "Play"; busy: true } }
        GalleryState { label: "label only, busy and off"; PopupButton { variant: "filled"; label: "OK"; busy: true; enabled: false } }
        GalleryState { label: "long label"; PopupButton { symbol: "open_in_new"; label: "Open the whole list of downloads in the left sidebar" } }
    }

    GallerySpecimen {
        name: "PopupChip"
        note: "M3's chip, one of ButtonVariants.chips' kinds: filter picks what shows (a check while on), assist acts, "
            + "input is removed by a click. Always in a PopupChipRow."
        Repeater {
            model: [
                {kind: "filter", label: "Manga", symbol: ""},
                {kind: "assist", label: "Play set", symbol: "play_arrow"},
                {kind: "input", label: "Sci-fi", symbol: ""}
            ]
            delegate: GalleryState {
                id: chipKind
                required property var modelData
                label: chipKind.modelData.kind
                Row {
                    spacing: Appearance.sizes.popupMargin
                    Repeater {
                        model: ["off", "on", "hover", "on · hover", "pressed", "disabled", "focused"]
                        delegate: GalleryState {
                            id: chipCell
                            required property string modelData
                            label: chipCell.modelData
                            PopupChip {
                                property bool containsMouse: chipCell.modelData.endsWith("hover") || hovered
                                kind: chipKind.modelData.kind
                                label: chipKind.modelData.label
                                symbol: chipKind.modelData.symbol
                                toggled: chipCell.modelData.startsWith("on")
                                down: chipCell.modelData === "pressed"
                                enabled: chipCell.modelData !== "disabled"
                                focusRing.opacity: chipCell.modelData === "focused" || focusRing.shown ? 1 : 0
                            }
                        }
                    }
                }
            }
        }
        GalleryState { label: "with a symbol and a count"; PopupChip { symbol: "folder"; label: "Work"; count: "12" } }
        GalleryState { label: "on, with a count"; PopupChip { label: "Comics"; count: "128"; toggled: true } }
        GalleryState { label: "long label"; PopupChip { kind: "input"; label: "The collection with the longest name in the whole library" } }
        GalleryState {
            label: "in a PopupChipRow, more than fit: it scrolls, a fade on the side with more"
            PopupChipRow {
                width: Appearance.sizes.popupColumnWidth
                PopupChip { label: "All"; toggled: true }
                PopupChip { label: "Manga" }
                PopupChip { label: "Comics" }
                PopupChip { label: "Novels" }
                PopupChip { label: "Light novels" }
                PopupChip { label: "Magazines" }
                PopupChip { label: "Art books" }
            }
        }
    }

    GallerySpecimen {
        name: "PopupRow"
        note: "A list row: a leading icon, dot, poster or item, a label with a subtitle, a tag and a value, trailing buttons. "
            + "Alone here as a group of one; in a section it takes its place from the PopupSection."
        GalleryState {
            label: "icon"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                icon: "dns"
                label: "Server"
            }
        }
        GalleryState {
            label: "dotColor, subtitle, value"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                dotColor: Tokens.color.error
                label: "Backrest"; subtitle: "The last backup failed"; value: "2 h ago"
            }
        }
        GalleryState {
            label: "poster"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                posterSlot: true
                poster: "file://" + page.picture
                label: "Frieren"
                subtitle: "Episode 12"
            }
        }
        GalleryState {
            label: "poster slot, no picture"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                posterSlot: true
                icon: "movie"
                label: "Dune: Part Two"
                subtitle: "Film"
            }
        }
        GalleryState {
            label: "leading"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                label: "Strobe"
                subtitle: "deadmau5"
                leading: StyledText { text: "10:37"; font.pixelSize: Appearance.font.pixelSize.smallie; color: Tokens.color.subtext }
            }
        }
        GalleryState {
            label: "tag, strong"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                icon: "hard_drive"
                label: "Disk"
                strong: true
                tag: "Soon"
                tagColor: Tokens.color.warning
                value: "93%"
            }
        }
        GalleryState {
            label: "trailing"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                icon: "merge"
                label: "Bar pills hug their content"
                subtitle: "dots-hyprland #243"
                trailing: PopupButton { variant: "icon"; symbol: "more_vert"; tip: "More" }
            }
        }
        GalleryState {
            label: "trailing switch (a control row)"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                tappable: true
                showChevron: false
                icon: "lightbulb"
                label: "Desk lamp"
                trailing: StyledSwitch { checkable: false; checked: true }
            }
        }
        GalleryState {
            label: "tappable"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                tappable: true
                icon: "open_in_new"
                label: "Open in Home Assistant"
            }
        }
        GalleryState {
            label: "tappable, pressed"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                tappable: true
                icon: "open_in_new"
                label: "Open in Home Assistant"
                plate.down: true
            }
        }
        GalleryState {
            label: "tappable, focused"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                tappable: true
                icon: "open_in_new"
                label: "Open in Home Assistant"
                plate.focusRing.opacity: 1
            }
        }
        GalleryState {
            label: "selected"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                tappable: true
                showChevron: false
                selected: true
                icon: "graphic_eq"
                label: "Strobe"
                subtitle: "Playing now"
                value: "10:37"
            }
        }
        GalleryState {
            label: "muted"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                muted: true
                icon: "menu_book"
                label: "Nothing half read"
            }
        }
        GalleryState {
            label: "progress"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                icon: "download"
                label: "Dune: Part Two"
                subtitle: "4.2 of 9.8 GB"
                value: "43%"
                progress: 0.43
            }
        }
        GalleryState {
            label: "long label, subtitle and value"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                segmented: true; first: true; last: true
                tappable: true
                icon: "merge"
                label: "Move every bar popup onto the shared pieces and their tokens"
                subtitle: "octocat/dots-hyprland, waiting on two checks"
                value: "3 days ago, yesterday"
            }
        }
        GalleryState {
            label: "plain (segmented: false), tappable"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                tappable: true
                icon: "history"
                label: "Recently added"
            }
        }
        GalleryState {
            label: "plain, pressed"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                tappable: true
                icon: "history"
                label: "Recently added"
                plate.down: true
            }
        }
        GalleryState {
            label: "plain, selected"
            PopupRow {
                width: Appearance.sizes.popupColumnWidth
                tappable: true
                selected: true
                icon: "history"
                label: "Recently added"
            }
        }
    }

    GallerySpecimen {
        name: "PopupSection"
        note: "One part of a card or a sidebar tab: a PopupHeading, then its rows as Pixel's segmented group "
            + "(or plain rows with segmented: false). Here on a card's own surface."
        GalleryState {
            label: "segmented, label and note: first, middle and last"
            Rectangle {
                readonly property bool panelInsetsContent: true
                implicitWidth: services.implicitWidth + 2 * Appearance.sizes.popupMargin
                implicitHeight: services.implicitHeight + 2 * Appearance.sizes.popupMargin
                color: Tokens.color.surfaceContainer
                radius: Tokens.shape.largeIncreased
                PopupSection {
                    id: services
                    x: Appearance.sizes.popupMargin
                    y: Appearance.sizes.popupMargin
                    width: Appearance.sizes.popupColumnWidth
                    label: "Services"
                    note: "3 up"
                    PopupRow { icon: "movie"; label: "Jellyfin"; value: "Up" }
                    PopupRow { icon: "menu_book"; label: "Kavita"; value: "Up"; tappable: true }
                    PopupRow { icon: "music_note"; label: "Navidrome"; value: "Up" }
                }
            }
        }
        GalleryState {
            label: "a group of one"
            Rectangle {
                readonly property bool panelInsetsContent: true
                implicitWidth: single.implicitWidth + 2 * Appearance.sizes.popupMargin
                implicitHeight: single.implicitHeight + 2 * Appearance.sizes.popupMargin
                color: Tokens.color.surfaceContainer
                radius: Tokens.shape.largeIncreased
                PopupSection {
                    id: single
                    x: Appearance.sizes.popupMargin
                    y: Appearance.sizes.popupMargin
                    width: Appearance.sizes.popupColumnWidth
                    label: "Home Assistant"
                    PopupRow { icon: "open_in_new"; label: "Open in Home Assistant"; tappable: true }
                }
            }
        }
        GalleryState {
            label: "a selected row in the middle"
            Rectangle {
                readonly property bool panelInsetsContent: true
                implicitWidth: playing.implicitWidth + 2 * Appearance.sizes.popupMargin
                implicitHeight: playing.implicitHeight + 2 * Appearance.sizes.popupMargin
                color: Tokens.color.surfaceContainer
                radius: Tokens.shape.largeIncreased
                PopupSection {
                    id: playing
                    x: Appearance.sizes.popupMargin
                    y: Appearance.sizes.popupMargin
                    width: Appearance.sizes.popupColumnWidth
                    label: "Up next"
                    PopupRow {
                        label: "Ghosts 'n' Stuff"
                        subtitle: "deadmau5"
                        value: "128 · 6:12"
                        tappable: true
                        showChevron: false
                        leading: CoverTile { source: "file://" + page.picture }
                    }
                    PopupRow {
                        label: "Strobe"
                        subtitle: "deadmau5"
                        value: "128 · 10:37"
                        tappable: true
                        showChevron: false
                        selected: true
                        leading: CoverTile { source: "file://" + page.picture }
                    }
                    PopupRow {
                        label: "I Remember"
                        subtitle: "deadmau5 & Kaskade"
                        value: "9:07"
                        tappable: true
                        showChevron: false
                        leading: CoverTile { source: "" }
                    }
                }
            }
        }
        GalleryState {
            label: "segmented: false"
            Rectangle {
                readonly property bool panelInsetsContent: true
                implicitWidth: plain.implicitWidth + 2 * Appearance.sizes.popupMargin
                implicitHeight: plain.implicitHeight + 2 * Appearance.sizes.popupMargin
                color: Tokens.color.surfaceContainer
                radius: Tokens.shape.largeIncreased
                PopupSection {
                    id: plain
                    x: Appearance.sizes.popupMargin
                    y: Appearance.sizes.popupMargin
                    width: Appearance.sizes.popupColumnWidth
                    segmented: false
                    label: "Recent"
                    note: "2"
                    PopupRow { icon: "history"; label: "Recently added"; tappable: true }
                    PopupRow { icon: "bookmark"; label: "Read later"; tappable: true }
                }
            }
        }
        GalleryState {
            label: "no heading"
            Rectangle {
                readonly property bool panelInsetsContent: true
                implicitWidth: bare.implicitWidth + 2 * Appearance.sizes.popupMargin
                implicitHeight: bare.implicitHeight + 2 * Appearance.sizes.popupMargin
                color: Tokens.color.surfaceContainer
                radius: Tokens.shape.largeIncreased
                PopupSection {
                    id: bare
                    x: Appearance.sizes.popupMargin
                    y: Appearance.sizes.popupMargin
                    width: Appearance.sizes.popupColumnWidth
                    PopupRow { icon: "thermostat"; label: "Temperature"; value: "21 °C" }
                    PopupRow { icon: "humidity_percentage"; label: "Humidity"; value: "48%" }
                }
            }
        }
        GalleryState {
            label: "not rows: chips under the heading"
            Rectangle {
                readonly property bool panelInsetsContent: true
                implicitWidth: chipped.implicitWidth + 2 * Appearance.sizes.popupMargin
                implicitHeight: chipped.implicitHeight + 2 * Appearance.sizes.popupMargin
                color: Tokens.color.surfaceContainer
                radius: Tokens.shape.largeIncreased
                PopupSection {
                    id: chipped
                    x: Appearance.sizes.popupMargin
                    y: Appearance.sizes.popupMargin
                    width: Appearance.sizes.popupColumnWidth
                    label: "Libraries"
                    PopupChipRow {
                        PopupChip { label: "All"; toggled: true }
                        PopupChip { label: "Manga" }
                        PopupChip { label: "Comics" }
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "PopupStateRows"
        note: "What a section shows of its source's state (a LoadState) where it has no rows of its own: "
            + "the room of the rows to come while it first loads, one muted row when the answer holds nothing, "
            + "a callout when it failed with nothing held. "
            + "With an answer held it draws nothing: the rows stay, "
            + "and the heading's note says from when once a refresh has failed."
        Repeater {
            model: ["loading, nothing held (room: 3)", "ready, nothing in it", "error, nothing held", "stale, an answer held", "refreshing",
                "stale, a long label: the short note", "stale, a longer label: the note on its own line"]
            delegate: GalleryState {
                id: stateCell
                required property string modelData
                required property int index
                label: stateCell.modelData
                Rectangle {
                    readonly property bool panelInsetsContent: true
                    implicitWidth: updates.width + 2 * Appearance.sizes.popupMargin
                    implicitHeight: updates.implicitHeight + 2 * Appearance.sizes.popupMargin
                    color: Tokens.color.surfaceContainer
                    radius: Tokens.shape.largeIncreased
                    LoadState {
                        id: sample
                        Component.onCompleted: {
                            const today = new Date();
                            const at = new Date(today.getFullYear(), today.getMonth(), today.getDate(), 14, 2).getTime();
                            sample.begin();
                            if (stateCell.index === 1)
                                sample.succeed([]);
                            else if (stateCell.index === 2)
                                sample.fail("unreachable", "");
                            else if (stateCell.index >= 3)
                                sample.succeed(["linux", "mesa", "pipewire"], at);
                            if (stateCell.index >= 3)
                                sample.begin();
                            if (stateCell.index === 3 || stateCell.index >= 5)
                                sample.fail("unreachable", "");
                        }
                    }
                    PopupSection {
                        id: updates
                        x: Appearance.sizes.popupMargin
                        y: Appearance.sizes.popupMargin
                        width: Appearance.sizes.popupColumnWidth
                        label: ["Official repos", "Official repos · pacman", "Official repos and testing ones · pacman"][Math.max(0, stateCell.index - 4)]
                        PopupStateRows {
                            source: sample
                            room: 3
                            loadingText: "Checking…"
                            emptyText: "Up to date"
                            errorText: "Couldn't check for updates. The next check tries again."
                        }
                        Repeater {
                            model: sample.value ?? []
                            delegate: PopupRow {
                                required property string modelData
                                icon: "package_2"
                                label: modelData
                                value: "6.12.1-1"
                            }
                        }
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "BarPill"
        note: "A bar pill: a RippleButton whose shape is PillState's one fill. Hover and press are state layers; "
            + "open (its popup pinned or its panel up) is the selected fill."
        GalleryState {
            label: "rest"
            BarPill {
                implicitWidth: Appearance.sizes.barHeight
                implicitHeight: Appearance.sizes.barHeight
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "home"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSurfaceVariant
                }
            }
        }
        GalleryState {
            label: "hover"
            BarPill {
                property bool containsMouse: true
                implicitWidth: Appearance.sizes.barHeight
                implicitHeight: Appearance.sizes.barHeight
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "home"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSurfaceVariant
                }
            }
        }
        GalleryState {
            label: "pressed"
            BarPill {
                down: true
                implicitWidth: Appearance.sizes.barHeight
                implicitHeight: Appearance.sizes.barHeight
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "home"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSurfaceVariant
                }
            }
        }
        GalleryState {
            label: "open"
            BarPill {
                panelOpen: true
                implicitWidth: Appearance.sizes.barHeight
                implicitHeight: Appearance.sizes.barHeight
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "home"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSecondaryContainer
                }
            }
        }
        GalleryState {
            label: "open, hover"
            BarPill {
                property bool containsMouse: true
                panelOpen: true
                implicitWidth: Appearance.sizes.barHeight
                implicitHeight: Appearance.sizes.barHeight
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "home"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSecondaryContainer
                }
            }
        }
        GalleryState {
            label: "open, pressed"
            BarPill {
                down: true
                panelOpen: true
                implicitWidth: Appearance.sizes.barHeight
                implicitHeight: Appearance.sizes.barHeight
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "home"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSecondaryContainer
                }
            }
        }
        GalleryState {
            label: "disabled"
            BarPill {
                enabled: false
                implicitWidth: Appearance.sizes.barHeight
                implicitHeight: Appearance.sizes.barHeight
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: "home"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.onSurfaceVariant
                }
            }
        }
        GalleryState {
            label: "icon and text, hover"
            BarPill {
                property bool containsMouse: true
                implicitWidth: pillContent.implicitWidth + 2 * Appearance.sizes.rowPadding
                implicitHeight: Appearance.sizes.barHeight
                Row {
                    id: pillContent
                    anchors.centerIn: parent
                    spacing: Appearance.sizes.iconTextSpacingCompact
                    MaterialSymbol {
                        anchors.verticalCenter: parent.verticalCenter
                        text: "home"
                        iconSize: Appearance.font.pixelSize.larger
                        color: Tokens.color.onSurfaceVariant
                    }
                    StyledText {
                        anchors.verticalCenter: parent.verticalCenter
                        text: "CO₂ 1250"
                        font.pixelSize: Appearance.font.pixelSize.small
                        color: Tokens.color.warning
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "CoverRow"
        note: "A titled shelf of covers (CoverItem) that scrolls sideways: Continue reading, Resume, Next up. A right click on a cover asks for its menu."
        CoverMetrics {
            id: shelf
            width: Appearance.sizes.mediaCardColumnWidth
        }
        GalleryState {
            label: "covers: progress, no picture, a long title"
            CoverRow {
                width: shelf.width
                items: page.covers
                cellWidth: shelf.cellWidth
                cellHeight: shelf.cellHeight
                cellSpacing: shelf.cellSpacing
            }
        }
        GalleryState {
            label: "the keyboard in the row (active, currentIndex: 1)"
            CoverRow {
                width: shelf.width; items: page.covers; cellWidth: shelf.cellWidth; cellHeight: shelf.cellHeight
                cellSpacing: shelf.cellSpacing
                active: true; currentIndex: 1
            }
        }
        GalleryState {
            label: "title"
            CoverRow {
                width: shelf.width
                title: "Continue reading"
                items: page.covers.slice(0, 2)
                cellWidth: shelf.cellWidth
                cellHeight: shelf.cellHeight
                cellSpacing: shelf.cellSpacing
            }
        }
        GalleryState {
            label: "busyOn: a press on its way"
            CoverRow {
                width: shelf.width
                items: page.covers.slice(0, 2)
                busyOn: item => item === page.covers[0]
                cellWidth: shelf.cellWidth
                cellHeight: shelf.cellHeight
                cellSpacing: shelf.cellSpacing
            }
        }
        GalleryState {
            label: "loading: a further page coming"
            CoverRow {
                width: shelf.width
                items: page.covers.slice(0, 2)
                loading: true
                cellWidth: shelf.cellWidth
                cellHeight: shelf.cellHeight
                cellSpacing: shelf.cellSpacing
            }
        }
        GalleryState {
            label: "empty: hidden"
            CoverRow {
                width: shelf.width
                items: []
                cellWidth: shelf.cellWidth
                cellHeight: shelf.cellHeight
                cellSpacing: shelf.cellSpacing
            }
        }
        GalleryState {
            label: "a photo's tile alone: no caption, a video's mark (CoverItem, captioned: false)"
            CoverItem {
                width: shelf.cellWidth
                height: shelf.cellWidth
                captioned: false
                item: ({cover: "", video: true})
                icon: "image"
            }
        }
    }

    GallerySpecimen {
        name: "ItemMenu"
        note: "Pixel's menu beside an item of a card or a sidebar tab: the item's name, then what can be done with it, the usual first. "
            + "Opened here once the gallery loads; a right click or ⋮ on the row opens it again."
        GalleryState {
            label: "open beside a row: a note, a submenu, a long entry, a separator"
            Item {
                id: menuStage
                implicitWidth: 900
                implicitHeight: 400
                width: implicitWidth
                height: implicitHeight
                function openMenu() {
                    menu.openAt(menuRow, "The Left Hand of Darkness · Chapter 12", page.menuEntries);
                }
                Component.onCompleted: Qt.callLater(menuStage.openMenu)
                PopupRow {
                    id: menuRow
                    width: Appearance.sizes.popupColumnWidth
                    segmented: true; first: true; last: true
                    tappable: true
                    showChevron: false
                    icon: "menu_book"
                    label: "The Left Hand of Darkness"
                    subtitle: "Chapter 12"
                    onMenuRequested: menuStage.openMenu()
                    trailing: PopupButton { variant: "icon"; symbol: "more_vert"; tip: "More"; onClicked: menuStage.openMenu() }
                }
                ItemMenu {
                    id: menu
                }
            }
        }
    }

    Component {
        id: cardContent
        ColumnLayout {
            spacing: Appearance.sizes.panelBlockSpacing
            PopupHeader {
                icon: "dns"
                title: "Homeserver"
                subtitle: "24 services, 2 need a look"
                badge: "2 down"
                tone: "error"
            }
            PopupSection {
                label: "Needs a look"
                note: "2"
                PopupRow {
                    dotColor: Tokens.color.error
                    label: "Backrest"; subtitle: "The last backup failed"; value: "2 h ago"; tappable: true
                }
                PopupRow { icon: "hard_drive"; label: "Disk"; tag: "Soon"; tagColor: Tokens.color.warning; value: "93%" }
            }
            PopupSection {
                label: "Services"
                PopupRow { icon: "movie"; label: "Jellyfin"; value: "Up" }
                PopupRow { icon: "menu_book"; label: "Kavita"; value: "Up" }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Appearance.sizes.sectionSpacing
                Item { Layout.fillWidth: true }
                PopupButton { symbol: "refresh"; label: "Refresh" }
                PopupButton { variant: "filled"; symbol: "open_in_new"; label: "Open dashboard" }
            }
        }
    }

    GallerySpecimen {
        name: "PopupFrame"
        note: "The bar's popup: a layer window under its pill on the bar, one open at a time, pinned by a click. "
            + "Here its pill and its frame are built but never opened, "
            + "as the window would open under the bar and take the bar's open popup; its card is laid out in place in each style."
        GalleryState {
            label: "its pill and frame"
            Column {
                spacing: Appearance.sizes.popupMargin
                BarPill {
                    id: framePill
                    implicitWidth: Appearance.sizes.barHeight
                    implicitHeight: Appearance.sizes.barHeight
                    MaterialSymbol { anchors.centerIn: parent; text: "dns"; iconSize: Appearance.font.pixelSize.larger; color: Tokens.color.onSurfaceVariant }
                }
                PopupFrame {
                    id: frame
                    hoverTarget: framePill
                    Loader { sourceComponent: cardContent }
                }
            }
        }
        Repeater {
            model: [{name: "Card", style: PopupFrame.Card}, {name: "Compact", style: PopupFrame.Compact}, {name: "Glance", style: PopupFrame.Glance}]
            delegate: GalleryState {
                id: styled
                required property var modelData
                label: styled.modelData.name + ", in place"
                Rectangle {
                    readonly property int popupStyle: styled.modelData.style
                    readonly property bool panelInsetsContent: true
                    implicitWidth: card.implicitWidth + 2 * Appearance.sizes.popupMargin
                    implicitHeight: card.implicitHeight + 2 * Appearance.sizes.popupMargin
                    width: implicitWidth
                    height: implicitHeight
                    color: Tokens.color.surfaceContainer
                    radius: Tokens.shape.largeIncreased
                    border.width: 1
                    border.color: Tokens.color.cardEdge
                    Loader {
                        id: card
                        x: Appearance.sizes.popupMargin
                        y: Appearance.sizes.popupMargin
                        sourceComponent: cardContent
                    }
                }
            }
        }
    }
}
