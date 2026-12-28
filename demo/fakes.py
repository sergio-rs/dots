"""bin/dots demo's stand-ins for what the shell reads over D-Bus from the machine, all invented, inside the sandbox
(demo/sandbox.sh starts it): a music player playing a song of the demo's library (MPRIS, on the session bus), and on
a system bus of the sandbox's own a laptop battery (UPower) and a pair of headphones connected over Bluetooth (BlueZ).
It needs dbus-next, from the venv cli/demo.py makes in ~/.cache.
Run as: python fakes.py COVER_URL [LIBRARY_FOLDER]: an own library's song and cover in place of the demo's"""
import asyncio
import json
import sys

from dbus_next import BusType, PropertyAccess, Variant
from dbus_next.aio import MessageBus
from dbus_next.service import ServiceInterface, dbus_property, method

READ = PropertyAccess.READ
SONG = {"title": "Harbour Mouth", "artist": "Harbour Lights", "album": "Low Tide Signals", "seconds": 245}
POSITION = 72  # 1:12 into it


class MediaPlayer(ServiceInterface):
    def __init__(self):
        super().__init__("org.mpris.MediaPlayer2")

    @dbus_property(access=READ)
    def Identity(self) -> "s":
        return "Music"

    @dbus_property(access=READ)
    def DesktopEntry(self) -> "s":
        return "music"

    @dbus_property(access=READ)
    def CanQuit(self) -> "b":
        return False

    @dbus_property(access=READ)
    def CanRaise(self) -> "b":
        return False

    @dbus_property(access=READ)
    def HasTrackList(self) -> "b":
        return False

    @dbus_property(access=READ)
    def SupportedUriSchemes(self) -> "as":
        return []

    @dbus_property(access=READ)
    def SupportedMimeTypes(self) -> "as":
        return []


class Player(ServiceInterface):
    def __init__(self, cover):
        super().__init__("org.mpris.MediaPlayer2.Player")
        self.cover = cover

    @dbus_property(access=READ)
    def PlaybackStatus(self) -> "s":
        return "Playing"

    @dbus_property(access=READ)
    def Metadata(self) -> "a{sv}":
        return {"mpris:trackid": Variant("o", "/demo/track/1"), "xesam:title": Variant("s", SONG["title"]),
                "xesam:artist": Variant("as", [SONG["artist"]]), "xesam:album": Variant("s", SONG["album"]),
                "mpris:length": Variant("x", SONG["seconds"] * 1_000_000), "mpris:artUrl": Variant("s", self.cover)}

    @dbus_property(access=READ)
    def Position(self) -> "x":
        return POSITION * 1_000_000

    @dbus_property(access=READ)
    def Rate(self) -> "d":
        return 1.0

    @dbus_property(access=READ)
    def Volume(self) -> "d":
        return 0.7

    @dbus_property(access=READ)
    def LoopStatus(self) -> "s":
        return "None"

    @dbus_property(access=READ)
    def Shuffle(self) -> "b":
        return False

    @dbus_property(access=READ)
    def MinimumRate(self) -> "d":
        return 1.0

    @dbus_property(access=READ)
    def MaximumRate(self) -> "d":
        return 1.0

    @dbus_property(access=READ)
    def CanGoNext(self) -> "b":
        return True

    @dbus_property(access=READ)
    def CanGoPrevious(self) -> "b":
        return True

    @dbus_property(access=READ)
    def CanPlay(self) -> "b":
        return True

    @dbus_property(access=READ)
    def CanPause(self) -> "b":
        return True

    @dbus_property(access=READ)
    def CanSeek(self) -> "b":
        return True

    @dbus_property(access=READ)
    def CanControl(self) -> "b":
        return True

    # A visitor can't press them: they do nothing
    @method()
    def Play(self):
        pass

    @method()
    def Pause(self):
        pass

    @method()
    def PlayPause(self):
        pass

    @method()
    def Next(self):
        pass

    @method()
    def Previous(self):
        pass


class UPower(ServiceInterface):
    def __init__(self):
        super().__init__("org.freedesktop.UPower")

    @method()
    def EnumerateDevices(self) -> "ao":
        return ["/org/freedesktop/UPower/devices/battery_BAT0"]

    @method()
    def GetDisplayDevice(self) -> "o":
        return "/org/freedesktop/UPower/devices/DisplayDevice"

    @method()
    def GetCriticalAction(self) -> "s":
        return "HybridSleep"

    @dbus_property(access=READ)
    def DaemonVersion(self) -> "s":
        return "1.90"

    @dbus_property(access=READ)
    def OnBattery(self) -> "b":
        return True

    @dbus_property(access=READ)
    def LidIsPresent(self) -> "b":
        return True

    @dbus_property(access=READ)
    def LidIsClosed(self) -> "b":
        return False


class Battery(ServiceInterface):
    """A laptop battery three quarters full, on its way down."""

    def __init__(self, native_path):
        super().__init__("org.freedesktop.UPower.Device")
        self.native_path = native_path

    @dbus_property(access=READ)
    def NativePath(self) -> "s":
        return self.native_path

    @dbus_property(access=READ)
    def Vendor(self) -> "s":
        return ""

    @dbus_property(access=READ)
    def Model(self) -> "s":
        return ""

    @dbus_property(access=READ)
    def Serial(self) -> "s":
        return ""

    @dbus_property(access=READ)
    def Type(self) -> "u":
        return 2  # Battery

    @dbus_property(access=READ)
    def PowerSupply(self) -> "b":
        return True

    @dbus_property(access=READ)
    def IsPresent(self) -> "b":
        return True

    @dbus_property(access=READ)
    def IsRechargeable(self) -> "b":
        return True

    @dbus_property(access=READ)
    def State(self) -> "u":
        return 2  # Discharging

    @dbus_property(access=READ)
    def Percentage(self) -> "d":
        return 76.0

    @dbus_property(access=READ)
    def Energy(self) -> "d":
        return 42.6

    @dbus_property(access=READ)
    def EnergyFull(self) -> "d":
        return 56.0

    @dbus_property(access=READ)
    def EnergyFullDesign(self) -> "d":
        return 60.0

    @dbus_property(access=READ)
    def EnergyRate(self) -> "d":
        return 11.6

    @dbus_property(access=READ)
    def TimeToEmpty(self) -> "x":
        return 3 * 3600 + 40 * 60

    @dbus_property(access=READ)
    def TimeToFull(self) -> "x":
        return 0

    @dbus_property(access=READ)
    def Capacity(self) -> "d":
        return 93.3

    @dbus_property(access=READ)
    def IconName(self) -> "s":
        return "battery-good-symbolic"

    @dbus_property(access=READ)
    def WarningLevel(self) -> "u":
        return 1  # None

    @dbus_property(access=READ)
    def BatteryLevel(self) -> "u":
        return 1  # None: a percentage instead

    @dbus_property(access=READ)
    def Technology(self) -> "u":
        return 1  # Lithium ion


class Adapter(ServiceInterface):
    def __init__(self):
        super().__init__("org.bluez.Adapter1")

    @dbus_property(access=READ)
    def Address(self) -> "s":
        return "00:00:5E:00:53:01"  # From the range kept for documentation (RFC 7042)

    @dbus_property(access=READ)
    def Name(self) -> "s":
        return "desk"

    @dbus_property(access=READ)
    def Alias(self) -> "s":
        return "desk"

    @dbus_property(access=READ)
    def Powered(self) -> "b":
        return True

    @dbus_property(access=READ)
    def PowerState(self) -> "s":
        return "on"

    @dbus_property(access=READ)
    def Discoverable(self) -> "b":
        return False

    @dbus_property(access=READ)
    def Pairable(self) -> "b":
        return True

    @dbus_property(access=READ)
    def Discovering(self) -> "b":
        return False

    @method()
    def StartDiscovery(self):
        pass

    @method()
    def StopDiscovery(self):
        pass


class Device(ServiceInterface):
    def __init__(self):
        super().__init__("org.bluez.Device1")

    @dbus_property(access=READ)
    def Address(self) -> "s":
        return "00:00:5E:00:53:02"

    @dbus_property(access=READ)
    def Name(self) -> "s":
        return "Headphones"

    @dbus_property(access=READ)
    def Alias(self) -> "s":
        return "Headphones"

    @dbus_property(access=READ)
    def Icon(self) -> "s":
        return "audio-headphones"

    @dbus_property(access=READ)
    def Adapter(self) -> "o":
        return "/org/bluez/hci0"

    @dbus_property(access=READ)
    def Paired(self) -> "b":
        return True

    @dbus_property(access=READ)
    def Bonded(self) -> "b":
        return True

    @dbus_property(access=READ)
    def Trusted(self) -> "b":
        return True

    @dbus_property(access=READ)
    def Blocked(self) -> "b":
        return False

    @dbus_property(access=READ)
    def Connected(self) -> "b":
        return True

    @method()
    def Connect(self):
        pass

    @method()
    def Disconnect(self):
        pass


class DeviceBattery(ServiceInterface):
    def __init__(self):
        super().__init__("org.bluez.Battery1")

    @dbus_property(access=READ)
    def Percentage(self) -> "y":
        return 80


async def main(cover):
    session = await MessageBus(bus_type=BusType.SESSION).connect()
    session.export("/org/mpris/MediaPlayer2", MediaPlayer())
    session.export("/org/mpris/MediaPlayer2", Player(cover))
    await session.request_name("org.mpris.MediaPlayer2.demo")

    system = await MessageBus(bus_type=BusType.SYSTEM).connect()
    system.export("/org/freedesktop/UPower", UPower())
    system.export("/org/freedesktop/UPower/devices/battery_BAT0", Battery("BAT0"))
    system.export("/org/freedesktop/UPower/devices/DisplayDevice", Battery(""))
    await system.request_name("org.freedesktop.UPower")
    system.export("/org/bluez/hci0", Adapter())
    system.export("/org/bluez/hci0/dev_00_00_5E_00_53_02", Device())
    system.export("/org/bluez/hci0/dev_00_00_5E_00_53_02", DeviceBattery())
    await system.request_name("org.bluez")
    print("ready", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":
    cover = sys.argv[1]
    if len(sys.argv) > 2 and sys.argv[2]:  # An own library (bin/dots demo --library): its song playing, its cover
        folder = sys.argv[2]
        with open(f"{folder}/library.json") as f:
            music = json.load(f).get("music")
        if music and music.get("albums"):  # Else the demo's own song plays
            album = music["albums"][music["playing"][0]]
            track = music["playing"][1]
            SONG.update(title=album["songs"][track], artist=album["artist"], album=album["name"])
            if album.get("seconds"):
                SONG["seconds"] = album["seconds"][track]
            cover = f"file://{folder}/covers/{album['cover']}" if album.get("cover") else cover
    asyncio.run(main(cover))
