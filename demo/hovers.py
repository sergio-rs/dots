"""Where the sandbox rests its pointer in a state (demo/sandbox.sh's `hovers`): each surface that lights on hover in
the state's own windows (a StateSurface: a cover, a row, a tile), or with `full`, each of the bar's pills (whose
hover opens a card anywhere below it). One line each: the shot's name (the item's place in the layout), the point
to rest on, and the region to shoot ("full" for the whole screen), in the layout's points.

    hovers.py HITS LAYERS NAMESPACES WIDTH HEIGHT [full]
"""
import json
import sys


def main():
    hits, layers, namespaces = json.load(open(sys.argv[1])), json.load(open(sys.argv[2])), sys.argv[3].split(",")
    screen = int(sys.argv[4]), int(sys.argv[5])
    full = sys.argv[6:] == ["full"]
    places = {}
    for monitor in layers.values():
        for level in monitor["levels"].values():
            for layer in level:
                places.setdefault(layer["namespace"], (layer["x"], layer["y"]))
    margin = 48  # Round what lights: a plate past its item (a quick toggle's pill round its icon), a row's shadow
    for hit in hits:
        if hit["namespace"] not in namespaces or hit.get("enabled") is False:
            continue
        if hit["type"] != ("PillState" if full else "StateSurface"):
            continue
        x, y = places[hit["namespace"]]
        rx, ry, w, h = hit["rect"]
        left, top = x + rx, y + ry
        if full:
            region = "full"
        else:
            gx, gy = max(0, left - margin), max(0, top - margin)
            gw, gh = min(screen[0], left + w + margin) - gx, min(screen[1], top + h + margin) - gy
            region = f"{gx},{gy} {gw}x{gh}"
        print(f"{left}-{top} {left + w / 2:g} {top + h / 2:g} {region}")


if __name__ == "__main__":
    main()
