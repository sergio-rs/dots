pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.functions
import Quickshell;
import Quickshell.Io;
import QtQuick;

/**
 * For storing sensitive data in the keyring.
 * Use this for small data only, since it stores a JSON of the contents directly and doesn't use a database.
 */
Singleton {
    id: root

    signal dataChanged()
    // Emitted after every lookup that reached the keyring (found or not), unlike `loaded`,
    // which only changes on the first one.
    signal fetched()

    property bool loaded: false
    property var keyringData: ({})
    
    property var properties: {
        "application": "illogical-impulse",
        "explanation": Translation.tr("For storing API keys and other sensitive information"),
    }
    property var propertiesAsArgs: Object.keys(root.properties).reduce(
        function(arr, key) {
            return arr.concat([key, root.properties[key]]);
        }, []
    )
    property string keyringLabel: Translation.tr("%1 Safe Storage").arg("illogical-impulse")

    // Writes queued by setNestedField, as [path, value] pairs, until the save applies them.
    property var pendingWrites: []

    // A copy of `data` with `path` set to `value`. Every object along the path is a new one,
    // so bindings on any level see the change.
    function withField(data, path, value) {
        const result = Object.assign({}, data);
        let obj = result;
        for (let i = 0; i < path.length - 1; ++i) {
            const child = obj[path[i]];
            obj[path[i]] = (child && typeof child === "object") ? Object.assign({}, child) : {};
            obj = obj[path[i]];
        }
        obj[path[path.length - 1]] = value;
        return result;
    }

    // Other Quickshell processes (the Settings window is one) write the same keyring entry, so a
    // save re-reads it and applies only this change on top. Writing what's in memory instead
    // would drop whatever another process saved since this one last read it.
    function setNestedField(path, value) {
        root.keyringData = root.withField(root.keyringData || {}, path, value);
        if (Fixture.active) // The fixture keeps its keys in memory: the keyring is never read or written
            return root.dataChanged();
        root.pendingWrites = [...root.pendingWrites, [path, value]];
        if (!mergeRead.running && !saveData.running)
            mergeRead.running = true;
    }

    function fetchKeyringData() {
        // console.log("[KeyringStorage] Fetching keyring data...");
        // console.log("[KeyringStorage] getData command:'" + getData.command.join("' '") + "'");
        if (Fixture.active) {
            root.loaded = true;
            return root.fetched();
        }
        getData.running = true;
    }

    function saveKeyringData() {
        if (Fixture.active)
            return;
        saveData.stdinEnabled = true;
        saveData.running = true;
    }

    Process {
        id: saveData
        command: [
            "secret-tool", "store", "--label=" + keyringLabel,
            ...propertiesAsArgs,
        ]
        onRunningChanged: {
            if (saveData.running) {
                // console.log("[KeyringStorage] Saving with command: '" + saveData.command.join("' '") + "'");
                saveData.write(JSON.stringify(root.keyringData));
                root.dataChanged()
                stdinEnabled = false // End input stream
            }
        }
        onExited: {
            // Fields set while this save was running get a save of their own.
            if (root.pendingWrites.length > 0)
                mergeRead.running = true;
            else // The shell's own copy, when this is the Settings window
                Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "shellKeys", "keyringChanged"]);
        }
    }

    Process {
        id: mergeRead
        command: ["bash", "-c", `${Directories.scriptPath}/keyring/try_lookup.sh 2> /dev/null`]
        stdout: StdioCollector {
            onStreamFinished: {
                const stored = text.trim();
                let base = root.keyringData; // Locked or unreadable: save what's in memory, as before.
                if (stored === "not found") {
                    base = {};
                } else if (stored.startsWith("{")) {
                    try {
                        base = JSON.parse(stored);
                    } catch (e) {
                        console.error("[KeyringStorage] Couldn't read the stored entry; saving what's in memory.");
                    }
                }
                for (const [path, value] of root.pendingWrites)
                    base = root.withField(base, path, value);
                root.pendingWrites = [];
                root.keyringData = base;
                root.saveKeyringData();
            }
        }
    }

    Process {
        id: getData
        command: [ // We need to use echo for a newline so splitparser does parse
            "bash", "-c", `${Directories.scriptPath}/keyring/try_lookup.sh 2> /dev/null`,
        ]
        stdout: StdioCollector {
            id: keyringDataOutputCollector
            onStreamFinished: {
                const data = keyringDataOutputCollector.text;
                if (data.length === 0 || !data.startsWith("{")) return;
                try {
                    root.keyringData = JSON.parse(data);
                    // console.log("[KeyringStorage] Keyring data fetched:", JSON.stringify(root.keyringData));
                } catch (e) {
                    console.error("[KeyringStorage] Failed to get keyring data, reinitializing.");
                    root.keyringData = {};
                    saveKeyringData()
                }
            }
        }
        onExited: (exitCode, exitStatus) => {
            // console.log("[KeyringStorage] Keyring data fetch process exited with code:", exitCode);
            if (exitCode === 1) {
                // Entry not found. Keep that in memory only: writing the empty object back would
                // destroy every stored key if the lookup ever fails for any other reason.
                console.error("[KeyringStorage] Entry not found.");
                root.keyringData = {};
            }
            if (exitCode !== 2) {
                root.loaded = true;
                root.fetched();
            }
        }
    }
    
}
