pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

// The vault the `bw` CLI is logged in to, as the bar's Bitwarden popup shows it: unlock it, search
// its logins, copy a username, password or TOTP code, star one, save a new login, generate a password or
// passphrase, make a Send, and type a login into the focused window (autotype, from a keybind).
//
// While the vault is unlocked one `bw serve` runs, and every call asks it over a unix socket only the user can
// open (scripts/vault/bw.sh): a call takes milliseconds, where a bw process per call took three seconds. That
// process holds the vault decrypted, so it is ended on every lock and as the shell goes, and one a crashed shell
// left is ended at start, by its recorded pid. Where bw serve can't start, each call is a bw of its own again
// (`transport`), and the panel says so.
//
// The master password reaches bw on stdin and in the request's body: never an argument or a log. The session key
// that unlocking prints lives in `session` only, and reaches a bw call through its environment. The item list
// holds no secrets (jq drops them before the shell reads the JSON), and a copy goes from bw to wl-copy --sensitive
// inside one bash, so a secret never reaches the shell's memory: the copy hands back only its hash, which later
// tells whether the clipboard still holds it. --sensitive offers the x-kde-passwordManagerHint type, which
// wl-paste --watch reports as CLIPBOARD_STATE=sensitive and cliphist store then skips, so the secret
// stays out of the clipboard history. A password or notes shown on asking, and a TOTP code shown with
// its ring, are the only secrets held here, and only for the login on show. A new login reaches bw
// as JSON on stdin: never an argument, the environment or a log.
//
// A login's new password, typed or generated, lives in `draft` alone from the first key until the server has it, and
// reaches bw on stdin (set-password). It is the one secret kept past a lock: the card closing, the vault locking (its
// idle time, the lock screen, forgetVault) and a save that failed all leave it, as a password changed on a server and
// then lost is lost for good. Only a save the server confirmed, or the user's Discard, drops it.
Singleton {
    id: root

    readonly property bool enabled: ForkConfig.options.bar.bitwarden.enable
    readonly property real lockTimeout: ForkConfig.options.bar.bitwarden.lockTimeout * 60 * 1000
    readonly property int clipboardClearTime: ForkConfig.options.bar.bitwarden.clipboardClearSeconds * 1000

    // "unknown" until bw answers, "missing" (no bw), "unauthenticated" (no bw login yet), "locked"
    // or "unlocked".
    property string status: "unknown"
    // The jobs bw may be at, each its own flag, as several run at once: a check that ended over an unlock used to clear
    // "unlocking", and the unlock's wrong password was then dropped. Each job sets and clears its own only.
    property bool checking: false
    property bool unlocking: false
    property bool syncing: false
    property bool saving: false
    readonly property LoadState reading: LoadState {} // The item list's read
    // The one to say, the most telling first: "", "unlocking", "saving", "loading" (the item list), "syncing" or "checking".
    readonly property string busy: root.unlocking ? "unlocking" : root.saving ? "saving"
        : root.reading.status === "loading" || root.reading.refreshing ? "loading" : root.syncing ? "syncing" : root.checking ? "checking" : ""
    property string lastError: ""
    onLastErrorChanged: statusProc.overtaken = true
    // The vault's items, sorted by name: { id, type ("login", "note", "card", "identity" or "key"),
    // name, username, uris, folderId, folder, favorite, hasPassword, hasTotp, hasNotes, brand }.
    property var items: []
    // The vault's folders, sorted by name: { id, name }.
    property var folders: []
    // When each login was last copied from, this session only: { id: ms }.
    property var recent: ({})
    // When bw last synced with the server, 0 before it has this session; whether the last try failed.
    property real lastSync: 0
    property bool syncFailed: false
    // Kept in step with the server: on unlock, on opening when older than staleAfter, every
    // syncInterval while unlocked, and after a save or a delete.
    property int syncInterval: 10 * 60 * 1000
    readonly property int staleAfter: 2 * 60 * 1000
    // The TOTP code on show: { id, code }.
    property var totp: ({})
    // What was shown on asking, for one item: { id, password?, notes?, fields? }, fields being a
    // card's or an identity's own.
    property var revealed: ({})
    // A password bw generated, for the new-login form.
    signal generated(string password)
    // A login's new password on its way to the server: { id, name, password, generated (as bw's generator gave it, not
    // typed over), copied (since it was generated), state, error }. state: "" (none), "editing", "saving" or "failed",
    // error saying why and that it's kept.
    readonly property var noDraft: ({
            "id": "",
            "name": "",
            "password": "",
            "generated": false,
            "copied": false,
            "state": "",
            "error": ""
        })
    property var draft: root.noDraft
    // The generator may fill the draft only while nothing in it can be in use: empty, or its own and never copied.
    readonly property bool draftGeneratable: root.draft.password.length === 0 || (root.draft.generated && !root.draft.copied)
    // A draft the server has: its login's id.
    signal passwordSaved(string id)
    // What bw generated for the generator tab, held only while the tab is on show.
    property string generatedValue: ""
    // The vault's Sends, newest first: { id, name, deletionDate, accessCount, maxAccessCount }. The
    // link, which carries the key, is only ever read into the clipboard.
    property var sends: []
    readonly property bool canCreateSend: root.status === "unlocked" && !root.saving && !copyProc.running
    // A new login saved: its id.
    signal created(string id)
    // An item deleted: its id.
    signal deleted(string id)
    // The last copy, as "id:field", while the clipboard may still hold it.
    property string copied: ""

    property string session: ""
    property string copiedHash: ""

    // How bw is asked: "serve" (the one bw serve, on `socket`) or "cli" (a bw per call).
    property string transport: "cli"
    // bw serve didn't start at the last unlock: said in the popup, as each call takes seconds without it.
    property bool serveFailed: false
    readonly property string script: Quickshell.shellPath("scripts/vault/bw.sh")
    readonly property string runtimeDir: Quickshell.env("XDG_RUNTIME_DIR") ?? ""
    // Its folder, the user's alone, in the session's runtime folder: gone with the session.
    readonly property string serveDir: root.runtimeDir.length > 0 ? root.runtimeDir + "/quickshell-ii-vault" : ""
    readonly property string socket: root.serveDir + "/bw.sock"
    function call(...args) {
        return ["bash", root.script].concat(args);
    }
    // What a call needs to reach the vault; withSession for the one call bw serve can't make (a file Send).
    function callEnv(withSession) {
        if (root.transport !== "serve")
            return {
                "BW_SESSION": root.session
            };
        return withSession ? {
            "BW_SOCKET": root.socket,
            "BW_SESSION": root.session
        } : {
            "BW_SOCKET": root.socket
        };
    }

    onEnabledChanged: root.enabled ? root.checkStatus() : root.lock()
    Component.onCompleted: {
        if (!root.enabled || Fixture.active)
            return;
        if (root.serveDir.length > 0)
            Quickshell.execDetached(root.call("reap", root.serveDir));
        root.checkStatus();
    }
    Component.onDestruction: serveProc.stop()

    function checkStatus() {
        if (Fixture.active || statusProc.running || root.status === "unlocked")
            return;
        root.checking = true;
        statusProc.overtaken = false;
        statusProc.running = true;
    }

    function unlock(password) {
        if (Fixture.active || root.status !== "locked" || unlockProc.running || password.length === 0)
            return;
        root.unlocking = true;
        root.lastError = "";
        unlockProc.password = password;
        // bw serve is tried at each unlock: one that failed once (a bw update half done) may start the next time.
        root.serveFailed = false;
        root.transport = root.serveDir.length > 0 ? "serve" : "cli";
        if (root.transport === "serve")
            serveProc.start();
        // (after a lock a moment ago, the last bw serve is still ending: the unlock waits for the next to start)
        if (!serveProc.stale)
            root.startUnlock();
    }
    function startUnlock() {
        unlockProc.environment = root.transport === "serve" ? {
            "BW_SOCKET": root.socket
        } : {};
        unlockProc.stdinEnabled = true;
        unlockProc.running = true;
    }

    function lock() {
        // An unlock still running is dropped: it would open the vault behind the lock screen.
        unlockProc.running = false;
        unlockProc.password = "";
        serveProc.stop();
        root.unlocking = false;
        if (Fixture.active || root.status !== "unlocked") // The fixture's vault stays open, as unlocking would ask the real one
            return;
        // A copy cut off may have reached the clipboard already, before its hash came back.
        const copying = copyProc.running;
        root.forgetVault();
        if (copying)
            Quickshell.execDetached(["wl-copy", "--clear"]);
        else if (root.copiedHash.length > 0)
            root.clearClipboard();
        if (!Fixture.active)
            Quickshell.execDetached(["bw", "lock", "--nointeraction"]);
    }

    // Everything but the draft, which a save cut off here leaves failed: bw may have reached the server, or not.
    function forgetVault() {
        if (setPasswordProc.running)
            root.failDraft(Translation.tr("The vault locked while saving, so it may or may not be saved. The new password is kept here: unlock the vault and save it again."));
        for (const proc of [listProc, syncProc, copyProc, totpProc, revealProc, createProc, setPasswordProc, favoriteProc, deleteProc, generateProc, sendListProc, sendDeleteProc, pickProc, typeProc])
            proc.running = false;
        serveProc.stop();
        root.copyQueue = [];
        generateProc.queued = null;
        root.generatedValue = "";
        root.sends = [];
        root.session = "";
        root.items = [];
        root.folders = [];
        root.recent = {};
        root.lastSync = 0;
        root.syncFailed = false;
        root.totp = {};
        root.revealed = {};
        root.unlocking = false;
        root.syncing = false;
        root.saving = false;
        root.reading.clear();
        root.status = "locked";
    }

    function sync() {
        if (Fixture.active || root.status !== "unlocked" || syncProc.running)
            return;
        // Not touch(): the timer's syncs mustn't hold the auto-lock off.
        root.syncing = true;
        root.lastError = "";
        syncProc.environment = root.callEnv();
        syncProc.running = true;
    }

    function syncIfStale() {
        if (Date.now() - root.lastSync > root.staleAfter)
            root.sync();
    }

    function loadItems(thenSync) {
        if (!root.reading.has) // Asked again after a failure with nothing read: a first read once more
            root.reading.clear();
        root.reading.begin();
        listProc.thenSync = thenSync;
        listProc.environment = root.callEnv();
        listProc.running = true;
    }

    // The copies asked for while one was at work, each { target, command, environment, input }: they follow it
    // in turn, so a username copied and then a password both arrive.
    property var copyQueue: []
    function startCopy(job) {
        if (root.status !== "unlocked")
            return;
        if (copyProc.running) {
            if (copyProc.target !== job.target && !root.copyQueue.some(queued => queued.target === job.target))
                root.copyQueue = root.copyQueue.concat([job]);
            return;
        }
        root.touch();
        root.lastError = "";
        copyProc.target = job.target;
        copyProc.input = job.input ?? "";
        copyProc.stdinEnabled = copyProc.input.length > 0;
        copyProc.environment = Object.assign({
            "VAULT_CLEAR_SECONDS": String(Math.round(root.clipboardClearTime / 1000)),
            "VAULT_DIR": root.serveDir
        }, job.environment);
        copyProc.command = job.command;
        copyProc.running = true;
    }

    // field: "username", "password" or "totp".
    function copy(id, field) {
        root.startCopy({
            "target": id + ":" + field,
            "environment": root.callEnv(),
            "command": ["bash", "-c", "set -o pipefail; value=$(\"$0\" get \"$1\" \"$2\") || exit 1; " + root.copyTail, root.script, field, id]
        });
    }

    // What every copy ends with: the value in $value goes to the clipboard marked sensitive, and only its hash
    // comes back, which later tells whether the clipboard still holds it. A process of its own, apart from the
    // shell, clears it after VAULT_CLEAR_SECONDS if it is still there (the hash reaches it on stdin): the shell's
    // timer died with a shell restarted in those seconds, and the secret stayed on the clipboard. Each copy leaves
    // its stamp in the vault's folder, so the same value copied again isn't cleared on the first copy's time.
    readonly property string copyTail: "printf %s \"$value\" | env -u BW_SESSION -u BW_SOCKET wl-copy --sensitive >/dev/null 2>&1 || exit 2; " //
        + "hash=$(printf %s \"$value\" | sha256sum | cut -d' ' -f1); unset value; " //
        + "if [ \"${VAULT_CLEAR_SECONDS:-0}\" -gt 0 ]; then stamp=$(date +%s%N); " //
        + "[ -n \"$VAULT_DIR\" ] && (umask 077; mkdir -p \"$VAULT_DIR\" && printf %s \"$stamp\" > \"$VAULT_DIR/copied\"); " //
        + "printf '%s\\n%s\\n' \"$hash\" \"$stamp\" | env -u BW_SESSION -u BW_SOCKET setsid -f bash -c " //
        + "'read -r hash; read -r stamp; sleep \"$VAULT_CLEAR_SECONDS\"; last=$(cat \"$VAULT_DIR/copied\" 2>/dev/null); " //
        + "[ -z \"$last\" ] || [ \"$last\" = \"$stamp\" ] || exit 0; " //
        + "[ \"$(wl-paste --no-newline 2>/dev/null | sha256sum | cut -d\" \" -f1)\" = \"$hash\" ] && wl-copy --clear' " //
        + ">/dev/null 2>&1; fi; printf %s \"$hash\""

    // Something shown here rather than read from the vault, as a generated password: it reaches the
    // copy on stdin, never an argument. tag names what it was: \"generated:text\".
    function copyText(text, tag) {
        if (text.length === 0)
            return;
        root.startCopy({
            "target": tag,
            "input": text,
            "environment": {},
            "command": ["bash", "-c", "set -o pipefail; value=$(cat); " + root.copyTail]
        });
    }

    // The login's current code, shown in its detail; asked again as each 30 s window ends.
    function getTotp(id) {
        if (root.status !== "unlocked")
            return;
        if (totpProc.running) {
            totpProc.next = id;
            return;
        }
        totpProc.target = id;
        totpProc.next = "";
        totpProc.environment = root.callEnv();
        totpProc.command = root.call("get", "totp", id);
        totpProc.running = true;
    }

    // field: "password" or "notes", shown until another login is, or hide().
    function reveal(id, field) {
        if (root.status !== "unlocked" || revealProc.running)
            return;
        root.touch();
        if (root.revealed.id !== id)
            root.revealed = {};
        revealProc.target = id;
        revealProc.field = field;
        revealProc.environment = root.callEnv();
        // A card's or an identity's fields, from the item inside one bash: its login and notes stay out.
        revealProc.command = field === "fields" ? ["bash", "-c", "set -o pipefail; \"$0\" get item \"$1\" | jq -c '.card // .identity // {}'", //
            root.script, id] : root.call("get", field, id);
        revealProc.running = true;
    }

    function hide() {
        revealProc.running = false;
        root.revealed = {};
    }

    // bw's own generator rather than Math.random, which isn't meant for secrets. options: { length, upper, lower,
    // digits, symbols }, at least one set on. For the new-login form, which the generated signal hands it to.
    function generate(options) {
        root.runGenerate(root.passwordArgs(options), "form");
    }
    // bw generate's arguments for a password, or null with no set to draw from.
    function passwordArgs(options) {
        const sets = [options.upper ? "-u" : "", options.lower ? "-l" : "", options.digits ? "-n" : "", options.symbols ? "-s" : ""]
            .filter(flag => flag.length > 0);
        return sets.length > 0 ? sets.concat(["--length", String(options.length)]) : null;
    }

    // The generator tab's: options { mode: "password" or "passphrase", length, lower, upper, digits,
    // symbols, words, separator, capitalize, number }. The result is generatedValue, there only
    // while the tab is on show (clearGenerated).
    function generateWith(options) {
        if (options.mode === "passphrase") {
            root.runGenerate(["--passphrase", "--words", String(options.words), "--separator", options.separator]
                .concat(options.capitalize ? ["--capitalize"] : [], options.number ? ["--includeNumber"] : []), "tab");
            return;
        }
        root.runGenerate(root.passwordArgs(options), "tab");
    }
    // destination: "form" (the generated signal), "tab" (generatedValue) or "draft:" and the draft's login id.
    function runGenerate(args, destination) {
        if (!args)
            return;
        if (generateProc.running) {
            generateProc.queued = {
                "args": args,
                "destination": destination
            };
            return;
        }
        root.touch();
        generateProc.destination = destination;
        generateProc.environment = root.status === "unlocked" && root.transport === "serve" ? root.callEnv() : {};
        generateProc.command = root.call("generate").concat(args);
        generateProc.running = true;
    }
    function clearGenerated() {
        root.generatedValue = "";
    }

    function validSendInput(type, content, password) {
        return (type === "file" ? content.startsWith("/") && !content.endsWith("/") : content.trim().length > 0)
            && (password.length === 0 || password.trim().length > 0);
    }

    function createSend(fields) {
        const isFile = fields.type === "file";
        const content = (isFile ? fields.filePath : fields.text) ?? "";
        const password = fields.password ?? "";
        if (!root.canCreateSend || !root.validSendInput(fields.type ?? "text", content, password))
            return;
        root.startCopy({
            "target": "send:new",
            "environment": root.callEnv(isFile),
            "command": ["bash", "-c", "set -o pipefail; value=$(\"$0\" send-create \"$1\") || exit $?; " //
                + "[ -n \"$value\" ] && [ \"$value\" != null ] || exit 1; " + root.copyTail, root.script, isFile ? content : ""],
            "input": JSON.stringify({
            "name": fields.name.length > 0 ? fields.name : isFile ? content.split("/").pop() : content.slice(0, 24),
            "notes": null,
            "type": isFile ? 1 : 0,
            "text": isFile ? null : {
                "text": content,
                "hidden": false
            },
            "file": isFile ? { "fileName": content } : null,
            "deletionDate": new Date(Date.now() + fields.days * 86400000).toISOString(),
            "expirationDate": null,
            "maxAccessCount": fields.maxAccess > 0 ? fields.maxAccess : null,
            "disabled": false,
            "hideEmail": false,
            "password": password.length > 0 ? password : null
            })
        });
    }

    function copySendLink(id) {
        root.startCopy({
            "target": "send:" + id,
            "environment": root.callEnv(),
            "command": ["bash", "-c", "set -o pipefail; value=$(\"$0\" send-link \"$1\") || exit 1; " //
                + "[ -n \"$value\" ] && [ \"$value\" != null ] || exit 1; " + root.copyTail, root.script, id]
        });
    }

    function listSends() {
        if (root.status !== "unlocked" || sendListProc.running)
            return;
        sendListProc.environment = root.callEnv();
        sendListProc.running = true;
    }

    function deleteSend(id) {
        if (root.status !== "unlocked" || sendDeleteProc.running)
            return;
        root.touch();
        root.lastError = "";
        sendDeleteProc.environment = root.callEnv();
        sendDeleteProc.command = root.call("send-delete", id);
        sendDeleteProc.running = true;
    }

    // A picker or a typing under way.
    readonly property bool typing: pickProc.running || typeProc.running

    // Typing a login into the window that had the focus: a picker (fuzzel) over the logins' names, then
    // bw hands the chosen one's fields to wtype on a pipe. They never touch the clipboard, an argument
    // or a log. kind: "both" (username, Tab, password), "password", "username" or "totp".
    function autotype(kind) {
        if (root.status !== "unlocked") {
            Quickshell.execDetached(["notify-send", "-a", "Bitwarden", Translation.tr("Bitwarden is locked"), Translation.tr("Unlock it from the bar first.")]);
            return;
        }
        if (pickProc.running || typeProc.running)
            return;
        const field = kind === "totp" ? "totp" : kind === "username" ? "username" : "password";
        pickProc.kind = kind;
        pickProc.candidates = root.items.filter(item => item.type === "login" && (field === "totp" ? item.hasTotp : field === "username" ? item.username.length > 0 : item.hasPassword));
        if (pickProc.candidates.length === 0)
            return;
        pickProc.input = pickProc.candidates.map(item => [item.name, item.username].filter(part => part.length > 0).join("  ·  ").replace(/[\n\t]/g, " ")).join("\n") + "\n";
        pickProc.stdinEnabled = true;
        pickProc.running = true;
    }

    // fields: { name, username, password, uri, notes, folderId }. The item goes to bw on stdin.
    function createItem(fields) {
        if (root.status !== "unlocked" || createProc.running || fields.name.length === 0)
            return;
        root.touch();
        root.saving = true;
        root.lastError = "";
        createProc.item = JSON.stringify({
            "organizationId": null,
            "collectionIds": null,
            "folderId": fields.folderId.length > 0 ? fields.folderId : null,
            "type": 1,
            "name": fields.name,
            "notes": fields.notes.length > 0 ? fields.notes : null,
            "favorite": false,
            "fields": [],
            "login": {
                "uris": fields.uri.length > 0 ? [{
                        "match": null,
                        "uri": fields.uri
                    }] : [],
                "username": fields.username.length > 0 ? fields.username : null,
                "password": fields.password.length > 0 ? fields.password : null,
                "totp": null
            },
            "secureNote": null,
            "card": null,
            "identity": null,
            "reprompt": 0
        });
        createProc.environment = root.callEnv();
        createProc.running = true;
    }

    // The draft for a login: the one it has, else a new one. While another login's is unsaved, that one comes back
    // instead: a draft is never dropped but by discardDraft, nor two held at once.
    function beginDraft(id, name) {
        if (root.draft.state === "")
            root.draft = Object.assign({}, root.noDraft, {
                "id": id,
                "name": name,
                "state": "editing"
            });
        return root.draft;
    }
    function changeDraft(changes) {
        root.draft = Object.assign({}, root.draft, changes);
    }
    function failDraft(error) {
        root.changeDraft({
            "state": "failed",
            "error": error
        });
    }
    // Typed: no longer the generator's. Not while it's on its way.
    function setDraftText(text) {
        if (root.draft.state === "" || root.draft.state === "saving" || text === root.draft.password)
            return;
        root.touch();
        root.changeDraft({
            "password": text,
            "generated": false,
            "state": "editing",
            "error": ""
        });
    }
    // options as generate()'s. The answer lands only in this draft, and only if it may still be replaced then.
    function generateDraft(options) {
        if (root.draft.state === "" || root.draft.state === "saving" || !root.draftGeneratable)
            return;
        root.runGenerate(root.passwordArgs(options), "draft:" + root.draft.id);
    }
    // Once at a time; it stays the draft's until the server says it has it.
    function saveDraft() {
        if (Fixture.active || root.draft.state === "" || root.draft.state === "saving" || root.draft.password.length === 0 || setPasswordProc.running)
            return;
        if (root.status !== "unlocked") {
            root.failDraft(Translation.tr("The vault is locked, so it isn't saved. The new password is kept here: unlock the vault and save it again."));
            return;
        }
        root.touch();
        root.changeDraft({
            "state": "saving",
            "error": ""
        });
        setPasswordProc.target = root.draft.id;
        setPasswordProc.input = root.draft.password;
        setPasswordProc.environment = root.callEnv();
        setPasswordProc.command = root.call("set-password", root.draft.id);
        setPasswordProc.stdinEnabled = true;
        setPasswordProc.running = true;
    }
    function discardDraft() {
        if (root.draft.state !== "saving")
            root.draft = root.noDraft;
    }
    // Through the copy every secret takes, which clears the clipboard again.
    function copyDraft() {
        if (root.draft.password.length === 0)
            return;
        root.changeDraft({
            "copied": true
        });
        root.copyText(root.draft.password, "draft:password");
    }

    // To the vault's trash, as the browser extension's delete.
    function deleteItem(id) {
        if (root.status !== "unlocked" || deleteProc.running)
            return;
        root.touch();
        root.lastError = "";
        deleteProc.target = id;
        deleteProc.environment = root.callEnv();
        deleteProc.command = root.call("delete", id);
        deleteProc.running = true;
    }

    // The star, kept in the vault: the item is read, changed and written back inside one bash.
    function toggleFavorite(id) {
        if (root.status !== "unlocked" || favoriteProc.running)
            return;
        root.touch();
        root.lastError = "";
        favoriteProc.environment = root.callEnv();
        favoriteProc.command = root.call("favorite", id);
        favoriteProc.running = true;
    }

    function nextCopy() {
        if (root.copyQueue.length === 0)
            return;
        const next = root.copyQueue[0];
        root.copyQueue = root.copyQueue.slice(1);
        root.startCopy(next);
    }

    // Only if it still holds what we copied: something copied since is left alone.
    function clearClipboard() {
        clearTimer.stop();
        clearProc.environment = {
            "COPIED_HASH": root.copiedHash
        };
        clearProc.running = true;
        root.copiedHash = "";
        root.copied = "";
    }

    // Using the vault puts the auto-lock back to its full time.
    function touch() {
        if (root.status === "unlocked")
            lockTimer.restart();
    }

    // bw's own last line of complaint, or ours.
    function complaint(text, fallback) {
        const lines = text.split("\n").map(line => line.trim()).filter(line => line.length > 0);
        return lines.length > 0 ? lines[lines.length - 1] : fallback;
    }

    // Locked behind our back: a bw lock in a terminal, or another bw unlock replacing our session.
    function lockedElsewhere(stderr) {
        if (!/vault is locked/i.test(stderr))
            return false;
        root.forgetVault();
        return true;
    }

    Connections {
        target: GlobalStates
        // The lock screen, which also comes before every suspend (hypridle's before_sleep_cmd).
        function onScreenLockedChanged() {
            if (GlobalStates.screenLocked)
                root.lock();
        }
    }

    Timer {
        id: lockTimer
        interval: Math.max(1, root.lockTimeout)
        running: root.status === "unlocked" && root.lockTimeout > 0
        onTriggered: root.lock()
    }

    Timer {
        interval: Math.max(1, root.syncInterval)
        running: root.status === "unlocked"
        repeat: true
        onTriggered: root.sync()
    }

    Timer {
        id: clearTimer
        interval: Math.max(1, root.clipboardClearTime)
        onTriggered: root.clearClipboard()
    }

    Process {
        id: statusProc
        command: ["bash", "-c", "command -v bw >/dev/null || exit 127; bw status --nointeraction"]
        stdout: StdioCollector {
            id: statusOut
        }
        stderr: StdioCollector {
            id: statusErr
        }
        property bool overtaken: false // An error was said since it started, which isn't its to clear
        onExited: exitCode => {
            root.checking = false;
            if (root.status === "unlocked")
                return;
            if (exitCode === 127) {
                root.status = "missing";
                return;
            }
            try {
                // Without our session, bw can't tell an unlocked vault from a locked one.
                root.status = JSON.parse(statusOut.text).status === "unauthenticated" ? "unauthenticated" : "locked";
                if (!statusProc.overtaken)
                    root.lastError = "";
            } catch (e) {
                root.lastError = root.complaint(statusErr.text, Translation.tr("bw didn't say how the vault is"));
            }
        }
    }

    // The one bw the calls ask while the vault is unlocked. It says nothing the shell reads.
    Process {
        id: serveProc
        command: root.call("serve", root.serveDir)
        // An unlock right after a lock finds the last one still ending: the next starts once it has.
        property bool stale: false
        function start() {
            serveProc.stale = serveProc.running;
            serveProc.running = true;
        }
        function stop() {
            serveProc.stale = false;
            serveProc.running = false;
        }
        onExited: {
            if (serveProc.stale) {
                serveProc.stale = false;
                serveProc.running = true;
                root.startUnlock();
                return;
            }
            // Ended behind our back (killed, or crashed): the vault it held is gone with it.
            if (root.status === "unlocked" && root.transport === "serve") {
                root.forgetVault();
                root.lastError = Translation.tr("bw serve stopped, so the vault is locked");
            }
        }
    }

    Process {
        id: unlockProc
        command: root.call("unlock")
        // The master password, held until bw has it: written to its stdin, never its environment or arguments.
        property string password: ""
        stdinEnabled: true
        onStarted: {
            unlockProc.write(unlockProc.password);
            unlockProc.stdinEnabled = false;
        }
        // Read as it comes rather than collected, so the session key isn't kept in a buffer too.
        property string said: ""
        stdout: SplitParser {
            onRead: data => unlockProc.said += data
        }
        stderr: StdioCollector {
            id: unlockErr
        }
        onExited: exitCode => {
            unlockProc.environment = {};
            const session = unlockProc.said.trim();
            unlockProc.said = "";
            // bw serve isn't there to ask (an older bw, or it failed to start): a bw per call instead, as before it.
            if (exitCode === 4 && root.transport === "serve" && root.unlocking) {
                serveProc.stop();
                root.serveFailed = true;
                root.transport = "cli";
                root.startUnlock();
                return;
            }
            unlockProc.password = "";
            if (exitCode !== 0 || session.length === 0) {
                serveProc.stop();
                // Dropped by a lock (the screen's): nothing went wrong.
                if (!root.unlocking)
                    return;
                root.unlocking = false;
                root.lastError = root.complaint(unlockErr.text, Translation.tr("Couldn't unlock the vault"));
                return;
            }
            // The screen locked while bw was at it: it stays locked.
            if (GlobalStates.screenLocked) {
                serveProc.stop();
                root.unlocking = false;
                Quickshell.execDetached(["bw", "lock", "--nointeraction"]);
                return;
            }
            root.unlocking = false;
            root.session = session;
            root.status = "unlocked";
            // Then brought up to date, as the browser extension does on unlocking.
            root.loadItems(true);
        }
    }

    Process {
        id: listProc
        property bool thenSync: false
        // The folders, then the items, in one jq: the logins with their folder's name.
        command: ["bash", "-c", "set -o pipefail; \"$0\" list " //
            + "| jq -sc '(.[0] | map(select(.id != null))) as $folders | ($folders | map({key: .id, value: .name}) | from_entries) as $names " //
            + "| {folders: ($folders | map({id, name}) | sort_by(.name | ascii_downcase)), items: ([.[1][] | {" //
            + "id, type: ({\"1\": \"login\", \"2\": \"note\", \"3\": \"card\", \"4\": \"identity\"}[.type | tostring] // \"key\"), " //
            + "name, username: (.login.username // \"\"), uris: [(.login.uris // [])[] | .uri // empty], brand: (.card.brand // \"\"), " //
            + "folderId: (.folderId // \"\"), folder: ($names[.folderId // \"\"] // \"\"), favorite: (.favorite == true), " //
            + "hasPassword: ((.login.password // \"\") != \"\"), hasTotp: ((.login.totp // \"\") != \"\"), " //
            + "hasNotes: ((.notes // \"\") != \"\")" //
            + "}] | sort_by(.name | ascii_downcase))}'", root.script]
        stdout: StdioCollector {
            id: listOut
        }
        stderr: StdioCollector {
            id: listErr
        }
        onExited: exitCode => {
            listProc.environment = {};
            if (root.status !== "unlocked")
                return;
            if (exitCode !== 0) {
                if (!root.lockedElsewhere(listErr.text)) {
                    root.lastError = root.complaint(listErr.text, Translation.tr("Couldn't read the vault"));
                    root.reading.fail("unreachable", root.lastError);
                }
                return;
            }
            try {
                const vault = JSON.parse(listOut.text);
                root.folders = vault.folders;
                root.items = vault.items;
                root.reading.succeed(vault.items);
            } catch (e) {
                root.lastError = Translation.tr("Couldn't read the vault");
                root.reading.fail("unreachable", root.lastError);
                return;
            }
            if (listProc.thenSync)
                root.sync();
        }
    }

    Process {
        id: syncProc
        command: root.call("sync")
        stderr: StdioCollector {
            id: syncErr
        }
        onExited: exitCode => {
            syncProc.environment = {};
            if (root.status !== "unlocked")
                return;
            root.syncing = false;
            if (exitCode !== 0) {
                if (!root.lockedElsewhere(syncErr.text)) {
                    root.syncFailed = true;
                    root.lastError = root.complaint(syncErr.text, Translation.tr("Couldn't reach the server"));
                }
                return;
            }
            root.syncFailed = false;
            root.lastSync = Date.now();
            root.loadItems(false);
        }
    }

    Process {
        id: copyProc
        property string target: ""
        // What copyText and createSend hand on, on stdin: never an argument.
        property string input: ""
        onStarted: {
            if (!copyProc.stdinEnabled)
                return;
            copyProc.write(copyProc.input);
            copyProc.input = "";
            copyProc.stdinEnabled = false;
        }
        stdout: StdioCollector {
            id: copyOut
        }
        stderr: StdioCollector {
            id: copyErr
        }
        onExited: exitCode => {
            copyProc.environment = {};
            copyProc.input = "";
            if (root.status !== "unlocked")
                return;
            const hash = copyOut.text.trim();
            if (exitCode !== 0 || hash.length === 0) {
                root.copyQueue = []; // What failed this one would fail those behind it
                if (exitCode === 2)
                    root.lastError = Translation.tr("wl-copy failed: it needs a Wayland session, and wl-clipboard 2.3 or later for --sensitive");
                else if (exitCode === 3)
                    root.lastError = Translation.tr("Choose an existing regular file");
                else if (!root.lockedElsewhere(copyErr.text)) {
                    if (copyProc.target !== "send:new")
                        root.lastError = root.complaint(copyErr.text, Translation.tr("Couldn't copy it"));
                    else if (copyErr.text.trim() === "Premium status is required to use this feature.")
                        root.lastError = Translation.tr("File Sends require Bitwarden Premium");
                    else
                        root.lastError = Translation.tr("Couldn't create the Send");
                }
                return;
            }
            root.copiedHash = hash;
            root.copied = ""; // The same thing copied again is a copy too, for whoever waits on it
            root.copied = copyProc.target;
            root.recent = Object.assign({}, root.recent, {
                [copyProc.target.split(":")[0]]: Date.now()
            });
            if (root.clipboardClearTime > 0)
                clearTimer.restart();
            if (copyProc.target === "send:new")
                root.listSends();
            root.nextCopy();
        }
    }

    Process {
        id: totpProc
        property string target: ""
        property string next: ""
        // Read as it comes and dropped once read, as unlockProc's: a collector would keep it.
        property string said: ""
        stdout: SplitParser {
            onRead: data => totpProc.said += data
        }
        stderr: StdioCollector {
            id: totpErr
        }
        onExited: exitCode => {
            totpProc.environment = {};
            const code = totpProc.said.trim();
            totpProc.said = "";
            if (root.status !== "unlocked")
                return;
            if (exitCode === 0 && code.length > 0)
                root.totp = {
                    "id": totpProc.target,
                    "code": code
                };
            else
                root.lockedElsewhere(totpErr.text);
            if (totpProc.next.length > 0)
                root.getTotp(totpProc.next);
        }
    }

    Process {
        id: revealProc
        property string target: ""
        property string field: ""
        property var lines: []
        stdout: SplitParser {
            onRead: data => revealProc.lines.push(data)
        }
        stderr: StdioCollector {
            id: revealErr
        }
        onExited: exitCode => {
            revealProc.environment = {};
            const value = revealProc.lines.join("\n");
            revealProc.lines = [];
            if (root.status !== "unlocked")
                return;
            if (exitCode !== 0) {
                if (!root.lockedElsewhere(revealErr.text))
                    root.lastError = root.complaint(revealErr.text, Translation.tr("Couldn't read it"));
                return;
            }
            let shown = value;
            if (revealProc.field === "fields") {
                try {
                    shown = JSON.parse(value);
                } catch (e) {
                    root.lastError = Translation.tr("Couldn't read it");
                    return;
                }
            }
            root.revealed = Object.assign({}, root.revealed.id === revealProc.target ? root.revealed : {}, {
                "id": revealProc.target,
                [revealProc.field]: shown
            });
        }
    }

    Process {
        id: generateProc
        property string destination: ""
        // The latest request made while one was running: options changed in a row end on the last.
        property var queued: null
        property string said: ""
        stdout: SplitParser {
            onRead: data => generateProc.said += data
        }
        onExited: exitCode => {
            const password = generateProc.said.trim();
            generateProc.said = "";
            const next = generateProc.queued;
            generateProc.queued = null;
            if (exitCode === 0 && password.length > 0) {
                if (generateProc.destination === "tab")
                    root.generatedValue = password;
                else if (generateProc.destination === "form")
                    root.generated(password);
                else if (generateProc.destination === "draft:" + root.draft.id && (root.draft.state === "editing" || root.draft.state === "failed") && root.draftGeneratable)
                    root.changeDraft({
                        "password": password,
                        "generated": true,
                        "copied": false,
                        "state": "editing",
                        "error": ""
                    });
            }
            if (next)
                root.runGenerate(next.args, next.destination);
        }
    }

    Process {
        id: createProc
        property string item: ""
        // The item, read from stdin: bw prints it back, secrets and all, so only its id comes out of the call.
        command: root.call("create")
        stdinEnabled: true
        onStarted: {
            createProc.write(createProc.item);
            createProc.item = "";
            createProc.stdinEnabled = false;
        }
        stdout: StdioCollector {
            id: createOut
        }
        stderr: StdioCollector {
            id: createErr
        }
        onExited: exitCode => {
            createProc.environment = {};
            createProc.item = "";
            createProc.stdinEnabled = true;
            if (root.status !== "unlocked")
                return;
            const id = createOut.text.trim();
            root.saving = false;
            if (exitCode !== 0 || id.length === 0) {
                if (!root.lockedElsewhere(createErr.text))
                    root.lastError = root.complaint(createErr.text, Translation.tr("Couldn't save the login"));
                return;
            }
            root.created(id);
            root.sync();
        }
    }

    Process {
        id: setPasswordProc
        property string target: ""
        // The draft's password, held until bw has it on stdin: never an argument or the environment.
        property string input: ""
        onStarted: {
            setPasswordProc.write(setPasswordProc.input);
            setPasswordProc.input = "";
            setPasswordProc.stdinEnabled = false;
        }
        stdout: StdioCollector {
            id: setPasswordOut
        }
        stderr: StdioCollector {
            id: setPasswordErr
        }
        onExited: exitCode => {
            setPasswordProc.environment = {};
            setPasswordProc.input = "";
            const id = setPasswordProc.target;
            // Cut off by a lock, which has said so already
            if (root.draft.state !== "saving" || root.draft.id !== id)
                return;
            let saved = "";
            try {
                saved = JSON.parse(setPasswordOut.text).id ?? "";
            } catch (e) {}
            if (exitCode === 0 && saved === id) {
                root.draft = root.noDraft;
                if (root.revealed.id === id)
                    root.revealed = {};
                root.items = root.items.map(item => item.id === id ? Object.assign({}, item, {
                        "hasPassword": true
                    }) : item);
                root.passwordSaved(id);
                root.sync();
                return;
            }
            const said = setPasswordErr.text;
            if (root.lockedElsewhere(said))
                root.failDraft(Translation.tr("The vault was locked elsewhere, so it isn't saved. The new password is kept here: unlock the vault and save it again."));
            else if (/out of date/i.test(said)) {
                root.failDraft(Translation.tr("The entry changed elsewhere, so it isn't saved. The new password is kept here: once the vault has synced, save it again."));
                root.sync();
            } else if (/request to \S+ failed|fetch failed|ENOTFOUND|EAI_AGAIN|ECONNREFUSED|ECONNRESET|ETIMEDOUT|ENETUNREACH|EHOSTUNREACH/.test(said))
                root.failDraft(Translation.tr("The server didn't answer, so it may not be saved. The new password is kept here: save it again once you're online."));
            else
                root.failDraft(Translation.tr("Couldn't confirm the save (%1). The new password is kept here: save it again.").arg(root.complaint(said, Translation.tr("bw gave no answer"))));
        }
    }

    Process {
        id: deleteProc
        property string target: ""
        stderr: StdioCollector {
            id: deleteErr
        }
        onExited: exitCode => {
            deleteProc.environment = {};
            if (root.status !== "unlocked")
                return;
            if (exitCode !== 0) {
                if (!root.lockedElsewhere(deleteErr.text))
                    root.lastError = root.complaint(deleteErr.text, Translation.tr("Couldn't delete it"));
                return;
            }
            root.items = root.items.filter(item => item.id !== deleteProc.target);
            root.deleted(deleteProc.target);
            root.sync();
        }
    }

    Process {
        id: favoriteProc
        stdout: StdioCollector {
            id: favoriteOut
        }
        stderr: StdioCollector {
            id: favoriteErr
        }
        onExited: exitCode => {
            favoriteProc.environment = {};
            if (root.status !== "unlocked")
                return;
            try {
                const changed = JSON.parse(favoriteOut.text);
                root.items = root.items.map(item => item.id === changed.id ? Object.assign({}, item, {
                        "favorite": changed.favorite
                    }) : item);
            } catch (e) {
                if (!root.lockedElsewhere(favoriteErr.text))
                    root.lastError = root.complaint(favoriteErr.text, Translation.tr("Couldn't star it"));
            }
        }
    }

    Process {
        id: sendListProc
        command: ["bash", "-c", "set -o pipefail; \"$0\" send-list | jq -c 'map({id, name, deletionDate, accessCount, maxAccessCount}) | sort_by(.deletionDate) | reverse'", root.script]
        stdout: StdioCollector {
            id: sendListOut
        }
        stderr: StdioCollector {
            id: sendListErr
        }
        onExited: exitCode => {
            sendListProc.environment = {};
            if (root.status !== "unlocked")
                return;
            if (exitCode !== 0) {
                if (!root.lockedElsewhere(sendListErr.text))
                    root.lastError = root.complaint(sendListErr.text, Translation.tr("Couldn't read the Sends"));
                return;
            }
            try {
                root.sends = JSON.parse(sendListOut.text);
            } catch (e) {
                root.lastError = Translation.tr("Couldn't read the Sends");
            }
        }
    }

    Process {
        id: sendDeleteProc
        stderr: StdioCollector {
            id: sendDeleteErr
        }
        onExited: exitCode => {
            sendDeleteProc.environment = {};
            if (root.status !== "unlocked")
                return;
            if (exitCode !== 0) {
                if (!root.lockedElsewhere(sendDeleteErr.text))
                    root.lastError = root.complaint(sendDeleteErr.text, Translation.tr("Couldn't delete the Send"));
                return;
            }
            root.listSends();
        }
    }

    Process {
        id: pickProc
        property string kind: ""
        property var candidates: []
        property string input: ""
        command: ["fuzzel", "--dmenu", "--index", "--prompt", "Type > "]
        stdinEnabled: true
        onStarted: {
            pickProc.write(pickProc.input);
            pickProc.input = "";
            pickProc.stdinEnabled = false;
        }
        stdout: StdioCollector {
            id: pickOut
        }
        onExited: exitCode => {
            const picked = pickProc.candidates[parseInt(pickOut.text.trim())];
            const kind = pickProc.kind;
            pickProc.candidates = [];
            pickProc.input = "";
            pickProc.stdinEnabled = true;
            if (exitCode !== 0 || !picked || root.status !== "unlocked")
                return;
            root.touch();
            typeProc.environment = root.callEnv();
            // Typed after the picker has closed and the window under it has the focus back.
            const get = field => `"$0" get ${field} "$1" | env -u BW_SESSION -u BW_SOCKET wtype -`;
            typeProc.command = ["bash", "-c", "set -o pipefail; sleep 0.25; " + (kind === "both" ? `${get("username")} && wtype -k Tab && ${get("password")}` : get(kind)), root.script, picked.id];
            typeProc.running = true;
        }
    }

    Process {
        id: typeProc
        stderr: StdioCollector {
            id: typeErr
        }
        onExited: exitCode => {
            typeProc.environment = {};
            if (exitCode !== 0 && !root.lockedElsewhere(typeErr.text))
                root.lastError = root.complaint(typeErr.text, Translation.tr("Couldn't type it"));
        }
    }

    // The popup asked for from a key (Super+Ctrl+P): the pill on the focused screen opens it, its field ready.
    signal toggleRequested()

    IpcHandler {
        target: "bitwarden"
        function toggle(): void {
            root.toggleRequested();
        }
        function autotype(): void {
            root.autotype("both");
        }
        function autotypePassword(): void {
            root.autotype("password");
        }
        function autotypeUsername(): void {
            root.autotype("username");
        }
        function autotypeTotp(): void {
            root.autotype("totp");
        }
    }

    Process {
        id: clearProc
        command: ["bash", "-c", "[ \"$(wl-paste --no-newline 2>/dev/null | sha256sum | cut -d' ' -f1)\" = \"$COPIED_HASH\" ] && wl-copy --clear"]
        onExited: clearProc.environment = {}
    }
}
