# Licences of third-party code and art

**The rule:** each third-party item in this repository has a row below, and the text of its licence is
in this folder: one file per licence, named by its SPDX id, and one per project for MIT, whose text
names the holder. GPL-3.0's text is the repository's own [`LICENSE`](../LICENSE). An item with no
known source or licence is listed as such. Adding third-party code or art means adding its row, and
its licence's text if it's missing.

[`NOTICE.md`](../NOTICE.md) says what this repository modifies. Paths are from the repository's root,
and `ii/` is `dots/.config/quickshell/ii/`.

## Code

| Item | Files | Source | Licence | Holder | Text |
|---|---|---|---|---|---|
| illogical-impulse | the whole tree, modified | [end-4/dots-hyprland](https://github.com/end-4/dots-hyprland) | GPL-3.0 | end-4 and contributors | [`LICENSE`](../LICENSE) |
| Caelestia's shell, modified | `ii/modules/common/Icons.qml`, `ii/modules/common/widgets/DirectoryIcon.qml`, `ii/services/Brightness.qml`, `ii/services/Network.qml` | [caelestia-dots/shell](https://github.com/caelestia-dots/shell) | GPL-3.0 | its authors | [`LICENSE`](../LICENSE) |
| Kitty search | `dots/.config/kitty/search.py`, `dots/.config/kitty/scroll_mark.py` | [trygveaa/kitty-kitten-search](https://github.com/trygveaa/kitty-kitten-search) | GPL-3.0 | its authors | [`LICENSE`](../LICENSE) |
| Levenshtein distance, translated to JavaScript | `ii/modules/common/functions/levendist.js` | [koeqaife/hyprland-material-you](https://github.com/koeqaife/hyprland-material-you) | GPL-3.0 | its authors | [`LICENSE`](../LICENSE) |
| fuzzysort | `ii/modules/common/functions/fuzzysort.js` | [farzher/fuzzysort](https://github.com/farzher/fuzzysort) | MIT | Stephen Kamenar | [`MIT-fuzzysort.txt`](MIT-fuzzysort.txt) |
| FastPriorityQueue.js, modified, inside fuzzysort | `ii/modules/common/functions/fuzzysort.js` | [lemire/FastPriorityQueue.js](https://github.com/lemire/FastPriorityQueue.js) | Apache-2.0 | its authors | [`Apache-2.0.txt`](Apache-2.0.txt) |
| Thumbnail generator | `ii/scripts/thumbnails/thumbgen.py` | [difference-engine/thumbnail-generator-ubuntu](https://github.com/difference-engine/thumbnail-generator-ubuntu) | MIT | Functional Paradigms Pvt Ltd | [`MIT-thumbnail-generator-ubuntu.txt`](MIT-thumbnail-generator-ubuntu.txt) |
| Material shapes (a git submodule), a port of [Knugel/rounded-polygon-ts](https://github.com/Knugel/rounded-polygon-ts), itself a port of Androidx's shape library | `ii/modules/common/widgets/shapes` | [end-4/rounded-polygon-qmljs](https://github.com/end-4/rounded-polygon-qmljs) | Apache-2.0 | its authors | [`Apache-2.0.txt`](Apache-2.0.txt), and its own `LICENSE` |
| Keyring unlock, modified | `ii/scripts/keyring/unlock.sh` | [an answer on Unix & Linux Stack Exchange](https://unix.stackexchange.com/a/602935) | CC BY-SA 4.0 | kFYatek | [`CC-BY-SA-4.0.txt`](CC-BY-SA-4.0.txt) |
| Emoji keywords | the list in `dots/.config/hypr/hyprland/scripts/fuzzel-emoji.sh` | [muan/emojilib](https://github.com/muan/emojilib) | MIT | Mu-An Chiou | [`MIT-emojilib.txt`](MIT-emojilib.txt) |

[`LGPL-3.0.txt`](LGPL-3.0.txt) came with a progress ring from
[rafzby/circular-progressbar](https://github.com/rafzby/circular-progressbar) that end-4 later rewrote.
No file names that licence today.

## Icons, themes, pictures and fonts

| Item | Files | Source | Licence | Holder | Text |
|---|---|---|---|---|---|
| Octicons | `git-merge-symbolic.svg`, `git-pull-request-symbolic.svg`, `git-pull-request-closed-symbolic.svg` and `git-pull-request-draft-symbolic.svg` in `ii/assets/icons/` | [primer/octicons](https://github.com/primer/octicons) | MIT | GitHub Inc. | [`MIT-octicons.txt`](MIT-octicons.txt) |
| Fedora's logo, from Font Awesome Free 6.2.1, modified | `ii/assets/icons/fedora-symbolic.svg` | [Font Awesome](https://fontawesome.com/license/free) | CC BY 4.0 | Fonticons, Inc. | [`CC-BY-4.0.txt`](CC-BY-4.0.txt) |
| Gentoo's logo, from Pictogrammers' Material Design Icons, modified | `ii/assets/icons/gentoo-symbolic.svg` | [Templarian/MaterialDesign-SVG](https://github.com/Templarian/MaterialDesign-SVG) | Apache-2.0 | Pictogrammers | [`Apache-2.0.txt`](Apache-2.0.txt) |
| The demo's film posters, resized | the Blender films in `ii/assets/demo/covers/` | each one's page, in [`CREDITS.md`](../dots/.config/quickshell/ii/assets/demo/covers/CREDITS.md) | CC BY 3.0 or CC BY 4.0, as `CREDITS.md` says | as `CREDITS.md` says | [`CC-BY-3.0.txt`](CC-BY-3.0.txt), [`CC-BY-4.0.txt`](CC-BY-4.0.txt) |
| The demo's book covers, resized | the books in `ii/assets/demo/covers/` | each one's page, in [`CREDITS.md`](../dots/.config/quickshell/ii/assets/demo/covers/CREDITS.md) | public domain | none | none needed |
| Google Sans Flex | none: the install fetches the font (`modules/core.toml`) | [end-4/google-sans-flex](https://github.com/end-4/google-sans-flex) | OFL-1.1 | The Google Sans Flex Authors | `LICENSE`, fetched with the font |

The wallpapers, `ii/assets/images/default_wallpaper.png` and those in `ii/assets/images/wallpapers/`, are the fork's
own: [`scripts/wallpaper.py`](../scripts/wallpaper.py) draws them, from the numbers in it and no other picture.

## Logos

The logos in `ii/assets/icons/` are trademarks of their owners. They're here only to name the
distribution or service they stand for, and nothing here is endorsed by those owners. They
came with end-4's files, which state no source for them, apart from Fedora's and Gentoo's drawings
above (Debian's and Ubuntu's were downloaded from SVG Repo):

- Distributions and systems: `arch-symbolic.svg`, `cachyos-symbolic.svg`, `debian-symbolic.svg`,
  `endeavouros-symbolic.svg`, `fedora-symbolic.svg`, `gentoo-symbolic.svg`, `linux-symbolic.svg`,
  `manjaro-symbolic.svg`, `nixos-symbolic.svg`, `nyarch-symbolic.svg`, `ubuntu-symbolic.svg`
- Services: `github-symbolic.svg`
