import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts
import Quickshell

// The gallery's page: a header that links to the HTML design-system page, then each group of components. The live
// source of truth for how a shared component looks in each of its states; docs/design-system/index.html is its sketch.
StyledFlickable {
    id: root
    readonly property bool galleryViewport: true // What a GalleryState's inView measures against
    readonly property string designPage: Quickshell.shellDir + "/../../../../docs/design-system/index.html"
    contentHeight: column.implicitHeight + 2 * Appearance.sizes.panelMargin
    clip: true

    // Each page (its title) and each component (its specimen's name), in the page's order: what jump() takes.
    function sections() {
        const found = [];
        for (const page of column.children) {
            if (page.specimens === undefined)
                continue;
            found.push({ name: page.title, item: page });
            for (const specimen of page.specimens) {
                if (specimen.note !== undefined && specimen.name !== undefined)
                    found.push({ name: specimen.name, item: specimen });
            }
        }
        return found;
    }
    function sectionNames() {
        return root.sections().map(section => section.name);
    }
    // Puts the section's top at the view's top at once (clamped at the content's end), for a screenshot; an unknown
    // name moves nothing and says which names there are.
    function jump(name) {
        const wanted = name.toLowerCase();
        const section = root.sections().find(section => section.name.toLowerCase() === wanted);
        if (!section)
            return `No section named "${name}". Sections:\n${root.sectionNames().join("\n")}`;
        landing.target = section.item;
        landing.held = 0;
        landing.place();
        landing.start();
        return `Showing ${section.name}`;
    }
    // A gallery that has just opened is still laying out, and some specimens ease their height for a moment after: the
    // jump is made again each frame until the section's place and the page's height have held for a while.
    FrameAnimation {
        id: landing
        property Item target: null
        property int held: 0
        property real lastY: -1
        property real lastHeight: -1
        function place() {
            const y = Math.max(0, Math.min(landing.target.mapToItem(root.contentItem, 0, 0).y, root.contentHeight - root.height));
            root.smoothScroll = false;
            root.contentY = y;
            root.smoothScroll = true;
            return y;
        }
        onTriggered: {
            const y = landing.place();
            landing.held = y === landing.lastY && root.contentHeight === landing.lastHeight ? landing.held + 1 : 0;
            landing.lastY = y;
            landing.lastHeight = root.contentHeight;
            if (landing.held >= 15)
                landing.stop();
        }
    }

    ColumnLayout {
        id: column
        x: Appearance.sizes.panelMargin
        y: Appearance.sizes.panelMargin
        width: root.width - 2 * Appearance.sizes.panelMargin
        spacing: Appearance.sizes.panelBlockSpacing

        RowLayout {
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionTitleGap
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Appearance.sizes.sectionSpacing
                StyledText {
                    text: "Component gallery"
                    font.pixelSize: Appearance.font.pixelSize.large
                    font.weight: Font.Medium
                    color: Tokens.color.onSurface
                }
                StyledText {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: "Every shared component, live, in its variants and states, each forced through the component's own properties. docs/design/components says what each is for."
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: Tokens.color.onSurfaceVariant
                }
            }
            PopupButton {
                symbol: "open_in_new"
                label: "Design-system page"
                // realpath, as the shell's folder is usually a link into the checkout that holds docs/
                onClicked: Quickshell.execDetached(["bash", "-c", "xdg-open \"$(realpath \"$1\")\"", "_", root.designPage])
            }
        }

        GalleryButtons {}
        GalleryInputs {}
        GalleryNavigation {}
        GalleryFeedback {}
        GallerySurfaces {}
        GalleryBarPieces {}
    }
}
