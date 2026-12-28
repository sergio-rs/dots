import QtQuick
import Quickshell
import Quickshell.Widgets

// An icon that shows `fallback` where `preferred` would draw Quickshell's magenta and black placeholder: a tray item
// that publishes neither an icon name nor a pixmap (Stremio Enhanced's Electron one) gets that placeholder, and no
// property says so, so the pixels are read. An icon given by name is looked up instead: the canvas would read it on the
// image loader's thread, which KDE's icon library can't share (IconOrSymbol says why). Until the first check, nothing
// shows rather than the placeholder. With no fallback either it shows nothing, and says so (`empty`), for whoever has a
// symbol to put there.
IconImage {
    id: root
    property string preferred
    property string fallback
    property bool checked: false
    readonly property bool empty: checked && String(source).length === 0

    Canvas {
        id: probe
        readonly property int side: 8 // The placeholder's four quadrants, two pixels each
        width: side
        height: side
        opacity: 0
        onImageLoaded: requestPaint()
        onPaint: {
            const url = root.preferred;
            if (!isImageLoaded(url))
                return;
            const context = getContext("2d");
            context.clearRect(0, 0, side, side);
            context.drawImage(url, 0, 0, side, side);
            const data = context.getImageData(0, 0, side, side).data;
            const at = (x, y) => Array.from({ length: 4 }, (_, i) => data[(y * side + x) * 4 + i]);
            const magenta = c => c[0] > 128 && c[1] < 64 && c[2] > 128 && c[3] > 224;
            const black = c => Math.max(c[0], c[1], c[2]) < 32 && c[3] > 224; // Opaque: a transparent pixel reads as 0, 0, 0
            const far = side - 2;
            const [topLeft, topRight, bottomLeft, bottomRight] = [at(1, 1), at(far, 1), at(1, far), at(far, far)];
            const placeholder = (magenta(topLeft) && black(topRight) && black(bottomLeft) && magenta(bottomRight))
                || (black(topLeft) && magenta(topRight) && magenta(bottomLeft) && black(bottomRight));
            root.source = placeholder ? root.fallback : url;
            root.checked = true;
        }
    }

    // What draws a source that names an icon, "image://icon/<name>[?path=…|?fallback=…]", "" with nothing to draw. One in
    // the app's own folder is drawn by its file: Quickshell finds none there for a name with a dot (org.app.App.tray).
    function drawable(named) {
        const [name, query = ""] = named.split("?");
        const other = query.startsWith("path=") ? `${query.slice(5)}/${name}` : query.replace("fallback=", ""); // A folder of the app's own
        return [name, other].map(icon => icon.length > 0 ? Quickshell.iconPath(icon, true) : "").find(source => source.length > 0) ?? "";
    }
    function check() {
        const themes = "image://icon/";
        if (!root.preferred || root.preferred.startsWith(themes)) {
            root.source = root.drawable(root.preferred.slice(themes.length)) || root.fallback;
            root.checked = true;
            return;
        }
        probe.loadImage(root.preferred);
        probe.requestPaint(); // Already loaded: no imageLoaded comes
    }
    onPreferredChanged: check()
    onFallbackChanged: check() // An app's icon is known only once the desktop entries are read
    Component.onCompleted: check()
}
