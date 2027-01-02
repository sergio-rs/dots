#!/usr/bin/env python3
"""dots demo capture (cli/demo_capture.py), without its sandbox: the manifest's hits from what the shell's probe
answers and where Hyprland put each window, at the shell's scale; where a recorded move is; and what the command
refuses before it starts. The capture itself needs KWin and Hyprland, which CI doesn't have.
Run with: python3 tests/run.py demo_capture
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from cli import demo, demo_capture  # noqa: E402
sys.path.insert(0, str(REPO / "tests"))
from shell_harness import ShellHarnessTest  # noqa: E402
from cli.dev import Refusal  # noqa: E402

# Where the shell drew things at a 1920x1080 layout (points), as the probe and `hyprctl layers` give them
BAR = [{"type": "ReadingBar", "text": "", "namespace": "quickshell:bar", "rect": [50, 0, 30, 30]},
       {"type": "WatchingBar", "text": "", "namespace": "quickshell:bar", "rect": [84, 0, 39, 30]},
       {"type": "MusicBar", "text": "", "namespace": "quickshell:bar", "rect": [127, 0, 30, 30]},
       {"type": "PhotosBar", "text": "", "namespace": "quickshell:bar", "rect": [161, 0, 30, 30]},
       {"type": "DocumentsBar", "text": "", "namespace": "quickshell:bar", "rect": [300, 0, 30, 30]},
       {"type": "HomeserverBar", "text": "", "namespace": "quickshell:bar", "rect": [200, 0, 60, 30]},
       {"type": "HomeBar", "text": "", "namespace": "quickshell:bar", "rect": [264, 0, 30, 30]},
       {"type": "GithubBar", "text": "", "namespace": "quickshell:bar", "rect": [1250, 0, 46, 30]},
       {"type": "ClockWidget", "text": "", "namespace": "quickshell:bar", "rect": [1500, 3, 90, 24]},
       {"type": "WeatherBar", "text": "", "namespace": "quickshell:bar", "rect": [1600, 0, 50, 30]},
       {"type": "UpdatesBar", "text": "", "namespace": "quickshell:bar", "rect": [1700, 0, 40, 30]},
       {"type": "StatusPill", "text": "", "namespace": "quickshell:bar", "rect": [1800, 3, 90, 24]}]
TABS = [{"type": "ToolbarTabButton", "text": name, "namespace": "quickshell:sidebarLeft", "rect": [12 + 115 * i, 12, 109, 27]}
        for i, name in enumerate(["Read", "Watch", "Music", "Photos", "Docs", "Home", "Server", "GitHub"])]
# The Music tab's segments, Playlists and DJ sets
SEGMENTS = [{"type": "section-playlists", "text": "", "namespace": "quickshell:sidebarLeft", "rect": [12, 100, 180, 40]},
            {"type": "section-albums", "text": "", "namespace": "quickshell:sidebarLeft", "rect": [196, 100, 180, 40]},
            {"type": "section-sets", "text": "", "namespace": "quickshell:sidebarLeft", "rect": [380, 100, 180, 40]}]
POWER = [{"type": "QuickToggleButton", "text": "settings", "namespace": "quickshell:sidebarRight", "rect": [380, 1000, 30, 30]},
         {"type": "QuickToggleButton", "text": "power_settings_new", "namespace": "quickshell:sidebarRight",
          "rect": [420, 1000, 30, 30]}]
RAIL = [{"type": kind, "text": text, "namespace": "quickshell:sidebarRight", "rect": [12, y, 60, 50]}
        for kind, text, y in (("PopupButton", "keyboard_arrow_down", 500), ("NavigationRailButton", "Calendar", 700),
                              ("NavigationRailButton", "To Do", 760))]
CARD = [{"type": "popupBackground", "text": "", "namespace": "quickshell:popupSwitch", "rect": [10, 0, 400, 300]}]
PLACES = {"quickshell:bar": (0, 0, 1920, 30), "quickshell:sidebarLeft": (0, 30, 570, 1050),
          "quickshell:sidebarRight": (1460, 30, 460, 1050), "quickshell:popupSwitch": (1110, 30, 420, 320)}
LAYOUT = (1920, 1080)


class HitsTest(unittest.TestCase):
    def test_the_dock_s_t3_code_is_a_hit_on_the_desktop_only_where_the_dock_put_it(self):
        dock = [{"type": "DockAppButton", "text": app, "namespace": "quickshell:dock", "rect": [10 + 50 * i, 5, 45, 45]}
                for i, app in enumerate(["org.kde.dolphin", "kitty", "t3code"])]
        places = {**PLACES, "quickshell:dock": (800, 1010, 320, 70)}
        hits = demo_capture.state_hits("desktop", BAR + dock, places, LAYOUT)
        t3 = [hit for hit in hits if hit["id"].startswith("dock")]
        # The third button at 110,5 in a dock placed at 800,1010: 910,1015 on the screen; the other apps are no hit
        self.assertEqual(t3, [{"id": "dock-t3", "rect": [910, 1015, 45, 45],
                               "label": {"en": "Open T3 Code", "es": "Abrir T3 Code"}}])
        self.assertIs(hits[-1], t3[0], "last, so nothing on the desktop is over it")
        card = demo_capture.state_hits("updates", BAR + CARD + dock, places, LAYOUT)
        self.assertFalse([hit for hit in card if hit["id"].startswith("dock")], "a card over the desktop isn't its state")

    def test_the_right_sidebar_closes_by_its_status_icons_or_beside_it_and_its_power_button_opens_the_session(self):
        hits = {hit["id"]: hit for hit in demo_capture.state_hits("right", BAR + POWER + RAIL, PLACES, LAYOUT)}
        self.assertEqual(set(hits), {"right", "session", "beside", "page-todo", "page-notifications"})
        self.assertEqual(hits["right"]["rect"], [1800, 3, 90, 24])
        self.assertEqual((hits["right"]["to"], hits["right"]["key"]), ("desktop", {"code": "KeyN", "super": True}))
        # The power button at 420,1000 in a sidebar placed at 1460,30: 1880,1030 on the screen
        self.assertEqual((hits["session"]["rect"], hits["session"]["to"]), ([1880, 1030, 30, 30], "session"))
        # Left of the sidebar, from its top down its height
        self.assertEqual(hits["beside"], {"id": "beside", "rect": [0, 30, 1460, 1050], "to": "desktop", "quiet": True})

    def test_the_right_sidebars_pages_lead_to_each_other_and_its_status_icons_still_close_it(self):
        def ways(state, shown):
            return {hit["id"]: hit["to"] for hit in demo_capture.state_hits(state, BAR + POWER + shown, PLACES, LAYOUT)}
        self.assertEqual(ways("todo", RAIL), {"right": "desktop", "page-right": "right", "page-notifications": "notifications",
                                              "session": "session", "beside": "desktop"})
        folded = [{**RAIL[0], "text": "keyboard_arrow_up"}]
        self.assertEqual(ways("notifications", folded), {"right": "desktop", "page-right": "right", "session": "session",
                                                         "beside": "desktop"})

    def test_a_tab_leads_to_its_state_its_own_pill_closes_it_and_no_key_is_twice(self):
        hits = demo_capture.state_hits("music", BAR + TABS + SEGMENTS, PLACES, LAYOUT)
        to = {hit["id"]: hit.get("to") for hit in hits}
        self.assertEqual(to, {"read": "read", "watch": "watch", "music": "desktop", "photos": "photos", "documents": "documents",
                              "home": "home", "github": "github", "tab-documents": "documents",
                              "tab-github": "github", "tab-read": "read", "tab-watch": "watch", "tab-photos": "photos", "tab-home": "home", "tab-server": "server",
                              "section-albums": "albums", "section-sets": "sets", "beside": "desktop"})
        keys = [hit["key"]["code"] for hit in hits if "key" in hit]
        self.assertEqual(len(keys), len(set(keys)), "the site refuses a state with a key twice")
        beside = next(hit for hit in hits if hit["id"] == "beside")
        self.assertEqual(beside["rect"], [570, 30, 1350, 1050], "right of the 570-point sidebar, to the screen's edge")

    def test_the_dj_sets_page_is_a_state_of_the_music_tab_and_its_pill_still_closes_the_sidebar(self):
        music = {hit["id"]: hit.get("to") for hit in demo_capture.state_hits("music", BAR + TABS + SEGMENTS, PLACES, LAYOUT)}
        self.assertEqual(music["section-sets"], "sets")
        sets = {hit["id"]: hit for hit in demo_capture.state_hits("sets", BAR + TABS + SEGMENTS, PLACES, LAYOUT)}
        self.assertEqual((sets["section-playlists"]["to"], sets["section-albums"]["to"]), ("music", "albums"))
        self.assertNotIn("section-sets", sets, "the page it's on is no way to go")
        self.assertEqual(sets["section-playlists"]["rect"], [12, 130, 180, 40])
        self.assertEqual((sets["music"]["to"], sets["tab-read"]["to"]), ("desktop", "read"))
        self.assertNotIn("tab-music", sets, "the tab it's on is no way to go")

    def test_a_card_swallows_a_click_on_it_the_pills_take_theirs_and_a_click_anywhere_else_closes_it(self):
        hits = demo_capture.state_hits("updates", BAR + CARD, PLACES, LAYOUT)
        # The player lets the later of two overlapping hits win: the screen first, the pills over it, the card last
        ids = [hit["id"] for hit in hits]
        self.assertEqual(ids[0], "beside")
        self.assertEqual(ids[-1], "card")
        self.assertEqual(hits[-1], {"id": "card", "rect": [1120, 30, 400, 300], "quiet": True})
        self.assertEqual(hits[0], {"id": "beside", "rect": [0, 0, 1920, 1080], "to": "desktop", "quiet": True})
        to = {hit["id"]: hit.get("to") for hit in hits}
        self.assertEqual((to["updates"], to["homeserver"], to["read"]), ("desktop", "homeserver", "read"))

    def test_the_github_pill_opens_its_tab_and_closes_it_and_the_updates_pill_closes_its_card(self):
        to = {hit["id"]: hit.get("to") for hit in demo_capture.state_hits("github", BAR + TABS, PLACES, LAYOUT)}
        self.assertEqual((to["github"], to["tab-home"]), ("desktop", "home"))
        to = {hit["id"]: hit.get("to") for hit in demo_capture.state_hits("updates", BAR + CARD, PLACES, LAYOUT)}
        self.assertEqual((to["github"], to["updates"]), ("github", "desktop"))
        desktop = {hit["id"]: hit for hit in demo_capture.state_hits("desktop", BAR, PLACES, LAYOUT)}
        self.assertEqual((desktop["github"]["to"], desktop["github"]["rect"]), ("github", [1250, 0, 46, 30]))

    def test_the_date_opens_the_day_the_weather_the_weather_and_each_closes_its_own_card(self):
        def ways(state, shown):
            return {hit["id"]: hit.get("to") for hit in demo_capture.state_hits(state, BAR + shown, PLACES, LAYOUT)}
        desktop = ways("desktop", [])
        self.assertEqual((desktop["today"], desktop["weather"], desktop["right"]), ("today", "weather", "right"))
        self.assertEqual((ways("today", CARD)["today"], ways("today", CARD)["weather"]), ("desktop", "weather"))
        self.assertEqual((ways("weather", CARD)["weather"], ways("weather", CARD)["today"]), ("desktop", "today"))

    def test_the_emoji_picker_closes_by_its_key_or_a_click_outside_it(self):
        picker = [{"type": "SearchWidget", "text": "", "namespace": "quickshell:overview", "rect": [200, 100, 1500, 800]}]
        hits = demo_capture.state_hits("emoji", picker, {**PLACES, "quickshell:overview": (0, 0, 1920, 1080)}, LAYOUT)
        self.assertEqual(hits, [{"id": "beside", "rect": [0, 0, 1920, 1080], "to": "desktop", "quiet": True},
                                {"id": "sheet", "rect": [200, 100, 1500, 800], "quiet": True},
                                {"id": "key-desktop", "key": {"code": "Period", "super": True}, "to": "desktop",
                                 "label": demo_capture.CLOSE}])

    def test_the_desktop_has_keys_for_the_left_sidebar_and_the_emoji_picker_and_none_twice(self):
        hits = demo_capture.state_hits("desktop", BAR, PLACES, LAYOUT)
        keys = {hit["key"]["code"]: hit["to"] for hit in hits if "key" in hit}
        self.assertEqual(keys, {"KeyM": "music", "KeyH": "home", "KeyN": "right", "KeyB": "read",
                                "Period": "emoji"})

    def test_a_control_past_the_screens_edge_is_cut_at_it(self):
        bar = [dict(hit, rect=[1900, 3, 90, 24]) if hit["type"] == "StatusPill" else hit for hit in BAR]
        icons = next(hit for hit in demo_capture.state_hits("desktop", bar, PLACES, LAYOUT) if hit["id"] == "right")
        self.assertEqual(icons["rect"], [1900, 3, 20, 24])

    def test_a_pill_the_shell_no_longer_shows_stops_the_capture(self):
        with self.assertRaises(Refusal):
            demo_capture.state_hits("desktop", [hit for hit in BAR if hit["type"] != "MusicBar"], PLACES, LAYOUT)


class CursorTest(unittest.TestCase):
    """The pointer's shape on a hit is the one the shell's item sets there (DemoProbe's `cursor`): the hand, the
    player's own, is left out."""
    ROWS = [{"type": "StateSurface", "text": "Dune", "namespace": "quickshell:sidebarLeft", "rect": [12, 300, 120, 180],
             "radius": 12, "cursor": "hand"},
            {"type": "StateSurface", "text": "Shelf", "namespace": "quickshell:sidebarLeft", "rect": [140, 300, 120, 180],
             "radius": 12, "cursor": "arrow"}]
    FIELD = [{"type": "ToolbarTextField", "text": "", "namespace": "quickshell:sidebarLeft", "rect": [12, 50, 540, 40],
              "cursor": "text"}]

    def test_a_row_that_sets_another_shape_says_so_and_a_hand_is_left_out(self):
        hits = {hit["id"]: hit for hit in demo_capture.state_hits("music", BAR + TABS + SEGMENTS + self.ROWS, PLACES,
                                                                   LAYOUT)}
        self.assertEqual(hits["row-shelf"]["cursor"], "arrow")
        self.assertNotIn("cursor", hits["row-dune"])

    def test_a_search_field_is_a_quiet_text_hit_under_the_rows(self):
        hits = demo_capture.state_hits("music", BAR + TABS + SEGMENTS + self.ROWS + self.FIELD, PLACES, LAYOUT)
        ids = [hit["id"] for hit in hits]
        field = hits[ids.index("field-1")]
        self.assertEqual(field, {"id": "field-1", "rect": [12, 80, 540, 40], "quiet": True, "cursor": "text"})
        self.assertLess(ids.index("field-1"), ids.index("row-dune"), "a button in the field is over it")


PROBE = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    Item {
        id: scene
        width: 600; height: 400
        RippleButton { id: button; x: 10; y: 10; width: 120; height: 40; buttonText: "Play" }
        ToolbarTabButton { id: tab; x: 150; y: 10; width: 120; height: 40; text: "Read" }
        ToolbarTextField { id: field; x: 10; y: 100; width: 300; height: 40 }
        Item { // A holder of no size, its child placed beside it
            x: 10; y: 200
            RippleButton { width: 80; height: 40 }
        }
        Rectangle { id: plain; x: 400; y: 200; width: 100; height: 100 }
    }
    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            const at = (item, dx = 0, dy = 0) => DemoProbe.cursorAt(scene, {contentItem: scene}, item.x + item.width / 2 + dx,
                item.y + item.height / 2 + dy);
            console.log("TEST cursors: " + JSON.stringify({button: at(button), tab: at(tab), field: at(field),
                held: DemoProbe.cursorAt(scene, {contentItem: scene}, 50, 220), plain: at(plain)}));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ProbeCursorTest(ShellHarnessTest):
    """DemoProbe's cursor at a point, from the shell's own controls: a button's hand lives on a MouseArea beside its
    background, which Qt paints under it though it comes last, and a holder of no size still holds what it places."""
    SHELL = PROBE

    def run_once(self):
        type(self).cursors = json.loads(self.run_harness()['cursors'])

    def test_buttons_and_tabs_show_the_hand_a_field_the_i_beam_and_plain_ground_nothing(self):
        self.assertEqual(self.cursors, {"button": "hand", "tab": "hand", "field": "text", "held": "hand", "plain": ""})


class PanelTest(unittest.TestCase):
    """A state's panel is what changed from the desktop inside its window, shadow and all, not the window's empty
    margin; a sidebar slides from its edge, a card grows from its pill."""
    def setUp(self):
        if not shutil.which("magick"):
            self.skipTest("ImageMagick is needed to draw the stills")
        self.raw = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.raw)
        (self.raw / "day").mkdir()
        self.desktop = [{"id": "updates", "rect": [1700, 0, 40, 30], "to": "updates"},
                        {"id": "today", "rect": [1440, 0, 50, 30], "shape": [1445, 3, 40, 24], "to": "today"}]

    def draw(self, state, box):
        """The desktop's still and the state's at 192x108 px (a 0.1 scale), the state's with a box drawn."""
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", str(self.raw / "day/desktop.png")], check=True)
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", "-fill", "#e0e0e0", "-draw", "rectangle " + box,
                        str(self.raw / f"day/{state}.png")], check=True)
        place = demo_capture.STATES[state][2]
        return demo_capture.state_panel(state, PLACES[place], self.desktop, self.raw, ["day"], LAYOUT, 0.1)

    def test_a_sidebar_is_the_card_drawn_in_its_window_and_slides_from_its_edge(self):
        # The window is 0,30 570x1050 points; the card in it 10,40 to 49,99 px, so 100,400 to 500,1000 points
        self.assertEqual(self.draw("music", "10,40 49,99"), {"rect": [100, 400, 400, 600], "slide": "left"})

    def test_a_card_grows_from_the_middle_of_its_pills_light_on_its_top_edge(self):
        panel = self.draw("today", "112,4 151,33")  # 1120,40 to 1520,340 points, inside its window
        self.assertEqual(panel, {"rect": [1120, 40, 400, 300], "origin": [1465, 40]})

    def test_what_changed_outside_its_window_is_no_part_of_it(self):
        # A pill lit in the bar (y under 30 points) as the right sidebar (1460,30 460x1050) opens
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", str(self.raw / "day/desktop.png")], check=True)
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", "-fill", "#e0e0e0", "-draw", "rectangle 150,0 159,2",
                        "-draw", "rectangle 150,10 189,99", str(self.raw / "day/right.png")], check=True)
        panel = demo_capture.state_panel("right", PLACES["quickshell:sidebarRight"], self.desktop, self.raw, ["day"],
                                         LAYOUT, 0.1)
        self.assertEqual(panel, {"rect": [1500, 100, 400, 900], "slide": "right"})


class PagesTest(unittest.TestCase):
    """The left sidebar's tabs are one panel with one page below their row, so the player slides from tab to tab; DJ
    sets, a page within Music, has the smaller page that changes from Music's, so it fades."""
    def test_the_tabs_share_a_rect_and_a_page_and_a_page_within_a_tab_is_what_changed(self):
        if not shutil.which("magick"):
            self.skipTest("ImageMagick is needed to draw the stills")
        raw = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, raw)
        (raw / "day").mkdir()
        # At a 0.1 scale: Music's page, and DJ sets' with a list from 100,600 to 400,900 points changed in it
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", str(raw / "day/music.png")], check=True)
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", "-fill", "#e0e0e0", "-draw", "rectangle 10,60 39,89",
                        str(raw / "day/sets.png")], check=True)
        tabs = [{"id": "tab-read", "rect": [12, 42, 129, 27], "to": "read"}]
        states = {state: {"panel": {"rect": rect, "slide": "left"}, "hits": tabs}
                  for state, rect in (("read", [0, 30, 560, 1040]), ("watch", [0, 30, 570, 1050]),
                                      ("music", [0, 30, 570, 1050]), ("sets", [0, 30, 570, 1050]),
                                      ("photos", [0, 30, 570, 1050]), ("home", [0, 30, 570, 1050]))}
        demo_capture.sidebar_pages(states, raw, ["day"], 0.1)
        self.assertEqual({tuple(states[s]["panel"]["rect"]) for s in states}, {(0, 30, 570, 1050)})
        self.assertEqual(states["read"]["panel"]["page"], [0, 69, 570, 1011], "below the tabs' row, to its bottom")
        self.assertEqual(states["music"]["panel"]["page"], states["home"]["panel"]["page"])
        self.assertEqual(states["sets"]["panel"]["page"], [100, 600, 300, 300])

    def test_the_right_sidebars_pages_share_a_rect_and_each_fades_what_changed(self):
        if not shutil.which("magick"):
            self.skipTest("ImageMagick is needed to draw the stills")
        raw = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, raw)
        (raw / "day").mkdir()
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", str(raw / "day/right.png")], check=True)
        subprocess.run(["magick", "-size", "192x108", "xc:#303030", "-fill", "#e0e0e0", "-draw", "rectangle 150,60 179,89",
                        str(raw / "day/todo.png")], check=True)
        states = {state: {"panel": {"rect": [1400, y, 520, 1080 - y], "slide": "right"}} for state, y in (("right", 48), ("todo", 50))}
        demo_capture.right_pages(states, raw, ["day"], 0.1)
        self.assertEqual(states["right"]["panel"], {"rect": [1400, 48, 520, 1032], "slide": "right", "page": [1400, 48, 520, 1032]})
        self.assertEqual(states["todo"]["panel"], {"rect": [1400, 48, 520, 1032], "slide": "right", "page": [1500, 600, 300, 300]})


class NightTest(unittest.TestCase):
    def test_the_night_wallpaper_is_bluer_and_dimmer_than_the_day_but_not_near_black(self):
        if not shutil.which("magick"):
            self.skipTest("ImageMagick is needed to make the wallpaper")
        with tempfile.TemporaryDirectory() as temp:
            light = {}
            for night in (False, True):
                dest = Path(temp) / f"{night}.png"
                demo.wallpaper_image(demo.WALLPAPER, 480, 270, night, dest)
                out = subprocess.run(["magick", str(dest), "-alpha", "off", "(", "+clone", "-colorspace", "gray",
                                      "-format", "%[fx:mean] ", "-write", "info:", "+delete", ")", "-format",
                                      "%[fx:mean.b-mean.r]", "info:"], capture_output=True, text=True, check=True)
                light[night] = tuple(map(float, out.stdout.split()))
        ratio = light[True][0] / light[False][0]
        # The night at half the day's light was too dark to read
        self.assertTrue(0.55 <= ratio <= 0.8, f"the night has {ratio:.2f} of the day's light")
        self.assertGreater(light[True][1], 0.02, "the night is no bluer than red")


class SchemeTest(unittest.TestCase):
    """The demo's colours are the shell's own for that wallpaper: its script says which scheme."""

    SAYS = """#!/bin/sh
case "$1 $2" in *"/scripts/colors/scheme_for_image.py /"*"/wallpaper.png") echo SCHEME;; esac
"""
    MATUGEN = """#!/bin/sh
echo "$@" > "$(dirname "$0")/asked"
echo '{}' > "$(sed -n "s/^output_path = '\\(.*\\)'/\\1/p" "$4")"
"""

    def asked(self, venv=None, system=None):
        """What matugen is asked for a wallpaper, where the shell's venv and the system's Python say these."""
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            for path, text in (("venv/bin/python", venv), ("bin/python3", system or "#!/bin/sh\nexit 1\n"),
                               ("bin/matugen", self.MATUGEN)):
                if text:
                    (temp / path).parent.mkdir(parents=True, exist_ok=True)
                    (temp / path).write_text(text)
                    (temp / path).chmod(0o755)
            with mock.patch.dict(os.environ, {"ILLOGICAL_IMPULSE_VIRTUAL_ENV": f"{temp}/venv",
                                              "PATH": f"{temp}/bin:{os.environ['PATH']}"}), \
                    mock.patch.object(demo, "WORK", temp / "work"), mock.patch.object(demo, "wallpaper_image"):
                demo.theme("/a/picture.png", 1920, 1080, False)
            return (temp / "bin/asked").read_text()

    def test_it_is_what_the_shells_script_says_of_the_image(self):
        self.assertIn("--type scheme-neutral ", self.asked(venv=self.SAYS.replace("SCHEME", "scheme-neutral")))

    def test_without_the_shells_venv_the_systems_python_says_it(self):
        self.assertIn("--type scheme-neutral ", self.asked(system=self.SAYS.replace("SCHEME", "scheme-neutral")))

    def test_where_no_python_can_say_it_is_the_scripts_own_fallback(self):
        self.assertIn("--type scheme-tonal-spot ", self.asked())


class MotionTest(unittest.TestCase):
    def test_a_clip_is_cut_to_where_it_moves(self):
        if not shutil.which("ffmpeg"):
            self.skipTest("ffmpeg is needed to make the clip")
        with tempfile.TemporaryDirectory() as temp:
            clip = Path(temp) / "move.mkv"
            # Two seconds at 60 frames a second, still but for a box that crosses it from 1.0 s to 1.3 s
            scene = ("color=black:s=320x180:r=60:d=2[still];color=white:s=60x60:r=60:d=2[box];"
                     "[still][box]overlay=x='(t-1)*800':y=60:enable='between(t,1,1.3)'")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", scene, "-c:v", "libx264", "-qp", "0",
                            str(clip)], check=True)
            start, end = demo_capture.motion(clip, margin=0.1)
            self.assertAlmostEqual(start, 0.9, delta=0.05)
            self.assertAlmostEqual(end, 1.42, delta=0.05)


class LeakTest(unittest.TestCase):
    """A hover's crop may hold no text (an emoji's cell), and reads as clean; a still that reads as nothing is
    still an error, and a crop's text is read as closely as a still's."""
    def setUp(self):
        if not all(map(shutil.which, ("tesseract", "magick", "fc-match"))):
            self.skipTest("tesseract, ImageMagick and fontconfig are needed to draw and read a shot")
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp)

    def shot(self, name, text=""):
        path = self.temp / name
        font = subprocess.run(["fc-match", "-f", "%{file}", "sans"], capture_output=True, text=True).stdout
        draw = ["-font", font, "-pointsize", "48", "-annotate", "+20+70", text] if text else []
        subprocess.run(["magick", "-size", "600x110", "xc:white", *draw, str(path)], check=True)
        return path

    def test_a_crop_with_no_text_is_clean_and_a_still_with_none_is_not(self):
        crop, still = self.shot("emoji.hover-1-2.png"), self.shot("emoji.png")
        self.assertEqual(demo.leaks([crop], {"Zorblax42": "a host"}, blank={crop}), [])
        with self.assertRaises(demo.OcrError):
            demo.leaks([still], {"Zorblax42": "a host"}, blank={crop})

    def test_a_term_in_a_crop_is_still_found(self):
        crop = self.shot("read.hover-1-2.png", "Zorblax42")
        self.assertEqual(demo.leaks([crop], {"Zorblax42": "a host"}, blank={crop}),
                         [{"shot": crop.name, "term": "a host"}])


class HoverCardTest(unittest.TestCase):
    """A row's hover is a card only where it is more than the player's own state layer, and all of it was shot."""
    def setUp(self):
        if not shutil.which("magick"):
            self.skipTest("ImageMagick is needed to draw the frames")
        self.temp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.temp)
        self.still = self.temp / "still.png"
        subprocess.run(["magick", "-size", "200x200", "xc:#202020", str(self.still)], check=True)

    def card(self, plate):
        """The hover of a row at 80,80 40x40, shot in the region 50,50 100x100, with a light plate drawn there."""
        shot = self.temp / "shot.png"
        subprocess.run(["magick", str(self.still), "-crop", "100x100+50+50", "+repage", "-fill", "#606060", "-draw",
                        "rectangle " + plate, str(shot)], check=True)
        return demo_capture.hover_card(self.still, shot, (50, 50, 100, 100), (80, 80, 40, 40), 8, "#e6e1e1", 1,
                                       self.temp, (200, 200))

    def test_a_plate_round_the_row_inside_the_shot_is_a_card(self):
        self.assertEqual(self.card("20,20 79,79"), (70, 70, 60, 60))

    def test_a_plate_past_the_shot_is_no_card(self):
        self.assertIs(self.card("0,20 99,79"), False)


class RefusalTest(unittest.TestCase):
    def dots(self, *args):
        return subprocess.run([str(REPO / "bin/dots"), "demo", "capture", *args, "--json"], capture_output=True,
                              text=True, timeout=60)

    def test_a_dry_run_says_the_layout_and_both_moods(self):
        r = self.dots(str(Path.home() / ".cache/dots-demo-test-capture"), "--dry-run")
        plan = json.loads(r.stdout)
        self.assertEqual((r.returncode, plan["size"], plan["layout"], plan["moods"]),
                         (0, [3840, 2160], [1920, 1080], ["day", "night"]), r.stdout + r.stderr)

    def test_a_size_the_site_cant_show_a_scale_hyprland_wont_take_or_a_folder_the_next_run_empties_is_refused(self):
        for args in (["--size", "1920x1200"], ["--scale", "3"], ["--scale", "1.7"]):
            r = self.dots(str(Path.home() / ".cache/dots-demo-test-capture"), *args, "--dry-run")
            self.assertEqual(r.returncode, 2, (args, r.stdout))
        r = self.dots(str(Path.home() / ".cache/dots-demo/capture"), "--dry-run")
        self.assertEqual(r.returncode, 2, r.stdout)


if __name__ == "__main__":
    unittest.main()
