import qs.modules.common
import QtQuick

Canvas {
    id: root
    property real amplitudeMultiplier: 0.5
    property real frequency: 6
    property color color: Tokens.color.primary
    property real lineWidth: 4
    property real fullLength: width
    // While true the wave travels, a wavelength a second (Material 3's waveSpeed), on the SpinnerClock's ticks: a
    // frame animation of its own redrew the whole sidebar at the monitor's rate. Reduce motion holds it still.
    property bool running: false
    property real phase: 0
    readonly property bool moving: running && visible && !Tokens.motion.reduced

    ClockUser {
        running: root.moving
        wave: true
    }
    Connections {
        target: SpinnerClock
        enabled: root.moving
        function onTicksChanged() {
            root.phase = 2 * Math.PI * SpinnerClock.seconds;
            root.requestPaint();
        }
    }
    onAmplitudeMultiplierChanged: requestPaint()

    onPaint: {
        var ctx = getContext("2d");
        ctx.clearRect(0, 0, width, height);

        var amplitude = root.lineWidth * root.amplitudeMultiplier;
        var frequency = root.frequency;
        var phase = root.phase;
        var centerY = height / 2;

        ctx.strokeStyle = root.color;
        ctx.lineWidth = root.lineWidth;
        ctx.lineCap = "round";
        ctx.beginPath();
        for (var x = ctx.lineWidth / 2; x <= root.width - ctx.lineWidth / 2; x += 1) {
            var waveY = centerY + amplitude * Math.sin(frequency * 2 * Math.PI * x / root.fullLength + phase);
            if (x === 0)
                ctx.moveTo(x, waveY);
            else
                ctx.lineTo(x, waveY);
        }
        ctx.stroke();
    }
}
