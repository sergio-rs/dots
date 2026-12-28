import QtQuick
import Quickshell
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// Keep awake while this PC's coding agents work (Idle's agents mode): nothing idle happens, not even
// the lock, while one works and five minutes after. Beside end-4's Keep awake, which holds always.
QuickToggleModel {
    name: Translation.tr("Awake for agents")
    statusText: !toggled ? Translation.tr("Off") : Idle.holding ? Translation.tr("Holding") : Translation.tr("While agents work")
    toggled: Idle.agentsMode
    icon: "smart_toy"
    mainAction: () => {
        Idle.setAgentsMode(!Idle.agentsMode)
    }
    tooltipText: Translation.tr("Keep PC awake while agents run")
}
