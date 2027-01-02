pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

// How Read's library is listed: its order, kept in Persistent, and the genre picked, which goes once the sidebar has slid
// away. Library.series is the whole list; Kavita tells a genre's series, and each series' authors, apart from it:
// the genre's as it's picked, and the authors while the Author order is on and the sidebar is there, as a first time is
// minutes of asking. What came is kept (library.py), so one that was stopped goes on from there.
Singleton {
    id: root

    readonly property list<string> orders: ["newest", "title", "author"]
    readonly property string order: root.orders.includes(Persistent.states.library.readOrder) ? Persistent.states.library.readOrder : root.orders[0]
    property var genre: null // { id, title }, null for any

    readonly property LoadState genreLoad: LoadState {} // { genre (the id of the one they are of), ids (a Set) }
    readonly property LoadState authorsLoad: LoadState {} // { "<series id>": { names, sort } }, once every series was asked about
    property int authorsTold: 0 // How many of the library's series have theirs, as a first time goes on
    // The first that isn't there yet of what this listing needs, null once all of it is
    readonly property LoadState missing: root.genre !== null && root.genreLoad.value?.genre !== root.genre.id ? root.genreLoad
        : root.order === "author" && !root.authorsLoad.has ? root.authorsLoad : null

    function setOrder(order) {
        Persistent.states.library.readOrder = order;
    }
    function setGenre(genre) {
        if (genre?.id === root.genre?.id)
            return;
        genreAsker.running = false;
        root.genre = genre;
        root.genreLoad.clear();
        if (genre !== null)
            root.askGenre();
    }
    function askGenre() {
        if (Fixture.active)
            return root.genreLoad.succeed({genre: root.genre.id, ids: new Set(Fixture.genreSeries(root.genre.id))});
        root.genreLoad.begin();
        genreAsker.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "genre-series", ForkConfig.options.library.kavitaUrl, String(root.genre.id)];
        genreAsker.running = true;
    }
    Connections {
        target: GlobalStates.sidebarLeftSlide
        function onShownChanged() {
            if (GlobalStates.sidebarLeftSlide.shown)
                return;
            root.setGenre(null);
            root.stopAuthors();
        }
    }

    property real authorsAskedAt: 0
    property Process authorAsk: null // The one whose lines count
    onOrderChanged: {
        if (root.order === "author")
            root.refreshAuthors();
        else
            root.stopAuthors();
    }
    function refreshAuthors() { // For those not known yet, and after a failure
        if (Fixture.active) {
            root.authorsLoad.succeed(Fixture.authors());
            return;
        }
        if (root.order !== "author" || !GlobalStates.sidebarLeftSlide.shown || !Library.read.has || Date.now() - root.authorsAskedAt <= Library.staleAfter)
            return;
        if (root.authorsLoad.status !== "ready" || root.known(root.authorsLoad.value) < Library.series.length)
            root.askAuthors();
    }
    function askAuthors() {
        if (root.authorAsk)
            return;
        root.authorsAskedAt = Date.now();
        root.authorsTold = 0;
        root.authorsLoad.begin();
        root.authorAsk = authorAsker.createObject(root);
        root.authorAsk.running = true;
    }
    function stopAuthors() {
        const ask = root.authorAsk;
        if (!ask)
            return;
        root.authorAsk = null;
        root.authorsAskedAt = 0;
        ask.running = false;
        if (root.authorsLoad.has && root.authorsLoad.reason.length > 0) // Still so
            root.authorsLoad.fail(root.authorsLoad.errorKind, root.authorsLoad.reason);
        else if (root.authorsLoad.has)
            root.authorsLoad.succeed(root.authorsLoad.value, root.authorsLoad.updatedAt);
        else
            root.authorsLoad.clear();
    }
    function known(authors) {
        return Library.series.filter(item => authors[item.seriesId] !== undefined).length;
    }

    // The series given, of the genre and in the order: by author, those with none last, and each says whose it is
    function arranged(series) {
        const ids = root.genre !== null ? root.genreLoad.value?.ids : null;
        const listed = root.genre === null ? series : series.filter(item => ids?.has(item.seriesId));
        if (root.order === "newest")
            return listed;
        const by = key => (a, b) => key(a) < key(b) ? -1 : key(a) > key(b) ? 1 : 0;
        const title = by(item => item.sort ?? item.title.toLowerCase());
        if (root.order === "title")
            return listed.slice().sort(title);
        const authors = root.authorsLoad.value ?? {};
        const author = by(item => authors[item.seriesId]?.sort || "\uffff");
        return listed.slice().sort((a, b) => author(a, b) || title(a, b))
            .map(item => authors[item.seriesId]?.names ? Object.assign({}, item, {subtitle: authors[item.seriesId].names}) : item);
    }

    Process {
        id: genreAsker
        property var asked: null
        onStarted: genreAsker.asked = root.genre
        onExited: (code, status) => { // Without a word, as Library's itemFetcher
            if (status === 0 && code !== 0 && genreAsker.asked === root.genre)
                root.genreLoad.ended();
        }
        stdout: StdioCollector {
            onStreamFinished: {
                if (genreAsker.asked !== root.genre || root.genre === null || text.length === 0) // Another was picked since
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "library.py gave no answer"};
                }
                if (answer.state === "ok")
                    root.genreLoad.succeed({genre: root.genre.id, ids: new Set(answer.seriesIds)});
                else
                    root.genreLoad.fail(answer.state, answer.error);
            }
        }
    }

    Component {
        id: authorAsker
        Process {
            id: ask
            property var told: ({})
            command: ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "authors", ForkConfig.options.library.kavitaUrl]
            onExited: {
                if (root.authorAsk === ask) {
                    root.authorAsk = null;
                    root.authorsLoad.ended();
                }
                ask.destroy();
            }
            stdout: SplitParser {
                onRead: line => {
                    let answer;
                    try {
                        answer = JSON.parse(line);
                    } catch (e) {
                        return;
                    }
                    if (root.authorAsk !== ask)
                        return;
                    if (answer.state !== undefined)
                        root.authorAsk = null; // Its last word: another can be asked before it has gone
                    if (answer.state === "ok" || answer.state === "incomplete") // Those it has nothing of are last
                        root.authorsLoad.succeed(ask.told);
                    if (answer.state === "ok")
                        return;
                    if (answer.state !== undefined)
                        return root.authorsLoad.fail(answer.state, answer.error);
                    Object.assign(ask.told, answer.kept ?? answer.authors);
                    root.authorsTold = root.known(ask.told);
                    if (answer.kept !== undefined && root.authorsTold === Library.series.length) // None is missing: shown, old as they may be
                        root.authorsLoad.restore(Object.assign({}, ask.told), answer.at);
                }
            }
        }
    }
}
