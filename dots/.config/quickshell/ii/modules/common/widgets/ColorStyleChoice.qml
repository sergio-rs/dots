import QtQuick
import Quickshell
import Quickshell.Io
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

// How the shell's colours are made from the wallpaper (matugen's scheme types), each beside the colours it makes of the
// present one, or of the accent colour picked in the launcher.
ContentSubsection {
    id: root
    title: Translation.tr("Color style")
    keywords: Translation.tr("palette, accent, theme")
    tooltip: Translation.tr("How the shell's colors are made from the wallpaper. Auto picks one to suit it")

    readonly property string wallpaper: {
        const background = Config.options.background;
        return FileUtils.trimFileProtocol(/\.(mp4|webm|mkv|avi|mov)$/i.test(background.wallpaperPath) ? background.thumbnailPath : background.wallpaperPath);
    }
    readonly property list<string> asked: [root.wallpaper, Config.options.appearance.palette.accentColor]
    property var made: ({}) // By style: its primary, secondary and tertiary, each { dark, light }
    onAskedChanged: Qt.callLater(root.ask)

    function ask() {
        maker.running = false;
        maker.command = [Quickshell.shellPath("scripts/colors/scheme_swatches.sh"), ...root.asked];
        maker.running = true;
    }

    Process {
        id: maker
        stdout: StdioCollector {
            onStreamFinished: if (text.length > 0) root.made = JSON.parse(text)
        }
    }

    ConfigSelectionArray {
        currentValue: Config.options.appearance.palette.type
        onSelected: newValue => {
            Config.options.appearance.palette.type = newValue;
            Quickshell.execDetached(["bash", "-c", `${Directories.wallpaperSwitchScriptPath} --noswitch`]);
        }
        swatches: Object.keys(root.made).reduce((all, type) => {
            all[type] = root.made[type].map(color => Tokens.dark ? color.dark : color.light);
            return all;
        }, {})
        options: [
            {
                displayName: Translation.tr("Auto"),
                value: "auto"
            },
            {
                displayName: Translation.tr("Content"),
                value: "scheme-content"
            },
            {
                displayName: Translation.tr("Expressive"),
                value: "scheme-expressive"
            },
            {
                displayName: Translation.tr("Fidelity"),
                value: "scheme-fidelity"
            },
            {
                displayName: Translation.tr("Fruit Salad"),
                value: "scheme-fruit-salad"
            },
            {
                displayName: Translation.tr("Monochrome"),
                value: "scheme-monochrome"
            },
            {
                displayName: Translation.tr("Neutral"),
                value: "scheme-neutral"
            },
            {
                displayName: Translation.tr("Rainbow"),
                value: "scheme-rainbow"
            },
            {
                displayName: Translation.tr("Tonal Spot"),
                value: "scheme-tonal-spot"
            }
        ]
    }
}
