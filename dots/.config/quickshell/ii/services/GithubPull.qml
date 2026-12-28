pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// One pull request as the left sidebar's GitHub tab shows it: its page (description, checks, comments and reviews,
// changed files), then a file's changes or a failed check's log, each asked of `gh` only once it's opened. It only reads:
// what can be done to a pull request is Github's (Github.act), and a page is read again once an action on it ends.
// What GitHub sends is anyone's text: it is held as plain text, cut to what a view can draw at once, and reaches gh as
// an argument of its own, never as part of a command line. While the fixture is active it fetches nothing.
Singleton {
    id: root

    // What the tab shows: 0 its lists, 1 a pull request, 2 a file's changes or a check's log. Those shown last are
    // kept, so a page sliding away still has its words.
    property int depth: 0
    property var pull: null // As its row had it (Github.readPrs), shown until its page comes
    property var reading: null // { kind: "file", path } or { kind: "log", check }
    signal opened() // A pull request's page starts afresh

    // Its page: a row's fields read again, and { state ("OPEN", "MERGED", "CLOSED"), body, base, head, additions,
    // deletions, checks, checkCount, talk, talkCount, files, fileCount, unread }, the lists as readChecks, readTalk and
    // `files` ({ path, additions, deletions, change }) make them; `unread` says of each part GitHub didn't give
    // ("description", "checks", "talk", "files") what it said, so none is taken for an empty one
    readonly property LoadState page: LoadState {}
    readonly property var current: Object.assign({}, root.pull ?? {}, root.page.value ?? {})
    // The file's or the log's lines: { lines: [{ kind, old, now, text }] }, kind "add", "del", "hunk", "note", "error" or ""
    readonly property LoadState text: LoadState {}

    // What is held at most: more than anyone reads in a sidebar, and never more than it can draw without stopping
    readonly property int maxLines: 2000
    readonly property int maxColumns: 500
    readonly property int maxText: 20000 // Characters of a description or a comment

    function openInTab(pr) {
        root.open(pr);
        LeftSidebar.open("github");
    }
    function open(pr) {
        root.pull = pr;
        root.head = "";
        root.pushed = false;
        root.forgetPatches();
        Github.drop(pr, "");
        root.page.clear();
        root.depth = 1;
        root.opened(); // The page is made anew before what it shows comes, so its rows are made once
        root.refresh();
    }
    function back() {
        root.depth = Math.max(0, root.depth - 1);
    }
    function close() {
        root.depth = 0;
    }
    // The pull request back() left, as it was, and read again; false once it isn't shown any more
    function reopen() {
        if (!root.allowed)
            return false;
        root.depth = 1;
        root.refresh();
    }
    // What was being read in it: a log as it was, a file as it is now, false for one no longer changed
    function reopenReading(reading) {
        if (reading.kind === "log")
            root.depth = 2;
        else if (root.current.unread?.files || root.current.files?.some(file => file.path === reading.path))
            root.openFile(reading.path);
        else
            return false;
    }

    // Excluded, or the module turned off, while it's open: the page closes, and neither asks nor listens any more
    readonly property bool allowed: root.pull !== null && Github.enabled && ![root.pull, root.current].some(pr => Github.excluded(pr))
    onAllowedChanged: {
        if (root.pull === null || root.allowed)
            return;
        root.asked++;
        root.logAsked++;
        root.forgetPatches();
        root.close();
    }

    // The commit the page shows, and whether another came in its place since it opened
    property string head: ""
    property bool pushed: false
    function show(page) {
        const moved = page.headOid.length > 0 && root.head.length > 0 && page.headOid !== root.head;
        root.head = page.headOid || root.head;
        root.page.succeed(page);
        if (!moved)
            return;
        root.pushed = true;
        if (root.patchesHead === page.headOid) // Its changes came first
            return;
        root.forgetPatches();
        if (root.depth === 2 && root.reading.kind === "file")
            root.loadFile();
    }

    property int asked: 0 // Counts the pages asked for: an answer to an earlier one is dropped
    function refresh() {
        if (!root.allowed)
            return;
        if (Fixture.active)
            return root.show(root.readPage(FixturePull.answer(root.pull)));
        const asked = ++root.asked;
        root.page.begin();
        root.ask(Github.gh(["api", "graphql", "-f", `query=${root.pageQuery}`, "-f", `url=${root.pull.url}`]), (exitCode, out, said) => {
            if (asked !== root.asked)
                return;
            let answer = null;
            try {
                answer = JSON.parse(out || "null");
            } catch (e) {}
            // gh fails when any part of it did, but prints the rest, which is taken
            const errors = Github.errorsIn(answer, exitCode, said);
            const page = root.readPage(answer?.data?.resource, errors);
            if (!page)
                return root.page.fail("unreachable", errors[0]?.message ?? Github.failure(exitCode, said));
            root.show(root.keepRead(page));
        });
    }
    Connections {
        target: Github
        function onActed(url) {
            if (root.depth > 0 && url === root.pull?.url)
                root.refresh();
        }
    }
    Timer { // Until its checks end, as the lists
        running: root.depth > 0 && !Fixture.active && (root.page.value?.checks ?? []).some(check => check.state === "pending")
        repeat: true
        interval: 60 * 1000
        onTriggered: root.refresh()
    }

    readonly property string pageQuery: Github.prFragment + `
        query($url: URI!) {
            resource(url: $url) {
                ... on PullRequest {
                    ...pr
                    state
                    body
                    baseRefName
                    headRefName
                    additions
                    deletions
                    changedFiles
                    files(first: 100) { nodes { path additions deletions changeType } }
                    comments(last: 50) { totalCount nodes { id author { login } body createdAt } }
                    reviews(last: 50) {
                        totalCount
                        nodes {
                            id author { login } state body submittedAt
                            comments(first: 20) { totalCount nodes { id author { login } path line originalLine body createdAt } }
                        }
                    }
                    head: commits(last: 1) {
                        nodes {
                            commit {
                                statusCheckRollup {
                                    contexts(first: 100) {
                                        totalCount
                                        nodes {
                                            ... on CheckRun {
                                                databaseId name status conclusion detailsUrl title summary
                                                checkSuite { app { slug } workflowRun { workflow { name } } }
                                                steps(first: 100) { nodes { name conclusion } }
                                                annotations(first: 5) { nodes { message annotationLevel path location { start { line } } } }
                                            }
                                            ... on StatusContext { context state description targetUrl }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }`

    // Which parts of the answer to pageQuery weren't read, each with why: one an error names (a path in the pull request),
    // every one for an error that names none, and one that isn't there or says it has more than nothing and gives nothing
    function readUnread(node, errors) {
        const some = (part, total) => Array.isArray(part?.nodes) && (part.nodes.length > 0 || !(total > 0));
        const rollup = node.head?.nodes?.[0]?.commit?.statusCheckRollup;
        const parts = {
            description: {fields: ["body"], read: typeof node.body === "string"},
            checks: {fields: ["head", "commits"], read: rollup === null || some(rollup?.contexts, rollup?.contexts?.totalCount)},
            talk: {fields: ["comments", "reviews"], read: some(node.comments, node.comments?.totalCount) && some(node.reviews, node.reviews?.totalCount)},
            files: {fields: ["files", "changedFiles"], read: some(node.files, node.changedFiles)},
        };
        const unread = {};
        for (const [name, part] of Object.entries(parts)) {
            const error = errors.find(error => !(error.path?.length > 1) || part.fields.includes(error.path[1]));
            if (error || !part.read)
                unread[name] = root.fit(Fields.text(error?.message, Translation.tr("GitHub answered only in part")));
        }
        return unread;
    }
    // A part that wasn't read stays as an earlier read had it: its checks and files only while they are the same commit's
    function keepRead(page) {
        const before = root.page.value;
        const same = before?.headOid === page.headOid;
        const keep = (part, list, ...fields) => {
            if (page.unread[part] && before && before[list].length > page[list].length)
                for (const field of [list, ...fields])
                    page[field] = before[field];
        };
        keep("description", "body");
        keep("talk", "talk", "talkCount");
        if (same) {
            keep("checks", "checks", "checkCount");
            keep("files", "files", "fileCount", "additions", "deletions");
        }
        return page;
    }

    // null with no pull request in the answer
    function readPage(node, errors = []) {
        const [pr] = Github.readPrs([node], errors.map(error => ({path: error.path?.length > 1 ? [0, ...error.path.slice(1)] : []})));
        if (!pr)
            return null;
        const contexts = node.head?.nodes?.[0]?.commit?.statusCheckRollup?.contexts;
        const checks = root.readChecks(contexts?.nodes);
        const talk = root.readTalk(node);
        const files = Fields.list(node.files?.nodes, file => Fields.text(file.path).length === 0 ? null : {
            path: file.path,
            additions: Fields.number(file.additions),
            deletions: Fields.number(file.deletions),
            change: Fields.text(file.changeType).toLowerCase(),
        });
        const unread = root.readUnread(node, errors);
        const more = part => Math.max(0, Fields.number(part?.totalCount) - (part?.nodes?.length ?? 0));
        return Object.assign(pr, {
            unread,
            checksUnread: pr.checksUnread || !!unread.checks,
            state: Fields.text(node.state), // "" offers nothing to do
            body: root.tidy(node.body),
            base: Fields.text(node.baseRefName),
            head: Fields.text(node.headRefName),
            additions: Fields.number(node.additions),
            deletions: Fields.number(node.deletions),
            checks,
            checkCount: checks.length + more(contexts),
            talk,
            talkCount: talk.length + more(node.comments) + more(node.reviews)
                + Fields.list(node.reviews?.nodes, review => review).reduce((sum, review) => sum + more(review.comments), 0),
            files,
            fileCount: Math.max(files.length, Fields.number(node.changedFiles)),
        });
    }

    // Its checks, the failed first: { key, name, workflow, state ("failed", "pending", "passed", "skipped"), why, job (the
    // Actions job whose log gh can read, or ""), url (its page, https only: an app gives it) }
    readonly property list<string> checkOrder: ["failed", "pending", "passed", "skipped"]
    function readChecks(nodes) {
        const checks = Fields.list(nodes, check => {
            const name = Fields.text(check.name ?? check.context);
            if (name.length === 0)
                return null;
            const said = check.conclusion ?? check.state ?? "";
            const state = Github.failedConclusions.includes(said) ? "failed"
                : said === "SUCCESS" ? "passed"
                : said === "" || said === "PENDING" || said === "EXPECTED" ? "pending" : "skipped";
            const url = Fields.text(check.detailsUrl ?? check.targetUrl);
            return {
                name, state,
                key: `${check.databaseId ?? "status"}-${name}`,
                workflow: Fields.text(check.checkSuite?.workflowRun?.workflow?.name),
                why: state === "failed" ? root.whyFailed(check) : "",
                job: check.checkSuite?.app?.slug === "github-actions" && Number.isInteger(check.databaseId) ? String(check.databaseId) : "",
                url: url.startsWith("https://") ? url : "",
            };
        });
        return [].concat(...root.checkOrder.map(state => checks.filter(check => check.state === state)));
    }
    // The step that failed, then what the check says of it: its annotations, or its own title, summary or description.
    // "Process completed with exit code 1", which every failed step says, only with nothing else to say.
    function whyFailed(check) {
        const step = Fields.list(check.steps?.nodes, step => step).find(step => Github.failedConclusions.includes(step.conclusion));
        const notes = Fields.list(check.annotations?.nodes, note => {
            const message = Fields.text(note.message);
            const line = note.location?.start?.line;
            return message.length === 0 || note.annotationLevel === "NOTICE" ? null
                : Fields.text(note.path).length > 0 && note.path !== ".github" ? `${note.path}${line > 0 ? `:${line}` : ""}: ${message}` : message;
        });
        const telling = notes.filter(note => !/^Process completed with exit code \d+\.?$/.test(note));
        const own = [check.title, check.summary, check.description].map(part => Fields.text(part)).filter(part => part.length > 0);
        const ended = ({TIMED_OUT: Translation.tr("It ran out of time"), CANCELLED: Translation.tr("It was cancelled"),
            ACTION_REQUIRED: Translation.tr("It waits for someone on GitHub"), STARTUP_FAILURE: Translation.tr("It couldn't start")})[check.conclusion];
        const parts = [step ? Translation.tr("Failed at: %1").arg(Fields.text(step.name)) : "", ended ?? "", ...telling, ...own].filter(part => part.length > 0);
        return root.fit(root.tidy((parts.length > 0 ? parts : notes).join("\n")));
    }
    function fit(text) {
        return text.length > root.maxColumns ? text.slice(0, root.maxColumns) + "…" : text;
    }

    // What was said on it, oldest first: { key, kind ("comment", "line", or a review's "approved", "changes",
    // "dismissed", "review"), author, at, body, path, line }. A review with no words that only holds its lines' comments
    // is just those.
    readonly property var reviewKinds: ({APPROVED: "approved", CHANGES_REQUESTED: "changes", DISMISSED: "dismissed"})
    function readTalk(node) {
        const item = (kind, from, at, rest) => Object.assign({key: Fields.text(from.id, `${kind}-${at}`), kind, author: Fields.text(from.author?.login, "ghost"),
            at: Fields.date(at), body: root.tidy(from.body), path: "", line: 0}, rest);
        const talk = Fields.list(node.comments?.nodes, comment => item("comment", comment, comment.createdAt));
        for (const review of Fields.list(node.reviews?.nodes, review => review)) {
            const kind = root.reviewKinds[review.state] ?? "review";
            if (review.state !== "PENDING" && (kind !== "review" || Fields.text(review.body).length > 0))
                talk.push(item(kind, review, review.submittedAt));
            talk.push(...Fields.list(review.comments?.nodes, comment => item("line", comment, comment.createdAt,
                {path: Fields.text(comment.path), line: Fields.number(comment.line ?? comment.originalLine)})));
        }
        return talk.sort((a, b) => (Date.parse(a.at) || 0) - (Date.parse(b.at) || 0));
    }

    // Markdown as its author wrote it, but for what GitHub hides too (a template's <!-- notes -->), and its blank lines in one
    function tidy(text) {
        const whole = Fields.text(text);
        const cut = whole.slice(0, root.maxText);
        let kept = "";
        let at = 0;
        for (let start = cut.indexOf("<!--"); start >= 0; start = cut.indexOf("<!--", at)) {
            const end = cut.indexOf("-->", start);
            if (end < 0)
                break;
            kept += cut.slice(at, start);
            at = end + 3;
        }
        return (kept + cut.slice(at)).replace(/\r\n?/g, "\n").replace(/\n{3,}/g, "\n\n").trim() + (whole.length > cut.length ? "…" : "");
    }

    // ---- A file's changes ----

    // Each file's changes as GitHub gives them, by path: { text, cut (there is more) }, or null for one it gives none of
    // (a binary, or too large). All of them in one answer, asked for once the first file opens and kept until a push or
    // another pull request
    property var patches: null
    property string patchesHead: "" // The commit they are of
    property int patchesAsked: 0 // Counts the times they were asked for: an answer to an earlier one is dropped
    property bool patchesComing: false
    function forgetPatches() {
        root.patches = null;
        root.patchesHead = "";
        root.patchesAsked++;
        root.patchesComing = false;
    }
    readonly property int fileAt: root.reading?.kind === "file" ? (root.current.files ?? []).findIndex(file => file.path === root.reading.path) : -1

    function openFile(path) {
        root.reading = {kind: "file", path};
        root.depth = 2;
        root.loadFile();
    }
    function loadFile() {
        root.text.clear();
        if (Fixture.active)
            root.patches = FixturePull.patches();
        if (root.patches)
            return root.showPatch();
        root.text.begin();
        if (root.patchesComing)
            return;
        root.patchesComing = true;
        const asked = ++root.patchesAsked;
        const head = root.head;
        // jq cuts each before the shell reads it: a generated file's runs to a megabyte. Its address names the head they
        // are of (a removed file's, the commit before)
        root.ask(Github.gh(["api", `repos/${root.current.repo}/pulls/${root.current.number}/files?per_page=100`, "--jq",
                "[.[] | {filename, head: (if .status == \"removed\" then null else (.contents_url // \"\" | split(\"ref=\")[1]) end), "
                + "patch: (if .patch then .patch[0:200000] else null end), cut: ((.patch // \"\") | length > 200000)}]"]), (exitCode, out, said) => {
            if (asked !== root.patchesAsked)
                return;
            root.patchesComing = false;
            let files = null;
            try {
                files = exitCode === 0 ? JSON.parse(out) : null;
            } catch (e) {}
            if (Array.isArray(files)) {
                root.patchesHead = files.find(file => file.head)?.head ?? head;
                root.patches = files.reduce((all, file) => {
                    all[file.filename] = file.patch ? {text: file.patch, cut: !!file.cut} : null;
                    return all;
                }, {});
                if (root.patchesHead !== head) // A push the page hasn't seen
                    root.refresh();
            }
            if (root.reading.kind !== "file")
                return;
            if (root.patches)
                root.showPatch();
            else
                root.text.fail("unreachable", Github.failure(exitCode, said));
        });
    }
    function showPatch() {
        const patch = root.patches[root.reading.path];
        if (patch !== undefined)
            root.text.succeed({lines: patch ? root.readPatch(patch.text, patch.cut) : []});
        else if (root.fileAt < 0 && !root.current.unread?.files)
            root.text.succeed({lines: [], gone: true});
        else
            root.text.fail("unreachable", Translation.tr("GitHub didn't send its changes"));
    }
    function stepFile(step) {
        const file = root.current.files?.[root.fileAt + step];
        if (root.fileAt >= 0 && file)
            root.openFile(file.path);
    }

    function readPatch(patch, cut) {
        const lines = [];
        let old = 0, now = 0;
        let at = 0;
        while (at < patch.length && lines.length < root.maxLines) {
            const end = patch.indexOf("\n", at) < 0 ? patch.length : patch.indexOf("\n", at);
            const text = patch.slice(at, Math.min(end, at + root.maxColumns)) + (end - at > root.maxColumns ? "…" : "");
            at = end + 1;
            const hunk = text.startsWith("@@") ? /^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/.exec(text) : null;
            if (hunk) {
                old = Number(hunk[1]);
                now = Number(hunk[2]);
                lines.push({kind: "hunk", old: 0, now: 0, text});
            } else if (text.startsWith("+")) {
                lines.push({kind: "add", old: 0, now: now++, text});
            } else if (text.startsWith("-")) {
                lines.push({kind: "del", old: old++, now: 0, text});
            } else if (text.startsWith("\\")) { // "\ No newline at end of file"
                lines.push({kind: "note", old: 0, now: 0, text: text.slice(2)});
            } else {
                lines.push({kind: "", old: old++, now: now++, text});
            }
        }
        if (at < patch.length || cut)
            lines.push({kind: "note", old: 0, now: 0, text: Translation.tr("Only the first %1 lines show here: the rest is on GitHub").arg(lines.length)});
        return lines;
    }

    // ---- A failed check's log ----

    // The end of what its failed steps wrote, where the reason is: one line more than shows, to know there are more
    readonly property int maxLogLines: 400
    property int logAsked: 0
    function openLog(check) {
        root.reading = {kind: "log", check};
        root.text.clear();
        root.depth = 2;
        if (Fixture.active)
            return root.text.succeed({lines: root.readLog(FixturePull.log())});
        const asked = ++root.logAsked;
        root.text.begin();
        root.ask(["bash", "-c", "set -o pipefail; timeout 60 gh run view --repo \"$1\" --job \"$2\" --log-failed | tail -n \"$3\" | cut -b 1-4000",
                "log", root.current.repo, check.job, String(root.maxLogLines + 1)], (exitCode, out, said) => {
            if (root.reading.kind !== "log" || asked !== root.logAsked)
                return;
            if (exitCode === 0)
                root.text.succeed({lines: root.readLog(out)});
            else
                root.text.fail("unreachable", Github.failure(exitCode, said));
        });
    }
    // gh gives each line as its job, its step, and its time with what it wrote, tabs between
    function readLog(log) {
        const all = log.split("\n").filter(line => line.length > 0);
        const lines = all.slice(-root.maxLogLines).map(line => {
            const parts = line.split("\t");
            const wrote = root.fit((parts.length > 2 ? parts.slice(2).join("\t") : line)
                .replace(/^\uFEFF?\d{4}-\d\d-\d\dT[\d:.]+Z ?/, "").replace(/\x1b\[[\d;]*[A-Za-z]/g, ""));
            const error = wrote.startsWith("##[error]");
            return {kind: error ? "error" : "", old: 0, now: 0, text: wrote.replace(/^##\[\w+\]/, "")};
        });
        if (all.length > lines.length)
            lines.unshift({kind: "note", old: 0, now: 0, text: Translation.tr("Only its last %1 lines show here: the rest is on GitHub").arg(lines.length)});
        return lines;
    }

    function ask(command, answered) {
        asker.createObject(root, {command, answered});
    }
    Component {
        id: asker
        Process {
            id: process
            required property var answered // (exit code, what it wrote, what it said went wrong)
            running: true
            stdout: StdioCollector {
                id: out
            }
            stderr: StdioCollector {
                id: said
            }
            onExited: exitCode => {
                process.answered(exitCode, out.text, said.text);
                process.destroy();
            }
        }
    }
}
