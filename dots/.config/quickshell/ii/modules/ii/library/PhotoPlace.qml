pragma Singleton

import qs.modules.common
import QtQuick
import Quickshell

// Where a photo is drawn on its screen, for its full screen to grow from (Immich.showFull): the whole picture as
// painted, which a tile shows only the middle of (`crop`, the part of its width and height that shows), and the file it
// was decoded from, for the full screen to show while its larger one loads. The panel it's in is anchored to two of the
// screen's edges, its margins from them, and past the bar when it respects what others reserve (the sidebar); a window (the detached sidebar) doesn't know where it is, so it gives null.
Singleton {
    function of(picture, radius) {
        const window = picture?.QsWindow?.window;
        const screen = window?.screen;
        if (!screen || !window.anchors)
            return null;
        const ready = picture.status === Image.Ready && picture.paintedWidth > 0;
        const width = ready ? picture.paintedWidth : picture.width;
        const height = ready ? picture.paintedHeight : picture.height;
        const at = picture.QsWindow.mapFromItem(picture, (picture.width - width) / 2, (picture.height - height) / 2);
        const left = window.anchors.left ? window.margins.left : screen.width - window.margins.right - window.width;
        // A panel as tall as the bar leaves it (the bar takes nothing while it hides)
        const bar = window.exclusionMode === ExclusionMode.Ignore || Config.options.bar.bottom ? 0
            : Math.min(Appearance.sizes.barReservedHeight, Math.max(0, screen.height - window.height));
        const top = window.anchors.top ? bar + window.margins.top : screen.height - window.margins.bottom - window.height;
        return { screen: screen.name, x: left + at.x, y: top + at.y, width, height, radius,
            crop: Qt.size(Math.min(1, picture.width / width), Math.min(1, picture.height / height)),
            file: ready ? String(picture.source) : "", decodeWidth: picture.sourceSize.width };
    }
}
