import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

// The live component gallery (DESIGN.md, "Components"): every shared component in its variants and states, in a window
// of its own. `qs ipc call gallery open`, `close` or `toggle`; `jump <name>` opens it on a page or a component (for a
// screenshot), and `sections` lists the names it takes.
Scope {
    id: root
    property bool shown: false
    readonly property var window: loader.item
    function open() { root.shown = true; }
    function close() { root.shown = false; }
    function toggle() { root.shown = !root.shown; }
    readonly property var content: loader.item?.content ?? null
    // Opens the gallery on a section; a name it doesn't take leaves it as it was, shut if it was.
    function jump(name) {
        const wasShown = root.shown;
        root.shown = true;
        const answer = root.content.jump(name);
        if (!answer.startsWith("Showing"))
            root.shown = wasShown;
        return answer;
    }
    function sections() {
        const wasShown = root.shown;
        root.shown = true;
        const names = root.content.sectionNames();
        root.shown = wasShown;
        return names;
    }

    LazyLoader {
        id: loader
        active: root.shown
        component: FloatingWindow {
            title: "Component gallery"
            implicitWidth: 1280
            implicitHeight: 900
            color: Tokens.color.background
            onVisibleChanged: if (!visible) root.shown = false;
            readonly property alias content: content
            GalleryContent {
                id: content
                anchors.fill: parent
            }
        }
    }

    IpcHandler {
        target: "gallery"
        function open(): void { root.open(); }
        function close(): void { root.close(); }
        function toggle(): void { root.toggle(); }
        function jump(name: string): string { return root.jump(name); }
        function sections(): string { return root.sections().join("\n"); }
    }
}
