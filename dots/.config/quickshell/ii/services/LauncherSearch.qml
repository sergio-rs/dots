pragma Singleton

import qs
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.functions
import QtQuick
import Qt.labs.folderlistmodel
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

Singleton {
    id: root

    property string query: ""
    onQueryChanged: nonAppResultsTimer.restart() // Asked as the query changes, never again as an answer lands

    // The layouts of windows in the results' place (Super+O): what is typed is then theirs (WindowLayouts), with no prefix
    property bool layouts: false
    signal textGiven(string text) // For the field, which SearchBar says back as the query
    function setText(text) {
        root.textGiven(text);
    }
    onLayoutsChanged: root.setText("") // A search in one is none in the other

    // The clipboard is what the query's prefix asks for, and its filter the kind of entry shown ("" for all), which an
    // opening starts without
    readonly property string clipboardPrefix: Config.options.search.prefix.clipboard
    readonly property bool clipboard: !root.layouts && !ShellPicker.inSearch && root.clipboardPrefix !== "" && root.query.startsWith(root.clipboardPrefix)
    readonly property var clipboardKinds: [
        {"key": "", "label": Translation.tr("All"), "none": Translation.tr("No copied items"), "symbol": "content_paste_off"},
        {"key": "text", "label": Translation.tr("Text"), "none": Translation.tr("No copied text"), "symbol": "notes"},
        {"key": "link", "label": Translation.tr("Links"), "none": Translation.tr("No copied links"), "symbol": "link"},
        {"key": "image", "label": Translation.tr("Images"), "none": Translation.tr("No copied images"), "symbol": "image"},
        {"key": "file", "label": Translation.tr("Files"), "none": Translation.tr("No copied files"), "symbol": "draft"}
    ]
    property string clipboardKind: ""
    onClipboardChanged: root.clipboardKind = ""
    Connections {
        target: GlobalStates
        function onOverviewOpenChanged() {
            root.clipboardKind = "";
            if (!GlobalStates.overviewOpen)
                root.layouts = false;
        }
    }
    Connections {
        target: ShellPicker
        function onInSearchChanged() {
            if (ShellPicker.inSearch)
                root.layouts = false; // A script's question is in the launcher now
        }
    }
    function stepClipboardKind(by) { // To the next kind, and round
        const at = root.clipboardKinds.findIndex(kind => kind.key === root.clipboardKind);
        root.clipboardKind = root.clipboardKinds[(at + by + root.clipboardKinds.length) % root.clipboardKinds.length].key;
    }

    function ensurePrefix(prefix) {
        if ([Config.options.search.prefix.action, Config.options.search.prefix.app, Config.options.search.prefix.clipboard, Config.options.search.prefix.emojis, Config.options.search.prefix.math, Config.options.search.prefix.shellCommand, Config.options.search.prefix.webSearch,].some(i => root.query.startsWith(i))) {
            root.query = prefix + root.query.slice(1);
        } else {
            root.query = prefix + root.query;
        }
    }

    // https://specifications.freedesktop.org/menu/latest/category-registry.html
    property list<string> mainRegisteredCategories: ["AudioVideo", "Development", "Education", "Game", "Graphics", "Network", "Office", "Science", "Settings", "System", "Utility"]
    property list<string> appCategories: DesktopEntries.applications.values.reduce((acc, entry) => {
        for (const category of entry.categories) {
            if (!acc.includes(category) && mainRegisteredCategories.includes(category)) {
                acc.push(category);
            }
        }
        return acc;
    }, []).sort()

    // Load user action scripts from ~/.config/illogical-impulse/actions/
    // Uses FolderListModel to auto-reload when scripts are added/removed
    property var userActionScripts: {
        const actions = [];
        for (let i = 0; i < userActionsFolder.count; i++) {
            const fileName = userActionsFolder.get(i, "fileName");
            const filePath = userActionsFolder.get(i, "filePath");
            if (fileName && filePath) {
                const actionName = fileName.replace(/\.[^/.]+$/, ""); // strip extension
                actions.push({
                    action: actionName,
                    execute: ((path) => (args) => {
                        Quickshell.execDetached([path, ...(args ? args.split(" ") : [])]);
                    })(FileUtils.trimFileProtocol(filePath.toString()))
                });
            }
        }
        return actions;
    }

    FolderListModel {
        id: userActionsFolder
        folder: Qt.resolvedUrl(Directories.userActions)
        showDirs: false
        showHidden: false
        sortField: FolderListModel.Name
    }

    property var searchActions: [
        {
            action: "accentcolor",
            execute: args => {
                Quickshell.execDetached([Directories.wallpaperSwitchScriptPath, "--noswitch", "--color", ...(args != '' ? [`${args}`] : [])]);
            }
        },
        {
            action: "dark",
            execute: () => {
                Quickshell.execDetached([Directories.wallpaperSwitchScriptPath, "--mode", "dark", "--noswitch"]);
            }
        },
        {
            action: "light",
            execute: () => {
                Quickshell.execDetached([Directories.wallpaperSwitchScriptPath, "--mode", "light", "--noswitch"]);
            }
        },
        {
            action: "superpaste",
            execute: args => {
                if (!/^(\d+)/.test(args.trim())) {
                    // Invalid if doesn't start with numbers
                    Quickshell.execDetached(["notify-send", Translation.tr("Superpaste"), Translation.tr("Usage: <tt>%1superpaste NUM_OF_ENTRIES[i]</tt>\nSupply <tt>i</tt> when you want images\nExamples:\n<tt>%1superpaste 4i</tt> for the last 4 images\n<tt>%1superpaste 7</tt> for the last 7 entries").arg(Config.options.search.prefix.action), "-a", "Shell"]);
                    return;
                }
                const syntaxMatch = /^(?:(\d+)(i)?)/.exec(args.trim());
                const count = syntaxMatch[1] ? parseInt(syntaxMatch[1]) : 1;
                const isImage = !!syntaxMatch[2];
                Cliphist.superpaste(count, isImage);
            }
        },
        {
            action: "todo",
            execute: args => {
                Vikunja.addTask(args);
            }
        },
        {
            action: "wallpaper",
            execute: () => {
                Hyprland.dispatch(`hl.dsp.global("quickshell:wallpaperSelectorToggle")`)
            }
        },
        {
            action: "wipeclipboard",
            detail: Translation.tr("What's pinned stays"),
            execute: () => {
                Cliphist.wipe();
            }
        },
    ].filter(entry => entry.action !== "todo" || Vikunja.enabled)

    // Combined built-in and user actions
    property var allActions: searchActions.concat(userActionScripts)

    // qalc's last answer and the expression it answers, so another expression's is never shown as its own
    property var mathAnswer: ({"expression": "", "result": ""})
    readonly property string mathExpression: StringUtils.cleanPrefix(root.query, Config.options.search.prefix.math)
    // qalc is asked only for an expression the Math row shows: with none it waits on its input, and stays
    readonly property bool asksMath: {
        const prefixes = Config.options.search.prefix;
        if (root.layouts || ShellPicker.inSearch || root.mathExpression.trim() === "" || root.query.startsWith(prefixes.clipboard) || root.query.startsWith(prefixes.emojis))
            return false;
        return prefixes.showDefaultActionsWithoutPrefix || /^\d/.test(root.query) || root.query.startsWith(prefixes.math);
    }
    // The library's matches for some words (Kavita's series, Jellyfin's films and series), asked for
    // as the math is: { words, items: [{ title, subtitle, kind, url }], failed } from library.py search. Its rows stay
    // until the next answer replaces them. For a layout's slot it is asked for Jellyfin's alone (WindowLayouts has the rows)
    property var libraryAnswer: ({"words": "", "items": [], "failed": false})
    readonly property var libraryIcons: ({"manga": "menu_book", "book": "book", "film": "movie", "series": "tv"})
    readonly property var libraryKinds: ({"manga": Translation.tr("Manga"), "book": Translation.tr("Book"), "film": Translation.tr("Film"), "series": Translation.tr("Series")})
    // Words worth asking the library for: three letters or more, and no prefix of another source. In a slot, two: a film
    // can be called so, and there are fewer other rows
    readonly property string libraryWords: {
        const prefixes = Config.options.search.prefix;
        const words = root.query.trim();
        if (root.layouts)
            return WindowLayouts.page === "pick" && words.length > 1 ? words : "";
        if (ShellPicker.inSearch || words.length < 3 || [prefixes.action, prefixes.app, prefixes.clipboard, prefixes.emojis, prefixes.math, prefixes.shellCommand, prefixes.webSearch].some(prefix => prefix && root.query.startsWith(prefix)))
            return "";
        return words;
    }
    // Words that no longer ask the library take its rows away at once, and what was asked before never lands
    onLibraryWordsChanged: {
        if (root.libraryWords !== "")
            return;
        libraryProc.running = false;
        libraryProc.words = "";
        root.libraryAnswer = {"words": "", "items": [], "failed": false};
    }
    function searchLibrary() {
        if (!root.layouts)
            return libraryProc.search(ForkConfig.options.library.kavitaUrl, root.libraryWords);
        WindowLayouts.findVideos();
        if (ForkConfig.options.bar.jellyfin.url !== "")
            libraryProc.search("", root.libraryWords);
    }

    Timer {
        id: nonAppResultsTimer
        interval: Config.options.search.nonAppResultDelay
        onTriggered: {
            if (root.asksMath)
                mathProc.calculateExpression(root.mathExpression);
            else
                mathProc.running = false;
            if (!Fixture.active && root.libraryWords.length > 0 && root.libraryWords !== libraryProc.words)
                root.searchLibrary();
        }
    }

    Process {
        id: libraryProc
        property string words: ""
        function search(kavitaUrl, words) {
            libraryProc.running = false;
            libraryProc.words = words;
            libraryProc.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "search",
                kavitaUrl, ForkConfig.options.bar.jellyfin.url, words];
            libraryProc.running = true;
        }
        stdout: StdioCollector {
            onStreamFinished: {
                // An answer carries the words it was asked for: only the last asked lands, never one cut short or late
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    return;
                }
                if (answer.words === libraryProc.words)
                    root.libraryAnswer = {"words": answer.words, "items": answer.items ?? [], "failed": !["ok", "not_configured"].includes(answer.state)};
            }
        }
    }

    Process {
        id: mathProc
        property list<string> baseCommand: ["qalc", "-t"]
        property string expression: ""
        function calculateExpression(expression) {
            mathProc.running = false;
            mathProc.expression = expression;
            mathProc.command = baseCommand.concat(expression);
            mathProc.running = true;
        }
        stdout: SplitParser {
            onRead: data => {
                root.mathAnswer = {"expression": mathProc.expression, "result": data};
            }
        }
    }

    // What can go in a layout's slot
    function layoutResults() {
        return WindowLayouts.choicesFor(root.query).map(choice => resultComp.createObject(null, {
            key: choice.key,
            name: choice.name,
            type: choice.type,
            section: choice.section,
            verb: choice.act ? Translation.tr("Try again") : Translation.tr("Choose"),
            iconName: choice.symbol ?? choice.icon,
            iconType: choice.symbol ? LauncherSearchResult.IconType.Material : LauncherSearchResult.IconType.System,
            stays: true,
            execute: choice.act ?? (() => WindowLayouts.put(choice.spec))
        }));
    }

    // A script's choice (ShellPicker): its items, or a row for what was typed
    function pickerResults() {
        if (ShellPicker.mode === "text") {
            if (root.query.trim() === "")
                return [];
            return [resultComp.createObject(null, {
                name: root.query,
                verb: ShellPicker.verb || Translation.tr("Done"),
                type: ShellPicker.prompt,
                iconName: ShellPicker.icon,
                iconType: LauncherSearchResult.IconType.Material,
                execute: () => ShellPicker.answer(root.query)
            })];
        }
        let shown = ShellPicker.items.map((item, index) => ({ item, index }));
        if (root.query !== "") {
            shown = Fuzzy.go(root.query, shown.map(e => ({ name: Fuzzy.prepare(`${e.item.label ?? ""} `), e })), {
                all: false,
                key: "name"
            }).map(r => r.obj.e);
        }
        return shown.map(({ item, index }) => resultComp.createObject(null, {
            name: item.label ?? "",
            type: item.detail ?? "",
            verb: Translation.tr("Choose"),
            iconName: item.icon || "chevron_right",
            iconType: LauncherSearchResult.IconType.Material,
            key: `${index}`, // Labels can repeat
            execute: () => ShellPicker.answer(index),
            actions: (item.actions ?? []).map(action => resultComp.createObject(null, {
                name: Translation.tr(action.name ?? ""),
                does: action.name === "Delete" ? "remove" : "",
                iconName: action.icon ?? "",
                iconType: LauncherSearchResult.IconType.Material,
                execute: () => ShellPicker.answer({ index, action: action.name })
            }))
        }));
    }

    property list<var> results: {
        // Search results are handled here
        if (root.layouts)
            return WindowLayouts.page === "pick" ? root.layoutResults() : [];
        if (ShellPicker.inSearch && ShellPicker.mode !== "apps")
            return root.pickerResults();
        ////////////////// Skip? //////////////////
        if (root.query == "")
            return [];

        ///////////// Special cases ///////////////
        if (root.clipboard) {
            const searchString = StringUtils.cleanPrefix(root.query, root.clipboardPrefix);
            const entries = Cliphist.fuzzyQuery(searchString, root.clipboardKind);
            const latest = searchString.trim() === "" ? Cliphist.latest(root.clipboardKind) : undefined;
            const verb = Cliphist.pastes ? Translation.tr("Paste") : Translation.tr("Copy"); // With no window, that is all it does
            return entries.map(entry => {
                const pinned = Cliphist.isPinned(entry);
                const about = Cliphist.about(entry);
                return resultComp.createObject(null, {
                    rawValue: entry,
                    key: Cliphist.keyOf(entry), // Two entries can have one text
                    startsSelected: entry === latest,
                    name: about.label,
                    previewed: true,
                    mark: pinned ? "keep" : "",
                    iconName: about.kind === "image" ? entry : about.site || about.symbol,
                    iconType: about.kind === "image" ? LauncherSearchResult.IconType.Copied
                        : about.site ? LauncherSearchResult.IconType.Site : LauncherSearchResult.IconType.Material,
                    verb: verb,
                    section: pinned ? Translation.tr("Pinned") : Translation.tr("Clipboard"),
                    execute: () => {
                        Cliphist.paste([entry]);
                    },
                    actions: [resultComp.createObject(null, {
                            name: Translation.tr("Copy (Shift+Enter)"),
                            does: "copy",
                            iconName: "content_copy",
                            iconType: LauncherSearchResult.IconType.Material,
                            execute: () => {
                                Cliphist.copy(entry);
                            }
                        }), resultComp.createObject(null, {
                            name: pinned ? Translation.tr("Unpin (Ctrl+P)") : Translation.tr("Pin (Ctrl+P)"),
                            does: "pin",
                            iconName: pinned ? "keep_off" : "keep",
                            iconType: LauncherSearchResult.IconType.Material,
                            execute: () => {
                                Cliphist.togglePin(entry);
                            }
                        }), resultComp.createObject(null, {
                            name: Translation.tr("Delete (Shift+Delete)"),
                            does: "remove",
                            iconName: "delete",
                            iconType: LauncherSearchResult.IconType.Material,
                            execute: () => {
                                Cliphist.deleteEntry(entry);
                            }
                        })]
                });
            }).filter(Boolean);
        } else if (!ShellPicker.inSearch && root.query.startsWith(Config.options.search.prefix.emojis)) {
            // Clipboard
            const searchString = StringUtils.cleanPrefix(root.query, Config.options.search.prefix.emojis);
            return Emojis.fuzzyQuery(searchString).map(entry => {
                const emoji = entry.match(/^\s*(\S+)/)?.[1] || "";
                return resultComp.createObject(null, {
                    name: entry.replace(/^\s*\S+\s+/, ""),
                    iconName: emoji,
                    iconType: LauncherSearchResult.IconType.Text,
                    verb: Translation.tr("Copy"),
                    type: Translation.tr("Emoji"),
                    section: Translation.tr("Emoji"),
                    execute: () => {
                        Quickshell.clipboardText = entry.match(/^\s*(\S+)/)?.[1];
                    }
                });
            }).filter(Boolean);
        }

        ////////////////// Init ///////////////////
        const mathShown = root.mathAnswer.expression === root.mathExpression ? root.mathAnswer.result : root.mathExpression;
        const mathResultObject = resultComp.createObject(null, {
            key: "math",
            name: mathShown, // While qalc works out this expression, the expression itself
            verb: Translation.tr("Copy"),
            type: Translation.tr("Math result"),
            fontType: LauncherSearchResult.FontType.Monospace,
            iconName: 'calculate',
            iconType: LauncherSearchResult.IconType.Material,
            execute: () => {
                Quickshell.clipboardText = mathShown;
            }
        });
        const appResultObjects = AppSearch.fuzzyQuery(StringUtils.cleanPrefix(root.query, Config.options.search.prefix.app)).map(entry => {
            return resultComp.createObject(null, {
                type: Translation.tr("App"),
                isApp: true,
                id: entry.id,
                name: entry.name,
                iconName: entry.icon,
                iconType: LauncherSearchResult.IconType.System,
                verb: Translation.tr("Open"),
                execute: () => {
                    if (!entry.runInTerminal)
                        entry.execute();
                    else {
                        // Probably needs more proper escaping, but this will do for now
                        Quickshell.execDetached(["bash", '-c', `${Config.options.apps.terminal} -e '${StringUtils.shellSingleQuoteEscape(entry.command.join(' '))}'`]);
                    }
                },
                comment: entry.comment,
                runInTerminal: entry.runInTerminal,
                genericName: entry.genericName,
                keywords: entry.keywords,
                actions: entry.actions.map(action => {
                    return resultComp.createObject(null, {
                        name: action.name,
                        section: entry.name, // The top app's shortcuts are a section under its name, as the Pixel's
                        iconName: action.icon || entry.icon, // An action without its own (Firefox's New Window) shows its app's, as the Pixel's shortcuts do
                        iconType: LauncherSearchResult.IconType.System,
                        execute: () => {
                            if (!action.runInTerminal)
                                action.execute();
                            else {
                                Quickshell.execDetached(["bash", '-c', `${Config.options.apps.terminal} -e '${StringUtils.shellSingleQuoteEscape(action.command.join(' '))}'`]);
                            }
                        }
                    });
                })
            });
        });
        const libraryResultObjects = root.libraryAnswer.items.map(item => resultComp.createObject(null, {
            key: item.url,
            name: item.title,
            section: Translation.tr("Library"),
            type: [root.libraryKinds[item.kind] ?? "", item.subtitle].filter((part, index, parts) => part && parts.indexOf(part) === index).join(" · "),
            verb: item.itemId ? Translation.tr("Play") : Translation.tr("Open"),
            iconName: root.libraryIcons[item.kind] ?? "local_library",
            iconType: LauncherSearchResult.IconType.Material,
            execute: () => item.itemId ? Library.play(item) : Reader.read(item, go => go())
        }));
        if (ShellPicker.inSearch) {
            // the script waits for the app's window, so only apps, and it hears which started
            const reported = result => {
                const launch = result.execute;
                result.execute = () => {
                    GlobalStates.overviewOpen = false;  // an action's button leaves it open
                    launch();
                    ShellPicker.answer("launched");
                };
                return result;
            };
            return appResultObjects.map(result => {
                // an app's own actions (New Window…) start it too
                result.actions = result.actions.map(reported);
                return reported(result);
            });
        }
        const commandResultObject = resultComp.createObject(null, {
            key: "command",
            name: StringUtils.cleanPrefix(root.query, Config.options.search.prefix.shellCommand).replace("file://", ""),
            verb: Translation.tr("Run"),
            type: Translation.tr("Command"),
            fontType: LauncherSearchResult.FontType.Monospace,
            iconName: 'terminal',
            iconType: LauncherSearchResult.IconType.Material,
            execute: () => {
                let cleanedCommand = root.query.replace("file://", "");
                cleanedCommand = StringUtils.cleanPrefix(cleanedCommand, Config.options.search.prefix.shellCommand);
                if (cleanedCommand.startsWith(Config.options.search.prefix.shellCommand)) {
                    cleanedCommand = cleanedCommand.slice(Config.options.search.prefix.shellCommand.length);
                }
                Quickshell.execDetached(["bash", "-c", root.query.startsWith('sudo') ? `${Config.options.apps.terminal} fish -C '${cleanedCommand}'` : cleanedCommand]);
            }
        });
        const webSearchResultObject = resultComp.createObject(null, {
            key: "web",
            name: StringUtils.cleanPrefix(root.query, Config.options.search.prefix.webSearch),
            verb: Translation.tr("Search"),
            type: Translation.tr("Web search"),
            iconName: 'travel_explore',
            iconType: LauncherSearchResult.IconType.Material,
            execute: () => {
                let query = StringUtils.cleanPrefix(root.query, Config.options.search.prefix.webSearch);
                let url = Config.options.search.engineBaseUrl + query;
                for (let site of Config.options.search.excludedSites) {
                    url += ` -site:${site}`;
                }
                Qt.openUrlExternally(url);
            }
        });
        const launcherActionObjects = root.allActions.map(action => {
            const actionString = `${Config.options.search.prefix.action}${action.action}`;
            if (actionString.startsWith(root.query) || root.query.startsWith(actionString)) {
                return resultComp.createObject(null, {
                    name: root.query.startsWith(actionString) ? root.query : actionString,
                    verb: Translation.tr("Run"),
                    section: Translation.tr("Actions"), // its heading says what it is
                    type: action.detail ?? "",
                    iconName: 'settings_suggest',
                    iconType: LauncherSearchResult.IconType.Material,
                    execute: () => {
                        action.execute(root.query.split(" ").slice(1).join(" "));
                    }
                });
            }
            return null;
        }).filter(Boolean);

        //////// Prioritized by prefix /////////
        let result = [];
        const startsWithNumber = /^\d/.test(root.query);
        const startsWithMathPrefix = root.query.startsWith(Config.options.search.prefix.math);
        const startsWithShellCommandPrefix = root.query.startsWith(Config.options.search.prefix.shellCommand);
        const startsWithWebSearchPrefix = root.query.startsWith(Config.options.search.prefix.webSearch);
        if (startsWithNumber || startsWithMathPrefix) {
            result.push(mathResultObject);
        } else if (startsWithShellCommandPrefix) {
            result.push(commandResultObject);
        } else if (startsWithWebSearchPrefix) {
            result.push(webSearchResultObject);
        }

        //////////////// Apps //////////////////
        result = result.concat(appResultObjects);

        ////////// Launcher actions ////////////
        result = result.concat(launcherActionObjects);

        /// Math result, command, web search ///
        if (Config.options.search.prefix.showDefaultActionsWithoutPrefix) {
            if (!startsWithShellCommandPrefix)
                result.push(commandResultObject);
            if (!startsWithNumber && !startsWithMathPrefix)
                result.push(mathResultObject);
            if (!startsWithWebSearchPrefix)
                result.push(webSearchResultObject);
        }

        ///////////// The library //////////////
        // Last, as it answers last: its rows landing move none above them
        result = result.concat(libraryResultObjects);

        return result;
    }

    Component {
        id: resultComp
        LauncherSearchResult {}
    }
}
