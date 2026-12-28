import QtQuick

// One sidebar's opens for SidebarTiming (off unless QS_SIDEBAR_TIMING=1): from what asked for the open to the first
// frame `window` draws, the slide's progress then, and the frames until the slide is in (their shortest and longest
// interval, and how many were over 25 ms).
QtObject {
    id: root
    required property string name
    required property bool open
    required property real progress // The slide's, 1 once in
    property var window: null // The QQuickWindow whose frames are counted

    property real startedAt: 0
    property var frames: []
    property int count: 0

    onOpenChanged: {
        if (!SidebarTiming.enabled || !root.open)
            return;
        const now = Date.now();
        const asked = SidebarTiming.askedAt > 0 && now - SidebarTiming.askedAt < 1000 ? SidebarTiming.askedAt : now;
        SidebarTiming.askedAt = 0;
        root.count = SidebarTiming.opened(root.name);
        root.startedAt = asked;
        root.frames = [];
        SidebarTiming.log(`${root.name} open ${root.count}: asked, sidebar open after ${now - asked} ms`);
    }

    readonly property Connections frameWatch: Connections {
        target: root.window
        enabled: SidebarTiming.enabled
        function onFrameSwapped() {
            if (root.startedAt === 0)
                return;
            const now = Date.now();
            if (root.frames.length === 0)
                SidebarTiming.log(`${root.name} open ${root.count}: first frame ${now - root.startedAt} ms after it was asked, slide at ${root.progress.toFixed(2)}`);
            root.frames.push(now);
            if (root.progress < 1 && root.open)
                return;
            const gaps = root.frames.slice(1).map((at, i) => at - root.frames[i]);
            SidebarTiming.log(`${root.name} open ${root.count}: slide in ${now - root.startedAt} ms after it was asked, ${root.frames.length} frames, `
                + `intervals ${gaps.length > 0 ? Math.min(...gaps) : 0} to ${gaps.length > 0 ? Math.max(...gaps) : 0} ms, ${gaps.filter(gap => gap > 25).length} over 25 ms`
                + (root.open ? "" : " (closed before it was in)"));
            root.startedAt = 0;
        }
    }
}
