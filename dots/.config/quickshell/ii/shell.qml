//@ pragma UseQApplication
//@ pragma Env QS_NO_RELOAD_POPUP=1
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
//@ pragma Env QT_QUICK_FLICKABLE_WHEEL_DECELERATION=10000
// Qt Multimedia tries every graphics card as it loads, which holds the shell still for over half a second. Here it only
// draws pictures already decoded (HomeVideo). What the shell starts doesn't get these.
//@ pragma Env QT_FFMPEG_DECODING_HW_DEVICE_TYPES=
//@ pragma Env QT_FFMPEG_ENCODING_HW_DEVICE_TYPES=

// Remove two slashes below and adjust the value to change the UI scale
////@ pragma Env QT_SCALE_FACTOR=1

import "modules/common"
import "services"
import "panelFamilies"

import QtQuick
import QtQuick.Window
import Quickshell

ShellRoot {
    id: root

    ReloadPopup {}

    Component.onCompleted: {
        MaterialThemeLoader.reapplyTheme()
        Hyprsunset.load()
        FirstRunExperience.load()
        ConflictKiller.load()
        Cliphist.refresh()
        Wallpapers.load()
        Vikunja.refresh()
        ShellKeys.load()
    }

    // As it reloads or is stopped: a change of the last moment still waits to be written. A singleton's own never runs
    Component.onDestruction: [Persistent, Config, ForkConfig].forEach(kept => kept.save())

    LazyLoader {
        active: Config.ready
        component: IllogicalImpulseFamily {}
    }
}

