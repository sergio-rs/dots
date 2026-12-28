#!/usr/bin/env python3
"""The Photos card's viewer (PhotoViewer in PhotosPopup's pages) against a stand-in library.py, wl-copy, xdg-open and
notify-send, in isolated, offscreen Quickshell: a cover opens the photo in the card rather than in Immich, the arrows
step through its section, Favourite shows at once and is taken back when Immich refuses it, Copy puts the preview on
the clipboard, Save asks for the original in Pictures, a video offers Play (in mpv, a failure said in a notification) and
Immich, and a memory steps through its own photos. Nothing reaches Immich, the clipboard or the desktop.

Run with: python3 tests/run.py photos_viewer
"""
import json
import os
import unittest

from shell_harness import ShellHarnessTest

SHELL = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.bar.homeserver
import qs.modules.ii.photoFullscreen
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var seen: ({})
    property int step: 0
    property int playing: 0
    PhotosPopup { id: card }
    Connections {
        target: Immich
        function onPlaying(id) {
            harnessRoot.playing++;
        }
    }
    // PhotoFullscreen's window is a layer surface, which an offscreen shell can't have: its content in a window instead
    property var fullShown: null
    Connections {
        target: Immich
        function onFullChanged() {
            if (Immich.full)
                harnessRoot.fullShown = Immich.full;
        }
    }
    FloatingWindow {
        implicitWidth: 1280
        implicitHeight: 800
        Loader {
            id: fullLoader
            anchors.fill: parent
            active: harnessRoot.fullShown !== null
            onLoaded: harnessRoot.note("fullAsMade", [item.grown, item.faded])
            sourceComponent: PhotoFullscreenContent {
                opened: harnessRoot.fullShown
                open: Immich.full !== null
                onClosed: harnessRoot.fullShown = null
            }
        }
    }

    function find(item, name) {
        if (!item)
            return null;
        if (item.objectName === name && item.visible)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function shown(name) {
        return harnessRoot.find(card.contentItem, name) !== null;
    }
    function viewer() {
        return harnessRoot.find(card.contentItem, "pageView")?.item ?? null;
    }
    function press(name) {
        harnessRoot.find(card.contentItem, name).clicked();
    }
    function note(key, value) {
        harnessRoot.seen[key] = value;
    }
    // Once the viewer has shown a photo, it never shows an empty frame on a step, however slow the next preview is
    property int blank: 0
    property bool showed: false
    property Item lastView: null
    StepTimer {
        interval: 10
        running: true
        onFired: {
            const view = harnessRoot.viewer();
            if (view !== harnessRoot.lastView)
                harnessRoot.showed = false; // A viewer just opened has nothing to keep
            harnessRoot.lastView = view;
            if (!view || view.video)
                return;
            const showing = ["photoPictureA", "photoPictureB"].some(name => harnessRoot.find(view, name)?.status === Image.Ready);
            if (showing)
                harnessRoot.showed = true;
            else if (harnessRoot.showed)
                harnessRoot.blank++;
        }
    }

    StepTimer {
        interval: 500
        running: Config.ready
        onFired: {
            if (!Immich.load.has) { // The card asks as it opens; the stand-in frame is open from the start
                Immich.refreshStale();
                return;
            }
            const step = harnessRoot.seen.video && !harnessRoot.seen.played ? harnessRoot.step : harnessRoot.step++;
            if (step === 0) {
                harnessRoot.note("state", Immich.load.status);
                harnessRoot.find(card.contentItem, "recentShelf").activated(Immich.recent[1]);
            } else if (step === 1) {
                harnessRoot.note("opened", [card.pages.open, harnessRoot.viewer()?.photo?.id, card.pages.source?.pageTitle, card.pages.source?.pageNote]);
                harnessRoot.note("arrowsAtSecond", [harnessRoot.shown("previousPhoto"), harnessRoot.shown("nextPhoto")]);
                harnessRoot.press("nextPhoto");
            } else if (step === 2) {
                harnessRoot.note("next", [harnessRoot.viewer().photo.id, card.pages.source.pageNote, harnessRoot.shown("nextPhoto")]);
                harnessRoot.press("previousPhoto");
            } else if (step === 3) {
                harnessRoot.note("back", harnessRoot.viewer().photo.id);
                harnessRoot.press("favouritePhoto");
                harnessRoot.note("favouriteAtOnce", Immich.recent[1].favorite);
            } else if (step === 4) {
                harnessRoot.note("favouriteKept", Immich.recent[1].favorite);
                harnessRoot.press("copyPhoto");
                harnessRoot.press("savePhoto");
            } else if (step === 5) {
                harnessRoot.note("saved", harnessRoot.find(card.contentItem, "savePhoto").label);
                harnessRoot.press("nextPhoto");
            } else if (step === 6) {
                harnessRoot.press("favouritePhoto"); // Immich refuses this one
                harnessRoot.note("refusedAtOnce", Immich.recent[2].favorite);
            } else if (step === 7) {
                harnessRoot.note("refusedAfter", Immich.recent[2].favorite);
                harnessRoot.viewer().moved(0);
            } else if (step === 8) {
                harnessRoot.note("video", [harnessRoot.viewer().photo.id, harnessRoot.shown("favouritePhoto"), harnessRoot.shown("copyPhoto"),
                    harnessRoot.shown("savePhoto"), harnessRoot.shown("openInImmich"), harnessRoot.shown("previousPhoto"), harnessRoot.shown("playVideo")]);
                harnessRoot.press("playVideo"); // Fails the first time
                harnessRoot.note("starting", Immich.starting);
            } else if (!harnessRoot.seen.played) {
                if (Immich.starting.length > 0)
                    return;
                if (!harnessRoot.seen.playFailed) {
                    harnessRoot.note("playFailed", [card.pages.open, card.closes]);
                    harnessRoot.playing = 0;
                    harnessRoot.press("playVideo");
                    return;
                }
                harnessRoot.note("played", [harnessRoot.playing, card.closes]);
                harnessRoot.press("openInImmich");
                card.backRequested();
            } else if (step === 9) {
                harnessRoot.note("closed", card.pages.open);
                harnessRoot.find(card.contentItem, "memoriesShelf").activated(Immich.memories[0]);
            } else if (step === 10) {
                harnessRoot.note("memory", [card.pages.open, harnessRoot.viewer()?.photo?.id, card.pages.source?.pageTitle, card.pages.source?.pageNote]);
                card.backRequested();
            } else if (step === 11) {
                harnessRoot.showed = false;
                harnessRoot.find(card.contentItem, "recentShelf").activated(Immich.recent[1]);
            } else if (step === 12) {
                harnessRoot.press("nextPhoto"); // Quickly, before any of their previews is had
                harnessRoot.press("nextPhoto");
                harnessRoot.press("previousPhoto");
                harnessRoot.press("nextPhoto");
            } else if (step >= 13 && step < 20 && !harnessRoot.viewer().shownPicture.file.endsWith("/photo-3.svg")) {
                return; // Waiting on the slow previews
            } else if (step >= 13 && !harnessRoot.seen.quickSteps) {
                const view = harnessRoot.viewer();
                harnessRoot.note("quickSteps", [view.photo.id, view.shownPicture.file.endsWith("/photo-3.svg"), harnessRoot.blank]);
                harnessRoot.press("previousPhoto"); // To one had and decoded already
            } else if (!harnessRoot.seen.toOneHad) {
                harnessRoot.note("toOneHad", [harnessRoot.viewer().photo.id, harnessRoot.viewer().shownPicture.file.endsWith("/photo-2.svg"), harnessRoot.blank]);
                harnessRoot.find(card.contentItem, "photoOpenFull").clicked(); // A click on the photo
            } else if (!harnessRoot.seen.full) {
                const content = fullLoader.item;
                harnessRoot.note("full", [card.pinned, Immich.full?.key, Immich.full?.id, content?.photo?.id, content?.grown, content?.faded,
                    harnessRoot.find(content, "photoDay")?.text.endsWith("3 of 4")]);
                harnessRoot.find(content, "nextPhoto").clicked();
            } else if (!harnessRoot.seen.fullStep) {
                const content = fullLoader.item;
                harnessRoot.note("fullStep", [content.photo.id, harnessRoot.find(content, "nextPhoto") === null, harnessRoot.find(content, "favouritePhoto") !== null]);
                const scrim = harnessRoot.find(content, "photoScrim").children[0]; // As a screen reader presses it
                harnessRoot.note("scrim", [scrim.Accessible.name, scrim.Accessible.role === Accessible.Button]);
                scrim.Accessible.pressAction();
                harnessRoot.note("closing", [Immich.full, fullLoader.active]);
            } else if (!harnessRoot.seen.fullClosed) {
                harnessRoot.note("fullClosed", [fullLoader.active, card.pinned, card.pages.open, harnessRoot.viewer()?.photo?.id]);
                Immich.showFiles(["autumn-hills", "coast-path"].map(name => FileUtils.trimFileProtocol(Quickshell.shellPath(`assets/demo/covers/${name}.svg`))),
                    FileUtils.trimFileProtocol(Quickshell.shellPath("assets/demo/covers/coast-path.svg")), null);
            } else if (!harnessRoot.seen.files) {
                const content = fullLoader.item;
                harnessRoot.note("files", [harnessRoot.find(content, "photoDay")?.text, harnessRoot.find(content, "copyPhoto") !== null,
                    ["favouritePhoto", "savePhoto", "openInImmich"].filter(name => harnessRoot.find(content, name)),
                    ["photoPictureA", "photoPictureB"].some(name => harnessRoot.find(content, name)?.file.endsWith("/coast-path.svg"))]);
                console.log("TEST seen: " + JSON.stringify(harnessRoot.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

FAKE = '''#!/usr/bin/env python3
import json, os, sys
with open(LOG, 'a') as log:
    log.write(' '.join(sys.argv[1:]) + '\\n')
command = sys.argv[1]
if command == 'photos':
    answer = ANSWER
elif command == 'photo-preview': # Slow, as Immich's previews over the network, and one file each
    import shutil, time
    time.sleep(0.4)
    path = PREVIEWS + '/' + sys.argv[3] + '.svg'
    shutil.copy(PREVIEW, path)
    answer = {'state': 'ok', 'error': '', 'path': path}
    marker = PREVIEWS + '/' + sys.argv[3] + '.asked'
    if sys.argv[3] == 'photo-3' and not os.path.exists(marker): # Handed out, then pruned by another run before it showed
        open(marker, 'w').close()
        os.remove(path)
elif command == 'favourite' and sys.argv[3] == 'photo-2':
    answer = {'state': 'rejected', 'error': 'Missing required permission: asset.update'}
elif command == 'photo-play':
    marker = PREVIEWS + '/played'
    answer = {'state': 'ok', 'error': ''} if os.path.exists(marker) else {'state': 'failed', 'error': "mpv couldn't play it"}
    open(marker, 'w').close()
elif command == 'photo-save':
    answer = {'state': 'ok', 'error': '', 'path': sys.argv[4] + '/PXL_1.jpg'}
else:
    answer = {'state': 'ok', 'error': ''}
print(json.dumps(answer))
'''


def photo(index, video=False):
    return {'id': f'photo-{index}', 'video': video, 'favorite': False, 'taken': f'2026-12-1{index}T09:30:00.000Z',
            'url': f'https://photos.example.com/photos/photo-{index}'}


class PhotosViewerTest(ShellHarnessTest):
    SHELL = SHELL
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Immich.qml', 'Library.qml', 'LeftSidebar.qml', 'Jellyfin.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.stub_bar_popups()
        frame = self.config / 'modules/ii/bar/PopupFrame.qml'
        frame.write_text(frame.read_text().replace('function forceClose(now) {}', 'property int closes: 0\n    function forceClose(now) { root.closes++; }'))
        covers = self.config / 'assets/demo/covers'
        self.preview = covers / 'coast-path.svg'
        self.preview_bytes = self.preview.read_bytes()
        answer = {'state': 'ok', 'error': '', 'albums': [],
                  'recent': [dict(photo(0, video=True), cover=str(covers / 'autumn-hills.svg'))]
                  + [dict(photo(i), cover=str(covers / 'coast-path.svg')) for i in (1, 2, 3)],
                  'memories': [{'id': 'mem-3', 'year': 2023, 'title': '3 years ago', 'subtitle': '2 items', 'count': 2,
                                'cover': str(covers / 'autumn-hills.svg'), 'url': 'https://photos.example.com/memories/mem-3',
                                'assets': [photo(7), photo(8)]}]}
        log = self.home / 'library.log'
        previews = self.home / 'previews'
        previews.mkdir()
        (self.config / 'scripts/homeserver/library.py').write_text(
            FAKE.replace('ANSWER', repr(answer)).replace('PREVIEWS', repr(str(previews))).replace('PREVIEW', repr(str(self.preview))).replace('LOG', repr(str(log))))
        # The clipboard, the browser and the notifications are stand-ins, never the desktop's
        bin = self.home / 'bin'
        bin.mkdir()
        for name, line in (('wl-copy', f'cat > {self.home / "clipboard"}'), ('xdg-open', f'echo "$@" >> {self.home / "opened"}'),
                           ('notify-send', f'echo "$@" >> {self.home / "notified"}')):
            (bin / name).write_text(f'#!/bin/sh\n{line}\n')
            (bin / name).chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{bin}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        os.environ['QS_FIXTURE'] = ''
        self.seen = json.loads(self.run_harness()['seen'])
        self.log = log.read_text().splitlines()
        self.files = {name: (self.home / name).read_bytes() if (self.home / name).exists() else None
                      for name in ('clipboard', 'opened', 'notified')}

    def test_a_cover_opens_the_photo_in_the_card_and_the_arrows_step(self):
        self.assertEqual(self.seen['state'], 'ready')
        self.assertEqual(self.seen['opened'], [True, 'photo-1', 'Recent', '2 of 4'])
        self.assertEqual(self.seen['arrowsAtSecond'], [True, True])
        self.assertEqual(self.seen['next'], ['photo-2', '3 of 4', True])
        self.assertEqual(self.seen['back'], 'photo-1')
        self.assertTrue(any(line.startswith('photo-preview ') and line.endswith(' photo-1') for line in self.log), self.log)

    def test_favourite_shows_at_once_and_a_refusal_takes_it_back(self):
        self.assertEqual((self.seen['favouriteAtOnce'], self.seen['favouriteKept']), (True, True))
        self.assertEqual((self.seen['refusedAtOnce'], self.seen['refusedAfter']), (True, False))
        self.assertEqual([line.split()[-2:] for line in self.log if line.startswith('favourite ')], [['photo-1', 'on'], ['photo-2', 'on']])
        self.assertIn(b"That didn't go through", self.files['notified'] or b'')

    def test_copy_puts_the_preview_on_the_clipboard_and_save_asks_for_the_original(self):
        self.assertEqual(self.files['clipboard'], self.preview_bytes)
        saves = [line.split()[-2:] for line in self.log if line.startswith('photo-save ')]
        self.assertEqual([save[0] for save in saves], ['photo-1'])
        self.assertTrue(saves[0][1].endswith('/Pictures'), saves)
        self.assertEqual(self.seen['saved'], 'Saved')
        self.assertIn(b'Saved to Pictures', self.files['notified'] or b'')

    def test_a_video_offers_play_and_immich(self):
        self.assertEqual(self.seen['video'], ['photo-0', False, False, False, True, False, True])
        self.assertEqual(self.files['opened'], b'https://photos.example.com/photos/photo-0\n')
        self.assertFalse(self.seen['closed'], 'back to the shelves')

    def test_play_opens_the_video_in_mpv_and_says_when_it_doesnt(self):
        self.assertEqual(self.seen['starting'], 'photo-0')
        self.assertEqual([line.split()[-1] for line in self.log if line.startswith('photo-play ')], ['photo-0', 'photo-0'])
        self.assertIn(b"Couldn't play the video mpv couldn't play it. Open it in Immich", self.files['notified'] or b'')
        self.assertEqual((self.seen['playFailed'], self.seen['played']), ([True, 0], [1, 1]),
                         'a failure leaves the viewer as it was; its window takes the card out of its way')

    def test_a_step_keeps_the_photo_until_the_next_is_ready_however_quick(self):
        self.assertEqual(self.seen['quickSteps'], ['photo-3', True, 0])
        # Its first preview was gone when it came to show it: asked for again, never a broken frame
        self.assertEqual(sum(line.startswith('photo-preview ') and line.endswith(' photo-3') for line in self.log), 2, self.log)
        self.assertEqual(self.seen['toOneHad'], ['photo-2', True, 0])

    def test_a_click_on_the_photo_opens_it_full_screen_to_step_and_close(self):
        self.assertEqual(self.seen['fullAsMade'], [0, 0], 'it grows from there, so it starts there')
        self.assertEqual(self.seen['full'], [True, 'recent', 'photo-2', 'photo-2', 1, 1, True])
        self.assertEqual(self.seen['fullStep'], ['photo-3', True, True])
        self.assertEqual(self.seen['scrim'], ['Close', True], 'the background is a button that closes it')
        self.assertEqual(self.seen['closing'], [None, True], 'it fades out before it goes')
        self.assertEqual(self.seen["fullClosed"], [False, True, True, 'photo-3'], 'the card stays, pinned, on the photo it was left on')

    def test_a_file_on_this_computer_opens_full_screen_with_only_copy(self):
        self.assertEqual(self.seen['files'], ['2 of 2', True, [], True])
        self.assertFalse([line for line in self.log if 'coast-path' in line], 'nothing asks Immich for it')

    def test_a_memory_steps_through_its_own_photos(self):
        self.assertEqual(self.seen['memory'], [True, 'photo-7', '3 years ago', '1 of 2'])


if __name__ == '__main__':
    unittest.main()
