pragma Singleton
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell

// What a button looks like, as one table (shadcn's buttonVariants): `variant` × `size` → colours, shape, padding and
// press, in Material 3's names and androidx's button tokens (FilledButtonTokens, ButtonSmallTokens and the rest).
// PopupButton and BarPill render from it; docs/design-system/index.html shows every combination.
Singleton {
    id: root

    // The look under a pointer or a press: M3's state layer, the content colour at Tokens.state's opacity (hover .08,
    // press .10) over the button's own fill. Over a container that is one solid colour, the two composited; a clear
    // button (outlined, text, icon, and every bar pill) has the layer alone over clear.
    function layer(container, content, opacity) {
        return container === "transparent" ? Tokens.stateLayer(content, opacity) : ColorUtils.mix(content, container, opacity);
    }
    function look(container, content, outline, weight) {
        return {
            container: container, content: content, outline: outline, weight: weight,
            hover: root.layer(container, content, Tokens.state.hover), press: root.layer(container, content, Tokens.state.press)
        };
    }
    function layered(container, content, weight) {
        return root.look(container, content, "transparent", weight);
    }
    function clear(content, outline, weight) {
        return root.look("transparent", content, outline, weight);
    }

    readonly property var variants: ({
        filled: root.layered(Tokens.color.primary, Tokens.color.onPrimary, Font.DemiBold),
        tonal: root.layered(Tokens.color.secondaryContainer, Tokens.color.onSecondaryContainer, Font.Normal),
        outlined: root.clear(Tokens.color.onSurfaceVariant, Tokens.color.outlineVariant, Font.Normal),
        text: root.clear(Tokens.color.primary, "transparent", Font.DemiBold),
        // M3's standard icon button; with a label, a clear button that isn't the accent (a ticked task's Undo).
        icon: root.clear(Tokens.color.onSurfaceVariant, "transparent", Font.Normal),
        // Not M3's but shadcn's: for an action that can't be undone, and only where it is failing-now serious, as
        // red is (DESIGN.md: Delete has no red fill).
        destructive: root.layered(Tokens.color.error, Tokens.color.onError, Font.DemiBold)
    })

    // Every variant's selected look (`toggled`, a bar pill whose popup a click opened): the selected fill and its layers.
    readonly property var selected: root.layered(Tokens.color.secondaryContainer, Tokens.color.onSecondaryContainer, Font.Normal)

    // A connected group's segment that isn't picked (PopupButtonGroup): a solid container, so the row reads as one
    // control; the picked one takes `selected`, as on the Pixel's Style · Colour · Size bar.
    readonly property var segment: root.layered(Tokens.color.surfaceContainerHigh, Tokens.color.onSurface, Font.Medium)

    // Where two buttons meet (ConnectedButton): the corners on the shared side, at rest and while held. A button group
    // (androidx's connected ButtonGroup) has small inner corners that press in to extra small; a split button's
    // halves (SplitButtonDefaults, XSmall and Small) start at extra small and press out to small. Both 2 apart.
    readonly property var connected: ({
        gap: Tokens.space.connectedGap,
        group: { inner: Tokens.shape.small, innerPressed: Tokens.shape.extraSmall },
        split: { inner: Tokens.shape.extraSmall, innerPressed: Tokens.shape.small }
    })
    // How much wider a held segment of a group grows, the segments beside it giving up the room (androidx's ButtonGroup
    // expandedRatio)
    readonly property real pressedGrowth: 0.15

    // The shell's two sizes, M3's XSmall and Small a density step (4 px) under the phone's 32 and 40 high. Their
    // padding, gap and icons are the shell's (androidx: 12 and 4, 16 and 8, icons 20); an icon button's glyph is a
    // size up from a labelled button's icon, as androidx's Small icon button is.
    readonly property var sizes: ({
        // Under M3's smallest, for a control that has to sit inside a text line or on a thumbnail's corner (a picture's
        // remove, a note line's copy): a text line's 20 high, its glyph the small text size
        xxsmall: {
            height: Appearance.sizes.rowIconSlot, padding: Appearance.sizes.iconTextSpacingCompact,
            gap: Appearance.sizes.iconTextSpacingCompact, iconSize: Appearance.font.pixelSize.small,
            iconButtonIconSize: Appearance.font.pixelSize.small, pressedShape: Tokens.shape.extraSmall
        },
        xsmall: {
            height: Appearance.sizes.rowButtonSize, padding: Appearance.sizes.rowPadding,
            gap: Appearance.sizes.iconTextSpacingCompact, iconSize: Appearance.font.pixelSize.normal,
            iconButtonIconSize: Appearance.font.pixelSize.larger, pressedShape: Tokens.shape.small
        },
        small: {
            height: Appearance.sizes.dialogButtonHeight, padding: Appearance.sizes.dialogButtonPadding,
            gap: Appearance.sizes.sectionSpacing, iconSize: Appearance.font.pixelSize.normal,
            iconButtonIconSize: Appearance.font.pixelSize.larger, pressedShape: Tokens.shape.small
        },
        // M3's medium icon button, at the phone's size (a page's main action among its round ones: a playlist's Play)
        medium: {
            height: Appearance.sizes.iconButtonMedium, padding: Appearance.sizes.dialogButtonPadding,
            gap: Appearance.sizes.sectionSpacing, iconSize: Appearance.sizes.iconButtonMediumIcon,
            iconButtonIconSize: Appearance.sizes.iconButtonMediumIcon, pressedShape: Tokens.shape.medium,
            squareShape: Tokens.shape.large
        },
        // M3's extra-large icon button, at the phone's size (a big tile of a screen of its own: the session screen's
        // actions): its `square` shape the extra-large corner, held the large one
        xlarge: {
            height: Appearance.sizes.iconButtonExtraLarge, padding: Appearance.sizes.dialogButtonPadding,
            gap: Appearance.sizes.sectionSpacing, iconSize: Appearance.sizes.iconButtonExtraLargeIcon,
            iconButtonIconSize: Appearance.sizes.iconButtonExtraLargeIcon, pressedShape: Tokens.shape.large,
            squareShape: Tokens.shape.extraLarge
        },
        // A floating toolbar's icon button (Toolbar): its glyph's height, or as tall as its toolbar leaves it, a square,
        // its glyph a size up again, and round while held, as the toolbar's buttons were before they joined this table
        toolbar: {
            fillsHeight: true, padding: Appearance.sizes.dialogButtonPadding,
            gap: Appearance.sizes.sectionSpacing, iconSize: Appearance.font.pixelSize.normal,
            iconButtonIconSize: Appearance.font.pixelSize.huge, pressedShape: Tokens.shape.full
        }
    })

    // A size drawn larger, for a surface read from further away (the lock): each of its lengths by `unit`
    function scaled(size, unit) {
        if (unit === 1)
            return size;
        const larger = {};
        for (const key in size)
            larger[key] = typeof size[key] === "number" ? Math.round(size[key] * unit) : size[key];
        return larger;
    }

    // On a card tinted from cover art (the player): that card's AdaptedMaterialScheme in place of the shell's, its
    // layers drawn the same way from its own colours.
    function tinted(look, scheme) {
        if (!scheme || look.container !== "transparent")
            return look;
        return root.clear(scheme.colOnLayer0, look.outline, look.weight);
    }
    function tintedSelected(scheme) {
        if (!scheme)
            return root.selected;
        return root.layered(scheme.colSecondaryContainer, scheme.colOnSecondaryContainer, Font.Normal);
    }

    // M3's chip kinds (androidx's AssistChipTokens, FilterChipTokens, InputChipTokens), PopupChip's table: clear with an
    // outlineVariant border at rest, `selected` while toggled. `icon` colours the leading symbol at rest (primary on
    // an assist and a filter chip, as their tokens say; toggled it takes the selected content), `check` puts a check
    // before the label while on, `trailing` is the glyph after it (an input chip's remove).
    function chip(content, icon, check, trailing) {
        return Object.assign(root.clear(content, Tokens.color.outlineVariant, Font.Normal), {icon: icon, check: check, trailing: trailing});
    }
    readonly property var chips: ({
        assist: root.chip(Tokens.color.onSurface, Tokens.color.primary, false, ""),
        filter: root.chip(Tokens.color.onSurfaceVariant, Tokens.color.primary, true, ""),
        input: root.chip(Tokens.color.onSurfaceVariant, Tokens.color.onSurfaceVariant, false, "close")
    })
    // The shell's chip: xsmall's 28 high (M3's 32 a density step down, as the buttons) and its icon, M3's small corner,
    // which a press keeps, and M3's own proportions a step down (Tokens.space.chip): more room beside a label than
    // beside a glyph, and `between` one chip and the next.
    readonly property var chipSize: Object.assign({}, root.sizes.xsmall, {
        shape: Tokens.shape.small, padding: Tokens.space.chip.labelPadding, iconPadding: Tokens.space.chip.iconPadding,
        gap: Tokens.space.chip.gap, between: Tokens.space.chip.between
    })
    // On a cover-tinted card: the card's colour for label and icon, no border (the scheme has no outline role).
    function tintedChip(chip, scheme) {
        if (!scheme)
            return chip;
        return Object.assign(root.chip(scheme.colOnLayer0, scheme.colOnLayer0, chip.check, chip.trailing), {outline: "transparent"});
    }
}
