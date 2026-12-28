import qs.modules.common
import QtQuick

// Readings of a day as a line, the oldest at the left (HomeAssistant.trend): scaled to its own range, or to `floor` and
// `ceiling` where given (a percentage), broken
// where it had no reading (a reading alone between two gaps is a dot), with a faint line across at `threshold` (its
// entry's `high`) while that falls within the range. With fewer than two readings it shows nothing. No motion: it
// redraws when new readings come.
Canvas {
    id: root
    property var values: []
    property real threshold: NaN
    property color color: Tokens.color.primary
    readonly property var readings: root.values.filter(value => typeof value === "number")
    property real floor: NaN
    property real ceiling: NaN
    readonly property real low: Math.min(...root.readings, ...[root.floor].filter(value => !isNaN(value)))
    readonly property real high: Math.max(...root.readings, ...[root.ceiling].filter(value => !isNaN(value)))

    visible: root.readings.length >= 2
    implicitWidth: Appearance.sizes.trendWidth
    implicitHeight: Appearance.sizes.trendHeight

    onValuesChanged: root.requestPaint()
    onThresholdChanged: root.requestPaint()
    onColorChanged: root.requestPaint()
    onWidthChanged: root.requestPaint()
    onHeightChanged: root.requestPaint()
    onVisibleChanged: root.requestPaint()
    onPaint: {
        const ctx = getContext("2d");
        ctx.clearRect(0, 0, root.width, root.height);
        if (!root.visible)
            return;
        const stroke = Appearance.sizes.trendStroke;
        const span = root.high - root.low;
        const x = index => index * root.width / Math.max(1, root.values.length - 1);
        const y = value => span > 0 ? stroke / 2 + (root.high - value) / span * (root.height - stroke) : root.height / 2;
        const has = index => typeof root.values[index] === "number";
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        if (root.threshold > root.low && root.threshold < root.high) {
            ctx.strokeStyle = Tokens.color.outlineVariant;
            ctx.lineWidth = stroke / 2;
            ctx.beginPath();
            ctx.moveTo(0, y(root.threshold));
            ctx.lineTo(root.width, y(root.threshold));
            ctx.stroke();
        }
        ctx.strokeStyle = root.color;
        ctx.fillStyle = root.color;
        ctx.lineWidth = stroke;
        ctx.beginPath();
        root.values.forEach((value, index) => {
            if (!has(index))
                return;
            if (has(index - 1))
                ctx.lineTo(x(index), y(value));
            else
                ctx.moveTo(x(index), y(value));
        });
        ctx.stroke();
        root.values.forEach((value, index) => {
            if (has(index) && !has(index - 1) && !has(index + 1)) {
                ctx.beginPath();
                ctx.arc(x(index), y(value), stroke / 2, 0, 2 * Math.PI);
                ctx.fill();
            }
        });
    }
}
