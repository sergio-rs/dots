# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy", "matplotlib"]
# ///
"""Fits Material 3's motion springs to the cubic bezier and duration Qt's NumberAnimation takes, for Tokens.motion
(dots/.config/quickshell/ii/modules/common/Tokens.qml), and plots each fit beside its spring.

Run with: uv run docs/design-system/motion-springs.py
It prints the tokens and writes docs/design-system/motion-springs.png.

A spring's duration is the time it takes to settle within 0.2% of its target, as hypr/custom/general.lua's speeds
were measured. Its curves are least squares over that time: Expressive's default spatial comes out as Hyprland's
spatialBounce, while Standard's spatial and effects curves come out about twice as close to their springs as
Hyprland's (root-mean-square error 0.0055 against 0.0103, and 0.0096 against 0.0205), which stay as chosen. With the mass at 1, the stiffness only scales time: springs of one damping ratio share one
normalised curve, so there is one bezier per damping ratio and one duration per spring.
"""
import math
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import brentq, minimize

SETTLE = 0.002

# androidx compose material3, tokens 41.1.19 (StandardMotionTokens, ExpressiveMotionTokens): damping ratio, stiffness.
SPRINGS = {
    "standard": {
        "fastSpatial": (0.9, 1400), "defaultSpatial": (0.9, 700), "slowSpatial": (0.9, 300),
        "fastEffects": (1.0, 3800), "defaultEffects": (1.0, 1600), "slowEffects": (1.0, 800),
    },
    "expressive": {
        "fastSpatial": (0.6, 800), "defaultSpatial": (0.8, 380), "slowSpatial": (0.8, 200),
        "fastEffects": (1.0, 3800), "defaultEffects": (1.0, 1600), "slowEffects": (1.0, 800),
    },
}


def spring(damping, stiffness, t):
    """Position of a unit-mass spring released at 0 with no velocity, its target at 1."""
    w = math.sqrt(stiffness)
    if damping < 1:
        wd = w * math.sqrt(1 - damping * damping)
        return 1 - np.exp(-damping * w * t) * (np.cos(wd * t) + damping * w / wd * np.sin(wd * t))
    return 1 - (1 + w * t) * np.exp(-w * t)


def settle_time(damping, stiffness):
    t = np.linspace(0, 3, 300001)
    outside = np.nonzero(np.abs(spring(damping, stiffness, t) - 1) > SETTLE)[0]
    return t[outside[-1] + 1]


def bezier(points, u):
    """Qt's Easing.BezierSpline (and CSS's cubic-bezier) at progress u: solve x(s) = u, return y(s)."""
    x1, y1, x2, y2 = points
    s = np.empty_like(u)
    for i, target in enumerate(u):
        s[i] = brentq(lambda s: 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3 - target, 0, 1)
    return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3


U = np.linspace(0, 1, 201)


def fit(damping, overshoot):
    """The bezier nearest the spring's normalised curve, by least squares over its settle time. A curve that may not
    overshoot keeps its control points at or under 1, as Standard's springs pass their target by 0.15% at most."""
    stiffness = 100.0
    target = spring(damping, stiffness, U * settle_time(damping, stiffness))
    top = 2.0 if overshoot else 1.0

    def error(p):
        x1, y1, x2, y2 = p
        if not (0 <= x1 <= 1 and 0 <= x2 <= 1 and -1 <= y1 <= top and -1 <= y2 <= top):
            return 1e9
        return float(np.mean((bezier(p, U) - target) ** 2))

    best = min((minimize(error, start, method="Nelder-Mead", options={"xatol": 1e-5, "fatol": 1e-12, "maxiter": 4000})
                for start in ([0.2, 0.2, 0.2, 1], [0.3, 0.6, 0.1, 1.1], [0.25, 0.4, 0.1, 1])), key=lambda r: r.fun)
    points = [round(float(v), 2) for v in best.x]
    worst = float(np.max(np.abs(bezier(points, U) - target)))
    return points, worst


def main():
    here = pathlib.Path(__file__).parent
    curves = {}
    for damping in sorted({d for scheme in SPRINGS.values() for d, _ in scheme.values()}):
        curves[damping] = fit(damping, overshoot=damping < 0.9)
        points, worst = curves[damping]
        print(f"damping {damping}: bezier {points}, at most {worst * 100:.1f}% off the spring")

    for scheme, springs in SPRINGS.items():
        print(f"\n{scheme}")
        for name, (damping, stiffness) in springs.items():
            print(f"  {name}: {round(settle_time(damping, stiffness) * 1000)} ms, {curves[damping][0]}")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True, facecolor="#141313")
    colours = ["#8ab4f8", "#81c995", "#fdd663"]
    for ax, (scheme, springs) in zip(axes, SPRINGS.items()):
        ax.set_facecolor("#1c1b1c")
        tmax = 0.45
        t = np.linspace(0, tmax, 900)
        for i, kind in enumerate(("Spatial", "Effects")):
            for j, speed in enumerate(("fast", "default", "slow")):
                damping, stiffness = springs[speed + kind]
                duration = settle_time(damping, stiffness)
                style = "-" if kind == "Spatial" else "--"
                ax.plot(t * 1000, spring(damping, stiffness, t), style, color=colours[j], alpha=0.35, linewidth=3)
                u = np.linspace(0, 1, 200)
                ax.plot(u * duration * 1000, bezier(curves[damping][0], u), style, color=colours[j], linewidth=1.2,
                        label=f"{speed}{kind} {round(duration * 1000)} ms")
        ax.axhline(1, color="#948f94", linewidth=0.6)
        ax.set_title(f"{scheme}: springs (wide, faint) and their beziers (thin)", color="#e6e1e1", fontsize=10)
        ax.set_xlabel("ms", color="#cbc5ca")
        ax.set_xlim(0, tmax * 1000)
        ax.tick_params(colors="#cbc5ca")
        for spine in ax.spines.values():
            spine.set_color("#49464a")
        ax.legend(fontsize=7.5, facecolor="#201f20", edgecolor="#49464a", labelcolor="#e6e1e1", loc="lower right")
    fig.tight_layout()
    fig.savefig(here / "motion-springs.png", dpi=110, facecolor=fig.get_facecolor())


if __name__ == "__main__":
    main()
