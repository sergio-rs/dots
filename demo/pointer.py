"""The sandbox's pointer and keys (demo/sandbox.sh starts it): a virtual pointer (wlr-virtual-pointer-unstable-v1) on
the sandbox's own Hyprland, which has no input device of its own, so the shell sees a pointer resting on a control and
draws its hover, as a visitor's would. It speaks Wayland's wire protocol itself, on the sandbox's WAYLAND_DISPLAY only:
the sandbox hides every other socket. It reads lines from a FIFO and answers each on stdout once the compositor has
taken it. A line is `X Y` (the layout's points), or steps set apart by `;`, run in order with nothing between them but
what a `wait` asks for, so a double click or a click 80 ms into a card's entrance is timed here and not by a shell:

    X Y | move X Y          the pointer there
    down|up|click [BUTTON]  left (the default), right, middle or back; click is a press and its release
    scroll NOTCHES          the wheel, down for a positive count
    key NAME                a press and its release (keydown, keyup for one half): Escape, Return, Tab, Up, Down, Left,
                            Right, Home, End, PageUp, PageDown, BackSpace, Delete, space, a letter or a digit
    combo super+shift+left  a key (or wheelup, wheeldown) with others held (super, shift, alt, ctrl), or those alone
    type TEXT               its letters, digits and spaces, one key each
    wait MS

The keys are a virtual keyboard's (virtual-keyboard-unstable-v1), made at the first one asked for, on xkbcommon's
default keymap (`xkbcli compile-keymap`).

    pointer.py FIFO WIDTH HEIGHT
"""
import array
import os
import socket
import struct
import subprocess
import sys
import time


class Wayland:
    def __init__(self):
        path = os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ["WAYLAND_DISPLAY"])
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(path)
        self.next_id = 2  # 1 is wl_display
        self.buffer = b""
        self.globals = {}

    def new_id(self):
        self.next_id += 1
        return self.next_id - 1

    def send(self, obj, opcode, payload=b""):
        self.sock.sendall(struct.pack("<II", obj, (8 + len(payload)) << 16 | opcode) + payload)

    @staticmethod
    def string(text):
        data = text.encode() + b"\0"
        return struct.pack("<I", len(data)) + data + b"\0" * (-len(data) % 4)

    def events(self):
        while True:
            while len(self.buffer) >= 8:
                obj, word = struct.unpack("<II", self.buffer[:8])
                size = word >> 16
                if len(self.buffer) < size:
                    break
                payload, self.buffer = self.buffer[8:size], self.buffer[size:]
                yield obj, word & 0xFFFF, payload
            data = self.sock.recv(65536)
            if not data:
                raise SystemExit("the compositor closed the connection")
            self.buffer += data

    def roundtrip(self, registry=None):
        """wl_display.sync, reading events (the registry's globals, an error) until its callback is done."""
        callback = self.new_id()
        self.send(1, 0, struct.pack("<I", callback))
        for obj, opcode, payload in self.events():
            if obj == 1 and opcode == 0:  # wl_display.error
                code = struct.unpack("<I", payload[4:8])[0]
                length = struct.unpack("<I", payload[8:12])[0]
                raise SystemExit(f"Wayland error {code}: {payload[12:12 + length - 1].decode()}")
            if obj == registry and opcode == 0:  # wl_registry.global
                name, length = struct.unpack("<II", payload[:8])
                interface = payload[8:8 + length - 1].decode()
                version = struct.unpack("<I", payload[8 + length + (-length % 4):][:4])[0]
                self.globals[interface] = (name, version)
            if obj == callback and opcode == 0:  # wl_callback.done
                return

    def bind(self, registry, interface, version):
        name, offered = self.globals[interface]
        obj = self.new_id()
        self.send(registry, 0, struct.pack("<I", name) + self.string(interface)
                  + struct.pack("<II", min(version, offered), obj))
        return obj


def main():
    fifo, width, height = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    wl = Wayland()
    registry = wl.new_id()
    wl.send(1, 1, struct.pack("<I", registry))  # wl_display.get_registry
    wl.roundtrip(registry)
    if "zwlr_virtual_pointer_manager_v1" not in wl.globals:
        raise SystemExit("the compositor has no virtual pointers")
    manager = wl.bind(registry, "zwlr_virtual_pointer_manager_v1", 1)
    pointer = wl.new_id()
    wl.send(manager, 0, struct.pack("<II", 0, pointer))  # create_virtual_pointer, on the default seat
    wl.roundtrip()
    print("ready", flush=True)
    scale = 8  # Eighths of a point, so a control's middle lands where it is

    def now():
        return int(time.monotonic() * 1000) & 0xFFFFFFFF

    def move(x, y):
        x, y = min(x, width - 0.5), min(y, height - 0.5)
        wl.send(pointer, 1, struct.pack("<IIIII", now(), round(x * scale), round(y * scale), width * scale,
                                        height * scale))  # motion_absolute
        wl.send(pointer, 4)  # frame

    def button(name, pressed):
        wl.send(pointer, 2, struct.pack("<III", now(), BUTTONS[name], int(pressed)))
        wl.send(pointer, 4)

    def scroll(notches):
        wl.send(pointer, 5, struct.pack("<I", 0))  # axis_source: the wheel
        wl.send(pointer, 7, struct.pack("<IIii", now(), 0, round(notches * 15 * 256), notches))  # axis_discrete, vertical
        wl.send(pointer, 4)

    keyboard = []

    def key(name, pressed):
        if not keyboard:
            keyboard.append(virtual_keyboard(wl, registry))
        wl.send(keyboard[0], 1, struct.pack("<III", now(), KEYS[name.lower()], int(pressed)))

    def combo(names):
        held = 0
        chord = [name for name in names if name in MODIFIERS]
        for name, pressed in [(n, True) for n in chord] + [(n, False) for n in names if n not in MODIFIERS] \
                + [(n, False) for n in reversed(chord)]:
            if name in ("wheelup", "wheeldown"):
                scroll(1 if name == "wheeldown" else -1)
                wl.roundtrip()
                time.sleep(0.03)
                continue
            if name not in MODIFIERS:
                key(name, True)
                wl.roundtrip()
                time.sleep(0.03)
                key(name, False)
                continue
            key(name, pressed)
            held ^= MODIFIERS[name]
            wl.send(keyboard[0], 2, struct.pack("<IIII", held, 0, 0, 0))  # modifiers
            wl.roundtrip()
            time.sleep(0.03)

    def step(words):
        verb, rest = words[0], words[1:]
        if verb == "wait":
            wl.roundtrip()  # What came before is with the compositor before the wait starts
            time.sleep(float(rest[0]) / 1000)
        elif verb in ("down", "up"):
            button(rest[0] if rest else "left", verb == "down")
        elif verb == "click":
            button(rest[0] if rest else "left", True)
            button(rest[0] if rest else "left", False)
        elif verb == "scroll":
            scroll(int(rest[0]))
        elif verb in ("key", "keydown", "keyup"):
            if verb != "keyup":
                key(rest[0], True)
            if verb != "keydown":
                key(rest[0], False)
        elif verb == "combo":
            combo(rest[0].split("+"))
        elif verb == "type":
            for letter in " ".join(rest):
                key("space" if letter == " " else letter, True)
                key("space" if letter == " " else letter, False)
        else:
            move(*map(float, rest if verb == "move" else words))

    while True:
        with open(fifo) as lines:  # Opened again each time a writer closes it
            for line in lines:
                if not line.strip():
                    continue
                try:
                    for words in (part.split() for part in line.split(";")):
                        if words:
                            step(words)
                except (KeyError, ValueError, IndexError) as error:  # A step it doesn't know: said, and the next line read
                    print("error", line.strip(), repr(error), flush=True)
                    continue
                wl.roundtrip()
                print("done" if ";" in line or line.split()[0].isalpha() else "moved", line.strip(), flush=True)


# linux/input-event-codes.h
BUTTONS = {"left": 0x110, "right": 0x111, "middle": 0x112, "back": 0x113}
KEYS = {"escape": 1, "f1": 59, "backspace": 14, "tab": 15, "return": 28, "space": 57, "home": 102, "up": 103, "left": 105,
        "right": 106, "end": 107, "pageup": 104, "pagedown": 109, "down": 108, "delete": 111, "slash": 53, "super": 125, "shift": 42, "alt": 56, "ctrl": 29,
        **{letter: code for row, first in (("1234567890", 2), ("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44))
           for code, letter in enumerate(row, first)}}
MODIFIERS = {"shift": 1, "ctrl": 4, "alt": 8, "super": 64}  # Their bits in xkb's modifier mask


def virtual_keyboard(wl, registry):
    """A keyboard on the default seat, its keymap xkbcommon's default, handed over as a file (keymap takes an fd)."""
    for interface in ("wl_seat", "zwp_virtual_keyboard_manager_v1"):
        if interface not in wl.globals:
            raise SystemExit(f"the compositor has no {interface}")
    seat = wl.bind(registry, "wl_seat", 1)
    manager = wl.bind(registry, "zwp_virtual_keyboard_manager_v1", 1)
    keyboard = wl.new_id()
    wl.send(manager, 0, struct.pack("<II", seat, keyboard))  # create_virtual_keyboard
    keymap = subprocess.run(["xkbcli", "compile-keymap"], capture_output=True, check=True).stdout + b"\0"
    fd = os.memfd_create("keymap")
    os.write(fd, keymap)
    payload = struct.pack("<II", 1, len(keymap))  # keymap: xkb_v1, its size
    wl.sock.sendmsg([struct.pack("<II", keyboard, (8 + len(payload)) << 16 | 0) + payload],
                    [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [fd]))])
    os.close(fd)
    wl.roundtrip()
    return keyboard


if __name__ == "__main__":
    main()
