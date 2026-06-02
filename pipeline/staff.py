"""Staff classification heuristics."""

import numpy as np


def is_staff_uniform_color(frame_crop: np.ndarray, staff_hsv_ranges: list[tuple] | None = None) -> bool:
    """Heuristic: purple/dark uniform hue in HSV (Purplle store staff)."""
    if frame_crop.size == 0:
        return False
    import cv2

    hsv = cv2.cvtColor(frame_crop, cv2.COLOR_BGR2HSV)
    # Purple-ish uniform band
    lower = np.array([120, 40, 40])
    upper = np.array([160, 255, 200])
    mask = cv2.inRange(hsv, lower, upper)
    ratio = float(np.count_nonzero(mask)) / mask.size
    return ratio > 0.25


def staff_from_zone_dwell(total_dwell_sec: float, threshold_sec: float = 600.0) -> bool:
    """Long dwell in back-of-house zones suggests staff."""
    return total_dwell_sec >= threshold_sec
