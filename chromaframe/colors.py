"""Circular, saturation/value-weighted hue with explicit undefined hue."""
import math
import numpy as np
from matplotlib.colors import rgb_to_hsv, hsv_to_rgb


def summarize_rgb(rgb):
    hsv = rgb_to_hsv(np.asarray(rgb, dtype=np.float32) / 255)
    weights = hsv[..., 1] * hsv[..., 2]
    angles = hsv[..., 0] * (2 * np.pi)
    x = float(np.mean(weights * np.cos(angles)))
    y = float(np.mean(weights * np.sin(angles)))
    weight = float(np.mean(weights))
    defined = weight > 1e-7 and math.hypot(x, y) > weight * 1e-6
    hue = math.atan2(y, x) / (2 * math.pi) % 1 if defined else 0.0
    value = [hue, float(hsv[..., 1].mean()), float(hsv[..., 2].mean())]
    return {"hsv": value, "hue_defined": defined,
            "hue_concentration": math.hypot(x, y) / weight if weight > 1e-7 else 0,
            "hue_vector": [x, y, weight],
            "rgb": np.rint(hsv_to_rgb(value) * 255).astype(int).tolist()}


def aggregate(samples, duration=None):
    if not samples:
        return None
    times = np.array([s["timestamp_s"] for s in samples])
    if duration and len(samples) > 1:
        edges = np.r_[0, (times[:-1] + times[1:]) / 2, duration]
        weights = np.maximum(np.diff(edges), 0)
    else:
        weights = np.ones(len(samples))
    vectors = np.array([s["hue_vector"] for s in samples])
    x, y, weight = np.average(vectors, axis=0, weights=weights)
    defined = weight > 1e-7 and math.hypot(x, y) > weight * 1e-6
    values = np.average([s["hsv"] for s in samples], axis=0, weights=weights)
    values[0] = math.atan2(y, x) / (2 * math.pi) % 1 if defined else 0
    return {"hsv": values.tolist(), "hue_defined": bool(defined), "count": len(samples)}