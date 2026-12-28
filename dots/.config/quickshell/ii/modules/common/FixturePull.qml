pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import qs.services

// The fixture's page of a pull request (GithubPull), as GitHub's own answer, so it's read as a real one is: the demo's
// in a few lines of each part, and `worst` past what any part shows at once. All invented.
Singleton {
    id: root
    property bool worst: false // Fixture.apply's
    readonly property string at: new Date(DateTime.clock.date.getTime() - 5400000).toISOString()

    readonly property string demoPatch: `@@ -12,7 +12,9 @@ def plan(backups, today):
     due = [b for b in backups if b.next_restore <= today]
     if not due:
         return []
-    due.sort(key=lambda b: b.name)
+    # The oldest check first, so none waits a second month
+    due.sort(key=lambda b: (b.last_restore, b.name))
+    due = due[:MAX_PER_NIGHT]
     return [Restore(b, into=SCRATCH) for b in due]
 
 
@@ -41,4 +43,4 @@ def main():
     for restore in plan(read_backups(), date.today()):
-        restore.run()
+        restore.run(verify=True)
         report(restore)
     return 0`
    readonly property var paths: root.worst
        ? Array.from({length: 100}, (_, i) => `services/regional-backup-and-disaster-recovery/${i % 2 ? "generated" : "internal"}/snapshots/recovery_window_calculation_${i}.generated.ts`)
        : ["backup/restore.py", "backup/schedule.toml", "docs/restore.md", "tests/test_restore.py"]

    function patches() {
        const long = root.worst ? "@@ -1,2 +1,40000 @@\n" + Array.from({length: 40000}, (_, i) => `+export const window${i} = "${"0123456789".repeat(i % 97 === 0 ? 200 : 4)}";`).join("\n") : "";
        // The second one is a file GitHub gives no changes of, in worst
        return root.paths.reduce((all, path, i) => {
            all[path] = root.worst && i === 1 ? null : {text: root.worst ? long : root.demoPatch, cut: false};
            return all;
        }, {});
    }
    function log() {
        const line = text => `tests\tRun the tests\t2026-12-10T08:01:12.0000000Z ${text}`;
        return ["##[group]Run python3 -m unittest", "test_a_month_with_no_restore_is_due (test_restore.PlanTest) ... ok",
            "test_the_oldest_check_comes_first (test_restore.PlanTest) ... FAIL", "",
            "AssertionError: Lists differ: ['photos', 'documents'] != ['documents', 'photos']", "",
            "Ran 14 tests in 0.412s", "FAILED (failures=1)", "##[error]Process completed with exit code 1."].map(line).join("\n");
    }
    function answer(pull) {
        const failing = pull.checkStatus === "FAILURE" || pull.checkStatus === "ERROR";
        const actions = (id, name, conclusion) => ({databaseId: id, name, conclusion, detailsUrl: `${pull.url}/checks`,
            checkSuite: {app: {slug: "github-actions"}, workflowRun: {workflow: {name: "CI"}}},
            steps: {nodes: [{name: "Set up job", conclusion: "SUCCESS"}, {name: "Run the tests", conclusion}]},
            annotations: {nodes: conclusion === "FAILURE" ? [{message: "Process completed with exit code 1.", annotationLevel: "FAILURE", path: ".github"}] : []}});
        const say = (id, login, body, more) => Object.assign({id, author: {login}, body, createdAt: root.at, submittedAt: root.at}, more);
        const long = Array.from({length: 400}, (_, i) => `- [ ] ${i}. ${"Rehearse the recovery of the regional snapshots ".repeat(3)}`).join("\n");
        return {
            number: pull.number, title: pull.title, url: pull.url, isDraft: pull.isDraft, mergeable: pull.mergeable, mergeStateStatus: pull.mergeState,
            headRefOid: pull.headOid, updatedAt: pull.updatedAt, author: {login: pull.author}, repository: {nameWithOwner: pull.repo},
            reviewDecision: pull.reviewDecision, commits: {nodes: [{commit: {statusCheckRollup: {state: pull.checkStatus}}}]},
            state: "OPEN", baseRefName: "main", headRefName: root.worst ? "feature/" + "regional-recovery-".repeat(12) : "restore-schedule",
            body: root.worst ? long : "A backup nobody has restored is a hope, not a backup. This checks one a night, the oldest check first.\n\n"
                + "- Each restore goes to a scratch folder and is compared with its source\n- Three a night at most, so the disk is free by the morning\n\n"
                + "<!-- Tell the reviewer what to look at -->\nThe schedule itself is unchanged.",
            additions: root.worst ? 4000000 : 86, deletions: root.worst ? 2 : 17, changedFiles: root.worst ? 2400 : root.paths.length,
            files: {nodes: root.paths.map((path, i) => ({path, additions: root.worst ? 40000 : [41, 6, 24, 15][i], deletions: root.worst ? 0 : [12, 2, 3, 0][i],
                changeType: i === 3 ? "ADDED" : "MODIFIED"}))},
            comments: {totalCount: root.worst ? 300 : 1, nodes: root.worst ? Array.from({length: 50}, (_, i) => say(`comment-${i}`, "a-reviewer-with-a-very-long-login-name", long))
                : [say("comment-1", "user2", "Does it leave anything behind if a restore fails half way?")]},
            reviews: {totalCount: 1, nodes: [say("review-1", "user3", "Good idea. One question on the order.", {state: "COMMENTED", comments: {nodes: [
                say("line-1", "user3", "Why not by size too?", {path: root.paths[0], line: 16})]}})]},
            head: {nodes: [{commit: {statusCheckRollup: {contexts: {totalCount: root.worst ? 140 : 3, nodes: root.worst
                ? Array.from({length: 100}, (_, i) => actions(i + 1, `recovery-window (region-${i}, encrypted, verified)`, i % 3 ? "SUCCESS" : "FAILURE"))
                : [actions(1, "lint", "SUCCESS"), actions(2, "tests", failing ? "FAILURE" : "SUCCESS"), {databaseId: 3, name: "docs", conclusion: "SKIPPED"}]}}}}]},
        };
    }
}
