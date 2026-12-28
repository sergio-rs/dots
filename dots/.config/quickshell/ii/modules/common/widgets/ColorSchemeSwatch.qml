import QtQuick
import QtQuick.Shapes
import qs.modules.common

// What a colour style makes of the wallpaper, as Android's picker shows one: a circle with its primary colour over its
// secondary and its tertiary. Until its colours are known it holds its place in a neutral one.
Shape {
    id: root
    property var colors: [] // Primary, secondary, tertiary
    implicitWidth: Appearance.sizes.schemeSwatchSize
    implicitHeight: Appearance.sizes.schemeSwatchSize
    preferredRendererType: Shape.CurveRenderer

    component Slice: ShapePath {
        id: slice
        required property int index
        required property real from
        required property real sweep
        strokeWidth: -1
        fillColor: root.colors[slice.index] ?? Tokens.color.surfaceContainerHighest
        startX: root.width / 2
        startY: root.height / 2
        PathAngleArc {
            moveToStart: false
            centerX: root.width / 2
            centerY: root.height / 2
            radiusX: root.width / 2
            radiusY: root.height / 2
            startAngle: slice.from
            sweepAngle: slice.sweep
        }
    }

    Slice {
        index: 0
        from: 180
        sweep: 180
    }
    Slice {
        index: 1
        from: 90
        sweep: 90
    }
    Slice {
        index: 2
        from: 0
        sweep: 90
    }
}
