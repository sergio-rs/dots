pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs
import qs.modules.common
import qs.modules.common.functions

// The current GitHub user's profile, their orgs, the open pull requests in their own repos (a
// bot's dependency bump, an agent's branch), those waiting on their review, and how many of the
// account's Actions minutes this month used, via the `gh` CLI - reuses whichever account is already authenticated with
// `gh auth login` on this machine, so no token or username needs to live in config. Requires
// the `gh` CLI to be installed and logged in. One pull request's page in the left sidebar is GithubPull's. While the fixture is active (Fixture.qml), it fetches nothing.
Singleton {
    id: root

    readonly property bool enabled: ForkConfig.ready && ForkConfig.options.bar.github.enable // Read first, or the first search goes out without what is excluded
    readonly property int fetchInterval: ForkConfig.options.bar.github.fetchInterval * 60 * 1000
    readonly property list<string> excludedOwners: ForkConfig.options.bar.github.excludedOwners
    readonly property list<string> excludedRepos: ForkConfig.options.bar.github.excludedRepos

    // Current user + orgs: { login, name, avatarUrl, profileUrl, orgs }
    readonly property LoadState account: LoadState {}
    readonly property string login: root.account.value?.login ?? ""
    readonly property string name: root.account.value?.name ?? ""
    readonly property string avatarUrl: root.account.value?.avatarUrl ?? ""
    readonly property string profileUrl: root.account.value?.profileUrl ?? ""
    readonly property var orgs: root.account.value?.orgs ?? [] // { login, avatarUrl, url }
    readonly property var visibleOrgs: root.orgs.filter(o => !root.excludedOwners.includes(o.login))

    // Pull requests waiting on review, and the open ones in the user's own repos (not an org's: work ones never show
    // here). One request asks both searches, but either can fail alone.
    readonly property LoadState review: LoadState {}
    readonly property LoadState own: LoadState {}
    readonly property string lastError: root.own.error || root.review.error
    // Less what is excluded, as an answer to a search from before an exclusion still has it
    readonly property var prs: (root.review.value ?? []).filter(pr => !root.excluded(pr))
    readonly property var ownPrs: (root.own.value ?? []).filter(pr => !root.excluded(pr))
    // As the searches leave them out; their own repositories aren't an organisation's, so only by name
    function excluded(pr) {
        const repo = (pr.repo ?? "").toLowerCase();
        const owner = repo.split("/")[0];
        return repo.length > 0 && (root.excludedRepos.some(one => one.toLowerCase() === repo)
            || owner !== root.login.toLowerCase() && root.excludedOwners.some(one => one.toLowerCase() === owner));
    }
    readonly property int count: new Set([...root.prs, ...root.ownPrs].map(pr => pr.url)).size
    // Any of the user's own with checks failing: the GitHub pill's red.
    readonly property bool ownFailing: root.ownPrs.some(pr => !pr.isDraft && (pr.checkStatus === "FAILURE" || pr.checkStatus === "ERROR"))
    // Any of the user's own with checks still running (an Actions run): refreshed every minute until they end.
    readonly property bool ownRunning: root.ownPrs.some(pr => !pr.isDraft && (pr.checkStatus === "PENDING" || pr.checkStatus === "EXPECTED"))

    // How the card and the tab list them: your own with checks failing first, those waiting on your review, then your
    // others, each once. The limits are how many the first two show, as one past them is listed where it shows.
    function sections(failedLimit, reviewLimit) {
        const failed = root.ownPrs.filter(pr => root.checkState(pr) === "failed");
        const failedUrls = new Set(failed.map(pr => pr.url));
        const shownFailures = new Set(failed.slice(0, failedLimit).map(pr => pr.url));
        const review = root.prs.filter(pr => !shownFailures.has(pr.url));
        const shownReviews = new Set(review.slice(0, reviewLimit).map(pr => pr.url));
        return {failed, review, other: root.ownPrs.filter(pr => !failedUrls.has(pr.url) && !shownReviews.has(pr.url))};
    }

    // Priority order: a draft is always a draft regardless of status; otherwise a block
    // (changes requested / failing checks) outranks a positive signal (approved), which
    // outranks a neutral in-flight one (checks still running), then checks passed, which falls
    // back to the plain "open" mark.
    function verdictIcon(pr) {
        if (pr.isDraft)
            return "";
        if (pr.reviewDecision === "CHANGES_REQUESTED")
            return "rule";
        if (pr.reviewDecision === "APPROVED" && root.checkState(pr) !== "failed")
            return "verified";
        return "";
    }
    function checkState(pr) {
        if (pr.isDraft)
            return "";
        if (pr.checkStatus === "FAILURE" || pr.checkStatus === "ERROR")
            return "failed";
        if (pr.checkStatus === "PENDING" || pr.checkStatus === "EXPECTED")
            return "pending";
        return pr.checkStatus === "SUCCESS" && !pr.checksUnread ? "passed" : "";
    }
    function statusLabel(pr) {
        if (pr.isDraft)
            return Translation.tr("Draft");
        if (pr.reviewDecision === "CHANGES_REQUESTED")
            return Translation.tr("Changes requested");
        if (root.checkState(pr) === "failed")
            return Translation.tr("Checks failing");
        if (pr.reviewDecision === "APPROVED")
            return Translation.tr("Approved");
        if (root.checkState(pr) === "pending")
            return Translation.tr("Checks running");
        if (pr.checksUnread)
            return Translation.tr("Its checks couldn't be read");
        if (pr.checkStatus === "SUCCESS")
            return Translation.tr("Checks passed");
        return Translation.tr("Open", "state");
    }

    // A row's words while its checks run, "" otherwise: how many are done and for how long they have run, as GitHub last
    // said, so nothing here ticks. While one of the user's own runs they are asked for again each minute. `short` where
    // the words leave no room for the repository's name.
    function runningText(pr, short) {
        if (root.checkState(pr) !== "pending")
            return "";
        const {done = 0, total = 0, minutes = -1} = pr.running ?? {};
        return [total === 0 ? (short ? Translation.tr("Running") : Translation.tr("Checks running"))
                : (short ? Translation.tr("%1 of %2 checks") : Translation.tr("Checks running: %1 of %2 done")).arg(done).arg(total),
            minutes < 1 ? "" : minutes < 60 ? Translation.tr("%1 min").arg(minutes)
                : minutes % 60 === 0 ? Translation.tr("%1 h").arg(minutes / 60) : Translation.tr("%1 h %2 min").arg(Math.floor(minutes / 60)).arg(minutes % 60)]
            .filter(part => part.length > 0).join(" · ");
    }

    // The way out to GitHub: the browser comes up, so the sidebar goes
    function browse(url) {
        GlobalStates.sidebarLeftOpen = false;
        Quickshell.execDetached(["xdg-open", url]);
    }

    // This month's Actions minutes on the user's own account (the private repos' allowance; an
    // org's are its own). Reading them needs gh's `user` scope: without it, they aren't set up.
    readonly property int includedMinutes: ForkConfig.options.bar.github.includedActionsMinutes
    readonly property bool overAllowance: root.includedMinutes > 0 && root.minutesUsed > root.includedMinutes
    readonly property LoadState minutes: LoadState {}
    readonly property real minutesUsed: root.minutes.value ?? -1
    readonly property string minutesScopeText: Translation.tr("To see them here, run gh auth refresh -h github.com -s user")
    readonly property string billingUrl: "https://github.com/settings/billing/usage"
    // Days until the allowance starts again, on the 1st (UTC).
    function daysToReset() {
        const now = new Date();
        const next = Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1);
        return Math.max(1, Math.ceil((next - now.getTime()) / 86400000));
    }

    onEnabledChanged: root.refresh()
    onExcludedOwnersChanged: root.refreshPrs()
    onExcludedReposChanged: root.refreshPrs()

    function refresh() {
        root.refreshUser();
        root.refreshPrs();
        root.refreshMinutes();
    }
    onLoginChanged: root.refreshMinutes()
    function refreshMinutes() {
        if (Fixture.active)
            return;
        if (!root.enabled) {
            root.minutes.clear();
            return;
        }
        if (!root.login || minutesFetcher.running)
            return;
        root.minutes.begin();
        minutesFetcher.command = root.gh(["api", `users/${root.login}/settings/billing/usage/summary?product=actions`]);
        minutesFetcher.running = true;
    }

    function refreshUser() {
        if (Fixture.active)
            return;
        if (!root.enabled) {
            root.account.clear();
            return;
        }
        if (userFetcher.running)
            return;
        root.account.begin();
        userFetcher.running = true;
    }

    readonly property int staleAfter: 60 * 1000
    function refreshStale() { // As the tab opens
        if (Date.now() - Math.min(root.own.updatedAt, root.review.updatedAt) > root.staleAfter)
            root.refreshPrs();
    }
    function refreshPrs() {
        if (Fixture.active)
            return;
        if (!root.enabled) {
            root.review.clear();
            root.own.clear();
            return;
        }
        if (prFetcher.running)
            return;
        root.review.begin();
        root.own.begin();
        const repoQualifiers = root.excludedRepos.filter(r => r.includes("/")).map(r => ` -repo:${r}`).join("");
        const excludeQualifiers = root.excludedOwners.filter(o => o.length > 0).map(o => ` -org:${o}`).join("") + repoQualifiers;
        const searchQuery = `is:open is:pr review-requested:@me${excludeQualifiers}`;
        prFetcher.command = root.gh(["api", "graphql", "-f", `query=${root.prSearchGraphqlQuery}`, "-f", `q=${searchQuery}`,
            "-f", `own=is:open is:pr user:@me archived:false${repoQualifiers}`]);
        prFetcher.running = true;
    }

    // Fetches review decision and CI status alongside the basic PR fields, so the review queue
    // can show whether a PR is already approved, has requested changes, or has failing/pending
    // checks - not just whether it's a draft. Excluded orgs are folded into the search query
    // itself (rather than filtered client-side) so a SAML-restricted work org never needs its
    // PRs' fields resolved at all. The user's own repos' (`user:@me`) come in the same query.
    readonly property string prFragment: `
        fragment pr on PullRequest {
            number
            title
            url
            isDraft
            mergeable
            mergeStateStatus
            headRefOid
            updatedAt
            author { login }
            repository { nameWithOwner }
            reviewDecision
            commits(last: 1) {
                nodes {
                    commit {
                        statusCheckRollup {
                            state
                            contexts(first: 50) {
                                totalCount
                                nodes {
                                    ... on CheckRun { name conclusion startedAt }
                                    ... on StatusContext { context state createdAt }
                                }
                            }
                        }
                    }
                }
            }
        }`
    readonly property string prSearchGraphqlQuery: root.prFragment + `
        query($q: String!, $own: String!) {
            review: search(query: $q, type: ISSUE, first: 30) { nodes { ...pr } }
            own: search(query: $own, type: ISSUE, first: 30) { nodes { ...pr } }
        }`

    // A check run's conclusion or a status's state that fails the commit's checks (statusCheckRollup FAILURE or ERROR)
    readonly property list<string> failedConclusions: ["FAILURE", "TIMED_OUT", "CANCELLED", "STARTUP_FAILURE", "ACTION_REQUIRED", "ERROR"]
    // What a check says while it hasn't ended: a check run no conclusion yet, a status one of the others
    readonly property list<string> runningStates: ["", "PENDING", "EXPECTED"]

    // What a pull request's row can do in place (buttons under its text, and its menu), each offered only in the state
    // where GitHub lets it through as asked, so never with --admin or --auto. One with a `question` asks it in the
    // row's place first. A `review` one is offered only on a pull request they are asked to review and didn't open; the
    // others only on one of their own repositories.
    readonly property var actions: ({
        merge: {
            icon: "merge",
            text: Translation.tr("Merge"),
            question: Translation.tr("Merge this pull request?"),
            done: Translation.tr("Merged"),
            // CLEAN is mergeable with nothing blocking it and its checks passed (HAS_HOOKS the same, on a server with hooks).
            // Never on checks that weren't read, which look like none.
            offered: pr => !pr.isDraft && !!pr.headOid && !pr.checksUnread && pr.mergeable === "MERGEABLE"
                && ["CLEAN", "HAS_HOOKS"].includes(pr.mergeState) && [null, "SUCCESS"].includes(pr.checkStatus),
            // Only the head the row showed: GitHub refuses it if a push came since.
            command: pr => ["gh", "pr", "merge", String(pr.number), "--repo", pr.repo, "--squash", "--delete-branch",
                "--match-head-commit", pr.headOid],
        },
        rerun: {
            icon: "replay",
            text: Translation.tr("Rerun failed"),
            done: Translation.tr("CI rerun started"),
            offered: pr => !pr.isDraft && !!pr.headOid && ["FAILURE", "ERROR"].includes(pr.checkStatus),
            // The failed jobs of every failed Actions run on its head commit; exit 3 when none failed (a check from
            // outside Actions).
            command: pr => ["bash", "-c", "set -eo pipefail; "
                + "ids=$(gh run list --repo \"$1\" --commit \"$2\" --status failure --json databaseId --jq '.[].databaseId'); "
                + "[ -n \"$ids\" ] || exit 3; "
                + "for id in $ids; do gh run rerun \"$id\" --repo \"$1\" --failed; done", "rerun", pr.repo, pr.headOid],
        },
        ready: {
            icon: "rate_review",
            text: Translation.tr("Ready for review"),
            done: Translation.tr("Marked ready"),
            offered: pr => pr.isDraft && pr.author === root.login, // Their own draft, not a collaborator's
            command: pr => ["gh", "pr", "ready", String(pr.number), "--repo", pr.repo],
        },
        approve: {
            icon: "check",
            text: Translation.tr("Approve"),
            question: Translation.tr("Approve this pull request?"),
            done: Translation.tr("Approved"),
            review: true,
            offered: pr => !pr.isDraft && !!pr.headOid && pr.reviewDecision !== "APPROVED",
            // On the commit the row showed: a push since leaves the approval on the older commit, not the new one.
            command: pr => ["gh", "api", "--method", "POST", `repos/${pr.repo}/pulls/${pr.number}/reviews`,
                "-f", "event=APPROVE", "-f", `commit_id=${pr.headOid}`],
        },
    })
    // Each acted-on pull request's outcome, by url: { state: "running", "done" or "failed", message }. Kept until the
    // card or the tab that shows it closes (forgetOutcomes), so its row says what happened instead of moving or going under the pointer; the
    // pull requests are fetched again then.
    property var outcomes: ({})
    readonly property bool acting: Object.values(root.outcomes).some(outcome => outcome.state === "running")
    // Merge, rerun and ready only on a pull request of their own repositories: one they are asked to review is someone
    // else's to merge, and a work one's CI is the organisation's to spend. Approve only on one they are asked to review,
    // not their own (GitHub refuses that). What a row offers stays while another one's action runs, only not to be pressed
    // (canAct), so no row's buttons go from under the pointer.
    function actionsFor(pr) {
        if (root.outcomes[pr.url] || (pr.state ?? "OPEN") !== "OPEN") // Merged or closed since, as its page read it
            return [];
        const own = root.ownPrs.some(other => other.url === pr.url);
        const asked = root.prs.some(other => other.url === pr.url) && !own && pr.author !== root.login;
        return Object.keys(root.actions).filter(action => (root.actions[action].review ? asked : own) && root.actions[action].offered(pr));
    }
    readonly property bool canAct: !root.acting
    // Why an action can't go through that was asked for on `pr`, as it showed then, by what is known of it `now`; or ""
    function blockedBy(pr, action, now) {
        const review = !!root.actions[action].review;
        if (now?.state === "MERGED" || now?.state === "CLOSED")
            return now.state === "MERGED" ? Translation.tr("It has been merged already") : Translation.tr("It has been closed");
        if (!(review ? root.prs : root.ownPrs).some(other => other.url === pr.url))
            return review ? Translation.tr("It isn't waiting for your review any more") : Translation.tr("It isn't open in your repositories any more");
        if (now?.headOid && now.headOid !== pr.headOid)
            return Translation.tr("New commits came: look at them first");
        return root.actionsFor(now ?? pr).includes(action) ? "" : Translation.tr("GitHub wouldn't take it as it stands now");
    }
    // What was asked for and didn't run, by url: { title, why }, said where its outcome would be, or over the lists once
    // its row is gone. Kept as the outcomes are, or until something is asked of it again.
    property var dropped: ({})
    readonly property string droppedText: Object.entries(root.dropped)
        .filter(([url]) => !root.prs.some(pr => pr.url === url) && !root.ownPrs.some(pr => pr.url === url))
        .map(([, item]) => `${item.title}: ${item.why}`).join("\n")
    function drop(pr, why) {
        const others = Object.assign({}, root.dropped);
        delete others[pr.url];
        root.dropped = why.length > 0 ? Object.assign(others, {[pr.url]: {title: pr.title, why}}) : others;
    }
    // Runs it, or says why not
    function act(pr, action, now) {
        const why = root.blockedBy(pr, action, now ?? pr) || (root.canAct ? "" : Translation.tr("Another one is under way: try again when it ends"));
        root.drop(pr, why);
        if (why.length > 0)
            return;
        if (Fixture.active) { // The demo's pull requests are made up: done at once, and nothing asked
            root.outcomes = Object.assign({}, root.outcomes, {[pr.url]: {state: "done", message: root.actions[action].done}});
            return;
        }
        root.outcomes = Object.assign({}, root.outcomes, {[pr.url]: {state: "running", message: ""}});
        actionRunner.url = pr.url;
        actionRunner.action = action;
        actionRunner.command = root.actions[action].command(pr);
        actionRunner.timedOut = false;
        actionRunner.running = true;
        actionTimeout.restart();
    }
    // An action ended, gone through or not: what shows that pull request reads it again
    signal acted(string url)
    // The tab shows them, or is still sliding away
    readonly property bool inTab: (GlobalStates.sidebarLeftOpen || GlobalStates.sidebarLeftSlide.shown) && LeftSidebar.tab === "github"
    onInTabChanged: if (!root.inTab) root.forgetOutcomes()
    // As the card closes, unless a row of it opened the tab, and as the tab does. One still running stays, so nothing
    // else starts before it ends, and goes as it ends.
    function forgetOutcomes() {
        if (GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "github")
            return;
        root.dropped = {};
        const kept = {};
        for (const [url, outcome] of Object.entries(root.outcomes)) {
            if (outcome.state === "running")
                kept[url] = Object.assign({}, outcome, {forgotten: true});
        }
        const finished = Object.keys(root.outcomes).length > Object.keys(kept).length;
        root.outcomes = kept;
        if (finished && !root.acting)
            root.refreshPrs();
    }

    // GitHub's pull requests as the views show them, whole (Fields): one with no address is dropped, as nothing could
    // open it; one with no title is "Untitled"; its repository, author and the time of its last change are "" and its number 0
    // when the answer lacks them, and its row shows without them. `errors` are those beside the answer, each path from the
    // pull request's place in the list: one without checks and one whose checks GitHub couldn't read are both null, and only
    // the error tells them apart (`checksUnread`).
    function readPrs(nodes, errors = []) {
        return Fields.list(nodes, pr => {
            const at = nodes.indexOf(pr);
            const rollup = pr.commits?.nodes?.[0]?.commit?.statusCheckRollup;
            return Fields.text(pr.url).length === 0 ? null : {
                number: Number.isInteger(pr.number) && pr.number > 0 ? pr.number : 0,
                title: Fields.text(pr.title, Translation.tr("Untitled")),
                url: pr.url,
                repo: Fields.text(pr.repository?.nameWithOwner),
                updatedAt: Fields.date(pr.updatedAt),
                author: Fields.text(pr.author?.login),
                isDraft: !!pr.isDraft,
                reviewDecision: pr.reviewDecision ?? null,
                checkStatus: rollup?.state ?? null,
                checksUnread: !rollup?.state && (rollup !== null || errors.some(error => !error.path?.length
                    || error.path[0] === at && (error.path.length === 1 || error.path[1] === "commits"))),
                failedChecks: Fields.list(rollup?.contexts?.nodes, check => check)
                    .filter(check => root.failedConclusions.includes(check.conclusion ?? check.state))
                    .map(check => Fields.text(check.name ?? check.context)).filter(name => name.length > 0),
                running: root.readRunning(rollup),
                mergeable: pr.mergeable ?? null,
                mergeState: pr.mergeStateStatus ?? null,
                headOid: Fields.text(pr.headRefOid),
            };
        });
    }
    // How far a commit's checks are: { done, total, minutes }, the minutes those that run now have run for at most, as this
    // answer came. No total where GitHub gave only the first of them, and no minutes where none has started; null with
    // none running.
    function readRunning(rollup) {
        const checks = Fields.list(rollup?.contexts?.nodes, check => check);
        const running = checks.filter(check => root.runningStates.includes(check.conclusion ?? check.state ?? ""));
        if (running.length === 0)
            return null;
        const started = running.map(check => new Date(check.startedAt ?? check.createdAt ?? "").getTime()).filter(at => at > 0);
        return {
            done: checks.length - running.length,
            total: Fields.number(rollup.contexts.totalCount) > checks.length ? 0 : checks.length,
            minutes: started.length > 0 ? Math.max(0, Math.floor((Date.now() - Math.min(...started)) / 60000)) : -1,
        };
    }
    // gh as a command for a Process. Through bash, as a program that can't be started never exits, which would leave its
    // load waiting for good; nor does one that gets no answer, so it has a minute.
    function gh(args) {
        return ["bash", "-c", "exec timeout 60 gh \"$@\"", "gh", ...args];
    }
    // What a gh that failed says, in one line
    function failure(exitCode, said) {
        return exitCode === 124 ? Translation.tr("GitHub didn't answer") // timeout's
            : said.trim().split("\n")[0] || Translation.tr("Couldn't reach GitHub - is 'gh' installed and logged in?");
    }
    // The errors beside a GraphQL answer. A gh that failed and names none still failed, at no part in particular.
    function errorsIn(answer, exitCode, said) {
        return answer?.errors?.length > 0 ? answer.errors : exitCode === 0 ? [] : [{message: root.failure(exitCode, said)}];
    }
    // One search's part of the answer, with the errors that name it (its alias comes first in their path) or none. What
    // it found is taken even with an error beside it; no list at all leaves what is held.
    function settleSearch(load, key, data, said) {
        const nodes = data[key]?.nodes;
        const errors = said.filter(item => !item.path || item.path[0] === key);
        const error = errors[0];
        if (nodes)
            load.succeed(root.readPrs(nodes, errors.map(item => ({path: item.path?.slice(2)}))));
        if (error || !nodes)
            load.fail("unreachable", error?.message ?? Translation.tr("GitHub answered only in part"));
    }
    // An organisation with no login is dropped: its page and its picture are named by it
    function readOrgs(orgs) {
        return Fields.list(orgs, org => Fields.text(org.login).length === 0 ? null : {
            login: org.login,
            avatarUrl: Fields.text(org.avatar_url),
            url: `https://github.com/orgs/${org.login}/repositories`,
        });
    }

    function relativeTime(iso) {
        const then = new Date(iso);
        if (isNaN(then.getTime()))
            return "";
        const diffMinutes = Math.max(0, Math.round((Date.now() - then.getTime()) / 60000));
        if (diffMinutes < 1)
            return Translation.tr("just now");
        if (diffMinutes < 60)
            return Translation.tr("%1m ago").arg(diffMinutes);
        const diffHours = Math.round(diffMinutes / 60);
        if (diffHours < 24)
            return Translation.tr("%1h ago").arg(diffHours);
        const diffDays = Math.round(diffHours / 24);
        return Translation.tr("%1d ago").arg(diffDays);
    }

    Component.onCompleted: root.refresh()

    Process {
        id: userFetcher
        command: ["bash", "-c", //
            "set -e; " //
            + "USER_JSON=$(gh api user); " //
            + "ORGS_JSON=$(gh api user/orgs); " //
            + "jq -n --argjson user \"$USER_JSON\" --argjson orgs \"$ORGS_JSON\" '{user: $user, orgs: $orgs}'"]
        stdout: StdioCollector {
            id: userStdoutCollector
        }
        stderr: StdioCollector {
            id: userStderrCollector
        }
        onExited: (exitCode, exitStatus) => {
            if (!root.enabled) // Turned off while it was asked
                return;
            if (exitCode !== 0) {
                root.account.fail("unreachable", userStderrCollector.text.trim() || Translation.tr("Couldn't reach GitHub - is 'gh' installed and logged in?"));
                return;
            }
            try {
                const data = JSON.parse(userStdoutCollector.text || "{}");
                root.account.succeed({login: data.user?.login ?? "", name: data.user?.name ?? "", avatarUrl: data.user?.avatar_url ?? "",
                    profileUrl: data.user?.html_url ?? "", orgs: root.readOrgs(data.orgs)});
            } catch (e) {
                root.account.fail("unreachable", Translation.tr("Couldn't read GitHub's response"));
                console.error(`[Github] ${e.message}`);
            }
        }
    }

    Process {
        id: prFetcher
        stdout: StdioCollector {
            id: stdoutCollector
        }
        stderr: StdioCollector {
            id: stderrCollector
        }
        onExited: (exitCode, exitStatus) => {
            if (!root.enabled)
                return;
            // gh fails when either search has errors, but prints what the other found: kept, so a
            // review search an org refuses doesn't hide your own repos' pull requests.
            let data = null;
            try {
                data = JSON.parse(stdoutCollector.text || "null");
            } catch (e) {}
            if (!data?.data) {
                const error = exitCode === 0 ? Translation.tr("Couldn't read GitHub's response")
                    : stderrCollector.text.trim() || Translation.tr("Couldn't reach GitHub - is 'gh' installed and logged in?");
                root.own.fail("unreachable", error);
                root.review.fail("unreachable", error);
                return;
            }
            const errors = root.errorsIn(data, exitCode, stderrCollector.text);
            root.settleSearch(root.own, "own", data.data, errors);
            root.settleSearch(root.review, "review", data.data, errors);
        }
    }

    Timer { // A gh that never answers would leave every row without its actions
        id: actionTimeout
        interval: 120000
        onTriggered: {
            actionRunner.timedOut = true;
            actionRunner.running = false;
        }
    }
    Process {
        id: actionRunner
        property string url
        property string action
        property bool timedOut: false
        stderr: StdioCollector {
            id: actionStderr
        }
        onExited: (exitCode, exitStatus) => {
            actionTimeout.stop();
            const failure = actionRunner.timedOut ? Translation.tr("GitHub didn't answer")
                : exitCode === 3 && actionRunner.action === "rerun" ? Translation.tr("No failed Actions run to rerun")
                : actionStderr.text.trim().split("\n")[0] || Translation.tr("GitHub refused it");
            if (root.outcomes[actionRunner.url]?.forgotten) { // The card closed while it ran: a failure is said aloud
                const others = Object.assign({}, root.outcomes);
                delete others[actionRunner.url];
                root.outcomes = others;
                if (exitCode !== 0)
                    Quickshell.execDetached(["notify-send", "-a", "GitHub", root.actions[actionRunner.action].text + ": " + Translation.tr("that didn't go through"), failure]);
                root.refreshPrs();
                root.acted(actionRunner.url);
                return;
            }
            root.outcomes = Object.assign({}, root.outcomes, {[actionRunner.url]: exitCode === 0
                ? {state: "done", message: root.actions[actionRunner.action].done}
                : {state: "failed", message: failure}});
            root.acted(actionRunner.url);
        }
    }

    Process {
        id: minutesFetcher
        stdout: StdioCollector {
            id: minutesStdout
        }
        stderr: StdioCollector {
            id: minutesStderr
        }
        onExited: (exitCode, exitStatus) => {
            if (!root.enabled)
                return;
            if (exitCode !== 0) {
                const said = minutesStderr.text;
                if (/scope|HTTP 40[34]/.test(said))
                    root.minutes.fail("not_configured", root.minutesScopeText);
                else
                    root.minutes.fail("unreachable", said.trim().split("\n").pop() || Translation.tr("Couldn't read the Actions minutes"));
                return;
            }
            try {
                // Minutes on any runner, as the billing page counts them against the allowance.
                const items = JSON.parse(minutesStdout.text || "{}").usageItems ?? [];
                root.minutes.succeed(items.filter(item => String(item.unitType ?? "").toLowerCase() === "minutes")
                    .reduce((sum, item) => sum + (Number(item.grossQuantity) || 0), 0));
            } catch (e) {
                root.minutes.fail("unreachable", Translation.tr("Couldn't read GitHub's response"));
                console.error(`[Github] ${e.message}`);
            }
        }
    }

    Timer {
        running: root.enabled
        repeat: true
        interval: root.fetchInterval
        triggeredOnStart: false
        onTriggered: root.refresh()
    }

    // While checks run, only the pull requests (one GraphQL search; no Actions minutes) every minute, so a failure
    // shows soon after the run ends; nothing extra while none runs.
    Timer {
        running: root.enabled && !Fixture.active && root.ownRunning
        repeat: true
        interval: 60 * 1000
        onTriggered: root.refreshPrs()
    }
}
