pragma ComponentBehavior: Bound
import QtQuick
import qs.modules.common
import "loading-indicator.js" as Shapes

// Material 3 Expressive's loading indicator (androidx's LoadingIndicator), for a short wait in place of what is on
// its way: seven shapes, each morphing into the next every 650 ms on a bouncy spring and turning a quarter as it
// does, the whole turning once in 4.666 s. Drawn on the SpinnerClock's ticks, as SpinnerRing is, so indicators on
// screen together cost one redraw between them, at the clock's 60 ticks a second while one shows. Reduce motion holds it
// on its first shape, as a loop holds still.
Canvas {
    id: root

    // The box; the shape fills 38/48 of it (LoadingIndicatorTokens' ActiveSize in its ContainerWidth).
    property int implicitSize: 36
    property color color: Tokens.color.primary

    implicitWidth: implicitSize
    implicitHeight: implicitSize

    readonly property real morphSeconds: 0.65
    readonly property real turnSeconds: 4.666
    // The morph's spring (damping 0.6, stiffness 200), 0 to 1 and past it by 9.5% before settling.
    function spring(t) {
        const decay = 0.6 * Math.sqrt(200);
        const ringing = Math.sqrt(200) * Math.sqrt(1 - 0.36);
        return 1 - Math.exp(-decay * t) * (Math.cos(ringing * t) + decay / ringing * Math.sin(ringing * t));
    }

    readonly property bool moving: visible && !Tokens.motion.reduced
    onMovingChanged: requestPaint()

    ClockUser {
        running: root.moving
        fast: true
    }
    Connections {
        target: SpinnerClock
        enabled: root.moving
        function onTicksChanged() { root.requestPaint(); }
    }

    onPaint: {
        const ctx = getContext("2d");
        ctx.reset();
        const seconds = root.moving ? SpinnerClock.seconds : 0;
        const step = Math.floor(seconds / root.morphSeconds);
        const progress = root.spring(seconds - step * root.morphSeconds);
        const turn = 90 * (step + progress) + 360 * (seconds / root.turnSeconds);
        const cubics = Shapes.morphs[step % Shapes.morphs.length].asCubics(Math.min(progress, 1));
        const size = Math.min(width, height) * 38 / 48 * Shapes.fit;
        ctx.translate(width / 2, height / 2);
        ctx.rotate(turn * Math.PI / 180);
        ctx.scale(size, size);
        ctx.translate(-0.5, -0.5);
        ctx.fillStyle = root.color;
        ctx.beginPath();
        ctx.moveTo(cubics[0].anchor0X, cubics[0].anchor0Y);
        for (const c of cubics)
            ctx.bezierCurveTo(c.control0X, c.control0Y, c.control1X, c.control1Y, c.anchor1X, c.anchor1Y);
        ctx.closePath();
        ctx.fill();
    }
}
