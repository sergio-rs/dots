import QtQuick
import Quickshell

QtObject {
    enum IconType { Material, Text, System, None, Site, Copied } // Site: iconName is its name; Copied: a picture of the clipboard's, its entry
    enum FontType { Normal, Monospace }

    // General stuff
    property string type: ""
    property var fontType: LauncherSearchResult.FontType.Normal
    property string name: ""
    property string rawValue: ""
    property string iconName: ""
    property var iconType: LauncherSearchResult.IconType.None
    property string verb: ""
    property var execute: () => {
        print("Not implemented");
    }
    property var actions: []
    
    // Stuff needed for DesktopEntry 
    property string id: ""
    property bool shown: true
    property string comment: ""
    property bool runInTerminal: false
    property string genericName: ""
    property list<string> keywords: []

    property bool startsSelected: false // The one selected as the results come, instead of the first
    property bool previewed: false // Shown whole beside the list, with what can be done to it: a click selects it
    property bool stays: false // Choosing it leaves the launcher open (what goes in a layout's slot)
    property string mark: "" // A quiet symbol at its row's end
    property bool isApp: false // An app, which goes in the grid
    property string does: "" // What an action does to its result, for the key that does it: "remove", "copy" or "pin"

    // The heading over the group of results it is in, as the Pixel's search has its sections ("" for none)
    property string section: ""

    // Which result it is, the same each time the results are made again, so the list keeps its row and the selection
    property string key: `${section}\n${type}\n${name}`
}
