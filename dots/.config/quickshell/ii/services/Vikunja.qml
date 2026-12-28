pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import Quickshell
import Quickshell.Io
import QtQuick

/**
 * The to-do list, as a client of the user's Vikunja (ForkConfig.options.todo.vikunja): the same tasks
 * the phone sees through CalDAV.
 * Each item in `list`: "id" (the Vikunja task id), "content" (its title, Markdown), "description"
 * (Vikunja's HTML, or ""), "projectId", "dueAt" and "createdAt" (epoch ms; "dueAt" null when it has
 * none), "done", "status" and "images" (the task's picture attachments that are downloaded, by file
 * name in imagesPath).
 * "nextReminderAt" (epoch ms of its next reminder, or null), "repeatAfter" (seconds, 0 when it
 * doesn't repeat) and "repeatMonthly".
 * "status" is read and written through `statusFields`: done is Vikunja's own "done", in progress a
 * label (inProgressLabel) on an open task, which the phone sees as a tag.
 * A task's steps are the checklist (TipTap's taskList) in its description; they live only there.
 * The server is the truth. The list is what it last said; a change is sent to it and the list read
 * again, and until then the change is shown as made, and undone if it fails. Changes go one at a
 * time, so each reads the task as the one before left it (an update sends the whole task). While
 * the server can't be reached, or the token is missing or rejected, the last list stays and
 * `load` says why.
 * Each operation is a chain of HTTP steps, run by `run` (async, for the views) or `runNow`
 * (blocking, for the IPC, which has to answer with the outcome). Every request goes through
 * scripts/todo/vikunja.py's local proxy, which answers within a few seconds whatever the server
 * does (a blocking request can't be given a timeout here) and adds the token, which QML never
 * reads. Pictures go through the same script, as QML can't send or save binary bodies.
 */
Singleton {
    id: root
    readonly property var settings: ForkConfig.options.todo.vikunja
    // The To-do lists module (bin/dots): off, the bar, the board and the launcher leave the tasks out, and the helper
    // doesn't run (it waits for fork.json, so an off module never starts it).
    readonly property bool enabled: root.settings.enable
    readonly property bool runs: ForkConfig.ready && root.enabled && !Fixture.active
    onRunsChanged: root.start()
    Component.onCompleted: root.start()
    function start() {
        proxy.running = root.runs
        if (root.runs)
            root.load.begin() // From here, not from the first read: the proxy takes a moment to answer
    }
    readonly property string baseUrl: root.settings.baseUrl.replace(/\/+$/, "")
    readonly property string tokenPath: root.settings.tokenPath.replace(/^~(?=\/)/, Quickshell.env("HOME"))
    // Where the proxy listens (0 until it says), and the secret its paths start with
    property int proxyPort: 0
    readonly property string proxySecret: Array.from({"length": 4}, () => Math.floor(Math.random() * 0x100000000).toString(16).padStart(8, "0")).join("")
    readonly property string imagesPath: FileUtils.trimFileProtocol(`${Directories.cache}/todo-attachments`)
    readonly property string inProgressLabel: "in-progress"
    readonly property var statuses: ["todo", "in_progress", "done"]
    readonly property var statusFields: ({
        "todo": {"done": false, "inProgress": false},
        "in_progress": {"done": false, "inProgress": true},
        "done": {"done": true, "inProgress": false},
    })
    // The list's groups, in order. A task with a due date falls in the first of the dated ones it
    // is due within (overdue: before now); done and undated tasks have their own.
    readonly property var dueBuckets: [
        {"key": "overdue", "title": Translation.tr("Overdue"), "withinDays": 0},
        {"key": "week", "title": Translation.tr("This week"), "withinDays": 7},
        {"key": "month", "title": Translation.tr("This month"), "withinDays": 30},
        {"key": "later", "title": Translation.tr("Later"), "withinDays": Infinity},
        {"key": "none", "title": Translation.tr("No date")},
        {"key": "done", "title": Translation.tr("Done")},
    ]
    property var list: []
    // [{id, title, color}] in Vikunja's order, replaced only when it changes (the tabs are made from it)
    property var projects: []
    // How the list stands, and Vikunja's last answer (DESIGN.md, the one-state-model rule). `list` is apart from it,
    // as a change shows in it before Vikunja has it.
    readonly property LoadState load: LoadState {}
    property string writeError: "" // Why the last change failed, for a few seconds

    property var serverTasks: []
    property var serverList: []
    property var downloadedImages: []
    property int writesInFlight: 0
    property int writeGeneration: 0
    property bool refreshing: false
    property bool refreshQueued: false
    // Changes waiting for the one being sent: [{operation, onDone}]
    property var writeQueue: []
    property bool writing: false
    // The in-progress label's id, once found or made
    property int inProgressLabelId: 0

    function projectTitle(id) {
        return root.projects.find(project => project.id === id)?.title ?? ""
    }

    // Vikunja's hex colour without the "#", or "" when the project has none
    function projectColor(id) {
        const hex = root.projects.find(project => project.id === id)?.color ?? ""
        return hex.length > 0 ? `#${hex}` : ""
    }

    function withinDays(dueAt, now, entries) {
        const days = (dueAt - now) / 86400000
        return entries.find(entry => entry.withinDays !== undefined && days < entry.withinDays)
    }

    function bucketOf(item, now) {
        if (item.done)
            return "done"
        if (item.dueAt === null)
            return "none"
        return root.withinDays(item.dueAt, now, root.dueBuckets).key
    }

    // The items as the list shows them: each with its bucket's key and title ("section"), by
    // bucket, then the soonest due, then the newest (Vikunja's ids only grow)
    function grouped(items, now) {
        const order = root.dueBuckets.map(bucket => bucket.key)
        return items.map(item => {
            const key = root.bucketOf(item, now)
            return Object.assign({}, item, {"bucket": key, "section": root.dueBuckets[order.indexOf(key)].title})
        }).sort((a, b) => order.indexOf(a.bucket) - order.indexOf(b.bucket)
            || (a.dueAt ?? Infinity) - (b.dueAt ?? Infinity)
            || b.id - a.id)
    }

    // Steps are TipTap's task items, <li data-type="taskItem" data-checked="true|false">, inside a
    // <ul data-type="taskList">. A plain list is a note, not steps. The attributes come in either
    // order. Lists nest (a sub-step, a bullet list in a step), so an element ends at its matching
    // closing tag, not the first one: a sub-step stays part of its step.
    function elementEnd(text, start, tag) {
        const tags = new RegExp(`<(/?)${tag}\\b[^>]*>`, "gi")
        tags.lastIndex = start
        let depth = 0
        for (let match = tags.exec(text); match !== null; match = tags.exec(text)) {
            depth += match[1] === "/" ? -1 : 1
            if (depth === 0)
                return tags.lastIndex
        }
        return text.length
    }

    // The top-level elements whose opening tag matches `opening`, between from and to, as
    // {index, 0: the element, 1: what is inside it}
    function elementsOf(text, opening, tag, from, to) {
        const elements = []
        const pattern = new RegExp(opening.source, "gi")
        pattern.lastIndex = from
        for (let match = pattern.exec(text); match !== null && match.index < to; match = pattern.exec(text)) {
            const end = root.elementEnd(text, match.index, tag)
            const element = text.slice(match.index, end)
            elements.push({"index": match.index, 0: element,
                1: element.slice(match[0].length, element.length - `</${tag}>`.length)})
            pattern.lastIndex = end
        }
        return elements
    }

    function taskLists(description) {
        return root.elementsOf(description, /<ul\b(?=[^>]*\bdata-type="taskList")[^>]*>/, "ul", 0, description.length)
    }

    function taskItems(description) {
        return root.taskLists(description).reduce((items, list) => items.concat(
            root.elementsOf(description, /<li\b[^>]*>/, "li", list.index, list.index + list[0].length)
                .filter(item => /\bdata-type="taskItem"/.test(item[0].slice(0, item[0].indexOf(">"))))), [])
    }

    function isChecked(taskItem) {
        return /\bdata-checked="true"/.test(taskItem.slice(0, taskItem.indexOf(">")))
    }

    function stepsOf(description) {
        return root.taskItems(description ?? "").map(match => ({
            "text": root.plainText(root.elementsOf(match[1], /<ul\b[^>]*>/, "ul", 0, match[1].length)
                .reduceRight((text, list) => text.slice(0, list.index) + text.slice(list.index + list[0].length), match[1])
                .replace(/<label\b[\s\S]*?<\/label>/i, "")),
            "checked": root.isChecked(match[0]),
        }))
    }

    function withoutSteps(description) {
        return root.taskLists(description ?? "").reduceRight((text, match) =>
            text.slice(0, match.index) + text.slice(match.index + match[0].length), description ?? "").trim()
    }

    function withStepToggled(description, index) {
        const item = root.taskItems(description)[index]
        if (!item)
            return description
        const open = item[0].slice(0, item[0].indexOf(">"))
        const checked = `data-checked="${!root.isChecked(item[0])}"`
        const flipped = /\bdata-checked="[^"]*"/.test(open) ? open.replace(/\bdata-checked="[^"]*"/, checked) : `${open} ${checked}`
        return description.slice(0, item.index) + flipped + description.slice(item.index + open.length)
    }

    // Added to the last checklist, or as a new one at the end
    function withStepAdded(description, text) {
        const step = `<li data-checked="false" data-type="taskItem"><label><input type="checkbox"><span></span></label><div><p>${root.escapeHtml(text)}</p></div></li>`
        const last = root.taskLists(description).pop()
        if (!last)
            return `${description}<ul data-type="taskList">${step}</ul>`
        const end = last.index + last[0].length - "</ul>".length
        return description.slice(0, end) + step + description.slice(end)
    }

    // Where a task goes when no project is chosen: Vikunja's Inbox, or else the first project
    function defaultProjectId() {
        return (root.projects.find(project => project.title === "Inbox") ?? root.projects[0])?.id ?? 0
    }

    function imageSource(name) {
        return `file://${root.imagesPath}/${name}`
    }

    // The dialog's own pictures, not yet uploaded, are named so
    function isNewImage(name) {
        return name.startsWith("new-")
    }

    function deleteImageFiles(names) {
        const paths = (names ?? []).filter(name => typeof name === "string" && name.length > 0 && !name.includes("/") && name !== "." && name !== "..")
            .map(name => `${root.imagesPath}/${name}`)
        if (paths.length > 0)
            Quickshell.execDetached(["rm", "-f", "--", ...paths])
    }

    // The dialog edits a task as one text: its title, then its description as plain text. Its
    // steps aren't in it: they are ticked and added in the details, and kept as they are on saving.
    function editableText(item) {
        const description = root.plainText(root.withoutSteps(item.description))
        return description.length > 0 ? `${item.content}\n${description}` : item.content
    }

    function splitContent(text) {
        const lines = text.split("\n")
        const first = lines.findIndex(line => line.trim().length > 0)
        if (first < 0)
            return {"title": "Picture", "description": ""}
        return {"title": lines[first].trim(), "description": lines.slice(first + 1).join("\n").trim()}
    }

    function plainText(html) {
        return (html ?? "")
            .replace(/<br\s*\/?>/gi, "\n")
            .replace(/<li[^>]*>/gi, "- ")
            .replace(/<\/(p|div|li|h\d|blockquote|pre)>/gi, "\n")
            .replace(/<[^>]+>/g, "")
            .replace(/&nbsp;/g, " ").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
            .replace(/&quot;/g, "\"").replace(/&#39;/g, "'").replace(/&amp;/g, "&")
            .replace(/\n{3,}/g, "\n\n")
            .trim()
    }

    function escapeHtml(text) {
        return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    }

    function htmlOf(text) {
        const escaped = root.escapeHtml(text)
        return escaped.length === 0 ? "" : escaped.split(/\n\s*\n/).map(paragraph => `<p>${paragraph.replace(/\n/g, "<br>")}</p>`).join("")
    }

    // A date of Vikunja's as a moment, or null: for none (its year 1) and for a text that names none
    function dateOf(text) {
        const at = typeof text === "string" && !text.startsWith("0001-") ? Date.parse(text) : NaN
        return Number.isFinite(at) ? at : null
    }

    function inProgressLabelsOf(task) {
        return (task.labels ?? []).filter(label => (label.title ?? "").toLowerCase() === root.inProgressLabel)
    }

    function imageAttachments(task) {
        return (task.attachments ?? []).filter(attachment => /^image\//.test(attachment.file?.mime ?? "")
            || /\.(png|jpe?g|gif|webp|bmp|svg)$/i.test(attachment.file?.name ?? ""))
    }

    function attachmentFileName(attachment) {
        const extension = /\.([a-z0-9]+)$/i.exec(attachment.file?.name ?? "")
        return `${attachment.id}.${extension ? extension[1].toLowerCase() : "img"}`
    }

    // A task of Vikunja's as the views show it, whole (Fields): one with no title is "Untitled"
    function itemOf(task) {
        const status = task.done === true ? "done" : root.inProgressLabelsOf(task).length > 0 ? "in_progress" : "todo"
        return {
            "id": task.id,
            "content": Fields.text(task.title, Translation.tr("Untitled")),
            "description": Fields.text(task.description),
            "projectId": task.project_id,
            "dueAt": root.dateOf(task.due_date),
            "createdAt": root.dateOf(task.created),
            "nextReminderAt": (task.reminders ?? []).map(reminder => root.dateOf(reminder.reminder))
                .filter(at => at !== null && at > Date.now()).sort((a, b) => a - b)[0] ?? null,
            "repeatAfter": task.repeat_after ?? 0,
            "repeatMonthly": task.repeat_mode === 1,
            "done": status === "done",
            "status": status,
            "images": root.imageAttachments(task).map(root.attachmentFileName).filter(name => root.downloadedImages.includes(name)),
        }
    }

    // Vikunja's projects as the tabs show them: its own filters (ids under 1) and the archived ones are not among
    // them, and one with no title is "Untitled"
    function projectsOf(projects) {
        return Fields.list(projects, project => project.id > 0 && !project.is_archived ? root.projectOf(project) : null)
    }
    function projectOf(project) {
        return {"id": project.id, "title": Fields.text(project.title, Translation.tr("Untitled")), "color": Fields.text(project.hex_color)}
    }

    function rebuild() {
        // A task with no id is dropped: nothing could tick or open it
        root.serverList = Fields.list(root.serverTasks, task => Number.isInteger(task.id) ? root.itemOf(task) : null)
        if (root.writesInFlight === 0)
            root.list = root.serverList
    }

    function applyServer(result) {
        const projects = root.projectsOf(result.projects)
        if (JSON.stringify(projects) !== JSON.stringify(root.projects))
            root.projects = projects
        root.serverTasks = result.tasks
        root.rebuild()
        root.syncImages()
    }

    // Downloads the pictures the tasks have and drops those they no longer have
    function syncImages() {
        if (imageFetcher.running) {
            imageFetcher.again = true
            return
        }
        const wanted = []
        for (const task of root.serverTasks)
            for (const attachment of root.imageAttachments(task))
                wanted.push({"task": task.id, "id": attachment.id, "name": root.attachmentFileName(attachment)})
        const names = wanted.map(entry => entry.name)
        if (names.length === root.downloadedImages.length && names.every(name => root.downloadedImages.includes(name)))
            return
        imageFetcher.command = root.helper(["fetch", root.imagesPath, ...wanted.map(entry => `${entry.task}:${entry.id}:${entry.name}`)])
        imageFetcher.running = true
    }

    function failureOf(status, body) {
        if (status >= 200 && status < 300)
            return ""
        if (status === 0)
            return Translation.tr("Vikunja can't be reached")
        let answer = {}
        try {
            answer = JSON.parse(body) ?? {}
        } catch (error) {}
        if (status === 502 && typeof answer.proxyError === "string")
            return Translation.said(answer.proxyError)
        if (status === 401 || status === 403)
            return Translation.tr("Vikunja rejected the token")
        if (status === 404)
            return Translation.tr("that task is gone from Vikunja")
        const message = typeof answer.message === "string" ? answer.message : ""
        return message.length > 0 ? Translation.tr("Vikunja answered %1: %2").arg(status).arg(message) : Translation.tr("Vikunja answered %1").arg(status)
    }

    function parsed(text) {
        if (text.length === 0)
            return {"data": null}
        try {
            return {"data": JSON.parse(text)}
        } catch (error) {
            return {"error": Translation.tr("Vikunja's answer isn't JSON")}
        }
    }

    // Sends one step: with onAnswer, calls it back with {error} or {data}; without, waits for the
    // answer and returns it
    function send(step, onAnswer) {
        const xhr = new XMLHttpRequest()
        const answer = () => {
            const failure = root.failureOf(xhr.status, xhr.responseText)
            return failure.length > 0 ? {"error": failure} : root.parsed(xhr.responseText)
        }
        try {
            if (root.proxyPort === 0)
                throw new Error("no proxy")
            xhr.open(step.method, `http://127.0.0.1:${root.proxyPort}/${root.proxySecret}${step.path}`, onAnswer !== undefined)
            xhr.setRequestHeader("X-Vikunja-Url", root.baseUrl)
            xhr.setRequestHeader("X-Vikunja-Token-File", root.tokenPath)
            if (step.body !== undefined)
                xhr.setRequestHeader("Content-Type", "application/json")
            // The answer is handled after this handler returns: redrawing the board from inside it
            // crashed Quickshell now and then
            if (onAnswer !== undefined)
                xhr.onreadystatechange = () => {
                    if (xhr.readyState === XMLHttpRequest.DONE)
                        Qt.callLater(onAnswer, answer())
                }
            xhr.send(step.body !== undefined ? JSON.stringify(step.body) : "")
        } catch (error) {
            const unreachable = {"error": Translation.tr("the shell's Vikunja helper isn't running")}
            if (onAnswer === undefined)
                return unreachable
            onAnswer(unreachable)
            return null
        }
        return onAnswer === undefined ? answer() : null
    }

    function helper(args) {
        return ["python3", Quickshell.shellPath("scripts/todo/vikunja.py"), args[0], root.baseUrl, root.tokenPath, ...args.slice(1)]
    }

    // An operation is a function of `io`: io.step(step, then) sends one HTTP step (or runs a
    // helper command) and calls then(data) with its answer; io.done(result) ends it, and a throw
    // fails it. Plain callbacks rather than generators: Qt 6.12's JS engine crashed on yield*
    // (IteratorNextForYieldStar) and, with generators suspended between requests, in its garbage
    // collector (QV4::MarkStack::drain in the core dumps).

    // Runs an operation; onDone gets (why it failed or "", its result). With now, each request
    // blocks, so onDone has been called once run returns.
    function run(operation, onDone, now) {
        let finished = false
        const finish = (error, result) => {
            if (finished)
                return
            finished = true
            onDone(error, result)
        }
        const guarded = callback => data => {
            try {
                callback(data)
            } catch (error) {
                // A throw from onDone itself isn't the operation's: let it reach the log
                if (finished)
                    throw error
                finish(String(error.message ?? error), null)
            }
        }
        const io = {
            // A step with no then is the operation's last: it ends it
            "step": (step, then) => {
                const resume = answer => answer.error !== undefined ? finish(answer.error, null) : guarded(then ?? (() => finish("", null)))(answer.data)
                if (step.command && now)
                    throw new Error("a helper command can't run blocking")
                else if (step.command)
                    commandComponent.createObject(root, {"command": step.command, "callback": resume})
                else if (now)
                    resume(root.send(step))
                else
                    root.send(step, resume)
            },
            "done": result => finish("", result)
        }
        guarded(operation)(io)
    }

    // The same, blocking until it is done; returns why it failed, or ""
    function runNow(operation) {
        let failure = ""
        root.run(operation, error => failure = error, true)
        return failure
    }

    // Sends the steps one after another, then calls then()
    function stepEach(io, steps, then) {
        const next = index => index >= steps.length ? then() : io.step(steps[index], () => next(index + 1))
        next(0)
    }

    // Every page of a list, until one comes back empty
    function readAll(io, path, then) {
        let items = []
        const page = number => io.step({"method": "GET", "path": `${path}${path.includes("?") ? "&" : "?"}per_page=50&page=${number}`}, batch => {
            if (!batch || batch.length === 0) {
                then(items)
                return
            }
            items = items.concat(batch)
            page(number + 1)
        })
        page(1)
    }

    function readList() {
        return io => {
            const filter = encodeURIComponent(`done = false || done_at > now-${root.settings.doneDays}d`)
            root.readAll(io, "/projects", projects => root.readAll(io, `/tasks?filter=${filter}`, tasks => io.done({"projects": projects, "tasks": tasks})))
        }
    }

    // The label by its exact title, the oldest if there are several, or a new one
    function findInProgressLabel(io, then) {
        if (root.inProgressLabelId > 0) {
            then(root.inProgressLabelId)
            return
        }
        root.readAll(io, `/labels?s=${encodeURIComponent(root.inProgressLabel)}`, found => {
            const ids = found.filter(label => (label.title ?? "").toLowerCase() === root.inProgressLabel).map(label => label.id)
            const keep = id => {
                root.inProgressLabelId = id
                then(id)
            }
            if (ids.length > 0)
                keep(Math.min(...ids))
            else
                io.step({"method": "PUT", "path": "/labels", "body": {"title": root.inProgressLabel}}, label => keep(label.id))
        })
    }

    // Vikunja's update takes the whole task, and resets what it isn't sent
    function changeStatus(id, status) {
        return io => {
            const fields = root.statusFields[status]
            if (!fields)
                throw new Error(`unknown status "${status}"`)
            io.step({"method": "GET", "path": `/tasks/${id}`}, task => {
                const labels = root.inProgressLabelsOf(task)
                const setLabels = () => {
                    if (fields.inProgress && labels.length === 0)
                        root.findInProgressLabel(io, labelId => io.step({"method": "PUT", "path": `/tasks/${id}/labels`, "body": {"label_id": labelId}}, () => io.done()))
                    else if (!fields.inProgress)
                        root.stepEach(io, labels.map(label => ({"method": "DELETE", "path": `/tasks/${id}/labels/${label.id}`})), () => io.done())
                    else
                        io.done()
                }
                if ((task.done === true) !== fields.done) {
                    task.done = fields.done
                    io.step({"method": "POST", "path": `/tasks/${id}`, "body": task}, setLabels)
                } else {
                    setLabels()
                }
            })
        }
    }

    function uploadStep(id, names) {
        return {"command": root.helper(["upload", String(id), ...names.map(name => `${root.imagesPath}/${name}`)])}
    }

    // Sends a change, showing it in the list (`preview` edits a copy of it) until the server is read
    // again; onDone gets why it failed, or "", and the operation's result
    function write(operation, preview, onDone) {
        if (Fixture.active) { // The change stays in the list, as there's no server to send it to
            if (preview) {
                const next = root.list.map(item => Object.assign({}, item))
                preview(next)
                root.list = next
            }
            onDone?.("", null)
            return
        }
        root.writesInFlight++
        root.writeGeneration++
        if (preview) {
            const next = root.list.map(item => Object.assign({}, item))
            preview(next)
            root.list = next
        }
        root.writeQueue = [...root.writeQueue, {"operation": operation, "onDone": onDone}]
        root.sendNextWrite()
    }

    function sendNextWrite() {
        if (root.writing || root.writeQueue.length === 0)
            return
        const job = root.writeQueue[0]
        root.writeQueue = root.writeQueue.slice(1)
        root.writing = true
        root.run(job.operation, (error, result) => {
            root.writing = false
            root.writesInFlight--
            if (error.length > 0) {
                root.writeError = error
                writeErrorTimer.restart()
                root.inProgressLabelId = 0
                if (root.writesInFlight === 0)
                    root.list = root.serverList
            }
            if (job.onDone)
                job.onDone(error, result)
            if (root.writesInFlight === 0)
                root.refresh()
            root.sendNextWrite()
        })
    }

    function setStatus(id, status, onDone) {
        root.write(root.changeStatus(id, status), list => {
            const item = list.find(item => item.id === id)
            if (item && root.statusFields[status]) {
                item.status = status
                item.done = status === "done"
            }
        }, onDone)
    }

    // For the IPC: returns why it couldn't, or "" once Vikunja has it. It can't wait for the
    // changes the views are sending, which only go on once it returns.
    function setStatusNow(id, status) {
        if (root.writesInFlight > 0)
            return Translation.tr("busy, the board is saving another change; try again")
        root.writeGeneration++
        const error = root.runNow(root.changeStatus(id, status))
        if (error.length > 0)
            root.inProgressLabelId = 0
        root.refresh()
        return error
    }

    // onDone gets why it failed, or "", and the new task's id once it exists (the pictures can fail
    // after that)
    function addTask(content, images, projectId, onDone) {
        const parts = root.splitContent(content)
        const project = projectId || root.defaultProjectId()
        const pictures = images ?? []
        let created = null
        const add = io => {
            if (!project)
                throw new Error(Translation.tr("Vikunja has no project to add it to"))
            io.step({"method": "PUT", "path": `/projects/${project}/tasks`,
                "body": {"title": parts.title, "description": root.htmlOf(parts.description)}}, task => {
                created = task.id
                if (pictures.length === 0) {
                    io.done()
                    return
                }
                io.step(root.uploadStep(task.id, pictures), () => {
                    root.deleteImageFiles(pictures)
                    io.done()
                })
            })
        }
        root.write(add, null, error => {
            if (onDone)
                onDone(error, created)
        })
    }

    // Replaces a task's text, project and pictures. Of the pictures the dialog opened with
    // (openedImages), those it no longer has are deleted from the task; any the task got since
    // stay.
    function editItem(id, content, openedImages, images, projectId, onDone) {
        const parts = root.splitContent(content)
        const kept = images ?? []
        const removed = (openedImages ?? []).filter(name => !kept.includes(name) && !root.isNewImage(name)).map(name => parseInt(name))
        const added = kept.filter(root.isNewImage)
        const edit = io => io.step({"method": "GET", "path": `/tasks/${id}`}, task => {
            const attached = (task.attachments ?? []).map(attachment => attachment.id)
            task.title = parts.title
            if (parts.description !== root.plainText(root.withoutSteps(task.description)))
                task.description = root.htmlOf(parts.description) + root.taskLists(task.description ?? "").map(match => match[0]).join("")
            if (projectId)
                task.project_id = projectId
            const deletes = removed.filter(attachment => attached.includes(attachment))
                .map(attachment => ({"method": "DELETE", "path": `/tasks/${id}/attachments/${attachment}`}))
            io.step({"method": "POST", "path": `/tasks/${id}`, "body": task}, () => root.stepEach(io, deletes, () => {
                if (added.length === 0) {
                    io.done()
                    return
                }
                io.step(root.uploadStep(id, added), () => {
                    root.deleteImageFiles(added)
                    io.done()
                })
            }))
        })
        root.write(edit, list => {
            const item = list.find(item => item.id === id)
            if (item) {
                item.content = parts.title
                item.images = item.images.filter(name => kept.includes(name))
                if (projectId)
                    item.projectId = projectId
            }
        }, onDone)
    }

    // Vikunja's update takes the whole task, so the description is changed on the one just read
    function changeDescription(id, change) {
        return io => io.step({"method": "GET", "path": `/tasks/${id}`}, task => {
            task.description = change(task.description ?? "")
            io.step({"method": "POST", "path": `/tasks/${id}`, "body": task}, () => io.done())
        })
    }

    function writeDescription(id, change, onDone) {
        root.write(root.changeDescription(id, change), list => {
            const item = list.find(item => item.id === id)
            if (item)
                item.description = change(item.description)
        }, onDone)
    }

    function toggleStep(id, index, onDone) {
        root.writeDescription(id, description => root.withStepToggled(description, index), onDone)
    }

    function addStep(id, text, onDone) {
        root.writeDescription(id, description => root.withStepAdded(description, text), onDone)
    }

    function deleteTask(id, onDone) {
        const remove = io => io.step({"method": "DELETE", "path": `/tasks/${id}`}, () => io.done())
        root.write(remove, list => {
            const index = list.findIndex(item => item.id === id)
            if (index >= 0)
                list.splice(index, 1)
        }, onDone)
    }

    // Reads the list again. A read that started before a change was sent is thrown away, as it may
    // not have it; the change's own read follows.
    function refresh() {
        if (root.proxyPort === 0)
            return
        if (root.refreshing) {
            root.refreshQueued = true
            return
        }
        root.refreshing = true
        root.load.begin()
        const generation = root.writeGeneration
        root.run(root.readList(), (error, result) => {
            root.refreshing = false
            if (root.baseUrl.length === 0 || error.startsWith("no Vikunja token")) {
                root.load.fail("not_configured", Translation.tr("%1 isn't set up: run %2").arg("Vikunja").arg(ForkConfig.setUp("Vikunja")))
            } else if (error.length > 0) {
                root.load.fail("unreachable", error)
            } else if (root.writesInFlight === 0 && generation === root.writeGeneration) {
                root.applyServer(result)
                root.load.succeed(result)
            } else {
                root.refreshQueued = true
            }
            if (root.refreshQueued && root.writesInFlight === 0) {
                root.refreshQueued = false
                Qt.callLater(root.refresh)
            }
        })
    }

    IpcHandler {
        target: "todo"

        // "ok" is the only success: a caller compares with it, as `qs ipc call` can exit 0 on a failure.
        function setStatus(id: string, status: string): string {
            const taskId = Number(id)
            if (!Number.isInteger(taskId) || taskId <= 0)
                return `error: "${id}" isn't a task id`
            const error = root.setStatusNow(taskId, status)
            return error.length > 0 ? `error: ${error}` : "ok"
        }
    }

    Timer {
        id: pollTimer
        interval: Math.max(10, root.settings.pollInterval) * 1000
        running: root.runs && root.proxyPort > 0
        repeat: true
        triggeredOnStart: true
        onTriggered: root.refresh()
    }

    Timer {
        id: writeErrorTimer
        interval: 6000
        onTriggered: root.writeError = ""
    }

    Process {
        id: proxy
        command: ["python3", Quickshell.shellPath("scripts/todo/vikunja.py"), "serve"]
        stdinEnabled: true
        onStarted: write(`${root.proxySecret}\n`)
        stdout: SplitParser {
            onRead: line => root.proxyPort = parseInt(line) || 0
        }
        onExited: {
            root.proxyPort = 0
            if (root.runs)
                root.load.fail("unreachable", Translation.tr("The to-do helper stopped. It starts again on its own."))
            proxyRestart.restart()
        }
    }

    Timer {
        id: proxyRestart
        interval: 2000
        onTriggered: proxy.running = root.runs
    }

    Process {
        id: imageFetcher
        property bool again: false
        stdout: StdioCollector {
            id: fetchedNames
        }
        stderr: StdioCollector {
            id: fetchErrors
        }
        onExited: exitCode => {
            if (exitCode === 0) {
                root.downloadedImages = fetchedNames.text.split("\n").filter(name => name.length > 0)
                Qt.callLater(root.rebuild)
            } else {
                console.warn("[To Do] Pictures not downloaded: " + fetchErrors.text.trim().split("\n").pop())
            }
            if (again) {
                again = false
                Qt.callLater(root.syncImages)
            }
        }
    }

    Component {
        id: commandComponent
        Process {
            id: commandProcess
            property var callback
            running: true
            stderr: StdioCollector {
                id: commandErrors
            }
            onExited: exitCode => {
                Qt.callLater(commandProcess.callback, exitCode === 0 ? {"data": null} : {"error": Translation.said(commandErrors.text.trim().split("\n").pop()) || `exit ${exitCode}`})
                commandProcess.destroy()
            }
        }
    }
}
