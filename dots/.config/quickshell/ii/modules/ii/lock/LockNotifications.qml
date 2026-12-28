import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// The Pixel's compact shelf: the icon of each app with notifications not seen yet and how many, the newest first, and how
// many more apps there are. Nothing the notification brings is shown or said, its icon and its app's name included, as an
// app can send a person's: both come from the installed app it says it's from, and a symbol stands for one that isn't.
RowLayout {
    id: root
    readonly property int most: 5
    property real unit: 1 // LockGlance's
    readonly property real iconSize: Math.round(Appearance.sizes.launcherAppIconSize * root.unit) // As tall as it is, before its icons are there too
    readonly property var apps: {
        DesktopEntries.applications.values; // Read as the shell starts, and again as an app is installed
        const apps = {};
        for (const notification of Notifications.unseen) {
            const entry = root.installed(notification.desktopEntry) ?? root.installed(notification.appName);
            const key = entry?.id ?? `? ${notification.appName}`;
            const app = apps[key] = apps[key] ?? { key, id: entry?.id ?? "", icon: entry?.icon ?? "", name: entry?.name ?? "", count: 0, time: 0 };
            app.count++;
            app.time = Math.max(app.time, notification.time);
        }
        return Object.values(apps).sort((a, b) => b.time - a.time);
    }
    function installed(name) {
        return name.length > 0 ? DesktopEntries.byId(name) ?? DesktopEntries.heuristicLookup(name) : null;
    }
    readonly property bool present: root.apps.length > 0
    readonly property var shown: root.apps.slice(0, root.apps.length > root.most ? root.most - 1 : root.most)
    readonly property string said: JSON.stringify([root.apps.length, root.shown.map(app => [app.id, app.count])]) // As shown: two unknown apps look the same
    spacing: Math.round(Appearance.sizes.dialogSpacing * root.unit)

    Repeater {
        model: ScriptModel {
            values: root.shown.map(app => app.key)
        }
        RowLayout {
            id: app
            required property string modelData
            readonly property var about: root.shown.find(other => other.key === app.modelData) ?? { icon: "", name: "", count: 0 }
            spacing: Math.round(Appearance.sizes.iconTextSpacing * root.unit)
            Accessible.role: Accessible.StaticText
            Accessible.name: StringUtils.spoken([app.about.name, app.about.count === 1 ? Translation.tr("1 notification") : Translation.tr("%1 notifications").arg(app.about.count)])

            NotificationAppIcon {
                implicitSize: root.iconSize
                appIcon: app.about.icon
            }
            StyledText {
                Accessible.ignored: true
                text: app.about.count
                font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
                color: Tokens.color.onSurface
            }
        }
    }
    StyledText {
        visible: root.apps.length > root.shown.length
        text: `+${root.apps.length - root.shown.length}`
        font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
        color: Tokens.color.onSurface
    }
}
