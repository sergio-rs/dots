pragma Singleton

import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io

/**
 * - Eases fuzzy searching for applications by name
 * - Guesses icon name for window class name
 * - Finds a running process's app (forProcess), a window's (forWindow), and the app something names itself as (forNamed)
 */
Singleton {
    id: root
    property bool sloppySearch: Config.options?.search.sloppy ?? false
    property real scoreThreshold: 0.2
    property var substitutions: ({
        "code-url-handler": "visual-studio-code",
        "Code": "visual-studio-code",
        "gnome-tweaks": "org.gnome.tweaks",
        "pavucontrol-qt": "pavucontrol",
        "wps": "wps-office2019-kprometheus",
        "wpsoffice": "wps-office2019-kprometheus",
        "footclient": "foot",
    })
    property var regexSubstitutions: [
        {
            "regex": /^steam_app_(\d+)$/,
            "replace": "steam_icon_$1"
        },
        {
            "regex": /Minecraft.*/,
            "replace": "minecraft"
        },
        {
            "regex": /.*polkit.*/,
            "replace": "system-lock-screen"
        },
        {
            "regex": /gcr.prompter/,
            "replace": "system-lock-screen"
        }
    ]

    // Deduped list to fix double icons
    readonly property list<DesktopEntry> list: Array.from(DesktopEntries.applications.values)
        .filter((app, index, self) => 
            index === self.findIndex((t) => (
                t.id === app.id
            ))
    )
    
    readonly property var preppedNames: list.map(a => ({
        name: Fuzzy.prepare(`${a.name} `),
        entry: a
    }))

    readonly property var preppedIcons: list.map(a => ({
        name: Fuzzy.prepare(`${a.icon} `),
        entry: a
    }))

    function fuzzyQuery(search: string): var { // Idk why list<DesktopEntry> doesn't work
        if (root.sloppySearch) {
            const results = list.map(obj => ({
                entry: obj,
                score: Levendist.computeScore(obj.name.toLowerCase(), search.toLowerCase())
            })).filter(item => item.score > root.scoreThreshold)
                .sort((a, b) => b.score - a.score)
            return results
                .map(item => item.entry)
        }

        return Fuzzy.go(search, preppedNames, {
            all: true,
            key: "name"
        }).map(r => {
            return r.obj.entry
        });
    }

    // The source of the theme's icon of that name, "" with none. A binding on it follows the apps installed later: the icon
    // theme remembers an icon it didn't find, so it's told to look again (KIconLoader's own signal, which every KDE app hears)
    property int iconsRead: 0
    function iconPath(name) {
        root.iconsRead;
        return Quickshell.iconPath(name, true);
    }
    property string entriesRead
    function entryIds() {
        return root.list.map(entry => entry.id).sort().join();
    }
    Component.onCompleted: root.entriesRead = root.entryIds() // None as the shell starts; all of them after a reload
    Connections {
        target: DesktopEntries
        function onApplicationsChanged() { // Once they're all read: the list changes with each one
            const ids = root.entryIds();
            if (root.entriesRead.length > 0 && ids !== root.entriesRead)
                iconsInstalled.restart();
            root.entriesRead = ids;
        }
    }
    Timer { // An app's entry comes before its icons
        id: iconsInstalled
        interval: 3000
        onTriggered: iconsForget.running = true
    }
    Process { // Once pacman is done, however long it takes, but for a lock left behind
        id: iconsForget
        command: ["sh", "-c", `for _ in $(seq 600); do [ -e /var/lib/pacman/db.lck ] || break; sleep 1; done
            exec dbus-send --session --type=signal /KIconLoader org.kde.KIconLoader.iconChanged int32:0`]
        onExited: iconsForgotten.restart()
    }
    Timer {
        id: iconsForgotten
        interval: 1000
        onTriggered: root.iconsRead++
    }

    // What no desktop entry can say: the session's own processes, which are no app, by the symbol each shows
    readonly property var processSymbols: ({
        "hyprland": "select_window",
        "xwayland": "select_window",
        "qs": "dashboard",
        "quickshell": "dashboard",
    })
    // What starts something else: an entry that runs through one of these isn't that binary's app
    // (scripts/resources/apps.py's interpreters, and the launchers), whatever its version (python3.13, electron43)
    readonly property var runners: ["sh", "bash", "dash", "zsh", "fish", "python", "node", "perl", "ruby", "lua", "bun", "deno", "java", "electron", "flatpak", "steam", "gtk-launch", "xdg-open"]

    // The binary an entry starts, past `env` and what it sets
    function binaryOf(entry) {
        const words = entry.command ?? [];
        let at = 0;
        if (words.length > 0 && words[0].split("/").pop() === "env")
            for (at = 1; at < words.length && (words[at].includes("=") || words[at].startsWith("-")); at++);
        return (words[at] ?? "").split("/").pop();
    }
    // Each binary's entry; of several that start one binary (System Settings and its pages), the one with the plainest command
    readonly property var byBinary: {
        const found = {};
        for (const entry of root.list) {
            const binary = root.binaryOf(entry);
            if (binary.length === 0 || root.runners.includes(binary.replace(/[\d.]+$/, "")))
                continue;
            if (!found[binary] || entry.command.length < found[binary].command.length)
                found[binary] = entry;
        }
        return found;
    }
    // A packaged binary's name without what packaging adds to it (zen-bin, a Nix wrapper's .zen-wrapped)
    function plainBinary(name) {
        return name.replace(/^\./, "").replace(/([-.](bin|wrapped|real))+$/, "");
    }

    // The entry of the app that goes by one of these names, best first: the one with that id or window class, or the
    // one that starts that binary, as named or without what packaging adds
    function entryOf(names) {
        const binaries = root.byBinary; // Read first, so a binding on this follows the entries as they load: byId doesn't say
        for (const name of names.concat(names.map(root.plainBinary))) {
            const entry = DesktopEntries.byId(name) ?? DesktopEntries.heuristicLookup(name) ?? binaries[name] ?? null;
            if (entry)
                return entry;
        }
        return null;
    }

    // A running process as the shell shows it, from the names it goes by, best first (its app scope's id, its
    // executable, the kernel's name for it): { name, icon, symbol }. `name` is its app's, "" with no app; `icon` an
    // icon source that draws, "" with none; `symbol` the Material symbol that stands for it then. An app is the entry
    // with that id or window class, or the one that starts that binary: a process is rarely named as its entry is
    // (zen-bin is zen.desktop's, cryptomator is org.cryptomator.Cryptomator.desktop's).
    function forProcess(names) {
        const given = names.map(name => String(name ?? "").split("/").pop()).filter(name => name.length > 0);
        const known = given.map(name => root.processSymbols[name.toLowerCase()]).find(symbol => symbol);
        const entry = known ? null : root.entryOf(given); // The session's own is no entry's
        return {
            name: entry?.name ?? "",
            icon: entry?.icon ? root.iconPath(entry.icon) : "",
            symbol: known ?? (entry ? "apps" : "terminal"),
        };
    }

    // A window as the shell shows it, from its class (its app id): { entry, name, icon, symbol }, as forProcess says
    // of a process, with the app's `entry` (null with none) to start it by. Name and icon are one entry's. A class no
    // entry knows (a Steam game's, a password prompt's) gets the theme's icon of that name, as end-4's substitutions
    // name it; a window with no class, or one nothing knows, the symbol.
    function forWindow(windowClass) {
        const given = String(windowClass ?? "");
        const entry = given.length > 0 ? root.entryOf([given]) : null;
        const swapped = root.regexSubstitutions.map(swap => given.replace(swap.regex, swap.replace)).find(name => name !== given);
        const themed = entry ? [entry.icon]
            : [root.substitutions[given], root.substitutions[given.toLowerCase()], swapped, given, given.toLowerCase()];
        return {
            entry: entry,
            name: entry?.name ?? "",
            icon: themed.map(name => name ? root.iconPath(name) : "").find(path => path.length > 0) ?? "",
            symbol: "web_asset",
        };
    }

    // An app by what it calls itself where it is no process (a stream's application name, a tray item's title), best
    // first: { name, icon }, as forProcess gives them. Past forProcess's lookup, the entry so named: "Zen Browser" is
    // no id, window class or binary.
    function forNamed(names) {
        const app = root.forProcess(names);
        const called = names.map(name => String(name ?? "").toLowerCase()).filter(name => name.length > 0);
        const entry = app.name ? null : called.map(name => root.list.find(entry => entry.name.toLowerCase() === name)).find(entry => entry);
        return entry ? { name: entry.name, icon: entry.icon ? root.iconPath(entry.icon) : "" } : { name: app.name, icon: app.icon };
    }

    function iconExists(iconName) {
        if (!iconName || iconName.length == 0) return false;
        return (root.iconPath(iconName).length > 0) 
            && !iconName.includes("image-missing");
    }

    function getReverseDomainNameAppName(str) {
        return str.split('.').slice(-1)[0]
    }

    function getKebabNormalizedAppName(str) {
        return str.toLowerCase().replace(/\s+/g, "-");
    }

    function getUndescoreToKebabAppName(str) {
        return str.toLowerCase().replace(/_/g, "-");
    }

    function guessIcon(str) {
        if (!str || str.length == 0) return "image-missing";

        // Quickshell's desktop entry lookup
        const entry = DesktopEntries.byId(str);
        if (entry) return entry.icon;

        // Normal substitutions
        if (substitutions[str]) return substitutions[str];
        if (substitutions[str.toLowerCase()]) return substitutions[str.toLowerCase()];

        // Regex substitutions
        for (let i = 0; i < regexSubstitutions.length; i++) {
            const substitution = regexSubstitutions[i];
            const replacedName = str.replace(
                substitution.regex,
                substitution.replace,
            );
            if (replacedName != str) return replacedName;
        }

        // Icon exists -> return as is
        if (iconExists(str)) return str;


        // Simple guesses
        const lowercased = str.toLowerCase();
        if (iconExists(lowercased)) return lowercased;

        const reverseDomainNameAppName = getReverseDomainNameAppName(str);
        if (iconExists(reverseDomainNameAppName)) return reverseDomainNameAppName;

        const lowercasedDomainNameAppName = reverseDomainNameAppName.toLowerCase();
        if (iconExists(lowercasedDomainNameAppName)) return lowercasedDomainNameAppName;

        const kebabNormalizedGuess = getKebabNormalizedAppName(str);
        if (iconExists(kebabNormalizedGuess)) return kebabNormalizedGuess;

        const undescoreToKebabGuess = getUndescoreToKebabAppName(str);
        if (iconExists(undescoreToKebabGuess)) return undescoreToKebabGuess;

        // Search in desktop entries
        const iconSearchResults = Fuzzy.go(str, preppedIcons, {
            all: true,
            key: "name"
        }).map(r => {
            return r.obj.entry
        });
        if (iconSearchResults.length > 0) {
            const guess = iconSearchResults[0].icon
            if (iconExists(guess)) return guess;
        }

        const nameSearchResults = root.fuzzyQuery(str);
        if (nameSearchResults.length > 0) {
            const guess = nameSearchResults[0].icon
            if (iconExists(guess)) return guess;
        }

        // Quickshell's desktop entry lookup
        const heuristicEntry = DesktopEntries.heuristicLookup(str);
        if (heuristicEntry) return heuristicEntry.icon;

        // Give up
        return "application-x-executable";
    }
}
