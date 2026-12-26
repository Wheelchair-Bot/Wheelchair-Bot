"""Bounded shadow contrast for dim stereo pairs after rectification."""

import cv2
import numpy as np

# One monotonic curve for both images. Double shadow contrast above video
# black, taper toward white and preserve both endpoints without clipping.
_SHADOWS = np.rint(np.interp(np.arange(256), [0, 16, 72, 255], [0, 16, 128, 255])).astype(np.uint8)


def matching_pair(a, b, masks):
    """Improve shadow detail only when *both* calibrated views are dim.

    Exclude invalid borders from the decision. The raw exposure check still
    runs before rectification. This adds no detail to a flat or black frame.
    """
    if all(24 <= cv2.mean(image, mask=mask)[0] < 56 for image, mask in zip((a, b), masks)):
        return cv2.LUT(a, _SHADOWS), cv2.LUT(b, _SHADOWS)
    return a, b
