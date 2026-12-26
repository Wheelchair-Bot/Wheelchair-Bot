"""Evaluate one exported model per job. Runtime excludes file I/O."""

import argparse
import csv
from pathlib import Path

import numpy as np
from indoor_models import band, depth, direction, exposed, route, session


def evaluate(kind, model, samples, segment):
    folder = samples / str(segment)

    def read(label, frame):
        return np.load(folder / f"{label}{frame}.npy", allow_pickle=False)

    if kind == "vint":
        video = np.stack([read("nav", f) for f in range(0, 1200, 5)])
        good = [exposed(pix) for pix in video]
        for i in range(5, len(video) - 12):
            history = video[i - 5 : i + 1]
            for shift in (12, 120):
                goal = (i + shift) % len(video)
                angle, steps, ms = route(model, history, video[goal])
                valid = all(good[i - 5 : i + 1]) and good[goal]
                yield dict(
                    segment=segment,
                    frame=i * 5,
                    goal=goal * 5,
                    control=int(shift == 120),
                    exposed=int(valid),
                    angle=angle,
                    prediction=direction(angle),
                    steps=steps,
                    ms=ms,
                )
    else:
        for frame in range(0, 1200, 5 if kind == "edge" else 20):
            image = read(kind, frame)
            meters, ms = depth(model, image)
            yield dict(
                segment=segment,
                frame=frame,
                exposed=int(exposed(image)),
                meters=meters,
                band=band(meters),
                ms=ms,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("segment", type=int, choices=range(3))
    p.add_argument("results", type=Path)
    args = p.parse_args()
    args.results.mkdir(exist_ok=True, parents=True)
    name = args.model.stem
    assert name in {"edge", "medium", "reference", "vint"}
    model = session(args.model)
    with (args.results / f"{name}-{args.segment}.csv").open("w", newline="") as out:
        for n, row in enumerate(evaluate(name, model, args.cache, args.segment)):
            if n == 0:
                writer = csv.DictWriter(out, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            out.flush()
            if n % 30 == 0:
                print(name, args.segment, n, round(row["ms"], 1), flush=True)
