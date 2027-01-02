pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.services
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Services.Mpris

// The shell's player, as Android 17's media card (the Pixel's shade): the cover fills the card under a dark scrim, with
// what plays (the app's mark, and on the right where it plays from: the playlist or set, or the player's name) on top,
// the title, artist and time with the big play button as a pill on the right, and along the bottom previous, end-4's
// wavy slider, next, a heart for a song of their library (Liked songs), shuffle and repeat; its colours come from the cover. A chip to step to another
// player shows while there are several. In the Music tab the where-from chip opens Up next (queueChip). It takes the width it is given (the music card's, the Music tab's).
// The shell's own player (Music) is driven through Music: its cover comes from Navidrome, and in a DJ
// set previous and next step between the set's tracks.
// With nothing playing it is one row (PopupRow): what the shell's own player played last and how far in, which a click
// carries on with, or that nothing plays. A track starting grows the row into the player and the last one ending folds it back, in one motion on
// `resize`: its plate goes from one height to the other, clipping the player, which is laid out whole from the start, as
// the two crossfade.
Item {
    id: root
    // The player on show (MprisController.activePlayer): its controls. What it plays, and whether it does, is read from
    // MprisController, which holds them still between two songs and shows a click at once.
    property MprisPlayer player
    readonly property bool hasTrack: MprisController.track.trackTitle.length > 0
    readonly property var live: {
        const track = MprisController.track, ours = Music.owns(track);
        return { track: track, ours: ours, set: ours && Music.set !== null, song: ours ? Music.current : null,
            from: ours && (Music.source?.name ?? "").length > 0 ? Music.source.name : root.player?.identity ?? "",
            seeks: root.player?.canSeek ?? false, shuffles: root.player?.shuffleSupported ?? false, loops: root.player?.loopSupported ?? false };
    }
    // What the player shows: that, or the last one's as it folds, so what goes is the song and not an empty player. The
    // shell's own mpv can be gone a moment before MPRIS says so
    property var showing: root.live
    onLiveChanged: {
        const ended = root.showing?.ours && !Music.playing && root.live.track === root.showing.track;
        if (root.live.track.trackTitle.length > 0 && !ended)
            root.showing = root.live;
    }
    readonly property var track: root.showing.track
    readonly property bool ours: root.showing.ours
    // The track's length, and how far through it is on the shell's one clock. Without a length (mpv sends a new
    // track's a moment after its title) Quickshell's length is the position itself, so the fill ran ahead, then
    // back to 0, and the total showed the last track's place.
    readonly property real length: root.track.length
    property real position: 0
    function readPosition() { // Left where it was with no player, so the time doesn't go to 0 as the player folds
        if (MprisController.activePlayer)
            root.position = MprisController.position;
    }
    Connections {
        target: MprisController
        function onPositionChanged() { root.readPosition(); }
    }
    readonly property real fraction: root.length > 0 ? root.position / Math.max(1, root.length) : 0

    readonly property real coverSize: Appearance.sizes.mediaCardWidth // Fetched for the card's width
    // Where it plays from, on the card's top right: Music's playlist or set, else the player's own name
    readonly property string from: root.showing.from
    // That chip a button while the shell's own player plays, asking for what comes next (the Music tab's Up next)
    property bool queueChip: false
    property bool keyPinned: false // At the lists' foot, not one of their rows: End goes to their last (KeyNav.endRow)
    signal queueRequested()
    readonly property bool popupSettled: false // What comes and goes here fades with the player, not on its own

    // The player, or the row. Open while there is a track, and between two of the shell's own: its mpv runs on while one
    // gives way to the next, whatever MPRIS says, and is gone when its queue ends
    property bool open: false
    function settle() {
        if (root.open === root.hasTrack || !root.hasTrack && Music.playing)
            return;
        const keys = KeyNav.shown && KeyNav.within(root.Window.activeFocusItem, root);
        root.open = root.hasTrack;
        if (keys) // They stay on it as one gives way to the other
            Qt.callLater(() => KeyNav.focus(root.open ? playButton : idleRow.plate));
    }
    onHasTrackChanged: root.settle()
    Connections {
        target: Music
        function onPlayingChanged() { root.settle(); }
    }
    readonly property real playerHeight: layout.implicitHeight + 2 * Appearance.sizes.popupMargin
    readonly property real restHeight: root.open ? root.playerHeight : idle.implicitHeight
    property bool eases: true
    property bool built: false
    readonly property bool atOnce: !root.built || KeyNav.drives(root) // Made with a song on, and as any action from the keyboard
    property real grown: root.open ? 1 : 0
    Behavior on grown {
        enabled: root.eases && !root.atOnce
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    property real shown: root.open ? 1 : 0 // The player's opacity over the row's
    Behavior on shown {
        enabled: !root.atOnce
        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
    }
    readonly property real drawnHeight: idle.implicitHeight + (root.playerHeight - idle.implicitHeight) * root.grown
    // In a card, whose own edge eases over content laid out where it ends up (PopupFrame.animateChanges), it takes its
    // height at once too, and what is under it eases to its place, so there is one motion, not the card's after its own:
    // `lag` is how much of the change is left (from -1 as it grows, from 1 as it folds, to 0), `growth` its height
    property bool heightAtOnce: false
    readonly property real lag: root.grown - (root.open ? 1 : 0)
    readonly property real growth: root.playerHeight - idle.implicitHeight
    implicitWidth: Appearance.sizes.mediaCardWidth
    implicitHeight: root.heightAtOnce ? root.restHeight : root.drawnHeight

    // The cover, also for a player already playing as it opens
    CoverArt {
        id: cover
        player: root.track
        size: root.coverSize
    }
    readonly property string art: cover.art
    // A track with no cover: not one still on its way, whose art is "" meanwhile
    readonly property bool coverless: root.art.length === 0 && !cover.fetching
    ColorQuantizer {
        id: quantizer
        source: root.art
        depth: 0
        rescaleSize: 1
    }
    // The card's colour keeps the last cover's until the next one's is worked out, then eases to it; the first lands
    // at once, as the card opens. Only the cover's own colour is held, so a change of theme still shows at once.
    property color heldColour: "transparent"
    property bool coloured: false
    property color coverColor: root.coverless || root.heldColour.a === 0 ? Tokens.color.secondaryContainer
        : ColorUtils.mix(root.heldColour, Tokens.color.primaryContainer, 0.8)
    Connections {
        target: quantizer
        function onColorsChanged() {
            if (root.art.length > 0 && quantizer.colors.length > 0) {
                root.heldColour = quantizer.colors[0];
                Qt.callLater(() => root.coloured = true);
            }
        }
    }
    Behavior on coverColor {
        enabled: root.coloured
        animation: Tokens.motion.standard.defaultEffects.colorAnimation.createObject(this)
    }
    property QtObject tint: AdaptedMaterialScheme {
        color: root.coverColor
    }

    // Two covers, so the next comes in over the last rather than after a blank, in a fixed order (coverB over coverA:
    // a cover raised over the scrim, or restacked inside the card's mask, was drawn narrower than the card on the GPU).
    // The next loads unseen, and once it's ready the two crossfade (standard.defaultEffects): coming in on top it fades
    // in over the one shown; coming in underneath, it's there at once and the one shown fades off it. A track with no
    // cover fades the one shown out to the card's colour (exit).
    property Image shownCover: coverA
    readonly property Image nextCover: root.shownCover === coverA ? coverB : coverA
    property Image incoming: null // The next while it comes in
    property real progress: 0 // Of the cover coming in
    property real shownLevel: 0 // Of the one shown: none yet, and falls as a track with no cover fades it out
    function opacityOf(image) {
        if (root.incoming === coverB) // On top: it fades in over the one shown
            return image === coverB ? root.progress : root.shownLevel;
        if (root.incoming === coverA) // Underneath: whole at once (or fading in from nothing), the one shown fading off it
            return image === coverA ? (root.shownLevel < 1 ? root.progress : 1) : root.shownLevel * (1 - root.progress);
        return image === root.shownCover ? root.shownLevel : 0;
    }
    function takeArt() {
        if (coverIn.running)
            return; // A cover coming in finishes first, then the newest comes in over it (coverIn's onFinished)
        if (root.art.length > 0) {
            coverOut.stop();
            if (String(root.shownCover.source) === root.art && root.shownCover.status === Image.Ready) {
                root.shownLevel = 1; // The one shown is it already
                return;
            }
            root.nextCover.source = root.art;
            if (root.nextCover.status === Image.Ready)
                root.coverReady(root.nextCover);
        } else if (root.coverless) {
            coverOut.restart();
        }
    }
    function coverReady(image) {
        if (image !== root.nextCover || String(image.source) !== root.art || coverIn.running)
            return;
        root.progress = 0;
        root.incoming = image;
        coverIn.restart();
    }
    onArtChanged: root.takeArt()
    onCoverlessChanged: root.takeArt()
    Component.onCompleted: {
        root.showing = root.live; // Its own from here on: what goes stays
        root.readPosition();
        root.settle();
        root.built = true;
        root.takeArt();
    }
    NumberAnimation {
        id: coverIn
        target: root
        property: "progress"
        from: 0
        to: 1
        duration: Tokens.motion.standard.defaultEffects.duration
        easing.type: Tokens.motion.standard.defaultEffects.type
        easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
        onFinished: {
            root.shownCover = root.incoming;
            root.shownLevel = 1;
            root.incoming = null;
            root.takeArt(); // The track may have moved on meanwhile
        }
    }
    NumberAnimation {
        id: coverOut
        target: root
        property: "shownLevel"
        to: 0
        duration: Tokens.motion.exit.duration
        easing.type: Tokens.motion.exit.type
        easing.bezierCurve: Tokens.motion.exit.bezierCurve
    }
    component Cover: Image { // StyledImage's setup, as the single cover had, with the crossfade's opacity
        anchors.left: parent.left
        anchors.right: parent.right
        height: root.playerHeight // Not the plate's, which would read the picture again at each height on its way
        fillMode: Image.PreserveAspectCrop
        cache: false
        asynchronous: true
        retainWhileLoading: true
        opacity: root.opacityOf(this)
        visible: opacity > 0
        sourceSize: Qt.size(width * (QsWindow.window?.devicePixelRatio ?? 1), height * (QsWindow.window?.devicePixelRatio ?? 1))
        onStatusChanged: if (status === Image.Ready) root.coverReady(this)
    }

    component IconButton: PopupButton { // The shared icon button in the cover's colours
        variant: "icon"
        symbolFilled: true
        scheme: root.tint
    }

    Rectangle { // What is behind the two as they crossfade, so the card never shows through them
        visible: root.shown > 0 && root.shown < 1
        width: root.width
        height: root.drawnHeight
        radius: Tokens.shape.largeIncreased
        color: Tokens.color.surfaceContainerHigh
    }

    Rectangle { // Android's media card: the cover edge to edge, under a scrim that keeps the text readable
        id: background
        width: root.width
        height: root.drawnHeight
        opacity: root.shown
        visible: opacity > 0
        radius: Tokens.shape.largeIncreased
        color: ColorUtils.applyAlpha(root.tint.colLayer0, 1)
        layer.enabled: true
        layer.effect: OpacityMask {
            maskSource: Rectangle {
                width: background.width
                height: background.height
                radius: background.radius
            }
        }
        Cover {
            id: coverA
            objectName: "cover"
        }
        Cover {
            id: coverB
            objectName: "cover"
        }
        Rectangle {
            objectName: "scrim"
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: ColorUtils.transparentize(root.tint.colLayer0, 0.12) }
                GradientStop { position: 1; color: ColorUtils.transparentize(root.tint.colLayer0, 0.45) }
            }
        }
    }

    Item {
        objectName: "playing"
        width: root.width
        height: root.drawnHeight
        clip: root.grown < 1 // Only on its way, so a focus ring past an edge is whole once it's there
        opacity: root.shown
        visible: opacity > 0
        enabled: root.open
        ColumnLayout {
            id: layout
            x: Appearance.sizes.popupMargin
            y: Appearance.sizes.popupMargin
            width: root.width - 2 * Appearance.sizes.popupMargin
            spacing: Appearance.sizes.sectionTitleGap

            RowLayout { // What plays and where from
                Layout.fillWidth: true
                spacing: Appearance.sizes.sectionItemSpacing
                Rectangle {
                    implicitWidth: Appearance.sizes.mediaAppMarkSize
                    implicitHeight: Appearance.sizes.mediaAppMarkSize
                    radius: height / 2
                    color: root.tint.colOnLayer0
                    MaterialSymbol {
                        anchors.centerIn: parent
                        text: "music_note"
                        iconSize: Appearance.font.pixelSize.normal
                        fill: 1
                        color: root.tint.colLayer0
                    }
                }
                Item {
                    Layout.fillWidth: true
                }
                PopupChip {
                    objectName: "fromChip"
                    kind: "assist"
                    visible: root.from.length > 0 && MprisController.players.length <= 1
                    Layout.maximumWidth: layout.width / 2
                    scheme: root.tint
                    symbol: root.showing.set ? "album" : "queue_music"
                    label: root.from
                    enabled: root.queueChip && root.ours
                    onClicked: root.queueRequested()
                }
                PopupChip { // Several players: this one's name, and a tap steps to the next
                    objectName: "playerChip"
                    kind: "assist"
                    visible: MprisController.players.length > 1
                    Layout.maximumWidth: layout.width / 2
                    scheme: root.tint
                    symbol: "swap_horiz"
                    label: root.from
                    onClicked: {
                        const players = MprisController.players;
                        MprisController.pick(players[(players.indexOf(root.player) + 1) % players.length]);
                    }
                }
            }

            RowLayout { // The track, and the play button as Android's pill
                Layout.fillWidth: true
                spacing: Appearance.sizes.popupMargin
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: Appearance.sizes.captionMetaGap
                    StyledText { // A new track's title and artist fade in where they are
                        id: title
                        objectName: "title"
                        Layout.fillWidth: true
                        font.pixelSize: Appearance.font.pixelSize.large
                        font.weight: Font.Medium
                        color: root.tint.colOnLayer0
                        elide: Text.ElideRight
                        text: StringUtils.cleanMusicTitle(root.track.trackTitle)
                        onTextChanged: titleIn.restart()
                        FadeIn {
                            id: titleIn
                            target: title
                        }
                    }
                    StyledText {
                        id: artist
                        objectName: "artist"
                        Layout.fillWidth: true
                        font.pixelSize: Appearance.font.pixelSize.summary
                        color: root.tint.colSubtext
                        elide: Text.ElideRight
                        text: root.track.trackArtist || Translation.tr("Unknown artist")
                        onTextChanged: artistIn.restart()
                        FadeIn {
                            id: artistIn
                            target: artist
                        }
                    }
                    StyledText { // Where the track is, as the slider below has no times of its own
                        objectName: "time"
                        font.pixelSize: Appearance.font.pixelSize.smallie
                        font.features: { "tnum": 1 }
                        color: root.tint.colSubtext
                        text: StringUtils.friendlyTimeForSeconds(root.position) + " / " + StringUtils.friendlyTimeForSeconds(root.length)
                    }
                }
                RippleButton { // Android's play button: a pill in the cover's light colour, rounder while paused
                    id: playButton
                    objectName: "playButton"
                    Accessible.name: MprisController.isPlaying ? Translation.tr("Pause") : Translation.tr("Play")
                    // The player the press began on: another that takes the place under the pointer doesn't get the click
                    property MprisPlayer aimedAt
                    onDownChanged: {
                        if (playButton.down)
                            playButton.aimedAt = root.player;
                        else
                            Qt.callLater(() => playButton.aimedAt = null); // The click comes first
                    }
                    enabled: root.hasTrack
                    implicitWidth: Appearance.sizes.mediaPlayButtonWidth
                    implicitHeight: Appearance.sizes.mediaPlayButtonHeight
                    buttonRadius: MprisController.isPlaying ? Tokens.shape.large : implicitHeight / 2
                    Behavior on buttonRadius { // Morphs between the two, as the Pixel's does
                        animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                    }
                    colBackground: root.tint.colPrimary
                    colBackgroundHover: root.tint.colPrimaryHover
                    colBackgroundActive: root.tint.colPrimaryActive
                    onClicked: MprisController.togglePlaying(playButton.aimedAt ?? root.player)
                    contentItem: MaterialSymbol {
                        horizontalAlignment: Text.AlignHCenter
                        iconSize: Appearance.font.pixelSize.huge
                        fill: 1
                        color: root.tint.colOnPrimary
                        text: MprisController.isPlaying ? "pause" : "play_arrow"
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Appearance.sizes.sectionItemSpacing
                IconButton {
                    symbol: "skip_previous"
                    tip: Translation.tr("Previous")
                    onClicked: root.ours ? Music.previous() : root.player?.previous()
                }
                Item { // end-4's wavy slider, or his progress bar when the player can't seek
                    Layout.fillWidth: true
                    implicitHeight: Math.max(slider.implicitHeight, progress.implicitHeight)
                    StyledSlider {
                        id: slider
                        objectName: "slider"
                        Accessible.name: Translation.tr("Position")
                        visible: root.showing.seeks
                        anchors.fill: parent
                        configuration: StyledSlider.Configuration.Wavy
                        animateWave: MprisController.isPlaying
                        highlightColor: root.tint.colPrimary
                        trackColor: root.tint.colSecondaryContainer
                        handleColor: root.tint.colPrimary
                        Binding on value { // Held, it follows the pointer, not the clock
                            when: !slider.pressed
                            value: root.fraction
                            restoreMode: Binding.RestoreNone
                        }
                        onMoved: if (root.length > 0) root.player.position = value * root.length
                        focusRing.targetRadius: Tokens.shape.medium
                    }
                    StyledProgressBar {
                        id: progress
                        visible: !slider.visible
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width
                        wavy: MprisController.isPlaying
                        animatesValue: false // It follows the playback clock, which glides it already
                        highlightColor: root.tint.colPrimary
                        trackColor: root.tint.colSecondaryContainer
                        value: root.fraction
                    }
                }
                IconButton {
                    symbol: "skip_next"
                    tip: Translation.tr("Next")
                    onClicked: root.ours ? Music.next() : root.player?.next()
                }
                IconButton { // A song of their library is liked in place, as a Pixel media card's custom action
                    id: like
                    objectName: "likeButton"
                    readonly property var song: root.showing.song
                    readonly property bool liked: Music.isFavourite(like.song)
                    visible: like.song !== null
                    symbol: "favorite"
                    symbolFilled: like.liked
                    toggled: like.liked
                    tip: like.liked ? Translation.tr("Remove from Liked songs") : Translation.tr("Add to Liked songs")
                    onClicked: Music.star([like.song.id], !like.liked)
                }
                IconButton {
                    visible: root.showing.shuffles
                    symbol: "shuffle"
                    tip: Translation.tr("Shuffle")
                    toggled: root.player?.shuffle ?? false
                    onClicked: root.player.shuffle = !root.player.shuffle
                }
                IconButton {
                    visible: root.showing.loops
                    symbol: root.player?.loopState === MprisLoopState.Track ? "repeat_one" : "repeat"
                    tip: Translation.tr("Repeat")
                    toggled: (root.player?.loopState ?? MprisLoopState.None) !== MprisLoopState.None
                    onClicked: root.player.loopState = root.player.loopState === MprisLoopState.None ? MprisLoopState.Playlist
                        : root.player.loopState === MprisLoopState.Playlist ? MprisLoopState.Track : MprisLoopState.None
                }
            }
        }
    }

    PopupSection { // One row, and so a stop of Tab of its own
        id: idle
        objectName: "idle"
        width: root.width
        opacity: 1 - root.shown
        visible: opacity > 0
        enabled: !root.open
        PopupRow {
            id: idleRow
            objectName: "carryOn"
            property var last: null
            function read() { // What starts doesn't change its words before the player takes over
                if (!Music.playing)
                    idleRow.last = Music.last;
            }
            Component.onCompleted: idleRow.last = Music.last
            Connections {
                target: Music
                function onLastChanged() { idleRow.read(); }
                function onPlayingChanged() { idleRow.read(); }
            }
            readonly property var set: idleRow.last?.set ?? null
            readonly property bool waits: Music.carrying || Music.starting
            tappable: idleRow.last !== null
            muted: !idleRow.tappable
            showChevron: false
            label: idleRow.last === null ? Translation.tr("Nothing playing")
                : idleRow.set ? Translation.tr("Carry on with the %1 set").arg(Music.setName(idleRow.set))
                : Translation.tr("Carry on with %1").arg(idleRow.last.list ? idleRow.last.name : StringUtils.cleanMusicTitle(idleRow.last.title))
            subtitle: {
                const last = idleRow.last;
                if (last === null)
                    return "";
                if (idleRow.set)
                    return [last.place > 0 ? Translation.tr("Track %1 of %2").arg(last.place).arg(last.count) : "",
                        last.at > 0 ? Translation.tr("at %1").arg(StringUtils.friendlyTimeForSeconds(last.at)) : ""].filter(part => part.length > 0).join(" · ");
                return last.list ? Translation.tr("Song %1 of %2").arg(last.place).arg(last.count) : last.artist;
            }
            onTapped: Music.carryOn()
            leading: CoverTile {
                cover: idleRow.last?.cover ?? ""
                icon: idleRow.last === null ? "music_off" : idleRow.set ? "album" : "music_note"
                busy: idleRow.waits
            }
        }
    }
}
