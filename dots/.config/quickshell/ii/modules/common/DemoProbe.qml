pragma Singleton

import qs
import qs.services
import QtQuick
import Quickshell
import Quickshell.Io

// bin/dots demo capture's eyes in the shell, only on a fixture (QS_FIXTURE): where the controls a visitor can press
// are. The windows with such controls add themselves under their layer's namespace (Quickshell's Scope doesn't show
// its children to JavaScript, so they can't be found from the top). `qs ipc call demo hits ReadingBar,StatusPill`
// answers, as JSON, each shown item of those types (or objectNames) in a shown window: its type, its text, its rectangle in its
// window, its corner radius if it has one (what lights on hover: StateSurface, ButtonFill, PillState), and the window's
// namespace, and the pointer's shape over its middle (`cursor`: hand, text or arrow); capture places the window with
// `hyprctl layers`. An item a scrolled list's clip cuts isn't one: it can't
// be pointed at whole. `layer` answers the state layer's colour (Tokens.color.onBackground). `click TYPE` clicks the first
// shown item of that type (TYPE:TEXT, the one with that text), as a visitor would (a pill pins its card), and `closeAll` closes every card and panel.
// `card NAME` pins the card of that name (fork.json's bar.popupStyle key) under its pill, one a pill's row opens too
// (the updates, GitHub), and `sample NAME` gives every service another of the fixture's samples (Fixture.apply).
// `bottom PAGE` shows a page of the right sidebar's box (todo, notifications, calendar), and `closeAll` the calendar again.
// `texts NAMESPACE` answers every text a window draws (not an icon's name): what it says, its box in the window, how
// wide and tall it would draw unclipped, whether it is cut short (`truncated`) and plain text, and the box of the clip it draws
// inside, if any: what tests/break_cards.py reads to find a text that leaves its card or runs under its neighbour.
Singleton {
    id: root
    property var windows: ({})

    function add(namespace, window) {
        if (Fixture.active)
            root.windows[namespace] = window;
    }

    function typeName(node) {
        return String(node).split(/_QML|\(/)[0];
    }

    // The shape an item sets for the pointer, or "" when it sets none: a text field's I-beam (Qt's own, as
    // ToolbarTextField sets none), a MouseArea's or a HoverHandler's shape other than the arrow they start with. A
    // disabled MouseArea's counts too, as it does in Qt
    function shapeOf(node) {
        if ("selectByMouse" in node && "cursorPosition" in node && !node.readOnly)
            return "text";
        const shapes = [node.cursorShape, ...Array.from(node.resources ?? []).map(r => r.cursorShape)];
        for (const shape of shapes)
            if (shape === Qt.PointingHandCursor)
                return "hand";
            else if (shape === Qt.IBeamCursor)
                return "text";
        return "";
    }

    // The pointer's shape at a point of the window, found as Qt finds it: the children over the point from the top of
    // the paint order down (by z, then the later declared), each searched before what holds it, a clipping item's only
    // inside it. "" where nothing there sets one
    function cursorAt(node, window, x, y) {
        if (!node || node.visible === false)
            return "";
        const at = node.mapFromItem(window.contentItem, x, y);
        const inside = at.x >= 0 && at.y >= 0 && at.x < node.width && at.y < node.height;
        if (node.clip && !inside)
            return "";
        const children = Array.from(node.children).map((child, i) => [child, i])
            .sort((a, b) => (b[0].z - a[0].z) || (b[1] - a[1]));
        for (const [child] of children) {
            const shape = root.cursorAt(child, window, x, y);
            if (shape)
                return shape;
        }
        return inside ? root.shapeOf(node) : "";
    }

    function walk(node, namespace, window, types, found, items, clip) {
        if (!node || node.visible === false)
            return;
        const at = node.mapToItem(window.contentItem, 0, 0);
        const rect = [Math.round(at.x), Math.round(at.y), Math.round(node.width), Math.round(node.height)];
        const type = types.includes(root.typeName(node)) ? root.typeName(node) : types.includes(node.objectName) ? node.objectName : "";
        const inside = !clip || rect[0] >= clip[0] - 1 && rect[1] >= clip[1] - 1 && rect[0] + rect[2] <= clip[0] + clip[2] + 1
            && rect[1] + rect[3] <= clip[1] + clip[3] + 1;
        if (node.width > 0 && node.height > 0 && type && inside)
            found.push({type, text: String(node.text || node.buttonText || node.buttonIcon || node.symbol || node.label?.text || node.appToplevel?.appId || ""), namespace, rect,
                radius: typeof node.radius === "number" ? Math.round(node.radius) : undefined, enabled: node.enabled !== false,
                cursor: root.cursorAt(window.contentItem, window, rect[0] + rect[2] / 2, rect[1] + rect[3] / 2), item: items ? node : undefined});
        if (node.clip) { // What it holds shows only inside it, as far as a clip round it lets it
            const x = Math.max(rect[0], clip?.[0] ?? rect[0]), y = Math.max(rect[1], clip?.[1] ?? rect[1]);
            clip = [x, y, Math.min(rect[0] + rect[2], clip ? clip[0] + clip[2] : Infinity) - x,
                Math.min(rect[1] + rect[3], clip ? clip[1] + clip[3] : Infinity) - y];
        }
        for (let i = 0; i < node.children.length; i++)
            root.walk(node.children[i], namespace, window, types, found, items, clip);
    }

    function texts(node, window, found, clip) {
        if (!node || node.visible === false || node.opacity === 0)
            return;
        const at = node.mapToItem(window.contentItem, 0, 0);
        const rect = [Math.round(at.x), Math.round(at.y), Math.round(node.width), Math.round(node.height)];
        if (typeof node.text === "string" && node.text.length > 0 && node.iconSize === undefined && "contentWidth" in node)
            found.push({text: node.text.slice(0, 120), rect, painted: [Math.round(node.contentWidth), Math.round(node.contentHeight)],
                truncated: node.truncated === true, plain: node.textFormat === Text.PlainText, clip: clip ?? null});
        if (node.clip) {
            const x = Math.max(rect[0], clip?.[0] ?? rect[0]), y = Math.max(rect[1], clip?.[1] ?? rect[1]);
            clip = [x, y, Math.min(rect[0] + rect[2], clip ? clip[0] + clip[2] : Infinity) - x,
                Math.min(rect[1] + rect[3], clip ? clip[1] + clip[3] : Infinity) - y];
        }
        for (let i = 0; i < node.children.length; i++)
            root.texts(node.children[i], window, found, clip);
    }

    IpcHandler {
        target: "demo"
        enabled: Fixture.active

        function hits(types: string): string {
            const found = [];
            for (const [namespace, window] of Object.entries(root.windows))
                if (window && window.visible)
                    root.walk(window.contentItem, namespace, window, types.split(","), found);
            return JSON.stringify(found);
        }

        function layer(): string {
            return String(Tokens.color.onBackground);
        }

        // TYPE, or TYPE:TEXT for the one with that text (a button's icon name, when it has no text)
        function click(control: string): string {
            const [type, text] = control.split(":");
            const found = [];
            for (const window of Object.values(root.windows))
                if (window && window.visible)
                    root.walk(window.contentItem, "", window, [type], found, true);
            const hit = found.find(h => text === undefined || h.text === text);
            if (!hit)
                return "no " + control;
            hit.item.clicked(null);
            return "clicked " + control;
        }

        // The right sidebar's page below its toggles: its tasks, its notifications (the box folded away), or the calendar
        function bottom(page: string): void {
            Persistent.states.sidebar.bottomGroup.collapsed = page === "notifications";
            Persistent.states.sidebar.bottomGroup.tab = page === "todo" ? 1 : 0;
        }

        function texts(namespace: string): string {
            const found = [];
            const window = root.windows[namespace];
            if (window && window.visible)
                root.texts(window.contentItem, window, found, null);
            return JSON.stringify(found);
        }

        function card(name: string): string {
            const holder = GlobalStates.barCards.find(card => card.parent?.visible && card.made().name === name); // Its name comes with the card
            const popup = holder?.card;
            if (!popup)
                return "no " + name;
            if (!popup.pinned)
                popup.togglePin();
            return "opened " + name;
        }

        function sample(name: string): string {
            if (!Fixture.samples.includes(name))
                return "no " + name;
            Fixture.apply(name);
            return "applied " + name;
        }

        // Where an update stands, for its card and pill: one of FixtureUpdates.states
        function updates(state: string): string {
            return FixtureUpdates.show(state) ? "showing " + state : "no " + state;
        }

        function closeAll(): void {
            for (const popup of GlobalStates.barPopups)
                if (popup.active)
                    popup.forceClose();
            GlobalStates.overviewOpen = false;
            GlobalStates.sessionOpen = false;
            Music.section = "playlists"; // The Music tab as it opens first, for the states after a page of it
            bottom("calendar");
        }
    }
}
