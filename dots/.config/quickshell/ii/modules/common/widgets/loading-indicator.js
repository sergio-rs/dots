.pragma library

.import "shapes/material-shapes.js" as Shapes
.import "shapes/shapes/morph.js" as Morph

// LoadingIndicator's shapes, worked out once for the shell: each indicator that worked out its own held the UI thread
// for 13 ms as it was made, on the very click it was there to answer.
const polygons = [Shapes.getSoftBurst(), Shapes.getCookie9Sided(), Shapes.getPentagon(), Shapes.getPill(),
    Shapes.getSunny(), Shapes.getCookie4Sided(), Shapes.getOval()];
const normalized = polygons.map(p => p.normalized());
var morphs = normalized.map((p, i) => new Morph.Morph(p, normalized[(i + 1) % normalized.length]));
// As androidx's calculateScaleFactor: small enough that no shape leaves the box as it turns.
var fit = polygons.reduce((least, p) => {
    const b = p.calculateBounds([]);
    const m = p.calculateMaxBounds([]);
    return Math.min(least, Math.max((b[2] - b[0]) / (m[2] - m[0]), (b[3] - b[1]) / (m[3] - m[1])));
}, 1);
