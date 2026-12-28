import QtQuick
import qs.modules.common as C

// This is to enable future fancy styles for rectangles. Some ideas:
// - normal rounded rect
// - osk.sh
// - 3d
// i hope i actually get to this and not shrimply forget
// aaaaa i realized for this to work i would have to make this for shapes in general not just rects
Rectangle {
    enum ContentLayer { Background, Pane, Group, Subgroup, Control }
    property var contentLayer: StyledRectangle.ContentLayer.Pane // To appropriately add effects like shadows/3d-ization

    color: switch(contentLayer) {
        case StyledRectangle.ContentLayer.Background: C.Tokens.seeThrough.surface;
        case StyledRectangle.ContentLayer.Pane: C.Tokens.seeThrough.surfaceContainerLow;
        case StyledRectangle.ContentLayer.Group: C.Tokens.seeThrough.surfaceContainer;
        case StyledRectangle.ContentLayer.Subgroup: C.Tokens.seeThrough.surfaceContainerHigh;
        case StyledRectangle.ContentLayer.Control: C.Tokens.seeThrough.surfaceContainerHighest;
        default: C.Tokens.seeThrough.surfaceContainerLow;
    }
}
