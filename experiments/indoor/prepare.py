"""Decode every fifth frame of the first three 20 Hz commabody segments."""

import argparse
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROUTE = "0af8aa6bb58c3281|2023-09-27--19-21-44"
SIZES = {"edge": (266, 168), "medium": (448, 280), "reference": (826, 518)}


def decode(video, directory):
    cap = cv2.VideoCapture(str(video), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 3])
    if not cap.isOpened():
        raise ValueError(video)
    directory.mkdir(parents=True, exist_ok=True)
    index = 0
    try:
        while cap.grab():
            if index % 5 == 0:
                ok, bgr = cap.retrieve()
                if not ok or bgr.shape != (1208, 1928, 3):
                    raise ValueError(f"Missing frame {index}")
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                thumb = Image.fromarray(rgb).resize((85, 64), Image.Resampling.BICUBIC)
                np.save(directory / f"nav{index}.npy", np.asarray(thumb))
                # Float input preserves overshoot at high-contrast boundaries.
                image = rgb / 255.0
                for key, size in SIZES.items():
                    if key != "edge" and index % 20:
                        continue
                    resized = cv2.resize(image, size, interpolation=cv2.INTER_CUBIC)
                    np.save(directory / f"{key}{index}.npy", resized.astype(np.float32))
            index += 1
    finally:
        cap.release()
    print(video.name, index, "decoded", flush=True)
    if index != 1200:
        raise ValueError("Expected one complete minute per segment")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("segment", type=int, choices=range(3))
    args = parser.parse_args()
    cv2.setNumThreads(1)
    decode(args.data / f"{ROUTE}--{args.segment}.dcamera.hevc", args.cache / str(args.segment))
