"""Pure sampling functions; the sample count is a cap, never an FPS."""
import math


def targets(duration, cap, frame_count=None):
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Video must have a finite positive duration.")
    if isinstance(cap, bool) or not isinstance(cap, int) or not 1 <= cap <= 100000:
        raise ValueError("Maximum samples must be an integer from 1 to 100,000.")
    count = min(cap, max(1, math.ceil(duration * 10)))
    if frame_count and frame_count > 0:
        count = min(count, frame_count)
    return [0.0] if count == 1 else [(i + .5) * duration / count for i in range(count)]


def windows(times):
    group = []
    for timestamp in times:
        if group and (timestamp - group[-1] > 2 or timestamp - group[0] > 10):
            yield group
            group = []
        group.append(timestamp)
    if group:
        yield group