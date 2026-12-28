import qs.modules.common
import QtQuick
import QtQuick.Controls

// Material 3's linear indeterminate progress indicator (androidx's LinearProgressIndicator): two bars run along the
// track in turn, each head and tail on a curve of its own over a 1.8 s cycle, with StyledProgressBar's 4 px track,
// height and gap either side of a bar. Drawn on the SpinnerClock's ticks (60 a second while it shows) rather than
// a frame animation of its own; Reduce motion holds the first bar still mid-track, as a loop holds still.
ProgressBar {
    id: root
    indeterminate: true

    property real valueBarHeight: 4
    property real valueBarGap: 4
    property color highlightColor: Tokens.color.primary
    property color trackColor: Tokens.color.secondaryContainer
    property bool showTrack: true

    readonly property bool moving: visible && !Tokens.motion.reduced
    ClockUser {
        running: root.moving
        fast: true
    }
    readonly property real cycleMs: 1800
    readonly property real ms: root.moving ? (SpinnerClock.seconds * 1000) % root.cycleMs : 600

    // A CSS-style cubic bezier from (0, 0) to (1, 1) through (x1, y1) and (x2, y2), at x = t.
    function ease(x1, y1, x2, y2, t) {
        let lo = 0, hi = 1, u = t;
        for (let i = 0; i < 20; i++) {
            const x = 3 * (1 - u) * (1 - u) * u * x1 + 3 * (1 - u) * u * u * x2 + u * u * u;
            if (x < t)
                lo = u;
            else
                hi = u;
            u = (lo + hi) / 2;
        }
        return 3 * (1 - u) * (1 - u) * u * y1 + 3 * (1 - u) * u * u * y2 + u * u * u;
    }
    function along(delay, duration, x1, y1, x2, y2) {
        const t = Math.min(Math.max((root.ms - delay) / duration, 0), 1);
        return root.ease(x1, y1, x2, y2, t);
    }
    // Each bar as [tail, head], 0 to 1 along the track.
    readonly property var bars: [
        [root.along(333, 850, 0.4, 0, 1, 1), root.along(0, 750, 0.2, 0, 0.8, 1)],
        [root.along(1267, 533, 0.1, 0, 0.45, 1), root.along(1000, 567, 0, 0, 0.65, 1)]
    ]
    // The bars in px, left to right, and the track in the room the bars and their gaps leave.
    readonly property var shown: root.bars.map(b => ({ x: b[0] * root.width, w: (b[1] - b[0]) * root.width }))
        .filter(b => b.w > 0.5).sort((a, b) => a.x - b.x)
    readonly property var track: {
        const pieces = [];
        let from = 0;
        for (const b of root.shown) {
            pieces.push({ x: from, w: b.x - root.valueBarGap - from });
            from = b.x + b.w + root.valueBarGap;
        }
        pieces.push({ x: from, w: root.width - from });
        while (pieces.length < 3)
            pieces.push({ x: 0, w: 0 });
        return pieces;
    }

    background: Item {
        implicitHeight: root.valueBarHeight
        implicitWidth: 120
    }
    contentItem: Item {
        implicitHeight: root.valueBarHeight
        Repeater {
            model: 3
            Rectangle {
                required property int index
                readonly property var piece: root.track[index]
                visible: root.showTrack && piece.w > 0
                x: piece.x
                width: Math.max(0, piece.w)
                height: parent.height
                radius: height / 2
                color: root.trackColor
            }
        }
        Repeater {
            model: 2
            Rectangle {
                required property int index
                readonly property var bar: root.shown[index] ?? null
                visible: bar !== null
                x: bar?.x ?? 0
                width: bar?.w ?? 0
                height: parent.height
                radius: height / 2
                color: root.highlightColor
            }
        }
    }
}
