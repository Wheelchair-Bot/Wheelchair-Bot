"""Bounded shadow contrast for dim stereo pairs after rectification."""

import cv2
import numpy as np

# One monotonic curve for both images. Double shadow contrast above video
# black, taper toward white and preserve both endpoints without clipping.
_SHADOWS = np.rint(np.interp(np.arange(256), [0, 16, 72, 255], [0, 16, 128, 255])).astype(np.uint8)


def lift_shadows(a, b, masks):
    """Return a lifted pair when both calibrated views are dim, else None.

    Exclude invalid borders from the decision. The raw exposure check still
    runs before rectification. This adds no detail to a flat or black frame.
    """
    for image, mask in zip((a, b), masks):
        mean = cv2.mean(image, mask=mask)[0]
        if not 12 <= mean < 56:
            return None
        # A dim native frame may pass exposure on detail that falls
        # outside the calibrated overlap. Never lift near-black noise alone.
        if mean < 24:
            usable = cv2.inRange(image, 24, 220)
            if cv2.mean(usable, mask=mask)[0] < 0.10 * 255:
                return None
    return cv2.LUT(a, _SHADOWS), cv2.LUT(b, _SHADOWS)


def matching_pair(a, b, masks):
    """Use the same intensity mapping for both images."""
    return lift_shadows(a, b, masks) or (a, b)
