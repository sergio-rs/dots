import qs.modules.common
import QtQuick

// A check's beats as a strip of bars, the oldest at the left (homeserver.py's strips: a letter each). What is wrong stands
// out by its height as well as its colour: down is a full bar in red, a retry a shorter one in amber, what was fine a low
// one with no colour, and a time with no beat a dot. Fewer `cells` than letters: each says its worst.
Canvas {
    id: root
    property string strip
    property int cells: root.strip.length
    readonly property var letters: Array.from({ length: root.cells }, (_, cell) => {
        const own = root.strip.slice(Math.floor(cell * root.strip.length / root.cells), Math.floor((cell + 1) * root.strip.length / root.cells));
        return ["d", "p", "m", "u"].find(letter => own.includes(letter)) ?? "-";
    })
    readonly property var bars: ({
        d: [1, Tokens.color.error],
        p: [0.75, Tokens.color.warning],
        m: [0.4, Tokens.color.outlineVariant],
        u: [0.4, Tokens.color.outline],
        "-": [0.1, Tokens.color.outlineVariant]
    })

    implicitWidth: Appearance.sizes.historyStripWidth
    implicitHeight: Appearance.sizes.trendHeight

    onLettersChanged: root.requestPaint()
    onBarsChanged: root.requestPaint()
    onWidthChanged: root.requestPaint()
    onVisibleChanged: root.requestPaint()
    onPaint: {
        const ctx = getContext("2d");
        ctx.clearRect(0, 0, root.width, root.height);
        const step = (root.width + 1) / Math.max(1, root.letters.length);
        root.letters.forEach((letter, index) => {
            const [share, color] = root.bars[letter];
            const left = Math.round(index * step);
            ctx.fillStyle = color;
            ctx.fillRect(left, root.height * (1 - share) / 2, Math.round((index + 1) * step) - left - 1, root.height * share);
        });
    }
}
