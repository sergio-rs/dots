"""Real windows for a take whose moves start with `windows`: Kitty, cava and fastfetch in the sandbox, set up as the
desktop sets them up, as slow as the shell, and with nothing of this machine's in what they print."""
import shutil

FISH = """# This file contains fish universal variable definitions.
# VERSION: 3.0
SETUVAR __fish_initialized:4300
SETUVAR fish_autosuggestion_enabled:0
"""
CAVA = """[general]
framerate = 60
bars = 0
bar_width = 3
bar_spacing = 2
[input]
method = fifo
source = {fifo}
sample_rate = 44100
sample_bits = 16
[output]
method = noncurses
[color]
gradient = 1
gradient_color_1 = '#6f86c9'
gradient_color_2 = '#a9b8ef'
gradient_color_3 = '#f3b3cf'
[smoothing]
noise_reduction = 92
"""
FASTFETCH = """{"logo": {"source": "arch_small", "padding": {"top": 1, "left": 2, "right": 4}},
"display": {"separator": "  "}, "modules": ["break",
{"type": "custom", "format": "{#1}user@desk"}, {"type": "custom", "format": "---------"},
{"type": "custom", "key": "os", "format": "Arch Linux"}, {"type": "wm", "key": "wm"},
{"type": "custom", "key": "bar", "format": "Quickshell"}, {"type": "terminal", "key": "term"},
{"type": "shell", "key": "shell"}, "break", "colors"]}
"""


def add(work, home, dots, here, colours, slow):
    """Into the sandbox at WORK, whose home is mounted over HOME: DOTS is the checkout's .config, COLOURS the folder
    with the terminal's generated colours (kitty-theme.conf, sequences.txt)."""
    config, run, fifo = work / "home/.config", work / "run", home / ".cache/cava.fifo"
    for name in ("kitty", "fish"):
        shutil.copytree(dots / name, config / name)
    shutil.copy(dots / "starship.toml", config)
    (config / "fish/fish_variables").write_text(FISH)
    generated = work / "home/.local/state/quickshell/user/generated/terminal"
    generated.mkdir(parents=True)
    for name in ("kitty-theme.conf", "sequences.txt"):
        shutil.copy(colours / name, generated)
    kitty = run / "bin/kitty"
    kitty.write_text("#!/bin/sh\nexec env -u DEMO_FAKETIME LD_PRELOAD=/usr/lib/faketime/libfaketime.so.1 "
                     f"FAKETIME='+0 x{1 / slow}' /usr/bin/kitty \"$@\"\n")
    kitty.chmod(0o755)
    with (config / "kitty/kitty.conf").open("a") as conf:
        conf.write("\nupdate_check_interval 0\ncursor_blink_interval 0\ncursor_trail 0\nbackground_opacity 1\nfont_size 24\n")
    for name, text in (("cava/config", CAVA.format(fifo=fifo)), ("fastfetch/config.jsonc", FASTFETCH)):
        (config / name).parent.mkdir()
        (config / name).write_text(text)
    shutil.copy(here / "tone.py", run / "tone.py")
    with (config / "hypr/demo.lua").open("a") as lua:
        lua.write("\nhl.config({ decoration = { dim_strength = 0.3 } })\n"
                  'hl.on("hyprland.start", function () '
                  f'hl.exec_cmd("/usr/bin/python3 $XDG_RUNTIME_DIR/tone.py {fifo} {slow}") end)\n')
