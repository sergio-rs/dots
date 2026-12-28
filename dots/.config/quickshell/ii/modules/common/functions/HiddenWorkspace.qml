pragma Singleton
import Quickshell

// While the screen is locked each monitor shows an empty workspace in place of its own (ii/lock/Lock.qml). One with a
// number hides at an id as far from the last there is as its own is from 0, and one with only a name under a longer name.
Singleton {
    readonly property int last: 2147483647
    readonly property string prefix: "shell-lock "

    function hide(place) {
        return typeof place === "string" ? prefix + place : last - place;
    }
    // The monitor's own, whichever of the two `place` is
    function own(place) {
        if (typeof place === "string")
            return place.startsWith(prefix) ? place.slice(prefix.length) : place;
        return place > last / 2 ? last - place : place;
    }
}
