pragma ComponentBehavior: Bound

import qs.modules.common
import qs.services
import qs.modules.ii.bar
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// One of the Home card's or tab's sections (HomeAssistant.sections): its title, then a row for each entity, of the
// kind its domain names. It knows Home Assistant's domains only, never a room or a device.
// Its lights, switches and input_booleans are the Pixel's quick settings tiles, two to a row above its other rows
// (HomeTiles). A climate, a vacuum, a camera and the day's meals are cards of their own, and a section with `primary` rows folds:
// they show, and its chevron unfolds the rest. Unfolding grows the group on Tokens.motion.resize as the new rows fade
// in; folding fades them out on Tokens.motion.fadeThroughOut (100 ms), then closes it, ~220 ms in all. A tap
// mid-way turns it round from where it is. Reduce motion keeps the fades.
PopupSection {
    id: root
    required property var section // { title, kind, folds, rows }, as HomeAssistant.sections gives it
    property bool active: true // While its surface shows: a question a row asks is dropped as it closes
    property bool onScreen: false // On the Home tab, while it shows or is on its way out: a camera's video plays
    property bool open: false
    // Off in a bar card, whose own height eases (or doesn't) as a whole. There a fold still closes on its ease, as the
    // rows below would jump up otherwise, where the card eases its changes (PopupStyle.settled): the card follows it,
    // its window held at the tallest. An unfold grows at once there, and the card's edge eases open over it, as a
    // window growing frame by frame would stretch its last frame.
    property bool easesHeight: true
    property bool easing: root.easesHeight
    property bool trends: false // Its sensors' last day beside them (HomeAssistant.trend), on the Home tab
    signal menuAsked(Item anchor, string title, var entries)
    readonly property bool attention: root.section.kind === "attention"
    readonly property bool folds: root.section.folds

    readonly property var kinds: ({
        sensor: "value", binary_sensor: "attention",
        light: "toggle", switch: "toggle", input_boolean: "toggle",
        script: "press", button: "press", input_button: "press",
        climate: "thermostat", vacuum: "vacuum", camera: "camera", input_select: "status", select: "status",
        input_datetime: "status", datetime: "status", figures: "figures", plan: "plan"
    })
    function kindOf(row) {
        if (root.attention && HomeAssistant.conditional(row))
            return "attention";
        if (row.schedule)
            return "meals";
        // One that holds a time is set from its row; a date alone stays read only
        if (row.domain === "input_datetime" && HomeAssistant.value(row.entity).includes(":"))
            return "time";
        return root.kinds[row.domain];
    }
    // A tile, not a row: known from its config alone, so the grid never rebuilds as Home Assistant answers
    function tiles(row) {
        return root.kinds[row.domain] === "toggle" && !(root.attention && HomeAssistant.conditional(row));
    }
    readonly property var tileRows: root.section.rows.filter(root.tiles)
    readonly property var listRows: root.section.rows.filter(row => !root.tiles(row))
    // A fold's detail is laid out only while it's open or fading out
    function laidOut(row) {
        return !root.folds || row.primary || root.detailShown;
    }
    // Rows show under the tiles, a group's gap below them
    readonly property bool rowsShow: root.listRows.some(row => root.shows(row) && root.laidOut(row))

    // A button's state is when it was last pressed, "unknown" until it first is, so it shows unless it's gone dead.
    function shows(row) {
        const kind = root.kindOf(row);
        if (kind === "press")
            return HomeAssistant.entities[row.entity]?.state !== "unavailable";
        if (kind === "attention" && root.attention)
            return HomeAssistant.applies(row);
        if (row.items)
            return row.items.some(item => HomeAssistant.available(item.entity));
        return kind !== undefined && HomeAssistant.available(row.entity);
    }

    // The rows past the primary ones: laid out while open or fading out, at detailOpacity
    property bool detailShown: !root.folds
    property real detailOpacity: root.folds ? 0 : 1
    readonly property int folded: root.section.rows.filter(row => !row.primary && root.shows(row)).length
    onOpenChanged: {
        root.easing = root.easesHeight || (!root.open && PopupStyle.settled(root));
        resizing.restart();
        fade.stop();
        if (root.open)
            root.detailShown = true;
        else if (root.shownHeight < root.implicitHeight)
            root.detailShown = false; // Mid-grow: the height turns round at once, as the fade does
        fade.to = root.open ? 1 : 0;
        fade.duration = (root.open ? Tokens.motion.standard.fastEffects : Tokens.motion.fadeThroughOut).duration;
        fade.start();
    }
    NumberAnimation {
        id: fade
        target: root
        property: "detailOpacity"
        easing.type: Tokens.motion.standard.fastEffects.type
        easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
        onFinished: {
            if (root.open)
                return;
            resizing.restart(); // The height closes from here, so it eases for the whole of it
            root.detailShown = false;
        }
    }
    // The height eases only while a fold or an unfold runs, so a section never grows into place as the tab opens
    property real shownHeight: root.implicitHeight
    Behavior on shownHeight {
        enabled: resizing.running && root.easing
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    Timer {
        id: resizing
        interval: Tokens.motion.fadeThroughOut.settle + Tokens.motion.resize.settle
    }
    Layout.preferredHeight: root.folds ? root.shownHeight : -1
    clip: resizing.running

    label: root.section.title
    note: root.folds && !root.open && root.folded > 0 ? Translation.tr("%1 more").arg(root.folded) : ""
    headingTrailing: PopupButton {
        objectName: "homeFold:" + root.section.title
        visible: root.folds && root.folded > 0
        symbol: root.open ? "expand_less" : "expand_more" // Swapped, never turned: a turned glyph wobbles
        tip: root.open ? Translation.tr("Show less") : Translation.tr("Show more")
        onClicked: root.open = !root.open
    }
    showIconsInCompact: true
    readonly property bool showing: HomeAssistant.load.has && root.section.rows.some(root.shows)
    visible: root.showing

    HomeTiles {
        rows: root.tileRows
        shows: row => root.shows(row) && root.laidOut(row)
        opacityOf: row => root.folds && !row.primary ? root.detailOpacity : 1
        Layout.bottomMargin: root.rowsShow ? Tokens.space.groupGap - Tokens.space.connectedGap : 0
    }
    Repeater {
        model: root.listRows
        PopupRowLoader {
            id: slot
            required property var modelData
            readonly property bool detail: root.folds && !slot.modelData.primary
            visible: root.shows(slot.modelData) && root.laidOut(slot.modelData)
            opacity: slot.detail ? root.detailOpacity : 1
            sourceComponent: ({ value: valueRow, attention: attentionRow, press: pressRow,
                status: statusRow, figures: figuresRow, plan: planRow, meals: mealsRow, thermostat: thermostatRow,
                vacuum: vacuumRow, camera: cameraRow, time: timeRow })[root.kindOf(slot.modelData)] ?? null

            Component {
                id: valueRow
                HomeValueRow { row: slot.modelData; trends: root.trends }
            }
            Component {
                id: attentionRow
                HomeAttentionRow { row: slot.modelData }
            }
            Component {
                id: pressRow
                HomePressRow { row: slot.modelData; active: root.active }
            }
            Component {
                id: statusRow
                HomeStatusRow { row: slot.modelData }
            }
            Component {
                id: figuresRow
                HomeFigures { row: slot.modelData; trends: root.trends }
            }
            Component {
                id: planRow
                HomeWeekPlan {
                    row: slot.modelData
                    onMenuAsked: (anchor, title, entries) => root.menuAsked(anchor, title, entries)
                }
            }
            Component {
                id: mealsRow
                // A primary row's own detail opens with the section; folded with none, it shows whole
                HomeMeals { row: slot.modelData; open: !root.folds || root.detailShown; detailOpacity: root.folds ? root.detailOpacity : 1 }
            }
            Component {
                id: thermostatRow
                HomeThermostat { row: slot.modelData; open: !root.folds || root.detailShown; detailOpacity: root.folds ? root.detailOpacity : 1 }
            }
            Component {
                id: vacuumRow
                HomeVacuum { row: slot.modelData; open: !root.folds || root.detailShown; detailOpacity: root.folds ? root.detailOpacity : 1; active: root.active }
            }
            Component {
                id: timeRow
                HomeTimeRow { row: slot.modelData; active: root.active }
            }
            Component {
                id: cameraRow
                HomeCameraStill { row: slot.modelData; active: root.active; onScreen: root.onScreen }
            }
        }
    }
}
