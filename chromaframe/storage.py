"""Numeric-only versioned analysis export; legacy arrays remain importable."""
import json
import numpy as np


def save(directory, media, samples):
    temporary = directory / "analysis.partial.npz"
    np.savez_compressed(temporary,
                        timestamps=np.array([s["timestamp_s"] for s in samples], dtype=np.float64),
                        hsv=np.array([s["hsv"] for s in samples], dtype=np.float32),
                        rgb=np.array([s["rgb"] for s in samples], dtype=np.uint8),
                        source_pts=np.array([s["source_pts"] for s in samples], dtype=np.int64),
                        targets=np.array([s["target_timestamp_s"] for s in samples], dtype=np.float64),
                        hue_defined=np.array([s["hue_defined"] for s in samples], dtype=np.bool_),
                        hue_vectors=np.array([s["hue_vector"] for s in samples], dtype=np.float64),
                        metadata=np.array(json.dumps({"version": 1, "algorithm": "circular-sv-area-v1",
                                                      "duration": media["duration"],
                                                      "time_base": media.get("time_base"),
                                                      "source_start": media.get("start", 0)})))
    temporary.replace(directory / "analysis.npz")


def load_legacy(path):
    values = np.load(path, allow_pickle=False)
    if values.ndim != 2 or values.shape[1] != 3 or not len(values) or not np.isfinite(values).all():
        raise ValueError("Expected a nonempty N × 3 HSV array.")
    if np.any(values < 0) or np.any(values > 1):
        raise ValueError("HSV values must be between zero and one.")
    return values