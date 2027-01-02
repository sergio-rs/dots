pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

// How Read's library is listed: its order, kept in Persistent, and the genre picked, which goes once the sidebar has slid
// away. Library.series is the whole list; Kavita tells a genre's series, and each series' authors, apart from it:
// the genre's are asked as it's picked, and the authors once a session in the background (library.py keeps them), as a
// first time takes over a minute, so the Author order is there when it's asked for.
Singleton {
    id: root

    readonly property list<string> orders: ["newest", "title", "author"]
    readonly property string order: root.orders.includes(Persistent.states.library.readOrder) ? Persistent.states.library.readOrder : root.orders[0]
    property var genre: null // { id, title }, null for any

    readonly property LoadState genreLoad: LoadState {} // { genre (the id of the one they are of), ids (a Set) }
    readonly property LoadState authorsLoad: LoadState {} // { "<series id>": { names, sort } }, once most are known
    property int authorsTold: 0 // How many series' have come, as a first time goes on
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
            if (!GlobalStates.sidebarLeftSlide.shown)
                root.setGenre(null);
        }
    }

    property real authorsAskedAt: 0
    function refreshAuthors() { // Once, then only for a series that has come since
        if (Fixture.active) {
            root.authorsLoad.succeed(Fixture.authors());
            return;
        }
        const known = root.authorsLoad.value ?? {};
        if (!authorAsker.running && Library.read.has && Date.now() - root.authorsAskedAt > Library.staleAfter
                && (root.authorsAskedAt === 0 || Library.series.some(item => known[item.seriesId] === undefined)))
            root.askAuthors();
    }
    function askAuthors() {
        if (authorAsker.running)
            return;
        root.authorsAskedAt = Date.now();
        authorAsker.told = {};
        root.authorsTold = 0;
        root.authorsLoad.begin();
        authorAsker.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "authors", ForkConfig.options.library.kavitaUrl];
        authorAsker.running = true;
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

    Process {
        id: authorAsker
        property var told: ({})
        onExited: root.authorsLoad.ended()
        stdout: SplitParser {
            onRead: line => {
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (answer.authors !== undefined) {
                    const kept = root.authorsTold === 0;
                    Object.assign(authorAsker.told, answer.authors);
                    root.authorsTold = Object.keys(authorAsker.told).length;
                    if (kept && root.authorsTold * 2 > Library.series.length) { // All but the few that came since: shown, and the rest at the end
                        root.authorsLoad.succeed(Object.assign({}, authorAsker.told));
                        root.authorsLoad.begin();
                    }
                } else if (answer.state === "ok")
                    root.authorsLoad.succeed(authorAsker.told);
                else
                    root.authorsLoad.fail(answer.state, answer.error);
            }
        }
    }
}
